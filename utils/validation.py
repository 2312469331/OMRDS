# utils/validation.py
from typing import List

def validate_vars_against_nx(var_names: List[str], nx_client):
    """
    向NX服务发送检查请求，返回缺失的变量名列表。
    nx_client 需实现 get_expression_names() 方法，此处仅示意。
    实际可以在nx_client中添加一个专门的方法。
    """
    # 简化实现：生产环境应实现真实的RPC检查
    # 这里默认假设NX模型已包含所有变量
    missing = []
    # 若需真实校验，可发送 type="check_vars" 的请求
    return missing