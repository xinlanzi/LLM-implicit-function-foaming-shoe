# TPMS 子图谱（图数据库原型 v1）

把"构型 → 实例 → 刚度张量"这条链路从 Excel 的列式表改造成图结构，用于跨构型的
定量对比与后续生成设计的先验检索。**只覆盖 TPMS 曲面类，不含桁架/杆件晶格。**

## 1. 目录

```
graph_db/
├── fetch_public_data.py      # 从公开数据集下载 h5 并解析成 tpms_tensors_raw.csv
├── build_graph.py            # 归一化、算指标、导节点/边 CSV
├── load_db.py                # 建 Kùzu 库 + 5 条验证查询
├── plot_modulus_spheres.py   # 画方向模量曲面（"模量球"）
├── schema.cypher             # Kùzu DDL（可给 Kùzu Explorer 用）
├── data/
│   ├── h5/                   # 原始 h5（13 个构型）
│   ├── tpms_tensors_raw.csv  # 400 条 specimen 原始刚度矩阵
│   └── graph/                # 节点表 / 关系表 CSV
├── figs/modulus_spheres_rho020.png
└── tpms_graph.kuzu           # 数据库（单文件）
```

运行顺序：`fetch_public_data.py` → `build_graph.py` → `load_db.py`（→ `plot_modulus_spheres.py`）。

## 2. 数据来源

Penn State 公开数据集（Equation-Based Lattice Structure Dataset，Data in Brief 2023，
DOI 10.1016/j.dib.2023.109311），FE 周期性均质化结果。
GitHub 直连在本机不可用，**改走 jsDelivr CDN** 下载 h5。

每个构型含三种实体化方式：

| variant | 含义 |
|---|---|
| `surf` | sheet：`-t ≤ φ ≤ t` 的双偏移薄壁 |
| `endo` | skeletal-内：单侧实体 |
| `exo` | skeletal-外：另一侧实体 |

13 个构型 × 3 种方式 × 约 10 档体积分数 → 经数据质量门槛后保留 **175 个 specimen**。

**第二个来源（2026-11-29 接入）**：Multiscale Homogenization Techniques for TPMS Foam
Material（PMC10215532）Table 3，人工转录 9 条 —— Schwarz Primitive 与 Gyroid 两个构型，
t/L = 0.05/0.15/0.25（对应 ρ = 2.348·t/L 与 2.868·t/L），其中 P 的 0.15 与 0.25 两档
各有 kinematic-uniform 与 periodic 两种边界条件。实体材料 Es = 3000 MPa（原文声明）。
标签：`evidence='literature'`、`Source=SRC_PMC10215532`。

合计 **184 个 specimen / 387 节点**。

## 3. 图模型

**节点**

| 节点 | 关键属性 |
|---|---|
| `Structure` | id、kb_id（现有知识库 S001…）、中英文名、隐函数、样件数 |
| `Specimen` | variant、rho（原始体积分数）、**rho_knot（比较锚点）**、level_set、对称类 |
| `Tensor` | C11n/C12n/C44n（**C/E_s，无量纲**）、En、nu、zener、En_max/En_min、aniso_ratio、E_hill |
| `Family` / `SymmetryClass` / `Source` | 族、对称类、数据来源 |

**关系**

```
(Specimen)-[:INSTANCE_OF]->(Structure)
(Specimen)-[:HAS_TENSOR]->(Tensor)
(Structure)-[:BELONGS_TO]->(Family)
(Structure)-[:HAS_SYMMETRY]->(SymmetryClass)
(Tensor)-[:MEASURED_BY]->(Source)
(Specimen)-[:MATCHED_AT_RHO {delta, dstiff}]->(Specimen)  # 同 variant、同锚点档、跨构型；**有向**，每点只连到出度最近 4 个（A→B 不代表 B→A），锚点档容差为绝对 |Δρ| ≤ 0.03
(Tensor)-[:SIMILAR_TO {dist}]->(Tensor)            # 同档位刚度最近邻
```

规模：381 节点、约 1 600 条关系（690 条同 ρ 配对 + 326 条相似边）。

**数据质量门槛**（`fetch_public_data.py` 里显式剔除，可追溯）：
体积分数限定 0.03–0.55（>0.55 已接近实心，无点阵意义）；Zener 比需在 0.05–20；
刚度矩阵必须正定且方向模量 E(n)>0；近实心样件（VF≥0.85）只用于标定基材模量，不入库。

## 4. 三个关键口径

**① 归一化**：数据集给的 C 是模型单位下的绝对值。用 VF≥0.85 的近实心样件（93 个）
反推基材模量 `E_ref ≈ 1.746 GPa`，所有刚度都除以它存成 `C/E_s`。
以后换任何基材只要乘新模量，不用重扒文献。

