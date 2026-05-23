import pandas as pd
import numpy as np
from mechanical.simulator import run_batch_simulation, init_pool, shutdown_pool
from nx_integration.nx_client import batch_export_to_nx
from surrogate_training import SurrogateModel
from saea_optimizer import nsga2_optimize, select_new_points
from config import RESULT_CSV, NX_EXPORT_ROOT

def saea_loop(initial_df, max_iter=10, n_select=10, n_workers=4):
    """
    initial_df: 包含设计变量和目标列的数据框 (如 all_results)
    """
    design_vars = [col for col in initial_df.columns if col not in ['sample_id','step_path',
                     'mass_kg','max_deform_value','max_deform_unit','max_stress_value',
                     'max_stress_unit','max_strain_value','max_strain_unit']]
    objective_vars = ['mass_kg', 'max_deform_value', 'max_stress_value']  # 可调整

    bounds = np.array([[initial_df[var].min(), initial_df[var].max()] for var in design_vars])

    all_data = initial_df.copy()
    history = []

    for iteration in range(max_iter):
        print(f"\n===== Iteration {iteration+1}/{max_iter} =====")
        # 1. 训练代理模型
        X_train = all_data[design_vars].values
        y_train = all_data[objective_vars].values
        model = SurrogateModel()
        model.fit(X_train, y_train, target_names=objective_vars)

        # 评估并输出指标
        metrics = model.cross_validate(X_train, y_train)
        print(f"Cross-validation R²: {metrics}")

        # 2. 多目标优化
        X_pareto, F_pareto = nsga2_optimize(model, bounds, pop_size=100, n_gen=100)
        # 3. 选择新点（10个）
        new_X = select_new_points(X_pareto, F_pareto, n_select=n_select)

        # 去重：与已有设计比较（欧氏距离）
        existing_X = all_data[design_vars].values
        unique_indices = []
        for i, x in enumerate(new_X):
            dists = np.linalg.norm(existing_X - x, axis=1)
            if np.min(dists) > 0.01:  # 距离阈值
                unique_indices.append(i)
        new_X = new_X[unique_indices]

        if len(new_X) == 0:
            print("所有候选点与已有数据重复，停止迭代")
            break

        # 4. 将新点转换为参数字典并导出/仿真
        params_list = []
        for x in new_X:
            params_list.append({var: float(x[i]) for i, var in enumerate(design_vars)})

        task_id = f"iter_{iteration+1}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}"
        nx_response = batch_export_to_nx(task_id, NX_EXPORT_ROOT, params_list)
        success_items = [item for item in nx_response['detail'] if item['status'] == 'success']
        step_paths = [item['model_path'] for item in success_items]
        valid_params = [item['params'] for item in success_items]

        if len(step_paths) == 0:
            print("NX导出失败，无法继续")
            continue

        # 调用仿真（带缓存）
        new_results = run_batch_simulation(step_paths, valid_params, n_workers=n_workers)
        # 添加 sample_id 标识（可按需）
        new_results['sample_id'] = [f"iter{iteration+1}_{i}" for i in range(len(new_results))]

        # 5. 合并数据
        all_data = pd.concat([all_data, new_results], ignore_index=True)
        all_data.to_csv(RESULT_CSV, index=False)  # 实时存储

        # 6. 记录历史（Pareto前沿信息、超体积等）
        history.append({
            'iteration': iteration+1,
            'num_new_points': len(new_results),
            'best_mass': new_results['mass_kg'].min() if len(new_results)>0 else np.nan,
            'best_deform': new_results['max_deform_value'].min() if len(new_results)>0 else np.nan,
        })

        print(f"Iteration {iteration+1} finished. New points added: {len(new_results)}")

    return all_data, history