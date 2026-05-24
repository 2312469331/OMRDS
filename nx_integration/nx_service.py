# nx_integration/nx_service.py
# 此脚本必须在 NX 自带的 环境中运行（例如通过 start_nx_service.bat）
import json
import socket
import os
import sys
import time
import csv
import NXOpen
import NXOpen.UF

# 失败缓存文件路径
FAILURE_CACHE_FILE = os.path.join(os.path.dirname(__file__), "nx_failures.csv")

def load_failure_cache():
    """加载失败缓存，返回失败文件名的集合"""
    failures = set()
    if os.path.exists(FAILURE_CACHE_FILE):
        try:
            with open(FAILURE_CACHE_FILE, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                for row in reader:
                    if row:
                        failures.add(row[0])
            print(f"已加载 {len(failures)} 个失败缓存项")
        except Exception as e:
            print(f"加载失败缓存失败: {e}")
    return failures

def save_failure_cache(failures):
    """保存失败缓存到CSV文件"""
    try:
        with open(FAILURE_CACHE_FILE, 'w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            for filename in failures:
                writer.writerow([filename])
        print(f"已保存 {len(failures)} 个失败缓存项")
    except Exception as e:
        print(f"保存失败缓存失败: {e}")

# 模板部件路径 - 优先从环境变量获取，其次尝试导入config，最后使用默认值
try:
    # 尝试从环境变量获取
    TEMPLATE_PATH = os.environ.get("NX_TEMPLATE_PATH", "")
    if not TEMPLATE_PATH:
        # 尝试导入config模块
        sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from config import NX_TEMPLATE_PATH
        TEMPLATE_PATH = str(NX_TEMPLATE_PATH)
except Exception as e:
    # 如果导入失败，使用默认路径
    TEMPLATE_PATH = r"data\drawer_stiffened7加强筋修复bug.prt"

# 日志服务器地址（可以通过环境变量 NX_LOG_ADDR 设置，格式 "host:port"）
LOG_SERVER_ADDR = os.environ.get("NX_LOG_ADDR", "")
DEFAULT_LOG_HOST = "localhost"

import time
import datetime

def debug_log(msg):
    """可选：将调试信息写入文件过程"""
    print(msg)
    try:
        with open(r"log\nx_log_sender.log", "a") as f:
            f.write(f"{datetime.datetime.now()}: {msg}\n")
    except:
        pass

class LogSender:
    """通过 Socket 发送日志消息的客户端，会阻塞直到连接成功"""
    def __init__(self, host, port, retry_interval=2):
        self.host = host
        self.port = port
        self.sock = None
        self._connect_forever(retry_interval)

    def _connect_forever(self, interval):
        """循环尝试连接，直到成功为止"""
        while True:
            try:
                self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.sock.connect((self.host, self.port))
                return
            except Exception as e:
                debug_log(f"连接失败 {self.host}:{self.port}，{interval}秒后重试... 错误: {e}")
                time.sleep(interval)
                # 继续循环

    def send(self, msg):
        """发送一条日志消息（自动添加换行）"""
        if self.sock is None:
            # 理论上不会发生，因为构造函数会阻塞直到成功
            return
        try:
            self.sock.sendall((msg + "\n").encode("utf-8"))
        except (BrokenPipeError, socket.error):
            # 发送失败，尝试重连
            self._reconnect()

    def _reconnect(self):
        """如果连接断开，尝试重新连接直到成功"""
        self._close()
        self._connect_forever(interval=2)

    def _close(self):
        if self.sock:
            try:
                self.sock.close()
            except:
                pass
            self.sock = None

    def close(self):
        self._close()

def start_nx_server(host='localhost', port=9999, template_path=None,
                    log_host=None, log_port=None):
    """
    启动 NX 常驻服务，监听 Socket 请求，批量导出 STEP 文件。
    保持 work_part 常开，使用 UNDO Mark 管理回滚，避免内存累积。
    所有日志消息通过 Socket 发送到 log_host:log_port。
    
    注意：只有端口9999（常驻实例）才使用日志功能，其他端口（临时实例）直接输出到控制台
    """
    if template_path is None:
        template_path = TEMPLATE_PATH
    print(f"程序启动，模板部件路径: {template_path}")
    print(f"监听端口: {port}")
    
    # 检查端口是否已被占用
    try:
        test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        test_sock.bind((host, port))
        test_sock.close()
        print(f"端口 {port} 可用")
    except OSError as e:
        if e.winerror == 10048:  # 端口已被占用
            print(f"错误: 端口 {port} 已被占用！")
            print(f"请检查是否有其他NX实例正在运行，或手动关闭占用该端口的程序。")
            print(f"可以使用以下命令检查端口占用:")
            print(f"  netstat -ano | findstr :{port}")
            print(f"  taskkill /PID <进程ID> /F")
            return
        else:
            print(f"端口检查失败: {e}")
            return
    
    # 判断是否为常驻实例（端口9999）
    is_permanent = (port == 9999)
    print(f"实例类型: {'常驻实例' if is_permanent else '临时实例'}")
    
    # 只有常驻实例才使用日志功能
    if is_permanent:
        # 初始化日志发送器
        if log_host is not None and log_port is not None:
            log_sender = LogSender(log_host, log_port)
            print(f"日志服务器地址: {log_host}:{log_port}")
        else:
            # 尝试从环境变量解析
            if LOG_SERVER_ADDR:
                parts = LOG_SERVER_ADDR.split(':')
                if len(parts) == 2:
                    log_sender = LogSender(parts[0], int(parts[1]))
                else:
                    log_sender = None
            else:
                log_sender = None
        
        # 如果 log_sender 无效，尝试连接默认地址
        if log_sender is None or log_sender.sock is None:
            try:
                log_sender = LogSender('localhost', 9998)
                print(f"日志服务器地址: localhost:9998")
            except:
                print(f"日志服务器连接失败，使用控制台输出")
                # 连接默认地址失败，创建一个 dummy 发送器
                class DummyLogSender:
                    def send(self, msg): pass
                    def close(self): pass
                log_sender = DummyLogSender()
    else:
        # 临时实例不使用日志功能
        print(f"临时实例，不使用日志功能，直接输出到控制台")
        class DummyLogSender:
            def send(self, msg): pass
            def close(self): pass
        log_sender = DummyLogSender()
    print(f"程序2启动，模板部件路径: {template_path}")
    # 注意这里不能用 print，可以用日志发送自己，或者忽略
    def log(msg):
        # 代替 print 的函数
        print(msg)
        # log_sender.send(msg)
    # while True:
    #     log("程序2运行中\n")
    #     time.sleep(1)
    # 获取 NX 会话
    the_session = NXOpen.Session.GetSession()
    
    # 打开模板部件（只打开一次，后续复用）
    work_part = None
    try:
        display_part, load_status = the_session.Parts.OpenDisplay(template_path)
        load_status.Dispose()
        work_part = the_session.Parts.Work
        log(f"已打开模板部件: {template_path}")
    except Exception as e:
        log(f"无法打开模板部件: {e}")
        sys.exit(1)
    print(f"程序3启动，模板部件路径: {template_path}")
    # 注意这里不能用 print，可以用日志发送自己，或者忽略
    # 清空初始 UNDO 历史
    the_session.DeleteAllUndoMarks()

    log("已清空 UNDO 历史")
    # 禁用 Redo 以节省内存（记录原先状态以便后续恢复）
    prev_redo_state = the_session.EnableRedo(False)
    log("已禁用 Redo 以节省内存")
    # 创建 Socket 服务器
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # 允许端口重用
    server.bind((host, port))
    server.listen(5)
    log(f"NX Server listening on {host}:{port}")
    print(f"NX Server listening on {host}:{port}")

    # 批次计数器，用于定期清理 UNDO
    batch_counter = 0

    try:
        while True:
            conn, addr = server.accept()
            log(f"新连接: {addr}")
            
            # 设置连接超时（2小时，避免客户端关闭写端后服务端超时断开）
            conn.settimeout(7200)
            log("连接超时设置为2小时")
            
            try:
                # 循环接收完整数据（直到连接关闭）
                data = b""
                while True:
                    chunk = conn.recv(8192)
                    if not chunk:
                        # 客户端关闭连接，数据接收完成
                        log(f"客户端关闭连接，已接收 {len(data)} 字节")
                        break
                    data += chunk
                    log(f"已接收 {len(data)} 字节...")
                
                if not data:
                    log("空数据，关闭连接")
                    conn.close()
                    continue
                
                # 检查是否是握手请求
                try:
                    request = json.loads(data.decode('utf-8'))
                    if request.get('type') == 'handshake':
                        log("收到握手请求")
                        response = {
                            "type": "handshake",
                            "status": "ok",
                            "service": "nx_service"
                        }
                        response_data = json.dumps(response).encode('utf-8')
                        conn.sendall(response_data)
                        log("握手响应发送成功")
                        conn.close()
                        continue
                except json.JSONDecodeError:
                    pass

                try:
                    request = json.loads(data.decode('utf-8'))
                    log(f"收到请求: task_id={request.get('task_id')}, 样本数={len(request.get('params_list', []))}")
                    response = process_request(request, the_session, work_part, log_func=log)
                except json.JSONDecodeError as e:
                    log(f"JSON解析错误: {e}")
                    response = {
                        "global_status": "fail",
                        "code": 1001,
                        "msg": f"JSON解析错误: {e}",
                        "detail": []
                    }
                except Exception as e:
                    log(f"请求处理异常: {e}")
                    response = {
                        "global_status": "fail",
                        "code": 9999,
                        "msg": str(e),
                        "detail": []
                    }
                
                # 发送响应
                response_data = json.dumps(response).encode('utf-8')
                conn.sendall(response_data)
                log(f"响应发送成功，大小: {len(response_data)} 字节")
            except Exception as e:
                log(f"连接处理异常: {e}")
            finally:
                conn.close()
                log(f"连接已关闭")

            # 每处理完一个任务（一批样本），递增计数器，每10个任务清空一次 UNDO 历史
            batch_counter += 1
            if batch_counter % 10 == 0:
                the_session.DeleteAllUndoMarks()
                log("已定期清空 UNDO 历史，释放内存")
    finally:
        log("NX Server 关闭")
        server.close()
        log_sender.close()


def process_request(request, session, work_part, log_func=print):
    task_id = request.get("task_id", "")
    export_root = request.get("export_root", "")
    file_type = request.get("file_type", "step")
    params_list = request.get("params_list", [])
    start_idx = request.get("start_idx", 0)  # 原始起始索引
    failed_files = request.get("failed_files", [])  # 客户端失败文件列表
    
    log_func(f"========== 开始处理任务 ==========")
    log_func(f"任务ID: {task_id}")
    log_func(f"导出根目录: {export_root}")
    log_func(f"文件类型: {file_type}")
    log_func(f"总样本数: {len(params_list)}")
    log_func(f"原始起始索引: {start_idx}")
    log_func(f"客户端失败文件数: {len(failed_files)}")
    os.makedirs(export_root, exist_ok=True)
    log_func(f"导出目录已创建/确认: {export_root}")

    # 预检查：统计已存在的文件
    existing_count = 0
    for local_idx in range(len(params_list)):
        original_idx = start_idx + local_idx
        model_path = os.path.join(export_root, f"{task_id}_model_{original_idx}.step")
        if os.path.exists(model_path):
            existing_count += 1
    
    if existing_count > 0:
        log_func(f"检测到 {existing_count} 个已存在的STEP文件")

    detail = []
    
    for local_idx, params in enumerate(params_list):
        original_idx = start_idx + local_idx  # 原始索引
        log_func(f"---------- 样本 {original_idx+1} (本地索引 {local_idx+1}/{len(params_list)}) 开始 ----------")
        log_func(f"参数内容: {params}")
        
        # 生成文件名（使用原始索引）
        filename = f"{task_id}_model_{original_idx}.step"
        model_path = os.path.join(export_root, filename)
        
        # 检查文件是否在客户端失败缓存中
        if filename in failed_files:
            log_func(f"文件 {filename} 在客户端失败缓存中，跳过处理")
            detail.append({
                "idx": original_idx,  # 返回原始索引
                "params": params,
                "status": "fail",
                "model_path": "",
                "error_msg": f"文件 {filename} 在客户端失败缓存中，跳过处理"
            })
            continue
        
        # 检查文件是否已存在
        if os.path.exists(model_path):
            log_func(f"文件已存在，跳过导出: {model_path}")
            detail.append({
                "idx": original_idx,  # 返回原始索引
                "params": params,
                "status": "success",
                "model_path": model_path,
                "error_msg": "文件已存在，跳过导出"
            })
            continue
        
        mark_name = f"sample_{task_id}_{original_idx}"
        log_func(f"创建 Undo Mark: {mark_name}")
        mark = session.SetUndoMark(NXOpen.Session.MarkVisibility.Invisible, mark_name)
        
        try:
            # 修改表达式
            log_func(f"开始修改表达式，共 {len(params)} 个参数")
            for name, value in params.items():
                log_func(f"  查找表达式: {name}")
                expr = work_part.Expressions.FindObject(name)
                if expr is None:
                    raise Exception(f"表达式 '{name}' 不存在")
                unit = expr.Units
                original_rhs = expr.RightHandSide
                log_func(f"  表达式 '{name}' 当前值: {original_rhs}, 单位: {unit if unit else '无量纲'}")
                if unit is None:
                    expr.SetRightHandSide(str(value))
                    log_func(f"  设置新值(无单位): {value}")
                else:
                    work_part.Expressions.EditWithUnits(expr, unit, str(value))
                    log_func(f"  设置新值(带单位): {value} {unit.Name}")
            
            # 更新模型
            # mark_id = session.NewestVisibleUndoMark
            log_func(f"准备更新模型, Undo Mark ID: {mark}")
            session.UpdateManager.DoUpdate(mark)
            log_func(f"模型更新完成")

            # 导出 STEP
            model_path = os.path.join(export_root, f"{task_id}_model_{original_idx}.step")
            log_func(f"开始导出 {file_type.upper()} 文件: {model_path}")
            if file_type.lower() == "step":
                log_func("调用 StepCreator...")
                step_creator = session.DexManager.CreateStepCreator()
                try:
                    step_creator.ExportAs = NXOpen.StepCreator.ExportAsOption.Ap242ED2
                    step_creator.SettingsFile = "F:\\RUANJIAN\\Siemens\\NX2306\\translators\\step242\\ugstep242.def"
                    step_creator.ObjectTypes.Curves = True
                    step_creator.ObjectTypes.Surfaces = True
                    step_creator.ObjectTypes.Solids = True
                    step_creator.ObjectTypes.FacetBodies = True
                    step_creator.ObjectTypes.PmiData = True
                    step_creator.InputFile = work_part.FullPath
                    step_creator.OutputFile = model_path
                    step_creator.FileSaveFlag = False
                    step_creator.LayerMask = "1-256"
                    step_creator.ProcessHoldFlag = True
                    step_creator.Commit()
                    log_func(f"导出成功，文件大小: {os.path.getsize(model_path)} 字节")
                finally:
                    step_creator.Destroy()
            else:
                raise Exception(f"不支持的文件类型: {file_type}")
            # 删除 Undo Mark（成功）
            session.DeleteUndoMark(mark, mark_name)
            log_func(f"已删除 Undo Mark: {mark_name}")
            detail.append({
                "idx": original_idx,  # 返回原始索引
                "params": params, 
                "status": "success",
                "model_path": model_path, 
                "error_msg": ""
            })
            log_func(f"样本 {original_idx} 处理成功 -> {model_path}")
        
        except Exception as e:
            error_msg = str(e)
            log_func(f"!!! 样本 {original_idx} 发生异常: {error_msg}")
            import traceback
            log_func(traceback.format_exc())
            
            try:
                log_func(f"尝试回滚到 Undo Mark: {mark_name}")
                session.UndoToMark(mark)
                log_func(f"回滚完成")
            except Exception as rollback_err:
                log_func(f"回滚失败: {rollback_err}")
            finally:
                session.DeleteUndoMark(mark, mark_name)
                log_func(f"已删除 Undo Mark: {mark_name}")
            detail.append({
                "idx": original_idx,  # 返回原始索引
                "params": params, 
                "status": "fail",
                "model_path": "", 
                "error_msg": error_msg
            })
            log_func(f"样本 {original_idx} 处理失败")
        
        log_func(f"---------- 样本 {original_idx+1} (本地索引 {local_idx+1}/{len(params_list)}) 结束 ----------")
    
    # 汇总
    success_all = all(item['status'] == 'success' for item in detail)
    success_count = sum(1 for d in detail if d['status'] == 'success')
    fail_count = len(detail) - success_count
    log_func(f"========== 任务汇总 ==========")
    log_func(f"总样本数: {len(detail)}")
    log_func(f"成功: {success_count}, 失败: {fail_count}")
    if fail_count > 0:
        failed_indices = [d['idx'] for d in detail if d['status'] == 'fail']
        log_func(f"失败样本索引: {failed_indices}")
    
    return {
        "task_id": task_id,
        "global_status": "success" if success_all else "fail",
        "code": 0 if success_all else 2001,
        "msg": "全部成功" if success_all else f"部分样本导出失败 ({fail_count}/{len(detail)})",
        "detail": detail
    }


if __name__ == "__main__":
    # 从环境变量获取端口参数
    env_port = os.environ.get("NX_PORT", "9999")
    try:
        port = int(env_port)
        print(f"从环境变量读取端口: {port}")
    except ValueError:
        print(f"环境变量端口无效: {env_port}，使用默认端口 9999")
        port = 9999
    
    template = TEMPLATE_PATH
    
    print(f"程序启动")
    print(f"模板部件路径: {template}")
    print(f"监听端口: {port}")
    
    start_nx_server(port=port, template_path=template)