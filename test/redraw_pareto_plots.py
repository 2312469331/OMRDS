import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
from pathlib import Path
# ========== 配置参数 ==========
# Word A4页面宽度配置
# A4页面宽度：21.0厘米，左右边距：3.17厘米，有效内容宽度：14.66厘米
# figsize单位为英寸，1英寸=2.54厘米
WORD_PAGE_WIDTH_CM = 14.66  # Word A4有效内容宽度（厘米）
INCH_TO_CM = 2.54  # 英寸到厘米的换算
# 图片宽度比例配置
WIDTH_RATIOS = {
    '1': 1.0,      # 全宽：14.66厘米 ≈ 5.77英寸
    '1/2': 0.5,    # 半宽：7.33厘米 ≈ 2.89英寸
    '1/3': 0.333,  # 三分之一：4.89厘米 ≈ 1.93英寸
    '1/4': 0.25    # 四分之一：3.67厘米 ≈ 1.44英寸
}
# 页面宽度比例：可选 '1', '1/2', '1/3', '1/4'   是图片占页面宽度的比例
DEFAULT_WIDTH_RATIO = '1/2'
# 图片宽高比：默认0.74（约3:4）  由宽度计算高度
DEFAULT_ASPECT_RATIO = 1
# 文字大小缩放比例：1.0为原始大小，1.2为放大20%，0.8为缩小20%
FONT_SCALE = 1.0
# ========== 图形显示开关 ==========
# 图标题显示开关
SHOW_TITLE = False
# 坐标轴标题显示开关
SHOW_AXIS_LABELS = True
# 图例显示开关
SHOW_LEGEND = True
# 网格显示开关
SHOW_GRID = True
# 刻度标签显示开关
SHOW_TICK_LABELS = True
# 非前沿点显示开关
SHOW_NON_PARETO_POINTS = True
# 真实前沿点显示开关
SHOW_REAL_PARETO_POINTS = True
# 预测前沿点显示开关
SHOW_PRED_PARETO_POINTS = True
# 最优点显示开关（最小质量点、最小变形点、预测最优点）
SHOW_BEST_POINTS = True
# ========== 坐标轴标签格式 ==========
# 是否使用科学计数法
USE_SCIENTIFIC_NOTATION = True
# 科学计数法阈值：当数字的绝对值小于10^SCI_LIMITS_LOW或大于10^SCI_LIMITS_HIGH时使用科学计数法
# 例如：SCI_LIMITS_LOW=-2 表示小于0.01时使用科学计数法
# 例如：SCI_LIMITS_HIGH=4 表示大于10000时使用科学计数法
SCI_LIMITS_LOW = -1
SCI_LIMITS_HIGH = 4
# 保留几位小数（当不使用科学计数法时）
DECIMAL_PLACES = 1
# ========== 图片保存配置 ==========
# 默认图片保存目录
DEFAULT_SAVE_DIR = "./pareto_plots_large"
# ========== Matplotlib基础设置 ==========
matplotlib.use('Agg')
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['mathtext.fontset'] = 'dejavusans'
# 字体大小设置（Word宋体五号=10.5pt）× 缩放比例
plt.rcParams['font.size'] = 10.5 * FONT_SCALE        # 正文（五号）
plt.rcParams['axes.titlesize'] = 14.0 * FONT_SCALE   # 标题（四号）
plt.rcParams['axes.labelsize'] = 10.0 * FONT_SCALE   # 轴标签（小四）
plt.rcParams['xtick.labelsize'] = 10.5 * FONT_SCALE  # 刻度标签（五号）
plt.rcParams['ytick.labelsize'] = 10.5 * FONT_SCALE  # 刻度标签（五号）
plt.rcParams['legend.fontsize'] = 8.0 * FONT_SCALE   # 图例（五号）
plt.rcParams['figure.titlesize'] = 16.0 * FONT_SCALE  # 图形标题（三号）
def get_figsize(width_ratio='1/2', aspect_ratio=0.74):
    """
    根据Word页面宽度比例计算figsize
    
    参数：
        width_ratio: 宽度比例，可选 '1', '1/2', '1/3', '1/4'
        aspect_ratio: 宽高比，默认0.74（约3:4）
    
    返回：
        figsize: (width_inch, height_inch)
    """
    if width_ratio not in WIDTH_RATIOS:
        raise ValueError(f"width_ratio必须是以下之一: {list(WIDTH_RATIOS.keys())}")
    
    ratio = WIDTH_RATIOS[width_ratio]
    width_cm = WORD_PAGE_WIDTH_CM * ratio
    height_cm = width_cm / aspect_ratio
    
    width_inch = width_cm / INCH_TO_CM
    height_inch = height_cm / INCH_TO_CM
    
    return (width_inch, height_inch)
