# -*- coding: utf-8 -*-
"""第二个数据源：文献 Table 3 全量转录（已拿到原始 PDF，补齐被截断的行）。

来源：Jorge, R.N.; Belinha, J. et al., "Multiscale Homogenization Techniques for TPMS
      Foam Material for Biomedical Structural Applications", Bioengineering 2023, 10, 515.
      DOI 10.3390/bioengineering10050515（PMC10215532），Table 3 全文。
实体材料 Es = 3000 MPa（=3.0e9 Pa），ν = 0.3；几何为 sheet 型，壁厚 t 沿法向双向偏移 t/2。
相对密度（同文 Figure 4 拟合，R²=0.9991 / 1.0）：ρ = 2.868·(t/L) Gyroid，2.348·(t/L) Primitive。

Table 3 实际包含 17 行，比网页版多出：
  - Primitive 低密度的 periodic 行（网页版缺失）
  - Gyroid 中/高密度的 periodic 行（网页版被截断）
  - Gyroid 2 cells / 3 cells 的 RVE 尺寸收敛数据（这是"单胞数量"效应的直接证据）
"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "lit_tensors_raw.csv")
ES_PA = 3.0e9          # 3 000 MPa

# (structure_name, code, t/L, rho_factor, n_cells, bc, E*, nu, C11, C12, C44, AH=Zener)
ROWS = [
    # ---- Schwarz Primitive, 1 unit cell ----
    ("Schwarz Primitive", "P", 0.05, 2.348, 1, "kinematic_uniform",  61.83179, 0.405701,  138.6081,  94.62162,  48.49176, 2.204851),
    ("Schwarz Primitive", "P", 0.05, 2.348, 1, "periodic",            61.75457, 0.405275,  137.9524,  94.0076,   63.79892, 2.903592),
    ("Schwarz Primitive", "P", 0.15, 2.348, 1, "kinematic_uniform", 327.7807,  0.350119,  526.3416, 283.5624,  198.3359,  1.633879),
    ("Schwarz Primitive", "P", 0.15, 2.348, 1, "periodic",          326.2036,  0.349605,  522.6321, 280.929,   222.1894,  1.838532),
    ("Schwarz Primitive", "P", 0.25, 2.348, 1, "kinematic_uniform", 818.1541,  0.305750, 1119.694,  493.1158,  396.8583,  1.266748),
    ("Schwarz Primitive", "P", 0.25, 2.348, 1, "periodic",          812.4441,  0.305092, 1109.737,  487.2183,  423.5954,  1.360908),
    # ---- Gyroid, 1 unit cell ----
    ("Gyroid", "Gyroid", 0.05, 2.868, 1, "kinematic_uniform",  113.7596, 0.300448,  153.3305,  65.85327,  39.45371, 0.902034),
    ("Gyroid", "Gyroid", 0.05, 2.868, 1, "periodic",           155.2857, 0.326205,  226.9771, 109.8868,   65.58988, 1.120330),
    ("Gyroid", "Gyroid", 0.15, 2.868, 1, "kinematic_uniform",  560.7722, 0.278805,  714.874,  276.3613,  232.5266, 1.060524),
    ("Gyroid", "Gyroid", 0.15, 2.868, 1, "periodic",           608.784,  0.295178,  808.7353, 338.6964,  275.3023, 1.171402),
    ("Gyroid", "Gyroid", 0.25, 2.868, 1, "kinematic_uniform", 1243.97,  0.270049, 1554.597,  575.1302,  519.8329, 1.061461),
    ("Gyroid", "Gyroid", 0.25, 2.868, 1, "periodic",          1314.799, 0.277671, 1671.664,  642.6045,  572.3806, 1.112434),
    # ---- Gyroid, 2 unit cells per side (RVE 尺寸收敛) ----
    ("Gyroid", "Gyroid", 0.05, 2.868, 2, "kinematic_uniform",  127.534,  0.308422,  175.9314,  78.45974,  47.83487, 0.981510),
    ("Gyroid", "Gyroid", 0.15, 2.868, 2, "kinematic_uniform",  578.4656, 0.283865,  746.4448, 295.8789,  252.1427,  1.119230),
    ("Gyroid", "Gyroid", 0.25, 2.868, 2, "kinematic_uniform", 1292.918,  0.270515, 1617.423,  599.7905,  555.19810, 1.091160),
    # ---- Gyroid, 3 unit cells per side ----
    ("Gyroid", "Gyroid", 0.05, 2.868, 3, "kinematic_uniform",  142.8026, 0.312171,  199.2662,  90.43695,  57.86529, 1.063414),
    ("Gyroid", "Gyroid", 0.15, 2.868, 3, "kinematic_uniform",  622.4885, 0.285833,  807.1683, 323.0553,  274.9201, 1.135768),
]

HEADER = ["structure_name", "structure_code", "variant", "t_over_L", "n_cells", "rho",
          "level_set", "bc", "E_star_MPa", "nu", "C11", "C12", "C22", "C13", "C33",
          "C44", "C55", "C66", "E", "G", "K", "zener", "E_max", "E_min", "E_aniso_ratio",
          "Es_pa", "source_id", "evidence", "density_class"]


def density_class(tl):
    return "low" if tl <= 0.05 else ("medium" if tl <= 0.15 else "high")


def main():
    out = []
    for (name, code, tl, fac, ncells, bc, e_star, nu, c11, c12, c44, z) in ROWS:
        rho = round(fac * tl, 4)
        mpa = 1e6                      # 文献表单位是 MPa，统一换算成 Pa
        out.append({
            "structure_name": name, "structure_code": code, "variant": "surf",
            "t_over_L": tl, "n_cells": ncells, "rho": rho, "level_set": "",
            "bc": bc, "E_star_MPa": e_star, "nu": nu,
            "C11": c11 * mpa, "C12": c12 * mpa, "C22": c11 * mpa,
            "C13": c12 * mpa, "C33": c11 * mpa,
            "C44": c44 * mpa, "C55": c44 * mpa, "C66": c44 * mpa,
            "E": e_star * mpa, "G": c44 * mpa, "K": (c11 + 2 * c12) / 3.0 * mpa,
            "zener": z,
            "E_max": "", "E_min": "", "E_aniso_ratio": "",
            "Es_pa": ES_PA, "source_id": "SRC_BIOE2023", "evidence": "literature",
            "density_class": density_class(tl),
        })
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HEADER)
        w.writeheader()
        w.writerows(out)
    print(f"written {len(out)} rows -> {OUT}")


if __name__ == "__main__":
    main()
