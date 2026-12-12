# 点阵结构子图谱（当前数据版本 v4.5）

本目录由早期“只覆盖 TPMS 曲面”的原型逐步扩展而来。**当前 main 数据也包含桁架/杆系、实验/文献层、强度与 SEA 字段，不再是 TPMS-only 原型。**旧版章节保留为逐次数据变更记录；其中节点规模和历史结论只适用于章节注明的版本，不应当作当前全库概览。

## 当前状态与安全重建

- 当前提交 `49bf547f1343f44b7c50e262e95200891907ad0c` 的图 CSV：678 节点、3200 边、315 个 specimen；以提交中的 CSV 为准，README 数字可用下方计数脚本核对。
- CSV 的当前生成脚本是 `build_graph.py`；建库 DDL 和查询的唯一真源是 `load_db.py`。`schema.cypher` 是早期 schema 原型，字段已过时，不要用它创建当前数据库。
- `Structure.kb_id` 中的 `S001…` 是初版 Excel 知识库的结构编号，用于历史追溯；这不表示 Excel 仍是当前知识库真源。当前结构、样件、张量和关系以 `graph_db/data/graph/` 与 `load_db.py` 为准。
- `python load_db.py` 默认目标为 `graph_db/tpms_graph.kuzu`。若该数据库或 sidecar 已存在，会拒绝继续且不覆盖。要覆盖必须显式 `--force`；也可用 `--db-path` 选用新路径。重建会删除指定目标及其 `.wal` / `.lock` sidecar。
- 示例（在 `graph_db/` 目录运行）：`python load_db.py --db-path "$(mktemp -d "${TMPDIR:-/tmp}/tpms-smoke.XXXXXX")/tpms_graph.kuzu"`。目标路径每次新建且默认不覆盖。`--force` 会删除指定路径及 sidecar，只有明确希望重建该路径时才使用。

依赖和 Python 版本见根目录 `requirements.txt`（Python `>=3.9`）；也可仅为本子目录安装 `python -m pip install -r requirements.txt`。版本下限不是跨平台验证承诺。若运行优化器的密钥弹窗，Linux 通常还需系统 Tk 包（如 `python3-tk`）。

当前计数可用 Python 标准库核对，无需安装依赖：

```bash
python - <<'PY'
import csv, glob, os
counts = {}
for path in glob.glob('data/graph/*.csv'):
    with open(path, encoding='utf-8', newline='') as f:
        counts[os.path.basename(path)] = sum(1 for _ in f) - 1
nodes = sum(n for name, n in counts.items() if name.startswith('nodes_'))
edges = sum(n for name, n in counts.items() if name.startswith('edges_'))
print(f'nodes={nodes}, edges={edges}, specimens={counts["nodes_specimen.csv"]}')
PY
```

早期版本详细数据记录从下文开始；其历史计数与查询结论不能跨版本直接拼接。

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

v3 时点：434 节点 / **204 specimen（仿真 181 + 文献 17 + 实测 6）** / 3 Source / 1726 关系边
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
当时库规模：434 节点 / 204 specimen / 1726 关系边 / 3 Source / 5 GA_Rule（接入桁架层后为
**484 节点 / 224 specimen / 1836 边 / 6 Source / 8 GA_Rule**，见 §14）。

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

---

## 14. 桁架/杆系层（v4）

### 14.1 为什么必须另找数据源

Penn State 那套 h5 数据集只有 **13 种 TPMS 曲面**（各有 surf / endo / exo 三套参数化），
**不含任何杆系构型**。所以桁架层不是"从同一个源多取点"，而是**换数据源、换证据类型**。
本轮选定四种：**octet-truss、BCC、FCC、Kelvin（开孔单胞）**——刻意让它们覆盖两个极端
（拉伸主导 vs 弯曲主导）与一个中间态，而不是挑一组彼此相似的构型。

### 14.2 第三种证据：`evidence='analytical'`

v3 的证据链只有 `simulation` / `literature` / `experiment` 三类。桁架层新增第四类
**`analytical`（解析闭式解）**——它不是仿真（没有离散单元、没有边界条件），
也不是实验（没有任何试件），而是**"细杆 + 销接"假设下推出的解析式**。

入库存的是**系数**，不是一段曲线：`GA_Rule.C_E` 与 `n_E` 写进库，ρ 档由
`fetch_truss_sources.py` 按 0.10→0.50（步长 0.05）逐档求值，共 9 点/构型。
矩阵不是手抄公式，而是**从柔度矩阵数值求逆**得到，避免漏项：

| 构型 | 柔度矩阵给出的量 | 导出 |
|---|---|---|
| octet | C11=0.1667 ρ̄ E_s、C12=0.0833 ρ̄ E_s、C44=0.0833 ρ̄ E_s | E₁₀₀/E_s=ρ̄/9、E₁₁₁/E_s=ρ̄/5、ν=1/3、Zener **A=2.0** |
| Kelvin | C11=11.76 ρ̄² E_s、C12=11.36 ρ̄² E_s、C44=0.1963 ρ̄² E_s | E/E_s=0.5949 ρ̄²、ν=0.4914、**A=0.984** |

自检（脚本内 assert，跑通后才写 CSV）：octet 在 ρ̄=0.2 时 C11n=0.1667 / C12n=0.0833 /
C44n=0.0833、E/Es=0.1111ρ̄=0.0222、ν=1/3、A=2.0；Kelvin E/Es=0.5949ρ̄²、A≈0.98。

**两源交叉校验**：arXiv:1512.07512 独立复算 octet 得 ρ̄E_s/9 与 ρ̄E_s/12，与 Deshpande 2001
完全一致；Kelvin 的 0.5949 系数取该文的 Timoshenko 梁单胞结果。所以 octet 的两个来源
不是"抄来抄去"，而是同一结论被两次独立推导。

> ⚠️ 口径提醒：`analytical` 行**只给刚度、不给强度**（闭式解是线弹性小变形，压不到屈服），
> 且**只比趋势、不比单点**——它对"细杆"成立，实测件有节点体积和圆角，两者不可直接逐点对照。

### 14.3 拓扑决定指数：n=1 与 n=2

这是桁架层进库后最值得说的一句话：**同是"点阵"，刚度对密度的指数由拓扑决定，不是由材料决定。**

- octet-truss：杆件受轴力，**n=1**（ρ̄/9）；
- Kelvin 开孔单胞：杆件受弯，**n=2**（0.5949ρ̄²）；
- Gibson–Ashby 经典开孔泡沫：n=2（0.3ρ̄²，仅作参考线，系数是经典值而非本库来源）。

两条线在 **ρ≈0.19** 处交叉（解 ρ/9 = 0.5949ρ²）。ρ<0.19 时拉伸主导更硬（同样质量下杆件更省），
ρ>0.19 后弯曲主导的 Kelvin 反超。**这个交叉点是可复算的，不是拟合出来的。**

配图 `figs/truss_layer.png` 面板 A 画的就是这个：两条解析线、TPMS 灰点云、BCC/FCC 实测点。
图上另标了 **ρ≈0.30 的有效性边界**——闭式解的"细杆"假设在 ρ 上到 0.4–0.5 时失效
（杆件相互并拢、节点体量占比过大），所以 `GA_TRUSS_OCTET` / `GA_TRUSS_KELVIN` 的
`rho_max` 停在 0.30，超出区间查询 ⑫ 会拒绝返回预测值。

