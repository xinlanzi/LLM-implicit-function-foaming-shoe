"""桁架/杆系层（v4）的原始数据：三条来源，全部可复算，没有一条是我编的。

来源 1 — SRC_DESHPANDE2001（解析闭式解，非仿真非实验）
  Deshpande, Fleck & Ashby, "Effective properties of the octet-truss lattice material",
  J. Mech. Phys. Solids 49 (2001) 1747-1769, Eqs.(2)(5)。
  ρ̄ = 6√2π (a/l)²；销接杆假设下有
      1/s1 = ρ̄Es/9,  1/s2 = ρ̄Es/3,  1/s3 = ρ̄Es/12
  原文另给 E33 = (ρ̄/5)Es（[111] 向，全方向最大值），本文用它做自检。
  只给刚度，没有强度——所以这只构型在库里没有 sigma_y。

来源 2 — SRC_CORNELL2016（解析，Timoshenko 梁单胞）
  arXiv:1512.07512v2 / MSEC2016-8849, "Evaluation of Cellular Solids Derived from TPMS"。
  Kelvin 格架：1/s1 = ρ̄²Es/1.681, 1/s2 = ρ̄²Es/0.826, 1/s3 = ρ̄²Es/5.095（Eq.4）。
  该文同时把 octet 复算为 ρ̄/9 与 1/(12)ρ̄Es（Eq.5），与来源 1 一致 → 两文互为交叉校验。
  Kelvin 是弯曲主导，指数 2；这是本层与 octet 构成 n=1 vs n=2 对照的关键。

来源 3 — SRC_PMC10336745（真实打印件压缩实测）
  "3D-Printed Architected Materials Inspired by Cubic Bravais Lattices" (PMC10336745)。
  单胞 l=16 mm、杆径 d=1.75 mm，PLA，单胞压缩实测：
      SC 71.05±8.23 MPa、BCC 91.43±5.19 MPa、FCC 139.8±18.4 MPa
  同批致密件压缩模量 Es = 3028±281 MPa（拉伸狗骨 3385 MPa，此处取压缩口径，与加载方式一致）。
  注意：这是 1×1×1 单胞，边界效应显著；原文 Fig.6c 显示需 >=7×7×7 阵列才进入平台区，
  所以库里 n_cells=1 且 quality 另注，不与阵列值混用。

相对密度口径
  一阶几何式（忽略节点重叠，与 Deshpande Eq.2 同口径），由 d/L 直接算：
      SC  ρ = (3π/4)(d/L)²
      BCC ρ = √3π (d/L)²
      FCC ρ = (3√2π/2)(d/L)²
  逐条标注 rho_source='geometric (d=1.75mm, L=16mm, first-order)'，不冒充原文报值。

矩阵口径
  解析解的 C 是无量纲的 C/Es，因此写入时 Es_pa=1.0，下游 Cn = C/Es 直接成立。
"""
import csv
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "truss_tensors_raw.csv")

KNOTS = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50]

HEADER = ["structure_code", "structure_name", "variant", "rho", "C11", "C12", "C22",
          "C13", "C33", "C44", "C55", "C66", "Es_pa", "source_id", "evidence",
          "topology", "strut_d_over_L", "rho_source", "n_cells", "bc", "bc_evidence",
          "test_type", "specimen_name", "E", "note"]


def cubic_C(s1, s2, s3):
    """由三个柔度分量还原 6×6 刚度（立方对称），用矩阵求逆，避免手推公式出错。"""
    S = np.zeros((6, 6))
    for i in range(3):
        for j in range(3):
            S[i, j] = s1 if i == j else -s2
    S[3, 3] = S[4, 4] = S[5, 5] = s3
    return np.linalg.inv(S)


def self_check():
    """把解析解代回去验证：E100、E111、ν、Zener 比应与原论文一致。"""
    rho = 0.2
    C = cubic_C(9 / rho, 3 / rho, 12 / rho)          # 单位：Es 已归一化
    c11, c12, c44 = C[0, 0], C[0, 1], C[3, 3]
    e100 = 1.0 / (9 / rho)
    nu = c12 / (c11 + c12)
    a = 2 * c44 / (c11 - c12)
    s1, s2, s4 = 9 / rho, 3 / rho, 12 / rho
    e111 = 1.0 / (s1 - 2 * (s1 - (-s2) - 0.5 * s4) / 3)
    print(f"[check] octet ρ={rho}: C11/C={c11 / rho:.4f} C12/C={c12 / rho:.4f} "
          f"C44/C={c44 / rho:.4f}")
    print(f"[check] E100/Es={e100:.4f} (应 0.1111)  E111/Es={e111:.4f} (应 0.2000)  "
          f"nu={nu:.4f} (应 0.3333)  A={a:.3f}")
    K = cubic_C(1.681 / rho ** 2, 0.826 / rho ** 2, 5.095 / rho ** 2)
    print(f"[check] kelvin ρ={rho}: E100/Es={1 / (1.681 / rho ** 2):.5f} "
          f"(应 0.5949)  nu={K[0, 1] / (K[0, 0] + K[0, 1]):.4f} (应 0.491)  "
          f"A={2 * K[3, 3] / (K[0, 0] - K[0, 1]):.3f}")


