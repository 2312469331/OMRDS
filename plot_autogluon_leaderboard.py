import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
import numpy as np
import os

matplotlib.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
matplotlib.rcParams['axes.unicode_minus'] = False
os.makedirs('output_plots', exist_ok=True)

TRANSPARENT = True  # 透明背景

def simplify_name(name):
    name = name.replace('_FULL', '').replace('_BAG_', ' ')
    name = name.replace('WeightedEnsemble', 'WtdEnsemble')
    name = name.replace('NeuralNetFastAI', 'FastAI-NN')
    name = name.replace('NeuralNetTorch', 'Torch-NN')
    name = name.replace('LightGBMLarge', 'LightGBM-L')
    name = name.replace('ExtraTreesMSE', 'ExtraTrees')
    name = name.replace('RandomForestMSE', 'RandomForest')
    return name.strip()

targets = {
    '质量 (mass_kg)': 'data/autogluon_leaderboard_mass_kg.csv',
    '最大变形 (max_deform)': 'data/autogluon_leaderboard_max_deform_value.csv',
    '最大应力 (max_stress)': 'data/autogluon_leaderboard_max_stress_value.csv',
}
file_keys = ['mass_kg', 'max_deform', 'max_stress']
colors_3 = ['#4C72B0', '#55A868', '#C44E52']

dfs = {}
for (label, path), fk in zip(targets.items(), file_keys):
    df = pd.read_csv(path)
    df.columns = [c.strip() for c in df.columns]
    df['model'] = df['model'].str.strip()
    for col in ['score_test', 'fit_time', 'pred_time_test']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    df['model_short'] = df['model'].apply(simplify_name)
    df = df.sort_values('score_test', ascending=True).reset_index(drop=True)
    dfs[fk] = (label, df)

def save_fig(fig, name):
    fig.savefig(f'output_plots/{name}.svg', format='svg',
                transparent=TRANSPARENT, bbox_inches='tight')
    plt.close(fig)
    print(f"✅ {name}.svg")

# ============================================================
# 图1: R² 分数水平条形图（3张独立图）
# ============================================================
for idx, (fk, (label, df)) in enumerate(dfs.items()):
    fig, ax = plt.subplots(figsize=(9, max(3, len(df) * 0.5)))
    n = len(df)
    y_pos = np.arange(n)
    bars = ax.barh(y_pos, df['score_test'], height=0.6,
                   color=colors_3[idx], edgecolor='white', alpha=0.85)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(df['model_short'], fontsize=9)
    ax.set_xlabel('$R^2$ (测试集)', fontsize=11)
    ax.set_title(f'AutoGluon 模型排名 — {label}', fontsize=12, fontweight='bold')
    for v, bar in zip(df['score_test'], bars):
        ax.text(v + 0.002, bar.get_y() + bar.get_height() / 2,
                f'{v:.4f}', va='center', fontsize=8, color='#333')
    ax.set_xlim(left=max(0, df['score_test'].min() - 0.05))
    ax.grid(axis='x', alpha=0.3, linestyle='--')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    save_fig(fig, f'r2_bar_{fk}')

# ============================================================
# 图2: 精度 vs 训练时间 散点图（3张独立图）
# ============================================================
for idx, (fk, (label, df)) in enumerate(dfs.items()):
    fig, ax = plt.subplots(figsize=(10, 5))
    x, y, names = df['fit_time'].values, df['score_test'].values, df['model_short'].values
    ax.scatter(x, y, c=colors_3[idx], s=120,
               edgecolors='white', linewidth=1.5, zorder=5, alpha=0.85)
    for xi, yi, ni in zip(x, y, names):
        ax.annotate(ni, (xi, yi), xytext=(8, 6), textcoords='offset points',
                    fontsize=7, color='#333',
                    arrowprops=dict(arrowstyle='-', color='gray', lw=0.5))
    ax.set_xlabel('训练时间 (秒)', fontsize=11)
    ax.set_ylabel('$R^2$ (测试集)', fontsize=11)
    ax.set_title(f'模型精度 vs 训练时间 — {label}', fontsize=12, fontweight='bold')
    ax.grid(alpha=0.3, linestyle='--')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    save_fig(fig, f'accuracy_vs_time_{fk}')

# ============================================================
# 图3: 三目标 R² 对比汇总图
# ============================================================
fig, axes = plt.subplots(1, 3, figsize=(18, 6), sharey=False)
for idx, (fk, (label, df)) in enumerate(dfs.items()):
    ax = axes[idx]
    n = len(df)
    y_pos = np.arange(n)
    ax.barh(y_pos, df['score_test'], height=0.6,
            color=colors_3[idx], edgecolor='white', alpha=0.85)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(df['model_short'], fontsize=8)
    ax.set_xlabel('$R^2$', fontsize=10)
    ax.set_title(label, fontsize=11, fontweight='bold')
    ax.set_xlim(left=max(0, df['score_test'].min() - 0.05))
    ax.grid(axis='x', alpha=0.3, linestyle='--')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
fig.suptitle('AutoGluon 三目标模型 $R^2$ 对比', fontsize=14, fontweight='bold', y=1.02)
plt.tight_layout()
save_fig(fig, 'r2_comparison_all')

# ============================================================
# 图4: 三目标精度 vs 训练时间 汇总散点图
# ============================================================
fig, ax = plt.subplots(figsize=(10, 6))
for idx, (fk, (label, df)) in enumerate(dfs.items()):
    ax.scatter(df['fit_time'], df['score_test'],
               c=colors_3[idx], s=100, label=label,
               edgecolors='white', linewidth=1.2, zorder=5, alpha=0.85)
ax.set_xlabel('训练时间 (秒)', fontsize=11)
ax.set_ylabel('$R^2$ (测试集)', fontsize=11)
ax.set_title('三目标模型精度 vs 训练时间对比', fontsize=13, fontweight='bold')
ax.legend(fontsize=10, loc='lower right')
ax.grid(alpha=0.3, linestyle='--')
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
plt.tight_layout()
save_fig(fig, 'accuracy_vs_time_all')

print("\n🎉 共生成 8 个 SVG，保存在 output_plots/")
