# saea_optimizer.py

import numpy as np
from pymoo.core.problem import Problem
from utils.logger import setup_logger
import torch
from botorch.acquisition.multi_objective.analytic import ExpectedHypervolumeImprovement
from botorch.utils.multi_objective.box_decompositions.non_dominated import NondominatedPartitioning
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.operators.sampling.rnd import FloatRandomSampling
from pymoo.optimize import minimize
from pymoo.indicators.hv import HV as HVIndicator
from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
from scipy.stats import norm
from scipy.spatial.distance import cdist
from sampling.lhs_sampler import generate_lhs_samples
logger = setup_logger(__name__)
from botorch.models.model import Model
from botorch.posteriors import Posterior
from config import STRESS_LIMIT_MULTIPLIER
from joblib import Memory

# 设置缓存目录
cache_dir = './func_cache'
memory = Memory(cache_dir, verbose=0)

# ---- 轻量级后验，只存均值和方差 ----
class FixedPosterior(Posterior):
    def __init__(self, mean, std):
        super().__init__()
        self._mean = mean
        self._std = std
        self._vars = std ** 2

    @property
    def device(self):
        return self._mean.device

    @property
    def dtype(self):
        return self._mean.dtype

    def mean(self):
        return self._mean

    def variance(self):
        return self._vars

    def rsample(self, sample_shape=torch.Size()):
        # 用于蒙特卡洛，虽然解析 EHVI 不用，但必须实现
        return self._mean + torch.randn(sample_shape + self._mean.shape,
                                        device=self.device) * self._std
# ---- 包装类，假装是一个 BoTorch 模型 ----
class DeterministicGPModel(Model):
    def __init__(self, mean, std):
        super().__init__()
        self._mean = mean
        self._std = std
        self._num_outputs = mean.shape[-1]

    def posterior(self, X, output_indices=None, **kwargs):
        # 不管 X 是什么，都返回固定的后验
        return FixedPosterior(self._mean, self._std)

# ---- 真正的 EHVI 计算 ----
def compute_ehvi_botorch(F_mean, F_sigma, base_front, ref_point):
    """
    使用 BoTorch 计算真正的 EHVI，已正确使用标准差。
    参数均为归一化后的 numpy 数组。
    """
    # 最小化 -> 最大化：取负
    base_front_neg = -base_front
    F_mean_neg = -F_mean
    ref_point_neg = -ref_point

    train_Y = torch.tensor(base_front_neg, dtype=torch.float64)
    ref_tensor = torch.tensor(ref_point_neg, dtype=torch.float64)

    # 创建假模型，固定后验
    model = DeterministicGPModel(
        mean=torch.tensor(F_mean_neg, dtype=torch.float64),
        std=torch.tensor(F_sigma, dtype=torch.float64)
    )

    # 候选点 X 只要 shape 对就行，模型内部不用它
    # 这里就用均值本身作为 X（也可以随机给，不影响）
    test_X = torch.tensor(F_mean_neg, dtype=torch.float64)

    partitioning = NondominatedPartitioning(ref_point=ref_tensor, Y=train_Y)
    acq_func = ExpectedHypervolumeImprovement(
        model=model,
        ref_point=ref_point_neg.tolist(),
        partitioning=partitioning
    )

    with torch.no_grad():
        ehvi_values = acq_func(test_X).numpy()

    return ehvi_values

class SurrogateProblem(Problem):
    def __init__(self, surr_model, bounds, objectives, constraints, iteration=None, soft_constraint=True):
        """
        objectives: list of str, 目标变量名列表
        constraints: list of dict, 每个 dict 包含 name, limit, type (例如 {'name': 'max_stress_value', 'limit': 20e6})
        """
        self.surr = surr_model
        self.objectives = objectives
        self.constraints = constraints
        self.iteration = iteration
        n_var = len(bounds)
        self.soft_constraint = soft_constraint
        self.xl_real = bounds[:, 0].copy()
        self.xu_real = bounds[:, 1].copy()
        n_obj = len(objectives)
        n_ieq = len([c for c in constraints if c.get('type', '<=') in ('<=', '<')])
        super().__init__(n_var=n_var, n_obj=n_obj, n_ieq_constr=n_ieq,
                         xl=np.zeros(n_var), xu=np.ones(n_var))

    def _evaluate(self, X, out, *args, **kwargs):
        X_real = self.xl_real + X * (self.xu_real - self.xl_real)
        preds = self.surr.predict(X_real)

        # 目标值（物理值）
        F_real = np.column_stack([preds[name][0] for name in self.objectives])
        out["F"] = F_real

        # 约束值（支持 <= 和 >=）
        G = []
        for con in self.constraints:
            name = con['name']
            limit = con['limit']
            con_type = con.get('type', '<=')   # 默认为 <=
            value = preds[name][0]

            # 动态放宽：仅对 <= 类型的约束且在前5轮时放宽 limit（乘以 multiplier）
            if self.soft_constraint and self.iteration is not None and self.iteration < 5 and con_type == '<=':
                multiplier = STRESS_LIMIT_MULTIPLIER
                limit = limit * multiplier
            # 对于 >= 类型，不进行放宽（或可根据需求实现降低下限）

            if con_type == '<=':
                G.append(value - limit)          # 违反当 value > limit
            elif con_type == '>=':
                G.append(limit - value)          # 违反当 value < limit
            else:
                raise ValueError(f"不支持的约束类型: {con_type}")
        out["G"] = np.column_stack(G) if G else None
