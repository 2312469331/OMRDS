# mechanical/simulator.py
import json
import pandas as pd
import os
import threading
from ansys.mechanical.core import LocalMechanicalPool,launch_mechanical
from config import ANSYS_EXE_PATH, MECHANICAL_WORKERS, DESIGN_VARS, MATERIAL_XML_PATH, DISCOVERY_ENABLED, TIMING_ENABLED
from utils.logger import setup_logger
import time
if TIMING_ENABLED:
    from utils.timer import timer_manager
logger = setup_logger("mechanical")
from config import FAILED_CACHE_FILE, MECHANICAL_BATCH_MODE
# ---------- 脚本模板 ----------
SCRIPT_TEMPLATE = """
import json

def run_full_analysis():
    try:
        DataModel.Project.New()
        
        geometry_import_group = Model.GeometryImportGroup
        geometry_import = geometry_import_group.AddGeometryImport()
        geometry_import_format = Ansys.Mechanical.DataModel.Enums.GeometryImportPreference.Format.Automatic
        geometry_import_preferences = Ansys.ACT.Mechanical.Utilities.GeometryImportPreferences()
        geometry_import_preferences.ProcessNamedSelections = True
        geometry_import_preferences.NamedSelectionKey = "Color"
        geometry_import.Import(r"__STEP_PATH__", geometry_import_format, geometry_import_preferences)

        xml_path = r"__MATERIAL_PATH__"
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
                body.NonlinearEffects = False         # 每个 Body 单独开启非线性效应

        mesh = Model.Mesh
        mesh.ElementSize = Quantity(0.004, "m")

        analysis = Model.AddStaticStructuralAnalysis()
        analysis_settings = analysis.AnalysisSettings

        step_index_list = [1]
        with Transaction():
            for step_index in step_index_list:
                analysis_settings.SetStoreResultsAt(step_index, TimePointsOptions.LastTimePoints)
        analysis_settings.LargeDeflection = False
        ns_dict = {ns.Name: ns for ns in Model.NamedSelections.Children}
        bottom_ns = ns_dict.get("Color:255.102.0")
        edge_ns   = ns_dict.get("Color:204.51.204")
        handle_ns = ns_dict.get("Color:66.25.66")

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
        solution = analysis.Solution
        total_deformation = solution.AddTotalDeformation()
        equivalent_strain = solution.AddEquivalentElasticStrainRST()
        equivalent_stress = solution.AddEquivalentStress()
        solution.Solve(True)

        total_mass = target_part.Mass.Value

        max_deform_q = total_deformation.Maximum
        max_stress_q = equivalent_stress.Maximum
        max_strain_q = equivalent_strain.Maximum

        # 有效性检查：如果变形、应力、应变都为零，视为无效
        if max_deform_q.Value < 1e-12 and max_stress_q.Value < 1e-12 and max_strain_q.Value < 1e-12:
            raise Exception("仿真结果无效：变形、应力、应变均为零")

        return json.dumps({
            "success": True,
            "mass_kg": round(total_mass, 4),
            "max_deform": {
                "value": round(max_deform_q.Value, 6),
                "unit": str(max_deform_q.Unit)
            },
            "max_stress": {
                "value": round(max_stress_q.Value, 2),
                "unit": str(max_stress_q.Unit)
            },
            "max_strain": {
                "value": round(max_strain_q.Value, 8),
                "unit": str(max_strain_q.Unit)
            }
        })
    except Exception as e:
        try:
            DataModel.Project.Close()
        except:
            pass
        return json.dumps({
            "success": False,
            "error": str(e)
        })

# 直接调用函数，返回值即为脚本输出
run_full_analysis()
"""

# ---------- 缓存文件 ----------
CACHE_FILE = os.path.join(os.path.dirname(__file__), "simulation_cache.csv")
_cache_lock = threading.Lock()

REQUIRED_RESPONSE_KEYS = [
    'mass_kg', 'max_deform_value', 'max_deform_unit',
    'max_stress_value', 'max_stress_unit', 'max_strain_value', 'max_strain_unit'
]

