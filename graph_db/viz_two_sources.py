# -*- coding: utf-8 -*-
"""双来源图库可视化：
A. 图模型与规模（2 个 Source 如何挂在同一套 Structure 上）
B. E/E_s — ρ 曲线：仿真点(Penn) 与 文献点(PMC) 叠在一起
C. 可比的 5 组同结构近似同密度配对，逐组看差值
"""
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch
import kuzu

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figs", "two_sources.png")
conn = kuzu.Connection(kuzu.Database(os.path.join(HERE, "tpms_graph.kuzu")))


def cnt(label):
    return int(conn.execute(f"MATCH (n:{label}) RETURN count(*) AS n").get_as_df().iloc[0, 0])


def ecnt(rel):
    return int(conn.execute(f"MATCH ()-[e:{rel}]->() RETURN count(*) AS n").get_as_df().iloc[0, 0])


df = conn.execute("""
MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor)
RETURN s.structure_id AS st, s.rho AS rho, s.source AS src, s.bc AS bc,
       s.quality AS q, t.En AS En, t.zener AS Z
""").get_as_df()
for c in ("rho", "En", "Z"):
    df[c] = df[c].astype(float)

fig = plt.figure(figsize=(19.5, 6.8), dpi=125)
fig.patch.set_facecolor("white")

# ---------------- A：图模型 ----------------
ax = fig.add_axes([0.015, 0.06, 0.26, 0.84]); ax.axis("off")
ax.set_xlim(0, 100); ax.set_ylim(0, 100)
ax.set_title("A. Schema: two sources, one structure layer", fontsize=13, loc="left", pad=10)

BOX = dict(boxstyle="round,pad=0.45,rounding_size=0.8", linewidth=1.3)
items = {"Structure\n13": (50, 82, "#cfe3f7"), "Specimen\n184": (50, 50, "#dcefe3"),
         "Tensor\n184": (50, 18, "#fbe3d6"), "Source\n2": (15, 50, "#efe7f7"),
         "Family\n3": (15, 82, "#efe7f7"), "Symmetry\n1": (85, 50, "#efe7f7")}
for txt, (x, y, c) in items.items():
    ax.text(x, y, txt, ha="center", va="center", fontsize=11.5, fontweight="bold",
            bbox=dict(facecolor=c, edgecolor="#3b4a5a", **BOX), zorder=3)

ax.add_patch(FancyArrowPatch((50, 76), (50, 56), arrowstyle="-|>", mutation_scale=13, lw=1.5,
                             color="#3b4a5a", shrinkA=3, shrinkB=3))
ax.text(51.5, 66, f"INSTANCE_OF  {ecnt('INSTANCE_OF')}", fontsize=9, va="center")
ax.add_patch(FancyArrowPatch((50, 44), (50, 24), arrowstyle="-|>", mutation_scale=13, lw=1.5,
                             color="#3b4a5a", shrinkA=3, shrinkB=3))
ax.text(51.5, 34, f"HAS_TENSOR  {ecnt('HAS_TENSOR')}", fontsize=9, va="center")
ax.add_patch(FancyArrowPatch((50, 18), (24, 44), arrowstyle="-|>", mutation_scale=13, lw=1.4,
                             color="#6c4fa0", shrinkA=3, shrinkB=3, connectionstyle="arc3,rad=0.18"))
ax.text(20, 28, f"DATA_FROM\n{ecnt('DATA_FROM')}", fontsize=9, ha="center", color="#6c4fa0")
ax.text(50, 5, f"MATCHED_AT_RHO {ecnt('MATCHED_AT_RHO')}   ·   SIMILAR_TO {ecnt('SIMILAR_TO')}   ·   VALIDATES 0",
        fontsize=8.8, ha="center", color="#8a5210")
ax.text(50, 0.5, "quality: ok 162 · low_rho_suspect 22", fontsize=8.8, ha="center", color="#b03a3a")

