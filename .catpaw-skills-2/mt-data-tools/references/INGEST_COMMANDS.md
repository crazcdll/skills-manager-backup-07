# mtdata ingest — 数据集成完整命令参考

> 覆盖 MySQL 数据同步到 Hive/Kafka 的全生命周期：接入申请（ODS/RT）、运维操作、工作流推进、项目组迁移。
> 登录按 [SSO 认证流程](SSO_AUTH.md) 处理；只有个人环境中的命令确实透传 DSX 且返回 `AUTH_REQUIRED` 时，才按该流程独立授权 DSX；托管会话不回退到个人凭据。

---

## 接入前：信息收集（meta 子命令）

```bash
mtdata ingest meta clusters [-q <关键词>] [--region CN|FRA]               # 搜索 MySQL 集群名
mtdata ingest meta dbs --cluster <cluster>                                # 查库列表
mtdata ingest meta tables --cluster-db <c:db>                             # 查表列表
mtdata ingest meta columns --cluster-db <c:db> --table <表名>             # 字段列表（含主键标记，delta 接入必查）
mtdata ingest meta binlog-status --cluster <cluster> --db <db>            # binlog 接入状态（ODS，返回 logical_dsn）
mtdata ingest meta binlog-status --cluster <c> --db <db> --rt             # binlog 接入状态（RT/Kafka 场景）
mtdata ingest meta table-apply-status --cluster-db <c:db> --table <表名> # 确认表是否已接入，获取 taskName
mtdata ingest meta gen-hive-name --cluster-db <c:db> --table <表名> --ods-type delta|full|snapshot  # 预生成 Hive 表名
mtdata ingest meta check-hive-name --hive-table-name <库.表>              # 验证 Hive 表名（超长时自定义后缀后校验）
mtdata ingest meta sensitive-columns --cluster-db <c:db> --table <表名>  # 检测敏感字段（敏感字段建议加入 --black-columns）
mtdata ingest meta projects [-q <关键词>] [--owned]                       # 搜索项目组（--owned 只返回当前用户所属的）
mtdata ingest meta db-apply-status --cluster-db <c:db> [--ods-type delta|full|snapshot] [--sharding]  # 库粒度 ODS 接入状态（批量了解库内所有表的接入覆盖）
mtdata ingest meta suggest-regexp --cluster-db <c:db> [--cluster-db <c:db>...]  # 分库分表场景：自动推断分表正则（生成 --regexp 参数值）
mtdata ingest meta parse-clusters --rules "<规则文本>" [--rt] [--output-file <path>]  # 批量解析集群+DB 规则文本，验证有效性并检查是否已接入
```

`db-apply-status` / `suggest-regexp` / `parse-clusters` 均支持 `--cluster-db`（逗号分隔或重复 flag）和 `--file`（JSON 数组/JSONL 文件）两种输入方式。`parse-clusters` 支持范围展开语法（如 `mysql-cluster[0-3]:order_db_[0-7]`），`--rt` 标识实时接入场景。

`--cluster-db` 格式为 `cluster名:db名`，支持逗号分隔多个或重复 flag：

```bash
--cluster-db \"c1:db1,c1:db2\"          # 逗号分隔
--cluster-db c1:db1 --cluster-db c1:db2  # 重复 flag
```

---

## A：ODS 增量表接入（MySQL2Hive Delta）

> 工作流全自动：提交 → 审批 → 部署 → 自动调度上线，无需手动推进。

### 接入前关键步骤：确认项目组成员、主键与敏感字段

**项目组成员确认**（binlog 已接入时）：`meta binlog-status` 返回 `applied: true` → 验证当前用户是否为该 `project_name` 成员：

```bash
mtdata project member list <project_name> --query <mis号>
```

返回为空 → 提示用户前往加入：`https://data.sankuai.com/rent/#/project/{project_name}`

**主键确认**（增量表必须，决定 `--unique-keys`）：

```bash
mtdata ingest meta columns --cluster-db <c:db> --table <表名>
```

- 有主键（`is_primary_key=true`）→ 向用户确认后直接使用
- 复合主键 → 展示全部主键字段，向用户确认
- 无主键 → 必须让用户指定能唯一标识数据行的字段
- 增量表唯一键**不能包含 `dt`**；小时增量表不能包含 `dt_hour`

