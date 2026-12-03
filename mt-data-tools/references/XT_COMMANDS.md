# mtdata xt — XT 平台命令参考与核心工作流

> 覆盖 ETL 代码生成 → 测试 → 上线全生命周期。`<name>` = 数字 ID 或任务全名（`hmart_waimai.dwd_xxx_di`）；写操作均返回平台链接。
> **仅支持批量计算任务（hive2hive），不支持同步任务。**
> 详细 SOP（含交互规范、规范模板、用例配置 JSON 字段映射）见 `xt-platform-tools` skill。

测试提交后记录原 `job_id`、`version_id` 和 `test_id`，状态、报告、打标和上线预检都沿用该记录。只对仍在运行的测试有界回查；遇缺 MOA、身份未核实或权限拒绝时停止，按 [SSO 认证流程](SSO_AUTH.md) 恢复后继续查原 ID。

## 业务对照（biz_id / Hive schema / 项目组）

| 业务 | biz_id | Hive schema | 项目组（-p） | DSN（任务名前缀） |
|---|---|---|---|---|
| 外卖 | 252 | `mart_waimai` | `hmart-waimai` | `hmart_waimai` |
| 闪购 | 253 | `mart_lingshou` | `hmart-lingshou` | `hmart_lingshou` |
| 履约 | 48  | `mart_peisong` | `hmart-peisong` | `hmart_peisong` |
| 到餐 | 325 | `mart_catering` | `hmart-catering` | `hmart_catering` |

> Hive 表名无 `h` 前缀（`mart_waimai.dim_date`）；XT 任务名 / DSN 有 `h`（`hmart_waimai.dim_date`）；`-p` 用连字符。

---

# 一、核心工作流

## 工作流 A：ETL 代码生成（develop）

**前置**：询问用户输入方式 —— ① 基于 dw-designer 产物（`config.json` + `model_design.json` + `etl_logic.json`）；② 直接给字段信息（缺啥**一次性**问完）。

### A1. 新建模式（mode=new）

```bash
mtdata xt spec list     -p <项目组> --json                  # 1. 查规范模板列表（dt/wk/mon/view）
mtdata xt spec template <模板名> [-o 文件]                   # 2. 拿模板代码（含 {{CREATOR}}/{{DB}}/{{TABLE}}）
mtdata xt spec naming   -p <项目组> --json                   # 3. 拿各数仓分层命名正则
```

以模板为起点替换占位符，结合字段信息生成完整 SQL。仅当未配置 `project_team` 时回退到 `etl-template.sql`。

### A2. 迭代模式（mode=iteration）

```bash
mtdata table ddl <table>                                     # 1. 现有 DDL → .ai/current_ddl.txt
mtdata xt job get code <name> -o projects/<需求>/.ai/        # 2. 拉现有任务代码
```

读 `etl_logic.json` 拿变更字段的原始 SQL；用 `etl-field-lineage-tracker` skill 对每个 `changed_fields` 字段做血缘追溯，结果存到 `.ai/field_structure.json`。

**精确修改红线**：
- ✅ 只替换 `field_structure.json` 中该字段对应的表达式片段
- ✅ 只动 `changed_fields` 列出的字段
- ❌ 禁止整段 SELECT/CTE 删除后重写
- ❌ 禁止修改未列出的字段

### A3. 数据信息禁令（凭记忆 = 翻车）

| 信息 | 必须用 | 不得 |
|---|---|---|
| 字段名/类型/注释 | `mtdata table ddl <name>` | 凭记忆推断 |
| 字段含义 | DDL 中的 `comment` | 凭经验编造 |
| ETL 原始逻辑 | `mtdata xt job get code <name>` | 凭记忆重写 |
| 新建模板 | `mtdata xt spec template` | 自己编模板 |
| 字段血缘 | `mtdata lineage column-up <schema.table.col>`（schema 不带 h） | — |

### A4. SQL 生成关键规则（详见 `coding-standards.md` / `offline-dev-standards.md`）

