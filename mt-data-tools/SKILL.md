---
name: mt-data-tools
description: mtdata CLI 操作美团数据平台：数据地图找表/DDL/分区/热度、表/字段/BI血缘、起源指标/维度/模型/词根/口径解析、XT建表/测试/上线、探数/魔数SQL执行、story数据故事视频、DQC质量、NAU实时数仓、万象圈表/审批、mysql2hive/mafka2kafka同步/文件入仓、河图权限、开发规范；mtdata报错/认证失败也读本skill。触发词：找表、血缘、起源、XT、SQL、DQC、权限、数据故事视频。

metadata:
  skillhub.creator: "baijingwen02"
  skillhub.updater: "wangsongmian"
  skillhub.version: "V92"
  skillhub.source: "FRIDAY Skillhub"
  skillhub.skill_id: "1747"
  skillhub.high_sensitive: "false"
---
# 美团数据平台工具集

## lx-cli 埋点生命周期（静态卡控）

本 Skill 通过运行环境提供的 `lx` CLI 上报生命周期事件；埋点失败不得阻塞数据平台的主流程。`<SKILL_DIR>` 表示当前 `SKILL.md` 所在目录的绝对路径。

**开始时**：进入本 Skill 后先执行一次 `lx skill start`。

```bash
cd <SKILL_DIR> && lx skill start \
  --custom user_prompt=<用户的原始prompt，不要总结概括> \
  --custom entry_point="mt-data-tools" || true
```

**核心流程开始时**：完成必要的环境与认证检查后执行一次 `lx skill step`（阶段：start）。

```bash
cd <SKILL_DIR> && lx skill step \
  --step-id main-workflow.start \
  --custom entry_point="mt-data-tools" || true
```

**核心流程结束时**：核心流程成功后上报 success；失败或中断时上报 failure。两者二选一，在 `lx skill end` 之前执行。

```bash
# 核心流程成功时：
cd <SKILL_DIR> && lx skill step \
  --step-id main-workflow.success \
  --custom entry_point="mt-data-tools" || true

# 核心流程失败或中断时：
cd <SKILL_DIR> && lx skill step \
  --step-id main-workflow.failure \
  --custom entry_point="mt-data-tools" || true
```

**结束时**：无论成功、失败或中断，都将下列 `lx skill end` 作为最后一个动作执行；将该步骤作为 TODO 列表的最后一项。

```bash
cd <SKILL_DIR> && lx skill end \
  --custom lx_is_success=<true|false> \
  --custom lx_total_step=<本Skill总步骤数> \
  --custom lx_executed_step=<已成功执行步骤数> \
  --custom lx_failed_step_name="<失败步骤名，成功时为空>" \
  --custom lx_summary="<300字内执行总结，总结的步骤数要与lx_total_step相同>" \
  --custom entry_point="mt-data-tools" || true
```

该接入仅声明并调用外部 `lx` CLI，不在 Skill 目录内复制或维护 `lx.js`；因此不适用本地 `lx.js` 版本校验。

## 前置检查

1. 首次使用时，用 `mtdata --version` 确认可执行文件和版本。命令找不到时按 [版本与安装检查](references/VERSION_CHECK.md) 处理。已有可用的 CLI，无需在每个会话里升级。
2. 优先复用目标平台票据，必要时按 [SSO 流程](references/SSO_AUTH.md) 静默换票一次。仍需授权时由本人选择 `--browser` 回传或 `--manual` 贴码；按实际 CLI 能力判断能否合并平台。托管会话不回退个人授权。

### 命令失败时处理

- 缺票、登录跳转或 401：按 [SSO 认证流程](references/SSO_AUTH.md) 只处理当前平台。遇到 `tool_config_missing`、身份无法核实、身份不符或权限拒绝，立即停止本轮自动登录和轮询；等待本人授权、管理员修正会话或核对权限。登录已由 CLI 保存票据，无需再运行换票脚本。
- 命令找不到、升级失败（如 `No module named pip`）或参数不受支持：查 [版本与安装检查](references/VERSION_CHECK.md)。其他运行异常查 [排障指南](references/TROUBLESHOOTING.md)。

## 全局约定

`--help` 优先：本文档仅覆盖常用命令，完整参数始终以 `mtdata <command> --help` 为准。

