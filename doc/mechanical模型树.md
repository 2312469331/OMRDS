>>>	
def print_tree(obj, indent=0):
    name = getattr(obj, 'Name', type(obj).__name__)
    # ??1:?? .format()
    print('  ' * indent + '|- {} (Type: {})'.format(name, type(obj).__name__))
    
    if hasattr(obj, 'Children'):
        for child in obj.Children:
            print_tree(child, indent + 1)
model = ExtAPI.DataModel.Project.Model
print_tree(model)
|- 模型 (Type: Model)
  |- 几何结构导入 (Type: GeometryImportGroup)
    |- 几何结构导入 (Type: GeometryImport)
  |- 几何结构 (Type: Geometry)
    |- doe_20260512_022708_model_77 (Type: Part)
      |- doe_20260512_022708_model_77|Extrude (2) (Type: Body)
  |- 材料 (Type: Materials)
    |- Structural Steel (Type: Material)
    |- Plastic, ABS (Type: Material)
  |- 坐标系 (Type: CoordinateSystems)
    |- 全局坐标系 (Type: CoordinateSystem)
  |- 远程点 (Type: RemotePoints)
  |- 网格 (Type: Mesh)
  |- 命名选择 (Type: NamedSelections)
    |- Color:102.204.255 (Type: NamedSelection)
    |- Color:255.102.0 (Type: NamedSelection)
    |- Color:204.51.204 (Type: NamedSelection)
    |- Color:66.25.66 (Type: NamedSelection)
  |- 静态结构 (Type: Analysis)
    |- 分析设置 (Type: ANSYSAnalysisSettings)
    |- 解决方案 (Type: Solution)
      |- 求解信息 (Type: SolutionInformation)
      |- 总变形 (Type: TotalDeformation)
  |- 结构优化 (Type: Analysis)
    |- 分析设置 (Type: TopoOptAnalysisSettings)
    |- 优化区域 (Type: OptimizationRegion)
    |- 目标 (Type: Objective)
    |- 响应约束 (Type: MassConstraint)
    |- 解决方案 (Type: Solution)
      |- 求解信息 (Type: SolutionInformation)
        |- 拓扑密度追踪器 (Type: TopologyDensity)
      |- 拓扑密度 (Type: TopologyDensity)
>>>	


你遇到的 `invalid syntax` 错误，原因是 **Ansys ACT 脚本环境使用的是 IronPython 2.7**，而 **f-string 是 Python 3.6 及以上版本**才支持的特性。IronPython 2.7 不认识 `f'...'` 这种语法，所以报错。

### ✅ 修正后的代码（兼容 IronPython 2.7）

将 `f-string` 替换为传统的字符串格式化方法（`.format()` 或 `%`），以下是两种写法：

```python
def print_tree(obj, indent=0):
    name = getattr(obj, 'Name', type(obj).__name__)
    # 方式1：使用 .format()
    print('  ' * indent + '|- {} (Type: {})'.format(name, type(obj).__name__))
    
    if hasattr(obj, 'Children'):
        for child in obj.Children:
            print_tree(child, indent + 1)

model = ExtAPI.DataModel.Project.Model
print_tree(model)
```

或者使用 `%` 格式化（更接近 Python 2 风格）：

```python
def print_tree(obj, indent=0):
    name = getattr(obj, 'Name', type(obj).__name__)
    print('  ' * indent + '|- %s (Type: %s)' % (name, type(obj).__name__))
    
    if hasattr(obj, 'Children'):
        for child in obj.Children:
            print_tree(child, indent + 1)
```

### 📌 补充说明

- IronPython 2.7 的 `print` 既可以当语句（`print something`）也可以当函数（`print(something)`），两种都可用。上面用的是函数形式，建议统一。
- 如果你希望输出更美观（比如显示 `ObjectId` 等额外信息），可以扩展打印内容。

现在复制修正后的代码到 ACT 脚本控制台或你的脚本文件中，应该就能正常打印模型树了。

好的，我来写一个递归遍历模型树并输出为 JSON 格式的脚本。它会生成一个嵌套结构，包含每个节点的 **名称**、**类型** 和 **ObjectId**，然后打印 JSON 字符串。你可以保存到文件或直接查看。

