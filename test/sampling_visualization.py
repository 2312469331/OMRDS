import numpy as np
import pandas as pd
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from scipy.spatial.distance import pdist, squareform

# ========================= 全局缩放与路径 =========================
FONT_SCALE = 1.0
DEFAULT_SAVE_DIR = "./plots"
os.makedirs(DEFAULT_SAVE_DIR, exist_ok=True)

# ========================= 排版相关 =========================
WORD_PAGE_WIDTH_CM = 14.66
INCH_TO_CM = 2.54
WIDTH_RATIOS = {
    '1': 1.0,
    '1/2': 0.5,
    '1/3': 0.333,
    '1/4': 0.25
}
DEFAULT_ASPECT_RATIO = 1

# ========================= 科学计数法 =========================
SCI_LIMITS = (-2, 2)

# ========================= 🔥 全局显示开关（现在真正生效！） =========================
SHOW_TITLE = False       # 总开关：标题
SHOW_AXIS_LABELS = True  # 坐标轴标签
SHOW_LEGEND = True
SHOW_GRID = True
SHOW_TICK_LABELS = True

# ========================= Matplotlib 全局配置 =========================
plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['SimHei', 'Microsoft YaHei', 'DejaVu Sans'],
    'axes.unicode_minus': False,
    'mathtext.fontset': 'dejavusans',
    'font.size': 10.5 * FONT_SCALE,
    'axes.titlesize': 9.5 * FONT_SCALE,
    'axes.labelsize': 9.5 * FONT_SCALE,
    'xtick.labelsize': 9.5 * FONT_SCALE,
    'ytick.labelsize': 9.5 * FONT_SCALE,
    'legend.fontsize': 9.5 * FONT_SCALE,
    'figure.titlesize': 9.5 * FONT_SCALE,
    'lines.markersize': 3.5 * FONT_SCALE,
    'axes.formatter.use_mathtext': False,
    'axes.formatter.limits': SCI_LIMITS,
    'xtick.direction': 'in',  # X轴刻度朝
    'ytick.direction': 'in',  # Y轴刻度朝
    
})

# ======================== 工具函数：统一保存图片 ========================
def save_figure(fig, filename):
    path = os.path.join(DEFAULT_SAVE_DIR, filename)
    fig.savefig(f"{path}.pdf", bbox_inches='tight', transparent=True)
    fig.savefig(f"{path}.png", dpi=300, bbox_inches='tight', transparent=True)
    fig.savefig(f"{path}.svg", bbox_inches='tight', transparent=True)
    plt.close(fig)
    print(f"✅ 已保存：{path} (pdf/png/svg)")

# ======================== 采样函数 ========================
def random_sampling(n, dim, lb=0, ub=1):
    return np.random.uniform(lb, ub, (n, dim))

def lhs_sampling(n, dim, lb=0, ub=1):
    samples = np.zeros((n, dim))
    for k in range(dim):
        perm = np.random.permutation(n)
        xi = np.random.uniform(0, 1, n)
        samples[:, k] = lb + (perm + xi) / n * (ub - lb)
    return samples

def max_min_criterion(X):
    if len(X) <= 1:
        return 0
    D = squareform(pdist(X, 'euclidean'))
    np.fill_diagonal(D, np.inf)
    return np.min(D)

def opt_lhs_sampling(n, dim, lb=0, ub=1, n_iter=8000):
    best = lhs_sampling(n, dim, lb, ub)
    best_score = max_min_criterion(best)
    cur = best.copy()
    cur_score = best_score
    T, T_min, alpha = 1.0, 1e-4, 0.995
    for _ in range(n_iter):
        new = cur.copy()
        k = np.random.randint(dim)
        i, j = np.random.choice(n, 2, replace=False)
        new[i, k], new[j, k] = new[j, k], new[i, k]
        s = max_min_criterion(new)
        if s > cur_score or np.random.random() < np.exp((s - cur_score) / T):
            cur, cur_score = new, s
            if cur_score > best_score:
                best, best_score = cur.copy(), cur_score
        T = max(T * alpha, T_min)
    return best

