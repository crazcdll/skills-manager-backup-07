# mtdata query — 探数平台 SQL 执行详细说明

> 基于探数平台（data.sankuai.com）的 SQL 查询工具。**需要 XT 项目组权限**（由项目组管理员在探数平台授予，属于研发资源权限），与魔数 BI 的个人空间/工作空间权限无关。不确定是否有权限时先执行 `mtdata query projects` 查看可用项目组；无可用项目组 → 改用 `mtdata bi` 或 bi-query-sql skill。

---

## 权限说明

| 权限类型 | 归属 | 如何获取 |
|---|---|---|
| **探数项目组权限**（本命令） | XT 项目组，由项目组管理员在探数平台添加成员 | 联系项目组管理员或在 data.sankuai.com 申请加入 |
| **魔数 BI 空间权限**（`mtdata bi`） | BI 工作空间，个人空间默认可用 | `mtdata bi spaces` 查看；加入其他空间需空间管理员邀请 |

## 业务线与 project-team

`mtdata query` 使用 `--project-team` / `-p` 参数指定项目组。常见的 project-team 与业务线对照：

| 业务 | 常用 project-team | 常见 DSN |
| --- | --- | --- |
| 外卖 | hmart-waimai | hmart_waimai, hmart_cdcrm |
| 履约 | hmart-peisong | hmart_peisong, app_peisong |
| 商企通 | hmart-shangqitong | hmart_shangqitong, hmart_dw_sqt |

> 如不确定 `project-team` 名称，可执行 `mtdata query projects` 获取所有可用项目组名称，或在探数平台 https://data.sankuai.com 的项目设置中查看。

下文用 `-p <project_team>` 表示该参数。

---

## 前置说明

**项目组**：优先指定 `--project-team`（`-p`）。回查时沿用提交的项目和站点，支持回执的版本可直接传原回执。用查询 ID 回查非默认站点时，核对帮助后同时传原项目的 `-p` 和原站点的 `--base-url`。提交前不清楚项目组时，先用 `mtdata query projects` 查询。

**分区过滤强制要求**：提交任何 SQL 前，必须确认 `WHERE` 子句已包含分区过滤条件（如 `ds='2024-01-01'` 或 `ds>='2024-01-01'`），严禁全表扫描，否则会占用大量集群资源并可能导致查询超时或被熔断。

**SQL 输入自动识别规则**：
- 以 `.sql` 结尾，或路径在磁盘存在 → 视为文件路径
- 否则 → 视为 SQL 字符串
- 报文件不存在或无法读取时，提交还没发起。先确认文件已在运行 CLI 的机器或沙箱中生成，再从实际执行目录传可读的 UTF-8 文件（可用绝对路径）。不能重复传同一个失效路径。

**SQL 文件多查询块格式**：用 `-- cut_N` 分隔，每个块独立提交：

```sql
-- cut_1
SELECT COUNT(*) FROM hmart_waimai.dwd_wm_order_di WHERE ds = '20260101'

-- cut_2
SELECT order_status, COUNT(*) AS cnt
FROM hmart_waimai.dwd_wm_order_di
WHERE ds = '20260101'
GROUP BY order_status
```

**UDF 声明块格式**（可选，放在文件最开头，`-- cut_1` 之前）：

```sql
-- UDF
add jar viewfs:///user/hadoop-udf-hub/etl-doris_bitmap_udaf/doris_bitmap_udaf-online.jar;
CREATE TEMPORARY FUNCTION bitmap_from_string AS 'com.meituan.waimai.udf.hiveudf.bitmap.DorisBitmapFromStringUDF';

-- cut_1
SELECT bitmap_count(bitmap_from_string('1,2,3,4,5,6')) AS cnt
```

- `-- UDF` 标记必须单独占一行，大小写不敏感
- UDF 块内所有行（包括注释）均会原样提交
- 不写 `-- UDF` 块则跳过声明，不影响普通查询

**输出格式 `--format` / `-f`**（全局选项，对所有子命令生效）：
- `auto`（默认）：人类友好输出
- `json`：输出 JSON，适合 LLM/脚本消费
- `table`：Rich 表格
- `plain`：纯文本
- `tsv`：Tab 分隔

**安全屋**：按平台规则确认所查数据是否要求安全屋。CLI 预检检出受限表时会拦截；出现「密级预检未完成」说明数据地图未能确认密级，不能视为预检通过。

