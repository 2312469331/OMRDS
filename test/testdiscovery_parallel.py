import os
import json
import sys
import threading
import queue
import time
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
from ansys.geometry.core import launch_modeler_with_discovery

# Discovery 池配置
DISCOVERY_WORKERS = 2  # 默认2个实例
DISCOVERY_TRANSPORT_MODE = "insecure"

# 全局变量
_pool = None
_pool_size = 0
_task_queue = None
_result_queue = None
_workers = []
_is_running = False


class DiscoveryPool:
    """Discovery 实例池，支持并行执行多个任务"""
    
    def __init__(self, n_workers: int = 2, transport_mode: str = "insecure"):
        self.n_workers = n_workers
        self.transport_mode = transport_mode
        self.instances = []
        self._lock = threading.Lock()
        self._initialize()
    
    def _initialize(self):
        """初始化 Discovery 实例"""
        print(f"正在启动 {self.n_workers} 个 Discovery 实例...")
        for i in range(self.n_workers):
            try:
                modeler = launch_modeler_with_discovery(transport_mode=self.transport_mode)
                self.instances.append(modeler)
                print(f"Discovery 实例 {i+1}/{self.n_workers} 启动成功")
            except Exception as e:
                print(f"Discovery 实例 {i+1}/{self.n_workers} 启动失败: {e}")
                raise
        
        print(f"Discovery 池初始化完成，共 {len(self.instances)} 个实例")
    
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
                    print(f"任务 {i+1}/{len(tasks)} 已提交")
            
            if wait:
                for future in as_completed(futures):
                    task_idx = futures[future]
                    try:
                        result = future.result()
                        results.append(result)
                        if progress_bar:
                            print(f"任务 {task_idx+1}/{len(tasks)} 完成")
                    except Exception as e:
                        print(f"任务 {task_idx+1} 执行失败: {e}")
                        results.append({"success": False, "error": str(e)})
        
        return results
    
    def close(self):
        """关闭所有实例"""
        print("正在关闭 Discovery 实例池...")
        for i, modeler in enumerate(self.instances):
            try:
                modeler.close()
                print(f"Discovery 实例 {i+1} 已关闭")
            except Exception as e:
                print(f"关闭 Discovery 实例 {i+1} 时出错: {e}")
        self.instances.clear()
        print("Discovery 实例池已关闭")


def init_pool(n_workers=None):
    """初始化 Discovery 实例池（全局单例）"""
    global _pool, _pool_size
    worker_num = n_workers or DISCOVERY_WORKERS
    
    if _pool is not None and _pool_size == worker_num:
        print("Discovery 池已初始化，直接返回")
        return
    
    shutdown_pool()
    
    print(f"初始化 Discovery 池，{worker_num} 个实例...")
    _pool = DiscoveryPool(worker_num, transport_mode=DISCOVERY_TRANSPORT_MODE)
    _pool_size = worker_num
    print(f"Discovery 池初始化完成")


def shutdown_pool():
    """关闭 Discovery 实例池"""
    global _pool, _pool_size
    if _pool is not None:
        _pool.close()
        _pool = None
        _pool_size = 0
        print("Discovery 池已关闭")


def run_volume_calculation_on_instance(modeler, step_file_path: str) -> Dict[str, Any]:
    """
    在指定的 Discovery 实例上执行体积计算
    
    Args:
        modeler: Discovery 实例
        step_file_path: STEP 文件路径
    
    Returns:
        包含体积和状态信息的字典
    """
    discovery_code = f"""
# 重置项目
File.ResetProject()

# 打开文档
File.Open(r"{step_file_path}")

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
    
    script_dir = os.path.dirname(step_file_path) if step_file_path else os.getcwd()
    script_path = os.path.join(script_dir, f"_temp_volume_script_{os.getpid()}_{threading.get_ident()}.py")
    
    try:
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(discovery_code)
        
        output_dict, _ = modeler.run_discovery_script_file(script_path)
        volume_mm3 = float(output_dict["volume_mm3"])
        return {
            "step_file_path": step_file_path,
            "volume_mm3": volume_mm3,
            "success": True
        }
    except Exception as e:
        return {
            "step_file_path": step_file_path,
            "success": False,
            "error": str(e)
        }
    finally:
        if os.path.exists(script_path):
            os.remove(script_path)


def run_batch_volume_calculation(step_file_paths: List[str], n_workers: int = None) -> List[Dict[str, Any]]:
    """
    批量执行体积计算，支持并行
    
    Args:
        step_file_paths: STEP 文件路径列表
        n_workers: 并行工作数，默认2
    
    Returns:
        结果列表
    """
    if _pool is None:
        init_pool(n_workers)
    
    print(f"开始批量体积计算，共 {len(step_file_paths)} 个文件，使用 {_pool_size} 个实例...")
    start_time = time.time()
    
    results = _pool.map(run_volume_calculation_on_instance, step_file_paths, progress_bar=True, wait=True)
    
    end_time = time.time()
    total_time = end_time - start_time
    success_count = sum(1 for r in results if r.get("success"))
    fail_count = len(results) - success_count
    
    print(f"批量计算完成，总耗时 {total_time:.1f}s，成功 {success_count} 个，失败 {fail_count} 个")
    
    return results


if __name__ == "__main__":
    # 测试代码：同时开两个modeler执行不同的任务
    print("=== 测试 Discovery 并行执行 ===")
    
    # 初始化池（2个实例）
    init_pool(n_workers=2)
    
    # 准备测试任务
    test_files = [
        r"F:\code\solid\biye\OMRDS\model\drawer_stiffened7加强筋修复bug测试.stp",
        r"F:\code\solid\biye\OMRDS\model\drawer_stiffened7加强筋修复bug测试.stp"  # 用同一个文件测试
    ]
    
    # 批量执行
    results = run_batch_volume_calculation(test_files)
    
    # 打印结果
    print("\n=== 执行结果 ===")
    for i, result in enumerate(results):
        if result["success"]:
            print(f"任务 {i+1}: {result['step_file_path']}")
            print(f"  体积: {result['volume_mm3']:.2f} mm³")
        else:
            print(f"任务 {i+1}: {result['step_file_path']}")
            print(f"  失败: {result.get('error', '未知错误')}")
    
    # 关闭池
    shutdown_pool()
    print("\n测试完成！")