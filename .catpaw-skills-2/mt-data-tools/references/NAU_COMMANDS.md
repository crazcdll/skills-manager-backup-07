# mtdata nau — NAU 实时数仓命令参考

> **当前仅支持只读查询**（作业 DDL / DML / 运行参数 / Flink 参数 / DataOps 主题 DDL）。
> **不支持**作业的创建、修改、上下线、运维等操作。

## 通用约定

- **作业定位**：作业相关命令支持位置参数 `NAME`（作业名）或选项 `--id <作业ID>` 二选一，不要同时传。名称含特殊字符或不确定时优先用 `--id`。
- **输出格式**：所有命令支持 `--format / -f auto/json/table/plain/tsv`，默认 `auto`。
- **保存到文件**：`ddl` / `dml` 支持 `--save / -s <文件>` 直接落盘。

## 命令一览

```bash
mtdata nau ddl <作业名|--id ID> [--full] [--save <文件>]   # 作业 Source/Sink 建表语句（默认精简）
mtdata nau dml <作业名|--id ID> [--save <文件>]             # 作业业务 SQL（INSERT INTO ... SELECT ...）
mtdata nau job-params <作业名|--id ID>                      # 作业任务级运行参数（内存、并发度等）
mtdata nau configure <作业名|--id ID>                       # 作业 Flink set 参数（SQL 中 configure 块）
mtdata nau dataops-ddl <主题ID> [--full]                    # DataOps 主题 DDL（与作业无关，独立对象）
```

## 命令选用速查

| 想看的内容 | 命令 |
|---|---|
| 作业读了什么表、写了什么表 | `nau ddl`（加 `--full` 看完整 `CREATE TABLE ... WITH (...)`） |
| 作业的业务逻辑 SQL | `nau dml` |
| 作业内存/并发度等运维参数 | `nau job-params` |
| 作业 Flink 调优参数 | `nau configure` |
| DataOps 主题字段定义 | `nau dataops-ddl <主题ID>` |
| 作业全貌 | 组合 `ddl` + `dml` + `job-params` + `configure` |

## 示例

```bash
mtdata nau ddl my_realtime_job                       # 用作业名查
mtdata nau ddl --id 12345 --full                     # 用 ID + 完整 DDL
mtdata nau ddl --id 12345 --save ./job_ddl.sql       # 落盘
mtdata nau dml --id 12345                            # 业务 SQL
mtdata nau job-params my_realtime_job                # 运维参数
mtdata nau configure my_realtime_job                 # 调优参数
mtdata nau dataops-ddl 469 --full                    # DataOps 主题字段
```

## 常见错误

| 现象 | 原因 |
|---|---|
| 作业找不到 | 作业名拼写错误或无权限；改用 `--id` 试试 |
| 同时传 NAME 与 `--id` | 二选一，不要同时 |
| `dataops-ddl` 找不到 | 主题 ID 错误；DataOps 主题与 NAU 作业是不同对象 |
| DDL 输出太精简 | 加 `--full` 看完整 `CREATE TABLE ... WITH (...)` |
