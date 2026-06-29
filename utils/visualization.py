"""可视化模块 - 统一管理所有绘图函数"""

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import utils.logger as logger
from utils.plot_config import PlotConfig
logger = logger.setup_logger('visualization')

def find_pareto_front(df, objective_vars):
    """
    从 DataFrame 中找出 Pareto 前沿点的索引
    
    Args:
        df: DataFrame 包含目标变量
        objective_vars: 目标变量列表（假设都是最小化）
    
    Returns:
        Pareto 前沿点的索引列表
    """
    costs = df[objective_vars].values
    is_efficient = np.ones(costs.shape[0], dtype=bool)
    for i, c in enumerate(costs):
        if is_efficient[i]:
            is_efficient[is_efficient] = np.any(costs[is_efficient] < c, axis=1)
            is_efficient[i] = True
    return df.index[is_efficient]


def plot_convergence_history(hist_df, config: PlotConfig, width_ratio: str = '1'):
    """
    绘制收敛历史面板（2x3子图）
    
    Args:
        hist_df: 历史迭代记录 DataFrame
        config: PlotConfig 配置对象
        width_ratio: 页面宽度比例，如 '1', '1/2', '1/3'
    """
    fig, axes = plt.subplots(2, 3, figsize=config.get_figure_size(width_ratio, aspect_ratio=1.5))
    
    # 获取显示设置
    display_settings = config.apply_display_settings(axes[0,0])
    show_title = display_settings['show_title']
    show_legend = display_settings['show_legend']

    axes[0,0].plot(hist_df['iteration'], hist_df['best_mass_kg'], 'o-')
    if show_title:
        axes[0,0].set_title('最优质量 (kg)')
    axes[0,0].set_xlabel('迭代次数')

    axes[0,1].plot(hist_df['iteration'], hist_df['best_deform_m'], 'o-')
    if show_title:
        axes[0,1].set_title('最优变形 (m)')
    axes[0,1].set_xlabel('迭代次数')

    axes[0,2].plot(hist_df['iteration'], hist_df['hv'], 'o-')
    if show_title:
        axes[0,2].set_title('超体积')
    axes[0,2].set_xlabel('迭代次数')

    axes[1,0].plot(hist_df['iteration'], hist_df['r2_mass'], 'o-', label='质量')
    axes[1,0].plot(hist_df['iteration'], hist_df['r2_deform'], 's-', label='变形')
    if show_title:
        axes[1,0].set_title('模型 $R^2$')
    axes[1,0].set_xlabel('迭代次数')
    if show_legend:
        axes[1,0].legend()

    axes[1,1].plot(hist_df['iteration'], hist_df['pareto_size'], 'o-')
    if show_title:
        axes[1,1].set_title('帕累托前沿点数')
    axes[1,1].set_xlabel('迭代次数')

    axes[1,2].plot(hist_df['iteration'], hist_df['num_new_points'], 'o-')
    if show_title:
        axes[1,2].set_title('新增采样点')
    axes[1,2].set_xlabel('迭代次数')

    plt.tight_layout()
    config.save_figure(fig, 'convergence_history')
    plt.close(fig)


def plot_search_trajectory(all_results, model, design_vars, config: PlotConfig, width_ratio: str = '1'):
    """
    绘制设计空间搜索轨迹图
    
    Args:
        all_results: 所有结果 DataFrame
        model: SurrogateModel 实例
        design_vars: 设计变量列表
        config: PlotConfig 配置对象
        width_ratio: 页面宽度比例，如 '1', '1/2', '1/3'
    """
    # 确保 source 列存在
    if 'source' not in all_results.columns:
        all_results['source'] = 'doe'

    # 计算重要性（使用模型的 _extract_length_scale 方法）
    lengths = model._extract_length_scale(model.models['mass_kg'].kernel_)
    
    if lengths is None:
        # 如果提取失败，使用默认值（均匀重要性）
        lengths = np.ones(len(design_vars))
    
    if np.isscalar(lengths):
        lengths = np.full(len(design_vars), lengths)
    importance = 1.0 / (lengths + 1e-12)
    top2_idx = np.argsort(importance)[-2:][::-1]
    v1, v2 = top2_idx[0], top2_idx[1]

    X_all = all_results[design_vars].values
    init_mask = all_results['source'] == 'doe'
    success_mask = all_results['success'] == True
    feasible_mask = success_mask & (all_results['max_stress_value'] <= 20e6)
    feasible_all = all_results[feasible_mask]

    # 在可行解中寻找 Pareto 前沿
    if len(feasible_all) >= 2:
        pareto_idx = find_pareto_front(feasible_all, ['mass_kg', 'max_deform_value'])
    else:
        pareto_idx = feasible_all.index

    # 生成预测等高线
    x1_min, x1_max = X_all[:, v1].min(), X_all[:, v1].max()
    x2_min, x2_max = X_all[:, v2].min(), X_all[:, v2].max()
    g1, g2 = np.meshgrid(np.linspace(x1_min, x1_max, 50), 
                         np.linspace(x2_min, x2_max, 50))
    X_grid = np.tile(X_all.mean(axis=0), (g1.size, 1))
    X_grid[:, v1] = g1.ravel()
    X_grid[:, v2] = g2.ravel()
    
    pred = model.models['mass_kg'].predict(model.scaler_X.transform(X_grid), return_std=False)
    pred_mass = model.scaler_y_dict['mass_kg'].inverse_transform(pred.reshape(-1, 1)).ravel().reshape(g1.shape)

    # 绘图
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=1.0))
    ct = ax.contour(g1, g2, pred_mass, levels=15, cmap='viridis', alpha=0.7)
    ax.clabel(ct, inline=True)
    ax.scatter(X_all[init_mask, v1], X_all[init_mask, v2], 
               s=config.get_scatter_size(width_ratio), c='blue', marker='o', label='初始LHS样本')
    if not init_mask.all():
        ax.scatter(X_all[~init_mask, v1], X_all[~init_mask, v2], 
                   s=config.get_scatter_size(width_ratio), c='red', marker='x', label='SAEA加点')
    
    success_all = all_results[success_mask]
    ax.scatter(success_all.loc[pareto_idx][design_vars[v1]].values,
               success_all.loc[pareto_idx][design_vars[v2]].values,
               c='magenta', marker='*', s=100, label='最终帕累托前沿')
    
    ax.set_xlabel(design_vars[v1])
    ax.set_ylabel(design_vars[v2])
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title('SAEA搜索轨迹')
    if display_settings['show_legend']:
        ax.legend()
    
    plt.tight_layout()
    config.save_figure(fig, 'search_trajectory')
    plt.close(fig)


