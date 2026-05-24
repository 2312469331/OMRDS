import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import os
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
# 标记大小缩放比例：1.0为原始大小，1.2为放大20%，0.8为缩小20% 
MARKER_SIZE_SCALE = 1.0 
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
DEFAULT_SAVE_DIR = "./plots" 
# ========== Matplotlib基础设置 ========== 
plt.rcParams['font.family'] = 'sans-serif' 
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans'] 
plt.rcParams['axes.unicode_minus'] = False 
plt.rcParams['mathtext.fontset'] = 'dejavusans' 
# 字体大小设置（Word宋体五号=10.5pt）× 缩放比例 
plt.rcParams['font.size'] = 8.5 * FONT_SCALE        # 正文（五号） 
plt.rcParams['axes.titlesize'] = 14.0 * FONT_SCALE   # 标题（四号） 
plt.rcParams['axes.labelsize'] = 10.0 * FONT_SCALE   # 轴标签（小四） 
plt.rcParams['xtick.labelsize'] = 10.5 * FONT_SCALE  # 刻度标签（五号） 
plt.rcParams['ytick.labelsize'] = 10.5 * FONT_SCALE  # 刻度标签（五号） 
plt.rcParams['legend.fontsize'] = 8.0 * FONT_SCALE   # 图例（五号） 
plt.rcParams['figure.titlesize'] = 16.0 * FONT_SCALE  # 图形标题（三号）
# 标记大小设置（默认6pt，× 缩放比例）
plt.rcParams['lines.markersize'] = 3.0 * MARKER_SIZE_SCALE
# 线宽设置
plt.rcParams['lines.linewidth'] = 1.0              # plot 线宽
plt.rcParams['patch.linewidth'] = 1.0              # Rectangle/Patch 边框线宽
# 刻度方向
plt.rcParams['xtick.direction'] = 'in'
plt.rcParams['ytick.direction'] = 'in'
# ========== 辅助函数 ==========
def calculate_figsize(width_ratio=None, aspect_ratio=None):
    """根据配置计算图片尺寸
    
    Args:
        width_ratio: 宽度比例，可以是字符串('1', '1/2', '1/3', '1/4')或数值
        aspect_ratio: 宽高比（宽度/高度），例如1表示正方形，2表示宽度是高度的2倍
    """
    if width_ratio is None:
        width_ratio = WIDTH_RATIOS[DEFAULT_WIDTH_RATIO]
    elif isinstance(width_ratio, str):
        width_ratio = WIDTH_RATIOS[width_ratio]
    
    if aspect_ratio is None:
        aspect_ratio = DEFAULT_ASPECT_RATIO
    
    width_inch = (WORD_PAGE_WIDTH_CM * width_ratio) / INCH_TO_CM
    height_inch = width_inch / aspect_ratio
    return (width_inch, height_inch)
def format_axis_label(value):
    """格式化坐标轴标签"""
    if USE_SCIENTIFIC_NOTATION:
        if abs(value) < 10**SCI_LIMITS_LOW or abs(value) > 10**SCI_LIMITS_HIGH:
            return f"{value:.1e}"
    return f"{value:.{DECIMAL_PLACES}f}"
def ensure_save_dir():
    """确保保存目录存在"""
    if not os.path.exists(DEFAULT_SAVE_DIR):
        os.makedirs(DEFAULT_SAVE_DIR)
# ================================================================
#  图2-1: Pareto前沿与支配关系
# ================================================================
ensure_save_dir()
figsize = calculate_figsize('1/2', 1)
fig1, ax1 = plt.subplots(figsize=figsize)
# --- 生成Pareto前沿（1/4圆弧） ---
t = np.linspace(0, 1, 50)
pf_x = t
pf_y = 1 - np.sqrt(1 - t**2)
# 在前沿右上方生成被支配解
np.random.seed(42)
n_dom = 60
dom_x = np.random.uniform(0, 1.0, n_dom)
pf_y_at_dom_x = 1 - np.sqrt(1 - dom_x**2)
dom_y = pf_y_at_dom_x + np.random.uniform(0.15, 0.8, n_dom)
# 前沿上取8个代表点
idx_pf = np.linspace(0, len(pf_x)-1, 8, dtype=int)
pf_pts_x, pf_pts_y = pf_x[idx_pf], pf_y[idx_pf]
# 被支配解
ax1.scatter(dom_x, dom_y, c='#A9CCE3', edgecolors='#5DADE2',
            linewidths=0.8, label='被支配解', zorder=3, alpha=0.8)
# Pareto前沿线
ax1.plot(pf_x, pf_y, color='#C0392B', linewidth=2.8, linestyle='-',
         label='帕累托前沿', zorder=4)
# 非支配解
ax1.scatter(pf_pts_x, pf_pts_y, c='#E74C3C', edgecolors='#922B21',
            linewidths=1.5, label='帕累托最优解', zorder=5)
