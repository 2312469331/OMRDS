import time
from ansys.mechanical.core import launch_mechanical
import json

from ansys.mechanical.core import connect_to_mechanical
# 启动 Mechanical（适配你的 ANSYS 251）
# 秒连！！！
mechanical = launch_mechanical(
    ip="127.0.0.1",
    batch=False,
    transport_mode="insecure"
)

# ==============================================
# 👇 100% 严格按照你给的 API 风格写的！一模一样！
# ==============================================
# ===================== 远程执行完整脚本 =====================
output = mechanical.run_python_script("""
import json

def run_full_analysis():
    try:
        #region Toolbar Action
        DataModel.Project.New()
        #endregion
        # ===================== 几何导入 =====================
        geometry_import_group = Model.GeometryImportGroup
        geometry_import = geometry_import_group.AddGeometryImport()
        geometry_import_format = Ansys.Mechanical.DataModel.Enums.GeometryImportPreference.Format.Automatic
        geometry_import_preferences = Ansys.ACT.Mechanical.Utilities.GeometryImportPreferences()
        geometry_import_preferences.ProcessNamedSelections = True
        geometry_import_preferences.NamedSelectionKey = "Color"
        geometry_import.Import(r"F:\\code\\solid\\biye\\OMRDS\\model\\drawer_basedback4.stp", geometry_import_format, geometry_import_preferences)

        # ===================== 材料导入 =====================
        xml_path = r"C:\\Users\\Administrator\\Desktop\\22ABS.xml"
        materials_container = ExtAPI.DataModel.Project.Model.Materials
        materials_container.Import(xml_path)
        ExtAPI.DataModel.Project.Model.RefreshMaterials()

        target_material = None
        for mat in materials_container.Children:
            if mat.Name == "Plastic, ABS":
                target_material = mat
                break
        if target_material is None:
            raise Exception("材料 Plastic, ABS 未找到")

        # ===================== 分配材料 =====================
        model = ExtAPI.DataModel.Project.Model
        if not model.Geometry.Children:
            raise Exception("无几何实体")
        
        part_name = model.Geometry.Children[0].Name
        objs = DataModel.GetObjectsByName(part_name)
        if not objs:
            raise Exception("未找到几何体")
        
        target_part = objs[0]  # Part 对象
        bodies = target_part.GetChildren(DataModelObjectCategory.Body, False)  # 获取该 Part 下的所有 Body

        with Transaction(True):
            target_part.Material = target_material.Name   # Part 设置材料名称
            for body in bodies:
                body.NonlinearEffects = True              # 每个 Body 单独开启非线性效应

        # ===================== 网格 =====================
        mesh = Model.Mesh
        mesh.ElementSize = Quantity(0.004, "m")

        # ===================== 静力分析 =====================
        analysis = Model.AddStaticStructuralAnalysis()
        analysis_settings = analysis.AnalysisSettings
        step_index_list = [1]
        with Transaction():
            for step_index in step_index_list:
                analysis_settings.SetStoreResultsAt(step_index, TimePointsOptions.LastTimePoints)
        analysis_settings.LargeDeflection = True
        ns_dict = {ns.Name: ns for ns in Model.NamedSelections.Children}
        bottom_ns = ns_dict.get("Color:255.102.0")
        edge_ns   = ns_dict.get("Color:204.51.204")
        handle_ns = ns_dict.get("Color:66.25.66")

        # 载荷
        if handle_ns:
            force_handle = analysis.AddForce()
            force_handle.Name = "HandleForce"
            force_handle.Location = handle_ns
            force_handle.DefineBy = LoadDefineBy.Components
            force_handle.YComponent.Output.DiscreteValues = [Quantity(-50, "N")]
        if bottom_ns:
            force_bottom = analysis.AddForce()
            force_bottom.Name = "BottomPressure"
            force_bottom.Location = bottom_ns
            force_bottom.DefineBy = LoadDefineBy.Components
            force_bottom.ZComponent.Output.DiscreteValues = [Quantity(300, "N")]
        if edge_ns:
            fixed_support = analysis.AddFixedSupport()
            fixed_support.Name = "EdgeSupport"
            fixed_support.Location = edge_ns
        earth_gravity = analysis.AddEarthGravity()
        earth_gravity.Direction = GravityOrientationType.PositiveZAxis
        # ===================== 结果项 =====================
        solution = analysis.Solution
        total_deformation = solution.AddTotalDeformation()
        equivalent_strain = solution.AddEquivalentElasticStrainRST()
        equivalent_stress = solution.AddEquivalentStress()

        # ===================== 求解 =====================
        # solution.Solve(True)

        # ===================== 提取结果 =====================
        # total_mass = 0.0
        # density = 1050.0
        # for part in model.Geometry.Children:
        #     bodies = part.GetChildren(DataModelObjectCategory.Body, True)
        #     for body in bodies:
        #         vol = body.Volume.Value
        #         total_mass += vol * density

        # max_deform_q = total_deformation.Maximum   # 这是一个 Quantity 对象
        # max_stress_q = equivalent_stress.Maximum
        # max_strain_q = equivalent_strain.Maximum

        # return json.dumps({
        #     "success": True,
        #     "mass_kg": round(total_mass, 4),
        #     "max_deform": {
        #         "value": round(max_deform_q.Value, 6),
        #         "unit": str(max_deform_q.Unit)
        #     },
        #     "max_stress": {
        #         "value": round(max_stress_q.Value, 2),
        #         "unit": str(max_stress_q.Unit)
        #     },
        #     "max_strain": {
        #         "value": round(max_strain_q.Value, 8),
        #         "unit": str(max_strain_q.Unit)
        #     }
        # })
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        })

# 必须调用一次函数
run_full_analysis()
""")
while (1):
    time.sleep(1)
# data = json.loads(output)

# if data["success"]:
#     print("Mass (kg):", data["mass_kg"])
#     print("Max deformation:", data["max_deform"]["value"], data["max_deform"]["unit"])
#     print("Max stress:", data["max_stress"]["value"], data["max_stress"]["unit"])
#     print("Max strain:", data["max_strain"]["value"], data["max_strain"]["unit"])
# else:
#     print("Failed:", data["error"])