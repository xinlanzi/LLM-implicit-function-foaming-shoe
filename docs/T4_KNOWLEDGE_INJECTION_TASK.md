# T4 实现任务书：静态知识清单、Prompt 注入与运行日志

> 状态：本地实现已完成并通过 16 个单元测试与 mock 冒烟；尚未 commit、push 或开 PR。
> 分支：`codex/static-knowledge-injection`（从 `codex/local-handoff-hardening@9071128` 切出）。
> 日期：2026-12-13
> 对应路线：`docs/TECHNICAL_ROUTE_V0.2_CODEX_REVISION.md` 的阶段 A / T4。
> 前置任务：T2 固定基线、T3 人工整理至少一个正式知识文件；没有正式 manifest 时也可以先实现“默认关闭”的安全链路。

## 1. 目标

实现一条最小、可复现、可审计的静态知识注入链路：

```text
KNOWLEDGE_MANIFEST.json
        ↓
校验知识文件、SHA-256、状态和来源
        ↓
只把 approved + prompt_guidance 条目加入 prompt
        ↓
记录 prompt 版本、prompt 哈希、注入知识 ID、manifest 哈希
        ↓
mock / 真实 API 运行均保留同样的日志结构
```

本任务**不改变评分公式、不新增 TPU 硬过滤、不接 Kùzu、不调用真实 API、不修改 Excel 或图谱 CSV**。

## 2. 建议分支与基线

- 若 PR #11 尚未合并：从 `codex/local-handoff-hardening` 的当前 head `9071128` 切出，例如 `codex/static-knowledge-injection`。
- 若 PR #11 已合并：先同步最新 `main`，再从 `main` 切分支。
- 提交前运行固定 seed 的 mock 冒烟，确认无知识时候选 signature、score、入池结果与基线一致。
- 不提交 `outputs/` 下的大型复现目录，除非团队另行决定。

## 3. 涉及文件

### 3.1 新增

- `optimizer/knowledge.py`
  - 知识条目和 manifest 的数据类、加载、哈希、校验、筛选。
- `tests/test_knowledge.py`
  - 使用标准库 `unittest`，避免新增 pytest 依赖。
- `data/knowledge/KNOWLEDGE_MANIFEST.json`
  - 正式清单；可以先不存在，此时功能关闭。
- `data/knowledge/geometry_rules.json`
  - 第一批正式知识；没有人工批准内容时可以为空数组。

### 3.2 修改

- `optimizer/config.py`
  - 增加知识 manifest 路径、是否启用知识注入等配置。
- `optimizer/optimizer.py`
  - 扩展 `build_prompt()` 和 `run_arm()`，注入知识上下文并记录 prompt 哈希。
- `optimizer/main.py`
  - 启动时加载 manifest、计算哈希、打印状态，并把知识上下文传入主实验和额外 profile。
- `run_log.json` 输出结构
  - 增加顶层 `knowledge` 块和每轮 `prompt_version`、`prompt_sha256`、`injected_knowledge_ids`。
- `README.md` 或 `data/knowledge/README.md`
  - 说明如何启用、关闭、更新知识文件。

## 4. 数据结构与校验规则

### 4.1 KnowledgeItem

建议使用 dataclass，字段与 `data/knowledge/README.md` 保持一致：

```python
@dataclass(frozen=True)
class KnowledgeItem:
    knowledge_id: str
    version: str
    status: str
    type: str
    usage: str
    statement: str
    source_type: str
    evidence_method: str
    source_locator: dict
    applicability: dict
    reviewer: str = ""
    reviewed_at: str = ""
    conflicts_with: tuple[str, ...] = ()
    notes: str = ""
```

校验要求：

- `knowledge_id` 非空且在同一文件内唯一。
- `version` 符合简单语义化版本，例如 `0.1.0`。
- `status` 只能是 `proposed`、`approved`、`conflicted`、`deprecated`。
- `type`、`usage`、`source_type`、`evidence_method` 使用固定枚举。
- `statement` 非空。
- `source_locator` 至少包含一个可定位字段：`url`、`doi`、`file_path`、`page_or_table`、`graph_node_id`、`experiment_id`。
- `approved` 条目必须有 `reviewer` 和 `reviewed_at`。
- `conflicts_with` 中引用的 ID 必须存在；冲突条目不能被选为注入条目。
- 第一版 `usage` 只允许 `prompt_guidance`。若出现 `hard_constraint`，加载器应明确报错或跳过并记录，不能静默启用新阈值。