def plot_initial_lhs(X_all, init_mask, design_vars, v1, v2, config: PlotConfig, width_ratio: str = '1'):
    """
    绘制初始LHS样本分布图
    
    Args:
        X_all: 所有设计点数组
        init_mask: 初始样本掩码
        design_vars: 设计变量列表
        v1, v2: 最重要的两个变量索引
        config: PlotConfig 配置对象
        width_ratio: 页面宽度比例，如 '1', '1/2', '1/3'
    """
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=1.0))
    ax.scatter(X_all[init_mask, v1], X_all[init_mask, v2], 
               s=config.get_scatter_size(width_ratio), c='blue', alpha=0.7, edgecolors='k')
    ax.set_xlabel(design_vars[v1])
    ax.set_ylabel(design_vars[v2])
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title('初始LHS样本分布')
    
    plt.tight_layout()
    config.save_figure(fig, 'initial_lhs')
    plt.close(fig)


def plot_final_pareto(all_results, design_vars, config: PlotConfig, width_ratio: str = '1'):
    """
    绘制最终Pareto前沿图（目标空间）
    
    Args:
        all_results: 所有结果 DataFrame
        design_vars: 设计变量列表
        config: PlotConfig 配置对象
        width_ratio: 页面宽度比例，如 '1', '1/2', '1/3'
    """
    # 确保 source 列存在
    if 'source' not in all_results.columns:
        all_results['source'] = 'doe'

    success_mask = all_results['success'] == True
    feasible_mask = success_mask & (all_results['max_stress_value'] <= 20e6)
    feasible_all = all_results[feasible_mask]
    init_mask = all_results['source'] == 'doe'

    # 在可行解中寻找 Pareto 前沿
    if len(feasible_all) >= 2:
        pareto_idx = find_pareto_front(feasible_all, ['mass_kg', 'max_deform_value'])
        pareto_final = feasible_all.loc[pareto_idx]
    else:
        pareto_final = feasible_all

    success_all = all_results[success_mask]
    
    # 绘图
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=1.0))
    ax.scatter(success_all['mass_kg'], success_all['max_deform_value'], 
               s=config.get_scatter_size(width_ratio), c='gray', alpha=0.5, label='所有可行点')
    
    # 初始 DOE 点
    init_success = all_results[init_mask & success_mask]
    ax.scatter(init_success['mass_kg'], init_success['max_deform_value'], 
               s=config.get_scatter_size(width_ratio), c='blue', label='初始LHS')
    
    # SAEA 加点
    saea_success = all_results[~init_mask & success_mask]
    if len(saea_success) > 0:
        ax.scatter(saea_success['mass_kg'], saea_success['max_deform_value'], 
                   s=config.get_scatter_size(width_ratio), c='red', marker='x', label='SAEA加点')
    
    ax.scatter(pareto_final['mass_kg'], pareto_final['max_deform_value'], 
               c='magenta', marker='*', s=100, label='帕累托前沿')
    
    ax.set_xlabel('质量 (kg)')
    ax.set_ylabel('最大变形 (m)')
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title('最终帕累托前沿')
    if display_settings['show_legend']:
        ax.legend()
    
    plt.tight_layout()
    config.save_figure(fig, 'final_pareto')
    plt.close(fig)


def plot_improvement_mass(config: PlotConfig, hist_path='./history_iterations.csv', width_ratio: str = '1'):
    """
    绘制迭代改进量柱状图
    
    Args:
        config: PlotConfig 配置对象
        hist_path: 历史记录文件路径
        width_ratio: 页面宽度比例，如 '1', '1/2', '1/3'
    """
    if os.path.exists(hist_path):
        hist_df = pd.read_csv(hist_path)
    else:
        print(f"警告: {hist_path} 不存在，跳过读取")
        return

    hist_df['mass_improvement'] = hist_df['best_mass_kg'].diff().fillna(0)
    
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=2.0))
    ax.bar(hist_df['iteration'], hist_df['mass_improvement'], color='blue', alpha=0.7)
    ax.set_xlabel('迭代次数')
    ax.set_ylabel('Δ 最优质量 (kg)')
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title('迭代改进量 - 质量')
    
    plt.tight_layout()
    config.save_figure(fig, 'improvement_mass')
    plt.close(fig)


