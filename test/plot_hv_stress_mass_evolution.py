import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import os

# ===== 全局字体设置 =====
# 指定字体族为 sans-serif（无衬线体），让 Matplotlib 优先使用无衬线字体
plt.rcParams['font.family'] = 'sans-serif'

# 设置无衬线字体列表，按优先级依次尝试：黑体(SimHei) → 微软雅黑 → DejaVu Sans（英文）
# 这样中文会优先用黑体或微软雅黑显示，英文回退到 DejaVu Sans，避免出现方框
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']

# 修复负号 '-' 显示为方块的问题，让负号正常显示为短横线
plt.rcParams['axes.unicode_minus'] = False

# 指定数学字体集为 dejavusans，与主文字风格一致，避免公式中出现衬线体
plt.rcParams['mathtext.fontset'] = 'dejavusans'

# ===== 统一基准字号（14 pt，适合论文插图） =====
# 全局默认字体大小
plt.rcParams['font.size'] = 18
# 子图标题大小（通常与全局一致）
plt.rcParams['axes.titlesize'] = 18
# 坐标轴标签大小
plt.rcParams['axes.labelsize'] = 18
# X 轴刻度标签大小（稍小于轴标签，层次分明）
plt.rcParams['xtick.labelsize'] = 18
# Y 轴刻度标签大小
plt.rcParams['ytick.labelsize'] = 18
# 图例文字大小（略小，不喧宾夺主）
plt.rcParams['legend.fontsize'] = 15

os.makedirs('plots', exist_ok=True)

# ===== 图1: 超体积收敛曲线 =====
fig, ax1 = plt.subplots(figsize=(10, 5.5))

rounds = np.arange(1, 11)
hv = [1.3684, 1.3863, 1.3948, 1.4158, 1.4158, 1.4221, 1.4249, 1.4255, 1.4256, 1.4260]

ax1.plot(rounds, hv, 'o-', color='#1565C0', linewidth=2.5, markersize=8,
         markerfacecolor='white', markeredgewidth=2, markeredgecolor='#1565C0', zorder=5)

for i in range(len(hv)):
    offset_y = 12 if i % 2 == 0 else -16
    ax1.annotate(f'{hv[i]:.4f}', xy=(rounds[i], hv[i]),
                 xytext=(0, offset_y), textcoords='offset points',
                 fontsize=9, ha='center', color='#1565C0', fontweight='bold')

ax1.set_xlabel('迭代轮次')
ax1.set_ylabel('归一化超体积', color='#1565C0')
ax1.tick_params(axis='y', labelcolor='#1565C0')
ax1.set_xlim(0.5, 10.5)
ax1.set_ylim(1.358, 1.438)
ax1.set_xticks(rounds)
ax1.grid(axis='y', alpha=0.3, linestyle=':')

# 增量柱状图
ax2 = ax1.twinx()
inc_vals = [0.0179, 0.0085, 0.0210, 0.0000, 0.0063, 0.0028, 0.0006, 0.0001, 0.0004]
ax2.bar(rounds[1:], inc_vals, width=0.5, alpha=0.5, color='#E65100',
        edgecolor='#E65100', linewidth=1, zorder=2)
ax2.set_ylabel('HV增量', color='#E65100')
ax2.tick_params(axis='y', labelcolor='#E65100')
ax2.set_ylim(-0.002, 0.025)

# 收敛阈值线
ax2.axhline(0.002, color='#C62828', linewidth=1.5, linestyle='--', alpha=0.6)
ax2.text(10.4, 0.0022, '收敛\n阈值', fontsize=9, color='#C62828', va='bottom')

# 三阶段底色
ax1.axvspan(0.5, 3.5, alpha=0.06, color='#4CAF50')
ax1.axvspan(3.5, 6.5, alpha=0.06, color='#2196F3')
ax1.axvspan(6.5, 10.5, alpha=0.06, color='#FF9800')
ax1.text(2, 1.360, '阶段I\n探索', fontsize=10, ha='center',
         color='#2E7D32', fontweight='bold')
ax1.text(5, 1.360, '阶段II\n验证', fontsize=10, ha='center',
         color='#1565C0', fontweight='bold')
ax1.text(8.5, 1.360, '阶段III\n收敛', fontsize=10, ha='center',
         color='#E65100', fontweight='bold')

# 图例
from matplotlib.lines import Line2D
legend_elements = [
    Line2D([0], [0], color='#1565C0', marker='o', linewidth=2.5, label='归一化HV'),
    Line2D([0], [0], color='#E65100', linewidth=8, alpha=0.5, label='HV增量'),
]
ax1.legend(handles=legend_elements, loc='center right', framealpha=0.9)