### 4.2 KnowledgeManifest

```python
@dataclass(frozen=True)
class KnowledgeManifest:
    manifest_version: str
    prompt_template_version: str
    knowledge_files: tuple[dict, ...]
    seed_excel: dict
    graph_db: dict
    raw: dict
```

加载流程：

1. 读取 manifest JSON。
2. 校验 `manifest_version` 和文件列表。
3. 对每个 `knowledge_files[].path` 计算 SHA-256，与 manifest 中记录值比较。
4. 解析每个知识文件。
5. 汇总所有条目，检查跨文件重复 ID。
6. 只返回 `status == "approved"` 且 `usage == "prompt_guidance"` 的条目。
7. 若 manifest 不存在，返回 `KnowledgeContext.disabled(reason="manifest_not_found")`，不报错退出。

manifest 中 graph 信息第一版只做记录，不要求 T4 连接 Kùzu。

## 5. Prompt 集成

### 5.1 保持向后兼容

`build_prompt()` 增加可选参数，例如：

```python
def build_prompt(
    profile: str,
    examples: List[dict],
    random_example: Optional[dict],
    round_num: int,
    cfg: Config,
    knowledge_context: Optional["KnowledgeContext"] = None,
) -> str:
```

当 `knowledge_context` 为空、禁用或没有 approved 条目时，生成的 prompt 必须与当前版本逐字一致。这样可以保证无知识基线不变。

### 5.2 知识段落

在现有“目标性能”和“历史样本”之间加入稳定段落，例如：

```text
[已批准的设计知识]
以下内容是人工审核过的设计建议，不是模型输出，也不代表物理实测结论：
1. [K-GEO-001 v0.1.0] statement...
2. [K-GEO-002 v0.1.0] statement...
```

要求：

- 只列 approved 条目。
- 每条显示 ID、版本和正文。
- 不把来源 URL、页码等全部塞进 prompt；来源信息保留在日志和 manifest 中。
- 知识条目顺序应稳定，建议按 `knowledge_id` 排序，避免哈希随文件顺序变化。
- 若条目之间存在冲突，加载阶段就应阻止注入，而不是让模型自行裁决。

### 5.3 Prompt 版本

在 `optimizer/optimizer.py` 中定义：

```python
PROMPT_TEMPLATE_VERSION = "v0.1.0-knowledge-0"
```

如果只改知识段落格式，应递增版本号。prompt 哈希使用 UTF-8 编码后的 SHA-256。

## 6. 运行日志

### 6.1 顶层 `knowledge` 块

`main.py` 写入 `run_log.json` 时增加：

```json
{
  "knowledge": {
    "status": "enabled",
    "manifest_path": "data/knowledge/KNOWLEDGE_MANIFEST.json",
    "manifest_sha256": "...",
    "schema_version": "0.1.0",
    "prompt_template_version": "v0.1.0-knowledge-0",
    "approved_count": 1,
    "injected_items": [
      {
        "knowledge_id": "K-GEO-001",
        "version": "0.1.0",
        "type": "geometry",
        "source_type": "meeting_minutes",
        "evidence_method": "team_discussion",
        "source_locator": {}
      }
    ],
    "disabled_reason": null
  }
}
```

若未启用：

```json
{
  "status": "disabled",
  "manifest_path": "data/knowledge/KNOWLEDGE_MANIFEST.json",
  "manifest_sha256": null,
  "approved_count": 0,
  "injected_items": [],
  "disabled_reason": "manifest_not_found"
}
```

### 6.2 每轮历史记录

`run_arm()` 中每轮 `history.append(...)` 增加：

```json
{
  "prompt_version": "v0.1.0-knowledge-0",
  "prompt_sha256": "...",
  "injected_knowledge_ids": ["K-GEO-001"]
}
```

