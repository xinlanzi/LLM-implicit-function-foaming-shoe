# -*- coding: utf-8 -*-
"""生成 data/mola2021_strut_c.csv：Molavitabrizi & Mousavi, ASME JEMT 143(2):021007 (2021)
闭式解在 rho=0.05/0.10/0.15/0.20 上求值，得 Kelvin 与 Diamond 杆系的立方刚度张量。

口径：
- 三式均按 Es 归一（C/Es 无量纲），故 Es_pa=1，写进库的是 C/Es；
- 由 (E, nu, G) 用立方<100>关系反解 C11/C12：C11+C12 = E/((1+nu)(1-2nu))，
  C12 = nu*(C11+C12)，C44=G —— 标 evidence='analytical' + note 里写明 'derived_from_E_G_nu'；
- 原文本身是数值均质化（E-B 梁单元 + 周期边界）后的曲线拟合，非一手实测，ref_string 标 'closed_form_eval'；
- 只在原文声称适用区 rho<=0.2（r/l<=0.1）取点，不外推。
"""
import csv, os, math

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "mola2021_strut_c.csv")
RHO = [0.05, 0.10, 0.15, 0.20]


def diamond(r):
    E = (11.0 / 90.0) * (r ** 3 + 300.0 * r ** 2) / (37.0 * r + 100.0)   # Eq.(58)
    nu = -0.5 * (73.0 * r - 100.0) / (37.0 * r + 100.0)
    G = (661.0 / 18.0) * r ** 2 / (147.0 * r + 100.0)
    return E, nu, G


def kelvin(r, cf=1.52):
    E = 16.975 * r ** 2 / (28.25 + 25.45 * r)                            # Eq.(60)
    nu = 0.5 * (1.0 - 0.95 * r) / (1.0 + 0.95 * r)
    G = r ** 2 / (3.0 * r + 3.33 * cf)
    return E, nu, G


def c_tensor(E, nu, G):
    S = E / ((1.0 + nu) * (1.0 - 2.0 * nu))
    C11 = S * (1.0 - nu)
    C12 = S * nu
    return C11, C12, G


HEAD = ["structure_code", "structure_name", "variant", "rho",
        "C11", "C12", "C22", "C13", "C33", "C44", "C55", "C66", "Es_pa",
        "source_id", "evidence", "topology", "strut_d_over_L", "rho_source",
        "n_cells", "bc", "bc_evidence", "test_type", "specimen_name", "E", "note"]

NOTE_COMMON = ("闭式解求值（E-B 梁 + 周期边界的数值均质化后拟合），非一手实测；"
               "C 由原文 (E, nu, G) 反解（derived_from_E_G_nu），不是原文直接报告的 C 矩阵；"
               "原文未指定基材，三式均按 Es 归一，故 Es_pa=1、C 列为 C/Es；"
               "原文材料取 nu_s=0.3，适用于 rho<=0.2 的低密度杆系")

CASES = [
    ("Diamond (strut lattice)", "Diamond (strut lattice)", "strut",
     "diamond strut (Z=4, rho=3sqrt3A/(4l^2), Eq.57)", diamond,
     "closed form: E=(11/90)Es(rho^3+300rho^2)/(37rho+100), nu=-0.5(73rho-100)/(37rho+100), G=(661/18)Es rho^2/(147rho+100) [Eq.58]",
     "ASME JEMT 2021 Eq.58 closed-form evaluated at rho grid (closed_form_eval)"),
    ("Kelvin cell (open)", "Kelvin cell (open)", "strut",
     "Kelvin/truncated octahedron strut (Z=4, rho=3A/(2sqrt2 l^2), Eq.59)", kelvin,
     "closed form: E=16.975Es rho^2/(28.25+25.45rho), nu=0.5(1-0.95rho)/(1+0.95rho), G=Es rho^2/(3rho+3.33cf), cf=1.52 [Eq.60]",
     "ASME JEMT 2021 Eq.60 closed-form evaluated at rho grid (closed_form_eval)"),
]


def main():
    rows = []
    for code, name, variant, topo, fn, law, ref in CASES:
        for r in RHO:
            E, nu, G = fn(r)
            C11, C12, C44 = c_tensor(E, nu, G)
            rows.append(dict(
                structure_code=code, structure_name=name, variant=variant,
                rho=f"{r:.4f}",
                C11=f"{C11:.8g}", C12=f"{C12:.8g}", C22=f"{C11:.8g}",
                C13=f"{C12:.8g}", C33=f"{C11:.8g}",
                C44=f"{C44:.8g}", C55=f"{C44:.8g}", C66=f"{C44:.8g}",
                Es_pa="1", source_id="SRC_MOLAVI2021", evidence="analytical",
                topology=topo, strut_d_over_L="", rho_source="designed rho grid (0.05/0.10/0.15/0.20)",
                n_cells="1", bc="kinematic_uniform (periodic, E-B beam RVE)",
                bc_evidence="stated (in-house Matlab homogenization, PBC + Hill-Mandel)",
                test_type="", specimen_name="",
                E="",
                note=NOTE_COMMON + "；原文式：" + law,
            ))

    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HEAD)
        w.writeheader()
        w.writerows(rows)
    print("wrote", OUT, len(rows))


if __name__ == "__main__":
    main()