### 14.4 一个新结论：同一 ρ 下"连续壁面"比"杆件"更硬

ρ=0.20 档，全部 17 个构型按 E/E_s 排序（面板 B）：

| 排名 | 构型 | E/E_s | 备注 |
|---|---|---|---|
| 1 | F（surf） | 0.1399 | 薄壁曲面里最强 |
| 2 | Neovius | 0.1073 | |
| 3 | FRD | 0.1028 | |
| 4 | OCTO | 0.1014 | |
| 5 | D（surf） | 0.0982 | |
| … | S / IWP / Gyroid / W / Y | 0.0827 → 0.0749 | |
| 12–13 | Lidinoid 0.0623 / K 0.0564 / P 0.0489 | | 薄壁曲面里最软 |
| 14 | **Kelvin（解析）** | **0.0238** | 弯曲主导 |
| 15 | **Octet（解析）** | **0.0222** | 拉伸主导 |

结论：**ρ=0.20 时最好的薄壁 TPMS（F，0.1399）比 octet-truss 解析值（0.0222）硬约 6.3 倍，
比最软的 P（0.0489）也硬 2.2 倍**。也就是说在这个密度区间，"薄壁连续曲面"整体压在"杆件"之上——
即使 octet 是经典意义上最优的拉伸主导拓扑。

两点必须写清楚，否则这句话会被误读：

1. **这是不同假设下的比较**：octet 的 ρ̄/9 是**销接细杆**的解析下限，真实打印 octet
   有节点体量、杆端固接，实测通常比 ρ̄/9 高 1.5–3 倍；TPMS 侧是**有限元**（壁厚是真实几何）。
   所以"6.3 倍"是"理想杆 vs 真实薄壁"之差，不能读成"octet 打印出来一定输"。
   §14.5 的 BCC 实测正好给了这个差距的反向证据（打印件比解析值硬约 4 倍）。
2. **同密度下打印件已经能反超**：ρ≈0.065 时，打印 BCC 实测 `E/Es=0.0302` 高于 octet-truss
   解析值 `0.0222`（后者是 ρ=0.10 的闭式解，ρ=0.065 时按 n=1 约 0.0144）。所以上面那句
   "薄壁曲面整体压在杆件之上"**只在 ρ≈0.20 这个档、且对"理想细杆"成立**；
   打印带来的节点体量与杆端固接会把杆系的实测值抬上去，杆系并非普遍弱于曲面
   —— 这也正是本库把 `evidence` 分成 simulation/literature/experiment/analytical 四类的原因。
3. **曲面强在哪个方向要分开看**：TPMS 的 0.0982 是 `En`（[100] 解析模量），octet 的 0.0222
   是等效各向同性下限（A=2.0 说明它是各向异性最强的构型之一），两者方向性不同，
   §11.1 那条"仿真 [100] vs 实验加载轴约 1.2×"的假设同样适用于这条对比。

### 14.5 打印实测：BCC 与 FCC 把"节点效应"量化出来了

来源 PMC10336745：PLA 打印单胞，l=16 mm、杆径 d=1.75 mm，压缩实测 SC 71.05±8.23、
**BCC 91.43±5.19**、**FCC 139.8±18.4 MPa**；同批致密件压缩模量 **E_s=3028±281 MPa**
（拉伸狗骨 3385 MPa，此处取压缩口径）。

| 构型 | ρ（本库反算） | En=E/E_s | 若按 n=2（Gibson） | 若按 n=1 | 实测按 n=1 反推 C |
|---|---|---|---|---|---|
| BCC | 0.0651 | **0.0302** | 0.0042（实测是其 7.2 倍） | 0.0651 | 0.464 |
| FCC | 0.0797 | **0.0462** | 0.0064（实测是其 7.2 倍） | 0.0797 | 0.580 |

**ρ 的来源必须交代**：原文没有直接报相对密度，本库用**一阶几何式**由 d/L=0.109375 反算：
SC=3π/4(d/L)²=0.0282、**BCC=√3π(d/L)²=0.0651**、**FCC=(3√2π/2)(d/L)²=0.0797**，
逐条写进 `rho_source='geometric (d=1.75mm, L=16mm, first-order, node overlap ignored)'`，
与 `rho_source='reported'` 分开，不冒充原文报值。一阶式忽略节点重叠，真实 ρ 偏高 →
真实 C 偏低，这条差会进一步缩小"实测 vs 解析"的倍数（即上表的 7 倍是偏大的上界）。

原文自己的结论是**大阵列 FE 拟合 n≈1**，与 BCC 理论 n=2 不符；作者归因于
**节点体积/圆角抬高有效连接度**（把弯曲主导的拓扑拉向拉伸主导）。本库照实入库：
`deformation_regime='bending (but printed array n≈1; node volume raises effective connectivity)'`，
并给 `GA_PRINT_BCC` 只填 `n_E=1.0`、`C_E=NULL`（原文没给前因子，不编），`rms_rel=NULL`。
`n_cells=1` 且 note 写明：原文需 ≥7×7×7 才进平台区，单胞试样有边界效应，
0.0302 落在"偏硬"的一侧。查询 ⑭ 把 `analytical` 与 `experiment` 分开统计，
避免拿单胞实测去当"构型性能"。

### 14.6 schema 变更

`Structure` 新增：

| 字段 | 用途 |
|---|---|
| `deformation_regime` | `stretch-dominated` / `bending-dominated` / `mixed`，桁架 4 构型全部填；TPMS 行留空（薄壁曲面的"拉伸/弯曲主导"不适用同一分类） |
| `rho_formula` | 该构型 ρ 与几何参数的解析关系（如 octet `ρ̄=6√2π(a/l)²`）；TPMS 行留空 |

`Specimen` 新增：

| 字段 | 用途 |
|---|---|
| `topology` | `strut` / `sheet`，把"杆系"与"薄壁曲面"在同一张表里分开 |
| `strut_d_over_L` | 杆径/单胞边长，仅杆系有；解析行由 a/l 换算 |
| `rho_source` | `reported` / `geometric (...)`，区分"原文报的相对密度"与"本库按几何式反算" |

桁架 4 构型挂在已存在的 Family 节点 `桁架/杆件晶格` 下（`BELONGS_TO`），
Structure id 直接用可读名（`Octet-truss`、`Kelvin cell (open)`、`BCC (body-centered cubic)`、
`FCC (face-centered cubic)`），不再套 TPMS 的 `T00x` 编号。

### 14.7 新增查询

- **⑬ 同 ρ 跨族对比**：给定 ρ 邻域，同时返回 TPMS（灰）与桁架（蓝）的 E/E_s 及 `evidence`，
  直接复现面板 B 的排序。
- **⑭ 桁架层按证据分类**：`analytical`（18 条）/ `experiment`（2 条）分列，
  并只对 `analytical` 返回 `GA_Rule` 的 C_E / n_E / rms_rel，防止把实测单胞和解析上限混算。

查询 ⑫ 的区间硬约束在桁架层生效：`GA_TRUSS_OCTET` 与 `GA_TRUSS_KELVIN`（0.10≤ρ≤0.30）
在 ρ=0.20 返回 **0.0222 / 0.0238**，ρ=0.45 时两者都返回空——不会给一个"看起来能用"的数。

### 14.8 库现状（v4）