这些字段只加入 `run_log.json` 的 history，不要求改变 `candidates.csv` 的列顺序，避免破坏既有复现脚本。

### 6.3 代码版本

建议同时记录：

```json
{
  "code_commit": "git rev-parse HEAD",
  "git_dirty": true
}
```

若 Git 命令不可用，写 `unknown`，不能让运行失败。

## 7. 配置与命令行

在 `Config` 中增加：

```python
knowledge_manifest_path: str = "data/knowledge/KNOWLEDGE_MANIFEST.json"
knowledge_enabled: bool = True
```

`main.py` 增加可选参数：

```text
--knowledge-manifest PATH   指定 manifest；默认使用 data/knowledge/KNOWLEDGE_MANIFEST.json
--no-knowledge              显式关闭知识注入，用于无知识对照实验
```

行为：

- 默认路径存在：加载并校验。
- 默认路径不存在：禁用，不报错。
- `--knowledge-manifest` 指定的文件不存在：报错退出，避免误以为已注入。
- `--no-knowledge`：即使 manifest 存在也不加载，日志记录 `disabled_reason=cli_disabled`。

## 8. 测试要求

使用 `unittest`，至少覆盖：

1. 合法 manifest 和 approved 条目可加载。
2. `proposed`、`deprecated`、`conflicted` 条目不注入。
3. 重复 ID、缺来源、非法枚举、approved 缺审阅人、manifest 哈希不匹配都会失败。
4. 跨文件重复 ID 会失败。
5. 知识条目按 ID 稳定排序。
6. 无知识上下文时，`build_prompt()` 与当前基线字符串完全一致。
7. 有 approved 知识时，prompt 包含条目 ID 和正文；proposed 条目不会出现。
8. 同一输入连续生成两次 prompt，哈希一致。
9. `run_arm()` 的 history 包含 `prompt_version`、`prompt_sha256`、`injected_knowledge_ids`。
10. 关闭知识时，mock 候选的 signature、score、accepted 状态与开启知识但无有效条目时一致。

测试不访问网络、不调用真实 API、不依赖 Kùzu。

## 9. 手工冒烟

实现后运行短轮次 mock：

```bash
.venv/bin/python optimizer/main.py \
  --llm-backend mock \
  --rounds 2 \
  --profile high_support_high_elasticity \
  --seed 20260101 \
  --token-set library \
  --extra-profiles "" \
  --outdir outputs/t4_knowledge_smoke
```

检查：

- 终端打印知识 manifest 状态、哈希和注入 ID。
- `run_log.json` 顶层有 `knowledge` 块。
- 每轮 history 有 prompt 哈希和知识 ID。
- 无 manifest 时状态为 disabled，且不影响 mock 运行。
- 固定 seed、无知识条件下，候选结果与 T2 基线一致。

再用正式 manifest 跑一次 50 轮 mock，输出到独立目录；该结果只证明链路可复现，不证明知识改善了生成质量，因为 mock proposer 不真正理解 prompt 文本。

## 10. 明确不做

- 不实现 Kùzu 实时检索或 CSV/Kùzu 静默回退。
- 不实现向量 RAG、自动文献抓取或自动证据审核。
- 不新增 TPU 体积、壁厚、温度、速度、发泡倍率等硬阈值。
- 不修改 evaluator 评分权重、v1/v2 公式或候选池规则。
- 不扩展 `knowledge_refs` 模型输出解析；如未来需要，应另开任务并验证模型自报引用。
- 不把物理测试数据写入图谱。
- 不开启真实 API 批量实验。
- 不提交或推送代码，除非用户明确授权。

## 11. 完成定义

Codex 完成后应提供：

1. 改动文件列表和关键 diff 说明。
2. 新增测试及运行结果。
3. 无知识基线与开启知识后的 mock 冒烟目录。
4. `run_log.json` 中知识块和每轮字段的示例。
5. 若发现现有代码与任务书不一致，明确指出，不擅自扩大修改范围。
6. 不创建 PR、不 push；等待我们复核后再决定提交和 PR 流程。

