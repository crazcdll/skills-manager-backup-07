# mtdata datamap — 数据地图命令参考

数据地图（DataMap）提供跨业务线、跨引擎的表资产全景查询，
与 `mtdata meta table datamap` / `mtdata table inspect` 互补：
- `datamap` 是新建设的专用 CLI，功能更全，表信息更丰富（业务信息、存储信息、
  分区、就绪状态、热度、字段关联指标/维度等）；
- `meta table` 为旧版入口，仍可使用，但复杂表信息查询推荐使用 `datamap`。

---

## 全局说明

- 表名支持 `schema.table`（精确）或仅表名（按名称搜索）。
- 大部分命令支持 `--lob/-l` 业务线 ID 缩小范围；业务线 ID 通过 `mtdata datamap lobs` 获取。
- `advanced-search` 相关级联信息可先用 `mtdata datamap tenants` / `mtdata datamap project-groups` 查询。
- 若已知表 ID（`--id`），直接传入可跳过自动查询步骤，速度更快。
- 结果超过 10 条时请通过 `--output/-o` 写入文件，避免终端截断。
- 默认输出格式为 `json`，支持 `--format yaml`；`sample` 还支持 `--format csv`。

---

## 业务线列表

```bash
mtdata datamap lobs                       # 获取所有业务线 ID 及名称
mtdata datamap lobs --format yaml         # yaml 格式
mtdata datamap lobs --output lobs.json    # 超 10 条时写入文件
```

---

## datamap table — 表操作

### search — 全局搜索表

```bash
mtdata datamap table search <关键词>                                          # 基础搜索
mtdata datamap table search fact_order --lob 1                                # 按业务线过滤
mtdata datamap table search 用户 --engine Hive,Doris --layer DWD              # 按引擎+分层过滤
mtdata datamap table search 订单 --lob 1 --recommend                           # 只看推荐表
mtdata datamap table search 订单 --latest                                     # 只返回最新版本模型
mtdata datamap table search 订单 --limit 20 --format yaml                     # 限制条数并切换输出格式
mtdata datamap table search 订单 --output result.json                         # 结果写文件
```

说明：`keyword` 是必传参数；CLI 会在发请求前先做本地校验，只允许中文、英文字母、数字、下划线 `_`、英文句点 `.` 和空格，命中 `-`、`/`、`*`、`?`、`#`、`@`、括号等非法字符时会直接报错退出，不会发请求；结果超过 10 条时建议使用 `--output/-o`。

| 选项 | 说明 |
|------|------|
| `keyword` | 搜索关键词，支持中文、英文字母、数字、下划线 `_`、英文句点 `.` 和空格，如 `订单`、`fact_order`、`mart.waimai` |
| `--lob/-l` | 业务线 ID（通过 `datamap lobs` 查询） |
| `--engine/-e` | 引擎类型过滤，逗号分隔，如 `Hive,Doris` |
| `--layer` | 数据层级过滤，逗号分隔，如 `ODS,DWD` |
| `--latest` | 只返回最新版本模型 |
| `--recommend` | 只返回推荐表 |
| `--limit/-n` | 最多返回多少条，默认全量 |
| `--format/-f` | 输出格式，支持 `json` / `yaml` |
| `--output/-o` | 将结果写入指定文件 |

### advanced-search — 高级搜索表

```bash
mtdata datamap table advanced-search --schema mart_waimai --table topic_ord_info_d
mtdata datamap table advanced-search --column user_id --column-comment 用户
mtdata datamap table advanced-search --tenant dep-waimaidw --project-group hmart-waimai
mtdata datamap table advanced-search --engine hive --scene 5 --output result.json
```

说明：至少需要提供一个搜索条件；适合已知部分结构化条件时做组合过滤。`--tenant` 与 `--project-group` 存在级联约束，若二者同时传入，会先校验项目组是否属于该租户。

