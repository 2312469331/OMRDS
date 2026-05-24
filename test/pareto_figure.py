import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

# ======================== 全局设置 ========================
plt.rcParams['font.family'] = ['SimHei']
plt.rcParams['font.size'] = 18                     # 全局字体大小
plt.rcParams['axes.titlesize'] = 18                 # 标题
plt.rcParams['axes.labelsize'] = 18                 # 坐标轴标签
plt.rcParams['xtick.labelsize'] = 18                # X轴刻度
plt.rcParams['ytick.labelsize'] = 18                # Y轴刻度
plt.rcParams['legend.fontsize'] = 18                # 图例
plt.rcParams['axes.linewidth'] = 1.0
plt.rcParams['xtick.direction'] = 'in'
plt.rcParams['ytick.direction'] = 'in'
plt.rcParams['axes.unicode_minus'] = False

# ================================================================
#  图2-1: Pareto前沿与支配关系
# ================================================================
fig1, ax1 = plt.subplots(figsize=(7, 6))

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
ax1.scatter(dom_x, dom_y, c='#A9CCE3', s=50, edgecolors='#5DADE2',
            linewidths=0.8, label='被支配解', zorder=3, alpha=0.8)
# Pareto前沿线
ax1.plot(pf_x, pf_y, color='#C0392B', linewidth=2.8, linestyle='-',
         label='帕累托前沿', zorder=4)
# 非支配解
ax1.scatter(pf_pts_x, pf_pts_y, c='#E74C3C', s=80, edgecolors='#922B21',
            linewidths=1.5, label='帕累托最优解', zorder=5)

# --- 支配关系标注 ---
x1, y1 = 0.25, 0.33
x2, y2 = 0.55, 0.70
ax1.scatter([x1], [y1], c='#E74C3C', s=80, edgecolors='#922B21', linewidths=1.5, zorder=6)
ax1.scatter([x2], [y2], c='#A9CCE3', s=50, edgecolors='#5DADE2', linewidths=0.8, zorder=6)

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
fig1.savefig('plots/fig2_1_pareto.pdf', bbox_inches='tight', transparent=True)
fig1.savefig('plots/fig2_1_pareto.png', dpi=300, bbox_inches='tight', transparent=True)
plt.show()

# ================================================================
#  图2-2: 快速非支配排序 + 拥挤度距离
# ================================================================
fig2, axes2 = plt.subplots(1, 2, figsize=(13, 5.5))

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
    ax.scatter(f1_f, f2_f, c=c, s=70, edgecolors='black', lw=0.8,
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
ax.scatter(f1_pts, f2_pts, c='#3498DB', s=70, edgecolors='black', lw=0.8, zorder=5)
# 个体 i
ax.scatter(f1_pts[i_hl], f2_pts[i_hl], c='#E74C3C', s=130,
           edgecolors='black', lw=1.5, zorder=6, label='个体 $i$')
# 邻居
ax.scatter(f1_pts[i_pr], f2_pts[i_pr], c='#F39C12', s=100,
           edgecolors='black', lw=1.2, zorder=6, marker='s', label='邻居 $i{-}1$')
ax.scatter(f1_pts[i_nx], f2_pts[i_nx], c='#F39C12', s=100,
           edgecolors='black', lw=1.2, zorder=6, marker='s', label='邻居 $i{+}1$')
# 边界点
ax.scatter([f1_pts[0]], [f2_pts[0]], c='#27AE60', s=120, edgecolors='black',
           lw=1.2, zorder=6, marker='*', label='边界点 ($d{=}\\infty$)')
ax.scatter([f1_pts[-1]], [f2_pts[-1]], c='#27AE60', s=120, edgecolors='black',
           lw=1.2, zorder=6, marker='*')

# 拥挤度矩形
rect = Rectangle((f1_pts[i_pr], f2_pts[i_nx]),
                 f1_pts[i_nx]-f1_pts[i_pr], f2_pts[i_pr]-f2_pts[i_nx],
                 lw=2, edgecolor='#E74C3C', facecolor='#E74C3C',
                 alpha=0.12, linestyle='--', zorder=4)
ax.add_patch(rect)

# 虚线参考线
ax.plot([f1_pts[i_hl], f1_pts[i_pr]], [f2_pts[i_hl], f2_pts[i_hl]],
        color='#E74C3C', lw=1.2, linestyle=':', zorder=4)
ax.plot([f1_pts[i_hl], f1_pts[i_hl]], [f2_pts[i_hl], f2_pts[i_nx]],
        color='#E74C3C', lw=1.2, linestyle=':', zorder=4)

# 水平标注
y_anno = f2_pts[i_hl] - 0.055
ax.annotate('', xy=(f1_pts[i_nx], y_anno), xytext=(f1_pts[i_pr], y_anno),
            arrowprops=dict(arrowstyle='<->', color='#2C3E50', lw=1.8))
ax.text((f1_pts[i_pr]+f1_pts[i_nx])/2, y_anno-0.04,
        r'$f_1^{i+1} - f_1^{i-1}$', color='#2C3E50',
        ha='center', va='top', fontweight='bold')

# 垂直标注
x_anno = f1_pts[i_hl] + 0.04
ax.annotate('', xy=(x_anno, f2_pts[i_pr]), xytext=(x_anno, f2_pts[i_nx]),
            arrowprops=dict(arrowstyle='<->', color='#2C3E50', lw=1.8))
ax.text(x_anno+0.03, (f2_pts[i_pr]+f2_pts[i_nx])/2,
        r'$f_2^{i-1} - f_2^{i+1}$', color='#2C3E50',
        ha='left', va='center', fontweight='bold', rotation=90)

# 说明文字
ax.text(0.75, 0.38, '拥挤度距离\n= 阴影矩形的周长',
        color='#2C3E50', ha='center', va='center',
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
fig2.savefig('fig2_2_nsga2.pdf', bbox_inches='tight', transparent=True)
fig2.savefig('fig2_2_nsga2.png', dpi=300, bbox_inches='tight', transparent=True)
plt.show()