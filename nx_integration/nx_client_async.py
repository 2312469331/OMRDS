# nx_integration/nx_client_async.py
import asyncio
import socket
import json
import subprocess
import os
from typing import List, Dict, Tuple
from config import (
    NX_HOST, NX_START_PORT, NX_TOTAL_WORKERS, NX_JOURNAL_PATH, NX_SERVICE_SCRIPT,
    NX_CONNECT_TIMEOUT, NX_RECV_TIMEOUT, NX_RETRY_INTERVAL,
    NX_STARTUP_MAX_WAIT, NX_STARTUP_WAIT_INTERVAL, NX_STARTUP_READY_DELAY,
    NX_MAX_PORT_ATTEMPTS,
    NX_PROCESS_KILL_TIMEOUT, NX_PROCESS_CHECK_TIMEOUT, NX_NETSTAT_TIMEOUT,
    NX_SOCKET_CONNECT_TIMEOUT, NX_SOCKET_BIND_TIMEOUT,
    NX_QUEUE_GET_TIMEOUT, NX_DEFAULT_BATCH_SIZE, TIMING_ENABLED
)
from utils.logger import setup_logger
import time

if TIMING_ENABLED:
    from utils.timer import timer_manager, async_time_context

logger = setup_logger("nx_client_async")

class NXServiceInstance:
    """NX服务实例"""
    
    def __init__(self, host: str, port: int, is_permanent: bool = False):
        self.host = host
        self.port = port
        self.process = None
        self.nx_pid = None  # NX进程的PID
        self.is_running = False
        self.is_permanent = is_permanent  # 是否为常驻实例
        self.last_used = 0
        self.current_task = None
        self.is_busy = False  # 是否正在被使用
    
    async def start_service(self) -> bool:
        """启动NX服务实例"""
        if self.is_running:
            logger.info(f"NX服务实例 {self.host}:{self.port} 已在运行")
            return True
        
        try:
            # 使用批处理文件启动（保持窗口打开）
            bat_path = os.path.join(os.path.dirname(__file__), "start_nx_service.bat")
            bat_path = os.path.abspath(bat_path)  # 转换为绝对路径
            
            logger.info(f"启动NX服务实例 {self.host}:{self.port}")
            logger.info(f"批处理文件路径: {bat_path}")
            logger.info(f"启动命令: {bat_path} {self.port}")
            
            # 检查批处理文件是否存在
            if not os.path.exists(bat_path):
                logger.error(f"批处理文件不存在: {bat_path}")
                return False
            
            self.process = subprocess.Popen(
                [bat_path, str(self.port)],
                creationflags=subprocess.CREATE_NEW_CONSOLE
            )
            self.is_running = True

            logger.info(f"NX服务实例 {self.host}:{self.port} 启动脚本已执行，PID: {self.process.pid}，等待初始化...")
            
            # 等待NX服务初始化（检查端口是否可用）
            max_wait = NX_STARTUP_MAX_WAIT
            wait_interval = NX_STARTUP_WAIT_INTERVAL
            waited = 0
            
            while waited < max_wait:
                await asyncio.sleep(wait_interval)
                waited += wait_interval
                
                # 检查端口是否可用
                if await self.check_connection():
                    logger.info(f"NX服务实例 {self.host}:{self.port} 端口已开放，等待服务完全初始化...")
                    # 再等待确保服务完全初始化
                    await asyncio.sleep(NX_STARTUP_READY_DELAY)
                    break
                else:
                    logger.info(f"NX服务实例 {self.host}:{self.port} 等待端口开放... ({waited}/{max_wait}秒)")
            
            # 再次检查连接
            if not await self.check_connection():
                logger.error(f"NX服务实例 {self.host}:{self.port} 端口未开放，启动失败")
                return False
            
            # 获取监听该端口的进程PID（真正的NX进程）
            self.nx_pid = self._get_process_by_port(self.port)
            if self.nx_pid:
                logger.info(f"NX服务实例 {self.host}:{self.port} NX进程PID: {self.nx_pid}")
            else:
                logger.warning(f"NX服务实例 {self.host}:{self.port} 无法获取NX进程PID")
            
            self.last_used = time.time()
            logger.info(f"NX服务实例 {self.host}:{self.port} 初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"启动NX服务实例 {self.host}:{self.port} 失败: {e}")
            return False
    
    async def stop_service(self):
        """停止NX服务实例"""
        logger.info(f"尝试停止NX服务实例 {self.host}:{self.port}")
        logger.info(f"nx_pid: {self.nx_pid}, process: {self.process}")
        
        if self.nx_pid:
            logger.info(f"使用 nx_pid 停止服务，PID: {self.nx_pid}")
            try:
                # 先尝试正常终止
                result = subprocess.run(['taskkill', '/PID', str(self.nx_pid)], 
                                       capture_output=True, text=True, timeout=NX_PROCESS_KILL_TIMEOUT)
                logger.info(f"taskkill 输出: {result.stdout}")
                
                # 等待一下
                await asyncio.sleep(1)
                
                # 检查进程是否还在运行
                try:
                    subprocess.run(['tasklist', '/FI', f'PID eq {self.nx_pid}'], 
                                 capture_output=True, timeout=NX_PROCESS_CHECK_TIMEOUT, check=True)
                    # 进程还在运行，强制终止
                    logger.warning(f"进程 {self.nx_pid} 仍在运行，强制终止")
                    result = subprocess.run(['taskkill', '/F', '/PID', str(self.nx_pid)], 
                                           capture_output=True, text=True, timeout=NX_PROCESS_KILL_TIMEOUT)
                    logger.info(f"强制终止输出: {result.stdout}")
                except subprocess.CalledProcessError:
                    # 进程已经不存在
                    logger.info(f"进程 {self.nx_pid} 已终止")
                
                if result.stderr:
                    logger.error(f"taskkill 错误: {result.stderr}")
            except Exception as e:
                logger.error(f"终止NX进程失败: {e}")
            
            self.nx_pid = None
            self.is_running = False
            logger.info(f"NX服务实例 {self.host}:{self.port} 已停止")
        elif self.process and self.process.poll() is None:
            logger.info(f"使用 process 停止服务，PID: {self.process.pid}")
            pid = self.process.pid
            
            try:
                self.process.terminate()
                self.process.wait(timeout=NX_PROCESS_KILL_TIMEOUT)
            except subprocess.TimeoutExpired:
                logger.warning(f"进程 {pid} 未在{NX_PROCESS_KILL_TIMEOUT}秒内终止，使用 taskkill 强制关闭")
                try:
                    result = subprocess.run(['taskkill', '/F', '/PID', str(pid)], 
                                           capture_output=True, text=True, timeout=NX_PROCESS_KILL_TIMEOUT)
                    logger.info(f"taskkill 输出: {result.stdout}")
                except Exception as e:
                    logger.error(f"taskkill 失败: {e}")
            
            self.process = None
            self.is_running = False
            logger.info(f"NX服务实例 {self.host}:{self.port} 已停止")
        else:
            logger.warning(f"没有可停止的进程（nx_pid={self.nx_pid}, process={self.process}）")
    
    def _get_process_by_port(self, port: int) -> int:
        """获取监听指定端口的进程PID"""
        try:
            result = subprocess.run(
                ['netstat', '-ano'],
                capture_output=True,
                text=True,
                timeout=NX_NETSTAT_TIMEOUT
            )
            
            logger.info(f"查找端口 {port} 的进程...")
            for line in result.stdout.split('\n'):
                if f':{port}' in line and 'LISTENING' in line:
                    parts = line.split()
                    if len(parts) >= 5:
                        pid = int(parts[-1])
                        logger.info(f"找到监听端口 {port} 的进程，PID: {pid}")
                        
                        # 获取进程名称
                        try:
                            tasklist_result = subprocess.run(
                                ['tasklist', '/FI', f'PID eq {pid}', '/FO', 'CSV'],
                                capture_output=True,
                                text=True,
                                timeout=NX_PROCESS_CHECK_TIMEOUT
                            )
                            logger.info(f"进程信息: {tasklist_result.stdout}")
                        except:
                            pass
                        
                        return pid
            
            logger.warning(f"未找到监听端口 {port} 的进程")
            return None
        except Exception as e:
            logger.error(f"获取端口 {port} 的进程PID失败: {e}")
            return None
    
    async def check_connection(self) -> bool:
        """检查连接是否可用【纯异步 Windows 终极版】"""
        try:
            # 异步建立连接（超时按你实测的8秒设置）
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port),
                timeout=NX_SOCKET_CONNECT_TIMEOUT
            )
            # 仅关闭连接，不做多余等待（Windows 兼容最优写法）
            writer.close()
            return True
        except (asyncio.TimeoutError, OSError, ConnectionRefusedError):
            return False

    async def verify_nx_service(self) -> bool:
        """验证是否是NX服务（通过握手协议）【纯异步版】"""
        reader, writer = None, None
        try:
            # 异步连接
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port),
                timeout=NX_SOCKET_CONNECT_TIMEOUT
            )

            # 异步发送握手请求
            handshake = {"type": "handshake"}
            data = json.dumps(handshake).encode('utf-8')
            writer.write(data)
            await writer.drain()

            # 异步关闭写端（对应原 sock.shutdown(SHUT_WR)）
            writer.write_eof()

            # 异步接收响应
            response_data = b""
            while True:
                chunk = await reader.read(8192)
                if not chunk:
                    break
                response_data += chunk

            # 验证响应
            response = json.loads(response_data.decode('utf-8'))
            return response.get('type') == 'handshake' and response.get('service') == 'nx_service'

        except Exception:
            return False
        finally:
            # 安全关闭
            if writer:
                try:
                    writer.close()
                    await writer.wait_closed()
                except:
                    pass

    @staticmethod
    def is_port_available(host: str, port: int) -> bool:
        """
        检查端口是否可用（未被占用）
        注：bind 操作无异步标准写法，同步极简即可，完全不影响性能
        """
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(NX_SOCKET_BIND_TIMEOUT)
            sock.bind((host, port))
            sock.close()
            return True
        except Exception:
            return False

    def update_last_used(self):
        """更新最后使用时间（无需修改，同步方法）"""
        self.last_used = time.time()

