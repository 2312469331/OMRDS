"""
快速测试 Discovery 体积计算功能
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from discovery.simulator import init_pool, shutdown_pool, run_batch_volume_calculation

def test_discovery_only():
    """仅测试 Discovery 体积计算"""
    print("=== 测试 Discovery 体积计算 ===")
    
    # 准备测试文件
    test_step_path = r"F:\code\solid\biye\OMRDS\model\drawer_stiffened7加强筋修复bug测试.stp"
    
    if not os.path.exists(test_step_path):
        print(f"✗ 测试文件不存在: {test_step_path}")
        return
    
    print(f"测试文件: {test_step_path}")
    
    # 初始化池（2个实例）
    print("\n初始化 Discovery 池（2个实例）...")
    init_pool(n_workers=2)
    
    try:
        # 运行体积计算
        print("\n开始体积计算...")
        results = run_batch_volume_calculation([test_step_path, test_step_path])
        
        print("\n=== 计算结果 ===")
        for i, result in enumerate(results):
            print(f"\n任务 {i+1}:")
            print(f"  文件: {result['step_path']}")
            if result.get("success"):
                print(f"  状态: ✓ 成功")
                print(f"  体积: {result['volume_mm3']:.2f} mm³")
            else:
                print(f"  状态: ✗ 失败")
                print(f"  错误: {result.get('error', '未知错误')}")
        
        # 验证结果
        success_count = sum(1 for r in results if r.get("success"))
        print(f"\n总计: {len(results)} 个任务，成功 {success_count} 个")
        
        if success_count == len(results):
            print("\n✓ 所有任务都成功完成！")
        else:
            print(f"\n✗ 有 {len(results) - success_count} 个任务失败")
        
    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # 关闭池
        print("\n关闭 Discovery 池...")
        shutdown_pool()
        print("测试完成！")

if __name__ == "__main__":
    test_discovery_only()