def plot_rmse_convergence(config: PlotConfig, hist_path='./history_iterations.csv', width_ratio: str = '1'):
    """
    绘制代理模型RMSE收敛图
    
    Args:
        config: PlotConfig 配置对象
        hist_path: 历史记录文件路径
        width_ratio: 页面宽度比例，如 '1', '1/2', '1/3'
    """
    if os.path.exists(hist_path):
        hist_df = pd.read_csv(hist_path)
    else:
        print(f"警告: {hist_path} 不存在，跳过读取")
        return

    if 'rmse_mass' in hist_df.columns:
        fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=2.0))
        ax.plot(hist_df['iteration'], hist_df['rmse_mass'], 'o-', label='质量')
        ax.plot(hist_df['iteration'], hist_df['rmse_deform'], 's-', label='变形')
        ax.set_xlabel('迭代次数')
        ax.set_ylabel('RMSE')
        
        display_settings = config.apply_display_settings(ax)
        if display_settings['show_title']:
            ax.set_title('代理模型RMSE收敛')
        if display_settings['show_legend']:
            ax.legend()
        
        plt.tight_layout()
        config.save_figure(fig, 'rmse_convergence')
        plt.close(fig)


def plot_all_results(all_results, model, design_vars, hist_df, config: PlotConfig):
    """
    绘制所有结果图表的便捷函数
    
    Args:
        all_results: 所有结果 DataFrame
        model: SurrogateModel 实例
        design_vars: 设计变量列表
        hist_df: 历史迭代记录 DataFrame
        config: PlotConfig 配置对象
    """
    plot_convergence_history(hist_df, config)
    plot_search_trajectory(all_results, model, design_vars, config)
    plot_final_pareto(all_results, design_vars, config)
    plot_improvement_mass(config)
    plot_rmse_convergence(config)


# ========== 验证相关绘图 ==========

def plot_validation_scatter(comparison_df, iteration, config: PlotConfig = None, width_ratio: str = '1/3'):
    """
    绘制预测vs真实值散点图
    
    Args:
        comparison_df: 比较数据 DataFrame
        iteration: 迭代次数
        config: PlotConfig 配置对象，默认为紧凑预设
        width_ratio: 页面宽度比例，如 '1', '1/2', '1/3'
    """
    from utils.plot_config import PlotPresets
    
    if config is None:
        config = PlotPresets.compact()
    
    objectives = [
        ('mass', '质量', 'kg'),
        ('deform', '变形', 'mm'),
        ('stress', '应力', 'Pa')
    ]
    
    for idx, (prefix, label, unit) in enumerate(objectives):
        fig_width, fig_height = config.get_figure_size(width_ratio)
        fig, ax = plt.subplots(1, 1, figsize=(fig_width, fig_height))
        
        true_key = f'true_{prefix}'
        pred_key = f'predicted_{prefix}'
        
        ax.scatter(comparison_df[true_key], comparison_df[pred_key], s=config.get_scatter_size(width_ratio))
        
        min_val = min(comparison_df[true_key].min(), comparison_df[pred_key].min())
        max_val = max(comparison_df[true_key].max(), comparison_df[pred_key].max())
        ax.plot([min_val, max_val], [min_val, max_val], 'r--', label='理想预测')
        
        from sklearn.metrics import r2_score
        r2 = r2_score(comparison_df[true_key], comparison_df[pred_key])
        
        display_settings = config.apply_display_settings(ax)
        
        if display_settings['show_axis_labels']:
            ax.set_xlabel(f'真实{label} ({unit})')
            ax.set_ylabel(f'预测{label} ({unit})')
        
        if display_settings['show_title']:
            ax.set_title(f'{label}预测 vs 真实\nR² = {r2:.4f}')
        
        if display_settings['show_legend']:
            ax.legend()
        
        plt.tight_layout()
        base_name = f'validation_scatter_{prefix}_iter{iteration}'
        config.save_figure(fig, base_name)
        plt.close(fig)