def is_pareto_efficient(costs):
    """
    判断帕累托前沿点
    """
    is_efficient = np.ones(costs.shape[0], dtype=bool)
    for i, c in enumerate(costs):
        if is_efficient[i]:
            is_efficient[is_efficient] = np.any(costs[is_efficient] < c, axis=1)
            is_efficient[i] = True
    return is_efficient
def plot_combined_pareto(real_csv, pred_csv, iteration, stress_limit=20e6, 
                         width_ratio=None, aspect_ratio=None,
                         show_title=None, show_axis_labels=None, show_legend=None,
                         show_grid=None, show_tick_labels=None,
                         show_non_pareto_points=None, show_real_pareto_points=None,
                         show_pred_pareto_points=None, show_best_points=None,
                         use_scientific_notation=None, decimal_places=None,
                         sci_limits_low=None, sci_limits_high=None,
                         save_dir=None):
    """
    合并绘制真实帕累托前沿和预测帕累托前沿
    
    参数：
        real_csv: 真实前沿CSV文件路径
        pred_csv: 预测前沿CSV文件路径
        iteration: 迭代轮次
        stress_limit: 应力约束上限（Pa）
        width_ratio: Word页面宽度比例，可选 '1', '1/2', '1/3', '1/4'，默认使用DEFAULT_WIDTH_RATIO
        aspect_ratio: 宽高比，默认使用DEFAULT_ASPECT_RATIO
        show_title: 是否显示图标题，默认使用SHOW_TITLE
        show_axis_labels: 是否显示坐标轴标题，默认使用SHOW_AXIS_LABELS
        show_legend: 是否显示图例，默认使用SHOW_LEGEND
        show_grid: 是否显示网格，默认使用SHOW_GRID
        show_tick_labels: 是否显示刻度标签，默认使用SHOW_TICK_LABELS
        show_non_pareto_points: 是否显示非前沿点，默认使用SHOW_NON_PARETO_POINTS
        show_real_pareto_points: 是否显示真实前沿点，默认使用SHOW_REAL_PARETO_POINTS
        show_pred_pareto_points: 是否显示预测前沿点，默认使用SHOW_PRED_PARETO_POINTS
        show_best_points: 是否显示最优点，默认使用SHOW_BEST_POINTS
        use_scientific_notation: 是否使用科学计数法，默认使用USE_SCIENTIFIC_NOTATION
        decimal_places: 保留几位小数，默认使用DECIMAL_PLACES
        sci_limits_low: 科学计数法下限阈值，默认使用SCI_LIMITS_LOW
        sci_limits_high: 科学计数法上限阈值，默认使用SCI_LIMITS_HIGH
        save_dir: 保存目录，默认使用DEFAULT_SAVE_DIR
    """
    # 使用配置参数作为默认值
    if width_ratio is None:
        width_ratio = DEFAULT_WIDTH_RATIO
    if aspect_ratio is None:
        aspect_ratio = DEFAULT_ASPECT_RATIO
    if show_title is None:
        show_title = SHOW_TITLE
    if show_axis_labels is None:
        show_axis_labels = SHOW_AXIS_LABELS
    if show_legend is None:
        show_legend = SHOW_LEGEND
    if show_grid is None:
        show_grid = SHOW_GRID
    if show_tick_labels is None:
        show_tick_labels = SHOW_TICK_LABELS
    if show_non_pareto_points is None:
        show_non_pareto_points = SHOW_NON_PARETO_POINTS
    if show_real_pareto_points is None:
        show_real_pareto_points = SHOW_REAL_PARETO_POINTS
    if show_pred_pareto_points is None:
        show_pred_pareto_points = SHOW_PRED_PARETO_POINTS
    if show_best_points is None:
        show_best_points = SHOW_BEST_POINTS
    if use_scientific_notation is None:
        use_scientific_notation = USE_SCIENTIFIC_NOTATION
    if decimal_places is None:
        decimal_places = DECIMAL_PLACES
    if sci_limits_low is None:
        sci_limits_low = SCI_LIMITS_LOW
    if sci_limits_high is None:
        sci_limits_high = SCI_LIMITS_HIGH
    if save_dir is None:
        save_dir = DEFAULT_SAVE_DIR
    os.makedirs(save_dir, exist_ok=True)
    
    # ---------- 读取真实数据 ----------
    df_real = pd.read_csv(real_csv)
    
    # 筛选可行点（仿真成功且满足应力约束）
    feasible = df_real[(df_real['success'] == True) & 
                       (df_real['max_stress_value'] <= stress_limit)].copy()
    
    # ---------- 读取预测数据 ----------
    df_pred = pd.read_csv(pred_csv)
    F_pareto_pred = df_pred[['mass_kg', 'max_deform_value']].values
    stress_values_pred = df_pred['predicted_stress_Pa'].values
    
    # ---------- 处理真实前沿 ----------
    if not feasible.empty:
        costs = feasible[['mass_kg', 'max_deform_value']].values
        pareto_mask = is_pareto_efficient(costs)
        pareto_points_real = feasible[pareto_mask]
        non_pareto = feasible[~pareto_mask]
    else:
        print(f"警告: 第 {iteration} 轮没有真实可行点")
        pareto_points_real = pd.DataFrame()
        non_pareto = pd.DataFrame()
    
    # ---------- 绘图设置 ----------
    # 根据Word页面宽度比例计算画布大小
    figsize = get_figsize(width_ratio=width_ratio, aspect_ratio=aspect_ratio)
    fig, ax = plt.subplots(figsize=figsize, facecolor='none')
    ax.set_facecolor('none')
    
    # 根据图片宽度调整点的大小（图片越小，点越小）
    point_size = 15 * (figsize[0] / 2.89)  # 半宽(2.89英寸)为基准
    
    # 线宽也根据图片宽度调整
    linewidth = 0.5 * (figsize[0] / 2.89)
    
    # ---------- 绘制真实数据 ----------
    if not feasible.empty:
        # 非前沿点（浅灰）
        if show_non_pareto_points and len(non_pareto) > 0:
            ax.scatter(non_pareto['mass_kg'], non_pareto['max_deform_value'], 
                       c='lightgray', label='可行非前沿点(真实)', alpha=0.6, 
                       s=point_size, edgecolors='none')
        
        # 真实前沿点（红色实心圆）
        if show_real_pareto_points and len(pareto_points_real) > 0:
            ax.scatter(pareto_points_real['mass_kg'], pareto_points_real['max_deform_value'], 
                       c='#e74c3c', edgecolors='black', s=point_size*2, linewidths=linewidth,
                       label='帕累托前沿(真实)', zorder=3)
            
            # 最优质量点（金色星号）
            if show_best_points:
                best_mass_idx = pareto_points_real['mass_kg'].idxmin()
                best_mass = pareto_points_real.loc[best_mass_idx]
                ax.scatter(best_mass['mass_kg'], best_mass['max_deform_value'], 
                           marker='*', s=point_size*5, c='#f1c40f', edgecolors='black', linewidths=linewidth,
                           label='最小质量点(真实)', zorder=5)
            
            # 最优变形点（绿色三角）
            if show_best_points:
                best_deform_idx = pareto_points_real['max_deform_value'].idxmin()
                best_deform = pareto_points_real.loc[best_deform_idx]
                ax.scatter(best_deform['mass_kg'], best_deform['max_deform_value'], 
                           marker='^', s=point_size*4, c='#2ecc71', edgecolors='black', linewidths=linewidth,
                           label='最小变形点(真实)', zorder=5)
    
    # ---------- 绘制预测数据 ----------
    if show_pred_pareto_points and F_pareto_pred is not None and len(F_pareto_pred) > 0:
        x_pred = F_pareto_pred[:, 0]  # 质量
        y_pred = F_pareto_pred[:, 1]  # 变形
        
        # 判断超出应力限制的点
        has_stress = stress_values_pred is not None and len(stress_values_pred) == len(F_pareto_pred)
        if has_stress:
            over_limit_mask = stress_values_pred > stress_limit
            feasible_mask = ~over_limit_mask
            
            # 预测可行点（蓝色空心圆）
            if feasible_mask.sum() > 0:
                ax.scatter(x_pred[feasible_mask], y_pred[feasible_mask], 
                           c='none', edgecolors='#3498db', s=point_size*2, linewidths=linewidth,
                           label=f'预测前沿(可行, ≤{stress_limit/1e6:.0f}MPa)', zorder=4)
            
            # 预测超限点（橙色空心三角）
            if over_limit_mask.sum() > 0:
                ax.scatter(x_pred[over_limit_mask], y_pred[over_limit_mask], 
                           c='none', edgecolors='#e67e22', marker='^', s=point_size*2.5, linewidths=linewidth,
                           label=f'预测前沿(超限, >{stress_limit/1e6:.0f}MPa)', zorder=4)
                print(f"第 {iteration} 轮: 预测前沿中超限点: {over_limit_mask.sum()}个")
        else:
            # 没有应力数据时，所有预测点用蓝色空心圆
            ax.scatter(x_pred, y_pred, 
                       c='none', edgecolors='#3498db', s=point_size*2, linewidths=linewidth,
                       label='预测前沿', zorder=4)
        
        # 预测前沿中距归一化原点最近的点
        if show_best_points:
            current_min = F_pareto_pred.min(axis=0)
            current_max = F_pareto_pred.max(axis=0)
            range_diff = current_max - current_min + 1e-10
            F_equal = (F_pareto_pred - current_min) / range_diff
            distances = np.linalg.norm(F_equal, axis=1)
            min_idx = np.argmin(distances)
            ax.scatter(x_pred[min_idx], y_pred[min_idx], 
                       marker='D', s=point_size*3, c='#9b59b6', edgecolors='black', linewidths=linewidth,
                       label='预测最优(归一化最近)', zorder=6)
    
    # ---------- 图形美化 ----------
    if show_axis_labels:
        ax.set_xlabel('质量 (kg)')
        ax.set_ylabel('最大变形 (m)')
    
    if show_title:
        ax.set_title(f'帕累托前沿对比 – 第 {iteration} 轮', fontweight='bold')
    
    if show_legend:
        ax.legend(loc='upper right', framealpha=0.9)
    
    if show_grid:
        ax.grid(True, alpha=0.3, linestyle='--', linewidth=linewidth)
    
    if not show_tick_labels:
        ax.set_xticklabels([])
        ax.set_yticklabels([])
    
    # 调整坐标轴范围以包含所有数据
    all_x = []
    all_y = []
    if not feasible.empty:
        all_x.extend(feasible['mass_kg'].values)
        all_y.extend(feasible['max_deform_value'].values)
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
    
    # 设置刻度标签大小
    ax.tick_params(axis='both', which='major', width=linewidth, length=3*linewidth)
    
    # 设置坐标轴标签格式
    if use_scientific_notation:
        # 使用科学计数法，scilimits控制何时使用科学计数法
        # scilimits=(low, high) 表示当数字绝对值 < 10^low 或 > 10^high 时使用科学计数法
        ax.ticklabel_format(style='scientific', axis='both', scilimits=(sci_limits_low, sci_limits_high))
    else:
        # 使用固定小数位数
        from matplotlib.ticker import FormatStrFormatter
        formatter = FormatStrFormatter(f'%.{decimal_places}f')
        ax.xaxis.set_major_formatter(formatter)
        ax.yaxis.set_major_formatter(formatter)
    
    # 调整边距
    plt.tight_layout()
    
    # ---------- 保存图片 ----------
    base_name = f'combined_pareto_iter{iteration}_large'
    
    # PNG (高分辨率，透明背景)
    png_path = os.path.join(save_dir, f'{base_name}.png')
    plt.savefig(png_path, dpi=300, bbox_inches='tight',
                facecolor='none', edgecolor='none', transparent=True)
    print(f"已保存: {png_path}")
    
    # SVG (矢量图，透明背景)
    svg_path = os.path.join(save_dir, f'{base_name}.svg')
    plt.savefig(svg_path, format='svg', bbox_inches='tight',
                facecolor='none', edgecolor='none', transparent=True)
    print(f"已保存: {svg_path}")
    
    # PDF (矢量图，透明背景)
    pdf_path = os.path.join(save_dir, f'{base_name}.pdf')
    plt.savefig(pdf_path, format='pdf', bbox_inches='tight',
                facecolor='none', edgecolor='none', transparent=True)
    print(f"已保存: {pdf_path}")
    
    plt.close()
    
    # 返回统计信息
    stats = {
        'iteration': iteration,
        'real_feasible_points': len(feasible),
        'real_pareto_points': len(pareto_points_real),
        'real_non_pareto_points': len(non_pareto),
        'pred_total_points': len(F_pareto_pred) if F_pareto_pred is not None else 0,
        'pred_feasible_points': feasible_mask.sum() if has_stress and feasible_mask.sum() > 0 else 0,
        'pred_over_limit_points': over_limit_mask.sum() if has_stress and over_limit_mask.sum() > 0 else 0,
        'best_mass_kg': pareto_points_real['mass_kg'].min() if len(pareto_points_real) > 0 else None,
        'best_deform_m': pareto_points_real['max_deform_value'].min() if len(pareto_points_real) > 0 else None,
    }
    return stats