- **关键字大写**、缩进 4 空格、表/子查询带 `t_xxx` 别名、字段必须 `meta.field` 形式
- **GROUP BY 必须写完整表达式**（Hive/Spark 不认 SELECT 别名）：
  ```sql
  -- ❌ SELECT COALESCE(t.city_id,-1) AS city_id ... GROUP BY city_id
  -- ✅ SELECT COALESCE(t.city_id,-1) AS city_id ... GROUP BY COALESCE(t.city_id,-1)
  ```
- **小表（<50MB）必须显式 `/*+ MAPJOIN(alias) */`**：公司 Spark 引擎对 ORC 表无法自动识别大小
- **所有分区表必须 `WHERE table.dt = '${now.datekey}'`**（主表在 WHERE，维表在 ON），缺失即全表扫描
- **JOIN 等值条件两端类型必须一致**，不一致用 `CAST`（bigint→double 隐式转换会丢精度）
- **DDL 与 DML 同文件**：迭代时新增字段追加到末尾（分区字段之前），禁止插入中间
- **重导分支** `#if $isRELOAD / $isDELTARELOAD / #else` 必须齐全
- **SELECT \*、`= null`、`INSERT INTO` 追加写**全禁用；临时表用 `${tmpdb}.${tmp_prefix}_<描述>_${now.datekey}`，开头结尾各删一次

**产物**：`projects/<需求>/etl/<dsn>.<table>.sql`（含 DDL + INSERT OVERWRITE）

### A5. 编码规范补充（`offline-dev-standards.md`）

- **字段废弃**：线上任务禁止删字段；废弃字段改为置空，注释标注废弃日期/原因/负责人
- **小文件合并**：产出大量小文件时，代码末尾加 `DISTRIBUTE BY dt, id%100`（目标每 128M 一个文件）
- **核心实体 ID**：`user_id` / `order_id` 等必须用 `bigint` 或 `string`，禁用 `int`
- **分层依赖**：严格 `ODS→DWD→DWS→ADS` 方向，禁止低层依赖高层（如 `DWD` 不能引用 `DWS`/`ADS`）
- **代码复用**：同一逻辑多处出现时，用 `WITH ... AS` 或临时表提取，禁止重复写相同逻辑
- **任务描述注释**：文件头加 `##Description##` 块，含表用途/主键说明，修改记录格式：`日期-MIS-变更内容-Wiki链接`
- **DDL 字段对齐**：字段名/类型/注释三列对齐；枚举字段列出所有枚举属性値

---

## 工作流 B：ETL 测试（test）

```bash
# 0. 任务不存在则先建（三步：列文件夹 → 预确认 → --yes 创建）
mtdata xt job exists <name>
mtdata xt job create <name> --project-team <PT> --owner <MIS> [--folder-id <ID>] [--yes]

# 1. 上传 SQL 拿 version_id（无 ETL 文件则问用户用哪个版本，跳过 update）
mtdata xt job update <name> -f <sql>

# 2. 静态检查（fatal/error 必须先修复，warn 可继续；没过禁止提测）
mtdata xt job test static-check <name> -V <version> [-v]

# 3. 盘点用例（优先复用「已就绪」用例，不要无脑新增）
mtdata xt job test case-list <name>
# 3a. 无用例或用例不完善时，智能推荐（可选）
mtdata xt job test dqagent submit <name>

# 4. 提交测试
mtdata xt job test run <name> -f <sql> -V <version> \
  --param "-v --delta 1 --cleanup" --cases "表量级对比,字段统计" --format json

# 5. 监听 / 排障
mtdata xt job test status   <name> -t <test_id> --format json # 仅运行中才有界回查
mtdata xt job test log      <name> -t <test_id>                # 第一层：测试本身没跑通
mtdata xt job test case-log "<case>" --job-name <name> -t <test_id>  # 第二层：测试跑通但某用例失败
mtdata xt job test case-run <case_id> --watch                  # 单独重跑该用例

# 6. 看报告
mtdata xt job test result      <name> -t <test_id> -V <version>    # 完整报告
mtdata xt job test case-status "" --job-name <name> -t <test_id>   # 用例状态概览

# 7. 打标（用户明确确认后；按实际结果，禁止机械全 pass）
mtdata xt job test case-mark "<用例名>" pass --job-name <name> -t <test_id>  # 按结果选 pass 或 fail
```