```
节点 484 = Structure 17（TPMS 13 + 桁架 4）+ Specimen 224 + Tensor 224 + Source 6
         + GA_Rule 8 + Family 3 + SymmetryClass 2
边  1836 = INSTANCE_OF 224 + HAS_TENSOR 224 + DATA_FROM 224 + GA_FROM 7 + GA_APPLIES_TO 7
         + BELONGS_TO 17 + HAS_SYMMETRY 19 + MATCHED_AT_RHO 734 + SIMILAR_TO 368 + VALIDATES 12
```

v3→v4 增量核对：Specimen/Tensor 各 +20、Structure +4、Source +3、GA_Rule +3，边 +110 =
20×3（instance / has_tensor / data_from）+ 4（belongs_to）+ 4（has_symmetry）+ 3（ga_from）
+ 3（ga_applies_to）+ 18（matched_at_rho）+ 18（similar_to）+ 0（validates 不变）。

新增来源：

| id | 来源 | 用途 |
|---|---|---|
| `SRC_DESHPANDE2001` | Deshpande, Fleck & Ashby, JMPS 49:1747–1769, 2001（DOI 10.1016/S0022-5096(01)00010-2） | octet 销接杆闭式解 |
| `SRC_CORNELL2016` | arXiv:1512.07512v2 / MSEC2016-8849 | Kelvin 单胞系数 + octet 独立复算（交叉校验） |
| `SRC_PMC10336745` | PMC10336745（DOI 未取到，`doi` 记空） | BCC/FCC PLA 打印压缩实测 |

### 14.9 仍然缺什么

- **桁架层的强度**：目前全部是刚度。BCC/FCC 原文有压缩强度（91.43/139.8 MPa），
  但缺对应致密件屈服强度 σ_s，无法算 σ/σ_s，所以**没有入强度层**——不拿绝对 MPa 跨材料比。
- **打印 octet 实测**：这是把"解析下限 vs 真实打印件"那 1.5–3 倍差距钉死的关键一条，库里还没有。
  需要一组 ρ 与 En 对，最好带 E_s，否则只能进刚度层进不了排序。
- **`MATCHED_AT_RHO` 仍是绝对容差**：桁架 4 构型只落在 0.10–0.50 的 9 个档位，
  与 TPMS 的 204 个样件配对时，绝对 0.03 的偏差在 ρ=0.10 处等于 30%——与 §13.3 第 1 项同一件事，下轮一起改。
### 14.10 顺手修掉的一个底层 bug：刚度矩阵只填了上三角

接桁架层时，查询 ⑬ 排出来的 `E_max/E_min` 很怪：Kelvin 明明是近各向同性（Zener A=0.984），
却显示 **19.78**；octet 的 `En_max` 比理论 [111] 值还高。追下去发现是 `tensor_from_row()` 的写法：

```python
C[0,0], C[0,1], C[1,1] = C11, C12, C22
C[0,2] = C[1,2] = C13
C[2,2] = C33
C[3,3], C[4,4], C[5,5] = C44, C55, C66
```

**下三角 `C[1,0] / C[2,0] / C[2,1]` 全是 0**。刚度矩阵按定义对称，只填上三角后
`np.linalg.inv()` 求出的"柔度"不是对称阵，方向模量采样（`directional_stats`）拿到的
`1/E` 就是错的，于是 `En_max / En_min / aniso_ratio / E_hill` **全库都偏**（v3 也中招）。

为什么 v3 没被发现：`En`、`nu`、`zener` 是**解析式**（`(C11²+C11C12−2C12²)/(C11+C12)`）直接算的，
不走逆矩阵，所以主排序一直是准的；偏的只是那几个"采样"字段，平时没人看。

修法：`C = np.triu(C) + np.triu(C, 1).T`，并在 build 里加一致性自检——解析 `En` 必须等于
柔度阵的 `1/S11`（[100] 方向），相对差 >0.1% 就打印告警。修完后：

| 构型（ρ=0.20） | 修前 aniso | 修后 aniso | 理论 |
|---|---|---|---|
| Octet-truss | 1.40 | **1.80** | E₁₁₁/E₁₀₀ = 0.040/0.0222 = 1.80 ✅ |
| Kelvin cell (open) | 19.78 | **1.02** | 近各向同性（A=0.98）✅ |

自检还剩 1 条 0.2% 的告警（`SP0124`，W 的 endo 变体）：它的 `C33≠C11`、`C13≠C12`，
严格说是四方对称，而 `En` 用的是立方解析式，所以和 `1/S11` 差 0.2%。**按立方式算、并标注
这 0.2% 的偏差**，比悄悄换公式更诚实；目前全库其余 223 条都 <0.1%。

## 15. 第二个实测来源：Ti6Al4V 钻石（D 面）点阵 10 个试件（v4.1）

来源：Distefano, Rizzo, Briguglio, Crupi & Epasto, *Full-Field Strain and Failure
Analysis of Titanium Alloy Diamond Lattice*, **Metals 14(7):775 (2024)**,
DOI `10.3390/met14070775`，CC BY 4.0（`SRC_METALS2024`）。

入库文件：`data/exp_diamond_metals2024.csv`（10 行，逐表转录原文 Table 3 与 Table 4）。

| 试件 | ρ 实测 | 胞长 mm | E_DIC MPa | σ_max MPa |
|---|---|---|---|---|
| 3 mm_10% | 0.1102 | 3 | 548 | 6.38 |
| 3 mm_20% | 0.2187 | 3 | 3743 | 67.69 |
| 3 mm_30% | 0.3097 | 3 | 6983 | 127.90 |
| 3 mm_40% | 0.4067 | 3 | 13175 | 200.79 |
| 3 mm_50% | 0.5125 | 3 | 20437 | 297.69 |
| 4 mm_10% | 0.1030 | 4 | 738 | 7.26 |
| 4 mm_20% | 0.2079 | 4 | 3177 | —（未压到失效） |
| 4 mm_30% | 0.2974 | 4 | 7484 | 125.17 |
| 4 mm_40% | 0.3955 | 4 | 12955 | 197.79 |
| 4 mm_50% | 0.5009 | 4 | 20567 | 296.54 |

### 15.1 它补上了什么

1. **D 的强度从 3 点变成 15 点**，且第一次覆盖 ρ=0.10–0.51 整段（此前 3 点全挤在
   0.378–0.473）。强度层不再是"只有 Gyroid 和 D 各三点"的稀疏状态。
2. **ρ 是实测值**（质量分数/体积），不是设计值——所以这 10 条同时可以当作"设计 ρ vs
   实际 ρ 偏差"的样本（3 mm 组偏差 +1.7%~+10.2%，4 mm 组 −1.1%~+3.9%）。
3. 通过 `external_sim` 规则新增 **8 条 VALIDATES 边**（D 实测 vs Penn 同 D 仿真，
   相对 ρ 容差 10% 内配对），D 第一次有了"实测—仿真"两侧都有的对照。

### 15.2 三条必须记住的口径（审稿会被问）

- **σ 记的是首层失效的峰值应力，不是屈服强度**。原文按 Gibson–Ashby 用它拟合
  `σ*/σs`，但没给屈服判据。本库把它写进 `sigma_y_mpa` 并在 `test_type` 里注明
  `compression_quasi_static (sigma = first-layer peak)`。
