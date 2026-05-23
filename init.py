# -*- coding: utf-8 -*-
import os

# 固定：脚本所在目录（绝对不会乱）
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 你要的完整项目文件列表
FILES = [
    # 根目录
    "main.py",
    "config.py",
    "requirements.txt",

    # apis
    "apis/__init__.py",
    "apis/doe_api.py",
    "apis/adaptive_api.py",

    # nx_integration
    "nx_integration/__init__.py",
    "nx_integration/nx_client.py",
    "nx_integration/nx_service.py",
    "nx_integration/start_nx_service.bat",

    # mechanical
    "mechanical/__init__.py",
    "mechanical/simulator.py",
    "mechanical/worker.py",
    "mechanical/result_writer.py",

    # sampling
    "sampling/__init__.py",
    "sampling/lhs_sampler.py",
    "sampling/adaptive_strategies.py",
    "sampling/variable_utils.py",

    # data
    "data/design_points.csv",
    "data/results.csv",
    "data/pending_tasks.csv",
    "data/step_files/.gitkeep",

    # logs
    "logs/.gitkeep",

    # templates
    "templates/mechanical_script_template.py",

    # utils
    "utils/__init__.py",
    "utils/file_utils.py",
    "utils/logger.py",
    "utils/validation.py",
]

def create_project():
    for f in FILES:
        full_path = os.path.join(BASE_DIR, f)
        dir_name = os.path.dirname(full_path)

        # 创建目录
        os.makedirs(dir_name, exist_ok=True)

        # 创建空文件（不覆盖）
        if not os.path.exists(full_path):
            with open(full_path, "w", encoding="utf-8") as fp:
                fp.write("")
            print(f"✅ 创建: {f}")
        else:
            print(f"⚠️ 已存在: {f}")

    print("\n🎉 你的完整自动化仿真项目结构创建完成！")
    print("📍 项目位置:", BASE_DIR)

if __name__ == "__main__":
    create_project()