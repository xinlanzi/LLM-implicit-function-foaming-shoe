"""桁架层配图：E/Es–ρ 双对数图，把 n=1（拉伸主导）与 n=2（弯曲主导）画在同一张图上。

读数来源：data/graph/nodes_specimen.csv + nodes_tensor.csv（由 build_graph.py 生成）。
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "figs")
os.makedirs(FIG, exist_ok=True)

sp = pd.read_csv(os.path.join(HERE, "data", "graph", "nodes_specimen.csv"))
tn = pd.read_csv(os.path.join(HERE, "data", "graph", "nodes_tensor.csv"))
df = sp.merge(tn.drop(columns=["evidence", "symmetry"]), left_on="id", right_on="specimen_id")

rho = np.linspace(0.08, 0.55, 200)

fig, ax = plt.subplots(1, 2, figsize=(13.5, 5.6), gridspec_kw={"width_ratios": [1.25, 1]})

# ---------- A：E/Es–ρ ----------
a = ax[0]
tpms = df[(df.variant.isin(["surf", "endo", "exo"])) & df.En.notna()]
a.scatter(tpms.rho, tpms.En, s=10, c="#c8c8c8", alpha=.55, label=f"TPMS 曲面（仿真 {int((tpms.evidence=='simulation').sum())} / 文献 {int((tpms.evidence=='literature').sum())} / 实测 {int((tpms.evidence=='experiment').sum())}，共 {len(tpms)} 点）")

ana_o = df[(df.structure_id == "Octet-truss")]
ana_k = df[(df.structure_id == "Kelvin cell (open)")]
a.plot(ana_o.rho, ana_o.En, "o", ms=4, c="#1f6fb2", label="octet-truss 闭式解（解析）")
a.plot(ana_k.rho, ana_k.En, "s", ms=4, c="#2e8b57", label="Kelvin 开孔单胞（解析）")

a.plot(rho, rho / 9, "-", lw=2, c="#1f6fb2", alpha=.9, label="octet: E/Es=ρ/9  (n=1)")
a.plot(rho, 0.5949 * rho ** 2, "-", lw=2, c="#2e8b57", alpha=.9, label="Kelvin: E/Es=0.595ρ² (n=2)")
a.plot(rho, rho ** 2, "--", lw=1.4, c="#888888", label="Gibson–Ashby 经典开孔泡沫 ρ²")

exp = df[df.evidence == "experiment"]
exp = exp[exp.variant == "strut"]
a.errorbar(exp.rho, exp.En, yerr=[0.0302 * 0.057, 0.0462 * 0.132], fmt="D", ms=9, zorder=5, mec="black", mew=.6,
           c="#d1495b", capsize=3, label="打印实测（BCC/FCC，单胞）")
for _, r in exp.iterrows():
    a.annotate("BCC" if "BCC" in r.structure_id else "FCC",
               (r.rho, r.En), textcoords="offset points", xytext=(9, 6), fontsize=9, color="#d1495b", weight="bold")

a.set_xscale("log"); a.set_yscale("log")
a.axvline(0.187, ls=":", c="#555555", lw=1.2)
a.annotate("octet 与 Kelvin 交叉\nρ≈0.19", (0.187, 0.055), fontsize=8, color="#555555",
           ha="center", textcoords="offset points", xytext=(0, 6))
a.axvspan(0.30, 0.60, color="#f2c14e", alpha=.12)
a.annotate("闭式解（细杆假设）\n有效性边界 ρ≈0.30", (0.40, 0.004), fontsize=8, color="#96701a",
           ha="center")
a.annotate("打印单胞落在 ρ² 参考线之上：\n节点体积 + 单胞边界效应，不是拓扑本身的性能", (0.058, 0.30),
           fontsize=7.5, color="#d1495b", ha="left")
a.set_xlabel("相对密度 ρ"); a.set_ylabel("E / E$_s$")
a.set_title("A  拓扑决定指数：n=1 拉伸主导 vs n=2 弯曲主导", fontsize=11)
a.grid(alpha=.25, which="both")
a.legend(fontsize=8, loc="lower right")
a.set_xlim(0.055, 0.6)

# ---------- B：同一 ρ 下的各向异性 ----------
b = ax[1]
sub = df[(df.rho.between(0.19, 0.21)) & df.En.notna()]
sub = sub[(sub.variant == "strut") | (sub.quality == "ok") & (sub.variant == "surf")].copy()
sub = sub.drop_duplicates(subset=["structure_id", "variant"]).sort_values("En", ascending=False)
cols = ["#1f6fb2" if v == "strut" else "#b0b0b0" for v in sub.variant]
b.barh(range(len(sub)), sub.En, color=cols)
b.set_yticks(range(len(sub)))
b.set_yticklabels([f"{s} · {v}" for s, v in zip(sub.structure_id, sub.variant)], fontsize=7.5)
b.invert_yaxis()
b.set_xlabel("E / E$_s$（ρ≈0.20）")
b.set_title("B  同一 ρ=0.20 谁更硬：桁架（蓝）vs TPMS 薄壁（灰）", fontsize=11)
b.grid(axis="x", alpha=.25)
b.axvline(0.2 / 9, ls=":", c="#1f6fb2", lw=1)
b.annotate("octet 解析值 0.0222", (0.2 / 9, 0.2), textcoords="offset points",
           xytext=(6, 0), fontsize=8, color="#1f6fb2")

fig.suptitle("桁架/杆系层（v4）：octet+Kelvin 解析解，BCC/FCC 打印实测", fontsize=12.5)
fig.tight_layout(rect=[0, 0, 1, 0.95])
out = os.path.join(FIG, "truss_layer.png")
fig.savefig(out, dpi=190)
print(f"saved {out}")