def nsga2_optimize(surr_model, bounds, objectives, constraints,
                   pop_size=200, n_gen=100, iteration=None, soft_constraint=True):

    """
    objectives: list of str
    constraints: list of dict, 每个 dict 至少包含 'name', 'limit'
    """
    logger.info(f"第{iteration}轮优化开始-----------------------------------------------")
    problem = SurrogateProblem(surr_model, bounds, objectives, constraints,
                               iteration=iteration, soft_constraint=soft_constraint)
    # ==========================================
    # ✅ 每一轮用不同的、可复现的 SEED
    # ==========================================
    # ==========================================
    # 1. 设置本轮种子
    current_seed = 42 + iteration * 100

    # 2. 生成最优 LHS（DataFrame 格式）
    X_initial_real = generate_lhs_samples(pop_size, seed=current_seed)

    # 3. 🔥 去掉 sample_id 列 → 转成纯 numpy 数组
    X_initial_real = X_initial_real.iloc[:, 1:].values

    # 4. 获取上下界
    xl = bounds[:, 0]
    xu = bounds[:, 1]

    # 5. 归一化到 0~1 给 pymoo/NSGA2 使用
    X_initial_01 = (X_initial_real - xl) / (xu - xl)

    # 3. 传给 NSGA2
    algorithm = NSGA2(
        pop_size=pop_size,
        sampling=X_initial_01,  # 你自己的最优LHS种群
        crossover=SBX(prob=0.9, eta=15),
        mutation=PM(prob=1.0 / problem.n_var, eta=15),
        eliminate_duplicates=True
    )
    res = minimize(problem, algorithm, ('n_gen', n_gen), verbose=False)
    X_real = problem.xl_real + res.X * (problem.xu_real - problem.xl_real)

    # ========== 诊断日志：动态处理所有约束 ==========
    if res.G is not None and len(res.G) > 0:
        for i, con in enumerate(constraints):
            violation = res.G[:, i]
            feasible_mask = violation <= 0
            n_feasible = feasible_mask.sum()
            logger.info(f"  约束 {con['name']}: 可行点 {n_feasible}/{len(violation)}")
            if n_feasible > 0:
                # 还原预测值（仅适用于 <= 型约束）
                if con.get('type', '<=') == '<=':
                    pred_vals = violation[feasible_mask] + con['limit']
                    # 若迭代前5轮放宽，需考虑 multiplier（可扩展）
                    logger.info(f"    可行点 {con['name']} 范围: [{pred_vals.min():.2e}, {pred_vals.max():.2e}]")
    else:
        logger.warning("[NSGA-II诊断] 无约束信息")
        # --- 计算所有约束的原始预测值（物理单位）---
    pred_constraints = None
    if res.G is not None and len(constraints) > 0:
        pred_constraints = np.zeros_like(res.G)
        for i, con in enumerate(constraints):
            limit = con['limit']
            con_type = con.get('type', '<=')
            # 对于 <= 类型，考虑前5轮放宽
            if soft_constraint and iteration is not None and iteration < 5 and con_type == '<=':
                limit = limit * STRESS_LIMIT_MULTIPLIER
            if con_type == '<=':
                pred_constraints[:, i] = res.G[:, i] + limit
            elif con_type == '>=':
                pred_constraints[:, i] = limit - res.G[:, i]
            else:
                pred_constraints[:, i] = np.nan

    # 返回：X物理值，目标值F，约束预测值矩阵，约束配置列表
    return X_real, res.F, pred_constraints