def _load_cache():
    """加载缓存，只保留 success=True 且包含必要仿真值的记录，键为小写路径"""
    cache = {}
    if os.path.exists(CACHE_FILE):
        try:
            df = pd.read_csv(CACHE_FILE)
            # 必须包含 step_path 和 mass_kg
            if 'step_path' not in df.columns or 'mass_kg' not in df.columns:
                logger.warning("缓存文件列名错误，全部忽略")
                return cache
            if 'success' not in df.columns:
                df['success'] = True
            for _, row in df.iterrows():
                if row.get('success', True) and pd.notna(row.get('mass_kg')):
                    key = str(row['step_path']).lower()
                    cache[key] = row.to_dict()
        except Exception as e:
            logger.warning(f"加载缓存失败: {e}")
    return cache
def _load_failed_cache():
    """返回已知失败路径的集合（小写）"""
    failed = set()
    if os.path.exists(FAILED_CACHE_FILE):
        try:
            df = pd.read_csv(FAILED_CACHE_FILE)
            if 'step_path' in df.columns:
                for _, row in df.iterrows():
                    failed.add(str(row['step_path']).lower())
        except Exception as e:
            logger.warning(f"加载失败缓存失败: {e}")
    return failed

def _append_to_failed_cache(step_path, error_msg):
    """线程安全追加失败记录"""
    with _cache_lock:
        record = {
            'step_path': step_path,
            'error': error_msg,
            'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
        }
        df_new = pd.DataFrame([record])
        if not os.path.exists(FAILED_CACHE_FILE) or os.path.getsize(FAILED_CACHE_FILE) == 0:
            df_new.to_csv(FAILED_CACHE_FILE, index=False)
        else:
            df_new.to_csv(FAILED_CACHE_FILE, mode='a', index=False, header=False)
# mechanical/simulator.py 中 _append_to_cache 函数修正版
def _append_to_cache(result_dict):
    """线程安全写入，固定列顺序，自动处理表头缺失"""
    with _cache_lock:
        design_keys = list(DESIGN_VARS.keys())
        ordered_keys = design_keys + [
            'step_path', 'mass_kg',
            'max_deform_value', 'max_deform_unit',
            'max_stress_value', 'max_stress_unit',
            'max_strain_value', 'max_strain_unit',
            'success'
        ]
        ordered_dict = {k: result_dict.get(k, None) for k in ordered_keys}
        df_new = pd.DataFrame([ordered_dict], columns=ordered_keys)

        # 🔧 关键修复：文件不存在或为空时，写入表头；否则追加不带表头
        if not os.path.exists(CACHE_FILE) or os.path.getsize(CACHE_FILE) == 0:
            df_new.to_csv(CACHE_FILE, index=False)
        else:
            df_new.to_csv(CACHE_FILE, mode='a', index=False, header=False)

# ---------- 池管理 ----------
_pool = None
_pool_size = 0
_single_mech = None   # 单实例模式下保存的 Mechanical 对象
def init_pool(n_workers=None):
    global _pool, _pool_size, _single_mech
    worker_num = n_workers or MECHANICAL_WORKERS

    # 如果已有池且数量相同，直接返回
    if _pool is not None and _pool_size == worker_num:
        return
    if _single_mech is not None and _pool_size == 1:
        return
    # 关闭旧的实例或池
    shutdown_pool()

    if worker_num == 1:
        # 单实例模式：直接用 launch_mechanical 启动一个 GUI 实例
        logger.info("启动单个 Mechanical 实例（GUI 模式）...")
        _single_mech = launch_mechanical(
            exec_file=ANSYS_EXE_PATH,
            batch=False,               # 必须 GUI 模式，否则脚本无输出
            cleanup_on_exit=False,
            transport_mode="insecure"
        )
        _pool = None
        _pool_size = 1
        logger.info("单 Mechanical 实例启动成功")
    else:
        # 多实例模式：使用 LocalMechanicalPool
        _pool = LocalMechanicalPool(
            worker_num,
            exec_file=ANSYS_EXE_PATH,
            restart_failed=True,
            transport_mode="insecure",
            batch=MECHANICAL_BATCH_MODE
        )
        _pool_size = worker_num
        logger.info(f"Mechanical 池初始化完成，{worker_num} 个实例")
