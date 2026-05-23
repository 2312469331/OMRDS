# nx_integration/nx_client.py
import socket
import json
import subprocess
import os
from typing import List, Dict
from config import NX_HOST, NX_PORT
from utils.logger import setup_logger
import time

logger = setup_logger("nx_client")

RETRY_INTERVAL = 5  # 重试间隔（秒）
CONNECT_TIMEOUT = 30  # 连接超时（秒）
RECV_TIMEOUT = 3600  # 接收超时（1小时，NX批量导出可能需要很长时间）
NX_SERVICE_BAT = os.path.join(os.path.dirname(__file__), "start_nx_service.bat")

def batch_export_to_nx(task_id: str, export_root: str, params_list: List[Dict],
                       file_type: str = "step") -> Dict:
    request = {
        "type": "batch_doe",
        "task_id": task_id,
        "export_root": export_root,
        "file_type": file_type,
        "params_list": params_list
    }
    
    attempt = 0
    logger.info(f"开始尝试连接NX服务，目标: {NX_HOST}:{NX_PORT}")
    
    while True:
        attempt += 1
        sock = None
        
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            
            # 设置连接超时（短一些，快速检测是否可达）
            sock.settimeout(CONNECT_TIMEOUT)
            logger.info(f"[{attempt}] 连接NX服务...")
            sock.connect((NX_HOST, NX_PORT))
            logger.info(f"[{attempt}] NX服务连接成功")
            
            # 连接成功后，移除超时限制，无限等待NX响应（连接不断开）
            sock.settimeout(360000)  # None表示无限等待
            
            logger.info(f"[{attempt}] 发送请求数据...")
            # 使用 ensure_ascii=False 确保中文字符正确编码
            request_json = json.dumps(request, ensure_ascii=False)
            request_bytes = request_json.encode('utf-8')
            sock.sendall(request_bytes)
            logger.info(f"[{attempt}] 请求发送成功，数据大小: {len(request_bytes)} 字节")
            
            # 关闭写端，告诉服务端数据发送完毕
            sock.shutdown(socket.SHUT_WR)
            logger.info(f"[{attempt}] 写端已关闭，等待响应...")
            
            response_data = b""
            while True:
                chunk = sock.recv(8192)
                if not chunk:
                    logger.info(f"[{attempt}] 响应接收完成，总大小: {len(response_data)} 字节")
                    break
                response_data += chunk
                logger.debug(f"[{attempt}] 已接收 {len(response_data)} 字节")
            
            response = json.loads(response_data.decode('utf-8'))
            
            # 记录详细响应信息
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
            
            return response
            
        except ConnectionRefusedError:
            logger.warning(f"[{attempt}] NX服务未启动或端口未开放")
            if attempt == 1 and os.path.exists(NX_SERVICE_BAT):
                logger.info(f"[{attempt}] 尝试自动启动NX服务: {NX_SERVICE_BAT}")
                try:
                    subprocess.Popen([NX_SERVICE_BAT], creationflags=subprocess.CREATE_NEW_CONSOLE)
                    logger.info(f"[{attempt}] NX服务启动脚本已执行，等待10秒让服务初始化...")
                    time.sleep(10)  # 给NX服务一些启动时间
                    continue
                except Exception as e:
                    logger.error(f"[{attempt}] 启动NX服务失败: {e}")
            logger.warning(f"[{attempt}] {RETRY_INTERVAL}秒后重试...")
            time.sleep(RETRY_INTERVAL)
        except socket.timeout:
            logger.warning(f"[{attempt}] NX服务响应超时，{RETRY_INTERVAL}秒后重试...")
            time.sleep(RETRY_INTERVAL)
        except json.JSONDecodeError:
            logger.warning(f"[{attempt}] 响应数据格式错误，{RETRY_INTERVAL}秒后重试...")
            time.sleep(RETRY_INTERVAL)
        except Exception as e:
            logger.warning(f"[{attempt}] NX通信失败: {e}，{RETRY_INTERVAL}秒后重试...")
            time.sleep(RETRY_INTERVAL)
        finally:
            if sock:
                try:
                    sock.close()
                except:
                    pass