def plot_pareto_with_extremes(all_results, objective_vars, extreme_points, 
                               iteration, stress_limit=20e6, config: PlotConfig = None,
                               width_ratio: str = '1'):
    """
    在真实Pareto前沿图上标记三种最值点
    
    Args:
        all_results: 所有仿真结果
        objective_vars: 目标变量名称
        extreme_points: 三种最值点信息
        iteration: 迭代次数
        stress_limit: 应力约束限制
        config: PlotConfig 配置对象
        width_ratio: 页面宽度比例，如 '1', '1/2', '1/3'
    """
    from utils.logger import setup_logger
    logger = setup_logger("visualization")
    
    if config is None:
        config = PlotConfig()
    
    feasible = all_results[(all_results['success'] == True) & 
                          (all_results['max_stress_value'] <= stress_limit)]
    
    if len(feasible) == 0:
        logger.warning("没有可行解，无法绘制Pareto前沿")
        return
    
    objectives = feasible[objective_vars].values
    
    from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
    nds = NonDominatedSorting()
    fronts = nds.do(objectives)
    pareto_front = objectives[fronts[0]]
    
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=1.0))
    
    ax.scatter(objectives[:, 0], objectives[:, 1], alpha=0.3, 
               s=config.get_scatter_size(width_ratio), c='gray', label='所有可行解')
    ax.scatter(pareto_front[:, 0], pareto_front[:, 1], alpha=0.8, 
               s=config.get_scatter_size(width_ratio), c='blue', label='Pareto前沿')
    
    colors = ['red', 'green', 'orange']
    markers = ['*', 's', '^']
    
    for (point_type, point_data), color, marker in zip(extreme_points.items(), colors, markers):
        ax.scatter(point_data['true_mass'], point_data['true_deform'], 
                  s=200, c=color, marker=marker, edgecolors='black', linewidths=2,
                  label=f"{point_data['type']}", zorder=10)
        
        ax.annotate(point_data['type'], 
                   (point_data['true_mass'], point_data['true_deform']),
                   xytext=(10, 10), textcoords='offset points',
                   bbox=dict(boxstyle='round,pad=0.5', facecolor=color, alpha=0.7))
    
    ax.set_xlabel(objective_vars[0])
    ax.set_ylabel(objective_vars[1])
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title(f'真实Pareto前沿与最值点 (迭代 {iteration})')
    if display_settings['show_legend']:
        ax.legend()
    
    plt.tight_layout()
    base_name = f'pareto_with_extremes_iter{iteration}'
    config.save_figure(fig, base_name)
    plt.close(fig)


# ========== Pareto 前沿相关绘图 ==========

def _is_pareto_efficient(costs):
    """判断 Pareto 有效点（越小越好）"""
    is_efficient = np.ones(costs.shape[0], dtype=bool)
    for i, c in enumerate(costs):
        if is_efficient[i]:
            is_efficient[is_efficient] = np.any(costs[is_efficient] < c, axis=1)
            is_efficient[i] = True
    return is_efficient


def plot_pareto_front(all_results, objective_vars, stress_limit, iteration, 
                      save_dir="./pareto_plots", save_formats=['svg', 'png'], 
                      config: PlotConfig = None, width_ratio: str = '1'):
    """
    绘制当前所有有效结果的 Pareto 前沿（应力约束）
    
    Args:
        all_results: 至少包含 mass_kg, max_deform_value, max_stress_value, success
        objective_vars: 两个目标变量名
        stress_limit: 应力约束上限
        iteration: 当前迭代轮次
        save_dir: 保存目录
        save_formats: 要保存的格式
        config: PlotConfig 配置对象
        width_ratio: 页面宽度比例，如 '1', '1/2', '1/3'
    """
    from utils.logger import setup_logger
    logger = setup_logger("visualization")
    
    if config is None:
        config = PlotConfig()
    
    config.save_dir = save_dir
    os.makedirs(config.save_dir, exist_ok=True)
    
    feasible = all_results[(all_results['success'] == True) & 
                           (all_results['max_stress_value'] <= stress_limit)].copy()
    if feasible.empty:
        logger.info(f"Iteration {iteration}: 没有满足应力约束的点，跳过绘图")
        return
    
    costs = feasible[objective_vars].values
    pareto_mask = _is_pareto_efficient(costs)
    pareto_points = feasible[pareto_mask]
    non_pareto = feasible[~pareto_mask]
    
    plt.figure(figsize=config.get_figure_size(width_ratio, aspect_ratio=1.0), facecolor='none')
    ax = plt.gca()
    ax.set_facecolor('none')
    
    ax.scatter(non_pareto['mass_kg'], non_pareto['max_deform_value'], 
               s=config.get_scatter_size(width_ratio), c='lightgray', label='可行非前沿点', alpha=0.6)
    ax.scatter(pareto_points['mass_kg'], pareto_points['max_deform_value'], 
               s=config.get_scatter_size(width_ratio), c='red', edgecolors='k', label='帕累托前沿(真实)')
    
    best_mass = feasible.loc[feasible['mass_kg'].idxmin()]
    ax.scatter(best_mass['mass_kg'], best_mass['max_deform_value'], 
               marker='*', s=200, c='gold', edgecolors='black', label='最小质量点')
    
    best_deform = feasible.loc[feasible['max_deform_value'].idxmin()]
    ax.scatter(best_deform['mass_kg'], best_deform['max_deform_value'], 
               marker='^', s=150, c='lime', edgecolors='black', label='最小变形点')
    
    ax.set_xlabel('质量 (kg)')
    ax.set_ylabel('最大变形 (m)')
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title(f'帕累托前沿 – 第 {iteration} 轮')
    if display_settings['show_legend']:
        ax.legend()
    
    base_name = f'pareto_front_iter{iteration}'
    config.save_figure(plt.gcf(), base_name)
    plt.close()