**敏感字段检测**（建议在提交前执行）：

```bash
mtdata ingest meta sensitive-columns --cluster-db <c:db> --table <表名>
```

存在敏感字段时，建议加入 `--black-columns` 黑名单（接入后不可修改）。

### 提交接入

```bash
# 先生成 Hive 表名（超长时自定义后缀并用 meta check-hive-name 验证）
mtdata ingest meta gen-hive-name --cluster-db <c:db> --table <表名> --ods-type delta

mtdata ingest apply ods \\
  --cluster-db <cluster:db> \\
  --table <表名> \\
  --ods-type delta \\
  --hive-table-name <Hive表名> \\
  --unique-keys <主键字段,逗号分隔> \\
  --project <项目组名>
```

常用可选参数：

| 参数 | 说明 |
|---|---|
| `--black-columns <cols>` | 黑名单字段（逗号分隔，接入后不可修改） |
| `--no-do-delete` | 不同步 MySQL DELETE 事件 |
| `--sharding --regexp <pattern>` | 分库分表场景（如 `^order_[0-9]+$`） |
| `--binlog-lifecycle <days>` | 原始 binlog 保留天数，默认 90 |

---

## B：ODS 全量/快照表接入（MySQL2Hive Full/Snapshot）

> 提交后需手动推进工作流：提交 → 审批 → 部署 → **手动初始化数据** → [跨天修复] → **手动调度上线**

```bash
# 先生成 Hive 表名
mtdata ingest meta gen-hive-name --cluster-db <c:db> --table <表名> --ods-type full|snapshot

mtdata ingest apply ods \\
  --cluster-db <c:db> \\
  --table <表名> \\
  --ods-type full|snapshot \\
  --hive-table-name <Hive表名> \\
  --project <项目组名>
```

提交后从返回结果获取 `workflowId`，依次推进：

```bash
mtdata ingest workflow show <workflowId>                      # 确认当前阶段
mtdata ingest workflow run-stage <workflowId> INIT_DATA \\    # 初始化数据（必须）
  --reload-mode snapshot --parallelism 4
mtdata ingest workflow run-stage <workflowId> REPAIR_CROSS_DAY_DATA  # 跨天修复（按需）
mtdata ingest workflow run-stage <workflowId> ONLINE_SCHEDULE        # 调度上线
```

---

## C：实时接入（MySQL2Kafka）

> 以库为粒度，将 binlog 实时同步到 Kafka Topic。流程全自动：提交 → 审批 → 部署。
> 接入前用 `meta binlog-status --rt` 确认状态；已接入则无需重复提交。

```bash
mtdata ingest apply rt \\
  --cluster-db <c:db> \\
  --project <项目组名>
```

---

## D：运维操作（ops 子命令）

**任务名（`--task`）** 通过 `meta table-apply-status` 返回的 `taskName` 字段获取。

### 修改 ETL 配置

```bash
mtdata ingest ops etl-modify \\
  --task <任务名> --ods-type <type> --hive-table-name <库.表> \\
  [--unique-keys <cols>] [--black-columns <cols>] [--do-delete] [--lifecycle <days>]
```

修改后工作流：`RELOAD_DATA → [REPAIR_CROSS_DAY_DATA] → DEPLOY_TABLE`

### 修改调度配置

```bash
mtdata ingest ops schedule-modify --task <任务名> [--binlog-ready-time HH:mm]
mtdata ingest ops schedule-modify --task <任务名> --crontab-schedule    # 开启小时级同步
mtdata ingest ops schedule-modify --task <任务名> --no-crontab-schedule  # 关闭小时级同步
```

### 修复数据

```bash
# binlog 回放（增量表推荐，不访问线上库）
mtdata ingest ops data-reload --task <任务名> --mode binlog --reload-days 3

# 制作快照（全量/快照表，增量表禁用）
mtdata ingest ops data-reload --task <任务名> --mode snapshot --snapshot-type latest
```

修复后工作流：`RELOAD_DATA → [REPAIR_CROSS_DAY_DATA] → DEPLOY_TABLE`

