# Discovery 窗口显示控制 - 完整指南

## 📋 概述

Discovery 窗口显示控制允许你灵活控制 Discovery 界面的显示/隐藏，适应不同的使用场景。

## ⚙️ 配置方式

### 方式 1：在 config.py 中设置全局默认值

```python
# config.py

# 显示窗口（适合调试）
DISCOVERY_HIDDEN = False

# 隐藏窗口（适合生产）
DISCOVERY_HIDDEN = True
```

### 方式 2：在调用时动态控制

```python
from apis.doe_api import run_doe_batch

# 使用 config.py 中的默认设置
run_doe_batch(n_samples=10, enable_discovery=True)
# 或
run_doe_batch(n_samples=10, enable_discovery=True, discovery_hidden=None)

# 显示窗口（覆盖 config.py）
run_doe_batch(n_samples=10, enable_discovery=True, discovery_hidden=False)

# 隐藏窗口（覆盖 config.py）
run_doe_batch(n_samples=10, enable_discovery=True, discovery_hidden=True)
```

## 🎯 使用场景

### 场景 1：开发/调试阶段
```python
# 显示窗口，便于查看计算过程
run_doe_batch(n_samples=5, enable_discovery=True, discovery_hidden=False)
```

### 场景 2：生产/批量计算
```python
# 隐藏窗口，后台运行，节省资源
run_doe_batch(n_samples=100, enable_discovery=True, discovery_hidden=True)
```

### 场景 3：服务器运行
```python
# 无图形界面环境，必须隐藏窗口
run_doe_batch(n_samples=50, enable_discovery=True, discovery_hidden=True)
```

### 场景 4：演示和教学
```python
# 显示窗口，便于演示
run_doe_batch(n_samples=3, enable_discovery=True, discovery_hidden=False)
```

## 📊 性能对比

| 配置 | 资源占用 | 适用场景 |
|------|---------|---------|
| 显示窗口（hidden=False） | 较高（需要渲染） | 调试、演示、验证 |
| 隐藏窗口（hidden=True） | 较低（后台运行） | 生产、批量、服务器 |

**资源节省**：隐藏窗口可节省约 **20-30%** 的内存和 GPU 资源

## 🔧 参数优先级

```
调用参数 > config.py 配置
```

- `discovery_hidden=False`  → 显示窗口
- `discovery_hidden=True`   → 隐藏窗口
- `discovery_hidden=None`   → 使用 config.py 中的 `DISCOVERY_HIDDEN`

## 💡 推荐做法

### 开发阶段
```python
# config.py
DISCOVERY_ENABLED = False   # 禁用容积计算，快速调试
DISCOVERY_HIDDEN = False    # 显示窗口，便于调试
```

### 测试阶段
```python
# config.py
DISCOVERY_ENABLED = True    # 启用容积计算
DISCOVERY_HIDDEN = False    # 显示窗口，验证结果

# 临时隐藏窗口测试
run_doe_batch(n_samples=10, discovery_hidden=True)
```

### 生产阶段
```python
# config.py
DISCOVERY_ENABLED = True    # 启用容积计算
DISCOVERY_HIDDEN = True     # 隐藏窗口，节省资源
```

## 📝 API 文档

### run_doe_batch()

```python
def run_doe_batch(
    n_samples: int = None,
    export_root: str = None,
    n_workers: int = None,
    enable_discovery: bool = None,
    discovery_hidden: bool = None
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
        discovery_hidden: Discovery 窗口显示模式
                          None: 使用 config.py 中的 DISCOVERY_HIDDEN
                          False: 显示窗口
                          True: 隐藏窗口后台运行
    
    Returns:
        包含仿真结果的 DataFrame
    """
```

### run_batch_simulation()

```python
def run_batch_simulation(
    step_paths: List[str],
    params_list: List[Dict],
    n_workers: int = None,
    timeout: int = None,
    enable_discovery: bool = None,
    discovery_hidden: bool = None
) -> pd.DataFrame:
    """
    批量执行仿真
    
    Args:
        step_paths: STEP 文件路径列表
        params_list: 参数列表
        n_workers: 并行工作数
        timeout: 超时时间
        enable_discovery: 是否启用 Discovery 体积计算
        discovery_hidden: Discovery 窗口显示模式
    
    Returns:
        包含仿真结果的 DataFrame
    """
```

## 🧪 测试示例

运行示例查看详细用法：

```bash
python test/example_discovery_hidden.py
```

## 📚 完整参数组合

### 组合 1：快速调试
```python
run_doe_batch(
    n_samples=5,
    enable_discovery=False,      # 禁用容积计算
    discovery_hidden=None        # 不涉及窗口
)
```

### 组合 2：验证结果
```python
run_doe_batch(
    n_samples=10,
    enable_discovery=True,       # 启用容积计算
    discovery_hidden=False       # 显示窗口
)
```

### 组合 3：批量计算
```python
run_doe_batch(
    n_samples=100,
    enable_discovery=True,       # 启用容积计算
    discovery_hidden=True        # 隐藏窗口
)
```

### 组合 4：服务器运行
```python
# config.py
DISCOVERY_ENABLED = True
DISCOVERY_HIDDEN = True

run_doe_batch(n_samples=200)  # 使用默认配置
```

## ⚠️ 注意事项

1. **图形界面依赖**：显示窗口需要图形界面支持，服务器环境可能不支持
2. **资源占用**：显示窗口会占用更多内存和 GPU 资源
3. **许可证**：窗口显示不影响许可证使用
4. **日志输出**：系统会记录窗口显示状态，便于调试

## 🔍 日志输出示例

```
正在启动 2 个 Discovery 实例（hidden=False）...
Discovery 实例 1/2 启动成功
Discovery 实例 2/2 启动成功
开始批量体积计算，共 50 个文件，使用 2 个实例（hidden=False）...
```

或

```
正在启动 2 个 Discovery 实例（hidden=True）...
Discovery 实例 1/2 启动成功
Discovery 实例 2/2 启动成功
开始批量体积计算，共 50 个文件，使用 2 个实例（hidden=True）...
```

## 📖 相关文档

- [discovery_optional_param.md](discovery_optional_param.md) - 容积计算可选参数
- [config.py](../config.py) - 全局配置
- [discovery/simulator.py](../discovery/simulator.py) - Discovery 模块
- [mechanical/simulator.py](../mechanical/simulator.py) - 仿真入口
- [apis/doe_api.py](../apis/doe_api.py) - DOE API

## 🎓 最佳实践

1. **开发环境**：`DISCOVERY_HIDDEN = False`，便于调试
2. **测试环境**：`discovery_hidden=False`，验证结果
3. **生产环境**：`DISCOVERY_HIDDEN = True`，节省资源
4. **临时调试**：在调用时设置 `discovery_hidden=False`
5. **批量计算**：始终使用 `discovery_hidden=True`

## 📞 常见问题

### Q: 为什么窗口显示会影响性能？
A: 显示窗口需要渲染图形界面，占用额外的内存和 GPU 资源。

### Q: 服务器环境如何使用？
A: 设置 `DISCOVERY_HIDDEN = True` 或调用时指定 `discovery_hidden=True`。

### Q: 能否同时运行多个 Discovery 实例？
A: 可以，系统支持并行运行多个实例（默认 2 个）。

### Q: 窗口显示会影响计算结果吗？
A: 不会，窗口显示只影响界面渲染，不影响计算逻辑和结果。