def plot_combined_pareto(all_results, objective_vars, constraints, iteration,
                         F_pareto_pred=None, G_pareto_pred=None,
                         save_dir="./pareto_plots", show_plot=False,
                         config: PlotConfig = None, width_ratio: str = '1/2',
                         model_name: str = None):
    """
    合并绘制真实帕累托前沿和预测帕累托前沿，支持多约束自动提取应力（若有）。

    Args:
        all_results: 真实仿真结果数据 (DataFrame)
        objective_vars: 目标变量名列表，假设前两个用于二维绘图
        constraints: 约束列表，每个元素包含 name, limit, type 等
        iteration: 当前迭代轮次
        F_pareto_pred: 预测的帕累托前沿目标值，形状 (n_points, len(objective_vars))
        G_pareto_pred: 预测的约束值（物理单位），形状 (n_points, len(constraints))
        save_dir: 保存目录
        show_plot: 是否显示图形
        config: PlotConfig 配置对象
        model_name: 模型名称，用于文件命名前缀
    """
    from utils.logger import setup_logger
    logger = setup_logger("visualization")
    
    if config is None:
        config = PlotConfig()
    
    config.save_dir = save_dir
    os.makedirs(config.save_dir, exist_ok=True)
    
    # 提取应力约束信息（如果有）
    stress_limit = None
    stress_col = None
    for con in constraints:
        if con['name'] == 'max_stress_value':
            stress_limit = con['limit']
            stress_col = con['name']
            break
    
    # 真实数据的可行点筛选：成功 + 所有约束满足
    feasible_mask = all_results['success'] == True
    for con in constraints:
        col = con['name']
        limit = con['limit']
        feasible_mask &= (all_results[col] <= limit)   # 假设所有约束为 <=
    feasible = all_results[feasible_mask].copy()
    
    # 获取二维目标变量名称
    obj_x = objective_vars[0]
    obj_y = objective_vars[1]
    
    # 提取真实可行点的 Pareto 前沿
    pareto_points_real = None
    non_pareto = None
    if not feasible.empty:
        costs = feasible[[obj_x, obj_y]].values
        pareto_mask = _is_pareto_efficient(costs)
        pareto_points_real = feasible[pareto_mask]
        non_pareto = feasible[~pareto_mask]
    
    # 开始绘图
    plt.figure(figsize=config.get_figure_size(width_ratio, aspect_ratio=1.4), facecolor='none')
    ax = plt.gca()
    ax.set_facecolor('none')
    # 在函数开头定义中文映射（或从配置读取）
    name_map = {
        'mass_kg': '质量',
        'max_deform_value': '变形'
    }
    # 真实数据绘图
    if not feasible.empty:
        ax.scatter(non_pareto[obj_x], non_pareto[obj_y],
                   s=config.get_scatter_size(width_ratio), c="#796262", edgecolors='#a0a0a0', linewidths=0.3,
                   label='可行非前沿点(真实)', alpha=0.7)
        ax.scatter(pareto_points_real[obj_x], pareto_points_real[obj_y],
                   s=config.get_scatter_size(width_ratio), c='#e74c3c', edgecolors='k', linewidths=0.3,
                   label='帕累托前沿(真实)', zorder=3)
        
        best_mass = feasible.loc[feasible[obj_x].idxmin()]
        ax.scatter(best_mass[obj_x], best_mass[obj_y],
                marker='*', s=config.get_scatter_size(width_ratio) * 4, c='#f1c40f', edgecolors='black',
                linewidths=0.3, label=f"最小{name_map.get(obj_x, obj_x)}点(真实)", zorder=5)

        best_deform = feasible.loc[feasible[obj_y].idxmin()]
        ax.scatter(best_deform[obj_x], best_deform[obj_y],
                marker='^', s=config.get_scatter_size(width_ratio) * 3, c='#2ecc71', edgecolors='black',
                linewidths=0.3, label=f"最小{name_map.get(obj_y, obj_y)}点(真实)", zorder=5)
    else:
        logger.warning(f"Iteration {iteration}: 没有真实可行点")
    
    # 预测前沿绘图
    if F_pareto_pred is not None and len(F_pareto_pred) > 0:
        x_pred = F_pareto_pred[:, 0]
        y_pred = F_pareto_pred[:, 1]
        
        # 如果有约束预测值且找到了应力约束，则根据应力值着色
        if G_pareto_pred is not None and stress_limit is not None:
            # 找到应力约束在 G_pareto_pred 中的列索引
            stress_idx = None
            for i, con in enumerate(constraints):
                if con['name'] == 'max_stress_value':
                    stress_idx = i
                    break
            if stress_idx is not None:
                stress_pred = G_pareto_pred[:, stress_idx]
                over_limit_mask = stress_pred > stress_limit
                feasible_mask_pred = ~over_limit_mask
            else:
                # 没找到应力约束，默认全部视为可行
                feasible_mask_pred = np.ones(len(x_pred), dtype=bool)
                over_limit_mask = np.zeros(len(x_pred), dtype=bool)
        else:
            # 没有约束预测值，默认全部视为可行
            feasible_mask_pred = np.ones(len(x_pred), dtype=bool)
            over_limit_mask = np.zeros(len(x_pred), dtype=bool)
        
        if feasible_mask_pred.sum() > 0:
            ax.scatter(x_pred[feasible_mask_pred], y_pred[feasible_mask_pred],
                       s=config.get_scatter_size(width_ratio), c='none', edgecolors='#3498db', linewidth=0.5,
                       label=f'预测前沿(可行, ≤{stress_limit/1e6:.0f}MPa)' if stress_limit else '预测前沿(可行)',
                       zorder=4)
        
        if over_limit_mask.sum() > 0 and stress_limit is not None:
            ax.scatter(x_pred[over_limit_mask], y_pred[over_limit_mask],
                       s=config.get_scatter_size(width_ratio), c='none', edgecolors='#e67e22', marker='^', linewidth=0.5,
                       label=f'预测前沿(超限, >{stress_limit/1e6:.0f}MPa)', zorder=4)
        
        # 找出预测前沿中归一化距离最近的点（最优折衷）
        current_min = F_pareto_pred.min(axis=0)
        current_max = F_pareto_pred.max(axis=0)
        range_diff = current_max - current_min + 1e-10
        F_equal = (F_pareto_pred - current_min) / range_diff
        distances = np.linalg.norm(F_equal, axis=1)
        min_idx = np.argmin(distances)
        ax.scatter(x_pred[min_idx], y_pred[min_idx],
                   marker='D', s=config.get_scatter_size(width_ratio) * 2, c='#9b59b6', edgecolors='black',
                   linewidths=0.1, label=f'预测最优(归一化最近)', zorder=6)
    
    # 轴标签（可以加入单位，需要从 input/output 配置获取，这里简化）
    ax.set_xlabel('质量 (kg)')
    ax.set_ylabel('最大变形 (m)')
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title(f'帕累托前沿对比 – 第 {iteration} 轮')
    if display_settings['show_legend']:
        ax.legend(loc='upper right')
    
    # 自动调整坐标轴范围
    all_x = []
    all_y = []
    if not feasible.empty:
        all_x.extend(feasible[obj_x].values)
        all_y.extend(feasible[obj_y].values)
    if F_pareto_pred is not None and len(F_pareto_pred) > 0:
        all_x.extend(F_pareto_pred[:, 0])
        all_y.extend(F_pareto_pred[:, 1])
    if all_x:
        x_min, x_max = min(all_x), max(all_x)
        y_min, y_max = min(all_y), max(all_y)
        x_pad = (x_max - x_min) * 0.1 if (x_max - x_min) > 0 else 0.1
        y_pad = (y_max - y_min) * 0.1 if (y_max - y_min) > 0 else 0.001
        ax.set_xlim(x_min - x_pad, x_max + x_pad)
        ax.set_ylim(y_min - y_pad, y_max + y_pad)
    
    base_name = f'combined_pareto_iter{iteration}' if iteration > 0 else 'combined_pareto_initial'
    if model_name:
        base_name = f'{model_name}_{base_name}'
    config.save_figure(plt.gcf(), base_name)
    
    if show_plot:
        plt.show()
    plt.close()

