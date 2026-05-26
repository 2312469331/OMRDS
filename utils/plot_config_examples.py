"""
绘图配置使用示例集合

本文件包含了各种常见绘图场景的使用示例，展示了如何复用plot_config模块
"""

import matplotlib.pyplot as plt
import numpy as np
from plot_config import (
    PlotConfig, PlotPresets, 
    create_figure, save_figure
)

# ============================================================================
# 示例1: 基础散点图（类似main.py中的使用）
# ============================================================================

def example_1_basic_scatter():
    """示例1: 基础散点图"""
    print("示例1: 基础散点图")
    
    # 生成示例数据
    np.random.seed(42)
    true_values = np.random.rand(50) * 10
    predicted_values = true_values + np.random.randn(50) * 0.5
    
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
    ax.plot([min_val, max_val], [min_val, max_val], 'r--', label='理想预测')
    
    # 计算R²
    from sklearn.metrics import r2_score
    r2 = r2_score(true_values, predicted_values)
    
    # 应用显示设置
    display_settings = config.apply_display_settings(ax)
    
    # 设置标签和标题
    if display_settings['show_axis_labels']:
        ax.set_xlabel('真实值')
        ax.set_ylabel('预测值')
    
    if display_settings['show_title']:
        ax.set_title(f'预测 vs 真实\nR² = {r2:.4f}')
    
    if display_settings['show_legend']:
        ax.legend()
    
    plt.tight_layout()
    
    # 保存图片
    saved_paths = config.save_figure(fig, 'example1_basic_scatter')
    plt.close()
    
    print(f"✓ 图片已保存到: {saved_paths}")
    print()


# ============================================================================
# 示例2: 多指标对比图
# ============================================================================

def example_2_multiple_metrics():
    """示例2: 多指标对比图"""
    print("示例2: 多指标对比图")
    
    # 模拟多个指标的数据
    metrics = {
        '质量': {'true': np.array([1.2, 1.5, 1.8, 2.1, 2.4]),
                'pred': np.array([1.25, 1.48, 1.82, 2.08, 2.42])},
        '变形': {'true': np.array([0.5, 0.8, 1.1, 1.4, 1.7]),
                'pred': np.array([0.52, 0.78, 1.12, 1.38, 1.72])},
        '应力': {'true': np.array([10, 12, 14, 16, 18]),
                'pred': np.array([10.2, 11.8, 14.1, 15.9, 18.1])}
    }
    
    # 使用紧凑配置
    config = PlotPresets.compact()
    
    # 为每个指标创建独立的图
    for metric_name, data in metrics.items():
        fig_width, fig_height = config.get_figure_size('1/3')
        fig, ax = plt.subplots(figsize=(fig_width, fig_height))
        
        style = config.get_style_config()
        
        # 绘制散点
        ax.scatter(data['true'], data['pred'], 
                  alpha=style['alpha'], s=style['markersize'])
        
        # 绘制对角线
        min_val = min(data['true'].min(), data['pred'].min())
        max_val = max(data['true'].max(), data['pred'].max())
        ax.plot([min_val, max_val], [min_val, max_val], 'r--', label='理想预测')
        
        # 计算R²
        from sklearn.metrics import r2_score
        r2 = r2_score(data['true'], data['pred'])
        
        # 应用显示设置
        display_settings = config.apply_display_settings(ax)
        
        if display_settings['show_axis_labels']:
            ax.set_xlabel('真实值')
            ax.set_ylabel('预测值')
        
        if display_settings['show_title']:
            ax.set_title(f'{metric_name}预测 vs 真实\nR² = {r2:.4f}')
        
        if display_settings['show_legend']:
            ax.legend()
        
        plt.tight_layout()
        config.save_figure(fig, f'example2_{metric_name}')
        plt.close()
    
    print(f"✓ 多指标图片已保存到: {config.save_dir}")
    print()


# ============================================================================
# 示例3: 使用不同预设配置
# ============================================================================