def shutdown_pool():
    global _pool, _pool_size, _single_mech
    if _single_mech is not None:
        try:
            _single_mech.exit()
        except:
            pass
        _single_mech = None
        _pool_size = 0
        logger.info("单 Mechanical 实例已关闭")
    if _pool is not None:
        _pool.exit()
        _pool = None
        _pool_size = 0
        logger.info("Mechanical 池已关闭")
# ---------- 单任务执行 ----------
def _run_analysis(mechanical, step_path, params_dict):
    task_start = time.time()           # 记录开始时间
    """执行一次仿真，失败则记录并返回失败结果"""
    design_keys = list(DESIGN_VARS.keys())
    step_path_abs = os.path.abspath(step_path).replace("\\", "\\\\")
    material_path_abs = os.path.abspath(str(MATERIAL_XML_PATH)).replace("\\", "\\\\")
    script = SCRIPT_TEMPLATE.replace("__STEP_PATH__", step_path_abs).replace("__MATERIAL_PATH__", material_path_abs)
    mechanical.clear()
    try:
        output = mechanical.run_python_script(script)
        data = json.loads(output)
        if data.get("success"):
            # 全零检查
            deform = data["max_deform"]["value"]
            stress = data["max_stress"]["value"]
            strain = data["max_strain"]["value"]
            if deform < 1e-12 and stress < 1e-12 and strain < 1e-12:
                raise ValueError("无效结果：变形/应力/应变均为0")
            # 成功
            result = {}
            for key in design_keys:
                result[key] = params_dict.get(key)
            result.update({
                "step_path": step_path,
                "mass_kg": data["mass_kg"],
                "max_deform_value": data["max_deform"]["value"],
                "max_deform_unit": data["max_deform"]["unit"],
                "max_stress_value": data["max_stress"]["value"],
                "max_stress_unit": data["max_stress"]["unit"],
                "max_strain_value": data["max_strain"]["value"],
                "max_strain_unit": data["max_strain"]["unit"],
                "success": True
            })
            _append_to_cache(result)
            logger.info(f"仿真成功: {step_path}，耗时 {time.time() - task_start:.1f}s")
            return result
        else:
            error_msg = data.get("error", "未知错误")
            logger.error(f"仿真失败: {step_path} - {error_msg}，耗时 {time.time() - task_start:.1f}s")
            _append_to_failed_cache(step_path, error_msg)
            fail = {k: params_dict.get(k) for k in design_keys}
            fail.update({"step_path": step_path, "success": False, "error": error_msg})
            return fail
    except Exception as e:
        # 直接捕获并返回错误，不进行重试
        error_str = str(e)
        logger.error(f"执行异常: {step_path} - {e}，耗时 {time.time() - task_start:.1f}s")
        
        # 区分GRPC连接错误和其他错误
        # GRPC连接错误不要添加到失败缓存中，因为它们是临时的
        if not ("StatusCode.UNAVAILABLE" in error_str or "Connection reset" in error_str or "forcibly closed by the remote host" in error_str):
            # 非GRPC错误（可能是仿真错误）才添加到失败缓存
            _append_to_failed_cache(step_path, str(e))
        
        fail = {k: params_dict.get(k) for k in design_keys}
        fail.update({"step_path": step_path, "success": False, "error": str(e)})
        return fail

