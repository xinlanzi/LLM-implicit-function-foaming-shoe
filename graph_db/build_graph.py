"""把多来源的原始 CSV 合成 Kùzu 图数据库（TPMS 子图谱 v2：双来源）。

来源
----
1. tpms_tensors_raw.csv   —— Penn State 公开数据集（FE 均质化，纯仿真）
2. lit_tensors_raw.csv    —— 文献 Table 3 人工转录（另一个课题组的 FE，文献值）

图模型
------
节点：Structure / Specimen / Tensor / Family / SymmetryClass / Source
关系：INSTANCE_OF、HAS_TENSOR、BELONGS_TO、HAS_SYMMETRY、DATA_FROM、
      MATCHED_AT_RHO（同密度配对，带密度差与刚度差）、SIMILAR_TO、VALIDATES（预留）

口径
----
- 刚度一律存 C/E_s（无量纲）。两个来源的 E_s 不同：Penn 由近实心样件反推，
  文献直接声明 3000 MPa，故 E_ref_pa 逐条存。
- 每条数据带 evidence（simulation / literature / experiment）、bc（边界条件）。
"""
import csv
import json
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "graph")
DB = os.path.join(HERE, "tpms_graph.kuzu")

KNOTS = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55]
KNOT_MAX = 0.55          # 超过就不给锚点：0.7236 被压到 0.55 会和真的 0.55 档混成一个桶

# Es 的来源口径：(说明, 是否为"假设值", 基准标签 es_basis)。
# 假设值的行不得参与跨材料比 En 绝对值。
# es_basis 是给读者的：En 无量纲，但同一个材料用不同母材基准（35.77 GPa 打印致密件 vs 110 GPa 锻材）
# 得到的 En 不能直接相减，这一列把"分母是谁"摆到明面上。
ES_META = {
    "SRC_PENNSTATE": ("measured（近实心件反推 E_ref=1.7464 GPa）", "false",
                      "dense_reference_1.7464_GPa"),
    "SRC_BIOE2023": ("stated（原文声明 Es=3000 MPa）", "false",
                     "stated_solid_3000_MPa"),
    "SRC_BIOE2022TI": ("stated（原文声明 Es=35.77 GPa）", "false",
                       "stated_printed_dense_35.77_GPa"),
    "SRC_DESHPANDE2001": ("analytical（C/Es 无量纲，Es=1）", "false",
                          "dimensionless_Es_1"),
    "SRC_CORNELL2016": ("analytical（C/Es 无量纲，Es=1）", "false",
                        "dimensionless_Es_1"),
    "SRC_PMC10336745": ("measured（致密件压缩实测 3028 MPa）", "false",
                        "measured_dense_3028_MPa"),
    "SRC_METALS2024": ("cited（110 GPa，引自原文文献[39]）", "false",
                       "cited_bulk_110_GPa"),
    "SRC_USER_LIT133": ("assumed（母材 Es 取自手册）", "true",
                        "handbook_assumed"),
    "SRC_MEND_2022DIAMOND": ("assumed（110 GPa，原文未给）", "true",
                             "assumed_bulk_110_GPa"),
    "SRC_ADEM2025": ("stated（原文声明 Es=2100 MPa, RGD720）", "false",
                     "stated_solid_2100_MPa"),
    "SRC_MOLAVI2021": ("analytical（C/Es 无量纲，Es=1）", "false",
                       "dimensionless_Es_1"),
}
RHO_TOL = 0.03          # 同密度配对允许的最大密度差

KB_MAP = {"Gyroid": "S001", "Schwarz Primitive": "S002", "Schwarz Diamond": "S003",
          "Schoen IWP": "S004", "Neovius": "S005", "Lidinoid": "S006", "F-RD": "S010"}

ZH = {"Gyroid": "Gyroid（三周期极小曲面 G 面）", "Schwarz Primitive": "Schwarz Primitive（P 面）",
      "Schwarz Diamond": "Schwarz Diamond（D 面）", "Schoen IWP": "Schoen IWP（I-WP 面）",
      "Neovius": "Neovius 面", "Lidinoid": "Lidinoid 面", "F-RD": "F-RD 面",
      "F": "F 面", "S": "S 面", "W": "W 面", "Y": "Y 面", "K": "K 面", "OCTO": "OCTO 曲面"}

EQ = {"Gyroid": "sin X cos Y + sin Y cos Z + sin Z cos X = t",
      "Schwarz Primitive": "cos X + cos Y + cos Z = t",
      "Schwarz Diamond": "sin X sin Y sin Z + sin X cos Y cos Z + cos X sin Y cos Z + cos X cos Y sin Z = t",
      "Schoen IWP": "2(cos X cos Y + cos Y cos Z + cos Z cos X) - (cos 2X + cos 2Y + cos 2Z) = t",
      "Neovius": "3(cos X + cos Y + cos Z) + 4 cos X cos Y cos Z = t",
      "Lidinoid": "0.5(sin 2X cos Y sin Z + sin 2Y cos Z sin X + sin 2Z cos X sin Y) - 0.5(cos 2X cos 2Y + cos 2Y cos 2Z + cos 2Z cos 2X) = t"}

# 桁架/杆系层元数据（v4）：构型 → 族、变形机制、密度式
TRUSS_META = {
    "Octet-truss": dict(
        zh="octet-truss（八面体+四面体桁架）", regime="stretch-dominated",
        rho_formula="ρ̄ = 6√2π (a/l)²", eq="无隐式曲面（CAD 杆网络）",
        note="Z=12，Maxwell 判据 b-3j+6=0 的临界构型；E∝ρ 是拉伸主导的标志"),
    "Kelvin cell (open)": dict(
        zh="Kelvin 开孔单胞（截角八面体）", regime="bending-dominated",
        rho_formula="ρ̄ = (3/(2√2))·a/l²", eq="无隐式曲面（CAD 杆网络）",
        note="节点连接度不足，杆端以弯曲传力，E∝ρ²；与 octet 构成 n=1 vs n=2 对照"),
    "BCC (body-centered cubic)": dict(
        zh="体心立方（BCC）杆系", regime="bending-dominated（但打印大阵列实测 n≈1）",
        rho_formula="ρ̄ = √3π (d/L)²", eq="无隐式曲面（CAD 杆网络）",
        note="理论属弯曲主导；但打印件节点体积/圆角把有效连接度抬上去，大阵列 FE 给 n≈1"),
    "FCC (face-centered cubic)": dict(
        zh="面心立方（FCC）杆系", regime="mixed (stretch + bending)",
        rho_formula="ρ̄ = (3√2π/2)(d/L)²", eq="无隐式曲面（CAD 杆网络）",
        note="斜杆同时受拉与弯，介于 octet 与 Kelvin 之间"),
}

