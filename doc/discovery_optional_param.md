# Discovery 容积计算 - 可选参数使用指南

## 📋 概述

Discovery 容积计算现在支持**可选参数**，可以在不同场景下灵活控制是否计算容积，从而节省时间。

## ⚙️ 配置方式

### 方式 1：在 config.py 中设置全局默认值

```python
# config.py

# 开发/调试阶段：禁用容积计算，节省时间
DISCOVERY_ENABLED = False

# 生产/优化阶段：启用容积计算
DISCOVERY_ENABLED = True
```

### 方式 2：在调用时动态控制

```python
from apis.doe_api import run_doe_batch

# 使用 config.py 中的默认设置
run_doe_batch(n_samples=10)
# 或
run_doe_batch(n_samples=10, enable_discovery=None)

# 强制启用容积计算（覆盖 config.py）
run_doe_batch(n_samples=10, enable_discovery=True)

# 强制禁用容积计算（覆盖 config.py）
run_doe_batch(n_samples=10, enable_discovery=False)
```

## 🎯 使用场景

### 场景 1：快速测试/调试
```python
# 禁用容积计算，节省时间
run_doe_batch(n_samples=5, enable_discovery=False)
```

### 场景 2：生产环境/优化分析
```python
# 启用容积计算，获取完整数据
run_doe_batch(n_samples=100, enable_discovery=True)
```

### 场景 3：直接调用仿真函数
```python
from mechanical.simulator import run_batch_simulation

results_df = run_batch_simulation(
    step_paths=['path1.step', 'path2.step'],
    params_list=[params1, params2],
    n_workers=4,
    enable_discovery=False  # 禁用容积计算
)
```

## 📊 性能对比

假设 100 个样本：

| 配置 | 耗时 | 说明 |
|------|------|------|
| 禁用容积计算 | 10-20 分钟 | 仅 Mechanical 仿真 |
| 启用容积计算 | 15-30 分钟 | Mechanical + Discovery |

**时间节省**：禁用容积计算可节省约 **30-50%** 的时间

## 🔧 参数优先级

```
调用参数 > config.py 配置
```

- `enable_discovery=True`  → 强制启用
- `enable_discovery=False` → 强制禁用  
- `enable_discovery=None`  → 使用 config.py 中的 `DISCOVERY_ENABLED`

## 💡 推荐做法

1. **在 config.py 中设置默认值**（根据项目阶段调整）
2. **特殊情况下在调用时覆盖**（如快速测试）

### 示例：项目不同阶段的配置

```python
# 阶段 1：参数调试
# config.py: DISCOVERY_ENABLED = False
run_doe_batch(n_samples=10)  # 快速验证参数

# 阶段 2：初始 DOE
# config.py: DISCOVERY_ENABLED = False
run_doe_batch(n_samples=60)  # 快速生成初始样本

# 阶段 3：优化分析
# config.py: DISCOVERY_ENABLED = True
run_doe_batch(n_samples=10, enable_discovery=True)  # 获取容积数据

# 阶段 4：最终验证
# config.py: DISCOVERY_ENABLED = True
run_doe_batch(n_samples=5)  # 使用默认配置
```

## 📝 API 文档

### run_doe_batch()

```python
def run_doe_batch(
    n_samples: int = None,
    export_root: str = None,
    n_workers: int = None,
    enable_discovery: bool = None
) -> pd.DataFrame:
    """
    执行完整的 DOE 流程
    
    Args:
        n_samples: 采样数量
        export_root: 导出根目录
        n_workers: 并行工作数
        enable_discovery: 是否启用 Discovery 体积计算
                          None: 使用 config.py 中的 DISCOVERY_ENABLED
                          True: 强制启用
                          False: 强制禁用
    
    Returns:
        包含仿真结果的 DataFrame，成功时包含 volume_mm3 列
    """
```

### run_batch_simulation()

```python
def run_batch_simulation(
    step_paths: List[str],
    params_list: List[Dict],
    n_workers: int = None,
    timeout: int = None,
    enable_discovery: bool = None
) -> pd.DataFrame:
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
    
    Returns:
        包含仿真结果的 DataFrame，成功时包含 volume_mm3 列
    """
```

## 🧪 测试示例

运行示例查看详细用法：

```bash
python test/example_discovery_usage.py
```

## ⚠️ 注意事项

1. **许可证限制**：Discovery 需要独立的许可证，如果许可证不足，建议禁用
2. **时间成本**：容积计算会增加 30-50% 的总耗时
3. **数据完整性**：禁用容积计算时，`volume_mm3` 列会填充 `None`
4. **日志输出**：系统会记录是否启用容积计算，便于调试

## 📚 相关文件

- [config.py](../config.py) - 全局配置
- [mechanical/simulator.py](../mechanical/simulator.py) - 仿真入口
- [apis/doe_api.py](../apis/doe_api.py) - DOE API
- [discovery/simulator.py](../discovery/simulator.py) - Discovery 模块