# ---------- 批量仿真入口 ----------
def run_batch_simulation(step_paths, params_list, n_workers=None, timeout=None, enable_discovery=None, discovery_hidden=None):
    """
    批量执行仿真
    
    Args:
        step_paths: STEP 文件路径列表
        params_list: 参数列表
        n_workers: 并行工作数
        timeout: 超时时间
        enable_discovery: 是否启用 Discovery 体积计算
                          None: 使用 config.py 中的 DISCOVERY_ENABLED
                          True: 强制启用
                          False: 强制禁用
        discovery_hidden: Discovery 窗口显示模式
                          None: 使用 config.py 中的 DISCOVERY_HIDDEN
                          False: 显示窗口
                          True: 隐藏窗口后台运行
    """
    cache = _load_cache()
    completed_steps = set(cache.keys())
    failed_steps = _load_failed_cache()

    new_step_paths, new_params = [], []
    for step, params in zip(step_paths, params_list):
        norm_step = step.lower()
        if norm_step in completed_steps:
            continue
        if norm_step in failed_steps:
            continue
        new_step_paths.append(step)
        new_params.append(params)

    logger.info(f"总任务: {len(step_paths)}，已完成: {len(completed_steps)}，"
                f"已知失败(跳过): {len(failed_steps)}，待执行: {len(new_step_paths)}")

    if new_step_paths:
        if TIMING_ENABLED:
            timer_manager.record("run_batch_simulation_start", 0, extra_info=f"total={len(step_paths)}, new={len(new_step_paths)}")
        
        # 确保实例已初始化
        if _single_mech is None and _pool is None:
            init_pool(n_workers)
        elif n_workers is not None and n_workers != _pool_size and _single_mech is None:
            init_pool(n_workers)

        # 根据当前模式执行任务
        if _single_mech is not None:
            # ---------- 单实例串行模式 ----------
            logger.info("使用单实例顺序执行仿真...")
            total_new = len(new_step_paths)
            start_time = time.time()
            for i, (step, params) in enumerate(zip(new_step_paths, new_params), 1):
                logger.info(f"任务 {i}/{total_new} 开始: {step}")
                task_start = time.time()
                res = _run_analysis(_single_mech, step, params)
                task_end = time.time()
                elapsed = task_end - task_start
                if res.get("success"):
                    cache[step.lower()] = res
                    logger.info(f"任务 {i}/{total_new} 成功，耗时 {elapsed:.1f}s")
                else:
                    logger.warning(f"任务 {i}/{total_new} 失败，耗时 {elapsed:.1f}s")
                avg_time = (time.time() - start_time) / i
                eta = avg_time * (total_new - i)
                logger.info(f"平均每任务 {avg_time:.1f}s，预计剩余 {eta:.1f}s")
            total_time = time.time() - start_time
            logger.info(f"单实例仿真全部完成，总耗时 {total_time:.1f}s")
        elif _pool is not None:
            # ---------- 多实例并行模式 ----------
            inputs = list(zip(new_step_paths, new_params))
            logger.info(f"开始并行仿真，共 {len(inputs)} 个任务...")
            start_time = time.time()
            new_results = _pool.map(_run_analysis, inputs, progress_bar=True, wait=True)
            end_time = time.time()
            total_time = end_time - start_time
            success_count = sum(1 for r in new_results if r.get("success"))
            fail_count = len(new_results) - success_count
            logger.info(f"并行仿真完成，总耗时 {total_time:.1f}s，成功 {success_count} 个，失败 {fail_count} 个")
            if len(new_results) > 0:
                avg_time = total_time / len(new_results)
                logger.info(f"平均每任务耗时 {avg_time:.1f}s (并行度 {_pool_size})")
            
            # 区分失败类型：仿真失败 vs GRPC通信失败
            grpc_failure_inputs = []  # GRPC通信失败需要重试
            
            for i, res in enumerate(new_results):
                if res.get("success"):
                    # 成功的任务
                    cache[res["step_path"].lower()] = res
                else:
                    # 检查失败类型
                    error_msg = res.get("error", "")
                    if ("StatusCode.UNAVAILABLE" in error_msg or 
                        "Connection reset" in error_msg or 
                        "forcibly closed by the remote host" in error_msg or
                        "grpc" in error_msg.lower()):
                        # GRPC通信失败，需要重新执行
                        grpc_failure_inputs.append(inputs[i])
                        logger.warning(f"检测到GRPC通信失败，将重新执行: {res.get('step_path', 'Unknown')}")
                    else:
                        # 仿真失败，不需要重试，但仍要记录
                        logger.info(f"仿真失败，不重试: {res.get('step_path', 'Unknown')} - {error_msg}")
            
            # 仅重新执行GRPC通信失败的任务
            if grpc_failure_inputs:
                logger.info(f"检测到 {len(grpc_failure_inputs)} 个GRPC通信失败任务，正在重新执行...")
                retry_start_time = time.time()
                retry_results = _pool.map(_run_analysis, grpc_failure_inputs, progress_bar=True, wait=True)
                retry_end_time = time.time()
                retry_total_time = retry_end_time - retry_start_time
                
                retry_success_count = sum(1 for r in retry_results if r.get("success"))
                retry_fail_count = len(retry_results) - retry_success_count
                logger.info(f"GRPC失败任务重试完成，总耗时 {retry_total_time:.1f}s，成功 {retry_success_count} 个，失败 {retry_fail_count} 个")
                
                # 将重试成功的任务添加到缓存中
                for res in retry_results:
                    if res.get("success"):
                        cache[res["step_path"].lower()] = res
                    else:
                        logger.error(f"重试仍然失败: {res.get('step_path', 'Unknown')}，可能需要手动处理")
        else:
            raise RuntimeError("未能初始化 Mechanical 实例（池或单实例均不可用）")

    # 组装最终结果（保持不变）
    final_results = []
    for step in step_paths:
        key = step.lower()
        if key in cache:
            cached_data = cache[key].copy()
            if all(k in cached_data and pd.notna(cached_data[k]) for k in REQUIRED_RESPONSE_KEYS):
                final_results.append(cached_data)
            else:
                idx = step_paths.index(step)
                err = params_list[idx].copy()
                err.update({"step_path": step, "success": False, "error": "缓存无效"})
                final_results.append(err)
        elif key in failed_steps:
            idx = step_paths.index(step)
            err = params_list[idx].copy()
            err.update({"step_path": step, "success": False, "error": "已知仿真失败，已跳过"})
            final_results.append(err)
        else:
            idx = step_paths.index(step)
            err = params_list[idx].copy()
            err.update({"step_path": step, "success": False, "error": "未完成或仿真失败"})
            final_results.append(err)

    # ========== Discovery 体积计算 ==========
    # 确定是否启用 Discovery：优先使用参数，其次使用配置
    discovery_enabled = enable_discovery if enable_discovery is not None else DISCOVERY_ENABLED
    
    if discovery_enabled and final_results:
        try:
            from discovery.simulator import run_batch_volume_calculation
            
            # 筛选出成功的任务进行体积计算
            successful_steps = [r["step_path"] for r in final_results if r.get("success")]
            
            if successful_steps:
                logger.info(f"开始 Discovery 体积计算，共 {len(successful_steps)} 个文件...")
                volume_results = run_batch_volume_calculation(successful_steps, hidden=discovery_hidden)
                
                # 创建体积结果字典，便于查找
                volume_dict = {r["step_path"]: r.get("volume_mm3") for r in volume_results if r.get("success")}
                
                # 将体积结果添加到最终结果中
                for result in final_results:
                    if result.get("success"):
                        step_path = result["step_path"]
                        if step_path in volume_dict:
                            result["volume_mm3"] = volume_dict[step_path]
                            logger.info(f"体积计算成功: {step_path} = {volume_dict[step_path]:.2f} mm³")
                        else:
                            result["volume_mm3"] = None
                            logger.warning(f"体积计算失败: {step_path}")
                    else:
                        result["volume_mm3"] = None
        except ImportError:
            logger.warning("Discovery 模块未找到，跳过体积计算")
        except Exception as e:
            logger.error(f"Discovery 体积计算出错: {e}")
    else:
        # 如果未启用 Discovery，添加空的体积列
        if discovery_enabled:
            logger.info("Discovery 已启用但没有成功的仿真任务，跳过体积计算")
        else:
            logger.info("Discovery 体积计算已禁用")
        for result in final_results:
            result["volume_mm3"] = None

    if TIMING_ENABLED:
        success_count = sum(1 for r in final_results if r.get("success"))
        timer_manager.record("run_batch_simulation_complete", 0, extra_info=f"total={len(step_paths)}, success={success_count}")

    return pd.DataFrame(final_results)

def simulate_one(mech_instance, step_path, params_dict, retry=2):
    return _run_analysis(mech_instance, step_path, params_dict)