def plot_all_iterations(pareto_csv_dir="./pareto_csv", width_ratio=None, 
                        aspect_ratio=None, show_title=None, show_axis_labels=None, 
                        show_legend=None, show_grid=None, show_tick_labels=None,
                        show_non_pareto_points=None, show_real_pareto_points=None,
                        show_pred_pareto_points=None, show_best_points=None,
                        use_scientific_notation=None, decimal_places=None,
                        sci_limits_low=None, sci_limits_high=None,
                        save_dir=None):
    """
    绘制所有轮次的帕累托前沿对比图
    
    参数：
        pareto_csv_dir: CSV文件目录
        width_ratio: Word页面宽度比例，可选 '1', '1/2', '1/3', '1/4'，默认使用DEFAULT_WIDTH_RATIO
        aspect_ratio: 宽高比，默认使用DEFAULT_ASPECT_RATIO
        show_title: 是否显示图标题，默认使用SHOW_TITLE
        show_axis_labels: 是否显示坐标轴标题，默认使用SHOW_AXIS_LABELS
        show_legend: 是否显示图例，默认使用SHOW_LEGEND
        show_grid: 是否显示网格，默认使用SHOW_GRID
        show_tick_labels: 是否显示刻度标签，默认使用SHOW_TICK_LABELS
        show_non_pareto_points: 是否显示非前沿点，默认使用SHOW_NON_PARETO_POINTS
        show_real_pareto_points: 是否显示真实前沿点，默认使用SHOW_REAL_PARETO_POINTS
        show_pred_pareto_points: 是否显示预测前沿点，默认使用SHOW_PRED_PARETO_POINTS
        show_best_points: 是否显示最优点，默认使用SHOW_BEST_POINTS
        use_scientific_notation: 是否使用科学计数法，默认使用USE_SCIENTIFIC_NOTATION
        decimal_places: 保留几位小数，默认使用DECIMAL_PLACES
        sci_limits_low: 科学计数法下限阈值，默认使用SCI_LIMITS_LOW
        sci_limits_high: 科学计数法上限阈值，默认使用SCI_LIMITS_HIGH
        save_dir: 保存目录，默认使用DEFAULT_SAVE_DIR
    """
    # 使用配置参数作为默认值
    if width_ratio is None:
        width_ratio = DEFAULT_WIDTH_RATIO
    if aspect_ratio is None:
        aspect_ratio = DEFAULT_ASPECT_RATIO
    if show_title is None:
        show_title = SHOW_TITLE
    if show_axis_labels is None:
        show_axis_labels = SHOW_AXIS_LABELS
    if show_legend is None:
        show_legend = SHOW_LEGEND
    if show_grid is None:
        show_grid = SHOW_GRID
    if show_tick_labels is None:
        show_tick_labels = SHOW_TICK_LABELS
    if show_non_pareto_points is None:
        show_non_pareto_points = SHOW_NON_PARETO_POINTS
    if show_real_pareto_points is None:
        show_real_pareto_points = SHOW_REAL_PARETO_POINTS
    if show_pred_pareto_points is None:
        show_pred_pareto_points = SHOW_PRED_PARETO_POINTS
    if show_best_points is None:
        show_best_points = SHOW_BEST_POINTS
    if use_scientific_notation is None:
        use_scientific_notation = USE_SCIENTIFIC_NOTATION
    if decimal_places is None:
        decimal_places = DECIMAL_PLACES
    if sci_limits_low is None:
        sci_limits_low = SCI_LIMITS_LOW
    if sci_limits_high is None:
        sci_limits_high = SCI_LIMITS_HIGH
    if save_dir is None:
        save_dir = DEFAULT_SAVE_DIR
    print("=" * 60)
    print("开始重新绘制帕累托前沿对比图（Word文档适配版本）")
    print("=" * 60)
    print(f"页面宽度比例: {width_ratio}")
    print(f"宽高比: {aspect_ratio}")
    figsize = get_figsize(width_ratio=width_ratio, aspect_ratio=aspect_ratio)
    print(f"画布大小: {figsize[0]:.2f}英寸 × {figsize[1]:.2f}英寸 ≈ {figsize[0]*2.54:.1f}cm × {figsize[1]*2.54:.1f}cm")
    print(f"字体大小: 宋体五号 (10.5pt) - 固定大小")
    print("=" * 60)
    
    # 获取所有真实前沿CSV文件
    real_csv_files = sorted(Path(pareto_csv_dir).glob("pareto_front_iter*.csv"))
    
    if not real_csv_files:
        print(f"错误: 在 {pareto_csv_dir} 中没有找到真实前沿CSV文件")
        return
    
    print(f"找到 {len(real_csv_files)} 轮数据")
    
    all_stats = []
    
    for real_csv in real_csv_files:
        # 从文件名提取迭代轮次
        filename = real_csv.stem  # 例如: pareto_front_iter10
        iteration = int(filename.replace('pareto_front_iter', ''))
        
        # 构建预测前沿CSV文件路径
        pred_csv = real_csv.parent / f"predicted_pareto_iter{iteration}.csv"
        
        if not pred_csv.exists():
            print(f"警告: 第 {iteration} 轮缺少预测前沿数据: {pred_csv}")
            continue
        
        print(f"\n处理第 {iteration} 轮...")
        print(f"  真实数据: {real_csv}")
        print(f"  预测数据: {pred_csv}")
        
        try:
            stats = plot_combined_pareto(str(real_csv), str(pred_csv), iteration, 
                                       width_ratio=width_ratio, aspect_ratio=aspect_ratio,
                                       show_title=show_title, show_axis_labels=show_axis_labels,
                                       show_legend=show_legend, show_grid=show_grid,
                                       show_tick_labels=show_tick_labels,
                                       show_non_pareto_points=show_non_pareto_points,
                                       show_real_pareto_points=show_real_pareto_points,
                                       show_pred_pareto_points=show_pred_pareto_points,
                                       show_best_points=show_best_points,
                                       use_scientific_notation=use_scientific_notation,
                                       decimal_places=decimal_places,
                                       sci_limits_low=sci_limits_low, sci_limits_high=sci_limits_high,
                                       save_dir=save_dir)
            all_stats.append(stats)
            print(f"  真实可行点: {stats['real_feasible_points']}")
            print(f"  真实前沿点: {stats['real_pareto_points']}")
            print(f"  预测总点数: {stats['pred_total_points']}")
            print(f"  预测可行点: {stats['pred_feasible_points']}")
            print(f"  预测超限点: {stats['pred_over_limit_points']}")
            if stats['best_mass_kg'] is not None:
                print(f"  最优质量: {stats['best_mass_kg']:.4f} kg")
            if stats['best_deform_m'] is not None:
                print(f"  最优变形: {stats['best_deform_m']:.6f} m")
        except Exception as e:
            print(f"  错误: {e}")
            import traceback
            traceback.print_exc()
    
    # 保存统计信息
    if all_stats:
        stats_df = pd.DataFrame(all_stats)
        stats_path = os.path.join(save_dir, 'combined_pareto_stats_large.csv')
        stats_df.to_csv(stats_path, index=False)
        print(f"\n统计信息已保存至: {stats_path}")
    
    print("\n" + "=" * 60)
    print("所有图片绘制完成！")
    print(f"保存目录: {save_dir}")
    print("=" * 60)
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='重新绘制帕累托前沿对比图（Word文档适配）')
    parser.add_argument('--width_ratio', type=str, default=DEFAULT_WIDTH_RATIO,
                       choices=['1', '1/2', '1/3', '1/4'],
                       help=f'Word页面宽度比例: 1=全宽, 1/2=半宽, 1/3=三分之一, 1/4=四分之一 (默认: {DEFAULT_WIDTH_RATIO})')
    parser.add_argument('--aspect_ratio', type=float, default=DEFAULT_ASPECT_RATIO,
                       help=f'宽高比，默认{DEFAULT_ASPECT_RATIO}（约3:4）')
    parser.add_argument('--font_scale', type=float, default=FONT_SCALE,
                       help=f'文字大小缩放比例，默认{FONT_SCALE}（1.0为原始大小，1.2为放大20%，0.8为缩小20%）')
    parser.add_argument('--save_dir', type=str, default='./pareto_plots_large',
                       help='保存目录 (默认: ./pareto_plots_large)')
    
    args = parser.parse_args()
    
    # 如果命令行指定了font_scale，需要重新设置字体
    if args.font_scale != FONT_SCALE:
        plt.rcParams['font.size'] = 10.5 * args.font_scale
        plt.rcParams['axes.titlesize'] = 14.0 * args.font_scale
        plt.rcParams['axes.labelsize'] = 12.0 * args.font_scale
        plt.rcParams['xtick.labelsize'] = 10.5 * args.font_scale
        plt.rcParams['ytick.labelsize'] = 10.5 * args.font_scale
        plt.rcParams['legend.fontsize'] = 5.5 * args.font_scale
        plt.rcParams['figure.titlesize'] = 16.0 * args.font_scale
    
    # 绘制所有轮次的对比图
    plot_all_iterations(width_ratio=args.width_ratio, aspect_ratio=args.aspect_ratio, save_dir=args.save_dir)
    
    print("\n✅ 所有对比图绘制完成！字体已适配Word文档。")
    print(f"\n📐 图片尺寸配置:")
    print(f"   页面宽度比例: {args.width_ratio}")
    print(f"   宽高比: {args.aspect_ratio}")
    print(f"   文字缩放比例: {args.font_scale}")
    figsize = get_figsize(width_ratio=args.width_ratio, aspect_ratio=args.aspect_ratio)
    print(f"   画布大小: {figsize[0]:.2f}英寸 × {figsize[1]:.2f}英寸 ≈ {figsize[0]*2.54:.1f}cm × {figsize[1]*2.54:.1f}cm")
    print(f"   字体大小: 宋体五号 (10.5pt) × {args.font_scale} = {10.5 * args.font_scale:.1f}pt")
    print(f"   点大小: 根据图片宽度自动调整")
    print("\n📊 图例说明:")
    print("  🔴 红色实心圆: 真实帕累托前沿")
    print("  ⭐ 金色星号: 最小质量点(真实)")
    print("  🔺 绿色三角: 最小变形点(真实)")
    print("  🔵 蓝色空心圆: 预测前沿(可行, ≤20MPa)")
    print("  🟠 橙色空心三角: 预测前沿(超限, >20MPa)")
    print("  💎 紫色菱形: 预测最优(归一化最近)")
    print("  ⚪ 浅灰色点: 可行非前沿点(真实)")
    print("\n💡 使用示例:")
    print("   python redraw_pareto_plots.py                    # 默认半宽")
    print("   python redraw_pareto_plots.py --width_ratio 1    # 全宽")
    print("   python redraw_pareto_plots.py --width_ratio 1/3  # 三分之一宽度")
    print("   python redraw_pareto_plots.py --width_ratio 1/4  # 四分之一宽度")