- **原文没给母材压缩强度 σs**，所以 `sigma_norm` 全部留空，**没有拿别处的 σs 去凑**。
  想算归一强度，要么回原文找，要么等新增来源补。
- `Es = 110 GPa` 是原文 FE 表里引自其参考文献 [39] 的值（与其自己 GA 拟合
  `C1=0.98, n1=2.34` 反算自洽：ρ=0.3097 时 0.98·ρ^2.34 = 0.063 ⇒ Es≈110.8 GPa ✅）。
  与 `SRC_BIOE2022TI` 的实测 35.77 GPa 不是同一材料体系，**不可混在一起比 En 的绝对值**。

### 15.3 变体口径与"跨变体边"

原文用的是 ASLI 的 `skeletal` 单侧实体，与 Penn 的 `surf / endo / exo` 三套实体化
方式**不是同一个概念**，所以 `variant='skeletal'` 单列，不与 Penn 的同名变体合并。

副作用：`MATCHED_AT_RHO` 仍为 **734 条，一条没增**——因为建边时按 `variant` 分组，
`skeletal` 在库里没有同变体的伙伴。这 10 条新数据只能走 VALIDATES，进不了"同 ρ 跨源
排序"的那张网。**这正是 §14.10 之后待修的"跨族/跨变体边"问题的又一次实证**：
数据加进来了，但因为 variant 被当成分组键，图上的连接没跟上。

### 15.4 计数（v4.1）

| | v4.0 | v4.1 |
|---|---|---|
| 节点 | 484 | **505** |
| 边 | 1836 | **1874** |
| Specimen / Tensor | 224 / 224 | **234 / 234** |
| Source | 6 | **7** |
| VALIDATES | 12 | **20** |

其余边数不变：INSTANCE_OF 234、HAS_TENSOR 234、DATA_FROM 234、GA_FROM 7、
GA_APPLIES_TO 7、BELONGS_TO 17、HAS_SYMMETRY 19、MATCHED_AT_RHO 734、SIMILAR_TO 368。

## 16. 用户数据入库（v4.2，2026-12-01）

用户提供的 6 张表 + 1 个 zip 里，真正能进库的是两类：一张**二手文献汇编**
（`modulus-yield.xlsx`，133 行 / 105 篇引用）和一份**公开实测数据集**
（都灵理工 diamond 杆系，Mendeley `10.17632/z4mb6nsww8.4`）。
生成脚本 `build_user_lit.py`（输入 xlsx 放 `data/incoming/`，输出两张入库 CSV）。

### 16.1 进了什么

| 入库文件 | 行数 | 来源 | 说明 |
|---|---|---|---|
| `data/lit_compile_user.csv` | 46 | `SRC_USER_LIT133` | 单构型 + ρ/E/σy 齐全 + 引用带年份 |
| `data/exp_diamond_strut_ebm.csv` | 12 | `SRC_MEND_2022DIAMOND` | EBM Ti6Al4V 钻石**杆系** DoE1 12 组 |
| `data/lit_compile_user_未收录.csv` | 87 | — | 逐行说明为什么不收，可复核 |

46 行落到的构型：Gyroid 15（含 FG 6）、Octahedral 10、Kelvin 6、Voronoi 5、
D 3（含 FG 1）、BCC 3（含 FG 2）、Rhombic dodecahedron 3、FCC 1。

### 16.2 构型映射：哪些并进已有，哪些必须新建

**并进已有**（同一拓扑、只是文献叫法不同）：`Gyroid`→Gyroid、`Primitive`→P、
`BCC`→BCC、`FCC`→FCC、`Kelvin`→Kelvin cell、`Octet(-truss)`→Octet-truss、
`Diamond`→**D**（按 TPMS D 曲面理解，已写进 `variant` 备注）。
`FG Gyroid / FG BCC / FG Diamond` 收进同名构型、`variant='FG (graded)'`。

**新建 4 个构型**（库内原本没有，占 17→21）：

| 新构型 | 族 | 机制 | 行数 |
|---|---|---|---|
| `Octahedral cell` | 其他胞元 | bending-dominated | 10 |
| `Voronoi (stochastic)` | 随机泡沫 | bending (stochastic) | 5 |
| `Rhombic dodecahedron` | 其他胞元 | bending-dominated | 3 |
| `Diamond (strut lattice)` | 桁架/杆件晶格 | bending-dominated (Z=4) | 12 |

`Diamond (strut lattice)` 与 TPMS 的 **D 曲面是两回事**（杆网络 vs 等值面），
单独建节点，别在论文里混着写。

**不收的 87 行**：多构型混排（`Gyroid, Diamond, Primitive` 这类一行三构型、
`FG TPMS` 这类只给"梯度"不给单构型的）64 行；引用无年份（`Wang et al.` 之类
追不到原文）23 行。另有 TAOR 3 行主动剔除——那是 Distefano & Epasto 2024 的表，
本库已从**原文**逐行转录了同文的 10 个试件，两处数值口径不同（汇编里 ρ=0.10 时
E=0.600 GPa/σy=7.3 MPa，原文 Table 3/4 是同密度 548 MPa/6.38 MPa 的**首层峰值**），
同一篇留两套数会打架。

### 16.3 三条口径（比数据本身更重要）

1. **`SRC_USER_LIT133` 是二手汇编，证据等级低于一手实测。** 本库逐行保留
   `ref_string`（作者+年份），但**没有回原论文逐表核对**。用它做结论时要降权，
   别把它和 `SRC_METALS2024` 这种逐表转录的原文数据并列称"实测"。
   Specimen 新增字段 `material / am_process / ref_string / e_star_mpa` 就是为溯源加的。
2. **都灵钻石的 ρ 口径存疑，已打标 `quality='rho_suspect'`。** 表头写
   `Relative density [%]`，数值 0.2385–0.7236，而这批设计标称 20%——
   差 3.6 倍。杆径胀大（0.42→0.52 mm）解释不了 0.72。故照录原值、写入
   `rho_source`，但**不参与"同 ρ 排序"的默认口径**，要用得先回原始 `Cross section`
   与 `Relative density` 两张表核 object/total 的定义。
3. **都灵那 12 条的 `Es=110 GPa` 是假设值，不是原文给的。** 原文只给 E 与 UCS，
   没有母材模量；不填 Es 就没法算 En。已写进 `SRC_MEND_2022DIAMOND.note`。
   因此这 12 条的 **En 解释力弱于 Metals 2024**，只能看趋势。
   同时原文**没给母材 σs**，`sigma_norm` 留空，没有拿 1012 MPa 去凑。

### 16.4 计数（v4.1 → v4.2）

| | v4.1 | v4.2 |
|---|---|---|
| 节点 | 505 | **629** |
| 边 | 1874 | **2057** |
| Structure | 17 | **21** |
| Specimen / Tensor | 234 / 234 | **292 / 292** |
| Source | 7 | **9** |
| MATCHED_AT_RHO | 734 | **734（一条没增）** |
| SIMILAR_TO | 368 | 368 |
| VALIDATES | 20 | 20 |
| BELONGS_TO | 17 | 21 |
| HAS_SYMMETRY | 19 | 24 |

其余不变：INSTANCE_OF / HAS_TENSOR / DATA_FROM 各 292、GA_FROM 7、GA_APPLIES_TO 7。

### 16.5 健康度：宽度涨了，连通性掉了

重跑 `viz_health.py`（`figs/health_dashboard.png`）：

