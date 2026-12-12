"""建库并跑验证查询。

默认数据库路径是 graph_db/tpms_graph.kuzu。目标路径已存在时拒绝覆盖；
只有显式传入 --force 才会移除该路径及 Kùzu sidecar 后重建。
"""
import argparse
import os
import shutil

import kuzu

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.path.join(HERE, "tpms_graph.kuzu")
SCHEMA = os.path.join(HERE, "schema.cypher")

DDL = [
    """CREATE NODE TABLE Structure(id STRING, kb_id STRING, name STRING, zh_name STRING,
        family STRING, equation STRING, deformation_regime STRING, rho_formula STRING, n_specimen INT64, PRIMARY KEY (id))""",
    """CREATE NODE TABLE Specimen(id STRING, structure_id STRING, variant STRING, rho DOUBLE,
        rho_knot DOUBLE, level_set DOUBLE, symmetry STRING, source STRING,
        evidence STRING, measured BOOL, bc STRING, bc_evidence STRING, n_cells INT64,
        density_class STRING, t_over_L DOUBLE, test_type STRING,
        wall_mm DOUBLE, cell_mm DOUBLE, porosity_pct DOUBLE, specimen_name STRING,
        sigma_y_mpa DOUBLE, sigma_norm DOUBLE,
        topology STRING, strut_d_over_L DOUBLE, rho_source STRING,
        material STRING, am_process STRING, ref_string STRING, e_star_mpa DOUBLE,
        es_source STRING, es_assumed BOOL, es_basis STRING, graded_approx BOOL, entity_unknown BOOL,
        extrapolated BOOL,
        sea_j_per_g DOUBLE, sea_strain_from STRING, sea_rho_basis STRING, sea_integral_to STRING, f_max_kn DOUBLE,
        quality STRING, PRIMARY KEY (id))""",
    """CREATE NODE TABLE GA_Rule(id STRING, structure STRING, source_id STRING, label STRING,
        C_E DOUBLE, n_E DOUBLE, C_sigma DOUBLE, m_sigma DOUBLE, rho_min DOUBLE, rho_max DOUBLE,
        rho_range_source STRING,
        sigma_s_pa DOUBLE, n_points INT64, rms_rel DOUBLE, fit_method STRING, note STRING, PRIMARY KEY (id))""",
    """CREATE NODE TABLE Tensor(id STRING, specimen_id STRING, symmetry STRING, evidence STRING,
        C11n DOUBLE, C12n DOUBLE, C44n DOUBLE, C13n DOUBLE, C33n DOUBLE, En DOUBLE, nu DOUBLE,
        zener DOUBLE, En_max DOUBLE, En_min DOUBLE, aniso_ratio DOUBLE, E_hill DOUBLE,
        E_ref_pa DOUBLE, PRIMARY KEY (id))""",
    "CREATE NODE TABLE Family(name STRING, PRIMARY KEY (name))",
    "CREATE NODE TABLE SymmetryClass(name STRING, PRIMARY KEY (name))",
    """CREATE NODE TABLE Source(id STRING, title STRING, url STRING, doi STRING, kind STRING,
        evidence_type STRING, method STRING, verified_experiment STRING, note STRING,
        PRIMARY KEY (id))""",
    "CREATE REL TABLE INSTANCE_OF(FROM Specimen TO Structure)",
    "CREATE REL TABLE HAS_TENSOR(FROM Specimen TO Tensor)",
    "CREATE REL TABLE BELONGS_TO(FROM Structure TO Family)",
    "CREATE REL TABLE HAS_SYMMETRY(FROM Structure TO SymmetryClass)",
    "CREATE REL TABLE DATA_FROM(FROM Tensor TO Source)",
    "CREATE REL TABLE VALIDATES(FROM Specimen TO Specimen, residual DOUBLE, metric STRING, kind STRING, rho DOUBLE, En_exp DOUBLE, En_sim DOUBLE, rho_gap_rel DOUBLE)",
    "CREATE REL TABLE GA_APPLIES_TO(FROM GA_Rule TO Structure)",
    "CREATE REL TABLE GA_FROM(FROM GA_Rule TO Source)",
    "CREATE REL TABLE MATCHED_AT_RHO(FROM Specimen TO Specimen, delta DOUBLE, dstiff DOUBLE)",
    "CREATE REL TABLE SIMILAR_TO(FROM Tensor TO Tensor, dist DOUBLE)",
    "CREATE REL TABLE COMPARABLE_AT_RHO(FROM Specimen TO Specimen, delta DOUBLE, den DOUBLE, cross_variant BOOL, material_mismatch BOOL, es_mismatch BOOL, es_kind_a STRING, es_kind_b STRING, var_a STRING, var_b STRING, scalar_only BOOL)",
]

