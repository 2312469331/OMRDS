"""
绘图配置模块 - 统一管理所有绘图相关的配置参数

设计理念：
1. 集中管理：所有绘图配置参数集中在一个模块中
2. 高复用性：所有.py文件都可以导入使用
3. 灵活性：支持全局默认配置和局部自定义配置
4. 易维护：配置参数分类清晰，便于修改和扩展
"""

import os
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Optional, Dict, Any, Tuple, List

# ========================= 全局缩放与路径 =========================
FONT_SCALE = 1.0                     # 全局字体缩放系数，1.0 为五号字基准
DEFAULT_SAVE_DIR = "./plots"         # 图片默认保存路径
DEFAULT_DATA_DIR = "./data"          # 数据文件（CSV等）默认保存路径
DEFAULT_DPI = 300                    # 默认DPI
DEFAULT_FORMATS = ('png', 'pdf', 'svg')  # 默认保存格式

# ========================= 排版相关 =========================
WORD_PAGE_WIDTH_CM = 14.66           # A4 有效内容宽度（厘米）
INCH_TO_CM = 2.54                    # 厘米转英寸的换算系数

# 图片宽度占页面宽度的比例选项
WIDTH_RATIOS = {
    '1': 1.0,      # 全宽
    '1/2': 0.5,    # 半宽
    '1/3': 0.333,  # 三分之一宽
    '1/4': 0.25    # 四分之一宽
}
DEFAULT_WIDTH_RATIO = '1/2'          # 默认图片宽度比例
DEFAULT_ASPECT_RATIO = 1             # 默认图片宽高比（宽 / 高）

# ========================= 科学计数法 =========================
SCI_LIMITS = (-2, 2)                 # 刻度数值超出 10⁻² ~ 10² 时使用科学计数法

# ========================= 显示开关 =========================
SHOW_TITLE = False                   # 是否显示图标题
SHOW_AXIS_LABELS = True              # 是否显示坐标轴标签
SHOW_LEGEND = True                   # 是否显示图例
SHOW_GRID = False                  # 是否显示网格
SHOW_TICK_LABELS = True              # 是否显示刻度标签

# ========================= 颜色配置 =========================
DEFAULT_COLORS = [
    '#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd',
    '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf'
]
DEFAULT_LINE_COLOR = '#1f77b4'
DEFAULT_GRID_COLOR = '#e0e0e0'
DEFAULT_GRID_ALPHA = 0.3

# ========================= 样式配置 =========================
DEFAULT_LINE_WIDTH = 1.5
DEFAULT_MARKER_SIZE = 5 * FONT_SCALE
DEFAULT_ALPHA = 0.6
DEFAULT_LINESTYLE = '-'
DEFAULT_MARKER = 'o'

# ========================= Matplotlib 全局配置 =========================
def setup_matplotlibrc():
    """配置matplotlib全局参数：中文宋体，英文Times New Roman"""
    plt.rcParams.update({
        # ---- 字体（核心修改）----
        'font.family': 'serif',                                    # ← 填通用族名
        'font.serif': ['SimSun', 'Times New Roman', 'DejaVu Sans'], # ← 在这里写字体列表
        'axes.unicode_minus': False,
        'mathtext.fontset': 'stix',                     # 数学公式与Times风格一致

        # ---- 字号 (五号=10.5pt, 小五号=9pt) ----
        'font.size': 9.0 * FONT_SCALE,                             # 全局基础（偏小五号）
        'axes.titlesize': 9 * FONT_SCALE,                       # 坐标轴标题（五号）
        'axes.labelsize': 9 * FONT_SCALE,                       # 坐标轴标签（五号）
        'xtick.labelsize': 9.0 * FONT_SCALE,                       # X刻度（小五号）
        'ytick.labelsize': 9.0 * FONT_SCALE,                       # Y刻度（小五号）
        'legend.fontsize': 9.0 * FONT_SCALE,                       # 图例（小五号）
        'figure.titlesize': 10.5 * FONT_SCALE,                     # 图标题（五号）
        'lines.markersize': 5 * FONT_SCALE,                        # 点大小适当

        # ---- 图例配置 ----
        'legend.labelspacing': 0.1,        # 标签之间的垂直间距（行间距）
        'legend.handletextpad': 0.1,       # 标记与文字之间的水平间距
        'legend.handlelength': 1,          # 图例标记的长度
        'legend.borderpad': 0.0,           # 图例边框内边距
        'legend.columnspacing': 0.1,       # 多列图例时的列间距
        'legend.frameon': True,            # 显示图例边框
        'legend.facecolor': 'white',       # 图例背景颜色（白色）
        'legend.framealpha': 0.5,          # 图例背景透明度（完全不透明）

        # ---- 刻度格式 ----
        'axes.formatter.use_mathtext': False,
        'axes.formatter.limits': SCI_LIMITS,

        # ---- 其他配置 ----
        'figure.dpi': DEFAULT_DPI,
        'savefig.dpi': DEFAULT_DPI,
        'savefig.bbox': 'tight',
        'savefig.transparent': True,
        'xtick.direction': 'in',
        'ytick.direction': 'in',
    })

