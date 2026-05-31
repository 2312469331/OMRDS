# main.py
import socket
import threading
import time
import subprocess
from apis.doe_api import run_doe_batch
from config import DOE_SAMPLES, ADAPTIVE_POINTS_PER_ITER, ADAPTIVE_MAX_ITER, RESULT_CSV, INFILL_STRATEGY, TIMING_ENABLED
from utils.logger import setup_logger
from utils.timer import timer_manager, time_context, time_it
from mechanical.simulator import init_pool, shutdown_pool
from sampling.surrogate_training import SurrogateModel
import numpy as np
import pandas as pd
import time
import os
from utils.plot_config import PlotConfig
from utils.visualization import (
    plot_all_results,
    plot_validation_scatter,
    plot_pareto_with_extremes,
    plot_pareto_front,
    plot_combined_pareto,
    plot_predicted_pareto,
    plot_test_metrics_evolution
)
import sampling.surrogate_training
from apis.doe_api import run_doe_batch, simulate_custom_params  # 需要您在 apis 中定义
from sampling.surrogate_training import SurrogateModel
from sampling.saea_optimizer import nsga2_optimize, select_new_points
from utils.logger import setup_logger
from config import NX_EXPORT_ROOT, MECHANICAL_WORKERS, USE_MODEL_CACHE, MODEL_CACHE_DIR, SAVE_MODEL_TO_LOCAL

# 日志服务器配置
LOG_SERVER_HOST = "localhost"
LOG_SERVER_PORT = 9998

logger = setup_logger("main", log_file="logs/main.log")

# 绘图配置（模块级单例，所有函数共用）
plot_config = PlotConfig()

# 日志服务器状态
log_server_running = False
log_server_thread = None



