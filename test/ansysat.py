# SCRIPT 1: start_ansys_server.py
# 作用：启动 ANSYS，显示端口号，然后一直等着你来连
from ansys.mechanical.core import launch_mechanical

# 启动 ANSYS，显示界面，不自动关闭，打印端口
mechanical = launch_mechanical(
    batch=False,
    port=10002,
    cleanup_on_exit=False,
    transport_mode="insecure"
)

# ======================
# 正确获取端口（修复版）
# ======================
print("=" * 60)
print("✅ ANSYS 启动成功！保持窗口打开！")
print("IP   : 127.0.0.1")
print(f"端口 : {mechanical._port}")  # 👈 修复这里！
print("=" * 60)


# 保持程序运行（不要关！）
input("按回车关闭服务...")