**密级信息**：探数结果接口会请求密级信息；平台返回时，可在 JSON 的 `input_tables` 中查看 `table_level`。字段缺失不代表数据密级低，无需额外传 CLI 参数。

---

## Commands

### `mtdata query run` — 一键执行并保存结果（最常用）

```bash
mtdata query run -p <project_team> [SQL或文件路径] \
  [--output 目录] [--engine OneSQL|Spark3|doris] [--page-size N] \
  [--source-type hive|doris|paimon] [--data-source 数据源名称]
```

全流程自动化：**提交 → 轮询状态 → 获取结果 → 保存 CSV**

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--output` / `-o` | `.`（当前目录） | CSV 保存目录 |
| `--engine` / `-e` | `OneSQL` | 执行引擎：`OneSQL`、`Spark3`、`doris` |
| `--source-type` / `-s` | `hive` | 数据源类型：`hive`、`doris`、`paimon` |
| `--data-source` / `-d` | `dw_hive` | 数据源名称，Doris 查询传对应集群名 |
| `--page-size` | `200` | 每个查询最多返回行数 |

**CSV 命名规则**：`{文件名}_{cut_N}.csv`（SQL 字符串输入时文件名为 `query_{project_team}_XXXXXX`）

**JSON 输出结构**（`--format json`）：
```json
{
  "success": true,
  "project_team": "hmart-waimai",
  "engine": "OneSQL",
  "source_type": "hive",
  "data_source": "dw_hive",
  "job_name": "query",
  "query_count": 1,
  "results": [
    {
      "name": "cut_1",
      "query_id": 987654321,
      "success": true,
      "error": null,
      "columns": ["col1", "col2"],
      "rows": [["val1", "val2"]],
      "return_rows": 1,
      "output_file": "/path/to/output.csv",
      "input_tables": [
        {"db": "mart_waimai", "dsnName": "hmart_waimai", "tbl": "dim_date", "table_level": 2}
      ]
    }
  ],
  "summary": {"total": 1, "succeeded": 1, "failed": 0}
}
```

**示例：**

```bash
# 直接传 SQL 字符串
mtdata query run -p hmart-waimai "SELECT COUNT(*) FROM hmart_waimai.dwd_wm_order_di WHERE ds='20260101'"

# 传 SQL 文件，结果保存到 results 目录
mtdata query run -p hmart-waimai ./query.sql --output ./results

# 指定引擎和返回行数
mtdata query run -p hmart-waimai ./query.sql --output ./results --engine Spark3 --page-size 1000

# Doris 查询
mtdata query run -p waimai-analysis-doris ./doris_query.sql \
  --engine doris --source-type doris \
  --data-source doris_default_cluster_waimai_analysis \
  --output ./results

# JSON 输出
mtdata query run -p hmart-waimai ./query.sql -f json
```

---

### `mtdata query submit` — 异步提交（只获取 query_id）

```bash
mtdata query submit -p <project_team> [SQL或文件路径] \
  [--engine OneSQL|Spark3|doris] \
  [--source-type hive|doris|paimon] [--data-source 数据源名称]
```

提交成功后返回 `query_id`，不等待执行完成。批量提交有部分失败时，只回查 JSON 回执中已取得有效正整数 `query_id` 的条目。没有有效 ID 的条目先看提交错误；若受理状态未知，查原项目历史，不要重提 SQL 或拿 `job_id` 当查询 ID。

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--engine` / `-e` | `OneSQL` | 执行引擎 |
| `--source-type` / `-s` | `hive` | 数据源类型 |
| `--data-source` / `-d` | `dw_hive` | 数据源名称 |

人类友好输出：
```
[OK] cut_1  query_id=987654321
```

**JSON 输出结构**（`--format json`）：与 `run` 相同，但 `columns`、`rows`、`output_file` 均为空。

**示例：**

```bash
mtdata query submit -p hmart-waimai ./query.sql

# Doris 查询
mtdata query submit -p waimai-analysis-doris ./doris_query.sql \
  --engine doris --source-type doris \
  --data-source doris_default_cluster_waimai_analysis
```

---

### `mtdata query status` — 查询执行状态

```bash
mtdata query status <query_id> [query_id ...] -p <project_team>
```