def main():
    global log_server_thread
    with time_context("main_function"):
        try:
                # 启动日志服务器
                log_server_thread = threading.Thread(target=start_log_server, daemon=True)
                log_server_thread.start()
                
                # 等待日志服务器启动
                time.sleep(0.5)
                
                # 先执行NX服务启动脚本（单独开一个shell窗口）
                logger.info("正在启动NX服务...")
                # try:
                #     # 使用start命令在新窗口中执行批处理文件
                #     subprocess.run(["start", "", r"nx_integration\start_nx_service.bat"], shell=True)
                #     logger.info("NX服务启动脚本已在新窗口执行")
                # except Exception as e:
                #     logger.error(f"NX服务启动失败: {e}")
                #     return
                
                # 程序开始时可以选择立即初始化（也可以不写，等第一次仿真时自动初始化）
                # init_pool()
                # 1. 初始DOE  就是doe+参数建模+仿真
                logger.info(f"开始初始DOE，样本数 {DOE_SAMPLES}")
                

                with time_context("run_doe_batch", extra_info=f"samples={DOE_SAMPLES}"):
                    doe_results = run_doe_batch(n_samples=DOE_SAMPLES)
                
                logger.info(f"初始DOE+参数建模+仿真完成，获得 {len(doe_results)} 条结果")

                logger.info(f"开始生成测试集...")
                with time_context("generate_test_set", extra_info="samples=100"):
                    test_results = generate_test_set(NX_EXPORT_ROOT)
                test_results['source'] = 'test'
                test_results.to_csv('data/test_set_results.csv', index=False)

                all_results = doe_results.copy()
                all_results['source'] = 'doe'
                
                all_results.to_csv(RESULT_CSV, index=False)
                # while True:
                #     time.sleep(1)
                logger.info(f"当前 all_results 的列名：{list(all_results.columns)}")
                # ========== SAEA 迭代（替代 while True） ==========

               # ===== 初始 DOE 已完成，all_results 已保存 =====

                # ----- 定义设计变量和目标变量 -----
                # 排除非设计变量的列
                from config import DESIGN_VARS   # 确保 DESIGN_VARS 在 config.py 中定义

                # 设计变量：直接使用 DESIGN_VARS 的键（顺序固定）
                design_vars = list(DESIGN_VARS.keys())
                # 目标变量：最小化质量和最大变形（可根据需要增删）
                objective_vars = ['mass_kg', 'max_deform_value']

                # 设计空间边界：来自 DESIGN_VARS 的值 (min, max)
                bounds = np.array([[v[0], v[1]] for v in DESIGN_VARS.values()])
                # 放在 max_iter 定义之后、for iteration 循环之前
                test_metrics_history = {
                    'iteration': [],
                    # 全局 R2
                    'R2_mass': [], 'R2_deform': [], 'R2_stress': [],
                    # 全局 RMSE (原始单位)
                    'RMSE_mass': [], 'RMSE_deform': [], 'RMSE_stress': [],
                    # 全局 MAE
                    'MAE_mass': [], 'MAE_deform': [], 'MAE_stress': [],
                    # 约束边界局部 RMSE（20MPa附近，单位 MPa）
                    'boundary_local_RMSE_stress_MPa': [],
                    # 帕累托前沿点局部 R2（如果存在）
                    'pareto_R2_mass': [], 'pareto_R2_deform': [], 'pareto_R2_stress': [],
                    # 帕累托前沿点局部 RMSE
                    'pareto_RMSE_mass': [], 'pareto_RMSE_deform': [], 'pareto_RMSE_stress': [],
                    # 前沿点数量（辅助诊断）
                    'pareto_point_count': [],
                }

                # ----- 设计空间边界（基于初始数据范围）-----
                # ===== 全局超体积归一化基准（基于初始可行点，下界不变，上界只扩不缩）=====
                if len(objective_vars) == 2:
                    initial_feasible = all_results[(all_results['success'] == True) & 
                                                (all_results['max_stress_value'] <= 20e6)]
                    if len(initial_feasible) >= 2:
                        obj_min_global = initial_feasible[objective_vars].min().values.copy()
                        obj_max_global = initial_feasible[objective_vars].max().values.copy()
                        # 上界稍微放宽，避免初始点就贴着上界
                        range_margin = 0.1 * (obj_max_global - obj_min_global + 1e-10)
                        obj_max_global += range_margin
                    else:
                        # 如果初始可行点不足，用所有数据
                        obj_min_global = all_results[objective_vars].min().values.copy()
                        obj_max_global = all_results[objective_vars].max().values.copy()
                        range_margin = 0.1 * (obj_max_global - obj_min_global + 1e-10)
                        obj_max_global += range_margin

                    # 全局参考点固定
                    ref_point_global = np.array([1.1, 1.1])
                else:
                    obj_min_global = obj_max_global = ref_point_global = None

                # 迭代参数
                max_iter = 10
                n_select = 10
                convergence_patience = 3
                best_hv = 0.0
                no_improve = 0
                # ----- 历史记录容器 -----
                history_records = []

                # ----- 辅助函数：计算当前数据的 Pareto 前沿索引 -----
                def find_pareto_front(df, obj_cols):
                    data = df[obj_cols].values
                    n = len(data)
                    is_pareto = np.ones(n, dtype=bool)
                    for i in range(n):
                        for j in range(n):
                            if all(data[j] <= data[i]) and any(data[j] < data[i]):
                                is_pareto[i] = False
                                break
                    return df.index[is_pareto]

                local_rmse_history = [] 
                test_history = []
                
                # 用于保存最后一次迭代的Pareto前沿结果
                final_X_pareto = None
                final_F_pareto = None
                final_pred_stress = None
                
                # ----- SAEA 迭代循环（唯一）-----
                for iteration in range(1, max_iter + 1):

                    logger.info(f"\n===== SAEA 迭代 {iteration}/{max_iter} =====")
                    # ... 后续正常执行（训练、优化、加点、仿真等）

                    # ===== 1. 训练执行部分 (放在你的 SAEA 循环内部) =====
                    # 1. 训练代理模型
                    train_targets = ['mass_kg', 'max_deform_value', 'max_stress_value']
                    train_mask = all_results['success'].eq(True) & all_results['mass_kg'].notna()
                    X_train = all_results.loc[train_mask, design_vars]
                    y_train = all_results.loc[train_mask, train_targets]
                    
                    logger.info(f"训练集样本数: {len(X_train)}")
                    
                    # 打印数据（建议只在前几次迭代打印，或者用 logger.debug，否则日志会很长）
                    if iteration <= 2: 
                        pd.set_option('display.max_rows', None)
                        pd.set_option('display.max_columns', None)
                        pd.set_option('display.width', None)
                        pd.set_option('display.max_colwidth', None)
                        # logger.info(f"X_train:\n{X_train}")
                        # logger.info(f"y_train:\n{y_train}")
                        logger.info("************************************************************")

                    # 删除了无用的 train_test_split 导入
                    
                    # 模型缓存逻辑
                    model_path = os.path.join(MODEL_CACHE_DIR, f"surrogate_iter{iteration}.pkl")
                    os.makedirs(MODEL_CACHE_DIR, exist_ok=True)
                    
                    if USE_MODEL_CACHE and os.path.exists(model_path):
                        logger.info(f"跳过训练，直接加载已保存的模型: {model_path}")
                        import pickle
                        with open(model_path, 'rb') as f:
                            model = pickle.load(f)
                        model._patch_missing_attributes()
                        logger.info(f"模型加载完成")
                    else:
                        with time_context("surrogate_model_training", iteration=iteration, extra_info=f"samples={len(X_train)}"):
                            model = SurrogateModel(save_dir="./plots")
                            model.fit(X_train, y_train, target_names=train_targets)
                        
                        # 保存模型（根据配置决定是否保存）
                        if SAVE_MODEL_TO_LOCAL:
                            import pickle
                            with open(model_path, 'wb') as f:
                                pickle.dump(model, f)
                            logger.info(f"代理模型已保存至 {model_path}")
                        else:
                            logger.info("跳过模型保存（SAVE_MODEL_TO_LOCAL=False）")

                    # # 训练集上计算拟合指标（展示模型复现能力）
                    # preds = model.predict(X_train)
                    # r2_mass = 1 - np.sum((y_train['mass_kg'].values - preds['mass_kg'][0])**2) / np.sum((y_train['mass_kg'].values - np.mean(y_train['mass_kg'].values))**2)
                    # r2_deform = 1 - np.sum((y_train['max_deform_value'].values - preds['max_deform_value'][0])**2) / np.sum((y_train['max_deform_value'].values - np.mean(y_train['max_deform_value'].values))**2)
                    # r2_stress = 1 - np.sum((y_train['max_stress_value'].values - preds['max_stress_value'][0])**2) / np.sum((y_train['max_stress_value'].values - np.mean(y_train['max_stress_value'].values))**2)
                    # rmse_mass = np.sqrt(np.mean((y_train['mass_kg'].values - preds['mass_kg'][0])**2))
                    # rmse_deform = np.sqrt(np.mean((y_train['max_deform_value'].values - preds['max_deform_value'][0])**2))
                    # rmse_stress = np.sqrt(np.mean((y_train['max_stress_value'].values - preds['max_stress_value'][0])**2))
                    # mae_mass = np.mean(np.abs(y_train['mass_kg'].values - preds['mass_kg'][0]))
                    # mae_deform = np.mean(np.abs(y_train['max_deform_value'].values - preds['max_deform_value'][0]))
                    # mae_stress = np.mean(np.abs(y_train['max_stress_value'].values - preds['max_stress_value'][0]))

                    # logger.info(f"Training R² - mass: {r2_mass:.4f}, deformation: {r2_deform:.4f}, stress: {r2_stress:.4f}")
                    # logger.info(f"Training RMSE - mass: {rmse_mass:.4f}, deformation: {rmse_deform:.4f}, stress: {rmse_stress:.4f}")
                    # logger.info(f"Training MAE - mass: {mae_mass:.4f}, deformation: {mae_deform:.4f}, stress: {mae_stress:.4f}")
                                        # ====== 拟合指标 ======
                    preds = model.predict(X_train)
                    r2_mass = 1 - np.sum((y_train['mass_kg'].values - preds['mass_kg'][0])**2) / np.sum((y_train['mass_kg'].values - np.mean(y_train['mass_kg'].values))**2)
                    r2_deform = 1 - np.sum((y_train['max_deform_value'].values - preds['max_deform_value'][0])**2) / np.sum((y_train['max_deform_value'].values - np.mean(y_train['max_deform_value'].values))**2)
                    r2_stress = 1 - np.sum((y_train['max_stress_value'].values - preds['max_stress_value'][0])**2) / np.sum((y_train['max_stress_value'].values - np.mean(y_train['max_stress_value'].values))**2)

                    logger.info(f"Training R²  - mass: {r2_mass:.4f}, deformation: {r2_deform:.4f}, stress: {r2_stress:.4f}")
                    logger.info(f"CV      R²  - mass: {model.cv_r2_['mass_kg']:.4f}, deformation: {model.cv_r2_['max_deform_value']:.4f}, stress: {model.cv_r2_['max_stress_value']:.4f}")
                    gap_mass   = r2_mass   - model.cv_r2_['mass_kg']
                    gap_deform = r2_deform - model.cv_r2_['max_deform_value']
                    gap_stress = r2_stress - model.cv_r2_['max_stress_value']
                    logger.info(f"过拟合差距  - mass: {gap_mass:.4f}, deformation: {gap_deform:.4f}, stress: {gap_stress:.4f}  (越大越严重)")

                    # 生成诊断图时用全数据模型
                    model.plot_diagnostics(X_train, y_train, iteration=iteration)
                    model.plot_sensitivity_and_main_effects(X_train, y_train, top_k=3, iteration=iteration)
                    model.plot_2d_contour_and_surface(X_train, y_train, iteration=iteration)
                    
                    # =====================================================================
                    # ========== 新增：测试集泛化能力评估与画图 ==========
                    # =====================================================================
                    # 在循环内，训练完之后：
                    metrics = evaluate_test_set(model, design_vars, train_targets, iteration)
                    test_history.append(metrics)
                    # 2. 多目标优化
                    X_pareto, F_pareto, pred_stress = nsga2_optimize(model, bounds,
                                                        pop_size=200, n_gen=100,iteration=iteration)
                    
                    # 保存最后一次迭代的Pareto前沿结果
                    final_X_pareto = X_pareto
                    final_F_pareto = F_pareto
                    final_pred_stress = pred_stress
                    
                        # ========== 添加范围检查日志 ==========
                    print(f"【Pareto 数据范围检查】")
                    print(f"  F_pareto 整体范围: [{F_pareto.min():.4f}, {F_pareto.max():.4f}]")
                    # ★ 提取真实 Pareto 前沿（归一化后），传给选点函数
                    # y_real_pareto_norm = None
                    if len(objective_vars) == 2:
                        all_feasible_tmp = all_results[(all_results['success']==True) & 
                                                    (all_results['max_stress_value'] <= 20e6)]
                        if len(all_feasible_tmp) >= 2:
                            y_real_pareto_raw = all_feasible_tmp[objective_vars].values  # 不归一化
                            # 提取非支配集（在原始值上做 Pareto 排序）
                            from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
                            nds = NonDominatedSorting()
                            fronts_tmp = nds.do(y_real_pareto_raw)
                            y_real_pareto_raw = y_real_pareto_raw[fronts_tmp[0]]

                    # 3. 选择新设计点（★ 传入真实Pareto前沿 + 测试集残差 + RMSE）
                    new_X = select_new_points(X_pareto, model, 
                                            bounds=bounds, X_train=X_train,
                                            y_real_pareto=y_real_pareto_raw,
                                            n_select=n_select, stress_limit=20e6,
                                            infill_strategy=INFILL_STRATEGY)
                    existing_X = all_results[design_vars].values
                    keep_idx = []
                    for i, x in enumerate(new_X):
                        dists = np.linalg.norm(existing_X - x, axis=1)
                        if np.min(dists) > 0.01:   # 欧氏距离阈值
                            keep_idx.append(i)
                    new_X = new_X[keep_idx]
                    if len(new_X) == 0:
                        logger.info("所有候选点与已有数据重复，停止迭代")
                        break
                    # logger.info(f"去重后的新设计点:\n{new_X}")
                    # 在去重后、仿真前添加
                    selected_points_df = pd.DataFrame(new_X, columns=design_vars)
                    selected_points_df['iteration'] = iteration
                    selected_points_df.to_csv('data/saea_infill_points.csv', mode='a', index=False,
                                            header=not os.path.exists('data/saea_infill_points.csv'))
                    # 4. 将新点转为参数字典并仿真
                    params_list = []
                    for x in new_X:
                        params_list.append({var: float(x[i]) for i, var in enumerate(design_vars)})

                    try:
                        with time_context("simulate_custom_params", iteration=iteration, extra_info=f"points={len(params_list)}"):
                            new_results = simulate_custom_params(
                                params_list, NX_EXPORT_ROOT,
                                iteration_label=iteration,   # ← 使用当前迭代号作为固定标识
                                csv_path="F:/code/solid/biye/OMRDS/src/system2/src/data/design_points.csv"
                            )
                    except Exception as e:
                        logger.error(f"新点仿真失败: {e}")
                        continue

                    logger.info(f"新点仿真完成，获得 {len(new_results)} 条有效结果")
                    # 5. 合并数据并保存
                    if not new_results.empty:
                        new_results['source'] = 'saea'
                    all_results = pd.concat([all_results, new_results], ignore_index=True, sort=False)
                    all_results.to_csv(RESULT_CSV, index=False)
 
                    # 保存 CSV
                    save_predicted_pareto_to_csv(
                        X_pareto=X_pareto,
                        design_vars=design_vars,
                        iteration=iteration,
                        surr_model=model,
                        save_dir="./pareto_csv",
                        cumulative_csv="predicted_pareto_all.csv"
                    )
                    # ... 中间的加点、仿真代码不变 ...
                                        # ========== 绘制当前真实 Pareto 前沿 ==========
                    plot_pareto_front(all_results, objective_vars, stress_limit=20e6, iteration=iteration)

                    # ========== 绘制预测前沿 ==========
                    plot_predicted_pareto(F_pareto, iteration, stress_values=pred_stress, stress_limit=20e6)
                    
                    # ========== 绘制合并对比图（真实前沿 + 预测前沿）==========
                    plot_combined_pareto(all_results, objective_vars, stress_limit=20e6, iteration=iteration,
                                        F_pareto_pred=F_pareto, stress_values_pred=pred_stress)

                    # ========== 将 Pareto 前沿写入 CSV ==========
                    save_pareto_front_to_csv(all_results, objective_vars, stress_limit=20e6, 
                            iteration=iteration, save_dir="./pareto_csv", 
                            cumulative_csv="pareto_front_all.csv")
                    
                    # ===== 基于全局固定边界（不扩展）的超体积收敛判断 =====
                    if obj_min_global is not None and len(objective_vars) == 2:
                        all_feasible = all_results[(all_results['success'] == True) & 
                                                (all_results['max_stress_value'] <= 20e6)]
                        if len(all_feasible) >= 2:
                            y_true = all_feasible[objective_vars].values

                            # ---------- 归一化（边界完全固定，不扩大）----------
                            range_global = obj_max_global - obj_min_global + 1e-10
                            y_norm_raw = (y_true - obj_min_global) / range_global

                            # ---------- 越界日志（仅记录，不裁剪）----------
                            below_min = y_norm_raw < 0.0
                            above_one = y_norm_raw > 1.0
                            if np.any(below_min):
                                min_vals = y_norm_raw.min(axis=0)
                                n_below = below_min.sum(axis=0)
                                logger.info(f"[下界突破] 质量：{n_below[0]} 个点低于初始最小值 (最小归一化值: {min_vals[0]:.4f})")
                                logger.info(f"[下界突破] 变形：{n_below[1]} 个点低于初始最小值 (最小归一化值: {min_vals[1]:.4f})")
                            if np.any(above_one):
                                max_vals = y_norm_raw.max(axis=0)
                                n_above = above_one.sum(axis=0)
                                logger.info(f"[上界突破] 质量：{n_above[0]} 个点超出初始上界 (最大归一化值: {max_vals[0]:.4f})")
                                logger.info(f"[上界突破] 变形：{n_above[1]} 个点超出初始上界 (最大归一化值: {max_vals[1]:.4f})")

                            # ---------- 安全裁剪：仅防止超过参考点（pymoo硬性要求）----------
                            y_norm = np.minimum(y_norm_raw, ref_point_global - 1e-6)   # 确保 < 参考点
                            # 注意：完全没有 np.maximum(y_norm, 0.0) !!! 负值直接参与计算

                            from pymoo.indicators.hv import HV
                            hv = HV(ref_point=ref_point_global)
                            current_hv = hv(y_norm)

                            logger.info(f"全局基准超体积: {current_hv:.4f} (best: {best_hv:.4f})")

                            # ---------- 收敛判断 ----------
                            if current_hv <= best_hv * 1.002:
                                no_improve += 1
                                if no_improve >= convergence_patience:
                                    logger.info("超体积连续多轮无明显改进，收敛停止")
                                    # 收敛时先记录当前轮再退出
                                    should_break = True
                                else:
                                    should_break = False
                            else:
                                best_hv = current_hv
                                no_improve = 0
                                should_break = False
                        else:
                            no_improve = 0
                            should_break = False
                    # ----- 记录本轮历史指标 -----
                    pareto_idx = find_pareto_front(all_results, objective_vars)
                    pareto_size = len(pareto_idx)

                    record = {
                        'iteration': iteration,
                        'num_new_points': len(new_results),
                        # ---- 最优/均值 ----
                        'best_mass_kg': all_results['mass_kg'].min(),
                        'best_deform_m': all_results['max_deform_value'].min(),
                        'best_stress_Pa': all_results['max_stress_value'].min(),
                        'avg_mass_kg': all_results['mass_kg'].mean(),
                        'avg_deform_m': all_results['max_deform_value'].mean(),
                        'avg_stress_Pa': all_results['max_stress_value'].mean(),
                        # ---- Pareto / HV ----
                        'pareto_size': pareto_size,
                        'hv': current_hv if 'current_hv' in locals() else None,
                        # ---- 训练集 R² ----
                        'r2_mass': r2_mass,
                        'r2_deform': r2_deform,
                        'r2_stress': r2_stress,
                        # ---- CV R² ----
                        'cv_r2_mass': model.cv_r2_['mass_kg'],
                        'cv_r2_deform': model.cv_r2_['max_deform_value'],
                        'cv_r2_stress': model.cv_r2_['max_stress_value'],
                        # ---- 过拟合差距 ----
                        'overfit_gap_mass': gap_mass,
                        'overfit_gap_deform': gap_deform,
                        'overfit_gap_stress': gap_stress,
                        # ---- 新增点信息 ----
                        'new_mass_min': new_results['mass_kg'].min() if len(new_results) > 0 else None,
                        'new_deform_min': new_results['max_deform_value'].min() if len(new_results) > 0 else None,
                        'new_stress_min': new_results['max_stress_value'].min() if len(new_results) > 0 else None,
                    }

                    history_records.append(record)

                    # 每轮保存历史记录
                    hist_df = pd.DataFrame(history_records)
                    hist_df.to_csv('./data/history_iterations.csv', index=False)

                    # 收敛时退出循环
                    if should_break:
                        break

                logger.info("SAEA 迭代结束，历史记录已保存至 ./data/history_iterations.csv")
                logger.info(f"所有迭代结束，边界局部RMSE历史数据：{local_rmse_history}")
                                # ========== 最终Pareto前沿验证 ==========
                logger.info("========== 开始最终Pareto前沿验证 ==========")
                
                # 使用最后一次迭代的Pareto前沿结果
                if final_X_pareto is not None and final_F_pareto is not None and final_pred_stress is not None:
                    logger.info(f"使用最后一次迭代的Pareto前沿结果进行验证")
                    logger.info(f"Pareto前沿点数: {len(final_X_pareto)}")
                    
                    # 进行验证
                    validation_result = validate_pareto_predictions(
                        final_X_pareto, final_F_pareto, final_pred_stress, model, design_vars,
                        objective_vars, bounds, iteration="final", stress_limit=20e6
                    )
                    
                    if validation_result is not None:
                        # 在真实Pareto前沿图上标记最值点
                        plot_pareto_with_extremes(
                            all_results, objective_vars, 
                            validation_result['extreme_points'], 
                            iteration="final", stress_limit=20e6
                        )
                        
                        logger.info("========== 最终Pareto前沿验证完成 ==========")
                        logger.info(f"验证统计结果已保存到: data/validation_stats_final.csv")
                        logger.info(f"详细比较数据已保存到: data/validation_comparison_final.csv")
                        logger.info(f"验证散点图已保存到: plots/validation_scatter_final.png")
                        logger.info(f"Pareto前沿与最值点图已保存到: plots/pareto_with_extremes_final.png")
                    else:
                        logger.warning("最终Pareto前沿验证失败")
                else:
                    logger.warning("没有可用的Pareto前沿结果，跳过验证")
                if test_history:
                   plot_test_metrics_evolution(test_history)

                # 使用可视化模块绘制所有结果图表
                plot_all_results(all_results, model, design_vars, hist_df, plot_config)
        finally:
            # 无论如何都执行
            shutdown_pool()
            stop_log_server()
            kill_ansys_processes()
            
            # Play notification sound when simulation completes
            try:
                import winsound
                # Soft success chime (Windows-style) - gentle and pleasant
                winsound.Beep(800, 150)   # Lower pitch, short
                winsound.Beep(1000, 200)  # Rising tone
                winsound.Beep(1200, 250)  # Higher, longer
            except ImportError:
                # Fallback for non-Windows systems
                try:
                    # Try to play system bell
                    os.system('echo -e "\\a"')
                except:
                    # If all methods fail, just log a message
                    logger.info("Simulation completed successfully!")

