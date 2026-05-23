# test_pool_final.py
"""完全独立测试：LocalMechanicalPool + exec_file，脚本用 return 字符串（不用 print）"""
from ansys.mechanical.core import LocalMechanicalPool


pool = LocalMechanicalPool(2, transport_mode="insecure")
mech = pool[0]

# 模拟你的实际脚本结构：定义函数，最后调用它（不打印，直接返回 JSON 字符串）
script = """
import json
def main():
    return json.dumps({"status": "ok", "message": "HELLO"})
main()
"""

output = mech.run_python_script(script).strip()
print(f"输出: {repr(output)}")
if '"message": "HELLO"' in output:
    print("✅ 池可用")
else:
    print("❌ 池不可用")

pool.exit()