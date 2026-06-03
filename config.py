# config.py
import os
import winreg
from pathlib import Path

# ========== 基础路径配置 ==========
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
STEP_DIR = DATA_DIR / "step_files"
LOG_DIR = BASE_DIR / "logs"
TEMPLATE_DIR = BASE_DIR / "templates"

for d in [DATA_DIR, STEP_DIR, LOG_DIR, TEMPLATE_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ========== 文件路径配置 ==========
# NX 相关
NX_TEMPLATE_PATH = BASE_DIR / "data" / "drawer_stiffened7加强筋修复bug.prt"
NX_EXPORT_ROOT = str(STEP_DIR)
FAILED_CACHE_FILE = os.path.join(os.path.dirname(__file__), "data/simulation_failed.csv")

# ANSYS 相关
ANSYS_EXE_PATH = r"F:\RUANJIAN\ANSYS Inc\v251\aisol\bin\winx64\AnsysWBU.exe"
MATERIAL_XML_PATH = BASE_DIR / "material" / "ABS.xml"

# 结果文件
RESULT_CSV = DATA_DIR / "results.csv"
DESIGN_POINTS_CSV = DATA_DIR / "design_points.csv"

# ========== 设计变量定义 ==========
# 格式：变量名 -> (最小值, 最大值, 单位)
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

input_variables = [
    {"name": "前面厚度", "lower": 1.5, "upper": 7.0, "unit": "mm", "description": "前面壁厚"},
    {"name": "加强筋椭圆区域大半径", "lower": 50.0, "upper": 165.0, "unit": "mm", "description": "椭圆区域加强筋大半径"},
    {"name": "加强筋椭圆区域小半径", "lower": 50.0, "upper": 130.0, "unit": "mm", "description": "椭圆区域加强筋小半径"},
    {"name": "壁厚", "lower": 1.5, "upper": 5.0, "unit": "mm", "description": "侧面壁厚"},
    {"name": "底部加强筋高度", "lower": 1.0, "upper": 4.0, "unit": "mm", "description": "底部加强筋高度"},
    {"name": "底部横向加强筋宽度", "lower": 2.0, "upper": 30.0, "unit": "mm", "description": "底部横向加强筋宽度"},
    {"name": "底部横向加强筋空隙", "lower": 4.0, "upper": 30.0, "unit": "mm", "description": "底部横向加强筋空隙"},
    {"name": "底部纵向加强筋宽度", "lower": 2.0, "upper": 30.0, "unit": "mm", "description": "底部纵向加强筋宽度"},
    {"name": "底部纵向加强筋空隙", "lower": 4.0, "upper": 30.0, "unit": "mm", "description": "底部纵向加强筋空隙"},
    {"name": "底面厚度", "lower": 1.5, "upper": 5.0, "unit": "mm", "description": "底面厚度"},
    {"name": "拔模角度", "lower": 1.0, "upper": 5.0, "unit": "deg", "description": "拔模角度"},
    {"name": "背面厚度", "lower": 1.5, "upper": 5.0, "unit": "mm", "description": "背面壁厚"},
]
output_variables = [
    {
        "name": "mass_kg",
        "unit": "kg",
        "description": "质量"
    },
    {
        "name": "max_deform_value",
        "unit": "m",
        "description": "最大变形"
    },
    {
        "name": "max_stress_value",
        "unit": "Pa",
        "description": "最大应力"
    }
]
constraints = [
    {
    "name": "max_stress_value",
    "limit": 20e6,
    "unit": "Pa",
    "type": "<="  # 小于等于限制
},
]
objective_names = ["mass_kg", "max_deform_value"]

# ========== ANSYS Mechanical 配置 ==========
ANSYS_VERSION = "251"          # ANSYS 版本号
MECHANICAL_WORKERS = 4         # 并行实例数（受许可证限制）
MECHANICAL_BATCH_MODE = False  # 图形界面模式：True=隐藏界面，False=显示界面

# ========== ANSYS Discovery 配置 ==========
DISCOVERY_WORKERS = 2          # 并行实例数（建议2个）
DISCOVERY_TRANSPORT_MODE = "insecure"  # 传输模式
DISCOVERY_ENABLED = False       # 是否启用 Discovery 体积计算
DISCOVERY_HIDDEN = False       # 窗口显示模式：False=显示窗口，True=隐藏窗口后台运行

# ========== NX 服务配置 ==========
def get_nx_journal_path():
    """
    查找 NX 的 run_journal.exe 路径
    优先级：环境变量 > 注册表 > 默认路径
    参考：nx_integration/start_nx_service.bat
    """
    # 优先级1: 环境变量 UGII_BASE_DIR
    ugii_base_dir = os.environ.get("UGII_BASE_DIR")
    if ugii_base_dir:
        journal_path = os.path.join(ugii_base_dir, "NXBIN", "run_journal.exe")
        if os.path.exists(journal_path):
            return journal_path
    
    # 优先级2: 搜索注册表
    reg_paths = [
        r"SOFTWARE\Siemens",
        r"SOFTWARE\WOW6432Node\Siemens"
    ]
    
    for reg_path in reg_paths:
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path)
            subkeys = []
            try:
                i = 0
                while True:
                    subkey_name = winreg.EnumKey(key, i)
                    if "NX" in subkey_name:
                        subkeys.append(subkey_name)
                    i += 1
            except WindowsError:
                pass
            winreg.CloseKey(key)
            
            for subkey_name in subkeys:
                try:
                    full_key_path = f"{reg_path}\\{subkey_name}"
                    key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, full_key_path)
                    
                    # 尝试读取 INSTALLDIR
                    try:
                        install_dir, _ = winreg.QueryValueEx(key, "INSTALLDIR")
                    except FileNotFoundError:
                        # 尝试读取 UGII_BASE_DIR
                        try:
                            install_dir, _ = winreg.QueryValueEx(key, "UGII_BASE_DIR")
                        except FileNotFoundError:
                            install_dir = None
                    
                    winreg.CloseKey(key)
                    
                    if install_dir:
                        journal_path = os.path.join(install_dir, "NXBIN", "run_journal.exe")
                        if os.path.exists(journal_path):
                            return journal_path
                except WindowsError:
                    continue
        except WindowsError:
            continue
    
    # 优先级3: 默认路径（常见的NX安装位置）
    default_paths = [
        r"C:\Siemens\NX2306\NXBIN\run_journal.exe",
        r"D:\Siemens\NX2306\NXBIN\run_journal.exe",
        r"E:\Siemens\NX2306\NXBIN\run_journal.exe",
        r"F:\Siemens\NX2306\NXBIN\run_journal.exe",
        r"C:\Program Files\Siemens\NX2306\NXBIN\run_journal.exe",
        r"C:\Program Files (x86)\Siemens\NX2306\NXBIN\run_journal.exe",
    ]
    
    for default_path in default_paths:
        if os.path.exists(default_path):
            return default_path
    
    return None