# 文献汇编带入的新构型（v4.2）：库内原本没有，靠用户提供的 133 行汇编 + 都灵理工数据建节点。
# 这些构型没有完整 C 张量（文献只给单轴 E 与 σy），只用于"同密度横向比较"和证据扩充。
OTHER_META = {
    "Octahedral cell": dict(
        zh="八面体单胞（octahedron）", family="其他胞元",
        regime="bending-dominated", eq="无隐式曲面（CAD 杆网络）",
        rho_formula="文献实测 ρ（未给几何式）",
        note="CoCr SLM，Limmahakhun 2017 等；只到单轴压缩，无 C 张量"),
    "Voronoi (stochastic)": dict(
        zh="Voronoi 随机泡沫", family="随机泡沫",
        regime="bending-dominated (stochastic)", eq="无隐式曲面（随机种子点 + 杆/面）",
        rho_formula="文献实测 ρ（未给几何式）",
        note="非周期性随机拓扑，与 TPMS 的周期性不可直接按 ρ 比较，只作趋势参考"),
    "Rhombic dodecahedron": dict(
        zh="菱形十二面体单胞", family="其他胞元",
        regime="bending-dominated", eq="无隐式曲面（CAD 杆网络）",
        rho_formula="文献实测 ρ（未给几何式）",
        note="Kelvin 单胞的菱形十二面体近似体，但不是同一构型，单列"),
    "Diamond (strut lattice)": dict(
        zh="钻石杆系（金刚石结构杆网络，非 TPMS D 面）", family="桁架/杆件晶格",
        regime="bending-dominated", eq="无隐式曲面（CAD 杆网络）",
        rho_formula="文献实测 ρ（EBM 实测，含杆胀大）",
        note=("连接度 Z=4 的开孔杆网络，与 TPMS 的 D 曲面是两回事，勿混。"
              "都灵理工 DoE1 的 12 组 EBM Ti6Al4V 实测（E、UCS），无母材 σs")),
    "D_UNK": dict(
        zh="D（实体未定：文献只写 Diamond，判不出曲面还是杆系）", family="其他胞元",
        regime="unknown (surface or strut)", eq="无（原文只写 Diamond，未给几何定义）",
        rho_formula="文献实测 ρ（未给几何式）",
        note=("汇编里 2 行只写 Diamond，没有曲面/杆系的判据，也没有 C 张量。"
              "单独建节点是为了不把它们塞进 TPMS 的 D 面：拓扑上分开，"
              "不再虚增 D 的 n_specimen；语义上保持 entity_unknown=true")),
}