### 表结构变更

```bash
mtdata ingest ops schema-sync --task <任务名>    # 同步 MySQL 表结构到 Hive（通用）
mtdata ingest ops schema-evolve --task <任务名>  # 新增字段（小时增量表专用，立即生效）
mtdata ingest ops schema-append --task <任务名> --columns <字段名,逗号分隔>  # 新增字段（全量/快照/增量表，需修复数据）
```

### 下线 / 重新上线

```bash
mtdata ingest ops offline --task <任务名>                                 # 暂停调度，停止数据同步
mtdata ingest ops re-online --task <任务名> [--binlog-ready-time HH:mm]  # 恢复调度（全量/快照/增量表）
mtdata ingest ops re-online --task <任务名> --delta-hour                 # 恢复调度（小时增量表专用）
mtdata ingest ops data-refresh --task <任务名>                            # 获取当日最新数据（T+0，约 40 分钟延迟）
```

---

## E：工作流管理（workflow 子命令）

```bash
mtdata ingest workflow list [-q <关键词>] [--page 1] [--size 20]  # 查询工作流列表
mtdata ingest workflow show <workflowId>                           # 工作流详情（含各阶段状态）
mtdata ingest workflow stage-detail <workflowId> <阶段名>          # 指定阶段详情
mtdata ingest workflow run-stage <workflowId> <阶段名> [选项]      # 推进工作流
mtdata ingest workflow rollback <workflowId> --current VALIDATE_DATA --target RELOAD_DATA  # 回退到指定阶段
mtdata ingest workflow cancel <workflowId>                         # 终止工作流
```

`run-stage` 常用选项：

| 选项 | 说明 |
|---|---|
| `--reload-mode snapshot\|binlog` | 初始化/修复数据模式 |
| `--reload-days <n>` | binlog 回放天数 |
| `--parallelism <n>` | 并行度（默认 1，分表场景默认 20） |
| `--not-kill-at-night` | 数据量大时开启，夜间不被 kill |

### 工作流阶段速查

| 场景 | 关键手动阶段 |
|---|---|
| 增量表接入 | 全自动，无需手动 |
| 全量/快照表接入 | `INIT_DATA` → [REPAIR_CROSS_DAY_DATA] → `ONLINE_SCHEDULE` |
| ETL 修改/数据修复 | `RELOAD_DATA` → [REPAIR_CROSS_DAY_DATA] → `VALIDATE_DATA` → `DEPLOY_TABLE` |
| 表结构变更 | `SYNC_SCHEMA` → `RELOAD_DATA` → `VALIDATE_DATA` → `DEPLOY_TABLE` |
| 小时增量表重新上线 | [REPAIR_CURRENT_DAY_DATA] → 自动上线 |

---

## F：项目组迁移

以 MySQL DB 粒度将所有任务迁移到另一个项目组。

```bash
mtdata ingest meta binlog-status --cluster <c> --db <db>  # 获取 logical_dsn
mtdata ingest meta projects -q <关键词>                  # 获取目标项目组名

mtdata ingest migrate \\
  --logical-dsn <逻辑DSN名称> \\
  --target-project <目标项目组名称>
```

注意：DSN 下有进行中的工作流时迁移会失败，需先完成或终止。

---

## G：Mafka2Kafka 实时任务（mafka2kafka 子命令）

> 透传 `dsx mafka2kafka`，将 Mafka topic 实时同步到 Kafka topic。命令独立可用，不强制按工作流顺序执行。

```bash
mtdata ingest mafka2kafka query  --resource <type> [--mis <mis>] [--project <prj>] [--topic <t>] [--kafka-topic <t>] [--namespace <ns>]
mtdata ingest mafka2kafka draft  --project <prj> --mafka-topic <m> --kafka-topic <k> [--owners <mis>] [--suffix <s>] [--queue <q>] [--description <d>] [--start]
mtdata ingest mafka2kafka detail --job-id <jobId> [--no-draft]
mtdata ingest mafka2kafka list   [--project <prj>] [--owners <mis,...>] [--keyword <kw>] [--status <s,...>] [--page-size 50]
mtdata ingest mafka2kafka save   --job-id <jobId> [--owners <mis...>] [--description <d>]   # 仅改 owners / description
mtdata ingest mafka2kafka start  --job-id <jobId>
mtdata ingest mafka2kafka stop   --job-id <jobId>
```