```python
import json

def tree_to_dict(obj):
    """
    递归遍历对象树，构建一个可序列化为 JSON 的字典。
    每个节点包含：name, type, id, children（列表）。
    """
    # 获取节点名称：优先用 Name，否则用类型名
    name = getattr(obj, 'Name', None)
    if name is None:
        name = type(obj).__name__
    
    # 构建当前节点字典
    node = {
        "name": name,
        "type": type(obj).__name__,
        "id": getattr(obj, 'ObjectId', None)
    }
    
    # 获取子对象列表
    children = []
    if hasattr(obj, 'Children'):
        for child in obj.Children:
            # 递归处理子对象
            child_node = tree_to_dict(child)
            children.append(child_node)
    # 如果有 GetChildren 方法，也可以额外处理，但 Children 属性一般已覆盖全部子节点
    if children:
        node["children"] = children
    
    return node

# 从 Project.Model 开始构建树
model = ExtAPI.DataModel.Project.Model
tree_dict = tree_to_dict(model)

# 转换为 JSON 字符串（缩进 2 空格，便于阅读）
json_str = json.dumps(tree_dict, indent=2, ensure_ascii=False)
print(json_str)

# 如果需要保存到文件：
# with open(r"C:\temp\model_tree.json", "w") as f:
#     f.write(json_str)
```

### 输出示例（基于你之前打印的结构）：
```json
{
  "name": "模型",
  "type": "Model",
  "id": 1,
  "children": [
    {
      "name": "几何结构导入",
      "type": "GeometryImportGroup",
      "id": 2,
      "children": [...]
    },
    {
      "name": "几何结构",
      "type": "Geometry",
      "id": 3,
      "children": [
        {
          "name": "doe_20260512_022708_model_77",
          "type": "Part",
          "id": 4,
          "children": [
            {
              "name": "doe_20260512_022708_model_77|Extrude (2)",
              "type": "Body",
              "id": 5,
              "children": []
            }
          ]
        }
      ]
    },
    ...
  ]
}
```

### 补充说明：
1. **IronPython 兼容性**：代码使用了标准库 `json`，IronPython 2.7 支持 `json.dumps`。`ensure_ascii=False` 可以正常显示中文名称（如“模型”）。
2. **避免递归过深**：Mechanical 的模型树通常深度有限，不会导致栈溢出。
3. **可选过滤**：如果你只想导出特定类型（如只导出 `Body` 和 `Part`），可以在 `tree_to_dict` 中添加判断，例如 `if type(obj).__name__ not in ["Analysis", "SolutionInformation"]: ...`。

直接运行上面的脚本，就会在 ACT 控制台输出 JSON 格式的树形结构。需要我帮你加上按类型过滤的功能吗？



你已经在用 `inspect.getmro(target_body.__class__)` 正确地查看了 `Part` 类的完整继承链（MRO）。这个元组从左到右依次是：`Part` 自身 → 直接父类 `ImportedDataModelObject` → 更高层的父类……直到 `object` 和各个接口。

### 🔍 如何理解 MRO 输出？

- `Part`：当前类
- `ImportedDataModelObject`：Part 的直接父类（可能与导入的 CAD 几何相关）
- `DataModelObject`：更基础的模型对象类
- `MechanicalMarshalByRefObject`, `MarshalByRefObject`：与跨 AppDomain 通信相关（底层机制）
- `object`：所有类的基类
- 后面几个 `ISerializable`, `IDataModelObject`, `IVisitable` 等：**接口**（IronPython 中接口也出现在 MRO 里）

### 🧠 如何知道某个属性（如 `NonlinearEffects`）是在哪个类中定义的？

你可以遍历 MRO 并检查每个类是否拥有该属性（或查看类的 `__dict__`）：

```python
import inspect
for cls in inspect.getmro(target_body.__class__):
    if hasattr(cls, 'NonlinearEffects'):
        print(f"NonlinearEffects 定义在: {cls.__name__}")
        break
```

### ⚠️ 注意：你当前的对象是 `Part`，不是 `Body`

之前你已经验证过：
- `target_body` 类型是 `Part`（没有 `NonlinearEffects`）
- `body_21` 类型是 `Body`（有 `NonlinearEffects`）

