import os
from ansys.mechanical.core import App

# 1. 创建并启动 Embedded Mechanical 应用
# version: 对应的版本号，如 242 (2024 R2), 251 (2025 R1)
app = App(version=251)  # 请根据你的实际安装版本修改
app.start()

# 2. 定义一个用于 Material.xml 导出的路径
xml_export_path = r"D:\my_exported_abs_material.xml"

# --- 重点: 使用 App 对象的方法导出材料 ---
# 请查阅官方文档确认新版导出材料的API
app.export_materials(xml_export_path)
print(f"正在导出材料至: {xml_export_path}")

# 3. 验证导出是否成功
if os.path.exists(xml_export_path):
    print(f"✅ 导出成功! 文件保存在: {xml_export_path}")
    file_size = os.path.getsize(xml_export_path)
    print(f"文件大小: {file_size} 字节")
else:
    print("导出过程中出现问题，未生成文件。")

# 4. 关闭 Mechanical 应用
app.exit()