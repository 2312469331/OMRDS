#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
TabPFN 进阶训练模块

推荐方案：AutoTabPFN（官方主推）
- 通过 AutoGluon 进行超参数搜索，加权集成多模型
- Scikit-Learn 风格 API，易用性优秀
- 持续集成 TabPFN-3 等最新特性

已弃用：RF-PFN（官方不再维护）
"""
import torch
import os
import time
import pandas as pd
# 优先导入原生 tabpfn（支持本地模型），失败则降级到云端客户端
try:
    from tabpfn import TabPFNRegressor
    print("✅ 使用原生 tabpfn（支持本地模型）")
    USE_LOCAL_TABPFN = True
except ImportError:
    from tabpfn_client import TabPFNRegressor
    print("⚠️ 使用 tabpfn_client（云端模式，不支持本地模型路径）")
    USE_LOCAL_TABPFN = False
# from tabpfn           
# from tabpfn_client  
# from tabpfn_common_utils  
# from tabpfn_extensions    
# TabPFN API Key
TABPFN_API_KEY = "REMOVED_SECRET"
os.environ["TABPFN_API_KEY"] = TABPFN_API_KEY


# 可用的模型版本
AVAILABLE_MODELS = [
    "auto",           # 自动选择最佳模型
    "v3",             # TabPFN V3（最新版本）
    "v2.6",           # TabPFN V2.6
    "v2.5",           # TabPFN V2.5（基础版本）
    "v2.5_low-skew",  # 低偏斜数据专用
    "v2.5_quantiles", # 分位数归一化版本
    "v2.5_real",      # 实数数据优化版
    "v2.5_small-samples",  # 小样本专用
    "v2.5_variant",   # 变体版本
    "v2",             # TabPFN V2（旧版本）
]

# 包装（保持与原接口一致）
class WrappedPredictor:
    def __init__(self, inner_model, feature_names):
        self.inner_model = inner_model
        self.feature_names = feature_names
    def predict(self, X):
        if hasattr(X, 'columns'):
            return self.inner_model.predict(X[self.feature_names])
        return self.inner_model.predict(X)
def train_tabpfn_advanced(X_train, y_train, X_test, y_test, target_vars,
                         mode='basic', thinking_effort='high',
                         n_estimators=1, max_time=120, model_version='auto',
                         model_path=None, device='auto'):   # 新增 device 参数，默认为 auto
    """
    极简版 TabPFN 训练器
    - 优先使用 model_path 指定的本地模型（文件或目录）
    - 如果 model_path 无效，则使用 model_version 预定义模型
    - 自动检测 GPU（device='auto' 时）
    """
    print(f"\n=== TabPFN 训练（极简模式）===")
    predictors = {}
    train_times = {}

    # 确定最终的模型路径
    final_model_path = None
    if model_path and os.path.exists(model_path):
        # 如果是目录，尝试查找默认的回归模型文件
        if os.path.isdir(model_path):
            regressor_files = [f for f in os.listdir(model_path)
                               if f.startswith('tabpfn-v3-regressor') and f.endswith('.ckpt')]
            if regressor_files:
                default_file = next((f for f in regressor_files if 'default' in f), regressor_files[0])
                final_model_path = os.path.join(model_path, default_file)
                print(f"✅ 使用本地模型目录: {model_path} -> {default_file}")
            else:
                print(f"⚠️ 目录中未找到回归模型，将使用预定义版本 {model_version}")
        else:
            final_model_path = model_path
            print(f"✅ 使用本地模型文件: {final_model_path}")
    else:
        print(f"⚠️ 未提供有效本地模型路径，使用预定义版本: {model_version}")

    for target in target_vars:
        print(f"\n训练 {target}...")
        start_time = time.time()

        # 创建模型
        if final_model_path:
            model = TabPFNRegressor(
                model_path=final_model_path,
                n_estimators=n_estimators,
                device=device,
                fit_mode="fit_with_cache",         # 缓存 Transformer KV，后续预测极快
            )
        else:
            model = TabPFNRegressor(
                model_path=model_version,
                n_estimators=n_estimators,
                device=device,
                fit_mode="fit_with_cache",         # 缓存 Transformer KV，后续预测极快
            )

        # 训练
        model.fit(X_train, y_train[target].values)
        train_times[target] = time.time() - start_time



        predictors[target] = WrappedPredictor(model, X_train.columns.tolist())
        print(f"  {target} 训练完成，耗时: {train_times[target]:.2f}秒")

    return predictors, train_times, {}   # leaderboards 为空字典

def get_tabpfn_modes():
    """获取可用的 TabPFN 训练模式"""
    return {
        'basic': '基础模式（默认单模型）',
        'autotabpfn': 'AutoTabPFN（后验集成，官方推荐）',
        'rf-pfn': 'RF-PFN（需要额外安装 tabpfn-extensions[rf-pfn]）',
        'thinking': '思考模式（API Exclusive，需要配额）'
    }


if __name__ == '__main__':
    # 示例用法
    print("TabPFN 进阶训练模块")
    print("可用模式:", get_tabpfn_modes())
# def train_tabpfn_advanced(X_train, y_train, X_test, y_test, target_vars,
#                          mode='basic', thinking_effort='high',
#                          n_estimators=1, max_time=120, model_version='auto',
#                          model_path=None):
#     """训练 TabPFN 模型（支持多种进阶配置）

