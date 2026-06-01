#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
TabPFN CPU vs GPU 预测速度对比 (使用本地 v3 模型)
"""

import time
import numpy as np
import os
from tabpfn import TabPFNRegressor

# 本地模型路径 (相对于脚本所在目录的权重文件夹)
LOCAL_MODEL_PATH = "tabpfn_3_weights/tabpfn-v3-regressor-v3_default.ckpt"

def test_prediction_speed(device, model_path, n_estimators=4, n_train=200, n_test=200, n_features=12):
    """测试指定设备的预测速度"""
    print(f"\n🔧 测试设备: {device.upper()}")
    print(f"   模型路径: {model_path}")
    
    # 生成随机数据
    np.random.seed(42)
    X_train = np.random.rand(n_train, n_features).astype(np.float32)
    y_train = np.random.rand(n_train).astype(np.float32)
    X_test = np.random.rand(n_test, n_features).astype(np.float32)
    
    # 创建模型 (使用本地权重)
    print(f"   创建模型 (n_estimators={n_estimators})...")
    model = TabPFNRegressor(
        model_path=model_path,
        device=device,
        n_estimators=n_estimators
    )
    
    # 训练
    t_start = time.time()
    model.fit(X_train, y_train)
    t_fit = time.time() - t_start
    print(f"   训练耗时: {t_fit:.2f} 秒")
    
    # 预热
    for _ in range(2):
        _ = model.predict(X_test)
    
    # 正式测试 (5次取平均)
    times = []
    for _ in range(5):
        t0 = time.time()
        _ = model.predict(X_test)
        t1 = time.time()
        times.append(t1 - t0)
    
    avg_time = np.mean(times)
    std_time = np.std(times)
    print(f"   预测 {n_test} 个样本: {avg_time:.4f} ± {std_time:.4f} 秒 (5次)")
    return avg_time

def main():
    print("=" * 60)
    print("TabPFN 本地 v3 模型性能对比 (CPU vs GPU)")
    print("=" * 60)
    
    import torch
    print(f"PyTorch 版本: {torch.__version__}")
    print(f"CUDA 可用: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"GPU 型号: {torch.cuda.get_device_name(0)}")
    
    # 检查本地模型文件是否存在
    if not os.path.exists(LOCAL_MODEL_PATH):
        print(f"\n❌ 错误: 找不到本地模型文件 {LOCAL_MODEL_PATH}")
        print("   请确认路径是否正确，或修改 LOCAL_MODEL_PATH 变量。")
        return
    
    # 测试 CPU
    time_cpu = test_prediction_speed(device="cpu", model_path=LOCAL_MODEL_PATH, n_estimators=4)
    
    # 测试 GPU
    if torch.cuda.is_available():
        time_gpu = test_prediction_speed(device="cuda", model_path=LOCAL_MODEL_PATH, n_estimators=4)
        speedup = time_cpu / time_gpu
        print("\n" + "=" * 60)
        print(f"✅ 加速比: CPU {time_cpu:.4f}s -> GPU {time_gpu:.4f}s = {speedup:.2f}x")
    else:
        print("\n⚠️ 未检测到 CUDA GPU，只测试了 CPU")
    
    print("=" * 60)

if __name__ == "__main__":
    main()