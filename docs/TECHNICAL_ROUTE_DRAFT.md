# 先验知识注入与生成闭环技术方案 v0.1

> 状态：v0.1 本地讨论稿，尚未提交、尚未进入代码实现。
> 日期：2026-12-12
> 适用范围：LLM 辅助隐函数点阵 / 发泡 TPU 鞋底结构生成项目。
> 本文档只描述技术路线、数据结构、模块边界、实验设计和验收标准；不代表真实 LLM、真实打印件或物理力学测试已经完成。
>
> **修订提示：** Codex 评审后，本稿的第一版范围、体积分数阈值示例、图谱检索能力、证据分级和统计口径需要收缩。请优先阅读 `TECHNICAL_ROUTE_V0.2_CODEX_REVISION.md`；本文件保留作为原始方案和讨论记录。

---

## 1. 我们要解决的问题

当前 optimizer 已经可以在 mock 模式下完成“种子结构读取 → 候选生成 → 几何代理评分 → 入池 → 日志输出”的流程，但它还主要是一个离线几何搜索原型。

会议讨论中明确的核心目标是：

1. 用已发表、可追溯的领域知识约束生成范围，减少大模型无依据的“幻觉”。
2. 把材料、工艺、可制造性、性能目标和历史实验结果接入生成过程。
3. 在统一体积 / 质量条件下比较不同点阵结构。
4. 优先通过发泡 TPU 打印和物理测试获得真实性能数据，再把结果回写知识库。
5. 第一版覆盖足够多的结构类型，并支持参数化调控；不追求一次性解决所有跨类融合和几何平滑问题。

因此，下一阶段不是单纯继续调 v1/v2 几何分数，而是建立一条可审计的闭环：

```text
历史数据 / 文献 / 图谱 / 实验结果
              │
              ▼
        先验知识检索与校验
              │
              ▼
  种子结构 + 知识上下文 + 生成约束
              │
              ▼
        LLM / mock 候选生成
              │
              ▼
  语法校验 → 几何校验 → 硬约束过滤 → 代理评分
              │
              ▼
      候选池 / 实验日志 / 可复现产物
              │
              ▼
       打印、测试、数据回写与规则校准
```

---

## 2. 当前代码与数据基线

以下内容基于当前本地仓库状态整理，后续实现前应以代码和数据文件的实际版本为准。

### 2.1 数据层

- `data/Structure_Master_V1.0.xlsx`
  - 初版列式知识库，也是当前 optimizer 的种子结构输入。
  - 已记录 SHA-256：`7b6dc3f0629784c03026f4273bd836a9f7edf7d65c6fd55ae18eb7a8e9e401e6`。
  - 它是历史种子输入，不代表当前完整知识图谱。

- `graph_db/data/graph/`
  - 当前图数据库的 CSV 真源。
  - 最近一次健康检查为 678 个节点、3200 条边、315 个试样。
  - `graph_db/load_db.py` 负责构建 Kùzu 数据库；`schema.cypher` 更适合视为历史 schema 原型。

- `outputs/`
  - 保存 mock 复现、候选表、对比图、运行日志和环境快照。
  - 其中部分复现目录仍是未跟踪的本地产物，是否提交需要单独决定。

### 2.2 optimizer 现状

- `optimizer/seed_loader.py`：读取 Excel 种子结构、解析 token 序列和系数。
- `optimizer/token_library.py`：定义允许使用的基函数、表达式、token 角色和几何签名。
- `optimizer/proposer.py`：包含 mock 提议器、LLM 输出解析和候选生成逻辑。
- `optimizer/evaluator.py`：计算相对密度、连通性、曲率、各向同性、比表面积等几何指标，并合成 support / elastic 代理分数。
- `optimizer/population.py`：维护候选池、去重、入池和池内统计。
- `optimizer/optimizer.py`：组织 prompt、候选校验、示例选择、搜索循环、日志和 arm 对比。
- `optimizer/config.py`：保存 seed、轮数、网格、密度参考、评分权重、API 配置等参数。

当前 `validate_candidate()` 主要检查：

- JSON 字段类型；
- terms / coeffs 长度；
- token 是否在允许词表；
- 系数范围和非零要求；
- 重复 token；
- 几何签名去重。

它还不是完整的工程约束层。体积分数、最小壁厚、孔径、打印方向、材料工艺窗口等约束，建议后续独立成 validator，而不是全部隐藏在最终分数里。

### 2.3 已确认的限制

