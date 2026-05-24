#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
论文配图：冰箱抽屉多目标优化
  图6-3: 超体积收敛曲线
  图6-4: 应力代理模型精度
已适配全局配置：全宽排版、统一字体、透明背景、save_figure 输出。
"""

import numpy as np
import matplotlib.pyplot as plt
import os

# ========================= 全局配置 =========================
FONT_SCALE = 1.0
DEFAULT_SAVE_DIR = "./plots"
os.makedirs(DEFAULT_SAVE_DIR, exist_ok=True)

WORD_PAGE_WIDTH_CM = 14.66
INCH_TO_CM = 2.54
FULL_WIDTH_INCH = WORD_PAGE_WIDTH_CM / INCH_TO_CM   # ≈ 5.77 inches
ASPECT_RATIO_1 = 0.7   # 图6-3 高宽比
ASPECT_RATIO_2 = 0.7   # 图6-4 高宽比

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

# ============ 数据 ============
rounds = [1, 2, 3, 4, 5, 6, 7]
hv = [1.3057, 1.3206, 1.3307, 1.3374, 1.3375, 1.3397, 1.3415]
stress_r2 = [0.875, 0.832, 0.851, 0.846, 0.847, 0.840, 0.838]
boundary_rmse = [2.562, 3.001, 3.071, 2.591, 2.592, 2.667, 2.558]

# ============================================================
# 图6-3: 超体积收敛曲线（全宽）
# ============================================================
fig1, ax1 = plt.subplots(figsize=(FULL_WIDTH_INCH, FULL_WIDTH_INCH * ASPECT_RATIO_1))

ax1.plot(rounds, hv, 'o-', color='#2c3e50', linewidth=2.5, markersize=7,
         markerfacecolor='white', markeredgewidth=1.5, zorder=5)
ax1.fill_between(rounds, 1.29, hv, alpha=0.08, color='#3498db')

# HV增量标注（使用 rcParams 中的默认字体大小）
for i in range(1, len(hv)):
    delta = hv[i] - hv[i-1]
    color = '#27ae60' if delta >= 0.005 else ('#e67e22' if delta >= 0.001 else '#e74c3c')
    ax1.annotate(f'+{delta:.4f}',
                 xy=(rounds[i], hv[i]),
                 xytext=(0, 18), textcoords='offset points',
                 fontsize=9.0 * FONT_SCALE, ha='center', color=color, fontweight='bold',
                 bbox=dict(boxstyle='round,pad=0.2', facecolor='white',
                          edgecolor=color, alpha=0.85, linewidth=0.8))

# 收敛区间
ax1.axvspan(4.5, 7.5, alpha=0.06, color='#e74c3c')
ax1.text(6, 1.298, '收敛区间', fontsize=10.0 * FONT_SCALE,
         color='#e74c3c', ha='center', fontweight='bold')

# 快速提升区
ax1.annotate('快速提升', xy=(2, 1.3206), xytext=(1.3, 1.295),
             fontsize=10.0 * FONT_SCALE, color='#27ae60', fontweight='bold',
             arrowprops=dict(arrowstyle='->', color='#27ae60', lw=1.5))

ax1.set_xlabel('迭代轮次', labelpad=8)
ax1.set_ylabel('归一化超体积 HV', labelpad=8)
ax1.set_title('冰箱抽屉多目标优化超体积收敛曲线', fontweight='bold', pad=12)
ax1.set_xticks(rounds)
ax1.set_xticklabels([f'R{i}' for i in rounds])
ax1.set_ylim(1.29, 1.355)
ax1.grid(True, alpha=0.25, linewidth=0.5)
ax1.set_axisbelow(True)

# 总提升
total = hv[-1] - hv[0]
ax1.text(0.97, 0.05, f'总HV提升: +{total:.4f} (+{total/hv[0]*100:.2f}%)',
         transform=ax1.transAxes, fontsize=10.0 * FONT_SCALE,
         ha='right', va='bottom', color='#2c3e50', fontweight='bold',
         bbox=dict(boxstyle='round,pad=0.4', facecolor='#fef9e7',
                  edgecolor='#f39c12', alpha=0.9, linewidth=1.0))

plt.tight_layout()
save_figure(fig1, '图6-3_超体积收敛曲线')

# ============================================================
# 图6-4: 应力代理模型精度 (双Y轴，全宽)
# ============================================================
fig2, ax2 = plt.subplots(figsize=(FULL_WIDTH_INCH, FULL_WIDTH_INCH * ASPECT_RATIO_2))

# 左轴: R²
ax2.plot(rounds, stress_r2, 's-', color='#2980b9', linewidth=2.5, markersize=7,
         markerfacecolor='white', markeredgewidth=1.5, label='应力 $R^2$', zorder=5)
ax2.axhline(y=np.mean(stress_r2), color='#2980b9', linestyle=':', alpha=0.5, linewidth=1.0)
ax2.text(5.5, np.mean(stress_r2)-0.008, f'应力$R^2$均值={np.mean(stress_r2):.3f}',
         fontsize=9.0 * FONT_SCALE, color='#2980b9', va='top', zorder=100)

# 右轴: RMSE
ax2t = ax2.twinx()
ax2t.plot(rounds, boundary_rmse, 'D-', color='#c0392b', linewidth=2.5, markersize=7,
          markerfacecolor='white', markeredgewidth=1.5, label='边界RMSE', zorder=5)
ax2t.axhline(y=np.mean(boundary_rmse), color='#c0392b', linestyle=':', alpha=0.5, linewidth=1.0)
ax2t.text(5.5, np.mean(boundary_rmse)+0.06, f'边界RMSE均值={np.mean(boundary_rmse):.2f}',
          fontsize=9.0 * FONT_SCALE, color='#c0392b', va='bottom', zorder=100)

ax2.set_xlabel('迭代轮次', labelpad=8)
ax2.set_ylabel('决定系数 $R^2$', labelpad=8, color='#2980b9')
ax2t.set_ylabel('边界局部RMSE (MPa)', labelpad=8, color='#c0392b')
ax2.set_title('冰箱抽屉应力代理模型精度', fontweight='bold', pad=12)
ax2.set_xticks(rounds)
ax2.set_xticklabels([f'R{i}' for i in rounds])
ax2.set_ylim(0.80, 0.90)
ax2t.set_ylim(2.3, 3.2)
ax2.tick_params(axis='y', colors='#2980b9')
ax2t.tick_params(axis='y', colors='#c0392b')
ax2.grid(True, alpha=0.25, linewidth=0.5)
ax2.set_axisbelow(True)

# 双图例
lines1, labels1 = ax2.get_legend_handles_labels()
lines2, labels2 = ax2t.get_legend_handles_labels()
ax2.legend(lines1 + lines2, labels1 + labels2,
           loc='upper left', framealpha=0.9)

# PoF关键注释
ax2.text(0.03, 0.05,
         '边界RMSE ≈ 2.6 MPa\n'
         '在20 MPa约束处\n'
         '不确定性约占约束的13%',
         transform=ax2.transAxes, fontsize=9.0 * FONT_SCALE,
         ha='left', va='bottom', color='#2c3e50',
         bbox=dict(boxstyle='round,pad=0.4', facecolor='#ebf5fb',
                  edgecolor='#2980b9', alpha=0.9, linewidth=1.0))

plt.tight_layout()
save_figure(fig2, '图6-4_应力模型精度')

plt.show()