SOURCES = [
    dict(id="SRC_PENNSTATE",
         title="Equation-Based Lattice Structure Dataset (Penn State, Data in Brief 2023)",
         url="https://github.com/jwf23/Equation-Based-Lattice-Structure-Dataset",
         doi="10.1016/j.dib.2023.109311",
         kind="public_dataset / FE homogenization",
         evidence_type="simulation",
         method=("voxel-based linear FEA homogenization on level-set geometry (Dong & Tang "
                 "149-line MATLAB code), nu=0.35, matrices stored unnormalized"),
         verified_experiment="false",
         note=("纯仿真：无试验件；13 构型 × 3 实体化方式 × 约 10 档体积分数。"
               "边界条件：原文未直接声明，由所用 149-line 均质化代码（周期 RVE 边界条件）推断，"
               "标记 bc='periodic' + bc_evidence='inferred'。E_s 由 VF>=0.85 近实心样件反推 = 1.7464 GPa，"
               "与原文 nu=0.35 自洽。")),
    dict(id="SRC_BIOE2023",
         title="Jorge et al., Multiscale Homogenization for TPMS Foam Material, Bioengineering 10(5):515 (2023), Table 3",
         url="https://doi.org/10.3390/bioengineering10050515",
         doi="10.3390/bioengineering10050515",
         kind="literature table / FE homogenization",
         evidence_type="literature",
         method=("FE homogenization, quadratic 10-node tets, Es=3000 MPa, nu=0.3; "
                 "sheet wall = mid-surface offset +/-t/2 (constant thickness); t/L=0.05/0.15/0.25"),
         verified_experiment="true",
         note=("另一课题组的仿真值，已按原始 PDF 转录 Table 3 全 17 行（含 1/2/3 unit cells）；"
               "同文 Table 9 与多个实验数据集比对过；rho 由 Figure 4 拟合式换算，R2=0.9991/1.0")),
    dict(id="SRC_BIOE2022TI",
         title="Mechanical Characterisation of TPMS Gyroid & Diamond Ti6Al4V Scaffolds, Bioengineering 9(10):504 (2022), Bioengineering 2022",
         url="https://doi.org/10.3390/bioengineering9100504",
         doi="10.3390/bioengineering9100504",
         kind="journal article / compression test + own FE",
         evidence_type="experiment",
         method=("quasi-static compression on SLM Ti6Al4V sheet-TPMS, wall 0.3 mm, cell 1.8-2.8 mm; "
                 "Es measured on dense printed coupons = 35.77 GPa; porosity from CT/geometry"),
         verified_experiment="true",
         note=("本库第一个真实实验来源（6 个试件 + 同文 6 个 FE 配对）。"
               "只有 E 与屈服强度，没有完整 C 张量，故 Tensor 层仅 En 有值、其余为空。")),
    dict(id="SRC_DESHPANDE2001",
         title="Deshpande, Fleck & Ashby, Effective properties of the octet-truss lattice material, JMPS 49:1747-1769 (2001)",
         url="https://doi.org/10.1016/S0022-5096(01)00010-2",
         doi="10.1016/S0022-5096(01)00010-2",
         kind="analytical closed form",
         evidence_type="analytical",
         method=("pin-jointed strut analysis, ρ=6√2π(a/l)²; 1/s1=ρEs/9, 1/s2=ρEs/3, 1/s3=ρEs/12; "
                 "E[111]=ρEs/5 checked against the paper's own statement"),
         verified_experiment="true",
         note=("解析解，非仿真非实验：只给刚度、不给强度。"
               "同一式的系数在 Cornell 2016 被独立复算为 ρ̄/9 与 1/12ρ̄Es，故两源互为交叉校验。")),
    dict(id="SRC_CORNELL2016",
         title="Evaluation of Cellular Solids Derived from Triply Periodic Minimal Surfaces, arXiv:1512.07512 / MSEC2016-8849",
         url="https://arxiv.org/abs/1512.07512",
         doi="",
         kind="analytical (Timoshenko-beam unit cell)",
         evidence_type="analytical",
         method=("unit-cell stiffness matrix via Vigliotti & Pasini multiscale analysis, Timoshenko beams, "
                 "fitted over ρ=0.1/0.01/0.001; Kelvin 1/s1=ρ²Es/1.681, 1/s2=ρ²Es/0.826, 1/s3=ρ²Es/5.095"),
         verified_experiment="false",
         note=("给出 Kelvin（n=2 弯曲主导）的闭式系数，并复算 octet 与 Deshpande 一致。"
               "本库用它提供弯曲主导的对照基线。")),
    dict(id="SRC_PMC10336745",
         title="3D-Printed Architected Materials Inspired by Cubic Bravais Lattices (PMC10336745)",
         url="https://pmc.ncbi.nlm.nih.gov/articles/PMC10336745/",
         doi="",
         kind="journal article / printed single-cell compression test",
         evidence_type="experiment",
         method=("PLA FDM printed unit cells, l=16 mm, strut d=1.75 mm, quasi-static compression; "
                 "dense compressive Es=3028±281 MPa; SC/BCC/FCC single-cell moduli reported"),
         verified_experiment="true",
         note=("桁架层唯一的真实打印实测，但只到单胞（n_cells=1，边界效应显著，"
               "原文需 >=7×7×7 阵列才进平台区）；无完整 C，Tensor 层只有 En。")),
    dict(id="SRC_METALS2024",
         title="Distefano, Rizzo, Briguglio, Crupi & Epasto, Full-Field Strain and Failure Analysis of Titanium Alloy Diamond Lattice, Metals 14(7):775 (2024), Tables 3-4",
         url="https://doi.org/10.3390/met14070775",
         doi="10.3390/met14070775",
         kind="journal article / compression test + DIC (open access, CC BY 4.0)",
         evidence_type="experiment",
         method=("SLM Ti6Al4V ELI cylindrical specimens (D30 x H35 mm), cell 3 mm and 4 mm, "
                 "design rho 10-50%; quasi-static compression 2 mm/min; modulus from 2D DIC (Ncorr), "
                 "rho actual from mass fraction (Table 3); Es=110 GPa taken from the authors' ref [39]"),
         verified_experiment="true",
         note=("逐行转录原文 Table 3（实测相对密度 ρ）+ Table 4（E_DIC / σ_max / F_max / SEA_m），共 10 个试件。"
               "SEA_m [J/g] 取自 Table 4（Figure 9 为同一批数据的柱状图）；Table 6 是 Gibson–Ashby 常数表，"
               "与本字段无关。三条口径须知：(1) σ 记的是首层失效峰值应力，不是屈服强度，故 test_type 里注明；"
               "(2) 原文未给母材压缩强度 σ_s，所以 sigma_norm 留空，不拿别处的 σ_s 凑；"
               "(3) 无完整 C 张量，Tensor 层只有 En。变体记 'skeletal'（ASLI 单侧实体），"
               "与 Penn 的 surf/endo/exo 口径不同，不可直接当作同一实体化方式。"
               "应变来源 sea_strain_from：判据是相对密度——10% 相对密度两档（3 mm_10%、4 mm_10%）由引伸计（UTM）"
               "测应变，其余有值行由数字图像相关（DIC）测；不是按胞元尺寸划分。"
               "重复试件：Table 5 中 3 mm_40%、4 mm_40% 各有两次重复，Table 4 统一取 _2"
               "（3 mm: E=13175 MPa, σ=200.79 MPa；4 mm: E=12955 MPa, σ=197.79 MPa），"
               "_1 分别为 13192/198 与 11301/197，未入库。"
               "4 mm_20% 原文未失效，SEA 整行留空。v4.6 补录。")),
    dict(id="SRC_USER_LIT133",
         title="用户提供的文献汇编表 modulus-yield.xlsx（133 行 / 105 篇引用，含 ρ、E、E_s、σy、σ_s）",
         url="",
         doi="",
         kind="literature compilation (secondary, per-row citation kept in Specimen.ref_string)",
         evidence_type="literature",
         method=("人工汇编：每行来自某篇论文的某个表格，已给相对密度 ρ/ρs、E、母材模量 E_s、"
                 "σy、母材强度 σ_s；本库只收「单构型 + E/σy/ρ 齐全 + 引用带年份」的行"),
         verified_experiment="true",
         note=("**二手汇编，不是原文核验**：本库逐行保留了 ref_string（作者+年份），"
               "但未回到原论文逐表核对，使用时应视为「汇编级证据」，低于一手实测。"
               "未收录的 87 行见 data/lit_compile_user_未收录.csv（多构型混排 64 行、引用无年份 23 行）。"
               "已主动剔除 Distefano & Epasto 2024 的 TAOR 3 行——该文其余数据本库已从原文转录，"
               "两处数值口径不同，避免同一篇两套数打架。")),
    dict(id="SRC_MEND_2022DIAMOND",
         title="Galati & Giordano, Morphometric parameters of diamond lattice structures (Mendeley Data 10.17632/z4mb6nsww8.4)",
         url="https://data.mendeley.com/datasets/z4mb6nsww8/4",
         doi="10.17632/z4mb6nsww8.4",
         kind="public dataset / EBM Ti6Al4V experiment (CC BY 4.0)",
         evidence_type="experiment",
         method=("EBM Ti6Al4V 钻石杆系单胞，DoE1 共 12 组工艺条件；"
                 "相对密度由 object/total 体积分数实测，E 与 UCS 为同组多试件均值（Mechanical properties 表 Mean）"),
         verified_experiment="true",
         note=("三条口径须知：(1) 表头写 'Relative density [%]'，数值 0.347/0.410 实为体积分数"
               "（object 133.33 / total 384.17 直接算得），已按分数入库，但与设计标称 20% 差得远，"
               "疑杆径胀大/子体积口径，勿当设计密度用；"
               "(2) 原文未给母材 E_s，入库时按 Ti6Al4V 块体 110 GPa 代入（假设值，非原文），"
               "故 En 的解释力弱于 Metals 2024；"
               "(3) 未给母材 σ_s，sigma_norm 留空；无完整 C 张量。")),
    dict(id="SRC_ADEM2025",
         title="Ozdemir et al., An Integrated MATLAB Code for Homogenization-Based Topology Optimization "
               "(Adv. Eng. Mater. 2025, Table 2)",
         url="https://doi.org/10.1002/adem.202402567",
         doi="10.1002/adem.202402567",
         kind="literature table / FE homogenization fit",
         evidence_type="literature",
         method=("单胞 FE 均质化（法向 1%、剪切 0.5% 应变，非周期边界），材料 RGD720 Es=2100 MPa, nu=0.42；"
                 "C_ij 按 ρ 用二次式拟合：C_ij = p1·ρ² + p2·ρ + p3"),
         verified_experiment="false",
         note=("以原文 Table 2 二次式在 ρ=0.10/0.20/0.30/0.40/0.50 上求值，得 D / Gyroid / P 三种 sheet-TPMS "
               "的完整立方刚度张量（15 条）。必须知道的三点："
               "(1) 这是**对原文拟合式求值**，不是原文逐条报告的点，ref_string 标 'fit_eval'；"
               "(2) 母材是 RGD720 光敏树脂（Es=2100 MPa、nu=0.42），与库内 Ti6Al4V（nu≈0.3）母材不同，"
               "En/Cn 虽已按各自 Es 归一，但泊松比差异会带来几个百分点的系统偏差；"
               "(3) 因此这批点只用来补「库内缺完整 C 的构型」这一格，不与一手实测混算。")),
    dict(id="SRC_MOLAVI2021",
         title="Molavitabrizi & Mousavi, Elasticity of Anisotropic Low-Density Lattice Materials "
               "(ASME J. Eng. Mater. Technol. 143(2):021007, 2021)",
         url="https://asmedigitalcollection.asme.org/materialstechnology/article-pdf/143/2/021007/6642553/mats_143_2_021007.pdf",
         doi="10.1115/1.4048931",
         kind="literature closed-form fits",
         evidence_type="analytical",
         method=("1D 梁单元（Euler–Bernoulli + 扭转修正）的一阶均质化，周期边界 + Hill–Mandel；"
                 "对 9 种三维杆系给出 E/nu/G 的闭式拟合式（Es 归一，母材取 nu_s=0.3，"
                 "适用 r/l<=0.1 即 rho<=0.2 的低密度杆系）"),
         verified_experiment="false",
         note=("取其中与库内构型同拓扑的两支，在 rho=0.05/0.10/0.15/0.20 上求值："
               "Diamond 杆系（Eq.58）、Kelvin 桁架（Eq.60），共 8 条。必须知道的三点："
               "(1) 原文给的是 (E, nu, G) 三式，不是 C 矩阵；入库的 C 由立方<100>关系反解"
               "（C11+C12=E/((1+nu)(1-2nu))、C12=nu(C11+C12)、C44=G），note 里标 derived_from_E_G_nu，"
               "不可当作原文报过 C；"
               "(2) 三式均按 Es 归一，故 Es_pa=1、C 列为 C/Es，与 Deshpande/Cornell 同口径；"
               "原文未指定基材（只要求 nu_s=0.3 的金属或聚合物），因此不能给绝对 MPa；"
               "(3) 同为 Kelvin，本式在 rho=6% 给出 En≈0.0020，而 Zhu 2017（HAL, Hill 均质化）的"
               "Kelvin 在 rho*=6% 由 C11=765 MPa/Es=70 GPa 得 En≈0.0043，差约 2 倍 —— "
               "两者对 rho 与杆件几何的映射不同，不可混算，本批只用于「库内有 C 可查」这一格。")),
]


def symmetry_of(C, tol=0.02):
    d = np.abs(C)
    scale = max(d.max(), 1e-12)

    def near(a, b):
        return abs(a - b) / scale < tol

    if (near(C[0, 0], C[1, 1]) and near(C[1, 1], C[2, 2]) and near(C[0, 1], C[0, 2])
            and near(C[0, 2], C[1, 2]) and near(C[3, 3], C[4, 4]) and near(C[4, 4], C[5, 5])):
        return "cubic"
    if near(C[0, 0], C[1, 1]) and not near(C[0, 0], C[2, 2]):
        return "tetragonal"
    if not near(C[0, 0], C[1, 1]) and near(C[0, 1], C[1, 2]):
        return "orthorhombic"
    return "low-symmetry"


