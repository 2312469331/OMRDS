# 绘图配置架构

一套高复用性的matplotlib绘图配置管理系统，让所有Python文件都能使用统一的绘图配置。

## 📁 文件结构

```
src/
├── plot_config.py              # 配置模块（核心）
├── plot_config_examples.py     # 使用示例（10个完整示例）
├── PLOT_CONFIG_USAGE.md        # 完整使用文档
├── PLOT_CONFIG_QUICK_REF.md    # 快速参考卡片
└── README_PLOT_CONFIG.md       # 本文件
```

## 🚀 快速开始

### 1. 最简单的使用（3行代码）
```python
from plot_config import PlotPresets

config = PlotPresets.compact()
config.save_figure(fig, 'my_plot')
```

### 2. 完整示例
```python
from plot_config import PlotPresets
import matplotlib.pyplot as plt
import numpy as np

# 使用紧凑配置
config = PlotPresets.compact()

# 创建图形
fig_width, fig_height = config.get_figure_size('1/3')
fig, ax = plt.subplots(figsize=(fig_width, fig_height))

# 绘制数据
x = np.linspace(0, 10, 100)
y = np.sin(x)
ax.plot(x, y)

# 应用配置
display_settings = config.apply_display_settings(ax)
if display_settings['show_title']:
    ax.set_title('正弦波')

# 保存
config.save_figure(fig, 'sine_wave')
plt.close()
```

## 🎯 核心特性

### 1. 集中管理
- 所有绘图配置集中在一个模块
- 修改配置只需在一个地方
- 全局matplotlib配置自动初始化

### 2. 高复用性
- 所有`.py`文件都可以导入使用
- 统一的配置接口
- 避免重复代码

### 3. 灵活性
```python
# 方式1: 使用预设
config = PlotPresets.compact()

# 方式2: 自定义配置
config = PlotConfig(show_title=True, dpi=600)

# 方式3: 动态更新
config.update(save_dir="./new_plots")
```

### 4. 四个预设配置

| 预设 | 适用场景 | 宽度 | 格式 | DPI |
|------|---------|------|------|-----|
| `compact()` | 并排显示 | 1/3 | png,pdf | 300 |
| `publication()` | 论文发表 | 1/2 | pdf,svg | 600 |
| `presentation()` | PPT演示 | 1 | png | 300 |
| `quick()` | 快速预览 | 1/2 | png | 150 |

## 📚 文档指南

### 新手入门
1. 阅读 [PLOT_CONFIG_QUICK_REF.md](./PLOT_CONFIG_QUICK_REF.md) - 30秒快速上手
2. 运行 [plot_config_examples.py](./plot_config_examples.py) - 查看10个完整示例

### 深入学习
1. 阅读 [PLOT_CONFIG_USAGE.md](./PLOT_CONFIG_USAGE.md) - 完整API文档
2. 查看 [plot_config.py](./plot_config.py) 源码 - 理解实现细节

### 实际应用
1. 参考 `main.py` 中的 `plot_validation_scatter()` 函数
2. 参考示例10: 实际项目场景

## 💡 典型使用场景

### 场景1: 验证结果对比（如main.py）
```python
from plot_config import PlotPresets

config = PlotPresets.compact()

for metric_name, data in metrics.items():
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/3'))
    ax.scatter(data['true'], data['pred'])
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title(f'{metric_name} 验证结果')
    
    config.save_figure(fig, f'validation_{metric_name}')
    plt.close()
```

### 场景2: 批量生成图表
```python
config = PlotPresets.compact()

for i in range(10):
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/3'))
    # 绘图...
    config.save_figure(fig, f'plot_{i}')
    plt.close()
```

### 场景3: 论文发表
```python
config = PlotPresets.publication()

fig, ax = plt.subplots(figsize=config.get_figure_size('1/2'))
# 高质量绘图...
config.save_figure(fig, 'paper_figure')  # 保存为PDF和SVG
plt.close()
```