- mock 模式不调用真实 LLM，不能证明真实模型优于随机基线。
- 几何代理分数不是压缩、回弹、疲劳、能量吸收等物理性能。
- 单次固定 seed 的候选分布检验不能替代多 seed 重复实验。
- v1/v2 的绝对分数尺度不同，不能直接比较“谁的分数更高”。
- 图数据库自动健康检查通过，不等于文献归属、实验类型、相似关系和工程合理性已经完成人工审核。

---

## 3. 第一版目标与非目标

### 3.1 第一版要完成

1. 建立统一的知识条目结构和证据等级。
2. 把知识分成硬约束、Prompt 建议、图谱检索证据三类。
3. 在 mock 模式下跑通“知识加载 → 检索 → prompt 注入 → 候选过滤 → 日志记录”。
4. 记录每次运行使用的知识版本、检索结果、过滤原因和评分明细。
5. 明确体积 / 质量归一化口径，为后续物理实验比较做准备。
6. 对 v1/v2 评分规则做基准结构验证和多 seed 实验设计。
7. 预留真实 API、打印参数和物理测试数据的记录结构。

### 3.2 第一版不承诺

- 不承诺真实 LLM 已经优于随机基线。
- 不承诺几何评分可以替代 FEA、打印件测试或力学实验。
- 不追求全类型点阵的通用融合、自动几何平滑或跨类无缝过渡。
- 不在没有 API Key、模型、预算、调用频率和费用记录方案前批量调用真实 API。
- 不把未人工确认的文献结论、模拟数据或厂家参数直接当成确定事实。

---

## 4. 知识模型设计

### 4.1 知识条目字段

建议新增 `data/knowledge/knowledge_items.json` 或等价的版本化文件。每条知识至少包含：

```json
{
  "knowledge_id": "K-GEO-001",
  "version": "0.1.0",
  "status": "proposed",
  "type": "geometry",
  "level": "hard_constraint",
  "statement": "候选结构的实体相体积分数应位于可制造和可比较的目标区间。",
  "applicability": {
    "material": "TPU_foam",
    "printer": "Bambu_Lab",
    "volume_fraction_range": [0.15, 0.45],
    "loading_direction": "unknown"
  },
  "constraint": {
    "metric": "solid_volume_fraction",
    "operator": "between",
    "value": [0.15, 0.45],
    "unit": "fraction"
  },
  "evidence": {
    "source_type": "internal_experiment",
    "source_id": "TODO",
    "source_title": "TODO",
    "url": "TODO",
    "evidence_level": "B",
    "notes": "待团队确认适用范围。"
  },
  "conflict_policy": "block_or_retry",
  "created_at": "2026-12-12"
}
```

字段说明：

- `type`：`geometry`、`material`、`process`、`performance`、`experiment`、`literature`。
- `level`：
  - `hard_constraint`：不满足就不能进入候选池，或必须重试。
  - `prompt_guidance`：写入 prompt，作为模型建议，但不保证模型遵守。
  - `retrieval_evidence`：从图数据库、文献库或实验库检索到的证据。
- `status`：`proposed`、`reviewed`、`deprecated`、`conflicted`。
- `evidence.source_type`：`paper`、`dataset`、`internal_experiment`、`manufacturer`、`simulation`、`unverified`。
- `evidence.evidence_level`：建议先使用 A/B/C 三级：
  - A：同行评议论文、明确实验数据或团队已验证结果；
  - B：厂家资料、公开数据集、可复现内部记录；
  - C：经验判断、未验证假设或存在冲突的资料。
- `conflict_policy`：`block`、`retry`、`warn`、`manual_review`。

### 4.2 三类知识的使用方式

| 知识类型 | 示例 | 注入位置 | 失败处理 |
|---|---|---|---|
| 硬约束 | 体积分数越界、结构不连通、最小尺寸不足、明显不可打印 | 生成后 validator | 拒绝、重试或标记人工复核 |
| Prompt 建议 | 优先连续传力路径、避免孤立薄壁、控制层状退化 | prompt 文本 | 记录模型是否遵循，不直接判定错误 |
| 检索证据 | 相似结构、对应试样、实验结果、文献来源 | prompt 上下文和运行日志 | 保留来源；检索失败时降级或显式报错 |

关键原则：**模型可以被引导，但不能把模型生成的“我知道”当成证据。** 所有进入 prompt 的外部知识都应能追溯到知识 ID、版本和来源。

### 4.3 知识清单与版本

建议增加 `data/knowledge/KNOWLEDGE_MANIFEST.json`：