def kill_ansys_processes():
    """强制终止Ansys相关进程"""
    commands = [
        'taskkill /F /IM AnsysWBU.exe /T',
        'taskkill /F /IM ansyscl.exe /T'
    ]
    
    for cmd in commands:
        try:
            result = subprocess.run(
                cmd,
                shell=True,
                check=True,
                capture_output=True,
                text=True
            )
            logger.info(f"命令执行成功: {cmd}")
            logger.info(f"输出: {result.stdout}")
        except subprocess.CalledProcessError as e:
            # taskkill 在进程不存在时会返回错误码，但这通常是正常的
            logger.info(f"命令执行完成: {cmd}")
            logger.info(f"可能的输出: {e.stdout}")
            logger.info(f"可能的错误: {e.stderr}")

def save_predicted_pareto_to_csv(X_pareto, design_vars, iteration, 
                                 surr_model, 
                                 save_dir="./pareto_csv", 
                                 cumulative_csv="predicted_pareto_all.csv"):
    if X_pareto is None or len(X_pareto) == 0:
        logger.info(f"Iteration {iteration}: 预测前沿为空，跳过保存")
        return

    os.makedirs(save_dir, exist_ok=True)

    # 用代理模型预测所有需要的物理量
    preds = surr_model.predict(X_pareto)

    # 提取物理值（这里假设 surr_model.predict 返回的是 (均值, 标准差) 的元组）
    mass = preds['mass_kg'][0]
    deform = preds['max_deform_value'][0]
    stress_pa = preds['max_stress_value'][0]

    # 构造成 DataFrame
    df_pred = pd.DataFrame(X_pareto, columns=design_vars)
    df_pred['mass_kg'] = mass
    df_pred['max_deform_value'] = deform
    df_pred['predicted_stress_Pa'] = stress_pa
    df_pred['predicted_stress_MPa'] = stress_pa / 1e6

    # ========== 平等距离计算（用预测的物理目标值） ==========
    # 取质量和变形作为目标值
    F_real = np.column_stack([mass, deform])
    
    # 归一化到 [0,1] 以公平计算距离
    current_min = F_real.min(axis=0)
    current_max = F_real.max(axis=0)
    range_diff = current_max - current_min + 1e-10
    F_equal = (F_real - current_min) / range_diff
    
    # 计算到原点的欧氏距离
    distances = np.linalg.norm(F_equal, axis=1)
    
    # 找最近点
    min_idx = np.argmin(distances)
    
    df_pred['distance_to_origin'] = distances
    df_pred['is_closest_to_origin'] = False
    df_pred.iloc[min_idx, df_pred.columns.get_loc('is_closest_to_origin')] = True

    df_pred['iteration_saved'] = iteration
    df_pred['source'] = 'predicted'

    # 保存单轮文件
    indep_path = os.path.join(save_dir, f'predicted_pareto_iter{iteration}.csv')
    df_pred.to_csv(indep_path, index=False)
    logger.info(f"预测 Pareto 前沿已保存至: {indep_path} (共 {len(df_pred)} 个点)")
    logger.info(f"距离原点最近的点索引: {min_idx}, 距离: {distances[min_idx]:.4f}")

    # 累积文件
    if cumulative_csv is not None:
        cumulative_path = os.path.join(save_dir, cumulative_csv)
        if not os.path.exists(cumulative_path):
            df_pred.to_csv(cumulative_path, index=False)
        else:
            df_pred.to_csv(cumulative_path, mode='a', index=False, header=False)
        logger.info(f"同时追加到累积文件: {cumulative_path}")

