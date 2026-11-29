# -*- coding: utf-8 -*-
"""实验层分析：实测模量 vs 两家仿真预测。

产出
----
data/exp_vs_sim.csv   —— 每个实测点与 ①同文 FE ②Penn 拟合 ③文献拟合 的对比
figs/experiment_layer.png —— A 三来源总览（ρ vs E/Es）；B 实测-预测 parity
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
os.makedirs(FIG, exist_ok=True)

sp = pd.read_csv(os.path.join(G, "nodes_specimen.csv"))
te = pd.read_csv(os.path.join(G, "nodes_tensor.csv"))
df = sp.merge(te, left_on="id", right_on="specimen_id", suffixes=("_s", "_t"))
for col in ("evidence", "symmetry", "quality"):
    if col + "_s" in df:
        df[col] = df[col + "_s"]

PENN = df[(df.source == "SRC_PENNSTATE") & (df.variant == "surf")]
LIT = df[df.source == "SRC_BIOE2023"]
EXP = df[(df.source == "SRC_BIOE2022TI") & (df.evidence == "experiment")]
FEE = df[(df.source == "SRC_BIOE2022TI") & (df.evidence == "simulation")]


def fit(sub, structure):
    s = sub[sub.structure_id == structure].dropna(subset=["rho", "En"])
    # 只用单胞=1、未标异常的点，避免把 RVE 收敛数据混进拟合
    s = s[(s.n_cells == 1) & (s.quality == "ok")]
    if len(s) < 3:
        return None
    p = np.polyfit(np.log(s.rho), np.log(s.En), 1)
    return float(np.exp(p[1])), float(p[0]), len(s)


fits = {}
for st in ("Gyroid", "D"):
    f = fit(PENN, st)
    fits[st] = f
    if f:
        print(f"Penn {st}: E/Es = {f[0]:.4f} rho^{f[1]:.3f}  (n={f[2]})")

# 文献拟合（Table 3 中 periodic、1 cell 的点）
for st in ("Gyroid", "D", "P"):
    s = LIT[(LIT.structure_id == st) & (LIT.n_cells == 1)]
    s = s[s.bc.astype(str).str.contains("periodic", na=False)]
    s = s.dropna(subset=["rho", "En"])
    if len(s) >= 3:
        p = np.polyfit(np.log(s.rho), np.log(s.Env if "Env" in s else s.En), 1)
        print(f"Lit  {st}: E/Es = {np.exp(p[1]):.4f} rho^{p[0]:.3f}  (n={len(s)})")

rows = []
for _, r in EXP.iterrows():
    same = FEE[(FEE.structure_id == r.structure_id) &
               (np.abs(FEE.rho - r.rho) < 1e-6)]
    if same.empty:
        continue
    e_fe = float(same.iloc[0].En)
    rec = dict(structure=r.structure_id, rho=round(r.rho, 4), En_exp=round(r.En, 4),
               En_ownFE=round(e_fe, 4), err_ownFE_pct=round((r.En / e_fe - 1) * 100, 1))
    f = fits.get(r.structure_id)
    if f:
        pred = f[0] * r.rho ** f[1]
        rec.update(En_pennfit=round(float(pred), 4),
                   err_pennfit_pct=round((r.En / pred - 1) * 100, 1))
    rows.append(rec)
cmp = pd.DataFrame(rows)
cmp.to_csv(os.path.join(HERE, "data", "exp_vs_sim.csv"), index=False, encoding="utf-8")
print(cmp.to_string(index=False))

fig, ax = plt.subplots(1, 2, figsize=(12.4, 5.2))

ax0 = ax[0]
ax0.scatter(PENN.rho, PENN.En, s=18, c="#b9c2cc", label="Penn 仿真（13 构型·surf）", zorder=1)
ax0.scatter(LIT.rho, LIT.En, s=34, marker="s", c="#4f86c6",
            label="Bioengineering 2023 仿真", zorder=2, alpha=.85)
for st, c, mk in (("Gyroid", "#e08a1e", "o"), ("D", "#2f9e6f", "^")):
    e = EXP[EXP.structure_id == st]
    ax0.scatter(e.rho, e.En, s=95, marker=mk, c=c, edgecolor="k", lw=.6,
                label=f"{st} 实测（Ti6Al4V）", zorder=4)
rr = np.linspace(0.09, 0.55, 100)
for st, c in (("Gyroid", "#e08a1e"), ("D", "#2f9e6f")):
    f = fits.get(st)
    if f:
        ax0.plot(rr, f[0] * rr ** f[1], "--", c=c, lw=1.4,
                 label=f"Penn 拟合 {st}: {f[0]:.3f}$\\rho^{{{f[1]:.2f}}}$")
ax0.set_xlabel("相对密度 ρ（几何体积分数）")
ax0.set_ylabel("归一化杨氏模量 E/Es")
ax0.set_title("A. 三个来源的 ρ–刚度关系：曲线上是仿真，点是实测")
ax0.set_xlim(0.08, 0.56)
ax0.set_ylim(0, 0.42)
ax0.grid(alpha=.25)
ax0.legend(fontsize=8.2, loc="upper left")

ax1 = ax[1]
lim = (0.12, 0.34)
ax1.plot(lim, lim, "k-", lw=1, label="1:1")
ax1.axhspan(0, 0, alpha=0)
for st, c, mk in (("Gyroid", "#e08a1e", "o"), ("D", "#2f9e6f", "^")):
    e = cmp[cmp.structure == st]
    if e.empty:
        continue
    ax1.scatter(e.En_ownFE, e.En_exp, s=80, marker=mk, c=c, edgecolor="k", lw=.6,
                label=f"{st}：vs 同文 FE")
    ax1.scatter(e.En_pennfit, e.En_exp, s=80, marker=mk, c="none", edgecolor=c,
                lw=1.6, label=f"{st}：vs Penn 拟合")
    for _, r in e.iterrows():
        ax1.annotate(f"{r.rho:.2f}", (r.En_exp, r.En_exp),
                     textcoords="offset points", xytext=(6, 3), fontsize=7, color=c)
ax1.set_xlim(lim)
ax1.set_ylim(lim)
ax1.set_xlabel("仿真预测 E/Es")
ax1.set_ylabel("实测 E/Es")
ax1.set_title("B. 实测 vs 仿真（实心=同几何 FE，空心=Penn 拟合）")
ax1.grid(alpha=.25)
ax1.legend(fontsize=8, loc="upper left")

fig.tight_layout()
out = os.path.join(FIG, "experiment_layer.png")
fig.savefig(out, dpi=185)
print("saved", out)

for st in ("Gyroid", "D"):
    e = cmp[cmp.structure == st]
    if not e.empty:
        print(f"  {st}: 同文FE 平均偏差 {e.err_ownFE_pct.abs().mean():.1f}% ; "
              f"Penn 拟合 平均偏差 {e.err_pennfit_pct.abs().mean():.1f}% ; "
              f"系统偏差 {e.err_pennfit_pct.mean():+.1f}%")
