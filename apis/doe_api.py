# apis/doe_api.py
import pandas as pd
from datetime import datetime
from sampling.lhs_sampler import generate_lhs_samples, params_list_from_df
from nx_integration.nx_client import batch_export_to_nx
from nx_integration.nx_client_async import batch_export_to_nx_async
from mechanical.simulator import run_batch_simulation
from config import NX_EXPORT_ROOT, DOE_SAMPLES, LHS_SEED, DESIGN_POINTS_CSV
from utils.logger import setup_logger
import time
import asyncio
logger = setup_logger("doe_api")
from pathlib import Path

async def run_doe_batch_async(n_samples: int = None, export_root: str = None, n_workers: int = None, enable_discovery=None, discovery_hidden=None) -> pd.DataFrame:
    """
    执行完整的DOE流程：LHS采样 -> NX批量导出 -> Mechanical批量仿真
    返回包含结果的DataFrame。
    
    Args:
        n_samples: 采样数量
        export_root: 导出根目录
        n_workers: 并行工作数
        enable_discovery: 是否启用 Discovery 体积计算
                          None: 使用 config.py 中的 DISCOVERY_ENABLED
                          True: 强制启用
                          False: 强制禁用
        discovery_hidden: Discovery 窗口显示模式
                          None: 使用 config.py 中的 DISCOVERY_HIDDEN
                          False: 显示窗口
                          True: 隐藏窗口后台运行
    """
#     simulate_pareto_csv(
#     csv_path=r"F:\code\solid\biye\OMRDS\src\system2\src\test\best_samples.csv",
#     export_root=r"F:\code\solid\biye\OMRDS\src\system2\output\nx_export",
#     n_workers=4,
# )
    if n_samples is None:
        n_samples = DOE_SAMPLES
    if export_root is None:
        export_root = NX_EXPORT_ROOT
    
    # 1. 检查设计点文件是否存在
    design_points_file = DESIGN_POINTS_CSV
    file_exists = design_points_file.exists() and design_points_file.stat().st_size > 0
    
    if file_exists:
        # 先读取文件检查是否有task_id
        temp_df = pd.read_csv(design_points_file)
        existing_task_id = temp_df['task_id'].iloc[0] if 'task_id' in temp_df.columns and len(temp_df) > 0 else None
        
        if existing_task_id:
            user_input = input(f"检测到上次任务 task_id: {existing_task_id} 已存在，是否重新生成并覆盖？(y/N): ")
        else:
            user_input = input(f"设计点文件 {design_points_file} 已存在，是否重新生成并覆盖？(y/N): ")
        
        if user_input.strip().lower() == '21312':
            # 用户选择覆盖，重新生成采样点
            logger.info("用户选择重新生成设计点")
            samples_df = generate_lhs_samples(n_samples, seed=LHS_SEED)
            samples_df.to_csv(design_points_file, index=False)
            logger.info(f"新设计点已保存到 {design_points_file}")
        else:
            # 用户选择不覆盖，从CSV读取
            logger.info("用户选择使用已有设计点，从CSV读取")
            samples_df = temp_df
            logger.info(f"已从 {design_points_file} 读取 {len(samples_df)} 个设计点")
    else:
        # 文件不存在，生成新的采样点并保存
        samples_df = generate_lhs_samples(n_samples, seed=LHS_SEED)
        samples_df.to_csv(design_points_file, index=False)
        logger.info(f"新设计点已保存到 {design_points_file}")
    
    # 2. 从samples_df生成params_list（不需要单独保存，可随时从CSV重新生成）
    params_list = params_list_from_df(samples_df)
    logger.info(f"已从设计点生成 {len(params_list)} 个参数列表")
    
    # 3. 获取task_id
    # 如果从CSV读取且包含task_id列，则使用上次的task_id
    task_id = None
    if 'task_id' in samples_df.columns:
        task_id = samples_df['task_id'].iloc[0]
        logger.info(f"使用上次的 task_id: {task_id}")
    
    if not task_id:
        # 生成新的task_id
        task_id = f"doe_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        # 添加task_id到samples_df并保存
        samples_df['task_id'] = task_id
        samples_df.to_csv(design_points_file, index=False)
        logger.info(f"生成新的 task_id: {task_id}")
    
    # 4. 调用NX批量导出（异步）
    nx_response = await batch_export_to_nx_async(task_id, export_root, params_list, max_workers=n_workers)
    
    # 5. 筛选成功项
    success_items = [item for item in nx_response['detail'] if item['status'] == 'success']
    if not success_items:
        raise RuntimeError("NX导出全部失败，无法继续仿真")
    logger.info(f"NX导出成功 {len(success_items)} / {len(params_list)}")
    
    step_paths = [item['model_path'] for item in success_items]
    valid_params = [item['params'] for item in success_items]
    # 6. 仿真
    results_df = run_batch_simulation(step_paths, valid_params, n_workers=n_workers, enable_discovery=enable_discovery, discovery_hidden=discovery_hidden)
    
    # 7. 添加sample_id（根据原始顺序，需要映射）
    # 简单做法：根据params匹配原始samples_df中的sample_id
    # 因为success_items顺序与params_list一致，而samples_df的顺序也一致
    # 所以我们可以直接按成功项的顺序赋予sample_id
    sample_ids = []
    for item in success_items:
        # 查找原始df中的sample_id（通过比较字典）
        # 转化为Series便于比较，这里简单线性查找（数据量小）
        for _, row in samples_df.iterrows():
            match = True
            for k in valid_params[0].keys():
                if row[k] != item['params'][k]:
                    match = False
                    break
            if match:
                sample_ids.append(row['sample_id'])
                break
    
    # 如果已经存在 sample_id 列，先删除再插入
    if 'sample_id' in results_df.columns:
        results_df = results_df.drop('sample_id', axis=1)
    results_df.insert(0, 'sample_id', sample_ids)
    
    # 8. 保存仿真结果
    results_file = DESIGN_POINTS_CSV.parent / "results_doe.csv"
    results_df.to_csv(results_file, index=False)
    logger.info(f"仿真结果已保存到 {results_file}")
    
    return results_df


