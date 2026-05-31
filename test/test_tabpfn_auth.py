#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
TabPFN 授权测试脚本
用于验证 TabPFN API Key 是否正常工作
"""

import os
import numpy as np
import pandas as pd

# ========== TabPFN API Key 设置 ==========
TABPFN_API_KEY = "REMOVED_SECRET"
os.environ["TABPFN_API_KEY"] = TABPFN_API_KEY
print(f"🔑 TabPFN API Key 已设置")

try:
    from tabpfn_client import TabPFNRegressor
    print("✅ tabpfn_client 导入成功")
except ImportError as e:
    print(f"❌ tabpfn_client 导入失败: {e}")
    print("请运行: pip install tabpfn-client")
    exit(1)

# 生成测试数据（模拟 12 维输入，50 个样本）
print("\n📊 生成测试数据...")
np.random.seed(42)
X_train = pd.DataFrame(np.random.rand(50, 12), columns=[f'feature_{i}' for i in range(12)])
y_train = pd.Series(np.random.rand(50), name='target')
X_test = pd.DataFrame(np.random.rand(20, 12), columns=[f'feature_{i}' for i in range(12)])

print(f"训练集: {X_train.shape[0]} 样本, {X_train.shape[1]} 特征")
print(f"测试集: {X_test.shape[0]} 样本, {X_test.shape[1]} 特征")

# 训练并预测
print("\n🚀 开始测试 TabPFN...")
try:
    model = TabPFNRegressor()
    print("   模型初始化成功")
    
    print("   开始训练...")
    model.fit(X_train, y_train.values)
    print("   训练完成")
    
    print("   开始预测...")
    predictions = model.predict(X_test)
    print("   预测完成")
    
    print(f"\n✅ TabPFN 测试成功!")
    print(f"   预测形状: {predictions.shape}")
    print(f"   预测值示例: {predictions[:5]}")
    print(f"   预测值范围: [{predictions.min():.4f}, {predictions.max():.4f}]")
    
except Exception as e:
    print(f"\n❌ TabPFN 测试失败: {e}")
    import traceback
    traceback.print_exc()