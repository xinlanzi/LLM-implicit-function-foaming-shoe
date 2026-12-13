# T3：先验知识条目整理规范

> 状态：T3 规范已整理；T4 静态加载、prompt 注入和运行日志已在本地分支 `codex/static-knowledge-injection` 实现，尚未提交/推送。
> 目标：先把“哪些知识可以进入 prompt、来源是什么、由谁批准、版本如何变化”整理清楚。
> 重要边界：当前不新增 TPU 打印阈值，也不把未验证经验写成硬约束；没有正式 manifest 时默认不注入知识。

## 1. 文件结构

建议第一版只保留少量文件，不提前拆成复杂数据库：

```text
data/knowledge/
├── README.md                         # 本规范
├── KNOWLEDGE_MANIFEST.json           # 实际运行时使用的清单（T4 读取）
├── knowledge_items.template.json     # 条目模板，不会被 T4 当作正式知识加载
├── geometry_rules.json               # 几何/结构设计类知识（待人工整理）
├── material_process_rules.json      # 材料/工艺类知识（当前缺少发泡 TPU 实测数据）
└── experiment_rules.json             # 实验/测试/数据口径类知识（待物理测试启动后补充）
```

注意：

- `*.template.json` 是模板，不是正式清单。
- 只有 `KNOWLEDGE_MANIFEST.json` 中列出且 SHA-256 匹配的文件才会被 T4 加载。
- 没有正式 manifest 时，T4 应默认不注入知识，并在日志中记录 `knowledge_status=disabled`。

## 2. 一条知识的最小字段

每条知识使用稳定 ID，例如 `K-GEO-001`、`K-MAT-001`、`K-EXP-001`。ID 一经发布不复用；条目内容变化时递增 `version`。

| 字段 | 是否必填 | 说明 |
|---|---:|---|
| `knowledge_id` | 是 | 稳定唯一 ID，如 `K-GEO-001`。 |
| `version` | 是 | 语义化版本，如 `0.1.0`；实质性修改应升 minor，错别字可升 patch。 |
| `status` | 是 | `proposed`、`approved`、`conflicted`、`deprecated`。只有 `approved` 可进入 prompt。 |
| `type` | 是 | `geometry`、`material`、`process`、`performance`、`experiment`、`literature`、`meeting_decision`。 |
| `usage` | 是 | 第一版只允许 `prompt_guidance`。`hard_constraint` 保留枚举，但没有团队批准和数据依据前不启用。 |
| `statement` | 是 | 给模型看的知识正文，应简短、可执行、避免绝对化。 |
| `source_type` | 是 | `paper`、`dataset`、`internal_experiment`、`manufacturer`、`simulation`、`analytical`、`meeting_minutes`、`unverified`。 |
| `evidence_method` | 是 | `physical_test`、`simulation`、`analytical_derivation`、`literature_review`、`manufacturer_spec`、`team_discussion`、`unknown`。 |
| `source_locator` | 是 | 标题、DOI/URL、页码/表号、文件路径、图节点/边 ID、实验记录 ID 等至少一种定位信息。 |
| `applicability` | 是 | 材料、设备、几何尺度、加载方向、温度、应变范围、单位、适用结构类型等；未知项写 `unknown`，不要猜。 |
| `reviewer` | 批准时必填 | 人工审阅人。AI 可以协助整理，但不能作为最终批准人。 |
| `reviewed_at` | 批准时必填 | 批准日期，格式 `YYYY-MM-DD`。 |
| `conflicts_with` | 否 | 与其他知识 ID 的冲突关系；冲突条目不能自动注入。 |
| `notes` | 否 | 限制、不确定性、后续验证计划。 |

## 3. 证据与适用范围

不能只写“论文证明”或“会议说过”。需要把来源类型、证据方法和适用条件分开。

例如：

- 同行评议论文中的 Ti 合金点阵结果，不能直接外推到发泡 TPU。
- 会议讨论可以作为团队当前方向，但不等同于已经完成的实验验证。
- 厂家参数只代表该型号、该批次和厂家测试条件，不能自动变成所有设备上的工艺窗口。
- 模拟结果不能写成物理实测结论。
- 图谱中的 `SIMILAR_TO` 是张量属性距离，不是几何拓扑相似度；引用图谱关系时必须写清关系类型和查询条件。

## 4. 批准流程

1. **AI 或组员起草**：填入 `proposed` 状态、来源定位和适用范围。
2. **来源核对**：确认原文、页码/表号、DOI/URL、文件哈希或图谱 ID。
3. **适用性判断**：确认材料、设备、尺度、加载条件是否匹配当前项目。
4. **冲突检查**：若与已有条目冲突，标记 `conflicted`，由团队决定保留、修订或废弃。
5. **人工批准**：审阅人填写 `reviewer` 和 `reviewed_at`，状态改为 `approved`。
6. **写入 manifest**：把文件路径、SHA-256、条目数量和 schema 版本写入 `KNOWLEDGE_MANIFEST.json`。
7. **运行验证**：T4 实现后，用 mock 冒烟确认只有 approved 条目进入 prompt，且日志可追溯。