同一项目和站点的多个 ID 可以一起查。兼容各版的写法是把每个正整数作为单独参数传入；`0.3.64` 也接受一个空格分隔的 ID 字符串。未取得 ID、ID 为 `null` 或属于其他项目时，不要拼进这批回查。

| 状态码 | 含义 |
|--------|------|
| `0` | 排队中 |
| `1` | 运行中 |
| `2` | 成功（可取结果） |
| `3` | 查询失败（规则拦截/语法错误等）|
| `6` | 执行失败（引擎错误）|

人类友好输出：
```
  987654321  成功（2）  耗时: 3821ms
```

**JSON 输出结构**（`--format json`）：正常返回数组，每项含 `id`、`status`、`status_cn` 等字段。`0.3.64` 起每项也提供 `retryable` 和 `terminal`，并支持把 `submit` 或 `run` 的完整 JSON 回执作为一个参数传给 `status`，沿用原项目和站点。旧版请提取有效 ID 并明确传回原项目和站点。

**示例：**

```bash
mtdata query status 987654321 -p hmart-waimai
mtdata query status 987654321 987654322 -p hmart-waimai
```

---

### `mtdata query log` — 获取运行日志

```bash
mtdata query log <query_id> -p <project_team>
```

获取指定查询的**运行日志**（当前快照，非流式）。

输出内容：
- 当前查询状态（stderr）
- 引擎实际执行的 SQL（cost check 改写后，stderr）
- 完整运行日志（stdout，含 cost 信息、规则拦截原因、错误堆栈等）

日志支持两种格式：
- **JSON 格式日志**：提取 `failType`、`failCode`、`failReason` 字段
- **文本格式日志**：提取 `Error:`、`Exception:`、`Failed:` 等关键行

> 已确认 SQL 状态为 `3` 或 `6` 时，查一次原日志诊断。若只是认证或权限阻断，先恢复原身份和访问权限。

**示例：**

```bash
mtdata query log 22038426 -p hmart-waimai
```

---

### `mtdata query result` — 获取结果并保存 CSV

```bash
mtdata query result <query_id> -p <project_team> [--output 目录] [--page-size N]
```

获取**已完成**查询的结果并保存为 CSV。`0.3.62` 起，`query fetch` 是同一命令的兼容别名。

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--output` / `-o` | `.`（当前目录） | CSV 保存目录 |
| `--page-size` | `200` | 返回行数上限 |

**前置状态检查**：
- 排队或运行（`0`／`1`）：在 `--wait` 指定的时间内回查同一 ID；当前版本默认 30 秒，`--wait 0` 不等待。未完成时报告 `QueryNotReady`。
- 明确成功（`2`）：读取结果；明确失败（`3`／`6`）：按提示查看原查询日志或历史。
- 认证或权限错误，或 `polling_blocked=true`：停止回查，按 [SSO 认证流程](SSO_AUTH.md) 恢复后再取原结果。

CSV 文件命名：`{query_id}.csv`

**JSON 输出结构**（`--format json`）：
```json
{
  "query_id": 987654321,
  "columns": ["col1", "col2"],
  "rows": [["val1", "val2"]],
  "return_rows": 1,
  "size": "128 B",
  "saved_to": "/path/to/987654321.csv",
  "input_tables": [
    {"db": "mart_waimai", "dsnName": "hmart_waimai", "tbl": "dim_date", "table_level": 2}
  ]
}
```

**示例：**

```bash
mtdata query result 987654321 -p hmart-waimai --output ./results
mtdata query result 987654321 -p hmart-waimai -f json
```

---

### `mtdata query projects` — 列出所有可用项目组

```bash
mtdata query projects
```

列出当前用户**所有可用项目组名称**（已去重排序）。不需要 `-p` 参数。

输出每行一个项目组名称，如：
```
hmart-cdcrm
hmart-peisong
hmart-waimai
```

**示例：**

```bash
mtdata query projects
```

---

## 底层执行流程（供调试参考）

`mtdata query run` / `submit` 内部执行流程：

```
1. parse_sql_file   解析 SQL 文件，提取 job_name / cut_N 块 / UDF 块
2. create_job       POST /xtx/api/job（无 job_id）→ 生成 job_id + 第一个 section_id
3. create_section   POST /xtx/api/job（带 job_id）→ 为每个额外 cut_N 创建 section
4. submit_udf       PUT  /xtx/api/{job_id}/declaration（仅有 -- UDF 块时执行）
5. submit_code      PUT  /xtx/api/job → 将所有 section 的 SQL 一并提交
6. submit_query     POST /xtx/api/query → 逐个提交查询，返回 query_id
── 以下仅 run 命令执行 ──
7. poll_until_done  GET  /xtx/api/query/batch → 轮询（退避: 5s→10s→15s→30s→60s→60s…）
8. fetch_result     GET  /xtx/api/query/result → 获取 columns + rows
9. save_csv         保存为 CSV 文件
```

---

## Common Workflows

### 一键执行 SQL（最常用）

```bash
# SQL 字符串
mtdata query run -p hmart-waimai \
  "SELECT ds, COUNT(*) AS cnt FROM hmart_waimai.dwd_wm_order_di WHERE ds='20260101' GROUP BY ds"

