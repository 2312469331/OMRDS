"""
使用 pyDOE3 maximin + SciPy random-cd 两种最优LHS对比
蒙特卡洛 / pyDOE3最优LHS / SciPy最优LHS / Sobol / Halton

已适配 utils/plot_config.py 绘图配置架构
"""
import os
import sys
from pathlib import Path
sys.path.append(str(Path.cwd()))

import numpy as np
import matplotlib.pyplot as plt
from scipy.spatial.distance import pdist
from scipy.stats.qmc import Sobol, Halton, LatinHypercube
from pyDOE3 import lhs
from config import DESIGN_VARS
from scipy.stats import qmc

# ========== 使用绘图配置架构 ==========
from utils.plot_config import PlotConfig, PlotPresets

# 使用紧凑配置预设（适合并排显示多个小图）
config = PlotPresets.compact()

# ---------- 配置 ----------
N_POINTS = 100
VAR_X = "壁厚"
VAR_Y = "底面厚度"
design_vars = list(DESIGN_VARS.keys())
bounds = np.array([[DESIGN_VARS[v][0], DESIGN_VARS[v][1]] for v in design_vars])
n_vars = len(design_vars)
idx_x = design_vars.index(VAR_X)
idx_y = design_vars.index(VAR_Y)

# 使用配置的保存目录（在子目录中保存）
SAVE_DIR = os.path.join(config.save_dir, "sampling_comparison_5method")
os.makedirs(SAVE_DIR, exist_ok=True)

# ---------- 生成 5 种采样 ----------
np.random.seed(42)

# 1. 蒙特卡洛随机
X_mcs = bounds[:, 0] + np.random.rand(N_POINTS, n_vars) * (bounds[:, 1] - bounds[:, 0])

# 2. pyDOE3 最优 LHS (maximin)
lhd_pydoe = lhs(n=n_vars, samples=N_POINTS, criterion='maximin', iterations=100)
X_lhs_pydoe = bounds[:, 0] + lhd_pydoe * (bounds[:, 1] - bounds[:, 0])

# 3. ✅ SciPy 最优拉丁超立方（最强版本 random-cd）
sampler_scipy = LatinHypercube(d=n_vars, seed=42, optimization="random-cd")
lhd_scipy = sampler_scipy.random(n=N_POINTS)
X_lhs_scipy = qmc.scale(lhd_scipy, bounds[:, 0], bounds[:, 1])

# 4. Sobol
sobol_sampler = Sobol(d=n_vars, seed=42)
X_sobol = bounds[:, 0] + sobol_sampler.random(n=N_POINTS) * (bounds[:, 1] - bounds[:, 0])

# 5. Halton
halton_sampler = Halton(d=n_vars, seed=42)
X_halton = bounds[:, 0] + halton_sampler.random(n=N_POINTS) * (bounds[:, 1] - bounds[:, 0])

# ========== 5 种方法对比 ==========
methods = [
    '蒙特卡洛随机',
    'pyDOE3最优LHS(maximin)',
    'SciPy最优LHS(random-cd)',
    'Sobol 序列',
    'Halton 序列'
]
samples = {
    '蒙特卡洛随机': X_mcs,
    'pyDOE3最优LHS(maximin)': X_lhs_pydoe,
    'SciPy最优LHS(random-cd)': X_lhs_scipy,
    'Sobol 序列': X_sobol,
    'Halton 序列': X_halton
}
colors = {
    '蒙特卡洛随机': 'lightblue',
    'pyDOE3最优LHS(maximin)': 'lightcoral',
    'SciPy最优LHS(random-cd)': 'gold',
    'Sobol 序列': 'lightgreen',
    'Halton 序列': 'plum'
}

# ---------- 均匀性指标 ----------
def maximin(X):
    return np.min(pdist(X))

def morris_mitchell(X, q=2.0):
    return np.sum(pdist(X) ** (-q)) ** (1.0 / q)