def plot_predicted_pareto(F_pareto, iteration, save_dir="./pareto_plots",
                          title=None, show_plot=False, stress_values=None, 
                          stress_limit=20e6, config: PlotConfig = None,
                          width_ratio: str = '1', model_name=None):
    """
    绘制真实物理值帕累托前沿
    
    Args:
        F_pareto: 真实物理目标值 (n_points, 2)
        iteration: 当前迭代轮次
        save_dir: 保存目录
        title: 图表标题
        show_plot: 是否显示图形
        stress_values: 应力值数组
        stress_limit: 应力限制
        config: PlotConfig 配置对象
        width_ratio: 页面宽度比例，如 '1', '1/2', '1/3'
        model_name: 模型名称，用于文件名区分
    """
    from utils.logger import setup_logger
    logger = setup_logger("visualization")
    
    if config is None:
        config = PlotConfig()
    
    if F_pareto is None or len(F_pareto) == 0:
        logger.warning(f"第 {iteration} 轮: F_pareto 为空，跳过绘图")
        return
    
    if F_pareto.ndim != 2 or F_pareto.shape[1] != 2:
        logger.warning(f"第 {iteration} 轮: 当前绘图仅支持两个目标，跳过")
        return
    
    config.save_dir = save_dir
    os.makedirs(config.save_dir, exist_ok=True)
    
    x_real = F_pareto[:, 0]
    y_real = F_pareto[:, 1]
    
    current_min = F_pareto.min(axis=0)
    current_max = F_pareto.max(axis=0)
    range_diff = current_max - current_min + 1e-10
    F_equal = (F_pareto - current_min) / range_diff
    distances = np.linalg.norm(F_equal, axis=1)
    min_idx = np.argmin(distances)
    
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=1.0))
    
    has_stress = stress_values is not None and len(stress_values) == len(F_pareto)
    if has_stress:
        over_limit_mask = stress_values > stress_limit
        
        ax.scatter(x_real, y_real, s=config.get_scatter_size(width_ratio), c='gray', alpha=0.3, label='帕累托点')
        
        feasible_mask = ~over_limit_mask
        if feasible_mask.sum() > 0:
            ax.scatter(x_real[feasible_mask], y_real[feasible_mask], 
                        s=config.get_scatter_size(width_ratio), c='blue', alpha=0.6, 
                        label=f'可行点 (<={stress_limit/1e6:.0f}MPa)')
        
        if over_limit_mask.sum() > 0:
            ax.scatter(x_real[over_limit_mask], y_real[over_limit_mask], 
                        s=config.get_scatter_size(width_ratio), c='red', alpha=0.8, marker='^', 
                        label=f'超限点 (> {stress_limit/1e6:.0f}MPa)')
    else:
        ax.scatter(x_real, y_real, s=config.get_scatter_size(width_ratio), c='blue', alpha=0.6, label='帕累托点')
    
    ax.scatter(x_real[min_idx], y_real[min_idx], s=config.get_scatter_size(width_ratio) * 4, c='orange', edgecolors='black',
                marker='*', label=f'归一化最近点(索引={min_idx})')
    
    ax.set_xlabel('质量 (kg)')
    ax.set_ylabel('最大变形 (m)')
    
    # 应用显示设置
    display_settings = config.apply_display_settings(ax)
    
    if display_settings['show_title']:
        ax.set_title(title or f'预测帕累托前沿 (第 {iteration} 轮)')
    if display_settings['show_legend']:
        ax.legend()
    
    x_min, x_max = x_real.min(), x_real.max()
    y_min, y_max = y_real.min(), y_real.max()
    x_pad = (x_max - x_min) * 0.1 if (x_max - x_min) > 0 else 0.1
    y_pad = (y_max - y_min) * 0.1 if (y_max - y_min) > 0 else 0.001
    ax.set_xlim(x_min - x_pad, x_max + x_pad)
    ax.set_ylim(y_min - y_pad, y_max + y_pad)
    
    # 根据模型名称生成不同的文件名
    if model_name:
        base_name = f'predicted_pareto_{model_name.lower()}_iter{iteration}' if iteration > 0 else f'predicted_pareto_{model_name.lower()}_initial'
    else:
        base_name = f'predicted_pareto_iter{iteration}' if iteration > 0 else 'predicted_pareto_initial'
    config.save_figure(fig, base_name)
    
    if show_plot:
        plt.show()
    plt.close()


