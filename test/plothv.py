import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
from scipy.ndimage import uniform_filter1d
from utils.plot_config import PlotConfig   # 全局字体配置

# ============================================================
# 图1：超体积（Hypervolume）2D 示意（单独保存）
# ============================================================
config = PlotConfig()
width_ratio = '1/2'   # 可根据需要调整为 '1/2', '1/3' 等
figsize = config.get_figure_size(width_ratio=width_ratio, aspect_ratio=1)  # 原图宽高比
fig, ax = plt.subplots(figsize=figsize)
fig.patch.set_facecolor('#FAFAFA')
ax.set_facecolor('#F0F4F8')

# Pareto 前沿点
pareto_x = np.array([0.1, 0.2, 0.35, 0.5, 0.7, 0.9])
pareto_y = np.array([0.95, 0.8, 0.6, 0.45, 0.25, 0.1])
ref_x, ref_y = 1.1, 1.1

# 画超体积矩形
colors_rect = ['#AED6F1', '#A9DFBF', '#F9E79F', '#F5CBA7', '#D7BDE2', '#FADBD8']
for i in range(len(pareto_x)):
    width = ref_x - pareto_x[i] if i == len(pareto_x)-1 else pareto_x[i+1]-pareto_x[i]
    height = ref_y - pareto_y[i]
    rect = patches.Rectangle((pareto_x[i], pareto_y[i]), width, height,
                             linewidth=1.2, edgecolor='#2C3E50',
                             facecolor=colors_rect[i], alpha=0.55)
    ax.add_patch(rect)

# 整体超体积区域高亮
ax.fill_between(np.concatenate([[pareto_x[0]], pareto_x, [ref_x]]),
                np.concatenate([[ref_y], pareto_y, [ref_y]]),
                ref_y, alpha=0.08, color='#2C3E50')

# Pareto 前沿线
ax.plot(pareto_x, pareto_y, 'o-', color='#E74C3C', linewidth=2.5, 
        markerfacecolor='white', markeredgewidth=2.5, markeredgecolor='#E74C3C',
        label='Pareto 前沿', zorder=5)

# # 参考点
# ax.plot(ref_x, ref_y, 'X', color='#8E44AD', markersize=16, markeredgewidth=3,
#         label='参考点 $r^*$', zorder=6)
# 参考点
ax.plot(ref_x, ref_y, 'X', color='#8E44AD', markeredgewidth=3,
        label='参考点 $r^*$', zorder=6)
# 标注参考点（无 fontsize）
ax.annotate('参考点 $r^*$', xy=(ref_x, ref_y), xytext=(ref_x-0.08, ref_y+0.06),
            fontweight='bold', color='#8E44AD', ha='right', va='bottom')

# HV 艺术字（保留大字号，属于图形装饰）
center_x = np.mean(pareto_x) * 0.5 + ref_x * 0.5
center_y = np.mean(pareto_y) * 0.3 + ref_y * 0.7
ax.text(center_x-0.05, center_y+0.05, 'HV',  fontweight='bold',
        color='#2C3E50', alpha=0.35, ha='center', va='center', style='italic')

# 虚线从参考点到轴
ax.plot([ref_x, ref_x], [0, ref_y], '--', color='#8E44AD', alpha=0.4, linewidth=1)
ax.plot([0, ref_x], [ref_y, ref_y], '--', color='#8E44AD', alpha=0.4, linewidth=1)
disp = config.apply_display_settings(ax)   # 返回字典

# 坐标轴设置（无 fontsize）
ax.set_xlim(0, 1.25)
ax.set_ylim(0, 1.25)
if disp.get('show_axis_labels'):
    ax.set_xlabel('目标函数 $f_1$（最小化）', fontweight='bold')
    ax.set_ylabel('目标函数 $f_2$（最小化）', fontweight='bold')
if disp.get('show_title'):
    ax.set_title('超体积指标 (Hypervolume) 示意', fontweight='bold', pad=12)

# 应用统一显示设置
config.apply_display_settings(ax)
ax.legend(loc='upper left', framealpha=0.9)
ax.grid(True, alpha=0.3, linestyle='--')

# 添加小箭头说明"越小越好"
ax.annotate('', xy=(0.02, 0.15), xytext=(0.02, 0.45),
            arrowprops=dict(arrowstyle='->', color='gray', lw=1.5))
ax.annotate('', xy=(0.15, 0.02), xytext=(0.45, 0.02),
            arrowprops=dict(arrowstyle='->', color='gray', lw=1.5))
ax.text(0.03, 0.5, '更优', color='gray', ha='left')
ax.text(0.5, 0.03, '更优', color='gray', ha='center')

