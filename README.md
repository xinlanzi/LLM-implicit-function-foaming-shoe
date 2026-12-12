# LLM 辅助隐函数多孔结构与在线发泡打印鞋底研制

项目目标是把自然语言设计需求、隐函数结构候选、在线发泡 TPU 打印和力学测试连接起来。**当前仓库提供优化器原型、文献/仿真/部分打印结构数据，以及若干实体网格导出产物；它尚未实现或验证完整的发泡 TPU 鞋底实验闭环。**

## 数据源与验证状态

- **初版 Excel、当前图数据库与 optimizer 种子输入**：`Structure_Master_V1.0.xlsx` 是项目初版列式数据库，后续已演进为 `graph_db/` 图数据库；当前完整知识图谱以 `graph_db/data/graph/` 中的版本化 CSV，以及 `load_db.py` 构建的 Kùzu 数据库为准。`data/Structure_Master_V1.0.xlsx` 目前仍被 optimizer 用作种子结构输入，因此其内容和 SHA-256 会影响候选生成与历史实验复现，但它不再代表当前完整知识库。`database` 分支中的同名 Excel 可作为历史原始数据归档。当前本地 refs 中两份 Excel 的 SHA-256 不同；`data/Structure_Master_V1.0.xlsx` 已冻结为 optimizer seed v1，冻结清单见 [data/SEED_MANIFEST.json](data/SEED_MANIFEST.json)。不要直接覆盖、同步或删除该文件；若需更换种子表，应新增版本化文件并更新清单。见 [data/README.md](data/README.md)。
- **真实 LLM 状态**：SiliconFlow 兼容调用代码已实现，但仓库没有真实成功调用的验证证据。历史比较报告使用本地 `mock` 提议器，不是实际大模型结果；不得据此声称 LLM 优于随机基线。
- **离线 smoke**：安装依赖后，从仓库根目录运行 `python optimizer/main.py --llm-backend mock --rounds 1 --extra-profiles "" --outdir "$(mktemp -d "${TMPDIR:-/tmp}/foaming-shoe-smoke.XXXXXX")"`。Windows PowerShell 可用 `--outdir (Join-Path $env:TEMP ("foaming-shoe-smoke-" + [guid]::NewGuid()))`；两种写法都创建唯一临时目录，避免覆盖已有运行产物。
- **评分口径**：优化器输出的 `score`、`support_proxy`、`elastic_proxy` 是代码定义的几何代理分，不是仿真力学性能或真实打印件的刚度、回弹/滞后测试结果。

## 当前图数据库状态

`graph_db/` 当前 main 数据为 v4.5：版本化图 CSV 共 678 个节点、3200 条边、315 个 specimen（计数可由 `graph_db/data/graph/*.csv` 重算）。数据包含 TPMS、杆系、文献/仿真和部分实验来源，不能直接外推为发泡 TPU 鞋底性能。当前建库 DDL 与查询以 `graph_db/load_db.py` 为准；`schema.cypher` 是历史原型，不应作为当前 schema 真源。

## Python 环境

完整依赖见根目录 `requirements.txt`，Python 版本声明为 `>=3.9`；该下限和过往 3.9.13 验证说明不等于已覆盖所有现代 Python/操作系统。Linux 图形/密钥弹窗需要系统提供 Tk（通常为 `python3-tk`）；该系统依赖不能通过 pip requirements 安装。请先建立独立环境，再按依赖文件安装。