class NXClientPool:
    """NX客户端连接池"""
    
    def __init__(self, host: str = NX_HOST, start_port: int = NX_START_PORT, total_workers: int = NX_TOTAL_WORKERS):
        self.host = host
        self.start_port = start_port
        self.total_workers = total_workers
        self.instances: List[NXServiceInstance] = []
        self._initialized = False
        self._lock = asyncio.Lock()
    
    async def initialize(self, auto_start_permanent: bool = True):
        """初始化NX服务实例池"""
        if self._initialized:
            logger.info("NX服务实例池已初始化")
            return
        
        logger.info(f"初始化NX服务实例池，共 {self.total_workers} 个实例")
        
        port = self.start_port
        created_count = 0
        max_port_attempts = NX_MAX_PORT_ATTEMPTS
        
        while created_count < self.total_workers:
            is_permanent = (created_count == 0)
            
            instance = NXServiceInstance(self.host, port, is_permanent)
            
            if NXServiceInstance.is_port_available(self.host, port):
                logger.info(f"端口 {port} 空闲，尝试创建实例 {created_count+1}/{self.total_workers}")
                
                if is_permanent and auto_start_permanent:
                    logger.info(f"启动常驻实例 {created_count+1}/{self.total_workers}，端口: {port}")
                    success = await instance.start_service()
                    if success:
                        logger.info(f"常驻实例 {port} 启动成功")
                        self.instances.append(instance)
                        created_count += 1
                        port += 1
                    else:
                        logger.warning(f"常驻实例 {port} 启动失败，尝试下一个端口")
                        port += 1
                else:
                    self.instances.append(instance)
                    created_count += 1
                    port += 1
            else:
                if await instance.verify_nx_service():
                    logger.info(f"端口 {port} 上已有NX服务在运行，复用该实例")
                    instance.is_running = True
                    self.instances.append(instance)
                    created_count += 1
                    port += 1
                else:
                    logger.warning(f"端口 {port} 被其他程序占用，跳过并尝试下一个端口")
                    port += 1
            
            if port - self.start_port > max_port_attempts:
                logger.error(f"已尝试 {max_port_attempts} 个端口，无法找到足够的可用端口")
                break
        
        self._initialized = True
        logger.info(f"NX服务实例池初始化完成，实例列表: {self.instances}")
    
    async def get_available_instance(self) -> NXServiceInstance:
        """获取可用的NX服务实例（LRU策略，确保不获取正在使用中的实例）"""
        async with self._lock:
            # 筛选条件：运行中 AND 未被使用
            available_instances = [
                inst for inst in self.instances 
                if inst.is_running and not inst.is_busy
            ]
            
            if not available_instances:
                # 没有可用实例，抛出异常
                raise RuntimeError(f"所有 {len(self.instances)} 个实例都在使用中")
            
            # 按最后使用时间排序，选择最久未使用的实例
            sorted_instances = sorted(available_instances, key=lambda x: x.last_used)
            instance = sorted_instances[0]
            instance.is_busy = True  # 标记为使用中
            instance.update_last_used()
            return instance
    
    async def release_instance(self, instance: NXServiceInstance):
        """释放实例，标记为空闲"""
        async with self._lock:
            instance.is_busy = False
    
    async def close_temporary_instances(self):
        """关闭临时NX服务实例（保留常驻实例）"""
        logger.info("关闭临时NX服务实例")
        for instance in self.instances:
            if not instance.is_permanent:
                await instance.stop_service()
        logger.info("临时NX服务实例已关闭")


