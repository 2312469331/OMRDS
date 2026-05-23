以下是为该项目编写的 `README.md` 文档，涵盖了项目简介、目录结构、安装配置、使用方法和API说明。请根据实际路径和版本号微调。


# AutoSim — 注塑件强化学习仿真自动化框架

基于 **拉丁超立方采样（LHS）** + **NX 参数化建模** + **ANSYS Mechanical 批量仿真** 的自动化优化循环系统。支持自定义任意数量设计变量，采用任务队列和工作池实现高效并行仿真，并允许基于已有结果的自适应加点迭代（如代理模型、空间填充等）。

## ✨ 主要特性

- 🎯 **参数泛化**：支持任意数量的设计变量（如加强筋高度、厚度、角度等），只需在配置文件中定义名称、范围和单位。
- 🔁 **自动采样**：内置拉丁超立方采样（LHS）生成初始DOE点，并提供可扩展的自适应加点策略接口。
- 🧩 **解耦通信**：通过 Socket + JSON 与常驻 NX 服务通信，避免重复启动 NX（将启动半分钟降至毫秒级响应）。
- ⚙️ **并行仿真**：基于 `LocalMechanicalPool` 并行运行多个 Mechanical 实例，动态任务队列实现负载均衡。
- 📈 **迭代优化**：支持“仿真→结果分析→生成新点→再仿真”闭环，每轮可自定义加点数量。
- 🗂️ **轻量数据管理**：使用 CSV 存储所有设计点和仿真结果，便于查看和后处理，同时可通过 `threading.Lock` 实现线程安全追加。

## 📁 项目目录结构
```text
AutoSimProject/
├── README.md
├── requirements.txt
├── config.py                     # 全局配置（变量、路径、并行数等）
├── main.py                       # 主控入口（DOE + 自适应迭代）
│
├── apis/                         # 对外API
│   ├── __init__.py
│   ├── doe_api.py                # run_doe_batch()
│   └── adaptive_api.py           # run_adaptive_points()
│
├── nx_integration/               # NX集成模块
│   ├── __init__.py
│   ├── nx_client.py              # 批量导出客户端（Socket）
│   ├── nx_service.py             # NX常驻服务端（IronPython，在NX中运行）
│   └── start_nx_service.bat      # 启动NX服务的批处理
│
├── mechanical/                   # Mechanical仿真模块
│   ├── __init__.py
│   └── simulator.py              # 并行仿真 run_batch_simulation()
│
├── sampling/                     # 采样与加点策略
│   ├── __init__.py
│   ├── lhs_sampler.py            # 拉丁超立方采样
│   ├── adaptive_strategies.py    # 加点策略（当前提供LHS最大最小距离）
│   └── variable_utils.py         # 变量辅助函数
│
├── utils/                        # 通用工具
│   ├── __init__.py
│   ├── logger.py                 # 统一日志配置
│   ├── file_utils.py             # 目录/文件操作
│   └── validation.py             # 变量校验（如检查NX表达式是否存在）
│
├── data/                         # 运行时数据（自动创建）
│   ├── step_files/               # NX导出的STEP文件
│   ├── results.csv               # 所有仿真结果汇总
│   └── design_points.csv         # 设计点存档
│
└── logs/                         # 日志目录
    ├── main.log
    ├── nx_client.log
    └── mechanical.log
```

## 🔧 环境要求

- **操作系统**：Windows（因为NX和ANSYS Mechanical仅支持Windows）
- **NX**：Siemens NX 12.0 或更高版本（需包含NXOpen Python API）
- **ANSYS Mechanical**：2021 R2 或更高版本（需授权）
- **Python**：3.8～3.10（推荐3.9）
- **Python 包**：见 `requirements.txt`

## 📦 安装步骤

### 1. 克隆或创建项目文件夹
```bash
git clone <your-repo-url> AutoSimProject
cd AutoSimProject
```

### 2. 创建虚拟环境（推荐）
```bash
python -m venv venv
venv\Scripts\activate
```

### 3. 安装依赖
```bash
pip install -r requirements.txt
```

### 4. 配置 ANSYS Mechanical 路径
- 打开 `config.py`，设置 `ANSYS_EXE_PATH` 为你的 `AnsysWBU.exe` 实际路径。
  ```python
  ANSYS_EXE_PATH = r"C:/Program Files/ANSYS Inc/v261/aisol/bin/winx64/AnsysWBU.exe"
  ```

### 5. 准备 NX 参数化模板
- 在 NX 中创建一个部件，建立 **与 `config.DESIGN_VARS` 中变量名完全一致** 的表达式（如 `rib_h`, `rib_w`, …）。
- 将该部件保存为固定路径（例如 `D:/model/template.prt`），并修改 `nx_service.py` 中的 `template_path` 变量。