def run_doe_batch(n_samples: int = None, export_root: str = None, n_workers: int = None, enable_discovery=None, discovery_hidden=None) -> pd.DataFrame:
    """同步版本的 run_doe_batch（包装异步版本）
    
    Args:
        n_samples: 采样数量
        export_root: 导出根目录
        n_workers: 并行工作数
        enable_discovery: 是否启用 Discovery 体积计算
                          None: 使用 config.py 中的 DISCOVERY_ENABLED
                          True: 强制启用
                          False: 强制禁用
        discovery_hidden: Discovery 窗口显示模式
                          None: 使用 config.py 中的 DISCOVERY_HIDDEN
                          False: 显示窗口
                          True: 隐藏窗口后台运行
    """
    return asyncio.run(run_doe_batch_async(n_samples, export_root, n_workers, enable_discovery, discovery_hidden))


# apis/doe_api.py 中添加
async def simulate_custom_params_async(params_list, export_root, n_workers=None, iteration_label=None, csv_path=None, enable_discovery=None, discovery_hidden=None):
    """迭代加点专用仿真函数，使用固定的 task_id 以保证缓存命中
    
    Args:
        params_list: 参数列表
        export_root: 导出根目录
        n_workers: 并行工作数
        iteration_label: 迭代标签
        csv_path: CSV文件路径，用于读取已有的 task_id 并与 iteration_label 结合
        enable_discovery: 是否启用 Discovery 体积计算
                          None: 使用 config.py 中的 DISCOVERY_ENABLED
                          True: 强制启用
                          False: 强制禁用
        discovery_hidden: Discovery 窗口显示模式
                          None: 使用 config.py 中的 DISCOVERY_HIDDEN
                          False: 显示窗口
                          True: 隐藏窗口后台运行
    """
    # 从CSV读取task_id（如果提供了csv_path）
    csv_task_id = None
    if csv_path is not None:
        import pandas as pd
        df = pd.read_csv(csv_path)
        if 'task_id' in df.columns:
            # 获取第一个非空的task_id
            csv_task_id = df['task_id'].dropna().unique()[0] if len(df['task_id'].dropna()) > 0 else None
    
    # 生成task_id：优先使用CSV中的task_id与iteration_label结合
    if csv_task_id is not None and iteration_label is not None:
        task_id = f"{csv_task_id}_iter_{iteration_label}"
    elif iteration_label is not None:
        task_id = f"saea_iter_{iteration_label}"
    elif csv_task_id is not None:
        task_id = csv_task_id
    else:
        from datetime import datetime
        task_id = f"iter_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    nx_response = await batch_export_to_nx_async(task_id, export_root, params_list, max_workers=n_workers)
    success_items = [item for item in nx_response['detail'] if item['status'] == 'success']
    if not success_items:
        raise RuntimeError("迭代导出全部失败，无法继续")
    
    step_paths = [item['model_path'] for item in success_items]
    valid_params = [item['params'] for item in success_items]
    results_df = run_batch_simulation(step_paths, valid_params, n_workers=n_workers, enable_discovery=enable_discovery, discovery_hidden=discovery_hidden)
    results_df.insert(0, 'sample_id', [f"{task_id}_{i}" for i in range(len(results_df))])
    return results_df