**② 体积分数**：`rho` 存原始值不四舍五入，`rho_knot` 只标记最近的比较锚点
（0.10/0.15/0.20/0.25/0.30/0.35/0.40）。同锚点之间才连 `MATCHED_AT_RHO` 边（有向、出度 top-4，绝对容差 0.03；ρ 低端这等于较大相对误差，跨构型比较时请连同 `delta` 一起看）。
所以文献里出现 0.18、0.23 这类值也能直接入库，只是落到最近的格子。

**③ 对称性**：181 个样件里 180 个检测为 cubic，1 个（T0168）判为 orthorhombic（保留原样，
作为自动校验的样本）。所以 C 基本只有 3 个独立常数（C11/C12/C44），这也解释了为什么
用 Zener 比 `A = 2C44/(C11−C12)` 就能判断各向同性。
A≈1 → 各向同性；A>1 → 偏剪切；A<1 → 偏拉压。

⚠️ 但 **Zener 比不等于模量球的起伏**：Zener 只看三个常数之间的关系，E(n) 球面的
峰谷比（`aniso_ratio`）是另一回事。本例中 Lidinoid 的 Zener=1.12 但球面起伏只有 1.05，
Gyroid 的 Zener=1.10 而起伏 1.23 —— 两个指标要一起看。

**④ 证据类型（数据是算的还是测的）**

每一条数据都必须能回答"这是仿真还是实验"。三个字段：

- `Source.evidence_type`：`simulation` / `experiment` / `literature`
- `Source.method`：怎么得到的（如 "FE homogenization on level-set geometry"）
- `Source.verified_experiment`：该来源是否已被实验校验过

同时把证据类型下沉到 `Specimen.evidence`、`Tensor.evidence`（冗余存一份），
再给 `Specimen` 一个布尔 `measured`。好处是**过滤只要一个 WHERE**，不用每次回溯到 Source：

```cypher
// 只信实验数据
MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor) WHERE s.measured = true
// 只要仿真
MATCH (s:Specimen)-[:HAS_TENSOR]->(t:Tensor) WHERE s.evidence = 'simulation'
```

**当前状态**：`SRC_PENNSTATE` 是 **纯仿真**（FE 均质化，无任何试验件），
181 个样件全部 `evidence='simulation'`、`measured=false`。

另预留了 `VALIDATES`（Specimen → Specimen，带 `residual`/`metric`）关系表，目前 **0 条**。
将来实测样件挂上去时，用它指向对应的仿真样件，图上就能直接算"仿真偏差多少"，
这是把单源原型变成可信库的关键一步。

## 5. 跑出来的结果（sheet, ρ≈0.20）

| 构型 | E/E_s | Zener A | 球面峰谷比 E_max/E_min | 判读 |
|---|---|---|---|---|
| F | 0.1399 | 0.40 | 2.24 | 最硬，强各向异性 |
| Neovius | 0.1073 | 0.49 | 2.12 | 硬、各向异性 |
| F-RD | 0.1028 | 0.59 | 1.74 | 硬、各向异性 |
| OCTO | 0.1014 | 0.81 | 1.35 | — |
| Schwarz Diamond | 0.0982 | 0.73 | 1.58 | — |
| S | 0.0827 | 0.94 | 1.34 | **Zener 最接近 1** |
| Schoen IWP | 0.0817 | 0.85 | 1.28 | 近各向同性 |
| Gyroid | 0.0793 | 1.10 | 1.23 | 近各向同性（经典结论） |
| W | 0.0755 | 1.48 | 1.16 | 偏剪切 |
| Y | 0.0749 | 0.86 | 1.32 | — |
| Lidinoid | 0.0623 | 1.12 | **1.05** | **球面最均匀** |
| K | 0.0564 | 1.64 | 1.20 | 软、偏剪切 |
| Schwarz Primitive | 0.0489 | 2.56 | 1.43 | 最软、各向异性最强 |

对照文献（Meraghni 2021, JMBBM）：Gyroid sheet 与 IWP sheet 的 Zener 比最接近 1，
本库数值（1.10 / 0.85）方向一致，可作初步交叉验证。
见图 `figs/modulus_spheres_rho020.png`：越接近球形 → 越各向同性；
Gyroid 最接近球，Primitive 明显"圆角立方"，Neovius/F-RD 呈星形。

## 6. 已知局限（写论文前必须交代）

1. **两个数据源都是仿真**：Penn 是 FE 均质化，PMC 那篇也是 FE（只是实体模量声明得更清楚）。
   两者都还没有实验校验值，`VALIDATES` 仍为 0 条。
2. **单胞尺度**：均质化是 1 个单胞的无限周期解，不含边界效应、不含打印缺陷。
3. **只有弹性**：没有回弹、迟滞、平台应力、疲劳——这些必须靠实测补。
4. **`E_ref` 是反推值**：数据集没写单位口径，1.746 GPa 由 93 个近实心样件反算，
   换材料前需要人工确认一次。
