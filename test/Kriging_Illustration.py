import numpy as np
import matplotlib.pyplot as plt
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, ConstantKernel

# ============================================
# 设置中文字体
# ============================================
plt.rcParams['font.sans-serif'] = ['SimHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

# ============================================
# 字体大小配置（在此处手动调整）
# ============================================
FONT_SIZE_TITLE       = 14
FONT_SIZE_LABEL       = 13
FONT_SIZE_LEGEND      = 11
FONT_SIZE_TICK        = 11
FONT_SIZE_ANNOTATION  = 10

# 如果需要，也可以控制基础全局字体
plt.rcParams['font.size'] = FONT_SIZE_LABEL

# ============================================
# 1. 定义真实函数（用于生成"仿真数据"）
# ============================================
def true_function(x):
    """一个具有多模态特征的一维测试函数"""
    return np.sin(2 * np.pi * x) * (1 - 0.5 * x) + 0.3 * np.cos(4 * np.pi * x)

# ============================================
# 2. 生成训练样本（模拟少量高精度仿真点）
# ============================================
np.random.seed(42)
n_train = 6
X_train = np.sort(np.random.uniform(0, 1, n_train)).reshape(-1, 1)
y_train = true_function(X_train.ravel())

X_test = np.linspace(0, 1, 300).reshape(-1, 1)
y_true = true_function(X_test.ravel())

# ============================================
# 3. 构建并训练高斯过程（Kriging）模型
# ============================================
kernel = ConstantKernel(1.0) * RBF(length_scale=0.3)
gp = GaussianProcessRegressor(kernel=kernel, n_restarts_optimizer=20, alpha=1e-6)
gp.fit(X_train, y_train)

y_pred, y_std = gp.predict(X_test, return_std=True)

# ============================================
# 4. 绘图
# ============================================
fig, ax = plt.subplots(figsize=(10, 6))

# (1) 置信带
ax.fill_between(X_test.ravel(),
                y_pred - 2 * y_std,
                y_pred + 2 * y_std,
                alpha=0.25, color='#4CAF50', label='95% 置信区间 (±2σ)')

# (2) 真实函数
ax.plot(X_test.ravel(), y_true, 'k--', linewidth=1.5, label='真实函数 $f(x)$', zorder=3)

# (3) Kriging 预测均值
ax.plot(X_test.ravel(), y_pred, 'b-', linewidth=2.0, label='Kriging 预测均值 $\\hat{y}(x)$', zorder=4)

# (4) 训练样本
ax.scatter(X_train.ravel(), y_train, c='red', s=100, zorder=5,
           edgecolors='black', linewidths=1.2, label='训练样本点', marker='D')

# ============================================
# 5. 标注
# ============================================
idx_max_unc = np.argmax(y_std[int(len(y_std)*0.5):]) + int(len(y_std)*0.5)
x_unc = X_test[idx_max_unc, 0]
ax.annotate('样本稀疏区域\n不确定性较大',
            xy=(x_unc, y_pred[idx_max_unc] + 2 * y_std[idx_max_unc]),
            xytext=(x_unc + 0.12, y_pred[idx_max_unc] + 2 * y_std[idx_max_unc] + 0.35),
            fontsize=FONT_SIZE_ANNOTATION, color='#D32F2F', weight='bold',
            arrowprops=dict(arrowstyle='->', color='#D32F2F', lw=1.5))

idx_min_unc = np.argmin(y_std)
x_cer = X_test[idx_min_unc, 0]
ax.annotate('样本密集区域\n不确定性较小',
            xy=(x_cer, y_pred[idx_min_unc] - 2 * y_std[idx_min_unc]),
            xytext=(x_cer + 0.10, y_pred[idx_min_unc] - 2 * y_std[idx_min_unc] - 0.45),
            fontsize=FONT_SIZE_ANNOTATION, color='#1565C0', weight='bold',
            arrowprops=dict(arrowstyle='->', color='#1565C0', lw=1.5))

# ============================================
# 6. 图表美化（所有字体大小引用开头变量）
# ============================================
ax.set_xlabel('输入变量 $x$', fontsize=FONT_SIZE_LABEL)
ax.set_ylabel('输出响应 $y$', fontsize=FONT_SIZE_LABEL)
# ax.set_title('图 2-1  高斯过程回归（Kriging）预测示意图', fontsize=FONT_SIZE_TITLE, weight='bold')
ax.legend(loc='upper right', fontsize=FONT_SIZE_LEGEND, framealpha=0.9)
ax.set_xlim(0, 1)
ax.set_ylim(-1.8, 2.0)
ax.grid(True, alpha=0.3, linestyle='--')
ax.tick_params(labelsize=FONT_SIZE_TICK)

plt.tight_layout()
plt.savefig('Kriging_Illustration.pdf', bbox_inches='tight', transparent=True)
plt.savefig('Kriging_Illustration.png', dpi=300, bbox_inches='tight', transparent=True)
plt.show()
print("✅ Kriging 示意图已保存为 Kriging_Illustration.png")