# SQL 文件
mtdata query run -p hmart-waimai ./query.sql --output ./results
```

### 异步提交，后续查询

```bash
# 1. 提交，记录 query_id
mtdata query submit -p hmart-waimai ./query.sql

# 2. 查询状态
mtdata query status 987654321 -p hmart-waimai

# 3. 获取结果
mtdata query result 987654321 -p hmart-waimai --output ./results
```

### 失败时查日志

```bash
# run 命令失败后诊断
mtdata query log 987654321 -p hmart-waimai
```

### 多查询块文件执行

```bash
mtdata query run -p hmart-waimai multi_query.sql --output ./results
# 生成：./results/multi_query_cut_1.csv
#       ./results/multi_query_cut_2.csv
```

### 查询可用项目组

```bash
mtdata query projects
```

### Doris 查询

```bash
mtdata query run -p waimai-analysis-doris ./doris_query.sql \
  --engine doris \
  --source-type doris \
  --data-source doris_default_cluster_waimai_analysis \
  --output ./results
```

---

## 探数 SQL 执行编排速记

适合"批量执行多条查询/带 UDF/长 SQL"场景，对话式完整流程见 `data-explore-sql-executor` skill。

### 强制规则

- **核对项目组 `-p <project-team>`**；常见对照：外卖 `hmart-waimai` / 履约 `hmart-peisong` / 商企通 `hmart-shangqitong`。
- **分区过滤强制**：每条 SQL 的 `WHERE` 必须含 `dt`（或表的分区字段），严禁全表扫描。

### SQL 文件多查询块格式

用 `-- cut_N` 分隔，每块独立提交，输出 CSV 命名 `{文件名}_cut_N.csv`：

```sql
-- UDF                        ← 可选块，必须放最前
add jar viewfs:///user/hadoop-udf-hub/etl-xxx.jar;
CREATE TEMPORARY FUNCTION fn AS 'com.meituan.xxx.UDF';

-- cut_1
SELECT COUNT(*) FROM tbl WHERE dt = '20260101';

-- cut_2
SELECT a, COUNT(*) FROM tbl WHERE dt = '20260101' GROUP BY a;
```

### 引擎/数据源选择

| 引擎 | `--engine` | `--source-type` | `--data-source` |
|---|---|---|---|
| Hive（默认） | `OneSQL` | `hive` | `dw_hive` |
| Spark | `Spark3` | `hive` | `dw_hive` |
| Doris | `doris` | `doris` | 集群名（如 `doris_default_cluster_waimai_analysis`） |
| Paimon | `OneSQL` | `paimon` | 数据源名 |

### 异步提交诊断节奏

- 只回查实际获得的正整数 ID。整次请求返回 `polling_blocked=true` 或遇认证、权限错误时，停止该批的 `status`、`result`、`log`；保留原回执，不把“无法读取”当成“SQL 已失败”。单条返回 `retryable=false` 或 `terminal=true` 时停止轮询该 ID。明确成功后可取结果。
- 只有 `retryable=true`（旧版无该字段时，明确还在排队或运行，即状态 `0`/`1`）才有界回查。普通等待用 `query result <id> --wait 120`。缺 MOA、登录态被拒绝、身份无法核实、身份不符或权限拒绝时停止 `status`、`result`、`log`，按 [SSO 认证流程](SSO_AUTH.md) 恢复原身份或核对权限。
- 查询明确失败（状态 `3`/`6`）时，在原站点和项目查一次 `query log`。若没有状态或日志，查原项目历史。提交未确认时可用 `job_id`、`section_id` 定位历史记录，不要重复提交 SQL。