所以如果你想查看 **`Body` 类的继承链**，应该用 `body_21`（如果还存在）或从模型树中重新获取一个真正的 `Body` 对象：

```python
# 获取一个真正的 Body 对象
real_body = model.Geometry.GetChildren(DataModelObjectCategory.Body, True)[0]
print(inspect.getmro(real_body.__class__))
```

那时你会发现 `Body` 的 MRO 很可能包含 `MaterialAssignment` 或类似提供 `NonlinearEffects` 的类。

### 💎 总结

- **你已正确使用 `inspect.getmro` 查看父类**。
- 要查找属性定义的位置，遍历 MRO 并用 `hasattr` 或检查 `cls.__dict__`。
- 分清当前对象是 `Part` 还是 `Body`，两者的继承链和可用属性不同。

你遇到的 `invalid syntax` 可能是由于在交互式环境中直接粘贴多行代码时，未正确处理缩进或缺少代码块结尾的空行导致的。下面我给出一个可以直接在 ACT 控制台逐行输入或一次性粘贴运行的版本。

### ✅ 正确写法（逐行输入）

在 ACT 控制台中，你可以这样逐行输入（每次回车后，控制台会等待下一行）：

```python
import inspect
for cls in inspect.getmro(target_body.__class__):
    if hasattr(cls, 'NonlinearEffects'):
        print(f"NonlinearEffects 定义在: {cls.__name__}")
        break
```

**注意**：在输入 `for` 循环后，控制台会显示 `...` 提示符，此时需要**按一次 Tab 或空格**缩进 `if` 和 `print` 行，最后**输入一个空行**（直接按回车）来结束循环。

### 🔧 如果仍然报错：使用单行形式

你也可以将循环写在一行（虽然可读性差，但避免多行缩进问题）：

```python
import inspect; [print(f"NonlinearEffects 定义在: {cls.__name__}") for cls in inspect.getmro(target_body.__class__) if hasattr(cls, 'NonlinearEffects')]
```

不过这种列表推导式只是为了打印，不推荐作为常规写法。

### 🎯 更简单的方法：直接检查 `Part` 类

因为你知道 `target_body` 是 `Part`，而 `Part` 本身没有 `NonlinearEffects`，所以上述循环不会输出任何内容。你可以先确认这一点：

```python
print(hasattr(target_body, 'NonlinearEffects'))  # 输出 False
```

如果你想查看 **`Body`** 类的定义来源，请先获取一个真正的 `Body` 对象，例如：

```python
real_body = model.Geometry.GetChildren(DataModelObjectCategory.Body, True)[0]
for cls in inspect.getmro(real_body.__class__):
    if hasattr(cls, 'NonlinearEffects'):
        print(f"NonlinearEffects 定义在: {cls.__name__}")
        break
```

这样就能看到 `NonlinearEffects` 定义在哪个基类（例如 `MaterialAssignment`）中。

### 💡 总结

- 语法错误通常是交互环境的多行输入格式问题，用单行版本或确保缩进+空行即可解决。
- 对于 `Part` 对象，`NonlinearEffects` 不存在，所以循环不会打印。
- 要查看属性来源，请使用 `Body` 实例。



非常抱歉！我之前的代码中确实错误地使用了 f-string（例如 `f"NonlinearEffects 定义在: {cls.__name__}"`），而您已经明确说明环境是 IronPython 2.7（不支持 f-string）。这是我的疏忽。

### ✅ 修正后的代码（兼容 IronPython 2.7）

请使用 `.format()` 或 `%` 格式化，例如：

```python
import inspect
for cls in inspect.getmro(target_body.__class__):
    if hasattr(cls, 'NonlinearEffects'):
        print("NonlinearEffects 定义在: {}".format(cls.__name__))
        break
```

或者：

```python
print("NonlinearEffects 定义在: %s" % cls.__name__)
```

### 📌 另外提醒

之前我提供的 `tree_to_dict` 函数中也使用了 `json.dumps(..., ensure_ascii=False)`，这个在 IronPython 2.7 的 `json` 模块中是支持的，但 f-string 绝对不能用。