def example_3_different_presets():
    """示例3: 使用不同预设配置"""
    print("示例3: 使用不同预设配置")
    
    # 生成示例数据
    x = np.linspace(0, 10, 100)
    y = np.sin(x)
    
    # 测试不同的预设配置
    presets = [
        ('compact', PlotPresets.compact()),
        ('publication', PlotPresets.publication()),
        ('presentation', PlotPresets.presentation()),
        ('quick', PlotPresets.quick())
    ]
    
    for preset_name, config in presets:
        fig_width, fig_height = config.get_figure_size('1/2')
        fig, ax = plt.subplots(figsize=(fig_width, fig_height))
        
        style = config.get_style_config()
        ax.plot(x, y, color=style['color'], 
               linewidth=style['linewidth'], alpha=style['alpha'])
        
        display_settings = config.apply_display_settings(ax)
        
        if display_settings['show_axis_labels']:
            ax.set_xlabel('X')
            ax.set_ylabel('sin(X)')
        
        if display_settings['show_title']:
            ax.set_title(f'{preset_name.capitalize()} 配置示例')
        
        plt.tight_layout()
        config.save_figure(fig, f'example3_{preset_name}')
        plt.close()
        
        print(f"✓ {preset_name} 配置图片已保存")
    
    print()


# ============================================================================
# 示例4: 自定义配置
# ============================================================================

def example_4_custom_config():
    """示例4: 自定义配置"""
    print("示例4: 自定义配置")
    
    # 创建自定义配置
    config = PlotConfig(
        save_dir="./custom_plots",
        width_ratio='1/2',
        dpi=600,
        formats=('png', 'pdf'),
        show_title=True,
        show_grid=True,
        show_legend=True
    )
    
    # 生成数据
    x = np.linspace(0, 2*np.pi, 100)
    y1 = np.sin(x)
    y2 = np.cos(x)
    
    # 创建图形
    fig_width, fig_height = config.get_figure_size('1/2')
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    style = config.get_style_config()
    
    # 绘制多条线
    ax.plot(x, y1, label='sin(x)', color=style['color'], 
           linewidth=style['linewidth'])
    ax.plot(x, y2, label='cos(x)', color='red', 
           linewidth=style['linewidth'])
    
    display_settings = config.apply_display_settings(ax)
    
    if display_settings['show_axis_labels']:
        ax.set_xlabel('X')
        ax.set_ylabel('Y')
    
    if display_settings['show_title']:
        ax.set_title('自定义配置示例')
    
    if display_settings['show_legend']:
        ax.legend()
    
    plt.tight_layout()
    saved_paths = config.save_figure(fig, 'example4_custom')
    plt.close()
    
    print(f"✓ 自定义配置图片已保存到: {saved_paths}")
    print()


# ============================================================================
# 示例5: 批量处理
# ============================================================================

def example_5_batch_processing():
    """示例5: 批量处理多个图"""
    print("示例5: 批量处理多个图")
    
    # 使用统一的配置
    config = PlotPresets.compact()
    
    # 批量生成和保存多个图
    for i in range(5):
        # 生成不同的数据
        x = np.linspace(0, 10, 100)
        y = np.sin(x + i)  # 每次相位偏移
        
        # 创建图形
        fig_width, fig_height = config.get_figure_size('1/3')
        fig, ax = plt.subplots(figsize=(fig_width, fig_height))
        
        style = config.get_style_config()
        ax.plot(x, y, color=style['color'], 
               linewidth=style['linewidth'], alpha=style['alpha'])
        
        display_settings = config.apply_display_settings(ax)
        
        if display_settings['show_axis_labels']:
            ax.set_xlabel('X')
            ax.set_ylabel('Y')
        
        if display_settings['show_title']:
            ax.set_title(f'波形 {i+1}')
        
        plt.tight_layout()
        config.save_figure(fig, f'example5_wave_{i+1}')
        plt.close()
    
    print(f"✓ 批量处理完成，图片已保存到: {config.save_dir}")
    print()


# ============================================================================
# 示例6: 使用便捷函数
# ============================================================================

