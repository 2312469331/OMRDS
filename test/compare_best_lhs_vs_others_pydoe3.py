# compare_best_lhs_vs_others.py
"""
使用 pyDOE3 maximin LHS（最优 LHS）与蒙特卡洛随机、Sobol 序列、Halton 序列对比。
生成一维直方图、二维散点图、最大最小距离柱状图、Morris-Mitchell 柱状图。
全部独立文件，中文标题，透明背景 PNG + PDF。
需要安装：pip install pyDOE3 scipy matplotlib numpy
"""
import os
import sys
from pathlib import Path
sys.path.append(str(Path.cwd()))  # <-- 就这一行解决！
import numpy as np
import matplotlib.pyplot as plt
from scipy.spatial.distance import pdist
from scipy.stats.qmc import Sobol, Halton
from pyDOE3 import lhs
from config import DESIGN_VARS


# ---------- 中文字体 ----------
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False

# ---------- 配置 ----------
N_POINTS = 100
VAR_X = "壁厚"
VAR_Y = "底面厚度"
design_vars = list(DESIGN_VARS.keys())
bounds = np.array([[DESIGN_VARS[v][0], DESIGN_VARS[v][1]] for v in design_vars])
n_vars = len(design_vars)
idx_x = design_vars.index(VAR_X)
idx_y = design_vars.index(VAR_Y)

SAVE_DIR = "./plots/sampling_comparison"
os.makedirs(SAVE_DIR, exist_ok=True)

# ---------- 生成四种采样 ----------
# 1. 蒙特卡洛随机
np.random.seed(42)
X_mcs = bounds[:, 0] + np.random.rand(N_POINTS, n_vars) * (bounds[:, 1] - bounds[:, 0])

# 2. 最优 LHS (pyDOE3 maximin)
lhd_maximin = lhs(n=n_vars, samples=N_POINTS, criterion='maximin',seed=42, iterations=100)
X_lhs_best = bounds[:, 0] + lhd_maximin * (bounds[:, 1] - bounds[:, 0])

# 3. Sobol 序列
sobol_sampler = Sobol(d=n_vars, seed=42)
X_sobol = bounds[:, 0] + sobol_sampler.random(n=N_POINTS) * (bounds[:, 1] - bounds[:, 0])

# 4. Halton 序列
halton_sampler = Halton(d=n_vars, seed=42)
X_halton = bounds[:, 0] + halton_sampler.random(n=N_POINTS) * (bounds[:, 1] - bounds[:, 0])

methods = ['蒙特卡洛随机', '最优LHS (maximin)', 'Sobol 序列', 'Halton 序列']
samples = {
    '蒙特卡洛随机': X_mcs,
    '最优LHS (maximin)': X_lhs_best,
    'Sobol 序列': X_sobol,
    'Halton 序列': X_halton
}
colors = {
    '蒙特卡洛随机': 'lightblue',
    '最优LHS (maximin)': 'lightcoral',
    'Sobol 序列': 'lightgreen',
    'Halton 序列': 'plum'
}

# ---------- 计算均匀性指标 ----------
def maximin(X):
    return np.min(pdist(X))

def morris_mitchell(X, q=2.0):
    return np.sum(pdist(X) ** (-q)) ** (1.0 / q)

metrics = {}
for name in methods:
    X = samples[name]
    metrics[name] = {
        '最大最小距离': maximin(X),
        'Morris-Mitchell 值': morris_mitchell(X)
    }
    print(f"{name}: 最大最小距离 = {metrics[name]['最大最小距离']:.4f}, Morris-Mitchell = {metrics[name]['Morris-Mitchell 值']:.4f}")

# ---------- 通用保存函数 ----------
def save_single_fig(fig, basename):
    for fmt in ['png', 'pdf', 'svg']:
        path = os.path.join(SAVE_DIR, f'{basename}.{fmt}')
        fig.savefig(path, dpi=300, bbox_inches='tight', transparent=True)
        print(f'已保存 {path}')
    plt.close(fig)

# ================= 1. 一维直方图（VAR_X） =================
for name in methods:
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.hist(samples[name][:, idx_x], bins=15, edgecolor='black', color=colors[name], alpha=0.8)
    ax.set_xlabel(VAR_X)
    ax.set_ylabel('频数')
    ax.set_title(f'{name} - {VAR_X} 分布直方图')
    ax.grid(axis='y', alpha=0.3)
    plt.tight_layout()
    save_single_fig(fig, f'一维直方图_{VAR_X}_{name}')

# ================= 2. 二维散点图 =================
for name in methods:
    fig, ax = plt.subplots(figsize=(7, 6))
    X = samples[name]
    ax.scatter(X[:, idx_x], X[:, idx_y], c=colors[name], edgecolors='k',
               linewidth=0.3, s=30, alpha=0.8)
    ax.set_xlabel(VAR_X)
    ax.set_ylabel(VAR_Y)
    ax.set_title(f'{name} (N={N_POINTS})')
    ax.set_xlim(bounds[idx_x][0], bounds[idx_x][1])
    ax.set_ylim(bounds[idx_y][0], bounds[idx_y][1])
    ax.grid(alpha=0.3)
    plt.tight_layout()
    save_single_fig(fig, f'二维散点_{VAR_X}-{VAR_Y}_{name}')

# ================= 3. 最大最小距离柱状图 =================
maximin_vals = [metrics[m]['最大最小距离'] for m in methods]
fig1, ax1 = plt.subplots(figsize=(8, 5))
bars1 = ax1.bar(methods, maximin_vals, color=list(colors.values()), edgecolor='black')
ax1.set_title('最大最小距离准则（越大越好）')
ax1.set_ylabel('样本间最小欧氏距离')
for bar, val in zip(bars1, maximin_vals):
    ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.005,
             f'{val:.3f}', ha='center', fontsize=11)
plt.xticks(rotation=15, ha='right')
plt.tight_layout()
save_single_fig(fig1, '指标_最大最小距离')

# ================= 4. Morris-Mitchell 柱状图 =================
mm_vals = [metrics[m]['Morris-Mitchell 值'] for m in methods]
fig2, ax2 = plt.subplots(figsize=(8, 5))
bars2 = ax2.bar(methods, mm_vals, color=list(colors.values()), edgecolor='black')
ax2.set_title('Morris-Mitchell 准则（越小越好）')
ax2.set_ylabel('Φ₂ 值')
for bar, val in zip(bars2, mm_vals):
    ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.001,
             f'{val:.3f}', ha='center', fontsize=11)
plt.xticks(rotation=15, ha='right')
plt.tight_layout()
save_single_fig(fig2, '指标_Morris_Mitchell')

print(f"\n所有图像已保存至 {SAVE_DIR}")