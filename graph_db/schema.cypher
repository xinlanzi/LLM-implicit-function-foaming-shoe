// ============================================================================
// ⚠️ DEPRECATED（已废弃，请勿用于建库）
// 本文件是 v1 原型，字段已严重滞后：缺少 bc_evidence / sigma_y_mpa / es_source /
// sea_j_per_g 等列，也不含 D_UNK 节点及 ADEM/MOLA 等后续来源与关系。
// 建库 DDL 的唯一真源是 load_db.py 中的 DDL 字符串；查询以 load_db.py 的 QUERIES 为准。
// 本文件仅保留作历史参考，不再随版本同步，也不再接受字段更新。
// ============================================================================
//
// TPMS 子图谱 · Kùzu schema（原型 v1）
// 用法：kuzu tpms_graph.kuzu < schema.cypher  或在 Kùzu Explorer 里执行

CREATE NODE TABLE Structure(
  id STRING,
  kb_id STRING,          // 对应 Structure_Master_V1.0 的 Structure_ID，未收录为 ""
  name STRING,
  zh_name STRING,
  family STRING,
  equation STRING,
  n_specimen INT64,
  PRIMARY KEY (id)
);

CREATE NODE TABLE Specimen(
  id STRING,
  structure_id STRING,
  variant STRING,        // surf=sheet / endo=skeletal 内 / exo=skeletal 外
  rho DOUBLE,            // 体积分数（原始值，不四舍五入）
  rho_knot DOUBLE,       // 最近的比较锚点：0.10/0.15/0.20/0.25/0.30/0.35/0.40
  level_set DOUBLE,      // 隐函数水平集参数 t
  symmetry STRING,
  source STRING,
  evidence STRING,       // simulation / experiment / literature —— 该样件数据的证据类型
  measured BOOL,         // true 仅当做过真实力学试验
  bc STRING,             // 边界条件：periodic / kinematic_uniform / unspecified
  density_class STRING,  // 文献原文的密度档（low/medium/high），空=不由档位定义
  t_over_L DOUBLE,       // 壁厚/单胞边长（仅文献来源给出）
  quality STRING,        // ok / low_rho_suspect —— 低体积分数端 FE 不可靠的标记
  PRIMARY KEY (id)
);

CREATE NODE TABLE Tensor(
  id STRING,
  specimen_id STRING,
  symmetry STRING,
  evidence STRING,       // 与所属 Specimen 一致，便于单表过滤
  C11n DOUBLE,           // C11 / E_s（无量纲）
  C12n DOUBLE,
  C44n DOUBLE,
  C13n DOUBLE,
  C33n DOUBLE,
  En DOUBLE,             // 等效杨氏模量 E/E_s
  nu DOUBLE,             // 等效泊松比
  zener DOUBLE,          // Zener 各向异性比 2C44/(C11-C12)，=1 即各向同性
  En_max DOUBLE,         // 方向模量球的最大值
  En_min DOUBLE,         // 方向模量球的最小值
  aniso_ratio DOUBLE,    // En_max / En_min
  E_hill DOUBLE,         // Voigt/Reuss 平均（Hill）
  E_ref_pa DOUBLE,       // 归一化用的基材模量（Pa）
  PRIMARY KEY (id)
);

CREATE NODE TABLE Family(name STRING, PRIMARY KEY (name));
CREATE NODE TABLE SymmetryClass(name STRING, PRIMARY KEY (name));
CREATE NODE TABLE Source(
  id STRING, title STRING, url STRING, doi STRING, kind STRING,
  evidence_type STRING,      // simulation / experiment / literature
  method STRING,             // 怎么得到的：FE 均质化 / 万能试验机 / 文献转录
  verified_experiment STRING,// 该来源是否已被实验校验
  note STRING,
  PRIMARY KEY (id)
);

CREATE REL TABLE INSTANCE_OF(FROM Specimen TO Structure);
CREATE REL TABLE HAS_TENSOR(FROM Specimen TO Tensor);
CREATE REL TABLE BELONGS_TO(FROM Structure TO Family);
CREATE REL TABLE HAS_SYMMETRY(FROM Structure TO SymmetryClass);
CREATE REL TABLE DATA_FROM(FROM Tensor TO Source);        // 数据出处（含仿真）
CREATE REL TABLE VALIDATES(FROM Specimen TO Specimen, residual DOUBLE, metric STRING);  // 实测 -> 仿真
CREATE REL TABLE MATCHED_AT_RHO(FROM Specimen TO Specimen, delta DOUBLE, dstiff DOUBLE);
CREATE REL TABLE SIMILAR_TO(FROM Tensor TO Tensor, dist DOUBLE);

COPY Structure FROM "data/graph/nodes_structure.csv" (HEADER=true, PARALLEL=false);
COPY Specimen FROM "data/graph/nodes_specimen.csv" (HEADER=true, PARALLEL=false);
COPY Tensor FROM "data/graph/nodes_tensor.csv" (HEADER=true, PARALLEL=false);
COPY Family FROM "data/graph/nodes_family.csv" (HEADER=true, PARALLEL=false);
COPY SymmetryClass FROM "data/graph/nodes_symmetry.csv" (HEADER=true, PARALLEL=false);
COPY Source FROM "data/graph/nodes_source.csv" (HEADER=true, PARALLEL=false);

COPY INSTANCE_OF FROM "data/graph/edges_instance_of.csv" (HEADER=true, PARALLEL=false);
COPY HAS_TENSOR FROM "data/graph/edges_has_tensor.csv" (HEADER=true, PARALLEL=false);
COPY BELONGS_TO FROM "data/graph/edges_belongs_to.csv" (HEADER=true, PARALLEL=false);
COPY HAS_SYMMETRY FROM "data/graph/edges_has_symmetry.csv" (HEADER=true, PARALLEL=false);
COPY DATA_FROM FROM "data/graph/edges_data_from.csv" (HEADER=true, PARALLEL=false);
COPY MATCHED_AT_RHO FROM "data/graph/edges_matched_at_rho.csv" (HEADER=true, PARALLEL=false);
COPY SIMILAR_TO FROM "data/graph/edges_similar_to.csv" (HEADER=true, PARALLEL=false);