COPIES = [
    ("Structure", "nodes_structure.csv"),
    ("Specimen", "nodes_specimen.csv"),
    ("Tensor", "nodes_tensor.csv"),
    ("Family", "nodes_family.csv"),
    ("SymmetryClass", "nodes_symmetry.csv"),
    ("Source", "nodes_source.csv"),
    ("GA_Rule", "nodes_ga_rule.csv"),
    ("INSTANCE_OF", "edges_instance_of.csv"),
    ("HAS_TENSOR", "edges_has_tensor.csv"),
    ("BELONGS_TO", "edges_belongs_to.csv"),
    ("HAS_SYMMETRY", "edges_has_symmetry.csv"),
    ("DATA_FROM", "edges_data_from.csv"),
    ("VALIDATES", "edges_validates.csv"),
    ("MATCHED_AT_RHO", "edges_matched_at_rho.csv"),
    ("SIMILAR_TO", "edges_similar_to.csv"),
    ("COMPARABLE_AT_RHO", "edges_comparable_at_rho.csv"),
    ("GA_APPLIES_TO", "edges_ga_applies_to.csv"),
    ("GA_FROM", "edges_ga_from.csv"),
]

QUERIES = {
    "① 节点/关系计数": """
        MATCH (n) RETURN count(*) AS nodes
    """,
    "② 各构型的样件数量": """
        MATCH (s:Specimen)-[:INSTANCE_OF]->(st:Structure)
        RETURN st.name AS structure, count(*) AS n
        ORDER BY n DESC LIMIT 20
    """,
    "③ ρ≈0.20 时最接近各向同性的 sheet 构型": """
        MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor)
        WHERE s.variant = 'surf' AND abs(s.rho - 0.20) < 0.02
        RETURN s.structure_id AS structure, round(s.rho,3) AS rho,
               round(t.En,4) AS E_norm, round(t.zener,3) AS zener
        ORDER BY abs(t.zener - 1.0) ASC LIMIT 10
    """,
    "④ 给定 ρ=0.20 时比 Gyroid(sheet) 更硬的构型": """
        MATCH (g:Specimen)-[:INSTANCE_OF]->(gs:Structure {name:'Gyroid'}),
              (g)-[:HAS_TENSOR]->(gt:Tensor)
        WHERE g.variant='surf' AND abs(g.rho-0.20)<0.02
        MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor)
        WHERE s.variant='surf' AND abs(s.rho-0.20)<0.02 AND s.structure_id<>'Gyroid'
        RETURN s.structure_id AS structure, round(s.rho,3) AS rho,
               round(t.En,4) AS E_norm, round(gt.En,4) AS gyroid_E, round(t.zener,3) AS zener
        ORDER BY t.En DESC LIMIT 10
    """,
    "⑤ 同体积分数档的跨构型配对（走 MATCHED_AT_RHO 边）": """
        MATCH (a:Specimen)-[r:MATCHED_AT_RHO]->(b:Specimen)
        RETURN a.structure_id AS from_structure, b.structure_id AS to_structure,
               count(*) AS n, round(avg(r.delta),4) AS avg_delta
        ORDER BY n DESC LIMIT 8
    """,
    "⑤b 跨变体同密度比较（走 COMPARABLE_AT_RHO；默认排除 Es 口径不一致的对）": """
        MATCH (a:Specimen)-[r:COMPARABLE_AT_RHO]-(b:Specimen)
        WHERE NOT r.es_mismatch
        RETURN a.structure_id AS s_a, a.variant AS var_a, round(a.rho,3) AS rho_a,
               b.structure_id AS s_b, b.variant AS var_b, round(b.rho,3) AS rho_b,
               round(r.den,3) AS E_gap_rel, r.material_mismatch AS mat_mismatch
        ORDER BY r.den DESC LIMIT 10
    """,
    "⑤c Es 口径不一致、因而被 ⑤b 排除的跨变体对（留着复核，不当结论用）": """
        MATCH (a:Specimen)-[r:COMPARABLE_AT_RHO]-(b:Specimen)
        WHERE r.es_mismatch
        RETURN count(*) AS pairs, a.es_source AS es_a, b.es_source AS es_b
        ORDER BY pairs DESC LIMIT 6
    """,
    "⑥ 证据类型审计 · 样件": """
        MATCH (s:Specimen) RETURN s.evidence AS evidence, count(*) AS n
    """,
    "⑥b 证据类型审计 · 张量": """
        MATCH (t:Tensor) RETURN t.evidence AS evidence, count(*) AS n
    """,
    "⑥c 数据来源的自述": """
        MATCH (s:Source) RETURN s.id AS id, s.evidence_type AS evidence_type,
               s.method AS method, s.verified_experiment AS verified
    """,
    "⑦ 只看实验数据（真实试验件）": """
        MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor)
        WHERE s.evidence = 'experiment'
        RETURN s.structure_id AS structure, round(s.rho,3) AS rho, round(t.En,4) AS E_norm,
               s.test_type AS test, s.wall_mm AS wall_mm, s.cell_mm AS cell_mm
        ORDER BY t.En DESC LIMIT 12
    """,
    "⑧ 实验 vs 仿真的配对残差（VALIDATES 边，按 kind 分开）": """
        MATCH (a:Specimen)-[r:VALIDATES]->(b:Specimen)
        RETURN r.kind AS kind, a.structure_id AS structure, round(a.rho,3) AS rho_exp,
               round(r.rho_gap_rel,3) AS rho_gap_rel, round(r.En_exp,4) AS E_exp,
               round(r.En_sim,4) AS E_sim, round(r.residual*100,1) AS err_pct
        ORDER BY kind, rho_exp DESC
    """,
    "⑨ 强度维：实测屈服强度与归一化（σ*/σs）": """
        MATCH (s:Specimen)
        WHERE s.source = 'SRC_BIOE2022TI'
        RETURN s.structure_id AS structure, round(s.rho,3) AS rho, s.specimen_name AS sp,
               s.evidence AS evid, s.sigma_y_mpa AS sigma_y_MPa,
               round(s.sigma_norm,4) AS sigma_norm
        ORDER BY s.rho DESC, evid DESC
    """,
    "⑩ 图里的 Gibson–Ashby 规则（刚度维 + 强度维，带拟合可信度）": """
        MATCH (g:GA_Rule)
        RETURN g.id AS id, g.C_E AS C_E, g.n_E AS n_E, g.C_sigma AS C_sigma,
               g.m_sigma AS m_sigma, g.rho_min AS rho_lo, g.rho_max AS rho_hi,
               g.n_points AS npts, round(g.rms_rel*100,1) AS rms_pct, g.fit_method AS method
        ORDER BY id
    """,
    "⑫ 只返回在指定 ρ 上「有效」的规则（超出适用区间不给你外推）": """
        MATCH (g:GA_Rule)
        WHERE g.rho_min IS NOT NULL AND g.rho_min <= 0.20 AND g.rho_max >= 0.20
        RETURN g.id AS usable_rule, g.rho_min AS rho_lo, g.rho_max AS rho_hi,
               round(g.C_E * pow(0.20, g.n_E), 4) AS E_over_Es_at_rho020
        ORDER BY E_over_Es_at_rho020 DESC
    """,
    "⑫b 区间未声明、因此进不了 ⑫ 的规则（不猜区间，但也不藏起来）": """
        MATCH (g:GA_Rule) WHERE g.rho_min IS NULL OR g.rho_max IS NULL
        RETURN g.id AS rule, g.structure AS structure, g.n_E AS n_E,
               g.rho_range_source AS rho_range_source
        ORDER BY rule
    """,
    "⑬ 同一 ρ≈0.2 上跨族对比：TPMS 曲面 vs 桁架（默认排除 Es 假设值 / 外推点）": """
        MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor)
        WHERE s.rho >= 0.19 AND s.rho <= 0.21 AND t.En > 0
          AND NOT s.es_assumed AND NOT s.extrapolated
        RETURN s.structure_id AS structure, s.variant AS variant, s.evidence AS evidence,
               round(s.rho,3) AS rho, round(t.En,4) AS E_over_Es,
               round(t.zener,3) AS zener, round(t.aniso_ratio,2) AS E_max_over_min,
               round(t.C11n,4) AS C11n_norm
        ORDER BY E_over_Es DESC
    """,
    "⑬b 被 ⑬ 排除掉的点（Es 假设值 / GA 区间外外推），单列出来便于复核": """
        MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor)
        WHERE t.En > 0 AND (s.es_assumed OR s.extrapolated)
        RETURN s.structure_id AS structure, round(s.rho,3) AS rho,
               s.es_source AS es_source, s.extrapolated AS extrapolated,
               round(t.En,4) AS E_over_Es
        ORDER BY structure, rho
    """,
    "⑬c 同 ⑬ 的 ρ 窗口，但只保留两端都有完整刚度张量的对（能比各向异性，不只比标量 E）": """
        MATCH (a:Specimen)-[r:COMPARABLE_AT_RHO]->(b:Specimen)
        WHERE NOT r.scalar_only AND NOT r.es_mismatch
          AND NOT a.es_assumed AND NOT a.extrapolated
          AND NOT b.es_assumed AND NOT b.extrapolated
        RETURN a.structure_id AS s_a, a.variant AS var_a, round(a.rho,3) AS rho_a,
               b.structure_id AS s_b, b.variant AS var_b, round(b.rho,3) AS rho_b,
               round(r.den,3) AS E_gap_rel, r.cross_variant AS cross_variant,
               r.material_mismatch AS mat_mismatch
        ORDER BY r.den DESC LIMIT 15
    """,
    "⑭ 桁架层：解析解 / 实测 / 仿真 三类证据分开看": """
        MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor)
        WHERE s.variant = 'strut'
        RETURN s.evidence AS evidence, s.structure_id AS structure,
               count(s) AS n_specimen, round(min(s.rho),3) AS rho_lo,
               round(max(s.rho),3) AS rho_hi, round(max(t.En),4) AS max_E_over_Es
        ORDER BY evidence, structure
    """,
    "⑮ Metals 2024 比吸能 SEA（J/g）：按胞元尺寸与密度排序": """
        MATCH (s:Specimen)
        WHERE s.source = 'SRC_METALS2024' AND s.sea_j_per_g IS NOT NULL
        RETURN s.specimen_name AS specimen, s.cell_mm AS cell_mm, round(s.rho,4) AS rho,
               s.f_max_kn AS f_max_kn, s.sigma_y_mpa AS sigma_max_MPa,
               round(s.sea_j_per_g,2) AS sea_j_per_g, s.sea_strain_from AS strain_from,
               s.sea_rho_basis AS rho_basis, s.sea_integral_to AS integral_to
        ORDER BY s.cell_mm, s.rho
    """,
    "⑪ 规则 → 构型 / 来源（走两条新边）": """
        MATCH (g:GA_Rule)-[:GA_APPLIES_TO]->(st:Structure)
        OPTIONAL MATCH (g)-[:GA_FROM]->(src:Source)
        RETURN g.id AS rule, st.name AS structure, src.id AS source,
               src.evidence_type AS evidence
        ORDER BY rule
    """,
}


