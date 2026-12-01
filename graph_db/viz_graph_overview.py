# -*- coding: utf-8 -*-
"""图库概览：左＝图模型（节点表/关系表 + 记录数），右＝ρ≈0.20 下 13 个构型的同密度刚度邻近网络。"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Arc
import kuzu

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figs", "graph_overview.png")
conn = kuzu.Connection(kuzu.Database(os.path.join(HERE, "tpms_graph.kuzu")))


def cnt(label):
    return int(conn.execute(f"MATCH (n:{label}) RETURN count(*) AS n").get_as_df().iloc[0, 0])


def ecnt(rel):
    return int(conn.execute(f"MATCH ()-[e:{rel}]->() RETURN count(*) AS n").get_as_df().iloc[0, 0])


counts = {k: cnt(k) for k in ["Structure", "Specimen", "Tensor", "Family", "SymmetryClass", "Source"]}
rels = {k: ecnt(k) for k in ["INSTANCE_OF", "HAS_TENSOR", "BELONGS_TO", "HAS_SYMMETRY",
                            "DATA_FROM", "VALIDATES", "MATCHED_AT_RHO", "SIMILAR_TO"]}

nodes = conn.execute("""
MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor)
WHERE s.variant='surf' AND abs(s.rho-0.2)<0.02
RETURN s.structure_id AS name, t.En AS En, t.zener AS zener, t.aniso_ratio AS ar
""").get_as_df()

pairs = conn.execute("""
MATCH (a:Specimen)-[e:MATCHED_AT_RHO]->(b:Specimen)
WHERE abs(a.rho-0.2)<0.02 AND abs(b.rho-0.2)<0.02 AND a.structure_id < b.structure_id
RETURN a.structure_id AS u, b.structure_id AS v, count(*) AS n, avg(e.delta) AS d
""").get_as_df()

fig = plt.figure(figsize=(19, 9.4), dpi=120)
fig.patch.set_facecolor("white")

# ---------------- 左：图模型 ----------------
ax = fig.add_axes([0.015, 0.02, 0.44, 0.92]); ax.axis("off")
ax.set_xlim(0, 100); ax.set_ylim(0, 100)
ax.set_title("A. Graph schema — what is inside the database", fontsize=15, loc="left", pad=12)

BOX = dict(boxstyle="round,pad=0.5,rounding_size=0.9", linewidth=1.4)
layout = {
    "Structure":     (52, 80, "#cfe3f7"),
    "Specimen":      (52, 50, "#dcefe3"),
    "Tensor":        (52, 19, "#fbe3d6"),
    "Family":        (13, 80, "#efe7f7"),
    "Source":        (13, 50, "#efe7f7"),
    "SymmetryClass": (13, 19, "#efe7f7"),
}
for name, (x, y, c) in layout.items():
    ax.text(x, y, f"{name}\n{counts[name]}", ha="center", va="center", fontsize=12.5,
            fontweight="bold", bbox=dict(facecolor=c, edgecolor="#3b4a5a", **BOX), zorder=3)


def arrow(p1, p2, label, color="#3b4a5a", lx=0, ly=0, ha="center", rad=0.0):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=14, linewidth=1.5,
                                 color=color, zorder=2, connectionstyle=f"arc3,rad={rad}",
                                 shrinkA=2, shrinkB=2))
    mx, my = (p1[0] + p2[0]) / 2 + lx, (p1[1] + p2[1]) / 2 + ly
    ax.text(mx, my, label, ha=ha, va="center", fontsize=9.6, color=color, zorder=4,
            bbox=dict(facecolor="white", edgecolor="none", alpha=0.9, pad=1.2))


arrow((52, 74.5), (52, 56), f"INSTANCE_OF  {rels['INSTANCE_OF']}")
arrow((52, 44.5), (52, 25.5), f"HAS_TENSOR  {rels['HAS_TENSOR']}")
arrow((43, 80), (22.5, 80), f"BELONGS_TO  {rels['BELONGS_TO']}", color="#6c4fa0", ly=3)
arrow((43, 50), (22.5, 50), f"DATA_FROM  {rels['DATA_FROM']}", color="#6c4fa0", ly=3)
ax.text(52, 33.5, "evidence: simulation / literature / experiment / analytical — four chains kept apart",
        ha="center", va="center", fontsize=9.0, color="#8a1c1c", zorder=4,
        bbox=dict(facecolor="#fff3f3", edgecolor="#d99", alpha=0.95, pad=2))
arrow((43, 45), (21, 23), f"HAS_SYMMETRY  {rels['HAS_SYMMETRY']}", color="#6c4fa0", rad=0.16, lx=-1, ly=5)

# 同层自反关系：Specimen 右侧两个小环
ax.add_patch(Arc((66, 57), 22, 15, theta1=-100, theta2=100, color="#c07a2c", lw=1.6, zorder=2))
ax.add_patch(FancyArrowPatch((66, 62), (65, 53), arrowstyle="-|>", mutation_scale=12, lw=1.4,
                             color="#c07a2c", zorder=2))
ax.text(73.5, 59.5, f"MATCHED_AT_RHO\n{rels['MATCHED_AT_RHO']}", fontsize=9.6, color="#8a5210",
        ha="center", va="center", zorder=4,
        bbox=dict(facecolor="white", edgecolor="none", alpha=0.9, pad=1.2))

ax.add_patch(Arc((66, 43), 22, 15, theta1=80, theta2=280, color="#8a5210", lw=1.6, zorder=2))
ax.add_patch(FancyArrowPatch((66, 38), (65, 47), arrowstyle="-|>", mutation_scale=12, lw=1.4,
                             color="#8a5210", zorder=2))
ax.text(73.5, 40.5, f"SIMILAR_TO\n{rels['SIMILAR_TO']}", fontsize=9.6, color="#8a5210",
        ha="center", va="center", zorder=4,
        bbox=dict(facecolor="white", edgecolor="none", alpha=0.9, pad=1.2))

props = [
    "Structure: id · kb_id · name · zh_name · family · equation · n_specimen",
    "Specimen: id · structure_id · variant · rho · rho_knot · level_set · symmetry · source · evidence · measured",
    "Tensor: evidence · C11n C12n C44n C13n C33n (C/Es) · En · nu · zener · En_max · En_min · aniso_ratio · E_hill",
]
for i, p in enumerate(props):
    ax.text(2, 8.5 - i * 3.0, p, fontsize=8.4, color="#4a4a4a", family="monospace")

# ---------------- 右：ρ=0.20 实际网络 ----------------
ax2 = fig.add_axes([0.495, 0.03, 0.50, 0.91]); ax2.axis("off")
ax2.set_xlim(-3.05, 3.05); ax2.set_ylim(-2.55, 2.45)
ax2.set_aspect("equal")
ax2.set_title(f"B. The real graph at ρ≈0.20 (sheet): {len(nodes)} structures linked by stiffness closeness",
              fontsize=15, loc="left", pad=12)

SHORT = {"Schwarz Primitive": "P", "Schwarz Diamond": "D", "Schoen IWP": "IWP"}
En = dict(zip(nodes["name"], nodes["En"]))
Az = dict(zip(nodes["name"], nodes["zener"]))
names = sorted(En, key=lambda s: En[s], reverse=True)
n = len(names)
ang = np.deg2rad(np.linspace(90, 90 - 360, n, endpoint=False))
R = 1.42
pos = {nm: (R * np.cos(a), R * np.sin(a)) for nm, a in zip(names, ang)}

dmax = max(pairs["d"].max(), 1e-9)
for _, r in pairs.iterrows():
    if r["u"] not in pos or r["v"] not in pos:
        continue
    w = 1.0 - float(r["d"]) / (dmax * 1.12)
    if w < 0.42:
        continue
    ax2.plot([pos[r["u"]][0], pos[r["v"]][0]], [pos[r["u"]][1], pos[r["v"]][1]],
             color="#c07a2c", alpha=0.18 + 0.5 * w, lw=0.7 + 3.2 * w, zorder=1,
             solid_capstyle="round")

cmap = plt.get_cmap("jet")
eny = np.array([En[nm] for nm in names])
lo, hi = eny.min(), eny.max()
for i, (nm, a) in enumerate(zip(names, ang)):
    x, y = pos[nm]
    ax2.scatter([x], [y], s=800, c=[cmap((En[nm] - lo) / (hi - lo + 1e-9))],
                edgecolors="#2b2b2b", linewidths=1.2, zorder=3)
    ax2.text(x, y, SHORT.get(nm, nm), ha="center", va="center", fontsize=9.0,
             fontweight="bold", color="white", zorder=4)
    lr = 1.90 if i % 2 == 0 else 2.35
    lx, ly = lr * np.cos(a), lr * np.sin(a)
    ha = "left" if np.cos(a) > 0.25 else ("right" if np.cos(a) < -0.25 else "center")
    ax2.text(lx, ly, f"{SHORT.get(nm, nm)}   E/Es {En[nm]:.3f}   A {Az[nm]:.2f}",
             ha=ha, va="center", fontsize=9.0, color="#333", zorder=4)

fig.text(0.745, 0.015, "node color = E/Es (red = stiff, blue = soft) · edge width = stiffness closeness at same ρ\n"
         "A = Zener ratio (A≈1 → isotropic);  P/D/IWP = Schwarz Primitive / Schwarz Diamond / Schoen IWP",
         ha="center", va="bottom", fontsize=9.4, color="#444")

fig.savefig(OUT, bbox_inches="tight", facecolor="white")
print("saved", OUT)
print(counts, rels)
