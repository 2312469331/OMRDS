# 绘图配置快速参考卡片

## 🚀 30秒快速上手

```python
# 1. 导入
from plot_config import PlotConfig, PlotPresets

# 2. 选择配置
config = PlotPresets.compact()  # 或其他预设

# 3. 创建图形
fig_width, fig_height = config.get_figure_size('1/3')
fig, ax = plt.subplots(figsize=(fig_width, fig_height))

# 4. 绘图
ax.plot(x, y)

# 5. 应用配置
display_settings = config.apply_display_settings(ax)
if display_settings['show_title']:
    ax.set_title('我的图')

# 6. 保存
config.save_figure(fig, 'my_plot')
plt.close()
```

---

## 📋 配置预设速查

| 预设 | 适用场景 | 宽度 | 格式 | DPI | 标题 | 网格 |
|------|---------|------|------|-----|------|------|
| `compact()` | 并排显示 | 1/3 | png,pdf | 300 | ❌ | ✅ |
| `publication()` | 论文发表 | 1/2 | pdf,svg | 600 | ❌ | ✅ |
| `presentation()` | PPT演示 | 1 | png | 300 | ✅ | ✅ |
| `quick()` | 快速预览 | 1/2 | png | 150 | ✅ | ❌ |

---

## 🎨 常用代码片段

### 基础散点图
```python
config = PlotPresets.compact()
fig, ax = plt.subplots(figsize=config.get_figure_size('1/3'))

style = config.get_style_config()
ax.scatter(x, y, alpha=style['alpha'], s=style['markersize'])

display_settings = config.apply_display_settings(ax)
if display_settings['show_title']:
    ax.set_title('散点图')

config.save_figure(fig, 'scatter')
plt.close()
```

### 多个指标并排
```python
config = PlotPresets.compact()

for metric_name, data in metrics.items():
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/3'))
    ax.plot(data['x'], data['y'])
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title(metric_name)
    
    config.save_figure(fig, f'metric_{metric_name}')
    plt.close()
```

### 自定义配置
```python
config = PlotConfig(
    save_dir="./my_plots",
    width_ratio='1/2',
    dpi=600,
    show_title=True,
    show_grid=False
)
```

### 批量处理
```python
config = PlotPresets.compact()

for i in range(10):
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/3'))
    # 绘图...
    config.save_figure(fig, f'plot_{i}')
    plt.close()
```

---

## 🔧 主要API速查

### PlotConfig方法

| 方法 | 说明 | 示例 |
|------|------|------|
| `get_figure_size(ratio)` | 获取图片尺寸 | `w, h = config.get_figure_size('1/3')` |
| `save_figure(fig, name)` | 保存图片 | `config.save_figure(fig, 'plot')` |
| `apply_display_settings(ax)` | 应用显示设置 | `settings = config.apply_display_settings(ax)` |
| `get_style_config()` | 获取样式配置 | `style = config.get_style_config()` |
| `update(**kwargs)` | 更新配置 | `config.update(dpi=600)` |

### 便捷函数

| 函数 | 说明 | 示例 |
|------|------|------|
| `create_figure(ratio)` | 快速创建图形 | `fig, ax = create_figure('1/2')` |
| `save_figure(fig, name)` | 快速保存图形 | `save_figure(fig, 'plot')` |

---

## 💡 最佳实践

### ✅ 推荐做法
```python
# 1. 根据用途选择预设
config = PlotPresets.publication()  # 论文用

# 2. 复用配置对象
config = PlotPresets.compact()
for i in range(10):
    # 使用同一个config
    config.save_figure(fig, f'plot_{i}')

# 3. 条件显示元素
display_settings = config.apply_display_settings(ax)
if display_settings['show_title']:
    ax.set_title('标题')

# 4. 及时关闭图形
try:
    fig, ax = plt.subplots(...)
    # 绘图...
    config.save_figure(fig, 'plot')
finally:
    plt.close(fig)
```