# ---------- 选点主函数 ----------
def select_new_points(X_pareto, surr_model,
                      bounds=None, X_train=None, y_real_pareto=None,
                      n_select=10, stress_limit=20e6, alpha=0.6, min_dist=0.20,
                      infill_strategy='dhv'):
    """
    从 NSGA-II 优化得到的 Pareto 候选点中选择下一批要仿真的新点
    
    核心策略：
        - dHV模式：综合评分 = (α * ΔHV + (1-α) * 探索) × 可行概率
        - EHVI模式：综合评分 = EHVI × 可行概率（EHVI已内蕴开发与探索的平衡）
    """
    # 验证策略
    valid_strategies = ['dhv', 'ehvi']
    if infill_strategy not in valid_strategies:
        logger.warning(f"无效的选点策略 '{infill_strategy}'，使用默认 'dhv'")
        infill_strategy = 'dhv'
    
    logger.info(f"  [选点策略] 使用 '{infill_strategy}' "
                f"({'超体积增量法' if infill_strategy == 'dhv' else '期望超体积增量法'})")
    
    if len(X_pareto) <= n_select:
        return X_pareto

    # ========== 步骤1: 代理模型预测 ==========
    preds = surr_model.predict(X_pareto)
    mu_mass = preds['mass_kg'][0]
    sigma_mass = preds['mass_kg'][1]
    mu_deform = preds['max_deform_value'][0]
    sigma_deform = preds['max_deform_value'][1]
    mu_stress = preds['max_stress_value'][0]
    sigma_stress = preds['max_stress_value'][1]

    # ========== 步骤2: 可行概率过滤 ==========
    z_stress = (stress_limit - mu_stress) / (sigma_stress + 1e-10)

    cdf_val = norm.cdf(z_stress)
    prob_feasible = np.where(mu_stress <= stress_limit, 1.0, np.minimum(2.0 * cdf_val, 1.0))

    mask = prob_feasible >= 0.01

    n_before = len(X_pareto)
    X_pareto = X_pareto[mask]
    # F_pareto = F_pareto[mask]
    prob_feasible = prob_feasible[mask]
    mu_mass = mu_mass[mask]
    sigma_mass = sigma_mass[mask]
    mu_deform = mu_deform[mask]
    sigma_deform = sigma_deform[mask]
    mu_stress = mu_stress[mask]
    sigma_stress = sigma_stress[mask]
    n_cand = len(X_pareto)
    
    logger.info(f"  [过滤] 候选点 {n_before} → 潜在可行点 {n_cand}")

    if n_cand == 0:
        logger.warning("  [警告] 无潜在可行点，全部使用 LHS 随机点")
        return _generate_filtered_lhs(n_select, bounds, surr_model, stress_limit)

    # ========== 步骤3: 距离过滤 ==========
    if X_train is not None and len(X_train) > 0 and bounds is not None:
        bounds_arr = np.array(bounds)
        X_train_norm = (X_train - bounds_arr[:, 0]) / (bounds_arr[:, 1] - bounds_arr[:, 0] + 1e-10)
        X_cand_norm = (X_pareto - bounds_arr[:, 0]) / (bounds_arr[:, 1] - bounds_arr[:, 0] + 1e-10)
        
        dist_matrix = cdist(X_cand_norm, X_train_norm, metric='euclidean')
        min_dists_to_train = dist_matrix.min(axis=1)
        
        dist_mask = min_dists_to_train >= min_dist
        if dist_mask.sum() == 0:
            dist_mask = min_dists_to_train >= (min_dist / 2)
            
        X_pareto = X_pareto[dist_mask]
        prob_feasible = prob_feasible[dist_mask]
        mu_mass = mu_mass[dist_mask]
        sigma_mass = sigma_mass[dist_mask]
        mu_deform = mu_deform[dist_mask]
        sigma_deform = sigma_deform[dist_mask]
        mu_stress = mu_stress[dist_mask]
        sigma_stress = sigma_stress[dist_mask]
        n_cand = len(X_pareto)
        logger.info(f"  [距离过滤] → 非冗余点 {n_cand} (min_dist={min_dist})")

    if n_cand == 0:
        logger.warning("  [警告] 距离过滤后无点，使用 LHS 随机点")
        return _generate_filtered_lhs(n_select, bounds, surr_model, stress_limit)

    # ========== 步骤4: 动态归一化（基于当前候选点预测值范围）==========
    min_mass = mu_mass.min()
    max_mass = mu_mass.max()
    min_deform = mu_deform.min()
    max_deform = mu_deform.max()
    min_stress = mu_stress.min()        # ★ 新增：应力范围
    max_stress = mu_stress.max()        # ★ 新增
    range_mass = max_mass - min_mass + 1e-10
    range_deform = max_deform - min_deform + 1e-10

    mu_mass_norm = (mu_mass - min_mass) / range_mass
    mu_deform_norm = (mu_deform - min_deform) / range_deform
    # 兜底 clip，基本不会触发
    mu_mass_norm = np.clip(mu_mass_norm, 0, 1.1)
    mu_deform_norm = np.clip(mu_deform_norm, 0, 1.1)
    F_pred_norm = np.column_stack([mu_mass_norm, mu_deform_norm])

    sigma_mass_norm = sigma_mass / range_mass
    sigma_deform_norm = sigma_deform / range_deform
    sigma_stress_norm = sigma_stress / (max_stress - min_stress + 1e-10)
    F_sigma_norm = np.column_stack([sigma_mass_norm, sigma_deform_norm])

    ref_point = np.array([1.1, 1.1])

    # 真实前沿必须用同一套边界归一化
    if y_real_pareto is not None and len(y_real_pareto) >= 2:
        y_real_norm = np.zeros_like(y_real_pareto)
        y_real_norm[:, 0] = (y_real_pareto[:, 0] - min_mass) / range_mass
        y_real_norm[:, 1] = (y_real_pareto[:, 1] - min_deform) / range_deform
        base_front = np.minimum(y_real_norm, ref_point - 1e-6)
    else:
        base_front = np.minimum(F_pred_norm, ref_point - 1e-6)

    # ========== 计算开发得分 ==========
    if infill_strategy == 'ehvi':
        # 使用 BoTorch EHVI
        logger.info("  [EHVI] 使用 BoTorch 计算期望超体积增量...")
        ehvi_scores = compute_ehvi_botorch(F_pred_norm, F_sigma_norm, base_front, ref_point)
        
        if ehvi_scores.max() > 1e-10:
            ehvi_norm = ehvi_scores / ehvi_scores.max()
        else:
            ehvi_norm = np.zeros(n_cand)
        delta_hv_norm = ehvi_norm
        logger.info(f"  [EHVI] EHVI范围: [{ehvi_scores.min():.6f}, {ehvi_scores.max():.6f}]")
    else:
        # dHV 计算（保持不变）
        hv_calc = HVIndicator(ref_point=ref_point)
        current_hv = hv_calc(base_front)
        delta_hv = np.zeros(n_cand)
        for i in range(n_cand):
            candidate = np.minimum(F_pred_norm[i], ref_point - 1e-6)
            merged = np.vstack([base_front, candidate.reshape(1, -1)])
            nds = NonDominatedSorting()
            fronts = nds.do(merged)
            merged_pareto = np.minimum(merged[fronts[0]], ref_point - 1e-6)
            new_hv = hv_calc(merged_pareto)
            delta_hv[i] = max(0, new_hv - current_hv)
        delta_hv_norm = delta_hv / (delta_hv.max() + 1e-10)

    # ========== 步骤5: 综合评分 ==========
    if infill_strategy == 'ehvi':
        # EHVI 模式下只乘 PoF
        effective_score = delta_hv_norm * prob_feasible
        logger.info(f"  [EHVI模式] 综合得分 = EHVI × 可行概率")
    else:
        # dHV 模式：开发+探索 × PoF
        # explore_obj_score = np.sqrt(sigma_mass_norm**2 + sigma_deform_norm**2+sigma_stress_norm**2)
        explore_obj_score = np.sqrt(sigma_mass_norm**2 + sigma_deform_norm**2)
        explore_norm = explore_obj_score / (explore_obj_score.max() + 1e-10)
        raw_score = (alpha * delta_hv_norm) + ((1 - alpha) * explore_norm)
        effective_score = raw_score * prob_feasible

    # ========== 步骤6: 贪心多样性选点 ==========
    n_lhs = 2
    n_top = max(1, n_select - n_lhs)
    F_cand_norm = np.column_stack([mu_mass_norm, mu_deform_norm])
    
    selected_indices = []
    remaining_score = effective_score.copy()
    diversity_penalty_radius = 0.1
    
    for _ in range(n_top):
        best_idx = np.argmax(remaining_score)
        selected_indices.append(best_idx)
        
        if len(selected_indices) < n_top:
            dists_to_selected = np.sqrt(np.sum((F_cand_norm - F_cand_norm[best_idx])**2, axis=1))
            penalty = np.exp(-dists_to_selected / diversity_penalty_radius)
            remaining_score = remaining_score * (1 - penalty)
            remaining_score[selected_indices] = -1
    
    X_selected = X_pareto[selected_indices]

    # 诊断日志
    logger.info(f"  [选点结果] 总名额={n_select}, Top得分层={n_top}, LHS层={n_lhs}")
    for i, idx in enumerate(selected_indices):
        if infill_strategy == 'ehvi':
            deform_mm = mu_deform[idx] * 1000   # 转为mm
            logger.info(f"    Top点{i+1}: 综合分={effective_score[idx]:.4f} "
                        f"(EHVI={delta_hv_norm[idx]:.3f}, 可行率={prob_feasible[idx]:.3f}) "
                        f"质量={mu_mass[idx]:.4f}kg, 变形={deform_mm:.2f}mm, "
                        f"应力={mu_stress[idx]/1e6:.1f}MPa")
        else:
            deform_mm = mu_deform[idx] * 1000   # 转为mm
            logger.info(f"    Top点{i+1}: 综合分={effective_score[idx]:.4f} "
                        f"(dHV={delta_hv_norm[idx]:.3f}, 探索={explore_norm[idx]:.3f}, "
                        f"可行率={prob_feasible[idx]:.3f}) "
                        f"质量={mu_mass[idx]:.4f}kg, 变形={deform_mm:.2f}mm, "
                        f"应力={mu_stress[idx]/1e6:.1f}MPa")

    # ========== 步骤7: LHS 补点 ==========
    if bounds is not None and n_lhs > 0:
        lhs_points = _generate_filtered_lhs(n_lhs, bounds, surr_model, stress_limit, n_oversample=20)
        if len(lhs_points) > 0:
            lhs_preds = surr_model.predict(lhs_points)
            lhs_mu_mass = lhs_preds['mass_kg'][0]
            lhs_mu_deform = lhs_preds['max_deform_value'][0]
            lhs_mu_stress = lhs_preds['max_stress_value'][0]
            lhs_sigma_stress = lhs_preds['max_stress_value'][1]
            lhs_z = (stress_limit - lhs_mu_stress) / (lhs_sigma_stress + 1e-10)
            lhs_prob = norm.cdf(lhs_z)
            for j in range(len(lhs_points)):
                logger.info(f"    LHS点{j+1}: 质量={lhs_mu_mass[j]:.4f}kg, "
                            f"变形={lhs_mu_deform[j]:.4f}mm, "
                            f"应力={lhs_mu_stress[j]/1e6:.1f}MPa, 可行率={lhs_prob[j]:.3f}")
            X_selected = np.vstack([X_selected, lhs_points])

    return X_selected