| 指标 | v4.1 | v4.2 | 判断 |
|---|---|---|---|
| 构型数 | 17 | 21 | ↑ |
| 样件 | 234 | 292 | ↑ |
| 可算完整 C | 210/234 (94%) | 210/292 (**72%**) | ↓ 文献只给单轴 |
| 有强度数据构型 | 2/17 | **9/22** | ↑↑ 主要收益（其中一手实测只 2 个，另 7 个是二手汇编/仿真） |
| 有实测构型 | 4/17 | 5/22 | ↑ |
| 孤岛构型 | 2 | **6** | ↓ |

**关于"有强度数据构型 9/22"这个数的口径**：`quality` 现在只挂 `evidence`，不再看 `bc` 文本。
v4.2 里汇编那 46 行曾因 `bc` 写着 `experiment (...)` 被打成 `quality='measured'`，而同一行
`evidence='literature'`、`measured=false`、`es_assumed=true` —— 四个字段三个说"不是一手"。
修掉之后 `quality='measured'` 只剩 18 条（Metals2024 10 + BioE2022 实测 6 + PMC 打印 2）。

所以 9 个构型里有强度的，**只有 2 个是一手实测**（D 面、Gyroid），另外 7 个（Octahedral /
Voronoi / Rhombic / Diamond strut / FG 等）是二手汇编或单胞尺度数据。按 `quality='measured'`
筛"一手实测强度覆盖"只会捞到 2 个 —— 这个数比 7/21 小，但它是能拿出去讲的。

**关键事实：58 个新点，`MATCHED_AT_RHO` 一条新边都没产生。** 因为建边规则是
"同 `variant` + |Δρ|≤0.03"，而文献汇编的 variant 是 `unknown`/`FG (graded)`、
钻石是 `strut`，在库里都没有同变体的伙伴。我按"忽略 variant、|Δρ|≤0.03、每点取最近 4 个"
试算了一遍，**这 58 个点能接出 209 条跨变体边**。也就是说：数据已经在库里了，
但图不让你用它们做同密度比较——这是 §14.10 / §15.3 那个老问题的第三次实证，
且这次代价明显（58 个点几乎白进）。

所以 §16.6 的第一件事就是它（v4.3 已做，见 §17）。

### 16.6 下一步（按性价比排）

1. ~~**放开 `MATCHED_AT_RHO` 的 variant 约束**~~ —— v4.3 没动老边，另开 `COMPARABLE_AT_RHO`
   解决，见 §17。当时试算的"209 条"是双向口径；实际落库是 838 对（无向、每对一条）。
2. **疲劳层**：这批 5 张疲劳表（88 行 x 2 + 82 行 + 35 行）目前**一行没进**。
   原因不是懒：88 行里只有 **26 行**有数值疲劳强度，且引用栏是本地 PDF 文件名
   （`base paper-australia-RMIT.pdf`）而不是文献出处——按本库的证据标准，这属于
   "追不到源"，进去会把证据链弄脏。要做的话建议新开 `Fatigue` 节点
   （`fatigue_strength_mpa / cycles / stress_ratio`）+ 让用户补齐引用后再入。
3. **BCC / FCC 补密度档**：现在各只有 1 个实测点（来自 `SRC_PMC10336745` 单胞）。
   汇编里 BCC/FCC 那几行数值不全，救不回来。
4. ~~`viz_schema.py` 的写死计数该同步~~ —— 已在 v4.3.2 改成现算（§21）。

## 17. 补连通性：新开 `COMPARABLE_AT_RHO`（v4.3，2026-12-01）

§16.6 第 1 条落地。**没有改动 `MATCHED_AT_RHO` 的 734 条老边**（`build_graph.py` 里那段代码一行未动），
另开一条关系，把"数据在库里但图不让比"的那部分接起来。

### 17.1 规则

`COMPARABLE_AT_RHO(FROM Specimen TO Specimen)`，一对只存一条（无向，查询用 `(a)-[r:COMPARABLE_AT_RHO]-(b)`）。
入选条件：|Δρ| ≤ `RHO_TOL`（0.03），且**满足下面任一**：

1. `variant` 不同 —— 跨实体化方式（sheet / skeletal / exo / strut / unknown / FG）；
2. **至少一方没有完整 C 张量** —— 这一条是为 82 个"只有 E\*、没有张量"的点开的：
   老的配对需要三常数向量，这批点本来就被整批漏掉，不是它们没数据，是规则用不上。

属性：

| 字段 | 含义 |
|---|---|
| `delta` | \|Δρ\|（绝对值，不是相对差） |
| `den` | \|ΔE\| / min(E_a, E_b)，相对差；只用于排序，不当误差看 |
| `cross_variant` | 两边 variant 不同 |
| `material_mismatch` | 两边都声明了材料且材料不同（老 234 个点没有材料字段，故多为 false） |
| `scalar_only` | 至少一方只有标量 E、没有完整 C —— **这种对不能比各向异性，只能比单轴刚度** |

### 17.2 计数（v4.2 → v4.3）

| 项 | v4.2 | v4.3 |
|---|---|---|
| 节点 | 629 | 630（+1，D_UNK 节点） |
| 边 | 2057 | **2897**（+2，BELONGS_TO 与 HAS_SYMMETRY 各 1） |
| MATCHED_AT_RHO | 734 | 734（不动） |
| COMPARABLE_AT_RHO | — | **838 对** |
| 其中跨构型 | — | 799 对 |
| 其中只比标量（scalar_only） | — | 464 对 |
| 材料不同（mat_mismatch） | — | 27 对 |
| 有同密度邻居的样件 | 210/292 | **291/292** |

### 17.3 健康度归零的两项

| 指标 | v4.2 | v4.3 |
|---|---|---|
| 孤岛构型（D 面板红条） | 6 | **0** |
| 无跨族边的构型（D 面板橙条） | 12 | **0** |

`viz_health.py` 的 C 面板第 5 列（跨族配对）从全空变成 21 行全绿；
D 面板每个构型都标出了伙伴数与其中跨族的条数。

### 17.4 四条必须写清的（不然这张表会骗人）

1. **464/838 对只比了标量 E。** 它们的信息量是"同一密度下这个构型单轴软不软"，
   **不是**"这个构型各向异性如何"。要比 Zener、比方向模量球，仍只能用有 C 的 210 个点。
2. **还剩 1 个点没邻居**：`SP0269`（Diamond strut，ρ=0.667）。同族最近伙伴在 0.72，
   Δρ=0.053 超容差。不是规则问题，是这批钻石杆系在 0.66–0.67 只有它一个。
3. **`den` 会很大**（最大 57×）。因为它用 min 作分母，且跨 variant 时本来就差一个量级
   （F exo ρ0.077 对 D surf ρ0.100）。它是"差多少"的量化，不是"错了多少"的判据。
4. **`MATCHED_AT_RHO` 与 `COMPARABLE_AT_RHO` 语义不同，别混着 count。**
   前者=同 variant 且向量可算，后者=密度可比但变体/张量不齐。两条都查才是全貌。

### 17.5 剩下三件缺口的状态

