# sampling/adaptive_strategies.py
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import qmc
from config import DESIGN_VARS

def generate_new_points_lhs(existing_results: pd.DataFrame, n_points: int, seed: int = None) -> list:
    """
    基于拉丁超立方生成新点，最大化与已有点的最小欧氏距离。
    existing_results 必须包含各变量列。
    返回 params_list（列表 of dict）。
    """
    var_names = list(DESIGN_VARS.keys())
    bounds = np.array([[DESIGN_VARS[v][0], DESIGN_VARS[v][1]] for v in var_names])
    
    # 已有点的变量矩阵
    existing_array = existing_results[var_names].values
    n_candidates = max(n_points * 10, 100)
    
    # 使用 scipy 的拉丁超立方生成候选样本（[0,1) 区间）
    sampler = qmc.LatinHypercube(d=len(var_names), seed=seed)
    candidates = sampler.random(n=n_candidates)  # shape: (n_candidates, d)
    
    # 缩放至实际边界
    candidates_scaled = qmc.scale(candidates, bounds[:, 0], bounds[:, 1])
    
    # 计算每个候选点与已有点的最小距离
    min_dists = []
    for cand in candidates_scaled:
        dists = cdist([cand], existing_array, metric='euclidean')
        min_dists.append(np.min(dists))
    
    # 选择距离最大的 n_points 个索引
    idx = np.argsort(min_dists)[-n_points:]
    new_points_scaled = candidates_scaled[idx]
    
    new_params = []
    for i in range(n_points):
        point = {var_names[j]: new_points_scaled[i, j] for j in range(len(var_names))}
        new_params.append(point)
    return new_params