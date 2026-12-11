# Structure Master Excel 副本

`Structure_Master_V1.0.xlsx` 是 optimizer 使用的版本化只读输入副本。运行时不会改写该文件。

## 当前可核对的来源信息

- 本地副本：`data/Structure_Master_V1.0.xlsx`
- 本地副本 SHA-256：`7b6dc3f0629784c03026f4273bd836a9f7edf7d65c6fd55ae18eb7a8e9e401e6`
- README 声明的知识库来源：`database` 分支 `database/4_structure_master/`
- 当前本地 refs 中的来源分支提交：`origin/database` = `6c7df8f220276054c30f8786dfd6f69a4db3fedf`
- 该分支同名知识库文件的 Git blob：`fc9b91f0a097c75a5ada7f38dfffc09e2621359b`
- `main` 中副本的 Git blob：`f1c188c0c09c0557664c53707ff1d8c075a50ea8`

**两份文件当前不相同。**以上哈希是本次审查检出的本地状态；来源分支提交是本地缓存的 ref，不代表已经核实远端最新状态。记录来源不等于确认哪一份内容更新或正确。

## 同步约定

在维护者确认真源与版本策略之前，不要自动覆盖或双向同步 Excel。确认后，人工将被选定版本复制到 `data/Structure_Master_V1.0.xlsx`，复算 SHA-256，并在本节更新来源提交与副本哈希。建议 optimizer 的 `run_log.json` 同时记录输入文件哈希，以便追溯每次实验使用的种子表版本。

macOS/Linux 可用 `shasum -a 256 data/Structure_Master_V1.0.xlsx` 核对；Windows PowerShell 可用 `Get-FileHash data/Structure_Master_V1.0.xlsx -Algorithm SHA256`。
