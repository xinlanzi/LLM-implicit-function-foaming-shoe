# -*- coding: utf-8 -*-
"""标记上游数据集中被复制的 exo 表（同一份刚度矩阵挂在两个不同构型名下）。

发现：Neovius/Lidinoid、Y/W、OCTO/Schwarz Primitive 的 exo_C 在原始 h5 中逐位相同，
是上游生成流程的缺陷。这里只做标记，不删数据。
"""
import os

import kuzu
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
raw = pd.read_csv(os.path.join(HERE, "data", "tpms_tensors_raw.csv"))
raw["key"] = raw[["C11", "C12", "C44", "E", "volume_fraction"]].round(8).astype(str).agg("|".join, axis=1)

dup_keys = raw[raw.duplicated("key", keep=False)].key.unique()
dup = raw[raw.key.isin(dup_keys)]
print("duplicate groups:", len(dup_keys), "rows:", len(dup))
print(dup.groupby("structure_name").size().to_string())

conn = kuzu.Connection(kuzu.Database(os.path.join(HERE, "tpms_graph.kuzu")))

# 用 (structure_code, family, specimen_index, rho) 定位；四元组在库内唯一
n = 0
for _, r in dup.iterrows():
    q = """
    MATCH (s:Specimen)
    WHERE s.structure_id = $st AND s.variant = $fam
      AND s.source = 'SRC_PENNSTATE'
      AND abs(s.rho - $rho) < 1e-4
    SET s.quality = 'upstream_duplicate'
    RETURN count(s)
    """
    n += conn.execute(q, {"st": r.structure_code, "fam": r.family, "rho": float(r.volume_fraction)}).get_as_df().iloc[0, 0]
print("flagged:", n)

q = """
MATCH (s:Specimen) RETURN s.quality AS q, count(*) AS n ORDER BY n DESC
"""
print(conn.execute(q).get_as_df().to_string(index=False))
