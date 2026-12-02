# 补 C 张量的候选源（v4.5 之后，2026-12-02）

库里还缺完整 C 的样件按构型分（`kuzu` 现查，缺 82 条 / 315。分母 315 里新增的 8 条已带完整 C，见下）：

> **v4.5 更新**：第 6 条（ASME JEMT 2021）已入库 —— Kelvin 与 Diamond 杆系各 4 条（ρ=0.05/0.10/0.15/0.20），
> 由原文 (E, ν, G) 闭式解反解 C，标 `analytical` + `derived_from_E_G_nu`，见 README §23。
> 第 7 条（T&F 2024）PDF 已到手，但**逐密度数值在补充材料 Table S2 里**，该文件被 Cloudflare 403 拦住，待手动下载。


| 构型 | 缺 C 的样件 | 族 | 备注 |
|---|---|---|---|
| Diamond (strut lattice) | 12 | 桁架 | 都灵 EBM 单胞实测，只有 E/UCS |
| Octahedral cell | 10 | 其他胞元 | 二手汇编，只有 E/σy |
| D（skeletal） | 10 | TPMS | Metals 2024 打印件，只有 E |
| Gyroid | 9（+6 surf +6 FG） | TPMS | 汇编/实测都有，只有 E |
| D（surf） | 6 | TPMS | BioE2022 Ti，只有 E |
| Kelvin cell (open) | 6 | 桁架 | 二手汇编 |
| Voronoi (stochastic) | 5 | 随机 | 二手汇编 |
| Rhombic dodecahedron | 3 | 其他胞元 | 二手汇编 |
| BCC / FCC | 2+2（含 FG/unknown） | 桁架 | PMC10336745 打印实测 |
| D_UNK | 2 | 其他胞元 | 实体未定 |

ADEM 2025（`10.1002/adem.202402567`）已补 D / Gyroid / P 的 sheet 版（15 条，见 README §22）。

---

## 一档：能直接拿到数（开架 PDF / 全表）

1. **Cardiff 综述章节（开架 PDF）** — 《The Elastic Properties and Yield Strengths of Low-Density Honeycombs and Open-Cell Foams》
   `https://orca.cardiff.ac.uk/164720/1/Book%20chapter%20-%202023.pdf`
   给 Kelvin（tetrakaidecahedron/BCC 模型）与随机 Voronoi 的 E₁、G₁₂、ν₁₂、K 的解析式与文献汇总。
   → 能补 **Kelvin cell、Voronoi** 的 C11/C12/C44（由 E、G、ν 按立方/各向同性关系反算），但要标 `analytical`。

2. **Hedayati et al. 2018, J. Biomed. Mater. Res. B 106:386（TU Delft 开放）**
   `https://repository.tudelft.nl/record/uuid:b9365141-729e-46ad-9b45-b6e0e9bafb6c`
   （文内 PDF：`Comparison_ver4.pdf`）
   cube / **rhombic dodecahedron** / **Kelvin** / Weaire–Phelan / diamond 的 E、G、ν、σy、τy vs 相对密度与截面形状。
   → 能补 **Rhombic dodecahedron、Kelvin**，且 G 直接给 → C44 不用反推。风险：圆锥/方/三角截面混排，截面要挑同一档。

3. **Imperial College（开架）** — Prediction of anisotropic mechanical properties for lattice structures
   `https://spiral.imperial.ac.uk/server/api/core/bitstreams/74b2aa98-2e44-497f-87ca-247f669c88b6/content`
   Ti 随机点阵 + 尼龙 **rhombic dodecahedron** 的 fabric-tensor 模量模型，含多方向（15 方向）实测/仿真。
   → 补 rhombic 的方向性；但它给的是 fabric 幂律，不是 6×6 张量，要用得自己按 fabric 重建。

4. **Univ. Reims（开架）** — Effective Compressive Elastic Behavior of Rhombic Dodecahedron Structure
   `https://hal.univ-reims.fr/hal-03360642v1/file/S0263822320334292.pdf`
   菱形十二面体的解析 + 梁有限元 + 实验，只有压缩方向模量与边界约束讨论。→ 只能补 E，不补张量。

## 二档：有 C 但被挡（要你手动下 PDF，或走图书馆）