| 缺口 | 状态 |
|---|---|
| ① 跨族/跨变体同密度边 | **已补**（§17），孤岛 6→0 |
| ② 疲劳层（26 行有值、引用只有 PDF 文件名） | **仍缺，卡在外部输入**：要对上真实文献出处才能入，或同意按"弱证据"单独标一层 |
| ③ 片状 / 杆状口径（46 行 variant=`unknown`） | **仍缺，卡在人工核对**：得逐篇回原文看实体化方式；能核多少核多少，核不到的留 unknown，不猜 |

复现：`python build_graph.py && python load_db.py && python viz_health.py`
（v4.3 只改了建边逻辑与 viz，输入 CSV 一行没动，重跑结果与上表逐项一致）。

## 18. 按二审意见逐条修订（v4.3.1，2026-12-01）

二审的核心批评是**"口径只写在文字里，数据和图没有机制拦住"**。这一版全部改成字段 + 查询过滤 + 图注，
凡是"读不出来"的东西都变成可以被一条 Cypher 复核的字段。

### 18.1 PR #5 五条

| # | 意见 | 现在怎么做 | 落在哪 |
|---|---|---|---|
| 1 | Es 是假设/汇编值要和真值分开，否则 En 混比 | Specimen 新增 `es_source`（measured / stated / cited / assumed / analytical）与 `es_assumed BOOL`；⑬ 默认排除，被排除的点单列到新查询 ⑬b；跨变体边加 `es_mismatch`（仅"任一端为假设值"为 true，真值之间不互斥），⑤b 默认排除、⑤c 汇总被排除的对 | `build_graph.py` 的 `ES_META`、`load_db.py` 查询 ⑬/⑬b/⑤b/⑤c |
| 2 | 汇编里两行 "Diamond" 并进了 TPMS D | variant 由 `unknown (按 TPMS D 面理解)` 改为 `unknown (文献只写 Diamond)`，并加 `entity_unknown=true`；**不再声称它按 D 曲面理解** | `data/lit_compile_user.csv`、Specimen 字段 |
| 3 | FG 渐变件用单点 ρ/E 会误导 | 判定为 FG 的行加 `graded_approx=true`（9 条），不参与"同 ρ 排序"的默认结论，只用于趋势 | Specimen 字段 |
| 4 | 0.7236 被压到 0.55 锚点会混桶 | `KNOT_MAX = 0.55`，ρ>0.55 一律 `rho_knot = NULL`（14 条） | `build_graph.py` |
| 5 | 顺序：先修第 2 条再加跨变体边 | 已按此顺序；边上除 `cross_variant` 外，显式记两端 variant（`var_a` / `var_b`）与 `es_mismatch` | `COMPARABLE_AT_RHO` |

**关于都灵 12 条 Es 留空与否**：二审给了两个选项，本库选了"留值 + 打标"而不是"清空"。
理由：清空 Es 等于算不出 En，这 12 条实测会从库里整条消失（它们唯一的贡献就是 En）；
打标之后它们仍然出现在 ⑬b 的待核清单里，但 ⑬/⑤b 的默认结果里没有它们 —— 挡住比较，而不是删掉证据。

### 18.2 PR #4 三条必须改 + 一条建议

| # | 意见 | 现在怎么做 |
|---|---|---|
| 1 | "截到 0.30" 没落到数据上，ρ=0.35–0.50 的 8 个解析点照常在 ⑬ 里返回 | 这 8 条打 `extrapolated=true`；⑬ 加 `AND NOT s.extrapolated`；⑬b 把它们列出来（ρ=0.50 的 octet 0.0556 现在进不了 ⑬） |
| 2 | BCC/FCC 的 ρ 与 En 不是同一口径 | 回原文核对：PMC10336745 只给 `l=16 mm`、`d=1.75 mm`，**没有给相对密度数值**（ρ=m/V 需逐件称重，在补充材料）。故保留几何一阶反算值，但在 `rho_source` 里明写"原文未报相对密度数值，与 E 对应的密度可能不一致"——不冒充原文值 |
| 3 | `GA_PRINT_BCC` 的 rho_min/rho_max 是 NULL，⑫ 会把它整条过滤掉 | 原文同样未给 ρ 区间，不编。GA_Rule 新增 `rho_range_source`，该规则填 `not_reported（原文只给 l=16 mm、d=1.75 mm；Fig 7 横轴仅图示）`；新增查询 ⑫b 专门列出"区间未声明"的规则，不再被静默吞掉 |
| 建议 | 结论 2 的"6.3 倍"要补反证 | §13 结论加了第 2 条：ρ≈0.065 时打印 BCC 实测 0.0302 已高于 octet 解析 0.0222，"杆系普遍弱于曲面"这个读法是错的 |

### 18.3 计数（没变的部分）

- 节点 630、边 2897（v4.3.2 只加字段与过滤；v4.3.3 拆出 D_UNK 节点后 +1 节点 +2 边）。
- Specimen 新增 5 个字段（`es_source / es_assumed / graded_approx / entity_unknown / extrapolated`），
  GA_Rule 新增 1 个（`rho_range_source`），`COMPARABLE_AT_RHO` 新增 5 个（`es_mismatch / es_kind_a / es_kind_b / var_a / var_b`）。
  `es_mismatch` 只在**任一端 Es 是假设值**时为 true：`analytical` 的 Es=1 是定义（En 无量纲），
  `measured / stated / cited` 都是真母材模量，彼此可比，不判为口径冲突。
- 838 对里 332 对被 `es_mismatch` 挡掉，默认可用 506 对（其中跨变体 493 对）。
- 新增查询 ⑬b（被 ⑬ 排除的点）、⑤c（Es 口径不一致的对）、⑫b（区间未声明的规则）。
- 旗标分布：Es 假设值 58 条（汇编 46 + 都灵 12）、外推 8 条、graded 9 条、实体化方式未知 2 条。

复现：`python build_graph.py && python load_db.py && python viz_health.py`
---

## 19. 三审修订（v4.3.2）

三审只留了一条"必改"，另给三条不阻塞的观察。

### 19.1 必改：汇编 46 行的 quality 自相矛盾

改前：load_rows() 给汇编行写 bc="experiment (uniaxial compression, as reported)"，
build() 里 if r.get("bc","").startswith("experiment"): quality="measured"，
于是这 46 条同时是 quality='measured' / evidence='literature' / measured=false / es_assumed=true
—— 四个字段三个说"不是一手"。

改后（两条都做了）：
1. bc 改成 "literature (uniaxial compression, as reported by the cited article)"；
2. quality 判定只挂 evidence，删掉 bc 那条规则。

结果：quality='measured' 从 64 条降到 18 条（Metals2024 10 + BioE2022 实测 6 + PMC 打印 2）。
"有强度数据构型 9/21" 不变（看的是有没有 σ 值，不看质量），但其中一手实测只有 2 个。
§15 那张对照表的注解已按这个口径改写。

### 19.2 不阻塞三条的处理

