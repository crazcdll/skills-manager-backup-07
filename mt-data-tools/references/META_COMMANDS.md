# mtdata meta / task — 元数据查询命令参考

> `meta` 是旧版元数据入口，功能上与 `datamap`（数据地图）互补。复杂表信息查询推荐优先使用 `datamap`，`meta` 适合按热度搜索、按字段名搜索、以及指标/维度/知识库的只读查询。

---

## 前置说明

- **`--biz` 必传**：`meta` 下所有支持 `--biz` 的命令均应主动传入业务线 ID，不要依赖默认值。若业务线不明确，先询问用户或通过 `mtdata datamap table search` / `meta table schemas` 推断后再执行。
- **指标/维度只读**：`meta metric` 仅支持只读查询，指标/维度的创建与更新请用 `origin` 命令。
- **任务名格式**：`mart` 开头加 `h` 前缀（如 `hmart.aggr_poi_info_dd`），`app` 开头直接用。
- **`mtdata table` vs `mtdata meta table`（历史遗留两路并存）**：`search` / `columns` / `ddl` / `tags` / `sample` / `schemas` / `datamap` / `whitepaper-recommend` 共 8 个命令在两条路径下都能调用，但**参数细节、默认值、返回字段或后端实现可能存在历史遗留差异，并非完全等价**——请始终先 `mtdata <路径> <子命令> --help` 确认当前版本的实际行为，不要假设两路一致。本参考统一使用 `meta table` 路径记录。`inspect` / `lineage` / `usage` 为 `mtdata table` 独有（见下文 `table inspect`、`table usage`，以及独立的 `mtdata lineage` 命令组），`mtdata meta table` 下没有。

---

## meta table — 表查询

### search — 搜索表（含热度排序）

```bash
mtdata meta table search <关键词...> --biz $BIZ [--limit 5]
```

按关键词搜索表，结果按热度排序。支持传入多个关键词。

```bash
mtdata meta table search 订单 --biz 252
mtdata meta table search fact_order --biz 252 --limit 10
```

---

### columns — 按字段名/注释搜索

```bash
mtdata meta table columns <字段关键词...> --biz $BIZ [--limit 5]
```

按字段名或字段注释搜索包含该字段的表。注意这不是查某张表的字段列表（查字段列表用 `ddl` 或 `datamap table fields`）。

```bash
mtdata meta table columns order_id --biz 252
mtdata meta table columns 用户ID --biz 252 --limit 10
```

---

### ddl — 查看 DDL

```bash
mtdata meta table ddl <schema.table...>
```

支持同时传入多张表。不需要 `--biz` 参数。

```bash
mtdata meta table ddl mart_waimai.fact_ord_info_d
mtdata meta table ddl mart_waimai.fact_ord_info_d mart_waimai.dim_poi_info
```

---

### tags — 表标签（热度、产出时间）

```bash
mtdata meta table tags <schema.table...>
```

返回表的热度值、最近产出时间等标签信息。

```bash
mtdata meta table tags mart_waimai.fact_ord_info_d
```

---

### sample — 示例 SQL

```bash
mtdata meta table sample <schema.table...>
```

生成查询该表的示例 SQL 语句。

```bash
mtdata meta table sample mart_waimai.fact_ord_info_d
```

---

### schemas — 查询业务线 schema 前缀

```bash
mtdata meta table schemas <biz_id>
```

查询某业务线下所有 Hive schema 前缀（如 `mart_waimai`、`app_waimai` 等），用于推断表归属。

```bash
mtdata meta table schemas 252
```

---

## table usage — 下游使用情况（聚合）

```bash
mtdata table usage <schema.table>
```

查询表的下游消费全貌：关联的指标/维度/ETL 任务/魔数 BI 应用。与 `datamap table metrics/dims/apps/etl` 分别查询不同，这里是一次拼装的聚合视图。

```bash
mtdata table usage mart_waimai.fact_ord_info_d
```

---

## table inspect — 表完整画像

```bash
mtdata table inspect <schema.table> [--all|--schema|--partition|--lineage|--usage]
```

一次性获取表的完整画像信息，可按维度过滤。

| 选项 | 说明 |
|------|------|
| `--all` | 全部维度（默认） |
| `--schema` | 表结构信息 |
| `--partition` | 分区信息 |
| `--lineage` | 血缘信息 |
| `--usage` | 使用情况 |

```bash
mtdata table inspect mart_waimai.fact_ord_info_d
mtdata table inspect mart_waimai.fact_ord_info_d --schema --partition
```

---

## meta metric — 指标与维度查询（只读）

### search — 搜索指标

```bash
mtdata meta metric search <指标名...> --biz $BIZ [--limit 5]
```

```bash
mtdata meta metric search DAU --biz 252
mtdata meta metric search 订单量 --biz 252 --limit 10
```

---

### detail — 指标详情

```bash
mtdata meta metric detail <指标ID...>
```

指标 ID 从 `search` 结果获取，不要猜测。

```bash
mtdata meta metric detail 100001
mtdata meta metric detail 100001 100002
```

---

### search-dim — 搜索维度

```bash
mtdata meta metric search-dim <维度名...> --biz $BIZ [--limit 3]
```

```bash
mtdata meta metric search-dim 城市 --biz 252
```

---

### dim-detail — 维度详情

```bash
mtdata meta metric dim-detail <维度ID...> [--include-index]
```

`--include-index` 可同时返回维度关联的指标列表。

```bash
mtdata meta metric dim-detail 200001
mtdata meta metric dim-detail 200001 --include-index
```

---

### knowledge — 业务知识库

```bash
mtdata meta metric knowledge <关键词...> --biz $BIZ
```

查询业务概念、定义、口径等知识库信息。

```bash
mtdata meta metric knowledge 完单 --biz 252
mtdata meta metric knowledge GMV 口径 --biz 252
```

---

## task — 任务查询

### latest-ready — 最新就绪状态

```bash
mtdata task latest-ready <任务名...>
```

支持传入多个任务名。

```bash
mtdata task latest-ready hmart_waimai.fact_ord_info_d
```

---

### sla — 任务 SLA

```bash
mtdata task sla <任务名>
```

```bash
mtdata task sla hmart_waimai.fact_ord_info_d
```

---

### etl-code — 获取表的 ETL 代码

```bash
mtdata task etl-code <表名>
```

表名格式为 `schema.table`，可传多个。

```bash
mtdata task etl-code mart_waimai.fact_ord_info_d
```