```json
{
  "manifest_version": "0.1.0",
  "created_at": "2026-12-12",
  "knowledge_files": [
    {
      "path": "data/knowledge/geometry_rules.json",
      "sha256": "TODO"
    },
    {
      "path": "data/knowledge/material_process_rules.json",
      "sha256": "TODO"
    }
  ],
  "graph_db": {
    "csv_manifest": "graph_db/data/graph/MANIFEST.json",
    "node_count": 678,
    "edge_count": 3200,
    "specimen_count": 315
  },
  "seed_excel": {
    "path": "data/Structure_Master_V1.0.xlsx",
    "sha256": "7b6dc3f0629784c03026f4273bd836a9f7edf7d65c6fd55ae18eb7a8e9e401e6"
  }
}
```

每次运行的 `run_log.json` 应记录 manifest 哈希、实际加载的知识 ID、prompt 版本和检索结果。

---

## 5. 检索适配层设计

### 5.1 建议模块

新增 `optimizer/retrieval.py`，对外提供统一接口：

```python
class KnowledgeRetriever(Protocol):
    def retrieve_similar_structures(
        self,
        structure_signature: str,
        profile: str,
        limit: int = 5,
    ) -> list[RetrievedEvidence]:
        ...

    def retrieve_specimens(
        self,
        structure_id: str | None = None,
        material: str | None = None,
        performance_targets: list[str] | None = None,
        limit: int = 10,
    ) -> list[RetrievedEvidence]:
        ...

    def retrieve_manufacturing_rules(
        self,
        material: str,
        printer: str | None = None,
    ) -> list[RetrievedEvidence]:
        ...
```

`RetrievedEvidence` 至少包含：

```python
@dataclass
class RetrievedEvidence:
    knowledge_id: str
    source_type: str
    source_id: str
    title: str
    relation: str
    score: float | None
    payload: dict
    retrieved_at: str
```

### 5.2 数据源优先级

第一版不要求 optimizer 必须实时连接 Kùzu。可以按以下顺序降级：

1. Kùzu 数据库可连接：执行预定义 Cypher 查询。
2. 数据库不可用：读取 `graph_db/data/graph/` 下的 CSV，并在日志中标记 `csv_fallback`。
3. 检索失败：返回空结果并记录 warning；如果该知识被标记为必需，则中止运行，而不是静默使用无来源内容。

### 5.3 初始查询范围

建议先实现三类查询：

1. **相似结构查询**
   - 输入：当前候选的几何签名、token 集合、体积分数、目标 profile。
   - 输出：相似结构 ID、结构类型、关系类型、来源和已知性能。

2. **试样与实验查询**
   - 输入：结构 ID、材料、打印设备、性能目标。
   - 输出：试样 ID、实验类型、加载方向、测试结果、来源文献。

3. **材料与工艺查询**
   - 输入：发泡 TPU、打印机、层厚、温度、速度等已知参数。
   - 输出：已验证工艺窗口、失败案例、来源和证据等级。

查询语句应集中放在 `graph_db/queries/` 或 `optimizer/queries/` 中，避免散落在 prompt 构造代码里。

---

## 6. Prompt 结构改造

当前 `build_prompt()` 已经包含目标 profile、历史高分样本、随机样本、允许 token 和评分说明。建议把 prompt 拆成可版本化的段落：

```text
[SYSTEM]
角色、输出 JSON 格式、禁止事项、prompt 版本。

[OBJECTIVE]
当前 profile、性能目标、体积 / 质量控制口径。

[HARD_CONSTRAINTS]
必须满足的几何、材料、工艺约束；不满足会被拒绝。

[PRIOR_KNOWLEDGE]
经过审核的设计原则、材料工艺建议和参数范围。

[RETRIEVED_EVIDENCE]
相似结构、历史试样、实验结果和来源 ID。

[SEED_EXAMPLES]
当前种子结构和历史高分样本。

[RANDOM_DIVERSITY]
用于探索的随机样本。

[OUTPUT_SCHEMA]
terms、coeffs、可选 reasoning / knowledge_refs。
```

### 6.1 输出结构建议

为了让模型的知识使用可审计，可在不破坏现有解析器的前提下增加可选字段：

```json
{
  "terms": ["sin(x)*sin(y)", "cos(z)"],
  "coeffs": [0.8, -0.4],
  "knowledge_refs": ["K-GEO-001", "K-MAT-003"],
  "design_intent": "保持双连续传力路径，并控制实体相比例。"
}
```