def _generate_filtered_lhs(n_select, bounds, surr_model, stress_limit, n_oversample=20):
    if bounds is None:
        return np.array([])
        
    n_dim = len(bounds)
    bounds_arr = np.array(bounds)
    n_candidates = n_select * n_oversample
    
    from scipy.stats import qmc
    sampler = qmc.LatinHypercube(d=n_dim, seed=None, optimization="random-cd")
    lhs_pts = sampler.random(n=n_candidates)
    lhs_real = lhs_pts * (bounds_arr[:, 1] - bounds_arr[:, 0]) + bounds_arr[:, 0]
    
    preds = surr_model.predict(lhs_real)
    mu_stress = preds['max_stress_value'][0]
    sigma_stress = preds['max_stress_value'][1]
    z = (stress_limit - mu_stress) / (sigma_stress + 1e-10)
    prob_feas = norm.cdf(z)
    feasible_lhs = lhs_real[prob_feas >= 0.1]
    
    # 不足时用应力最小的点补充（避免重复）
    if len(feasible_lhs) < n_select:
        sorted_idx = np.argsort(mu_stress)
        for idx in sorted_idx:
            if len(feasible_lhs) >= n_select:
                break
            # 如果已经在里面，跳过
            if prob_feas[idx] >= 0.1:
                continue
            feasible_lhs = np.vstack([feasible_lhs, lhs_real[idx]])
    
    n = len(feasible_lhs)
    if n == 0:
        return np.array([])
    
    # MaxiMin 选点（用索引，避免浮点判等）
    selected_idx = [0]
    for _ in range(1, min(n_select, n)):
        dists = cdist(feasible_lhs, feasible_lhs[selected_idx])
        min_d = dists.min(axis=1)
        min_d[selected_idx] = -1          # 已选的点强制不参与竞争
        next_idx = np.argmax(min_d)
        selected_idx.append(next_idx)
    
    return feasible_lhs[selected_idx]