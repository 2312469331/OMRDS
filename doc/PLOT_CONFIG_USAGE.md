
```python
{
    'show_title': True/False,
    'show_axis_labels': True/False,
    'show_legend': True/False,
    'show_grid': True/False,
    'show_tick_labels': True/False
}
```

这些键反映了 `PlotConfig` 内部的显示配置，用户可以根据这些标志来决定是否进行相应的自定义操作（尽管很多操作如网格、刻度标签等已经在 `apply_display_settings` 内部自动完成，但有时你可能需要额外控制，例如显式设置图例内容或轴标签文本）。

下面给出**修正后的完整教程**，体现了这些键的用法。

---

## PlotConfig 极简用法指南（最终修正版）

> **前提**：
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
然后
`from utils.plot_config import PlotConfig` 已经自动配置好全局字体（中文宋体/英文 Times New Roman 等），无需手动设置字体大小。**代码中不要出现任何 `fontsize` 参数**。

### 核心原则
- 一个图形（`figure`）只包含一个坐标轴（`axes`），禁止使用 `plt.subplots(1, 2)` 拼图。
- 每个图形单独保存为一个文件。
- 所有字体样式由全局配置控制。

### 1. 创建配置实例
```python
config = PlotConfig()
```

### 2. 获取图形尺寸
```python
width_ratio = '1/3'   # '1', '1/2', '1/3'
figsize = config.get_figure_size(width_ratio=width_ratio, aspect_ratio=1.2)
```

### 3. 获取散点大小（需要时使用）
```python
scatter_s = config.get_scatter_size(width_ratio=width_ratio)
```

### 4. 创建图形并绘制
```python
fig, ax = plt.subplots(figsize=figsize)
# 绘制数据，例如：
ax.plot(x, y, ...)
```

### 5. 应用统一的显示设置并获取配置标志
```python
disp = config.apply_display_settings(ax)   # 返回字典
# disp 包含：show_title, show_axis_labels, show_legend, show_grid, show_tick_labels
```

### 6. 根据标志自定义标题、标签、图例等（可选）
```python
if disp.get('show_title'):
    ax.set_title('你的图表标题')

if disp.get('show_axis_labels'):
    ax.set_xlabel('X轴标签')
    ax.set_ylabel('Y轴标签')

if disp.get('show_legend'):
    ax.legend(['数据标签'])

# 网格和刻度标签通常已由 apply_display_settings 自动处理，
# 但你也可以根据 disp.get('show_grid') 进行额外微调。
```

### 7. 保存图片
```python
config.save_figure(fig, 'unique_filename')   # 不含扩展名
plt.close(fig)
```

---

## 完整示例（两个独立图形）

```python
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import matplotlib.pyplot as plt
import numpy as np
from utils.plot_config import PlotConfig

config = PlotConfig()
width_ratio = '1/2'

# ---------- 图1：散点图 ----------
fig1, ax1 = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=1.0))
x1 = np.random.rand(50)
y1 = np.random.rand(50)
ax1.scatter(x1, y1, s=config.get_scatter_size(width_ratio), c='red')

disp1 = config.apply_display_settings(ax1)
if disp1.get('show_title'):
    ax1.set_title('随机散点图')
if disp1.get('show_axis_labels'):
    ax1.set_xlabel('X 轴')
    ax1.set_ylabel('Y 轴')
if disp1.get('show_legend'):
    ax1.legend(['点集'])

config.save_figure(fig1, 'scatter_plot')
plt.close(fig1)

# ---------- 图2：曲线图 ----------
fig2, ax2 = plt.subplots(figsize=config.get_figure_size(width_ratio, aspect_ratio=0.75))
t = np.linspace(0, 10, 100)
ax2.plot(t, np.sin(t), linewidth=2)

disp2 = config.apply_display_settings(ax2)
if disp2.get('show_title'):
    ax2.set_title('正弦曲线')
if disp2.get('show_axis_labels'):
    ax2.set_xlabel('时间 (s)')
    ax2.set_ylabel('幅度')
if disp2.get('show_legend'):
    ax2.legend(['sin(t)'])

config.save_figure(fig2, 'sine_curve')
plt.close(fig2)
```

---

## 关于返回字典的说明

