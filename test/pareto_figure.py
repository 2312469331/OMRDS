import numpy as np
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from utils.plot_config import PlotConfig   # 假设路径已配置好

# 初始化配置
config = PlotConfig()
width_ratio = '1/2'          # 半栏宽度，可根据实际版面调整

# ================================================================
#  图1: Pareto前沿与支配关系 (对应原 fig1)
# ================================================================
figsize1 = config.get_figure_size(width_ratio=width_ratio, aspect_ratio=1)
fig1, ax1 = plt.subplots(figsize=figsize1)

# --- 生成Pareto前沿（凸向原点） ---
t = np.linspace(0, 1, 50)
pf_x = t
pf_y = (1 - t**0.5)**2          # 凸向原点的前沿

# 在前沿右上方生成被支配解
np.random.seed(42)
n_dom = 60
dom_x = np.random.uniform(0, 1.0, n_dom)
pf_y_at_dom_x = (1 - dom_x**0.5)**2   # 与之对应的前沿y值
dom_y = pf_y_at_dom_x + np.random.uniform(0.05, 0.5, n_dom)  # 偏移量适当减小



# 前沿上取8个代表点
idx_pf = np.linspace(0, len(pf_x)-1, 8, dtype=int)
pf_pts_x, pf_pts_y = pf_x[idx_pf], pf_y[idx_pf]

scatter_s = config.get_scatter_size(width_ratio)

ax1.scatter(dom_x, dom_y, c='#A9CCE3', s=scatter_s, edgecolors='#5DADE2',
            linewidths=0.8, label='被支配解', zorder=3, alpha=0.8)
ax1.plot(pf_x, pf_y, color='#C0392B', linewidth=2.8, linestyle='-',
         label='帕累托前沿', zorder=4)
ax1.scatter(pf_pts_x, pf_pts_y, c='#E74C3C', s=scatter_s*1.6, edgecolors='#922B21',
            linewidths=1.5, label='帕累托最优解', zorder=5)

# 支配关系标注（x1在前沿，x2在右上方，符合最小化支配）
x1 = 0.25
y1 = (1 - x1**0.5)**2   # 约 0.0668
x2, y2 = 0.55, 0.70
ax1.scatter([x1], [y1], c='#E74C3C', s=scatter_s*1.6, edgecolors='#922B21', linewidths=1.5, zorder=6)
ax1.scatter([x2], [y2], c='#A9CCE3', s=scatter_s, edgecolors='#5DADE2', linewidths=0.8, zorder=6)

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

ax1.text(x1-0.05, y1-0.06, r'$\mathbf{x}_1$',
         color='#922B21', fontweight='bold')
ax1.text(x2+0.03, y2+0.03, r'$\mathbf{x}_2$',
         color='#2471A3', fontweight='bold')

# 可行域阴影（前沿右上方）
ax1.fill_between(pf_x, pf_y, 1.5, alpha=0.06, color='#2C3E50', zorder=1)
ax1.text(0.75, 0.95, '可行区域', color='#7F8C8D',
         ha='center', va='center', fontstyle='italic')

# --- 统一显示设置 ---
disp1 = config.apply_display_settings(ax1)
if disp1.get('show_title'):
    ax1.set_title('帕累托支配与帕累托前沿', fontweight='bold')
if disp1.get('show_axis_labels'):
    ax1.set_xlabel('目标 $f_1$ (最小化)')
    ax1.set_ylabel('目标 $f_2$ (最小化)')
if disp1.get('show_legend'):
    ax1.legend(loc='upper right', framealpha=0.95, edgecolor='gray')

# 坐标轴范围（适配新前沿）
ax1.set_xlim(-0.05, 1.15)
ax1.set_ylim(-0.05, 1.15)  # 上限改成1.15，贴合0→1范围
ax1.set_aspect('equal')

# 保存并关闭
config.save_figure(fig1, 'fig2_1_pareto')
plt.close(fig1)

# ================================================================
#  图2(a): 快速非支配排序 (原左子图，独立保存)
# ================================================================
figsize2a = config.get_figure_size(width_ratio=width_ratio, aspect_ratio=1)
fig2a, ax2a = plt.subplots(figsize=figsize2a)

np.random.seed(2024)
n_total = 100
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
            for j in dominates[i]:
                dominated_count[j] -= 1
    return fronts

fronts = non_dominated_sort(f1_all, f2_all)
layer_colors  = ['#E74C3C', '#3498DB', '#27AE60', '#F39C12']
layer_labels  = [r'$\mathcal{F}_1$ (等级1)', r'$\mathcal{F}_2$ (等级2)',
                 r'$\mathcal{F}_3$ (等级3)', r'$\mathcal{F}_4$ (等级4)']
layer_markers = ['o', 's', 'D', '^']
scatter_s = config.get_scatter_size(width_ratio)

for k, front in enumerate(fronts[:4]):
    f1_f = np.sort(f1_all[front])
    idx  = np.argsort(f1_all[front])
    f2_f = f2_all[front][idx]
    c, lb, mk = layer_colors[k], layer_labels[k], layer_markers[k]
    if k == 0:
        ax2a.plot(f1_f, f2_f, color=c, lw=2.0, alpha=0.5, zorder=3)
    ax2a.scatter(f1_f, f2_f, c=c, s=scatter_s, edgecolors='black', lw=0.8,
                 marker=mk, label=lb, zorder=5, alpha=0.9)

ax2a.annotate('', xy=(2.5, 3.0), xytext=(0.5, 1),
              arrowprops=dict(arrowstyle='->', color="#D42D10", lw=2.0,
                             connectionstyle='arc3,rad=0.2'))
ax2a.text(2.3, 2.8, '剥离方向', color="#DB2518",
          ha='center', fontstyle='italic', rotation=32,zorder=8)

