#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
论文配图：冰箱抽屉多目标优化（全局配置版）
  图1: 超体积收敛曲线（双轴）
  图2: 可行点应力范围演化
  图3: 各轮最轻候选点演化
"""

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import os

# ========================= 全局配置 =========================
FONT_SCALE = 1.0
DEFAULT_SAVE_DIR = "./plots"
os.makedirs(DEFAULT_SAVE_DIR, exist_ok=True)

WORD_PAGE_WIDTH_CM = 14.66
INCH_TO_CM = 2.54
FULL_WIDTH_INCH = WORD_PAGE_WIDTH_CM / INCH_TO_CM       # ≈5.77 inches

# 各图高宽比（可根据需要微调）
ASPECT_RATIO_HV = 0.55          # 超体积曲线
ASPECT_RATIO_STRESS = 0.45     # 应力范围演化
ASPECT_RATIO_LIGHT = 0.48      # 最轻点演化（双子图）

SCI_LIMITS = (-2, 2)

SHOW_TITLE = False
SHOW_AXIS_LABELS = True
SHOW_LEGEND = True
SHOW_GRID = True
SHOW_TICK_LABELS = True

plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['SimHei', 'Microsoft YaHei', 'DejaVu Sans'],
    'axes.unicode_minus': False,
    'mathtext.fontset': 'dejavusans',
    'font.size': 10.5 * FONT_SCALE,
    'axes.titlesize': 10.5 * FONT_SCALE,
    'axes.labelsize': 10.5 * FONT_SCALE,
    'xtick.labelsize': 9.0 * FONT_SCALE,
    'ytick.labelsize': 9.0 * FONT_SCALE,
    'legend.fontsize': 9.0 * FONT_SCALE,
    'figure.titlesize': 10.5 * FONT_SCALE,
    'lines.markersize': 3.5 * FONT_SCALE,
    'axes.formatter.use_mathtext': False,
    'axes.formatter.limits': SCI_LIMITS,
    'xtick.direction': 'in',
    'ytick.direction': 'in',
})

def save_figure(fig, filename):
    path = os.path.join(DEFAULT_SAVE_DIR, filename)
    fig.savefig(f"{path}.pdf", bbox_inches='tight', transparent=True)
    fig.savefig(f"{path}.png", dpi=300, bbox_inches='tight', transparent=True)
    fig.savefig(f"{path}.svg", bbox_inches='tight', transparent=True)
    plt.close(fig)
    print(f"✅ 已保存：{path} (pdf/png/svg)")

# ===== 图1: 超体积收敛曲线 =====
fig, ax1 = plt.subplots(figsize=(FULL_WIDTH_INCH, FULL_WIDTH_INCH * ASPECT_RATIO_HV))

rounds = np.arange(1, 11)
hv = [1.3684, 1.3863, 1.3948, 1.4158, 1.4158, 1.4221, 1.4249, 1.4255, 1.4256, 1.4260]

# HV曲线
ax1.plot(rounds, hv, 'o-', color='#1565C0', linewidth=2.0, markersize=6,
         markerfacecolor='white', markeredgewidth=1.5, markeredgecolor='#1565C0', zorder=5)

for i in range(len(hv)):
    offset_y = 10 if i % 2 == 0 else -14
    ax1.annotate(f'{hv[i]:.4f}', xy=(rounds[i], hv[i]),
                 xytext=(0, offset_y), textcoords='offset points',
                  ha='center', color='#1565C0', fontweight='bold')

ax1.set_xlabel('迭代轮次', labelpad=8)
ax1.set_ylabel('归一化超体积', color='#1565C0', labelpad=8)
ax1.tick_params(axis='y', labelcolor='#1565C0')
ax1.set_xlim(0.5, 10.5)
ax1.set_ylim(1.358, 1.438)
ax1.set_xticks(rounds)
ax1.grid(axis='y', alpha=0.3, linestyle=':')

# 增量柱状图
ax2 = ax1.twinx()
inc_vals = [0.0179, 0.0085, 0.0210, 0.0000, 0.0063, 0.0028, 0.0006, 0.0001, 0.0004]
ax2.bar(rounds[1:], inc_vals, width=0.5, alpha=0.5, color='#E65100',
        edgecolor='#E65100', linewidth=0.8, zorder=2)
ax2.set_ylabel('超体积增量', color='#E65100', labelpad=8)
ax2.tick_params(axis='y', labelcolor='#E65100')
ax2.set_ylim(-0.002, 0.025)

# 收敛阈值线
ax2.axhline(0.002, color='#C62828', linewidth=1.2, linestyle='--', alpha=0.6)
ax2.text(0.95, 0.20, '收敛阈值', transform=ax2.transAxes,
         ha='right', va='bottom', color='#C62828', fontweight='bold')
# 三阶段底色
ax1.axvspan(0.5, 3.5, alpha=0.06, color='#4CAF50')
ax1.axvspan(3.5, 6.5, alpha=0.06, color='#2196F3')
ax1.axvspan(6.5, 10.5, alpha=0.06, color='#FF9800')
ax1.text(2, 1.360, '阶段一\n探索',  ha='center',
         color='#2E7D32', fontweight='bold')
ax1.text(5, 1.360, '阶段二\n验证',  ha='center',
         color='#1565C0', fontweight='bold')
ax1.text(8.5, 1.360, '阶段三\n收敛',  ha='center',
         color='#E65100', fontweight='bold')

# 图例
legend_elements = [
    Line2D([0], [0], color='#1565C0', marker='o', linewidth=2.0, markersize=5, label='归一化超体积'),
    Line2D([0], [0], color='#E65100', linewidth=8, alpha=0.5, label='超体积增量'),
]
ax1.legend(handles=legend_elements, loc='center right', framealpha=0.9)

plt.tight_layout()
save_figure(fig, 'HV_convergence')

# ===== 图2: 可行点应力范围演化 =====
fig, ax = plt.subplots(figsize=(FULL_WIDTH_INCH, FULL_WIDTH_INCH * ASPECT_RATIO_STRESS))

rounds = np.arange(1, 11)
stress_min = [3.0, 2.6, 5.0, 4.0, 3.4, 3.2, 3.4, 3.5, 2.7, 4.1]
stress_max = [10.6, 9.5, 30.0, 28.7, 28.6, 24.0, 20.1, 19.2, 23.0, 20.8]

ax.fill_between(rounds, stress_min, stress_max, alpha=0.3, color='#42A5F5', label='可行应力范围')
ax.plot(rounds, stress_min, 'v-', color='#1565C0', markersize=6, linewidth=1.5)
ax.plot(rounds, stress_max, '^-', color='#1565C0', markersize=6, linewidth=1.5)
ax.axhline(30, color='#C62828', linewidth=1.5, linestyle='--', label=r'$S_{lim}$ = 30 MPa')
ax.axhline(45, color='#C62828', linewidth=1.0, linestyle=':', alpha=0.5, label=r'$1.5 \times S_{lim}$ = 45 MPa')

ax.set_xlabel('迭代轮次', labelpad=8)
ax.set_ylabel('应力 (MPa)', labelpad=8)
ax.set_xlim(0.5, 10.5)
ax.set_xticks(rounds)
ax.legend( loc='upper right')
ax.grid(axis='y', alpha=0.3, linestyle=':')

# 标注R3扩展
ax.annotate('前沿扩展到边界', xy=(3, 30), xytext=(4.5, 38),
             color='#C62828', fontweight='bold',
            arrowprops=dict(arrowstyle='->', color='#C62828', lw=1.2))
ax.annotate('前沿收缩', xy=(7, 20.1), xytext=(8.5, 28),
             color='#1565C0', fontweight='bold',
            arrowprops=dict(arrowstyle='->', color='#1565C0', lw=1.2))

plt.tight_layout()
save_figure(fig, 'stress_range_evolution')

# ===== 图3: 各轮最轻候选点演化 =====
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(FULL_WIDTH_INCH, FULL_WIDTH_INCH * ASPECT_RATIO_LIGHT))

masses = [1.1701, 0.9078, 0.7907, 1.0518, 0.8889, 0.7967, 0.8775, 0.8029, 0.9470, 0.9630]
stresses = [8.2, 8.8, 19.3, 13.0, 17.7, 17.4, 17.7, 17.4, 15.8, 18.2]

ax1.plot(rounds, masses, 'o-', color='#1565C0', linewidth=2.0, markersize=6,
         markerfacecolor='white', markeredgewidth=1.5, markeredgecolor='#1565C0')
ax1.axhline(0.79, color='gray', linewidth=0.8, linestyle=':', alpha=0.5)
ax1.text(10.3, 0.79, '0.79kg',  color='gray', va='center')
ax1.set_xlabel('迭代轮次', labelpad=8)
ax1.set_ylabel('最轻质量 (kg)', labelpad=8)
ax1.set_xlim(0.5, 10.5)
ax1.set_xticks(rounds)
ax1.grid(axis='y', alpha=0.3, linestyle=':')

ax2.plot(rounds, stresses, 's-', color='#E65100', linewidth=2.0, markersize=6,
         markerfacecolor='white', markeredgewidth=1.5, markeredgecolor='#E65100')
ax2.axhline(30, color='#C62828', linewidth=1.2, linestyle='--', alpha=0.6, label=r'$S_{lim}$')
ax2.set_xlabel('迭代轮次', labelpad=8)
ax2.set_ylabel('预测应力 (MPa)', labelpad=8)
ax2.set_xlim(0.5, 10.5)
ax2.set_xticks(rounds)
ax2.legend(fontsize=9*FONT_SCALE)
ax2.grid(axis='y', alpha=0.3, linestyle=':')

plt.tight_layout()
save_figure(fig, 'lightest_point_evolution')

plt.show()