再次为之前的错误用法致歉，感谢您的指正！今后我会严格使用 `.format()` 或 `%` 格式化。





你通过 `inspect.getmro` 和 `hasattr` 的对比实验，直接验证了 `NonlinearEffects` 属性定义的位置：**它定义在 `Body` 类本身，而不是任何一个基类中**。

### 🧠 原理解释

1. **`inspect.getmro(cls)`** 返回类的 **方法解析顺序（MRO）** 列表，从当前类开始，依次到父类、祖父类……直到 `object` 和所有混入的接口。

2. **`hasattr(cls, attr)`** 检查的是**类对象本身**是否拥有该属性（包括从基类继承来的）。注意这里用的是 `cls`（类对象），而不是实例对象。当你写 `hasattr(cls, 'NonlinearEffects')` 时，Python 会：
   - 查看 `cls.__dict__` 中是否有 `'NonlinearEffects'`
   - 如果没有，就沿着 `cls.__bases__` 继续向上查找，直到找到或到达 `object`

3. **你的实验结论**：
   - 对 `Part` 类及其 MRO 中的所有基类（`ImportedDataModelObject`, `DataModelObject`, ...）进行 `hasattr` 检查，结果都是 `False`，说明这些类都没有定义 `NonlinearEffects` 属性。
   - 对 `Body` 类自身进行 `hasattr` 检查，返回 `True`，并且打印出了 `Body`，说明 `NonlinearEffects` 直接定义在 `Body` 类的 `__dict__` 中（或者通过 property/descriptor 定义在 `Body` 类层级，但表现为类的属性）。

### 📌 与实例对象 `hasattr` 的区别

你之前直接对实例 `body_21` 使用 `hasattr(body_21, 'NonlinearEffects')` 也会返回 `True`，但那是检查实例能否访问到该属性（通过实例 → 类 → 父类）。而你现在直接检查类对象 `cls`，排除了实例的影响，可以精确找出属性定义在哪个类。

### 🎯 这个实验的意义

- 验证了 `NonlinearEffects` 是 `Body` 类独有的属性，`Part` 类没有。
- 解释了为什么你之前对 `target_body`（实际是 `Part`）设置 `NonlinearEffects` 会失败。
- 演示了如何通过类对象和 MRO 来定位属性的定义位置。

这就是为什么官方文档或 `dir()` 输出不能完全代替运行时检查——你需要通过 `hasattr(cls, attr)` 和 MRO 才能确定属性的真正归属。




明白了。以下代码只打印**对象自身**和它的**直接父对象（Parent）**的 `dir()` 成员列表，不向上递归所有祖先。

```python
def print_self_and_parent_members(obj):
    """打印对象自身及其直接父对象（Parent）的成员列表"""
    # 打印自身
    print("\n===== 自身对象 =====")
    obj_name = getattr(obj, 'Name', None)
    if obj_name is None:
        obj_name = type(obj).__name__
    print("对象: {} (类型: {})".format(obj_name, type(obj).__name__))
    members = dir(obj)
    print("成员列表 (共 {} 个):".format(len(members)))
    for m in members:
        try:
            attr = getattr(obj, m)
            print("  {} : {}".format(m, type(attr).__name__))
        except Exception as e:
            print("  {} : <{}>".format(m, str(e)))
    
    # 获取父对象
    parent = getattr(obj, 'Parent', None)
    if parent is not None:
        print("\n===== 直接父对象 (Parent) =====")
        parent_name = getattr(parent, 'Name', None)
        if parent_name is None:
            parent_name = type(parent).__name__
        print("对象: {} (类型: {})".format(parent_name, type(parent).__name__))
        parent_members = dir(parent)
        print("成员列表 (共 {} 个):".format(len(parent_members)))
        for m in parent_members:
            try:
                attr = getattr(parent, m)
                print("  {} : {}".format(m, type(attr).__name__))
            except Exception as e:
                print("  {} : <{}>".format(m, str(e)))
    else:
        print("\n该对象没有 Parent 属性或 Parent 为 None")
```

### 🎯 使用示例

```python
# 假设 body_21 是你已经获取的 Body 对象
print_self_and_parent_members(body_21)
```