def plot_colored_pareto(F_pareto, stress_values, iteration, save_dir="./pareto_plots",
                        show_plot=False, config: PlotConfig = None,
                        width_ratio: str = '1/2', model_name=None):
    """
    绘制彩色帕累托前沿图：质量 vs 变形，应力用颜色表示（美观版）
    """
    if config is None:
        config = PlotConfig()
    
    if F_pareto is None or len(F_pareto) == 0:
        return
    
    config.save_dir = save_dir
    os.makedirs(config.save_dir, exist_ok=True)
    
    x_pred = F_pareto[:, 0]  # 质量
    y_pred = F_pareto[:, 1]  # 变形
    
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=1.2))
    
    # 创建自定义颜色映射：蓝 -> 绿 -> 红（无白色中间色）
    from matplotlib.colors import LinearSegmentedColormap
    # 蓝→青→绿→黄→橙→红，高饱和但不刺眼，和图里风格对齐
    colors = [
        (0.0, 0.2, 0.8),   # 深蓝（低应力）
        (0.0, 0.7, 0.9),   # 亮青色
        (0.2, 0.8, 0.6),   # 柔和的青绿色
        (0.9, 0.8, 0.2),   # 暖黄色
        (1.0, 0.5, 0.0),   # 橙色
        (0.9, 0.1, 0.1)    # 暗红色（高应力）
    ]
    custom_cmap = LinearSegmentedColormap.from_list('VividRainbow', colors, N=256)

    scatter = ax.scatter(
        x_pred, y_pred, 
        s=config.get_scatter_size(width_ratio) * 1.2, 
        c=stress_values, 
        cmap=custom_cmap,
        alpha=0.95,  # 稍微提高一点不透明度，颜色更鲜亮
        edgecolors='none',  # 去掉描边，和图里的圆润感一致
        zorder=2
    )
    
    # 添加颜色条
    cbar = plt.colorbar(scatter, ax=ax, orientation='vertical', pad=0.1)
    
    # 应用显示设置
    disp = config.apply_display_settings(ax)
    
    # 根据配置标志设置轴标签
    if disp.get('show_axis_labels'):
        ax.set_xlabel('质量 (kg)', fontsize=12)
        ax.set_ylabel('变形 (m)', fontsize=12)
        cbar.set_label('应力 (Pa)', fontsize=12)
    
    # 根据配置标志设置标题
    if disp.get('show_title'):
        ax.set_title(f'预测帕累托前沿 (第 {iteration} 轮)', fontsize=14)
    
    # 标准坐标轴样式（不分离）
    ax.spines['right'].set_visible(False)
    ax.spines['top'].set_visible(False)
    
    # 优化网格（只显示水平网格）
    ax.grid(True, alpha=0.2, linestyle='--', axis='y')
    
    # 自动调整坐标轴范围（留边距）
    x_min, x_max = x_pred.min(), x_pred.max()
    y_min, y_max = y_pred.min(), y_pred.max()
    x_pad = (x_max - x_min) * 0.1 if (x_max - x_min) > 0 else 0.1
    y_pad = (y_max - y_min) * 0.1 if (y_max - y_min) > 0 else 0.001
    ax.set_xlim(x_min - x_pad, x_max + x_pad)
    ax.set_ylim(y_min - y_pad, y_max + y_pad)
    
    plt.tight_layout()
    
    # 生成文件名
    if model_name:
        base_name = f'colored_pareto_{model_name.lower()}_iter{iteration}' if iteration > 0 else f'colored_pareto_{model_name.lower()}_initial'
    else:
        base_name = f'colored_pareto_iter{iteration}' if iteration > 0 else 'colored_pareto_initial'
    config.save_figure(fig, base_name)
    
    if show_plot:
        plt.show()
    plt.close()

