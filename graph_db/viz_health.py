# -*- coding: utf-8 -*-
"""知识库健康检查面板：覆盖 / 证据分层 / 字段完备 / 连通性。

读的是 kuzu 库本身（不是 CSV），所以图上每个格子的数字都能用一条 Cypher 复现。
"""
import os

import kuzu
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

HERE = os.path.dirname(os.path.abspath(__file__))
conn = kuzu.Connection(kuzu.Database(os.path.join(HERE, "tpms_graph.kuzu")))

sp = conn.execute("""
MATCH (s:Specimen) RETURN s.id AS id, s.structure_id AS structure, s.variant AS variant,
       s.rho AS rho, s.evidence AS evidence, s.quality AS quality, s.sigma_norm AS sigma_norm,
       s.es_assumed AS es_assumed, s.extrapolated AS extrapolated
""").get_as_df()
tn = conn.execute("MATCH (t:Tensor) RETURN t.specimen_id AS specimen_id, t.C11n AS c11n, t.En AS En").get_as_df()
df = sp.merge(tn, left_on="id", right_on="specimen_id")

pairs = pd.concat([conn.execute(q).get_as_df() for q in ("""
MATCH (a:Specimen)-[:MATCHED_AT_RHO]->(b:Specimen)
RETURN a.structure_id AS u, b.structure_id AS v, 'same_variant' AS kind
""", """
MATCH (a:Specimen)-[r:COMPARABLE_AT_RHO]-(b:Specimen)
RETURN a.structure_id AS u, b.structure_id AS v,
       CASE WHEN r.scalar_only THEN 'scalar' ELSE 'cross_variant' END AS kind
""")])
pairs = pairs[pairs.u != pairs.v]

TRUSS = ["Octet-truss", "Kelvin cell (open)", "BCC (body-centered cubic)", "FCC (face-centered cubic)"]
ORDER = TRUSS + sorted([s for s in df.structure.unique() if s not in TRUSS], key=str.lower)

# 族别一律从库里读，不再写死 —— v4.2 起库里有 4 个族（TPMS / 桁架 / 其他胞元 / 随机泡沫）
sfam = conn.execute("MATCH (s:Structure) RETURN s.id AS id, s.family AS family").get_as_df()
FAMOF = dict(zip(sfam.id, sfam.family))
SHORT = {"桁架/杆件晶格": "桁架", "TPMS 曲面族": "TPMS",
         "其他胞元": "胞元", "随机泡沫": "随机"}
fam = {s: SHORT.get(FAMOF.get(s, "TPMS 曲面族"), "其他") for s in ORDER}

EV_COLOR = {"simulation": "#4c78a8", "literature": "#72b7b2",
            "experiment": "#e45756", "analytical": "#f58518"}

fig = plt.figure(figsize=(17.4, 10.6), dpi=118)
gs = fig.add_gridspec(2, 2, width_ratios=[1.55, 1], height_ratios=[1, 1],
                      wspace=.26, hspace=.36, left=.135, right=.975, top=.855, bottom=.075)

# ---------------- A：ρ 覆盖热图 ----------------
axa = fig.add_subplot(gs[0, 0])
centers = np.round(np.arange(0.05, 0.701, 0.05), 3)
M = np.zeros((len(ORDER), len(centers)))
for i, s in enumerate(ORDER):
    r = df[df.structure == s].rho.values
    for j, c in enumerate(centers):
        M[i, j] = ((r >= c - 0.025) & (r < c + 0.025)).sum()
im = axa.imshow(M, aspect="auto", cmap="YlGnBu", vmin=0, vmax=max(3, M.max()))
axa.set_xticks(range(len(centers)))
axa.set_xticklabels([f"{c:.2f}" for c in centers], fontsize=7.6, rotation=0)
axa.set_yticks(range(len(ORDER)))
axa.set_yticklabels([f"{s}  [{fam[s]}]" for s in ORDER], fontsize=8.4)
for i in range(len(ORDER)):
    for j in range(len(centers)):
        if M[i, j] > 0:
            axa.text(j, i, int(M[i, j]), ha="center", va="center", fontsize=7.2,
                     color="white" if M[i, j] >= 2 else "#26333f")
axa.axhline(len(TRUSS) - .5, color="#c0392b", lw=1.6)
axa.set_xlabel("相对密度 ρ（0.05 宽度的档）", fontsize=9)
axa.set_title("A  密度覆盖：每个格子 = 落在该 ρ 档的样件数（空白=无数据）", fontsize=11.5, loc="left")
axa.set_xticks(np.arange(-.5, len(centers), 1), minor=True)
axa.set_yticks(np.arange(-.5, len(ORDER), 1), minor=True)
axa.grid(which="minor", color="white", lw=1.2)
axa.tick_params(which="minor", length=0)
cb = fig.colorbar(im, ax=axa, fraction=.025, pad=.02)
cb.set_label("样件数", fontsize=8)