# ======================== 尺寸计算 ========================
width_third = (WORD_PAGE_WIDTH_CM / INCH_TO_CM) * WIDTH_RATIOS['1/3']
fig12_width = width_third * 3
fig_height = width_third / DEFAULT_ASPECT_RATIO + 0.5

width_half = (WORD_PAGE_WIDTH_CM / INCH_TO_CM) * WIDTH_RATIOS['1/2']
fig3_width = width_half * 2
fig3_height = width_half / DEFAULT_ASPECT_RATIO + 0.5

# ======================== 统一样式函数（🔥 全局控制核心） ========================
def apply_global_style(ax, title=None):
    ax.set_aspect('equal')

    # 标题开关
    if SHOW_TITLE and title:
        ax.set_title(title, fontweight='bold')
    else:
        ax.set_title('')

    # 坐标轴标签开关
    if not SHOW_AXIS_LABELS:
        ax.set_xlabel('')
        ax.set_ylabel('')

    # 刻度开关
    if not SHOW_TICK_LABELS:
        ax.set_xticklabels([])
        ax.set_yticklabels([])

# ======================== 数据计算（完全不动） ========================
n_samples, n_dim = 10, 2
X_rand = random_sampling(n_samples, n_dim)
X_lhs = lhs_sampling(n_samples, n_dim)
X_opt = opt_lhs_sampling(n_samples, n_dim)

titles = ['(a) 随机采样', '(b) 拉丁超立方采样', '(c) 最优拉丁超立方采样']
data_list = [X_rand, X_lhs, X_opt]
colors = ['#C0392B', '#2471A3', '#1E8449']
markers = ['o', 's', 'D']

# ======================== 独立图1a：随机采样 ========================
fig, ax = plt.subplots(figsize=(width_third, fig_height))
data, title, color, mk = X_rand, titles[0], colors[0], markers[0]
for i in range(n_samples + 1):
    ax.axhline(y=i/n_samples, color='#BDBDBD', lw=0.5, ls='--', zorder=0)
    ax.axvline(x=i/n_samples, color='#BDBDBD', lw=0.5, ls='--', zorder=0)
s_global = plt.rcParams['lines.markersize'] ** 2
ax.scatter(data[:,0], data[:,1], c=color, marker=mk, edgecolors='black', linewidths=0.6, zorder=5)
bins = np.linspace(0, 1, n_samples+1)
hx, _ = np.histogram(data[:,0], bins=bins)
hy, _ = np.histogram(data[:,1], bins=bins)
for b in range(n_samples):
    if hx[b]:
        ax.add_patch(Rectangle((bins[b], 1), 1/n_samples, 0.02*hx[b], transform=ax.transData, clip_on=False, facecolor=color, edgecolor='black', lw=0.3, alpha=0.6))
    if hy[b]:
        ax.add_patch(Rectangle((1, bins[b]), 0.02*hy[b], 1/n_samples, transform=ax.transData, clip_on=False, facecolor=color, edgecolor='black', lw=0.3, alpha=0.6))
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_xlabel('$x_1$')
ax.set_ylabel('$x_2$')
apply_global_style(ax, title)
plt.tight_layout()
save_figure(fig, 'fig1a_random_sampling')

# ======================== 独立图1b：拉丁超立方采样 ========================
fig, ax = plt.subplots(figsize=(width_third, fig_height))
data, title, color, mk = X_lhs, titles[1], colors[1], markers[1]
for i in range(n_samples + 1):
    ax.axhline(y=i/n_samples, color='#BDBDBD', lw=0.5, ls='--', zorder=0)
    ax.axvline(x=i/n_samples, color='#BDBDBD', lw=0.5, ls='--', zorder=0)
s_global = plt.rcParams['lines.markersize'] ** 2
ax.scatter(data[:,0], data[:,1], c=color, marker=mk, edgecolors='black', linewidths=0.6, zorder=5)
bins = np.linspace(0, 1, n_samples+1)
hx, _ = np.histogram(data[:,0], bins=bins)
hy, _ = np.histogram(data[:,1], bins=bins)
for b in range(n_samples):
    if hx[b]:
        ax.add_patch(Rectangle((bins[b], 1), 1/n_samples, 0.02*hx[b], transform=ax.transData, clip_on=False, facecolor=color, edgecolor='black', lw=0.3, alpha=0.6))
    if hy[b]:
        ax.add_patch(Rectangle((1, bins[b]), 0.02*hy[b], 1/n_samples, transform=ax.transData, clip_on=False, facecolor=color, edgecolor='black', lw=0.3, alpha=0.6))
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_xlabel('$x_1$')
ax.set_ylabel('$x_2$')
apply_global_style(ax, title)
plt.tight_layout()
save_figure(fig, 'fig1b_lhs')

