# =====================================================================
# ===== 2. surrogate_training.py (类定义文件) =====
# =====================================================================
import numpy as np
import pandas as pd
import os
from config import DESIGN_VARS
import matplotlib
matplotlib.use('Agg')               # 必须在 import pyplot 之前！
import matplotlib.pyplot as plt
# ========================= 全局缩放与路径 =========================
FONT_SCALE = 1.0                     # 全局字体缩放系数，1.0 为五号字基准
DEFAULT_SAVE_DIR = "./plots"         # 图片默认保存路径
# ========================= 排版相关 =========================
WORD_PAGE_WIDTH_CM = 14.66           # A4 有效内容宽度（厘米）
INCH_TO_CM = 2.54                    # 厘米转英寸的换算系数
# 图片宽度占页面宽度的比例选项
WIDTH_RATIOS = {
    '1': 1.0,      # 全宽
    '1/2': 0.5,    # 半宽
    '1/3': 0.333,  # 三分之一宽
    '1/4': 0.25    # 四分之一宽
}
DEFAULT_WIDTH_RATIO = '1/2'          # 默认图片宽度比例
DEFAULT_ASPECT_RATIO = 1             # 默认图片宽高比（宽 / 高）
# ========================= 科学计数法 =========================
SCI_LIMITS = (-2, 2)                 # 刻度数值超出 10⁻² ~ 10² 时使用科学计数法
# ========================= 显示开关 =========================
SHOW_TITLE = False                   # 是否显示图标题
SHOW_AXIS_LABELS = True              # 是否显示坐标轴标签
SHOW_LEGEND = True                   # 是否显示图例
SHOW_GRID = True                     # 是否显示网格
SHOW_TICK_LABELS = True              # 是否显示刻度标签
# ========================= Matplotlib 全局配置 =========================
plt.rcParams.update({
    # ---- 字体 ----
    'font.family': 'sans-serif',
    'font.sans-serif': ['SimHei', 'Microsoft YaHei', 'DejaVu Sans'],  # 黑体（若需宋体，请改用 serif 系列）
    # 3. 强制使用普通连字符（避免 U+2212 警告）
    'axes.unicode_minus': False,
    # 4. 数学字体集使用 dejavusans，与主字体风格一致
    'mathtext.fontset': 'dejavusans',
    'font.size': 9.0 * FONT_SCALE,   # 全局默认字号（小五号，确保未单独指定的文字不会太大）
    'axes.unicode_minus': False,     # 正确显示负号
    # ---- 各元素字号（严格执行：只有标题可用五号 10.5 pt，其余均 ≤ 10.5 pt） ----
    'axes.titlesize': 8 * FONT_SCALE,    # 子图标题（五号，最大字号）
    'axes.labelsize': 8 * FONT_SCALE,     # 坐标轴标签（小五号）
    'xtick.labelsize': 8 * FONT_SCALE,    # 横轴刻度标签（六号）
    'ytick.labelsize': 8 * FONT_SCALE,    # 纵轴刻度标签（六号）
    'legend.fontsize': 8 * FONT_SCALE,    # 图例文字（六号略小）
    'figure.titlesize': 10.5 * FONT_SCALE,  # 整张图的标题（五号，最大字号）
    'lines.markersize': 2 * FONT_SCALE,    # 点的大小（六号）
    # ---- 刻度格式 ----
    'axes.formatter.use_mathtext': False,   # 不使用数学文本格式
    'axes.formatter.limits': SCI_LIMITS,    # 科学计数法阈值
})

from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel as C, RBF, Matern, WhiteKernel
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import cross_val_score
from sklearn.metrics import mean_squared_error, mean_absolute_error
from sklearn.ensemble import RandomForestRegressor # ★ 新增：引入随机森林
from mpl_toolkits.mplot3d import Axes3D
from utils.logger import setup_logger
import time
logger = setup_logger("surrogate_training")