def tensor_from_row(r):
    C = np.zeros((6, 6))
    C[0, 0], C[0, 1], C[1, 1] = r["C11"], r["C12"], r["C22"]
    C[0, 2] = C[1, 2] = r["C13"]
    C[2, 2] = r["C33"]
    C[3, 3], C[4, 4], C[5, 5] = r["C44"], r["C55"], r["C66"]
    # 只填上三角会让 np.linalg.inv 求出的"柔度"不是对称阵，方向模量随之全错。
    # 刚度矩阵按定义对称（C_ij = C_ji），这里显式补全下三角。
    C = np.triu(C) + np.triu(C, 1).T
    return C


def directional_stats(C, seed=20261129):
    S = np.linalg.inv(C)
    n = 3000
    u = np.random.default_rng(seed).normal(size=(n, 3))
    u /= np.linalg.norm(u, axis=1)[:, None]
    x, y, z = u[:, 0] ** 2, u[:, 1] ** 2, u[:, 2] ** 2
    invE = (S[0, 0] * x ** 2 + S[1, 1] * y ** 2 + S[2, 2] * z ** 2
            + 2 * S[0, 1] * x * y + 2 * S[0, 2] * x * z + 2 * S[1, 2] * y * z
            + S[3, 3] * y * z + S[4, 4] * x * z + S[5, 5] * x * y)
    E = 1.0 / invE
    return float(E.max()), float(E.min()), float(E.mean()), float(n / np.sum(1.0 / E))


def _f(v):
    return float(v) if v not in ("", None) else None