## 5. 第一版建议整理的内容

### 5.1 可以先整理为 prompt 建议

- 避免 1D 层状、2D 柱状等退化结构；当前 evaluator 已有几何惩罚，prompt 中可作为设计建议，但不能声称模型一定遵守。
- 优先保持连续传力路径、避免孤立薄壁和明显不连通区域；这是设计原则，不是已验证的 TPU 力学结论。
- 生成参数应限制在当前 token 词表、系数范围和项数内；这属于代码约束，不一定要重复写成知识条目。
- 会议确定的方向：优先发泡 TPU 实测、控制体积/质量变量、先做可执行的第一版结构覆盖，不追求通用跨类融合。

### 5.2 暂时不要写成硬阈值

以下内容在缺少实测数据和团队批准前，不进入 `hard_constraint`：

- 固定体积分数区间；
- 最小壁厚、最小孔径；
- 打印温度、速度、层厚、冷却参数；
- 发泡倍率、密度、回弹率、永久变形阈值；
- 支撑、悬空角度、打印方向限制。

如果未来要启用硬约束，必须同时记录：

- 阈值数值和单位；
- 适用材料、批次、设备、几何尺度和测试条件；
- 数据来源或实验编号；
- 批准人、批准日期；
- 误杀处理和例外流程。

### 5.3 材料与工艺类知识

当前图谱的 315 条试样中，242 条没有材料和工艺字段；已有材料主要是 Ti 合金、树脂、CoCr、铝合金等，没有发泡 TPU 工艺窗口。因此 `material_process_rules.json` 第一版可以为空数组，等以下数据出现后再填：

- 发泡 TPU 型号、批次、厂家参数；
- 拓竹设备和喷嘴配置；
- 温度、速度、层厚、冷却、回抽、支撑等实际参数；
- 打印成功/失败记录；
- 样件质量、体积、表观密度和发泡状态。

## 6. 版本与变更

- 新增条目：使用新 ID，或在原文件中追加。
- 修改已批准条目：升 `version`，保留旧版本说明；不要直接覆盖后让历史运行无法解释。
- 废弃条目：状态改为 `deprecated`，在 `notes` 中写明替代条目和原因。
- 每次修改知识文件后，必须重新计算 SHA-256 并更新 manifest。
- 历史运行日志应保留当时的 manifest 哈希和知识 ID，不随后续文件修改而变化。

## 7. T4 运行方式与日志口径

正式 manifest 路径默认为：

```text
data/knowledge/KNOWLEDGE_MANIFEST.json
```

常用命令：

```bash
# 默认：manifest 不存在时关闭知识注入，不阻断 mock 实验
.venv/bin/python optimizer/main.py --llm-backend mock --rounds 2 \
  --profile high_support_high_elasticity --seed 20260101 \
  --token-set library --extra-profiles "" --outdir outputs/t4_smoke

# 显式指定 manifest；路径不存在或哈希不匹配会直接报错
.venv/bin/python optimizer/main.py --llm-backend mock --rounds 1 \
  --profile high_support_high_elasticity --seed 20260101 \
  --token-set library --extra-profiles "" \
  --knowledge-manifest data/knowledge/KNOWLEDGE_MANIFEST.json \
  --outdir outputs/t4_smoke

# 本次运行明确关闭知识注入
.venv/bin/python optimizer/main.py --no-knowledge ...
```

`run_log.json` 顶层 `knowledge` 记录：

- `status`：`enabled`、`disabled`；
- `manifest_path`、`manifest_sha256`、`schema_version`；
- `prompt_template_version`；
- `item_count`、`approved_count`、`injected_count`；
- `injected_items`：实际进入 prompt 的条目完整快照；
- `disabled_reason`：如 `manifest_not_found`、`cli_disabled`。

每轮 history 还会记录：

- `prompt_version`；
- `prompt_sha256`；
- `injected_knowledge_ids`。

注意：`approved_count` 表示 manifest 中状态为 approved 的条目数；`injected_count` 才是同时满足 `usage=prompt_guidance` 并实际进入 prompt 的数量。第一版不支持 `hard_constraint`，即使条目被标成 approved，也不能作为硬过滤规则运行。

## 8. 给 Codex 的 T3/T4 审查要求

Codex 可以协助：

- 检查 JSON 字段、枚举、重复 ID 和来源定位是否完整；
- 从会议纪要、论文或图谱中提取候选条目；
- 标注哪些内容缺少来源、适用范围或人工批准；
- 生成待团队确认的问题清单。

但 Codex 不能代替团队把未验证内容标记为 `approved`。
