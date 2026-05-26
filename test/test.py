
# test_font.py —— 直接在 Windows 上跑
import matplotlib
print(f"版本: {matplotlib.__version__}")

import os
import warnings
from matplotlib import font_manager

# ============================================================
# 1. 删缓存 + 注册字体
# ============================================================
cache_dir = matplotlib.get_cachedir()
for f in os.listdir(cache_dir):
    if 'fontlist' in f.lower():
        os.remove(os.path.join(cache_dir, f))
        print(f"已删除: {f}")

simsun_path = r"C:\Windows\Fonts\simsun.ttc"
times_path  = r"C:\Windows\Fonts\times.ttf"

if os.path.exists(simsun_path):
    font_manager.fontManager.addfont(simsun_path)
if os.path.exists(times_path):
    font_manager.fontManager.addfont(times_path)

simsun_name = font_manager.FontProperties(fname=simsun_path).get_name()
times_name  = font_manager.FontProperties(fname=times_path).get_name()
print(f"宋体: '{simsun_name}'  Times: '{times_name}'")

# ============================================================
# 2. 关键：font.family 直接写字体列表，不走 serif 中转
# ============================================================
warnings.filterwarnings('ignore', message='.*Glyph.*missing from font.*')

import matplotlib.pyplot as plt
import numpy as np

plt.rcParams.update({
    # ---- 字体（核心修改）----
    'font.family': ['Times New Roman', 'SimSun'],   # 直接写列表，不走 serif 中转！
    'axes.unicode_minus': False,
    'mathtext.fontset': 'stix',

    # ---- 字号 ----
    'font.size': 9.0,
    'axes.labelsize': 10.5,
    'xtick.labelsize': 9.0,
    'ytick.labelsize': 9.0,
    'legend.fontsize': 9.0,

    # ---- 线宽 ----
    'axes.linewidth': 0.75,
    'xtick.major.width': 0.75,
    'ytick.major.width': 0.75,
})

# ============================================================
# 3. 画测试图
# ============================================================
fig, ax = plt.subplots(figsize=(7/2.54, 5/2.54))

x = np.linspace(0, 10, 100)
ax.plot(x, np.sin(x), '-',  label='质量/kg')
ax.plot(x, np.cos(x), '--', label='变形/mm')
ax.plot(x, x**2/100, ':',  label='应力/MPa')

ax.set_xlabel('迭代次数')
ax.set_ylabel('响应值')
ax.legend()
ax.grid(True, alpha=0.3)

os.makedirs('./plots', exist_ok=True)
plt.savefig('./plots/test_font.png', dpi=300, bbox_inches='tight')
print("已保存: ./plots/test_font.png")

# ============================================================
# 4. 验证实际渲染字体
# ============================================================
from matplotlib.backend_bases import RendererAgg
fig2, ax2 = plt.subplots()
t = ax2.text(0.5, 0.5, '质量测试')
fig2.canvas.draw()
renderer = fig2.canvas.get_renderer()
font_used = t.get_fontname()
print(f"中文实际渲染字体: '{font_used}'")
plt.close('all')