async def send_request_to_nx(instance: NXServiceInstance, cache, task_queue: asyncio.Queue, worker_id) -> Dict:
    """发送请求到NX服务实例【纯异步非阻塞版】"""
    attempt = 0
    max_attempts = 3

    while attempt < max_attempts:
        attempt += 1
        reader, writer = None, None  # 异步流对象

        try:
            logger.info(f"[{attempt}] 连接NX服务实例 {instance.host}:{instance.port}")
            
            # ============== 异步连接（替换同步connect） ==============
            try:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(instance.host, instance.port),
                    timeout=NX_CONNECT_TIMEOUT
                )
            except asyncio.TimeoutError:
                raise ConnectionRefusedError("连接超时")
            
            logger.info(f"[{attempt}] 连接成功")

            # 2. 取任务（带超时，原有逻辑不变）
            try:
                task = await asyncio.wait_for(task_queue.get(), timeout=NX_QUEUE_GET_TIMEOUT)
            except asyncio.TimeoutError:
                logger.info(f"工作协程 {worker_id} 队列空，退出")
                return None  # 通知外层退出
            
            start_idx = task['start_idx']
            params_list = task['params_list']
            task_id = task['task_id']
            export_root = task['export_root']
            file_type = task.get('file_type', 'step')

            logger.info(f"处理批次任务，起始索引: {start_idx}, 样本数: {len(params_list)}")

            # 构建请求（不变）
            request = {
                "type": "batch_doe",
                "task_id": task_id,
                "export_root": export_root,
                "file_type": file_type,
                "params_list": params_list,
                "start_idx": start_idx,
                "failed_files": list(cache.get_failed_files())
            }

            # ============== 异步发送数据（替换同步sendall） ==============
            logger.info(f"[{attempt}] 发送请求数据...")
            request_json = json.dumps(request, ensure_ascii=False)
            request_bytes = request_json.encode('utf-8')
            
            writer.write(request_bytes)
            await writer.drain()  # 异步刷新缓冲区（必须加）
            
            logger.info(f"[{attempt}] 请求发送成功，数据大小: {len(request_bytes)} 字节")

            # # ============== 关闭写端（替换shutdown(SHUT_WR)） ==============
            if writer is not None:
                writer.write_eof()
            logger.info(f"[{attempt}] 写端已关闭，等待响应...")

            # ============== 异步接收数据（替换同步recv，非阻塞） ==============
            response_data = b""
            while True:
                chunk = await asyncio.wait_for(
                    reader.read(8192),
                    timeout=NX_RECV_TIMEOUT
                )
                if not chunk:
                    logger.info(f"[{attempt}] 响应接收完成，总大小: {len(response_data)} 字节")
                    break
                response_data += chunk.replace(b'\x00', b'')

            # 解析响应（不变）
            response = json.loads(response_data.decode('utf-8'))

            task_id = response.get('task_id', '未知')
            status = response.get('global_status', '未知')
            code = response.get('code', '未知')
            msg = response.get('msg', '')

            if 'detail' in response:
                success_count = sum(1 for item in response['detail'] if item['status'] == 'success')
                fail_count = len(response['detail']) - success_count
                logger.info(f"[{attempt}] NX服务响应成功")
                logger.info(f"  任务ID: {task_id}")
                logger.info(f"  状态: {status}, 代码: {code}")
                logger.info(f"  消息: {msg}")
                logger.info(f"  结果: 成功 {success_count} 个, 失败 {fail_count} 个")
            else:
                logger.info(f"[{attempt}] NX服务响应成功，任务完成")

            instance.update_last_used()
            return response

        except ConnectionRefusedError:
            logger.warning(f"[{attempt}] NX服务未启动或端口未开放")

            # 检查队列是否还有任务
            if task_queue.empty():
                logger.info(f"工作协程 {worker_id} 检测到任务队列为空，放弃重试")
                break

            if attempt == 1 and not instance.is_permanent:
                logger.info(f"[{attempt}] 尝试启动NX服务实例...")
                success = await instance.start_service()
                if success:
                    logger.info(f"[{attempt}] NX服务实例启动成功，重新连接...")
                    continue
                else:
                    logger.error(f"[{attempt}] NX服务实例启动失败")
                    break
            else:
                logger.warning(f"[{attempt}] {NX_RETRY_INTERVAL}秒后重试...")
                await asyncio.sleep(NX_RETRY_INTERVAL)

        except Exception as e:
            logger.warning(f"[{attempt}] NX通信失败: {e}")

            # 队列为空则退出
            if task_queue.empty():
                logger.info(f"工作协程 {worker_id} 任务队列已空，放弃重试")
                break

            logger.warning(f"{NX_RETRY_INTERVAL}秒后重试...")
            await asyncio.sleep(NX_RETRY_INTERVAL)

        finally:
            # 安全关闭异步连接
            if writer:
                try:
                    writer.close()
                    await writer.wait_closed()
                except:
                    pass

    raise Exception(f"NX服务通信失败，已重试 {max_attempts} 次")

