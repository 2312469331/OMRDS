"""
Discovery 容积计算 - 可选参数使用示例
演示如何在不同场景下控制容积计算的启用/禁用
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from apis.doe_api import run_doe_batch
from mechanical.simulator import run_batch_simulation, init_pool, shutdown_pool
from config import DESIGN_VARS, DISCOVERY_ENABLED

def example_1_use_config_default():
    """示例 1：使用 config.py 中的默认设置"""
    print("=== 示例 1：使用 config.py 默认设置 ===")
    print(f"config.py 中 DISCOVERY_ENABLED = {DISCOVERY_ENABLED}")
    print("\n调用方式：")
    print("  run_doe_batch(n_samples=10)")
    print("  或")
    print("  run_doe_batch(n_samples=10, enable_discovery=None)")
    print("\n效果：根据 config.py 中的 DISCOVERY_ENABLED 决定是否计算容积")
    print()

def example_2_force_enable():
    """示例 2：强制启用容积计算"""
    print("=== 示例 2：强制启用容积计算 ===")
    print("\n调用方式：")
    print("  run_doe_batch(n_samples=10, enable_discovery=True)")
    print("\n效果：无论 config.py 中如何设置，都会计算容积")
    print("\n适用场景：")
    print("  - 需要容积数据进行优化分析")
    print("  - 最终结果需要包含容积参数")
    print()

def example_3_force_disable():
    """示例 3：强制禁用容积计算"""
    print("=== 示例 3：强制禁用容积计算 ===")
    print("\n调用方式：")
    print("  run_doe_batch(n_samples=10, enable_discovery=False)")
    print("\n效果：无论 config.py 中如何设置，都不会计算容积")
    print("\n适用场景：")
    print("  - 快速测试，不需要容积数据")
    print("  - 调试阶段，节省时间")
    print("  - Discovery 许可证不足时")
    print()

def example_4_direct_simulation():
    """示例 4：直接调用仿真函数"""
    print("=== 示例 4：直接调用仿真函数 ===")
    print("\n调用方式：")
    print("  results_df = run_batch_simulation(")
    print("      step_paths=['path1.step', 'path2.step'],")
    print("      params_list=[params1, params2],")
    print("      n_workers=4,")
    print("      enable_discovery=False  # 禁用容积计算")
    print("  )")
    print("\n效果：灵活控制每次仿真的容积计算")
    print()

def example_5_config_recommendation():
    """示例 5：配置建议"""
    print("=== 示例 5：配置建议 ===")
    print("\n在 config.py 中：")
    print("  # 开发/调试阶段：禁用容积计算，节省时间")
    print("  DISCOVERY_ENABLED = False")
    print()
    print("  # 生产/优化阶段：启用容积计算")
    print("  DISCOVERY_ENABLED = True")
    print()
    print("  # 临时覆盖：在调用时指定 enable_discovery 参数")
    print("  run_doe_batch(n_samples=100, enable_discovery=False)  # 临时禁用")
    print()

def example_6_performance_comparison():
    """示例 6：性能对比"""
    print("=== 示例 6：性能对比 ===")
    print("\n假设 100 个样本：")
    print("  - 禁用容积计算：约 10-20 分钟（仅 Mechanical 仿真）")
    print("  - 启用容积计算：约 15-30 分钟（Mechanical + Discovery）")
    print()
    print("时间节省：禁用容积计算可节省约 30-50% 的时间")
    print()

def main():
    """打印所有示例"""
    print("=" * 60)
    print("Discovery 容积计算 - 可选参数使用指南")
    print("=" * 60)
    print()
    
    example_1_use_config_default()
    example_2_force_enable()
    example_3_force_disable()
    example_4_direct_simulation()
    example_5_config_recommendation()
    example_6_performance_comparison()
    
    print("=" * 60)
    print("总结")
    print("=" * 60)
    print("\n优先级：调用参数 > config.py 配置")
    print("  - enable_discovery=True  → 强制启用")
    print("  - enable_discovery=False → 强制禁用")
    print("  - enable_discovery=None  → 使用 config.py 中的 DISCOVERY_ENABLED")
    print()
    print("推荐做法：")
    print("  1. 在 config.py 中设置默认值（根据项目阶段调整）")
    print("  2. 特殊情况下在调用时覆盖（如快速测试）")
    print()

if __name__ == "__main__":
    main()