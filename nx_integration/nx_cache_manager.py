# nx_integration/nx_cache_manager.py
import os
import csv
from pathlib import Path
from typing import Set, Dict, List
from utils.logger import setup_logger

logger = setup_logger("nx_cache_manager")

class NXFailureCache:
    """NX失败缓存管理器（客户端）"""
    
    def __init__(self, cache_dir: str = None):
        """
        初始化缓存管理器
        
        Args:
            cache_dir: 缓存目录，默认为 nx_integration/cache
        """
        if cache_dir is None:
            cache_dir = os.path.join(os.path.dirname(__file__), "cache")
        
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.cache_file = self.cache_dir / "nx_failures.csv"
        self._cache = self._load_cache()
        
        logger.info(f"失败缓存管理器初始化完成，缓存文件: {self.cache_file}")
        logger.info(f"已加载 {len(self._cache)} 个失败缓存项")
    
    def _load_cache(self) -> Set[str]:
        """加载失败缓存"""
        cache = set()
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    for row in reader:
                        if row:
                            cache.add(row[0])
                logger.info(f"已加载 {len(cache)} 个失败缓存项")
            except Exception as e:
                logger.error(f"加载失败缓存失败: {e}")
        return cache
    
    def _save_cache(self):
        """保存失败缓存"""
        try:
            with open(self.cache_file, 'w', encoding='utf-8', newline='') as f:
                writer = csv.writer(f)
                for filename in self._cache:
                    writer.writerow([filename])
            logger.info(f"已保存 {len(self._cache)} 个失败缓存项")
        except Exception as e:
            logger.error(f"保存失败缓存失败: {e}")
    
    def is_failed(self, filename: str) -> bool:
        """检查文件是否在失败缓存中"""
        return filename in self._cache
    
    def add_failure(self, filename: str):
        """添加失败文件到缓存"""
        if filename not in self._cache:
            self._cache.add(filename)
            self._save_cache()
            logger.info(f"已添加失败缓存: {filename}")
    
    def remove_failure(self, filename: str):
        """从失败缓存中移除文件"""
        if filename in self._cache:
            self._cache.remove(filename)
            self._save_cache()
            logger.info(f"已移除失败缓存: {filename}")
    
    def clear_cache(self):
        """清空失败缓存"""
        self._cache.clear()
        self._save_cache()
        logger.info("已清空失败缓存")
    
    def get_failed_files(self) -> Set[str]:
        """获取所有失败文件"""
        return self._cache.copy()
    
    def filter_existing_params(self, params_list: List[Dict], task_id: str, 
                              export_root: str) -> tuple[List[Dict], List[int]]:
        """
        过滤掉已存在的文件（但保持原始索引）
        
        Args:
            params_list: 参数列表
            task_id: 任务ID
            export_root: 导出根目录
            
        Returns:
            (需要处理的参数列表, 对应的原始索引列表)
        """
        needed_params = []
        needed_indices = []
        
        for idx, params in enumerate(params_list):
            filename = f"{task_id}_model_{idx}.step"
            model_path = os.path.join(export_root, filename)
            
            # 检查文件是否已存在
            if os.path.exists(model_path):
                logger.info(f"文件已存在，跳过: {filename} (索引 {idx})")
                continue
            
            # 检查是否在失败缓存中（仍然需要处理，因为可能重试）
            if self.is_failed(filename):
                logger.info(f"文件在失败缓存中，但仍需处理: {filename} (索引 {idx})")
            
            needed_params.append(params)
            needed_indices.append(idx)
        
        return needed_params, needed_indices
    
    def update_failures_from_response(self, response: Dict):
        """
        从服务端响应更新失败缓存
        
        Args:
            response: 服务端响应
        """
        if 'detail' not in response:
            return
        
        for item in response['detail']:
            if item['status'] == 'fail':
                model_path = item.get('model_path', '')
                if model_path:
                    filename = os.path.basename(model_path)
                    self.add_failure(filename)
                    logger.info(f"从响应更新失败缓存: {filename}")

# 全局缓存管理器实例
_global_cache = None

def get_failure_cache() -> NXFailureCache:
    """获取全局失败缓存管理器"""
    global _global_cache
    if _global_cache is None:
        _global_cache = NXFailureCache()
    return _global_cache