def load_rows():
    e_ref = 1.7464e9
    cal = os.path.join(HERE, "data", "e_ref.json")
    if os.path.exists(cal):
        with open(cal, encoding="utf-8") as fh:
            e_ref = float(json.load(fh)["E_ref_pa"])

    rows = []
    with open(os.path.join(HERE, "data", "tpms_tensors_raw.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            r.update(variant=r["family"], rho=r["volume_fraction"],
                     bc="periodic", bc_evidence="inferred (Dong & Tang 149-line code, periodic RVE)",
                     n_cells=1, Es_pa=e_ref, source_id="SRC_PENNSTATE",
                     evidence="simulation", density_class="", t_over_L=None, Es_raw=None)
            rows.append(r)

    lit = os.path.join(HERE, "data", "lit_tensors_raw.csv")
    if os.path.exists(lit):
        with open(lit, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r.update(variant="surf", source_id=r["source_id"],
                         evidence=r["evidence"], density_class=r.get("density_class", ""),
                         bc_evidence="stated (article §3.3)")
                rows.append(r)

    exp = os.path.join(HERE, "data", "exp_ti_raw.csv")
    if os.path.exists(exp):
        with open(exp, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r.setdefault("bc_evidence", "stated (ISO/ASTM compression, quasi-static)")
                r["rho_knot"] = None
                rows.append(r)

    # 第二个实测来源：Ti6Al4V 钻石（D 面）点阵，10 个试件，见 SRC_METALS2024
    dia = os.path.join(HERE, "data", "exp_diamond_metals2024.csv")
    if os.path.exists(dia):
        with open(dia, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r.setdefault("bc_evidence", "stated (quasi-static compression 2 mm/min, DIC modulus)")
                r["rho_knot"] = None
                rows.append(r)

    # v4.2：用户提供的文献汇编（单构型、E/σy/ρ 齐全）+ 都灵理工钻石杆系实测
    lit_user = os.path.join(HERE, "data", "lit_compile_user.csv")
    if os.path.exists(lit_user):
        with open(lit_user, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["E"] = float(r["E_star_MPa"]) * 1e6          # CSV 里是 MPa，统一换 Pa
                r["Es_pa"] = r.get("es_pa")                    # CSV 列名 es_pa -> schema 的 Es_pa
                r["sigma_y_MPa"] = r["sigma_y_MPa"]
                # 这 46 行是"二手汇编"：原文自己做了压缩试验，但 E/σy 是从文章表格抄来的，
                # 不是本库或本库读者复算的一手数据 —— 归一为 literature，不标 measured
                r["bc"] = "literature (uniaxial compression, as reported by the cited article)"
                r["bc_evidence"] = "stated (per original article)"
                r["level_set"] = None
                r["density_class"] = ""
                r["rho_knot"] = None
                r["n_cells"] = None            # 汇编未给，不猜
                # Es 是手册值、不是原文测得 —— 打标，默认不参与跨材料比 En
                r["es_assumed"] = "true"
                r["es_source"] = "assumed（母材 Es 取自手册，原文未报母材模量）"
                # 只写 "Diamond"/"D" 的两行：判不出是 D 曲面还是钻石杆系，
                # 拓扑上另挂一个 "D (entity unknown)" 节点，不再算进 TPMS 的 D。
                if str(r.get("lattice_raw") or "").strip() in ("Diamond", "D"):
                    r["structure_code"] = "D_UNK"
                    r["structure_name"] = "D (entity unknown)"
                    r["entity_unknown"] = "true"
                for k in ("t_over_L", "wall_mm", "cell_mm", "porosity_pct",
                          "topology", "strut_d_over_L", "rho_source", "specimen_name", "test_type"):
                    r.setdefault(k, "")
                rows.append(r)

    dia_strut = os.path.join(HERE, "data", "exp_diamond_strut_ebm.csv")
    if os.path.exists(dia_strut):
        with open(dia_strut, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["E"] = float(r["E_star_MPa"]) * 1e6
                r["Es_pa"] = r.get("es_pa")
                r["bc"] = "experiment (single-cell quasi-static compression)"
                r["bc_evidence"] = "stated (DoE1, 12 process conditions)"
                r["level_set"] = None
                r["density_class"] = ""
                r["rho_knot"] = None
                r["n_cells"] = None
                r["topology"] = "diamond strut (Z=4)"
                r["test_type"] = "compression_quasi_static (sigma = mean UCS)"
                r["specimen_name"] = "DoE1-" + str(r.get("note_doe", ""))
                # ρ 口径存疑：Resume 表 'Relative density [%]' 列数值 0.2385-0.7236，
                # 而该批设计标称 20%，相差 3.6 倍（杆径胀大 / 子体积口径均不足以解释）。
                # 故照录但打标，不参与"同密度排序"的默认口径。
                r["rho_source"] = ("Mendeley Resume-DoE1 'Relative density [%]' 原值（分数口径存疑，"
                                   "0.24-0.72 vs 标称 20%）")
                r["quality_hint"] = "rho_suspect"
                # Es=110 GPa 是假设值（原文未给母材模量），同样打标
                r["es_assumed"] = "true"
                r["es_source"] = "assumed（110 GPa，原文未给母材模量）"
                for k in ("t_over_L", "wall_mm", "cell_mm", "porosity_pct",
                          "strut_d_over_L", "rho_source"):
                    r.setdefault(k, "")
                rows.append(r)

    # 桁架/杆系层（v4）：解析闭式解 + 打印实测，见 fetch_truss_sources.py 抬头
    trs = os.path.join(HERE, "data", "truss_tensors_raw.csv")
    if os.path.exists(trs):
        with open(trs, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["level_set"] = None            # 杆网络没有 level-set 参数
                r["density_class"] = ""
                r["rho_knot"] = None
                if r["evidence"] == "experiment":
                    r["cell_mm"] = 16.0          # 原文单胞 l=16 mm
                    # 原文只给 l=16 mm、d=1.75 mm，未给相对密度数值（靠称重 m/V，在补充材料里）；
                    # 现有 ρ 是几何一阶式反算，与 E 对应的那个密度未必是同一个 —— 明写，不冒充原文
                    r["rho_source"] = (r.get("rho_source") or "") + \
                        "；原文未报相对密度数值（仅 l=16 mm, d=1.75 mm），与 E 对应的密度可能不一致"
                else:
                    r["cell_mm"] = None
                    # GA 规则只覆盖到 ρ=0.30；>0.30 的解析点是外推，打标并默认排除出跨族对照
                    if float(r["rho"]) > 0.30 + 1e-9:
                        r["extrapolated"] = "true"
                for k in ("t_over_L", "wall_mm", "porosity_pct"):
                    r.setdefault(k, None)
                for k in ("specimen_name", "test_type"):
                    r.setdefault(k, "")
                rows.append(r)

    # v4.4：补「库内只有标量 E、没有完整 C」的构型。ADEM 2025 Table 2 给了 D/Gyroid/P 的
    # 立方刚度张量随 ρ 的二次拟合式，按 ρ=0.1..0.5 求值入库；标 'fit_eval'，不当一手实测用。
    adem = os.path.join(HERE, "data", "adem2025_tpms_c.csv")
    if os.path.exists(adem):
        with open(adem, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["rho_knot"] = None
                r.setdefault("specimen_name", "")
                rows.append(r)

    # v4.5：补 Kelvin / Diamond 杆系在低密度段（rho<=0.2）的完整 C。ASME JEMT 2021 给了
    # (E, nu, G) 闭式拟合式，按 rho=0.05/0.10/0.15/0.20 求值并由立方关系反解 C；标 analytical。
    mola = os.path.join(HERE, "data", "mola2021_strut_c.csv")
    if os.path.exists(mola):
        with open(mola, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["level_set"] = None
                r["density_class"] = ""
                r["rho_knot"] = None
                rows.append(r)

    for r in rows:
        for k in ("rho", "level_set", "C11", "C12", "C22", "C13", "C33", "C44", "C55", "C66",
                  "zener", "Es_pa", "t_over_L", "E", "wall_mm", "cell_mm", "porosity_pct",
                  "E_star_MPa", "sigma_y_MPa", "sigma_s_pa", "strut_d_over_L",
                  "sea_j_per_g", "f_max_kn"):
            if k not in r:
                r[k] = None          # 文献汇编只有单轴数据，C 张量列整列缺省
            else:
                r[k] = _f(r[k])
        # Es 口径：没显式打标的按来源补（deterministic，不留空白）
        if not r.get("es_source"):
            meta = ES_META.get(r["source_id"], ("unknown", "false", "unknown"))
            r["es_source"], r["es_assumed"] = meta[0], meta[1]
            r["es_basis"] = meta[2] if len(meta) > 2 else ""
        r.setdefault("es_basis", "assumed（显式打标，基准未声明）" if
                     str(r.get("es_assumed")).lower() == "true" else "")
        for k in ("es_assumed", "graded_approx", "entity_unknown", "extrapolated"):
            r.setdefault(k, "false")
    return rows


def write_csv(path, header, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        # 固定 LF：.gitattributes 规定 *.csv eol=lf；默认 CRLF 会在 autocrlf=false
        # 的环境（Linux/CI 容器）重建时把 CRLF 写进索引，产生整表换行假 diff。
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        for r in rows:
            w.writerow(["" if r.get(h) is None else r.get(h, "") for h in header])


def build():
    rows = load_rows()

    structures, specimens, tensors = [], [], []
    edges_instance, edges_tensor, edges_bl, edges_sym, edges_src = [], [], [], [], []
    edges_sim, edges_rho = [], []

    tvec = []
    vec_of_spec = {}
    name2spec = {}
    n = 0
    for r in rows:
        n += 1
        sid = r["structure_code"]
        spec_id = f"SP{n:04d}"
        ten_id = f"T{n:04d}"
        es = r["Es_pa"] or 1.7464e9

        Es_used = r["Es_pa"] or 1.7464e9
        has_C = r["C11"] is not None
        if has_C:
            C = tensor_from_row(r)
            sym = symmetry_of(C)
            emax, emin, emean, eharm = directional_stats(C)
            Cn = C / Es_used
            c11n, c12n, c44n = Cn[0, 0], Cn[0, 1], Cn[3, 3]
            En = (c11n ** 2 + c11n * c12n - 2 * c12n ** 2) / (c11n + c12n)
            nu = c12n / (c11n + c12n)
            zener = 2 * c44n / (c11n - c12n) if abs(c11n - c12n) > 1e-9 else None
            # 一致性自检：解析式算的 En 必须等于柔度阵的 1/S11（[100] 方向）。
            # 若刚度矩阵没补齐下三角，这两个数会差很多 —— 直接报警而不是静默入库。
            e_axis = 1.0 / np.linalg.inv(C)[0, 0] / Es_used
            rel = abs(e_axis - En) / En
            if rel > 1e-3:
                print(f"[warn] {spec_id} En={En:.6f} 与 1/S11={e_axis:.6f} 相差 {rel:.1%}")
        else:
            # 实验来源只有单轴压缩模量，没有完整 C：只填 En，其余留空（诚实标记）
            C = None
            sym = "unknown (no full C measured)"
            emax = emin = eharm = emean = None
            c11n = c12n = c44n = nu = zener = None
            En = (r["E"] or 0.0) / Es_used
            if En < 1e-6:
                print(f"[warn] {spec_id} En={En:.2e} 太小，E 列可能还是 MPa 没换成 Pa")

        rho = r["rho"]
        # 只给 ≤0.55 的锚点；更高的一律 None（否则 0.7236 会被压到 0.55 与真 0.55 档混桶）
        knot = None if rho > KNOT_MAX else min(KNOTS, key=lambda k: abs(k - rho))
        ncells = None if r.get("n_cells") in ("", None) else int(r["n_cells"])

        quality = "ok"
        if r["source_id"] == "SRC_PENNSTATE" and rho < 0.15:
            quality = "low_rho_suspect"
        # quality 只挂 evidence，不再看 bc 文本：汇编行一度因 bc 写着 "experiment..."
        # 被打成 measured，和同行的 evidence='literature' / measured='false' 自相矛盾。
        if r["evidence"] == "experiment":
            quality = "measured"

        specimens.append(dict(
            id=spec_id, structure_id=sid, variant=r["variant"], rho=round(rho, 4),
            rho_knot=knot, level_set=r["level_set"], symmetry=sym, source=r["source_id"],
            evidence=r["evidence"], measured="true" if r["evidence"] == "experiment" else "false",
            bc=r["bc"], bc_evidence=r.get("bc_evidence", ""), n_cells=ncells,
            density_class=r["density_class"], t_over_L=r["t_over_L"],
            test_type=r.get("test_type", ""), wall_mm=r.get("wall_mm"),
            cell_mm=r.get("cell_mm"), porosity_pct=r.get("porosity_pct"),
            specimen_name=r.get("specimen_name", ""),
            sigma_y_mpa=r.get("sigma_y_MPa"),
            sigma_norm=(round(r["sigma_y_MPa"] * 1e6 / r["sigma_s_pa"], 6)
                        if r.get("sigma_y_MPa") and r.get("sigma_s_pa") else None),
            topology=r.get("topology", ""),
            strut_d_over_L=r.get("strut_d_over_L"),
            rho_source=r.get("rho_source", ""),
            material=r.get("material", ""),
            am_process=r.get("am_process", ""),
            ref_string=r.get("ref_string", ""),
            e_star_mpa=r.get("E_star_MPa"),
            es_source=r.get("es_source") or "",
            es_assumed=r.get("es_assumed") or "false",
            es_basis=r.get("es_basis") or "",
            graded_approx="true" if "FG" in (r.get("variant") or "") else "false",
            # 只针对汇编里那两行：原文只写 "Diamond"，判不出曲面还是杆系。
            # 限定在 SRC_USER_LIT133 内，避免把所有 lattice_raw 写 D/Diamond 的行（含 v3 的 D 面）
            # 一起标上，让这个字段失去区分度。
            entity_unknown="true" if (str(r.get("entity_unknown") or "").lower() == "true"
                                      or (r["source_id"] == "SRC_USER_LIT133"
                                          and str(r.get("lattice_raw") or "").strip() in ("Diamond", "D")))
                                 else "false",
            extrapolated=r.get("extrapolated") or "false",
            sea_j_per_g=r.get("sea_j_per_g"),
            sea_strain_from=r.get("sea_strain_from") or "",
            sea_rho_basis=r.get("sea_rho_basis") or "",
            sea_integral_to=r.get("sea_integral_to") or "",
            f_max_kn=r.get("f_max_kn"),
            quality=r.get("quality_hint") or quality))
        tensors.append(dict(
            id=ten_id, specimen_id=spec_id, symmetry=sym, evidence=r["evidence"],
            C11n=None if c11n is None else round(c11n, 6),
            C12n=None if c12n is None else round(c12n, 6),
            C44n=None if c44n is None else round(c44n, 6),
            C13n=None if C is None else round(Cn[0, 2], 6),
            C33n=None if C is None else round(Cn[2, 2], 6),
            En=round(En, 6), nu=None if nu is None else round(nu, 4),
            zener=None if zener is None else round(zener, 4),
            En_max=None if emax is None else round(emax / Es_used, 6),
            En_min=None if emin is None else round(emin / Es_used, 6),
            aniso_ratio=None if emin is None else round(emax / emin, 4),
            E_hill=None if eharm is None else round((emean + eharm) / 2 / Es_used, 6),
            E_ref_pa=Es_used))
        edges_instance.append(dict(FROM=spec_id, TO=sid))
        edges_tensor.append(dict(FROM=spec_id, TO=ten_id))
        edges_src.append(dict(FROM=ten_id, TO=r["source_id"]))
        if has_C:
            tvec.append((ten_id, np.array([c11n, c12n, c44n], dtype=float)))
            vec_of_spec[spec_id] = tvec[-1][1]
        else:
            vec_of_spec[spec_id] = None
        name2spec[r.get("specimen_name", "")] = spec_id

    for code in sorted({r["structure_code"] for r in rows}):
        name = next(r["structure_name"] for r in rows if r["structure_code"] == code)
        cnt = sum(1 for s in specimens if s["structure_id"] == code)
        tm = TRUSS_META.get(code)
        om = OTHER_META.get(code)
        if tm:
            fam, zh, eq_, reg, rf = "桁架/杆件晶格", tm["zh"], tm["eq"], tm["regime"], tm["rho_formula"]
        elif om:
            fam, zh, eq_, reg, rf = om["family"], om["zh"], om["eq"], om["regime"], om["rho_formula"]
        else:
            fam, zh, eq_, reg, rf = ("TPMS 曲面族", ZH.get(code, name), EQ.get(code, ""),
                                     "sheet/level-set", "ρ = 2.868(t/L)（文献）/ level-set VF（Penn）")
        structures.append(dict(
            id=code, kb_id=KB_MAP.get(name, ""), name=name, zh_name=zh, family=fam,
            equation=eq_, deformation_regime=reg, rho_formula=rf, n_specimen=cnt))
        edges_bl.append(dict(FROM=code, TO=fam))
        for s in {s["symmetry"] for s in specimens if s["structure_id"] == code}:
            edges_sym.append(dict(FROM=code, TO=s))

    # 同密度配对：密度差 <= RHO_TOL 的最近 4 个，同时记录密度差与归一化刚度差
    for a in specimens:
        va = vec_of_spec.get(a["id"])
        if va is None:
            continue
        cand = [b for b in specimens
                if b["id"] != a["id"] and b["variant"] == a["variant"]
                and vec_of_spec.get(b["id"]) is not None
                and abs(b["rho"] - a["rho"]) <= RHO_TOL]
        cand.sort(key=lambda b: abs(b["rho"] - a["rho"]))
        for b in cand[:4]:
            vb = vec_of_spec[b["id"]]
            scale = (np.abs(va) + np.abs(vb)).mean()
            dstiff = float(np.linalg.norm(va - vb) / scale) if scale else 0.0
            edges_rho.append(dict(FROM=a["id"], TO=b["id"],
                                  delta=round(abs(a["rho"] - b["rho"]), 4),
                                  dstiff=round(dstiff, 4)))

    # v4.3 同密度可比边：与 MATCHED_AT_RHO 并列，原有 734 条一条不动
    # 纳入条件（二选一）：variant 不同（跨实体化方式）／至少一方没有完整刚度张量
    #   —— 后者原本被 MATCHED_AT_RHO 的向量门槛整批漏掉（82 个点只有 E*，无 C）
    # 每对只存一条（无向，查询用 (a)-[r]-(b)）；scalar_only 标 true 表示只比了标量 E
    en_map = {t["specimen_id"]: t["En"] for t in tensors}
    has_c = {t["specimen_id"]: t["C11n"] is not None for t in tensors}

    def mat_key(m):
        return re.sub(r"[^a-z0-9]", "", (m or "").lower())

    edges_cmp, cmp_pairs = [], set()
    for a in specimens:
        ea = en_map.get(a["id"])
        if ea is None:
            continue
        cand = [b for b in specimens
                if b["id"] != a["id"]
                and en_map.get(b["id"]) is not None
                and abs(b["rho"] - a["rho"]) <= RHO_TOL
                and (b["variant"] != a["variant"]
                     or not (has_c.get(a["id"]) and has_c.get(b["id"])))]
        cand.sort(key=lambda b: abs(b["rho"] - a["rho"]))
        for b in cand[:4]:
            key = tuple(sorted((a["id"], b["id"])))
            if key in cmp_pairs:
                continue
            cmp_pairs.add(key)
            eb = en_map[b["id"]]
            den = abs(ea - eb) / min(ea, eb) if min(ea, eb) else None
            both_c = has_c.get(key[0]) and has_c.get(key[1])
            s_a = next(s for s in specimens if s["id"] == key[0])
            s_b = next(s for s in specimens if s["id"] == key[1])
            ka, kb = mat_key(s_a.get("material")), mat_key(s_b.get("material"))
            def es_class(s):
                return (s.get("es_source") or "").split("（")[0].strip()

            # 只有"假设值"才算口径不一致：analytical 的 Es=1 是定义（En 无量纲），
            # measured / stated / cited 都是真的母材模量，彼此可比。类别字符串另存 es_kind 备查。
            edges_cmp.append(dict(
                FROM=key[0], TO=key[1],
                delta=round(abs(s_a["rho"] - s_b["rho"]), 4),
                den=None if den is None else round(den, 4),
                cross_variant="true" if s_a["variant"] != s_b["variant"] else "false",
                material_mismatch="true" if (ka and kb and ka != kb) else "false",
                es_mismatch="true" if (s_a.get("es_assumed") == "true"
                                       or s_b.get("es_assumed") == "true") else "false",
                es_kind_a=es_class(s_a), es_kind_b=es_class(s_b),
                var_a=s_a["variant"], var_b=s_b["variant"],
                scalar_only="false" if both_c else "true"))
    n_iso_before = sum(1 for s in specimens
                       if not any(e["FROM"] == s["id"] or e["TO"] == s["id"] for e in edges_rho))
    n_iso_after = sum(1 for s in specimens
                      if not any(e["FROM"] == s["id"] or e["TO"] == s["id"]
                                 for e in edges_rho + edges_cmp))

    # 刚度最近邻（同 variant、同锚点）
    id2vec = {t: v for t, v in tvec}
    groups = {}
    for s in specimens:
        groups.setdefault((s["variant"], s["rho_knot"]), []).append(s)
    for (var, knot), grp in groups.items():
        grp = [g for g in grp if vec_of_spec.get(g["id"]) is not None]
        if len(grp) < 2:
            continue
        ids = [g["id"] for g in grp]
        tids = [f"T{int(g['id'][2:]):04d}" for g in grp]
        M = np.array([id2vec[t] for t in tids])
        S = M.std(axis=0)
        S[S == 0] = 1.0
        Z = (M - M.mean(axis=0)) / S
        D = np.linalg.norm(Z[:, None, :] - Z[None, :, :], axis=2)
        for i, tid in enumerate(tids):
            for j in np.argsort(D[i])[1:3]:
                if D[i, j] > 0:
                    edges_sim.append(dict(FROM=tid, TO=tids[j], dist=round(float(D[i, j]), 4)))

    # 实验 → 仿真 的验证边：同一批试件、同一几何的实测值与自家 FE 值配对
    en_of = {t["specimen_id"]: t["En"] for t in tensors}
    edges_val = []
    for s in specimens:
        if s["evidence"] != "experiment" or not s.get("specimen_name"):
            continue
        pair = name2spec.get(s["specimen_name"] + "_FE")
        if not pair:
            continue
        e_exp, e_sim = en_of.get(s["id"]), en_of.get(pair)
        if e_exp is None or e_sim is None or e_sim == 0:
            continue
        edges_val.append(dict(FROM=s["id"], TO=pair,
                              residual=round(abs(e_exp - e_sim) / abs(e_sim), 4),
                              metric="relative_En (experiment vs own FE)",
                              kind="self_fe",
                              rho=round(s["rho"], 4), En_exp=round(e_exp, 6),
                              En_sim=round(e_sim, 6), rho_gap_rel=0.0))

    # 外部验证边：实测样件 ← 最接近的 Penn 仿真样件（不同来源、不同课题组）
    # 用相对密度容差，避免 ρ=0.1 处绝对 0.03 等于 30% 相对误差
    for s in specimens:
        if s["evidence"] != "experiment":
            continue
        e_exp = en_of.get(s["id"])
        if e_exp is None:
            continue
        cand = [p for p in specimens
                if p["source"] == "SRC_PENNSTATE" and p["variant"] == "surf"
                and p["structure_id"] == s["structure_id"] and p["quality"] == "ok"
                and en_of.get(p["id"]) is not None]
        rel = [(abs(p["rho"] - s["rho"]) / min(p["rho"], s["rho"]), p) for p in cand]
        if not rel:
            continue
        rel.sort(key=lambda x: x[0])
        if rel[0][0] > 0.10:
            continue
        d = rel[0][1]
        e_sim = en_of[d["id"]]
        edges_val.append(dict(FROM=s["id"], TO=d["id"],
                              residual=round(abs(e_exp - e_sim) / abs(e_sim), 4),
                              metric="relative_En (experiment vs other-group simulation; trend only, not point-to-point)",
                              kind="external_sim",
                              rho=round(s["rho"], 4), En_exp=round(e_exp, 6),
                              En_sim=round(e_sim, 6),
                              rho_gap_rel=round(rel[0][0], 4)))

    write_csv(os.path.join(OUT, "nodes_structure.csv"),
              ["id", "kb_id", "name", "zh_name", "family", "equation",
               "deformation_regime", "rho_formula", "n_specimen"], structures)
    write_csv(os.path.join(OUT, "nodes_specimen.csv"),
              ["id", "structure_id", "variant", "rho", "rho_knot", "level_set", "symmetry",
               "source", "evidence", "measured", "bc", "bc_evidence", "n_cells",
               "density_class", "t_over_L", "test_type", "wall_mm", "cell_mm", "porosity_pct",
               "specimen_name", "sigma_y_mpa", "sigma_norm", "topology", "strut_d_over_L",
               "rho_source", "material", "am_process", "ref_string", "e_star_mpa",
               "es_source", "es_assumed", "es_basis", "graded_approx", "entity_unknown", "extrapolated",
               "sea_j_per_g", "sea_strain_from", "sea_rho_basis", "sea_integral_to", "f_max_kn",
               "quality"], specimens)
    write_csv(os.path.join(OUT, "nodes_tensor.csv"),
              ["id", "specimen_id", "symmetry", "evidence", "C11n", "C12n", "C44n", "C13n", "C33n",
               "En", "nu", "zener", "En_max", "En_min", "aniso_ratio", "E_hill", "E_ref_pa"], tensors)
    write_csv(os.path.join(OUT, "nodes_family.csv"), ["name"],
              [{"name": "TPMS 曲面族"}, {"name": "桁架/杆件晶格"}, {"name": "其他隐式结构"},
               {"name": "其他胞元"}, {"name": "随机泡沫"}])
    write_csv(os.path.join(OUT, "nodes_symmetry.csv"), ["name"],
              [{"name": x} for x in sorted({s["symmetry"] for s in specimens})])
    write_csv(os.path.join(OUT, "nodes_source.csv"),
              ["id", "title", "url", "doi", "kind", "evidence_type", "method",
               "verified_experiment", "note"], SOURCES)
    write_csv(os.path.join(OUT, "edges_instance_of.csv"), ["FROM", "TO"], edges_instance)
    write_csv(os.path.join(OUT, "edges_has_tensor.csv"), ["FROM", "TO"], edges_tensor)
    write_csv(os.path.join(OUT, "edges_belongs_to.csv"), ["FROM", "TO"], edges_bl)
    # symmetry 来自 set 迭代，不排序会让同一构型的 cubic/unknown 两行在每次重建时
    # 随机翻转（假 diff）；按 (structure, symmetry) 显式排序，保证产物可复现。
    edges_sym.sort(key=lambda e: (e["FROM"], e["TO"]))
    write_csv(os.path.join(OUT, "edges_has_symmetry.csv"), ["FROM", "TO"], edges_sym)
    # ---- Gibson–Ashby 规则节点（刚度维 + 强度维），把"公式"也当成图里的一等对象 ----
    def _ga_rms(C, n, sid):
        """用图内该构型的实测点反算拟合的相对 rms（原文没给 rms，自己算才敢标）。"""
        pts = [p for p in specimens if p["structure_id"] == sid
               and p["source"] == "SRC_BIOE2022TI" and p["evidence"] == "experiment"]
        if len(pts) < 2:
            return None
        errs = [abs(en_of[p["id"]] - C * p["rho"] ** n) / (C * p["rho"] ** n) for p in pts]
        return round(float(np.sqrt(np.mean(np.square(errs)))), 4)

    ga_rules = [
        dict(id="GA_CLASSIC", structure="", source_id="", label="Gibson–Ashby 教科书基线",
             C_E=1.0, n_E=2.0, C_sigma=0.3, m_sigma=1.5, rho_min=None, rho_max=None,
             rho_range_source="n/a（教科书基线，不限区间）",
             sigma_s_pa=None, n_points=None, rms_rel=None, fit_method="textbook",
             note="开孔泡沫经典式：E*/Es=ρ²，σ*/σs=0.3ρ^1.5。本库所有数据都落在其上方，"
                  "说明 sheet-TPMS 的承载是「拉伸主导」而非纯弯曲"),
        dict(id="GA_E_PENNGYROID", structure="Gyroid", source_id="SRC_PENNSTATE",
             label="Penn surf Gyroid 刚度拟合", C_E=0.7073, n_E=1.373, C_sigma=None,
             m_sigma=None, rho_min=0.10, rho_max=0.50, sigma_s_pa=None,
             n_points=4, rms_rel=0.0234, fit_method="log-log OLS（本库脚本，4 个 ρ 档）",
             rho_range_source="derived（本库 Penn 数据 ρ=0.10–0.50，非原文声明）",
             note="本库 §10 拟合，n=4 个有效档，rms 2.3%；与实验点吻合最好"),
        dict(id="GA_E_PENNDIAMOND", structure="D", source_id="SRC_PENNSTATE",
             label="Penn surf Diamond 刚度拟合", C_E=0.7194, n_E=1.243, C_sigma=None,
             m_sigma=None, rho_min=0.10, rho_max=0.50, sigma_s_pa=None,
             n_points=4, rms_rel=0.0130, fit_method="log-log OLS（本库脚本，4 个 ρ 档）",
             rho_range_source="derived（本库 Penn 数据 ρ=0.10–0.50，非原文声明）",
             note="同法拟合，n=4，rms 1.3%"),
        dict(id="GA_TI_GYROID", structure="Gyroid", source_id="SRC_BIOE2022TI",
             label="Ti6Al4V 实测 Gyroid 刚度+强度拟合", C_E=0.9, n_E=1.58,
             C_sigma=0.536, m_sigma=1.45, rho_min=0.326, rho_max=0.46,
             sigma_s_pa=1012e6, n_points=3,
             rms_rel=_ga_rms(0.9, 1.58, "Gyroid"),
             fit_method="系数取自原文 §3.4；rms 本库按图内点反算",
             rho_range_source="stated（原文 §3.4 拟合区间 0.326–0.46）",
             note="原文 §3.4 自拟合，仅 3 点、ρ 区间窄（0.326–0.46），指数 1.58 比 Penn 的 1.373 偏大，"
                  "ρ<0.30 外推会严重偏离，查询时请用 rho_min 约束；"
                  "强度式 σ*/σs=0.536ρ^1.45 是本库唯一实测强度律"),
        dict(id="GA_TI_DIAMOND", structure="D", source_id="SRC_BIOE2022TI",
             label="Ti6Al4V 实测 Diamond 刚度+强度拟合", C_E=0.713, n_E=1.21,
             C_sigma=0.419, m_sigma=1.14, rho_min=0.378, rho_max=0.473,
             sigma_s_pa=1012e6, n_points=3,
             rms_rel=_ga_rms(0.713, 1.21, "D"),
             fit_method="系数取自原文 §3.4；rms 本库按图内点反算",
             rho_range_source="stated（原文 §3.4 拟合区间 0.378–0.473）",
             note="原文 §3.4 自拟合，仅 3 点、ρ 区间 0.378–0.473；同一 ρ 下 D 的刚度与强度指数都低于 Gyroid，"
                  "即 D 更「硬但更脆」"),
        # ---- 桁架/杆系层的规则：拓扑决定指数，这是本层最想被查询的东西 ----
        dict(id="GA_TRUSS_OCTET", structure="Octet-truss", source_id="SRC_DESHPANDE2001",
             label="octet-truss 闭式解（拉伸主导）", C_E=0.1111, n_E=1.0, C_sigma=None,
             m_sigma=None, rho_min=0.10, rho_max=0.30, sigma_s_pa=None,
             n_points=None, rms_rel=0.0,
             fit_method="解析闭式解（销接杆），非拟合，无残差",
             rho_range_source="analytical 合法区间 0–0.30；0.30 是细杆假设截断（本库设定，非原文）",
             note="1/s1=ρEs/9 → E[100]/Es=ρ/9；E[111]/Es=ρ/5（最大方向）；ν=1/3；Zener A=2.0。"
                  "指数 n=1 是 Maxwell 判据 b-3j+6=0 的直接结果。"
                  "本库把 rho_max 截到 0.30：原文式在数学上对任意 ρ̄ 成立，"
                  "但 ρ>0.30 时杆件互相并拢、节点体量占比过大，细杆假设失真"),
        dict(id="GA_TRUSS_KELVIN", structure="Kelvin cell (open)", source_id="SRC_CORNELL2016",
             label="Kelvin 开孔单胞（弯曲主导）", C_E=0.5949, n_E=2.0, C_sigma=None,
             m_sigma=None, rho_min=0.10, rho_max=0.30, sigma_s_pa=None,
             n_points=3, rms_rel=0.0,
             fit_method="解析（Timoshenko 梁单胞，ρ=0.1/0.01/0.001 三点定指数）",
             rho_range_source="analytical 合法区间 0–0.30；0.30 是细杆/Timoshenko 假设截断（本库设定，非原文）",
             note="1/s1=ρ²Es/1.681 → E100/Es=0.5949ρ²、ν=0.491、近各向同性（A=0.98）。"
                  "与 octet 同图对比即可看出 n=2 vs n=1。"
                  "rho_max 同样截到 0.30（细杆/Timoshenko 梁假设的上限），"
                  "ρ=0.50 的 0.1487 是外推值，查询 ⑫ 不会返回"),
        dict(id="GA_PRINT_BCC", structure="BCC (body-centered cubic)",
             source_id="SRC_PMC10336745",
             label="打印 BCC 大阵列的实测指数（与理论不一致）", C_E=None, n_E=1.0,
             C_sigma=None, m_sigma=None, rho_min=None, rho_max=None, sigma_s_pa=None,
             n_points=None, rms_rel=None,
             fit_method="原文 10×10×10 梁单元 FE，Fig 7b 趋势（未给前因子）",
             rho_range_source="not_reported（原文未给相对密度数值，只给 l=16 mm、d=1.75 mm；Fig 7 横轴仅图示）",
             note="BCC 理论是弯曲主导（n=2），但打印件节点体积/圆角把有效连接度抬起来，"
                  "原文大阵列 FE 给 n≈1。前因子原文未给，所以 C_E 留空——只当\"指数证据\"用，不能拿来算绝对值"),
    ]
    edges_ga_to, edges_ga_from = [], []
    for g in ga_rules:
        if g["structure"]:
            edges_ga_to.append(dict(FROM=g["id"], TO=g["structure"]))
        if g["source_id"]:
            edges_ga_from.append(dict(FROM=g["id"], TO=g["source_id"]))
    write_csv(os.path.join(OUT, "nodes_ga_rule.csv"),
              ["id", "structure", "source_id", "label", "C_E", "n_E", "C_sigma",
               "m_sigma", "rho_min", "rho_max", "rho_range_source", "sigma_s_pa", "n_points", "rms_rel",
               "fit_method", "note"], ga_rules)
    write_csv(os.path.join(OUT, "edges_ga_applies_to.csv"), ["FROM", "TO"], edges_ga_to)
    write_csv(os.path.join(OUT, "edges_ga_from.csv"), ["FROM", "TO"], edges_ga_from)

    write_csv(os.path.join(OUT, "edges_data_from.csv"), ["FROM", "TO"], edges_src)
    write_csv(os.path.join(OUT, "edges_matched_at_rho.csv"), ["FROM", "TO", "delta", "dstiff"], edges_rho)
    write_csv(os.path.join(OUT, "edges_similar_to.csv"), ["FROM", "TO", "dist"], edges_sim)
    write_csv(os.path.join(OUT, "edges_comparable_at_rho.csv"),
              ["FROM", "TO", "delta", "den", "cross_variant", "material_mismatch",
               "es_mismatch", "es_kind_a", "es_kind_b", "var_a", "var_b", "scalar_only"],
              edges_cmp)
    write_csv(os.path.join(OUT, "edges_validates.csv"),
              ["FROM", "TO", "residual", "metric", "kind", "rho", "En_exp", "En_sim", "rho_gap_rel"], edges_val)

    print(f"structures={len(structures)} specimens={len(specimens)} tensors={len(tensors)}")
    print(f"edges: instance={len(edges_instance)} rho_pairs={len(edges_rho)} "
          f"similar={len(edges_sim)} validates={len(edges_val)} "
          f"comparable={len(edges_cmp)} iso {n_iso_before}->{n_iso_after}")
    print("sources:", ", ".join(s["id"] for s in SOURCES))


if __name__ == "__main__":
    build()