# ---------------- B：证据构成 ----------------
axb = fig.add_subplot(gs[0, 1])
ev = df.pivot_table(index="structure", columns="evidence", values="id", aggfunc="size").fillna(0)
ev = ev.reindex(ORDER).fillna(0)[[c for c in ["simulation", "literature", "experiment", "analytical"] if c in ev.columns]]
left = np.zeros(len(ORDER))
for c in ev.columns:
    axb.barh(range(len(ORDER)), ev[c].values, left=left, color=EV_COLOR[c], label=c, height=.66)
    left += ev[c].values
axb.set_yticks(range(len(ORDER)))
axb.set_yticklabels([s.replace(" (body-centered cubic)","").replace(" (face-centered cubic)","").replace(" cell (open)","") for s in ORDER], fontsize=7.6)
axb.invert_yaxis()
axb.set_xlabel("样件数（按证据来源堆叠）", fontsize=9)
axb.set_title("B  证据构成：蓝色=仿真  青=文献  红=实测  橙=解析", fontsize=11.5, loc="left")
axb.legend(fontsize=8, ncol=2, loc="lower right")
axb.grid(axis="x", alpha=.25)

# ---------------- C：能力矩阵 ----------------
axc = fig.add_subplot(gs[1, 0])
caps = {}
caps["有 C 张量\n(可算方向刚度)"] = [int(df[df.structure == s].c11n.notna().any()) for s in ORDER]
caps["有归一化强度\nσ*/σs"] = [int(df[df.structure == s].sigma_norm.notna().any()) for s in ORDER]
caps["有真实实测\n(experiment)"] = [int((df[df.structure == s].evidence == "experiment").any()) for s in ORDER]
caps["有解析闭式解\n(analytical)"] = [int((df[df.structure == s].evidence == "analytical").any()) for s in ORDER]
caps["跨族配对\n(桁架-TPMS)"] = [
    int(len({p for p in (({p2 for p2 in pairs[pairs.u == s].v} | {p2 for p2 in pairs[pairs.v == s].u}) - {s})
             if fam.get(p) != fam[s]})) for s in ORDER]

x = np.arange(len(caps)) * 1.0
for k, (name, vals) in enumerate(caps.items()):
    for i, v in enumerate(vals):
        ok = v > 0
        axc.scatter(k, i, s=215, marker="s",
                    c="#2f8a5b" if ok else "#e8eef2",
                    edgecolors="#2f8a5b" if ok else "#c9d3da", linewidths=.9, zorder=3)
        axc.text(k, i, "●" if ok else "—", ha="center", va="center", fontsize=9.5,
                 color="white" if ok else "#8b98a3", zorder=4)
axc.set_xticks(x)
axc.set_xticklabels(list(caps.keys()), fontsize=8.4)
axc.set_yticks(range(len(ORDER)))
axc.set_yticklabels(ORDER, fontsize=8.4)
axc.invert_yaxis()
axc.set_xlim(-.6, len(caps) - .4); axc.set_ylim(len(ORDER) - .4, -.6)
axc.axhline(len(TRUSS) - .5, color="#c0392b", lw=1.6)
axc.set_title("C  能力矩阵：这个构型能被回答哪些问题", fontsize=11.5, loc="left")
axc.grid(alpha=.18)
axc.tick_params(length=0)


# ---------------- D：连通性 ----------------
axd = fig.add_subplot(gs[1, 1])
deg, cross = {}, {}
for s in ORDER:
    deg[s] = len({p for p in pairs[pairs.u == s].v} | {p for p in pairs[pairs.v == s].u})
    other = {p for p in pairs[pairs.u == s].v} | {p for p in pairs[pairs.v == s].u}
    cross[s] = len([p for p in other if fam.get(p) != fam[s]])
cols = ["#c0392b" if deg[s] == 0 else ("#e8a33d" if cross[s] == 0 else "#4c78a8") for s in ORDER]
axd.barh(range(len(ORDER)), [deg[s] for s in ORDER], color=cols, height=.66)
axd.set_yticks(range(len(ORDER)))
axd.set_yticklabels([f"{s}" for s in ORDER], fontsize=8.4)
axd.invert_yaxis()
for i, s in enumerate(ORDER):
    axd.text(max(deg[s], 0) + .12, i, (f"{deg[s]}  跨族 {cross[s]}" if deg[s] else "0  孤岛"),
             va="center", fontsize=8.2, color="#8b1a1a",
             weight="bold" if deg[s] == 0 else "normal")
axd.set_xlabel("同 ρ 跨构型配对里的伙伴构型数", fontsize=9)
axd.set_xlim(0, max(deg.values()) * 1.42 + 1.0)   # 右侧留出 "20 跨族 8" 这类标注的位置
axd.set_title("D  连通性：橙=只有同族配对（跨族 0）  红=完全孤立", fontsize=11.5, loc="left")
axd.grid(axis="x", alpha=.25)
axd.axhline(len(TRUSS) - .5, color="#c0392b", lw=1.6)

