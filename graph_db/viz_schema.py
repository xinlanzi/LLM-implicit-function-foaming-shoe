# -*- coding: utf-8 -*-
"""图库 schema 概览（编号标注，避免线标签重叠）。所有数字现算，不再写死。"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

HERE = os.path.dirname(os.path.abspath(__file__))
G = os.path.join(HERE, "data", "graph")
W, H = 0.17, 0.115


def rd(name):
    return pd.read_csv(os.path.join(G, name))


def cnt(name):
    p = os.path.join(G, name)
    return 0 if not os.path.exists(p) else len(rd(name))


n_st = cnt("nodes_structure.csv")
n_sp = cnt("nodes_specimen.csv")
n_te = cnt("nodes_tensor.csv")
n_src = cnt("nodes_source.csv")
n_ga = cnt("nodes_ga_rule.csv")
n_fam = cnt("nodes_family.csv")
n_sym = cnt("nodes_symmetry.csv")
n_tot = n_st + n_sp + n_te + n_src + n_ga + n_fam + n_sym

e_inst = cnt("edges_instance_of.csv")
e_ten = cnt("edges_has_tensor.csv")
e_src = cnt("edges_data_from.csv")
e_gaf = cnt("edges_ga_from.csv")
e_gaa = cnt("edges_ga_applies_to.csv")
e_bel = cnt("edges_belongs_to.csv")
e_sym = cnt("edges_has_symmetry.csv")
e_rho = cnt("edges_matched_at_rho.csv")
e_cmp = cnt("edges_comparable_at_rho.csv")
e_sim = cnt("edges_similar_to.csv")
e_val = cnt("edges_validates.csv")
e_tot = e_inst + e_ten + e_src + e_gaf + e_gaa + e_bel + e_sym + e_rho + e_cmp + e_sim + e_val

fam = rd("nodes_structure.csv").family.value_counts().to_dict()
fam_txt = (f"TPMS {fam.get('TPMS 曲面族', 0)} + 桁架 {fam.get('桁架/杆件晶格', 0)}"
           f" + 胞元 {fam.get('其他胞元', 0)} + 随机 {fam.get('随机泡沫', 0)}")

src_count = rd("nodes_specimen.csv").source.value_counts().to_dict()
src_txt = "\n".join(
    (" · ".join(f"{k.replace('SRC_', '')} {v}" for k, v in list(src_count.items())[i:i + 5]))
    for i in (0, 5))

NODES = {
    f"Structure\n构型 {n_st}":      (0.16, 0.66, "#dfe9f5", "#3b6fa0"),
    f"Specimen\n样件 {n_sp}":       (0.44, 0.66, "#fde8cf", "#c07a1c"),
    f"Tensor\n张量 {n_te}":         (0.70, 0.66, "#dcf0e2", "#2f8a5b"),
    f"Source\n数据源 {n_src}":      (0.86, 0.90, "#f6dde4", "#a8465f"),
    f"GA_Rule\n拟合规则 {n_ga}":    (0.80, 0.32, "#eee2f5", "#7a4e9e"),
    f"Family\n族 {n_fam}":          (0.22, 0.30, "#efefef", "#6b6b6b"),
    f"SymmetryClass\n对称类 {n_sym}": (0.46, 0.30, "#efefef", "#6b6b6b"),
}

ARROWS = {
    "①": ([(0.355, 0.675), (0.245, 0.675)], (0.245, 0.675)),
    "②": ([(0.525, 0.675), (0.615, 0.675)], (0.615, 0.675)),
    "③": ([(0.745, 0.7175), (0.845, 0.8425)], (0.845, 0.8425)),
    "④": ([(0.845, 0.2625), (0.87, 0.2625), (0.87, 0.8425)], (0.87, 0.8425)),
    "⑤": ([(0.80, 0.2625), (0.80, 0.105), (0.045, 0.105), (0.045, 0.66),
          (0.075, 0.66)], (0.075, 0.66)),
    "⑥": ([(0.145, 0.6025), (0.145, 0.3575)], (0.145, 0.3575)),
    "⑦": ([(0.205, 0.6025), (0.44, 0.3575)], (0.44, 0.3575)),
}
LABEL_POS = {"①": (0.300, 0.700), "②": (0.570, 0.700), "③": (0.775, 0.745),
             "④": (0.895, 0.560), "⑤": (0.660, 0.120), "⑥": (0.128, 0.480),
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

ax.text(0.02, 0.985,
        f"多族图数据库 v4.3.2 · {n_tot} 节点 · {e_tot} 条边（{fam_txt}）",
        fontsize=16, weight="bold", color="#12212f", va="top")
ax.text(0.02, 0.935, "样件按来源：" + src_txt,
        fontsize=10.5, color="#5b6470", va="top")

ax.text(0.02, 0.235,
        f"① INSTANCE_OF {e_inst}    ② HAS_TENSOR {e_ten}    ③ DATA_FROM {e_src}    ④ GA_FROM {e_gaf}\n"
        f"⑤ GA_APPLIES_TO {e_gaa}    ⑥ BELONGS_TO {e_bel}    ⑦ HAS_SYMMETRY {e_sym}",
        fontsize=10.2, color="#26333f", va="top", linespacing=1.7,
        bbox=dict(fc="#f8fafc", ec="#ccd6de", boxstyle="round,pad=0.5"))
ax.text(0.02, 0.032,
        f"另有 4 条横向关系未画：MATCHED_AT_RHO {e_rho}（同 ρ 同变体配对）\n"
        f"COMPARABLE_AT_RHO {e_cmp} 对（同 ρ 跨变体）   SIMILAR_TO {e_sim}（张量最近邻）   VALIDATES {e_val}",
        fontsize=9.4, color="#33404d", va="bottom", linespacing=1.6)

fig.tight_layout()
out = os.path.join(HERE, "figs", "schema_v3.png")
fig.savefig(out, dpi=185, bbox_inches="tight")
print("saved", out, f"nodes={n_tot} edges={e_tot}")