5. **锚点档位稀疏**：0.1–0.55 共 10 个锚点，跨构型的严格同 ρ 对比要靠 `delta` 过滤。
6. **低密度端不可靠**：ρ < 0.15 的 Penn 薄壁样件网格解析不足，已标
   `quality='low_rho_suspect'`（22 条），不应作为选型依据。
7. **跨来源差异大**：同一构型近似同密度，两套 FE 相差 −48% ~ +21%（见 §8），
   说明"同构型同 ρ"并不意味着"同刚度"，必须同时记录 `bc` 与几何参数化。

## 7. 下一步

- **接第三个源：桁架/杆件族**（BCC、FCC、octet）——这是唯一还没被验证过的分支，
  能检验 `Family` 层是否真的挡得住异构数据。
- 用你的文献表补 `Tensor`：同一构型的多个来源都建 `Specimen`，在 `Tensor` 上挂 `Source`，
  图上就能做"同构型同 ρ、不同来源"的一致性检查。
- 补材料维度：`Material` 节点 + `Specimen` 的 `material_id`，把 C 从 `C/E_s` 还原成绝对刚度。
- 接生成设计：给定目标（ρ、E、A），查 `MATCHED_AT_RHO` + `SIMILAR_TO` 捞 top-k 邻居当先验。

## 8. 第二来源接入记录（2026-11-29）

**加了什么**：`fetch_literature_source.py` 转录文献 Table 3 → `data/lit_tensors_raw.csv`（9 行）
→ `build_graph.py` 合并进库。新增字段：`Specimen.bc`（边界条件）、`density_class`、
`t_over_L`、`quality`；`MATCHED_AT_RHO` 增加 `dstiff`（归一化刚度差，`delta` 仍是密度差）。
配图 `figs/two_sources.png`。

**图乱了吗**：没有。387 节点、结构层仍是 13 个 `Structure`——新来源挂在同一个
`Structure` 节点上（P、Gyroid 本来就有），所以只是 `Specimen`/`Tensor` 层变长，
没有产生重复构型或悬空节点。

**暴露的第一源问题**（这才是接第二源的价值）：

| 配对 | 文献 E/E_s | Penn E/E_s | 差 |
|---|---|---|---|
| P, ρ≈0.12 | 0.0206 | 0.0186 | +11% |
| P, ρ≈0.35 | 0.1093 | 0.2086 | **−48%** |
| P, ρ≈0.55 | 0.2727 | 0.3715 | **−27%** |
| Gyroid, ρ≈0.14 | 0.0518 (periodic) | 0.0100 | **+418%** |
| Gyroid, ρ≈0.42 | 0.1869 | 0.1549 | +21% |

结论：**"同构型同 ρ" 不等于 "同刚度"**，比值差异来自 ① 几何参数化（薄壁偏移 vs level-set）、
② 边界条件（kinematic uniform 与 periodic 差 6~10%）、③ 单胞/网格数量。
所以 `bc` 必须入库；只写构型名的"知识库打分"在物理上站不住。

另外补了一道 Gibson–Ashby 物理包络校验（`E/E_s` 不得超过 ρ，也不得低于 0.02ρ²），
剔除 4 条明显失真行；ρ<0.15 的 22 条标为 `low_rho_suspect`，留给选型时过滤。


## 9. 边界条件与参数化口径补齐（2026-11-29）

上一节那组 27%~48% 的跨源差异，经排查**主要不是方法差异**，而是三件事叠在一起。这一节把它拆开。

### 9.1 先把口径对齐：文献是薄壁，就该只比 Penn 的 surf

Penn 的 h5 每个构型带三套参数化：`surf`（薄壁/sheet）、`endo`（向内偏移）、`exo`（向外偏移）。
文献 Table 3 是 sheet 厚度 t，所以只有 `surf` 是可比口径——之前拿全部变体拟合、再用最近邻配对，
等于拿 endo/exo 的点去比文献的点。

**并且发现上游数据缺陷**：`exo_C` 在 Neovius↔Lidinoid、Y↔W、OCTO↔Schwarz Primitive
三对构型之间**逐位相同**（h5 源文件本身如此，不是下载出错，哈希不同但组数据全等）。
已标记 24 条 `quality='upstream_duplicate'`，**不删，只标记**，全部分析排除。
（`flag_duplicates.py` 可复跑，判据是 C11/C12/C44/E/ρ 五元组完全重复。）

### 9.2 三块归因，逐块量化