def analytical_rows():
    rows = []

    # ---- octet：n=1 拉伸主导 ----
    for rho in KNOTS:
        C = cubic_C(9 / rho, 3 / rho, 12 / rho)
        rows.append(dict(
            structure_code="Octet-truss", structure_name="Octet-truss", variant="strut",
            rho=round(rho, 4),
            C11=C[0, 0], C12=C[0, 1], C22=C[1, 1], C13=C[0, 2], C33=C[2, 2],
            C44=C[3, 3], C55=C[4, 4], C66=C[5, 5], Es_pa=1.0,
            source_id="SRC_DESHPANDE2001", evidence="analytical",
            topology="octet-truss (Z=12, FCC nodes)", strut_d_over_L=None,
            rho_source="closed form ρ=6√2π(a/l)² (Deshpande Eq.2)",
            n_cells=None, bc="periodic/pin-jointed struts",
            bc_evidence="stated (analytical: struts assumed pin-jointed)",
            test_type="", specimen_name="",
            note=("闭式解，无实验无仿真；矩阵为 C/Es，故 Es_pa=1。"
                  "E[100]/Es=ρ/9、E[111]/Es=ρ/5、ν=1/3、Zener A=2.0")))

    # ---- Kelvin：n=2 弯曲主导 ----
    for rho in KNOTS:
        C = cubic_C(1.681 / rho ** 2, 0.826 / rho ** 2, 5.095 / rho ** 2)
        rows.append(dict(
            structure_code="Kelvin cell (open)", structure_name="Kelvin cell (open)", variant="strut",
            rho=round(rho, 4),
            C11=C[0, 0], C12=C[0, 1], C22=C[1, 1], C13=C[0, 2], C33=C[2, 2],
            C44=C[3, 3], C55=C[4, 4], C66=C[5, 5], Es_pa=1.0,
            source_id="SRC_CORNELL2016", evidence="analytical",
            topology="tetrakaidecahedron open cell (Z=4-ish, bending)", strut_d_over_L=None,
            rho_source="closed form ρ=(3/(2√2))(a/l²) (Cornell Table 1)",
            n_cells=None, bc="periodic (unit-cell stiffness matrix)",
            bc_evidence="stated (Vigliotti & Pasini multiscale analysis)",
            test_type="", specimen_name="",
            note=("闭式解（Timoshenko 梁单胞），矩阵为 C/Es。E/Es=0.5949ρ²、ν=0.491；"
                  "与 Warren & Kraynik 1997 的 Kelv 值一致")))

    return rows


def experimental_rows():
    """打印单胞实测。ρ 由 d/L 一阶几何式反算，不用原文图读数。"""
    d, L = 1.75, 16.0
    q = (d / L) ** 2
    es = 3028e6                     # 同批致密件压缩模量（与加载方式一致）
    specs = [
        ("BCC (body-centered cubic)", "BCC (body-centered cubic)", np.sqrt(3) * np.pi * q, 91.43, 5.19),
        ("FCC (face-centered cubic)", "FCC (face-centered cubic)", (3 * np.sqrt(2) * np.pi / 2) * q, 139.8, 18.4),
    ]
    rows = []
    for code, name, rho, e_mpa, sd in specs:
        rows.append(dict(
            structure_code=code, structure_name=name, variant="strut",
            rho=round(rho, 4),
            C11="", C12="", C22="", C13="", C33="", C44="", C55="", C66="",
            Es_pa=es, source_id="SRC_PMC10336745", evidence="experiment",
            topology=name, strut_d_over_L=round(d / L, 4),
            rho_source="geometric (d=1.75 mm, L=16 mm, first-order, node overlap ignored)",
            n_cells=1, bc="experiment (uniaxial compression, quasi-static)",
            bc_evidence="stated (compression between platens)",
            test_type="quasi-static compression", specimen_name=name.split(" ")[0], E=e_mpa * 1e6,

            note=(f"单胞实测 E={e_mpa}±{sd} MPa（E 列已换算为 Pa 入库），致密件 Es=3028 MPa → E/Es={e_mpa / (es / 1e6):.4f}；"
                  "1×1×1 单胞有边界效应，原文需 >=7×7×7 才进平台区")))
    return rows


def main():
    self_check()
    rows = analytical_rows() + experimental_rows()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(HEADER)
        for r in rows:
            out = []
            for h in HEADER:
                v = r.get(h, "")
                out.append("" if v is None else (f"{v:.6g}" if isinstance(v, (int, float)) and v != "" else v))
            w.writerow(out)
    print(f"written {len(rows)} rows -> {OUT}")


if __name__ == "__main__":
    main()
