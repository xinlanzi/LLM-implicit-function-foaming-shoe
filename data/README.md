# Structure Master Excel：初版列式数据库与 optimizer 种子输入

`Structure_Master_V1.0.xlsx` 是项目早期的列式知识库。后续知识库已演进为 `graph_db/` 图数据库；当前完整知识图谱以 `graph_db/data/graph/` 中的版本化 CSV，以及 `graph_db/load_db.py` 构建的 Kùzu 数据库为准。

该 Excel 目前仍被 optimizer 读取，用于加载可优化的种子结构。因此，它虽然不再代表当前完整知识库，但其 sheet、列、行和哈希仍会影响候选生成、随机基线与历史实验复现。运行时不会改写该文件。

## 当前可核对的版本信息

- optimizer 使用的本地文件：`data/Structure_Master_V1.0.xlsx`
- 本地文件 SHA-256：`7b6dc3f0629784c03026f4273bd836a9f7edf7d65c6fd55ae18eb7a8e9e401e6`
- `main` 中该文件的 Git blob：`f1c188c0c09c0557664c53707ff1d8c075a50ea8`
- 历史归档分支：`database`
- 当前本地缓存的 `origin/database` 提交：`6c7df8f220276054c30f8786dfd6f69a4db3fedf`
- `database` 分支中的同名 Excel 路径：`database/4_structure_master/晶格结构统一知识库_Structure_Master_V1.0.xlsx`
- 该历史文件的 SHA-256：`ddb542091522a4ac28b10dffa497b246585cc41cc8dc07dccf07286285c7dcaa`
- 该历史文件的 Git blob：`fc9b91f0a097c75a5ada7f38dfffc09e2621359b`

以上哈希来自本次审查时的本地检出和本地缓存 ref，不代表已经核实远端最新状态。两份 Excel 内容不同，只能说明它们是不同时间或不同用途的版本，不能据此判断其中一份是当前完整知识库的唯一真源。

## 冻结状态

当前文件已冻结为 **optimizer seed v1**，冻结清单见 [SEED_MANIFEST.json](SEED_MANIFEST.json)。冻结含义是：不要在原文件上直接修改、覆盖、双向同步或删除；如果 optimizer 需要新的种子表，应新增版本化文件、更新清单，并说明字段和实验结果差异。

每次运行 optimizer 时，`run_log.json` 会记录实际使用的 Excel 路径和 SHA-256；使用 `--excel` 指定其他文件时也会记录该文件哈希。

## 后续处理建议

1. **不要自动覆盖、双向同步或删除 Excel。** 当前图数据库是知识库演进后的主要载体；Excel 更适合作为历史原始数据和 optimizer 种子输入保留。
2. 中期可将 optimizer 实际需要的种子结构从完整 Excel 中导出为独立的 `seed_structures.csv` 或 JSON，例如放入 `optimizer/seeds/`，避免更新完整知识图谱时意外改变历史实验结果。
3. 如果后续迁移种子加载逻辑，应保留旧 Excel 作为历史归档，并在迁移 PR 中说明字段映射、行数变化和实验复现差异。

macOS/Linux 可使用以下命令核对文件哈希：

```bash
shasum -a 256 data/Structure_Master_V1.0.xlsx
```

Windows PowerShell 可使用：

```powershell
Get-FileHash data/Structure_Master_V1.0.xlsx -Algorithm SHA256
```
