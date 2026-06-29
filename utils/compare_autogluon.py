#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
AutoGluon vs Kriging 性能对比测试脚本

本脚本用于对比 AutoGluon 自动化模型与手工打造的 Kriging 模型的性能，
帮助评估冰箱抽屉项目中模型的性能上限。
"""
from joblib import Memory
import os

# 设置缓存目录
cache_dir = './func_cache'
memory = Memory(cache_dir, verbose=0)

# 用法：在你的函数定义上方加上 @memory.cache
# @memory.cache

import os
import sys
# 获取当前文件所在目录
current_dir = os.path.dirname(os.path.abspath(__file__))
# 获取项目根目录（utils 的上一级目录）
project_root = os.path.dirname(current_dir)

# 将项目根目录添加到 Python 路径
sys.path.insert(0, project_root)
from config import config
input_variables = config.input_variables
output_variables = config.output_variables       
constraints = config.constraints
objective_names = config.objective_names
# 设计变量及边界
input_variables_names = [var['name'] for var in input_variables]
output_variables_names = [var['name'] for var in output_variables]
# ========== 国内镜像配置 ==========
# 设置 Hugging Face 镜像站（国内高速下载 TabPFN 等模型）
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
# 设置 Hugging Face 令牌（用于访问受限模型如 REALTABPFN-V2.5）
os.environ['HF_TOKEN'] = 'REMOVED_SECRET'
print(f"📦 Hugging Face 镜像地址: {os.environ.get('HF_ENDPOINT')}")

# ========== TabPFN API Key 设置 ==========
# 使用 Prior Labs 的 API Key 来调用 TabPFN
TABPFN_API_KEY = "REMOVED_SECRET"

import sys
import time
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.metrics import r2_score, mean_squared_error



# === 导入 plot_config 配置 ===
try:
    from plot_config import PlotConfig
    PLOT_CONFIG_AVAILABLE = True
except ImportError:
    try:
        from utils.plot_config import PlotConfig
        PLOT_CONFIG_AVAILABLE = True
    except ImportError:
        PLOT_CONFIG_AVAILABLE = False
        print("警告：plot_config 模块未找到，将使用默认绘图配置")

# === 尝试导入 AutoGluon ===
try:
    from autogluon.tabular import TabularPredictor
    AUTOGLUON_AVAILABLE = True
except ImportError:
    AUTOGLUON_AVAILABLE = False
    print("警告：AutoGluon 未安装，将跳过 AutoGluon 对比测试")
    print("请运行: pip install autogluon")

# 添加项目路径（从 utils 目录上溯到 src 目录）
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ========================================
# 全局配置变量（可根据需要修改）
# ========================================

# --- 数据配置 ---
TARGET_VARS = ['mass_kg', 'max_deform_value', 'max_stress_value']  # 目标变量列表
DATA_SPLIT_RATIO = 0.2  # 测试集比例
RANDOM_SEED = 42  # 随机种子

# --- 训练配置 ---
TABPFN_MODE = 'basic'  # TabPFN 模式: 'basic', 'autotabpfn', 'thinking'
TABPFN_N_ESTIMATORS = 16  # TabPFN 集成模型数量
TABPFN_MODEL_PATH = './tabpfn_3_weights'  # 本地模型路径

# --- 绘图配置 ---
PLOT_WIDTH_RATIO = '1/2'  # 图表宽度比例
PLOT_DPI = 300  # 图表分辨率
PLOT_FORMATS = ('png', 'pdf','svg')  # 保存格式
SHOW_PLOTS = False  # 是否显示图表

# --- 输出配置 ---
OUTPUT_DIR = './output'  # 输出目录
SAVE_RESULTS = True  # 是否保存结果
VERBOSE = True  # 是否输出详细信息



# 包装成与 evaluate_model 兼容的接口
class WrappedPredictor:
    def __init__(self, inner_model, feature_names):
        self.inner_model = inner_model
        self.feature_names = feature_names  # 保存训练时的列名
    
    def predict(self, X):
        # 确保预测时的列名与训练时一致
        if hasattr(X, 'columns'):
            X = X[self.feature_names]  # 使用训练时的列名顺序
            return self.inner_model.predict(X)  # 传递 DataFrame 而不是 numpy 数组
        else:
            return self.inner_model.predict(X)
        

# Create model wrapper that mimics SurrogateModel interface
class ModelWrapper:
    def __init__(self, predictors, model_name,design_vars):
        self.predictors = predictors
        self.design_vars = design_vars
        self.model_name = model_name
        # SurrogateProblem expects a 'models' attribute
        self.models = {'mass_kg': None, 'max_deform_value': None, 'max_stress_value': None}
        # Timing statistics
        self.total_predict_time = 0.0
        self.predict_count = 0
    
    def predict(self, X):
        import time
        start_time = time.time()
        
        results = {}
        n_samples = X.shape[0] if hasattr(X, 'shape') else len(X)
        
        if hasattr(self.predictors, 'predict'):
            # Kriging model
            pred_result = self.predictors.predict(X)
            for name in ['mass_kg', 'max_deform_value', 'max_stress_value']:
                if name in pred_result:
                    results[name] = pred_result[name]
        else:
            # AutoGluon/TabPFN models
            X_df = pd.DataFrame(X, columns=self.design_vars)
            for name in ['mass_kg', 'max_deform_value', 'max_stress_value']:
                if name in self.predictors:
                    pred = self.predictors[name].predict(X_df)
                    # Handle both pandas.Series and numpy.ndarray
                    if hasattr(pred, 'values'):
                        results[name] = (pred.values, np.zeros_like(pred.values))
                    else:
                        results[name] = (pred, np.zeros_like(pred))
        
        elapsed = time.time() - start_time
        self.total_predict_time += elapsed
        self.predict_count += 1
        
        print(f"  [{self.model_name}] Predict {n_samples} samples: {elapsed:.4f}s "
                f"(avg: {self.total_predict_time/self.predict_count:.4f}s)")
        
        return results
    

def load_data(data_file="results_doe.csv"):
    """Load training and testing data
    
    Args:
        data_file: Data file name, defaults to results_doe.csv
    """
    from config import DATA_DIR, DESIGN_VARS
    
    # Design variables (from config)
    # Support both dict format {name: (min, max, unit)} and list format [{name, lower, upper, unit}]
    if isinstance(DESIGN_VARS, dict):
        design_vars = list(DESIGN_VARS.keys())
    else:
        design_vars = [var['name'] for var in DESIGN_VARS]
    
    # Target variables (original English column names)
    target_vars =TARGET_VARS
    
    # Load data (prefer specified dataset)
    result_csv = DATA_DIR / data_file
    if not result_csv.exists():
        print(f"Warning: Cannot find data file {result_csv}, trying default file")
        result_csv = DATA_DIR / "results.csv"
    
    if not result_csv.exists():
        print(f"Error: Cannot find data file {result_csv}")
        return None, None
    
    train_df = pd.read_csv(result_csv)
    train_df = train_df[train_df['success'] == True]
    
    # Check for external test set
    test_csv = DATA_DIR / "test_set_results.csv"
    if test_csv.exists():
        print(f"Found external test set: {test_csv}")
        test_df = pd.read_csv(test_csv)
        test_df = test_df[test_df['success'] == True]
        use_external_test = True
    else:
        print("No external test set found, splitting from training data")
        use_external_test = False
    
    # Ensure all variables exist
    available_train_vars = train_df.columns.tolist()
    design_vars = [v for v in design_vars if v in available_train_vars]
    target_vars = [v for v in target_vars if v in available_train_vars]
    
    X_train = train_df[design_vars]
    y_train = train_df[target_vars]
    
    if use_external_test:
        # Use external test set
        X_test = test_df[design_vars]
        y_test = test_df[target_vars]
    else:
        # Split from training data
        from sklearn.model_selection import train_test_split
        X_train, X_test, y_train, y_test = train_test_split(
            X_train, y_train, test_size=0.2, random_state=42
        )
    
    print(f"数据加载完成：")
    print(f"  训练集：{len(X_train)}")
    print(f"  测试集：{len(X_test)} ({'独立测试集' if use_external_test else '划分'})")
    print(f"  设计变量：{design_vars}")
    print(f"  目标变量：{target_vars}")
    
    return X_train, X_test, y_train, y_test, design_vars, target_vars

def train_kriging(X_train, y_train, design_vars, target_vars):
    """训练 Kriging 代理模型"""
    from sampling.surrogate_training import SurrogateModel
    
    print("\n=== 开始训练 Kriging 模型 ===")
    start_time = time.time()
    alpha = {

        'mass_kg': 0,
        'max_deform_value': 0,
        'max_stress_value': 0
    }   # 结尾不要逗号
    white_noise_bounds={
        'mass_kg': (0.01, 1e1),            # 允许极低噪声，但保留限制
        'max_stress_value': (0.1, 1e1),    # σ≥0.316，强力压制
        'max_deform_value': (0.040, 1e1),   # 中等

    }
    noise_level={
        'mass_kg': 0.1,          # 质量基本确定 → 低噪声
        'max_deform_value': 0.2,  # 变形中等噪声
        'max_stress_value': 0.3162,  # 应力高噪声
    }
    nu={
    'mass_kg': 2.5,
    'max_deform_value': 2.5,
    'max_stress_value': 2.5,
    }
    model = SurrogateModel(save_dir="./plots/autogluon_compare",auto_reduction=True,nu=nu,noise_level=noise_level,white_noise_bounds=white_noise_bounds,alpha=alpha,input_variables=input_variables,output_variables=output_variables)
    model.fit(X_train, y_train)
    
    # # 生成 ARD 特征重要性热力图
    model.plot_ard_importance_heatmap()
    
    train_time = time.time() - start_time
    print(f"Kriging 模型训练完成，耗时: {train_time:.2f}秒")
    
    return model, train_time

def train_autogluon_tabpfn(X_train, y_train, X_test, y_test, target_vars):
    """训练 TabPFN 模型（直接使用官方 tabpfn_client）"""
    if not AUTOGLUON_AVAILABLE:
        print("跳过 TabPFN 训练（AutoGluon 未安装）")
        return None, None, None
    
    # 尝试导入官方客户端
    try:
        from tabpfn_client import TabPFNRegressor
        import os
        # 设置 API Key 环境变量（推荐方式）
        os.environ["TABPFN_API_KEY"] = TABPFN_API_KEY
        print("✅ TabPFN API Key 已配置")
    except ImportError:
        print("⚠️ 警告：tabpfn_client 未安装，TabPFN 将不可用")
        print("   请运行: pip install tabpfn-client")
        return None, None, None

    print("\n=== 开始训练 TabPFN 模型（官方客户端） ===")
    predictors = {}
    train_times = {}
    leaderboards = {}

    for target in target_vars:
        print(f"\n训练 {target} 的 TabPFN 模型...")
        start_time = time.time()

        # 直接使用 TabPFNRegressor
        model = TabPFNRegressor()
        model.fit(X_train, y_train[target].values)  # 注意传入 numpy 数组

        train_times[target] = time.time() - start_time



        predictors[target] = WrappedPredictor(model, X_train.columns.tolist())
        leaderboards[target] = pd.DataFrame()  # 空 leaderboard，不影响主流程

        print(f"  {target} TabPFN 训练完成，耗时: {train_times[target]:.2f}秒")

    return predictors, train_times, leaderboards



@memory.cache
def train_autogluon(X_train, y_train, X_test, y_test, target_vars, config='default'):
    """训练 AutoGluon 模型，返回 predictors, 训练时间, leaderboards, 集成权重, 特征重要性
    
    Args:
        config: 配置选项
            - 'default': 默认配置（medium_quality）
            - 'zeroshot': 零样本配置（best_quality）
            - 'zeroshot_2025_tabfm': 尖端模型配置（extreme_quality）
            - 'light': 轻量配置（good_quality）
            - 'very_light': 极轻量配置
            - 'toy': 玩具配置，仅用于测试
            - 'multimodal': 多模态配置（需 GPU）
    """
    if not AUTOGLUON_AVAILABLE:
        print("跳过 AutoGluon 训练（未安装）")
        return None, None, None, None, None


    
    print(f"\n=== 开始训练 AutoGluon 模型 [{['name']}] ===")
    print(f"   描述: {['description']}")

    predictors = {}
    train_times = {}
    leaderboards = {}
    ensemble_weights = {}
    feature_importances = {}

    for target in target_vars:
        print(f"\n训练 {target} 的预测模型...")
        start_time = time.time()

        train_data = pd.concat([X_train, y_train[[target]]], axis=1)


        predictor = TabularPredictor(
            label=target,
            eval_metric='r2',  
            path=f'./autogluon_models/{target}',
        ).fit(train_data=train_data,presets='good_quality', num_gpus=1)
        train_times[target] = time.time() - start_time
        predictors[target] = predictor

        # --- 改进1：在 leaderboard 中加入测试集信息 ---
        # 准备测试数据（与训练数据格式一致）
        test_data = pd.concat([X_test, y_test[[target]]], axis=1)
        lb = predictor.leaderboard(test_data, silent=True)  # 传入测试集后，会多出 score_test, pred_time_test 等列
        leaderboards[target] = lb

        # --- 改进2：提取 WeightedEnsemble 的权重（使用官方 API）---
        if 'WeightedEnsemble_L2' in predictor.model_names():
            try:
                # 加载集成模型对象
                ensemble_model = predictor._trainer.load_model('WeightedEnsemble_L2')
                
                # 使用官方API获取权重：对于集成模型，compute_feature_importance 返回的就是基模型权重
                weights_series = ensemble_model.compute_feature_importance(
                    X=test_data.drop(columns=[target]), 
                    y=test_data[target]
                )
                # weights_series 是一个 Pandas Series，index是基模型名，value是对应权重
                base_models = weights_series.index.tolist()
                weights = weights_series.values.tolist()
                
                if weights and base_models:
                    ensemble_weights[target] = {'models': base_models, 'weights': weights}
                    print(f"  {target} 集成模型权重已通过官方API提取")
                else:
                    ensemble_weights[target] = None
                    print(f"  {target} 集成模型权重提取失败（权重或模型名为空）")
            except Exception as e:
                print(f"  {target} 集成权重提取失败: {e}")
                ensemble_weights[target] = None
        else:
            ensemble_weights[target] = None

        # --- 改进3：计算特征重要性（基于测试集）---
        print(f"  正在计算 {target} 的特征重要性...")
        try:
            # feature_importance 返回 DataFrame，包含 importance, pvalue, n 等信息
            feat_imp = predictor.feature_importance(test_data, silent=True)
            feature_importances[target] = feat_imp
        except Exception as e:
            print(f"  特征重要性计算失败: {e}")
            feature_importances[target] = None

        print(f"  {target} 训练完成，耗时: {train_times[target]:.2f}秒")

    return predictors, train_times, leaderboards, ensemble_weights, feature_importances
def _find_pareto_front_mask(y):
    """找出 Pareto 最优点的 mask（所有目标最小化）。
    
    Args:
        y: DataFrame or ndarray, shape (n_samples, n_objectives)
    
    Returns:
        boolean mask, True 表示该点是 Pareto 最优
    """
    costs = y.values if isinstance(y, pd.DataFrame) else np.asarray(y, dtype=float)
    n = costs.shape[0]
    is_efficient = np.ones(n, dtype=bool)
    for i in range(n):
        if is_efficient[i]:
            # j 支配 i: 所有目标 <= 且至少一个 <
            is_efficient[is_efficient] = np.any(costs[is_efficient] < costs[i], axis=1)
            is_efficient[i] = True
    return is_efficient


def evaluate_model(model, X_test, y_test, model_name, is_kriging=True, mask=None):
    """评估模型性能（若 mask 不为 None，则仅评估 mask 选中的子集）"""
    if mask is not None:
        X_test = X_test[mask]
        y_test = y_test[mask]
    
    results = {}
    
    if is_kriging:
        # Kriging 模型预测
        preds = model.predict(X_test)
        for target in y_test.columns:
            y_true = y_test[target].values
            y_pred = preds[target][0]
            
            r2 = r2_score(y_true, y_pred)
            rmse = np.sqrt(mean_squared_error(y_true, y_pred))
            mae = np.mean(np.abs(y_true - y_pred))
            
            results[target] = {
                'R2': r2,
                'RMSE': rmse,
                'MAE': mae
            }
    else:
        # AutoGluon 模型预测
        for target, predictor in model.items():
            y_true = y_test[target].values
            y_pred = predictor.predict(X_test)
            
            r2 = r2_score(y_true, y_pred)
            rmse = np.sqrt(mean_squared_error(y_true, y_pred))
            mae = np.mean(np.abs(y_true - y_pred))
            
            results[target] = {
                'R2': r2,
                'RMSE': rmse,
                'MAE': mae
            }
    
    # 打印结果
    print(f"\n=== {model_name} 测试集评估结果 ===")
    for target, metrics in results.items():
        print(f"  {target}:")
        print(f"    R² = {metrics['R2']:.4f}")
        print(f"    RMSE = {metrics['RMSE']:.6f}")
        print(f"    MAE = {metrics['MAE']:.6f}")
    
    return results

def compare_results(kriging_results, autogluon_results, kriging_time, autogluon_times,
                    leaderboards, ensemble_weights, feature_importances,
                    tabpfn_results=None, tabpfn_times=None,
                    kriging_frontier=None, autogluon_frontier=None, tabpfn_frontier=None,
                    n_frontier=None, n_total=None):
    """对比模型结果（支持 Kriging、AutoGluon、TabPFN），含前沿区域精度"""
    has_frontier = kriging_frontier is not None

    print("\n" + "="*60)
    if tabpfn_results:
        print("     Kriging vs AutoGluon vs TabPFN 性能对比")
    else:
        print("          Kriging vs AutoGluon 性能对比")
    print("="*60)
    
    # 准备对比数据（全量 + 前沿）
    comparison_data = []
    # 定义英文到中文的映射
    target_name_map = {
        'mass_kg': '质量',
        'max_deform_value': '最大变形',
        'max_stress_value': '最大应力'
    }

    for target in kriging_results.keys():
        kriging = kriging_results[target]
        autogluon = autogluon_results[target]

        label = target_name_map.get(target, target)
        
        row = {
            '目标变量': label,
            '数据范围': '全量',
            'Kriging R²': f"{kriging['R2']:.4f}",
            'AutoGluon R²': f"{autogluon['R2']:.4f}",
            'Kriging RMSE': f"{kriging['RMSE']:.6f}",
            'AutoGluon RMSE': f"{autogluon['RMSE']:.6f}",
        }
        if tabpfn_results:
            tabpfn = tabpfn_results[target]
            row['TabPFN R²'] = f"{tabpfn['R2']:.4f}"
            row['TabPFN RMSE'] = f"{tabpfn['RMSE']:.6f}"
        comparison_data.append(row)

        # 前沿区域行
        if has_frontier:
            kf = kriging_frontier.get(target)
            af = autogluon_frontier.get(target)
            row_f = {
                '目标变量': '',
                '数据范围': '前沿',
                'Kriging R²': f"{kf['R2']:.4f}" if kf else '-',
                'AutoGluon R²': f"{af['R2']:.4f}" if af else '-',
                'Kriging RMSE': f"{kf['RMSE']:.6f}" if kf else '-',
                'AutoGluon RMSE': f"{af['RMSE']:.6f}" if af else '-',
            }
            if tabpfn_results and tabpfn_frontier:
                tf = tabpfn_frontier.get(target)
                row_f['TabPFN R²'] = f"{tf['R2']:.4f}" if tf else '-'
                row_f['TabPFN RMSE'] = f"{tf['RMSE']:.6f}" if tf else '-'
            comparison_data.append(row_f)
    
    # 转换为 DataFrame 并打印
    comparison_df = pd.DataFrame(comparison_data)
    if n_frontier is not None:
        print(f"\n前沿区域: {n_frontier}/{n_total} 个测试点")
    print(comparison_df.to_string(index=False))
    
    # 打印训练时间对比
    print("\n=== 训练时间对比 ===")
    print(f"Kriging 总训练时间: {kriging_time:.2f}秒")
    for target, t in autogluon_times.items():
        print(f"AutoGluon {target}: {t:.2f}秒")
    print(f"AutoGluon 总训练时间: {sum(autogluon_times.values()):.2f}秒")
    if tabpfn_times:
        for target, t in tabpfn_times.items():
            print(f"TabPFN {target}: {t:.2f}秒")
        print(f"TabPFN 总训练时间: {sum(tabpfn_times.values()):.2f}秒")
    
    # 保存对比结果（CSV 给人看）
    comparison_df.to_csv('./data/model_comparison_results.csv', index=False)
    print("\n对比结果已保存至 ./data/model_comparison_results.csv")

    # 保存对比结果（JSON 给程序用，保留层级结构）
    comparison_json = {}
    if n_frontier is not None:
        comparison_json["meta"] = {
            "n_frontier": int(n_frontier),
            "n_total": int(n_total),
            "frontier_ratio": round(float(n_frontier) / float(n_total), 4) if n_total else 0
        }
    for target in kriging_results.keys():
        entry = {
            "full": dict(kriging_results[target]),
        }
        if has_frontier and kriging_frontier.get(target):
            entry["frontier"] = dict(kriging_frontier[target])
        model_entry = {
            "Kriging": entry,
            "AutoGluon": {"full": dict(autogluon_results[target])},
        }
        if has_frontier and autogluon_frontier.get(target):
            model_entry["AutoGluon"]["frontier"] = dict(autogluon_frontier[target])
        if tabpfn_results:
            model_entry["TabPFN"] = {"full": dict(tabpfn_results[target])}
            if has_frontier and tabpfn_frontier and tabpfn_frontier.get(target):
                model_entry["TabPFN"]["frontier"] = dict(tabpfn_frontier[target])
        comparison_json[target] = model_entry
    
    import json
    with open('./data/model_comparison_results.json', 'w', encoding='utf-8') as f:
        json.dump(comparison_json, f, indent=2, ensure_ascii=False)
    print("对比结果已保存至 ./data/model_comparison_results.json")
    
    # 绘制对比图（传入 TabPFN 结果）
    plot_comparison(comparison_df, kriging_time, autogluon_times, tabpfn_times)
    # ========== 新增内容 ==========
    print("\n" + "="*60)
    print("           AutoGluon 内部诊断信息")
    print("="*60)

    for target in autogluon_results.keys():
        print(f"\n>>> 目标变量: {target}")

        # 1. 测试集上 leaderboard 前5名
        lb = leaderboards[target]
        if lb is None:
            print("  警告：leaderboard 为空，跳过内部诊断")
            continue
        
        # leaderboard 默认按 score_val 排序，但我们可以显示测试集分数
        # AutoGluon 不同版本可能使用 score_test 或 score 作为列名
        if 'score_test' in lb.columns:
            top5 = lb.nlargest(5, 'score_test')[['model', 'score_test', 'fit_time', 'pred_time_test']]
        elif 'score' in lb.columns:
            top5 = lb.nlargest(5, 'score')[['model', 'score', 'fit_time', 'pred_time']]
        else:
            top5 = lb.head(5)[['model', 'score_val', 'fit_time', 'pred_time_val']]
        print("  测试集上表现最好的5个模型（按测试分数）:")
        print(top5.to_string(index=False))

        # 2. 集成模型权重
        if ensemble_weights.get(target):
            ew = ensemble_weights[target]
            print("  WeightedEnsemble_L2 各基模型权重:")
            for m, w in zip(ew['models'], ew['weights']):
                # 处理 w 可能是列表的情况（某些版本返回嵌套列表）
                if isinstance(w, list):
                    weight_val = w[0] if len(w) > 0 else 0.0
                else:
                    weight_val = w
                print(f"    {m}: {weight_val:.4f}")
        else:
            print("  未找到 WeightedEnsemble_L2 或权重信息")

        # 3. 特征重要性 (Top-5)
        if feature_importances.get(target) is not None:
            fi = feature_importances[target]
            fi = fi.sort_values('importance', ascending=False)
            print("  特征重要性 Top-5:")
            # 兼容不同版本的 p-value 列名
            pvalue_col = 'pvalue' if 'pvalue' in fi.columns else 'p_value'
            for idx, row in fi.head(5).iterrows():
                print(f"    {idx}: {row['importance']:.4f} (p-value={row[pvalue_col]:.3e})")
        else:
            print("  特征重要性未计算成功")

    # 保存扩展的诊断信息到 CSV
    # 保存特征重要性
    for target, fi in feature_importances.items():
        if fi is not None:
            fi.to_csv(f'./data/autogluon_feature_importance_{target}.csv')
    print("\n特征重要性已保存至 ./data/autogluon_feature_importance_*.csv")

    # 保存集成权重
    weights_summary = []
    for target, ew in ensemble_weights.items():
        if ew:
            for m, w in zip(ew['models'], ew['weights']):
                weights_summary.append({'target': target, 'model': m, 'weight': w})
    if weights_summary:
        pd.DataFrame(weights_summary).to_csv('./data/autogluon_ensemble_weights.csv', index=False)
        print("集成权重已保存至 ./data/autogluon_ensemble_weights.csv")

def plot_comparison(comparison_df, kriging_time, autogluon_times, tabpfn_times=None):
    """绘制模型对比图（充分利用 plot_config 配置）"""
    # 初始化配置

    config = PlotConfig()

    
    targets = comparison_df['目标变量']
    x = np.arange(len(targets))
    
    # 根据模型数量调整柱子宽度
    has_tabpfn = 'TabPFN R²' in comparison_df.columns
    if has_tabpfn:
        width = 0.25  # 三个模型时使用更窄的柱子
    else:
        width = 0.35  # 两个模型时使用较宽的柱子
    
    # === R² 对比图（独立文件）===
    fig_width, fig_height = config.get_figure_size(width_ratio='1',aspect_ratio=1.5)
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    kriging_r2 = comparison_df['Kriging R²'].astype(float)
    autogluon_r2 = comparison_df['AutoGluon R²'].astype(float)
    
    if has_tabpfn:
        tabpfn_r2 = comparison_df['TabPFN R²'].astype(float)
        bars1 = ax.bar(x - width, kriging_r2, width, label='Kriging', 
                       color="#323536", edgecolor='white', linewidth=0.5)
        bars2 = ax.bar(x, autogluon_r2, width, label='AutoGluon', 
                       color='#ff7f0e', edgecolor='white', linewidth=0.5)
        bars3 = ax.bar(x + width, tabpfn_r2, width, label='TabPFN', 
                       color='#2ca02c', edgecolor='white', linewidth=0.5)
        all_bars = [bars1, bars2, bars3]
    else:
        bars1 = ax.bar(x - width/2, kriging_r2, width, label='Kriging', 
                       color='#1f77b4', edgecolor='white', linewidth=0.5)
        bars2 = ax.bar(x + width/2, autogluon_r2, width, label='AutoGluon', 
                       color='#ff7f0e', edgecolor='white', linewidth=0.5)
        all_bars = [bars1, bars2]
    
    if config.show_axis_labels:
        ax.set_ylabel('R² Score')
    if config.show_title:
        ax.set_title('模型 R² 对比')
    if config.show_tick_labels:
        ax.set_xticks(x)
        ax.set_xticklabels(targets, rotation=45, ha='right')
    if config.show_legend:
        ax.legend()
    if config.show_grid:
        ax.grid(True, alpha=0.3, linestyle='--')
    
    # 自动调整 y 轴范围（根据实际数据范围）
    all_values = np.concatenate([kriging_r2, autogluon_r2])
    if has_tabpfn:
        all_values = np.concatenate([all_values, tabpfn_r2])
    
    min_val = np.min(all_values)
    max_val = np.max(all_values)
    
    # 计算合适的 y 轴范围（留出足够的边距）
    range_val = max_val - min_val
    
    # 底部余量：至少 0.05，或范围的 10%（取较大者）
    bottom_margin = max(0.05, range_val * 0.1)
    y_min = max(0, min_val - bottom_margin)
    
    # 顶部余量：至少 0.08（给标签留出空间），或范围的 15%（取较大者）
    top_margin = max(0.08, range_val * 0.15)
    y_max = min(1.05, max_val + top_margin)  # 允许略微超过 1.0 以显示标签
    
    # 如果范围太小，强制最小范围
    if y_max - y_min < 0.15:
        y_min = max(0, y_max - 0.15)
    
    ax.set_ylim(y_min, y_max)
    
    # 在柱子上显示数值（与坐标轴精度一致，两位小数）
    for bars in all_bars:
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height + (y_max - y_min) * 0.01,
                    f'{height:.2f}', ha='center', va='bottom')
    
    plt.tight_layout()
    config.save_figure(fig, 'model_comparison_r2')
    print(f"\nR² 对比图已保存至 {config.save_dir}/model_comparison_r2.*")
    plt.close()
    fig_width, fig_height = config.get_figure_size(width_ratio='1/3')

    # === RMSE 对比图（每个目标变量单独一张图）===
    for i, target in enumerate(targets):
        fig, ax = plt.subplots(figsize=(fig_width, fig_height))
        
        # 获取当前目标的 RMSE 值
        kriging_val = comparison_df.loc[i, 'Kriging RMSE']
        autogluon_val = comparison_df.loc[i, 'AutoGluon RMSE']
        
        # 准备数据
        model_names = ['Kriging', 'AutoGluon']
        rmse_values = [float(kriging_val), float(autogluon_val)]
        colors = ['#1f77b4', '#ff7f0e']
        
        if has_tabpfn:
            tabpfn_val = comparison_df.loc[i, 'TabPFN RMSE']
            model_names.append('TabPFN')
            rmse_values.append(float(tabpfn_val))
            colors.append('#2ca02c')
        
        # 绘制柱状图
        bar_positions = np.arange(len(model_names))
        bar_width = 0.4 if len(model_names) == 2 else 0.3
        bars = ax.bar(bar_positions, rmse_values, width=bar_width, 
                      color=colors, edgecolor='white', linewidth=0.5)
        
        if config.show_axis_labels:
            ax.set_ylabel('RMSE')
        if config.show_title:
            ax.set_title(f'{target} - RMSE 对比')
        if config.show_tick_labels:
            ax.set_xticks(bar_positions)
            ax.set_xticklabels(model_names)
        if config.show_grid:
            ax.grid(True, alpha=0.3, linestyle='--')
        
        # 自动调整 y 轴范围
        max_val = max(rmse_values)
        ax.set_ylim(0, max_val * 1.15)
        
        # 先绘制图表，让 matplotlib 自动计算坐标轴
        plt.tight_layout()
        
        # 获取坐标轴的科学计数法系数（必须在绘制后获取）
        scale = 1.0
        formatter = ax.yaxis.get_major_formatter()
        if hasattr(formatter, 'get_offset'):
            offset = formatter.get_offset()
            if offset:
                try:
                    scale = float(offset)
                except:
                    pass
        
        # 根据坐标轴的科学计数法显示柱子数值
        for bar in bars:
            height = bar.get_height()
            # 使用坐标轴的缩放系数
            display_val = height / scale
            ax.text(bar.get_x() + bar.get_width()/2., height * 1.02,
                    f'{display_val:.2f}', ha='center', va='bottom', )
        
        plt.tight_layout()
        config.save_figure(fig, f'model_comparison_rmse_{target}')
        print(f"RMSE 对比图已保存至 {config.save_dir}/model_comparison_rmse_{target}.*")
        plt.close()


def plot_residuals(autogluon_predictors, kriging_model, X_test, y_test, tabpfn_predictors=None):
    """绘制残差图（每个模型单独保存为一张图）"""
    if not PLOT_CONFIG_AVAILABLE:
        print("跳过残差图：plot_config 未加载")
        return
    config = PlotConfig(width_ratio='1/3')
    fig_width, fig_height = config.get_figure_size(width_ratio='1/3')
    scatter_size = config.get_scatter_size(width_ratio='1/3')
    targets = y_test.columns
    
    model_names = ['Kriging', 'AutoGluon']
    model_colors = ['#1f77b4', '#ff7f0e']
    predictors = [kriging_model, autogluon_predictors]
    
    if tabpfn_predictors:
        model_names.append('TabPFN')
        model_colors.append('#2ca02c')
        predictors.append(tabpfn_predictors)
    
    for target in targets:
        y_true = y_test[target].values
        
        for model_name, model_color, predictor in zip(model_names, model_colors, predictors):
            fig, ax = plt.subplots(figsize=(fig_width, fig_height))
            
            # 获取预测值并计算残差
            if model_name == 'Kriging':
                preds = predictor.predict(X_test)[target][0]
            else:
                preds = predictor[target].predict(X_test)
            residuals = y_true - preds
            
            ax.scatter(preds, residuals, alpha=0.6, s=scatter_size, color=model_color, label=model_name)
            ax.axhline(y=0, color='r', linestyle='--', alpha=0.5)
            
            # 使用配置统一设置显示选项，并根据返回值决定是否显示元素
            display_settings = config.apply_display_settings(ax)
            
            if display_settings['show_axis_labels']:
                ax.set_xlabel('预测值')
                ax.set_ylabel('残差')
            if display_settings['show_title']:
                ax.set_title(f'{target} - 残差')
            if display_settings['show_legend']:
                ax.legend()
            
            plt.tight_layout()
            filename = f'{target}_{model_name.lower()}_residuals'
            config.save_figure(fig, filename)
            print(f"残差图已保存至 {config.save_dir}/{filename}.*")
            plt.close()
    
    # 绘制预测值 vs 真实值散点图
    plot_pred_vs_true(autogluon_predictors, kriging_model, X_test, y_test, tabpfn_predictors)

def plot_pred_vs_true(autogluon_predictors, kriging_model, X_test, y_test, tabpfn_predictors=None):
    """绘制预测值 vs 真实值散点图（带 y=x 参考线）- 每个模型单独保存为一张图"""
    if not PLOT_CONFIG_AVAILABLE:
        return
    config = PlotConfig(width_ratio='1/3')
    fig_width, fig_height = config.get_figure_size(width_ratio='1/3')
    scatter_size = config.get_scatter_size(width_ratio='1/3')
    targets = y_test.columns
    
    model_names = ['Kriging', 'AutoGluon']
    model_colors = ['#1f77b4', '#ff7f0e']
    predictors = [kriging_model, autogluon_predictors]
    
    if tabpfn_predictors:
        model_names.append('TabPFN')
        model_colors.append('#2ca02c')
        predictors.append(tabpfn_predictors)
    
    for target in targets:
        y_true = y_test[target].values
        min_val = min(y_true) * 0.95
        max_val = max(y_true) * 1.05
        
        for idx, (model_name, model_color, predictor) in enumerate(zip(model_names, model_colors, predictors)):
            fig, ax = plt.subplots(figsize=(fig_width, fig_height))
            
            # 获取预测值
            if model_name == 'Kriging':
                preds = predictor.predict(X_test)[target][0]
            else:
                preds = predictor[target].predict(X_test)
            
            ax.scatter(y_true, preds, alpha=0.6, s=scatter_size, color=model_color, label=model_name)
            ax.plot([min_val, max_val], [min_val, max_val], 'r--', alpha=0.5)
            ax.set_xlim(min_val, max_val)
            ax.set_ylim(min_val, max_val)
            
            # 使用配置统一设置显示选项，并根据返回值决定是否显示元素
            display_settings = config.apply_display_settings(ax)
            
            if display_settings['show_axis_labels']:
                ax.set_xlabel('真实值')
                ax.set_ylabel('预测值')
            if display_settings['show_title']:
                ax.set_title(f'{target} - {model_name}')
            if display_settings['show_legend']:
                ax.legend()
            
            plt.tight_layout()
            filename = f'{target}_{model_name.lower()}_pred_vs_true'
            config.save_figure(fig, filename)
            print(f"预测值vs真实值图已保存至 {config.save_dir}/{filename}.*")
            plt.close()

def plot_pareto_fronts_for_models(X_train, y_train, X_test, y_test, design_vars,
                                   kriging_model, autogluon_predictors, tabpfn_predictors=None,
                                   save_dir='./plots', width_ratio=PLOT_WIDTH_RATIO,
                                   pop_size=200, n_gen=100):
    """
    Generate and plot Pareto fronts for multiple models
    
    Args:
        X_train, y_train: Training set data
        X_test, y_test: Test set data
        design_vars: List of design variable names
        kriging_model: Kriging model
        autogluon_predictors: AutoGluon predictors dictionary
        tabpfn_predictors: TabPFN predictors dictionary (optional)
        save_dir: Directory to save plots
        width_ratio: Plot width ratio
        pop_size: NSGA2 population size
        n_gen: NSGA2 number of generations
    """
    print("\n=== Plotting Pareto Fronts ===")
    
    try:
        from sampling.saea_optimizer import nsga2_optimize
        from utils.visualization import plot_pareto_front, plot_combined_pareto
        from config import DESIGN_VARS
        # 准备 CSV 文件路径
        timing_csv_path = './data/nsga2_timing.csv'
        os.makedirs(os.path.dirname(timing_csv_path), exist_ok=True)
        # Create design variable bounds
        # Support both dict format {name: (min, max, unit)} and list format [{name, lower, upper, unit}]
        if isinstance(DESIGN_VARS, dict):
            bounds = np.array([[v[0], v[1]] for v in DESIGN_VARS.values()])
        else:
            bounds = np.array([[var['lower'], var['upper']] for var in DESIGN_VARS])
        
        # 设置绘图配置
        if PLOT_CONFIG_AVAILABLE:
            config = PlotConfig()
            config.save_dir = save_dir
        else:
            config = None
        import pandas as pd

        # 合并训练集和测试集数据用于真实前沿
        train_df = pd.concat([X_train, y_train], axis=1)
        test_df = pd.concat([X_test, y_test], axis=1)
        all_df = pd.concat([train_df, test_df], axis=0).reset_index(drop=True)
        all_df['success'] = True
        
        # No need for Chinese-English mapping, use English names directly
        

        
        # 为每个模型生成 Pareto 前沿
        models_to_plot = [
            ('Kriging', kriging_model),
            ('AutoGluon', autogluon_predictors),
            ('TabPFN', tabpfn_predictors) if tabpfn_predictors is not None else None
        ]
        
        for model_name, model in models_to_plot:
            if model is None:
                continue
                
            print(f"\nGenerating Pareto front for {model_name} model...")
            

            
            wrapped_model = ModelWrapper(model, model_name,design_vars=design_vars)
            
            # 使用 NSGA2 优化器生成 Pareto 前沿
            try:
                # ========== 记录开始时间 ==========
                optimize_start_time = time.perf_counter()
                X_pareto, F_pareto, pred_constraints = nsga2_optimize(
                    wrapped_model, bounds,
                    pop_size=pop_size, n_gen=n_gen,
                    iteration=0,objectives=objective_names, constraints=constraints,
                    soft_constraint=False
                )
                # ========== 计算并记录耗时 ==========
                optimize_elapsed_ms = (time.perf_counter() - optimize_start_time) * 1000
                print(f"nsga2_optimize 优化完成，耗时: {optimize_elapsed_ms:.2f} ms")

                print(f"{model_name} model generated {len(X_pareto)} Pareto front points")
                
                plot_combined_pareto(
                    all_df, objective_names, constraints, iteration=0,
                    F_pareto_pred=F_pareto, G_pareto_pred=pred_constraints,
                    save_dir=save_dir,
                    config=config,
                    width_ratio=width_ratio,
                    model_name=model_name 
                )
                            # 获取模型包装器中的预测统计
                total_predict_s = wrapped_model.total_predict_time
                predict_cnt = wrapped_model.predict_count
                avg_predict_ms = (total_predict_s / predict_cnt * 1000) if predict_cnt > 0 else 0
                # 定义列名
                columns = ['model_name', 'pop_size', 'n_gen', 'total_optimize_time_ms', 
                        'total_predict_time_s', 'predict_count', 'avg_predict_time_ms']
                # 检查文件是否存在，若不存在则写入表头
                file_exists = os.path.isfile(timing_csv_path)
                # 记录到 CSV
                import pandas as pd
                new_row = pd.DataFrame([{
                    'model_name': model_name,
                    'pop_size': pop_size,
                    'n_gen': n_gen,
                    'total_optimize_time_ms': optimize_elapsed_ms,
                    'total_predict_time_s': total_predict_s,
                    'predict_count': predict_cnt,
                    'avg_predict_time_ms': avg_predict_ms
                }])
                
                if file_exists:
                    new_row.to_csv(timing_csv_path, mode='a', header=False, index=False)
                else:
                    new_row.to_csv(timing_csv_path, mode='w', header=True, index=False)
                    file_exists = True  # 写入表头后标记已存在
                
                print(f"  Timing data saved to {timing_csv_path}")
            
                
                print(f"  Timing data saved to {timing_csv_path}")
            except Exception as e:
                import traceback
                print(f"Error generating Pareto front for {model_name}: {e}")
                traceback.print_exc()
                
                print(f"{model_name} Pareto front plot saved to {save_dir}/")
                
            except Exception as e:
                print(f"Error generating Pareto front for {model_name}: {e}")
                import traceback
                traceback.print_exc()
    except ImportError as e:
        print(f"Warning: Cannot import required modules: {e}")
        print("Skipping Pareto front plotting")
    except Exception as e:
        print(f"Error plotting Pareto fronts: {e}")
        import traceback
        traceback.print_exc()


def main():
    """主函数"""
    print("="*60)
    print("    Kriging vs AutoGluon vs TabPFN 性能对比测试")
    print("="*60)
    
    # 确保输出目录存在
    os.makedirs('./data', exist_ok=True)
    os.makedirs('./plots', exist_ok=True)
    print("输出目录已就绪")
    
    # 1. 加载数据
    data = load_data(data_file='results_doe.csv')
    if data is None:
        return
    X_train, X_test, y_train, y_test, design_vars, target_vars = data

    # 2. 训练 Kriging 模型
    kriging_model, kriging_time = train_kriging(X_train, y_train, design_vars, target_vars)

    # 3. 训练 AutoGluon 模型（传统模型）
    autogluon_predictors, autogluon_times, leaderboards, ensemble_weights, feature_importances = \
        train_autogluon(X_train, y_train, X_test, y_test, target_vars)
    if autogluon_predictors is None:
        return
    
    # 4. 训练 TabPFN 模型（使用全局配置）
    try:
        from train_tabpfn_advanced import train_tabpfn_advanced
        tabpfn_predictors, tabpfn_times, tabpfn_leaderboards = \
            train_tabpfn_advanced(X_train, y_train, X_test, y_test, target_vars,
                                mode=TABPFN_MODE, n_estimators=TABPFN_N_ESTIMATORS,
                                model_path=TABPFN_MODEL_PATH,
                                device='cuda')   # 显式指定 GPU
        print(f"✅ TabPFN 训练完成 (模式: {TABPFN_MODE}, 模型路径: {TABPFN_MODEL_PATH})")
    except ImportError:
        # 降级到原有的基础训练函数
        tabpfn_predictors, tabpfn_times, tabpfn_leaderboards = \
            train_autogluon_tabpfn(X_train, y_train, X_test, y_test, target_vars)
    import json

    # 收集训练时间数据
    timing_data = {
        "kriging_time_sec": kriging_time,
        "autogluon_times_sec": autogluon_times,
    }
    if tabpfn_times:
        timing_data["tabpfn_times_sec"] = tabpfn_times

    # 保存为 JSON
    with open('./data/training_times.json', 'w', encoding='utf-8') as f:
        json.dump(timing_data, f, indent=4, ensure_ascii=False)

    print("训练时间已保存至 ./data/training_times.json")
    # 5. 评估 Kriging 模型
    kriging_results = evaluate_model(kriging_model, X_test, y_test, "Kriging", is_kriging=True)
    
    # 6. 评估 AutoGluon 模型
    autogluon_results = evaluate_model(autogluon_predictors, X_test, y_test, "AutoGluon", is_kriging=False)
    
    # 7. 评估 TabPFN 模型（如果可用）
    if tabpfn_predictors is not None:
        tabpfn_results = evaluate_model(tabpfn_predictors, X_test, y_test, "TabPFN", is_kriging=False)
    else:
        tabpfn_results = None

    # # ========== 前沿区域精度评估 ==========
    # pareto_mask = _find_pareto_front_mask(y_test)
    # n_frontier = pareto_mask.sum()
    # n_total = len(y_test)
    # print(f"    Pareto 前沿区域精度评估 ({n_frontier}/{n_total} 点)")
    # print(f"{'='*60}")

    # kriging_frontier = evaluate_model(
    #     kriging_model, X_test, y_test, "Kriging(前沿)", is_kriging=True, mask=pareto_mask)
    # autogluon_frontier = evaluate_model(
    #     autogluon_predictors, X_test, y_test, "AutoGluon(前沿)", is_kriging=False, mask=pareto_mask)
    # tabpfn_frontier = None
    # if tabpfn_predictors is not None:
    #     tabpfn_frontier = evaluate_model(
    #         tabpfn_predictors, X_test, y_test, "TabPFN(前沿)", is_kriging=False, mask=pareto_mask)
    # # =====================================

    # # 9. 绘制 Pareto 前沿图
    
    # plot_pareto_fronts_for_models(
    #     X_train, y_train, X_test, y_test, design_vars,
    #     kriging_model, autogluon_predictors, tabpfn_predictors
    # )

    # 8. 对比结果（包含三个模型 + 前沿区域指标）
    compare_results(
        kriging_results, autogluon_results, kriging_time, autogluon_times,
        leaderboards, ensemble_weights, feature_importances,
        tabpfn_results=tabpfn_results, tabpfn_times=tabpfn_times,
        # kriging_frontier=kriging_frontier, autogluon_frontier=autogluon_frontier,
        # tabpfn_frontier=tabpfn_frontier,
        # n_frontier=n_frontier, n_total=n_total
    )
    # 10. 残差图和预测vs真实图
    plot_residuals(autogluon_predictors, kriging_model, X_test, y_test, tabpfn_predictors)
    
    # 11. 绘制训练时间和预测时间对比图（使用硬编码数据）
    plot_training_time_comparison(
        kriging_time=34.324373960494995,
        autogluon_times={
            'mass_kg': 841.476987361908,
            'max_deform_value': 846.4776108264923,
            'max_stress_value': 851.7957022190094
        },
        tabpfn_times={
            'mass_kg': 1.272123098373413,
            'max_deform_value': 0.49355578422546387,
            'max_stress_value': 0.6005861759185791
        }
    )
    
    plot_prediction_time_comparison(
        kriging_pred_time=4712.739100003091,
        autogluon_pred_time=184421.4634000018,
        tabpfn_pred_time=333337.5737999959
    )
    
    # 12. 保存 AutoGluon 模型排行榜
    for target, leaderboard in leaderboards.items():
        leaderboard.to_csv(f'./data/autogluon_leaderboard_{target}.csv', index=False)
    print("\nAutoGluon 模型排行榜已保存至 ./data/")

def plot_training_time_comparison(kriging_time, autogluon_times, tabpfn_times=None):
    """绘制训练时间对比柱状图"""
    if not PLOT_CONFIG_AVAILABLE:
        print("跳过训练时间对比图：plot_config 未加载")
        return
    
    config = PlotConfig()
    fig_width, fig_height = config.get_figure_size(width_ratio='1/2')
    
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    # 计算总训练时间
    kriging_train_total = kriging_time
    autogluon_train_total = sum(autogluon_times.values()) if autogluon_times else 0
    tabpfn_train_total = sum(tabpfn_times.values()) if tabpfn_times else 0
    
    # 准备训练时间数据
    model_names = ['Kriging', 'AutoGluon', 'TabPFN']
    train_times = [kriging_train_total, autogluon_train_total, tabpfn_train_total]
    train_colors = ['#1f77b4', '#ff7f0e', '#2ca02c']
    
    # 绘制训练时间柱状图
    bar_positions = np.arange(len(model_names))
    bars = ax.bar(bar_positions, train_times, width=0.6, 
                  color=train_colors, edgecolor='white', linewidth=0.5)
    
    if config.show_axis_labels:
        ax.set_ylabel('训练时间 (秒)')
    if config.show_title:
        ax.set_title('训练时间对比')
    if config.show_tick_labels:
        ax.set_xticks(bar_positions)
        ax.set_xticklabels(model_names)
    if config.show_grid:
        ax.grid(True, alpha=0.3, linestyle='--', axis='y')
    
    # 自动调整 y 轴范围
    max_train = max(train_times) if train_times else 1
    ax.set_ylim(0, max_train * 1.15)
    
    # 在柱子上显示数值
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height * 1.02,
                f'{height:.1f}', ha='center', va='bottom')
    
    plt.tight_layout()
    config.save_figure(fig, 'training_time_comparison')
    print(f"训练时间对比图已保存至 {config.save_dir}/training_time_comparison.*")
    plt.close()

def plot_prediction_time_comparison(kriging_pred_time, autogluon_pred_time, tabpfn_pred_time):
    """绘制预测时间对比柱状图"""
    if not PLOT_CONFIG_AVAILABLE:
        print("跳过预测时间对比图：plot_config 未加载")
        return
    
    config = PlotConfig()
    fig_width, fig_height = config.get_figure_size(width_ratio='1/2')
    
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    # 准备预测时间数据（转换为秒）
    model_names = ['Kriging', 'AutoGluon', 'TabPFN']
    pred_times_s = [t / 1000 for t in [kriging_pred_time, autogluon_pred_time, tabpfn_pred_time]]
    pred_colors = ['#1f77b4', '#ff7f0e', '#2ca02c']
    
    # 绘制预测时间柱状图
    bar_positions = np.arange(len(model_names))
    bars = ax.bar(bar_positions, pred_times_s, width=0.6, 
                  color=pred_colors, edgecolor='white', linewidth=0.5)
    
    if config.show_axis_labels:
        ax.set_ylabel('预测时间 (秒)')
    if config.show_title:
        ax.set_title('NSGA求解一次前沿预测时间对比')
    if config.show_tick_labels:
        ax.set_xticks(bar_positions)
        ax.set_xticklabels(model_names)
    if config.show_grid:
        ax.grid(True, alpha=0.3, linestyle='--', axis='y')
    
    # 自动调整 y 轴范围
    max_pred = max(pred_times_s) if pred_times_s else 1
    ax.set_ylim(0, max_pred * 1.15)
    
    # 在柱子上显示数值
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height * 1.02,
                f'{height:.1f}', ha='center', va='bottom')
    
    plt.tight_layout()
    config.save_figure(fig, 'prediction_time_comparison')
    print(f"预测时间对比图已保存至 {config.save_dir}/prediction_time_comparison.*")
    plt.close()

if __name__ == "__main__":
    main()