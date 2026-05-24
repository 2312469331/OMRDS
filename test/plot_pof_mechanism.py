import numpy as np
import matplotlib.pyplot as plt
from scipy.stats import norm
import os

# ===== 全局字体设置 =====
# 指定字体族为无衬线体，优先使用列表中的中英文字体
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False          # 解决负号显示异常
plt.rcParams['mathtext.fontset'] = 'dejavusans'     # 数学字体风格统一

# 统一基准字号（14 pt，适合论文插图，层次分明）
plt.rcParams['font.size'] = 14
plt.rcParams['axes.titlesize'] = 14
plt.rcParams['axes.labelsize'] = 14
plt.rcParams['xtick.labelsize'] = 13
plt.rcParams['ytick.labelsize'] = 13
plt.rcParams['legend.fontsize'] = 12

os.makedirs('plots', exist_ok=True)

# ===== 参数设置 =====
S_limit = 20  # MPa

scenarios = [
    {'mu': 10, 'sigma': 4, 'color': '#2E7D32', 'fill': '#66BB6A',
     'title_cn': '安全区',
     'desc': r'$\mu_S \ll S_{lim}$，PoF ≈ 0.99'},
    {'mu': 23, 'sigma': 8, 'color': '#1565C0', 'fill': '#42A5F5',
     'title_cn': '探索区',
     'desc': r'$\mu_S > S_{lim}$，$\sigma_S$大，PoF = 0.35'},
    {'mu': 35, 'sigma': 3, 'color': '#C62828', 'fill': '#EF5350',
     'title_cn': '淘汰区',
     'desc': r'$\mu_S \gg S_{lim}$，$\sigma_S$小，PoF ≈ 0.00'},
]

# 计算PoF
for s in scenarios:
    z = (S_limit - s['mu']) / s['sigma']
    s['pof'] = norm.cdf(z)

# ===== 绘图 =====
fig, axes = plt.subplots(1, 3, figsize=(16, 5))
fig.patch.set_alpha(0)  # 整体透明背景

x = np.linspace(-8, 50, 1000)

for ax, s in zip(axes, scenarios):
    mu, sigma = s['mu'], s['sigma']
    color, fill = s['color'], s['fill']
    pof = s['pof']
    
    pdf = norm.pdf(x, mu, sigma)
    
    # 概率密度曲线
    ax.plot(x, pdf, color=color, linewidth=2.5, zorder=5)
    
    # 可行区域填充 (S <= S_limit)
    x_left = x[x <= S_limit]
    pdf_left = norm.pdf(x_left, mu, sigma)
    ax.fill_between(x_left, pdf_left, alpha=0.4, color=fill, zorder=2,
                     label=f'PoF = {pof:.2f}')
    
    # 不可行区域浅灰填充
    x_right = x[x >= S_limit]
    pdf_right = norm.pdf(x_right, mu, sigma)
    ax.fill_between(x_right, pdf_right, alpha=0.08, color='gray', zorder=1)
    
    # 约束边界竖线
    ax.axvline(S_limit, color='#424242', linewidth=2.5, linestyle='--', zorder=6)
    
    # 均值竖线
    ax.axvline(mu, color=color, linewidth=1.5, linestyle=':', alpha=0.6, zorder=4)
    
    # PoF 数值标注（根据位置动态调整样式）
    peak_y = norm.pdf(mu, mu, sigma)
    if pof > 0.5:
        annot_x = (mu + S_limit) / 2
        annot_y = peak_y * 0.5
        ax.annotate(f'PoF = {pof:.2f}',
                     xy=(annot_x, annot_y),
                     fontweight='bold', color=color,
                     ha='center', va='center',
                     bbox=dict(boxstyle='round,pad=0.4', facecolor='white', edgecolor=color, alpha=0.95))
    elif pof > 0.01:
        ax.annotate(f'PoF = {pof:.2f}',
                     xy=(S_limit * 0.55, norm.pdf(S_limit * 0.55, mu, sigma) * 0.7),
                     xytext=(mu - 8, peak_y * 0.75),
                     fontsize=12, fontweight='bold', color=color,
                     arrowprops=dict(arrowstyle='->', color=color, lw=2),
                     bbox=dict(boxstyle='round,pad=0.4', facecolor='white', edgecolor=color, alpha=0.95))
    else:
        ax.annotate(f'PoF = {pof:.2f}',
                     xy=(mu, peak_y * 0.5),
                     xytext=(mu - 6, peak_y * 0.8),
                     fontsize=12, fontweight='bold', color=color,
                     arrowprops=dict(arrowstyle='->', color=color, lw=2),
                     bbox=dict(boxstyle='round,pad=0.4', facecolor='white', edgecolor=color, alpha=0.95))
    
    # S_limit 标注
    ax.text(S_limit, 0.132, r'$S_{lim}$', fontweight='bold',
            color='#424242', ha='center', va='bottom')
    
    # mu 标注
    ax.text(mu, -0.006, r'$\mu_S$', ha='center', color=color, fontweight='bold')
    
    # 子图标题
    ax.set_title(s['title_cn'], fontweight='bold', color=color, pad=10)
    
    # 坐标轴
    ax.set_xlabel('应力 S (MPa)')
    ax.set_xlim(-5, 48)
    ax.set_ylim(-0.008, 0.15)
    ax.tick_params(labelsize=11)  # 刻度稍小，与全局区分
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

axes[0].set_ylabel('概率密度')

# ===== 底部公式（分离中文，避免数学字体警告） =====
# 数学公式部分
fig.text(0.5, -0.04,
         r'$\mathrm{PoF}(\mathbf{x}) = P\!\left(S(\mathbf{x}) \leq S_{lim}\right) = \Phi\!\left(\frac{S_{lim} - \mu_S(\mathbf{x})}{\sigma_S(\mathbf{x})}\right)$',
         ha='center', fontsize=14,
         bbox=dict(boxstyle='round,pad=0.5', facecolor='#FFF9C4', edgecolor='#FFC107', alpha=0.9))

# 中文“式(36)”单独使用普通文本，自动调用中文字体
fig.text(0.73, -0.062, '式(36)', fontsize=12, ha='left', va='bottom')

plt.tight_layout()
plt.subplots_adjust(bottom=0.13)

# 保存：PNG、PDF、SVG 均开启透明背景
plt.savefig('plots/PoF_mechanism.png', dpi=200, bbox_inches='tight', transparent=True)
plt.savefig('plots/PoF_mechanism.pdf', bbox_inches='tight', transparent=True)
plt.savefig('plots/PoF_mechanism.svg', bbox_inches='tight', transparent=True)
print("已保存: plots/PoF_mechanism.png & .pdf & .svg")