def simulate_custom_params(params_list, export_root, n_workers=None, iteration_label=None, csv_path=None, enable_discovery=None, discovery_hidden=None):
    """同步版本的 simulate_custom_params（包装异步版本）
    
    Args:
        params_list: 参数列表
        export_root: 导出根目录
        n_workers: 并行工作数
        iteration_label: 迭代标签
        csv_path: CSV文件路径，用于读取已有的 task_id 并与 iteration_label 结合
        enable_discovery: 是否启用 Discovery 体积计算
        discovery_hidden: Discovery 窗口显示模式
    """
    return asyncio.run(simulate_custom_params_async(params_list, export_root, n_workers, iteration_label, csv_path, enable_discovery, discovery_hidden))


async def simulate_pareto_csv_async(csv_path: str, export_root: str, n_workers: int = None, enable_discovery=None, discovery_hidden=None) -> pd.DataFrame:
    """读取Pareto前沿CSV → NX导出 → 仿真 → 返回结果
    
    Args:
        csv_path: CSV文件路径
        export_root: 导出根目录
        n_workers: 并行工作数
        enable_discovery: 是否启用 Discovery 体积计算
                          None: 使用 config.py 中的 DISCOVERY_ENABLED
                          True: 强制启用
                          False: 强制禁用
        discovery_hidden: Discovery 窗口显示模式
                          None: 使用 config.py 中的 DISCOVERY_HIDDEN
                          False: 显示窗口
                          True: 隐藏窗口后台运行
    """
    from datetime import datetime
    from apis.doe_api import batch_export_to_nx, run_batch_simulation
    from config import DESIGN_VARS

    # 1. 读取CSV
    df = pd.read_csv(csv_path)
    var_names = list(DESIGN_VARS.keys())

    # 2. CSV列名模糊匹配
    col_map = {}
    for v in var_names:
        for c in df.columns:
            if v in c or c in v:
                col_map[v] = c
                break
    missing = [v for v in var_names if v not in col_map]
    if missing:
        raise ValueError(f"CSV中找不到列: {missing}\n实际列名: {list(df.columns)}")

    # 3. 生成params_list
    params_list = []
    for _, row in df.iterrows():
        params = {v: float(row[col_map[v]]) for v in var_names}
        params_list.append(params)
    logger.info(f"从 {csv_path} 读取 {len(params_list)} 个Pareto设计点")

    # 4. NX批量导出（异步）
    task_id = f"pareto_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    nx_response = await batch_export_to_nx_async(task_id, export_root, params_list, max_workers=n_workers,batch_size=3)

    # 5. 筛选成功项
    success_items = [item for item in nx_response['detail'] if item['status'] == 'success']
    if not success_items:
        raise RuntimeError("NX导出全部失败，无法继续仿真")
    logger.info(f"NX导出成功 {len(success_items)} / {len(params_list)}")

    step_paths = [item['model_path'] for item in success_items]
    valid_params = [item['params'] for item in success_items]

    # 6. 仿真
    results_df = run_batch_simulation(step_paths, valid_params, n_workers=n_workers, enable_discovery=enable_discovery, discovery_hidden=discovery_hidden)

    # 7. 添加sample_id
    results_df.insert(0, 'sample_id', [f"{task_id}_{i}" for i in range(len(results_df))])

    # 8. 保存
    results_file = Path(csv_path).parent / "results_pareto.csv"
    results_df.to_csv(results_file, index=False, encoding="utf-8-sig")
    logger.info(f"Pareto仿真结果已保存到 {results_file}")

    return results_df