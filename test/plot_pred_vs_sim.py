#f:\code\solid\biye\OMRDS\src\system2\src\test\plot_pred_vs_sim.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图7-1 预测值与仿真值散点对比图
质量-变形目标空间中，绿色圆点=预测可行且实际可行，红色三角=伪可行点
"""

import os
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# ========== 配置参数 ==========

# Word A4页面宽度配置
# A4页面宽度：21.0厘米，左右边距：3.17厘米，有效内容宽度：14.66厘米
# figsize单位为英寸，1英寸=2.54厘米
WORD_PAGE_WIDTH_CM = 14.66  # Word A4有效内容宽度（厘米）
INCH_TO_CM = 2.54  # 英寸到厘米的换算

# 图片宽度比例配置
WIDTH_RATIOS = {
    '1': 1.0,      # 全宽：14.66厘米 ≈ 5.77英寸
    '1/2': 0.5,    # 半宽：7.33厘米 ≈ 2.89英寸
    '1/3': 0.333,  # 三分之一：4.89厘米 ≈ 1.93英寸
    '1/4': 0.25    # 四分之一：3.67厘米 ≈ 1.44英寸
}

# 页面宽度比例：可选 '1', '1/2', '1/3', '1/4'  是图片占页面宽度的比例
DEFAULT_WIDTH_RATIO = '1/2'

# 图片宽高比：默认1（正方形）  由宽度计算高度
DEFAULT_ASPECT_RATIO = 1

# 文字大小缩放比例：1.0为原始大小，1.2为放大20%，0.8为缩小20%
FONT_SCALE = 1.0

# ========== 图形显示开关 ==========
# 图标题显示开关
SHOW_TITLE = False
# 坐标轴标题显示开关
SHOW_AXIS_LABELS = True
# 图例显示开关
SHOW_LEGEND = True
# 网格显示开关
SHOW_GRID = True
# 刻度标签显示开关
SHOW_TICK_LABELS = True
# 可行点显示开关
SHOW_FEASIBLE_POINTS = True
# 伪可行点显示开关
SHOW_PSEUDO_POINTS = True
# 应力标注显示开关
SHOW_STRESS_LABELS = True

# ========== 坐标轴标签格式 ==========
# 是否使用科学计数法
USE_SCIENTIFIC_NOTATION = True

# 科学计数法阈值：当数字的绝对值小于10^SCI_LIMITS_LOW或大于10^SCI_LIMITS_HIGH时使用科学计数法
# 例如：SCI_LIMITS_LOW=-2 表示小于0.01时使用科学计数法
# 例如：SCI_LIMITS_HIGH=4 表示大于10000时使用科学计数法
SCI_LIMITS_LOW = -1
SCI_LIMITS_HIGH = 4

# 保留几位小数（当不使用科学计数法时）
DECIMAL_PLACES = 1

# ========== Matplotlib基础设置 ==========
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['mathtext.fontset'] = 'dejavusans'

# 字体大小设置（Word宋体五号=10.5pt）× 缩放比例
plt.rcParams['font.size'] = 10.5 * FONT_SCALE        # 正文（五号）
plt.rcParams['axes.titlesize'] = 14.0 * FONT_SCALE   # 标题（四号）
plt.rcParams['axes.labelsize'] = 10.0 * FONT_SCALE   # 轴标签（小四）
plt.rcParams['xtick.labelsize'] = 10.5 * FONT_SCALE  # 刻度标签（五号）
plt.rcParams['ytick.labelsize'] = 10.5 * FONT_SCALE  # 刻度标签（五号）
plt.rcParams['legend.fontsize'] = 8.0 * FONT_SCALE   # 图例（五号）
plt.rcParams['figure.titlesize'] = 16.0 * FONT_SCALE # 图形标题（三号）

# ========== 计算图片尺寸 ==========
width_cm = WORD_PAGE_WIDTH_CM * WIDTH_RATIOS[DEFAULT_WIDTH_RATIO]
width_inch = width_cm / INCH_TO_CM
height_inch = width_inch * DEFAULT_ASPECT_RATIO
figsize = (width_inch, height_inch)

print(f"图片尺寸: {width_cm:.2f} cm × {width_cm*DEFAULT_ASPECT_RATIO:.2f} cm ({width_inch:.2f} × {height_inch:.2f} 英寸)")

# 创建输出文件夹
os.makedirs('plots', exist_ok=True)

# 读取数据文件
pred_path = r'F:\code\solid\biye\OMRDS\src\system2\src\test\pareto.csv'
sim_path = r'F:\code\solid\biye\OMRDS\src\system2\src\test\results_pareto.csv'

# 检查文件是否存在
if not os.path.exists(pred_path):
    print(f"❌ 错误：未找到预测数据文件 {pred_path}")
    exit()
if not os.path.exists(sim_path):
    print(f"❌ 错误：未找到仿真数据文件 {sim_path}")
    exit()

print(f"✅ 读取预测数据: {pred_path}")
print(f"✅ 读取仿真数据: {sim_path}")

df_pred = pd.read_csv(pred_path)
df_sim = pd.read_csv(sim_path)

# ===== 提取数据 =====
# 质量
pred_mass = df_pred['mass_kg'].values
sim_mass = df_sim['mass_kg'].values

# 变形（m -> mm）
pred_deform = df_pred['max_deform_value'].values * 1000
sim_deform = df_sim['max_deform_value'].values * 1000

# 应力
pred_stress = df_pred['predicted_stress_MPa'].values
sim_stress = df_sim['max_stress_value'].values / 1e6  # Pa -> MPa

# ===== 判断点类型 =====
# 绿色圆点：预测可行且实际可行（预测应力≤20 MPa 且 仿真应力≤20 MPa）
mask_feasible = (pred_stress <= 20) & (sim_stress <= 20)

# 红色三角：伪可行点（预测可行但实际超限，即预测应力≤20 MPa 但 仿真应力>20 MPa）
mask_pseudo = (pred_stress <= 20) & (sim_stress > 20)

# 统计各类点数
print(f"\n数据统计:")
print(f"总点数: {len(pred_mass)}")
print(f"预测可行且实际可行: {np.sum(mask_feasible)} 个")
print(f"伪可行点（预测可行但实际超限）: {np.sum(mask_pseudo)} 个")

# 创建图表
fig, ax = plt.subplots(figsize=figsize)

# ===== 绘制可行点（绿色圆点）=====
if SHOW_FEASIBLE_POINTS and np.any(mask_feasible):
    ax.scatter(sim_mass[mask_feasible], sim_deform[mask_feasible],
               c='#4CAF50', s=120, marker='o', edgecolor='black', linewidth=1.5, alpha=0.9,
               label='可行点 (预测≤20MPa, 仿真≤20MPa)')

# ===== 绘制伪可行点（红色三角）=====
if SHOW_PSEUDO_POINTS and np.any(mask_pseudo):
    ax.scatter(sim_mass[mask_pseudo], sim_deform[mask_pseudo],
               c='#E65100', s=150, marker='^', edgecolor='black', linewidth=1.5, alpha=0.9,
               label='伪可行点 (预测≤20MPa, 仿真>20MPa)')

# ===== 添加应力标注 =====
if SHOW_STRESS_LABELS:
    for i in range(len(pred_mass)):
        pred_s = pred_stress[i]
        sim_s = sim_stress[i]
        label = f"{pred_s:.1f}/{sim_s:.1f}"
        
        # 根据点类型设置标注颜色
        if mask_feasible[i]:
            color = '#2E7D32'
        elif mask_pseudo[i]:
            color = '#E65100'
        else:
            color = 'gray'
        
        ax.annotate(label,
                    xy=(sim_mass[i], sim_deform[i]),
                    xytext=(8, 5), textcoords='offset points',
                    fontsize=9, fontweight='bold', color=color)

# ===== 设置坐标轴 =====
if SHOW_AXIS_LABELS:
    ax.set_xlabel('仿真质量 (kg)', fontsize=plt.rcParams['axes.labelsize'], fontweight='bold')
    ax.set_ylabel('仿真变形 (mm)', fontsize=plt.rcParams['axes.labelsize'], fontweight='bold')

if SHOW_TITLE:
    ax.set_title('质量-变形目标空间中的可行点与伪可行点', fontsize=plt.rcParams['axes.titlesize'], fontweight='bold', pad=15)

if SHOW_TICK_LABELS:
    ax.tick_params(axis='both', labelsize=plt.rcParams['xtick.labelsize'])

ax.set_xlim(left=0)
ax.set_ylim(bottom=0)

if SHOW_GRID:
    ax.grid(True, alpha=0.3, linestyle=':')

if SHOW_LEGEND:
    ax.legend(fontsize=plt.rcParams['legend.fontsize'], loc='upper right', framealpha=0.9)

# 调整布局
plt.tight_layout()

# 保存图表
plt.savefig('plots/fig7-1_feasible_vs_pseudo.png', dpi=300, transparent=True, bbox_inches='tight')
plt.savefig('plots/fig7-1_feasible_vs_pseudo.pdf', transparent=True, bbox_inches='tight')
plt.savefig('plots/fig7-1_feasible_vs_pseudo.svg', transparent=True, bbox_inches='tight', format='svg')

print("\n✅ 图表已保存到 plots/ 文件夹")
print("   - fig7-1_feasible_vs_pseudo.png")
print("   - fig7-1_feasible_vs_pseudo.pdf")
print("   - fig7-1_feasible_vs_pseudo.svg")

# 打印统计结果
print("\n" + "=" * 70)
print("应力统计:")
print("=" * 70)
print(f"{'指标':<20} {'预测应力':<15} {'仿真应力':<15}")
print("-" * 70)
print(f"{'最小值':<20} {pred_stress.min():<15.2f}MPa {sim_stress.min():<15.2f}MPa")
print(f"{'最大值':<20} {pred_stress.max():<15.2f}MPa {sim_stress.max():<15.2f}MPa")
print(f"{'平均值':<20} {pred_stress.mean():<15.2f}MPa {sim_stress.mean():<15.2f}MPa")
print("=" * 70)