metrics = {}
for name in methods:
    X = samples[name]
    metrics[name] = {
        '最大最小距离': maximin(X),
        'Morris-Mitchell': morris_mitchell(X)
    }
    print(f"{name:20s} | 最小间距={metrics[name]['最大最小距离']:.4f} | M-M={metrics[name]['Morris-Mitchell']:.4f}")

# ---------- 保存工具（使用配置） ----------
def save_single_fig(fig, basename, save_dir=None, plot_config=None):
    """使用配置保存图片"""
    if plot_config is None:
        plot_config = config
    if save_dir is None:
        save_dir = SAVE_DIR
    
    for fmt in plot_config.formats:
        path = os.path.join(save_dir, f'{basename}.{fmt}')
        if fmt in ['pdf', 'svg']:
            fig.savefig(path, bbox_inches='tight', transparent=True)
        else:
            fig.savefig(path, dpi=plot_config.dpi, bbox_inches='tight', transparent=True)
    plt.close(fig)

# ================= 1. 一维直方图 =================
for name in methods:
    # 使用配置的尺寸（1/2页面宽度）
    fig_width, fig_height = config.get_figure_size('1/2')
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    ax.hist(samples[name][:, idx_x], bins=15, color=colors[name], edgecolor='black', alpha=0.8)
    
    # 应用配置的显示设置
    display_settings = config.apply_display_settings(ax)
    
    if display_settings['show_title']:
        ax.set_title(f'{name} - {VAR_X} 分布')
    
    save_single_fig(fig, f'直方图_{name}')

# ================= 2. 二维散点图 =================
for name in methods:
    # 使用配置的尺寸（1/2页面宽度）
    fig_width, fig_height = config.get_figure_size('1/2')
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    X = samples[name]
    ax.scatter(X[:, idx_x], X[:, idx_y], c=colors[name], s=30, edgecolors='k', linewidth=0.3)
    
    # 应用配置的显示设置
    display_settings = config.apply_display_settings(ax)
    
    if display_settings['show_title']:
        ax.set_title(f'{name} (N={N_POINTS})')
    
    ax.set_xlim(bounds[idx_x])
    ax.set_ylim(bounds[idx_y])
    
    save_single_fig(fig, f'散点_{name}')

# ================= 3. 最大最小距离（越大越好） =================
fig_width, fig_height = config.get_figure_size('1/2')  # 1/2页宽
fig, ax = plt.subplots(figsize=(fig_width, fig_height))

vals = [metrics[m]['最大最小距离'] for m in methods]
bars = ax.bar(methods, vals, color=list(colors.values()), edgecolor='black')

# 应用配置的显示设置
display_settings = config.apply_display_settings(ax)

if display_settings['show_title']:
    ax.set_title('最大最小距离（越大→分布越均匀）')

for b, v in zip(bars, vals):
    ax.text(b.get_x()+b.get_width()/2, v+0.002, f'{v:.3f}', ha='center')

plt.xticks(rotation=10, ha='right')
save_single_fig(fig, '指标_最大最小距离')

# ================= 4. Morris-Mitchell（越小越好） =================
fig_width, fig_height = config.get_figure_size('1/2')  # 1/2页宽
fig, ax = plt.subplots(figsize=(fig_width, fig_height))

vals = [metrics[m]['Morris-Mitchell'] for m in methods]
bars = ax.bar(methods, vals, color=list(colors.values()), edgecolor='black')

# 应用配置的显示设置
display_settings = config.apply_display_settings(ax)

if display_settings['show_title']:
    ax.set_title('Morris-Mitchell（越小→分布越均匀）')

for b, v in zip(bars, vals):
    ax.text(b.get_x()+b.get_width()/2, v+0.02, f'{v:.2f}', ha='center')

plt.xticks(rotation=10, ha='right')
save_single_fig(fig, '指标_Morris_Mitchell')

print(f"\n✅ 5种采样对比完成！图片保存在：\n{SAVE_DIR}")