## 12. 本地实现记录（2026-12-13）

分支：`codex/static-knowledge-injection`，基线提交 `9071128116b0fea1fa673865ffa2a2edd1d5f552`。当前只在本地工作区，尚未 commit、push 或创建 PR。

### 12.1 已改/新增文件

- 新增 `optimizer/knowledge.py`：manifest/条目 schema 校验、SHA-256、稳定排序、approved + prompt_guidance 筛选、prompt 段落渲染。
- 新增 `tests/test_knowledge.py`：16 个 `unittest` 用例。
- 修改 `optimizer/config.py`：`knowledge_manifest_path`、`knowledge_enabled`。
- 修改 `optimizer/optimizer.py`：`build_prompt()` 支持知识上下文；每轮记录 `prompt_version`、`prompt_sha256`、`injected_knowledge_ids`。
- 修改 `optimizer/main.py`：CLI 参数、启动状态、`run_log.json` 顶层 `knowledge` 与 `code_version`；`--debug-one-call` 也会使用同一知识上下文。
- 更新 `data/knowledge/README.md`：T4 运行方式、日志字段和计数口径。

### 12.2 相对任务书的细化

- `knowledge` 日志同时记录 `item_count`、`approved_count`、`injected_count`：前两者是文件内条目状态统计，`injected_count` 才是实际进入 prompt 的数量。
- 校验知识版本和 manifest 版本为简单语义化版本（如 `0.1.0`）。
- manifest 中若填写 `item_count` / `approved_count`，会与实际解析结果核对。
- 若两条都会进入 prompt 的 approved 知识互相出现在 `conflicts_with` 中，加载直接失败，避免让模型自行裁决。
- 按任务书要求，prompt 正文只放 ID、版本和 statement；完整来源定位保留在 `run_log.json` 的 `injected_items` 中。
- `hard_constraint` 第一版仍会被拒绝，不会静默变成硬过滤。

### 12.3 验证结果

单元测试：

```bash
.venv/bin/python -m unittest discover -s tests -v
# Ran 16 tests ... OK
```

无正式 manifest 的 mock 冒烟：

```bash
.venv/bin/python optimizer/main.py \
  --llm-backend mock --rounds 1 \
  --profile high_support_high_elasticity --seed 20260101 \
  --token-set library --extra-profiles "" \
  --outdir /tmp/t4-disabled-smoke-2
```

结果：`knowledge.status=disabled`、`disabled_reason=manifest_not_found`；LLM 与 random 每轮均有 `prompt_version`、`prompt_sha256` 和空的 `injected_knowledge_ids`。

临时 approved 知识的端到端冒烟：

```bash
.venv/bin/python optimizer/main.py \
  --llm-backend mock --rounds 1 \
  --profile high_support_high_elasticity --seed 20260101 \
  --token-set library --extra-profiles "" \
  --knowledge-manifest /tmp/t4-enabled-knowledge/data/knowledge/KNOWLEDGE_MANIFEST.json \
  --outdir /tmp/t4-enabled-smoke-2
```

结果：`status=enabled`、`item_count=1`、`approved_count=1`、`injected_count=1`；每轮 `injected_knowledge_ids=["K-GEO-SMOKE-001"]`。

同一 seed、同一轮数下，disabled 与 enabled 两次 mock 的 `candidates.csv` 核心列（arm、round、sid、terms、coeffs、score、accepted、status）完全一致。这符合当前 mock proposer 主要消费 examples、不真正理解 prompt 文本的事实；因此该冒烟只证明注入、哈希和日志链路可用，**不能证明知识改善了生成质量**。

### 12.4 仍未完成/等待人工确认

- 正式 `data/knowledge/KNOWLEDGE_MANIFEST.json` 和 approved 知识条目尚未创建；模板不能作为运行时清单。
- 知识条目仍需团队/老师人工批准，AI 不能替代 reviewer。
- 未运行真实 API，未开启批量实验，未修改评分公式、Excel 或图谱 CSV。
- 提交、推送、创建 PR 前需要再次明确授权。