# # 底部公式说明（仅在此图中保留）
# fig.text(0.5, -0.02,
#          r'$\mathrm{HV}(P, r^*) = \Lambda \left( \bigcup_{\mathbf{x} \in P} [\mathbf{x}, r^*] \right)$'
#          r'$\quad$其中 $P$ 为Pareto解集，$r^*$ 为参考点，$\Lambda$ 为勒贝格测度',
#          ha='center', style='italic', color='#2C3E50',
#          bbox=dict(boxstyle='round,pad=0.5', facecolor='#EBF5FB', edgecolor='#AED6F1', alpha=0.9))

plt.tight_layout(rect=[0, 0.04, 1, 1])
config.save_figure(fig, 'hypervolume_schematic')
plt.close(fig)

# ============================================================
# 图2：超体积收敛曲线（模拟多算法对比，单独保存）
# ============================================================
config2 = PlotConfig()   # 可以复用同一个 config，但为了清晰新建
figsize2 = config2.get_figure_size(width_ratio=width_ratio, aspect_ratio=1)
fig2, ax2 = plt.subplots(figsize=figsize2)
fig2.patch.set_facecolor('#FAFAFA')
ax2.set_facecolor('#F0F4F8')

np.random.seed(42)
generations = np.arange(0, 501, 10)

# 模拟数据
hv_nsga3 = 0.55 - 0.52 * np.exp(-generations/80) + np.random.normal(0, 0.005, len(generations))
hv_nsga3 = np.clip(np.sort(hv_nsga3), 0, 0.58)
hv_moead = 0.52 - 0.48 * np.exp(-generations/100) + np.random.normal(0, 0.006, len(generations))
hv_moead = np.clip(np.sort(hv_moead), 0, 0.55)
hv_nsga2 = 0.50 - 0.46 * np.exp(-generations/120) + np.random.normal(0, 0.007, len(generations))
hv_nsga2 = np.clip(np.sort(hv_nsga2), 0, 0.53)

# 平滑
hv_nsga3_s = uniform_filter1d(hv_nsga3, size=5)
hv_moead_s = uniform_filter1d(hv_moead, size=5)
hv_nsga2_s = uniform_filter1d(hv_nsga2, size=5)

ax2.plot(generations, hv_nsga3_s, '-', color='#E74C3C', linewidth=2.5, label='NSGA-III')
ax2.plot(generations, hv_moead_s, '-', color='#3498DB', linewidth=2.5, label='MOEA/D')
ax2.plot(generations, hv_nsga2_s, '-', color='#27AE60', linewidth=2.5, label='NSGA-II')

ax2.fill_between(generations, hv_nsga3_s, alpha=0.08, color='#E74C3C')
ax2.fill_between(generations, hv_moead_s, alpha=0.08, color='#3498DB')
ax2.fill_between(generations, hv_nsga2_s, alpha=0.08, color='#27AE60')
disp = config.apply_display_settings(ax2)   # 返回字典
# 标注最终值（无 fontsize）
final_idx = -1
ax2.annotate(f'{hv_nsga3_s[final_idx]:.3f}', xy=(generations[final_idx], hv_nsga3_s[final_idx]),
             xytext=(-60, 5), textcoords='offset points', color='#E74C3C', fontweight='bold',
             arrowprops=dict(arrowstyle='->', color='#E74C3C', lw=1.2))
ax2.annotate(f'{hv_moead_s[final_idx]:.3f}', xy=(generations[final_idx], hv_moead_s[final_idx]),
             xytext=(-60, -15), textcoords='offset points', color='#3498DB', fontweight='bold',
             arrowprops=dict(arrowstyle='->', color='#3498DB', lw=1.2))
ax2.annotate(f'{hv_nsga2_s[final_idx]:.3f}', xy=(generations[final_idx], hv_nsga2_s[final_idx]),
             xytext=(-60, -20), textcoords='offset points', color='#27AE60', fontweight='bold',
             arrowprops=dict(arrowstyle='->', color='#27AE60', lw=1.2))
if disp.get('show_axis_labels'):
    ax2.set_xlabel('迭代代数 (Generation)', fontweight='bold')
    ax2.set_ylabel('超体积指标 (HV)', fontweight='bold')
if disp.get('show_title'):
    ax2.set_title('超体积收敛曲线对比', fontweight='bold', pad=12)
ax2.set_xlim(0, 500)
ax2.set_ylim(0, 0.6)

config2.apply_display_settings(ax2)
ax2.legend(loc='lower right', framealpha=0.9)
ax2.grid(True, alpha=0.3, linestyle='--')

plt.tight_layout()
config2.save_figure(fig2, 'hypervolume_convergence')
plt.close(fig2)