# --- 支配关系标注 ---
x1, y1 = 0.25, 0.33
x2, y2 = 0.55, 0.70
ax1.scatter([x1], [y1], c='#E74C3C', edgecolors='#922B21', linewidths=1.5, zorder=6)
ax1.scatter([x2], [y2], c='#A9CCE3', edgecolors='#5DADE2', linewidths=0.8, zorder=6)
ax1.annotate('', xy=(x2-0.02, y2-0.02), xytext=(x1+0.02, y1+0.02),
             arrowprops=dict(arrowstyle='->', color='#2C3E50', lw=2.0,
                            connectionstyle='arc3,rad=0.15'), zorder=7)
mid_x = (x1 + x2)/2 + 0.05
mid_y = (y1 + y2)/2 + 0.02
ax1.text(mid_x, mid_y, r'$\mathbf{x}_1 \prec \mathbf{x}_2$',
         color='#2C3E50', fontweight='bold',
         bbox=dict(boxstyle='round,pad=0.3', facecolor='#FEF9E7',
                   edgecolor='#F39C12', alpha=0.9),
         ha='center', va='center', zorder=8)
ax1.text(x1+0.03, y1-0.06, r'$\mathbf{x}_1$',
         color='#922B21', fontweight='bold')
ax1.text(x2+0.03, y2+0.03, r'$\mathbf{x}_2$',
         color='#2471A3', fontweight='bold')
# 可行域阴影
ax1.fill_between(pf_x, pf_y, 1.5, alpha=0.06, color='#2C3E50', zorder=1)
ax1.text(0.75, 0.95, '可行区域', color='#7F8C8D',
         ha='center', va='center', fontstyle='italic')
ax1.set_xlabel('目标 $f_1$ (最小化)')
ax1.set_ylabel('目标 $f_2$ (最小化)')
ax1.set_title('帕累托支配与帕累托前沿', fontweight='bold')
ax1.legend(loc='upper right', framealpha=0.95, edgecolor='gray')
ax1.set_xlim(-0.05, 1.15); ax1.set_ylim(-0.05, 1.35)
ax1.set_aspect('equal'); ax1.grid(linestyle=':', alpha=0.5)
fig1.tight_layout()
fig1.savefig(os.path.join(DEFAULT_SAVE_DIR, 'fig2_1_pareto.pdf'), bbox_inches='tight', transparent=True)
fig1.savefig(os.path.join(DEFAULT_SAVE_DIR, 'fig2_1_pareto.png'), dpi=300, bbox_inches='tight', transparent=True)
plt.close(fig1)
# ================================================================
#  图2-2: 快速非支配排序 + 拥挤度距离
# ================================================================
# 两个子图并排，总宽度为全宽，宽高比为2（使每个子图接近正方形）
figsize = calculate_figsize('1', 2)
fig2, axes2 = plt.subplots(1, 2, figsize=figsize)
# -------- (a) 快速非支配排序 --------
ax = axes2[0]
np.random.seed(2024)
n_total = 100
# 使用两个独立变量，使前沿分散
x1 = np.random.uniform(-2, 2, n_total)
x2 = np.random.uniform(-2, 2, n_total)
f1_all = x1**2 + 0.3 * x2**2
f2_all = (x1 - 2)**2 + 0.3 * (x2 + 1)**2
def non_dominated_sort(f1, f2):
    N = len(f1)
    dominated_count = np.zeros(N, dtype=int)
    dominates = [[] for _ in range(N)]
    for i in range(N):
        for j in range(N):
            if i == j: continue
            if f1[i]<=f1[j] and f2[i]<=f2[j] and (f1[i]<f1[j] or f2[i]<f2[j]):
                dominated_count[j] += 1
                dominates[i].append(j)
    fronts = []
    remaining = set(range(N))
    while remaining:
        front = [i for i in remaining if dominated_count[i] == 0]
        if not front: break
        fronts.append(sorted(front))
        for i in front:
            remaining.discard(i)
            for j in dominates[i]: dominated_count[j] -= 1
    return fronts
fronts = non_dominated_sort(f1_all, f2_all)
layer_colors  = ['#E74C3C', '#3498DB', '#27AE60', '#F39C12']
layer_labels  = [r'$\mathcal{F}_1$ (等级1)', r'$\mathcal{F}_2$ (等级2)',
                 r'$\mathcal{F}_3$ (等级3)', r'$\mathcal{F}_4$ (等级4)']
layer_markers = ['o', 's', 'D', '^']
for k, front in enumerate(fronts[:4]):
    f1_f = np.sort(f1_all[front])
    idx  = np.argsort(f1_all[front])
    f2_f = f2_all[front][idx]
    c, lb, mk = layer_colors[k], layer_labels[k], layer_markers[k]
    if k == 0:
        ax.plot(f1_f, f2_f, color=c, lw=2.0, alpha=0.5, zorder=3)
    ax.scatter(f1_f, f2_f, c=c, edgecolors='black', lw=0.8,
               marker=mk, label=lb, zorder=5, alpha=0.9)
ax.annotate('', xy=(3.5, 5.0), xytext=(0.5, 1.0),
            arrowprops=dict(arrowstyle='->', color='#7F8C8D', lw=2.0,
                           connectionstyle='arc3,rad=0.2'))