# 初始化matplotlib配置
setup_matplotlibrc()


class PlotConfig:
    """
    绘图配置类 - 提供灵活的配置管理
    
    使用方式：
    1. 使用全局默认配置：
       config = PlotConfig()
    
    2. 自定义配置：
       config = PlotConfig(
           save_dir="./my_plots",
           width_ratio='1/3',
           show_title=True
       )
    
    3. 覆盖特定配置：
       config = PlotConfig()
       config.update(save_dir="./custom_plots")
    """
    
    def __init__(self, 
                 save_dir: Optional[str] = None,
                 data_dir: Optional[str] = None,
                 dpi: Optional[int] = None,
                 formats: Optional[Tuple[str, ...]] = None,
                 width_ratio: Optional[str] = None,
                 aspect_ratio: Optional[float] = None,
                 scatter_size_full: int = 48,
                 show_title: Optional[bool] = None,
                 show_axis_labels: Optional[bool] = None,
                 show_legend: Optional[bool] = None,
                 show_grid: Optional[bool] = None,
                 show_tick_labels: Optional[bool] = None,
                 **kwargs):
        """
        初始化绘图配置
        
        Args:
            save_dir: 图片保存目录
            data_dir: 数据文件（CSV等）保存目录
            dpi: 图片DPI
            formats: 保存格式元组，如 ('png', 'pdf', 'svg')
            width_ratio: 页面宽度比例，如 '1/2', '1/3'
            aspect_ratio: 宽高比
            scatter_size_full: 全页宽时 scatter 标记大小（pt²），其它宽度按比例缩放
            show_title: 是否显示标题
            show_axis_labels: 是否显示坐标轴标签
            show_legend: 是否显示图例
            show_grid: 是否显示网格
            show_tick_labels: 是否显示刻度标签
            **kwargs: 其他自定义配置
        """
        # 使用全局默认值或自定义值
        self.save_dir = save_dir or DEFAULT_SAVE_DIR
        self.data_dir = data_dir or DEFAULT_DATA_DIR
        self.dpi = dpi or DEFAULT_DPI
        self.formats = formats or DEFAULT_FORMATS
        self.width_ratio = width_ratio or DEFAULT_WIDTH_RATIO
        self.aspect_ratio = aspect_ratio or DEFAULT_ASPECT_RATIO
        self.scatter_size_full = scatter_size_full  # 全页宽时 scatter 大小
        
        # 显示开关
        self.show_title = show_title if show_title is not None else SHOW_TITLE
        self.show_axis_labels = show_axis_labels if show_axis_labels is not None else SHOW_AXIS_LABELS
        self.show_legend = show_legend if show_legend is not None else SHOW_LEGEND
        self.show_grid = show_grid if show_grid is not None else SHOW_GRID
        self.show_tick_labels = show_tick_labels if show_tick_labels is not None else SHOW_TICK_LABELS
        
        # 其他自定义配置
        self.custom_config = kwargs
        setup_matplotlibrc()
        # 确保保存目录存在
        os.makedirs(self.save_dir, exist_ok=True)
        os.makedirs(self.data_dir, exist_ok=True)
    
    def update(self, **kwargs):
        """更新配置参数"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
            else:
                self.custom_config[key] = value
        
        # 如果更新了保存目录，确保目录存在
        if 'save_dir' in kwargs:
            os.makedirs(self.save_dir, exist_ok=True)
        if 'data_dir' in kwargs:
            os.makedirs(self.data_dir, exist_ok=True)
    
    def get_figure_size(self, width_ratio: Optional[str] = None,
                        aspect_ratio: Optional[float] = None) -> Tuple[float, float]:
        """
        计算图片尺寸（英寸）
        
        Args:
            width_ratio: 页面宽度比例，如 '1/2', '1/3'，默认使用配置中的值
            aspect_ratio: 宽高比（宽/高），None 时使用配置默认值
        
        Returns:
            (width_inch, height_inch)
        """
        ratio = width_ratio or self.width_ratio
        ar = aspect_ratio if aspect_ratio is not None else self.aspect_ratio
        width_ratio_value = WIDTH_RATIOS.get(ratio, WIDTH_RATIOS[DEFAULT_WIDTH_RATIO])
        
        fig_width_cm = WORD_PAGE_WIDTH_CM * width_ratio_value
        fig_width_inch = fig_width_cm / INCH_TO_CM
        fig_height_inch = fig_width_inch / ar
        
        return (fig_width_inch, fig_height_inch)
    
    def get_scatter_size(self, width_ratio: Optional[str] = None, scale_factor: float = 1.0) -> float:
        """
        根据页宽比例返回 scatter 标记大小（pt²）
        
        考虑到小图中标题和刻度占据的相对面积更大，使用非线性缩放：
        scatter_size = scatter_size_full * width_ratio^1.5 * scale_factor
        
        例如（scatter_size_full=48）:
        - '1': 48 * 1^1.5 = 48
        - '1/2': 48 * 0.5^1.5 ≈ 17 (而非简单的 24)
        - '1/3': 48 * (1/3)^1.5 ≈ 9 (而非简单的 16)
        - '1/4': 48 * 0.25^1.5 ≈ 6 (而非简单的 12)
        
        Args:
            width_ratio: 页面宽度比例，如 '1/2', '1/3'，默认使用配置中的值
            scale_factor: 额外缩放因子，用于 3D 图或需要特别小标记的场景
        
        Returns:
            scatter 标记大小（pt²）
        """
        ratio = width_ratio or self.width_ratio
        width_ratio_value = WIDTH_RATIOS.get(ratio, WIDTH_RATIOS[DEFAULT_WIDTH_RATIO])
        # 使用 1.5 次方进行非线性缩放，小图的 scatter 会更小
        return self.scatter_size_full * (width_ratio_value ** 1.5) * scale_factor
    
    def save_figure(self, fig, base_name: str, 
                    formats: Optional[Tuple[str, ...]] = None,
                    dpi: Optional[int] = None) -> List[str]:
        """
        保存图片到多种格式（使用配置中的 save_dir）
        
        Args:
            fig: matplotlib图形对象
            base_name: 基础文件名（不含扩展名）
            formats: 保存格式，默认使用配置中的值
            dpi: DPI，默认使用配置中的值
        
        Returns:
            保存的文件路径列表
        """
        save_formats = formats or self.formats
        save_dpi = dpi or self.dpi
        os.makedirs(self.save_dir, exist_ok=True)
        
        saved_paths = []
        for fmt in save_formats:
            path = os.path.join(self.save_dir, f"{base_name}.{fmt}")
            if fmt in ['pdf', 'svg', 'png']:
                fig.savefig(path, dpi=save_dpi, bbox_inches='tight', transparent=True)
            else:
                fig.savefig(path, dpi=save_dpi, bbox_inches='tight', transparent=True)
            saved_paths.append(path)
        
        return saved_paths
    
    def apply_display_settings(self, ax, show_title: Optional[bool] = None,
                               show_axis_labels: Optional[bool] = None,
                               show_legend: Optional[bool] = None,
                               show_grid: Optional[bool] = None,
                               show_tick_labels: Optional[bool] = None):
        """
        应用显示设置到坐标轴
        
        Args:
            ax: matplotlib坐标轴对象
            show_title: 是否显示标题
            show_axis_labels: 是否显示坐标轴标签
            show_legend: 是否显示图例
            show_grid: 是否显示网格
            show_tick_labels: 是否显示刻度标签
        """
        # 使用传入参数或配置中的默认值
        should_show_title = show_title if show_title is not None else self.show_title
        should_show_axis_labels = show_axis_labels if show_axis_labels is not None else self.show_axis_labels
        should_show_legend = show_legend if show_legend is not None else self.show_legend
        should_show_grid = show_grid if show_grid is not None else self.show_grid
        should_show_tick_labels = show_tick_labels if show_tick_labels is not None else self.show_tick_labels
        # """
        # 设置坐标轴为「箭头线」样式：
        # - 隐藏上、右边框
        # - 左下边框保留并在末端加箭头
        # """
        # # 隐藏上、右框线
        # ax.spines['top'].set_visible(False)
        # ax.spines['right'].set_visible(False)

        # # 让左下轴正常显示（默认就是 True，这里显式写更清晰）
        # ax.spines['left'].set_visible(True)
        # ax.spines['bottom'].set_visible(True)

        # # 在坐标轴末端画黑色箭头
        # ax.plot(1, 0, ">k", transform=ax.get_yaxis_transform(), clip_on=False)
        # ax.plot(0, 1, "^k", transform=ax.get_xaxis_transform(), clip_on=False)
        # 应用网格设置
        if should_show_grid:
            ax.grid(True, alpha=DEFAULT_GRID_ALPHA, color=DEFAULT_GRID_COLOR)
        else:
            ax.grid(False)
        
        # 应用刻度标签设置
        if not should_show_tick_labels:
            ax.tick_params(labelbottom=False, labelleft=False)
        
        # 图例和标题需要在具体绘图时设置，这里只提供开关
        return {
            'show_title': should_show_title,
            'show_axis_labels': should_show_axis_labels,
            'show_legend': should_show_legend,
            'show_grid': should_show_grid,
            'show_tick_labels': should_show_tick_labels
        }
    
    def get_style_config(self) -> Dict[str, Any]:
        """获取样式配置字典"""
        return {
            'color': DEFAULT_LINE_COLOR,
            'linewidth': DEFAULT_LINE_WIDTH,
            'markersize': DEFAULT_MARKER_SIZE,
            'alpha': DEFAULT_ALPHA,
            'linestyle': DEFAULT_LINESTYLE,
            'marker': DEFAULT_MARKER,
        }