def prepare_db_path(db_path, force=False):
    """准备数据库目标；不带 force 时绝不覆盖已有目标或 sidecar。"""
    db_path = os.path.abspath(os.path.expanduser(db_path))
    existing = [p for p in (db_path, db_path + ".wal", db_path + ".lock")
                if os.path.exists(p)]
    if existing and not force:
        raise FileExistsError(
            "数据库目标或 Kùzu sidecar 已存在，未作修改："
            + ", ".join(existing)
            + "。如确认要重建，请显式传入 --force。"
        )
    if force:
        for path in existing:
            if os.path.isdir(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
    return db_path


def main(argv=None):
    parser = argparse.ArgumentParser(description="从 graph CSV 建立 Kùzu 数据库")
    parser.add_argument("--db-path", default=DEFAULT_DB,
                        help=f"数据库路径（默认：{DEFAULT_DB}）")
    parser.add_argument("--force", action="store_true",
                        help="显式删除 --db-path 已存在的数据库及 sidecar 后重建")
    args = parser.parse_args(argv)
    try:
        db_path = prepare_db_path(args.db_path, force=args.force)
    except FileExistsError as exc:
        parser.error(str(exc))

    db = kuzu.Database(db_path)
    conn = kuzu.Connection(db)
    for ddl in DDL:
        conn.execute(ddl)
    for table, fname in COPIES:
        path = os.path.join(HERE, "data", "graph", fname).replace("\\", "/")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            n_rows = sum(1 for _ in fh) - 1
        if n_rows <= 0:                 # 预留的空表（如 VALIDATES）跳过 COPY
            continue
        conn.execute(f"COPY {table} FROM '{path}' (HEADER=true, PARALLEL=false)")
    print("DB built at", db_path)

    for title, q in QUERIES.items():
        print("\n" + title)
        try:
            res = conn.execute(q)
            df = res.get_as_df()
            print(df.to_string(index=False))
        except Exception as exc:  # noqa: BLE001
            print("FAILED:", exc)


if __name__ == "__main__":
    main()