### 📝 输出效果

它会先打印 `body_21` 自身的所有 `dir()` 成员及类型，然后打印通过 `.Parent` 得到的父对象（通常是 `Part`）的所有成员及类型。

如果你只想对比 `NonlinearEffects` 或 `Material` 等关键属性是否存在，也可以直接使用 `hasattr` 和 `getattr`，但上述代码提供了完整的清单。

这样就满足了你“只打印一代以内的 parent 和自己”的需求。

===== 自身对象 =====
对象: doe_20260512_022708_model_77|Extrude (2) (类型: Body)
成员列表 (共 174 个):

  NonlinearEffects : bool
  NumberOfTurns : UInt32

===== 直接父对象 (Parent) =====
对象: doe_20260512_022708_model_77 (类型: Part)
成员列表 (共 113 个):
  LengthX : Quantity
  LengthY : Quantity
  LengthZ : Quantity
  Mass : Quantity
  Material : str
  MaterialName : str
y
  __class__ : type
  __delattr__ : builtin_function_or_method
  __doc__ : str
  __eq__ : builtin_function_or_method
  __format__ : builtin_function_or_method
  __getattribute__ : builtin_function_or_method
  __hash__ : builtin_function_or_method
  __init__ : builtin_function_or_method
  __new__ : builtin_function_or_method
  __reduce__ : builtin_function_or_method
  __reduce_ex__ : builtin_function_or_method
  __repr__ : builtin_function_or_method
  __setattr__ : builtin_function_or_method
  __sizeof__ : builtin_function_or_method
  __str__ : builtin_function_or_method
  __subclasshook__ : builtin_function_or_method
  _selMgr : <cannot access protected member _selMgr without a python subclass of Part>
Obsolete Property : Assignment
Use 'Material' property instead.
Obsolete Property : ReferenceTemperature
Use 'UseReferenceTemperatureByBody' property instead.
Obsolete Property : State
Use 'ObjectState' property instead.
Obsolete Property : ThicknessMode
Use 'ManualThicknessMode' property instead.
Obsolete Property : MaterialName
Use 'Assignment' property instead.




{
  "name": "模型", 
  "id": 10, 
  "type": "Model", 
  "children": [
    {
      "name": "几何结构导入", 
      "id": 11, 
      "type": "GeometryImportGroup", 
      "children": [
        {
          "name": "几何结构导入", 
          "id": 19, 
          "type": "GeometryImport"
        }
      ]
    }, 
    {
      "name": "几何结构", 
      "id": 12, 
      "type": "Geometry", 
      "children": [
        {
          "name": "doe_20260512_022708_model_77", 
          "id": 20, 
          "type": "Part", 
          "children": [
            {
              "name": "doe_20260512_022708_model_77|Extrude (2)", 
              "id": 21, 
              "type": "Body"
            }
          ]
        }
      ]
    }, 
    {
      "name": "材料", 
      "id": 15, 
      "type": "Materials", 
      "children": [
        {
          "name": "Structural Steel", 
          "id": 22, 
          "type": "Material"
        }, 
        {
          "name": "Plastic, ABS", 
          "id": 33, 
          "type": "Material"
        }
      ]
    }, 
    {
      "name": "坐标系", 
      "id": 17, 
      "type": "CoordinateSystems", 
      "children": [
        {
          "name": "全局坐标系", 
          "id": 18, 
          "type": "CoordinateSystem"
        }
      ]
    }, 
    {
      "name": "远程点", 
      "id": 14, 
      "type": "RemotePoints"
    }, 
    {
      "name": "网格", 
      "id": 13, 
      "type": "Mesh"
    }, 
    {
      "name": "命名选择", 
      "id": 24, 
      "type": "NamedSelections", 
      "children": [
        {
          "name": "Color:102.204.255", 
          "id": 25, 
          "type": "NamedSelection"
        }, 
        {
          "name": "Color:255.102.0", 
          "id": 27, 
          "type": "NamedSelection"
        }, 
        {
          "name": "Color:204.51.204", 
          "id": 29, 
          "type": "NamedSelection"
        }, 
        {
          "name": "Color:66.25.66", 
          "id": 31, 
          "type": "NamedSelection"
        }
      ]
    }, 
    {
      "name": "静态结构", 
      "id": 34, 
      "type": "Analysis", 
      "children": [
        {
          "name": "分析设置", 
          "id": 37, 
          "type": "ANSYSAnalysisSettings"
        }, 
        {
          "name": "标准地球重力", 
          "id": 44, 
          "type": "EarthGravity"
        }, 
        {
          "name": "标准地球重力", 
          "id": 49, 
          "type": "EarthGravity"
        }, 
        {
          "name": "HandleForce", 
          "id": 38, 
          "type": "Force"
        }, 
        {
          "name": "BottomPressure", 
          "id": 40, 
          "type": "Force"
        }, 
        {
          "name": "EdgeSupport", 
          "id": 42, 
          "type": "FixedSupport"
        }, 
        {
          "name": "解决方案", 
          "id": 35, 
          "type": "Solution", 
          "children": [
            {
              "name": "求解信息", 
              "id": 36, 
              "type": "SolutionInformation"
            }, 
            {
              "name": "总变形", 
              "id": 46, 
              "type": "TotalDeformation"
            }, 
            {
              "name": "等效弹性应变", 
              "id": 47, 
              "type": "EquivalentElasticStrainRST"
            }, 
            {
              "name": "等效应力", 
              "id": 48, 
              "type": "EquivalentStress"
            }
          ]
        }
      ]
    }
  ]
}