| 观察 | 现在怎么处理 |
|---|---|
| structure_code='D' 的两行在拓扑上仍 INSTANCE_OF 到 TPMS 的 D 节点 | 未动。语义上已 entity_unknown=true 且 variant 写明"文献只写 Diamond"，但拓扑确实还挂在 D 上。改挂 Diamond (strut lattice) 等于替原文断言杆系；另建 D (entity unknown) 节点会把构型数从 21 变 22、四张图和 README 全部分母都要跟着改。等对"宁可多一个节点也别混"表态后再动 |
| entity_unknown 用 lattice_raw in ("Diamond","D") 会不会把 v3 的 D 面行一起标上 | 实测只有 2 条（SP0227 / SP0259）被标，v3 的 D 面行 lattice_raw 不是这两个字符串。为防以后加数据误伤，判定已收紧为"source_id='SRC_USER_LIT133' 且 lattice_raw in ('Diamond','D')" |
| es_mismatch 抓不到"同材料不同 Es 基准"（Ti6Al4V：BioE2022 的 35.77 GPa vs Metals2024 的 110 GPa，都不是假设值） | 新增 Specimen.es_basis（dense_reference_1.7464_GPa / stated_solid_3000_MPa / stated_printed_dense_35.77_GPa / dimensionless_Es_1 / measured_dense_3028_MPa / cited_bulk_110_GPa / handbook_assumed / assumed_bulk_110_GPa）。同材料两个基准并存能一眼看出来，但没有自动判为不可比 —— 要不要比由查询的人决定 |
| 838 对里 291/292 都有邻居、区分度被稀释；⑬ 与 ⑤b 口径重叠 | 未动。⑬ 是"同 ρ 跨族比 En"，⑤b 是"跨变体同密度逐对差"，本来就在同一批点上切不同角度。真要收窄，建议加 scalar_only=false（只比有完整 C 的对），等确认要不要改默认 |

### 19.3 计数

节点 630、边 2897。Specimen 字段再加 1 个（es_basis），共 6 个新增字段。
quality 分布：ok 240、low_rho_suspect 22、measured 18、rho_suspect 12。

---

## 20. 拆出 D_UNK 节点（v4.3.3）

上轮留的拓扑问题：汇编里两行只写 `lattice_raw="Diamond"`，判不出是 TPMS 的 D 曲面还是钻石杆系，
所以只敢在语义上打 `entity_unknown=true`，拓扑上仍 `INSTANCE_OF` 到 TPMS 的 D 节点，
让 D 的 `n_specimen` 虚高 2 条。

这轮按"宁可多一个节点，也别把没定性的东西混进去"拆开了：

- 新增 `Structure` 节点 `D_UNK`（name `D (entity unknown)`，family `其他胞元`，`deformation_regime='unknown (surface or strut)'`），
  节点里的 note 写明"原文只写 Diamond，未给几何定义"。
- 那 2 条样件的 `structure_code` 在加载汇编时改写成 `D_UNK`，`INSTANCE_OF` 随之改指；`entity_unknown` 仍为 true。
- D 的 `n_specimen` 33 → **31**（其余 31 条来自 Penn 14 / BioE2022TI 6 / Metals2024 10 / 汇编另 1 条真判为 D 的）。
- 构型 21 → **22**（TPMS 13 / 桁架 5 / 胞元 3 / 随机 1），节点 629 → **630**，边 2895 → **2897**（BELONGS_TO +1、HAS_SYMMETRY +1）。

顺带把两张"会说假话"的图修了：

- `viz_schema.py` 原来把 17/224/224、484 节点/1836 边写死在字符串里。现在全部从 `data/graph/*.csv` 现算，
  并补上了 COMPARABLE_AT_RHO 那一栏。重出后标题是 **630 节点 / 2897 边**，跟实际一致。
- `viz_onepage.py` 的卡片墙从 3×7 扩到 3×8（22 张卡），卡片高度按可用区自动算，字号没动。
- `viz_health.py` 的构型数、族构成本来就是现算，加进 D_UNK 后自动变 22 种（TPMS 13 + 桁架 5 + 胞元 3 + 随机 1）。

没动的：⑬ / ⑤b 的区分度（要不要给 ⑬ 默认加 `scalar_only=false`）还等你拍；疲劳层仍等引用补齐。

---

## 21. ⑬ 与 ⑬c 分场景（2026-12-02）

`COMPARABLE_AT_RHO` 的 838 对里，464 对 `scalar_only=true`（至少一端没有完整 C，只能比标量 Es），
374 对两端都有张量。两种读法都留，各自成一条查询，不改默认：

- **⑬（默认，全量 838 对的口径）**：按 ρ 窗口列样件级 E/Es，新增一列 `C11n_norm`；
  该列是 `None` 就表示这条样件只有标量 E、没有完整 C —— 读者一眼能看出"这个点能不能比各向异性"。
- **⑬c（只比张量）**：走 `COMPARABLE_AT_RHO` 边，条件 `NOT scalar_only AND NOT es_mismatch`
  且两端都非假设值/非外推，返回逐对 `den`（相对差）、`cross_variant`、`material_mismatch`。
  这是"要各向异性就只看这条"的入口，不会和标量点混排。

两条都不改数据、不改边，只是查询口径分家。

---

## 22. 补完整 C 张量：ADEM 2025 的 TPMS 刚度拟合（v4.4，2026-12-02）

### 22.1 为什么找这一条

库内 307 条样件里还有 82 条没有完整 C（只有单一标量 E）：一手实测（BioE2022 Ti、Metals2024、PMC10336745）
和二手汇编（SRC_USER_LIT133）都没报张量。要补，只能找**别人报过的 C_ij**，而不是自己从 E 反推。

筛过的候选里，只有 Ozdemir 等（Adv. Eng. Mater. 2025, `10.1002/adem.202402567`）把
**D / G / P 三种 sheet-TPMS 的 C11、C12、C44 随 ρ 的二次拟合系数**整表给出（Table 2），
母材也交代了（RGD720，Es=2100 MPa，ν=0.42），拟合 R²≥0.998。这是目前最干净的一格。

### 22.2 怎么进的库

- 按原文二次式在 ρ=0.10/0.20/0.30/0.40/0.50 上求值，得 **15 条**样件（3 构型 × 5 密度），
  补全 C11/C12/C44（立方对称，C22=C11、C13=C12、C33=C11、C55=C66=C44）。
- `evidence='literature'`、`source=SRC_ADEM2025`、`es_source='stated（Es=2100 MPa, RGD720）'`、`es_assumed=false`。
- 三条必须写清的：**(1)** 这批是"对原文拟合式求值"（`ref_string` 标 `fit_eval`），不是原文逐条报告的点；
  **(2)** 母材是光敏树脂，ν=0.42，与库内 Ti6Al4V（ν≈0.3）不同；**(3)** 边界条件是法向/剪切定应变，不是周期 RVE。

### 22.3 与 Penn 仿真对一遍（同一 ρ）

同样构型、同样 ρ，ADEM 的 En 比 Penn **系统性低 12%~17%**（D −15.8%、Gyroid −15.0%、P −12.4%，ρ=0.5 处）：

| 构型 | ρ=0.2 En（ADEM） | ρ=0.2 En（Penn surf） | 差 |
|---|---|---|---|
| D | 0.0824 | 0.0982 | −16.1% |
| Gyroid | 0.0656 | 0.0793 | −17.2% |
| P | 0.0414 | 0.0489 | −15.2% |

Zener 趋势两边一致（Gyroid≈1.1 近各向同性、P≈2.5 强各向异性），说明**曲线形状对得上，错在基准**：
ν 从 0.35 抬到 0.42、边界条件从周期换成定应变，都会把同一拓扑"压软"。所以这批点的正确用法是
**补结构覆盖、比趋势**，不能拿来跟 Penn/实测单点比绝对值。

### 22.4 计数（v4.3.3 → v4.4）