注意：`knowledge_refs` 只能证明模型声称引用了哪些条目，不能证明它真的理解或遵守。是否遵守仍由 validator 和评分器检查。

### 6.2 Prompt 版本管理

建议为每个 prompt 模板建立版本号，例如：

- `prompt_version: "v0.1.0"`
- `template_path: "optimizer/prompts/generation_v0_1.md"`
- `knowledge_manifest_sha256`: 实际注入知识清单哈希。

同一 seed、同一模型、同一 prompt 版本、同一知识清单和同一代码提交下，才适合比较候选结果。

---

## 7. 候选校验与过滤流程

### 7.1 建议新增独立 validator

新增 `optimizer/validators.py`，把“语法合法”和“工程可接受”分开：

```python
@dataclass
class ValidationResult:
    accepted: bool
    stage: str
    rule_id: str | None
    actual_value: float | str | None
    threshold: float | str | None
    reason: str
```

校验阶段：

1. **语法校验**：JSON、字段类型、token、系数、签名去重。
2. **几何计算**：体积分数、连通性、最小特征尺寸、曲率、各向同性、比表面积。
3. **硬约束校验**：体积分数区间、连通性、最小壁厚 / 孔径、打印方向相关约束。
4. **材料工艺校验**：发泡 TPU 适用温度、速度、层厚、材料密度等。
5. **评分与入池**：通过校验后再计算 support / elastic 分数并进入候选池。

当前 evaluator 已经计算部分几何量，但建议把“指标值”和“是否满足阈值”明确拆开。这样即使某个候选因为体积分数越界被拒绝，也能在日志中看到实际值、阈值和规则 ID。

### 7.2 过滤日志

每个候选至少记录：

```json
{
  "round": 12,
  "source": "llm",
  "raw_response": "...",
  "parse_ok": true,
  "signature": "...",
  "metrics": {},
  "validation_results": [
    {
      "stage": "hard_constraint",
      "rule_id": "K-GEO-001",
      "accepted": false,
      "actual_value": 0.08,
      "threshold": [0.15, 0.45],
      "reason": "实体相体积分数低于下限"
    }
  ],
  "score": null,
  "accepted": false,
  "reject_reason": "volume_fraction_below_min"
}
```

原始响应、失败候选和被过滤原因不能静默删除，否则后续无法判断是模型生成失败、规则过严，还是评分器误杀。

---

## 8. 体积 / 质量归一化与评价口径

### 8.1 为什么必须先统一

会议明确提出以体积 / 质量为控制变量。不同点阵如果实体体积、密度或质量差异很大，直接比较支撑、回弹或能量吸收并不公平。

当前几何评分中的 `density` 是体素网格上的相对密度代理，不等同于打印件实际质量，也不等同于发泡后的表观密度。

### 8.2 建议记录的量

每个结构和试样应同时记录：

- 单胞名义体积；
- 实体相体积 / 体积分数；
- 打印件外形体积；
- 实际质量；
- 发泡后表观密度；
- 材料批次、发泡倍率或工艺参数；
- 打印方向、层厚、填充率、支撑情况；
- 测试方向、加载速率、循环次数和环境条件。

### 8.3 比较方式

第一版可以同时保留两种口径：

1. **固定体积分数**：在相同几何相对密度区间内比较结构拓扑和评分。
2. **固定实际质量**：打印后按实际质量或表观密度分组比较力学结果。

如果两种口径结论不一致，应在报告中明确说明，而不是只选择对结论有利的一种。

---

## 9. 评分实验设计

### 9.1 v1/v2 对比的定位

已有 mock 结果显示：

- v1 主 profile 的 LLM 均分约为 `0.8456`，随机基线约为 `0.5533`。
- v2 主 profile 的 LLM 均分约为 `0.7886`，随机基线约为 `0.1318`。
- v2 对随机退化结构更严格，但 v1/v2 分数尺度不同，不能直接比较绝对分数。
- 单次运行中，LLM 与随机候选的 Mann–Whitney 检验显著，但这不是跨 seed 的稳定性证据。

因此，v2 可以继续作为实验分支，但在以下验证完成前不建议直接合并：

1. 使用已知基准结构检查门控是否误杀合法结构。
2. 固定多个 seed 重复运行。
3. 报告 seed 级均值、标准差、置信区间和效应量。
4. 对被 v2 归零或大幅降分的结构进行人工分类：退化结构、合法结构、数值误差或规则冲突。

### 9.2 基准结构集

