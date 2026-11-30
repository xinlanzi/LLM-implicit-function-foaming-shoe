# -*- coding: utf-8 -*-
"""跨来源差异的四块分解（拿到两篇原文后重做）

(1) 边界条件效应   —— 文献源内部成对读数（3 个密度档 × 2 构型）
(2) RVE 尺寸效应   —— 文献源 1/2/3 unit cells 收敛数据
(3) 参数化效应     —— Penn 内部同构型同密度档不同变体的离散
(4) 扣掉密度后的残差 —— Penn surf 幂律 vs 文献（只取 n_cells=1，保证同口径）
"""
import os

import numpy as np
import pandas as pd
import kuzu

HERE = os.path.dirname(os.path.abspath(__file__))
conn = kuzu.Connection(kuzu.Database(os.path.join(HERE, "tpms_graph.kuzu")))
df = conn.execute("""
MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor)
RETURN s.structure_id AS st, s.variant AS v, s.rho AS rho, s.source AS src,
       s.bc AS bc, s.n_cells AS nc, s.quality AS q, s.t_over_L AS tl,
       t.En AS En, t.C44n AS C44n, t.zener AS Z
""").get_as_df()
for c in ("rho", "En", "C44n", "Z", "nc", "tl"):
    df[c] = df[c].astype(float)

pen = df[(df.src == "SRC_PENNSTATE") & (df.q != "upstream_duplicate")]
lit = df[df.src == "SRC_BIOE2023"]

print("=" * 84)
print("(1) 边界条件效应：同构型、同密度、同 RVE，kinematic_uniform vs periodic")
rows = []
for st in ("P", "Gyroid"):
    g = lit[(lit.st == st) & (lit.nc == 1)]
    for tl in sorted(g.tl.unique()):
        sub = g[g.tl == tl]
        h = sub[sub.bc == "kinematic_uniform"].iloc[0]
        p = sub[sub.bc == "periodic"].iloc[0]
        rows.append(dict(structure=st, rho=h.rho, t_over_L=tl,
                         E_kin=h.En, E_per=p.En, dE=(p.En - h.En) / h.En * 100,
                         C44_kin=h.C44n, C44_per=p.C44n,
                         dC44=(p.C44n - h.C44n) / h.C44n * 100,
                         dZ=(p.Z - h.Z) / h.Z * 100))
bc = pd.DataFrame(rows)
print(bc.round(3).to_string(index=False))
bc.to_csv(os.path.join(HERE, "data", "bc_effect_pairs.csv"), index=False)

print()
print("=" * 84)
print("(2) RVE 尺寸效应：文献源 1 / 2 / 3 unit cells（同为 kinematic_uniform）")
rows = []
g = lit[(lit.st == "Gyroid") & (lit.bc == "kinematic_uniform")]
for tl in sorted(g.tl.unique()):
    sub = g[g.tl == tl].sort_values("nc")
    if sub.nc.nunique() < 2:
        continue
    base = sub[sub.nc == 1].iloc[0]
    for _, r in sub.iterrows():
        rows.append(dict(rho=base.rho, t_over_L=tl, n_cells=int(r.nc),
                         E=r.En, dE_vs_1cell=(r.En - base.En) / base.En * 100))
rve = pd.DataFrame(rows)
print(rve.round(3).to_string(index=False))
rve.to_csv(os.path.join(HERE, "data", "rve_effect.csv"), index=False)

print()
print("=" * 84)
print("(3) 参数化（变体）效应：Penn 内部 同构型同密度档 不同变体")
sp = []
for st in ("P", "Gyroid"):
    g = pen[pen.st == st].assign(bin=(pen[pen.st == st].rho * 20).round() / 20)
    for b, sub in g.groupby("bin"):
        if sub.v.nunique() < 2:
            continue
        sp.append(dict(structure=st, rho_bin=b, n=len(sub), En_min=sub.En.min(),
                       En_max=sub.En.max(), ratio=sub.En.max() / sub.En.min()))
sp = pd.DataFrame(sp)
print(sp.round(3).to_string(index=False))
sp.to_csv(os.path.join(HERE, "data", "variant_spread.csv"), index=False)

print()
print("=" * 84)
print("(4) 扣掉密度后的残差（Penn surf 趋势 vs 文献 n_cells=1）")


def fit_power(rho, en):
    n, lna = np.polyfit(np.log(rho), np.log(en), 1)
    return float(np.exp(lna)), float(n)


fits = {}
for st in ("P", "Gyroid"):
    g = pen[(pen.st == st) & (pen.v == "surf") & (pen.q == "ok") & pen.rho.between(0.10, 0.50)]
    a, n = fit_power(g.rho.values, g.En.values)
    rr = np.log(g.En.values) - np.log(a * g.rho.values ** n)
    fits[st] = (a, n, len(g))
    print("  {0:>7}: E/Es = {1:.4f}*rho^{2:.2f}  n={3}  rms={4:.1%}".format(
        st, a, n, len(g), float(np.sqrt((rr ** 2).mean()))))

rec = []
for _, b in lit[lit.nc == 1].iterrows():
    a, n, _ = fits[b.st]
    pred = a * b.rho ** n
    rec.append(dict(structure=b.st, rho=b.rho, bc=b.bc, E_lit=b.En,
                    E_penn_trend=pred, residual=(b.En - pred) / pred * 100,
                    rho_equiv=b.rho * (b.En / pred) ** (1 / n)))
dec = pd.DataFrame(rec)
print(dec.round(3).to_string(index=False))
dec.to_csv(os.path.join(HERE, "data", "decomposition.csv"), index=False)

print()
print("=" * 84)
print("汇总")
print("  BC 对 E 的影响：{0:.1f}% ~ +{1:.1f}%".format(bc.dE.min(), bc.dE.max()))
print("  BC 对 C44 的影响：{0:.1f}% ~ +{1:.1f}%".format(bc.dC44.min(), bc.dC44.max()))
print("  RVE 1->2 cells：E 提升 {0:.1f}%~{1:.1f}%；1->3 cells 低密度 +{2:.1f}%".format(
    rve[rve.n_cells == 2].dE_vs_1cell.min(), rve[rve.n_cells == 2].dE_vs_1cell.max(),
    rve[(rve.n_cells == 3) & (rve.t_over_L == 0.05)].dE_vs_1cell.max()))
print("  变体离散：同密度档 En 最大/最小可达 {0:.2f}x".format(sp.ratio.max()))
print("  残差（n_cells=1）：{0:.1f}% ~ {1:.1f}%".format(dec.residual.min(), dec.residual.max()))