# ======================== 独立图1c：最优拉丁超立方采样 ========================
fig, ax = plt.subplots(figsize=(width_third, fig_height))
data, title, color, mk = X_opt, titles[2], colors[2], markers[2]
for i in range(n_samples + 1):
    ax.axhline(y=i/n_samples, color='#BDBDBD', lw=0.5, ls='--', zorder=0)
    ax.axvline(x=i/n_samples, color='#BDBDBD', lw=0.5, ls='--', zorder=0)
s_global = plt.rcParams['lines.markersize'] ** 2
ax.scatter(data[:,0], data[:,1], c=color, marker=mk, edgecolors='black', linewidths=0.6, zorder=5)
bins = np.linspace(0, 1, n_samples+1)
hx, _ = np.histogram(data[:,0], bins=bins)
hy, _ = np.histogram(data[:,1], bins=bins)
for b in range(n_samples):
    if hx[b]:
        ax.add_patch(Rectangle((bins[b], 1), 1/n_samples, 0.02*hx[b], transform=ax.transData, clip_on=False, facecolor=color, edgecolor='black', lw=0.3, alpha=0.6))
    if hy[b]:
        ax.add_patch(Rectangle((1, bins[b]), 0.02*hy[b], 1/n_samples, transform=ax.transData, clip_on=False, facecolor=color, edgecolor='black', lw=0.3, alpha=0.6))
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_xlabel('$x_1$')
ax.set_ylabel('$x_2$')
apply_global_style(ax, title)
plt.tight_layout()
save_figure(fig, 'fig1c_opt_lhs')

# ======================== 独立图2a：设计空间分层 ========================
fig, ax = plt.subplots(figsize=(width_third, fig_height))
for i in range(n_samples + 1):
    ax.axhline(y=i/n_samples, color='#7F8C8D', lw=0.7)
    ax.axvline(x=i/n_samples, color='#7F8C8D', lw=0.7)
for i in range(n_samples):
    x_pos = (i + 0.5) / n_samples
    ax.text(x_pos, -0.04, f'{i+1}', ha='center', va='center', fontsize=6)
    y_pos = (n_samples - 0.5 - i) / n_samples
    ax.text(-0.04, y_pos, f'{i+1}', ha='center', va='center', fontsize=6)
ax.set_xlim(-0.1, 1.05)
ax.set_ylim(-0.1, 1.05)
ax.set_xlabel('$x_1$')
ax.set_ylabel('$x_2$')
apply_global_style(ax, '(a) 设计空间分层')
plt.tight_layout()
save_figure(fig, 'fig2a_stratification')

# ======================== 独立图2b：随机排列 ========================
fig, ax = plt.subplots(figsize=(width_third, fig_height))
for i in range(n_samples + 1):
    ax.axhline(y=i/n_samples, color='#D5D8DC', lw=0.5, ls='--')
    ax.axvline(x=i/n_samples, color='#D5D8DC', lw=0.5, ls='--')
np.random.seed(123)
perm1 = np.random.permutation(n_samples)
perm2 = np.random.permutation(n_samples)
xi1 = np.random.uniform(0, 1, n_samples)
xi2 = np.random.uniform(0, 1, n_samples)
all_px, all_py = [], []
for i in range(n_samples):
    c, r = perm1[i], perm2[i]
    px = (c + xi1[i]) / n_samples
    py = (r + xi2[i]) / n_samples
    all_px.append(px)
    all_py.append(py)
    ax.add_patch(Rectangle((c/n_samples, (n_samples-1-r)/n_samples), 1/n_samples, 1/n_samples, facecolor='#AED6F1', edgecolor='#2471A3', lw=1, alpha=0.5))