# ---------------- B：E/Es — ρ ----------------
ax2 = fig.add_axes([0.315, 0.12, 0.36, 0.76])
ax2.set_title("B. E/E_s vs ρ — simulated (Penn) vs literature (PMC)", fontsize=13, loc="left", pad=10)
ax2.set_xlabel("volume fraction ρ")
ax2.set_ylabel("E / E_s")
ax2.grid(alpha=0.25, linewidth=0.7)

pen = df[df.src == "SRC_PENNSTATE"]
lit = df[df.src == "SRC_PMC10215532"]

for st, g in pen.groupby("st"):
    ax2.scatter(g.rho, g.En, s=14, color="#9aa5b1", alpha=0.6, zorder=1, linewidths=0)
for st, color in [("P", "#c0392b"), ("Gyroid", "#1f6feb")]:
    g = pen[pen.st == st].copy()
    g["bin"] = (g.rho / 0.05).round() * 0.05
    med = g.groupby("bin")["En"].agg(["median", "count"]).reset_index()
    med = med[med["count"] >= 2]        # 单点密度的箱不可信，不画线
    ax2.scatter(g.rho, g.En, s=26, color=color, alpha=0.45, zorder=2, linewidths=0)
    ax2.plot(med["bin"], med["median"], "-o", color=color, lw=2.0, ms=5, zorder=3,
             label=f"{st} (Penn, median per ρ bin)")

for _, r in lit.iterrows():
    marker = "o" if r.bc == "periodic" else "s"
    mfc = "none" if r.bc == "periodic" else ("#c0392b" if r.st == "P" else "#1f6feb")
    ax2.scatter([r.rho], [r.En], s=110, marker=marker, facecolors=mfc,
                edgecolors="#111", linewidths=1.3, zorder=4)
ax2.scatter([], [], s=90, marker="s", facecolors="#7f8c8d", edgecolors="#111",
            label="literature, kinematic uniform BC")
ax2.scatter([], [], s=90, marker="o", facecolors="none", edgecolors="#111",
            label="literature, periodic BC")
ax2.legend(fontsize=8.6, loc="upper left", framealpha=0.92)

for _, r in lit[lit.st == "Gyroid"].head(1).iterrows():
    ax2.annotate("same ρ≈0.14:\nlit 0.038–0.052 vs Penn 0.010",
                 xy=(r.rho, r.En), xytext=(r.rho + 0.05, r.En + 0.09), fontsize=8.4, color="#333",
                 arrowprops=dict(arrowstyle="->", lw=1, color="#666"))

# ---------------- C：配对柱状 ----------------
ax3 = fig.add_axes([0.705, 0.12, 0.285, 0.76])
ax3.set_title("C. Closest cross-source pairs", fontsize=13, loc="left", pad=10)

pairs = [
    ("P  ρ0.12", 0.0206, 0.0186),
    ("P  ρ0.35", 0.1093, 0.2086),
    ("P  ρ0.55", 0.2727, 0.3715),
    ("G  ρ0.14", 0.0518, 0.0100),
    ("G  ρ0.42", 0.1869, 0.1549),
]
y = np.arange(len(pairs))[::-1]
h = 0.34
for i, (lab, litv, penv) in enumerate(pairs):
    ax3.barh(y[i] + h / 2, litv, height=h, color="#4c78a8", label="literature" if i == 0 else None)
    ax3.barh(y[i] - h / 2, penv, height=h, color="#a0aec0", label="Penn simulation" if i == 0 else None)
    d = (litv - penv) / penv * 100
    ax3.text(max(litv, penv) + 0.008, y[i], f"{d:+.0f}%", va="center", fontsize=9,
             color="#b03a3a" if abs(d) > 15 else "#2e7d32")
ax3.set_yticks(y)
ax3.set_yticklabels([p[0] for p in pairs], fontsize=9.5)
ax3.set_xlim(0, 0.46)
ax3.set_xlabel("E / E_s")
ax3.legend(fontsize=8.6, loc="lower right")
ax3.grid(axis="x", alpha=0.25, linewidth=0.7)

fig.savefig(OUT, bbox_inches="tight", facecolor="white")
print("saved", OUT)
print("specimens:", len(df), "| sources:", df.src.nunique())