### 用例类型（`case-add --type`）

| 编号 | 类型 | 适用场景 |
|---|---|---|
| `0` | 自定义 | 内置类型不覆盖时手写 SQL |
| `11` | 表数据预览 | 验证数据是否成功写入 |
| `12` | 表量级对比 | 增量 ETL 数据量预期校验 |
| `13` | 字段统计 | 关键字段均值/最大/最小 |
| `14` | 主键重复 | 主键唯一性 |
| `15` | 表数据差集 | 全量覆盖一致性 |
| `16` | 按主键对比差异 | 精确比对每个字段 |
| `17` | 维度指标 | 分组聚合结果 |
| `18` | 枚举值分布 | 枚举字段取值分布 |
| `19` | 规范用例 | 系统自动生成 |

**配置流程**：`case-modifiable <case_id>` 取候选值 → 按类型构造 JSON → `case-update <case_id> --config <文件>` → `case-info <case_id>` 复核。

> 长 JSON 不要塞命令行，主键/对比表/阈值无法从 SQL 推断时只问用户一个聚焦问题。

### 关键决策点

- **静态检查**：出现 `fatal`/`error` → 先修代码再 `test run`；只有 `warn` → 说明风险后可继续
- **整体测试失败** → `test log` 看根因；测试跑通但**某个用例**失败 → `case-log` + `case-run` 重跑
- **打标**：用户确认后再 `case-mark`；不符合预期打 `fail` 并说明阻塞点，错误打标会让上线 pre-check 误判
- **`test run` 自动先跑 static-check**，不通过直接终止
- **重跑同 `version_id`**：提示已有测试记录时先核对原记录，确认需要重跑再加 `--force`

---

## 工作流 C：ETL 上线（publish）

```bash
# 1. 未提供测试信息时恢复上次记录，停下来让用户确认 version/test_id
mtdata xt job test recover-last <name>

# 2. 验证测试通过：所有用例打标 pass 才能继续；有未 pass 用例先补测打标，禁止跳过
mtdata xt job test result      <name> -t <test_id> -V <version>
mtdata xt job test case-status "" --job-name <name> -t <test_id>

# 3. 调度配置
mtdata xt job config get <name> -o ./config.json
#   ① relations 为空 → 自动识别上游依赖
mtdata xt job config auto-dependencies <name>
#   ② 小范围字段直接改：
mtdata xt job config update <name> --owner <mis> --engine spark3 --zone zw05
#   ③ 调度计划/依赖等结构化配置：编辑 JSON 后回写
mtdata xt job config update <name> --config ./config.json

# 4. 敏感字段：必须 submit 才能解锁 pre-check 阻塞项
mtdata xt job sens-field get    <name> -o ./fields.json
mtdata xt job sens-field clazz                                       # 拿 first/second/third 分类 ID
mtdata xt job sens-field update <name> <字段...> --level 2 --first 1 --second 65 --third 420
mtdata xt job sens-field submit <name> -f ./fields.json              # 字段较多用文件批量
mtdata xt job sens-field submit <name> <字段...> --level 2 --first 1 --second 65 --third 420

# 5. 上线前检查：有阻断项按类型回退修复，无阻断项才进入下一步
mtdata xt job publish pre-check <name> -V <version> -t <test_id>

# 6. 收集审批信息（一次性展示给用户确认：表结构差异 / 审批人 / Ones 工单 / 上线描述）
mtdata xt job publish schema-diff     <name> -V <version>            # 表结构差异
mtdata xt job publish list-reviewers  <name> -V <version>            # 候选审批人
mtdata xt job publish select-ones --space-keyword <关键词>            # 搜空间
mtdata xt job publish select-ones --space-id <ID> [--item-keyword <kw>]  # 拿 workitem_id

# 7. 提交上线审核
mtdata xt job publish submit <name> -V <version> -t <test_id> -r <审核人MIS> \
  --ones-workitem-id <id> --comment "上线说明" \
  [--schema-diff sync|ignore] [--life-cycle <days>] [--notifiers MIS,...] \
  [--emergency] [--once-exec] [--yes]
```

