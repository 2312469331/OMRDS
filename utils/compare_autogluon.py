#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
AutoGluon vs Kriging 性能对比测试脚本

本脚本用于对比 AutoGluon 自动化模型与手工打造的 Kriging 模型的性能，
帮助评估冰箱抽屉项目中模型的性能上限。
"""

import os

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
DEFAULT_AUTOGLUON_CONFIG = 'toy'  # 默认 AutoGluon 配置
TABPFN_MODE = 'basic'  # TabPFN 模式: 'basic', 'autotabpfn', 'thinking'
TABPFN_N_ESTIMATORS = 16  # TabPFN 集成模型数量
TABPFN_MODEL_PATH = './tabpfn_3_weights'  # 本地模型路径

# --- 绘图配置 ---
PLOT_WIDTH_RATIO = '1/2'  # 图表宽度比例
PLOT_DPI = 300  # 图表分辨率
PLOT_FORMATS = ('png', 'pdf')  # 保存格式
SHOW_PLOTS = False  # 是否显示图表

# --- 输出配置 ---
OUTPUT_DIR = './output'  # 输出目录
SAVE_RESULTS = True  # 是否保存结果
VERBOSE = True  # 是否输出详细信息
# AutoGluon 配置映射
AUTOGLUON_CONFIGS = {
    'default': {
        'name': '默认配置',
        'presets': 'medium_quality',
        'time_limit': 120,
        'num_bag_folds': 10,
        'num_stack_levels': 0,
        'description': '包含 GBM、CAT、XGB、RF、XT、KNN、NN_TORCH 等，平衡精度与资源'
    },
    'zeroshot': {
        'name': '零样本配置',
        'presets': 'best_quality',
        'time_limit': 300,
        'num_bag_folds': 10,
        'num_stack_levels': 1,
        'description': '从 TabRepo 学习得到的 ~100 个模型组合，精度高'
    },
    'zeroshot_2025_tabfm': {
        'name': '2025 TabFM 配置',
        'presets': 'extreme_quality',
        'time_limit': 600,
        'num_bag_folds': 5,
        'num_stack_levels': 2,
        'description': '基于 TabArena 的尖端模型组合，包含 TabPFNv2、Mitra 等 22 个模型，需 GPU'
    },
    'light': {
        'name': '轻量配置',
        'presets': 'good_quality',
        'time_limit': 60,
        'num_bag_folds': 5,
        'num_stack_levels': 0,
        'description': '更小、更快的模型（精度下降）'
    },
    'very_light': {
        'name': '极轻量配置',
        'presets': 'good_quality',
        'time_limit': 30,
        'num_bag_folds': 3,
        'num_stack_levels': 0,
        'description': '极小模型（磁盘占用减少 10 倍以上），适用于原型快速测试'
    },
    'toy': {
        'name': '玩具配置',
        'presets': None,
        'time_limit': 15,
        'num_bag_folds': 0,  # 必须是 0 或 >=2
        'num_stack_levels': 0,
        'description': '超小模型，仅用于功能验证，极快测试'
    },
    'multimodal': {
        'name': '多模态配置',
        'presets': 'multimodal',
        'time_limit': 600,
        'num_bag_folds': 5,
        'num_stack_levels': 1,
        'description': '多模态模型（文本+表格），需 GPU'
    }
}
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
    target_vars = ['mass_kg', 'max_deform_value', 'max_stress_value']
    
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
    
    model = SurrogateModel(save_dir="./plots/autogluon_compare",auto_reduction=False)
    model.fit(X_train, y_train, target_names=target_vars)
    
    # 生成 ARD 特征重要性热力图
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

        predictors[target] = WrappedPredictor(model, X_train.columns.tolist())
        leaderboards[target] = pd.DataFrame()  # 空 leaderboard，不影响主流程

        print(f"  {target} TabPFN 训练完成，耗时: {train_times[target]:.2f}秒")

    return predictors, train_times, leaderboards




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

    # 获取配置
    if config not in AUTOGLUON_CONFIGS:
        print(f"⚠️ 未知配置: {config}，使用默认配置")
        config = 'default'
    
    cfg = AUTOGLUON_CONFIGS[config]
    print(f"\n=== 开始训练 AutoGluon 模型 [{cfg['name']}] ===")
    print(f"   描述: {cfg['description']}")

    predictors = {}
    train_times = {}
    leaderboards = {}
    ensemble_weights = {}
    feature_importances = {}

    for target in target_vars:
        print(f"\n训练 {target} 的预测模型...")
        start_time = time.time()

        train_data = pd.concat([X_train, y_train[[target]]], axis=1)

        # 根据配置构建 fit 参数
        fit_params = {
            'train_data': train_data,
            'time_limit': cfg['time_limit'],
            'num_bag_folds': cfg['num_bag_folds'],
            'num_stack_levels': cfg['num_stack_levels']
        }
        
        if cfg['presets']:
            fit_params['presets'] = cfg['presets']
        else:
            # toy 配置不使用 presets，使用自定义模型列表
            fit_params['hyperparameters'] = {
                'GBM': {'n_estimators': 10, 'max_depth': 5},
                'RF': {'n_estimators': 10, 'max_depth': 5}
            }

        predictor = TabularPredictor(
            label=target,
            eval_metric='root_mean_squared_error',
            path=f'./autogluon_models/{target}',
            verbosity=0
        ).fit(**fit_params)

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
def evaluate_model(model, X_test, y_test, model_name, is_kriging=True):
    """评估模型性能"""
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
                    tabpfn_results=None, tabpfn_times=None):
    """对比模型结果（支持 Kriging、AutoGluon、TabPFN）"""
    print("\n" + "="*60)
    if tabpfn_results:
        print("     Kriging vs AutoGluon vs TabPFN 性能对比")
    else:
        print("          Kriging vs AutoGluon 性能对比")
    print("="*60)
    
    # 准备对比数据
    comparison_data = []
    
    for target in kriging_results.keys():
        kriging = kriging_results[target]
        autogluon = autogluon_results[target]
        
        row = {
            '目标变量': target,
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
    
    # 转换为 DataFrame 并打印
    comparison_df = pd.DataFrame(comparison_data)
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
    
    # 保存对比结果
    comparison_df.to_csv('./data/model_comparison_results.csv', index=False)
    print("\n对比结果已保存至 ./data/model_comparison_results.csv")
    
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
    if PLOT_CONFIG_AVAILABLE:
        config = PlotConfig(width_ratio='1/2')
    else:
        # 模拟一个简化的配置对象
        class SimpleConfig:
            save_dir = './plots'
            data_dir = './data'
            dpi = 300
            formats = ('png', 'pdf')
            show_title = True
            show_axis_labels = True
            show_legend = True
            show_grid = True
            show_tick_labels = True
            def get_figure_size(self, width_ratio=None, aspect_ratio=None):
                return (6, 4)
            def save_figure(self, fig, base_name, formats=None, dpi=None):
                os.makedirs(self.save_dir, exist_ok=True)
                for fmt in formats or self.formats:
                    plt.savefig(os.path.join(self.save_dir, f'{base_name}.{fmt}'),
                                dpi=dpi or self.dpi, bbox_inches='tight')
        config = SimpleConfig()
    
    targets = comparison_df['目标变量']
    x = np.arange(len(targets))
    
    # 根据模型数量调整柱子宽度
    has_tabpfn = 'TabPFN R²' in comparison_df.columns
    if has_tabpfn:
        width = 0.25  # 三个模型时使用更窄的柱子
    else:
        width = 0.35  # 两个模型时使用较宽的柱子
    
    # === R² 对比图（独立文件）===
    fig_width, fig_height = config.get_figure_size(width_ratio='1/2')
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    
    kriging_r2 = comparison_df['Kriging R²'].astype(float)
    autogluon_r2 = comparison_df['AutoGluon R²'].astype(float)
    
    if has_tabpfn:
        tabpfn_r2 = comparison_df['TabPFN R²'].astype(float)
        bars1 = ax.bar(x - width, kriging_r2, width, label='Kriging', 
                       color='#1f77b4', edgecolor='white', linewidth=0.5)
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
                    f'{height:.2f}', ha='center', va='bottom', fontsize=7)
    
    plt.tight_layout()
    config.save_figure(fig, 'model_comparison_r2')
    print(f"\nR² 对比图已保存至 {config.save_dir}/model_comparison_r2.*")
    plt.close()
    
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
                    f'{display_val:.2f}', ha='center', va='bottom', fontsize=7)
        
        plt.tight_layout()
        config.save_figure(fig, f'model_comparison_rmse_{target}')
        print(f"RMSE 对比图已保存至 {config.save_dir}/model_comparison_rmse_{target}.*")
        plt.close()
    
    # === 训练时间对比图（每个目标变量单独一张图）===
    for target in targets:
        fig_width, fig_height = config.get_figure_size(width_ratio='1/2')
        fig, ax = plt.subplots(figsize=(fig_width, fig_height))
        
        # 准备训练时间数据（使用短标签）
        model_names = ['Kriging', 'AutoGluon']
        times = [kriging_time, autogluon_times.get(target, 0)]
        colors = ['#1f77b4', '#ff7f0e']
        
        if tabpfn_times:
            model_names.append('TabPFN')
            times.append(tabpfn_times.get(target, 0))
            colors.append('#2ca02c')
        
        # 绘制柱状图
        bar_positions = np.arange(len(model_names))
        bar_width = 0.4 if len(model_names) == 2 else 0.3
        bars = ax.bar(bar_positions, times, width=bar_width, 
                      color=colors, edgecolor='white', linewidth=0.5)
        
        if config.show_axis_labels:
            ax.set_ylabel('训练时间 (秒)')
        if config.show_title:
            ax.set_title(f'{target} - 训练时间对比')
        if config.show_tick_labels:
            ax.set_xticks(bar_positions)
            ax.set_xticklabels(model_names)
        if config.show_grid:
            ax.grid(True, alpha=0.3, linestyle='--')
        
        # 自动调整 y 轴范围
        max_val = max(times) if times else 1
        ax.set_ylim(0, max_val * 1.15)
        
        # 在柱子上显示数值
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height * 1.02,
                    f'{height:.1f}', ha='center', va='bottom', fontsize=7)
        
        plt.tight_layout()
        config.save_figure(fig, f'training_time_comparison_{target}')
        print(f"训练时间对比图已保存至 {config.save_dir}/training_time_comparison_{target}.*")
        plt.close()
    
    # 跳过原来的合并图
    return
    
    # 在柱子上显示数值
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height,
                f'{height:.1f}', ha='center', va='bottom', fontsize=8)
    
    plt.tight_layout()
    
    # 使用 config.save_figure() 保存
    config.save_figure(fig, 'training_time_comparison')
    print(f"训练时间对比图已保存至 {config.save_dir}/training_time_comparison.*")
    plt.close()

def plot_residuals(autogluon_predictors, kriging_model, X_test, y_test, tabpfn_predictors=None):
    """绘制残差图（每个模型单独保存为一张图）"""
    if not PLOT_CONFIG_AVAILABLE:
        print("跳过残差图：plot_config 未加载")
        return
    config = PlotConfig(width_ratio='1/2')
    fig_width, fig_height = config.get_figure_size(width_ratio='1/2')
    scatter_size = config.get_scatter_size(width_ratio='1/2')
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
            
            ax.scatter(preds, residuals, alpha=0.6, s=scatter_size, color=model_color)
            ax.axhline(y=0, color='r', linestyle='--', alpha=0.5)
            
            # 使用配置统一设置显示选项，并根据返回值决定是否显示元素
            display_settings = config.apply_display_settings(ax)
            
            if display_settings['show_axis_labels']:
                ax.set_xlabel('预测值')
                ax.set_ylabel('残差')
            if display_settings['show_title']:
                ax.set_title(f'{target} - {model_name} 残差')
            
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
    config = PlotConfig(width_ratio='1/2')
    fig_width, fig_height = config.get_figure_size(width_ratio='1/2')
    scatter_size = config.get_scatter_size(width_ratio='1/2')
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
                                   pop_size=200, n_gen=100, stress_limit=20e6):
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
        stress_limit: Stress constraint limit
    """
    print("\n=== Plotting Pareto Fronts ===")
    
    try:
        from sampling.saea_optimizer import nsga2_optimize
        from utils.visualization import plot_pareto_front, plot_predicted_pareto, plot_combined_pareto
        from config import DESIGN_VARS
        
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
        
        # 合并训练集和测试集数据用于真实前沿
        train_df = pd.concat([X_train, y_train], axis=1)
        test_df = pd.concat([X_test, y_test], axis=1)
        all_df = pd.concat([train_df, test_df], axis=0).reset_index(drop=True)
        all_df['success'] = True
        
        # No need for Chinese-English mapping, use English names directly
        
        objective_vars = ['mass_kg', 'max_deform_value']
        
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
            
            # Create model wrapper that mimics SurrogateModel interface
            class ModelWrapper:
                def __init__(self, predictors, model_name):
                    self.predictors = predictors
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
                        X_df = pd.DataFrame(X, columns=design_vars)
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
            
            wrapped_model = ModelWrapper(model, model_name)
            
            # 使用 NSGA2 优化器生成 Pareto 前沿
            try:
                X_pareto, F_pareto, pred_stress = nsga2_optimize(
                    wrapped_model, bounds,
                    pop_size=pop_size, n_gen=n_gen,
                    stress_limit=stress_limit,
                    iteration=0
                )
                
                print(f"{model_name} model generated {len(X_pareto)} Pareto front points")
                
                # # 绘制预测前沿
                # plot_predicted_pareto(
                #     F_pareto, iteration=0,
                #     save_dir=save_dir,
                #     title=f'{model_name} 预测 Pareto 前沿',
                #     stress_values=pred_stress,
                #     stress_limit=stress_limit,
                #     config=config,
                #     width_ratio=width_ratio
                # )
                
                # Plot combined comparison (true front + predicted front)
                plot_combined_pareto(
                    all_df, objective_vars, stress_limit, iteration=0,
                    F_pareto_pred=F_pareto, stress_values_pred=pred_stress,
                    save_dir=save_dir,
                    config=config,
                    width_ratio=width_ratio,
                    model_name=model_name 
                )
                
                print(f"{model_name} Pareto front plot saved to {save_dir}/")
                
            except Exception as e:
                print(f"Error generating Pareto front for {model_name}: {e}")
                import traceback
                traceback.print_exc()
        
        # Plot true Pareto front
        print("\nPlotting true Pareto front...")
        plot_pareto_front(
            all_df, 
            objective_vars=objective_vars,
            stress_limit=stress_limit,
            iteration=0,
            save_dir=save_dir,
            config=config,
            width_ratio=width_ratio
        )
        print(f"True Pareto front plot saved to {save_dir}/")
        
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
        train_autogluon(X_train, y_train, X_test, y_test, target_vars, config=DEFAULT_AUTOGLUON_CONFIG)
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
    
    # 5. 评估 Kriging 模型
    kriging_results = evaluate_model(kriging_model, X_test, y_test, "Kriging", is_kriging=True)
    
    # 6. 评估 AutoGluon 模型
    autogluon_results = evaluate_model(autogluon_predictors, X_test, y_test, "AutoGluon", is_kriging=False)
    
    # 7. 评估 TabPFN 模型（如果可用）
    if tabpfn_predictors is not None:
        tabpfn_results = evaluate_model(tabpfn_predictors, X_test, y_test, "TabPFN", is_kriging=False)
    else:
        tabpfn_results = None
    
    # 8. 对比结果（包含三个模型）
    compare_results(
        kriging_results, autogluon_results, kriging_time, autogluon_times,
        leaderboards, ensemble_weights, feature_importances,
        tabpfn_results=tabpfn_results, tabpfn_times=tabpfn_times
    )
    
    # 9. 绘制 Pareto 前沿图
    plot_pareto_fronts_for_models(
        X_train, y_train, X_test, y_test, design_vars,
        kriging_model, autogluon_predictors, tabpfn_predictors
    )
    
    # 10. 残差图和预测vs真实图
    plot_residuals(autogluon_predictors, kriging_model, X_test, y_test, tabpfn_predictors)
    
    # 11. 保存 AutoGluon 模型排行榜
    for target, leaderboard in leaderboards.items():
        leaderboard.to_csv(f'./data/autogluon_leaderboard_{target}.csv', index=False)
    print("\nAutoGluon 模型排行榜已保存至 ./data/")

if __name__ == "__main__":
    main()