建议至少覆盖：

- 平板 / 实心参考；
- 柱状或层状退化结构；
- Gyroid；
- Diamond；
- Primitive / P；
- IWP；
- 团队已有 Excel 种子中的代表性结构；
- 打印失败或明显不可制造的负例。

每个基准结构应记录：

- 几何参数和体积分数；
- v1/v2 各子项分数；
- 是否通过硬约束；
- 人工判断的结构类型；
- 若被拒绝，具体规则和原因。

### 9.3 多 seed 实验

建议第一阶段先使用 5 个 seed 做流程验证；最终 seed 数量根据统计功效和运行成本调整。每个 seed 应保持：

- 相同 Excel 哈希；
- 相同图谱版本；
- 相同 prompt 版本；
- 相同知识清单；
- 相同 profile、轮数、候选数和评分版本；
- 独立输出目录和完整日志。

统计报告应区分：

- 候选级分布；
- seed 级均值；
- 随机基线；
- 最佳分和入池率；
- 置信区间；
- 多重比较校正；
- 失败率、重试次数和 API 成本。

---

## 10. 真实 API 接入门槛

真实 LLM 调用应在以下条件全部满足后开启：

1. 明确模型、接口、温度、超时、重试和流式策略。
2. 明确 API Key 的读取方式，不写入仓库、日志或截图。
3. 明确预算上限、调用频率、失败处理和费用统计。
4. prompt、知识清单、图谱版本和代码提交可复现。
5. mock 模式已验证检索、过滤、日志和异常路径。
6. 输出中记录模型名称、token 用量、费用、原始响应、解析结果和候选 ID。

真实 API 实验不能只报告“LLM 均分更高”。还需要报告：

- 有效候选数和解析失败率；
- 硬约束拒绝率；
- 去重率；
- 每轮延迟和重试次数；
- 不同 prompt / 知识注入策略的对照；
- 与随机基线、历史种子和多 seed 结果的比较。

---

## 11. 物理测试与数据回写

### 11.1 打印阶段

建议先完成发泡 TPU 材料采购和拓竹设备试打，记录：

- 材料品牌、型号、批次和保质期；
- 喷嘴温度、热床温度、打印速度、层厚、冷却、回抽；
- 填充率、支撑、打印方向和成型时间；
- 样件质量、体积、密度、发泡状态；
- 翘曲、堵头、塌陷、表面缺陷、尺寸偏差和失败原因。

### 11.2 测试阶段

第一版最小测试集建议包括：

- 压缩应力—应变曲线；
- 弹性模量或指定应变下的应力；
- 回弹率 / 恢复率；
- 压缩永久变形；
- 循环加载后的性能变化；
- 必要时增加疲劳、能量吸收或不同加载方向测试。

测试数据应保留原始文件，而不是只保存一个汇总分数。

### 11.3 数据回写结构

建议新增 `graph_db/data/physical_tests/` 或独立实验数据库，至少包含：

```json
{
  "specimen_id": "SPEC-0001",
  "structure_id": "S001",
  "candidate_signature": "...",
  "material": "foaming_TPU",
  "printer": "Bambu_Lab",
  "print_parameters": {},
  "mass_g": 0.0,
  "volume_mm3": 0.0,
  "apparent_density_g_cm3": 0.0,
  "test_protocol": "compression_cycle_v0.1",
  "loading_direction": "z",
  "stress_strain_file": "raw/SPEC-0001.csv",
  "metrics": {
    "modulus_mpa": null,
    "recovery_rate": null,
    "permanent_set": null,
    "energy_absorbed": null
  },
  "source": "internal_experiment",
  "test_date": "2026-12-12",
  "notes": ""
}
```

物理结果回写后，应能通过 `structure_id`、`candidate_signature`、`specimen_id` 和来源文献关联到图数据库。

---

## 12. 建议的里程碑

### M0：方案评审与口径确认

- 团队确认第一版范围、体积 / 质量口径、硬约束边界和证据等级。
- 确认 PR #11、PR #2、PR #10 的合并顺序。
- 输出评审意见和修改记录。

### M1：mock 知识注入链路

- 建立知识条目和 manifest。
- 实现知识加载、版本哈希和 prompt 段落组装。
- 在 mock 模式下验证 prompt 可复现、日志完整。

### M2：图谱检索适配

- 实现 Kùzu / CSV 双模式检索。
- 为相似结构、试样、材料工艺查询补充测试。
- 人工复核图谱中的模拟 / 实验来源混合记录和缺少来源的规则。

