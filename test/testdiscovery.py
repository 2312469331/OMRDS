import os
import json
import sys
from ansys.geometry.core import launch_modeler_with_discovery

def run_volume_calculation(step_file_path: str = None) -> float:
    """
    启动 Discovery，执行内嵌脚本（脚本内已包含打开 STEP、颜色识别、体积提取），
    通过 `result` 字典返回容积值。

    注意：脚本内的 STEP 路径目前是硬编码的。如果需要灵活传入，
         建议使用 script_args 传递路径（本例暂未实现）。
    """
    # --- 1. 准备 Discovery 内嵌脚本 ---
    # 注意：这里直接复用了您提供的完整 Discovery 脚本（包含 File.Open、颜色识别、体积提取）
    # 但是最后改为使用 result 字典返回体积，而不是 print。
    discovery_code = """
# 重置项目
File.ResetProject()

# 打开文档 (请根据实际路径修改，或通过 script_args 传入)
File.Open(r"F:\\code\\solid\\biye\\OMRDS\\model\\drawer_stiffened7加强筋修复bug测试.stp")

# 定义目标颜色
SEAL_RGB = (246, 160, 104)   # 封口面
BOTTOM_RGB = (255, 102, 0)   # 底面

seal_face = None
bottom_face = None

root = GetRootPart()
if root is None:
    raise Exception("未获取到根部件，请确保STEP文件已正确打开。")

face_list = []
for body in root.GetAllBodies():
    for face in body.Faces:
        if hasattr(face, 'GetColor'):
            color = face.GetColor(None)
            if color is not None:
                rgb = (color.R, color.G, color.B)
                print("面 {}: RGB({}, {}, {})".format(face, color.R, color.G, color.B))
                face_list.append(face)
                if rgb == SEAL_RGB:
                    seal_face = face
                elif rgb == BOTTOM_RGB:
                    bottom_face = face
        else:
            try:
                color = face.Parent.GetColor(None)
                if color is not None:
                    rgb = (color.R, color.G, color.B)
                    print("面 {} (父体颜色): RGB({}, {}, {})".format(face, color.R, color.G, color.B))
                    face_list.append(face)
                    if rgb == SEAL_RGB:
                        seal_face = face
                    elif rgb == BOTTOM_RGB:
                        bottom_face = face
            except:
                pass
    if seal_face and bottom_face:
        break

if face_list:
    sel = Selection.Create(face_list)
    sel.SetActive()
    print("已选中 {} 个有颜色的面。".format(len(face_list)))
else:
    print("没有找到有颜色的面。")

# 体积提取
if seal_face is None or bottom_face is None:
    raise Exception("错误：未找到封口面或底面，请检查颜色RGB值是否正确。")

# 将 DesignFace 转换为 ISelection
selection = Selection.Create([seal_face])          # 封口面作为第一个参数
secondarySelection = Selection.Create([bottom_face]) # 底面作为第二个参数

options = VolumeExtractOptions()
options.SeedPoint = bottom_face.EvalProportion(0.499961270959474, 0.499932698055412)
result_extract = VolumeExtract.Create(selection, secondarySelection, options)

if result_extract.Success and result_extract.CreatedVolumes:
    vol = result_extract.CreatedVolumes[0]
    volume_m3 = vol.Shape.Volume
    volume_mm3 = volume_m3 * 1e9
    print("容积提取成功！")
    print("容积 = {:.2f} 立方毫米".format(volume_mm3))
    # 高亮提取出的体
    Selection.Clear()
    Selection.Create([vol]).SetActive()
else:
    raise Exception("容积提取失败，请检查封口面和底面是否构成封闭腔体。")

# ========== 关键修改：将结果存入 result 字典，供外部捕获 ==========
result = {"volume_mm3": volume_mm3}
"""

    # 将 Discovery 脚本写入临时文件
    script_dir = os.path.dirname(step_file_path) if step_file_path else os.getcwd()
    script_path = os.path.join(script_dir, "_temp_volume_script.py")
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(discovery_code)

    modeler = None
    volume_mm3 = None
    try:
        # 2. 启动 Discovery（隐藏窗口）
        modeler = launch_modeler_with_discovery(transport_mode="insecure")

        # 3. 直接运行脚本（脚本内已包含打开模型的所有逻辑）
        output_dict, _ = modeler.run_discovery_script_file(script_path)
        # 4. 从返回的字典中提取容积
        volume_mm3 = float(output_dict["volume_mm3"])
        print(f"外部捕获：容积 = {volume_mm3:.2f} 立方毫米")
        return volume_mm3

    except Exception as e:
        print(f"运行失败: {e}")
        raise
    finally:
        # 5. 清理
        if modeler:
            modeler.close()
        if os.path.exists(script_path):
            os.remove(script_path)

if __name__ == "__main__":
    # 注意：脚本内的 STEP 路径目前是硬编码的。若需动态传入，请修改 discovery_code 中的 File.Open 路径。
    volume = run_volume_calculation()
    print(f"最终容积: {volume} mm³")