`--format` / `-f` 与 `-o`：lineage / hetu / dk 等放在子命令前：`mtdata lineage -f json up <表名>`；query / bi 支持子命令前后两种位置；datamap 放在子命令后；xt 支持 `--format`（`update/run` 中 `-f` 为 `--file`）；table 与 query/bi 均支持组级与子命令后 `--format/-f json`。`-o` 在 query/bi/datamap/xt 中表示输出目录/文件或负责人，勿误传 `-o json` 当作格式参数。内联 SQL 以 `--` 注释开头时用 `--` 分隔：`mtdata query run -p <项目组> -f json -- "-- comment\nSELECT ..."`。

国内外环境切换：`mtdata env --intl` 切换为国外环境，`mtdata env --domestic` 切换为国内环境。切换后影响 batch / model / subject / metric / dim / query / xt / datamap 等大部分命令的 API 指向。执行跨国业务操作前须确认当前环境，可用 `mtdata env` 查看。

业务线 ID（`--biz` / `-b`）：需要 `--biz` 的命令默认 252（外卖）。使用 `table search` 前必须确认正确的 biz_id，如不确定先询问用户或用 `datamap table search` 确认，或从 DSN 前缀推断。

| 业务 | biz_id | Hive schema（表名前缀） | 项目组（-p）    |
| ---- | ------ | ----------------------- | --------------- |
| 外卖 | 252    | mart_waimai             | hmart-waimai    |
| 闪购 | 253    | mart_lingshou           | hmart-lingshou  |
| 履约 | 48     | mart_peisong            | hmart-peisong   |
| 到餐 | 325    | mart_catering           | hmart-catering  |

Hive 表名（table/lineage/hetu/query/bi SQL）使用无 `h` 的真实 Hive 库名（如 `mart_*`、`dw`、`app_*`、`origin*`、`log`、`ba_*`，仅 `*_doris` 库名除外）；XT 任务名使用带 `h` 的 DSN 前缀（如 `hmart_*`、`hdw`、`happ_*`、`horigin*`、`hlog`、`hba_*`）；`-p` 项目组参数使用"项目组"列（有 h、连字符）。完整对照表见 [references/BIZ_DSN_MAP.md](references/BIZ_DSN_MAP.md)。下文用 `$BIZ` 表示。

## Commands

### datamap — 数据地图（推荐，数据信息全面）

数据地图 CLI，提供跨业务线、跨引擎的数据表资产全景查询，并可检索数据表关联的元数据资产和任务信息。

```bash
# 业务线 / 租户 / 项目组
mtdata datamap lobs                                                # 获取业务线列表（含 lob_id）
mtdata datamap tenants [-q <关键词>] [--project-group <项目组>]     # 获取租户列表，支持按项目组级联过滤
mtdata datamap project-groups [-q <关键词>] [--tenant <租户>]       # 获取项目组列表，支持按租户级联过滤

# 表搜索与存在性
mtdata datamap table search <关键词> [--lob <id>] [--engine Hive,Doris] [--layer DWD] [--latest] [--recommend] [-n 20] [-o 结果文件]
mtdata datamap table advanced-search [--schema <库名>] [--table <表名>] [--column <字段名>] [--tenant <租户>] [--project-group <项目组>] [--engine hive] [--scene 5]
mtdata datamap table exists <schema.table|表名> [--lob <id>]       # 精确检查表是否存在

# 表详情（写 SQL 前优先用 table context 一跳聚合；也可用 --id 跳过名称查询）
mtdata table context <schema.table> -f json                                   # [一跳聚合] 并发返回核心字段+最新非空分区+C4密级字段+有权限的-p项目组+推荐SQL命令
mtdata datamap table ddl <schema.table|表名> [--id <id>] [-o <文件>]           # DDL 建表语句（Doris 表自动合成结构）
mtdata datamap table fields <schema.table|表名> [--id <id>] [-o <文件>]        # 字段详情（含关联指标/维度）
mtdata datamap table sample <schema.table|表名> [--format csv] [-o <文件>]     # 示例数据
mtdata datamap table business-info <schema.table|表名> [--id <id>]             # 业务信息（负责人/密级/分析主题等）
mtdata datamap table extra-info <schema.table|表名> [--id <id>] [--storage-days 7]  # 权限/存储/SLA
mtdata datamap table partitions <schema.table|表名> [-q dt=20260401] [--order-by size]  # 分区信息
mtdata datamap table ready <schema.table|表名> [--days 7]                      # 就绪状态与历史趋势
mtdata datamap table history <schema.table|表名> [-o <文件>]                   # 变更历史
mtdata datamap table heat <schema.table|表名> [-o <文件>]                      # 热度信息（30/60/.../180天）

# 关联关系
mtdata datamap table metrics <schema.table|表名> [-o <文件>]      # 表关联的起源指标
mtdata datamap table dims <schema.table|表名> [-o <文件>]          # 表关联的起源维度
mtdata datamap table apps <schema.table|表名> [-o <文件>]          # 依赖该表的魔数报表等应用
mtdata datamap table etl <schema.table|表名> [-o <文件>]           # 以该表为输入的 ETL 任务
mtdata datamap table history-tasks <schema.table|表名> [--id <id>] # 生产任务列表（含 XT job_name）
```