disp2a = config.apply_display_settings(ax2a)
if disp2a.get('show_title'):
    ax2a.set_title('快速非支配排序', fontweight='bold')
if disp2a.get('show_axis_labels'):
    ax2a.set_xlabel('目标 $f_1$')
    ax2a.set_ylabel('目标 $f_2$')
if disp2a.get('show_legend'):
    ax2a.legend(loc='upper right', framealpha=0.95)

# 其他特定样式
ax2a.grid(linestyle=':', alpha=0.5)   # 如果apply_display_settings已自动设置网格，此行可删；但为了保持视觉一致，保留也无碍（不会重复）
config.save_figure(fig2a, 'fig2_2a_nsga2_nondominated_sort')
plt.close(fig2a)

# ================================================================
#  图2(b): 拥挤度距离 (原右子图，独立保存)
# ================================================================
figsize2b = config.get_figure_size(width_ratio=width_ratio, aspect_ratio=1.0)
fig2b, ax2b = plt.subplots(figsize=figsize2b)

t = np.linspace(0.05, 0.95, 9)
f1_pts = t
f2_pts = 1 - np.sqrt(1 - t**2)

i_hl, i_pr, i_nx = 4, 3, 5

ax2b.plot(f1_pts, f2_pts, color='#3498DB', lw=1.5, alpha=0.4, zorder=3)
ax2b.scatter(f1_pts, f2_pts, c='#3498DB', s=scatter_s, edgecolors='black', lw=0.8, zorder=5)
ax2b.scatter(f1_pts[i_hl], f2_pts[i_hl], c='#E74C3C', s=scatter_s*1.8,
             edgecolors='black', lw=1.5, zorder=6, label='个体 $i$')
ax2b.scatter(f1_pts[i_pr], f2_pts[i_pr], c='#F39C12', s=scatter_s*1.4,
             edgecolors='black', lw=1.2, zorder=6, marker='s', label='邻居 $i{-}1$')
ax2b.scatter(f1_pts[i_nx], f2_pts[i_nx], c='#F39C12', s=scatter_s*1.4,
             edgecolors='black', lw=1.2, zorder=6, marker='s', label='邻居 $i{+}1$')
ax2b.scatter([f1_pts[0]], [f2_pts[0]], c='#27AE60', s=scatter_s*3, edgecolors='black',
             lw=1.2, zorder=6, marker='*', label='边界点 ($d{=}\\infty$)')
ax2b.scatter([f1_pts[-1]], [f2_pts[-1]], c='#27AE60', s=scatter_s*3, edgecolors='black',
             lw=1.2, zorder=6, marker='*')

# ===================== 【关键修复】拥挤度矩形坐标正确 =====================
rect = Rectangle(
    (f1_pts[i_pr], f2_pts[i_nx]),       # 左下角
    f1_pts[i_nx] - f1_pts[i_pr],         # 宽度
    f2_pts[i_pr] - f2_pts[i_nx],         # 高度
    lw=1.5, edgecolor='#E74C3C', facecolor='#E74C3C', alpha=0.45, linestyle='-', zorder=4
)
ax2b.add_patch(rect)

# 辅助虚线
ax2b.plot([f1_pts[i_pr], f1_pts[i_nx]], [f2_pts[i_hl], f2_pts[i_hl]], color='#E74C3C', lw=1.2, linestyle=':', zorder=4)
ax2b.plot([f1_pts[i_hl], f1_pts[i_hl]], [f2_pts[i_pr], f2_pts[i_nx]], color='#E74C3C', lw=1.2, linestyle=':', zorder=4)

# # 公式箭头（修复旋转、乱码、遮挡）
# y_anno = f2_pts[i_hl] - 0.06
# ax2b.annotate('', xy=(f1_pts[i_nx], y_anno), xytext=(f1_pts[i_pr], y_anno), arrowprops=dict(arrowstyle='<->', color='#2C3E50', lw=1.8))
# ax2b.text((f1_pts[i_pr]+f1_pts[i_nx])/2, y_anno-0.045, r'$f_1^{i+1} - f_1^{i-1}$', color='#2C3E50', ha='center', va='top', fontsize=9)

# x_anno = f1_pts[i_hl] + 0.045
# ax2b.annotate('', xy=(x_anno, f2_pts[i_pr]), xytext=(x_anno, f2_pts[i_nx]), arrowprops=dict(arrowstyle='<->', color='#2C3E50', lw=1.8))
# ax2b.text(x_anno+0.035, (f2_pts[i_pr]+f2_pts[i_nx])/2, r'$f_2^{i-1} - f_2^{i+1}$', color='#2C3E50', ha='left', va='center', fontsize=9)

# 文本说明
ax2b.text(0.30, 0.4, '拥挤度距离\n= 阴影矩形的周长', color='#2C3E50', ha='center', va='center',
          bbox=dict(boxstyle='round,pad=0.4', facecolor='#FEF9E7', edgecolor='#F39C12', alpha=0.9), fontsize=9)

disp2b = config.apply_display_settings(ax2b)
if disp2b.get('show_title'):
    ax2b.set_title('拥挤度距离', fontweight='bold')
if disp2b.get('show_axis_labels'):
    ax2b.set_xlabel('目标 $f_1$')
    ax2b.set_ylabel('目标 $f_2$')
if disp2b.get('show_legend'):
    ax2b.legend(loc='upper right', framealpha=0.95)

# ax2b.set_aspect('equal')
# ax2b.set_xlim(-0.08, 1.18)
# ax2b.set_ylim(-0.08, 1.15)

config.save_figure(fig2b, 'fig2_2b_nsga2_crowding_distance')
plt.close(fig2b)

# 可选：如需显示所有图，去掉注释
plt.show()