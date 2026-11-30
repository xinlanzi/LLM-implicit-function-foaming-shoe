# -*- coding: utf-8 -*-
"""第三个数据源：真实压缩实验数据（不是仿真）。

来源：Mechanical Characterisation and Numerical Modelling of TPMS-Based Gyroid and
      Diamond Ti6Al4V Scaffolds for Bone Implants, Bioengineering 2022, 9(10):504
      DOI 10.3390/bioengineering9100504（开源，PMC9598079）

为什么选这一篇：
  - 同时给出 ① 实测基材模量（35.77 GPa，致密打印 Ti6Al4V 实测）
           ② 每个试件的孔隙率
           ③ 实测压缩模量
           ④ 同几何的自家 FE 结果
    四样齐全才能做"实验 vs 仿真"配对（VALIDATES 边）。
  - 几何：sheet 型 TPMS，壁厚统一 0.3 mm，单胞 1.8~2.8 mm，等厚法向偏移。

字段约定：
  rho = 1 - porosity/100（几何相对密度，不是材料密度）
  En  = E / Es，Es = 35.77 GPa（该文实测值，不要用锻造钛的 110 GPa）
  实验组 evidence='experiment'(measured=true)；同文 FE 组 evidence='simulation'
  t_over_L = 壁厚/单胞边长 —— 同 rho 下壁越细长越软，这个量必须入库
"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "exp_ti_raw.csv")
ES_PA = 35.77e9        # 该文实测：致密增材制造 Ti6Al4V 压缩模量
SIG_S_PA = 1012e6      # 该文实测：致密件屈服强度（0.2% offset）
SID = "SRC_BIOE2022TI"

# (结构名, code, 试件, 壁厚mm, 单胞mm, 孔隙率%, 实测E_GPa, 同文FE_E_GPa, 实测屈服MPa, FE屈服MPa)
ROWS = [
    ("Gyroid", "Gyroid", "G600",  0.3, 1.808, 54.0,  8.46,  9.54, 181, 179),
    ("Gyroid", "Gyroid", "G800",  0.3, 2.208, 62.0,  6.81,  6.96, 108, 133),
    ("Gyroid", "Gyroid", "G1000", 0.3, 2.608, 67.4,  5.69,  5.39,  94, 105),
    ("Schwarz Diamond", "D", "D800",  0.3, 2.195, 52.7, 10.22, 10.78, 199, 183),
    ("Schwarz Diamond", "D", "D900",  0.3, 2.400, 56.4,  9.37,  9.89, 159, 170),
    ("Schwarz Diamond", "D", "D1100", 0.3, 2.811, 62.2,  7.59,  8.06, 134, 144),
]

HEADER = ["structure_name", "structure_code", "variant", "n_cells", "t_over_L", "rho",
          "level_set", "bc", "E_star_MPa", "nu", "C11", "C12", "C22", "C13", "C33",
          "C44", "C55", "C66", "E", "G", "K", "zener", "E_max", "E_min", "E_aniso_ratio",
          "Es_pa", "source_id", "evidence", "density_class", "test_type", "wall_mm",
          "cell_mm", "porosity_pct", "specimen_name", "paired_name", "sigma_y_MPa", "sigma_s_pa"]


def main():
    out = []
    for (name, code, sp, wall, cell, poro, e_gpa, e_fe, sy, sy_fe) in ROWS:
        rho = round(1.0 - poro / 100.0, 4)
        common = dict(structure_name=name, structure_code=code, variant="surf", n_cells=6,
                      t_over_L=round(wall / cell, 4), rho=rho, level_set="",
                      bc="uniform_compression", density_class="single_density",
                      nu="", C11="", C12="", C22="", C13="", C33="", C44="", C55="",
                      C66="", G="", K="", zener="", E_max="", E_min="", E_aniso_ratio="",
                      Es_pa=ES_PA, sigma_s_pa=SIG_S_PA, source_id=SID,
                      test_type="compression_quasi_static", wall_mm=wall, cell_mm=cell,
                      porosity_pct=poro)
        out.append(dict(common, E=e_gpa * 1e9, E_star_MPa=e_gpa * 1e3, sigma_y_MPa=sy,
                        evidence="experiment", specimen_name=sp, paired_name=sp + "_FE"))
        out.append(dict(common, E=e_fe * 1e9, E_star_MPa=e_fe * 1e3, sigma_y_MPa=sy_fe,
                        evidence="simulation", specimen_name=sp + "_FE", paired_name=sp))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HEADER)
        w.writeheader()
        w.writerows(out)
    print("written %d rows -> %s" % (len(out), OUT))


if __name__ == "__main__":
    main()