def example_6_convenience_functions():
    """示例6: 使用便捷函数"""
    print("示例6: 使用便捷函数")
    
    # 生成数据
    x = np.linspace(0, 10, 100)
    y = x**2
    
    # 使用便捷函数创建图形
    fig, ax = create_figure(width_ratio='1/2')
    
    # 绘制数据
    ax.plot(x, y, label='y = x²')
    ax.set_xlabel('X')
    ax.set_ylabel('Y')
    ax.set_title('便捷函数示例')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    # 使用便捷函数保存图形
    saved_paths = save_figure(fig, 'example6_convenience')
    plt.close()
    
    print(f"✓ 便捷函数示例图片已保存到: {saved_paths}")
    print()


# ============================================================================
# 示例7: 条件显示元素
# ============================================================================

def example_7_conditional_display():
    """示例7: 条件显示元素"""
    print("示例7: 条件显示元素")
    
    # 创建不显示某些元素的配置
    config = PlotConfig(
        show_title=False,
        show_grid=False,
        show_tick_labels=False
    )
    
    # 生成数据
    x = np.linspace(0, 10, 100)
    y = np.sin(x)
    
    # 创建图形
    fig_width, fig_height = config.get_figure_size('1/2')
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    ax.plot(x, y)
    
    # 应用显示设置
    display_settings = config.apply_display_settings(ax)
    
    # 根据配置决定是否设置标签
    if display_settings['show_axis_labels']:
        ax.set_xlabel('X')
        ax.set_ylabel('sin(X)')
    
    if display_settings['show_title']:
        ax.set_title('这个标题不会显示')
    
    plt.tight_layout()
    config.save_figure(fig, 'example7_conditional')
    plt.close()
    
    print(f"✓ 条件显示示例图片已保存（无标题、无网格、无刻度标签）")
    print()


# ============================================================================
# 示例8: 动态更新配置
# ============================================================================

def example_8_dynamic_update():
    """示例8: 动态更新配置"""
    print("示例8: 动态更新配置")
    
    # 创建初始配置
    config = PlotConfig(show_title=True)
    
    # 生成数据
    x = np.linspace(0, 10, 100)
    y = np.sin(x)
    
    # 绘制第一个图（有标题）
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/2'))
    ax.plot(x, y)
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title('有标题的图')
    
    plt.tight_layout()
    config.save_figure(fig, 'example8_with_title')
    plt.close()
    
    # 更新配置（关闭标题）
    config.update(show_title=False)
    
    # 绘制第二个图（无标题）
    fig, ax = plt.subplots(figsize=config.get_figure_size('1/2'))
    ax.plot(x, y)
    
    display_settings = config.apply_display_settings(ax)
    if display_settings['show_title']:
        ax.set_title('这个标题不会显示')
    
    plt.tight_layout()
    config.save_figure(fig, 'example8_without_title')
    plt.close()
    
    print(f"✓ 动态更新配置示例完成")
    print()


# ============================================================================
# 示例9: 在函数中传递配置
# ============================================================================

def plot_with_config(x, y, config=None, title=""):
    """
    可配置的绘图函数
    
    Args:
        x: x数据
        y: y数据
        config: 绘图配置，如果为None则使用默认配置
        title: 图表标题
    """
    if config is None:
        config = PlotConfig()
    
    # 创建图形
    fig_width, fig_height = config.get_figure_size('1/2')
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    # 绘制数据
    style = config.get_style_config()
    ax.plot(x, y, color=style['color'], 
           linewidth=style['linewidth'], alpha=style['alpha'])
    
    # 应用显示设置
    display_settings = config.apply_display_settings(ax)
    
    if display_settings['show_axis_labels']:
        ax.set_xlabel('X')
        ax.set_ylabel('Y')
    
    if display_settings['show_title'] and title:
        ax.set_title(title)
    
    plt.tight_layout()
    return fig, ax