#     Args:
#         mode: 训练模式
#             - 'basic': 基础模式（使用本地模型）
#             - 'autotabpfn': AutoTabPFN（官方推荐，后验集成）
#             - 'rf-pfn': RF-PFN 混合模型（已弃用）
#             - 'thinking': 思考模式（需要 API 配额和 ≥500 行数据）
#         thinking_effort: 思考模式强度，可选 'medium' 或 'high'
#         n_estimators: 集成模型数量（基础模式）
#         max_time: AutoTabPFN 搜索时间限制（秒）
#         model_version: 模型版本，可选 'auto', 'v3', 'v2.6', 'v2.5', 'v2.5_small-samples' 等
#         model_path: 本地模型路径（优先使用）

#     Returns:
#         predictors: 预测器字典
#         train_times: 训练时间字典
#         leaderboards: 空字典（保持接口一致）
#     """
#     print(f"\n=== TabPFN 训练模式: {mode} ===")
    
#     predictors = {}
#     train_times = {}

#     for target in target_vars:
#         print(f"\n训练 {target}...")
#         start_time = time.time()

#         if mode == 'autotabpfn':
#             # Lv 2: AutoTabPFN（官方推荐的开箱即用最强模式）
#             try:
#                 from tabpfn_extensions import AutoTabPFNRegressor
#                 model = AutoTabPFNRegressor(
#                     max_time=max_time,
#                     n_estimators=n_estimators,
#                     ignore_pretraining_limits=True,
#                     presets='medium'  # 使用中等预设（适用于 CPU 环境）
#                 )
#                 print("✅ 使用 AutoTabPFNRegressor (presets='medium')")
#             except Exception as e:
#                 print(f"⚠️ AutoTabPFN 初始化失败: {str(e)[:100]}")
#                 print("   降级到云端 API 模式")
#                 model = TabPFNRegressor(thinking_mode=True, thinking_effort=thinking_effort)

#         elif mode == 'thinking':
#             # Lv 4: 思考模式（API Exclusive）
#             model = TabPFNRegressor(
#                 thinking_mode=True,
#                 thinking_effort=thinking_effort
#             )
#             print(f"✅ 已启用思考模式 (Thinking Mode)")

#         elif mode == 'rf-pfn':
#             # RF-PFN 已弃用（Deprecated）
#             # 官方推荐使用 AutoTabPFN 替代
#             print("⚠️ RF-PFN 模式已弃用（Deprecated）")
#             print("   官方推荐使用 AutoTabPFN 替代")
#             print("   降级到 AutoTabPFN 模式")
#             from tabpfn_extensions import AutoTabPFNRegressor
#             model = AutoTabPFNRegressor(
#                 max_time=max_time,
#                 n_estimators=n_estimators,
#                 ignore_pretraining_limits=True
#             )