| 键 | 含义 | 通常由谁处理 |
|---|---|---|
| `show_title` | 是否显示标题 | 用户根据此标志调用 `ax.set_title()` |
| `show_axis_labels` | 是否显示轴标签 | 用户根据此标志调用 `ax.set_xlabel()` / `ax.set_ylabel()` |
| `show_legend` | 是否显示图例 | 用户根据此标志调用 `ax.legend()` |
| `show_grid` | 是否显示网格 | `apply_display_settings` 内部已根据此标志调用 `ax.grid()` |
| `show_tick_labels` | 是否显示刻度标签 | `apply_display_settings` 内部已根据此标志设置 `ax.tick_params()` |

大多数情况下，你只需要关心前三个标志（标题、轴标签、图例），因为网格和刻度标签已经由 `apply_display_settings` 自动处理。但如果你需要显式控制，也可以使用这些标志。

---

## 最终提醒
- **永远不要**在 `set_xlabel`、`set_title`、`legend` 等函数中写入 `fontsize` 参数。
- 每个图独立保存，不要共用 `figure`。

按照这份指南，你可以轻松生成符合规范的单图文件。如果还有任何疑问，欢迎继续提问！

# 绘图配置架构使用文档

## 📚 目录
1. [快速开始](#快速开始)
2. [基础使用](#基础使用)
3. [配置预设](#配置预设)
4. [自定义配置](#自定义配置)
5. [完整示例](#完整示例)
6. [API参考](#api参考)
7. [最佳实践](#最佳实践)
8. [常见问题](#常见问题)

---

## 🚀 快速开始

### 1. 导入配置模块
```python
from plot_config import PlotConfig, PlotPresets, create_figure, save_figure
```

### 2. 最简单的使用方式
```python
import matplotlib.pyplot as plt
import numpy as np

# 使用默认配置
config = PlotConfig()

# 创建图形
fig, ax = plt.subplots(figsize=config.get_figure_size('1/2'))

# 绘制数据
x = np.linspace(0, 10, 100)
y = np.sin(x)
ax.plot(x, y)

# 保存图片
config.save_figure(fig, 'my_plot')
plt.close()
```

---

## 📖 基础使用

### 方式一：使用预设配置（推荐）

```python
from plot_config import PlotPresets

# 紧凑配置 - 适合并排显示，1/3页面宽度
config = PlotPresets.compact()

# 发表配置 - 高质量，适合论文
config = PlotPresets.publication()

# 演示配置 - 大字体，适合PPT
config = PlotPresets.presentation()

# 快速配置 - 低质量，适合调试
config = PlotPresets.quick()
```

### 方式二：使用默认配置
```python
from plot_config import PlotConfig

# 使用全局默认配置
config = PlotConfig()
```

### 方式三：自定义配置
```python
from plot_config import PlotConfig

# 自定义特定参数
config = PlotConfig(
    save_dir="./my_plots",      # 自定义保存目录
    width_ratio='1/3',          # 1/3页面宽度
    show_title=True,            # 显示标题
    show_grid=False,            # 不显示网格
    dpi=600                     # 高DPI
)
```

---

## 🎨 配置预设详解

### 1. `PlotPresets.compact()` - 紧凑配置
```python
# 适用场景：并排显示多个小图
config = PlotPresets.compact()
# 特点：
# - 宽度：1/3页面宽度
# - 格式：png, pdf
# - DPI：300
# - 无标题，有网格
```

**使用示例：**
```python
def plot_multiple_metrics(data_dict):
    """绘制多个指标，每个图占1/3宽度"""
    config = PlotPresets.compact()
    
    for metric_name, data in data_dict.items():
        fig, ax = plt.subplots(figsize=config.get_figure_size('1/3'))
        ax.plot(data['x'], data['y'])
        
        # 应用配置
        display_settings = config.apply_display_settings(ax)
        if display_settings['show_axis_labels']:
            ax.set_xlabel('X轴')
            ax.set_ylabel('Y轴')
        
        config.save_figure(fig, f'metric_{metric_name}')
        plt.close()
```

### 2. `PlotPresets.publication()` - 发表配置
```python
# 适用场景：学术论文、正式报告
config = PlotPresets.publication()
# 特点：
# - 宽度：1/2页面宽度
# - 格式：pdf, svg（矢量图）
# - DPI：600（高质量）
# - 无标题，有网格
```

**使用示例：**
```python
def plot_for_paper(results):
    """为论文绘制高质量图片"""
    config = PlotPresets.publication()
    
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/2'))
    ax.errorbar(results['x'], results['y'], yerr=results['err'], 
                fmt='o', capsize=5)
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_axis_labels']:
        ax.set_xlabel('实验条件')
        ax.set_ylabel('测量值')
    
    config.save_figure(fig, 'paper_figure')
    plt.close()
```

### 3. `PlotPresets.presentation()` - 演示配置
```python
# 适用场景：PPT演示、会议展示
config = PlotPresets.presentation()
# 特点：
# - 宽度：全页面宽度
# - 格式：png
# - DPI：300
# - 有标题，有网格
```

**使用示例：**
```python
def plot_for_presentation(data):
    """为演示文稿绘制图片"""
    config = PlotPresets.presentation()
    
    fig, ax = plt.subplots(figsize=config.get_figure_size('1'))
    ax.bar(data['categories'], data['values'])
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title('年度数据分析')
    if display_settings['show_axis_labels']:
        ax.set_xlabel('类别')
        ax.set_ylabel('数值')
    
    config.save_figure(fig, 'presentation_slide')
    plt.close()
```

### 4. `PlotPresets.quick()` - 快速配置
```python
# 适用场景：快速预览、调试
config = PlotPresets.quick()
# 特点：
# - 宽度：1/2页面宽度
# - 格式：png（单格式）
# - DPI：150（低质量）
# - 有标题，无网格
```

**使用示例：**
```python
def quick_preview(data):
    """快速预览数据"""
    config = PlotPresets.quick()
    
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/2'))
    ax.scatter(data['x'], data['y'])
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title('数据预览')
    
    config.save_figure(fig, 'preview')
    plt.close()
```

---

## ⚙️ 自定义配置

### 基本参数
```python
config = PlotConfig(
    # 路径和格式
    save_dir="./custom_plots",        # 保存目录
    dpi=300,                          # 图片DPI
    formats=('png', 'pdf', 'svg'),    # 保存格式
    
    # 尺寸配置
    width_ratio='1/2',                # 页面宽度比例：'1', '1/2', '1/3', '1/4'
    aspect_ratio=1.0,                 # 宽高比
    
    # 显示开关
    show_title=True,                  # 是否显示标题
    show_axis_labels=True,            # 是否显示坐标轴标签
    show_legend=True,                 # 是否显示图例
    show_grid=True,                   # 是否显示网格
    show_tick_labels=True,            # 是否显示刻度标签
)
```

### 动态更新配置
```python
config = PlotConfig()

# 更新单个参数
config.update(save_dir="./new_plots")

# 更新多个参数
config.update(
    width_ratio='1/3',
    show_title=False,
    dpi=600
)
```

### 临时覆盖配置
```python
config = PlotConfig()

# 临时使用不同的宽度比例
fig_width, fig_height = config.get_figure_size('1/3')  # 临时使用1/3宽度

# 临时使用不同的DPI保存
config.save_figure(fig, 'plot', dpi=600)  # 临时使用600 DPI
```

---

## 💡 完整示例

### 示例1：散点图（类似main.py中的使用）
```python
import matplotlib.pyplot as plt
import numpy as np
from plot_config import PlotPresets
from sklearn.metrics import r2_score

def plot_scatter_comparison(true_values, predicted_values, 
                           xlabel='真实值', ylabel='预测值', 
                           title='预测 vs 真实'):
    """
    绘制预测值vs真实值的散点图
    
    Args:
        true_values: 真实值数组
        predicted_values: 预测值数组
        xlabel: x轴标签
        ylabel: y轴标签
        title: 图表标题
    """
    # 使用紧凑配置
    config = PlotPresets.compact()
    
    # 创建图形
    fig_width, fig_height = config.get_figure_size('1/3')
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    # 获取样式配置
    style = config.get_style_config()
    
    # 绘制散点
    ax.scatter(true_values, predicted_values, 
              alpha=style['alpha'], s=style['markersize'])
    
    # 绘制对角线
    min_val = min(true_values.min(), predicted_values.min())
    max_val = max(true_values.max(), predicted_values.max())
    ax.plot([min_val, max_val], [min_val, max_val], 
            'r--', label='理想预测')
    
    # 计算R²
    r2 = r2_score(true_values, predicted_values)
    
    # 应用显示设置
    display_settings = config.apply_display_settings(ax)
    
    # 设置标签和标题
    if display_settings['show_axis_labels']:
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
    
    if display_settings['show_title']:
        ax.set_title(f'{title}\nR² = {r2:.4f}')
    
    if display_settings['show_legend']:
        ax.legend()
    
    plt.tight_layout()
    
    # 保存图片
    config.save_figure(fig, 'scatter_comparison')
    plt.close()
    
    return config.save_dir

# 使用示例
true_data = np.array([1, 2, 3, 4, 5])
pred_data = np.array([1.1, 2.2, 2.8, 4.1, 4.9])
save_dir = plot_scatter_comparison(true_data, pred_data)
print(f"图片已保存到: {save_dir}")
```

### 示例2：多子图绘制
```python
import matplotlib.pyplot as plt
import numpy as np
from plot_config import PlotConfig

def plot_multi_subplots(data_dict):
    """
    绘制多个子图
    
    Args:
        data_dict: 字典，key为子图名称，value为数据
    """
    config = PlotConfig(width_ratio='1', aspect_ratio=0.6)
    
    # 创建子图
    n_plots = len(data_dict)
    fig, axes = plt.subplots(1, n_plots, 
                            figsize=config.get_figure_size('1'))
    
    if n_plots == 1:
        axes = [axes]
    
    # 获取样式配置
    style = config.get_style_config()
    
    # 绘制每个子图
    for idx, (name, data) in enumerate(data_dict.items()):
        ax = axes[idx]
        ax.plot(data['x'], data['y'], 
               color=style['color'], 
               linewidth=style['linewidth'],
               alpha=style['alpha'])
        
        # 应用显示设置
        display_settings = config.apply_display_settings(ax)
        
        if display_settings['show_title']:
            ax.set_title(name)
        
        if display_settings['show_axis_labels']:
            ax.set_xlabel('X')
            ax.set_ylabel('Y')
    
    plt.tight_layout()
    config.save_figure(fig, 'multi_subplots')
    plt.close()

# 使用示例
data = {
    '正弦波': {'x': np.linspace(0, 2*np.pi, 100), 
              'y': np.sin(np.linspace(0, 2*np.pi, 100))},
    '余弦波': {'x': np.linspace(0, 2*np.pi, 100), 
              'y': np.cos(np.linspace(0, 2*np.pi, 100))},
    '正切波': {'x': np.linspace(0, np.pi, 100), 
              'y': np.tan(np.linspace(0, np.pi, 100))}
}
plot_multi_subplots(data)
```

### 示例3：在现有代码中集成
```python
# 原来的代码
def old_plot_function(data):
    import matplotlib.pyplot as plt
    
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(data['x'], data['y'])
    ax.set_xlabel('X轴')
    ax.set_ylabel('Y轴')
    ax.set_title('我的图')
    ax.legend()
    ax.grid(True)
    
    plt.savefig('old_plot.png', dpi=300, bbox_inches='tight')
    plt.close()

# 重构后的代码
def new_plot_function(data):
    import matplotlib.pyplot as plt
    from plot_config import PlotConfig
    
    # 使用配置对象
    config = PlotConfig(show_title=True, width_ratio='1/2')
    
    # 创建图形
    fig_width, fig_height = config.get_figure_size('1/2')
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    # 绘制数据
    style = config.get_style_config()
    ax.plot(data['x'], data['y'], 
           color=style['color'], 
           linewidth=style['linewidth'])
    
    # 应用配置
    display_settings = config.apply_display_settings(ax)
    
    if display_settings['show_axis_labels']:
        ax.set_xlabel('X轴')
        ax.set_ylabel('Y轴')
    
    if display_settings['show_title']:
        ax.set_title('我的图')
    
    if display_settings['show_legend']:
        ax.legend()
    
    plt.tight_layout()
    config.save_figure(fig, 'new_plot')
    plt.close()
```

---

## 📚 API参考

### PlotConfig类

#### 构造函数
```python
PlotConfig(
    save_dir: Optional[str] = None,
    dpi: Optional[int] = None,
    formats: Optional[Tuple[str, ...]] = None,
    width_ratio: Optional[str] = None,
    aspect_ratio: Optional[float] = None,
    show_title: Optional[bool] = None,
    show_axis_labels: Optional[bool] = None,
    show_legend: Optional[bool] = None,
    show_grid: Optional[bool] = None,
    show_tick_labels: Optional[bool] = None,
    **kwargs
)
```

#### 主要方法

##### `get_figure_size(width_ratio: Optional[str] = None) -> Tuple[float, float]`
计算图片尺寸（英寸）

**参数：**
- `width_ratio`: 页面宽度比例，如 '1/2', '1/3'

**返回：**
- `(width_inch, height_inch)`

**示例：**
```python
config = PlotConfig()
width, height = config.get_figure_size('1/3')
fig, ax = plt.subplots(figsize=(width, height))
```

##### `save_figure(fig, base_name: str, formats: Optional[Tuple[str, ...]] = None, dpi: Optional[int] = None) -> List[str]`
保存图片到多种格式

**参数：**
- `fig`: matplotlib图形对象
- `base_name`: 基础文件名（不含扩展名）
- `formats`: 保存格式，如 ('png', 'pdf')
- `dpi`: DPI值

**返回：**
- 保存的文件路径列表

**示例：**
```python
config = PlotConfig()
saved_paths = config.save_figure(fig, 'my_plot')
print(saved_paths)  # ['./plots/my_plot.png', './plots/my_plot.pdf', './plots/my_plot.svg']
```

##### `apply_display_settings(ax, show_title: Optional[bool] = None, ...) -> Dict[str, bool]`
应用显示设置到坐标轴

**参数：**
- `ax`: matplotlib坐标轴对象
- `show_title`: 是否显示标题（可选）
- `show_axis_labels`: 是否显示坐标轴标签（可选）
- `show_legend`: 是否显示图例（可选）
- `show_grid`: 是否显示网格（可选）
- `show_tick_labels`: 是否显示刻度标签（可选）

**返回：**
- 显示设置字典

**示例：**
```python
config = PlotConfig()
display_settings = config.apply_display_settings(ax)

if display_settings['show_title']:
    ax.set_title('我的标题')
```

##### `get_style_config() -> Dict[str, Any]`
获取样式配置字典

**返回：**
- 样式配置字典，包含颜色、线宽、标记大小等

**示例：**
```python
config = PlotConfig()
style = config.get_style_config()

ax.plot(x, y, 
       color=style['color'],
       linewidth=style['linewidth'],
       alpha=style['alpha'])
```

##### `update(**kwargs)`
更新配置参数

**参数：**
- `**kwargs`: 要更新的配置参数

**示例：**
```python
config = PlotConfig()
config.update(save_dir="./new_plots", dpi=600)
```

### 工具函数

#### `create_figure(width_ratio: str = '1/2', aspect_ratio: float = 1, config: Optional[PlotConfig] = None) -> Tuple[plt.Figure, plt.Axes]`
快速创建图形

**参数：**
- `width_ratio`: 页面宽度比例
- `aspect_ratio`: 宽高比
- `config`: 配置对象

**返回：**
- `(fig, ax)` 图形和坐标轴对象

**示例：**
```python
from plot_config import create_figure

fig, ax = create_figure(width_ratio='1/3')
ax.plot(x, y)
```

#### `save_figure(fig, base_name: str, config: Optional[PlotConfig] = None) -> List[str]`
快速保存图形

**参数：**
- `fig`: matplotlib图形对象
- `base_name`: 基础文件名
- `config`: 配置对象

**返回：**
- 保存的文件路径列表

**示例：**
```python
from plot_config import save_figure

save_figure(fig, 'my_plot')
```

---

## 🎯 最佳实践

### 1. 选择合适的预设
```python
# ✅ 好的做法：根据用途选择预设
from plot_config import PlotPresets

# 论文用
config = PlotPresets.publication()

# 演示用
config = PlotPresets.presentation()

# 调试用
config = PlotPresets.quick()
```

### 2. 统一项目配置
```python
# 在项目主文件中定义统一配置
# project_config.py
from plot_config import PlotConfig

PROJECT_PLOT_CONFIG = PlotConfig(
    save_dir="./project_plots",
    width_ratio='1/2',
    dpi=300,
    show_title=False
)

# 在其他文件中使用
from project_config import PROJECT_PLOT_CONFIG

def my_plot_function():
    config = PROJECT_PLOT_CONFIG
    # 使用config绘图...
```

### 3. 条件显示元素
```python
# ✅ 好的做法：使用配置控制显示
display_settings = config.apply_display_settings(ax)

if display_settings['show_title']:
    ax.set_title('我的标题')

if display_settings['show_axis_labels']:
    ax.set_xlabel('X轴')
    ax.set_ylabel('Y轴')
```

### 4. 资源管理
```python
# ✅ 好的做法：及时关闭图形
config = PlotConfig()

try:
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/2'))
    # 绘图代码...
    config.save_figure(fig, 'my_plot')
finally:
    plt.close(fig)  # 确保释放资源
```

### 5. 批量处理
```python
# ✅ 好的做法：复用配置对象
config = PlotPresets.compact()

for i in range(10):
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/3'))
    # 绘制第i个图...
    config.save_figure(fig, f'plot_{i}')
    plt.close()
```

---

## ❓ 常见问题

### Q1: 如何修改全局默认配置？
```python
# 在 plot_config.py 中修改全局变量
FONT_SCALE = 1.2  # 修改字体缩放
DEFAULT_SAVE_DIR = "./my_plots"  # 修改默认保存目录
DEFAULT_DPI = 600  # 修改默认DPI
```

### Q2: 如何为不同的图使用不同的配置？
```python
from plot_config import PlotConfig, PlotPresets

# 为不同的图创建不同的配置对象
config1 = PlotPresets.compact()    # 紧凑图
config2 = PlotPresets.publication()  # 论文图
config3 = PlotConfig(show_title=True)  # 自定义配置

# 分别使用
config1.save_figure(fig1, 'compact_plot')
config2.save_figure(fig2, 'paper_plot')
config3.save_figure(fig3, 'custom_plot')
```

### Q3: 如何添加自定义的保存格式？
```python
config = PlotConfig(formats=('png', 'pdf', 'svg', 'eps'))
config.save_figure(fig, 'my_plot')  # 会保存4种格式
```

### Q4: 如何控制图片的透明度？
```python
# 方式1：通过样式配置
config = PlotConfig()
style = config.get_style_config()
ax.scatter(x, y, alpha=style['alpha'])

# 方式2：自定义
ax.scatter(x, y, alpha=0.8)  # 直接指定透明度
```

### Q5: 如何在函数中传递配置？
```python
def my_plot_function(data, config=None):
    """
    绘图函数
    
    Args:
        data: 数据
        config: 绘图配置，如果为None则使用默认配置
    """
    from plot_config import PlotConfig
    
    if config is None:
        config = PlotConfig()
    
    # 使用config绘图...
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/2'))
    # ...

# 使用示例
from plot_config import PlotPresets

# 使用默认配置
my_plot_function(data)

# 使用自定义配置
my_plot_function(data, config=PlotPresets.compact())
```

### Q6: 如何处理中文显示问题？
```python
# plot_config.py 已经配置了中文字体
# 如果仍有问题，可以手动设置：

import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False
```

### Q7: 如何批量修改现有代码？
```python
# 原来的代码
fig, ax = plt.subplots(figsize=(10, 6))
ax.plot(x, y)
plt.savefig('plot.png', dpi=300)

# 修改后的代码
from plot_config import PlotConfig

config = PlotConfig()
fig, ax = plt.subplots(figsize=config.get_figure_size('1/2'))
ax.plot(x, y)
config.save_figure(fig, 'plot')
```

---

## 📞 技术支持

如有问题或建议，请联系开发团队或提交Issue。

---

## 🔄 版本历史

- **v1.0.0** (2024-05-26): 初始版本
  - 基础配置功能
  - 四个预设配置
  - 完整的API文档