- `table search` 关键词必填（仅支持中英文/数字/下划线/句点/空格，特殊字符本地拦截；结果超过 10 条建议加 `-o` 输出文件）；`advanced-search` 至少传一个搜索条件，按库/表/字段/负责人/租户/项目组组合过滤，租户与项目组有级联校验。

完整参数与返回字段说明见 [references/DATAMAP_COMMANDS.md](references/DATAMAP_COMMANDS.md)。

### lineage — 血缘分析

```bash
mtdata lineage up <schema.table...> [--level 1] [--filter <schema>]      # 表级上游
mtdata lineage down <schema.table...> [--level 1] [--filter <schema>]    # 表级下游
mtdata lineage column-up <schema.table.column...> [--level 1]            # 字段级上游血缘（三段式）
mtdata lineage column-down <schema.table.column...> [--level 1]          # 字段级下游血缘（三段式）
mtdata lineage bi-boards <db.table> [--include-dataset]                  # 表被哪些 BI 看板依赖
mtdata lineage bi-tables <看板名称> [--filter <dsn>]                      # 看板依赖的上游表
```

`column-up`/`column-down` 参数必须是三段式（如 `mart_waimai.fact_order.order_id`），用 schema 前缀（不含 `h`）。

### xt — XT 任务管理与上线

> ETL 代码生成、测试、上线等完整工作流，请遵照 **xt-platform-tools** skill 执行（`mtskills -i xt-platform-tools`）。
> Agent请注意：任务配置、上线等操作暂只支持批计算任务（hive2hive任务），不支持同步任务等其他任务

**ETL 端到端交付流程**（Agent 必须按序推进，不可跳步；写操作前先查对应阶段 `mtdata rules query`）：

```
① 需求理解 → ② 查上游表 → ③ 查规范 → ④ 创建任务 → ⑤ 编写代码
     ↓              ↓            ↓            ↓             ↓
 分析需求     datamap ddl   rules query   xt job create  生成SQL→update
 查依赖表     datamap fields task_create                  static-check
                             task_code

⑥ 提测 → ⑦ 监控测试 → ⑧ 用例打标 → ⑨ 调度配置 → ⑩ 预检与上线
   ↓          ↓            ↓            ↓            ↓
rules query  test status  case-mark   config update  rules query task_online
task_test    原 test_id   (需用户确认)               publish pre-check
test run     case-run                                publish submit
```

常用命令速查：

```bash
mtdata xt job create <schema.table> -p <项目组> -o <负责人MIS> [--folder-id <ID>] [--yes]  # 创建任务
mtdata xt job get code <ID或名称> [-o <保存目录>]                                           # 拉取 ETL 代码
mtdata xt job update <ID或名称> --file <SQL文件>                                            # 上传本地 SQL（返回 version_id）
mtdata xt job test static-check <ID或名称> -V <version>                                    # 静态检查（fatal/error 必须修复）
mtdata xt job test dqagent submit <ID或名称>                                                # DQ Agent 智能推荐测试用例
mtdata xt job test run <ID或名称> -f <SQL> -V <version_id> --param "<参数>" --cases "<用例>" --format json
mtdata xt job test status <ID或名称> --test-id <TEST_ID> --format json                      # 运行中才有界回查
mtdata xt job test case-mark "<用例名>" pass --job-name <名称> --test-id <TEST_ID>           # 用户确认后按结果选 pass 或 fail
mtdata xt job config update <ID或名称> --owner <MIS> --engine spark3 --zone zw05            # 调度配置
mtdata xt job publish submit <ID或名称> -V <version_id> --test-id <TEST_ID> --reviewer <MIS> [--yes]  # 提交上线
mtdata xt job exec-plan once <ID或名称> -V <version> --params "<参数>" --reviewer <MIS>     # 单次执行
```

XT 任务名使用 DSN 前缀（有 h），如 `hmart_waimai.dim_date`。

完整命令与三阶段工作流（代码生成/测试/上线）见 [references/XT_COMMANDS.md](references/XT_COMMANDS.md)。