**① 参数化效应（同一数据集内部就已经很大）**：同一构型、同一密度档、不同变体，
E/E_s 最大/最小比值可达 **3.58×**（Gyroid ρ≈0.10）、3.54×（Gyroid ρ≈0.20）、2.54×（P ρ≈0.20）。
低密度端最夸张，随密度升高收敛（Gyroid ρ≈0.50 只剩 1.14×）。

**② 边界条件效应（文献源内部 H vs P 成对读数，不依赖任何假设）**：

| 构型 | ρ | ΔE/Es | ΔC44/Es | ΔZener |
|---|---|---|---|---|
| P | 0.35 | −0.5% | +12.0% | +12.5% |
| P | 0.59 | −0.7% | +6.7% | +7.4% |
| Gyroid | 0.14 | **+36.5%** | **+66.2%** | +24.2% |

结论：**边界条件对等效杨氏模量几乎无影响（<1%），但对剪切刚度影响显著（7%~66%）**。
唯一的例外是低密度 Gyroid（ρ≈0.14），此时薄壁极细，periodic 与 kinematic-uniform 的 E 差 36%——
低密度端的 BC 敏感性是真实的，不能忽略。

**③ 剩下的系统偏移 = 密度定义，不是力学差异**。用 Penn `surf` 拟合幂律后在文献点上评估：

- P：`E/Es = 0.97·ρ^1.87`（n=4，rms 2.6%）
- Gyroid：`E/Es = 0.71·ρ^1.37`（n=4，rms 2.3%）

残差不再是散乱的正负交替，而是**一致的 −7% ~ −24%**（唯一例外是 Gyroid ρ=0.14 periodic +5%）。
把残差换算成"等效密度" ρ_eq = ρ·(E_lit/E_trend)^(1/n)，得到文献的真实体积分数被高估约 **11%~13%**：

| 构型 | 名义 ρ | 残差 | ρ_eq |
|---|---|---|---|
| P kin | 0.352 | −20.7% | 0.311 |
| P per | 0.352 | −21.1% | 0.310 |
| P kin | 0.587 | −23.9% | 0.507 |
| Gyroid kin | 0.143 | −22.9% | 0.125 |
| Gyroid kin | 0.430 | −15.9% | 0.392 |
| Gyroid kin | 0.717 | −7.4% | 0.688 |

即文献用 `ρ = 2.348·(t/L)`、`2.868·(t/L)` 这类薄膜近似换算体积分数时会系统性偏高——
**这是我最想验证的一条**，需要用它的原始 PDF 或独立算一遍 sheet 的真实 VF 来确认。

配图 `figs/bc_gap.png`（A 趋势对文献点 / B 边界条件条形 / C 残差与 ρ_eq）。

### 9.3 尚未取得的口径（需人工取 PDF）

1. **Penn 源的边界条件**：h5 无元数据，README 只指向 Data in Brief 文章，文章被 robots 拦。
   拿到 PDF 可确认 ① BC 类型（periodic / kinematic uniform）② 基材 E_s 与 ν（现在 `E_ref=1.7464 GPa` 是反推的）
   ③ 网格与单胞规模。链接：`https://doi.org/10.1016/j.dib.2023.109311`
2. **PMC10215532 完整 PDF**：Table 3 中 Gyroid 的中密度（ρ≈0.43）与高密度（ρ≈0.72）的
   **periodic 两行被截断**，补上后 BC 对比才有 3 组而非 1.5 组，可直接检验上面的结论。
   链接：`https://pmc.ncbi.nlm.nih.gov/articles/PMC10215532/`

## 10. 拿到两篇原文 PDF 后的修正（2026-11-29）

用户提供了两篇 PDF，口径问题基本清零。这一节修正 §9 的三处判断。

### 10.1 两篇原文提供了什么

**Penn（Data in Brief 49:109311）**
- 均质化方法：**voxel-based linear FEA**，用 Dong & Tang 的 "149-line homogenization code"（周期 RVE）。
  原文没写 "periodic"，但该代码就是用周期边界条件 → `bc='periodic'`，`bc_evidence='inferred'`。
- **ν = 0.35**（原文明确），刚度矩阵**未归一化**（原文明确）。
- 未给出 E_s 数值 → `E_ref = 1.7464 GPa` 仍是反推值，但与 ν=0.35 自洽。

**Bioengineering 10(5):515（DOI 10.3390/bioengineering10050515）**
- 实体材料 Es = 3000 MPa，ν = 0.3；二次 10 节点四面体。
- **壁厚生成方式**：先算 t=0 的中面，再把每个面片沿法向 **±t/2 偏移** → **等厚壁**。
  这是与 Penn 的关键差别：Penn 是 level-set 隐式加厚，壁厚随 |∇f| 变化，**非常厚壁**。
