# sampling/lhs_sampler.py
import numpy as np
import pandas as pd
from scipy.stats import qmc
from config import DESIGN_VARS

def generate_lhs_samples(n_samples: int, seed: int = None) -> pd.DataFrame:
    """
    返回 DataFrame，列名包含 sample_id 和各变量名
    """
    var_names = list(DESIGN_VARS.keys())
    bounds = np.array([[DESIGN_VARS[v][0], DESIGN_VARS[v][1]] for v in var_names])
    
    # 使用 SciPy 的最优拉丁超立方采样
    sampler = qmc.LatinHypercube(d=len(var_names), seed=seed, optimization="random-cd")
    lhs_samples = sampler.random(n=n_samples)  # shape: (n_samples, d)
    
    # 将 [0,1] 区间缩放至实际边界
    scaled = qmc.scale(lhs_samples, bounds[:, 0], bounds[:, 1])
    
    df = pd.DataFrame(scaled, columns=var_names)
    df.insert(0, 'sample_id', range(n_samples))
    return df

def params_list_from_df(df: pd.DataFrame) -> list:
    """
    将DataFrame（不含sample_id和task_id）转换为 params_list 格式：列表 of dict
    """
    # 排除非设计变量列
    exclude_cols = ['sample_id', 'task_id']
    var_names = [col for col in df.columns if col not in exclude_cols]
    return df[var_names].to_dict(orient='records')