# =====================================================================
# ===== 2. surrogate_training.py (类定义文件) =====
# =====================================================================
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import os
from config import DESIGN_VARS

# 改用这种方式处理字体回退
plt.rcParams['font.family'] = ['sans-serif', 'STIXGeneral']
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']

plt.rcParams['axes.unicode_minus'] = False          # 正常显示负号
plt.rcParams['mathtext.fontset'] = 'stix'           # 数学符号（²、− 等）用 STIX
# ========== 字体大小配置 ==========
plt.rcParams['font.size'] = 18                     # 全局字体大小
plt.rcParams['axes.titlesize'] = 18                 # 图表标题字体大小
plt.rcParams['axes.labelsize'] = 18                 # 坐标轴标签字体大小
plt.rcParams['xtick.labelsize'] = 18                # X轴刻度字体大小
plt.rcParams['ytick.labelsize'] = 18                # Y轴刻度字体大小
plt.rcParams['legend.fontsize'] = 18                # 图例字体大小

from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel as C, RBF
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import cross_val_score
from sklearn.metrics import mean_squared_error, mean_absolute_error
from mpl_toolkits.mplot3d import Axes3D
from utils.logger import setup_logger
import time
logger = setup_logger("surrogate_training")
class SurrogateModel:
    def __init__(self, save_dir="./plots", dpi=300, formats=('png', 'pdf')):
        self.scaler_X = StandardScaler()
        # 为每个目标创建独立的 scaler，避免不同的目标相互污染
        self.scaler_y_dict = {}
        self.models = {}
        self.target_names = None
        self.feature_names = None
        self.save_dir = save_dir
        self.dpi = dpi
        self.formats = formats
        os.makedirs(save_dir, exist_ok=True)

    def fit(self, X, y, target_names=None):
            if isinstance(X, pd.DataFrame):
                X_arr = X.values
                self.feature_names = list(X.columns)   # ★ 加这行
            else:
                X_arr = X
                self.feature_names = [f'x{i}' for i in range(X_arr.shape[1])]  # ★ 加这行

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

                from sklearn.gaussian_process.kernels import Matern, WhiteKernel

                kernel = C(1.0, (1e-4, 1e4)) \
                * Matern(
                        length_scale=np.ones(n_dim),
                        length_scale_bounds=(1e-3, 1e5),
                        nu=2.5
                    )

                if name == 'max_stress_value':
                    alpha_val = 0.05
                elif name == 'max_deform_value':
                    alpha_val = 0.01
                else:
                    alpha_val = 0.005

                gp = GaussianProcessRegressor(
                    kernel=kernel,
                    alpha=alpha_val,
                    n_restarts_optimizer=20,
                    random_state=42
                )

                gp.fit(X_scaled, y_scaled)
                self.models[name] = gp

                logger.info(f"  [{name}] 最优核参数: {gp.kernel_}")
                logger.info(f"  [{name}] 对数边际似然: {gp.log_marginal_likelihood_value_:.4f}")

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
            # 反归一化预测值
            y_pred = self.scaler_y_dict[name].inverse_transform(y_pred_scaled.reshape(-1, 1)).ravel()
            # ★ 关键：反归一化标准差！对于 StandardScaler，sigma_real = sigma_scaled * scale_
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
                
                # ★ 每折内部独立 fit scaler！
                scaler_x_cv = StandardScaler()
                scaler_y_cv = StandardScaler()
                
                X_tr_s = scaler_x_cv.fit_transform(X_tr)
                X_te_s = scaler_x_cv.transform(X_te)
                y_tr_s = scaler_y_cv.fit_transform(y_tr.reshape(-1, 1)).ravel()
                
                # ★ 克隆模型重新训练
                gp_cv = clone(self.models[name])
                gp_cv.fit(X_tr_s, y_tr_s)
                
                # 预测
                y_pred_s = gp_cv.predict(X_te_s)
                # ★ 反归一化到真实物理量级
                y_pred_real = scaler_y_cv.inverse_transform(y_pred_s.reshape(-1, 1)).ravel()
                
                # 计算指标（在真实物理空间）
                ss_res = np.sum((y_te - y_pred_real) ** 2)
                ss_tot = np.sum((y_te - np.mean(y_te)) ** 2)
                r2 = 1 - ss_res / (ss_tot + 1e-10)
                rmse = np.sqrt(np.mean((y_te - y_pred_real) ** 2))
                mae = np.mean(np.abs(y_te - y_pred_real))
                
                r2_list.append(r2)
                rmse_list.append(rmse)
                mae_list.append(mae)
            
                logger.info(f"[CV] {name}: R²={np.mean(r2_list):.4f}±{np.std(r2_list):.4f}, "
                     f"RMSE={np.mean(rmse_list):.2f}, MAE={np.mean(mae_list):.2f}")
    # ===================== 诊断图 =====================
    def plot_diagnostics(self, X, y, iteration=None):
        if isinstance(X, pd.DataFrame):
            X_arr = X.values
        else:
            X_arr = X
        X_scaled = self.scaler_X.transform(X_arr)
        for i, name in enumerate(self.target_names):
            y_true = y.iloc[:, i].values if isinstance(y, pd.DataFrame) else y[:, i]
            y_pred_scaled, y_std = self.models[name].predict(X_scaled, return_std=True)
            # 使用独立 scaler 反标准化
            y_pred = self.scaler_y_dict[name].inverse_transform(y_pred_scaled.reshape(-1, 1)).ravel()
            residuals = y_true - y_pred
            suffix = f"_iter{iteration}" if iteration is not None else ""

            # 1) 预测 vs 真实
            fig_pred, ax_pred = plt.subplots(figsize=(6, 5))
            ax_pred.scatter(y_true, y_pred, alpha=0.7, edgecolors='k', label='预测值')
            ax_pred.plot([y_true.min(), y_true.max()], [y_true.min(), y_true.max()], 'r--', label='理想线')
            ax_pred.set_xlabel('真实值')
            ax_pred.set_ylabel('预测值')
            # ax_pred.set_title(f'{name} - 预测值与真实值对比')
            ax_pred.legend()
            self._save_fig(fig_pred, f"{name}_pred_vs_true{suffix}")
            plt.close(fig_pred)

            # 2) 残差图
            fig_res, ax_res = plt.subplots(figsize=(6, 5))
            ax_res.scatter(y_pred, residuals, alpha=0.7, edgecolors='k')
            ax_res.axhline(y=0, color='r', linestyle='--')
            ax_res.set_xlabel('预测值')
            ax_res.set_ylabel('残差')
            # ax_res.set_title(f'{name} - 残差图')
            self._save_fig(fig_res, f"{name}_residuals{suffix}")
            plt.close(fig_res)

            # 3) 误差分布直方图
            fig_hist, ax_hist = plt.subplots(figsize=(6, 5))
            ax_hist.hist(residuals, bins=20, edgecolor='k', alpha=0.7)
            ax_hist.set_xlabel('预测误差')
            ax_hist.set_ylabel('频数')
            # ax_hist.set_title(f'{name} - 误差分布')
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
            lengths = self.models[name].kernel_.get_params()['k2__length_scale']

            if np.isscalar(lengths):
                lengths = np.full(n_vars, lengths)
            imp = 1.0 / (lengths + 1e-12)
            importance[name] = imp / imp.sum()

        for i, name in enumerate(self.target_names):
            imp = importance[name]
            fig_bar, ax_bar = plt.subplots(figsize=(8, 5))
            idx_sorted = np.argsort(imp)[::-1]
            ax_bar.bar(range(n_vars), imp[idx_sorted], edgecolor='k', alpha=0.7)
            ax_bar.set_xticks(range(n_vars))
            ax_bar.set_xticklabels(np.array(var_names)[idx_sorted], rotation=45, ha='right')
            ax_bar.set_ylabel('敏感性 (1/长度尺度)')
            # ax_bar.set_title(f'{name} - 变量敏感性')
            plt.tight_layout()
            suffix = f"_iter{iteration}" if iteration is not None else ""
            self._save_fig(fig_bar, f"{name}_sensitivity{suffix}")
            plt.close(fig_bar)

            top_idx = np.argsort(imp)[-top_k:][::-1]
            fig_me, axes_me = plt.subplots(1, len(top_idx), figsize=(5*len(top_idx), 4))
            if len(top_idx) == 1:
                axes_me = [axes_me]
            for j, var_i in enumerate(top_idx):
                X_test = np.tile(X_arr.mean(axis=0), (100, 1))
                grid = np.linspace(X_arr[:, var_i].min(), X_arr[:, var_i].max(), 100)
                X_test[:, var_i] = grid
                pred_y, _ = self.models[name].predict(self.scaler_X.transform(X_test), return_std=True)
                # 使用独立 scaler 反标准化
                y_plot = self.scaler_y_dict[name].inverse_transform(pred_y.reshape(-1, 1)).ravel()
                axes_me[j].plot(grid, y_plot, 'b-')
                # 如果你没有把单位传进类里，可以直接从 feature_name 推断，或者在这里硬编码一次
                # 假设你可以拿到单位：
                unit = DESIGN_VARS.get(var_names[var_i], ("", ""))[1] # 获取单位
                axes_me[j].set_xlabel(f"{var_names[var_i]} ({unit})")
                axes_me[j].set_ylabel(name)
                # axes_me[j].set_title(f'{var_names[var_i]}的主效应')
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

        for i, name in enumerate(self.target_names):
            lengths = self.models[name].kernel_.get_params()['k2__length_scale']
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
            # 反标准化预测值
            pred_real = self.scaler_y_dict[name].inverse_transform(pred.reshape(-1, 1)).ravel().reshape(g1.shape)
            # 不确定性缩放
            sigma_real = self.scaler_y_dict[name].scale_[0] * sigma.reshape(g1.shape)

            y_true = y.iloc[:, i].values if isinstance(y, pd.DataFrame) else y[:, i]
            suffix = f"_iter{iteration}" if iteration is not None else ""

            # 1) 预测等高线
            fig1, ax1 = plt.subplots(figsize=(8, 6))
            sc = ax1.scatter(X_arr[:, v1], X_arr[:, v2], c=y_true, cmap='viridis', edgecolors='k', label='数据点')
            plt.colorbar(sc, ax=ax1, label=name)
            cont = ax1.contour(g1, g2, pred_real, levels=10, colors='red', linewidths=1.5)
            ax1.clabel(cont, inline=True, fontsize=18)
            ax1.set_xlabel(var_names[v1])
            ax1.set_ylabel(var_names[v2])
            # ax1.set_title(f'{name} - Kriging预测等高线')
            ax1.legend()
            self._save_fig(fig1, f"{name}_2d_pred_contour{suffix}")
            plt.close(fig1)

            # 2) 不确定性热力图
            fig2, ax2 = plt.subplots(figsize=(8, 6))
            im = ax2.contourf(g1, g2, sigma_real, cmap='hot', levels=15)
            plt.colorbar(im, ax=ax2, label='预测不确定性 (σ)')
            ax2.scatter(X_arr[:, v1], X_arr[:, v2], c='white', edgecolors='k', s=10)
            ax2.set_xlabel(var_names[v1])
            ax2.set_ylabel(var_names[v2])
            # ax2.set_title(f'{name} - 预测不确定性')
            self._save_fig(fig2, f"{name}_2d_uncertainty{suffix}")
            plt.close(fig2)

            # 3) 绝对误差散点图
            y_pred_train = self.models[name].predict(self.scaler_X.transform(X_arr), return_std=False)
            # 使用独立 scaler 反标准化
            y_pred_train = self.scaler_y_dict[name].inverse_transform(y_pred_train.reshape(-1, 1)).ravel()
            abs_err = np.abs(y_true - y_pred_train)
            fig3, ax3 = plt.subplots(figsize=(8, 6))
            sp = ax3.scatter(X_arr[:, v1], X_arr[:, v2], c=abs_err, cmap='Reds', edgecolors='k')
            plt.colorbar(sp, ax=ax3, label='绝对误差')
            ax3.set_xlabel(var_names[v1])
            ax3.set_ylabel(var_names[v2])
            # ax3.set_title(f'{name} - 训练集绝对误差')
            self._save_fig(fig3, f"{name}_2d_abs_error{suffix}")
            plt.close(fig3)

            # 4) 3D 响应曲面
            fig4 = plt.figure(figsize=(10, 7))
            ax4 = fig4.add_subplot(111, projection='3d')
            ax4.scatter(X_arr[:, v1], X_arr[:, v2], y_true, c='blue', marker='o', label='真实数据')
            surf = ax4.plot_surface(g1, g2, pred_real, cmap='viridis', alpha=0.6, label='Kriging代理')
            # ... 设置坐标轴 ...
            # 添加图例（需配合 proxy artist 解决 3D surface 图例不显示的问题）
            from matplotlib.patches import Patch
            legend_elements = [Patch(facecolor='blue', label='真实数据'),
                            Patch(facecolor='green', label='Kriging代理')]
            ax4.legend(handles=legend_elements, loc='upper right')
            ax4.set_xlabel(var_names[v1])
            ax4.set_ylabel(var_names[v2])
            ax4.set_zlabel(name)
            # ax4.set_title(f'{name} - 3D响应曲面')
            fig4.colorbar(surf, ax=ax4, shrink=0.5, aspect=10)
            self._save_fig(fig4, f"{name}_3d_surface{suffix}")
            plt.close(fig4)

    # ===================== 保存函数 =====================
    def _save_fig(self, fig, base_name):
        for fmt in self.formats:
            path = os.path.join(self.save_dir, f"{base_name}.{fmt}")
            if fmt == 'pdf':
                fig.savefig(path, bbox_inches='tight', transparent=True)
            else:
                fig.savefig(path, dpi=self.dpi, bbox_inches='tight', transparent=True)