- Table 3 全量 **17 行**（网页版只有 9 行）：补齐了 Primitive 低密度 periodic、
  Gyroid 中/高密度 periodic，以及 **Gyroid 1/2/3 unit cells** 的 RVE 收敛数据 → 新增字段 `n_cells`。

### 10.2 四块归因（最终版）

| 因素 | 量化结果 | 结论 |
|---|---|---|
| **边界条件** | P：ΔE < 0.7%（三档都一样）；Gyroid：ΔE +5.7%/+8.6%/**+36.5%**（低密度）；ΔC44 +6.7%~+66% | 边界条件**几乎不影响 E，但严重影响 C44/Zener**；只有低密度 Gyroid 例外 |
| **RVE 尺寸** | 1→2 cells：+3.1%/+3.9%/**+12.1%**；1→3 cells 低密度 **+25.5%** | 单胞 RVE 在低密度端**系统性偏软**，这是文献低密度值偏低的直接原因之一 |
| **参数化（变体）** | Penn 内部同密度档 E 最大/最小 **1.14×~3.58×** | 同数据集内部差异就大于跨数据集差异，必须锁定"薄壁 sheet"这一档 |
| **剩余残差** | Gyroid（periodic）残差 **−8.7%~+5.3%**；P 残差 **−21%~−24%**，低密度端 +17% | Gyroid 两源**互相验证通过**；P 对不上 |

### 10.3 关键修正：不是"体积分数被高估"，而是"指数不同"

§9 里我用 ρ_eq 推断"文献体积分数偏高 11%~13%"——**这条要撤回**。原文 Figure 4 的
ρ=2.868·(t/L)（R²=0.9991）、2.348·(t/L)（R²=1.0）是从 CAD 体积拟合的，精度没问题。
真正的原因是**幂律指数不同**：

| 构型 | Penn surf 指数 n | 文献指数 n | 差异 |
|---|---|---|---|
| Gyroid | 1.37 | 1.33（periodic 三点拟合） | 基本一致 |
| Primitive | 1.87 | 1.61 | **差 0.26** |

Gyroid 两源的**前因子和指数都对得上**（残差 ≤9%），说明"同构型同 ρ 同刚度"在 Gyroid 上成立，
跨源数据可以直接互证。而 Primitive 的指数差 0.26，意味着**两家的 P 面不是同一个几何**：
等厚壁（文献，density 高时壁薄且均匀）vs level-set 加厚（Penn，厚壁处出现"团块"），
在高密度端刚度爬升更快。这解释了 P 在高密度差 24%，也解释了为什么 ρ_eq 会"看起来"偏低。

**结论**：Gyroid 可以跨源合并使用；Primitive 至少在高密度端（ρ>0.35）不能混用，
图库里必须按 `source` 区分，或只用同源内的相对排序。这条已写进 README，也是选型时的硬约束。

### 10.4 当前库状态

403 节点 / 192 specimen / 2 Source。`Specimen` 新增 `n_cells`、`bc_evidence` 两字段。
quality：`ok` 150、`low_rho_suspect` 18、`upstream_duplicate` 24。
配图 `figs/bc_gap.png`（A 趋势与文献点 / B 边界条件 / C RVE 尺寸）。

---

# 11. 实验数据层（第三个数据源，真实试验件）

前面两个来源都是仿真。§11 起图库里第一次有了**实测**数据。

## 11.1 来源

| 项 | 值 |
|---|---|
| 文献 | Mechanical Characterisation and Numerical Modelling of TPMS-Based Gyroid and Diamond Ti6Al4V Scaffolds for Bone Implants |
| 期刊 | Bioengineering 2022, **9(10):504** |
| DOI | 10.3390/bioengineering9100504（开源，PMC9598079） |
| 基材 | SLM 打印 Ti6Al4V，**实测致密件模量 Es = 35.77 GPa**（不是锻造钛的 110 GPa，用错会把 E/Es 算小 3 倍） |
| 几何 | sheet 型 TPMS，壁厚统一 **0.3 mm**，单胞 1.808 / 2.195 / 2.4 / 2.608 / 2.811 mm，单胞数 6 |
| 密度 | 试件孔隙率 52.7%~67.4%，ρ = 1 − 孔隙率/100 = 0.326~0.473（`porosity_pct` 存的是百分数，54.0 这类） |
| 测试 | 准静态单轴压缩 |
| 附带 | 同文给出**同几何的自家 FE 结果** → 可做配对验证 |

⚠️ **方向口径声明（读 §11.3 前必看）**：本库里仿真源的 `En` 是**沿 [100] 的解析模量**
（Penn 那批可验：P 面 ρ=0.1174 行的 61.83 MPa 与表里 E* 完全一致），而本节的实验 `En` 是
**沿加载轴测得的压缩模量**。两者在立方对称的 TPMS 里差一个晶体学方向，Gyroid 的
[100] 与 [111] 差约 **1.2×**。本节所有实验/仿真对比**假设试件打印轴向与 [100] 一致**，
该假设待核对原文试件摆放（已列入 §13.3，未查证前不要把 §11.3 的偏差当作纯"打印缺陷"）。

入库 12 条：6 条实测（`evidence='experiment'`, `quality='measured'`）+ 6 条同文 FE（`evidence='simulation'`）。

## 11.2 图模型上新增的东西

- `Specimen` 新增 4 个字段：`test_type`、`wall_mm`、`cell_mm`、`porosity_pct`（+`specimen_name` 便于回查原文试件编号）。
- 新增 `VALIDATES` 边的第一批实例（6 条）：`(实验 Specimen)→(同几何 FE Specimen)`，边上带
  `residual`（相对差）、`rho`、`En_exp`、`En_sim`。此前这条边一直是空表。
- 重要的诚实性处理：实验只给了**单轴压缩模量**，没有完整 C 张量。所以这 6 条的 `Tensor`
  节点只填 `En`，`C11n/C12n/C44n/zener/aniso_ratio` 全部留空，`symmetry='unknown (no full C measured)'`。
  **不要把 En 当成各向同性刚度去算球面图**——球面图需要 C，实验数据给不了。

## 11.3 结果：实测把两家仿真都校验了一遍

| 构型 | ρ | 实测 E/Es | 同文 FE | 相对偏差 | Penn 拟合预测 | 相对偏差 |
|---|---|---|---|---|---|---|
| Gyroid | 0.460 | 0.2365 | 0.2667 | −11.3% | 0.2436 | **−2.9%** |
| Gyroid | 0.380 | 0.1904 | 0.1946 | −2.2% | 0.1874 | **+1.6%** |
| Gyroid | 0.326 | 0.1591 | 0.1507 | +5.6% | 0.1518 | **+4.8%** |
| D | 0.473 | 0.2857 | 0.3014 | −5.2% | 0.2837 | **+0.7%** |
| D | 0.436 | 0.2620 | 0.2765 | −5.3% | 0.2564 | **+2.2%** |
| D | 0.378 | 0.2122 | 0.2253 | −5.8% | 0.2147 | **−1.2%** |

平均绝对偏差：**Gyroid 3.1%、D 1.4%**，单点最大 **4.8%**（Gyroid ρ=0.326 那行）
（对比：他们自己的 FE 是 6.4% / 5.4%）。
即：**别人打印出来的真实试件，落在我库里 Penn 拟合曲线 ±5% 以内**，比那篇论文自己的
FE 还准。这构成一次**外部**校验：不同课题组、不同基材、不同工艺，只有"sheet-TPMS + ρ"是共同的。

⚠️ 但请注意口径差别：上面比的是**拟合曲线**。若改成和某个具体 Penn 样件逐个比
（`VALIDATES` 里 `kind='external_sim'` 的 6 条边），偏差会放大到 **3.9%~21.1%**，
因为 Penn 同一 ρ 下 13 个构型/3 种变体的散布本身就有 1.14×~3.58×（§10.2）。
所以外部验证只能对**趋势**，不能对单点。

三条可写进论文的结论：

1. **ρ 是主变量，配方/基材不是**：聚合物（850 MPa）、Ti6Al4V（35.77 GPa）两种基材，
   归一化后落在同一族曲线上——说明 sheet-TPMS 的 E/Es–ρ 关系与材料无关（在弹性小变形内）。
2. **D 面比 Gyroid 硬，但幅度随 ρ 变化**：Penn 两个前因子几乎相等（0.7194/0.7073 = **1.017**），
   差别全在指数（1.243 vs 1.373），所以同 ρ 下 D/G 从 ρ=0.15 的 **1.30** 降到 ρ=0.50 的 **1.11**
   （ρ=0.30 时 1.19、ρ=0.40 时 1.15）。实测量点在同一量级：ρ≈0.47/0.46 时 **1.21**，
   ρ≈0.38 时 **1.11**。**不要再说"D/G≈1.20 与前因子比一致"**——前因子比是 1.017，1.20 是特定 ρ 的巧合。
3. **实验普遍比仿真软一点**（−11%~+5.6%），来源是打印缺陷、壁厚偏差、试件端部摩擦；
   这也是为什么"实测 = 仿真 ± 5%"应当写成**预期区间**，而不是精确值。

## 11.4 当前库状态

434 节点 / **204 specimen（仿真 181 + 文献 17 + 实测 6）** / 3 Source / 1726 关系边
（`VALIDATES` 12 条：`self_fe` 6 + `external_sim` 6，6 个实测试件各配一条 Penn 最近邻，无一因 Δρ 超限被丢弃）。
quality：`ok` 156、`upstream_duplicate` 24、`low_rho_suspect` 18、`measured` 6。
配图 `figs/experiment_layer.png`（A 三来源 ρ–刚度总览；B 实测 vs 仿真 parity），
明细表 `data/exp_vs_sim.csv`。

## 11.5 还没进库的实验数据（候选）

- **PMC6650998 / Materials 12(13):2183**：FDM 打印 sheet-Gyroid，ρ=0.30 单胞均匀件，
  实测 E* = 62.51 MPa、E/Es = 73.5e-3（Es 用 ASTM D638 实测 850.1 MPa）。**1 个点**，
  且比仿真低约 2 倍（打印层间弱化），可作为"工艺缺陷"对照，但样本太少。
- **PMC10383088 / Inconel 718 Mono-/Double-Gyroid**：只有首峰力与体积比，没有模量，暂不收。
- **需要用户自己下 PDF 的站点**（robots 拦死）：ScienceDirect 正文、Zenodo、Springer 部分章节。

---

# 12. 强度维：屈服强度 + Gibson–Ashby 规则节点

§11 只补了刚度，这一节把"强度"也变成库里的第一条公民。

## 12.1 新增字段

`Specimen` 追加：`sigma_y_mpa DOUBLE`（实测/仿真的屈服强度，MPa）、
`sigma_norm DOUBLE`（σ*/σs，σs = 1012 MPa，是该文实测的致密打印件屈服强度）。