ax.text(2.3, 2.5, '剥离方向', color='#7F8C8D',
        ha='center', fontstyle='italic', rotation=32)
ax.set_xlabel('目标 $f_1$')
ax.set_ylabel('目标 $f_2$')
ax.set_title('(a) 快速非支配排序', fontweight='bold')
ax.legend(loc='upper right', framealpha=0.95)
ax.grid(linestyle=':', alpha=0.5)
# -------- (b) 拥挤度距离 --------
ax = axes2[1]
t = np.linspace(0.05, 0.95, 9)
f1_pts = t
f2_pts = 1 - np.sqrt(1 - t**2)
i_hl, i_pr, i_nx = 4, 3, 5
# 连线
ax.plot(f1_pts, f2_pts, color='#3498DB', lw=1.5, alpha=0.4, zorder=3)
# 所有点
ax.scatter(f1_pts, f2_pts, c='#3498DB', edgecolors='black', lw=0.8, zorder=5)
# 个体 i
ax.scatter(f1_pts[i_hl], f2_pts[i_hl], c='#E74C3C',
           edgecolors='black', lw=1.5, zorder=6, label='个体 $i$')
# 邻居
ax.scatter(f1_pts[i_pr], f2_pts[i_pr], c='#F39C12',
           edgecolors='black', lw=1.2, zorder=6, marker='s', label='邻居 $i{-}1$')
ax.scatter(f1_pts[i_nx], f2_pts[i_nx], c='#F39C12',
           edgecolors='black', lw=1.2, zorder=6, marker='s', label='邻居 $i{+}1$')
# 边界点
ax.scatter([f1_pts[0]], [f2_pts[0]], c='#27AE60', edgecolors='black',
           lw=1.2, zorder=6, marker='*', label='边界点 ($d{=}\\infty$)')
ax.scatter([f1_pts[-1]], [f2_pts[-1]], c='#27AE60', edgecolors='black',
           lw=1.2, zorder=6, marker='*')
# 明确取两个邻居的边界
f1_left   = min(f1_pts[i_pr], f1_pts[i_nx])
f1_right  = max(f1_pts[i_pr], f1_pts[i_nx])
f2_bottom = min(f2_pts[i_pr], f2_pts[i_nx])
f2_top    = max(f2_pts[i_pr], f2_pts[i_nx])

rect_width  = f1_right - f1_left
rect_height = f2_top - f2_bottom

# 拥挤度矩形
rect = Rectangle((f1_left, f2_bottom), rect_width, rect_height,
                 edgecolor='#E74C3C', facecolor='#E74C3C',
                 alpha=0.12, linestyle='--', zorder=4)
ax.add_patch(rect)

# 虚线参考线（保持原意：个体i到前邻居的f1，个体i到后邻居的f2）
ax.plot([f1_pts[i_hl], f1_pts[i_pr]], [f2_pts[i_hl], f2_pts[i_hl]],
        color='#E74C3C', linestyle=':', zorder=4)
ax.plot([f1_pts[i_hl], f1_pts[i_hl]], [f2_pts[i_hl], f2_pts[i_nx]],
        color='#E74C3C', linestyle=':', zorder=4)

# 水平标注：放在矩形下方
y_anno = f2_bottom - rect_height * 0.3
ax.annotate('', xy=(f1_right, y_anno), xytext=(f1_left, y_anno),
            arrowprops=dict(arrowstyle='<->'))
ax.text((f1_left + f1_right) / 2, y_anno - rect_height * 0.2,
        r'$f_1^{i+1} - f_1^{i-1}$',
        ha='center', va='bottom')

# 垂直标注：放在矩形右侧
x_anno = f1_right + rect_width * 0.3
ax.annotate('', xy=(x_anno, f2_top), xytext=(x_anno, f2_bottom),
            arrowprops=dict(arrowstyle='<->'))
ax.text(x_anno + rect_width * 0.2, (f2_bottom + f2_top) / 2,
        r'$f_2^{i-1} - f_2^{i+1}$',
        ha='left', va='center', rotation=90)

# 说明文字
ax.text(0.75, 0.38, '拥挤度距离\n= 阴影矩形的周长',
        ha='center', va='center',
        bbox=dict(boxstyle='round,pad=0.4', facecolor='#FEF9E7',
                  edgecolor='#F39C12', alpha=0.9))
ax.set_xlabel('目标 $f_1$')
ax.set_ylabel('目标 $f_2$')
ax.set_title('(b) 拥挤度距离', fontweight='bold')
ax.legend(loc='upper right', framealpha=0.95)
ax.set_aspect('equal')
ax.set_xlim(-0.08, 1.18); ax.set_ylim(-0.08, 1.15)
ax.grid(linestyle=':', alpha=0.5)
fig2.tight_layout(w_pad=3.0)
fig2.savefig(os.path.join(DEFAULT_SAVE_DIR, 'fig2_2_nsga2.pdf'), bbox_inches='tight', transparent=True)
fig2.savefig(os.path.join(DEFAULT_SAVE_DIR, 'fig2_2_nsga2.png'), dpi=300, bbox_inches='tight', transparent=True)
plt.close(fig2)