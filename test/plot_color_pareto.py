import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import matplotlib.pyplot as plt
from utils.plot_config import PlotConfig

# --------------------------
# 1. 读取 CSV 数据
# --------------------------
df = pd.read_csv("data/results.csv")

# 只保留成功样本
df = df[df["success"] == True].copy()

# 坐标轴定义
x = df["mass_kg"]                # 横轴：质量
y = df["max_deform_value"]       # 纵轴：变形
c = df["max_stress_value"]       # 颜色：应力

# --------------------------
# 2. 计算帕累托前沿（只保留非支配点）
# --------------------------
def is_non_dominated(x_vals, y_vals):
    """判断点是否为帕累托非支配解"""
    n = len(x_vals)
    is_efficient = []
    for i in range(n):
        dominated = False
        for j in range(n):
            if i == j:
                continue
            # 如果存在另一个点，在两个目标上都优于当前点，则当前点被支配
            if (x_vals[j] <= x_vals[i]) and (y_vals[j] <= y_vals[i]):
                dominated = True
                break
        is_efficient.append(not dominated)
    return is_efficient

mask = is_non_dominated(x.values, y.values)
df_pareto = df[mask].copy()

x_pareto = df_pareto["mass_kg"]
y_pareto = df_pareto["max_deform_value"]
c_pareto = df_pareto["max_stress_value"]

# --------------------------
# 3. 绘图配置
# --------------------------
config = PlotConfig()
width_ratio = "1/2"
figsize = config.get_figure_size(width_ratio=width_ratio, aspect_ratio=1.2)
scatter_s = config.get_scatter_size(width_ratio=width_ratio)

fig, ax = plt.subplots(figsize=figsize)

# 绘制帕累托前沿点，用对比度更强的 colormap（从蓝到红，低应力到高应力）
scatter = ax.scatter(
    x_pareto, y_pareto,
    c=c_pareto,
    cmap="coolwarm",  # 比 rainbow 区分度更高
    s=scatter_s * 1.5,  # 前沿点可以画得稍大一点
    edgecolors="white",  # 加白边，点更清晰
    linewidth=0.5
)

# 应用全局显示设置
disp = config.apply_display_settings(ax)

# 根据配置设置标题与标签
if disp.get("show_title"):
    ax.set_title("结构优化帕累托前沿")

if disp.get("show_axis_labels"):
    ax.set_xlabel("质量 (kg)")
    ax.set_ylabel("最大变形 (m)")

# 颜色条表示应力
cbar = plt.colorbar(scatter, ax=ax)
cbar.set_label("最大应力 (Pa)")



# 保存并关闭
config.save_figure(fig, "pareto_front_color")
plt.close(fig)