# 主程序代码手册

---

## 目录

1. [程序架构总览](#1-程序架构总览)

2. [配置层 — config.py](#2-配置层--configpy)

3. [拉丁超立方采样 — lhs_sampler.py](#3-拉丁超立方采样--lhs_samplerpy)

4. [代理模型 — surrogate_training.py](#4-代理模型--surrogate_trainingpy)

5. [多目标优化与选点 — saea_optimizer.py](#5-多目标优化与选点--saea_optimizerpy)

6. [自适应策略 — adaptive_strategies.py](#6-自适应策略--adaptive_strategiespy)

7. [API 封装层](#7-api-封装层)
   - [7.1 DOE批量执行 — doe_api.py](#71-doe批量执行--doe_apipy)
   - [7.2 自适应加点 — adaptive_api.py](#72-自适应加点--adaptive_apipy)
   
8. [主控循环 — main.py](#8-主控循环--mainpy)
   - [8.1 初始 DOE 与测试集生成](#81-初始-doe-与测试集生成)
   - [8.2 SAEA 迭代循环](#82-saea-迭代循环)
   - [8.3 超体积收敛判断](#83-超体积收敛判断)
   - [8.4 最终验证与收尾](#84-最终验证与收尾)
   
9. [仿真执行层 — mechanical/simulator.py](#9-仿真执行层--mechanicalsimulatorpy)
   - [9.1 仿真脚本模板](#91-仿真脚本模板)
   - [9.2 仿真缓存管理](#92-仿真缓存管理)
   - [9.3 进程池管理](#93-进程池管理)
   - [9.4 单任务执行与批量仿真入口](#94-单任务执行与批量仿真入口)
   
10. [NX 集成层](#10-nx-集成层)
    - [10.1 NX 同步客户端 — nx_client.py](#101-nx-同步客户端--nx_clientpy)
    - [10.2 NX 异步客户端 — nx_client_async.py](#102-nx-异步客户端--nx_client_asyncpy)
    - [10.3 NX 失败缓存管理器 — nx_cache_manager.py](#103-nx-失败缓存管理器--nx_cache_managerpy)
    
11. [Discovery 容积计算 — discovery/simulator.py](#11-discovery-容积计算--discoverysimulatorpy)
    - [11.1 容积计算脚本](#111-容积计算脚本)
    - [11.2 Discovery 实例池](#112-discovery-实例池)
    - [11.3 体积计算执行与批量入口](#113-体积计算执行与批量入口)
    
12. [通用工具层](#12-通用工具层)
    - [12.1 日志配置 — utils/logger.py](#121-日志配置--utilsloggerpy)
    - [12.2 计时工具 — utils/timer.py](#122-计时工具--utilstimerpy)
    - [12.3 文件工具 — utils/file_utils.py](#123-文件工具--utilsfile_utilspy)
    - [12.4 变量校验 — utils/validation.py](#124-变量校验--utilsvalidationpy)
    
    

---

## 1. 程序架构总览

```
┌─────────────────────────────────────────────────────┐
│                    main.py (主控循环)                 │
│  DOE → 代理模型训练 → NSGA-II优化 → 选点 → 仿真 → 收敛 │
└──────────┬──────────┬──────────┬────────────────────┘
           │          │          │
     ┌─────▼──┐ ┌─────▼─────┐ ┌─▼──────────┐
     │ doe_api│ │adaptive_api│ │ saea_optim │
     │ .py    │ │.py         │ │ izer.py    │
     └───┬────┘ └─────┬──────┘ └──┬─────────┘
         │            │           │
    ┌────▼────┐  ┌────▼────┐ ┌───▼──────────┐
    │lhs_samp │  │adaptive │ │surrogate_trai│
    │ler.py   │  │strategie│ │ning.py       │
    │         │  │s.py     │ │(高斯过程)     │
    └─────────┘  └─────────┘ └──────────────┘
```

**核心算法模块的依赖关系**：
- `config.py` 定义设计变量、约束、路径等全局配置
- `lhs_sampler.py` 提供拉丁超立方采样
- `surrogate_training.py` 实现高斯过程代理模型（含 ARD 自动相关性检测）
- `saea_optimizer.py` 实现 NSGA-II 多目标优化 + EHVI / dHV 加点策略
- `adaptive_strategies.py` 提供 LHS 最大最小距离自适应策略
- `doe_api.py` / `adaptive_api.py` 封装 DOE 和自适应点执行的完整流程
- `main.py` 组装上述模块，实现完整的 SAEA 迭代优化闭环

---

## 2. 配置层 — config.py

`config.py` 分为两部分：
1. **顶层常量配置**：设计变量、路径、ANSYS/NX 参数、采样优化参数
2. **`Config` 类**：从 `config.yaml` 加载的配置管理器

### 2.1 基础路径与文件配置

```python
# config.py
import os
import winreg
from pathlib import Path

# ========== 基础路径 ==========
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
STEP_DIR = DATA_DIR / "step_files"
LOG_DIR = BASE_DIR / "logs"
TEMPLATE_DIR = BASE_DIR / "templates"

for d in [DATA_DIR, STEP_DIR, LOG_DIR, TEMPLATE_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ========== 文件路径 ==========
NX_TEMPLATE_PATH = BASE_DIR / "data" / "drawer_stiffened7加强筋修复bug.prt"
NX_EXPORT_ROOT = str(STEP_DIR)
FAILED_CACHE_FILE = os.path.join(os.path.dirname(__file__), "data/simulation_failed.csv")

ANSYS_EXE_PATH = r"F:\RUANJIAN\ANSYS Inc\v251\aisol\bin\winx64\AnsysWBU.exe"
MATERIAL_XML_PATH = BASE_DIR / "material" / "ABS.xml"

RESULT_CSV = DATA_DIR / "results.csv"
DESIGN_POINTS_CSV = DATA_DIR / "design_points.csv"
```

### 2.2 设计变量定义

系统支持 12 个设计变量，涵盖冰箱抽屉的各个壁厚、加强筋尺寸和拔模角度：

```python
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
    {"name": "前面厚度",          "lower": 1.5,  "upper": 7.0,   "unit": "mm", "description": "前面壁厚"},
    {"name": "加强筋椭圆区域大半径", "lower": 50.0, "upper": 165.0, "unit": "mm", "description": "椭圆区域加强筋大半径"},
    {"name": "加强筋椭圆区域小半径", "lower": 50.0, "upper": 130.0, "unit": "mm", "description": "椭圆区域加强筋小半径"},
    {"name": "壁厚",             "lower": 1.5,  "upper": 5.0,   "unit": "mm", "description": "侧面壁厚"},
    {"name": "底部加强筋高度",     "lower": 1.0,  "upper": 4.0,   "unit": "mm", "description": "底部加强筋高度"},
    {"name": "底部横向加强筋宽度",  "lower": 2.0,  "upper": 30.0,  "unit": "mm", "description": "底部横向加强筋宽度"},
    {"name": "底部横向加强筋空隙",  "lower": 4.0,  "upper": 30.0,  "unit": "mm", "description": "底部横向加强筋空隙"},
    {"name": "底部纵向加强筋宽度",  "lower": 2.0,  "upper": 30.0,  "unit": "mm", "description": "底部纵向加强筋宽度"},
    {"name": "底部纵向加强筋空隙",  "lower": 4.0,  "upper": 30.0,  "unit": "mm", "description": "底部纵向加强筋空隙"},
    {"name": "底面厚度",          "lower": 1.5,  "upper": 5.0,   "unit": "mm", "description": "底面厚度"},
    {"name": "拔模角度",          "lower": 1.0,  "upper": 5.0,   "unit": "deg", "description": "拔模角度"},
    {"name": "背面厚度",          "lower": 1.5,  "upper": 5.0,   "unit": "mm", "description": "背面壁厚"},
]
output_variables = [
    {"name": "mass_kg",           "unit": "kg", "description": "质量"},
    {"name": "max_deform_value",  "unit": "m",  "description": "最大变形"},
    {"name": "max_stress_value",  "unit": "Pa", "description": "最大应力"},
]
constraints = [
    {"name": "max_stress_value", "limit": 20e6, "unit": "Pa", "type": "<="},
]
objective_names = ["mass_kg", "max_deform_value"]
```

### 2.3 NX 服务路径自动检测

通过环境变量、注册表、默认路径三级查找 `run_journal.exe`：

```python
def get_nx_journal_path():
    """
    查找 NX 的 run_journal.exe 路径
    优先级：环境变量 > 注册表 > 默认路径
    """
    # 优先级1：环境变量 UGII_BASE_DIR
    ugii_base_dir = os.environ.get("UGII_BASE_DIR")
    if ugii_base_dir:
        journal_path = os.path.join(ugii_base_dir, "NXBIN", "run_journal.exe")
        if os.path.exists(journal_path):
            return journal_path

    # 优先级2：搜索注册表
    reg_paths = [r"SOFTWARE\Siemens", r"SOFTWARE\WOW6432Node\Siemens"]
    for reg_path in reg_paths:
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path)
            subkeys = []
            i = 0
            while True:
                subkey_name = winreg.EnumKey(key, i)
                if "NX" in subkey_name:
                    subkeys.append(subkey_name)
                i += 1
        except WindowsError:
            pass
        # ... 遍历子键查找 INSTALLDIR / UGII_BASE_DIR

    # 优先级3：默认路径
    default_paths = [
        r"C:\Siemens\NX2306\NXBIN\run_journal.exe",
        # ...
    ]
    for default_path in default_paths:
        if os.path.exists(default_path):
            return default_path
    return None
```

### 2.4 采样与优化参数

```python
# DOE 采样
DOE_SAMPLES = 100               # 初始 DOE 样本数
LHS_SEED = 42                   # LHS 随机种子

# 自适应加点
ADAPTIVE_POINTS_PER_ITER = 10   # 每轮加点数量
ADAPTIVE_MAX_ITER = 5           # 最大加点轮数

# 选点策略
# 'dhv'  — 超体积增量法
# 'ehvi' — 期望超体积增量法（考虑预测不确定性）
INFILL_STRATEGY = 'dhv'

# 模型缓存
USE_MODEL_CACHE = True
MODEL_CACHE_DIR = BASE_DIR / "models"
SAVE_MODEL_TO_LOCAL = False
```

### 2.5 Config 类（YAML 配置接口）

通过 `Config` 类从 `config.yaml` 加载与 `input_variables` / `output_variables` 等一致的配置结构，提供类型安全的属性访问：

```python
import yaml
from typing import Dict, List, Any, Optional

class Config:
    def __init__(self, config_path: str = None):
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), 'config.yaml')
        self._config_path = config_path
        self._config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        with open(self._config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)

    @property
    def input_variables(self) -> List[Dict[str, Any]]:
        return self._config.get('input_variables', [])

    @property
    def output_variables(self) -> List[Dict[str, Any]]:
        return self._config.get('output_variables', [])

    @property
    def constraints(self) -> List[Dict[str, Any]]:
        return self._config.get('constraints', [])

    @property
    def objective_names(self) -> List[str]:
        return self._config.get('objective_names', [])

    def get(self, key: str, default: Any = None) -> Any:
        return self._config.get(key, default)

    def get_nested(self, keys: List[str], default: Any = None) -> Any:
        value = self._config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value

# 全局配置实例
config = Config()
```

---

## 3. 拉丁超立方采样 — lhs_sampler.py

基于 SciPy 的 `qmc.LatinHypercube` 实现带优化的 LHS（`optimization="random-cd"` 使样本空间填充更均匀）。

```python
# sampling/lhs_sampler.py
import numpy as np
import pandas as pd
from scipy.stats import qmc
from config import DESIGN_VARS

def generate_lhs_samples(n_samples: int, seed: int = None) -> pd.DataFrame:
    """
    生成拉丁超立方采样点。

    Args:
        n_samples: 采样数量
        seed: 随机种子

    Returns:
        DataFrame，包含 sample_id 和各设计变量列
    """
    var_names = list(DESIGN_VARS.keys())
    bounds = np.array([[DESIGN_VARS[v][0], DESIGN_VARS[v][1]] for v in var_names])

    sampler = qmc.LatinHypercube(d=len(var_names), seed=seed, optimization="random-cd")
    lhs_samples = sampler.random(n=n_samples)           # [0, 1]^d
    scaled = qmc.scale(lhs_samples, bounds[:, 0], bounds[:, 1])  # 映射至实际边界

    df = pd.DataFrame(scaled, columns=var_names)
    df.insert(0, 'sample_id', range(n_samples))
    return df

def params_list_from_df(df: pd.DataFrame) -> list:
    """
    将 DataFrame 转换为 params_list（列表 of dict），
    自动排除 sample_id 和 task_id 等非设计变量列。
    """
    exclude_cols = ['sample_id', 'task_id']
    var_names = [col for col in df.columns if col not in exclude_cols]
    return df[var_names].to_dict(orient='records')
```

---

## 4. 代理模型 — surrogate_training.py

基于 **Scikit-learn GaussianProcessRegressor** 实现的高斯过程代理模型，核心特点：

- **各输出变量独立建模**（mass、deformation、stress 各一个 GP）
- **Matern 核函数**（ν=2.5），带自动相关性确定（ARD）
- **动态 ARD 降维**：基于 length_scale 的对数间隔双模态检测，自动剔除无关维度
- **白噪声核**显式建模噪声
- **RF 基线对比**：训练前用随机森林交叉验证 R² 作为基线参考
- **标准化**：输入输出均使用 `StandardScaler` 标准化

### 4.1 类初始化和核心参数

```python
import numpy as np
import pandas as pd
import os
import matplotlib
matplotlib.use('Agg')
from utils.plot_config import PlotConfig
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel as C, Matern, WhiteKernel
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestRegressor

# 关键常量
LS_LOWER = 1.0           # length_scale 下限
LS_UPPER = 1e5           # length_scale 上限
GAP_MIN_RATIO = 2.0      # ARD 降维间隔判定阈值
GP_N_RESTARTS_OPTIMIZER = 15
GP_RANDOM_STATE = 42


class SurrogateModel:
    def __init__(self, input_variables, output_variables, save_dir="./plots",
                 dpi=300, formats=('png', 'pdf', 'svg'),
                 gap_min_ratio=GAP_MIN_RATIO, lml_tol=5.0, auto_reduction=True,
                 nu=2.5, alpha=0.01, noise_level=0.1,
                 white_noise_bounds=(4e-2, 1e5)):
        self.scaler_X = StandardScaler()
        self.scaler_y_dict = {}
        self.models = {}
        self.white_noise_bounds = white_noise_bounds
        self.input_variables = input_variables
        self.output_variables = output_variables
        self.input_names = [var['name'] for var in input_variables]
        self.output_names = [var['name'] for var in output_variables]
        self.alpha = alpha
        self.noise_level = noise_level
        self.save_dir = save_dir
        self.dpi = dpi
        self.formats = formats
        os.makedirs(save_dir, exist_ok=True)
        self.active_dims_ = {}          # 各输出变量的活跃维度索引
        self.alpha_dict_ = {}
        self._pre_reduction_importance = {}  # 降维前原始维度的重要性
        self.gap_min_ratio = gap_min_ratio
        self.lml_tol = lml_tol
        self.auto_reduction = auto_reduction
        self.nu = nu                    # Matern 核平滑度参数
```

### 4.2 核函数构建

```python
    def _build_kernel(self, length_scale, noise_level=0.1, noise_bounds=None, nu=None):
        if noise_bounds is None:
            noise_bounds = (1e-2, 1e5)
        ls = np.asarray(length_scale, dtype=float)
        n = len(ls)
        return C(1.0, (1e-3, 1e3)) * Matern(
            length_scale=ls,
            length_scale_bounds=[(LS_LOWER, LS_UPPER)] * n,
            nu=(nu if nu is not None else self.nu)
        ) + WhiteKernel(
            noise_level=noise_level,
            noise_level_bounds=noise_bounds
        )
```

### 4.3 动态 ARD 降维

核心创新：利用 GP 训练后各维度的 length_scale 在对数空间形成双峰分布的特性，自动检测并剔除无关维度。

```python
    def _find_irrelevant_dims(self, length_scales):
        """
        动态 ARD 降维：对数间隔双模态检测。

        原理：无关维度的 ls 和有关维度在对数空间形成双峰分布，
              中间存在 ≥ self.gap_min_ratio 倍的间隔。
              取几何中点作为阈值。

        返回：应剔除的维度索引列表（按 ls 从大到小排序）
        """
        ls = np.array(length_scales, dtype=float)
        n = len(ls)
        if n < 3:
            return []

        order = np.argsort(ls)
        ls_sorted = ls[order]
        log_gaps = np.diff(np.log(ls_sorted))

        if len(log_gaps) == 0:
            return []

        max_gap_idx = int(np.argmax(log_gaps))
        gap_ratio = ls_sorted[max_gap_idx + 1] / ls_sorted[max_gap_idx]

        if gap_ratio >= self.gap_min_ratio:
            threshold = np.sqrt(ls_sorted[max_gap_idx] * ls_sorted[max_gap_idx + 1])
            irrelevant = sorted(
                [i for i in range(n) if ls[i] >= threshold],
                key=lambda i: -ls[i]
            )
            return irrelevant
        return []

    def _ard_reduce(self, name, X_scaled, y_scaled, n_dim, initial_ls,
                    initial_model, initial_lml, alpha_val, noise_bounds=None, nu=None):
        """
        动态 ARD 降维：迭代剔除无关维度。
        策略：优先"全部踢"（批量剔除），失败则回退到"逐个踢"。
        """
        current_active = list(range(n_dim))
        current_ls = initial_ls.copy()
        current_model = initial_model
        current_lml = initial_lml
        round_num = 0

        while True:
            current_irrelevant = self._find_irrelevant_dims(current_ls)
            current_irrelevant = [current_active[i] for i in current_irrelevant]

            if len(current_irrelevant) == 0:
                break

            round_num += 1
            removed_this_round = current_irrelevant

            # 优先尝试全部剔除（保留至少 2 维）
            all_batch_ok = (len(current_active) - len(current_irrelevant) >= 2)

            if all_batch_ok:
                keep = [d for d in current_active if d not in set(removed_this_round)]
                X_active = X_scaled[:, keep]
                keep_ls = [dict(zip(current_active, current_ls))[d] for d in keep]

                new_kernel = self._build_kernel(
                    length_scale=keep_ls,
                    noise_level=self._extract_noise_level(current_model.kernel_) or 0.5,
                    noise_bounds=noise_bounds, nu=nu
                )

                gp_new = GaussianProcessRegressor(
                    kernel=new_kernel, alpha=alpha_val,
                    n_restarts_optimizer=GP_N_RESTARTS_OPTIMIZER,
                    random_state=GP_RANDOM_STATE
                )
                gp_new.fit(X_active, y_scaled)
                new_lml = gp_new.log_marginal_likelihood_value_

            if all_batch_ok and new_lml >= current_lml - self.lml_tol:
                # 全部剔除成功
                current_active = keep
                current_model = gp_new
                current_lml = new_lml
                current_ls = self._extract_length_scale(gp_new.kernel_)
            else:
                # 回退到逐个剔除
                removed_one_by_one = []
                temp_active = list(current_active)
                temp_ls = current_ls.copy()
                temp_model = current_model
                temp_lml = current_lml

                for dim in current_irrelevant:
                    if dim not in temp_active or len(temp_active) - 1 < 2:
                        break

                    keep_one = [d for d in temp_active if d != dim]
                    X_one = X_scaled[:, keep_one]
                    temp_dict = dict(zip(temp_active, temp_ls))
                    keep_ls_one = [temp_dict[d] for d in keep_one]

                    kern_one = self._build_kernel(
                        length_scale=keep_ls_one,
                        noise_level=self._extract_noise_level(temp_model.kernel_) or 0.1,
                        noise_bounds=noise_bounds, nu=nu
                    )
                    gp_one = GaussianProcessRegressor(
                        kernel=kern_one, alpha=alpha_val,
                        n_restarts_optimizer=GP_N_RESTARTS_OPTIMIZER,
                        random_state=GP_RANDOM_STATE
                    )
                    gp_one.fit(X_one, y_scaled)
                    one_lml = gp_one.log_marginal_likelihood_value_

                    if one_lml >= temp_lml - self.lml_tol:
                        removed_one_by_one.append(dim)
                        temp_active = keep_one
                        temp_model = gp_one
                        temp_lml = one_lml
                        temp_ls = self._extract_length_scale(gp_one.kernel_)

                if removed_one_by_one:
                    current_active = temp_active
                    current_model = temp_model
                    current_lml = temp_lml
                    current_ls = temp_ls
                else:
                    break

        self.active_dims_[name] = current_active
        self.models[name] = current_model
```

### 4.4 模型训练

为每个输出变量（mass、deformation、stress）独立训练 GP，含 RF 基线对比和 ARD 诊断：

```python
    def fit(self, X, y, iteration=None):
        """
        训练代理模型。

        X: DataFrame 或 ndarray，设计变量
        y: DataFrame 或 ndarray，输出变量
        """
        # 提取所需列
        X_arr = X[self.input_names].values if isinstance(X, pd.DataFrame) else np.asarray(X)
        y_arr = y[self.output_names].values if isinstance(y, pd.DataFrame) else np.asarray(y)

        # 标准化输入
        X_scaled = self.scaler_X.fit_transform(X_arr)
        n_dim = X_scaled.shape[1]

        # 为每个输出独立训练高斯过程
        for i, name in enumerate(self.output_names):
            y_i = y_arr[:, i]

            # 标准化目标
            scaler_y = StandardScaler()
            scaler_y.fit(y_i.reshape(-1, 1))
            self.scaler_y_dict[name] = scaler_y
            y_scaled = scaler_y.transform(y_i.reshape(-1, 1)).ravel()

            # RF 基线
            rf = RandomForestRegressor(n_estimators=100, random_state=GP_RANDOM_STATE, n_jobs=-1)
            rf_scores = cross_val_score(rf, X_scaled, y_scaled, cv=5, scoring='r2')
            logger.info(f"  [{name}] RF 基线 R² = {rf_scores.mean():.4f}")

            # 解析当前目标的噪声和核参数
            cur_noise_level = self.noise_level.get(name, 0.1) if isinstance(self.noise_level, dict) else self.noise_level
            cur_noise_bounds = self.white_noise_bounds.get(name, (4e-2, 1e5)) if isinstance(self.white_noise_bounds, dict) else self.white_noise_bounds
            cur_nu = self.nu.get(name, 2.5) if isinstance(self.nu, dict) else self.nu
            alpha_val = self.alpha.get(name, 0.0) if isinstance(self.alpha, dict) else self.alpha

            # 构建核函数
            kernel = self._build_kernel(np.ones(n_dim), noise_level=cur_noise_level,
                                        noise_bounds=cur_noise_bounds, nu=cur_nu)
            gp = GaussianProcessRegressor(
                kernel=kernel, alpha=alpha_val,
                n_restarts_optimizer=GP_N_RESTARTS_OPTIMIZER,
                random_state=GP_RANDOM_STATE
            )
            gp.fit(X_scaled, y_scaled)
            self.models[name] = gp

            # ARD 诊断与降维
            final_lengths = self._extract_length_scale(gp.kernel_)
            if self.auto_reduction and isinstance(final_lengths, np.ndarray):
                irrelevant = self._find_irrelevant_dims(final_lengths)
                if len(irrelevant) > 0 and n_dim - len(irrelevant) >= 2:
                    self._ard_reduce(name, X_scaled, y_scaled, n_dim,
                                     final_lengths, gp, gp.log_marginal_likelihood_value_,
                                     alpha_val, noise_bounds=cur_noise_bounds, nu=cur_nu)
                else:
                    self.active_dims_[name] = list(range(n_dim))
            else:
                self.active_dims_[name] = list(range(n_dim))
```

### 4.5 预测与工具方法

```python
    def predict(self, X):
        """
        预测所有输出变量的均值和标准差。

        Returns:
            dict: {变量名: (均值数组, 标准差数组)}
        """
        X_arr = self._to_array(X)
        X_scaled = self.scaler_X.transform(X_arr)
        results = {}
        for name, gp in self.models.items():
            X_active = X_scaled[:, self.active_dims_[name]]
            y_pred_scaled, sigma_scaled = gp.predict(X_active, return_std=True)
            y_pred = self.scaler_y_dict[name].inverse_transform(y_pred_scaled.reshape(-1, 1)).ravel()
            sigma = sigma_scaled * self.scaler_y_dict[name].scale_[0]
            results[name] = (y_pred, sigma)
        return results

    def _extract_length_scale(self, kernel_obj):
        """递归从核对象中提取 length_scale"""
        params = kernel_obj.get_params()
        if 'length_scale' in params and isinstance(params['length_scale'], np.ndarray):
            return params['length_scale']
        for key, val in sorted(params.items()):
            if hasattr(val, 'get_params') and key != 'kernel':
                result = self._extract_length_scale(val)
                if result is not None:
                    return result
        return None

    def _extract_noise_level(self, kernel_obj):
        """递归从核对象中提取 WhiteKernel 的 noise_level"""
        from sklearn.gaussian_process.kernels import WhiteKernel as _WK
        if isinstance(kernel_obj, _WK):
            return kernel_obj.noise_level
        params = kernel_obj.get_params()
        for key, val in sorted(params.items()):
            if hasattr(val, 'get_params') and key != 'kernel':
                result = self._extract_noise_level(val)
                if result is not None:
                    return result
        return None
```

---

## 5. 多目标优化与选点 — saea_optimizer.py

`saea_optimizer.py` 实现了三个核心功能：
1. **NSGA-II 多目标优化** — 在代理模型上搜索 Pareto 前沿
2. **EHVI 计算** — 基于 BoTorch 的期望超体积增量
3. **选点策略** — 从候选 Pareto 点中选择下一轮仿真点

### 5.1 SurrogateProblem 类（pymoo 兼容问题定义）

将代理模型包装为 pymoo 的优化问题，支持多目标 + 约束：

```python
class SurrogateProblem(Problem):
    def __init__(self, surr_model, bounds, objectives, constraints,
                 iteration=None, soft_constraint=True):
        """
        objectives: list of str, 目标变量名列表
        constraints: list of dict, 每个包含 name, limit, type
        """
        self.surr = surr_model
        self.objectives = objectives
        self.constraints = constraints
        self.iteration = iteration
        n_var = len(bounds)
        self.soft_constraint = soft_constraint
        self.xl_real = bounds[:, 0].copy()
        self.xu_real = bounds[:, 1].copy()
        n_obj = len(objectives)
        n_ieq = len([c for c in constraints if c.get('type', '<=') in ('<=', '<')])
        super().__init__(n_var=n_var, n_obj=n_obj, n_ieq_constr=n_ieq,
                         xl=np.zeros(n_var), xu=np.ones(n_var))

    def _evaluate(self, X, out, *args, **kwargs):
        X_real = self.xl_real + X * (self.xu_real - self.xl_real)
        preds = self.surr.predict(X_real)

        # 目标值
        F_real = np.column_stack([preds[name][0] for name in self.objectives])
        out["F"] = F_real

        # 约束值
        G = []
        for con in self.constraints:
            name = con['name']
            limit = con['limit']
            con_type = con.get('type', '<=')
            value = preds[name][0]

            # 前5轮约束动态放宽
            if self.soft_constraint and self.iteration is not None \
               and self.iteration < 5 and con_type == '<=':
                limit = limit * STRESS_LIMIT_MULTIPLIER

            if con_type == '<=':
                G.append(value - limit)       # 违反当 value > limit
            elif con_type == '>=':
                G.append(limit - value)       # 违反当 value < limit
        out["G"] = np.column_stack(G) if G else None
```

### 5.2 NSGA-II 优化

```python
def nsga2_optimize(surr_model, bounds, objectives, constraints,
                   pop_size=200, n_gen=100, iteration=None, soft_constraint=True):
    """执行 NSGA-II 多目标优化"""

    problem = SurrogateProblem(surr_model, bounds, objectives, constraints,
                               iteration=iteration, soft_constraint=soft_constraint)

    # 使用 LHS 生成初始种群（每轮不同种子确保可复现）
    current_seed = 42 + iteration * 100
    X_initial_real = generate_lhs_samples(pop_size, seed=current_seed)
    X_initial_real = X_initial_real.iloc[:, 1:].values   # 去掉 sample_id 列

    xl = bounds[:, 0]; xu = bounds[:, 1]
    X_initial_01 = (X_initial_real - xl) / (xu - xl)     # 归一化到 [0,1]

    algorithm = NSGA2(
        pop_size=pop_size,
        sampling=X_initial_01,
        crossover=SBX(prob=0.9, eta=15),
        mutation=PM(prob=1.0 / problem.n_var, eta=15),
        eliminate_duplicates=True
    )
    res = minimize(problem, algorithm, ('n_gen', n_gen), verbose=False)
    X_real = problem.xl_real + res.X * (problem.xu_real - problem.xl_real)

    # 还原约束预测值
    pred_constraints = None
    if res.G is not None and len(constraints) > 0:
        pred_constraints = np.zeros_like(res.G)
        for i, con in enumerate(constraints):
            limit = con['limit']
            con_type = con.get('type', '<=')
            # 前5轮软约束放宽（仅 <= 类型）
            if soft_constraint and iteration is not None and iteration < 5 and con_type == '<=':
                limit = limit * STRESS_LIMIT_MULTIPLIER
            if con_type == '<=':
                pred_constraints[:, i] = res.G[:, i] + limit
            elif con_type == '>=':
                pred_constraints[:, i] = limit - res.G[:, i]
            else:
                pred_constraints[:, i] = np.nan

    return X_real, res.F, pred_constraints
```

### 5.3 EHVI 计算（基于 BoTorch）

```python
# 轻量级后验包装，仅存均值和方差
class FixedPosterior(Posterior):
    def __init__(self, mean, std):
        super().__init__()
        self._mean = mean
        self._std = std
        self._vars = std ** 2

    def mean(self): return self._mean
    def variance(self): return self._vars

class DeterministicGPModel(Model):
    """将 GP 预测包装为 BoTorch 模型接口"""
    def __init__(self, mean, std):
        super().__init__()
        self._mean = mean
        self._std = std
        self._num_outputs = mean.shape[-1]

    def posterior(self, X, output_indices=None, **kwargs):
        return FixedPosterior(self._mean, self._std)


def compute_ehvi_botorch(F_mean, F_sigma, base_front, ref_point):
    """
    使用 BoTorch 计算 EHVI。
    所有参数均为归一化后的 numpy 数组。
    """
    # 最小化 → 最大化：取负
    base_front_neg = -base_front
    F_mean_neg = -F_mean
    ref_point_neg = -ref_point

    train_Y = torch.tensor(base_front_neg, dtype=torch.float64)
    ref_tensor = torch.tensor(ref_point_neg, dtype=torch.float64)

    model = DeterministicGPModel(
        mean=torch.tensor(F_mean_neg, dtype=torch.float64),
        std=torch.tensor(F_sigma, dtype=torch.float64)
    )

    partitioning = NondominatedPartitioning(ref_point=ref_tensor, Y=train_Y)
    acq_func = ExpectedHypervolumeImprovement(
        model=model, ref_point=ref_point_neg.tolist(), partitioning=partitioning
    )

    with torch.no_grad():
        ehvi_values = acq_func(
            torch.tensor(F_mean_neg, dtype=torch.float64)
        ).numpy()

    return ehvi_values
```

### 5.4 选点主函数

从 NSGA-II 得到的 Pareto 候选点中选择下一批仿真点。核心策略：

- **dHV 模式**：综合评分 = α × ΔHV + (1-α) × 探索分，再乘以可行概率
- **EHVI 模式**：综合评分 = EHVI × 可行概率（EHVI 已内蕴探索-利用平衡）

选点过程含：可行概率过滤 → 距离冗余过滤 → 动态归一化 → 开发/探索评分 → 贪心多样性选点 → LHS 补点

```python
def select_new_points(X_pareto, surr_model, bounds=None, X_train=None,
                      y_real_pareto=None, n_select=10, stress_limit=20e6,
                      alpha=0.6, min_dist=0.20, infill_strategy='dhv'):
    """
    从 NSGA-II 优化得到的 Pareto 候选点中选择下一批仿真点。
    """
    if len(X_pareto) <= n_select:
        return X_pareto

    # === 步骤1: 代理模型预测 ===
    preds = surr_model.predict(X_pareto)
    mu_mass = preds['mass_kg'][0]; sigma_mass = preds['mass_kg'][1]
    mu_deform = preds['max_deform_value'][0]; sigma_deform = preds['max_deform_value'][1]
    mu_stress = preds['max_stress_value'][0]; sigma_stress = preds['max_stress_value'][1]

    # === 步骤2: 可行概率过滤 ===
    z_stress = (stress_limit - mu_stress) / (sigma_stress + 1e-10)
    prob_feasible = np.where(mu_stress <= stress_limit, 1.0,
                             np.minimum(2.0 * norm.cdf(z_stress), 1.0))
    mask = prob_feasible >= 0.01
    X_pareto = X_pareto[mask]
    prob_feasible = prob_feasible[mask]
    mu_mass = mu_mass[mask]
    sigma_mass = sigma_mass[mask]
    mu_deform = mu_deform[mask]
    sigma_deform = sigma_deform[mask]
    mu_stress = mu_stress[mask]
    sigma_stress = sigma_stress[mask]
    n_cand = len(X_pareto)

    # === 步骤3: 距离过滤（剔除与训练集过于接近的点）===
    if X_train is not None and len(X_train) > 0:
        # 归一化后计算欧氏距离
        dist_matrix = cdist(X_cand_norm, X_train_norm, metric='euclidean')
        min_dists = dist_matrix.min(axis=1)
        dist_mask = min_dists >= min_dist
        X_pareto = X_pareto[dist_mask]
        # ...

    # === 步骤4: 动态归一化 ===
    mu_mass_norm = (mu_mass - mu_mass.min()) / (mu_mass.max() - mu_mass.min() + 1e-10)
    mu_deform_norm = (mu_deform - mu_deform.min()) / (mu_deform.max() - mu_deform.min() + 1e-10)
    F_pred_norm = np.column_stack([mu_mass_norm, mu_deform_norm])
    sigma_mass_norm = sigma_mass / (mu_mass.max() - mu_mass.min() + 1e-10)
    sigma_deform_norm = sigma_deform / (mu_deform.max() - mu_deform.min() + 1e-10)
    ref_point = np.array([1.1, 1.1])

    # === 步骤5: 开发得分计算 ===
    if infill_strategy == 'ehvi':
        ehvi_scores = compute_ehvi_botorch(F_pred_norm, F_sigma_norm, base_front, ref_point)
        delta_hv_norm = ehvi_scores / (ehvi_scores.max() + 1e-10)
        effective_score = delta_hv_norm * prob_feasible
    else:  # dHV
        # 计算每个候选点的 ΔHV
        delta_hv = np.zeros(n_cand)
        for i in range(n_cand):
            candidate = np.minimum(F_pred_norm[i], ref_point - 1e-6)
            merged = np.vstack([base_front, candidate.reshape(1, -1)])
            # ... pymoo NonDominatedSorting + HV 计算
        delta_hv_norm = delta_hv / (delta_hv.max() + 1e-10)

        # 探索得分 = 预测标准差
        explore_obj_score = np.sqrt(sigma_mass_norm**2 + sigma_deform_norm**2)
        explore_norm = explore_obj_score / (explore_obj_score.max() + 1e-10)

        raw_score = (alpha * delta_hv_norm) + ((1 - alpha) * explore_norm)
        effective_score = raw_score * prob_feasible

    # === 步骤6: 贪心多样性选点 ===
    n_top = max(1, n_select - 2)
    selected_indices = []
    remaining_score = effective_score.copy()
    for _ in range(n_top):
        best_idx = np.argmax(remaining_score)
        selected_indices.append(best_idx)
        # 多样性惩罚：已选点邻域内降权
        dists = np.sqrt(np.sum((F_cand_norm - F_cand_norm[best_idx])**2, axis=1))
        penalty = np.exp(-dists / diversity_penalty_radius)
        remaining_score = remaining_score * (1 - penalty)
        remaining_score[selected_indices] = -1

    X_selected = X_pareto[selected_indices]

    # === 步骤7: LHS 补点（全局探索）===
    lhs_points = _generate_filtered_lhs(n_lhs, bounds, surr_model, stress_limit)
    X_selected = np.vstack([X_selected, lhs_points])

    return X_selected
```

**LHS 补点辅助函数** `_generate_filtered_lhs()`：当候选点不足或需要全局探索时，生成过采样 LHS 点并按可行概率和 MaxiMin 距离筛选：

```python
def _generate_filtered_lhs(n_select, bounds, surr_model, stress_limit, n_oversample=20):
    if bounds is None:
        return np.array([])
    n_dim = len(bounds)
    bounds_arr = np.array(bounds)
    n_candidates = n_select * n_oversample

    sampler = qmc.LatinHypercube(d=n_dim, seed=None, optimization="random-cd")
    lhs_pts = sampler.random(n=n_candidates)
    lhs_real = lhs_pts * (bounds_arr[:, 1] - bounds_arr[:, 0]) + bounds_arr[:, 0]

    preds = surr_model.predict(lhs_real)
    mu_stress = preds['max_stress_value'][0]
    sigma_stress = preds['max_stress_value'][1]
    z = (stress_limit - mu_stress) / (sigma_stress + 1e-10)
    prob_feas = norm.cdf(z)
    feasible_lhs = lhs_real[prob_feas >= 0.1]

    # 不足时用应力最小的点补充
    if len(feasible_lhs) < n_select:
        sorted_idx = np.argsort(mu_stress)
        for idx in sorted_idx:
            if len(feasible_lhs) >= n_select:
                break
            if prob_feas[idx] >= 0.1:
                continue
            feasible_lhs = np.vstack([feasible_lhs, lhs_real[idx]])

    # MaxiMin 选点
    selected_idx = [0]
    for _ in range(1, min(n_select, len(feasible_lhs))):
        dists = cdist(feasible_lhs, feasible_lhs[selected_idx])
        min_d = dists.min(axis=1)
        min_d[selected_idx] = -1
        next_idx = np.argmax(min_d)
        selected_idx.append(next_idx)

    return feasible_lhs[selected_idx]
```

---

## 6. 自适应策略 — adaptive_strategies.py

基于 LHS 最大最小距离的自适应加点策略：

```python
# sampling/adaptive_strategies.py
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import qmc
from config import DESIGN_VARS

def generate_new_points_lhs(existing_results: pd.DataFrame, n_points: int,
                            seed: int = None) -> list:
    """
    基于拉丁超立方生成新点，最大化与已有点的最小欧氏距离。

    existing_results 必须包含各设计变量列。
    返回 params_list（列表 of dict）。
    """
    var_names = list(DESIGN_VARS.keys())
    bounds = np.array([[DESIGN_VARS[v][0], DESIGN_VARS[v][1]] for v in var_names])

    existing_array = existing_results[var_names].values
    n_candidates = max(n_points * 10, 100)

    sampler = qmc.LatinHypercube(d=len(var_names), seed=seed)
    candidates = sampler.random(n=n_candidates)
    candidates_scaled = qmc.scale(candidates, bounds[:, 0], bounds[:, 1])

    # 计算每个候选点与已有点的最小距离
    min_dists = [np.min(cdist([cand], existing_array, metric='euclidean'))
                 for cand in candidates_scaled]

    # 选择距离最大的 n_points 个
    idx = np.argsort(min_dists)[-n_points:]
    new_points_scaled = candidates_scaled[idx]

    return [
        {var_names[j]: float(new_points_scaled[i, j]) for j in range(len(var_names))}
        for i in range(n_points)
    ]
```

---

## 7. API 封装层

### 7.1 DOE 批量执行 — doe_api.py

`doe_api.py` 封装了完整的 DOE 执行流程：LHS 采样 → NX 批量导出 → Mechanical 仿真。

**异步核心函数** `run_doe_batch_async()`：

```python
async def run_doe_batch_async(n_samples=None, export_root=None, n_workers=None,
                               enable_discovery=None, discovery_hidden=None):
    """
    执行完整的 DOE 流程：LHS 采样 → NX 批量导出 → Mechanical 批量仿真。
    """
    n_samples = n_samples or DOE_SAMPLES
    export_root = export_root or NX_EXPORT_ROOT
    design_points_file = DESIGN_POINTS_CSV

    # 1. 检查设计点缓存
    if design_points_file.exists() and design_points_file.stat().st_size > 0:
        temp_df = pd.read_csv(design_points_file)
        existing_task_id = temp_df['task_id'].iloc[0] \
            if 'task_id' in temp_df.columns and len(temp_df) > 0 else None
        if existing_task_id:
            # 交互式询问是否覆盖
            ...
    else:
        samples_df = generate_lhs_samples(n_samples, seed=LHS_SEED)
        samples_df.to_csv(design_points_file, index=False)

    # 2. 生成参数列表
    params_list = params_list_from_df(samples_df)

    # 3. 获取/生成 task_id
    task_id = samples_df['task_id'].iloc[0] if 'task_id' in samples_df.columns else \
              f"doe_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    # 4. NX 批量导出（异步）
    nx_response = await batch_export_to_nx_async(task_id, export_root, params_list,
                                                  max_workers=n_workers)

    # 5. 筛选成功项
    success_items = [item for item in nx_response['detail'] if item['status'] == 'success']
    step_paths = [item['model_path'] for item in success_items]
    valid_params = [item['params'] for item in success_items]

    # 6. 执行仿真
    results_df = run_batch_simulation(step_paths, valid_params, n_workers=n_workers,
                                       enable_discovery=enable_discovery,
                                       discovery_hidden=discovery_hidden)

    # 7. 添加 sample_id 并保存
    results_df.insert(0, 'sample_id', sample_ids)
    results_df.to_csv(results_file, index=False)
    return results_df
```

**迭代加点专用函数** `simulate_custom_params_async()`：使用固定的 task_id 保证缓存命中：

```python
async def simulate_custom_params_async(params_list, export_root, n_workers=None,
                                        iteration_label=None, csv_path=None,
                                        enable_discovery=None, discovery_hidden=None):
    """
    迭代加点专用仿真函数，使用固定的 task_id 以保证缓存命中。
    """
    # 从 CSV 读取已有的 task_id
    csv_task_id = None
    if csv_path is not None:
        df = pd.read_csv(csv_path)
        if 'task_id' in df.columns:
            csv_task_id = df['task_id'].dropna().unique()[0] \
                if len(df['task_id'].dropna()) > 0 else None

    # 组合 task_id
    task_id = f"{csv_task_id}_iter_{iteration_label}" \
        if csv_task_id and iteration_label else \
        f"saea_iter_{iteration_label}" if iteration_label else \
        csv_task_id or f"iter_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    nx_response = await batch_export_to_nx_async(task_id, export_root, params_list,
                                                  max_workers=n_workers)
    success_items = [item for item in nx_response['detail'] if item['status'] == 'success']
    step_paths = [item['model_path'] for item in success_items]
    valid_params = [item['params'] for item in success_items]

    results_df = run_batch_simulation(step_paths, valid_params, n_workers=n_workers,
                                       enable_discovery=enable_discovery,
                                       discovery_hidden=discovery_hidden)
    results_df.insert(0, 'sample_id', [f"{task_id}_{i}" for i in range(len(results_df))])
    return results_df
```

**同步包装**：

```python
def run_doe_batch(n_samples=None, export_root=None, n_workers=None,
                   enable_discovery=None, discovery_hidden=None):
    return asyncio.run(run_doe_batch_async(n_samples, export_root, n_workers,
                                           enable_discovery, discovery_hidden))

def simulate_custom_params(params_list, export_root, n_workers=None,
                            iteration_label=None, csv_path=None,
                            enable_discovery=None, discovery_hidden=None):
    return asyncio.run(simulate_custom_params_async(params_list, export_root, n_workers,
                                                    iteration_label, csv_path,
                                                    enable_discovery, discovery_hidden))
```

### 7.2 自适应加点 — adaptive_api.py

```python
# apis/adaptive_api.py
def run_adaptive_points(existing_results, n_points=None, export_root=None,
                        n_workers=None, strategy='latin_hypercube'):
    """
    基于已有结果生成新设计点，导出并仿真。

    Args:
        existing_results: 已有的仿真结果 DataFrame
        n_points: 新增点数
        strategy: 加点策略，当前支持 'latin_hypercube'
    """
    n_points = n_points or ADAPTIVE_POINTS_PER_ITER
    export_root = export_root or NX_EXPORT_ROOT

    # 1. 生成新点
    if strategy == 'latin_hypercube':
        new_params = generate_new_points_lhs(existing_results, n_points, seed=LHS_SEED)

    # 2. NX 导出
    task_id = f"adaptive_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    nx_response = batch_export_to_nx(task_id, export_root, new_params)
    success_items = [item for item in nx_response['detail'] if item['status'] == 'success']
    step_paths = [item['model_path'] for item in success_items]
    valid_params = [item['params'] for item in success_items]

    # 3. 仿真
    new_results = run_batch_simulation(step_paths, valid_params, n_workers=n_workers)

    # 4. 添加 sample_id
    max_id = existing_results['sample_id'].max() if not existing_results.empty else -1
    new_results.insert(0, 'sample_id', range(max_id + 1, max_id + 1 + len(new_results)))

    return new_results
```

---

## 8. 主控循环 — main.py

`main()` 函数实现完整的 SAEA 迭代优化闭环。

### 8.1 初始 DOE 与测试集生成

```python
def main():
    global log_server_thread
    with time_context("main_function"):
        try:
            # 启动日志服务器
            log_server_thread = threading.Thread(target=start_log_server, daemon=True)
            log_server_thread.start()
            time.sleep(0.5)

            # 1. 初始 DOE
            logger.info(f"开始初始DOE，样本数 {DOE_SAMPLES}")
            with time_context("run_doe_batch", extra_info=f"samples={DOE_SAMPLES}"):
                doe_results = run_doe_batch(n_samples=DOE_SAMPLES)
            logger.info(f"初始 DOE + 参数建模 + 仿真完成，获得 {len(doe_results)} 条结果")

            # 2. 生成独立测试集
            with time_context("generate_test_set", extra_info="samples=100"):
                test_results = generate_test_set(NX_EXPORT_ROOT)
            test_results['source'] = 'test'
            test_results.to_csv('data/test_set_results.csv', index=False)

            # 3. 合并并保存所有结果
            all_results = doe_results.copy()
            all_results['source'] = 'doe'
            all_results.to_csv(RESULT_CSV, index=False)

            # 4. 定义设计变量和目标变量
            input_variables = config.input_variables
            output_variables = config.output_variables
            constraints = config.constraints
            objective_names = config.objective_names

            input_variables_names = [var['name'] for var in input_variables]
            output_variables_names = [var['name'] for var in output_variables]
            bounds = np.array([[var['lower'], var['upper']] for var in input_variables])

            # 5. 构建初始可行点掩码
            feasible_mask = all_results['success'] == True
            for con in constraints:
                feasible_mask &= (all_results[con['name']] <= con['limit'])

            # 6. 计算全局超体积归一化基准
            initial_feasible = all_results[feasible_mask]
            if len(objective_names) > 0:
                if len(initial_feasible) >= 2:
                    obj_min_global = initial_feasible[objective_names].min().values.copy()
                    obj_max_global = initial_feasible[objective_names].max().values.copy()
                else:
                    obj_min_global = all_results[objective_names].min().values.copy()
                    obj_max_global = all_results[objective_names].max().values.copy()
                range_margin = 0.1 * (obj_max_global - obj_min_global + 1e-10)
                obj_max_global += range_margin
                ref_point_global = np.ones(len(objective_names)) * 1.1

            # 7. 迭代参数
            max_iter = 10
            n_select = 10
            convergence_patience = 3
            best_hv = 0.0
            no_improve = 0
            history_records = []
            local_rmse_history = []
            test_history = []
            final_X_pareto = final_F_pareto = final_pred_stress = None
```

### 8.2 SAEA 迭代循环

```python
            # ===== SAEA 迭代循环 =====
            for iteration in range(1, max_iter + 1):
                logger.info(f"\n===== SAEA 迭代 {iteration}/{max_iter} =====")

                # ---------- 1. 训练代理模型 ----------
                train_mask = all_results['success'].eq(True)
                for col in output_variables_names:
                    train_mask &= all_results[col].notna()
                X_train = all_results.loc[train_mask, input_variables_names]
                y_train = all_results.loc[train_mask, output_variables_names]

                model = SurrogateModel(
                    input_variables=input_variables,
                    output_variables=output_variables,
                    save_dir="./plots", dpi=300, formats=('png', 'pdf', 'svg')
                )
                model.fit(X_train, y_train, iteration=iteration)

                # 训练集 R²
                preds = model.predict(X_train)
                r2_mass = 1 - np.sum((y_train['mass_kg'].values - preds['mass_kg'][0])**2) \
                    / np.sum((y_train['mass_kg'].values - np.mean(y_train['mass_kg'].values))**2)
                # ... 同理计算 r2_deform, r2_stress ...

                # 诊断图
                model.plot_diagnostics(X_train, y_train, iteration=iteration)
                model.plot_sensitivity_and_main_effects(X_train, y_train, top_k=3, iteration=iteration)
                model.plot_2d_contour_and_surface(X_train, y_train, iteration=iteration)

                # 测试集评估
                metrics = evaluate_test_set(model, input_variables_names,
                                            output_variables_names, iteration)
                test_history.append(metrics)

                # ---------- 2. NSGA-II 多目标优化 ----------
                X_pareto, F_pareto, pred_constraints = nsga2_optimize(
                    model, bounds, objectives=objective_names,
                    constraints=constraints, iteration=iteration
                )
                pred_stress = pred_constraints[:, 0]
                final_X_pareto, final_F_pareto, final_pred_stress = X_pareto, F_pareto, pred_stress

                # ---------- 3. 选择新设计点 ----------
                new_X = select_new_points(
                    X_pareto, model, bounds=bounds, X_train=X_train,
                    y_real_pareto=y_real_pareto_raw,
                    n_select=n_select, stress_limit=20e6,
                    infill_strategy=INFILL_STRATEGY
                )

                # 去重：排除与已有数据过于接近的点
                existing_X = all_results[input_variables_names].values
                keep_idx = []
                for i, x in enumerate(new_X):
                    dists = np.linalg.norm(existing_X - x, axis=1)
                    if np.min(dists) > 0.01:
                        keep_idx.append(i)
                new_X = new_X[keep_idx]
                if len(new_X) == 0:
                    logger.info("所有候选点与已有数据重复，停止迭代")
                    break

                # ---------- 4. 新点仿真 ----------
                params_list = [
                    {var: float(x[i]) for i, var in enumerate(input_variables_names)}
                    for x in new_X
                ]
                new_results = simulate_custom_params(
                    params_list, NX_EXPORT_ROOT,
                    iteration_label=iteration,
                    csv_path="data/design_points.csv"
                )

                # ---------- 5. 合并数据 ----------
                if not new_results.empty:
                    new_results['source'] = 'saea'
                all_results = pd.concat([all_results, new_results], ignore_index=True)
                all_results.to_csv(RESULT_CSV, index=False)

                # ---------- 6. 保存与绘图 ----------
                save_predicted_pareto_to_csv(X_pareto, input_variables_names,
                                             iteration, model)
                save_pareto_front_to_csv(all_results, objective_names,
                                         stress_limit=20e6, iteration=iteration)
                plot_pareto_front(all_results, objective_names,
                                  stress_limit=20e6, iteration=iteration)
                plot_predicted_pareto(F_pareto, iteration, stress_values=pred_stress,
                                      stress_limit=20e6)
                plot_combined_pareto(all_results, objective_names, constraints,
                                     iteration, F_pareto_pred=F_pareto,
                                     G_pareto_pred=pred_constraints)
```

### 8.3 超体积收敛判断

```python
                # ---------- 超体积收敛判断 ----------
                all_feasible = all_results[
                    (all_results['success'] == True) &
                    (all_results['max_stress_value'] <= 20e6)
                ]
                if len(all_feasible) >= 2:
                    y_true = all_feasible[objective_names].values
                    range_global = obj_max_global - obj_min_global + 1e-10
                    y_norm_raw = (y_true - obj_min_global) / range_global

                    # 安全裁剪
                    y_norm = np.minimum(y_norm_raw, ref_point_global - 1e-6)

                    from pymoo.indicators.hv import HV
                    hv = HV(ref_point=ref_point_global)
                    current_hv = hv(y_norm)

                    # 收敛判定：连续多轮 HV 增量 < 0.2%
                    if current_hv <= best_hv * 1.002:
                        no_improve += 1
                        if no_improve >= convergence_patience:
                            logger.info("超体积连续多轮无明显改进，收敛停止")
                            should_break = True
                    else:
                        best_hv = current_hv
                        no_improve = 0

                # ---------- 记录迭代历史 ----------
                record = {
                    'iteration': iteration,
                    'num_new_points': len(new_results),
                    'best_mass_kg': all_results['mass_kg'].min(),
                    'best_deform_m': all_results['max_deform_value'].min(),
                    'best_stress_Pa': all_results['max_stress_value'].min(),
                    'hv': current_hv if 'current_hv' in locals() else None,
                    'r2_mass': r2_mass, 'r2_deform': r2_deform, 'r2_stress': r2_stress,
                    # ...
                }
                history_records.append(record)
                hist_df = pd.DataFrame(history_records)
                hist_df.to_csv('./data/history_iterations.csv', index=False)

                if should_break:
                    break
```

### 8.4 最终验证与收尾

```python
            # ===== 最终 Pareto 前沿验证 =====
            validation_result = validate_pareto_predictions(
                final_X_pareto, final_F_pareto, final_pred_stress,
                model, input_variables_names, objective_names, bounds,
                iteration="final", stress_limit=20e6
            )
            if validation_result is not None:
                plot_pareto_with_extremes(all_results, objective_names,
                                          validation_result['extreme_points'],
                                          iteration="final", stress_limit=20e6)

            # 测试指标演化图
            if test_history:
                plot_test_metrics_evolution(test_history)

            # 所有结果图表总汇
            plot_all_results(all_results, model, input_variables_names, hist_df, plot_config)

        finally:
            # 资源清理
            shutdown_pool()
            stop_log_server()
            kill_ansys_processes()


if __name__ == "__main__":
    main()
```

### 8.5 测试集生成 — generate_test_set()

生成独立测试集（独立于 DOE 的 LHS 采样），用于评估代理模型的泛化能力：

```python
def generate_test_set(export_root, n_workers=None, test_design_csv="data/test_design_points.csv",
                      n_test=100, test_seed=8999, iteration_label="final_test"):
    """
    生成独立测试集（带设计点缓存 + 固定 task_id）。

    逻辑流程：
    1. 检查 test_design_csv 是否存在
    2. 如果存在且包含 task_id，询问用户是否覆盖
    3. 如果不覆盖，使用CSV中的值；否则重新生成
    """
    from sampling.lhs_sampler import generate_lhs_samples, params_list_from_df

    need_regenerate = True
    if os.path.exists(test_design_csv):
        test_df = pd.read_csv(test_design_csv)
        if 'task_id' in test_df.columns and len(test_df['task_id'].dropna()) > 0:
            existing_task_id = test_df['task_id'].dropna().unique()[0]
            logger.info(f"检测到已有测试集设计点，task_id: {existing_task_id}")
            try:
                choice = input(f"已存在测试集(task_id: {existing_task_id})，是否覆盖重新生成? (y/n): ").strip().lower()
                need_regenerate = (choice == 'y')
            except KeyboardInterrupt:
                print("\n操作已取消")
                raise
        else:
            try:
                choice = input("CSV存在但无task_id，是否重新生成? (y/n): ").strip().lower()
                need_regenerate = (choice == 'y')
            except KeyboardInterrupt:
                print("\n操作已取消")
                raise

    if need_regenerate:
        logger.info("生成新的测试集设计点...")
        test_df = generate_lhs_samples(n_test, seed=test_seed)
        from datetime import datetime
        new_task_id = f"iter_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        test_df['task_id'] = new_task_id
        test_df.to_csv(test_design_csv, index=False)

    test_params = params_list_from_df(test_df)
    test_results = simulate_custom_params(
        test_params, export_root, n_workers=n_workers,
        iteration_label=iteration_label, csv_path=test_design_csv
    )
    logger.info(f"测试集仿真完成，共 {len(test_results)} 条记录")
    return test_results
```

### 8.6 测试集评估 — evaluate_test_set()

用独立测试集评估当前代理模型的 R²、RMSE、MAE，以及约束边界附近的局部 RMSE 和 Pareto 前沿局部精度：

```python
def evaluate_test_set(model, design_vars, train_targets, iteration):
    """用独立测试集评估代理模型，返回指标字典"""
    TEST_CSV = 'data/test_set_results.csv'
    metrics = {
        'iteration': iteration,
        'R2_mass': np.nan, 'R2_deform': np.nan, 'R2_stress': np.nan,
        'RMSE_mass': np.nan, 'RMSE_deform': np.nan, 'RMSE_stress': np.nan,
        'MAE_mass': np.nan, 'MAE_deform': np.nan, 'MAE_stress': np.nan,
        'boundary_local_RMSE_stress_MPa': np.nan,
        'pareto_R2_mass': np.nan, 'pareto_R2_deform': np.nan, 'pareto_R2_stress': np.nan,
        'pareto_RMSE_mass': np.nan, 'pareto_RMSE_deform': np.nan, 'pareto_RMSE_stress': np.nan,
        'pareto_point_count': 0,
    }
    if not os.path.exists(TEST_CSV):
        return metrics

    df_test = pd.read_csv(TEST_CSV)
    mask = df_test['success'].eq(True) & df_test['mass_kg'].notna()
    df_valid = df_test[mask]
    if len(df_valid) == 0:
        return metrics

    X_test = df_valid[design_vars]
    y_test = df_valid[train_targets]
    preds = model.predict(X_test)
    p_mass, _ = preds['mass_kg']
    p_deform, _ = preds['max_deform_value']
    p_stress, _ = preds['max_stress_value']

    true_mass = y_test['mass_kg'].values
    true_deform = y_test['max_deform_value'].values
    true_stress = y_test['max_stress_value'].values

    # 全局指标
    metrics['R2_mass'] = r2_score(true_mass, p_mass)
    metrics['R2_deform'] = r2_score(true_deform, p_deform)
    metrics['R2_stress'] = r2_score(true_stress, p_stress)
    metrics['RMSE_mass'] = np.sqrt(np.mean((true_mass - p_mass)**2))
    metrics['RMSE_deform'] = np.sqrt(np.mean((true_deform - p_deform)**2))
    metrics['RMSE_stress'] = np.sqrt(np.mean((true_stress - p_stress)**2))
    metrics['MAE_mass'] = np.mean(np.abs(true_mass - p_mass))
    metrics['MAE_deform'] = np.mean(np.abs(true_deform - p_deform))
    metrics['MAE_stress'] = np.mean(np.abs(true_stress - p_stress))

    # 边界局部 RMSE（真实应力 16~24 MPa）
    lower, upper = 16e6, 24e6
    bm = (true_stress >= lower) & (true_stress <= upper)
    if bm.sum() >= 2:
        metrics['boundary_local_RMSE_stress_MPa'] = np.sqrt(
            np.mean((true_stress[bm] - p_stress[bm])**2)) / 1e6

    # Pareto 前沿局部精度
    feasible = true_stress <= 20e6
    if feasible.sum() >= 2:
        obj = np.column_stack([true_mass[feasible], true_deform[feasible]])
        is_pareto = np.ones(obj.shape[0], dtype=bool)
        for i in range(obj.shape[0]):
            for j in range(obj.shape[0]):
                if i != j and (obj[j] <= obj[i]).all() and (obj[j] < obj[i]).any():
                    is_pareto[i] = False
                    break
        p_idx = np.where(feasible)[0][is_pareto]
        metrics['pareto_point_count'] = len(p_idx)
        if len(p_idx) >= 3:
            metrics['pareto_R2_mass'] = r2_score(true_mass[p_idx], p_mass[p_idx])
            metrics['pareto_R2_deform'] = r2_score(true_deform[p_idx], p_deform[p_idx])
            metrics['pareto_R2_stress'] = r2_score(true_stress[p_idx], p_stress[p_idx])
            metrics['pareto_RMSE_mass'] = np.sqrt(np.mean((true_mass[p_idx] - p_mass[p_idx])**2))
            metrics['pareto_RMSE_deform'] = np.sqrt(np.mean((true_deform[p_idx] - p_deform[p_idx])**2))
            metrics['pareto_RMSE_stress'] = np.sqrt(np.mean((true_stress[p_idx] - p_stress[p_idx])**2))

    return metrics
```


## 9. 仿真执行层 — mechanical/simulator.py

本节覆盖 Mechanical 批量仿真引擎，包括仿真脚本模板、进程池管理、缓存机制和批量执行。

### 9.1 仿真脚本模板

基于 ANSYS Mechanical IronPython 的静力分析脚本，完成从 STEP 导入到结果提取的完整流程：

```python
# mechanical/simulator.py
import json, pandas as pd, os, threading
from ansys.mechanical.core import LocalMechanicalPool, launch_mechanical
from config import ANSYS_EXE_PATH, MECHANICAL_WORKERS, DESIGN_VARS, MATERIAL_XML_PATH, DISCOVERY_ENABLED, TIMING_ENABLED
from utils.logger import setup_logger

SCRIPT_TEMPLATE = """
import json

def run_full_analysis():
    try:
        DataModel.Project.New()

        # ---------- 几何导入 ----------
        geometry_import_group = Model.GeometryImportGroup
        geometry_import = geometry_import_group.AddGeometryImport()
        geometry_import_format = Ansys.Mechanical.DataModel.Enums.GeometryImportPreference.Format.Automatic
        geometry_import_preferences = Ansys.ACT.Mechanical.Utilities.GeometryImportPreferences()
        geometry_import_preferences.ProcessNamedSelections = True
        geometry_import_preferences.NamedSelectionKey = "Color"
        geometry_import.Import(r"__STEP_PATH__", geometry_import_format, geometry_import_preferences)

        # ---------- 材料设置 ----------
        xml_path = r"__MATERIAL_PATH__"
        materials_container = ExtAPI.DataModel.Project.Model.Materials
        materials_container.Import(xml_path)
        ExtAPI.DataModel.Project.Model.RefreshMaterials()

        target_material = None
        for mat in materials_container.Children:
            if mat.Name == "Plastic, ABS":
                target_material = mat
                break

        model = ExtAPI.DataModel.Project.Model
        part_name = model.Geometry.Children[0].Name
        objs = DataModel.GetObjectsByName(part_name)
        target_part = objs[0]
        bodies = target_part.GetChildren(DataModelObjectCategory.Body, False)

        with Transaction(True):
            target_part.Material = target_material.Name
            for body in bodies:
                body.NonlinearEffects = False

        # ---------- 网格 ----------
        mesh = Model.Mesh
        mesh.ElementSize = Quantity(0.004, "m")

        # ---------- 静力分析设置 ----------
        analysis = Model.AddStaticStructuralAnalysis()
        analysis_settings = analysis.AnalysisSettings
        analysis_settings.LargeDeflection = False

        # ---------- 载荷与约束（基于 NamedSelections 颜色识别） ----------
        ns_dict = {ns.Name: ns for ns in Model.NamedSelections.Children}
        bottom_ns = ns_dict.get("Color:255.102.0")      # 底面
        edge_ns   = ns_dict.get("Color:204.51.204")      # 边缘支撑
        handle_ns = ns_dict.get("Color:66.25.66")        # 把手

        if handle_ns:     # 把手拉力 50N
            force_handle = analysis.AddForce()
            force_handle.Location = handle_ns
            force_handle.YComponent.Output.DiscreteValues = [Quantity(-50, "N")]
        if bottom_ns:     # 底面压力 300N
            force_bottom = analysis.AddForce()
            force_bottom.Location = bottom_ns
            force_bottom.ZComponent.Output.DiscreteValues = [Quantity(300, "N")]
        if edge_ns:       # 边缘固定支撑
            fixed_support = analysis.AddFixedSupport()
            fixed_support.Location = edge_ns

        earth_gravity = analysis.AddEarthGravity()
        earth_gravity.Direction = GravityOrientationType.PositiveZAxis

        # ---------- 求解与结果提取 ----------
        solution = analysis.Solution
        total_deformation = solution.AddTotalDeformation()
        equivalent_stress = solution.AddEquivalentStress()
        solution.Solve(True)

        total_mass = target_part.Mass.Value
        max_deform_q = total_deformation.Maximum
        max_stress_q = equivalent_stress.Maximum

        if max_deform_q.Value < 1e-12 and max_stress_q.Value < 1e-12:
            raise Exception("仿真结果无效：变形、应力均为零")

        return json.dumps({
            "success": True, "mass_kg": round(total_mass, 4),
            "max_deform": {"value": round(max_deform_q.Value, 6), "unit": str(max_deform_q.Unit)},
            "max_stress": {"value": round(max_stress_q.Value, 2), "unit": str(max_stress_q.Unit)}
        })
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)})

run_full_analysis()
"""
```

### 9.2 仿真缓存管理

系统维护两层缓存避免重复计算：

```python
CACHE_FILE = os.path.join(os.path.dirname(__file__), "simulation_cache.csv")
_cache_lock = threading.Lock()

def _load_cache():
    """加载成功仿真缓存，键为小写 step_path"""
    cache = {}
    if os.path.exists(CACHE_FILE):
        df = pd.read_csv(CACHE_FILE)
        if 'step_path' not in df.columns or 'mass_kg' not in df.columns:
            return cache
        for _, row in df.iterrows():
            if row.get('success', True) and pd.notna(row.get('mass_kg')):
                cache[str(row['step_path']).lower()] = row.to_dict()
    return cache

def _load_failed_cache():
    """加载已知失败路径集合"""
    failed = set()
    if os.path.exists(FAILED_CACHE_FILE):
        df = pd.read_csv(FAILED_CACHE_FILE)
        if 'step_path' in df.columns:
            for _, row in df.iterrows():
                failed.add(str(row['step_path']).lower())
    return failed

def _append_to_cache(result_dict):
    """线程安全写入缓存"""
    with _cache_lock:
        design_keys = list(DESIGN_VARS.keys())
        ordered_keys = design_keys + [
            'step_path', 'mass_kg',
            'max_deform_value', 'max_deform_unit',
            'max_stress_value', 'max_stress_unit',
            'max_strain_value', 'max_strain_unit',
            'success'
        ]
        ordered_dict = {k: result_dict.get(k) for k in ordered_keys}
        df_new = pd.DataFrame([ordered_dict], columns=ordered_keys)
        if not os.path.exists(CACHE_FILE) or os.path.getsize(CACHE_FILE) == 0:
            df_new.to_csv(CACHE_FILE, index=False)
        else:
            df_new.to_csv(CACHE_FILE, mode='a', index=False, header=False)
```

### 9.3 进程池管理

支持单实例 GUI 模式和多实例后台模式：

```python
_pool = None
_pool_size = 0
_single_mech = None

def init_pool(n_workers=None):
    """初始化 Mechanical 实例池"""
    global _pool, _pool_size, _single_mech
    worker_num = n_workers or MECHANICAL_WORKERS

    if worker_num == 1:
        # 单实例 GUI 模式
        _single_mech = launch_mechanical(
            exec_file=ANSYS_EXE_PATH, batch=False,
            cleanup_on_exit=False, transport_mode="insecure"
        )
    else:
        # 多实例后台模式
        _pool = LocalMechanicalPool(
            worker_num, exec_file=ANSYS_EXE_PATH,
            restart_failed=True, transport_mode="insecure",
            batch=MECHANICAL_BATCH_MODE
        )
    _pool_size = worker_num

def shutdown_pool():
    """关闭所有实例"""
    global _pool, _pool_size, _single_mech
    if _single_mech:
        _single_mech.exit()
        _single_mech = None
    if _pool:
        _pool.exit()
        _pool = None
    _pool_size = 0
```

### 9.4 单任务执行与批量仿真入口

```python
def _run_analysis(mechanical, step_path, params_dict):
    """执行一次仿真，失败则记录"""
    design_keys = list(DESIGN_VARS.keys())
    step_path_abs = os.path.abspath(step_path).replace("\\", "\\\\")
    material_path_abs = os.path.abspath(str(MATERIAL_XML_PATH)).replace("\\", "\\\\")
    script = SCRIPT_TEMPLATE.replace("__STEP_PATH__", step_path_abs) \
                             .replace("__MATERIAL_PATH__", material_path_abs)
    mechanical.clear()
    try:
        output = mechanical.run_python_script(script)
        data = json.loads(output)
        if data.get("success"):
            result = {k: params_dict.get(k) for k in design_keys}
            result.update({
                "step_path": step_path,
                "mass_kg": data["mass_kg"],
                "max_deform_value": data["max_deform"]["value"],
                "max_stress_value": data["max_stress"]["value"],
                "success": True
            })
            _append_to_cache(result)
            return result
        else:
            _append_to_failed_cache(step_path, data.get("error", ""))
            return {k: params_dict.get(k) for k in design_keys}
    except Exception as e:
        # GRPC 连接错误不加入失败缓存（临时性）
        if not any(x in str(e) for x in ["UNAVAILABLE", "Connection reset"]):
            _append_to_failed_cache(step_path, str(e))
        return {k: params_dict.get(k) for k in design_keys}


def run_batch_simulation(step_paths, params_list, n_workers=None,
                         enable_discovery=None, discovery_hidden=None):
    """
    批量执行仿真。

    流程：
    1. 检查缓存，跳过已完成和已知失败的任务
    2. 单实例串行或多实例并行执行
    3. GRPC 通信失败自动重试
    4. 可选的 Discovery 体积计算
    5. 组装最终结果 DataFrame
    """
    cache = _load_cache()
    completed_steps = set(cache.keys())
    failed_steps = _load_failed_cache()

    # 过滤待执行任务
    new_step_paths, new_params = [], []
    for step, params in zip(step_paths, params_list):
        norm_step = step.lower()
        if norm_step not in completed_steps and norm_step not in failed_steps:
            new_step_paths.append(step)
            new_params.append(params)

    if new_step_paths:
        if _single_mech is None and _pool is None:
            init_pool(n_workers)

        if _single_mech is not None:
            # 单实例串行
            for step, params in zip(new_step_paths, new_params):
                res = _run_analysis(_single_mech, step, params)
                if res.get("success"):
                    cache[step.lower()] = res
        elif _pool is not None:
            # 多实例并行
            inputs = list(zip(new_step_paths, new_params))
            new_results = _pool.map(_run_analysis, inputs, progress_bar=True, wait=True)

            # GRPC 失败重试
            grpc_failures = [
                inputs[i] for i, r in enumerate(new_results)
                if not r.get("success") and "UNAVAILABLE" in r.get("error", "")
            ]
            if grpc_failures:
                retry_results = _pool.map(_run_analysis, grpc_failures, progress_bar=True, wait=True)
                new_results.extend(retry_results)

            for res in new_results:
                if res.get("success"):
                    cache[res["step_path"].lower()] = res

    # 组装最终结果
    final_results = []
    for step in step_paths:
        key = step.lower()
        if key in cache:
            final_results.append(cache[key].copy())
        else:
            idx = step_paths.index(step)
            err = params_list[idx].copy()
            err.update({"step_path": step, "success": False, "error": "仿真失败"})
            final_results.append(err)

    # Discovery 体积计算（可选）
    discovery_enabled = enable_discovery if enable_discovery is not None else DISCOVERY_ENABLED
    if discovery_enabled and final_results:
        from discovery.simulator import run_batch_volume_calculation
        successful_steps = [r["step_path"] for r in final_results if r.get("success")]
        if successful_steps:
            volume_results = run_batch_volume_calculation(successful_steps, hidden=discovery_hidden)
            volume_dict = {r["step_path"]: r.get("volume_mm3")
                           for r in volume_results if r.get("success")}
            for result in final_results:
                if result.get("success"):
                    result["volume_mm3"] = volume_dict.get(result["step_path"])
                else:
                    result["volume_mm3"] = None

    return pd.DataFrame(final_results)
```

---

## 10. NX 集成层

### 10.1 NX 同步客户端 — nx_client.py

基于 Socket 的同步通信客户端，支持自动重连和 NX 服务自动启动：

```python
# nx_integration/nx_client.py
import socket, json, subprocess, os, time
from config import NX_HOST, NX_PORT
from utils.logger import setup_logger

RETRY_INTERVAL = 5
CONNECT_TIMEOUT = 30
RECV_TIMEOUT = 3600  # NX 批量导出可能需要很长时间

def batch_export_to_nx(task_id, export_root, params_list, file_type="step"):
    """
    向 NX 服务发送批量导出请求。

    请求格式：
    {
        "type": "batch_doe",
        "task_id": "...",
        "export_root": "...",
        "file_type": "step",
        "params_list": [{...}, ...]
    }

    响应格式：
    {
        "task_id": "...",
        "global_status": "success/fail",
        "code": 0,
        "msg": "",
        "detail": [
            {"idx": 0, "params": {...}, "status": "success",
             "model_path": "...", "error_msg": ""},
            ...
        ]
    }
    """
    request = {
        "type": "batch_doe",
        "task_id": task_id,
        "export_root": export_root,
        "file_type": file_type,
        "params_list": params_list
    }

    attempt = 0
    while True:
        attempt += 1
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(CONNECT_TIMEOUT)
            sock.connect((NX_HOST, NX_PORT))
            sock.settimeout(360000)

            # 发送请求
            request_bytes = json.dumps(request, ensure_ascii=False).encode('utf-8')
            sock.sendall(request_bytes)
            sock.shutdown(socket.SHUT_WR)

            # 接收响应
            response_data = b""
            while True:
                chunk = sock.recv(8192)
                if not chunk:
                    break
                response_data += chunk

            return json.loads(response_data.decode('utf-8'))

        except ConnectionRefusedError:
            if attempt == 1 and os.path.exists(NX_SERVICE_BAT):
                subprocess.Popen([NX_SERVICE_BAT], creationflags=subprocess.CREATE_NEW_CONSOLE)
                time.sleep(10)
                continue
            time.sleep(RETRY_INTERVAL)
        except Exception as e:
            time.sleep(RETRY_INTERVAL)
        finally:
            if sock:
                sock.close()
```

### 10.2 NX 异步客户端 — nx_client_async.py

基于 `asyncio` 的高性能异步多实例客户端，支持连接池、LRU 负载均衡和任务队列。

**NX 服务实例管理：**

```python
class NXServiceInstance:
    """NX 服务实例"""

    def __init__(self, host, port, is_permanent=False):
        self.host = host
        self.port = port
        self.process = None        # 启动进程
        self.nx_pid = None         # NX 进程 PID
        self.is_running = False
        self.is_permanent = is_permanent
        self.last_used = 0
        self.is_busy = False

    async def start_service(self):
        """通过批处理文件启动 NX 服务"""
        bat_path = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                                "start_nx_service.bat"))
        self.process = subprocess.Popen(
            [bat_path, str(self.port)],
            creationflags=subprocess.CREATE_NEW_CONSOLE
        )
        self.is_running = True

        # 等待端口开放（最多 NX_STARTUP_MAX_WAIT 秒）
        waited = 0
        while waited < NX_STARTUP_MAX_WAIT:
            await asyncio.sleep(NX_STARTUP_WAIT_INTERVAL)
            waited += NX_STARTUP_WAIT_INTERVAL
            if await self.check_connection():
                await asyncio.sleep(NX_STARTUP_READY_DELAY)
                break

        # 获取 NX 进程 PID
        self.nx_pid = self._get_process_by_port(self.port)
        self.last_used = time.time()
        return True

    async def stop_service(self):
        """停止 NX 服务，先优雅终止再强制关闭"""
        if self.nx_pid:
            subprocess.run(['taskkill', '/PID', str(self.nx_pid)],
                          capture_output=True, timeout=NX_PROCESS_KILL_TIMEOUT)
            await asyncio.sleep(1)
            # 检查是否仍在运行，是则强制终止
            try:
                subprocess.run(['tasklist', '/FI', f'PID eq {self.nx_pid}'],
                             capture_output=True, timeout=NX_PROCESS_CHECK_TIMEOUT, check=True)
                subprocess.run(['taskkill', '/F', '/PID', str(self.nx_pid)],
                             capture_output=True, timeout=NX_PROCESS_KILL_TIMEOUT)
            except subprocess.CalledProcessError:
                pass
            self.nx_pid = None
            self.is_running = False

    async def check_connection(self):
        """纯异步连接检查"""
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port),
                timeout=NX_SOCKET_CONNECT_TIMEOUT
            )
            writer.close()
            return True
        except (asyncio.TimeoutError, OSError, ConnectionRefusedError):
            return False

    def _get_process_by_port(self, port):
        """通过 netstat 获取监听端口的进程 PID"""
        result = subprocess.run(
            ['netstat', '-ano'], capture_output=True, text=True,
            timeout=NX_NETSTAT_TIMEOUT
        )
        for line in result.stdout.split('\n'):
            if f':{port}' in line and 'LISTENING' in line:
                parts = line.split()
                return int(parts[-1]) if len(parts) >= 5 else None
        return None
```

**客户端连接池（LRU 负载均衡）：**

```python
class NXClientPool:
    """NX 客户端连接池，管理多个 NX 服务实例"""

    def __init__(self, host=NX_HOST, start_port=NX_START_PORT,
                 total_workers=NX_TOTAL_WORKERS):
        self.host = host
        self.start_port = start_port
        self.total_workers = total_workers
        self.instances = []
        self._initialized = False
        self._lock = asyncio.Lock()

    async def initialize(self, auto_start_permanent=True):
        """初始化实例池，扫描/启动 NX 服务"""
        port = self.start_port
        created_count = 0

        while created_count < self.total_workers:
            is_permanent = (created_count == 0)
            instance = NXServiceInstance(self.host, port, is_permanent)

            if NXServiceInstance.is_port_available(self.host, port):
                if is_permanent and auto_start_permanent:
                    await instance.start_service()
                self.instances.append(instance)
                created_count += 1
                port += 1
            else:
                if await instance.verify_nx_service():
                    # 端口已有 NX 服务在运行，复用
                    instance.is_running = True
                    self.instances.append(instance)
                    created_count += 1
                    port += 1
                else:
                    port += 1  # 被其他程序占用，跳过

        self._initialized = True

    async def get_available_instance(self):
        """获取可用实例（LRU 策略，跳过忙碌中的实例）"""
        async with self._lock:
            available = [inst for inst in self.instances
                        if inst.is_running and not inst.is_busy]
            if not available:
                raise RuntimeError("所有 NX 实例都在使用中")
            instance = sorted(available, key=lambda x: x.last_used)[0]
            instance.is_busy = True
            instance.update_last_used()
            return instance

    async def release_instance(self, instance):
        """释放实例"""
        async with self._lock:
            instance.is_busy = False

    async def close_temporary_instances(self):
        """关闭临时实例（保留常驻实例端口 9999）"""
        for inst in self.instances:
            if not inst.is_permanent:
                await inst.stop_service()
```

**批量导出主函数（任务队列 + 工作协程）：**

```python
async def batch_export_to_nx_async(task_id, export_root, params_list,
                                   file_type="step", batch_size=None,
                                   max_workers=None):
    """
    异步批量导出到 NX（任务队列 + 工作协程）

    流程：
    1. 初始化连接池
    2. 将参数列表分批放入 asyncio.Queue
    3. 启动 max_workers 个工作协程，从队列取任务并分配给可用实例
    4. 汇总结果，按原始索引排序
    """
    from nx_integration.nx_cache_manager import get_failure_cache

    pool = NXClientPool(total_workers=max_workers or NX_TOTAL_WORKERS)
    await pool.initialize()

    try:
        cache = get_failure_cache()
        task_queue = asyncio.Queue()

        # 分批放入队列
        for i in range(0, len(params_list), batch_size or NX_DEFAULT_BATCH_SIZE):
            await task_queue.put({
                'start_idx': i,
                'params_list': params_list[i:i + batch_size],
                'task_id': task_id,
                'export_root': export_root,
                'file_type': file_type,
            })

        all_details = []
        results_lock = asyncio.Lock()
        active_workers = max_workers
        workers_lock = asyncio.Lock()

        async def worker(worker_id):
            nonlocal active_workers
            while True:
                instance = None
                try:
                    instance = await pool.get_available_instance()
                    results = await process_batch_task(instance, cache, task_queue, worker_id)
                    if results is None:  # 队列为空
                        break
                    async with results_lock:
                        all_details.extend(results)
                    task_queue.task_done()
                except asyncio.CancelledError:
                    break
                finally:
                    if instance:
                        await pool.release_instance(instance)

            async with workers_lock:
                active_workers -= 1

        # 启动工作协程
        workers = [asyncio.create_task(worker(i)) for i in range(max_workers)]

        # 等待完成
        while not (task_queue.empty() and active_workers == 0):
            await asyncio.sleep(0.1)

        # 清理
        for w in workers:
            w.cancel()
        await asyncio.gather(*workers, return_exceptions=True)

        # 按原始索引排序
        all_details.sort(key=lambda x: x['idx'])
        success_count = sum(1 for d in all_details if d['status'] == 'success')
        fail_count = len(all_details) - success_count

        return {
            "task_id": task_id,
            "global_status": "success" if fail_count == 0 else "fail",
            "code": 0 if fail_count == 0 else 2001,
            "msg": f"成功 {success_count}, 失败 {fail_count}",
            "detail": all_details
        }
    finally:
        await pool.close_temporary_instances()
```

### 10.3 NX 失败缓存管理器 — nx_cache_manager.py

轻量级 CSV 缓存，记录 NX 导出失败的 STEP 文件，避免重复尝试：

```python
# nx_integration/nx_cache_manager.py
import os, csv
from pathlib import Path
from typing import Set, List, Dict
from config import NX_FAILURE_CACHE_FILE

class NXFailureCache:
    """NX 失败缓存管理器（客户端）"""

    def __init__(self, cache_file=None):
        self.cache_file = Path(cache_file or NX_FAILURE_CACHE_FILE)
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        self._cache = self._load_cache()

    def _load_cache(self) -> Set[str]:
        """从 CSV 加载失败文件名集合"""
        cache = set()
        if self.cache_file.exists():
            with open(self.cache_file, 'r', encoding='utf-8') as f:
                for row in csv.reader(f):
                    if row:
                        cache.add(row[0])
        return cache

    def is_failed(self, filename: str) -> bool:
        return filename in self._cache

    def add_failure(self, filename: str):
        if filename not in self._cache:
            self._cache.add(filename)
            self._save_cache()

    def filter_existing_params(self, params_list, task_id, export_root):
        """
        过滤已存在的 STEP 文件（跳过已导出成功的），返回需要处理的参数列表和索引
        """
        needed_params, needed_indices = [], []
        for idx, params in enumerate(params_list):
            filename = f"{task_id}_model_{idx}.step"
            model_path = os.path.join(export_root, filename)
            if os.path.exists(model_path):
                continue  # 文件已存在，跳过
            needed_params.append(params)
            needed_indices.append(idx)
        return needed_params, needed_indices

    def update_failures_from_response(self, response: Dict):
        """从 NX 服务响应更新失败缓存"""
        if 'detail' not in response:
            return
        for item in response['detail']:
            if item['status'] == 'fail':
                filename = os.path.basename(item.get('model_path', ''))
                if filename:
                    self.add_failure(filename)

# 全局单例
_global_cache = None

def get_failure_cache():
    global _global_cache
    if _global_cache is None:
        _global_cache = NXFailureCache()
    return _global_cache
```

---

## 11. Discovery 容积计算 — discovery/simulator.py

基于 ANSYS Discovery 的封闭腔体容积计算模块，支持多实例并行处理。通过 STEP 文件中面的 RGB 颜色自动识别封口面和底面。

### 11.1 容积计算脚本

```python
# discovery/simulator.py
import os, json, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from ansys.geometry.core import launch_modeler_with_discovery
from config import DISCOVERY_WORKERS, DISCOVERY_TRANSPORT_MODE, DISCOVERY_HIDDEN

DISCOVERY_VOLUME_SCRIPT = """
# 重置并打开 STEP 文件
File.ResetProject()
File.Open(r"{step_path}")

# 通过 RGB 颜色识别封口面和底面
SEAL_RGB = (246, 160, 104)    # 封口面 — 橙色
BOTTOM_RGB = (255, 102, 0)    # 底面 — 深橙色

seal_face = None
bottom_face = None
root = GetRootPart()

for body in root.GetAllBodies():
    for face in body.Faces:
        color = face.GetColor(None) if hasattr(face, 'GetColor') else None
        if color is not None:
            rgb = (color.R, color.G, color.B)
            if rgb == SEAL_RGB:
                seal_face = face
            elif rgb == BOTTOM_RGB:
                bottom_face = face
    if seal_face and bottom_face:
        break

if seal_face is None or bottom_face is None:
    raise Exception("未找到封口面或底面，请检查 RGB 颜色设置")

# 执行 VolumeExtract
selection = Selection.Create([seal_face])
secondarySelection = Selection.Create([bottom_face])
options = VolumeExtractOptions()
options.SeedPoint = bottom_face.EvalProportion(0.5, 0.5)
result_extract = VolumeExtract.Create(selection, secondarySelection, options)

if result_extract.Success and result_extract.CreatedVolumes:
    vol = result_extract.CreatedVolumes[0]
    volume_m3 = vol.Shape.Volume
    volume_mm3 = volume_m3 * 1e9
    result = {{"volume_mm3": volume_mm3, "success": True}}
else:
    raise Exception("容积提取失败")
"""
```

### 11.2 Discovery 实例池

```python
class DiscoveryPool:
    """Discovery 实例池，支持并行执行"""

    def __init__(self, n_workers=2, transport_mode="insecure", hidden=None):
        self.n_workers = n_workers
        self.transport_mode = transport_mode
        self.hidden = hidden if hidden is not None else DISCOVERY_HIDDEN
        self.instances = []
        self._initialize()

    def _initialize(self):
        """启动多个 Discovery 实例"""
        for i in range(self.n_workers):
            modeler = launch_modeler_with_discovery(
                transport_mode=self.transport_mode,
                hidden=self.hidden
            )
            self.instances.append(modeler)

    def map(self, func, tasks, progress_bar=False, wait=True):
        """使用 ThreadPoolExecutor 并行执行任务"""
        results = []
        with ThreadPoolExecutor(max_workers=self.n_workers) as executor:
            futures = {
                executor.submit(func, self.instances[i % self.n_workers], task): i
                for i, task in enumerate(tasks)
            }
            if wait:
                for future in as_completed(futures):
                    results.append(future.result())
        return results

    def close(self):
        for modeler in self.instances:
            modeler.close()
        self.instances.clear()


_pool = None
_pool_size = 0

def init_pool(n_workers=None, hidden=None):
    global _pool, _pool_size
    shutdown_pool()
    _pool = DiscoveryPool(
        n_workers or DISCOVERY_WORKERS,
        transport_mode=DISCOVERY_TRANSPORT_MODE,
        hidden=hidden
    )
    _pool_size = _pool.n_workers

def shutdown_pool():
    global _pool, _pool_size
    if _pool:
        _pool.close()
        _pool = None
        _pool_size = 0
```

### 11.3 体积计算执行与批量入口

```python
def _run_volume_calculation(modeler, step_path):
    """在指定的 Discovery 实例上执行体积计算"""
    step_path_abs = os.path.abspath(step_path).replace("\\", "\\\\")
    script = DISCOVERY_VOLUME_SCRIPT.format(step_path=step_path_abs)

    script_path = os.path.join(
        os.path.dirname(step_path) or os.getcwd(),
        f"_temp_volume_script_{os.getpid()}_{threading.get_ident()}.py"
    )

    try:
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(script)
        output_dict, _ = modeler.run_discovery_script_file(script_path)
        return {
            "step_path": step_path,
            "volume_mm3": float(output_dict["volume_mm3"]),
            "success": True
        }
    except Exception as e:
        return {"step_path": step_path, "success": False, "error": str(e)}
    finally:
        if os.path.exists(script_path):
            os.remove(script_path)


def run_batch_volume_calculation(step_paths, n_workers=None, hidden=None):
    """
    批量执行体积计算。

    使用 DiscoveryPool 并行处理多个 STEP 文件，
    每个实例处理一个任务，循环分配。
    """
    if _pool is None:
        init_pool(n_workers, hidden)

    results = _pool.map(_run_volume_calculation, step_paths,
                        progress_bar=True, wait=True)
    return results
```

---

## 12. 通用工具层

### 12.1 日志配置 — utils/logger.py

```python
# utils/logger.py
import logging
from pathlib import Path
from config import LOG_DIR, LOG_LEVEL

def setup_logger(name: str, log_file: Path = None):
    """
    创建带控制台和文件输出的日志器。

    控制台用于实时查看，文件用于持久化记录。
    日志格式：时间戳 - 模块名 - 级别 - 消息
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, LOG_LEVEL))

    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # 控制台输出
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    # 文件输出
    if log_file is None:
        log_file = LOG_DIR / f"{name}.log"
    log_file = Path(log_file) if not isinstance(log_file, Path) else log_file
    log_file.parent.mkdir(parents=True, exist_ok=True)

    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
```

### 12.2 计时工具 — utils/timer.py

提供 `TimerManager` 类和 `time_context` / `async_time_context` 上下文管理器，支持嵌套计时和 CSV 记录：

```python
# utils/timer.py
import time, functools, csv, asyncio
from contextlib import contextmanager, asynccontextmanager
from pathlib import Path
from threading import Lock
from datetime import datetime

class TimerManager:
    """计时管理器，支持嵌套计时和 CSV 持久化"""

    def __init__(self, csv_path=None):
        self.csv_path = csv_path or "logs/timing_records.csv"
        self.records = []
        self.lock = Lock()
        self._ensure_csv_file()

    def _ensure_csv_file(self):
        Path(self.csv_path).parent.mkdir(parents=True, exist_ok=True)
        if not Path(self.csv_path).exists():
            with open(self.csv_path, 'w', newline='', encoding='utf-8') as f:
                csv.writer(f).writerow(
                    ['timestamp', 'function_name', 'elapsed_time',
                     'iteration', 'extra_info']
                )

    def record(self, function_name, elapsed_time, iteration=None, extra_info=None):
        with self.lock:
            record = {
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f'),
                'function_name': function_name,
                'elapsed_time': elapsed_time,
                'iteration': iteration or '',
                'extra_info': extra_info or ''
            }
            self.records.append(record)
            with open(self.csv_path, 'a', newline='', encoding='utf-8') as f:
                csv.writer(f).writerow([
                    record['timestamp'], record['function_name'],
                    f"{record['elapsed_time']:.4f}",
                    record['iteration'], record['extra_info']
                ])

timer_manager = TimerManager()


@contextmanager
def time_context(function_name, iteration=None, extra_info=None):
    """同步计时上下文管理器"""
    start_time = time.time()
    try:
        yield
    finally:
        elapsed = time.time() - start_time
        timer_manager.record(function_name, elapsed, iteration, extra_info)


@asynccontextmanager
async def async_time_context(function_name, iteration=None, extra_info=None):
    """异步计时上下文管理器"""
    start_time = time.time()
    try:
        yield
    finally:
        elapsed = time.time() - start_time
        timer_manager.record(function_name, elapsed, iteration, extra_info)
```

### 12.3 文件工具 — utils/file_utils.py

轻量级文件操作辅助函数，封装目录创建和文件安全删除：

```python
# utils/file_utils.py
import os
from pathlib import Path

def ensure_dir(path: Path):
    """确保目录存在，若不存在则创建"""
    path.mkdir(parents=True, exist_ok=True)

def safe_remove(file_path: Path):
    """安全删除文件，不存在也不报错"""
    try:
        file_path.unlink()
    except FileNotFoundError:
        pass
```

### 12.4 变量校验 — utils/validation.py

设计变量名校验接口（当前为占位函数，待接入 NX 表达式名称查询后完善）：

```python
# utils/validation.py
from typing import List

def validate_vars_against_nx(var_names: List[str], nx_client):
    """
    向 NX 服务发送检查请求，返回缺失的变量名列表。
    nx_client 需实现 get_expression_names() 方法。
    """
    missing = []
    return missing
```

---

---
*本文档覆盖的源文件：`config.py`, `main.py`, `apis/doe_api.py`, `apis/adaptive_api.py`, `sampling/lhs_sampler.py`, `sampling/surrogate_training.py`, `sampling/saea_optimizer.py`, `sampling/adaptive_strategies.py`, `mechanical/simulator.py`, `nx_integration/nx_client.py`, `nx_integration/nx_client_async.py`, `nx_integration/nx_cache_manager.py`, `discovery/simulator.py`, `utils/logger.py`, `utils/timer.py`, `utils/file_utils.py`, `utils/validation.py`。*