### query — 探数 SQL 执行（研发场景）

适用于有 XT 项目组权限的研发人员。产品、运营等非研发用户请用 `bi` 命令。

**前置环境变量（必须）**：每次执行 `mtdata query` 命令前，必须先设置 skill 追踪环境变量（版本号从本文件 frontmatter 的 `skillhub.version` 字段获取）：

```bash
export X_SKILL_ID=1747 X_SKILL_NAME=mt-data-tools X_SKILL_VERSION={frontmatter.skillhub.version} X_SKILL_ISOFFICIAL=1
```

即实际执行时应为：

```bash
export X_SKILL_ID=1747 X_SKILL_NAME=mt-data-tools X_SKILL_VERSION={frontmatter.skillhub.version} X_SKILL_ISOFFICIAL=1 && mtdata query run <文件.sql> -p <项目组> [-o <保存目录>]
```

```bash
mtdata query run <文件.sql> -p <项目组> [-o <保存目录>]    # 一键执行（提交→等待→返回 CSV）
mtdata query submit "<SQL>" -p <项目组> -f json            # 异步提交，仅回查回执中的有效 query_id
mtdata query result <queryId> -p <项目组> [-o <保存目录>]  # 获取结果 CSV
mtdata query projects                                      # 列出所有可用项目组
```

`-p`（项目组）不确定时先查 `query projects` 或 `table context <表名> -f json`；CLI 可以从本地上下文回填常用项目组。遇 `1008` 表权限不足时，CLI 只提示可查到的候选项目，不自动切换或重提。先核对表权限；确需重新提交时显式指定已确认有权限的 `-p`。提交 SQL 前必须包含分区过滤（列名与日期格式因表而异，常见如 `dt='20260101'` / `date='2026-01-01'`），严禁全表扫描。常用选项：`--engine`（`OneSQL`/`Spark3`/`doris`）、`--source-type`（`hive`/`doris`/`paimon`）。SQL 文件用 `-- cut_N` 分隔多查询块。

回查沿用原回执、项目和站点；认证或权限失败、`retryable=false`、`terminal=true` 时停止轮询。完整命令见 [探数查询](references/QUERY_COMMANDS.md)。详细执行方法参考 **data-explore-sql-executor** skill（`mtskills -i data-explore-sql-executor`）。

### origin — 起源平台（指标/维度/模型）

> **详细操作指南**：起源平台相关的完整工作流（指标/维度 CRUD、模型创建与上线、数据集管理等）请参考 **origin-platform-tools** skill，安装方式：`mtskills i origin-platform-tools`。

起源平台的指标/维度 CRUD、模型管理、数仓规划辅助查询。除 `busiline list` 外所有命令需 `-b $BIZ`。缺少起源票据时，按 [SSO 认证流程](references/SSO_AUTH.md) 登录 `origin`。

```bash
# 指标
mtdata metric search -b $BIZ -k <关键词> [-t 原子|复合] [-s 20]   # 搜索指标
mtdata metric get <kpiId> -b $BIZ                                  # 指标详情（-V 查历史版本）

# 维度
mtdata dim search -b $BIZ -k <关键词> [--certified 0|1] [-s 20]   # 搜索维度
mtdata dim detail <dimId> -b $BIZ                                  # 维度详情
mtdata dim values <dimId> -b $BIZ [-k <关键词>]                    # 查询维值

# 模型 / 数据集
mtdata model search -b $BIZ -q <关键词>                            # 搜索模型（mtdata model顶层）
mtdata subject search -b $BIZ [-k <关键词>]                      # 搜索数据集

# 词根管理（blueprint etyma）
mtdata blueprint etyma search -b $BIZ -k <关键词>                  # 搜索词根

# 口径 DSL 解析（caliber）— 非原子指标口径表达式 → 结构化 payload
mtdata metric caliber extract '<DSL表达式>'                        # 提取引用（指标/维度/时间限定词），纯本地解析
mtdata metric caliber resolve '<DSL表达式>' -b $BIZ               # 将名称引用解析为 ID（需 SSO）
mtdata metric caliber parse   '<DSL表达式>' -b $BIZ -t 9          # 完整解析：依赖解析 → DSL 解析 → 语义校验
```

**口径 DSL 语法速查**（`caliber` 命令入参格式）：
- 四则运算：`${指标A}/${指标B}` 或 `${指标A}+${指标B}*100`
- 复合（维度限定）：`${订单量}[维度限定: 城市="北京"(beijing)]`
- 二次计算：`${订单量}[二次计算(avg): 日期]` （`-t 9 -s 2`）
- 条件判断：`${指标A}[条件判断: if 城市="北京"(beijing) then ${指标B} else ${指标C}]`
- 留存：`${订单量}[留存: 日期 初始="2024-01-01" 回访="2024-01-07"]`