plt.tight_layout()
plt.savefig('plots/HV_convergence.svg', bbox_inches='tight', transparent=True)
plt.savefig('plots/HV_convergence.png', dpi=200, bbox_inches='tight', transparent=True)
plt.savefig('plots/HV_convergence.pdf', bbox_inches='tight', transparent=True)
print("Saved: plots/HV_convergence.png & .pdf")

# ===== 图2: 可行点应力范围演化 =====
fig, ax = plt.subplots(figsize=(10, 4.5))

rounds = np.arange(1, 11)
stress_min = [3.0, 2.6, 5.0, 4.0, 3.4, 3.2, 3.4, 3.5, 2.7, 4.1]
stress_max = [10.6, 9.5, 30.0, 28.7, 28.6, 24.0, 20.1, 19.2, 23.0, 20.8]

ax.fill_between(rounds, stress_min, stress_max, alpha=0.3, color='#42A5F5', label='可行应力范围')
ax.plot(rounds, stress_min, 'v-', color='#1565C0', markersize=6, linewidth=1.5)
ax.plot(rounds, stress_max, '^-', color='#1565C0', markersize=6, linewidth=1.5)
ax.axhline(30, color='#C62828', linewidth=2, linestyle='--', label=r'$S_{lim}$ = 30 MPa')
ax.axhline(45, color='#C62828', linewidth=1, linestyle=':', alpha=0.5, label=r'$1.5 \times S_{lim}$ = 45 MPa')

ax.set_xlabel('迭代轮次')
ax.set_ylabel('应力 (MPa)')
ax.set_xlim(0.5, 10.5)
ax.set_xticks(rounds)
ax.legend(loc='upper right')
ax.grid(axis='y', alpha=0.3, linestyle=':')

ax.annotate('前沿扩展\n至边界', xy=(3, 30), xytext=(4.5, 38),
             color='#C62828', fontweight='bold',
            arrowprops=dict(arrowstyle='->', color='#C62828', lw=1.5))
ax.annotate('前沿\n收缩', xy=(7, 20.1), xytext=(8.5, 28),
             color='#1565C0', fontweight='bold',
            arrowprops=dict(arrowstyle='->', color='#1565C0', lw=1.5))

plt.tight_layout()
plt.savefig('plots/stress_range_evolution.svg', bbox_inches='tight', transparent=True)
plt.savefig('plots/stress_range_evolution.png', dpi=200, bbox_inches='tight', transparent=True)
plt.savefig('plots/stress_range_evolution.pdf', bbox_inches='tight', transparent=True)
print("Saved: plots/stress_range_evolution.png & .pdf")

# ===== 图3: 各轮最轻候选点演化 =====
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))

masses = [1.1701, 0.9078, 0.7907, 1.0518, 0.8889, 0.7967, 0.8775, 0.8029, 0.9470, 0.9630]
stresses = [8.2, 8.8, 19.3, 13.0, 17.7, 17.4, 17.7, 17.4, 15.8, 18.2]

ax1.plot(rounds, masses, 'o-', color='#1565C0', linewidth=2, markersize=7,
         markerfacecolor='white', markeredgewidth=2, markeredgecolor='#1565C0')
ax1.axhline(0.79, color='gray', linewidth=1, linestyle=':', alpha=0.5)
ax1.text(10.3, 0.79, '0.79kg', fontsize=10, color='gray', va='center')
ax1.set_xlabel('迭代轮次')
ax1.set_ylabel('最轻质量 (kg)')
ax1.set_xlim(0.5, 10.5)
ax1.set_xticks(rounds)
ax1.grid(axis='y', alpha=0.3, linestyle=':')

ax2.plot(rounds, stresses, 's-', color='#E65100', linewidth=2, markersize=7,
         markerfacecolor='white', markeredgewidth=2, markeredgecolor='#E65100')
ax2.axhline(30, color='#C62828', linewidth=1.5, linestyle='--', alpha=0.6, label=r'$S_{lim}$')
ax2.set_xlabel('迭代轮次')
ax2.set_ylabel('预测应力 (MPa)')
ax2.set_xlim(0.5, 10.5)
ax2.set_xticks(rounds)
ax2.legend()
ax2.grid(axis='y', alpha=0.3, linestyle=':')

plt.tight_layout()
plt.savefig('plots/lightest_point_evolution.svg', bbox_inches='tight', transparent=True)
plt.savefig('plots/lightest_point_evolution.png', dpi=200, bbox_inches='tight', transparent=True)
plt.savefig('plots/lightest_point_evolution.pdf', bbox_inches='tight', transparent=True)
print("Saved: plots/lightest_point_evolution.png & .pdf")