### pre-check 阻断项 → 回退步骤

| 阻断项类型 | 回到步骤 | 命令 |
|---|---|---|
| 调度配置缺失 / 依赖为空 | 步骤 3 | `config get` / `config update` / `auto-dependencies` |
| 敏感字段未标注或未 submit | 步骤 4 | `sens-field submit` |
| 测试未通过 / 用例未打标 | 步骤 2 / 工作流 B | `case-mark` 或重测 |
| 其他阻断项 | 先看错误描述自查 | 修复后重跑 `pre-check` |

### 关键参数

- **`-V` / `-r`**：必填
- **`--ones-workitem-id`**：非紧急上线必填，`--emergency` 时可省略
- **`--schema-diff`**：默认 `sync`（同步表结构变更）；只有用户明确说要 `ignore` 时才用，**不要主动提议 ignore**
- **`--life-cycle`**：表生命周期，`-1` = 永久保留（默认），`0` = 不变，`N>4` = N 天
- **`publish submit` 会自动跑 pre-check**，不通过即中止；大部分参数从 pre-check 自动获取

### 完成上线提交后的回复

至少包含：任务名、`test_id` / `version_id`、pre-check 是否通过、调度/依赖是否调整、敏感字段是否 submit 完成、`schema-diff` 策略、审核人 MIS、Ones 工单 ID、是否紧急上线、审核单结果与等待事项。

---

# 二、命令速查（按模块单行）

## 任务查询

```bash
mtdata xt job exists  <name>                                 # 是否存在（yes/no + ID）
mtdata xt job search  <keyword> [--size N]                   # 模糊搜索（默认 20 条；列：id/name/owner/status）
mtdata xt job get id  <name>                                 # 拿数字 ID
mtdata xt job get url <name> [--task-type TYPE]              # 拿平台链接
```

## 代码管理

```bash
mtdata xt job create <name> --project-team <PT> --owner <MIS> [--folder-id <ID>] [--yes] [--description <txt>]
mtdata xt job get version-all    <name> [--size N]           # 历史版本（version_id / 编辑人 / 时间）
mtdata xt job get version-online <name>                      # 当前线上版本号
mtdata xt job get code <name> [-o 路径] [-V <version>] [--task-type TYPE] [--bak]   # 默认 V=0 当前版本，--bak 保存 .old.sql
mtdata xt job update   <name> -f <sql> [--task-type TYPE]    # 上传 → 输出新 version_id
```

> 代码为空（新建任务）时 `get code` 自动 fallback 到平台默认 ETL 模板。

## 测试

```bash
mtdata xt job test static-check <name> -V <version> [-p PROJECT] [--test-param PARAM] [--online-version VID] [-v]
                                                             # 静态检查；--online-version 新任务传 0
mtdata xt job test case-list       <name> [-p PROJECT] [-v]
mtdata xt job test case-info       <case_id>                 # 完整配置
mtdata xt job test case-modifiable <case_id> [--compare-table TABLE]   # 候选值
mtdata xt job test case-add        <name> --name <NAME> [--type <TYPE>]
mtdata xt job test case-update     <case_id> --config <JSON文件或字符串>   # { 开头视为字符串；也支持传 case-info 完整响应（自动提取 data 字段）；缺省字段沿用避免误清空
mtdata xt job test case-delete     <case_id> [--yes]
mtdata xt job test case-run        <case_id> [--watch]
mtdata xt job test run <name> -f <sql> -V <version> --param "-v --delta 1 --cleanup" --cases "..." [-p PROJECT] [-e spark3] [--force]
                                                             # 自动先跑 static-check；__meta 用例自动过滤
mtdata xt job test dqagent submit  <name>                    # 智能推荐用例
mtdata xt job test status     <name> -t <test_id> [--watch]  # --watch 每 60s 刷新
mtdata xt job test stop       <name> -t <test_id>
mtdata xt job test log        <name> -t <test_id> [-o FILE] [--log-only]
mtdata xt job test result     <name> -t <test_id> -V <version> [-v]   # 用例失败时退出码 1
mtdata xt job test recover-last <name>                       # 恢复上次 test_id / version
mtdata xt job test case-status ""  --job-name <name> -t <test_id> [-v]
mtdata xt job test case-status "表量级对比,3549577" --job-name <name> -t <test_id>
mtdata xt job test case-result ""  --job-name <name> -t <test_id> [-o ./result.json]
mtdata xt job test case-log    ""  --job-name <name> -t <test_id>
mtdata xt job test case-mark "<exec_id 或用例名>" pass --job-name <name> -t <test_id>  # 按结果选 pass 或 fail
```