class SurrogateModel:
    def __init__(self, save_dir="./plots", dpi=300, formats=('png', 'pdf','svg')):
        self.scaler_X = StandardScaler()
        self.scaler_y_dict = {}
        self.models = {}
        self.target_names = None
        self.feature_names = None
        self.save_dir = save_dir
        self.dpi = dpi
        self.formats = formats
        os.makedirs(save_dir, exist_ok=True)
        self.point_size = 5 * FONT_SCALE  

    def _patch_missing_attributes(self):
        if not hasattr(self, 'point_size'):
            try:
                scale = FONT_SCALE
            except NameError:
                scale = 1.0
            self.point_size = 5 * scale
            import logging
            logging.getLogger(__name__).warning("为旧模型补全属性 point_size=%.2f", self.point_size)

    def fit(self, X, y, target_names=None):
            if isinstance(X, pd.DataFrame):
                X_arr = X.values
                self.feature_names = list(X.columns)   
            else:
                X_arr = X
                self.feature_names = [f'x{i}' for i in range(X_arr.shape[1])]  

            if target_names is not None:
                self.target_names = target_names

            X_scaled = self.scaler_X.fit_transform(X_arr)
            n_dim = X_scaled.shape[1]

            for i, name in enumerate(self.target_names):
                y_i = y.iloc[:, i].values if isinstance(y, pd.DataFrame) else y[:, i]
                scaler_y = StandardScaler()
                scaler_y.fit(y_i.reshape(-1, 1))
                self.scaler_y_dict[name] = scaler_y
                y_scaled = scaler_y.transform(y_i.reshape(-1, 1)).ravel()

                # ================= RF 基线探路 =================
                logger.info(f"  [{name}] 正在运行 RF 基线测试...")
                rf = RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
                rf_scores = cross_val_score(rf, X_scaled, y_scaled, cv=5, scoring='r2')
                logger.info(f"  [{name}] 🌲 RF基线 R² = {rf_scores.mean():.4f} ± {rf_scores.std():.4f}")
                if rf_scores.mean() < 0.1:
                    logger.warning(f"  [{name}] ⚠️ 警告：RF基线R²极低！数据可能存在严重噪音或12维输入与该输出无关，请重点检查数据！")
                # ========================================================

                # ★★★ 核心改动：分目标定义 kernel 和 alpha ★★★
                if name == 'max_stress_value':
                    # 最正宗：Matérn(信号) + WhiteKernel(噪声)，让模型自己学噪声大小
                    kernel = C(1.0, (1e-4, 1e4)) \
                        * Matern(
                                length_scale=np.ones(n_dim),
                                length_scale_bounds=[(1e-2, 1e3)] * n_dim,
                                nu=2.5
                            ) \
                        + WhiteKernel(
                                noise_level=0.1,
                                noise_level_bounds=(1e-5, 1e1)
                            )
                    alpha_val = 1e-10   # WhiteKernel 接管噪声，alpha 只保数值稳定
                    logger.info(f"  [{name}] 使用 WhiteKernel 显式建模噪声")
                else:
                    # 其他目标保持原样
                    kernel = C(1.0, (1e-4, 1e4)) \
                        * Matern(
                                length_scale=np.ones(n_dim),
                                length_scale_bounds=[(1e-2, 1e3)] * n_dim,
                                nu=2.5
                            )
                    if name == 'max_deform_value':
                        alpha_val = 0.01
                    else:
                        alpha_val = 0.005
                # ★★★ 改动结束 ★★★

                gp = GaussianProcessRegressor(
                    kernel=kernel,
                    alpha=alpha_val,
                    n_restarts_optimizer=20,
                    random_state=42
                )
                
                start_time = time.time()
                gp.fit(X_scaled, y_scaled)
                fit_time = time.time() - start_time
                
                self.models[name] = gp
                
                logger.info(f"  [{name}] GP训练耗时: {fit_time:.2f}秒")
                logger.info(f"  [{name}] 最优核参数: {gp.kernel_}")
                logger.info(f"  [{name}] 对数边际似然: {gp.log_marginal_likelihood_value_:.4f}")
                
                # ★★★ ARD 撞墙诊断（用类方法，兼容 WhiteKernel）★★★
                final_lengths = self._extract_length_scale(gp.kernel_)
                if isinstance(final_lengths, np.ndarray):
                    hit_bound = any(final_lengths >= 990)
                    if hit_bound:
                        logger.warning(f"  [{name}] ⚠️ 警告：ARD有维度的 length_scale 撞到了上限(1e3)！考虑进一步放大上限或剔除该维度。")


                 # ★★★ 报告 WhiteKernel 学到的噪声水平 ★★★
                noise = self._extract_noise_level(gp.kernel_)
                if noise is not None:
                    logger.info(f"  [{name}] 📊 WhiteKernel学到的噪声标准差(标准化空间): {np.sqrt(noise):.4f}")
            self.cv_r2_ = {} 
            self._cross_validate(X_arr, y, cv=5)
    def predict(self, X):
        if isinstance(X, pd.DataFrame):
            X_arr = X.values
        else:
            X_arr = X
        X_scaled = self.scaler_X.transform(X_arr)
        results = {}
        for name, gp in self.models.items():
            y_pred_scaled, sigma_scaled = gp.predict(X_scaled, return_std=True)
            y_pred = self.scaler_y_dict[name].inverse_transform(y_pred_scaled.reshape(-1, 1)).ravel()
            sigma = sigma_scaled * self.scaler_y_dict[name].scale_[0] 
            results[name] = (y_pred, sigma)
        return results

    def _cross_validate(self, X_arr, y, cv=5):
        """正确的交叉验证：每折内部独立 fit scaler"""
        from sklearn.model_selection import KFold
        from sklearn.base import clone
        
        kf = KFold(n_splits=cv, shuffle=True, random_state=42)
        
        for i, name in enumerate(self.target_names):
            y_i = y.iloc[:, i].values if isinstance(y, pd.DataFrame) else y[:, i]
            
            r2_list, rmse_list, mae_list = [], [], []
            
            for train_idx, test_idx in kf.split(X_arr):
                X_tr, X_te = X_arr[train_idx], X_arr[test_idx]
                y_tr, y_te = y_i[train_idx], y_i[test_idx]
                
                scaler_x_cv = StandardScaler()
                scaler_y_cv = StandardScaler()
                
                X_tr_s = scaler_x_cv.fit_transform(X_tr)
                X_te_s = scaler_x_cv.transform(X_te)
                y_tr_s = scaler_y_cv.fit_transform(y_tr.reshape(-1, 1)).ravel()
                
                gp_cv = clone(self.models[name])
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
            # ★ 新增：保存CV结果供外部读取
            mean_r2 = np.mean(r2_list)
            self.cv_r2_[name] = mean_r2
            logger.info(f"[CV] {name}: R²={np.mean(r2_list):.4f}±{np.std(r2_list):.4f}, "
                 f"RMSE={np.mean(rmse_list):.2f}, MAE={np.mean(mae_list):.2f}")
    def _extract_length_scale(self, kernel_obj):
        """递归提取 Matern 核的 length_scale，不管核怎么嵌套"""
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
        """递归提取 WhiteKernel 的 noise_level，没有则返回 None"""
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

    # ===================== 诊断图 =====================
    def plot_diagnostics(self, X, y, iteration=None):
        if isinstance(X, pd.DataFrame):
            X_arr = X.values
        else:
            X_arr = X
        X_scaled = self.scaler_X.transform(X_arr)

        # ----- 根据全局配置计算诊断图尺寸（1/3 页宽，保持原图宽高比 1.2） -----
        page_width_inch = WORD_PAGE_WIDTH_CM / INCH_TO_CM
        diag_width = page_width_inch * WIDTH_RATIOS['1/3']
        diag_height = diag_width / 1.2            # 原图 (6,5) 宽高比 6/5 = 1.2

        for i, name in enumerate(self.target_names):
            y_true = y.iloc[:, i].values if isinstance(y, pd.DataFrame) else y[:, i]
            y_pred_scaled, y_std = self.models[name].predict(X_scaled, return_std=True)
            y_pred = self.scaler_y_dict[name].inverse_transform(y_pred_scaled.reshape(-1, 1)).ravel()
            residuals = y_true - y_pred
            suffix = f"_iter{iteration}" if iteration is not None else ""

            # 1) 预测 vs 真实
            fig_pred, ax_pred = plt.subplots(figsize=(diag_width, diag_height))
            ax_pred.scatter(y_true, y_pred, alpha=0.7, edgecolors='k', label='预测值')
            ax_pred.plot([y_true.min(), y_true.max()], [y_true.min(), y_true.max()], 'r--', label='理想线')
            ax_pred.set_xlabel('真实值')
            ax_pred.set_ylabel('预测值')
            if SHOW_TITLE:                     # 根据全局开关控制标题
                ax_pred.set_title(f'{name} - 预测值与真实值对比')
            if SHOW_LEGEND:
                ax_pred.legend()
            if SHOW_GRID:
                ax_pred.grid(True, alpha=0.3)
            self._save_fig(fig_pred, f"{name}_pred_vs_true{suffix}")
            plt.close(fig_pred)

            # 2) 残差图
            fig_res, ax_res = plt.subplots(figsize=(diag_width, diag_height))
            ax_res.scatter(y_pred, residuals, alpha=0.7, edgecolors='k')
            ax_res.axhline(y=0, color='r', linestyle='--')
            ax_res.set_xlabel('预测值')
            ax_res.set_ylabel('残差')
            if SHOW_TITLE:
                ax_res.set_title(f'{name} - 残差图')
            if SHOW_GRID:
                ax_res.grid(True, alpha=0.3)
            self._save_fig(fig_res, f"{name}_residuals{suffix}")
            plt.close(fig_res)

            # 3) 误差分布直方图
            fig_hist, ax_hist = plt.subplots(figsize=(diag_width, diag_height))
            ax_hist.hist(residuals, bins=20, edgecolor='k', alpha=0.7)
            ax_hist.set_xlabel('预测误差')
            ax_hist.set_ylabel('频数')
            if SHOW_TITLE:
                ax_hist.set_title(f'{name} - 误差分布')
            if SHOW_GRID:
                ax_hist.grid(True, alpha=0.3)
            self._save_fig(fig_hist, f"{name}_error_hist{suffix}")
            plt.close(fig_hist)

        return self.save_dir

    # ===================== 敏感性与主效应 =====================
    def plot_sensitivity_and_main_effects(self, X, y, top_k=3, iteration=None):
        if isinstance(X, pd.DataFrame):
            X_arr = X.values
        else:
            X_arr = X
        n_vars = X_arr.shape[1]
        var_names = self.feature_names

        importance = {}
        for i, name in enumerate(self.target_names):
            lengths = self._extract_length_scale(self.models[name].kernel_)
            if lengths is None:
                logger.warning(f"  [{name}] 未能提取 length_scale，跳过敏感性分析")
                continue
            if np.isscalar(lengths):
                lengths = np.full(n_vars, lengths)
            imp = 1.0 / (lengths + 1e-12)
            importance[name] = imp / imp.sum()

        # ----- 根据全局配置计算敏感性条形图尺寸（全宽，保持原图宽高比 1.6） -----
        page_width_inch = WORD_PAGE_WIDTH_CM / INCH_TO_CM
        sens_width = page_width_inch * WIDTH_RATIOS['1']      # 全宽
        sens_height = sens_width / 1.6                        # 原 (8,5) 宽高比 8/5 = 1.6

        for i, name in enumerate(self.target_names):
            imp = importance[name]
            suffix = f"_iter{iteration}" if iteration is not None else ""

            # --- 敏感性条形图 ---
            fig_bar, ax_bar = plt.subplots(figsize=(sens_width, sens_height))
            idx_sorted = np.argsort(imp)[::-1]
            ax_bar.bar(range(n_vars), imp[idx_sorted], edgecolor='k', alpha=0.7)
            ax_bar.set_xticks(range(n_vars))
            ax_bar.set_xticklabels(np.array(var_names)[idx_sorted], rotation=45, ha='right')
            ax_bar.set_ylabel('敏感性 (1/长度尺度)')
            if SHOW_TITLE:
                ax_bar.set_title(f'{name} - 变量敏感性')
            if SHOW_GRID:
                ax_bar.grid(True, alpha=0.3)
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
                pred_y, _ = self.models[name].predict(self.scaler_X.transform(X_test), return_std=True)
                y_plot = self.scaler_y_dict[name].inverse_transform(pred_y.reshape(-1, 1)).ravel()
                axes_me[j].plot(grid, y_plot, 'b-')
                # 单位处理
                try:
                    unit = DESIGN_VARS.get(var_names[var_i], ("", ""))[1]
                except NameError:
                    unit = ""
                xlabel = f"{var_names[var_i]} ({unit})" if unit else var_names[var_i]
                axes_me[j].set_xlabel(xlabel)
                axes_me[j].set_ylabel(name)
                if SHOW_TITLE:
                    axes_me[j].set_title(f'{var_names[var_i]} 的主效应')
                if SHOW_GRID:
                    axes_me[j].grid(True, alpha=0.3)
            plt.tight_layout()
            self._save_fig(fig_me, f"{name}_main_effects{suffix}")
            plt.close(fig_me)

    # ===================== 二维/三维可视化 =====================
    def plot_2d_contour_and_surface(self, X, y, iteration=None):
        if isinstance(X, pd.DataFrame):
            X_arr = X.values
        else:
            X_arr = X
        var_names = self.feature_names
        n_vars = X_arr.shape[1]
        if n_vars < 2:
            return

        # ----- 2D 图使用半宽，保持原图宽高比 4/3 -----
        page_width_inch = WORD_PAGE_WIDTH_CM / INCH_TO_CM
        plot2d_width = page_width_inch * WIDTH_RATIOS['1/2']
        plot2d_height = plot2d_width / (4/3)        # 原 (8,6) 宽高比 8/6 = 4/3
        # 3D 图使用 70% 半宽，保持原宽高比 10/7
        plot3d_width = page_width_inch * 0.7
        plot3d_height = plot3d_width / (10/7)

        for i, name in enumerate(self.target_names):
            lengths = self._extract_length_scale(self.models[name].kernel_)
            if lengths is None:
                logger.warning(f"  [{name}] 未能提取 length_scale，跳过2D可视化")
                continue
            if np.isscalar(lengths):
                lengths = np.full(n_vars, lengths)
            imp = 1.0 / (lengths + 1e-12)
            top2 = np.argsort(imp)[-2:][::-1]
            v1, v2 = top2[0], top2[1]

            x1_min, x1_max = X_arr[:, v1].min(), X_arr[:, v1].max()
            x2_min, x2_max = X_arr[:, v2].min(), X_arr[:, v2].max()
            g1, g2 = np.meshgrid(np.linspace(x1_min, x1_max, 50), np.linspace(x2_min, x2_max, 50))
            X_grid = np.tile(X_arr.mean(axis=0), (g1.size, 1))
            X_grid[:, v1] = g1.ravel()
            X_grid[:, v2] = g2.ravel()

            pred, sigma = self.models[name].predict(self.scaler_X.transform(X_grid), return_std=True)
            pred_real = self.scaler_y_dict[name].inverse_transform(pred.reshape(-1, 1)).ravel().reshape(g1.shape)
            sigma_real = self.scaler_y_dict[name].scale_[0] * sigma.reshape(g1.shape)

            y_true = y.iloc[:, i].values if isinstance(y, pd.DataFrame) else y[:, i]
            suffix = f"_iter{iteration}" if iteration is not None else ""

            # 1) 预测等高线
            fig1, ax1 = plt.subplots(figsize=(plot2d_width, plot2d_height))
            sc = ax1.scatter(X_arr[:, v1], X_arr[:, v2], c=y_true, cmap='viridis', edgecolors='k', label='数据点')
            plt.colorbar(sc, ax=ax1, label=name)
            cont = ax1.contour(g1, g2, pred_real, levels=10, colors='red', linewidths=1.5)
            ax1.clabel(cont, inline=True)                     # 去掉 fontsize，使用全局字号
            ax1.set_xlabel(var_names[v1])
            ax1.set_ylabel(var_names[v2])
            if SHOW_TITLE:
                ax1.set_title(f'{name} - Kriging预测等高线')
            if SHOW_LEGEND:
                ax1.legend()
            if SHOW_GRID:
                ax1.grid(True, alpha=0.3)
            self._save_fig(fig1, f"{name}_2d_pred_contour{suffix}")
            plt.close(fig1)

            # 2) 不确定性热力图
            fig2, ax2 = plt.subplots(figsize=(plot2d_width, plot2d_height))
            im = ax2.contourf(g1, g2, sigma_real, cmap='hot', levels=15)
            plt.colorbar(im, ax=ax2, label='预测不确定性 (σ)')
            ax2.scatter(X_arr[:, v1], X_arr[:, v2], c='white', edgecolors='k')
            ax2.set_xlabel(var_names[v1])
            ax2.set_ylabel(var_names[v2])
            if SHOW_TITLE:
                ax2.set_title(f'{name} - 预测不确定性')
            if SHOW_GRID:
                ax2.grid(True, alpha=0.3)
            self._save_fig(fig2, f"{name}_2d_uncertainty{suffix}")
            plt.close(fig2)

            # 3) 绝对误差散点图
            y_pred_train = self.models[name].predict(self.scaler_X.transform(X_arr), return_std=False)
            y_pred_train = self.scaler_y_dict[name].inverse_transform(y_pred_train.reshape(-1, 1)).ravel()
            abs_err = np.abs(y_true - y_pred_train)
            fig3, ax3 = plt.subplots(figsize=(plot2d_width, plot2d_height))
            sp = ax3.scatter(X_arr[:, v1], X_arr[:, v2], c=abs_err, cmap='Reds', edgecolors='k')
            plt.colorbar(sp, ax=ax3, label='绝对误差')
            ax3.set_xlabel(var_names[v1])
            ax3.set_ylabel(var_names[v2])
            if SHOW_TITLE:
                ax3.set_title(f'{name} - 训练集绝对误差')
            if SHOW_GRID:
                ax3.grid(True, alpha=0.3)
            self._save_fig(fig3, f"{name}_2d_abs_error{suffix}")
            plt.close(fig3)

            # 4) 3D 响应曲面
            fig4 = plt.figure(figsize=(plot3d_width, plot3d_height))
            ax4 = fig4.add_subplot(111, projection='3d')
            ax4.scatter(X_arr[:, v1], X_arr[:, v2], y_true, c='blue', marker='o', label='真实数据',s=self.point_size)
            surf = ax4.plot_surface(g1, g2, pred_real, cmap='viridis', alpha=0.6)
            from matplotlib.patches import Patch
            legend_elements = [Patch(facecolor='blue', label='真实数据'),
                               Patch(facecolor='green', label='Kriging代理')]
            ax4.legend(handles=legend_elements, loc='upper right')
            ax4.set_xlabel(var_names[v1])
            ax4.set_ylabel(var_names[v2])
            ax4.set_zlabel(name)
            if SHOW_TITLE:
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