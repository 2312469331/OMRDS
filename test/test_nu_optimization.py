# test/test_nu_optimization_goldensection.py
import sys
print(sys.version)
import sys
import os
import numpy as np
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sampling.surrogate_training import SurrogateModel
from utils.compare_autogluon import load_data
from sklearn.metrics import mean_squared_error, r2_score

# 加载数据（只加载一次）
X_train, X_test, y_train, y_test, design_vars, target_vars = load_data(data_file='results.csv')
print(f"目标变量: {target_vars}")

# 训练并评估模型的函数
def evaluate_nu(nu):
    """评估给定 nu 值的模型性能（返回负的平均 R2，用于最小化）"""
    model = SurrogateModel(save_dir=f"./plots/nu_optim_temp", nu=nu, auto_reduction=False)
    model.fit(X_train, y_train, target_names=target_vars)
    
    y_pred_dict = model.predict(X_test)
    r2_scores = []
    for name in target_vars:
        y_true = y_test[name].values
        y_pred = y_pred_dict[name][0]
        r2 = r2_score(y_true, y_pred)
        r2_scores.append(r2)
    
    avg_r2 = sum(r2_scores) / len(r2_scores)
    print(f"  nu={nu:.3f} -> 平均 R² = {avg_r2:.6f}")
    
    return -avg_r2  # 返回负值，因为我们要最小化

# 黄金分割搜索（Golden-Section Search）
def golden_section_search(f, a, b, tol=1e-3, max_iter=50):
    """
    在区间 [a, b] 上寻找函数 f 的最小值
    使用黄金分割比例 ~0.618
    """
    gr = (np.sqrt(5) + 1) / 2  # 黄金比例 ≈ 1.618
    
    # 初始化
    c = b - (b - a) / gr
    d = a + (b - a) / gr
    fc = f(c)
    fd = f(d)
    
    print(f"\n=== 黄金分割搜索 ===")
    print(f"搜索区间: [{a:.2f}, {b:.2f}]")
    print(f"目标: 最大化平均 R²（即最小化 -R²）")
    
    for i in range(max_iter):
        if abs(c - d) < tol:
            print(f"\n收敛！迭代次数: {i+1}")
            return (a + b) / 2, -f((a + b) / 2)
        
        if fc < fd:
            b = d
            d = c
            fd = fc
            c = b - (b - a) / gr
            fc = f(c)
        else:
            a = c
            c = d
            fc = fd
            d = a + (b - a) / gr
            fd = f(d)
        
        print(f"  迭代 {i+1}: 区间 [{a:.3f}, {b:.3f}], 当前最佳: {(a+b)/2:.3f}")
    
    print(f"\n达到最大迭代次数")
    return (a + b) / 2, -f((a + b) / 2)

# 执行黄金分割搜索
best_nu, best_r2 = golden_section_search(evaluate_nu, a=2.0, b=4.0, tol=0.05)

# 详细评估最佳 nu
print(f"\n" + "="*60)
print(f"最佳 nu 值: {best_nu:.3f}")
print(f"最佳平均 R²: {best_r2:.6f}")

# 详细评估最佳模型
model = SurrogateModel(save_dir=f"./plots/nu_best_{best_nu:.3f}", nu=best_nu, auto_reduction=False)
model.fit(X_train, y_train, target_names=target_vars)
y_pred_dict = model.predict(X_test)

print("\n详细指标:")
for name in target_vars:
    y_true = y_test[name].values
    y_pred = y_pred_dict[name][0]
    mse = mean_squared_error(y_true, y_pred)
    rmse = np.sqrt(mse)
    r2 = r2_score(y_true, y_pred)
    print(f"  {name}: RMSE = {rmse:.4f}, R² = {r2:.6f}")

# 保存结果
import json
result = {
    'best_nu': best_nu,
    'best_avg_r2': best_r2,
    'search_range': [2.0, 4.0],
    'method': '黄金分割搜索 (Golden-Section Search)'
}
with open('./nu_optimization_goldensection_result.json', 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print("\n结果已保存到 nu_optimization_goldensection_result.json")