### 6. 启动 NX 常驻服务
- 双击 `nx_integration/start_nx_service.bat`，或手动进入NX安装目录下的Python环境运行：
  ```bash
  cd nx_integration
  "C:\Program Files\Siemens\NX\UGII\python\python.exe" nx_service.py
  ```
- 保持该窗口打开，显示 `NX Server listening on localhost:9999` 即成功。

## 🚀 快速开始

### 运行完整优化循环（DOE + 自适应加点）

```bash
python main.py
```

该脚本将自动：
1. 根据 `config.py` 中的变量范围生成 60 个 LHS 样本。
2. 通过 NX 服务批量导出 STEP 文件。
3. 启动 4 个 Mechanical 实例并行仿真。
4. 将结果保存到 `data/results.csv`。
5. 基于已有结果生成 10 个新点（拉丁超立方补充策略），重复步骤 2~4，共 5 轮。

### 仅运行初始 DOE（不加点）

```python
from apis.doe_api import run_doe_batch

df = run_doe_batch(n_samples=60)
print(df.head())
```

### 仅运行一轮自适应加点

```python
import pandas as pd
from apis.adaptive_api import run_adaptive_points

existing = pd.read_csv("data/results.csv")
new = run_adaptive_points(existing, n_points=10)
new.to_csv("new_points.csv", index=False)
```

## ⚙️ 核心配置说明 (`config.py`)

| 变量名 | 说明 |
|--------|------|
| `DESIGN_VARS` | 设计变量字典，键为变量名（与NX表达式一致），值为 `(min, max, unit)` 元组。 |
| `NX_HOST`, `NX_PORT` | NX 服务地址和端口（默认 localhost:9999）。 |
| `ANSYS_EXE_PATH` | Mechanical 可执行文件路径。 |
| `MECHANICAL_WORKERS` | 并行 Mechanical 实例数（不超过许可证数量）。 |
| `DOE_SAMPLES` | 初始拉丁超立方样本数。 |
| `ADAPTIVE_POINTS_PER_ITER` | 每轮加点数量。 |
| `ADAPTIVE_MAX_ITER` | 最大加点轮数。 |

## 📡 NX 通信协议（统一报文）

### 请求格式（主控 → NX）
```json
{
  "type": "batch_doe",
  "task_id": "20250506_001",
  "export_root": "D:/sim_models/doe_batch/",
  "file_type": "step",
  "params_list": [
    {"rib_h": 12.0, "rib_w": 2.5, ...},
    ...
  ]
}
```

### 响应格式（NX → 主控）
```json
{
  "task_id": "20250506_001",
  "global_status": "success",
  "code": 0,
  "msg": "",
  "detail": [
    {"idx": 0, "params": {...}, "status": "success", "model_path": "...", "error_msg": ""},
    ...
  ]
}
```

错误码体系见源码中的注释。

## 🧪 扩展与自定义

### 1. 添加新设计变量
- 在 `config.py` 的 `DESIGN_VARS` 中添加新条目。
- 在 NX 模板部件中创建同名的表达式，并关联到几何特征。
- 运行代码即可，其他模块自动适配。

### 2. 更换加点策略
- 在 `sampling/adaptive_strategies.py` 中实现新函数（如基于高斯过程的 Expected Improvement）。
- 在 `adaptive_api.py` 的 `run_adaptive_points` 中调用新函数。

### 3. 修改求解类型（如模态分析、热分析）
- 编辑 `mechanical/simulator.py` 中的 IronPython 脚本，替换 `AddEquivalentStress()` 和 `AddTotalDeformation()` 为所需结果对象。

## 🐛 常见问题

**Q: NX 服务启动后，客户端连接超时？**  
A: 检查防火墙是否允许 9999 端口；确认 `config.py` 中的 `NX_HOST` 与服务器实际IP一致（本地用 `localhost`）。

**Q: Mechanical 抛出 “No valid licenses available”**  
A: 减少 `MECHANICAL_WORKERS` 数值，或确认你的许可证支持并行多个实例。

**Q: 部分样本仿真失败，但整体流程继续运行？**  
A: 每个样本的异常会被捕获并记录日志，主控不会中断。失败样本不会影响其他任务。

**Q: 如何从已有 CSV 恢复未完成的批次？**  
A: `main.py` 中可添加断点续算逻辑：读取 `results.csv` 已完成的 sample_id，过滤出未完成的 STEP 文件重新入队。该功能可按需扩展。

## 📄 许可证

本项目仅供内部研究和学习使用。涉及的商业软件（NX、ANSYS）请遵循各自授权协议。

## 🤝 贡献与支持

如有问题或改进建议，请在项目中提交 Issue 或联系维护者。

---
**愿你的优化循环永不中断！** 🚀
```

请将上述内容保存为项目根目录下的 `README.md` 文件，并根据实际使用的NX/ANSYS版本号及路径进行适当调整。