5. **Zhu, Blal, Cunsolo, Baillis, IJSS 2017** — Micromechanical modeling of effective elastic properties of open-cell foam
   DOI `https://doi.org/10.1016/j.ijsolstr.2017.02.031`
   免费预览页（只有封面，正文拿不到）：`https://daneshyari.com/article/preview/4922555.pdf`
   **这是最对症的一篇**：给出 Kelvin 开孔泡沫 C11*/C12*/C44* 的通用解析律（含形态函数），以及随机 Voronoi 模型的逐分量统计均值。
   → 能同时补 **Kelvin + Voronoi**，且是归一化张量，直接可用。**需要你把正文 PDF 搞到。**

6. **ASME J. Manuf. Sci. Eng. 143(2):021007** — Elasticity of Anisotropic Low-Density Lattice Materials
   `https://asmedigitalcollection.asme.org/materialstechnology/article-pdf/143/2/021007/6642553/mats_143_2_021007.pdf`
   9 种空间点阵（octet、Kelvin、diamond、rhombicuboctahedron a/b、double-pyramid dodecahedron 等）的**完整弹性张量与对称性判定**。
   → **已入库（v4.5）**：只取了与库内同拓扑的两支（Diamond Eq.58、Kelvin Eq.60），
   其余（cube、tetrakaidekahedron、rhombicuboctahedron a/b、double-pyramid dodecahedron）库内没有对应构型节点，
   要么新建节点、要么放弃，未擅自挂到别的构型上。

7. **Taylor & Francis 2024** — Stiffness, strength, anisotropy, and buckling of lattices derived from TPMS and Platonic/Archimedean solids
   `https://doi.org/10.1080/15376494.2024.2340066`
   13 种杆系（含由 TPMS 派生的杆系）的 E、G、K、各向异性 vs ρ（0.1%–37%）。
   → **正文 PDF 已到手（2026-12-02）**，但正文只给指数 n 与表 2 分叉密度；真正的逐密度数值在
   补充材料 **Table S2 / S6**（`Download MS Word (3.6 MB)`），`tandfonline.com/action/downloadSupplement?...`
   返回 403（Cloudflare）→ 需要你在浏览器里点一次下载，拿到的 .docx 直接给即可。

8. **Wiley, Adv. Eng. Mater. 2023** — Simulative Determination of Effective Mechanical Properties for Digitally Generated Foam Geometries
   `https://doi.org/10.1002/adem.202300340`
   随机 Voronoi 泡沫均质化 + 各向同性检验 + GA 拟合。→ 补 **Voronoi**；订阅。

9. **BCC 波纹杆（PDF 在 shturl 代理，原始出处待定）**
   `http://www.shturl.cc/d7c298474f4ff6a489e728879e107104`
   BCC/FCC 单胞全弹性常数（轴向/横向/剪切归一化 + 泊松比）。→ 补 **BCC / FCC**；但波纹杆 ≠ 直杆，口径要标清。

10. **PAS 期刊 AMM-2018（开架 PDF）** — Computational Modeling of the Elastic Property of 3D Open Cell Foams
    `https://rhis.czasopisma.pan.pl/Content/107991/AMM-2018-3-11-Nie.pdf`
    泡沫三个方向的 E、ν、G12 计算流程与结果。→ 补 Voronoi/Kelvin 的方向性，量级参考。

## 三档：拿不到张量，只能补 E（建议只作交叉校验）

- `10.1080/14686996.2022.2157682`（Voronoi 深度学习逆设计，含 10000 组 Voronoi 的 ρ–E 标签，但没放张量）
- `10.1155/2022/4243476`（菱形十二面体均质化拟合：E、G、ν 随 ρ 的多项式系数，可作为解析拟合源）

---

## 建议的执行顺序

1. 先补 **Kelvin + Voronoi**：Zhu 2017 的解析律（需 PDF）+ Cardiff 综述的解析式互为校验，两条独立路径对得上才入库。
2. 再补 **Rhombic + cube**：Hedayati 2018 开架，E/G/ν 齐全，直接算 C11/C12/C44。
3. **BCC/FCC**：等 BCC 波纹杆那篇的原始出处（shturl 是代理，得回溯 DOI）。
4. **Diamond strut / D skeletal / Octahedral**：暂无一手张量源；这三个建议保持"只有 E"，不硬凑。

口径铁律（沿用现有约定）：任何"由 E/G/ν 反算"的行，`evidence` 只能写 `analytical`，
`es_source` 写明分母，`ref_string` 标 `derived_from_E_G_nu`，绝不冒充原文报过 C。
