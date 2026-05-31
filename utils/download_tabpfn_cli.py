#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
使用 hf CLI 下载 TabPFN 模型（已验证可成功下载）
"""

import os
import subprocess
import sys

# 配置
MODEL_NAME = "Prior-Labs/tabpfn_3"
LOCAL_DIR = "./tabpfn_models/tabpfn_3"
HF_TOKEN = "REMOVED_SECRET"

print(f"📦 准备下载模型: {MODEL_NAME}")
print(f"💾 保存路径: {LOCAL_DIR}")
print(f"🌐 使用镜像: https://hf-mirror.com")
print(f"🔑 HF_TOKEN 设置: {'是' if HF_TOKEN else '否'}")

# 创建保存目录
os.makedirs(LOCAL_DIR, exist_ok=True)

# 构建命令
command = [
    "hf", "download",
    MODEL_NAME,
    "--token", HF_TOKEN,
    "--local-dir", LOCAL_DIR,
    "--include", "*"
]

print(f"\n🚀 执行命令: {' '.join(command)}")

# 设置环境变量
env = os.environ.copy()
env['HF_ENDPOINT'] = 'https://hf-mirror.com'

# 执行命令
try:
    result = subprocess.run(
        command,
        env=env,
        check=True,
        capture_output=True,
        text=True
    )
    print("\n✅ 下载成功！")
    print(f"📁 模型保存在: {os.path.abspath(LOCAL_DIR)}")
    
    # 列出下载的文件
    print("\n📋 下载的文件:")
    for root, dirs, files in os.walk(LOCAL_DIR):
        for file in files:
            rel_path = os.path.relpath(os.path.join(root, file), LOCAL_DIR)
            print(f"  - {rel_path}")
            
except subprocess.CalledProcessError as e:
    print(f"\n❌ 下载失败！")
    print(f"stdout: {e.stdout}")
    print(f"stderr: {e.stderr}")
    sys.exit(1)
except FileNotFoundError:
    print("\n❌ 未找到 hf CLI，请先安装: pip install huggingface-cli")
    sys.exit(1)
except Exception as e:
    print(f"\n❌ 下载失败: {str(e)}")
    sys.exit(1)