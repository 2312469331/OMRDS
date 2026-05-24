"""
Discovery 窗口显示控制 - 使用示例
演示如何控制 Discovery 窗口的显示/隐藏
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from apis.doe_api import run_doe_batch
from mechanical.simulator import run_batch_simulation
from config import DISCOVERY_HIDDEN

def example_1_use_config_default():
    """示例 1：使用 config.py 中的默认设置"""
    print("=== 示例 1：使用 config.py 默认设置 ===")
    print(f"config.py 中 DISCOVERY_HIDDEN = {DISCOVERY_HIDDEN}")
    print("\n调用方式：")
    print("  run_doe_batch(n_samples=10, enable_discovery=True)")
    print("  或")
    print("  run_doe_batch(n_samples=10, enable_discovery=True, discovery_hidden=None)")
    print("\n效果：根据 config.py 中的 DISCOVERY_HIDDEN 决定窗口显示")
    print()

def example_2_show_window():
    """示例 2：显示 Discovery 窗口"""
    print("=== 示例 2：显示 Discovery 窗口 ===")
    print("\n调用方式：")
    print("  run_doe_batch(n_samples=10, enable_discovery=True, discovery_hidden=False)")
    print("\n效果：无论 config.py 中如何设置，都会显示 Discovery 窗口")
    print("\n适用场景：")
    print("  - 调试阶段，需要查看计算过程")
    print("  - 演示和教学")
    print("  - 验证几何模型和颜色识别")
    print()

def example_3_hide_window():
    """示例 3：隐藏 Discovery 窗口"""
    print("=== 示例 3：隐藏 Discovery 窗口 ===")
    print("\n调用方式：")
    print("  run_doe_batch(n_samples=10, enable_discovery=True, discovery_hidden=True)")
    print("\n效果：无论 config.py 中如何设置，都会隐藏 Discovery 窗口，后台运行")
    print("\n适用场景：")
    print("  - 生产环境，批量计算")
    print("  - 服务器运行，无图形界面")
    print("  - 节省系统资源")
    print()

def example_4_direct_simulation():
    """示例 4：直接调用仿真函数"""
    print("=== 示例 4：直接调用仿真函数 ===")
    print("\n调用方式：")
    print("  results_df = run_batch_simulation(")
    print("      step_paths=['path1.step', 'path2.step'],")
    print("      params_list=[params1, params2],")
    print("      n_workers=4,")
    print("      enable_discovery=True,")
    print("      discovery_hidden=True  # 隐藏窗口")
    print("  )")
    print("\n效果：灵活控制每次仿真的窗口显示")
    print()

def example_5_config_recommendation():
    """示例 5：配置建议"""
    print("=== 示例 5：配置建议 ===")
    print("\n在 config.py 中：")
    print("  # 开发/调试阶段：显示窗口")
    print("  DISCOVERY_HIDDEN = False")
    print()
    print("  # 生产/批量计算阶段：隐藏窗口")
    print("  DISCOVERY_HIDDEN = True")
    print()
    print("  # 临时覆盖：在调用时指定 discovery_hidden 参数")
    print("  run_doe_batch(")
    print("      n_samples=100, ")
    print("      enable_discovery=True, ")
    print("      discovery_hidden=False  # 临时显示窗口")
    print("  )")
    print()

def example_6_combined_usage():
    """示例 6：组合使用"""
    print("=== 示例 6：组合使用 ===")
    print("\n同时控制启用/禁用和窗口显示：")
    print()
    print("# 启用容积计算 + 显示窗口（调试）")
    print("run_doe_batch(n_samples=5, enable_discovery=True, discovery_hidden=False)")
    print()
    print("# 启用容积计算 + 隐藏窗口（生产）")
    print("run_doe_batch(n_samples=100, enable_discovery=True, discovery_hidden=True)")
    print()
    print("# 禁用容积计算（不涉及窗口显示）")
    print("run_doe_batch(n_samples=10, enable_discovery=False)")
    print()

def example_7_performance_impact():
    """示例 7：性能影响"""
    print("=== 示例 7：性能影响 ===")
    print("\n窗口显示对性能的影响：")
    print("  - 显示窗口（hidden=False）：")
    print("    - 需要渲染图形界面")
    print("    - 占用更多内存和 GPU 资源")
    print("    - 适合调试和验证")
    print()
    print("  - 隐藏窗口（hidden=True）：")
    print("    - 后台运行，无图形界面")
    print("    - 节省系统资源")
    print("    - 适合批量计算")
    print()
    print("建议：生产环境使用 hidden=True")
    print()

def main():
    """打印所有示例"""
    print("=" * 60)
    print("Discovery 窗口显示控制 - 使用指南")
    print("=" * 60)
    print()
    
    example_1_use_config_default()
    example_2_show_window()
    example_3_hide_window()
    example_4_direct_simulation()
    example_5_config_recommendation()
    example_6_combined_usage()
    example_7_performance_impact()
    
    print("=" * 60)
    print("总结")
    print("=" * 60)
    print("\n参数优先级：调用参数 > config.py 配置")
    print("  - discovery_hidden=False  → 显示窗口")
    print("  - discovery_hidden=True   → 隐藏窗口")
    print("  - discovery_hidden=None   → 使用 config.py 中的 DISCOVERY_HIDDEN")
    print()
    print("推荐做法：")
    print("  1. 在 config.py 中设置默认值（根据环境调整）")
    print("  2. 调试时临时显示窗口")
    print("  3. 生产时隐藏窗口节省资源")
    print()
    print("典型工作流：")
    print("  1. 开发阶段：DISCOVERY_HIDDEN = False")
    print("  2. 测试阶段：run_doe_batch(..., discovery_hidden=False)")
    print("  3. 生产阶段：run_doe_batch(..., discovery_hidden=True)")
    print()

if __name__ == "__main__":
    main()