s_global = plt.rcParams['lines.markersize'] ** 2
ax.scatter(px, py, c='#2471A3',  edgecolors='black', linewidths=0.6, zorder=5)
ax.scatter(all_px, all_py, c='#2471A3',  edgecolors='black', linewidths=0.6, zorder=5)
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_xlabel('$x_1$')
ax.set_ylabel('$x_2$')
apply_global_style(ax, '(b) 随机排列')
plt.tight_layout()
save_figure(fig, 'fig2b_permutation')

# ======================== 独立图2c：拉丁超立方采样结果 ========================
fig, ax = plt.subplots(figsize=(width_third, fig_height))
for i in range(n_samples + 1):
    ax.axhline(y=i/n_samples, color='#D5D8DC', lw=0.5, ls='--')
    ax.axvline(x=i/n_samples, color='#D5D8DC', lw=0.5, ls='--')
for px, py in zip(all_px, all_py):
    ax.scatter(px, py, c='#2471A3', edgecolors='black', linewidths=0.6, zorder=5)
    ax.scatter(px, -0.03, c='#C0392B',  alpha=0.7, clip_on=False, zorder=6)
    ax.scatter(-0.03, py, c='#C0392B',  alpha=0.7, clip_on=False, zorder=6)
ax.set_xlim(-0.08, 1.02)
ax.set_ylim(-0.08, 1.02)
ax.set_xlabel('$x_1$')
ax.set_ylabel('$x_2$')
apply_global_style(ax, '(c) 拉丁超立方采样结果')
plt.tight_layout()
save_figure(fig, 'fig2c_lhs_result')

# ======================== 数据准备（完全不动） ========================
np.random.seed(77)
n2 = 15
X_lhs2 = lhs_sampling(n2, 2)
X_opt2 = opt_lhs_sampling(n2, 2, n_iter=10000)

# ======================== 独立图3a：标准拉丁超立方采样 ========================
fig, ax = plt.subplots(figsize=(width_half, fig3_height))
data, title, color, mk = X_lhs2, '(a) 标准拉丁超立方采样($N=15$)', '#2471A3', 's'
for i in range(n2 + 1):
    ax.axhline(y=i/n2, color='#E5E8E8', lw=0.5, ls='--')
    ax.axvline(x=i/n2, color='#E5E8E8', lw=0.5, ls='--')
s_global = plt.rcParams['lines.markersize'] ** 2
ax.scatter(data[:,0], data[:,1], c=color, marker=mk, edgecolors='black', linewidths=0.6, zorder=5)
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_xlabel('$x_1$')
ax.set_ylabel('$x_2$')
apply_global_style(ax, title)
dmin = max_min_criterion(data)
ax.text(0.97, 0.03, f'$d_{{min}}={dmin:.3f}$', transform=ax.transAxes, ha='right', va='bottom', bbox=dict(boxstyle='round,pad=0.3', fc='white', ec='gray', alpha=0.9), zorder=999)
plt.tight_layout()
save_figure(fig, 'fig3a_standard_lhs')

# ======================== 独立图3b：最优拉丁超立方采样 ========================
fig, ax = plt.subplots(figsize=(width_half, fig3_height))
data, title, color, mk = X_opt2, '(b) 最优拉丁超立方采样($N=15$)', '#1E8449', 'D'
for i in range(n2 + 1):
    ax.axhline(y=i/n2, color='#E5E8E8', lw=0.5, ls='--')
    ax.axvline(x=i/n2, color='#E5E8E8', lw=0.5, ls='--')
s_global = plt.rcParams['lines.markersize'] ** 2
ax.scatter(data[:,0], data[:,1], c=color, marker=mk, edgecolors='black', linewidths=0.6, zorder=5)
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_xlabel('$x_1$')
ax.set_ylabel('$x_2$')
apply_global_style(ax, title)
dmin = max_min_criterion(data)
ax.text(0.97, 0.03, f'$d_{{min}}={dmin:.3f}$', transform=ax.transAxes, ha='right', va='bottom', bbox=dict(boxstyle='round,pad=0.3', fc='white', ec='gray', alpha=0.9), zorder=999)
plt.tight_layout()
save_figure(fig, 'fig3b_optimal_lhs')

print("\n🎉 所有独立图片生成完成！已保存至：", DEFAULT_SAVE_DIR)