## 调度配置

```bash
mtdata xt job config get    <name> [-o ./config.json] [-t TYPE] [-v]
mtdata xt job config update <name> --config ./config.json                    # 文件回写
mtdata xt job config update <name> --owner <mis> --engine spark3 --zone zw05 # 直接改字段
mtdata xt job config auto-dependencies <name> [-t TYPE] [--force]            # 刷上游依赖
```

`config update` 字段：`--owner` / `--owner2`（`-` 清空）/ `--comment` / `--engine` / `--zone` / `--task-type`（默 `dml`）/ `--force`（plans 为空时强制保存）。结构化字段含义见 `xt-platform-tools/references/任务配置说明.json` / `调度计划配置说明.json` / `调度依赖配置说明.json`。

## 敏感字段

```bash
mtdata xt job sens-field get    <name> [-o ./fields.json] [-t TYPE] [-v]
mtdata xt job sens-field update <name> <字段...> --level 2 --first 1 --second 65 --third 420
mtdata xt job sens-field update <name> -f ./fields.json
mtdata xt job sens-field submit <name> <字段...> --level 2 --first 1 --second 65 --third 420
mtdata xt job sens-field submit <name> -f ./fields.json
mtdata xt job sens-field clazz                                # Hetu 全局分类分级树
```

- `--level`：`2`=C2限制 / `3`=C3机密 / `4`=C4绝密（默 `2`）
- `--first / --second / --third`：分类 ID（来自 `clazz`）；`--dedup`：脱敏方式 ID（默 `0`）
- **`submit` 比 `update` 多调"确认完成表标注"接口**，才能解锁 pre-check 敏感字段项

## 上线审核

```bash
mtdata xt job publish pre-check     <name> -V <version> -t <test_id> [-v]    # P1-P6 + N1-N4，有阻断项退出码 1
mtdata xt job publish list-reviewers <name> -V <version>                      # 候选审批人
mtdata xt job publish schema-diff    <name> -V <version>                      # 双栏对比线上 vs 当前
mtdata xt job publish select-ones --space-keyword <关键词>                    # 1. 搜空间
mtdata xt job publish select-ones --space-id <ID> [--item-keyword <kw>]      # 2. 列工作项
mtdata xt job publish submit <name> -V <version> -t <test_id> -r <MIS> \
  [--ones-workitem-id <ID>] [--comment "..."] [--schema-diff sync|ignore] \
  [--life-cycle <days>] [--notifiers M1,M2] [--emergency] [--once-exec] [--yes]
```

## 执行计划（单次执行）

```bash
mtdata xt job exec-plan list-reviewers <name>
mtdata xt job exec-plan once <name> -V <version> --params "-v --delta 1" --reviewer <MIS> \
  [--reason "..."] [--night-protect] [--risk-check] [--yes]
```

- `--night-protect`：开启夜间不被 kill（映射 `need_protect`）
- `--risk-check`：开启执行风险查询（映射 `need_sql_check`）

## 项目规范（`xt spec`，与 `xt job` 平层）