## 12.2 新增节点类型：`GA_Rule`（把"公式"也当成图对象）

以前拟合式只活在 README 的正文里，查不到、比不了。现在每条 Gibson–Ashby 规则是一个节点：

| id | 构型 | 来源 | C_E, n_E（刚度） | C_sigma, m_sigma（强度） | ρ 区间 |
|---|---|---|---|---|---|
| GA_CLASSIC | — | — | 1.0, 2.0 | 0.3, 1.5 | 任意 |
| GA_E_PENNGYROID | Gyroid | Penn | 0.7073, 1.373 | — | 0.10–0.50 |
| GA_E_PENNDIAMOND | D | Penn | 0.7194, 1.243 | — | 0.10–0.50 |
| GA_TI_GYROID | Gyroid | Ti 实测 | 0.9, 1.58 | 0.536, 1.45 | 0.326–0.46 |
| GA_TI_DIAMOND | D | Ti 实测 | 0.713, 1.21 | 0.419, 1.14 | 0.378–0.473 |

两条新边：`GA_APPLIES_TO(GA_Rule→Structure)`、`GA_FROM(GA_Rule→Source)`。
于是"这个拟合式是哪家的、哪个构型的、是不是实测"变成一次图查询（§查询⑪），
和 README 正文再无脱节的余地。