**`query --resource` 支持的类型**：`projects`（必传 `--mis`）/ `queues`（按 `--project` 过滤）/ `mafka-topic`（必传 `--topic`）/ `kafka-topic` / `kafka-namespaces` / `kafka-regions`（建议同时传 `--namespace`）。

**`draft` 校验要点**：

- `--kafka-topic` 已存在：`--kafka-namespace` / `--kafka-region` 可省略；如显式传入，必须与系统解析值一致。
- `--kafka-topic` 不存在：`--kafka-namespace` / `--kafka-region` 必填，且必须属于当前项目组的合法组合。
- `--queue` 必须属于当前项目组；后端要求 mafka topic 后缀时 `--suffix` 必填。
- `--start` 表示草稿创建后立即启动。

**典型流程**：

```bash
# 1. 查可用项目组、队列、topic 校验
mtdata ingest mafka2kafka query --resource projects --mis $USER
mtdata ingest mafka2kafka query --resource queues   --project data-dev
mtdata ingest mafka2kafka query --resource mafka-topic --topic mafka2kafka.test

# 2. 创建草稿并立即启动
mtdata ingest mafka2kafka draft --project data-dev \
  --mafka-topic mafka2kafka.test --kafka-topic app.cli.test.lzt \
  --owners zhangsan --suffix v2 --start

# 3. 查询任务状态 / 列表
mtdata ingest mafka2kafka detail --job-id 12345
mtdata ingest mafka2kafka list   --owners zhangsan --status running,starting

# 4. 启停任务
mtdata ingest mafka2kafka stop  --job-id 12345
mtdata ingest mafka2kafka start --job-id 12345
```

> `save` 仅修改 `owners` / `description`，**不会触发重启**，也无法修改运行配置；其他改动需 `stop` → 重新 `draft`。

---

## H：实时接入 Topic 查询（rt-topic 子命令）

> 仅用于查询 RT 接入产生的 Kafka topic 信息，是路径 C 的辅助命令。

```bash
mtdata ingest rt-topic [其他参数...]
```

参数完整透传 `dsx ingest rt-topic`，以 `mtdata ingest rt-topic --help` 为准。

---

## I：离线同步任务查询（task 子命令）

> 查询已提交的 MySQL2Hive 离线接入任务（与运维操作的 `--task` 名一致）。

```bash
mtdata ingest task search   [-q <关键词>] [--owner <mis>] [--page-size 20]   # 按关键词/负责人搜索
mtdata ingest task show     <taskName>                                       # 查看任务详情
```

参数完整透传 `dsx ingest task`，以 `mtdata ingest task --help` 为准。

---

## 结果规范

- 工作流提交成功后，构造进度页链接：`https://data.sankuai.com/exporter#/mysql/hive?workflowId={id}`
- 工作流状态：`NEW / PROCESSING / SUCCESS / FAILED / CANCELLED`
- 运维操作提交后，通过 `mtdata ingest workflow show <id>` 跟踪进度
- **APPROVE 阶段**等待审批时，`workflowId` 即为万象工单号，可用 `mtdata approval ticket show <workflowId>` 查审批节点/驳回原因；审批人通过后 DEPLOY 自动执行
- Mafka2Kafka 任务详情页：`https://data.sankuai.com/exporter#/mafka2kafka/detail?jobId={jobId}`

---

## 文件上传至 Hive 表的人工操作提醒

`mtdata` 也提供 `file` 命令组用于本地 CSV/TXT 上传入仓（详见 `FILE_COMMANDS.md`）。**当前流程包含两步人工操作**，命令无法跳过：

1. **建表前**：部分项目组在数据平台界面需补字段注释，命令提交后会卡在审批；先按返回的 URL 在浏览器补全。
2. **建表后**：必须在浏览器完成敏感数据标注（敏感字段不标记，表数据不会正式入库）。

完整接入对话式工作流（含审批等待、染色透传 `LX_*` / `X_SKILL_*` 上报）见 `data-integration` skill。
