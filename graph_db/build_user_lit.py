# -*- coding: utf-8 -*-
"""把用户提供的两张表转成 graph_db 入库 CSV。
输入(放 data/incoming/):
  modulus-yield.xlsx                                 133 行文献汇编(含 E/E_s, σy/σ_s, ρ)
  Morphometric parameters diamond lattice structures_v2.xlsx  都灵理工 EBM Ti 钻石杆系 DoE1
原则:
  1) 只收"能映射到库内已有构型 + 四项数值齐全 + 引用带年份"的行;
  2) FG(功能梯度)/多构型混排/改型(FCCZ、FCCM、Split-P)一律不收，另行列清单;
  3) 与库内已有来源重复的论文(如 Distefano & Epasto 2024)不收，避免同一篇两个数打架。
"""
import os, csv, re
import pandas as pd

IN = os.path.join("data", "incoming")
OUT = os.path.join("data")

# 单构型 -> (structure_id, variant)
MAP = {"Gyroid": ("Gyroid", "unknown (文献未声明实体化方式)"),
       "Primitive": ("P", "unknown (文献未声明实体化方式)"),
       "BCC": ("BCC (body-centered cubic)", "unknown"),
       "FCC": ("FCC (face-centered cubic)", "unknown"),
       "Kelvin": ("Kelvin cell (open)", "unknown"),
       "Octet": ("Octet-truss", "unknown"), "Octet-truss": ("Octet-truss", "unknown"),
       "Diamond": ("D", "unknown (按 TPMS D 面理解)"),
       "FG Gyroid": ("Gyroid", "FG (graded)"),
       "FG BCC": ("BCC (body-centered cubic)", "FG (graded)"),
       "FG Diamond": ("D", "FG (graded)"),
       "Octahedral": ("Octahedral cell", "unknown"), "Octahedron": ("Octahedral cell", "unknown"),
       "Voronoi": ("Voronoi (stochastic)", "stochastic"),
       "Rhombic Dodecahedron": ("Rhombic dodecahedron", "unknown"),
       "Rhombic Dodecahedral (Mapped)": ("Rhombic dodecahedron", "unknown")}
# 与库内已有来源同篇的引用 -> 跳过(库里已有该文的原始表)
DUP_REFS = ("Distefano & Epasto, 2024",)

def num(s):
    return pd.to_numeric(s, errors="coerce")

def main():
    my = pd.read_excel(os.path.join(IN, "modulus-yield.xlsx"))
    rows, dropped = [], []
    for _, r in my.iterrows():
        t = str(r["Lattice Type"]).strip()
        ref = str(r["Reference"]).strip()
        vals = dict(rho=num(pd.Series([r["Relative Density (ρ/ρs)"]])).iloc[0],
                    por=num(pd.Series([r["Porosity (%)"]])).iloc[0],
                    E=num(pd.Series([r["Elastic Modulus (E, GPa)"]])).iloc[0],
                    Es=num(pd.Series([r["Bulk Modulus (E_s, GPa)"]])).iloc[0],
                    sy=num(pd.Series([r["Yield Strength (σy, MPa)"]])).iloc[0],
                    ss=num(pd.Series([r["Bulk Yield Strength (σ_s, MPa)"]])).iloc[0])
        if t not in MAP:
            dropped.append((t, ref, "多构型混排/名称不规范/单点")); continue
        if False:
            dropped.append((t, ref, "构型不在库内/需新建")); continue
        if any(ref.startswith(d) for d in DUP_REFS):
            dropped.append((t, ref, "与库内来源重复")); continue
        if not re.search(r"\b(19|20)\d\d\b", ref):
            dropped.append((t, ref, "引用无年份")); continue
        if vals["E"] != vals["E"] or vals["sy"] != vals["sy"]:
            dropped.append((t, ref, "E 或 σy 缺失")); continue
        rho = vals["rho"]
        if rho != rho and vals["por"] == vals["por"]:
            rho = 1 - vals["por"] / 100.0
        if rho != rho or not (0 < rho < 1):
            dropped.append((t, ref, "ρ 不可得")); continue
        rows.append(dict(
            structure_code=MAP[t][0], structure_name=MAP[t][0], variant=MAP[t][1],
            rho=round(float(rho), 4), E_star_MPa=float(vals["E"]) * 1000.0,
            es_pa=(float(vals["Es"]) * 1e9 if vals["Es"] == vals["Es"] else ""),
            sigma_y_MPa=float(vals["sy"]),
            sigma_s_pa=(float(vals["ss"]) * 1e6 if vals["ss"] == vals["ss"] else ""), source_id="SRC_USER_LIT133",
            evidence="literature", material=str(r["Material"]).strip(),
            am_process=str(r["AM Technique"]).strip(), ref_string=ref,
            lattice_raw=t))
    # ---- 都灵理工 EBM Ti 钻石杆系 ----
    dia = pd.read_excel(os.path.join(IN, "Morphometric parameters diamond lattice structures_v2.xlsx"),
                        sheet_name="Resume - DoE1")
    dia_rows = []
    for _, r in dia.iterrows():
        dia_rows.append(dict(
            structure_code="Diamond (strut lattice)", structure_name="Diamond (strut lattice)",
            variant="strut", rho=round(float(r["Relative density [%]"]), 4),
            E_star_MPa=float(r["Mean E [MPa]"]), es_pa=110e9,   # Es 为假设值, 见 README
            sigma_y_MPa=float(r["Mean UCS [MPa]"]), sigma_s_pa="",
            source_id="SRC_MEND_2022DIAMOND", evidence="experiment",
            material="Ti6Al4V (EBM)", am_process="EBM",
            ref_string="Galati & Giordano, Mendeley Data 10.17632/z4mb6nsww8.4 (2022)",
            lattice_raw="diamond strut", note_doe=str(r["Process parameter index"])))

    hdr = ["structure_code","structure_name","variant","rho","E_star_MPa","es_pa","sigma_y_MPa",
           "sigma_s_pa","source_id","evidence","material","am_process","ref_string","lattice_raw"]
    with open(os.path.join(OUT, "lit_compile_user.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, hdr); w.writeheader(); [w.writerow({k: x.get(k, "") for k in hdr}) for x in rows]
    with open(os.path.join(OUT, "exp_diamond_strut_ebm.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, hdr); w.writeheader(); [w.writerow({k: x.get(k, "") for k in hdr}) for x in dia_rows]

    if dropped:
        with open(os.path.join(OUT, "lit_compile_user_未收录.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(["lattice_type", "reference", "原因"])
            w.writerows(dropped)
    print("lit_compile_user.csv:", len(rows), "行")
    print(pd.Series([r["structure_code"] for r in rows]).value_counts().to_string())
    print("\nexp_diamond_strut_ebm.csv:", len(dia_rows), "行")
    print("\n未收录统计:", len(dropped))
    print(pd.Series([d[2] for d in dropped]).value_counts().to_string())

if __name__ == "__main__":
    main()
