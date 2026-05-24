#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
论文配图：可行概率 (PoF) 约束软化机制示意图（放宽边界版，简化标注）
"""

import numpy as np
import matplotlib.pyplot as plt
from scipy.stats import norm
import os

# ========================= 全局配置 =========================
FONT_SCALE = 1.0
DEFAULT_SAVE_DIR = "./plots"
os.makedirs(DEFAULT_SAVE_DIR, exist_ok=True)

WORD_PAGE_WIDTH_CM = 14.66
INCH_TO_CM = 2.54
FULL_WIDTH_INCH = WORD_PAGE_WIDTH_CM / INCH_TO_CM
ASPECT_RATIO = 0.6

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

# ========================= 数据计算 =========================
stress_limit = 20.0  # MPa
mu_safe, sigma_safe = 8.9, 1.0
mu_explore, sigma_explore = 20.7, 1.82
mu_eliminate, sigma_eliminate = 25.0, 0.5

# 原始 PoF
pof_safe_raw = norm.cdf((stress_limit - mu_safe) / sigma_safe)
pof_explore_raw = norm.cdf((stress_limit - mu_explore) / sigma_explore)
pof_eliminate_raw = norm.cdf((stress_limit - mu_eliminate) / sigma_eliminate)

# 放宽后的可行概率
pof_safe = min(1.0, 2 * pof_safe_raw)
pof_explore = min(1.0, 2 * pof_explore_raw)
pof_eliminate = min(1.0, 2 * pof_eliminate_raw)

# ========================= 绘图 =========================
fig, ax = plt.subplots(figsize=(FULL_WIDTH_INCH, FULL_WIDTH_INCH * ASPECT_RATIO))
x = np.linspace(3, 30, 1000)

scenarios = [
    (mu_safe, sigma_safe, '#27ae60',
     f'安全区  μ={mu_safe:.1f}, σ={sigma_safe:.1f} → PoF = {pof_safe:.2f}'),
    (mu_explore, sigma_explore, '#2980b9',
     f'探索区  μ={mu_explore:.1f}, σ={sigma_explore:.1f} → PoF = {pof_explore:.2f}'),
    (mu_eliminate, sigma_eliminate, '#c0392b',
     f'淘汰区  μ={mu_eliminate:.1f}, σ={sigma_eliminate:.1f} → PoF = {pof_eliminate:.2f}'),
]

for mu, sigma, color, label in scenarios:
    y = norm.pdf(x, mu, sigma)
    ax.plot(x, y, color=color, linewidth=2.0, label=label, zorder=3)
    mask = x <= stress_limit
    ax.fill_between(x[mask], 0, y[mask], alpha=0.25, color=color, zorder=2)

# 约束边界
ax.axvline(x=stress_limit, color="#ff0000", linestyle='--', linewidth=2.0, zorder=4)
ax.text(stress_limit + 0.3, 0.72,
        r'$S_{\mathrm{limit}}$ = 20 MPa',
        fontsize=10.5*FONT_SCALE, fontweight='bold', color="#f10606", ha='left', va='top')

# 探索区标注
ax.annotate(f'PoF = {pof_explore:.2f} (×2)',
            xy=(stress_limit, norm.pdf(stress_limit, mu_explore, sigma_explore)),
            xytext=(14, 0.28), fontsize=9.5*FONT_SCALE, fontweight='bold', color='#2980b9',
            arrowprops=dict(arrowstyle='->', color='#2980b9', lw=1.5),
            ha='center', va='bottom',
            bbox=dict(boxstyle='round,pad=0.4', facecolor='white',
                      edgecolor='#2980b9', alpha=0.92, linewidth=1.0))

# 安全区标注
ax.text(mu_safe, norm.pdf(mu_safe, mu_safe, sigma_safe) + 0.03,
        f'PoF = {pof_safe:.2f}',
        fontsize=9.0*FONT_SCALE, fontweight='bold',
        color='#27ae60', ha='center', va='bottom',
        bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                  edgecolor='#27ae60', alpha=0.92))

# 淘汰区标注
ax.text(mu_eliminate, norm.pdf(mu_eliminate, mu_eliminate, sigma_eliminate) + 0.05,
        f'PoF = {pof_eliminate:.2f}',
        fontsize=9.0*FONT_SCALE, fontweight='bold',
        color='#c0392b', ha='center', va='bottom',
        bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                  edgecolor='#c0392b', alpha=0.92))

# 公式框1: 放宽 PoF 定义
ax.text(0.02, 0.97,
        r'$PoF_{\mathrm{soft}}(\mathbf{x}) = \min\left(1,\; 2\times'
        r'\Phi\!\left(\frac{S_{\mathrm{limit}} - \mu_S(\mathbf{x})}'
        r'{\sigma_S(\mathbf{x})}\right)\right)$',
        transform=ax.transAxes, fontsize=10.5*FONT_SCALE,
        va='top', ha='left',
        bbox=dict(boxstyle='round,pad=0.5', facecolor='#fef9e7',
                  edgecolor='#f39c12', alpha=0.95, linewidth=1.5))

# 公式框2: 采集函数
ax.text(0.02, 0.80,
        r'$\alpha_{\mathrm{soft}}(\mathbf{x}) = \left[\alpha \cdot \Delta HV + (1\!-\!\alpha) \cdot \xi\right]'
        r' \times PoF_{\mathrm{soft}}(\mathbf{x})$',
        transform=ax.transAxes, fontsize=10.0*FONT_SCALE,
        va='top', ha='left',
        bbox=dict(boxstyle='round,pad=0.5', facecolor='#ebf5fb',
                  edgecolor='#2980b9', alpha=0.95, linewidth=1.5))

# 坐标轴
if SHOW_AXIS_LABELS:
    ax.set_xlabel('预测应力  $S$  (MPa)', labelpad=8)
    ax.set_ylabel('概率密度  $f(S)$', labelpad=8)
ax.set_xlim(3, 30)
ax.set_ylim(0, 1)
if SHOW_TICK_LABELS:
    ax.tick_params(axis='both')
# loc 字符串	位置
# 'upper right'	右上角
# 'upper left'	左上角
# 'lower left'	左下角
# 'lower right'	右下角
# 'right'	右侧中央
# 'center left'	左侧中央
# 'center right'	右侧中央
# 'lower center'	底部中央
# 'upper center'	顶部中央
# 'center'	图形中央
if SHOW_LEGEND:
    ax.legend(loc='center right', framealpha=0.9, edgecolor='#bdc3c7',
              fancybox=True, borderpad=0.8, labelspacing=0.6)
if SHOW_GRID:
    ax.grid(True, alpha=0.2, linestyle='-', linewidth=0.5)
    ax.set_axisbelow(True)

plt.tight_layout()
save_figure(fig, 'PoF_mechanism_soft_simple')
plt.show()