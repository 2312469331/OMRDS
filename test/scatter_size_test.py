"""
测试不同页宽比例下，scatter 标记大小的真实物理尺寸。
使用 PlotConfig.get_scatter_size(width_ratio) 动态计算。
运行：python test/scatter_size_test.py
输出：test/plots/scatter_size_{1/4,1/3,1/2,1}.png
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import numpy as np
import matplotlib
matplotlib.use('Agg')
from utils.plot_config import PlotConfig

config = PlotConfig(save_dir='./test/plots', scatter_size_full=48)
import matplotlib.pyplot as plt

marker_sizes = [6, 10, 15, 20, 25, 30, 40, 48]
page_widths = ['1/4', '1/3', '1/2', '1']
aspect_ratio = 1.0

np.random.seed(42)
n = 20
x = np.random.rand(n)

for pw in page_widths:
    w, h = config.get_figure_size(pw, aspect_ratio=aspect_ratio)
    fig, ax = plt.subplots(figsize=(w, h))

    for i, s in enumerate(marker_sizes):
        y = np.full(n, i * 1.5)
        ax.scatter(x, y, s=s, alpha=0.7, edgecolors='k', linewidths=0.5,
                   label=f's={s}')

    ax.set_xlim(-0.05, 1.05)
    ax.set_ylim(-1, len(marker_sizes) * 1.5 + 0.5)
    ax.set_yticks([i * 1.5 for i in range(len(marker_sizes))])
    ax.set_yticklabels([f's={s}' for s in marker_sizes], fontsize=7)
    ax.set_title(f'页宽={pw}  尺寸={w:.2f}"×{h:.2f}"  get_scatter_size("{pw}")={config.get_scatter_size(pw):.0f}', fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(True, alpha=0.2)

    plt.tight_layout()
    safe_pw = pw.replace('/', '-')
    fig.savefig(f'{config.save_dir}/scatter_size_{safe_pw}.png', dpi=config.dpi, bbox_inches='tight')
    plt.close(fig)
    print(f'已保存: {config.save_dir}/scatter_size_{safe_pw}.png  ({w:.2f}"×{h:.2f}")  get_scatter_size("{pw}")={config.get_scatter_size(pw):.0f}')