### M3：候选校验与过滤

- 新增独立 validator。
- 记录每个候选的指标、规则 ID、阈值、拒绝原因和原始响应。
- 增加边界值、单位、缺失字段和规则冲突测试。

### M4：评分基准与多 seed 实验

- 完成基准结构集和 v1/v2 对比。
- 运行多 seed 实验并输出统计报告。
- 明确 v2 是否具备合并条件。

### M5：真实 API 受控实验

- 在 Key、预算、模型和日志方案确认后开启。
- 先小批量验证，再扩大 seed 和轮数。
- 所有真实调用可追溯、可复现、可统计成本。

### M6：打印测试与数据回写

- 完成发泡 TPU 试打和基础工艺记录。
- 建立物理测试数据结构。
- 将测试结果关联到结构、候选、材料、设备和来源。
- 用实测结果校准筛选规则和后续性能预测模型。

---

## 13. 给 Codex 的任务拆分

### T1：知识 schema 与加载器

- 新增 `optimizer/knowledge.py`。
- 定义 `KnowledgeItem`、`KnowledgeManifest`、证据等级和校验逻辑。
- 支持 JSON 知识文件、重复 ID、缺失来源、非法枚举和版本冲突检查。
- 验收：坏数据能明确报错；manifest 哈希可写入运行日志。

### T2：图谱检索适配层

- 新增 `optimizer/retrieval.py`。
- 支持 Kùzu 连接、CSV 降级、查询超时和空结果处理。
- 验收：mock 固定查询返回稳定结果；日志包含查询、命中 ID、来源和耗时。

### T3：prompt 模板重构

- 将 `build_prompt()` 拆成 objective、hard constraints、prior knowledge、retrieved evidence、examples、output schema 等段落。
- 保留旧 prompt 版本以便对照。
- 验收：相同输入和知识版本生成相同 prompt；prompt 版本和知识哈希进入日志。

### T4：独立候选 validator

- 新增 `optimizer/validators.py`。
- 将语法校验、几何指标、硬约束和材料工艺检查分层。
- 验收：每个失败候选都有规则 ID、实际值、阈值和原因；原始候选不丢失。

### T5：运行日志增强

- 扩展 `run_log.json` 和 `candidates.csv`。
- 记录代码提交、Excel 哈希、图谱版本、知识 manifest、prompt 版本、检索结果、API 用量和过滤原因。
- 验收：一次运行可从日志还原输入、prompt、候选、评分和过滤链路。

### T6：基准结构与多 seed 脚本

- 新增基准结构定义和批量运行脚本。
- 支持 v1/v2、多 seed、输出汇总表和统计报告。
- 验收：报告区分候选级和 seed 级统计，不把单次 p 值解释为跨实验显著性。

### T7：物理测试数据结构

- 新增物理测试 CSV / JSON schema 和导入校验。
- 支持质量、体积、密度、打印参数、测试曲线和汇总指标。
- 验收：测试数据可通过结构 ID / 候选签名关联回 optimizer 输出。

---

## 14. 需要团队拍板的问题

1. 第一版比较以固定体积分数、固定实际质量，还是两者同时记录？
2. 哪些规则是不可违反的硬约束，哪些只是 prompt 建议？
3. 材料和工艺参数的优先级：厂家资料、内部试打、论文结论、模拟结果如何排序？
4. 图谱中 6 条 `simulation` 试样与 `experiment` 来源的关系由谁复核？
5. `GA_CLASSIC` 等缺少来源节点的规则是补来源、标记为经验规则，还是暂时停用？
6. 真实 API 的模型、预算、调用频率、数据留存和费用记录方式是什么？
7. 物理测试第一版最小指标集是什么？
8. 第一版生成结构的覆盖范围和参数可调范围如何定义，才能避免只覆盖少数结构，又不陷入通用融合？
9. 哪些输出目录、复现报告和临时图谱检查报告需要提交到仓库，哪些只保留在本地？

---

## 15. 建议的评审方式

1. 先由团队确认第 14 节中的关键口径。
2. 再让 Codex 对 T1–T7 给出实现顺序、工作量、依赖关系和测试方案。
3. 代码实现从 mock 知识链路开始，不直接接入真实 API。
4. 每个里程碑单独验收，避免把知识注入、评分修改、API 调用和物理实验混在同一个大 PR 中。
5. 文档和代码合并前，应确保所有结论都能区分：mock、真实 API、几何代理、仿真、打印实测和力学测试。