| 选项 | 说明 |
|------|------|
| `--schema` | 库名 |
| `--table` | 表名 |
| `--table-comment` | 表描述 |
| `--column` | 字段名称 |
| `--column-comment` | 字段描述 |
| `--tenant` | 租户，可通过 `mtdata datamap tenants` 查询 |
| `--project-group` | 项目组，可通过 `mtdata datamap project-groups` 查询 |
| `--owner` | 负责人 MIS ID |
| `--engine` | 存储类型：`hive`/`doris`/`kafka`/`mysql` |
| `--scene` | 项目组场景代码或中文，如 `5` 或 `数仓建模` |
| `--limit/-n` | 最多返回多少条，默认全量 |
| `--format/-f` | 输出格式，支持 `json` / `yaml` |
| `--output/-o` | 将结果写入指定文件 |

### tenants / project-groups — 高级搜索辅助查询

```bash
mtdata datamap tenants -q waimai
mtdata datamap tenants --project-group hmart-waimai
mtdata datamap project-groups -q hmart
mtdata datamap project-groups --tenant dep-waimaidw
```

- `tenants`：获取租户列表，支持按项目组级联过滤。
- `project-groups`：获取项目组列表，支持按租户级联过滤。

### exists — 精确检查表是否存在

```bash
mtdata datamap table exists fact_ord_info_d                        # 仅表名
mtdata datamap table exists mart_waimai.fact_ord_info_d            # schema.table
mtdata datamap table exists fact_ord_info_d --lob 3               # 指定业务线
```

存在时输出完整 JSON；不存在时输出得分最高的 10 个候选表供确认。

### business-info — 表业务信息

```bash
mtdata datamap table business-info mart_waimai.topic_ord_info_d
mtdata datamap table business-info topic_ord_info_d --id 150779
```

返回：`lob`（业务线）、`theme_categories`（分析主题）、`table_type`（表类型：事实/维度/汇总/明细）、
`security_level`（密级）、`owner`（负责人）、`tags`（业务标签）、`layer`（数仓分层）、
`importance`（重要等级）、`description`（业务描述）、`heat`（热度值）。

### extra-info — 表其他信息（权限 / 基本 / 存储 / SLA）

```bash
mtdata datamap table extra-info mart_waimai.topic_ord_info_d
mtdata datamap table extra-info topic_ord_info_d --id 150779
mtdata datamap table extra-info topic_ord_info_d --storage-days 7   # 存储趋势 7 天（默认 30）
```

返回：`approver`（权限审批人）、`project_group`（项目组）、`is_partition`（是否分区表）、
`lifecycle`（生命周期）、`table_size`（存储量字节）、`yesterday_inc`（昨日新增）、
`storage_trend`（逐日存储趋势）、`sla`（SLA 列表）。

### ddl — 获取建表语句

```bash
mtdata datamap table ddl mart_waimai.fact_ord_info_d
mtdata datamap table ddl fact_ord_info_d --id 150779
mtdata datamap table ddl fact_ord_info_d --output ddl.sql
```

直接输出 DDL 原文到 stdout；`--output` 写入文件。

### fields — 字段详情（含关联指标/维度）

```bash
mtdata datamap table fields mart_waimai.fact_ord_info_d
mtdata datamap table fields fact_ord_info_d --id 150779
mtdata datamap table fields fact_ord_info_d --output fields.json
```

返回每个字段的：`name`、`type`、`comment`、`is_partition`、`is_grain`、
`security_level`、`related_metrics`（关联指标）、`related_dims`（关联维度）。
顶层还返回 `partition_fields`（分区字段列表）和 `total`（字段总数）。

### sample — 示例数据（字段列表 + 示例行）

```bash
mtdata datamap table sample mart_waimai.fact_ord_info_d
mtdata datamap table sample fact_ord_info_d --format csv
mtdata datamap table sample fact_ord_info_d --format csv --output sample.csv
```

csv 格式：首行字段名，次行字段注释，后续为数据行。

### partitions — 分区信息

```bash
mtdata datamap table partitions mart_waimai.fact_ord_info_d
mtdata datamap table partitions fact_ord_info_d --query dt=20260401        # 按分区名过滤
mtdata datamap table partitions fact_ord_info_d --order-by size --direction desc
mtdata datamap table partitions fact_ord_info_d --limit 10
```

