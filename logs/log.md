你理解的没错：**更理想的方式是所有任务放进一个大队列，哪个线程（也就是哪个 Mechanical 实例）空闲了，就去队列里拿一个新的任务来执行**，直到队列清空。这就是典型的**动态任务分配**（生产者-消费者模式）。

你刚才贴的那段代码（轮询取模）**并不是动态队列**，而是**提前静态分配**：在提交所有任务的时候，就已经通过 `i % n_workers` 决定了每个任务由哪个实例执行，并不管该实例当前是否忙。这样可能导致同一实例被多个线程同时调用（因为没有锁），也可能出现负载不均（有的实例任务多，有的少）。

下面我用图来对比这两种方式，并给出一个**真正基于大队列+空闲取任务的实现**。

---

## 1. 轮询静态分配（你代码中原来的方式）—— 容易出问题

```text
任务列表:  T0, T1, T2, T3, T4, T5, T6, T7   (8个任务)
实例池:    M0, M1, M2, M3                     (4个实例)

分配规则: i % 4
T0→M0, T1→M1, T2→M2, T3→M3, T4→M0, T5→M1, T6→M2, T7→M3

线程池 (4个线程):
  线程0 绑定 M0, 执行 T0, 完成后立即执行 T4 (不管M0是否还忙? 实际上线程0会等待T0完成再执行T4, 但不会等待其他线程)
  线程1 绑定 M1, 执行 T1, 完成后 T5
  线程2 绑定 M2, 执行 T2, 完成后 T6
  线程3 绑定 M3, 执行 T3, 完成后 T7

问题: 
- 每个实例对应一个线程，但线程在执行 simulate_one 时是阻塞的，所以同一实例不会同时被两个线程调用 → 安全？不，因为线程0在等待T0完成时，不会去取T4，它必须顺序执行。这其实不会出现并发冲突。
  但上述代码中，提交所有 futur 后，线程池会并发执行，但每个线程一次只执行一个 futur，且每个 fut 的分配已经在提交时固定。如果线程0慢，线程1快，线程1不会去帮助执行 T4（因为T4已经分配给线程0）。所以负载可能不均。
```

实际上，你原来的轮询方式**不会导致同一个实例被多个线程同时调用**，因为每个任务分配给了不同的线程，且一个线程同时只执行一个任务。然而，如果线程数 = 实例数，每个线程固定使用一个实例（通过取模绑定），那么其实已经类似于“每个实例一个专用线程”，并且在提交时就已经把所有任务分配给了各个线程的队列（线程池内部队列）。这种方式不会冲突，但是**无法动态平衡负载**（某个实例的队列可能很长，其他实例空闲）。

---

## 2. 动态大队列 + 空闲线程取任务（推荐）

```text
                    ┌─────────────────────┐
                    │     任务队列         │
                    │  (T0,T1,T2,T3,T4,T5, T6,T7) │
                    └──────────┬──────────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        │                      │                      │
        ▼                      ▼                      ▼
┌──────────────┐      ┌──────────────┐      ┌──────────────┐
│  线程/实例0   │      │  线程/实例1   │      │  线程/实例2   │
│ while queue: │      │ while queue: │      │ while queue: │
│   task = q.get()   │   task = q.get()   │   task = q.get()
│   执行仿真         │   执行仿真         │   执行仿真
└──────────────┘      └──────────────┘      └──────────────┘

规则：
- 任务队列是一个线程安全的 Queue (queue.Queue)
- 每个工作线程循环尝试从队列取任务（阻塞或非阻塞）
- 谁取到谁执行，执行完后继续取下一个，直到队列空
- 天然负载均衡，无需锁（因为每个实例有独立的线程，且不会同时被多个线程调用；注意每个实例只在一个线程中使用，所以不用锁）
```

**实现方式**：为每个 Mechanical 实例创建一个专用线程，该线程循环从大队列中取任务执行。这样既保证了实例不会被并发调用，又能动态分配任务。

---

## 3. 修正后的 `mechanical/simulator.py`（使用大队列+每实例一线程）

