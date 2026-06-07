# =====================================================================
# ===== 2. surrogate_training.py (类定义文件) =====
# =====================================================================
import numpy as np
import pandas as pd
import os

# matplotlib 后端必须在任何 pyplot 导入前设置
import matplotlib
matplotlib.use('Agg')
# 统一从 plot_config 导入字体/尺寸/开关等绘图配置（自动配置 rcParams）
from utils.plot_config import PlotConfig

# 绘图配置实例
_plot_config = PlotConfig()
import matplotlib.pyplot as plt

from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel as C, Matern, WhiteKernel
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import cross_val_score
from sklearn.ensemble import RandomForestRegressor
from sklearn.exceptions import ConvergenceWarning
from utils.logger import setup_logger
import time
import warnings
logger = setup_logger("surrogate_training")


# ★★★ 关键常量 ★★★
LS_LOWER = 1.0           # length_scale 下限（原来1e-2太小，导致过拟合）
LS_UPPER = 1e5           # length_scale 上限
GAP_MIN_RATIO = 2.0          # 唯一的降维判定标准

# GaussianProcessRegressor 全局参数
GP_N_RESTARTS_OPTIMIZER = 15         # 训练时优化器重启次数
GP_RANDOM_STATE = 42                   # 随机种子，确保结果可复现