def save_pareto_front_to_csv(all_results, objective_vars, stress_limit, iteration,
                              save_dir="./pareto_csv", cumulative_csv="pareto_front_all.csv"):
    """
    提取当前满足应力约束的 Pareto 前沿点，保存为 CSV。
    
    Parameters:
    -----------
    all_results : DataFrame
        包含所有已完成仿真结果（需要 success, mass_kg, max_deform_value, max_stress_value 等列）
    objective_vars : list
        目标变量名，如 ['mass_kg', 'max_deform_value']
    stress_limit : float
        应力约束上限
    iteration : int
        当前迭代轮次
    save_dir : str
        每轮独立 CSV 保存目录
    cumulative_csv : str
        累积汇总 CSV 文件名（若为 None 则不保存汇总）
    """
    os.makedirs(save_dir, exist_ok=True)
    
    # 筛选可行点（仿真成功 + 应力满足约束）
    feasible = all_results[(all_results['success'] == True) & 
                           (all_results['max_stress_value'] <= stress_limit)].copy()
    if feasible.empty:
        logger.info(f"Iteration {iteration}: 没有满足应力约束的点，无法提取 Pareto 前沿")
        return
    
    # 计算 Pareto 前沿（极小化两个目标）
    def is_pareto_efficient(costs):
        is_efficient = np.ones(costs.shape[0], dtype=bool)
        for i, c in enumerate(costs):
            if is_efficient[i]:
                is_efficient[is_efficient] = np.any(costs[is_efficient] < c, axis=1)
                is_efficient[i] = True
        return is_efficient
    
    costs = feasible[objective_vars].values
    pareto_mask = is_pareto_efficient(costs)
    pareto_points = feasible[pareto_mask].copy()
    
    # 添加迭代轮次列（便于后续合并）
    pareto_points['iteration_saved'] = iteration
    
    # 1. 保存每轮独立 CSV
    indep_path = os.path.join(save_dir, f'pareto_front_iter{iteration}.csv')
    pareto_points.to_csv(indep_path, index=False)
    logger.info(f"本轮 Pareto 前沿已保存至: {indep_path} (共 {len(pareto_points)} 个点)")
    
    # 2. (可选) 累积到总 CSV，不包含表头（如果文件存在则追加）
    if cumulative_csv is not None:
        cumulative_path = os.path.join(save_dir, cumulative_csv)
        if not os.path.exists(cumulative_path):
            pareto_points.to_csv(cumulative_path, index=False)
        else:
            pareto_points.to_csv(cumulative_path, mode='a', index=False, header=False)
        logger.info(f"同时追加到累积文件: {cumulative_path}")