# NX 服务基础配置
NX_HOST = "localhost"
NX_PORT = 9999  # 默认端口（手动启动，持续运行）
NX_TOTAL_WORKERS = 1  # 总NX服务数量（包括固定端口9999）
NX_START_PORT = 9999  # 起始端口
NX_MAX_RETRIES = 3  # 每个端口最大重试次数

# NX 服务启动配置
NX_JOURNAL_PATH = get_nx_journal_path()
NX_SERVICE_SCRIPT = "nx_service.py"  # 相对于nx_integration目录

# NX 服务超时配置
NX_CONNECT_TIMEOUT = 30  # 连接超时（秒）
NX_RECV_TIMEOUT = 3600  # 接收超时（1小时）
NX_RETRY_INTERVAL = 1  # 重试间隔（秒）

# NX 服务启动等待配置
NX_STARTUP_MAX_WAIT = 60  # 启动最大等待时间（秒）
NX_STARTUP_WAIT_INTERVAL = 1  # 启动检查间隔（秒）
NX_STARTUP_READY_DELAY = 1  # 端口开放后额外等待时间（秒）

# NX 服务端口配置
NX_MAX_PORT_ATTEMPTS = 100  # 最大端口尝试次数

# NX 服务进程管理配置
NX_PROCESS_KILL_TIMEOUT = 5  # taskkill 等待超时（秒）
NX_PROCESS_CHECK_TIMEOUT = 2  # tasklist 检查超时（秒）
NX_NETSTAT_TIMEOUT = 10  # netstat 查询超时（秒）

# NX 服务 Socket 配置
NX_SOCKET_CONNECT_TIMEOUT = 5  # socket 连接超时（秒）
NX_SOCKET_BIND_TIMEOUT = 1  # socket 绑定超时（秒）