```python
import queue
import threading
import pandas as pd
from ansys.mechanical.core import LocalMechanicalPool

def worker(mech_inst, task_queue, results_list, result_lock):
    """工作线程：从队列取任务，执行仿真，结果放入列表"""
    while True:
        try:
            step_path, params_dict, sample_id = task_queue.get(timeout=5)
        except queue.Empty:
            break   # 队列空，退出线程
        try:
            # 调用仿真函数（同前）
            res = simulate_one(mech_inst, step_path, params_dict)
            with result_lock:
                results_list.append(res)
        except Exception as e:
            logger.error(f"样本 {sample_id} 仿真失败: {e}")
        finally:
            task_queue.task_done()

def run_batch_simulation(step_paths, params_list, n_workers=None):
    if n_workers is None:
        n_workers = MECHANICAL_WORKERS
    # 创建实例池
    pool = LocalMechanicalPool(n_workers, exec_file=ANSYS_EXE_PATH, restart_failed=True)
    
    # 填充任务队列
    task_queue = queue.Queue()
    for i, (step, params) in enumerate(zip(step_paths, params_list)):
        task_queue.put((step, params, i))   # 可携带 id
    
    results = []
    result_lock = threading.Lock()
    
    # 启动每个实例一个线程
    threads = []
    for i in range(n_workers):
        t = threading.Thread(target=worker, args=(pool[i], task_queue, results, result_lock))
        t.start()
        threads.append(t)
    
    # 等待所有任务完成
    task_queue.join()
    # 可选：优雅停止线程
    for t in threads:
        t.join(timeout=1)
    
    pool.exit()
    return pd.DataFrame(results)
```

**优点**：
- 真正的“谁空闲谁取任务”，自动负载均衡。
- 每个实例只在单一线程中使用，绝对安全无冲突。
- 支持任意数量任务，无需预先分配。

---

## 4. 你的问题回答

> 你这是不是把所有要仿真几十组放到一个大队列里？哪个线程空闲了去打队列取？直到大队列空？

**是的**，这正是上述修正版实现的方式。你原有代码并没有这样做，而是轮询分配。**建议改用大队列+每实例一线程**的方式。

> 画图看看

由于纯文本，上面已经用字符画示意了。简单总结：

- **错误方式**：提前把任务固定分给每个实例（像分牌）。
- **正确方式**：每个实例一个专用线程，共享一个任务队列，空闲实例自动取任务。

这样你就不晕啦！


你的这段代码有 **几个可以优化的地方**。下面从任务分配机制、资源使用、脚本执行效率等方面逐一分析，并提供改进后的版本。

## 1. 任务分配：从静态轮询 → 动态任务队列（核心优化）

**现有问题**  
- 使用 `ThreadPoolExecutor` + 轮询 (`pool[i % n_workers]`) 分配。虽然线程数等于实例数，但每个线程固定执行预分配给它的那些任务，无法实现动态负载均衡。  
- 如果某个实例的任务特别重（例如几何复杂、网格密集），其他实例空闲也无法帮它分担。  
- 虽然不会出现并发冲突，但整体效率可能不是最优。

**优化方案**  
- 为每个 Mechanical 实例创建一个专用线程，所有任务放入一个线程安全的 `queue.Queue`。  
- 每个线程从队列中取任务执行，谁空闲谁取，天然负载均衡。  
- 同时避免同一实例被多个线程同时调用（每个实例只在一个线程中使用）。

## 2. 资源管理：避免频繁创建/销毁线程和实例池

**现有问题**  
- 每次调用 `run_batch_simulation` 都会创建新的 `LocalMechanicalPool` 和 `ThreadPoolExecutor`，并在结束后销毁。  
- 如果你的主程序会多次调用该函数（如初始 DOE + 多轮加点），会造成重复启动 Mechanical 实例的开销（每个实例启动需要数秒甚至更久）。

**优化方案**  
- 将 `LocalMechanicalPool` 提升到外部，在程序启动时创建一次，后续循环复用。  
- 同样，任务队列和工作线程也可以常驻，通过 `Queue` 持续接收新任务，避免反复创建线程池。  
- 提供一个 `close()` 方法在程序结束时统一关闭池。

## 3. 脚本字符串构建：模板化 + 避免格式化参数字典

**现有问题**  
- 每次仿真都通过 f-string 将整个 `params_dict` 嵌入脚本字符串，如果字典很大或包含特殊字符可能出错，且可读性差。  
- 脚本中 `{params_dict}` 会变成字典的字符串表示，例如 `{'rib_h': 12.0}`，这在 IronPython 中可能被正确解析，但不够优雅。

**优化方案**  
- 使用脚本模板（字符串常量），在运行时通过替换占位符或传递参数。  
- 更安全的方法：在脚本中预置一个 `params` 字典变量，然后通过 `exec` 或 `run_python_script` 传入参数的 JSON 字符串，脚本内部解析。  
  但最简单的改进是将参数字典序列化为 JSON，在脚本中用 `json.loads` 读取，避免直接嵌入。