def calculate_boundary_local_rmse(surr_model, test_X, test_y_stress, stress_limit, band_ratio=0.2):
    """
    计算约束边界附近的局部 RMSE
    
    参数:
        surr_model: 训练好的代理模型
        test_X: 测试集输入
        test_y_stress: 测试集真实的应力值
        stress_limit: 约束边界 (如 20e6)
        band_ratio: 边界带宽比例 (默认取边界上下20%的区域)
    """
    # 1. 预测测试集的应力均值
    preds = surr_model.predict(test_X)
    mu_stress = preds['max_stress_value'][0]
    
    # 2. 定义边界区域 (例如 16MPa ~ 24MPa)
    lower_bound = stress_limit * (1 - band_ratio)
    upper_bound = stress_limit * (1 + band_ratio)
    
    # 3. 筛选出落在边界区域的测试点
    boundary_mask = (mu_stress >= lower_bound) & (mu_stress <= upper_bound)
    
    if boundary_mask.sum() < 2:
        # 如果测试集在边界附近的点太少，算出来的RMSE没意义
        return np.nan
    
    # 4. 计算这些点的局部 RMSE
    y_true_boundary = test_y_stress[boundary_mask]
    y_pred_boundary = mu_stress[boundary_mask]
    
    local_rmse = np.sqrt(np.mean((y_true_boundary - y_pred_boundary)**2))
    
    # 打印诊断信息
    logger.info(f"  [边界评估] 限制={stress_limit/1e6:.0f}MPa, 边界带宽=[{lower_bound/1e6:.1f}, {upper_bound/1e6:.1f}]MPa")
    logger.info(f"  [边界评估] 测试集落入边界点数: {boundary_mask.sum()}/{len(test_X)}")
    logger.info(f"  [边界评估] 局部 RMSE: {local_rmse/1e6:.4f} MPa")
    
    return local_rmse