| 选项 | 说明 |
|------|------|
| `--query/-q` | 按分区名搜索，如 `dt=20260412` |
| `--order-by` | 排序字段：`name`/`size`/`rowCount`，默认 `name` |
| `--direction` | 排序方向：`desc`/`asc`，默认 `desc` |
| `--limit/-n` | 最多返回条数，默认全量 |

返回每个分区的：`name`、`size`、`size_readable`、`file_count`、`row_count`、`create_time`。

### ready — 就绪情况

```bash
mtdata datamap table ready mart_waimai.fact_ord_info_d
mtdata datamap table ready fact_ord_info_d --task hmart_waimai.xxx.yyy   # 指定生产任务
mtdata datamap table ready fact_ord_info_d --days 14                     # 历史趋势 14 天（默认 7）
```

返回 `latest`（最近一次调度：任务名、状态、开始/结束时间、运行时长）
和 `trend`（历史就绪趋势：日期、开始/就绪时间、运行时长、重试次数）。

### history — 变更历史

```bash
mtdata datamap table history mart_waimai.fact_ord_info_d
mtdata datamap table history fact_ord_info_d --output history.json
```

返回按倒序排列的变更记录：`content`（变更内容，如"新增字段: dt"）、`update_time`。

### heat — 热度信息

```bash
mtdata datamap table heat mart_waimai.fact_ord_info_d
mtdata datamap table heat fact_ord_info_d --id 150779
mtdata datamap table heat fact_ord_info_d --output heat.json
```

返回 `summary`（汇总热度，按 30/60/.../180 天分行，含查询/递归/引擎热度）
和 `detail`（明细热度，按类型：recursive_frequency / production_frequency /
engine_frequency / app_frequency）。

### history-tasks — 生产任务列表

```bash
mtdata datamap table history-tasks mart_waimai.fact_ord_info_d
mtdata datamap table history-tasks fact_ord_info_d --id 150779
```

返回 `task_name`（XT job_name）、`task_type`、`owners`、`source_id`（XT 任务 ID）、`url`。

### metrics — 表关联指标

```bash
mtdata datamap table metrics mart_waimai.fact_ord_info_d
mtdata datamap table metrics fact_ord_info_d --output metrics.json
```

获取表在起源上关联的数据模型所绑定的指标列表。

### dims — 表关联维度

```bash
mtdata datamap table dims mart_waimai.fact_ord_info_d
mtdata datamap table dims fact_ord_info_d --output dims.json
```

获取表在起源上关联的数据模型所绑定的维度列表。

### apps — 依赖该表的数据应用

```bash
mtdata datamap table apps mart_waimai.fact_ord_info_d
mtdata datamap table apps fact_ord_info_d --output apps.json
```

返回依赖该表的魔数报表等数据应用列表。

### etl — 以该表为输入的 ETL 任务

```bash
mtdata datamap table etl mart_waimai.fact_ord_info_d
mtdata datamap table etl fact_ord_info_d --output etl.json
```

返回以该表作为输入的数据生产（ETL）任务列表。

---

## datamap vs meta table — 命令对照

| 需求 | 推荐命令 |
|------|---------|
| 全平台关键词搜索表 | `mtdata datamap table search` |
| 按库名/表名/字段/租户/项目组组合筛表 | `mtdata datamap table advanced-search` |
| 确认表是否存在 | `mtdata datamap table exists` |
| 获取 DDL | `mtdata datamap table ddl` |
| 字段列表（含关联指标/维度） | `mtdata datamap table fields` |
| 表业务描述、密级、负责人 | `mtdata datamap table business-info` |
| 存储信息、SLA | `mtdata datamap table extra-info` |
| 分区信息 | `mtdata datamap table partitions` |
| 就绪状态与趋势 | `mtdata datamap table ready` |
| 热度信息 | `mtdata datamap table heat` |
| 示例数据 | `mtdata datamap table sample` |
| 变更历史 | `mtdata datamap table history` |
| 查看关联指标 | `mtdata datamap table metrics` |
| 查看关联维度 | `mtdata datamap table dims` |
| 查看依赖的魔数报表 | `mtdata datamap table apps` |
| 查看下游 ETL 任务 | `mtdata datamap table etl` |
| 获取生产任务名 / XT job_name | `mtdata datamap table history-tasks` |
