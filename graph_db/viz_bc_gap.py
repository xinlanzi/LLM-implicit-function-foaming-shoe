# -*- coding: utf-8 -*-
"""跨源差异图（v3，拿到两篇原文后重做）
A. Penn 趋势 vs 文献点（同为 sheet、同为 1 unit cell）
B. 边界条件效应（6 组同密度配对）
C. RVE 尺寸效应（1/2/3 单胞，Gyroid）
"""
import os

import numpy as np
import pandas as pd
import kuzu
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
conn = kuzu.Connection(kuzu.Database(os.path.join(HERE, "tpms_graph.kuzu")))
df = conn.execute("""
MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor)
RETURN s.structure_id AS st, s.variant AS v, s.rho AS rho, s.source AS src,
       s.bc AS bc, s.n_cells AS nc, s.quality AS q, t.En AS En
""").get_as_df()
for c in ("rho", "En", "nc"):
    df[c] = df[c].astype(float)
pen = df[(df.src == "SRC_PENNSTATE") & (df.q != "upstream_duplicate")]
lit = df[df.src == "SRC_BIOE2023"]
bcp = pd.read_csv(os.path.join(HERE, "data", "bc_effect_pairs.csv"))
rve = pd.read_csv(os.path.join(HERE, "data", "rve_effect.csv"))


def fit_power(rho, en):
    n, lna = np.polyfit(np.log(rho), np.log(en), 1)
    return float(np.exp(lna)), float(n)


fig, axs = plt.subplots(1, 3, figsize=(16.6, 5.4), gridspec_kw={"width_ratios": [1.4, 1.15, 0.95]})

# ---- A ----
ax = axs[0]
xs = np.linspace(0.10, 0.60, 200)
for st, col, tx, dy in (("P", "#1f77b4", 0.28, 0.028), ("Gyroid", "#ff7f0e", 0.17, 0.012)):
    g = pen[(pen.st == st) & (pen.v == "surf")]
    ax.scatter(g.rho, g.En, s=44, color=col, edgecolor="k", lw=0.4, alpha=0.85, zorder=3,
               label="Penn %s sheet" % st)
    gg = pen[(pen.st == st) & (pen.v == "surf") & (pen.q == "ok") & pen.rho.between(0.10, 0.50)]
    a, n = fit_power(gg.rho.values, gg.En.values)
    ax.plot(xs, a * xs ** n, color=col, lw=1.8, alpha=0.95, zorder=4)
    ax.annotate("%s: %.2f·rho^%.2f" % (st, a, n), (tx, a * tx ** n + dy),
                fontsize=8.5, color=col, weight="bold")
    l = lit[(lit.st == st) & (lit.nc == 1)]
    k = l[l.bc == "kinematic_uniform"]
    p = l[l.bc == "periodic"]
    ax.scatter(k.rho, k.En, marker="D", s=76, color=col, edgecolor="w", lw=1.0, zorder=6)
    ax.scatter(p.rho, p.En, marker="o", s=80, facecolor="none", edgecolor=col, lw=1.7, zorder=7)
ax.plot([], [], "D", mfc="#555", mec="w", ms=8, label="literature · kinematic uniform")
ax.plot([], [], "o", mfc="none", mec="#555", ms=8, label="literature · periodic")
ax.set_xlim(0.08, 0.62)
ax.set_ylim(0, 0.50)
ax.set_xlabel("relative density  rho")
ax.set_ylabel("E / E$_s$")
ax.set_title("A. Gyroid agrees; Primitive diverges in slope")
ax.legend(fontsize=7.2, loc="upper left", framealpha=0.93)
ax.grid(alpha=0.25, ls=":")
ax.text(0.30, 0.03, "line = Penn sheet trend   |   open circle = periodic BC",
        fontsize=7.2, color="0.35")

# ---- B ----
ax = axs[1]
lab = ["%s %.2f" % (r.structure, r.rho) for _, r in bcp.iterrows()]
x = np.arange(len(bcp))
w = 0.26
ax.bar(x - w, bcp.dE, w, color="#4c78a8", label="E/Es")
ax.bar(x, bcp.dC44, w, color="#f58518", label="C44/Es")
ax.bar(x + w, bcp.dZ, w, color="#54a24b", label="Zener")
ax.axhline(0, color="k", lw=0.8)
ax.set_xticks(x)
ax.set_xticklabels(lab, fontsize=7.6)
ax.set_ylabel("periodic minus kinematic-uniform  (%)")
ax.set_title("B. Boundary condition: E robust, C44 not")
ax.legend(fontsize=7.4, framealpha=0.93)
ax.grid(axis="y", alpha=0.25, ls=":")
ax.set_ylim(-5, 72)
ax.text(0.02, 0.96, "P: dE under 0.7% at every density", transform=ax.transAxes,
        fontsize=7.4, color="#1f5f8b", va="top")
ax.text(0.02, 0.88, "Gyroid: dE +5.7 / +8.6 / +36.5%", transform=ax.transAxes,
        fontsize=7.4, color="#b0451c", va="top")

# ---- C ----
ax = axs[2]
all_tl = sorted(rve.t_over_L.unique())
for tl in all_tl:
    sub = rve[rve.t_over_L == tl].sort_values("n_cells")
    c = plt.cm.viridis(0.15 + 0.7 * (tl - all_tl[0]) / (all_tl[-1] - all_tl[0]))
    ax.plot(sub.n_cells, sub.dE_vs_1cell, "-o", ms=7.5, lw=1.7, color=c,
            label="rho≈%.2f" % sub.rho.iloc[0])
    for _, r in sub.iterrows():
        if r.n_cells > 1:
            ax.annotate("+%.0f%%" % r.dE_vs_1cell, (r.n_cells, r.dE_vs_1cell + 1.4),
                        ha="center", fontsize=7.4, color=c)
ax.set_xticks([1, 2, 3])
ax.set_xlabel("number of unit cells per side")
ax.set_ylabel("E vs 1-cell RVE  (%)")
ax.set_title("C. Single-cell RVE too small at low rho")
ax.grid(alpha=0.25, ls=":")
ax.legend(fontsize=7.4, title="Gyroid, kinematic BC", title_fontsize=7.2, framealpha=0.93)

fig.suptitle("Cross-source gap after aligning parameterisation: boundary condition · RVE size · density mapping",
             fontsize=12, y=1.0)
fig.tight_layout()
out = os.path.join(HERE, "figs", "bc_gap.png")
fig.savefig(out, dpi=190, bbox_inches="tight")
print("saved:", out)