# ========================= 工具函数 =========================

def get_default_config() -> PlotConfig:
    """获取默认配置实例"""
    return PlotConfig()


def create_figure(width_ratio: str = '1/2', 
                  aspect_ratio: float = 1,
                  config: Optional[PlotConfig] = None) -> Tuple[plt.Figure, plt.Axes]:
    """
    创建图形的便捷函数
    
    Args:
        width_ratio: 页面宽度比例
        aspect_ratio: 宽高比
        config: 配置对象，如果为None则使用默认配置
    
    Returns:
        (fig, ax) 图形和坐标轴对象
    """
    if config is None:
        config = get_default_config()
    
    fig_width, fig_height = config.get_figure_size(width_ratio)
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    return fig, ax


def save_figure(fig, base_name: str, 
                config: Optional[PlotConfig] = None) -> List[str]:
    """
    保存图形的便捷函数
    
    Args:
        fig: matplotlib图形对象
        base_name: 基础文件名
        config: 配置对象，如果为None则使用默认配置
    
    Returns:
        保存的文件路径列表
    """
    if config is None:
        config = get_default_config()
    
    return config.save_figure(fig, base_name)


# ========================= 配置预设 =========================

class PlotPresets:
    """常用绘图配置预设"""
    
    @staticmethod
    def publication() -> PlotConfig:
        """发表论文用配置 - 高质量，无标题"""
        return PlotConfig(
            dpi=600,
            formats=('pdf', 'svg'),
            width_ratio='1/2',
            show_title=False,
            show_grid=True,
            show_tick_labels=True
        )
    
    @staticmethod
    def presentation() -> PlotConfig:
        """演示用配置 - 大字体，有标题"""
        return PlotConfig(
            dpi=300,
            formats=('png',),
            width_ratio='1',
            show_title=True,
            show_grid=True,
            show_tick_labels=True
        )
    
    @staticmethod
    def quick() -> PlotConfig:
        """快速预览配置 - 低质量，单格式"""
        return PlotConfig(
            dpi=150,
            formats=('png',),
            width_ratio='1/2',
            show_title=True,
            show_grid=False,
            show_tick_labels=True
        )
    
    @staticmethod
    def compact() -> PlotConfig:
        """紧凑配置 - 1/3宽度，适合并排显示"""
        return PlotConfig(
            dpi=300,
            formats=('png', 'pdf', 'svg'),
            width_ratio='1/3',
            show_title=False,
            show_grid=True,
            show_tick_labels=True
        )