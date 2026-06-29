#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Hugging Face 认证测试脚本
用于验证 Hugging Face 令牌和镜像配置是否正常工作
"""

import os

# ========== Hugging Face 配置 ==========
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
# HF_TOKEN 从系统环境变量读取（运行前在终端设置：set HF_TOKEN=你的token）

print(f"🌐 HF_ENDPOINT: {os.environ.get('HF_ENDPOINT')}")
print(f"🔑 HF_TOKEN 设置: {'是' if os.environ.get('HF_TOKEN') else '否'}")

# 测试 1: 检查 huggingface_hub 导入
try:
    from huggingface_hub import whoami, HfApi
    print("\n✅ huggingface_hub 导入成功")
except ImportError as e:
    print(f"\n❌ huggingface_hub 导入失败: {e}")
    print("请运行: pip install huggingface_hub")
    exit(1)

# 测试 2: 检查登录状态
print("\n🔍 检查登录状态...")
try:
    info = whoami()
    print(f"✅ 已登录为: {info['name']}")
    print(f"   用户ID: {info['id']}")
    print(f"   权限: {info.get('auth_token', 'N/A')}")
except Exception as e:
    print(f"❌ 登录检查失败: {e}")

# 测试 3: 尝试访问 gated 模型（如 Prior-Labs/tabpfn_2_5）
print("\n🚀 测试访问 gated 模型...")
api = HfApi()
model_id = "Prior-Labs/tabpfn_3"

try:
    # 检查是否有权限访问
    repo_info = api.repo_info(repo_id=model_id, token=os.environ.get('HF_TOKEN'))
    print(f"✅ 成功获取 {model_id} 信息")
    print(f"   私有: {repo_info.private}")
    # 尝试获取分支数，如果不存在就忽略
    try:
        print(f"   分支数: {len(repo_info.branches)}")
    except AttributeError:
        pass
except Exception as e:
    print(f"❌ 无法访问 {model_id}: {e}")
    print("提示: 请访问 https://huggingface.co/Prior-Labs/tabpfn_2_5 接受使用条款")

# 测试 4: 尝试列出文件（如果有权限）
print(f"\n📁 尝试列出 {model_id} 的文件...")
try:
    files = api.list_repo_files(repo_id=model_id, token=os.environ.get('HF_TOKEN'))
    files_list = list(files)[:5]  # 只显示前5个文件
    print(f"✅ 成功列出文件:")
    for f in files_list:
        print(f"   - {f}")
    print(f"   ... 共 {len(list(api.list_repo_files(repo_id=model_id)))} 个文件")
except Exception as e:
    print(f"❌ 无法列出文件: {e}")