def example_9_passing_config():
    """示例9: 在函数中传递配置"""
    print("示例9: 在函数中传递配置")
    
    # 生成数据
    x = np.linspace(0, 10, 100)
    y = np.sin(x)
    
    # 使用默认配置
    fig1, ax1 = plot_with_config(x, y, title="默认配置")
    save_figure(fig1, 'example9_default')
    plt.close(fig1)
    
    # 使用自定义配置
    custom_config = PlotConfig(show_title=True, show_grid=False)
    fig2, ax2 = plot_with_config(x, y, config=custom_config, title="自定义配置")
    custom_config.save_figure(fig2, 'example9_custom')
    plt.close(fig2)
    
    # 使用预设配置
    preset_config = PlotPresets.compact()
    fig3, ax3 = plot_with_config(x, y, config=preset_config, title="预设配置")
    preset_config.save_figure(fig3, 'example9_preset')
    plt.close(fig3)
    
    print(f"✓ 传递配置示例完成")
    print()


# ============================================================================
# 示例10: 实际项目场景 - 验证结果可视化
# ============================================================================

def example_10_validation_results():
    """示例10: 实际项目场景 - 验证结果可视化"""
    print("示例10: 实际项目场景 - 验证结果可视化")
    
    # 模拟验证结果数据
    validation_data = {
        'mass': {
            'true': np.array([2.1, 1.8, 2.3, 1.9, 2.0]),
            'pred': np.array([2.15, 1.78, 2.28, 1.92, 2.02]),
            'unit': 'kg',
            'label': '质量'
        },
        'deform': {
            'true': np.array([0.8, 1.2, 0.9, 1.1, 1.0]),
            'pred': np.array([0.82, 1.18, 0.91, 1.09, 1.01]),
            'unit': 'mm',
            'label': '变形'
        },
        'stress': {
            'true': np.array([15, 18, 16, 17, 16.5]),
            'pred': np.array([15.2, 17.8, 16.1, 16.9, 16.6]),
            'unit': 'MPa',
            'label': '应力'
        }
    }
    
    # 使用紧凑配置（适合并排显示）
    config = PlotPresets.compact()
    
    # 为每个指标创建验证图
    for metric_key, metric_data in validation_data.items():
        fig_width, fig_height = config.get_figure_size('1/3')
        fig, ax = plt.subplots(figsize=(fig_width, fig_height))
        
        # 绘制散点
        style = config.get_style_config()
        ax.scatter(metric_data['true'], metric_data['pred'], 
                  alpha=style['alpha'], s=style['markersize'])
        
        # 绘制对角线
        min_val = min(metric_data['true'].min(), metric_data['pred'].min())
        max_val = max(metric_data['true'].max(), metric_data['pred'].max())
        ax.plot([min_val, max_val], [min_val, max_val], 'r--', label='理想预测')
        
        # 计算R²
        from sklearn.metrics import r2_score
        r2 = r2_score(metric_data['true'], metric_data['pred'])
        
        # 应用显示设置
        display_settings = config.apply_display_settings(ax)
        
        if display_settings['show_axis_labels']:
            ax.set_xlabel(f'真实{metric_data["label"]} ({metric_data["unit"]})')
            ax.set_ylabel(f'预测{metric_data["label"]} ({metric_data["unit"]})')
        
        if display_settings['show_title']:
            ax.set_title(f'{metric_data["label"]}预测 vs 真实\nR² = {r2:.4f}')
        
        if display_settings['show_legend']:
            ax.legend()
        
        plt.tight_layout()
        config.save_figure(fig, f'example10_validation_{metric_key}')
        plt.close()
    
    print(f"✓ 验证结果可视化完成，图片已保存到: {config.save_dir}")
    print()


# ============================================================================
# 主函数：运行所有示例
# ============================================================================

def main():
    """运行所有示例"""
    print("=" * 60)
    print("绘图配置使用示例集合")
    print("=" * 60)
    print()
    
    # 运行所有示例
    example_1_basic_scatter()
    example_2_multiple_metrics()
    example_3_different_presets()
    example_4_custom_config()
    example_5_batch_processing()
    example_6_convenience_functions()
    example_7_conditional_display()
    example_8_dynamic_update()
    example_9_passing_config()
    example_10_validation_results()
    
    print("=" * 60)
    print("所有示例运行完成！")
    print("=" * 60)


if __name__ == "__main__":
    main()