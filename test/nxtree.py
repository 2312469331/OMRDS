import json
import inspect
import NXOpen

def collect_all_classes(module, class_dict=None, module_name=""):
    """递归收集模块及子模块中的所有类，返回 {类名: [基类名列表]} 的字典"""
    if class_dict is None:
        class_dict = {}
    
    for name, obj in inspect.getmembers(module):
        if name.startswith("_"):
            continue
        
        # 记录类及其基类（排除 object）
        if inspect.isclass(obj):
            full_name = f"{module_name}.{name}" if module_name else name
            bases = []
            for base in obj.__bases__:
                if base != object:
                    # 获取基类的全名（尝试从模块中获取）
                    base_name = base.__name__
                    # 可选：添加模块前缀
                    bases.append(base_name)
            class_dict[full_name] = {
                "name": name,
                "full_name": full_name,
                "module": module_name,
                "bases": bases
            }
        
        # 递归处理子模块
        elif inspect.ismodule(obj) and obj.__name__.startswith("NXOpen"):
            # 避免递归过深，限定模块名以 NXOpen 开头
            sub_name = f"{module_name}.{name}" if module_name else name
            collect_all_classes(obj, class_dict, sub_name)
    
    return class_dict

def build_inheritance_tree(class_dict, root_class="NXOpen.TaggedObject"):
    """根据基类关系构建树，返回根节点（可以是多个根）"""
    # 找出所有没有基类（除了 object）的类作为根节点
    roots = []
    all_classes = set(class_dict.keys())
    children_map = {}
    
    for full_name, info in class_dict.items():
        for base in info["bases"]:
            # 需要匹配基类的完整名（简单起见，假设基类名在当前 dict 中唯一）
            # 因为基类可能来自不同模块，这里需要精确匹配 full_name 或 name
            # 简化处理：尝试用 base 作为 name 去查找
            possible_parent = None
            for fn, inf in class_dict.items():
                if inf["name"] == base:
                    possible_parent = fn
                    break
            if possible_parent:
                children_map.setdefault(possible_parent, []).append(full_name)
            else:
                # 基类不在收集的类中（比如内置异常或外部类），忽略
                pass
    
    # 找出根（没有父类的类）
    has_parent = set()
    for parent, children in children_map.items():
        for child in children:
            has_parent.add(child)
    roots = [full_name for full_name in class_dict if full_name not in has_parent]
    
    # 构建树节点的递归函数
    def build_node(full_name):
        info = class_dict[full_name]
        node = {
            "name": info["name"],
            "full_name": full_name,
            "module": info["module"],
            "children": []
        }
        for child_full in children_map.get(full_name, []):
            node["children"].append(build_node(child_full))
        return node
    
    # 对每个根构建树
    root_nodes = []
    for root in roots:
        root_nodes.append(build_node(root))
    
    # 如果只有一个根（例如 TaggedObject），则直接返回它
    if len(root_nodes) == 1:
        return root_nodes[0]
    else:
        # 多根时包装一个虚拟根
        return {
            "name": "InheritanceRoot",
            "full_name": "",
            "module": "",
            "children": root_nodes
        }

if __name__ == "__main__":
    print("正在收集 NXOpen 中所有类...")
    classes = collect_all_classes(NXOpen)
    print(f"共收集到 {len(classes)} 个类")
    
    # 构建继承树（以 TaggedObject 为根，或自动检测）
    tree = build_inheritance_tree(classes)
    
    # 可选：限制树深度以避免输出过大（例如只保留深度 <= 5 的节点）
    def limit_depth(node, max_depth, current=0):
        if current >= max_depth:
            return {"name": node["name"], "full_name": node["full_name"], "truncated": True}
        new_node = {
            "name": node["name"],
            "full_name": node["full_name"],
            "module": node.get("module", ""),
            "children": []
        }
        for child in node.get("children", []):
            new_node["children"].append(limit_depth(child, max_depth, current+1))
        return new_node
    
    # 限制深度为 5，避免 JSON 过大（根据实际情况调整）
    tree_limited = limit_depth(tree, max_depth=100000)
    
    with open("NXOpen_inheritance_tree.json", "w") as f:
        json.dump(tree_limited, f, indent=2, ensure_ascii=False)
    print("继承树已导出到 NXOpen_inheritance_tree.json")