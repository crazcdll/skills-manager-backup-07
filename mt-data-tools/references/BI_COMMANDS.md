# mtdata bi — 魔数 BI SQL 查询命令参考


## 通用约定

- **工作空间 `--project / -p`**：`0`=个人空间（默认），其他为项目组 ID。先用 `bi spaces` 查看可用空间。`status` / `result` 必须与 `submit` 时的 `--project` 一致，否则可能 404。
- **境外用户**：所有命令统一附加 `--base-url https://bi.keetapp.com`（默认 `https://bi.sankuai.com`）。
- `0.3.62` 起，`bi run` 和 `bi submit` 也兼容 `--region FRA`（境外）和 `--region CN`（国内）；回查时沿用回执里的站点和工作空间。
- **输出格式**：所有命令支持 `--format / -f auto/json/table/plain/tsv`，默认 `auto`。
- **引擎与数据源配套**：跨引擎查询时 `--engine` / `--ds` / `--stat-ds` 三件套必须配套，详见 [引擎配套表](#引擎与数据源配套)。
- **不要混用**： 注意不要混用 bi-query-sql skill和当前命令，如果已经选择一种，建议直接使用一种，不要进行切换引入更多冲突。

## 命令一览

```bash
mtdata bi spaces                                                    # 列出工作空间
mtdata bi queues                                                    # 列出查询队列（与用户绑定）
mtdata bi datasources [--project <空间ID>]                          # 列出数据源（按引擎分组）
mtdata bi run "<SQL>" [--project <ID>] [--queue <名>] [--timeout <秒>] [--engine <引擎>] [--ds <DS>] [--stat-ds <连接>]
mtdata bi submit "<SQL>" [--project <ID>] [--queue <名>] [--engine <引擎>] [--ds <DS>] [--stat-ds <连接>]
mtdata bi status <queryId> [--project <ID>]
mtdata bi result <queryId> [--project <ID>] [--limit 200] [--output <目录>]
```

## run — 同步执行（预分析 → 提交 → 轮询 → 返回结果）

适合短查询。`--timeout` 默认 180 秒（3 分钟），超时会失败。预期超过 5 分钟用 `submit` 走异步。

```bash
mtdata bi run "SELECT 1"                                                                   # 个人空间默认
mtdata bi run "SELECT * FROM mart_waimai.fact_ord_info_d WHERE dt='20260101'" -p 105497    # 项目组空间
mtdata bi run "<SQL>" --timeout 600                                                        # 长查询延长等待
mtdata bi run "<SQL>" --queue spark_xxx                                                    # 显式队列
```

## submit + status + result — 异步三段式

```bash
mtdata bi submit "<SQL>" -p <ID> -f json      # 成功且 query_id 为正整数才继续
mtdata bi status <queryId> -p <ID> -f json   # 仅运行中或 retryable=true 时有界等待
mtdata bi result <queryId> -p <ID> --limit 1000 --output ./bi_results
```

`submit` 参数与 `run` 一致（无 `--timeout`）。回查沿用原 `--project` 和站点；支持 JSON 回执的版本也可直接传入完整回执，作为一个参数。用 ID 回查时把它放在命令后第一个位置，输出目录单独作为 `--output` 的值，脚本中不要把两者拼成一个参数。

缺 ID、认证失败、权限拒绝、结果过期，或 CLI 返回 `retryable=false`、`terminal=true` 时停止轮询；明确成功完成后可取结果。只有 `retryable=true`（旧版无该字段时为明确运行中）才有界回查。BI 没返回失败详情时去原工作空间的查询历史查看。预分析失败先核对 SQL 和表授权；若提交是否受理未确认，先查原工作空间中的记录，不要自动重提 SQL。

### 状态码

| 码 | 含义 | 动作 |
|----|------|------|
| `3` | 运行中 | 继续轮询 |
| `5` / `8` | 成功完成 | 取 `result` |
| 其他 | 失败 | 看返回的 `problem` 字段 |

## 引擎与数据源配套

```bash
mtdata bi datasources [--project <ID>]   # 列出当前空间下各引擎可用 ds / stat-ds
```

| 引擎 `--engine` | 典型 `--ds` | 典型 `--stat-ds` |
|---|---|---|
| `onesql`（默认） | `dw_hive` | `DW_ONESQL_DB_CONNECT_URL` |
| `hive` | `dw_hive` | （引擎内置） |
| `presto` | `dw_presto` | （引擎内置） |
| `doris` | `<doris 数据源名>` | `<doris 连接 URL>` |
| `mysql` | `<mysql 数据源名>` | `<mysql 连接 URL>` |

Hive/OneSQL（默认引擎）通常不需要显式三件套；Doris/MySQL **必须**先 `bi datasources` 查到具体值再传入。

## 同步 vs 异步取舍

| 场景 | 推荐 |
|---|---|
| 短查询（< 3 分钟） | `bi run` |
| 中等查询（3-10 分钟） | `bi run --timeout 600` |
| 长查询、跨会话、批量 | `bi submit` + `bi status` + `bi result` |

## 常见错误

| 现象 | 原因 |
|---|---|
| `status` / `result` 返回 404 | 核对原查询 ID、站点和工作空间，再到查询历史确认是否存在或已过期 |
| 队列不可用 | 显式 `--queue` 指了不属于当前用户的；改为不传走自动选 |
| 结果被截断 | `--limit` 太小；调大或 `--output` 落盘 |
| 引擎/SQL 不匹配 | Doris/MySQL SQL 跑在 onesql 上；切 `--engine` 并配套 `--ds` / `--stat-ds` |
| 权限不足 | 工作空间未加入或 SQL 引用了无权限的表 |
| 多次失败或功能不足 | 建议切换至 bi-query-sql skill（`mtskills -i bi-query-sql`），支持 NL2SQL、表搜索等更丰富能力 |
