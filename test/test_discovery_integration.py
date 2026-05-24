"""
测试 Discovery 集成到项目中的功能
验证体积计算是否能正确添加到仿真结果中
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mechanical.simulator import run_batch_simulation, init_pool, shutdown_pool
from config import DESIGN_VARS, DISCOVERY_ENABLED

def test_discovery_integration():
    """测试 Discovery 集成"""
    print("=== 测试 Discovery 集成 ===")
    print(f"Discovery 启用状态: {DISCOVERY_ENABLED}")
    
    if not DISCOVERY_ENABLED:
        print("Discovery 未启用，请在 config.py 中设置 DISCOVERY_ENABLED = True")
        return
    
    # 准备测试数据
    test_step_path = r"F:\code\solid\biye\OMRDS\model\drawer_stiffened7加强筋修复bug测试.stp"
    
    # 创建测试参数
    test_params = {}
    for var_name in DESIGN_VARS.keys():
        min_val, max_val, _ = DESIGN_VARS[var_name]
        test_params[var_name] = (min_val + max_val) / 2
    
    print(f"\n测试参数:")
    for k, v in test_params.items():
        print(f"  {k}: {v}")
    
    print(f"\n测试文件: {test_step_path}")
    
    # 初始化池
    print("\n初始化 Mechanical 池...")
    init_pool(n_workers=1)
    
    try:
        # 运行仿真（包括 Discovery 体积计算）
        print("\n开始仿真（包含 Discovery 体积计算）...")
        results_df = run_batch_simulation([test_step_path], [test_params], n_workers=1)
        
        print("\n=== 仿真结果 ===")
        print(f"结果行数: {len(results_df)}")
        print(f"结果列: {list(results_df.columns)}")
        
        # 检查是否包含体积列
        if 'volume_mm3' in results_df.columns:
            print("\n✓ 成功！结果中包含 volume_mm3 列")
            volume = results_df.iloc[0]['volume_mm3']
            if pd.notna(volume):
                print(f"✓ 体积计算成功: {volume:.2f} mm³")
            else:
                print("✗ 体积计算失败（值为 NaN）")
        else:
            print("\n✗ 失败！结果中不包含 volume_mm3 列")
        
        # 打印完整结果
        print("\n完整结果:")
        print(results_df.to_string())
        
    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # 关闭池
        print("\n关闭 Mechanical 池...")
        shutdown_pool()
        print("测试完成！")

if __name__ == "__main__":
    import pandas as pd
    test_discovery_integration()