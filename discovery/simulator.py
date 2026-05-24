import os
import json
import threading
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
from ansys.geometry.core import launch_modeler_with_discovery
from config import DISCOVERY_WORKERS, DISCOVERY_TRANSPORT_MODE, DISCOVERY_HIDDEN
from utils.logger import setup_logger

logger = setup_logger("discovery")

# Discovery 脚本模板
DISCOVERY_VOLUME_SCRIPT = """
# 重置项目
File.ResetProject()

# 打开文档
File.Open(r"{step_path}")

# 定义目标颜色
SEAL_RGB = (246, 160, 104)   # 封口面
BOTTOM_RGB = (255, 102, 0)   # 底面

seal_face = None
bottom_face = None

root = GetRootPart()
if root is None:
    raise Exception("未获取到根部件，请确保STEP文件已正确打开。")

face_list = []
for body in root.GetAllBodies():
    for face in body.Faces:
        if hasattr(face, 'GetColor'):
            color = face.GetColor(None)
            if color is not None:
                rgb = (color.R, color.G, color.B)
                face_list.append(face)
                if rgb == SEAL_RGB:
                    seal_face = face
                elif rgb == BOTTOM_RGB:
                    bottom_face = face
        else:
            try:
                color = face.Parent.GetColor(None)
                if color is not None:
                    rgb = (color.R, color.G, color.B)
                    face_list.append(face)
                    if rgb == SEAL_RGB:
                        seal_face = face
                    elif rgb == BOTTOM_RGB:
                        bottom_face = face
            except:
                pass
    if seal_face and bottom_face:
        break

# 体积提取
if seal_face is None or bottom_face is None:
    raise Exception("错误：未找到封口面或底面，请检查颜色RGB值是否正确。")

selection = Selection.Create([seal_face])
secondarySelection = Selection.Create([bottom_face])

options = VolumeExtractOptions()
options.SeedPoint = bottom_face.EvalProportion(0.499961270959474, 0.499932698055412)
result_extract = VolumeExtract.Create(selection, secondarySelection, options)

if result_extract.Success and result_extract.CreatedVolumes:
    vol = result_extract.CreatedVolumes[0]
    volume_m3 = vol.Shape.Volume
    volume_mm3 = volume_m3 * 1e9
    result = {{"volume_mm3": volume_mm3, "success": True}}
else:
    raise Exception("容积提取失败，请检查封口面和底面是否构成封闭腔体。")
"""

# 全局变量
_pool = None
_pool_size = 0
_pool_lock = threading.Lock()


class DiscoveryPool:
    """Discovery 实例池，支持并行执行多个任务"""
    
    def __init__(self, n_workers: int = 2, transport_mode: str = "insecure", hidden: bool = None):
        self.n_workers = n_workers
        self.transport_mode = transport_mode
        self.hidden = hidden if hidden is not None else DISCOVERY_HIDDEN
        self.instances = []
        self._lock = threading.Lock()
        self._initialize()
    
    def _initialize(self):
        """初始化 Discovery 实例"""
        logger.info(f"正在启动 {self.n_workers} 个 Discovery 实例（hidden={self.hidden}）...")
        for i in range(self.n_workers):
            try:
                modeler = launch_modeler_with_discovery(
                    transport_mode=self.transport_mode,
                    hidden=self.hidden
                )
                self.instances.append(modeler)
                logger.info(f"Discovery 实例 {i+1}/{self.n_workers} 启动成功")
            except Exception as e:
                logger.error(f"Discovery 实例 {i+1}/{self.n_workers} 启动失败: {e}")
                raise
        
        logger.info(f"Discovery 池初始化完成，共 {len(self.instances)} 个实例")
    
    def __getitem__(self, index):
        """获取指定索引的实例"""
        return self.instances[index]
    
    def __len__(self):
        """返回实例数量"""
        return len(self.instances)
    
    def map(self, func, tasks, progress_bar=False, wait=True):
        """并行执行任务"""
        results = []
        with ThreadPoolExecutor(max_workers=self.n_workers) as executor:
            futures = {}
            for i, task in enumerate(tasks):
                instance_idx = i % self.n_workers
                future = executor.submit(func, self.instances[instance_idx], task)
                futures[future] = i
                
                if progress_bar:
                    logger.info(f"任务 {i+1}/{len(tasks)} 已提交")
            
            if wait:
                for future in as_completed(futures):
                    task_idx = futures[future]
                    try:
                        result = future.result()
                        results.append(result)
                        if progress_bar:
                            logger.info(f"任务 {task_idx+1}/{len(tasks)} 完成")
                    except Exception as e:
                        logger.error(f"任务 {task_idx+1} 执行失败: {e}")
                        results.append({"success": False, "error": str(e)})
        
        return results
    
    def close(self):
        """关闭所有实例"""
        with self._lock:
            logger.info("正在关闭 Discovery 实例池...")
            for i, modeler in enumerate(self.instances):
                try:
                    modeler.close()
                    logger.info(f"Discovery 实例 {i+1} 已关闭")
                except Exception as e:
                    logger.error(f"关闭 Discovery 实例 {i+1} 时出错: {e}")
            self.instances.clear()
            logger.info("Discovery 实例池已关闭")