# ---------------- 总标题 + 记分卡 ----------------
n_struct = len(ORDER)
n_spec = len(df)
n_tensor = int(df.c11n.notna().sum())
# 节点/边总数直接问库，不再写死（v4.0 的 484/1836 会随扩库过期）
try:
    n_nodes = int(conn.execute("MATCH (n) RETURN count(n)").get_next()[0])
    n_edges = sum(int(conn.execute(f"MATCH ()-[e:{t}]->() RETURN count(e)").get_next()[0])
                  for t in ("INSTANCE_OF", "HAS_TENSOR", "DATA_FROM", "GA_FROM", "GA_APPLIES_TO",
                            "BELONGS_TO", "HAS_SYMMETRY", "MATCHED_AT_RHO", "COMPARABLE_AT_RHO",
                            "SIMILAR_TO", "VALIDATES"))
    count_txt = f"{n_nodes} 节点 / {n_edges} 边"
except Exception as exc:            # 库结构变了也别把整张表带崩
    count_txt = f"节点/边计数失败：{exc}"
# 跨变体边的构成也现算（838/464/332/506 这套数已随扩库过期）
try:
    _cmp = conn.execute(
        "MATCH ()-[r:COMPARABLE_AT_RHO]->() RETURN r.scalar_only AS s, r.es_mismatch AS m, count(*) AS n"
    ).get_as_df()
    n_cmp = int(_cmp.n.sum())
    n_scalar = int(_cmp[_cmp.s == True].n.sum())
    n_esmis = int(_cmp[_cmp.m == True].n.sum())
    # 默认可用 = 既非 scalar_only 又非 es_mismatch；两个标记有重叠，不能拿总数相减
    n_default = int(_cmp[(_cmp.s == False) & (_cmp.m == False)].n.sum())
except Exception:
    n_cmp, n_scalar, n_esmis, n_default = 0, 0, 0, 0
fig.text(.075, .965, f"点阵图知识库 · 健康检查（v4.5：{count_txt}）",
         fontsize=17, weight="bold", color="#12212f", va="top")
_fc = {k: sum(1 for v in fam.values() if v == k) for k in ("TPMS", "桁架", "胞元", "随机")}
fig.text(.075, .915,
         f"构型 {n_struct} 种（TPMS {_fc['TPMS']} + 桁架 {_fc['桁架']} + 胞元 {_fc['胞元']} + 随机 {_fc['随机']}）"
         f"· 样件 {n_spec}（能算方向刚度的 {n_tensor}）· "
         f"证据 仿真 {int((df.evidence=='simulation').sum())} / 文献 {int((df.evidence=='literature').sum())} / "
         f"实测 {int((df.evidence=='experiment').sum())} / 解析 {int((df.evidence=='analytical').sum())}"
         f"　·　Es 假设值 {int(df.es_assumed.sum())} 条、GA 区间外外推 {int(df.extrapolated.sum())} 条"
         f"（这两类默认不参与跨族比 En，见查询 13 / 13b）",
         fontsize=10.4, color="#5b6470", va="top")

fig.text(.135, .012,
         f"v4.5 跨变体边：COMPARABLE_AT_RHO {n_cmp} 对（{n_scalar} 对只比标量 E）。"
         f"es_mismatch {n_esmis} 对、与 scalar_only 有重叠，两者都排除后默认可用 {n_default} 对。"
         "要只比各向异性就看查询 13c（NOT scalar_only）。",
         fontsize=9.2, color="#2c5d3f", va="bottom")
out = os.path.join(HERE, "figs", "health_dashboard.png")
fig.savefig(out, dpi=118)
print("saved", out)

# 文字版记分卡，方便贴到 README
print("\n=== 记分卡 ===")
print(f"构型数 {n_struct} | 样件 {n_spec} | 其中可算 C 张量 {n_tensor} "
      f"({n_tensor / n_spec:.0%})")
print(f"有强度数据构型 {sum(1 for v in [int(df[df.structure==s].sigma_norm.notna().any()) for s in ORDER] if v)}/{n_struct}")
print(f"有实测构型 {sum(1 for s in ORDER if (df[df.structure==s].evidence=='experiment').any())}/{n_struct}")
print(f"有解析解构型 {sum(1 for s in ORDER if (df[df.structure==s].evidence=='analytical').any())}/{n_struct}")
print(f"孤岛构型 {[s for s in ORDER if deg[s]==0]}")
print(f"无跨族边的构型 {[s for s in ORDER if cross[s]==0]}")
print(f"主区间 0.10-0.50 覆盖档位 <8/9 的构型 "
      f"{[s for s in ORDER if sum(((df[df.structure==s].rho>=c-0.02)&(df[df.structure==s].rho<=c+0.02)).any() for c in np.arange(.10,.501,.05))<8]}")
