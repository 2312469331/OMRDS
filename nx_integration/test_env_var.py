# nx_integration/test_env_var.py
# 测试通过环境变量传递参数
import sys
import os

print("=" * 50)
print("测试环境变量传递")
print("=" * 50)

print(f"Python版本: {sys.version}")
print(f"当前工作目录: {os.getcwd()}")
print(f"脚本路径: {__file__}")

print(f"\n命令行参数数量: {len(sys.argv)}")
print(f"命令行参数列表: {sys.argv}")

# 检查环境变量
nx_port = os.environ.get("NX_PORT", "9999")
print(f"\n环境变量 NX_PORT: {nx_port}")

try:
    port = int(nx_port)
    print(f"✅ 端口参数解析成功: {port}")
except ValueError:
    print(f"❌ 端口参数解析失败: {nx_port} 不是有效的整数")

print("\n" + "=" * 50)
print("测试完成")
print("=" * 50)

# 保持窗口打开
input("按回车键退出...")