# NX 服务任务队列配置
NX_QUEUE_GET_TIMEOUT = 5.0  # 队列获取任务超时（秒）

# NX 服务批次配置
NX_DEFAULT_BATCH_SIZE = 100  # 默认批次大小

# NX 失败缓存配置
NX_FAILURE_CACHE_FILE = str(DATA_DIR / "nx_failures.csv")  # 失败缓存文件路径

# ========== 采样与优化配置 ==========
# DOE 采样配置
DOE_SAMPLES = 100              # 初始DOE样本数
LHS_SEED = 42                  # 拉丁超立方采样随机种子

# 自适应加点配置
ADAPTIVE_POINTS_PER_ITER = 10  # 每轮加点数量
ADAPTIVE_MAX_ITER = 5          # 最大加点轮数

# 选点策略配置
# 可选值：
#   'dhv'   - 超体积增量法 (dHV)
#   'ehvi'  - 期望超体积增量法 (EHVI)，考n虑预测不确定性
INFILL_STRATEGY = 'dhv'

# 优化器配置
STRESS_LIMIT_MULTIPLIER = 1.1  # 应力约束上限系数，用于诊断日志显示

# ========== 日志配置 ==========
LOG_LEVEL = "INFO"
LOG_FILE = LOG_DIR / "main.log"

# ========== 耗时记录配置 ==========
TIMING_RECORDS_FILE = DATA_DIR / "timing_records.csv"  # 耗时记录CSV文件
TIMING_ENABLED = True  # 是否启用耗时记录

# ========== 模型缓存配置 ==========
USE_MODEL_CACHE = True  # 是否使用模型缓存（跳过重新训练）
MODEL_CACHE_DIR = BASE_DIR / "models"  # 模型缓存目录
SAVE_MODEL_TO_LOCAL = False  # 是否保存模型到本地

# config.py
import yaml
import os
from typing import Dict, List, Any, Optional

class Config:
    """
    配置管理类，从 YAML 文件加载配置并提供类型安全的访问接口
    """
    
    def __init__(self, config_path: str = None):
        """
        初始化配置类
        
        Args:
            config_path: YAML 配置文件路径，默认为当前目录下的 config.yaml
        """
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), 'config.yaml')
        
        self._config_path = config_path
        self._config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """从 YAML 文件加载配置"""
        try:
            with open(self._config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            raise FileNotFoundError(f"配置文件不存在: {self._config_path}")
        except yaml.YAMLError as e:
            raise ValueError(f"YAML 解析错误: {e}")
    
    @property
    def input_variables(self) -> List[Dict[str, Any]]:
        """获取输入变量配置列表"""
        return self._config.get('input_variables', [])
    
    @property
    def output_variables(self) -> List[Dict[str, Any]]:
        """获取输出变量配置列表"""
        return self._config.get('output_variables', [])
    
    @property
    def constraints(self) -> List[Dict[str, Any]]:
        """获取约束条件配置列表"""
        return self._config.get('constraints', [])
    
    @property
    def objective_names(self) -> List[str]:
        """获取目标函数名称列表"""
        return self._config.get('objective_names', [])
    
    @property
    def ansys_config(self) -> Dict[str, Any]:
        """获取 ANSYS 配置"""
        return self._config.get('ansys', {})
    
    @property
    def training_config(self) -> Dict[str, Any]:
        """获取训练配置"""
        return self._config.get('training', {})
    
    @property
    def paths(self) -> Dict[str, str]:
        """获取路径配置"""
        return self._config.get('paths', {})
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值
        
        Args:
            key: 配置键名
            default: 默认值
        
        Returns:
            配置值
        """
        return self._config.get(key, default)
    
    def get_nested(self, keys: List[str], default: Any = None) -> Any:
        """
        获取嵌套配置值
        
        Args:
            keys: 嵌套键列表，如 ['ansys', 'timeout']
            default: 默认值
        
        Returns:
            嵌套配置值
        """
        value = self._config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value
    
    def reload(self) -> None:
        """重新加载配置文件"""
        self._config = self._load_config()
    
    def __repr__(self) -> str:
        return f"Config(path={self._config_path}, keys={list(self._config.keys())})"

# 创建全局配置实例
config = Config()