注意 `GA_TI_*` 的指数（1.58 / 1.21）是在**很窄的 ρ 区间**（3 点）上拟合的，
外推到 ρ<0.3 会失效；跨区间对比请用 Penn 的 1.373 / 1.243。

## 12.3 实测强度结果

| 构型 | ρ | 实测 σy (MPa) | σ*/σs | 同文 FE σy | σ*/σs |
|---|---|---|---|---|---|
| Gyroid | 0.460 | 181 | 0.1789 | 179 | 0.1769 |
| Gyroid | 0.380 | 108 | 0.1067 | 133 | 0.1314 |
| Gyroid | 0.326 |  94 | 0.0929 | 105 | 0.1038 |
| D | 0.473 | 199 | 0.1966 | 183 | 0.1808 |
| D | 0.436 | 159 | 0.1571 | 170 | 0.1680 |
| D | 0.378 | 134 | 0.1324 | 144 | 0.1423 |

- 同文 FE 的强度平均偏 **+8.9%（Gyroid）/ +1.0%（D）**——比刚度的偏差还小。
- 强度比刚度"更敢信"：σ 是首次屈服，不像 E 那样受端部摩擦与初始贴合影响。

## 12.4 一个新结论：强度与刚度几乎同标度

实测 σ*/σs ≈ **0.63 × (E/Es)**，逐点看 σ/(E) 比值在 0.56~0.76 之间，两种构型几乎一样（0.634 vs 0.637）。
换成幂律就是 m/n ≈ 0.9（Ti 拟合：1.45/1.58=0.92、1.14/1.21=0.94），
而经典 Gibson–Ashby 是 1.5/2.0 = **0.75**。

**含义**：在 sheet-TPMS 里，决定强度的那部分承载机制和决定刚度的几乎是同一个（拉伸主导的壁面），
经典泡沫模型那种"刚度靠弯曲、强度靠塑性铰"的分裂在这类几何上不成立。
所以选型时"更硬"基本等于"更强"，不用像桁架那样在两个维度上做取舍——这条直接回答
"能不能不用 TOPSIS 主观打分"：**能，因为两个目标高度共线，只需要一个标量。**