def evaluate_test_set(model, design_vars, train_targets, iteration):
    """
    用独立测试集评估当前代理模型，返回所有指标的字典。
    如果测试集文件不存在或无有效数据，返回全 NaN 字典。
    """
    import pandas as pd
    import numpy as np
    from sklearn.metrics import r2_score

    TEST_CSV = 'data/test_set_results.csv'
    metrics = {
        'iteration': iteration,
        'R2_mass': np.nan, 'R2_deform': np.nan, 'R2_stress': np.nan,
        'RMSE_mass': np.nan, 'RMSE_deform': np.nan, 'RMSE_stress': np.nan,
        'MAE_mass': np.nan, 'MAE_deform': np.nan, 'MAE_stress': np.nan,
        'boundary_local_RMSE_stress_MPa': np.nan,
        'pareto_R2_mass': np.nan, 'pareto_R2_deform': np.nan, 'pareto_R2_stress': np.nan,
        'pareto_RMSE_mass': np.nan, 'pareto_RMSE_deform': np.nan, 'pareto_RMSE_stress': np.nan,
        'pareto_point_count': 0,
    }

    if not os.path.exists(TEST_CSV):
        logger.info(f"测试集文件 {TEST_CSV} 不存在，跳过测试集评估")
        return metrics

    df_test = pd.read_csv(TEST_CSV)
    mask = df_test['success'].eq(True) & df_test['mass_kg'].notna()
    df_valid = df_test[mask]
    if len(df_valid) == 0:
        logger.warning("测试集中无有效样本")
        return metrics

    X_test = df_valid[design_vars]
    y_test = df_valid[train_targets]

    preds = model.predict(X_test)
    p_mass, _ = preds['mass_kg']
    p_deform, _ = preds['max_deform_value']
    p_stress, _ = preds['max_stress_value']

    true_mass = y_test['mass_kg'].values
    true_deform = y_test['max_deform_value'].values
    true_stress = y_test['max_stress_value'].values

    # 全局指标
    metrics['R2_mass'] = r2_score(true_mass, p_mass)
    metrics['R2_deform'] = r2_score(true_deform, p_deform)
    metrics['R2_stress'] = r2_score(true_stress, p_stress)
    metrics['RMSE_mass'] = np.sqrt(np.mean((true_mass - p_mass)**2))
    metrics['RMSE_deform'] = np.sqrt(np.mean((true_deform - p_deform)**2))
    metrics['RMSE_stress'] = np.sqrt(np.mean((true_stress - p_stress)**2))
    metrics['MAE_mass'] = np.mean(np.abs(true_mass - p_mass))
    metrics['MAE_deform'] = np.mean(np.abs(true_deform - p_deform))
    metrics['MAE_stress'] = np.mean(np.abs(true_stress - p_stress))

    # 边界局部 RMSE（真实应力 16~24 MPa）
    lower = 16e6
    upper = 24e6
    bm = (true_stress >= lower) & (true_stress <= upper)
    if bm.sum() >= 2:
        metrics['boundary_local_RMSE_stress_MPa'] = np.sqrt(
            np.mean((true_stress[bm] - p_stress[bm])**2)) / 1e6

    # 帕累托前沿局部精度
    feasible = true_stress <= 20e6
    if feasible.sum() >= 2:
        obj = np.column_stack([true_mass[feasible], true_deform[feasible]])
        is_pareto = np.ones(obj.shape[0], dtype=bool)
        for i in range(obj.shape[0]):
            for j in range(obj.shape[0]):
                if i != j and (obj[j] <= obj[i]).all() and (obj[j] < obj[i]).any():
                    is_pareto[i] = False
                    break
        p_idx = np.where(feasible)[0][is_pareto]
        n_p = len(p_idx)
        metrics['pareto_point_count'] = n_p
        if n_p >= 3:
            metrics['pareto_R2_mass'] = r2_score(true_mass[p_idx], p_mass[p_idx])
            metrics['pareto_R2_deform'] = r2_score(true_deform[p_idx], p_deform[p_idx])
            metrics['pareto_R2_stress'] = r2_score(true_stress[p_idx], p_stress[p_idx])
            metrics['pareto_RMSE_mass'] = np.sqrt(np.mean((true_mass[p_idx] - p_mass[p_idx])**2))
            metrics['pareto_RMSE_deform'] = np.sqrt(np.mean((true_deform[p_idx] - p_deform[p_idx])**2))
            metrics['pareto_RMSE_stress'] = np.sqrt(np.mean((true_stress[p_idx] - p_stress[p_idx])**2))

    # 绘制测试集诊断图（可选）
    test_label = f"{iteration}_test"
    model.plot_diagnostics(X_test, y_test, iteration=test_label)
    model.plot_sensitivity_and_main_effects(X_test, y_test, top_k=3, iteration=test_label)
    model.plot_2d_contour_and_surface(X_test, y_test, iteration=test_label)

    # 每轮保存测试指标到CSV（追加模式）
    test_metrics_df = pd.DataFrame([metrics])
    csv_path = 'data/test_metrics_history.csv'
    test_metrics_df.to_csv(csv_path, mode='a', index=False,
                           header=not os.path.exists(csv_path))
    logger.info(f"第{iteration}轮测试指标已保存到 {csv_path}")

    logger.info(f"第{iteration}轮测试集: "
                f"R²(m/d/s)={metrics['R2_mass']:.3f}/{metrics['R2_deform']:.3f}/{metrics['R2_stress']:.3f}, "
                f"RMSE(m/d/s)={metrics['RMSE_mass']:.4f}/{metrics['RMSE_deform']:.6f}/{metrics['RMSE_stress']:.2f}, "
                f"MAE(m/d/s)={metrics['MAE_mass']:.4f}/{metrics['MAE_deform']:.6f}/{metrics['MAE_stress']:.2f}, "
                f"边界局部RMSE={metrics['boundary_local_RMSE_stress_MPa']:.3f} MPa, "
                f"前沿点数={metrics['pareto_point_count']}, "
                f"前沿R²(m/d/s)={metrics['pareto_R2_mass']:.3f}/{metrics['pareto_R2_deform']:.3f}/{metrics['pareto_R2_stress']:.3f}, "
                f"前沿RMSE(m/d/s)={metrics['pareto_RMSE_mass']:.4f}/{metrics['pareto_RMSE_deform']:.6f}/{metrics['pareto_RMSE_stress']:.2f}")

    return metrics
def generate_test_set(export_root, n_workers=None, test_design_csv="data/test_design_points.csv", 
                      n_test=100, test_seed=8999, iteration_label="final_test"):
    """生成独立测试集（带设计点缓存 + 固定 task_id）
    
    逻辑流程：
    1. 检查 test_design_csv 是否存在
    2. 如果存在且包含 task_id，询问用户是否覆盖
    3. 如果不覆盖，使用CSV中的值；否则重新生成
    
    Args:
        export_root: NX导出根目录
        n_workers: 并行工作数
        test_design_csv: 测试集设计点缓存文件路径
        n_test: 测试集样本数量
        test_seed: LHS采样种子
        iteration_label: 迭代标签，用于生成固定的task_id
    
    Returns:
        pd.DataFrame: 测试集仿真结果
    """
    from sampling.lhs_sampler import generate_lhs_samples, params_list_from_df
    
    # 标志：是否需要重新生成
    need_regenerate = True
    
    # 1. 检查CSV是否存在
    if os.path.exists(test_design_csv):
        test_df = pd.read_csv(test_design_csv)
        
        # 检查是否存在 task_id 列
        if 'task_id' in test_df.columns and len(test_df['task_id'].dropna()) > 0:
            existing_task_id = test_df['task_id'].dropna().unique()[0]
            logger.info(f"检测到已有测试集设计点，task_id: {existing_task_id}")
            
            # 询问用户是否覆盖
            while True:
                try:
                    choice = input(f"已存在测试集(task_id: {existing_task_id})，是否覆盖重新生成? (y/n): ").strip().lower()
                    if choice in ['y', 'n']:
                        need_regenerate = (choice == 'y')
                        break
                    print("请输入 'y' 或 'n'")
                except KeyboardInterrupt:
                    print("\n操作已取消")
                    raise
        else:
            logger.info("CSV存在但无task_id")
            # 询问用户是否重新生成
            while True:
                try:
                    choice = input("CSV存在但无task_id，是否重新生成? (y/n): ").strip().lower()
                    if choice in ['y', 'n']:
                        need_regenerate = (choice == 'y')
                        break
                    print("请输入 'y' 或 'n'")
                except KeyboardInterrupt:
                    print("\n操作已取消")
                    raise
    
    # 2. 重新生成或使用现有数据
    if need_regenerate:
        logger.info("生成新的测试集设计点...")
        test_df = generate_lhs_samples(n_test, seed=test_seed)
        
        # 生成新的task_id
        from datetime import datetime
        new_task_id = f"iter_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        test_df['task_id'] = new_task_id
        
        # 保存到CSV
        test_df.to_csv(test_design_csv, index=False)
        logger.info(f"新设计点已保存至: {test_design_csv}，task_id: {new_task_id}")
    
    test_params = params_list_from_df(test_df)

    # 3. 调用仿真函数，传入csv_path
    test_results = simulate_custom_params(
        test_params, export_root,
        n_workers=n_workers,
        iteration_label=iteration_label,
        csv_path=test_design_csv
    )
    
    logger.info(f"测试集仿真完成，共 {len(test_results)} 条记录")
    return test_results


def start_log_server(host=LOG_SERVER_HOST, port=LOG_SERVER_PORT):
    global log_server_running
    log_server_running = True
    
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((host, port))
    server_socket.listen(5)
    logger.info(f"日志服务器已启动，监听 {host}:{port}")
    
    while log_server_running:
        try:
            server_socket.settimeout(1.0)
            conn, addr = server_socket.accept()
            logger.info(f"日志客户端 {addr} 已连接")
            # 使用 makefile 包装为类文件对象，按行读取
            with conn.makefile('r', encoding='utf-8') as f:
                for line in f:
                    if not log_server_running:
                        break
                    log_message = line.strip()
                    if log_message:
                        pass
                        # logger.info(f"[NX日志] {log_message}")
            conn.close()
        except socket.timeout:
            continue
        except Exception as e:
            if log_server_running:
                logger.error(f"日志服务器错误: {e}")
    server_socket.close()
    logger.info("日志服务器已停止")
    