# ========== 测试指标相关绘图 ==========


def plot_test_metrics_evolution(history_list, config: PlotConfig = None, width_ratio: str = '1'):
    """
    将测试集指标演变图拆分为独立图表
    
    Args:
        history_list: 由 evaluate_test_set 返回的字典列表
        config: PlotConfig 配置对象（通过 config.save_dir 指定保存目录）
        width_ratio: 页面宽度比例，如 '1', '1/2', '1/3'
    """
    if config is None:
        config = PlotConfig()
    
    df = pd.DataFrame(history_list)
    iters = df['iteration'].values
    
    # 获取显示设置（在第一个图上应用）
    dummy_fig, dummy_ax = plt.subplots()
    display_settings = config.apply_display_settings(dummy_ax)
    plt.close(dummy_fig)
    show_title = display_settings['show_title']
    show_legend = display_settings['show_legend']
    
    # 全局 R^2
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=2.0))
    ax.plot(iters, df['R2_mass'], 'o-', label='质量')
    ax.plot(iters, df['R2_deform'], 's-', label='变形')
    ax.plot(iters, df['R2_stress'], '^-', label='应力')
    if show_title:
        ax.set_title(r'全局 $R^2$', fontweight='bold')
    if show_legend:
        ax.legend()
    ax.grid(alpha=0.3)
    ax.set_xlabel('迭代次数')
    ax.set_ylabel(r'$R^2$')
    config.save_figure(fig, 'test_metrics_global_r2')
    
    # 全局 RMSE
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=2.0))
    ax.plot(iters, df['RMSE_mass'], 'o-', label='质量')
    ax.plot(iters, df['RMSE_deform'], 's-', label='变形')
    ax.plot(iters, df['RMSE_stress'], '^-', label='应力')
    if show_title:
        ax.set_title('全局RMSE', fontweight='bold')
    ax.set_yscale('log')
    if show_legend:
        ax.legend()
    ax.grid(alpha=0.3)
    ax.set_xlabel('迭代次数')
    ax.set_ylabel('RMSE')
    config.save_figure(fig, 'test_metrics_global_rmse')
    
    # 全局 MAE
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=2.0))
    ax.plot(iters, df['MAE_mass'], 'o-', label='质量')
    ax.plot(iters, df['MAE_deform'], 's-', label='变形')
    ax.plot(iters, df['MAE_stress'], '^-', label='应力')
    if show_title:
        ax.set_title('全局MAE', fontweight='bold')
    if show_legend:
        ax.legend()
    ax.grid(alpha=0.3)
    ax.set_xlabel('迭代次数')
    ax.set_ylabel('MAE')
    config.save_figure(fig, 'test_metrics_global_mae')
    
    # 边界局部 RMSE
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=2.0))
    ax.plot(iters, df['boundary_local_RMSE_stress_MPa'], 'D-', color='red')
    if show_title:
        ax.set_title('边界局部 RMSE (16-24 MPa)', fontweight='bold')
    ax.grid(alpha=0.3)
    ax.set_xlabel('迭代次数')
    ax.set_ylabel('RMSE (MPa)')
    config.save_figure(fig, 'test_metrics_boundary_rmse')
    
    # 前沿点数
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=2.0))
    ax.plot(iters, df['pareto_point_count'], 's-', color='green')
    if show_title:
        ax.set_title('测试集中的帕累托点数', fontweight='bold')
    ax.grid(alpha=0.3)
    ax.set_xlabel('迭代次数')
    ax.set_ylabel('数量')
    config.save_figure(fig, 'test_metrics_pareto_count')
    
    # 前沿局部 RMSE
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=2.0))
    ax.plot(iters, df['pareto_RMSE_mass'], 'o-', label='质量')
    ax.plot(iters, df['pareto_RMSE_deform'], 's-', label='变形')
    ax.plot(iters, df['pareto_RMSE_stress'], '^-', label='应力')
    if show_title:
        ax.set_title('前沿局部RMSE', fontweight='bold')
    ax.set_yscale('log')
    if show_legend:
        ax.legend()
    ax.grid(alpha=0.3)
    ax.set_xlabel('迭代次数')
    ax.set_ylabel('RMSE')
    config.save_figure(fig, 'test_metrics_pareto_rmse')
    
    # 全局 vs 前沿对比 (mass R^2)
    fig, ax = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=2.0))
    ax.plot(iters, df['R2_mass'], '--', color='gray', label='全局')
    ax.plot(iters, df['pareto_R2_mass'], 'o-', color='blue', label='前沿')
    if show_title:
        ax.set_title(r'全局 vs 前沿 $R^2$ (质量)', fontweight='bold')
    if show_legend:
        ax.legend()
    ax.grid(alpha=0.3)
    ax.set_xlabel('迭代次数')
    ax.set_ylabel(r'$R^2$')
    config.save_figure(fig, 'test_metrics_global_vs_pareto_r2')