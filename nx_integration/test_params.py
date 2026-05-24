# nx_integration/test_params.py
# 测试 run_journal 是否能正确传递参数给 Python 脚本
import sys
import os

print("=" * 50)
print("测试参数传递")
print("=" * 50)

print(f"Python版本: {sys.version}")
print(f"当前工作目录: {os.getcwd()}")
print(f"脚本路径: {__file__}")

print(f"\n命令行参数数量: {len(sys.argv)}")
print(f"命令行参数列表: {sys.argv}")

if len(sys.argv) > 1:
    print(f"\n接收到的参数:")
    for i, arg in enumerate(sys.argv):
        print(f"  参数 {i}: {arg}")
else:
    print(f"\n未接收到参数")

# 测试端口参数
if len(sys.argv) > 1:
    try:
        port = int(sys.argv[1])
        print(f"\n✅ 端口参数解析成功: {port}")
    except ValueError:
        print(f"\n❌ 端口参数解析失败: {sys.argv[1]} 不是有效的整数")
else:
    print(f"\n⚠️ 未提供端口参数")

print("\n" + "=" * 50)
print("测试完成")
print("=" * 50)

# 保持窗口打开（如果是 run_journal 启动）
input("按回车键退出...")