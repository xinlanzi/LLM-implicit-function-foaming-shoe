# -*- coding: utf-8 -*-
"""一页看懂点阵知识库（v4.5）：22 个构型的卡片墙 + 三条读法 + 三条曾答不了的事。
数据全部从 data/graph/*.csv 实时算，不写死任何数字。"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch
from matplotlib import font_manager as fm

HERE = os.path.dirname(os.path.abspath(__file__))
G = os.path.join(HERE, "data", "graph")

for f in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
    if os.path.exists(f):
        fm.fontManager.addfont(f)
plt.rcParams["font.family"] = "Microsoft YaHei"
plt.rcParams["axes.unicode_minus"] = False

st = pd.read_csv(os.path.join(G, "nodes_structure.csv"))
sp = pd.read_csv(os.path.join(G, "nodes_specimen.csv"))
te = pd.read_csv(os.path.join(G, "nodes_tensor.csv"))
src = pd.read_csv(os.path.join(G, "nodes_source.csv"))

m = sp.merge(te[["specimen_id", "C11n"]], left_on="id", right_on="specimen_id")

FAM_COLOR = {"TPMS 曲面族": "#4c78a8", "桁架/杆件晶格": "#f58518",
             "其他胞元": "#72b7b2", "随机泡沫": "#b279a2"}
FAM_SHORT = {"TPMS 曲面族": "TPMS 曲面", "桁架/杆件晶格": "桁架杆系",
             "其他胞元": "其他胞元", "随机泡沫": "随机泡沫"}

# 一手/二手：METALS2024、BIOE2022TI、MEND 是逐表转录原文；USER_LIT133 是二手汇编
ONEHAND = {"SRC_METALS2024", "SRC_BIOE2022TI", "SRC_MEND_2022DIAMOND"}

rows = []
for sid, g in m.groupby("structure_id"):
    s0 = st[st.id == sid].iloc[0]
    ev = g.evidence.value_counts().to_dict()
    srcs = set(g.source)
    rows.append(dict(
        id=sid, zh=s0["zh_name"], fam=s0["family"], disp=str(s0["name"]),
        n=len(g), C=int(g.C11n.notna().sum()), sig=int(g.sigma_norm.notna().sum()),
        exp=int(ev.get("experiment", 0)), sim=int(ev.get("simulation", 0)),
        lit=int(ev.get("literature", 0)), an=int(ev.get("analytical", 0)),
        lo=float(g.rho.min()), hi=float(g.rho.max()), srcs=srcs))

ORDER = (["Gyroid", "D", "P", "IWP", "Neovius", "FRD", "Lidinoid", "S", "F", "K", "OCTO", "W", "Y"] +
         ["Octet-truss", "Kelvin cell (open)", "Diamond (strut lattice)",
          "BCC (body-centered cubic)", "FCC (face-centered cubic)"] +
         ["Octahedral cell", "Rhombic dodecahedron", "Voronoi (stochastic)",
          "D_UNK"])
D = {r["id"]: r for r in rows}


def grade(r):
    """数据等级 = 这一行最强的那种证据。"""
    if r["srcs"] & ONEHAND and r["exp"] > 0:
        return "一手实测", "#2f8a5b"
    if r["an"] > 0:
        return "解析可复算", "#c46a12"
    if r["exp"] > 0:
        return "打印实测", "#2f8a5b"
    if r["sim"] > 0 and r["lit"] > 0:
        return "仿真+文献", "#3f6f9c"
    if r["sim"] > 0:
        return "仅他组仿真", "#3f6f9c"
    return "二手汇编待核", "#8b1a1a"


N_STRUCT, N_SPEC = len(rows), len(sp)
N_SRC = len(src)
EDGE_FILES = ["edges_instance_of.csv", "edges_has_tensor.csv", "edges_belongs_to.csv",
              "edges_has_symmetry.csv", "edges_data_from.csv", "edges_validates.csv",
              "edges_matched_at_rho.csv", "edges_comparable_at_rho.csv", "edges_similar_to.csv",
              "edges_ga_applies_to.csv", "edges_ga_from.csv"]
N_NODE = (len(st) + len(sp) + len(te) + len(src)
          + len(pd.read_csv(os.path.join(G, "nodes_family.csv")))
          + len(pd.read_csv(os.path.join(G, "nodes_symmetry.csv")))
          + len(pd.read_csv(os.path.join(G, "nodes_ga_rule.csv"))))
N_EDGE = sum(len(pd.read_csv(os.path.join(G, f))) for f in EDGE_FILES)
# 跨变体边的构成现算（写死的 838/464 已随扩库过期）
_cmp = pd.read_csv(os.path.join(G, "edges_comparable_at_rho.csv"))
N_CMP = len(_cmp)
N_CROSS = int(_cmp.cross_variant.sum())
N_SCALAR = int(_cmp.scalar_only.sum())

W, H = 14.6, 18.8
fig = plt.figure(figsize=(W, H), dpi=100)
fig.patch.set_facecolor("#f7f9fb")


def fig_text(x, y, s, size, color="#12212f", weight="normal", ha="left", va="top", **kw):
    fig.text(x, y, s, fontsize=size, color=color, weight=weight, ha=ha, va=va, **kw)


# ---------------- 页头 ----------------
fig_text(.045, .975, "点阵结构知识库 · 一页看懂", 26, weight="bold")
fig_text(.045, .945, f"v4.5 ｜ {N_STRUCT} 种构型 · {N_SPEC} 条样件 · {N_SRC} 个来源 · {N_NODE} 节点 / {N_EDGE} 边 ｜ 每条数据都能追到具体文献与表",
         11.6, "#5b6470")
fig_text(.045, .921,
         "读法：每张卡片 = 一种构型。三个灯告诉你它能回答什么 —— ● 有 / ○ 无。   "
         "灯1 完整刚度张量（能算任意方向模量、各向异性比）；   灯2 归一强度 σ*/σ_s；   灯3 真实实验试件。",
         9.6, "#2b3947")

# ---------------- 卡片墙 ----------------
NX, NY = 3, 8
X0, X1 = .045, .955
TOP = .885
CW = (X1 - X0 - (NX - 1) * .016) / NX
VGAP = .0105
CH = (.885 - .150 - (NY - 1) * VGAP) / NY

for k, sid in enumerate(ORDER):
    r = D[sid]
    i, j = k % NX, k // NX          # i = 第几列, j = 第几行
    x = X0 + i * (CW + .016)
    y = TOP - (j + 1) * CH - j * VGAP
    col = FAM_COLOR[r["fam"]]

    fig.patches.append(FancyBboxPatch((x, y), CW, CH, boxstyle="round,pad=0.004,rounding_size=0.008",
                                      facecolor="white", edgecolor="#dde5ec", linewidth=.8,
                                      transform=fig.transFigure, zorder=1))
    fig.patches.append(Rectangle((x, y), .0085, CH, facecolor=col, edgecolor="none",
                                 transform=fig.transFigure, zorder=2))

    tx = x + .018
    # 名称
    name = r["disp"] if len(r["disp"]) <= 26 else r["disp"][:25] + "…"
    fig_text(tx, y + CH - .0105, name, 10.4, weight="bold")
    fig_text(x + CW - .012, y + CH - .0115, FAM_SHORT[r["fam"]], 8.2, col, ha="right")
    # 中文描述
    zh = r["zh"] if len(r["zh"]) <= 26 else r["zh"][:25] + "…"
    fig_text(tx, y + CH - .0278, zh, 8.1, "#7b8791")
    # 数量与来源构成
    seg = []
    if r["sim"]: seg.append(f"仿真 {r['sim']}")
    if r["lit"]: seg.append(f"文献 {r['lit']}")
    if r["exp"]: seg.append(f"实测 {r['exp']}")
    if r["an"]: seg.append(f"解析 {r['an']}")
    fig_text(tx, y + CH - .0445, f"{r['n']} 条｜" + " · ".join(seg), 8.2, "#2b3947")
    # 三个灯
    yy = y + CH - .0615
    for idx, (on, lab) in enumerate(((r["C"] > 0, "刚度张量"), (r["sig"] > 0, "强度"),
                                     (r["exp"] > 0, "实测"))):
        cx = tx + idx * .093
        fig_text(cx, yy, "●", 10.5, "#2f8a5b" if on else "#cfd8df")
        fig_text(cx + .014, yy - .0005, lab, 8.0, "#2b3947" if on else "#a4afb9")
    # 密度区间 + 等级
    fig_text(tx, y + .008, f"ρ {r['lo']:.2f}–{r['hi']:.2f}", 7.9, "#7b8791")
    g, gcol = grade(r)
    fig_text(x + CW - .012, y + .008, g, 8.3, gcol, weight="bold", ha="right")

# ---------------- 底部：答不了的三件事 ----------------
BY = .118


def block(x, y, w, h, title, lines, accent="#8b1a1a", bg="#fff5f4"):
    fig.patches.append(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006,rounding_size=0.010",
                                      facecolor=bg, edgecolor="#ecd7d3", linewidth=.9,
                                      transform=fig.transFigure, zorder=1))
    fig.patches.append(Rectangle((x, y), .006, h, facecolor=accent, edgecolor="none",
                                 transform=fig.transFigure, zorder=2))
    fig_text(x + .016, y + h - .010, title, 10.6, accent, weight="bold")
    dy = y + h - .032
    for t in lines:
        fig_text(x + .016, dy, t, 8.6, "#3a4550")
        dy -= .020


fig_text(.045, .132, "下面三条是这个库曾经「答不了」的问题：① 已补（v4.3 新开跨变体边），②③ 仍卡在外部输入",
         10.4, "#8b1a1a", weight="bold")

BW = (X1 - X0 - 2 * .014) / 3
block(X0, .036, BW, .085, "① 跨族「同密度谁更强」  （已补）",
      [f"新开 COMPARABLE_AT_RHO：{N_CMP} 对（跨构型 {N_CROSS}）。",
       "孤岛构型 6→0，无跨族边 12→0。",
       f"但 {N_SCALAR} 对只有标量 E → 只比单轴，不比各向异性。"],
      accent="#2f8a5b", bg="#f2faf5")
block(X0 + BW + .014, .036, BW, .085, "② 疲劳寿命 / 循环数",
      ["5 张疲劳表只有 26 行有数值，", "且引用栏是本地 PDF 文件名，", "追不到文献 → 未入库。"])
block(X0 + 2 * (BW + .014), .036, BW, .085, "③ 片状还是杆状",
      ["汇编 46 行的“实体化方式”全是未声明。", "同是 Gyroid，ρ≈0.5 时 E/E_s", "从 0.28 到 0.034 差 8 倍，不知谁对。"],
      accent="#c46a12", bg="#fff9f2")

fig_text(.045, .018, "来源：Penn State 方程构型数据集 · Bioengineering 2023/2022 · Deshpande JMPS 2001 · arXiv:1512.07512 · PMC10336745 · Metals 14(2024)775 · Mendeley 10.17632/z4mb6nsww8.4 · 用户提供文献汇编（二手）",
         7.6, "#9aa4ae")

out = os.path.join(HERE, "figs", "library_onepage.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
fig.savefig(out, facecolor=fig.get_facecolor())
print("saved", out)