| 项 | v4.3.3 | v4.4 |
|---|---|---|
| 节点 | 630 | **661** |
| 边 | 2897 | **3092** |
| 样件 | 292 | **307** |
| 有完整 C 的样件 | 210 | **225** |
| COMPARABLE_AT_RHO | 838 对 | **898 对** |
| 来源 | 9 | **10** |

### 22.5 还没吃完的源（下一轮）

- **Praud/Favre（HAL-03522343）**：TPMS + 杆系 C11/C12/C44 随体积分数曲线，正文只给图、无数值表 → 要么数字化读图，要么找其补充材料。
- **Adv. Mater. Technol. 2024, `10.1080/15376494.2024.2340066`**：13 种杆系（含 TPMS 派生杆系）的 E/G/K/各向异性 vs ρ，摘要层面确认有 C 张量口径，正文需订阅。
- **同一条 ADEM 表里还有 FK / I-WP / F-RD 三行**，本库没有可靠的名字映射（FK 到底对应 K 面还是 F-K 面未定），暂不入库，避免挂错节点。
- 库内 **Kelvin cell / BCC / FCC / Voronoi / Octahedral / Rhombic** 仍无 C：这几类要靠 Stampfl/Luxner 系列或 Deshpande 系闭式解，属"新找源"而非"表里取数"。
---

## 23. 补 Kelvin / Diamond 杆系的低密度段（v4.5，2026-12-02）

### 23.1 用了哪一篇

Molavitabrizi & Mousavi, *Elasticity of Anisotropic Low-Density Lattice Materials*,
ASME J. Eng. Mater. Technol. **143(2):021007, 2021**（`10.1115/1.4048931`）。

这篇给的不是表，而是 **9 种三维杆系的 (E, ν, G) 闭式拟合式**（1D 梁单元 + 周期边界 + Hill–Mandel
的数值均质化后拟合，母材取 νs=0.3，适用 r/l≤0.1 即 ρ̄≤0.2）。其中两支与库内构型同名同拓扑，直接可用：

| 构型 | 原文式 | 编号 |
|---|---|---|
| Diamond (strut lattice) | E = (11/90)Es(ρ̄³+300ρ̄²)/(37ρ̄+100)，ν = −½(73ρ̄−100)/(37ρ̄+100)，G = (661/18)Esρ̄²/(147ρ̄+100) | Eq.58 |
| Kelvin cell (open) | E = 16.975Esρ̄²/(28.25+25.45ρ̄)，ν = ½(1−0.95ρ̄)/(1+0.95ρ̄)，G = Esρ̄²/(3ρ̄+3.33cf)，cf=1.52 | Eq.60 |

### 23.2 怎么进的库（口径）

- 按 ρ=0.05/0.10/0.15/0.20 求值，**8 条**（2 构型 × 4 密度），`evidence='analytical'`。
- **原文给的是 (E, ν, G)，不是 C 矩阵。** 入库的 C 由立方 ⟨100⟩ 关系反解：
  `C11+C12 = E/((1+ν)(1−2ν))`、`C12 = ν(C11+C12)`、`C44 = G`；
  `note` 里写死 `derived_from_E_G_nu`，**不冒充原文报过 C**。
- 三式均按 Es 归一 → `Es_pa=1`、C 列为 C/Es、`es_basis='dimensionless_Es_1'`、`es_assumed=false`
  （与 Deshpande octet、Cornell Kelvin 同口径）。原文未指定基材，所以库里没有绝对 MPa，也不该有。
- 只在原文声称适用区（ρ≤0.2）取点，**没有外推到 0.3/0.5**。

### 23.3 求值结果

| ρ | Diamond En | Diamond ν | Diamond Gn | Kelvin En | Kelvin ν | Kelvin Gn |
|---|---|---|---|---|---|---|
| 0.05 | 0.000900 | 0.4730 | 0.000855 | 0.001437 | 0.4547 | 0.000480 |
| 0.10 | 0.003537 | 0.4470 | 0.003202 | 0.005512 | 0.4132 | 0.001865 |
| 0.15 | 0.007820 | 0.4218 | 0.006770 | 0.011910 | 0.3753 | 0.004082 |
| 0.20 | 0.013665 | 0.3976 | 0.011352 | 0.020366 | 0.3403 | 0.007065 |

两条读法：

1. **Kelvin 与库内 Cornell 2016 的 Timoshenko 闭式解高度一致**：Cornell 是 E/Es=0.5949ρ̄²，
   在 ρ=0.05/0.10/0.15/0.20 上依次高出本式 3.3% / 7.3% / 11.0% / 14.4%。
   两个独立模型在低密度端对得上，说明这批点不是拍脑袋；差异随 ρ 增大而拉开，来自 ASME 式里
   分母的 `28.25+25.45ρ̄`（把杆件变粗后的剪切/扭转效应算进去了），Cornell 是纯 ρ² 律。
2. **Diamond 的 Zener 在 2.3–2.8**，Kelvin 的 Zener 在 0.93–0.97：
   前者是剪切远硬于"等效各向同性"的强各向异性杆系，后者近各向同性但剪切略低（原文明确说
   Kelvin 的扭转修正会把 G 压下来，忽略扭转会高估 G）。

⚠️ **不能与 Zhu 2017（HAL）的 Kelvin 混算**：同一 ρ=6%，本式 En≈0.0020，
而 Zhu 的 C11=765 MPa / Es=70 GPa 反推 En≈0.0043，差约 2 倍。两篇对 ρ 与杆件几何的映射不同
（ASME 用 ρ̄=3A/(2√2l²) 的杆面积口径），所以只做"库内有 C 可查"这一格，不做跨源 Kelvin 定量对比。

### 23.4 计数（v4.4 → v4.5）

| 项 | v4.4 | v4.5 |
|---|---|---|
| 节点 | 661 | **678** |
| 边 | 3092 | **3200** |
| 样件 | 307 | **315** |
| 有完整 C 的样件 | 225 | **233** |
| COMPARABLE_AT_RHO | 898 对 | **927 对**（只比标量 469、es_mismatch 353、两者都排除后默认可用 458） |
| 来源 | 10 | **11** |

### 23.5 这一轮没吃下的

- **T&F 2024（`10.1080/15376494.2024.2340066`）**：正文 PDF 已到手，但正文只有指数 n 和表 2 的分叉密度，
  逐密度的 E/G/K/各向异性数值全在补充材料 **Table S2 / S6**（`Download MS Word (3.6 MB)`）。
  该下载端点被 Cloudflare 拦（403，三种 URL 形态都试过）→ 需要人工在浏览器点一次下载。
  拿到后能把 13 种杆系（含 `P`/`Di` 这两个 TPMS 派生杆系）的 E、G 补进低密度段。
- **ASME 2021 的另外 7 支**（cube、tetrakaidekahedron/G–D、irregular tetrahedron、
  rhombicuboctahedron a/b、double-pyramid dodecahedron）：库内没有同拓扑节点。
  要补就得新建 Structure 节点（并决定挂在哪个族），属于"扩构型"而不是"补 C"，留待拍板。
- 库内仍缺 C 的 82 条（Octahedral 10、D skeletal 10、Gyroid 9、Voronoi 5、Rhombic 3 等）
  一篇都没解决：这些构型在已拿到的两篇里要么没有（Octahedral、Voronoi、Rhombic），
  要么数值在未拿到的补充材料里。
