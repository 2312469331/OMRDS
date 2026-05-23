# apis/adaptive_api.py
import pandas as pd
from datetime import datetime
from sampling.adaptive_strategies import generate_new_points_lhs
from nx_integration.nx_client import batch_export_to_nx
from mechanical.simulator import run_batch_simulation
from config import NX_EXPORT_ROOT, ADAPTIVE_POINTS_PER_ITER, LHS_SEED
from utils.logger import setup_logger

logger = setup_logger("adaptive_api")

def run_adaptive_points(existing_results: pd.DataFrame, n_points: int = None,
                        export_root: str = None, n_workers: int = None,
                        strategy: str = 'latin_hypercube') -> pd.DataFrame:
    """
    基于已有结果生成新设计点，导出并仿真，返回新增结果。
    """
    if n_points is None:
        n_points = ADAPTIVE_POINTS_PER_ITER
    if export_root is None:
        export_root = NX_EXPORT_ROOT
    
    # 1. 生成新点
    if strategy == 'latin_hypercube':
        new_params = generate_new_points_lhs(existing_results, n_points, seed=LHS_SEED)
    else:
        raise NotImplementedError(f"策略 {strategy} 未实现")
    
    logger.info(f"生成 {len(new_params)} 个新设计点")
    
    # 2. 导出
    task_id = f"adaptive_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    nx_response = batch_export_to_nx(task_id, export_root, new_params)
    
    success_items = [item for item in nx_response['detail'] if item['status'] == 'success']
    if not success_items:
        raise RuntimeError("加点批次NX导出全部失败")
    
    step_paths = [item['model_path'] for item in success_items]
    valid_params = [item['params'] for item in success_items]
    
    # 3. 仿真
    new_results = run_batch_simulation(step_paths, valid_params, n_workers=n_workers)
    
    # 4. 添加sample_id（基于现有最大id递增）
    max_id = existing_results['sample_id'].max() if not existing_results.empty else -1
    new_results.insert(0, 'sample_id', range(max_id + 1, max_id + 1 + len(new_results)))
    
    return new_results