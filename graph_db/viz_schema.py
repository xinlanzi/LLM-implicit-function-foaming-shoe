# -*- coding: utf-8 -*-
"""图库 schema 概览 v3（编号标注，避免线标签重叠）。"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 0.17, 0.115

NODES = {
    "Structure\n构型 17":      (0.16, 0.66, "#dfe9f5", "#3b6fa0"),
    "Specimen\n样件 224":      (0.44, 0.66, "#fde8cf", "#c07a1c"),
    "Tensor\n张量 224":        (0.70, 0.66, "#dcf0e2", "#2f8a5b"),
    "Source\n数据源 6":        (0.86, 0.90, "#f6dde4", "#a8465f"),
    "GA_Rule\n拟合规则 8":     (0.80, 0.32, "#eee2f5", "#7a4e9e"),
    "Family\n族 3":            (0.22, 0.30, "#efefef", "#6b6b6b"),
    "SymmetryClass\n对称类 2": (0.46, 0.30, "#efefef", "#6b6b6b"),
}

# 编号 → (路径点列表, 箭头终点)。最后一段画箭头。
ARROWS = {
    "①": ([(0.355, 0.675), (0.245, 0.675)], (0.245, 0.675)),
    "②": ([(0.525, 0.675), (0.615, 0.675)], (0.615, 0.675)),
    "③": ([(0.745, 0.7175), (0.845, 0.8425)], (0.845, 0.8425)),
    "④": ([(0.845, 0.2625), (0.87, 0.2625), (0.87, 0.8425)], (0.87, 0.8425)),
    "⑤": ([(0.80, 0.2625), (0.80, 0.075), (0.045, 0.075), (0.045, 0.66),
          (0.075, 0.66)], (0.075, 0.66)),
    "⑥": ([(0.145, 0.6025), (0.145, 0.3575)], (0.145, 0.3575)),
    "⑦": ([(0.205, 0.6025), (0.44, 0.3575)], (0.44, 0.3575)),
}
LABEL_POS = {"①": (0.300, 0.700), "②": (0.570, 0.700), "③": (0.775, 0.745),
             "④": (0.895, 0.560), "⑤": (0.640, 0.078), "⑥": (0.128, 0.480),
             "⑦": (0.352, 0.475)}

fig, ax = plt.subplots(figsize=(13.2, 7.0))
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.axis("off")

for name, (x, y, fc, ec) in NODES.items():
    ax.add_patch(FancyBboxPatch((x - W / 2, y - H / 2), W, H,
                                boxstyle="round,pad=0.006,rounding_size=0.022",
                                fc=fc, ec=ec, lw=1.5, zorder=3))
    ax.text(x, y, name, ha="center", va="center", fontsize=11, zorder=4, linespacing=1.45)

for key, (pts, end) in ARROWS.items():
    xs = [p[0] for p in pts[:-1]] + [end[0]]
    ys = [p[1] for p in pts[:-1]] + [end[1]]
    ax.plot(xs[:-1], ys[:-1], color="#5b6470", lw=1.4, zorder=2, solid_capstyle="round")
    ax.annotate("", xy=end, xytext=pts[-2], zorder=2,
                arrowprops=dict(arrowstyle="-|>", color="#5b6470", lw=1.4,
                                shrinkA=0, shrinkB=0))
    lx, ly = LABEL_POS[key]
    ax.text(lx, ly, key, ha="center", va="center", fontsize=13, color="#1d2b38", zorder=6,
            bbox=dict(fc="white", ec="#dbe3ea", boxstyle="circle,pad=0.22"))

ax.text(0.02, 0.985, "多族图数据库 v4 · 484 节点 · 1836 条边（TPMS 13 构型 + 桁架 4 构型）", fontsize=16, weight="bold",
        color="#12212f", va="top")
ax.text(0.02, 0.935, "来源：Penn 仿真 175 · Bioengineering2023 文献 17 · Ti6Al4V 实测 6（+ 同文仿真 6）\n桁架层：Deshpande2001 解析 18 · Cornell2016 解析复算 · PMC10336745 打印实测 2",
        fontsize=10.5, color="#5b6470", va="top")

ax.text(0.02, 0.175,
        "① INSTANCE_OF 224    ② HAS_TENSOR 224    ③ DATA_FROM 224    ④ GA_FROM 7\n"
        "⑤ GA_APPLIES_TO 7    ⑥ BELONGS_TO 17    ⑦ HAS_SYMMETRY 19",
        fontsize=10.2, color="#26333f", va="top", linespacing=1.7,
        bbox=dict(fc="#f8fafc", ec="#ccd6de", boxstyle="round,pad=0.5"))
ax.text(0.02, 0.032,
        "另有 3 条横向关系未画：MATCHED_AT_RHO 734（同 ρ 跨构型配对，带 ρ_gap_rel 与 ΔC）\n"
        "SIMILAR_TO 368（张量最近邻）   VALIDATES 12（实测 → 同一几何仿真的残差）",
        fontsize=9.4, color="#33404d", va="bottom", linespacing=1.6)

fig.tight_layout()
out = os.path.join(HERE, "figs", "schema_v3.png")
fig.savefig(out, dpi=185, bbox_inches="tight")
print("saved", out)