def init_pool(n_workers=None, hidden=None):
    """
    初始化 Discovery 实例池（全局单例）
    
    Args:
        n_workers: 并行实例数，默认使用配置中的值
        hidden: 窗口显示模式，None=使用配置，False=显示窗口，True=隐藏窗口
    """
    global _pool, _pool_size
    worker_num = n_workers or DISCOVERY_WORKERS
    
    with _pool_lock:
        if _pool is not None and _pool_size == worker_num:
            logger.info("Discovery 池已初始化，直接返回")
            return
        
        shutdown_pool()
        
        logger.info(f"初始化 Discovery 池，{worker_num} 个实例（hidden={hidden if hidden is not None else DISCOVERY_HIDDEN}）...")
        _pool = DiscoveryPool(worker_num, transport_mode=DISCOVERY_TRANSPORT_MODE, hidden=hidden)
        _pool_size = worker_num
        logger.info(f"Discovery 池初始化完成")


def shutdown_pool():
    """关闭 Discovery 实例池"""
    global _pool, _pool_size
    if _pool is not None:
        _pool.close()
        _pool = None
        _pool_size = 0
        logger.info("Discovery 池已关闭")


def _run_volume_calculation(modeler, step_path: str) -> Dict[str, Any]:
    """
    在指定的 Discovery 实例上执行体积计算
    
    Args:
        modeler: Discovery 实例
        step_path: STEP 文件路径
    
    Returns:
        包含体积和状态信息的字典
    """
    step_path_abs = os.path.abspath(step_path).replace("\\", "\\\\")
    script = DISCOVERY_VOLUME_SCRIPT.format(step_path=step_path_abs)
    
    script_dir = os.path.dirname(step_path) if step_path else os.getcwd()
    script_path = os.path.join(script_dir, f"_temp_volume_script_{os.getpid()}_{threading.get_ident()}.py")
    
    try:
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(script)
        
        output_dict, _ = modeler.run_discovery_script_file(script_path)
        volume_mm3 = float(output_dict["volume_mm3"])
        return {
            "step_path": step_path,
            "volume_mm3": volume_mm3,
            "success": True
        }
    except Exception as e:
        logger.error(f"体积计算失败: {step_path} - {e}")
        return {
            "step_path": step_path,
            "success": False,
            "error": str(e)
        }
    finally:
        if os.path.exists(script_path):
            os.remove(script_path)


def run_batch_volume_calculation(step_paths: List[str], n_workers: int = None, hidden: bool = None) -> List[Dict[str, Any]]:
    """
    批量执行体积计算，支持并行
    
    Args:
        step_paths: STEP 文件路径列表
        n_workers: 并行工作数，默认使用配置中的值
        hidden: 窗口显示模式，None=使用配置，False=显示窗口，True=隐藏窗口
    
    Returns:
        结果列表
    """
    if _pool is None:
        init_pool(n_workers, hidden)
    
    logger.info(f"开始批量体积计算，共 {len(step_paths)} 个文件，使用 {_pool_size} 个实例（hidden={_pool.hidden}）...")
    import time
    start_time = time.time()
    
    results = _pool.map(_run_volume_calculation, step_paths, progress_bar=True, wait=True)
    
    end_time = time.time()
    total_time = end_time - start_time
    success_count = sum(1 for r in results if r.get("success"))
    fail_count = len(results) - success_count
    
    logger.info(f"批量计算完成，总耗时 {total_time:.1f}s，成功 {success_count} 个，失败 {fail_count} 个")
    
    return results