def stop_log_server():
    """停止日志服务器"""
    global log_server_running
    log_server_running = False
    if log_server_thread:
        log_server_thread.join(timeout=2)


def validate_pareto_predictions(X_pareto, F_pareto, pred_stress, model, design_vars, 
                                objective_vars, bounds, iteration, stress_limit=20e6):
    """
    从预测前沿中选择15个点进行验证
    
    选择策略：
    - 5个质量最小的
    - 5个变形最小的  
    - 5个归一化距离原点最近的（在约束边界内的）
    
    Args:
        X_pareto: 预测Pareto前沿的设计变量
        F_pareto: 预测Pareto前沿的目标函数值
        pred_stress: 预测的应力值
        model: 代理模型
        design_vars: 设计变量名称列表
        objective_vars: 目标变量名称列表
        bounds: 设计变量边界
        iteration: 当前迭代次数
        stress_limit: 应力约束限制
        
    Returns:
        dict: 包含验证结果和统计信息
    """
    from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
    
    logger.info(f"开始Pareto前沿验证，迭代 {iteration}")
    
    # 筛选满足应力约束的点
    feasible_mask = pred_stress <= stress_limit
    X_feasible = X_pareto[feasible_mask]
    F_feasible = F_pareto[feasible_mask]
    stress_feasible = pred_stress[feasible_mask]
    
    if len(X_feasible) == 0:
        logger.warning("没有满足应力约束的点，跳过验证")
        return None
    
    logger.info(f"满足应力约束的点数: {len(X_feasible)}")
    
    # 选择策略
    selected_indices = []
    selection_reasons = []
    
    # 1. 选择5个质量最小的点
    mass_idx = objective_vars[0]  # 假设第一个目标是质量
    mass_sorted = np.argsort(F_feasible[:, 0])
    for i in range(min(5, len(mass_sorted))):
        idx = mass_sorted[i]
        if idx not in selected_indices:
            selected_indices.append(idx)
            selection_reasons.append(f"质量最小_{i+1}")
    
    # 2. 选择5个变形最小的点
    deform_idx = objective_vars[1]  # 假设第二个目标是变形
    deform_sorted = np.argsort(F_feasible[:, 1])
    for i in range(min(5, len(deform_sorted))):
        idx = deform_sorted[i]
        if idx not in selected_indices:
            selected_indices.append(idx)
            selection_reasons.append(f"变形最小_{i+1}")
    
    # 3. 选择5个归一化距离原点最近的点
    # 归一化到[0,1]范围
    F_normalized = (F_feasible - F_feasible.min(axis=0)) / (F_feasible.max(axis=0) - F_feasible.min(axis=0) + 1e-10)
    distances = np.sqrt(np.sum(F_normalized**2, axis=1))
    distance_sorted = np.argsort(distances)
    
    count = 0
    for i in range(len(distance_sorted)):
        idx = distance_sorted[i]
        if idx not in selected_indices:
            selected_indices.append(idx)
            selection_reasons.append(f"距离原点最近_{count+1}")
            count += 1
            if count >= 5:
                break
    
    # 如果不足15个点，补充剩余的点
    if len(selected_indices) < 15:
        remaining = [i for i in range(len(X_feasible)) if i not in selected_indices]
        for idx in remaining[:15-len(selected_indices)]:
            selected_indices.append(idx)
            selection_reasons.append(f"补充点")
    
    # 提选中的点
    X_selected = X_feasible[selected_indices]
    F_selected = F_feasible[selected_indices]
    stress_selected = stress_feasible[selected_indices]
    
    logger.info(f"选择了 {len(X_selected)} 个验证点")
    
    # 转换为参数列表
    params_list = []
    for x in X_selected:
        params_dict = {var: float(x[i]) for i, var in enumerate(design_vars)}
        params_list.append(params_dict)
    
    # 保存验证点到CSV文件
    validation_points_df = pd.DataFrame(params_list)
    validation_points_df['selection_reason'] = selection_reasons[:len(validation_points_df)]
    validation_points_df['predicted_mass'] = F_selected[:, 0]
    validation_points_df['predicted_deform'] = F_selected[:, 1]
    validation_points_df['predicted_stress'] = stress_selected
    validation_points_df.to_csv(f"data/validation_points_iter{iteration}.csv", index=False)
    logger.info(f"验证点已保存到: data/validation_points_iter{iteration}.csv")
    
    # 送去仿真
    logger.info("开始仿真验证点...")
    try:
        with time_context("validate_pareto_simulation", iteration=iteration, extra_info=f"points={len(params_list)}"):
            validation_results = simulate_custom_params(
                params_list, NX_EXPORT_ROOT,
                iteration_label=f"validation_iter{iteration}",
                csv_path=f"data/validation_points_iter{iteration}.csv"
            )
    except Exception as e:
        logger.error(f"验证点仿真失败: {e}")
        return None
    
    # 提取成功的仿真结果
    successful_results = validation_results[validation_results['success'] == True].copy()
    
    if len(successful_results) == 0:
        logger.warning("没有成功的仿真结果")
        return None
    
    logger.info(f"成功仿真 {len(successful_results)} 个验证点")
    
    # 比较预测值和真实值
    comparison_data = []
    for i in range(min(len(F_selected), len(successful_results))):
        pred_obj = F_selected[i]
        pred_stress_val = stress_selected[i]
        reason = selection_reasons[i] if i < len(selection_reasons) else f"验证点_{i+1}"
        
        result_row = successful_results.iloc[i]
        
        # 计算距离原点距离
        F_normalized = (F_feasible - F_feasible.min(axis=0)) / (F_feasible.max(axis=0) - F_feasible.min(axis=0) + 1e-10)
        distances = np.sqrt(np.sum(F_normalized**2, axis=1))
        distance_sorted = np.argsort(distances)
        nearest_5_indices = set(distance_sorted[:5])
        
        # 获取当前点在原始F_feasible中的索引
        original_idx = selected_indices[i]
        distance_to_origin = distances[original_idx]
        is_nearest_point = original_idx in nearest_5_indices
        
        comparison_data.append({
            'selection_reason': reason,
            'predicted_mass': pred_obj[0],
            'true_mass': result_row['mass_kg'],
            'predicted_deform': pred_obj[1], 
            'true_deform': result_row['max_deform_value'],
            'predicted_stress': pred_stress_val,
            'true_stress': result_row['max_stress_value'],
            'mass_error': abs(pred_obj[0] - result_row['mass_kg']),
            'deform_error': abs(pred_obj[1] - result_row['max_deform_value']),
            'stress_error': abs(pred_stress_val - result_row['max_stress_value']),
            'mass_rel_error': abs(pred_obj[0] - result_row['mass_kg']) / (result_row['mass_kg'] + 1e-10) * 100,
            'deform_rel_error': abs(pred_obj[1] - result_row['max_deform_value']) / (result_row['max_deform_value'] + 1e-10) * 100,
            'stress_rel_error': abs(pred_stress_val - result_row['max_stress_value']) / (result_row['max_stress_value'] + 1e-10) * 100,
            'distance_to_origin': distance_to_origin,
            'is_nearest_point': is_nearest_point,
        })
    
    comparison_df = pd.DataFrame(comparison_data)
    
    # 计算统计指标
    stats = {
        'iteration': iteration,
        'total_points': len(X_selected),
        'successful_points': len(successful_results),
        'mass_r2': r2_score(comparison_df['true_mass'], comparison_df['predicted_mass']),
        'mass_rmse': np.sqrt(mean_squared_error(comparison_df['true_mass'], comparison_df['predicted_mass'])),
        'mass_mae': mean_absolute_error(comparison_df['true_mass'], comparison_df['predicted_mass']),
        'mass_mape': np.mean(comparison_df['mass_rel_error']),
        'deform_r2': r2_score(comparison_df['true_deform'], comparison_df['predicted_deform']),
        'deform_rmse': np.sqrt(mean_squared_error(comparison_df['true_deform'], comparison_df['predicted_deform'])),
        'deform_mae': mean_absolute_error(comparison_df['true_deform'], comparison_df['predicted_deform']),
        'deform_mape': np.mean(comparison_df['deform_rel_error']),
        'stress_r2': r2_score(comparison_df['true_stress'], comparison_df['predicted_stress']),
        'stress_rmse': np.sqrt(mean_squared_error(comparison_df['true_stress'], comparison_df['predicted_stress'])),
        'stress_mae': mean_absolute_error(comparison_df['true_stress'], comparison_df['predicted_stress']),
        'stress_mape': np.mean(comparison_df['stress_rel_error']),
    }
    
    # 保存比较结果
    comparison_df.to_csv(f"data/validation_comparison_iter{iteration}.csv", index=False)
    
    # 保存统计结果
    stats_df = pd.DataFrame([stats])
    stats_df.to_csv(f"data/validation_stats_iter{iteration}.csv", index=False)
    
    # 打印统计信息
    logger.info(f"========== Pareto验证统计 (迭代 {iteration}) ==========")
    logger.info(f"验证点数: {stats['total_points']}, 成功: {stats['successful_points']}")
    logger.info(f"质量: R²={stats['mass_r2']:.4f}, RMSE={stats['mass_rmse']:.4f}, MAE={stats['mass_mae']:.4f}, MAPE={stats['mass_mape']:.2f}%")
    logger.info(f"变形: R²={stats['deform_r2']:.4f}, RMSE={stats['deform_rmse']:.4f}, MAE={stats['deform_mae']:.4f}, MAPE={stats['deform_mape']:.2f}%")
    logger.info(f"应力: R²={stats['stress_r2']:.4f}, RMSE={stats['stress_rmse']:.4f}, MAE={stats['stress_mae']:.4f}, MAPE={stats['stress_mape']:.2f}%")
    
    # 绘制预测vs真实散点图
    plot_validation_scatter(comparison_df, iteration)
    
    # 找出三种最值的样本
    extreme_points = find_extreme_points(comparison_df, successful_results, X_selected, selected_indices)
    
    return {
        'comparison_df': comparison_df,
        'stats': stats,
        'extreme_points': extreme_points,
        'successful_results': successful_results
    }


