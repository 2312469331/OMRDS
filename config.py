# config.py
import os
import winreg
from pathlib import Path


def get_nx_journal_path(default_path="F:/RUANJIAN/Siemens/NX2306/NXBIN/run_journal.exe"):
    env_path = os.environ.get("NX_JOURNAL_PATH")
    if env_path and os.path.exists(env_path):
        return env_path
    
    try:
        reg_paths = [
            r"SOFTWARE\Siemens\NX 2306",
            r"SOFTWARE\Wow6432Node\Siemens\NX 2306"
        ]
        
        for reg_path in reg_paths:
            try:
                key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path)
                try:
                    install_dir, _ = winreg.QueryValueEx(key, "INSTALLDIR")
                    if install_dir:
                        journal_path = os.path.join(install_dir, "NXBIN", "run_journal.exe")
                        if os.path.exists(journal_path):
                            winreg.CloseKey(key)
                            return journal_path
                except FileNotFoundError:
                    try:
                        install_dir, _ = winreg.QueryValueEx(key, "")
                        if install_dir:
                            journal_path = os.path.join(install_dir, "NXBIN", "run_journal.exe")
                            if os.path.exists(journal_path):
                                winreg.CloseKey(key)
                                return journal_path
                    except FileNotFoundError:
                        pass
                winreg.CloseKey(key)
            except FileNotFoundError:
                continue
    except Exception:
        pass
    
    return default_path


# ========== 设计变量定义 ==========
# 格式：变量名 -> (最小值, 最大值, 单位)
# DESIGN_VARS = {
#     "前面厚度":          (1.0,  7.0, "mm"),
#     "加强筋椭圆区域大半径": (50.0, 180.0, "mm"),
#     "加强筋椭圆区域小半径": (50.0, 130.0, "mm"),
#     "壁厚":             (1.0,  5.0, "mm"),
#     "底部加强筋高度":     (1.0,  4.0, "mm"),
#     "底部横向加强筋宽度":  (2.0,  6.0, "mm"),
#     "底部横向加强筋间隔":  (12.0, 18.0, "mm"),
#     "底部纵向加强筋宽度":  (1.0,  6.0, "mm"),
#     "底部纵向加强筋间隔":  (12.0, 18.0, "mm"),
#     "底面厚度":          (1.0,  5.0, "mm"),
#     "拔模角度":          (1.0,  5.0, "deg"),
#     "背面厚度":          (1.0,  5.0, "mm"),
# }
DESIGN_VARS = {
    "前面厚度":          (1.5,  7.0, "mm"),
    "加强筋椭圆区域大半径": (50.0, 165.0, "mm"),
    "加强筋椭圆区域小半径": (50.0, 130.0, "mm"),
    "壁厚":             (1.5,  5.0, "mm"),
    "底部加强筋高度":     (1.0,  4.0, "mm"),
    "底部横向加强筋宽度":  (2.0,  30.0, "mm"),
    "底部横向加强筋空隙":  (4.0, 30.0, "mm"),
    "底部纵向加强筋宽度":  (2.0, 30.0, "mm"),
    "底部纵向加强筋空隙":  (4.0, 30.0, "mm"),
    "底面厚度":          (1.5,  5.0, "mm"),
    "拔模角度":          (1.0,  5.0, "deg"),
    "背面厚度":          (1.5,  5.0, "mm"),
}
FAILED_CACHE_FILE = os.path.join(os.path.dirname(__file__), "data/simulation_failed.csv")
# config.py

# ... 已有配置 ...

# Mechanical 图形界面模式：True = 隐藏界面（后台模式），False = 显示界面（默认）
MECHANICAL_BATCH_MODE = False
# ========== ANSYS Mechanical 配置 ==========
# 方式二：使用版本号（需配置PyPIM），推荐用exe路径
ANSYS_VERSION = "251"          # 如果使用exe路径，此参数可能不被使用
MECHANICAL_WORKERS = 4         # 并行实例数（受许可证限制）
# ========== 路径配置 ==========
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
STEP_DIR = DATA_DIR / "step_files"
LOG_DIR = BASE_DIR / "logs"
TEMPLATE_DIR = BASE_DIR / "templates"

for d in [DATA_DIR, STEP_DIR, LOG_DIR, TEMPLATE_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# NX 导出根目录（实际使用时可能与STEP_DIR相同）
NX_EXPORT_ROOT = str(STEP_DIR)

# NX模板部件路径
NX_TEMPLATE_PATH = BASE_DIR / "data" / "drawer_stiffened7加强筋修复bug.prt"
# Mechanical 可执行文件路径
ANSYS_EXE_PATH = r"F:\RUANJIAN\ANSYS Inc\v251\aisol\bin\winx64\AnsysWBU.exe"
# 材料文件路径
MATERIAL_XML_PATH = BASE_DIR / "material" / "ABS.xml"



# 结果CSV
RESULT_CSV = DATA_DIR / "results.csv"
DESIGN_POINTS_CSV = DATA_DIR / "design_points.csv"

# ========== NX Socket 服务配置 ==========
NX_HOST = "localhost"
NX_PORT = 9999  # 默认端口（手动启动，持续运行）

# 多NX服务配置（用于并行处理）
NX_TOTAL_WORKERS = 4  # 总NX服务数量（包括固定端口9999）
NX_START_PORT = 9999  # 起始端口
NX_MAX_RETRIES = 3  # 每个端口最大重试次数

# NX服务启动配置
NX_JOURNAL_PATH = get_nx_journal_path()
NX_SERVICE_SCRIPT = "nx_service.py"  # 相对于nx_integration目录



# ========== 采样与加点设置 ==========
DOE_SAMPLES = 100              # 初始DOE样本数
ADAPTIVE_POINTS_PER_ITER = 10  # 每轮加点数量
ADAPTIVE_MAX_ITER = 5          # 最大加点轮数
LHS_SEED = 42

# ========== 选点策略配置 ==========
# 可选值：
#   'dhv'   - 当前的超体积增量法 (dHV)
#   'ehvi'  - 期望超体积增量法 (EHVI)，考虑预测不确定性
INFILL_STRATEGY = 'dhv'  # 当前使用 dHV

# ========== 优化器配置 ==========
STRESS_LIMIT_MULTIPLIER = 1.0  # 应力约束上限系数，用于诊断日志显示

# ========== 日志配置 ==========
LOG_LEVEL = "INFO"
LOG_FILE = LOG_DIR / "main.log"