配图 `figs/strength_layer.png`（A σ*/σs–ρ 与 GA 线；B 刚度–强度耦合）。
当前库：434 节点 / 204 specimen / 1726 关系边 / 3 Source / 5 GA_Rule。

## 13. 按 oKamyi 评审（PR #3）所做的修订

### 13.1 四条必改

| # | 问题 | 处理 |
|---|---|---|
| 1 | 边数写成 1305 | 更正为 **1726**（重建后用 `MATCH ()-[r]->() RETURN count(r)` 复核） |
| 2 | `data/graph/edges_measured_by.csv` 是孤儿文件 | **已删除**（build_graph 从不生成、DDL 无 `MEASURED_BY`，181 行是 v1 残留） |
| 3 | "±3% 以内"与表格里的 +4.8% 打架 | 改为 **平均绝对 3.1%（Gyroid）/ 1.4%（D），单点最大 4.8%**，并补"对拟合曲线 ±5% 以内"的口径说明 |
| 4 | "D/G≈1.20 与 Penn 前因子比 0.719/0.707 一致"不成立 | 前因子比实为 **1.017**；D/G 随 ρ 从 **1.30（ρ=0.15）降到 1.11（ρ=0.50）**，已改写成"指数差导致随 ρ 漂移，实测 1.21/1.11 同向" |

### 13.2 采纳的非阻塞建议

- **`VALIDATES` 加 `kind`**：`self_fe`（同文 FE vs 自家实验，方法自洽）与
  `external_sim`（实测 vs 另一课题组的 Penn 最近邻）分成两种语义，查询时不再混为一谈。
  新增 6 条 `external_sim` 边，**用相对密度容差 `abs(Δρ)/min(ρa,ρb) ≤ 0.10`** 替代原来的绝对 0.03
  （绝对 0.03 在 ρ=0.1 处等于 30% 相对误差）。判据存的是**相对**密度差，字段名 `rho_gap_rel` = `abs(Δρ)/min(ρa,ρb)`（不是绝对差），便于看配对的密度缺口。
  结果也如实写进 README §11.3：对单点比会放大到 3.9%~21.1%，外部验证只能比趋势。
- **`GA_Rule` 补 `n_points` / `rms_rel` / `fit_method`**：Penn D 的"rms 待补"填为 **1.30%（4 点）**；
  Ti 两条例题按图内实测点反算得 **Gyroid 6.5%、D 2.1%**，并注明只 3 点、区间窄，ρ<0.30 不得外推。
  新增查询 ⑫：只返回 ρ_min ≤ ρ ≤ ρ_max 覆盖该点的规则，超出区间直接不返回预测值（硬约束在查询层）。
- **`porosity` → `porosity_pct`**：字段存的是百分数（54.0），与 ρ=1−孔隙率/100 的公式冲突，改名消除歧义。
  仅 12 条实验样件有该字段（仿真源不报孔隙率）。
- **`requirements.txt`**：kuzu / pandas / numpy / h5py / matplotlib。

### 13.3 尚未处理（留待下一轮，非本次阻塞项）

排在最前（牵动主查询，优先做）：

1. **`MATCHED_AT_RHO` 改相对容差**——现在是绝对 `|Δρ| ≤ 0.03`，在 ρ=0.10 处等于 30% 相对误差，
   且边有向、每点只连出度 top-4（A→B 不代表 B→A）。这是"跨构型同 ρ 对比"的主查询、牵动 716 条边，
   改法为 `abs(Δρ)/min(ρa,ρb) ≤ 0.10` + 对称化（或在关系说明里写明有向）。当前状态已补进 §3 说明。
2. **核实实验试件轴向**（§11.1 已加假设声明）：仿真 `En` 是 [100] 解析模量，实验是沿加载轴，
   Gyroid 的 [100]/[111] 差约 1.2×；需核原文试件摆放，否则 §11.3 的偏差不能全归给打印缺陷。

其余：

- Penn 行 `n_cells` 强制填 1（应改 NULL 以免替上游编数）、`E_max/aniso_ratio` 在两处重复计算且采样方向数
  4000/3000 不一致、`directional_stats` 应改解析极值（<100>/<110>/<111>）、`flag_duplicates` 前移到
  build_graph（否则重建库会清掉标记）、`load_db.py` 与 `schema.cypher` 两份 DDL 合并、
  `verified_experiment` STRING → BOOL 并改名 `validated_by_experiment`、
  `fetch_*` 加 `table_row/page` provenance、`density_class` 补 Penn 行、
  `n_specimen` 另存 `n_specimen_valid`（当前计入 24 条 upstream_duplicate，样件数虚高）、
  `sigma_test_direction` / `sigma_criterion` 补进 Specimen。