def find_extreme_points(comparison_df, successful_results, X_selected, selected_indices):
    """
    找出三种最值的样本：
    1. 质量最小的真实值
    2. 变形最小的真实值  
    3. 归一化距离原点最近的真实值
    
    Args:
        comparison_df: 比较数据
        successful_results: 成功的仿真结果
        X_selected: 选中的设计变量
        selected_indices: 选中的索引
        
    Returns:
        dict: 包含三种最值点的信息
    """
    # 1. 质量最小的点
    min_mass_idx = comparison_df['true_mass'].idxmin()
    min_mass_point = {
        'type': '质量最小',
        'true_mass': comparison_df.loc[min_mass_idx, 'true_mass'],
        'predicted_mass': comparison_df.loc[min_mass_idx, 'predicted_mass'],
        'true_deform': comparison_df.loc[min_mass_idx, 'true_deform'],
        'predicted_deform': comparison_df.loc[min_mass_idx, 'predicted_deform'],
        'true_stress': comparison_df.loc[min_mass_idx, 'true_stress'],
        'predicted_stress': comparison_df.loc[min_mass_idx, 'predicted_stress'],
        'design_vars': X_selected[min_mass_idx].tolist() if min_mass_idx < len(X_selected) else None,
        'selection_reason': comparison_df.loc[min_mass_idx, 'selection_reason']
    }
    
    # 2. 变形最小的点
    min_deform_idx = comparison_df['true_deform'].idxmin()
    min_deform_point = {
        'type': '变形最小',
        'true_mass': comparison_df.loc[min_deform_idx, 'true_mass'],
        'predicted_mass': comparison_df.loc[min_deform_idx, 'predicted_mass'],
        'true_deform': comparison_df.loc[min_deform_idx, 'true_deform'],
        'predicted_deform': comparison_df.loc[min_deform_idx, 'predicted_deform'],
        'true_stress': comparison_df.loc[min_deform_idx, 'true_stress'],
        'predicted_stress': comparison_df.loc[min_deform_idx, 'predicted_stress'],
        'design_vars': X_selected[min_deform_idx].tolist() if min_deform_idx < len(X_selected) else None,
        'selection_reason': comparison_df.loc[min_deform_idx, 'selection_reason']
    }
    
    # 3. 归一化距离原点最近的点
    true_values = comparison_df[['true_mass', 'true_deform']].values
    normalized_values = (true_values - true_values.min(axis=0)) / (true_values.max(axis=0) - true_values.min(axis=0) + 1e-10)
    distances = np.sqrt(np.sum(normalized_values**2, axis=1))
    min_distance_idx = comparison_df.index[distances.argmin()]
    
    min_distance_point = {
        'type': '距离原点最近',
        'true_mass': comparison_df.loc[min_distance_idx, 'true_mass'],
        'predicted_mass': comparison_df.loc[min_distance_idx, 'predicted_mass'],
        'true_deform': comparison_df.loc[min_distance_idx, 'true_deform'],
        'predicted_deform': comparison_df.loc[min_distance_idx, 'predicted_deform'],
        'true_stress': comparison_df.loc[min_distance_idx, 'true_stress'],
        'predicted_stress': comparison_df.loc[min_distance_idx, 'predicted_stress'],
        'design_vars': X_selected[min_distance_idx].tolist() if min_distance_idx < len(X_selected) else None,
        'selection_reason': comparison_df.loc[min_distance_idx, 'selection_reason']
    }
    
    extreme_points = {
        'min_mass': min_mass_point,
        'min_deform': min_deform_point,
        'min_distance': min_distance_point
    }
    
    # 打印最值点信息
    logger.info("========== 三种最值点 ==========")
    for point_type, point_data in extreme_points.items():
        logger.info(f"{point_data['type']}:")
        logger.info(f"  选择原因: {point_data['selection_reason']}")
        logger.info(f"  质量: 预测={point_data['predicted_mass']:.4f}, 真实={point_data['true_mass']:.4f}, 误差={abs(point_data['predicted_mass']-point_data['true_mass']):.4f}")
        logger.info(f"  变形: 预测={point_data['predicted_deform']:.4f}, 真实={point_data['true_deform']:.4f}, 误差={abs(point_data['predicted_deform']-point_data['true_deform']):.4f}")
        logger.info(f"  应力: 预测={point_data['predicted_stress']:.4f}, 真实={point_data['true_stress']:.4f}, 误差={abs(point_data['predicted_stress']-point_data['true_stress']):.4f}")
    
    return extreme_points


if __name__ == "__main__":
    main()