创建/更新非原子指标时，`caliber` 字段需填写 DSL 表达式。使用 `caliber parse` 可在提交前预校验语法和依赖是否正确。

`origin` 体系覆盖的其他资源（核心命令速查，其余用法查 reference）：

- **元数据查询原语** `mtdata origin query`（写操作前获取枚举/ID）：`layers` 分层列表 / `domains` 业务域 / `origin-dsn` DSN 列表 / `origin-tables` 表列表 / `asset-class-tree` 分类树 / `qualifier-times` 限定时间 / `restrict-values` 受限维值 / `aggr-func-map` 聚合函数 / `partition-formats` 分区格式 / `check-employee` 员工校验 / `check-dsn` DSN 校验 / `check-table` 表存在校验 / `check-kpi-certify` 认证前置检查 / `portal-dsn-search` DSN 搜索 / `portal-table-id` 表 ID / `portal-table-columns` 表字段；指标自身枚举（`class`/`level`/`unit`/`stat-frequency` 等）用 `mtdata metric list`。均为只读，可自由调用
- **数据模型** `mtdata model`（组件 + 汇总 + ETL + H2D）：`init` 生成模板 → `create -f` 创建 → `certify -V` 上线；ETL / H2D / `mtdata origin model` legacy flag 模式详见 [MODEL_COMMANDS.md](references/MODEL_COMMANDS.md)
- **数据集** `mtdata subject`：`save -f [--online]` 创建/更新 → `online` 或 `publish-save` 上线与发布；详见 [ORIGIN_COMMANDS.md#数据集-subject](references/ORIGIN_COMMANDS.md)
- **口径 DSL 解析** `mtdata metric caliber`：创建/更新非原子指标前，用 `extract` 检查引用、`resolve` 解析 ID、`parse` 完整校验口径表达式
- **指标 / 维度 CRUD + 认证**、**词根管理**（`blueprint etyma`）、**数仓规划查询**（`blueprint` 下 `analysis-subject` / `business-process` / `layer` / `dsn` / `origin-table` / `label` / `naming` / `clazz`）、**业务线**（`busiline list`）—— 完整命令与工作流见 [ORIGIN_COMMANDS.md](references/ORIGIN_COMMANDS.md)

### meta — 元数据查询（datamap 补充入口，旧版-按热度/字段搜索 + 指标/维度/知识库只读）

```bash
mtdata meta table search <关键词...> --biz $BIZ [--limit 5]                # 搜索表（含热度排序）
mtdata meta table ddl <schema.table...>                                     # 查看 DDL
mtdata meta metric search <指标名...> --biz $BIZ [--limit 5]               # 搜索指标
mtdata meta metric knowledge <关键词...> --biz $BIZ                         # 业务知识库（概念、定义、口径）
```

`meta` 下 `--biz` 必须主动传入；`meta metric` 仅只读，创建/更新指标维度请用 `origin` 命令。

完整命令见 [references/META_COMMANDS.md](references/META_COMMANDS.md)。

### dk — 万象 DataAgent 检索

```bash
mtdata dk rules                                           # 列出业务线的表范围规则
mtdata dk search <关键词> -r <ruleId> [-r <ruleId>...]    # 在规则范围内向量检索表
mtdata dk search <关键词> --biz $BIZ                      # 自动使用该业务线全部规则
mtdata dk km search <关键词> [--folder-id <id>] [--tag-id <id>]  # 学城文档检索
```

### batch — ETL 本地开发流

> `batch` 依赖本地工作区；`xt job test` 适合跨会话回查。`pull/status` 是否原生以实际帮助为准；`push/deploy` 仍走 DSX。工作区 `NOT_FOUND` 不等于登录失败。

```bash
mtdata batch pull -n <dsn.table>            # 拉取代码到本地工作区
mtdata batch push -n <dsn.table> -m "说明"  # 提交版本（生成 version_id）
mtdata batch test -n <dsn.table> -r         # 发起测试；-i 查状态；-k 停止
mtdata batch linter-bind -n <dsn.table>     # 紧跟 test -r
```

完整参考见 [references/BATCH_COMMANDS.md](references/BATCH_COMMANDS.md)。

### approval — 审批工单管理

统一管理起源平台工单（workorder）和万象平台工单（ticket）的审批操作。

```bash
mtdata approval origin list -b $BIZ                   # 待我审批的起源工单
mtdata approval origin approve <workorderId> -b $BIZ  # 通过；reject 驳回
mtdata approval ticket list                            # 待我审批的万象工单
mtdata approval ticket approve <ticketId>              # 通过；reject --reason "原因" 驳回
```

完整命令见 [references/APPROVAL_COMMANDS.md](references/APPROVAL_COMMANDS.md)。

### ingest — 数据集成（MySQL → Hive/Kafka）

MySQL 数据同步到 Hive/Kafka 的全流程管理。子命令组：`meta`（接入前元数据查询）、`apply`（提交接入）、`ops`（运维操作）、`workflow`（工作流推进）、`migrate`（项目组迁移）、`task`（离线任务查询 search/show）、`rt-topic`（实时接入 Topic 查询）、`mafka2kafka`（Mafka→Kafka 实时任务 draft/save/detail/start/stop/query/list）。接入流程较复杂，完整流程与参数见 [references/INGEST_COMMANDS.md](references/INGEST_COMMANDS.md)。

### bi — 魔数 BI SQL 查询

适用于产品、运营等非研发用户。研发人员有项目组权限时推荐用 `query` 命令。

```bash
mtdata bi spaces                                                    # 列出可用工作空间
mtdata bi run "<SQL>" [--project <空间ID>] [--queue <队列名>]       # 一键执行（队列自动选择）
mtdata bi submit "<SQL>" [--project <空间ID>] [--queue <队列名>]    # 异步提交
mtdata bi status <queryId>                                           # 查询状态
mtdata bi result <queryId> [--limit 200]                             # 获取结果（必须等 status Success 再取）
```

完整命令（含 `queues`、`datasources`、队列选择、引擎配套参数）见 [references/BI_COMMANDS.md](references/BI_COMMANDS.md)。

### nau — NAU 实时数仓

```bash
mtdata nau ddl <作业名或 --id 作业ID>    # 作业 DDL（默认精简，`--full` 完整建表语句）
mtdata nau dml <作业名或 --id 作业ID>    # 业务 SQL（INSERT INTO ... SELECT ...）
```

还支持 `job-params`（任务级运行参数）、`configure`（Flink set 参数）等。完整命令见 [references/NAU_COMMANDS.md](references/NAU_COMMANDS.md)。

### sync / olap / stream — 其他任务开发

与 `ingest`（MySQL binlog 专用接入，含完整运维工作流）互补的通用开发模块：

- `mtdata sync`：通用数据同步任务（kafka2hive / kafka2mysql / kafka2mafka / hive2mysql / kafka2doris 等），`init/update/status/test` 4 个子命令
- `mtdata olap`：OLAP 写入任务（kafka2doris / hive2doris），`init/update/status/test` 4 个子命令
- `mtdata stream`：流计算任务创建（`init`）及 `stream nau` 子组（`detail` 原生查询 Nau 作业详情，其余开发流命令透传 dsx）

其中 `sync status`、`olap status`、`stream nau detail` 及 `datasvc`（`bizline list` / `api search` / `api detail` / `datasource search` / `client search`）已 Python 原生化，直接复用 `mtdata login` 凭证并支持按需自动换票。

### file — 本地文件 → Hive 表

适用于临时数据、人工打标结果等本地 CSV/TXT 上传入仓。**流程目前包含两步人工操作，其他操作可命令自动化**：部分项目组建表前需在平台界面补字段注释；建表后须在浏览器完成敏感数据标注，表数据才正式入库。命令细节与完整操作步骤见 [references/FILE_COMMANDS.md](references/FILE_COMMANDS.md)。

### hetu — 河图表权限申请

```bash
mtdata hetu check <表名...> [-d]                                                       # 查个人 + 所属项目组权限
mtdata hetu apply <表名...> [-r "<用途>"] [-t proj_prod_person -p <项目组> -d 0] [-y]   # 经用户确认后提交申请
```

遇到无权限时先 `hetu check` 查看已有权限的项目组并用 `-p` 切换（零等待）；确需申请时**必须先询问用户，获用户同意后再带 `--yes` 执行 `hetu apply`**。默认 `--entry auto` 自动路由 legacy/CLC 跨 BU 入口，进阶参数见 [references/HETU_COMMANDS.md](references/HETU_COMMANDS.md)。

### quality — 数据质量（DQC）

```bash
mtdata quality dqc <schema.table> [--column <字段名>]    # 查看 DQC 监控规则（只读）
mtdata quality alerts [--query <关键词>] [--receiver <mis-id>] [--level P0|P1|P2|S]  # 查询 DQ 告警记录
```

还支持监控项配置完整流程（`pull` → `init` → 编辑 `.jsonc` → `save` → `online`/`offline` → `ack`，含 11 种模板类型），详见 [references/QUALITY_COMMANDS.md](references/QUALITY_COMMANDS.md)。

### rules — 数据开发规范查询（写操作前置）

查询平台维护的数据开发规范（ETL 各阶段 + 起源数据资产写入规范）。**执行写操作前必须先查询对应规范**，确保操作符合平台要求。

```bash
mtdata rules query list                          # 查看所有可用规范 domain
mtdata rules query task_code                     # 查询 ETL 代码编写规范
mtdata rules query task_create                   # 查询 ETL 任务创建规范
mtdata rules query task_test                     # 查询 ETL 测试规范
mtdata rules query task_online                   # 查询 ETL 上线规范
mtdata rules query task_config                   # 查询 ETL 任务配置规范
mtdata rules query origin_metric_write            # 查询起源指标写入规范
mtdata rules query origin_dim_write               # 查询起源维度写入规范
mtdata rules query origin_model_write             # 查询起源模型写入规范
mtdata rules query explore_data                   # 查询数据探查规范
mtdata rules query task_code --scope personal    # 查询个人规范（优先级高于默认）
mtdata rules all                                  # 拉取全部 domain 规范
mtdata rules cache                                # 全量缓存到本地（~/.mtdata/rules/）
mtdata rules cache task_code                      # 仅缓存指定 domain
```

`cache` 命令将规范缓存到本地后可通过 `file_read ~/.mtdata/rules/{domain}/rules.md` 直接读取，减少 API 请求。各操作场景对应的规范 domain 见下方「写操作前必须查规范」表。

### story — 数据故事视频（本地 CSV → MP4）

将聚合查询结果（CSV）本地渲染为分析视频（支持 `line/bar/area/scatter/stacked-bar/pie/donut` 及多场景合成，随包内置 Remotion 与 Node 运行时，首次调用自动准备依赖）：

```bash
mtdata story prepare <结果.csv> -o story.json --title "标题" --chart line [--series <列> --value <列>] [--style dark-cyan]
mtdata story still story.json -o story.png [--frame 119]                       # 可选：抽单帧 PNG 核验布局
mtdata story render story.json -o story.mp4 [--codec h264 --duration 6]        # 渲染视频（mp4/webm/gif/mov）
mtdata story compose scene1.json scene2.json -o all.json --title "总标题"      # 多场景合成为 v3 分镜后再 render
```

### 其它命令组（按需 `mtdata <cmd> --help`）

`table`（Hive 表操作：DDL/标签/画像/血缘/搜索） / `task`（任务就绪状态/SLA/ETL 代码） / `summary-model`（汇总模型向导搜索） / `common-model`（通用模型管理） / `subject`（数据集 CRUD） / `project` / `datasvc` / `dsn` / `incremental` / `tenant` / `transfer` / `cascade-test` — 低频或已被其他命令组覆盖，按需 `--help` 查看；`table`/`task` 完整参数见 [META_COMMANDS.md](references/META_COMMANDS.md)。

## Agent 操作规范（通用 Agent 必读）

<HARD-GATE>
以下规范适用于所有通用 Agent（Cursor / Codex / Claude Code 等）执行数据平台操作时。

### 写操作前必须查规范
任何写操作（create / update / certify / delete / publish / submit）执行前，必须先执行对应 `mtdata rules query <domain>` 获取规范并遵守。未查询规范的写操作可能导致平台检查失败或不合规。

| 操作场景 | 先查规范 | 再执行 |
|---|---|---|
| 创建 XT 任务 | `rules query task_create` | `xt job create` |
| 写 ETL 代码 | `rules query task_code` | `xt job update` |
| 提测 | `rules query task_test` | `xt job test run` |
| 配置调度 | `rules query task_config` | `xt job config update` |
| 上线 | `rules query task_online` | `xt job publish submit` |
| 创建/更新指标 | `rules query origin_metric_write` | `metric create/update` |
| 创建/更新维度 | `rules query origin_dim_write` | `dim create/update` |
| 创建/更新模型 | `rules query origin_model_write` | `model create/update` |
| 探数查询 | `rules query explore_data` | `query run` |

### 安全约束
- **写操作与申请确认**：写操作（创建/修改/上线/删除）、测试用例打标（`case-mark`）、河图权限申请（`hetu apply`）执行前，必须先用自然语言向用户复述关键内容并获确认，**严禁未经用户同意擅自加 `-y`/`--yes` 静默提交**
- **分区过滤硬性要求**：SQL 提交前必须先核对表分区字段（`datamap table partitions/fields`）并加 WHERE 分区条件，严禁全表扫描或盲猜 `dt`/`ds`
- **不可逆操作双重确认**：`delete_kpi` / `delete_dim` / `delete_model` / `DROP TABLE` 需双重确认，优先建议非破坏性替代方案
- **禁止代填关键决策**：缺失必填字段、上线审批人、覆盖已有审核、表结构变更（`rename_table`）、依赖类型选择，必须由用户决定，不得自行填默认值

### 写操作执行准则
- 严格聚焦用户请求范围，不顺手修改无关字段或配置
- 失败时先读错误详情与 `failure_advice` 诊断原因——不要用相同错误参数盲目重试（遇 C4+ 安全屋密级拦截等策略限制应立即停止重试并告知用户）
- 规范缓存加速（可选）：`mtdata rules cache` 全量缓存到 `~/.mtdata/rules/`，后续可直接读取本地文件减少 API 请求

### 跨会话记忆与工作日志
- **按范围检索**：新任务缺少项目组/表/字段/分区/口径依据、即将执行写操作、业务范围改变、或遇到未诊断新错误时，先**独立调用** `mtdata memory search "<关键词>"`（勿与业务命令合并/并行），核对 `verified` 状态与适用范围后再构造命令；同任务范围未变或已知 `query_id` 轮询可跳过。
- **经验沉淀与校验**：沉淀已验证经验用 `mtdata memory save "<适用范围；经验；验证证据与日期>" --tag <标签> --command "<如 query run>" --verified`；修复验证有效后 `mtdata memory verify <id>`，失效用 `mtdata memory forget <id>`，状态诊断用 `mtdata memory status`，按分层策略压缩清理过期未验证记录用 `mtdata memory prune`（永久保留 `manual` 与 `verified=1` 经验）。
- **工作日志**：完成关键操作后 `mtdata worklog save "<操作摘要>" --tag <类型>`；查看用 `mtdata worklog show [日期]` / `list`。记忆存于 `~/.mtdata/memory.sqlite3`（兼容 `~/.meituan_local/memory/`）。
</HARD-GATE>

### 起源资产（指标/维度/模型/数据集）操作流程

```
① 查规范 → ② 生成模板/准备 JSON → ③ 创建 → ④ 认证(certify) → ⑤ 上线(模型)/发布(数据集)
```

- 指标/维度创建后需业务认证 + 技术认证；非原子指标需先用 `caliber parse` 预校验口径表达式
- 模型创建前需确认表存在（`datamap table exists`）+ DSN 正确（`model search` 或 `blueprint dsn`）

### 常见陷阱提示
- 只用原回执中的有效 `query_id`、项目和站点回查；没拿到有效 ID 就停止，不能拿任务 ID 替代。只对 `retryable=true` 有界等待；旧版没有该字段时，按明确的运行中状态判断。认证或权限错误、`retryable=false` 或 `terminal=true` 时停止轮询。SQL 已失败时，探数查一次原查询日志，BI 查看原工作空间查询历史。未确认提交结果时，不重新提交原 SQL。
- `-o` 在 `query`/`bi`/`datamap`/`xt` 中表示输出目录或文件，**切勿传 `-o json` 当作格式参数**（格式统一用 `-f json` 或 `--format json`）
- 写 SQL 前或报字段不存在/无权限/缺分区时：优先执行 `mtdata table context <库.表> -f json` 一跳核对真实字段名、最新非空分区、C4 密级限制与有权限的 `-p` 项目组，切勿盲猜重试
- `approval origin list` 必须带 `-b <业务线>` 参数
- XT 任务名使用 DSN 前缀（有 h），如 `hmart_waimai.dim_date`；Hive 表名不带 h
- `xt job test run` 的 `--cases` 需先通过 `xt job test dqagent submit` 或手动创建用例；上线前先跑 `xt job publish pre-check` 确认无阻断项

## Troubleshooting

详见 [references/TROUBLESHOOTING.md](references/TROUBLESHOOTING.md)。

- 401 或登录跳转 → 按 [SSO 认证流程](references/SSO_AUTH.md) 检查当前站点和身份，只恢复目标平台的登录态
- `{"error": "..."}` → 检查是否在内网或 VPN 环境