### ❌ 避免做法
```python
# 1. 不要硬编码尺寸
fig, ax = plt.subplots(figsize=(5, 5))  # ❌

# 2. 不要重复创建配置
for i in range(10):
    config = PlotConfig()  # ❌ 效率低
    # ...

# 3. 不要忽略配置
ax.set_title('标题')  # ❌ 应该检查配置
```

---

## 🎯 常见场景模板

### 场景1: 验证结果对比
```python
def plot_validation(true, pred, label, unit):
    config = PlotPresets.compact()
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/3'))
    
    style = config.get_style_config()
    ax.scatter(true, pred, alpha=style['alpha'], s=style['markersize'])
    
    # 对角线
    min_val = min(true.min(), pred.min())
    max_val = max(true.max(), pred.max())
    ax.plot([min_val, max_val], [min_val, max_val], 'r--', label='理想预测')
    
    # R²
    from sklearn.metrics import r2_score
    r2 = r2_score(true, pred)
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_axis_labels']:
        ax.set_xlabel(f'真实{label} ({unit})')
        ax.set_ylabel(f'预测{label} ({unit})')
    if display_settings['show_title']:
        ax.set_title(f'{label}预测 vs 真实\nR² = {r2:.4f}')
    if display_settings['show_legend']:
        ax.legend()
    
    plt.tight_layout()
    config.save_figure(fig, f'validation_{label}')
    plt.close()
```

### 场景2: 趋势图
```python
def plot_trend(x, y, xlabel, ylabel):
    config = PlotPresets.compact()
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/3'))
    
    style = config.get_style_config()
    ax.plot(x, y, color=style['color'], 
           linewidth=style['linewidth'], alpha=style['alpha'])
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_axis_labels']:
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
    
    plt.tight_layout()
    config.save_figure(fig, 'trend')
    plt.close()
```

### 场景3: 柱状图
```python
def plot_bar(categories, values, xlabel, ylabel):
    config = PlotPresets.presentation()
    fig, ax = plt.subplots(figsize=config.get_figure_size('1'))
    
    ax.bar(categories, values)
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_axis_labels']:
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
    if display_settings['show_title']:
        ax.set_title('数据分析')
    
    plt.tight_layout()
    config.save_figure(fig, 'bar_chart')
    plt.close()
```

---

## 🔍 故障排查

### 问题1: 中文显示乱码
```python
# 确保使用中文字体
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False
```

### 问题2: 图片分辨率不够
```python
# 提高DPI
config = PlotConfig(dpi=600)
# 或使用高质量预设
config = PlotPresets.publication()
```

### 问题3: 图片尺寸不合适
```python
# 调整宽度比例
config.get_figure_size('1/3')  # 更小的图
config.get_figure_size('1')    # 更大的图

# 调整宽高比
config = PlotConfig(aspect_ratio=0.8)  # 更扁的图
config = PlotConfig(aspect_ratio=1.2)  # 更高的图
```

### 问题4: 找不到保存的图片
```python
# 检查保存目录
print(f"图片保存在: {config.save_dir}")

# 自定义保存目录
config = PlotConfig(save_dir="./my_plots")
```

---

## 📚 完整文档

详细文档请查看: [PLOT_CONFIG_USAGE.md](./PLOT_CONFIG_USAGE.md)

示例代码请查看: [plot_config_examples.py](./plot_config_examples.py)

---

## 🆘 获取帮助

```python
# 查看配置对象的当前设置
print(config.__dict__)

# 查看可用的预设
from plot_config import PlotPresets
print(dir(PlotPresets))

# 查看全局配置
from plot_config import FONT_SCALE, DEFAULT_SAVE_DIR, WIDTH_RATIOS
print(f"字体缩放: {FONT_SCALE}")
print(f"保存目录: {DEFAULT_SAVE_DIR}")
print(f"宽度比例: {WIDTH_RATIOS}")
```

---

*最后更新: 2024-05-26*