## 🔧 主要API

### PlotConfig类
```python
# 创建配置
config = PlotConfig(
    save_dir="./plots",
    dpi=300,
    formats=('png', 'pdf', 'svg'),
    width_ratio='1/2',
    show_title=True
)

# 获取图片尺寸
width, height = config.get_figure_size('1/3')

# 保存图片
config.save_figure(fig, 'my_plot')

# 应用显示设置
display_settings = config.apply_display_settings(ax)

# 获取样式配置
style = config.get_style_config()

# 更新配置
config.update(dpi=600)
```

### 便捷函数
```python
from plot_config import create_figure, save_figure

# 快速创建图形
fig, ax = create_figure(width_ratio='1/2')

# 快速保存图形
save_figure(fig, 'my_plot')
```

## 🎨 配置参数

### 显示开关
```python
show_title=True           # 是否显示标题
show_axis_labels=True     # 是否显示坐标轴标签
show_legend=True          # 是否显示图例
show_grid=True            # 是否显示网格
show_tick_labels=True     # 是否显示刻度标签
```

### 尺寸配置
```python
width_ratio='1/2'         # 页面宽度比例: '1', '1/2', '1/3', '1/4'
aspect_ratio=1.0          # 宽高比
```

### 质量配置
```python
dpi=300                   # 图片DPI
formats=('png', 'pdf')    # 保存格式
```

## 📖 迁移指南

### 从硬编码迁移到配置架构

**原来的代码:**
```python
fig, ax = plt.subplots(figsize=(5, 5))
ax.plot(x, y)
ax.set_title('我的图')
ax.grid(True)
plt.savefig('plot.png', dpi=300, bbox_inches='tight')
```

**重构后的代码:**
```python
from plot_config import PlotConfig

config = PlotConfig()
fig, ax = plt.subplots(figsize=config.get_figure_size('1/2'))
ax.plot(x, y)

display_settings = config.apply_display_settings(ax)
if display_settings['show_title']:
    ax.set_title('我的图')

config.save_figure(fig, 'plot')
plt.close()
```

## 🏆 最佳实践

1. **根据用途选择预设**
   ```python
   # 论文用
   config = PlotPresets.publication()
   
   # 演示用
   config = PlotPresets.presentation()
   ```

2. **复用配置对象**
   ```python
   config = PlotPresets.compact()
   for i in range(10):
       config.save_figure(fig, f'plot_{i}')
   ```

3. **条件显示元素**
   ```python
   display_settings = config.apply_display_settings(ax)
   if display_settings['show_title']:
       ax.set_title('标题')
   ```

4. **及时关闭图形**
   ```python
   try:
       fig, ax = plt.subplots(...)
       config.save_figure(fig, 'plot')
   finally:
       plt.close(fig)
   ```

## 🆘 常见问题

**Q: 如何修改全局默认配置？**
```python
# 在 plot_config.py 中修改
FONT_SCALE = 1.2
DEFAULT_DPI = 600
```

**Q: 如何为不同的图使用不同的配置？**
```python
config1 = PlotPresets.compact()
config2 = PlotPresets.publication()
config3 = PlotConfig(show_title=True)
```

**Q: 中文显示乱码怎么办？**
```python
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False
```

## 📞 支持

- 完整文档: [PLOT_CONFIG_USAGE.md](./PLOT_CONFIG_USAGE.md)
- 快速参考: [PLOT_CONFIG_QUICK_REF.md](./PLOT_CONFIG_QUICK_REF.md)
- 代码示例: [plot_config_examples.py](./plot_config_examples.py)
- 核心模块: [plot_config.py](./plot_config.py)

## 🔄 版本历史

- **v1.0.0** (2024-05-26): 初始版本
  - 基础配置功能
  - 四个预设配置
  - 完整的API文档
  - 10个使用示例

## 📄 许可证

本项目采用与主项目相同的许可证。

---

**开始使用**: `from plot_config import PlotPresets` 🚀