## 4. 错误处理与重试

**现有问题**  
- 如果仿真失败，只记录日志，不会重试，也不会将失败任务重新入队。  
- 可能因为临时性问题（如许可证冲突、文件锁定）导致失败，重试一次可能成功。

**优化方案**  
- 在 worker 中增加重试机制（例如最多重试 3 次，指数退避）。  
- 将失败的任务记录到单独的文件，供后续手动重新提交。

## 5. 其他细节优化

- `simulate_one` 中的 `ExtAPI.DataModel.New()` 每次都会创建全新的项目，这是必要的（隔离性），但可以保留一些全局设置（如材料库）的缓存。  
- 如果多个样本使用相同的材料属性、网格设置，可以考虑将这些部分移到脚本外，通过参数传递，但当前写法足够清晰。  
- 使用 `traceback.format_exc()` 收集详细错误，而在日志中输出全部信息很有帮助，保持现状。

---

## 改进后的代码示例（动态队列 + 复用池）

下面是一个优化后的 `simulator.py`，采用 **任务队列 + 常驻实例池**，并且可以多次调用 `run_batch_simulation` 而不重复创建池。

```python
# mechanical/simulator.py
import queue
import threading
import json
import re
import time
import pandas as pd
from ansys.mechanical.core import LocalMechanicalPool
from config import ANSYS_EXE_PATH, MECHANICAL_WORKERS
from utils.logger import setup_logger

logger = setup_logger("mechanical")

# 全局变量：机械实例池、任务队列、工作线程
_pool = None
_task_queue = None
_workers = []
_result_queue = None
_is_running = False

# 脚本模板（使用 JSON 传递参数，避免直接格式化字典）
SCRIPT_TEMPLATE = """
import json
import traceback
params_str = '''{params_json}'''
params = json.loads(params_str)

try:
    # 新建项目
    ExtAPI.DataModel.New()
    # 导入几何
    geometry = ExtAPI.DataModel.GeoData.ImportGeometry(r"{step_path}")
    ExtAPI.DataModel.Project.Model.GeometryContainer.AddGeometry(geometry)
    # 设置参数
    param_container = ExtAPI.DataModel.Project.Parameters
    for name, value in params.items():
        p = param_container.GetParameterByName(name)
        if p is None:
            raise Exception(f"Parameter {{name}} not found")
        p.Value = value
    # 获取第一个静力分析
    analyses = ExtAPI.DataModel.Project.Model.Analyses
    if len(analyses) == 0:
        raise Exception("No analysis found")
    analysis = analyses[0]
    analysis.GenerateMesh()
    analysis.Solve()
    # 提取结果
    stress = analysis.Solution.AddEquivalentStress()
    stress.Evaluate()
    deform = analysis.Solution.AddTotalDeformation()
    deform.Evaluate()
    print(f"STRESS={{stress.Maximum}};DEFORM={{deform.Maximum}}")
except Exception:
    print("ERROR: " + traceback.format_exc())
"""

def simulate_one(mech_instance, step_path: str, params_dict: dict, retry=2) -> dict:
    """
    执行单个仿真，支持重试。
    """
    params_json = json.dumps(params_dict)
    script = SCRIPT_TEMPLATE.format(step_path=step_path, params_json=params_json)
    last_error = None
    for attempt in range(retry + 1):
        try:
            output = mech_instance.run_python_script(script)
            if "ERROR" in output:
                raise RuntimeError(output.split("ERROR:")[1].strip())
            # 解析结果
            stress_match = re.search(r"STRESS=([0-9.eE+-]+)", output)
            deform_match = re.search(r"DEFORM=([0-9.eE+-]+)", output)
            result = params_dict.copy()
            result.update({
                'max_stress': float(stress_match.group(1)) if stress_match else None,
                'max_deform': float(deform_match.group(1)) if deform_match else None,
                'step_path': step_path
            })
            return result
        except Exception as e:
            last_error = e
            logger.warning(f"仿真失败 (尝试 {attempt+1}/{retry+1}): {step_path}, 错误: {e}")
            if attempt < retry:
                time.sleep(2 ** attempt)  # 指数退避
    raise last_error

def _worker(mech_instance, task_queue, result_queue):
    """工作线程：从队列取任务，执行仿真，结果放入 result_queue"""
    while True:
        try:
            task = task_queue.get(timeout=2)
        except queue.Empty:
            # 如果主程序已经通知停止，则退出
            if not _is_running:
                break
            continue
        if task is None:  # 哨兵，退出
            break
        sample_id, step_path, params = task
        try:
            res = simulate_one(mech_instance, step_path, params)
            result_queue.put(res)
        except Exception as e:
            logger.error(f"样本 {sample_id} 最终失败: {e}")
            # 可以选择将失败信息也放入结果队列
            result_queue.put({'sample_id': sample_id, 'error': str(e), **params})
        finally:
            task_queue.task_done()

def init_pool(n_workers=None):
    """初始化机械实例池和工作线程（应在程序启动时调用一次）"""
    global _pool, _task_queue, _result_queue, _workers, _is_running
    if _pool is not None:
        return  # 已经初始化
    if n_workers is None:
        n_workers = MECHANICAL_WORKERS
    _pool = LocalMechanicalPool(n_workers, exec_file=ANSYS_EXE_PATH, restart_failed=True)
    _task_queue = queue.Queue()
    _result_queue = queue.Queue()
    _is_running = True
    # 为每个实例启动一个专用线程
    for idx, mech in enumerate(_pool):
        t = threading.Thread(target=_worker, args=(mech, _task_queue, _result_queue), name=f"Mechanical-{idx}")
        t.daemon = True
        t.start()
        _workers.append(t)
    logger.info(f"初始化完成，{n_workers} 个 Mechanical 实例已就绪")

def run_batch_simulation(step_paths: list, params_list: list, timeout=None) -> pd.DataFrame:
    """
    提交一批仿真任务，等待所有任务完成，返回结果 DataFrame。
    可以多次调用，不会重复创建实例池。
    """
    if _pool is None:
        init_pool()
    assert len(step_paths) == len(params_list), "长度不匹配"
    # 任务入队
    for idx, (step, params) in enumerate(zip(step_paths, params_list)):
        _task_queue.put((idx, step, params))
    # 等待所有任务完成（queue.join 会阻塞直到 task_done 被调用足够次数）
    _task_queue.join()
    # 收集结果
    results = []
    while not _result_queue.empty():
        results.append(_result_queue.get_nowait())
    # 注意：如果有多个批次同时调用，上述收集方式可能不完整（因为结果队列混在一起）
    # 更鲁棒的做法：为每个批次生成唯一ID，将结果按批次分离。这里简化处理，假设串行调用。
    return pd.DataFrame(results)

def shutdown_pool():
    """关闭所有实例，停止工作线程（程序退出时调用）"""
    global _is_running, _pool, _workers
    _is_running = False
    # 发送停止信号（每个线程一个 None 任务）
    for _ in _workers:
        _task_queue.put(None)
    for t in _workers:
        t.join(timeout=10)
    if _pool:
        _pool.exit()
    logger.info("Mechanical 池已关闭")
```

