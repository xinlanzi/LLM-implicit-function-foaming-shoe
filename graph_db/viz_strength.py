# -*- coding: utf-8 -*-
"""强度维可视化：σ*/σs–ρ 与 刚度-强度耦合。

产出 figs/strength_layer.png
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

HERE = os.path.dirname(os.path.abspath(__file__))
G = os.path.join(HERE, "data", "graph")
FIG = os.path.join(HERE, "figs")

sp = pd.read_csv(os.path.join(G, "nodes_specimen.csv"))
te = pd.read_csv(os.path.join(G, "nodes_tensor.csv"))
df = sp.merge(te, left_on="id", right_on="specimen_id", suffixes=("_s", "_t"))
for c in ("evidence", "symmetry", "quality"):
    if c + "_s" in df:
        df[c] = df[c + "_s"]

EXP = df[(df.source == "SRC_BIOE2022TI") & (df.evidence == "experiment")]
FEE = df[(df.source == "SRC_BIOE2022TI") & (df.evidence == "simulation")]

COL = {"Gyroid": "#e08a1e", "D": "#2f9e6f"}
MK = {"Gyroid": "o", "D": "^"}

fig, ax = plt.subplots(1, 2, figsize=(12.4, 5.1))

# A: 强度
ax0 = ax[0]
rr = np.linspace(0.28, 0.50, 80)
ax0.plot(rr, 0.3 * rr ** 1.5, ":", c="#888", lw=1.6, label="Gibson–Ashby 经典 σ*/σs=0.3ρ$^{1.5}$")
ax0.plot(rr, 0.536 * rr ** 1.45, "-", c=COL["Gyroid"], lw=1.6, alpha=.9,
         label="Ti 实测拟合 Gyroid：0.536ρ$^{1.45}$")
ax0.plot(rr, 0.419 * rr ** 1.14, "-", c=COL["D"], lw=1.6, alpha=.9,
         label="Ti 实测拟合 D：0.419ρ$^{1.14}$")
for st in ("Gyroid", "D"):
    e = EXP[EXP.structure_id == st]
    ax0.scatter(e.rho, e.sigma_norm, s=110, marker=MK[st], c=COL[st], edgecolor="k", lw=.6,
                zorder=4, label=f"{st} 实测屈服")
    f = FEE[FEE.structure_id == st]
    ax0.scatter(f.rho, f.sigma_norm, s=60, marker=MK[st], facecolor="none",
                edgecolor=COL[st], lw=1.5, zorder=3, label=f"{st} 同文 FE")
ax0.set_xlabel("相对密度 ρ")
ax0.set_ylabel("归一化屈服强度 σ*/σs")
ax0.set_title("A. 强度维：实心=实测，空心=同文 FE，线=GA 拟合")
ax0.set_xlim(0.28, 0.50)
ax0.set_ylim(0.06, 0.24)
ax0.grid(alpha=.25)
ax0.legend(fontsize=8, loc="upper left")

# B: 刚度-强度耦合
ax1 = ax[1]
for st in ("Gyroid", "D"):
    e = EXP[EXP.structure_id == st]
    ax1.scatter(e.En, e.sigma_norm, s=110, marker=MK[st], c=COL[st], edgecolor="k", lw=.6,
                label=f"{st} 实测")
    for _, r in e.iterrows():
        ax1.annotate(f"ρ={r.rho:.2f}", (r.En, r.sigma_norm), textcoords="offset points",
                     xytext=(7, -3), fontsize=7.5, color=COL[st])
base = np.linspace(0.14, 0.30, 60)
ax1.plot(base, 0.3 * base ** 1.5 / 1.0 ** 2 * 1, ":", c="#888", lw=1.4,
         label="若完全服从经典 GA（σ/σs ∝ (E/Es)$^{0.75}$）")
ax1.set_xlabel("归一化刚度 E/Es")
ax1.set_ylabel("归一化屈服强度 σ*/σs")
ax1.set_title("B. 刚度–强度耦合：同一张图上比「硬」和「强」")
ax1.set_xlim(0.14, 0.31)
ax1.set_ylim(0.08, 0.22)
ax1.grid(alpha=.25)
ax1.legend(fontsize=8, loc="upper left")

fig.tight_layout()
out = os.path.join(FIG, "strength_layer.png")
fig.savefig(out, dpi=185)
print("saved", out)

for st in ("Gyroid", "D"):
    e = EXP[EXP.structure_id == st]
    f = FEE[FEE.structure_id == st]
    m = e.merge(f, on=["structure_id", "rho"], suffixes=("_e", "_f"))
    print(f"{st}: 实测 σ 平均 {e.sigma_norm.mean():.4f} / FE {f.sigma_norm.mean():.4f} "
          f"→ FE 偏 {((f.sigma_norm.mean() / e.sigma_norm.mean() - 1) * 100):+.1f}%")
    print(f"   σ/σs 与 E/Es 比值（实测）：{(e.sigma_norm / e.En).mean():.3f}；逐点 "
          + ", ".join(f"{x:.2f}" for x in (e.sigma_norm / e.En)))
