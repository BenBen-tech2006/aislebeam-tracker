"""Hình mẫu cho design system (dữ liệu GIẢ LẬP, chỉ để xem màu và bố cục).
Chạy từ gốc repo: python3 design/examples/demo_fig.py  -> design/examples/demo_fig.png/.svg"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import ab_style as ab

ab.apply()
x = np.linspace(0, 60, 121); y = np.linspace(0, 40, 81); X, Y = np.meshgrid(x, y)
z = 30 - 0.5 * np.hypot(X - 30, Y - 5) + 5 * np.sin(X / 4)
fig, axs = plt.subplots(1, 3, figsize=(10, 2.9), gridspec_kw=dict(width_ratios=[1.25, 1, 1]))
im = axs[0].imshow(z, cmap="ab_seq", extent=[0, 60, 0, 40], origin="lower", vmin=-10, vmax=40)
ab.threshold(axs[0], z, 10, extent=[0, 60, 0, 40])
axs[0].set_title("Bản đồ SINR (giả lập): ab_seq + đường 10 dB"); axs[0].grid(False)
fig.colorbar(im, ax=axs[0], shrink=.8, label="SINR (dB)")
for k, l, mu in (("aislebeam", "AisleBeam ×3", 18), ("smallcell3", "Small cell ×3", 6), ("smallcell4", "Small cell ×4", 9)):
    d = np.sort(np.random.default_rng(len(k)).normal(mu, 8, 400))
    axs[1].plot(d, np.linspace(0, 1, 400), color=ab.SCHEME[k], label=l)
axs[1].axvline(10, color=ab.INK, ls=":", lw=.8)
axs[1].set_title("CDF theo phương án (giả lập)"); axs[1].legend(); axs[1].set_xlabel("SINR (dB)")
ang = [-67.1, -41.1, -23.2, -7.6, 7.6, 23.2, 41.1, 67.1]; th = np.linspace(-90, 90, 361)
for i, a in enumerate(ang):
    g = 20 * np.log10(np.abs(np.sinc(8 * 0.5 * (np.sin(np.radians(th)) - np.sin(np.radians(a))))) + 1e-3)
    axs[2].plot(th, np.maximum(g, -30), color=ab.BEAM[i], lw=1.2)
axs[2].set_title("AF lý tưởng 8 beam, màu theo beam_idx"); axs[2].set_xlabel("θ (°)"); axs[2].set_ylabel("dB")
fig.tight_layout()
ab.save(fig, "demo_fig", Path(__file__).resolve().parent)