async def process_batch_task(instance: NXServiceInstance, cache,task_queue: asyncio.Queue,worker_id) -> List[Dict]:
    """
    处理单个批次任务
    
    Args:
        instance: NX服务实例
        task: 任务字典，包含 start_idx, params_list, task_id, export_root, file_type
        cache: 失败缓存管理器
        
    Returns:
        结果列表
    """

    # 发送请求
    response = await send_request_to_nx(instance,cache,task_queue,worker_id)
    if response is None:
        return None
    # 更新失败缓存
    cache.update_failures_from_response(response)
    
    # 返回结果
    return response.get('detail', [])

async def batch_export_to_nx_async(task_id: str, export_root: str, params_list: List[Dict],
                                   file_type: str = "step", batch_size: int = None, 
                                   max_workers: int = None) -> Dict:
    """
    异步批量导出到NX（使用任务队列 + 线程池）
    
    Args:
        task_id: 任务ID
        export_root: 导出根目录
        params_list: 参数列表
        file_type: 文件类型
        batch_size: 批次大小
        max_workers: 最大工作线程数（默认使用配置值）
        
    Returns:
        汇总结果
    """
    from nx_integration.nx_cache_manager import get_failure_cache
    
    if max_workers is None:
        max_workers = NX_TOTAL_WORKERS
    
    if batch_size is None:
        batch_size = NX_DEFAULT_BATCH_SIZE
    
    async with async_time_context("batch_export_to_nx_async", extra_info=f"task_id={task_id}, samples={len(params_list)}"):
        logger.info(f"开始异步批量导出，任务ID: {task_id}")
        logger.info(f"总样本数: {len(params_list)}, 批次大小: {batch_size}, 最大工作线程: {max_workers}")
        
        # 初始化连接池
        pool = NXClientPool(total_workers=max_workers)
        await pool.initialize()
        
        try:
            # 获取失败缓存
            cache = get_failure_cache()
            
            # 创建任务队列
            task_queue = asyncio.Queue()
            
            # 将任务分批次放入队列
            for i in range(0, len(params_list), batch_size):
                batch_params = params_list[i:i + batch_size]
                task = {
                    'start_idx': i,
                    'params_list': batch_params,
                    'task_id': task_id,
                    'export_root': export_root,
                    'file_type': file_type,
                    'retry_count': 0  # 重试次数
                }
                await task_queue.put(task)
            
            total_batches = (len(params_list) + batch_size - 1) // batch_size
            logger.info(f"任务队列已创建，共 {total_batches} 个批次")
            
            # 创建结果列表
            all_details = []
            results_lock = asyncio.Lock()
            
            # 用于跟踪活跃的 worker 数量
            active_workers = max_workers
            workers_lock = asyncio.Lock()
            
            # 工作协程：从队列中获取任务并处理
            async def worker(worker_id: int):
                """工作协程"""
                logger.info(f"工作协程 {worker_id} 启动")
                
                while True:
                    instance = None
                    try:
                        # 1. 先获取可用实例（确保实例可用）
                        instance = await pool.get_available_instance()
                        logger.info(f"工作协程 {worker_id} 获取到实例: {instance.host}:{instance.port}")
                        
                        # 2. 处理任务（确保一定能执行）
                        results = await process_batch_task(instance, cache,task_queue,worker_id)
                        
                        # 如果返回 None，说明队列为空，退出
                        if results is None:
                            logger.info(f"工作协程 {worker_id} 检测到队列为空，退出")
                            break
                        
                        # 3. 收集结果
                        async with results_lock:
                            all_details.extend(results)
                        
                        # 4. 标记任务完成
                        task_queue.task_done()
                        
                        logger.info(f"工作协程 {worker_id} 完成一个批次任务")
                        
                    except asyncio.CancelledError:
                        logger.info(f"工作协程 {worker_id} 被取消，退出")
                        break
                    except Exception as e:
                        logger.error(f"工作协程 {worker_id} 处理任务失败: {e}")
                        break
                    finally:
                        # 5. 释放实例（无论成功还是失败都要释放）
                        if instance:
                            await pool.release_instance(instance)
                            logger.info(f"工作协程 {worker_id} 释放实例: {instance.host}:{instance.port}")
                
                logger.info(f"工作协程 {worker_id} 退出")
                
                # 减少活跃 worker 数量
                async with workers_lock:
                    nonlocal active_workers
                    active_workers -= 1
            
            # 启动工作协程
            workers = []
            for i in range(max_workers):
                worker_task = asyncio.create_task(worker(i))
                workers.append(worker_task)
            
            # 等待所有任务完成或所有 worker 退出
            while True:
                if task_queue.empty() and active_workers == 0:
                    logger.info("所有任务已完成，所有 worker 已退出")
                    break
                
                # 等待一小段时间再检查
                await asyncio.sleep(0.1)
            
            # 取消所有 worker
            for worker_task in workers:
                worker_task.cancel()
            
            # 等待所有工作协程退出
            await asyncio.gather(*workers, return_exceptions=True)
            
            logger.info(f"所有批次任务完成，共收集 {len(all_details)} 个结果")
            
            # 按原始索引排序结果
            all_details.sort(key=lambda x: x['idx'])
            
            # 汇总结果
            success_count = sum(1 for d in all_details if d['status'] == 'success')
            fail_count = len(all_details) - success_count
            
            return {
                "task_id": task_id,
                "global_status": "success" if fail_count == 0 else "fail",
                "code": 0 if fail_count == 0 else 2001,
                "msg": "全部成功" if fail_count == 0 else f"部分样本导出失败 ({fail_count}/{len(params_list)})",
                "detail": all_details
            }
        
        finally:
            await pool.close_temporary_instances()

def batch_export_to_nx_sync(task_id: str, export_root: str, params_list: List[Dict],
                           file_type: str = "step", batch_size: int = None, 
                           max_workers: int = None) -> Dict:
    """
    同步批量导出到NX（包装异步函数）
    
    Args:
        task_id: 任务ID
        export_root: 导出根目录
        params_list: 参数列表
        file_type: 文件类型
        batch_size: 批次大小
        max_workers: 最大工作线程数（默认使用配置值）
        
    Returns:
        汇总结果
    """
    return asyncio.run(batch_export_to_nx_async(task_id, export_root, params_list, file_type, batch_size, max_workers))