## 优化效果总结

| 优化点 | 原代码 | 改进后 |
|--------|--------|--------|
| 任务分配 | 静态轮询，负载不均 | 动态队列，谁空闲谁取 |
| 实例池生命周期 | 每次调用创建销毁 | 程序启动时创建一次，复用 |
| 脚本参数传递 | f-string 嵌入字典 | JSON 序列化，安全可靠 |
| 错误重试 | 无 | 支持重试（可配置） |
| 并发安全性 | 理论上安全，但可能冲突 | 每个实例单一线程，绝对安全 |
| 可扩展性 | 不适合多轮加点 | 支持多次调用，无需重建池 |

建议将 `init_pool()` 放在 `main.py` 开头，`shutdown_pool()` 放在程序末尾。这样你的初始 DOE 和多轮加点都会共用同一个 Mechanical 实例池，效率最高。


这两个函数是为了**管理 Mechanical 实例池的生命周期**，实现“一次创建，多次复用，最终释放”的高效模式。

## 1. `if _pool is None: init_pool()` —— 懒加载初始化

- **作用**：在第一次调用 `run_batch_simulation` 时，如果全局的 `_pool` 还没有被创建，就调用 `init_pool()` 来**创建 Mechanical 实例池**和**启动工作线程**。
- **为什么这样设计**：
  - 避免在程序启动时强制创建昂贵的 Mechanical 实例（每个实例启动需几秒到十几秒，且占用许可证）。
  - 只有真正需要仿真时才创建池，节省资源。
  - 同时保证整个程序生命周期中**只创建一次**，后续多次调用 `run_batch_simulation`（如初始 DOE + 多轮加点）都会复用同一个池，不用重复启动 Mechanical 进程。

