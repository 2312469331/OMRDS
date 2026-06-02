import numpy as np
import matplotlib.pyplot as plt

# 定义单峰函数 (在 [0,5] 上只有最小值点 x=2)
def f(x):
    return (x - 2) ** 2 + 1

def golden_section_search(f, a, b, tol=1e-4, max_iter=10):
    """
    黄金分割搜索，返回最小值点，并收集历史区间用于绘图。
    """
    gr = (np.sqrt(5) - 1) / 2  # 黄金比例 ≈0.618
    history = []               # 记录每一步的 (a, b, c, d)
    
    c = b - gr * (b - a)
    d = a + gr * (b - a)
    fc = f(c)
    fd = f(d)
    history.append((a, b, c, d, fc, fd))
    
    for i in range(max_iter):
        if fc < fd:
            b = d
            d = c
            fd = fc
            c = b - gr * (b - a)
            fc = f(c)
        else:
            a = c
            c = d
            fc = fd
            d = a + gr * (b - a)
            fd = f(d)
        history.append((a, b, c, d, fc, fd))
        if abs(b - a) < tol:
            break
    return (a + b) / 2, history

# 初始区间
a0, b0 = 0.0, 5.0
x_min, history = golden_section_search(f, a0, b0, tol=1e-4, max_iter=5)

# 绘图：绘制函数曲线并标注每一步的区间和试验点
x_plot = np.linspace(a0-0.3, b0+0.3, 500)
y_plot = f(x_plot)

fig, axes = plt.subplots(2, 3, figsize=(15, 8))  # 最多展示6步
axes = axes.flatten()
steps = len(history)

for step, (a, b, c, d, fc, fd) in enumerate(history[:6]):
    ax = axes[step]
    ax.plot(x_plot, y_plot, 'b-', lw=2, label='f(x)')
    # 标记当前区间 [a,b]
    ax.axvspan(a, b, alpha=0.2, color='lightgray', label='current interval')
    ax.axvline(c, color='r', linestyle='--', label='c')
    ax.axvline(d, color='g', linestyle='--', label='d')
    ax.plot(c, fc, 'ro', markersize=8)
    ax.plot(d, fd, 'go', markersize=8)
    ax.set_title(f'Step {step+1}: a={a:.3f}, b={b:.3f}')
    ax.set_xlabel('x')
    ax.set_ylabel('f(x)')
    ax.legend()
    ax.grid(True, alpha=0.3)
    # 放大显示当前区间（可选）
    ax.set_xlim(a - 0.2*(b-a), b + 0.2*(b-a))
    # 纵轴范围稍微自动调整
    ymin = min(f(a), f(b), fc, fd, y_plot.min())
    ymax = max(f(a), f(b), fc, fd, y_plot.max())
    ax.set_ylim(ymin - 0.1*(ymax-ymin), ymax + 0.1*(ymax-ymin))

# 隐藏多余的子图
for i in range(steps, len(axes)):
    axes[i].axis('off')

plt.suptitle('黄金分割搜索迭代过程 (寻找最小值)', fontsize=14)
plt.tight_layout()
plt.show()