你观察到的现象正是 IronPython 2.7 中枚举类型的内部实现原理。让我解释一下：

## 🔍 原理分析

### 1️⃣ `direction_type` 是什么？
当你执行 `direction_type = type(earth_gravity_49.Direction)` 时，得到的是 **`GravityOrientationType` 这个枚举类本身**（而不是枚举实例）。在 .NET 中，枚举是一种值类型，但在 IronPython 中会被包装成一个 Python 类对象。

### 2️⃣ 为什么 `dir(direction_type)` 能列出枚举成员？
在 .NET 枚举类型中，每个枚举成员（如 `NegativeXAxis`）实际上是**该枚举类型的静态字段**。当枚举类型被暴露给 IronPython 时，这些字段就变成了该类型的**类属性**。

`dir()` 函数会返回对象的所有属性（包括从基类继承的），因此 `dir(GravityOrientationType)` 会列出：
- 枚举成员名称（如 `PositiveXAxis`）
- 内部辅助成员（如 `value__`，用于存储枚举的原始整数值）
- 从 `object` 和 `Enum` 基类继承的方法（如 `ToString`, `CompareTo` 等）

### 3️⃣ 为什么过滤 `callable`？
- `callable()` 检查一个属性是否可调用（即是否是方法）。枚举成员是**值属性**（非可调用），而 `ToString`、`CompareTo` 等是**方法**（可调用）。
- 通过 `not callable(...)` 过滤，可以只保留非方法属性，即枚举成员和像 `value__` 这样的内部字段。

### 4️⃣ 为什么 `__members__` 不存在？
- `__members__` 是 Python 原生枚举（`enum.Enum`）提供的字典属性，用于列出所有成员。
- 但 IronPython 2.7 中的枚举来自 .NET 的 `System.Enum`，它不是用 Python 的 `enum` 模块实现的。因此没有 `__members__` 属性。要获取成员，必须像你这样通过 `dir` 并手动过滤。

### 5️⃣ `value__` 是什么？
它是 .NET 枚举内部存储实际整数值的字段。比如 `PositiveXAxis` 可能对应整数 `0`，`NegativeXAxis` 对应 `1`，等等。你可以通过 `member.value__` 访问（但通常不需要）。

## 🎯 总结
- **枚举成员** = 枚举类型上的**静态字段**（非可调用属性）
- **`dir` + 过滤 `callable`** = 模拟 Python 原生枚举的 `__members__`
- **IronPython 2.7** 中 .NET 枚举没有 `__members__`，因为它是 .NET 类型而非 Python 原生枚举。

你通过简单的 `dir` 和 `callable` 过滤，就成功地自省出了枚举的所有可用值，这正是动态语言的魅力所在——不依赖文档，直接探测运行时对象。