class SurrogateModel:
    def __init__(self, input_variables, output_variables, save_dir="./plots", dpi=300, formats=('png', 'pdf','svg'),
                 gap_min_ratio=GAP_MIN_RATIO, lml_tol=5.0, auto_reduction=True, nu=2.5, alpha=0.01,
                 noise_level=0.1, white_noise_bounds=(4e-2, 1e5)):
        self.scaler_X = StandardScaler()
        self.scaler_y_dict = {}
        self.models = {}
        self.white_noise_bounds = white_noise_bounds
        self.input_variables = input_variables
        self.output_variables = output_variables
        self.input_names = [var['name'] for var in input_variables]
        self.output_names = [var['name'] for var in output_variables]
        # 输出变量名（所有输出）→ 列表
        self.alpha = alpha
        self.noise_level = noise_level
        self.save_dir = save_dir
        self.dpi = dpi
        self.formats = formats
        os.makedirs(save_dir, exist_ok=True)
        self.point_size = _plot_config.get_scatter_size()  # 从配置实例获取
        self.active_dims_ = {}
        self.alpha_dict_ = {}
        self._pre_reduction_importance = {}  # 降维前的原始维度重要性
        self.gap_min_ratio = gap_min_ratio
        self.lml_tol = lml_tol
        self.auto_reduction = auto_reduction  # 是否启用自动降维
        self.nu = nu  # Matern核的平滑度参数（2到5之间，越大越平滑）

    def _patch_missing_attributes(self):
        if not hasattr(self, 'point_size'):
            try:
                scale = _plot_config.get_scatter_size() / 5  # 反向计算缩放系数
            except NameError:
                scale = 1.0
            self.point_size = 5 * scale
            logger.warning("为旧模型补全属性 point_size=%.2f", self.point_size)
        if not hasattr(self, 'active_dims_'):
            # 优先从已保存模型的核中推断维度
            n_dim = None
            if self.models:
                for m in self.models.values():
                    ls = self._extract_length_scale(m.kernel_)
                    if isinstance(ls, np.ndarray):
                        n_dim = len(ls)
                        break
            if n_dim is None and self.input_names:
                n_dim = len(self.input_names)
            if n_dim is None:
                n_dim = len(self.output_names) if self.output_names else 1
                logger.warning("无法推断原始维度，使用目标数 %d 作为默认值", n_dim)
            self.active_dims_ = {name: list(range(n_dim)) for name in self.output_names}
            logger.warning("为旧模型补全属性 active_dims_，推断维度=%d", n_dim)
        if not hasattr(self, 'noise_level'):
            self.noise_level = 0.1
            logger.warning("为旧模型补全属性 noise_level=0.1")



    def _find_irrelevant_dims(self, length_scales):
        """
        动态ARD降维：对数间隔双模态检测

        原理：无关维度的ls和有关维度在对数空间形成双峰分布，
              中间存在 ≥ self.gap_min_ratio 倍的间隔。取几何中点作为阈值。

        返回: 应剔除的维度索引列表（按ls从大到小排序）
        """
        ls = np.array(length_scales, dtype=float)
        n = len(ls)

        # n<=2 时最多只有一个间隔，无法可靠区分双峰，直接跳过
        if n < 3:
            return []

        order = np.argsort(ls)
        ls_sorted = ls[order]
        log_gaps = np.diff(np.log(ls_sorted))

        if len(log_gaps) == 0:
            return []

        max_gap_idx = int(np.argmax(log_gaps))
        gap_ratio = ls_sorted[max_gap_idx + 1] / ls_sorted[max_gap_idx]

        if gap_ratio >= self.gap_min_ratio:
            threshold = np.sqrt(ls_sorted[max_gap_idx] * ls_sorted[max_gap_idx + 1])
            irrelevant = sorted(
                [i for i in range(n) if ls[i] >= threshold],
                key=lambda i: -ls[i]
            )
            return irrelevant

        return []

    # ===================== 小工具方法 =====================

    @staticmethod
    def _to_array(X):
        """统一将 DataFrame 转为 ndarray，消除多处重复的 isinstance 判断。"""
        return X.values if isinstance(X, pd.DataFrame) else X

    @staticmethod
    def _get_y_column(y, i):
        """统一提取 y 的第 i 列，兼容 DataFrame 和 ndarray。"""
        return y.iloc[:, i].values if isinstance(y, pd.DataFrame) else y[:, i]

    def _build_kernel(self, length_scale, noise_level=0.1, noise_bounds=None, nu=None):
        if noise_bounds is None:
            noise_bounds = (1e-2, 1e5)  # 回退默认值
        ls = np.asarray(length_scale, dtype=float)
        n = len(ls)
        return C(1.0, (1e-3, 1e3)) * Matern(
            length_scale=ls,
            length_scale_bounds=[(LS_LOWER, LS_UPPER)] * n,
            nu=(nu if nu is not None else self.nu)
        ) + WhiteKernel(
            noise_level=noise_level,
            noise_level_bounds=noise_bounds      # 使用传入的 bounds
        )

    def _ard_reduce(self, name, X_scaled, y_scaled, n_dim, initial_ls, initial_model, initial_lml, alpha_val, noise_bounds=None, nu=None):
        """动态ARD降维：迭代剔除无关维度，含"全部踢"→"逐个踢"回退策略。"""
        current_active = list(range(n_dim))
        current_ls = initial_ls.copy()
        current_model = initial_model
        current_lml = initial_lml
        round_num = 0
        stopped_reason = ""

        while True:
            current_irrelevant = self._find_irrelevant_dims(current_ls)
            # 映射：_find_irrelevant_dims 返回的是 current_ls 内位置索引
            current_irrelevant = [current_active[i] for i in current_irrelevant]

            if len(current_irrelevant) == 0:
                stopped_reason = "无无关维度"
                break

            round_num += 1
            removed_this_round = current_irrelevant
            # 构建快速查找字典：原始维度 → length_scale
            active_to_ls = dict(zip(current_active, current_ls))

            # ★★★ 策略：优先全部剔除（但低于2维时跳过，直接逐个踢）★★★
            all_batch_ok = (len(current_active) - len(current_irrelevant) >= 2)

            if all_batch_ok:
                keep = [d for d in current_active if d not in set(removed_this_round)]
                X_active = X_scaled[:, keep]
                keep_ls = [active_to_ls[d] for d in keep]

                new_kernel = self._build_kernel(
                    length_scale=keep_ls,
                    noise_level=self._extract_noise_level(current_model.kernel_) or 0.5,
                    noise_bounds=noise_bounds,
                    nu=nu
                )

                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", ConvergenceWarning)
                    gp_new = GaussianProcessRegressor(
                        kernel=new_kernel,
                        alpha=alpha_val,
                        n_restarts_optimizer=GP_N_RESTARTS_OPTIMIZER,
                        random_state=GP_RANDOM_STATE
                    )
                    gp_new.fit(X_active, y_scaled)

                new_lml = gp_new.log_marginal_likelihood_value_

            if all_batch_ok and new_lml >= current_lml - self.lml_tol:
                # ✅ 全部剔除成功
                logger.info(f"  [{name}] 🔍 ARD第{round_num}轮: "
                           f"{len(current_active)}维→{len(keep)}维, "
                           f"LML: {current_lml:.6f}→{new_lml:.6f} (Δ={new_lml-current_lml:+.6f}) ✅ "
                           f"(剔除维度: {removed_this_round})")
                logger.info(f"  [{name}] ✅ 核: {gp_new.kernel_}")

                new_noise = self._extract_noise_level(gp_new.kernel_)
                if new_noise is not None:
                    logger.info(f"  [{name}] 📊 噪声σ: {np.sqrt(new_noise):.4f}")

                new_ls = self._extract_length_scale(gp_new.kernel_)
                if not isinstance(new_ls, np.ndarray):
                    stopped_reason = "无法提取length_scale"
                    break
                current_active = keep
                current_model = gp_new
                current_lml = new_lml
                current_ls = new_ls
            else:
                # ❌ 全部剔除失败（LML恶化或低于2维跳过）→ 逐个踢
                if not all_batch_ok:
                    logger.info(f"  [{name}] ℹ️ ARD第{round_num}轮: "
                               f"全部踢({len(current_irrelevant)}维)将低于2维, 改为逐个踢")
                else:
                    logger.info(f"  [{name}] ⚠️ ARD第{round_num}轮: 全部剔除LML恶化 "
                               f"({current_lml:.6f}→{new_lml:.6f}), 改为逐个踢")

                removed_one_by_one = []
                temp_active = list(current_active)
                temp_ls = current_ls.copy()
                temp_model = current_model
                temp_lml = current_lml

                for dim in current_irrelevant:
                    if dim not in temp_active:
                        continue
                    if len(temp_active) - 1 < 2:
                        break
                    # 每次循环重建字典，因为 temp_active/temp_ls 可能变化
                    temp_active_to_ls = dict(zip(temp_active, temp_ls))

                    keep_one = [d for d in temp_active if d != dim]
                    X_one = X_scaled[:, keep_one]
                    keep_ls_one = [temp_active_to_ls[d] for d in keep_one]

                    kern_one = self._build_kernel(
                        length_scale=keep_ls_one,
                        noise_level=self._extract_noise_level(temp_model.kernel_) or 0.1,
                        noise_bounds=noise_bounds,
                        nu=nu
                    )

                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", ConvergenceWarning)
                        gp_one = GaussianProcessRegressor(
                            kernel=kern_one,
                            alpha=alpha_val,
                            n_restarts_optimizer=GP_N_RESTARTS_OPTIMIZER,
                            random_state=GP_RANDOM_STATE
                        )
                        gp_one.fit(X_one, y_scaled)

                    one_lml = gp_one.log_marginal_likelihood_value_
                    dim_ls_val = temp_active_to_ls[dim]
                    if one_lml >= temp_lml - self.lml_tol:
                        new_ls = self._extract_length_scale(gp_one.kernel_)
                        if not isinstance(new_ls, np.ndarray):
                            logger.warning(f"  [{name}] ⚠️ 逐个踢 dim{dim} 无法提取 ls，跳过")
                            continue
                        removed_one_by_one.append(dim)
                        logger.info(f"  [{name}]   逐个踢 dim{dim}(ls={dim_ls_val:.0f}): "
                                   f"LML {temp_lml:.1f}→{one_lml:.1f} ✅")
                        temp_active = keep_one
                        temp_model = gp_one
                        temp_lml = one_lml
                        temp_ls = new_ls
                    else:
                        logger.info(f"  [{name}]   逐个踢 dim{dim}(ls={dim_ls_val:.0f}): "
                                   f"LML {temp_lml:.1f}→{one_lml:.1f} ❌ 保留")

                if removed_one_by_one:
                    current_active = temp_active
                    current_model = temp_model
                    current_lml = temp_lml
                    current_ls = temp_ls
                    logger.info(f"  [{name}] ✅ 逐个踢结果: 剔除{removed_one_by_one}, "
                               f"{n_dim}维→{len(current_active)}维")
                else:
                    stopped_reason = f"LML守门(第{round_num}轮,逐个踢无改善)"
                    break

        self.active_dims_[name] = current_active
        self.models[name] = current_model

        still_irrelevant = (self._find_irrelevant_dims(current_ls)
                            if isinstance(current_ls, np.ndarray) else [])
        ls_str = (f"ls={np.array2string(np.asarray(current_ls), precision=2, separator=', ')}"
                  if isinstance(current_ls, np.ndarray) else "")
        logger.info(f"  [{name}] 🏁 动态ARD降维: {n_dim}维→{len(current_active)}维 "
                   f"({round_num}轮, 原因: {stopped_reason}) "
                   f"{ls_str}"
                   f"{' ⚠️仍有残余' if still_irrelevant else ' ✅干净'}")

    def fit(self, X, y,iteration=None):
        """
        训练代理模型。
        X: DataFrame 或 ndarray。若为 DataFrame，只提取 self.input_names 指定的列（按该顺序）；
        若为 ndarray，则假设列顺序与 self.input_names 一致。
        y: DataFrame 或 ndarray。若为 DataFrame，只提取 self.output_names 指定的列（按该顺序）；
        若为 ndarray，则假设列顺序与 self.output_names 一致。
        """
        if iteration is None:
          logger.info(f"---------------------- 开始训练第{iteration}轮代理模型--------------")
        # 1. 确保输入输出名称已预设
        if self.input_names is None:
            raise ValueError("input_names 未在初始化时指定，无法训练。")
        if self.output_names is None:
            raise ValueError("output_names 未在初始化时指定，无法训练。")

        # 2. 处理 X：提取所需列
        if isinstance(X, pd.DataFrame):
            # 检查所需列是否都存在
            missing = [name for name in self.input_names if name not in X.columns]
            if missing:
                raise ValueError(f"X 中缺少 input_names 中的列: {missing}")
            # 按 self.input_names 顺序提取
            X_arr = X[self.input_names].values
        else:
            X_arr = np.asarray(X)
            if X_arr.shape[1] != len(self.input_names):
                raise ValueError(f"X 的列数 {X_arr.shape[1]} 与 input_names 长度 {len(self.input_names)} 不匹配。")

        # 3. 处理 y：提取所需列
        if isinstance(y, pd.DataFrame):
            missing = [name for name in self.output_names if name not in y.columns]
            if missing:
                raise ValueError(f"y 中缺少 output_names 中的列: {missing}")
            y_arr = y[self.output_names].values
        else:
            y_arr = np.asarray(y)
            if y_arr.shape[1] != len(self.output_names):
                raise ValueError(f"y 的列数 {y_arr.shape[1]} 与 output_names 长度 {len(self.output_names)} 不匹配。")

        # 4. 标准化输入
        X_scaled = self.scaler_X.fit_transform(X_arr)
        n_dim = X_scaled.shape[1]

        # 后面的训练逻辑完全不变（从 logger.info 开始到循环结束）
        logger.info(f"  X_scaled: 均值 = {X_scaled.mean(axis=0)}")
        logger.info(f"  X_scaled: 标准差 = {X_scaled.std(axis=0)}")

        # 5. 为每个输出训练独立的高斯过程
        for i, name in enumerate(self.output_names):
            y_i = y_arr[:, i]
            # 标准化目标
            scaler_y = StandardScaler()
            scaler_y.fit(y_i.reshape(-1, 1))
            self.scaler_y_dict[name] = scaler_y
            y_scaled = scaler_y.transform(y_i.reshape(-1, 1)).ravel()

            logger.info(f"  [{name}] 原始 y: min={y_i.min():.6f}, max={y_i.max():.6f}, mean={y_i.mean():.6f}, std={y_i.std():.6f}")
            logger.info(f"  [{name}] 标准化后 y_scaled: min={y_scaled.min():.6f}, max={y_scaled.max():.6f}, mean={y_scaled.mean():.6f}, std={y_scaled.std():.6f}")
            # ================= RF 基线探路 =================
            from sklearn.ensemble import RandomForestRegressor
            from sklearn.model_selection import cross_val_score

            logger.info(f"  [{name}] 正在运行 RF 基线测试...")
            rf = RandomForestRegressor(n_estimators=100, random_state=GP_RANDOM_STATE, n_jobs=-1)
            rf_scores = cross_val_score(rf, X_scaled, y_scaled, cv=5, scoring='r2')
            logger.info(f"  [{name}] 🌲 RF基线 R² = {rf_scores.mean():.4f} ± {rf_scores.std():.4f}")
            # =============================================
            # 1. 先解析当前目标的 noise level
            if isinstance(self.noise_level, dict):
                cur_noise_level = self.noise_level.get(name, 0.1)
            else:
                cur_noise_level = self.noise_level
            logger.info(f"  [{name}] 🎛️ 初始 noise_level={cur_noise_level:.4f} (方差σ²={cur_noise_level:.4f})")

            # 2. 再解析 noise bounds
            if isinstance(self.white_noise_bounds, dict):
                cur_noise_bounds = self.white_noise_bounds.get(name, (4e-2, 1e5))
            else:
                cur_noise_bounds = self.white_noise_bounds

            # 3. 再解析 nu
            if isinstance(self.nu, dict):
                cur_nu = self.nu.get(name, 2.5)
            else:
                cur_nu = self.nu

            # 4. 再解析 alpha
            if isinstance(self.alpha, dict):
                alpha_val = self.alpha.get(name, 0.0)
            else:
                alpha_val = self.alpha
            self.alpha_dict_[name] = alpha_val

            # 5. 最后构建核函数（只这一次）
            kernel = self._build_kernel(np.ones(n_dim), noise_level=cur_noise_level, noise_bounds=cur_noise_bounds, nu=cur_nu)
            gp = GaussianProcessRegressor(
                kernel=kernel,
                alpha=alpha_val,
                n_restarts_optimizer=GP_N_RESTARTS_OPTIMIZER,
                random_state=GP_RANDOM_STATE
            )

            start_time = time.time()
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ConvergenceWarning)
                gp.fit(X_scaled, y_scaled)
            fit_time = time.time() - start_time

            self.models[name] = gp
            logger.info(f"  [{name}] GP训练耗时: {fit_time:.2f}秒")
            logger.info(f"  [{name}] 最优核参数: {gp.kernel_}")
            logger.info(f"  [{name}] 对数边际似然: {gp.log_marginal_likelihood_value_:.4f}")

            # ★★★ 动态ARD诊断 ★★★
            final_lengths = self._extract_length_scale(gp.kernel_)
            if isinstance(final_lengths, np.ndarray):
                # 撞上限只做诊断报告
                n_wall = sum(1 for ls in final_lengths if ls >= LS_UPPER * 0.99)
                if n_wall > 0:
                    wall_dims = [j for j, ls in enumerate(final_lengths) if ls >= LS_UPPER * 0.99]
                    logger.warning(f"  [{name}] ⚠️ {n_wall}个维度撞上限(dim{wall_dims})")

                # 动态间隔检测
                irrelevant = self._find_irrelevant_dims(final_lengths)
                if irrelevant:
                    ls_vals = [f"dim{d}(ls={final_lengths[d]:.0f})" for d in irrelevant]
                    logger.info(f"  [{name}] 🎯 动态间隔检测到{len(irrelevant)}个无关维度: {ls_vals}")
                else:
                    if n_wall > 0:
                        logger.info(f"  [{name}] ℹ️ 撞墙但无对数间隔，所有维度ls均偏大")
                    else:
                        logger.info(f"  [{name}] ✅ 所有维度均相关，无需降维")

            # ★★★ WhiteKernel 噪声报告 ★★★
            noise = self._extract_noise_level(gp.kernel_)
            if noise is not None:
                logger.info(f"  [{name}] 📊 WhiteKernel噪声σ: {np.sqrt(noise):.4f}")

            # ★★★ 降维前生成 ARD 重要性热力图 ★★★
            if isinstance(final_lengths, np.ndarray):
                # 在降维前保存原始维度的重要性，用于绘制热力图
                self._pre_reduction_importance[name] = final_lengths

            # ★★★ 动态ARD 自动降维 ★★★
            if self.auto_reduction and isinstance(final_lengths, np.ndarray):
                irrelevant_dims = irrelevant  # 复用上面诊断代码已计算的结果
                n_irrelevant = len(irrelevant_dims)

                if n_irrelevant > 0 and n_dim - n_irrelevant >= 2:
                    self._ard_reduce(name, X_scaled, y_scaled, n_dim,
                                    final_lengths, gp, gp.log_marginal_likelihood_value_,
                                    alpha_val, noise_bounds=cur_noise_bounds, nu=cur_nu)
                else:
                    self.active_dims_[name] = list(range(n_dim))
            else:
                self.active_dims_[name] = list(range(n_dim))

            # 训练集预测（用 self.models[name] 而非 gp，确保 ARD 降维后使用最终模型）
            y_pred_scaled, _ = self.models[name].predict(X_scaled[:, self.active_dims_[name]], return_std=True)
            logger.info(f"  [{name}] 训练集上预测的 y_scaled: min={y_pred_scaled.min():.6f}, "
                        f"max={y_pred_scaled.max():.6f}, mean={y_pred_scaled.mean():.6f}")

        # self.cv_r2_ = {}
        # self._cross_validate(X_arr, y, cv=5)

    def predict(self, X):
        X_arr = self._to_array(X)
        X_scaled = self.scaler_X.transform(X_arr)
        results = {}
        for name, gp in self.models.items():
            X_active = X_scaled[:, self.active_dims_[name]]
            y_pred_scaled, sigma_scaled = gp.predict(X_active, return_std=True)
            y_pred = self.scaler_y_dict[name].inverse_transform(y_pred_scaled.reshape(-1, 1)).ravel()
            sigma = sigma_scaled * self.scaler_y_dict[name].scale_[0]
            results[name] = (y_pred, sigma)
        return results

    def _predict_single(self, name, X_scaled, return_std=True):
        X_active = X_scaled[:, self.active_dims_[name]]
        return self.models[name].predict(X_active, return_std=return_std)

    def _get_full_importance(self, name, n_vars):
        lengths_reduced = self._extract_length_scale(self.models[name].kernel_)
        active = self.active_dims_[name]
        imp = np.zeros(n_vars)
        if lengths_reduced is not None:
            if np.isscalar(lengths_reduced):
                for idx in active:
                    imp[idx] = 1.0 / (lengths_reduced + 1e-12)
            else:
                for j, orig_idx in enumerate(active):
                    imp[orig_idx] = 1.0 / (lengths_reduced[j] + 1e-12)
        return imp


    def _extract_length_scale(self, kernel_obj):
        params = kernel_obj.get_params()
        if 'length_scale' in params and isinstance(params['length_scale'], np.ndarray):
            return params['length_scale']
        for key, val in sorted(params.items()):
            if hasattr(val, 'get_params') and key != 'kernel':
                result = self._extract_length_scale(val)
                if result is not None:
                    return result
        return None

    def _extract_noise_level(self, kernel_obj):
        from sklearn.gaussian_process.kernels import WhiteKernel as _WK
        if isinstance(kernel_obj, _WK):
            return kernel_obj.noise_level
        params = kernel_obj.get_params()
        for key, val in sorted(params.items()):
            if hasattr(val, 'get_params') and key != 'kernel':
                result = self._extract_noise_level(val)
                if result is not None:
                    return result
        return None
    def _cross_validate(self, X_arr, y, cv=5):
        """交叉验证（报告用）。

        注意：CV 中使用的 active_dims_ 来自全数据 ARD 降维结果，
        并非在每个 fold 内部重新降维，因此分数可能偏高，仅作粗略参考。
        """
        from sklearn.model_selection import KFold
        from sklearn.base import clone

        logger.info("[CV] 开始交叉验证（注意：降维基于全数据，分数仅作参考）")
        kf = KFold(n_splits=cv, shuffle=True, random_state=42)

        for i, name in enumerate(self.output_names):
            y_i = self._get_y_column(y, i)
            active = self.active_dims_[name]

            r2_list, rmse_list, mae_list = [], [], []

            for train_idx, test_idx in kf.split(X_arr):
                X_tr = X_arr[train_idx][:, active]
                X_te = X_arr[test_idx][:, active]
                y_tr, y_te = y_i[train_idx], y_i[test_idx]

                scaler_x_cv = StandardScaler()
                scaler_y_cv = StandardScaler()

                X_tr_s = scaler_x_cv.fit_transform(X_tr)
                X_te_s = scaler_x_cv.transform(X_te)
                y_tr_s = scaler_y_cv.fit_transform(y_tr.reshape(-1, 1)).ravel()

                gp_cv = clone(self.models[name])

                with warnings.catch_warnings():          # ★ 抑制CV时的ConvergenceWarning
                    warnings.simplefilter("ignore", ConvergenceWarning)
                    gp_cv.fit(X_tr_s, y_tr_s)

                y_pred_s = gp_cv.predict(X_te_s)
                y_pred_real = scaler_y_cv.inverse_transform(y_pred_s.reshape(-1, 1)).ravel()

                ss_res = np.sum((y_te - y_pred_real) ** 2)
                ss_tot = np.sum((y_te - np.mean(y_te)) ** 2)
                r2 = 1 - ss_res / (ss_tot + 1e-10)
                rmse = np.sqrt(np.mean((y_te - y_pred_real) ** 2))
                mae = np.mean(np.abs(y_te - y_pred_real))

                r2_list.append(r2)
                rmse_list.append(rmse)
                mae_list.append(mae)

            mean_r2 = np.mean(r2_list)
            self.cv_r2_[name] = mean_r2
            logger.info(f"[CV] {name}: R²={mean_r2:.4f}±{np.std(r2_list):.4f}, "
                 f"RMSE={np.mean(rmse_list):.2f}, MAE={np.mean(mae_list):.2f}")



    # ===================== 诊断图 =====================
    def plot_diagnostics(self, X, y, iteration=None, width_ratio: str = '1/3'):
        X_arr = self._to_array(X)
        X_scaled = self.scaler_X.transform(X_arr)

        # ----- 诊断图尺寸 -----
        diag_width, diag_height = _plot_config.get_figure_size(width_ratio, aspect_ratio=1.2)

        for i, name in enumerate(self.output_names):
            y_true = self._get_y_column(y, i)
            y_pred_scaled, y_std = self._predict_single(name, X_scaled, return_std=True)
            y_pred = self.scaler_y_dict[name].inverse_transform(y_pred_scaled.reshape(-1, 1)).ravel()
            residuals = y_true - y_pred
            suffix = f"_iter{iteration}" if iteration is not None else ""

            # 1) 预测 vs 真实
            fig_pred, ax_pred = plt.subplots(figsize=(diag_width, diag_height))
            ax_pred.scatter(y_true, y_pred, s=_plot_config.get_scatter_size(width_ratio), alpha=0.7, edgecolors='k', label='预测值')
            ax_pred.plot([y_true.min(), y_true.max()], [y_true.min(), y_true.max()], 'r--', label='理想线')
            ax_pred.set_xlabel('真实值')
            ax_pred.set_ylabel('预测值')
            # 应用显示设置
            display_settings = _plot_config.apply_display_settings(ax_pred)
            if display_settings['show_title']:
                ax_pred.set_title(f'{name} - 预测值与真实值对比')
            if display_settings['show_legend']:
                ax_pred.legend()
            self._save_fig(fig_pred, f"{name}_pred_vs_true{suffix}")
            plt.close(fig_pred)

            # 2) 残差图
            fig_res, ax_res = plt.subplots(figsize=(diag_width, diag_height))
            ax_res.scatter(y_pred, residuals, s=_plot_config.get_scatter_size(width_ratio), alpha=0.7, edgecolors='k')
            ax_res.axhline(y=0, color='r', linestyle='--')
            ax_res.set_xlabel('预测值')
            ax_res.set_ylabel('残差')
            display_settings = _plot_config.apply_display_settings(ax_res)
            if display_settings['show_title']:
                ax_res.set_title(f'{name} - 残差图')
            self._save_fig(fig_res, f"{name}_residuals{suffix}")
            plt.close(fig_res)

            # 3) 误差分布直方图
            fig_hist, ax_hist = plt.subplots(figsize=(diag_width, diag_height))
            ax_hist.hist(residuals, bins=20, edgecolor='k', alpha=0.7)
            ax_hist.set_xlabel('预测误差')
            ax_hist.set_ylabel('频数')
            display_settings = _plot_config.apply_display_settings(ax_hist)
            if display_settings['show_title']:
                ax_hist.set_title(f'{name} - 误差分布')
            self._save_fig(fig_hist, f"{name}_error_hist{suffix}")
            plt.close(fig_hist)

        return self.save_dir

    # ===================== ARD 特征重要性热力图 =====================
    def plot_ard_importance_heatmap(self, iteration=None):
        """
        生成 ARD 特征重要性热力图（优先使用降维前的原始重要性）
        
        Args:
            iteration: 迭代标识
        """
        if not self.models:
            logger.warning("无法生成热力图：模型未训练")
            return

        n_vars = len(self.input_names)
        importance = {}
        
        for name in self.output_names:
            # 优先使用降维前的原始长度尺度
            if name in self._pre_reduction_importance:
                lengths = self._pre_reduction_importance[name]
            else:
                # 回退到从模型提取
                lengths = self._extract_length_scale(self.models[name].kernel_)
            
            if lengths is not None:
                if np.isscalar(lengths):
                    # 使用原始长度尺度（不取倒数）
                    # 长度尺度越小 → 特征越重要
                    # 长度尺度越大 → 特征越不重要
                    imp = np.ones(n_vars) * lengths
                else:
                    imp = lengths.copy()
            else:
                imp = np.ones(n_vars)
            
            # 每行独立归一化（让每个目标变量的重要性能独立对比）
            imp_min = imp.min()
            imp_max = imp.max()
            # 正确逻辑：反转归一化
            # 小的 lengthscale（敏感、重要）→ 值接近1 → 绿色
            # 大的 lengthscale（不敏感、不重要）→ 值接近0 → 红色
            normalized_imp = (imp - imp_min) / (imp_max - imp_min + 1e-12)
            
            importance[name] = normalized_imp

        # 绘制热力图
        import seaborn as sns
        
        var_names = self.input_names
        importance_matrix = np.array([importance[name] for name in self.output_names])
        
        # 获取绘图配置（_plot_config 已经是 PlotConfig 对象）
        fig_width, fig_height = _plot_config.get_figure_size('1', aspect_ratio=1.5)
        fig, ax = plt.subplots(figsize=(fig_width, fig_height))
        
        # 重要性已经每行独立归一化了，直接使用
        normalized_matrix = importance_matrix
        
        # 设置格式
        fmt = '.2f'
        # 定义输出变量英文到中文的映射
        output_name_map = {
            'mass_kg': '质量',
            'max_deform_value': '最大变形',
            'max_stress_value': '最大应力'
        }
        chinese_yticklabels = [output_name_map.get(name, name) for name in self.output_names]
        # 绘制热力图（强制标注文字为黑色）
        sns.heatmap(normalized_matrix, 
                    annot=True, 
                    fmt=fmt,
                    cmap='RdYlGn_r',  # 红色=重要（应保留），绿色=不重要（应去除）
                    ax=ax,
                    xticklabels=var_names,
                    yticklabels=chinese_yticklabels,
                    vmin=0, vmax=1,  # 颜色范围固定为 0-1
                    annot_kws={'color': 'black'})  # 强制标注文字为黑色
        
        # x轴标签旋转90度（垂直显示），避免重叠
        ax.set_xticklabels(ax.get_xticklabels(), rotation=90, ha='center')
        ax.set_yticklabels(ax.get_yticklabels(), rotation=0 )
        
        # 使用 apply_display_settings 设置显示属性（热力图不需要网格）
        display_settings = _plot_config.apply_display_settings(ax, show_grid=False)
        
        if display_settings['show_axis_labels']:
            ax.set_xlabel('输入维度')
            ax.set_ylabel('输出目标')
        if display_settings['show_title']:
            ax.set_title('ARD Feature Importance Heatmap')
        
        plt.tight_layout()
        suffix = f"_iter{iteration}" if iteration is not None else ""
        self._save_fig(fig, f"ard_importance_heatmap{suffix}")
        plt.close(fig)

    # ===================== 敏感性与主效应 =====================
    def plot_sensitivity_and_main_effects(self, X, y, top_k=3, iteration=None):
        X_arr = self._to_array(X)
        n_vars = X_arr.shape[1]
        var_names = self.input_names

        importance = {}
        for i, name in enumerate(self.output_names):
            imp = self._get_full_importance(name, n_vars)
            importance[name] = imp / imp.sum()

        # ----- 敏感性条形图尺寸（全宽，宽高比 1.6） -----
        sens_width, sens_height = _plot_config.get_figure_size('1', aspect_ratio=1.6)

        for i, name in enumerate(self.output_names):
            imp = importance[name]
            suffix = f"_iter{iteration}" if iteration is not None else ""

            # --- 敏感性条形图 ---
            fig_bar, ax_bar = plt.subplots(figsize=(sens_width, sens_height))
            idx_sorted = np.argsort(imp)[::-1]
            ax_bar.bar(range(n_vars), imp[idx_sorted], edgecolor='k', alpha=0.7)
            ax_bar.set_xticks(range(n_vars))
            ax_bar.set_xticklabels(np.array(var_names)[idx_sorted], rotation=45, ha='right')
            ax_bar.set_ylabel('敏感性 (1/长度尺度)')
            display_settings = _plot_config.apply_display_settings(ax_bar)
            if display_settings['show_title']:
                ax_bar.set_title(f'{name} - 变量敏感性')
            plt.tight_layout()
            self._save_fig(fig_bar, f"{name}_sensitivity{suffix}")
            plt.close(fig_bar)

            # --- 主效应子图（全宽，每个子图宽度 = 全宽 / 子图数，保持原宽高比 1.25） ---
            top_idx = np.argsort(imp)[-top_k:][::-1]
            n_sub = len(top_idx)
            sub_width = sens_width / n_sub
            sub_height = sub_width / 1.25               # 原每个子图 (5,4) 宽高比 5/4 = 1.25
            fig_me, axes_me = plt.subplots(1, n_sub, figsize=(sens_width, sub_height))
            if n_sub == 1:
                axes_me = [axes_me]
            for j, var_i in enumerate(top_idx):
                X_test = np.tile(X_arr.mean(axis=0), (100, 1))
                grid = np.linspace(X_arr[:, var_i].min(), X_arr[:, var_i].max(), 100)
                X_test[:, var_i] = grid
                pred_y, _ = self._predict_single(name,self.scaler_X.transform(X_test), return_std=True)
                
                y_plot = self.scaler_y_dict[name].inverse_transform(pred_y.reshape(-1, 1)).ravel()
                axes_me[j].plot(grid, y_plot, 'b-')
                # 单位处理
                try:
                    # 从 self.input_variables 中查找变量对应的单位
                    unit = ""
                    for var in self.input_variables:
                        if var['name'] == var_names[var_i]:
                            unit = var.get('unit', '')
                            break
                except NameError:
                    unit = ""
                xlabel = f"{var_names[var_i]} ({unit})" if unit else var_names[var_i]
                axes_me[j].set_xlabel(xlabel)
                axes_me[j].set_ylabel(name)
                display_settings = _plot_config.apply_display_settings(axes_me[j])
                if display_settings['show_title']:
                    axes_me[j].set_title(f'{var_names[var_i]} 的主效应')
            plt.tight_layout()
            self._save_fig(fig_me, f"{name}_main_effects{suffix}")
            plt.close(fig_me)

    # ===================== 二维/三维可视化 =====================
    def plot_2d_contour_and_surface(self, X, y, iteration=None, width_ratio_2d: str = '1/2', width_ratio_3d: str = '1'):
        X_arr = self._to_array(X)
        var_names = self.input_names
        n_vars = X_arr.shape[1]
        if n_vars < 2:
            return

        # ----- 图尺寸 -----
        plot2d_width, plot2d_height = _plot_config.get_figure_size(width_ratio_2d, aspect_ratio=4/3)
        plot3d_width, plot3d_height = _plot_config.get_figure_size(width_ratio_3d, aspect_ratio=1)

        for i, name in enumerate(self.output_names):
            imp = self._get_full_importance(name, n_vars)
            top2 = np.argsort(imp)[-2:][::-1]
            v1, v2 = top2[0], top2[1]

            x1_min, x1_max = X_arr[:, v1].min(), X_arr[:, v1].max()
            x2_min, x2_max = X_arr[:, v2].min(), X_arr[:, v2].max()
            g1, g2 = np.meshgrid(np.linspace(x1_min, x1_max, 50), np.linspace(x2_min, x2_max, 50))
            X_grid = np.tile(X_arr.mean(axis=0), (g1.size, 1))
            X_grid[:, v1] = g1.ravel()
            X_grid[:, v2] = g2.ravel()

            pred, sigma = self._predict_single(name,self.scaler_X.transform(X_grid), return_std=True)
            pred_real = self.scaler_y_dict[name].inverse_transform(pred.reshape(-1, 1)).ravel().reshape(g1.shape)
            sigma_real = self.scaler_y_dict[name].scale_[0] * sigma.reshape(g1.shape)

            y_true = self._get_y_column(y, i)
            suffix = f"_iter{iteration}" if iteration is not None else ""

            # 1) 预测等高线
            fig1, ax1 = plt.subplots(figsize=(plot2d_width, plot2d_height))
            sc = ax1.scatter(X_arr[:, v1], X_arr[:, v2], s=_plot_config.get_scatter_size(width_ratio_2d), c=y_true, cmap='viridis', edgecolors='k', label='数据点')
            plt.colorbar(sc, ax=ax1, label=name)
            cont = ax1.contour(g1, g2, pred_real, levels=10, colors='red', linewidths=1.5)
            ax1.clabel(cont, inline=True)                     # 去掉 fontsize，使用全局字号
            ax1.set_xlabel(var_names[v1])
            ax1.set_ylabel(var_names[v2])
            display_settings = _plot_config.apply_display_settings(ax1)
            if display_settings['show_title']:
                ax1.set_title(f'{name} - Kriging预测等高线')
            if display_settings['show_legend']:
                ax1.legend()
            self._save_fig(fig1, f"{name}_2d_pred_contour{suffix}")
            plt.close(fig1)

            # 2) 不确定性热力图
            fig2, ax2 = plt.subplots(figsize=(plot2d_width, plot2d_height))
            im = ax2.contourf(g1, g2, sigma_real, cmap='hot', levels=15)
            plt.colorbar(im, ax=ax2, label='预测不确定性 (σ)')
            ax2.scatter(X_arr[:, v1], X_arr[:, v2], s=_plot_config.get_scatter_size(width_ratio_2d), c='white', edgecolors='k')
            ax2.set_xlabel(var_names[v1])
            ax2.set_ylabel(var_names[v2])
            display_settings = _plot_config.apply_display_settings(ax2)
            if display_settings['show_title']:
                ax2.set_title(f'{name} - 预测不确定性')
            self._save_fig(fig2, f"{name}_2d_uncertainty{suffix}")
            plt.close(fig2)

            # 3) 绝对误差散点图
            y_pred_train = self._predict_single(name,self.scaler_X.transform(X_arr), return_std=False)
            y_pred_train = self.scaler_y_dict[name].inverse_transform(y_pred_train.reshape(-1, 1)).ravel()
            abs_err = np.abs(y_true - y_pred_train)
            fig3, ax3 = plt.subplots(figsize=(plot2d_width, plot2d_height))
            sp = ax3.scatter(X_arr[:, v1], X_arr[:, v2], s=_plot_config.get_scatter_size(width_ratio_2d), c=abs_err, cmap='Reds', edgecolors='k')
            plt.colorbar(sp, ax=ax3, label='绝对误差')
            ax3.set_xlabel(var_names[v1])
            ax3.set_ylabel(var_names[v2])
            display_settings = _plot_config.apply_display_settings(ax3)
            if display_settings['show_title']:
                ax3.set_title(f'{name} - 训练集绝对误差')
            self._save_fig(fig3, f"{name}_2d_abs_error{suffix}")
            plt.close(fig3)

            # 4) 3D 响应曲面
            fig4 = plt.figure(figsize=(plot3d_width, plot3d_height))
            ax4 = fig4.add_subplot(111, projection='3d')
            ax4.scatter(X_arr[:, v1], X_arr[:, v2], y_true, s=_plot_config.get_scatter_size(width_ratio_3d, scale_factor=0.3), c='blue', marker='o', label='真实数据')
            surf = ax4.plot_surface(g1, g2, pred_real, cmap='viridis', alpha=0.6)
            from matplotlib.patches import Patch
            legend_elements = [Patch(facecolor='blue', label='真实数据'),
                               Patch(facecolor='green', label='Kriging代理')]
            ax4.legend(handles=legend_elements, loc='upper right')
            ax4.set_xlabel(var_names[v1])
            ax4.set_ylabel(var_names[v2])
            ax4.set_zlabel(name)
            display_settings = _plot_config.apply_display_settings(ax4)
            if display_settings['show_title']:
                ax4.set_title(f'{name} - 3D响应曲面')
            fig4.colorbar(surf, ax=ax4, shrink=0.5, aspect=10)
            self._save_fig(fig4, f"{name}_3d_surface{suffix}")
            plt.close(fig4)

    # ===================== 保存函数 =====================
    def _save_fig(self, fig, base_name):
        for fmt in self.formats:
            path = os.path.join(self.save_dir, f"{base_name}.{fmt}")
            if fmt == 'pdf':
                fig.savefig(path, bbox_inches='tight', transparent=True)
            elif fmt == 'svg':
                fig.savefig(path, bbox_inches='tight', transparent=True)
            else:  # png 等
                fig.savefig(path, dpi=self.dpi, bbox_inches='tight', transparent=True)