**init_pool() 内部做了什么**：
- 调用 `LocalMechanicalPool(n_workers, ...)` 创建指定数量的 Mechanical 后台进程。
- 创建一个线程安全的 `task_queue`（任务队列）和 `result_queue`（结果队列）。
- 为每个 Mechanical 实例启动一个**专用工作线程**，这些线程会一直阻塞等待 `task_queue` 中的任务。
- 将全局标志 `_is_running` 设为 `True`。

## 2. `shutdown_pool()` —— 主动释放资源

- **作用**：在程序结束（或不再需要仿真时）**优雅地关闭所有 Mechanical 实例**和**工作线程**，释放许可证和系统资源。
- **为什么需要它**：
  - Mechanical 实例会占用内存和许可证。如果不关闭，程序退出时虽然操作系统会回收，但可能无法正确释放许可证（导致下次运行时提示许可证不足）。
  - 工作线程如果不停止，会成为僵尸线程，可能阻止 Python 解释器退出。
  - 明确调用 `shutdown_pool()` 是一种良好的资源管理习惯。

**shutdown_pool() 内部做了什么**：
- 将全局标志 `_is_running` 设为 `False`，告诉工作线程不要再继续循环。
- 向任务队列中放入与工作线程数量相同的**哨兵 `None`**，每个线程取到 `None` 后就会退出循环。
- 等待所有线程结束（`join`）。
- 调用 `_pool.exit()` 关闭所有 Mechanical 实例进程。
- 记录日志。

## 3. 典型使用方式（在 `main.py` 中）

```python
from mechanical.simulator import init_pool, shutdown_pool, run_batch_simulation

def main():
    # 程序开始时可以选择立即初始化（也可以不写，等第一次仿真时自动初始化）
    init_pool()
    
    # 执行 DOE 批量仿真（第一次调用会自动使用已创建的池）
    doe_results = run_batch_simulation(step_paths, params_list)
    
    # ... 后续多轮加点仿真 ...
    adaptive_results = run_batch_simulation(new_step_paths, new_params_list)
    
    # 程序结束前关闭池
    shutdown_pool()

if __name__ == "__main__":
    main()
```

## 总结

- **`init_pool()`**：保证 Mechanical 实例池只创建一次，后续复用，提高效率。
- **`if _pool is None: init_pool()`**：懒加载，按需创建。
- **`shutdown_pool()`**：释放许可证和线程资源，避免资源泄漏。

这样设计后，你的批量仿真函数可以多次、高效地调用，而不用每次都重启 Mechanical。



.csv
f:\code\solid\biye\OMRDS\src\system2\src\test\results_pareto.csv
.csv
f:\code\solid\biye\OMRDS\src\system2\src\test\pareto.csv
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\plot_pareto_front.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\plot_pred_vs_sim.py
.csv
f:\code\solid\biye\OMRDS\src\system2\src\test\metrics_results.csv
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\calculate_metrics.py
.csv
f:\code\solid\biye\OMRDS\src\system2\src\test\metrics_overall.csv
.csv
f:\code\solid\biye\OMRDS\src\system2\src\test\metrics_by_group.csv
.csv
f:\code\solid\biye\OMRDS\src\system2\src\test\error.csv
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\calculate_metrics2.py
.csv
f:\code\solid\biye\OMRDS\src\system2\src\test\results_pareto copy.csv
.csv
f:\code\solid\biye\OMRDS\src\system2\src\test\pareto copy.csv
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\predicted_pareto_iter.py
.csv
f:\code\solid\biye\OMRDS\src\system2\src\test\special_points.csv
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\extract_special_points.py
.xlsx
f:\code\solid\biye\OMRDS\src\system2\src\test\误差.xlsx
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\实验2.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\实验.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\HV_convergence.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\PoF_mechanism.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\pof2.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\saea_flow.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\technical_route.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\ansystest.py
.csv
f:\code\solid\biye\OMRDS\src\system2\src\test\验证环节.csv
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\doe.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\generate_test_plots2.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\d_saea.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\generate_test_plots.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\1.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\schd.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\ansysat.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\pool.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\material.py
.py
f:\code\solid\biye\OMRDS\src\system2\src\test\journal.py
.pyc
f:\code\solid\biye\OMRDS\src\system2\src\test\__pycache__\ansys.cpython-312.pyc