```bash
mtdata xt spec list     -p <项目组> [--json]                  # 模板列表（id / 名称 / 类型 dt|wk|mon|view）
mtdata xt spec naming   -p <项目组> [-u <MIS>] [--json]        # 各分层（A/B1/B2/B3/C/dim/exclude）命名正则
mtdata xt spec template <模板名> [-o <文件>]                   # 模板代码（含 {{CREATOR}}/{{DB}}/{{TABLE}}）
```

`-p` 必填；`-u` 默认当前登录用户。

---

## 附录一：调度配置 JSON 关键字段

> `config get -o ./config.json` 导出后编辑，`config update --config` 回写；提交前删除所有 `_comment`/`_xxx` 字段。`relations` 为空时可用 `auto-dependencies` 自动填充。

**顶层必填**：`owner`（负责人 MIS）/ `engine_type`（`"spark3"`）/ `zone`（`"zw05"`）

**`scheduler_conf.plans[]`**：`scheduler_cycle`（`"daily"`）✅ / `ready_time`（`"HH:MM"`）✅ / `timeout`（秒，`"7200"`）✅ / `scheduler_params`（`"-v --delta 1"`）/ `maxRetryTimes`（`2`）/ `retryInterval`（分钟）/ `priority`（`1`普通/`2`中/`3`高）/ `scheduleScene`（`2`=重导+周期，默认）

**`scheduler_conf.relations[]`**：`taskName`（上游任务全名）✅ / `offset`（`0`=T-0，`-1`=T-1）/ `dependType`（`1`=强依赖，`0`=弱依赖）/ `maxWaitMinutes`（`null`=不限）

---

## 附录二：测试用例 JSON 速查（`case-update --config`）

> 先 `case-modifiable <case_id>` 拿候选字段，并写文件后传入（长 JSON 不要塞命令行），更新后用 `case-info` 复核。
> **区间格式**：`{"left":"[","right":"]","values":["min","max"]}`；`["",""]`=无穷区间；`[`/`(`=闭/开左边界，`]`/`)`=闭/开右边界。
> **过滤字段**：`filter_sql`（线上表）/ `test_filter_sql`（测试表），支持 `dt='$now.datekey'` / `'$now.delta(N).datekey'`。

**三个顶层字段**：`query_sql`（仅 type=0）/ `query_fields`（查什么数据）/ `validate_expr`（如何判断通过/失败）

| type | 名称 | 关键 `query_fields` 字段 | `validate_expr` |
|---|---|---|---|
| `0` | 自定义 | `query_fields: {}` + 顶层 `query_sql` | 无 |
| `11` | 表数据预览 | `test_filter_sql` | 无 |
| `12` | 表量级对比 | `compare_with_online`/`compare_with_self` + `compare_table` | `thresholds` 或 `self_thresholds` |
| `13` | 字段统计 | `selected_stat_types`（uniq/null/min/max/avg/sum/...）+ `selected_columns` | `thresholds` 或 `self_thresholds[].{column, <stat_key>}` |
| `14` | 主键重复 | `selected_primary_keys` | `thresholds: [0,0]` |
| `15` | 表数据差集 | `compare_table` + `selected_common_columns` | `thresholds: [0,0]` |
| `16` | 按主键对比差异 | `compare_table` + `selected_primary_keys` + `selected_compare_columns` + `selected_diff_types:[]` | `thresholds: [0,0]` |
| `17` | 维度指标 | `selected_dimensions` + `selected_indicators`（格式:`"count:"`/`"sum:field"`）+ `compare_table` | `thresholds`（数量=指标数，多一少一就报错）|
| `18` | 枚举値分布 | `selected_enum_columns` + `top`（默 20）+ `compare_with_online`/`compare_with_self` | 模式2：`self_thresholds[].{column, enums:[非空], left, right, values}` |

**常见踩坑**：type=0 `query_fields` 必须为 `{}`（SQL 写顶层 `query_sql`）/ type=16 `selected_diff_types:[]` 合法（=展示全差异）/ type=17 `thresholds` 数量必须=指标数 / type=18 模式2 `enums` 不能为空数组