#         else:
#             # Lv 1: 基础模式（优先使用本地模型）
#             if model_path and USE_LOCAL_TABPFN:
#                 # 转换为绝对路径
#                 abs_model_path = os.path.abspath(model_path)
#                 if os.path.exists(abs_model_path):
#                     # 如果是目录，自动查找回归模型
#                     if os.path.isdir(abs_model_path):
#                         # 查找回归模型文件
#                         regressor_files = [f for f in os.listdir(abs_model_path) 
#                                           if f.startswith('tabpfn-v3-regressor') and f.endswith('.ckpt')]
#                         if regressor_files:
#                             # 优先选择 default 模型
#                             default_file = next((f for f in regressor_files if 'default' in f), regressor_files[0])
#                             model_file_path = os.path.join(abs_model_path, default_file)
#                             try:
#                                 model = TabPFNRegressor(model_path=model_file_path, n_estimators=n_estimators)
#                                 print(f"✅ 使用本地模型: {model_file_path}")
#                             except Exception as e:
#                                 print(f"⚠️ 加载本地模型失败: {str(e)[:100]}")
#                                 print("   降级到预定义模型...")
#                                 model = TabPFNRegressor(model_path=model_version, n_estimators=n_estimators)
#                                 print(f"✅ 使用基础 TabPFN，模型版本: {model_version}")
#                         else:
#                             print(f"⚠️ 目录中未找到回归模型文件: {abs_model_path}")
#                             print("   降级到预定义模型...")
#                             model = TabPFNRegressor(model_path=model_version, n_estimators=n_estimators)
#                             print(f"✅ 使用基础 TabPFN，模型版本: {model_version}")
#                     else:
#                         # 是文件路径
#                         try:
#                             model = TabPFNRegressor(model_path=abs_model_path, n_estimators=n_estimators)
#                             print(f"✅ 使用本地模型: {abs_model_path}")
#                         except Exception as e:
#                             print(f"⚠️ 加载本地模型失败: {str(e)[:100]}")
#                             print("   降级到预定义模型...")
#                             model = TabPFNRegressor(model_path=model_version, n_estimators=n_estimators)
#                             print(f"✅ 使用基础 TabPFN，模型版本: {model_version}")
#                 else:
#                     print(f"⚠️ 本地模型路径不存在: {abs_model_path}")
#                     print("   请先运行下载脚本: python utils/download_tabpfn_cli.py")
#                     print("   降级到预定义模型...")
#                     model = TabPFNRegressor(model_path=model_version, n_estimators=n_estimators)
#                     print(f"✅ 使用基础 TabPFN，模型版本: {model_version}")
#             else:
#                 # tabpfn_client 或未指定模型路径，使用预定义模型名称
#                 model = TabPFNRegressor(model_path=model_version, n_estimators=n_estimators)
#                 print(f"✅ 使用基础 TabPFN，模型版本: {model_version}")

#         try:
#             model.fit(X_train, y_train[target].values)
#             train_times[target] = time.time() - start_time
#         except Exception as e:
#             print(f"⚠️ 模型训练失败: {str(e)[:100]}")
#             print("   降级到基础云端模式（关闭思考模式，适合小数据集）")
#             # 使用基础云端模式重新训练（不使用 thinking_mode，n_estimators 限制为 8）
#             cloud_n_estimators = min(n_estimators, 8)  # 云端 API 限制最多 8
#             model = TabPFNRegressor(thinking_mode=False, n_estimators=cloud_n_estimators)
#             model.fit(X_train, y_train[target].values)
#             train_times[target] = time.time() - start_time

#         # 包装成与 evaluate_model 兼容的接口
#         class WrappedPredictor:
#             def __init__(self, inner_model, feature_names):
#                 self.inner_model = inner_model
#                 self.feature_names = feature_names

#             def predict(self, X):
#                 if hasattr(X, 'columns'):
#                     return self.inner_model.predict(X[self.feature_names])
#                 return self.inner_model.predict(X)

#         predictors[target] = WrappedPredictor(model, X_train.columns.tolist())
#         print(f"  {target} 训练完成，耗时: {train_times[target]:.2f}秒")

#     return predictors, train_times, {}


