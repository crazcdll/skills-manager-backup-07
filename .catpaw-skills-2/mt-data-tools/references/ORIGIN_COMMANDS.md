# mtdata origin — 起源平台命令参考

> 覆盖 KPI 指标 / 维度 / 数据模型（组件 + 汇总）/ 数据集（`mtdata subject`）/ 数仓规划 / 词根 / 资产探查的全部 CRUD。
> 详细领域规范（字段语义、命名规则）见 `data-origin-metadata-management` skill；完整命令参考（含 `common-model` / `bind-complex-*` / 指标加工链路拆解）见 `origin-platform-tools` skill。
> 错误处理 / CLI bug 走法见 `data-origin-metadata-management/references/error-codes.md`；高频 QA 见 `faq.md`。

## 通用约定

- **`-b $BIZ` 必传**（除 `busiline list` 外）：业务线 ID。`metric/dim/model/blueprint` 用 `--biz/-b`，`subject` 用 `--busilineid/-b`（语义等价）。
- **`<id_or_name>`**：纯数字按 ID 精确查；非数字按名称精确搜索。
- **`<keyword>`（search 命令）**：纯数字自动转 ID 详情；字符串模糊搜索。
- **`-V <versionId>`**：查历史版本 / 指定版本操作。
- **平台域名**：`dsx env` production → `https://origin.sankuai.com`，test → `https://origin.bi.test.sankuai.com`。
- **草稿机制**：已认证 / 已上线资源**直接 `update` 即可**，修改写入草稿版本，下次 `certify` 通过后生效，**无需撤回认证**。汇总模型 `update` 后 `versionId` 会刷新，必须用新版本重跑 ETL。
- **写操作前**（`create` / `update` / `certify` / `delete` / `subject save|publish-save|grant`）：自然语言复述操作内容（资源名、关键字段、目标负责人）→ 等用户确认（"确认/ok/直接执行"）后才执行。
- **缺失字段**：逐一询问或给推荐选项，**不得自行填默认值**。`modelNameCode` 用 `/` 作段分隔（`dwd/order/f`）。
- **CLI 不支持的场景**（去起源平台页面操作）：非组件/非汇总模型类型；组件模型自定义构建（非 `relation`/非 `sql`）；物化数据集（`isMaterialized=1`）；非圈定模型数据集（`isModelSpecified=0`）。

---

# 一、端到端工作流

## A. 指标创建

```bash
mtdata rules query origin_metric_write                         # 0. 查询写入规范（写操作前必须）
mtdata metric init -b $BIZ                                    # 1. 生成模板 ~/.dsx/metric/$BIZ/metric.tpl.json
# 2. 编辑模板：kpiName / kpiCode / kpiDefine / calculateLogic / owner / kpiClassList / labelList
# 2a. 非原子指标：先编写 caliber 表达式，用 metric caliber parse 预校验
mtdata metric caliber parse '<表达式>' -b $BIZ -t <kpiType>    # 2b. 预校验口径表达式（可选但推荐）
mtdata metric create  -b $BIZ -f <file.json>                  # 3. 创建 → 返回 kpiId + versionId
mtdata metric certify <kpiId> -b $BIZ -t 业务 -V <versionId>  # 4. 业务认证（可与技术认证并行）
mtdata metric certify <kpiId> -b $BIZ -t 技术 -V <versionId>
```

平台链接：`<域名>/kpi/detail/<kpiId>?versionId=<versionId>&busiLineId=<biz>`

## B. 维度创建

```bash
mtdata rules query origin_dim_write                            # 0. 查询写入规范
# 1. 准备 dim-busi.json（字段见 `mtdata dim create --help`）
mtdata dim create  -b $BIZ -f ./dim-busi.json                 # 2. 创建 → dimId + versionId
mtdata dim certify <dimId> -b $BIZ -t 业务 -V <versionId>     # 3. 业务 + 技术认证
mtdata dim certify <dimId> -b $BIZ -t 技术 -V <versionId>
```

平台链接：`<域名>/dimension/detail/<dimId>?versionId=<versionId>&busiLineId=<biz>`

## C. 组件模型上线（origin model legacy flag）

```bash
mtdata rules query origin_model_write                          # 0. 查询写入规范
# 前置查询：layer / process / project ID
mtdata origin model layer-list   -b $BIZ
mtdata origin model domain-list  -b $BIZ [-k 关键字]
mtdata origin model project-list -b $BIZ

# 1. 创建（构建类型 table 默认；sql 需 --dsn/--sql；custom 需 --dsn）
mtdata origin model create -b $BIZ -n <NAME> -c <CODE> --layer <ID> --process <ID> \
  [--build table|sql|custom] --dsn <DSN> --db <DB> --table <TABLE> [-p <项目组>]

# 2. 字段分类分级标注（pre-check 阻塞项必走）
mtdata origin model classify-options -b $BIZ -v             # 拿三级分类/脱敏 ID
mtdata origin model classify-status  <model_id> -b $BIZ     # 看待标注字段
mtdata origin model classify-label   <model_id> -b $BIZ \
  --classification-ids <L1,L2,L3> --desensitization-id <ID> --combine-id <ID> [--all] [--yes]

# 3. 上线三步
mtdata origin model approvers        <model_id> -b $BIZ                   # 查审批人
mtdata origin model publish-preview  <model_id> -b $BIZ -v                # 看 SQL diff
mtdata origin model publish          <model_id> -b $BIZ --approver <MIS> -m "上线说明"
```

> 汇总模型 / ETL 配置 / Hive→Doris 同步用 `mtdata model`（`MODEL_COMMANDS.md`）。`origin model` 仅日常 flag 改字段。

## D. 数据集（subject）创建与上线

```bash
mtdata subject get class-tree -b $BIZ                       # 1. 拿分类树
# 2. 编辑数据集 JSON（包含模型 / 指标 / 维度圈定）
mtdata subject save -b $BIZ -f <file.json>                  # 3. 创建草稿
mtdata subject search-kpi  -b $BIZ --subject-id <id> --model-ids <ids>      # 辅助：查可用指标
mtdata subject search-dim  -b $BIZ --subject-id <id> --chosen-kpi-ids <ids>  # 辅助：查可用维度
mtdata subject save        -b $BIZ -f <file.json> --online   # 保存 + 同步上线（一步式）
mtdata subject online      <subjectId> -b $BIZ [-V <versionId>]   # 单独上线某版本

# 发布到第三方应用（两步）
mtdata subject publish-list-third -b $BIZ                                                         # 1. 查 third-id
mtdata subject publish-save       -b $BIZ --third-id <id> --publish-obj-id <id> --publish-type 1  # 2. 发布
```

平台链接：`<域名>/data-subject/detail/<subjectId>?versionId=<versionId>&busiLineId=<biz>`

## E. 词根批量管理与认证

```bash
mtdata blueprint etyma class tree     -b $BIZ                          # 1. 查分类树拿 classId
mtdata blueprint etyma batch-create-init -b $BIZ                       # 2. 生成批量创建模板
# 3. 编辑模板填入词根
mtdata blueprint etyma batch-create   -b $BIZ -f <file.json>           # 4. 批量创建 → 返回 etymaIds
mtdata blueprint etyma certify-init   -b $BIZ                          # 5. 生成认证模板（填 etymaIds）
mtdata blueprint etyma certify        -b $BIZ -f <certify.json>        # 6. 批量认证
```

---

# 二、命令速查（按模块单行）

## 指标 metric

```bash
mtdata metric search  -b N -k <kw> [-t 原子|复合] [-c <分类ID或名称>] [--label <标签> [--label-filter match_all]] [-s 20]  # 搜索；-c 按分类ID或名称（名称匹配多个时报错列候选）
mtdata metric get     <kpiId> -b N [-V <versionId>]                    # 详情
mtdata metric exists  <id_or_name> -b N [--class C]                    # 退出码：存在=0，不存在=1
mtdata metric init    -b N                                             # 生成创建模板（~/.dsx/metric/N/metric.tpl.json）
mtdata metric create  -b N -f <file.json>                              # 创建
mtdata metric update  <kpiId> -b N -f <file.json>                      # 更新（写入草稿）
mtdata metric check   <kpiId> -b N [-v]                                # 校验：blockRule/warnRule/clcBrTypeCheckBlock；passed=true 无阻断
mtdata metric delete  <kpiId> -b N [--yes]                             # 仅删草稿版本
mtdata metric certify <kpiId> -b N [-t 业务|技术] [-V <versionId>]     # 认证
```

### 指标枚举（`mtdata metric list <enum>`）

```bash
mtdata metric list class       -b N [-k KW] [-v]    # 指标分类
mtdata metric list level                            # 指标分级（无需 -b）
mtdata metric list label       -b N [-k KW] [-v]    # 标签
mtdata metric list sub-busi    -b N [-v]            # 细分业务线
mtdata metric list business-process -b N [-f] [-v]  # 业务过程（-f 平铺）
mtdata metric list quantitative-object -b N [-v]    # 量化对象
mtdata metric list quantitative-method -b N [-v]    # 量化方式
mtdata metric list unit            -b N [-v]        # 计量单位
mtdata metric list precision       -b N [-v]        # 精度
mtdata metric list stat-frequency  -b N [-v]        # 统计频率
mtdata metric list deduplication-mode -b N [-v]     # 去重方式
mtdata metric list tendency        -b N [-v]        # 指标倾向
```

### 口径 DSL 解析（`mtdata metric caliber`）

创建/更新非原子指标时 `caliber` 字段需填写 DSL 表达式。使用 `metric caliber` 命令在提交前预校验。

```bash
mtdata metric caliber extract '<DSL表达式>'                        # 提取引用（指标/维度/时间限定词），纯本地解析
mtdata metric caliber resolve '<DSL表达式>' -b N                   # 将名称引用解析为 ID（需 SSO）
mtdata metric caliber parse   '<DSL表达式>' -b N -t <kpiType>      # 完整解析 + 语义校验
```

**DSL 语法**（按 `kpiType`）：

| kpiType | `-t` | 格式 | 示例 |
|---|---|---|---|
| 四则运算 | `9` | `${指标A} 运算符 ${指标B}` | `${成交金额}/${订单量}` |
| 复合 | `10` | `${指标}[维度限定: 维度名="值"(code)]` | `${订单量}[维度限定: 城市="北京"(beijing)]` |
| 二次计算 | `9 -s 2` | `${指标}[二次计算(聚合函数): 维度]` | `${订单量}[二次计算(avg): 日期]` |
| 条件判断 | `9 -s 4` | `${指标}[条件判断: if 条件 then ${A} else ${B}]` | 详见模板 tooltip |
| 留存 | `9 -s 3` | `${指标}[留存: 维度 初始=... 回访=...]` | 详见模板 tooltip |

**推荐工作流**：
1. `metric init -b N` 生成模板 → 从模板 `caliber.tooltip` 读取当前类型的 DSL 语法
2. 编写 caliber 表达式
3. `metric caliber parse '<表达式>' -b N -t <type>` 预校验
4. 校验通过后写入模板文件 → `metric create -b N -f <file>`

**注意**：`${指标名}` 中引用的指标/维度必须是该业务线下真实存在的，不确定时先 `metric search`/`dim search` 确认。

### 指标加工链路拆解

递归展开指标的加工链路，汇总「原子指标 + 维度限定 + 计算方式」。详见 `origin-platform-tools` skill 的 `references/metric-decompose.md`。

### 指标常用枚举

**`kpiType`**：原子=`8` / 四则运算|二次计算|条件判断=`9` / 复合=`10`（也支持中文，如“原子”）。

**`statFrequency`** 合法値：`REAL_TIME` / `SECOND` / `MINUTE` / `HOUR` / `DAY` / `WEEK` / `MONTH` / `YEAR` / `SEASON` / `HALF_YEAR` / `UNTIME`（也支持对应中文，如“天”“月”）。

**修改 `kpiCode`**（英文代码）：update 文件中加 `"updateType": 2`；未认证时直接生效，已认证时写入草稿版本后下次认证生效。

## 维度 dim

```bash
mtdata dim search  -b N -k <kw> [--certified 0|1] [-c <分类ID或名称>] [--label <标签> [--label-filter match_all]] [-s 20]
mtdata dim get     <dimId> -b N [-V <versionId>] [--type 技术]           # --type 技术 返回技术字段（techType/dimCodeField/tableValue 等）
mtdata dim exists  <id_or_name> -b N [--class C]
mtdata dim create  -b N -f <file.json>
mtdata dim update  <dimId> -b N -f <file.json> [--update-type 技术]      # 技术信息更新
mtdata dim check   <dimId> -b N [-v]
mtdata dim delete  <dimId> -b N [--yes]
mtdata dim certify <dimId> -b N [-t 业务|技术] [-V <versionId>]
mtdata dim values  <dimId> -b N [-k <kw>]                        # 查询维值
mtdata dim list class           -b N [-k KW] [-v]                # 分类（主题）
mtdata dim list label           -b N [-k KW] [-v]                # 标签
mtdata dim list business-process -b N [-f] [-v]                  # 业务过程
```

## 数据模型 origin model（legacy flag 模式）

> `mtdata model`（顶层）覆盖完整模板模式 + 汇总模型 + ETL + H2D，详见 `MODEL_COMMANDS.md`；本节为 flag 改字段的轻量入口。

```bash
mtdata origin model search  <kw> -b N [-n 20] [-c C] [-v]                 # 搜索；-c 0 全局
mtdata origin model detail  <id_or_name> -b N [--version <V>] [-c C] [-v]
mtdata origin model get     <id_or_name> -b N --field F1,F2 [-c C] [-v]   # 提取指定字段
mtdata origin model get     <id_or_name> -b N --all-fields                # 提取全部
mtdata origin model create  -b N -n NAME -c CODE --layer <ID> --process <ID> \
                            [--build table|sql|custom] [--dsn DSN] [--db DB] [--table T] [--sql SQL] [-p PT]
mtdata origin model update  <model_id> -b N [--name N] [--set k=v ...]    # 读取-改-全量保存
mtdata origin model delete  <model_id> -b N [--version-id <V>] [--yes]    # 仅删草稿版本

# 上线
mtdata origin model approvers       <model_id> -b N [--version-id <V>] [--flow-type 1|10]   # 1=上线，10=下线
mtdata origin model publish-preview <model_id> -b N [--version-id <V>] [-v]                  # SQL diff
mtdata origin model publish         <model_id> -b N --approver <MIS> [--version-id <V>] [-m MSG] [--node-id N]

# 字段分类分级
mtdata origin model classify-options -b N [-v]
mtdata origin model classify-status  <model_id> -b N [-v]                  # 仅显示待标注
mtdata origin model classify-label   <model_id> -b N \
   -c L1,L2,L3 -d <DESEN_ID> --combine-id <C> [--all] [--yes]               # --all 全量覆盖

# 辅助查询（创建模型必备）
mtdata origin model layer-list           -b N [-v]                # 数仓分层
mtdata origin model domain-list          -b N [-k KW] [-v]        # 业务过程
mtdata origin model project-list         -b N [-v]                # 项目组
mtdata origin model partition-format-list [-v]                    # 分区时间格式
```

**`get` 常用字段**：`modelId` / `modelName` / `modelNameCode` / `modelTableName` / `modelType(Name)` / `dataSource` / `modelVersionStatus(Name)` / `dsnName` / `dbName` / `modelLayerName` / `projectName` / `domainProcessVo` / `modelDesc` / `updateTime` / `modelUrl` / `*kpiList` / `*dimList` / `*modelFieldInfos`（带 `*` 来自 detail 接口，自动按需调用）。

## 数据集 subject

> 详细规范见 `data-origin-metadata-management/references/subject-domain-knowledge.md`。
> **必填字段**：`subjectName` / `englishName` / `classList` / `modelList` / `modifyGroupList`。
> **英文名规则**：字母开头，仅含字母/数字/下划线，如 `order_dataset` ✅ / `123Order` ❌（数字开头）/ `order-dataset` ❌（含连字符）。

```bash
mtdata subject search   -b N [-k KW] [--online-status all|online|offline] [--owner <mis>] [--id <subjectId>] [--is-materialized 是|否]
mtdata subject get      <subjectId> -b N [--type full|base|models|ignore-dims|versions|verify-group]
mtdata subject get      class-tree  -b N [--class-name <名称>]            # 分类树
mtdata subject save     -b N -f <file.json> [--online]                    # 创建/更新（--online 同步上线）
mtdata subject online   <subjectId> -b N [-V <versionId>]                 # 单独上线（必须为负责人）
mtdata subject search-kpi -b N [--subject-id <id>] [--model-ids <ids>]    # 圈定可用指标
mtdata subject search-dim -b N [--subject-id <id>] --chosen-kpi-ids <ids> # 圈定可用维度
mtdata subject set-owner <subjectId> -b N --owner <mis>                   # 改负责人
mtdata subject grant    <subjectId> -b N --mis-ids <mis...> --roles OWNER|EDITOR
mtdata subject publish-list-third -b N                                    # 第三方应用列表（发布步骤 1）
mtdata subject publish-save       -b N --third-id <id> --publish-obj-id <id> --publish-type 1   # 发布步骤 2
```

## 数仓规划 blueprint（含分类、标签、命名、分层、DSN、表）

```bash
mtdata blueprint clazz             search  -b N -t kpi|dim [--owner <mis>]  # 分类树；add/update 前先 search 确认 parent ID/level
mtdata blueprint clazz             add     -b N -t kpi|dim --class-name <名称> --parent-id <pid> --parent-level <n> --owner <mis>  # 新建分类
mtdata blueprint clazz             update  -b N -t kpi|dim --class-id <id> --level <n> [--class-name <名称>] [--owner <mis>]       # 改名/改负责人
mtdata blueprint label             search  -b N [-k <kw>]                  # 标签
mtdata blueprint naming            get     -b N                            # 命名规则
mtdata blueprint analysis-subject  search  -b N                            # 分析主题
mtdata blueprint business-process  search  -b N                            # 业务过程（数据域）
mtdata blueprint layer             search  -b N                            # 数仓分层
mtdata blueprint dsn               search  -b N --source hive              # DSN 数据源
mtdata blueprint origin-table      search  -b N --source hive --dsn <dsn>  # 数据表
```

### 词根 etyma

```bash
mtdata blueprint etyma search       -b N [-k <kw>] [--class-id <id>] [--cert-status 0|1]
mtdata blueprint etyma get          <etymaId> -b N
mtdata blueprint etyma create       -b N --class-id <id> --en <en> --cn <cn> [--label <L>]
mtdata blueprint etyma update       <etymaId> -b N --class-id <id> --en <en> --cn <cn> --number-type 0|1|2
                                                                # 全量覆盖；0=禁拼数字 / 1=左拼 / 2=右拼
mtdata blueprint etyma batch-create-init -b N                   # 批量创建模板
mtdata blueprint etyma batch-create  -b N -f <file.json>
mtdata blueprint etyma batch-update-init -b N                   # 批量更新模板
mtdata blueprint etyma batch-update  -b N -f <file.json>
mtdata blueprint etyma scout-init    -b N                       # 词根探查模板（~/.dsx/etyma/N/scout.tpl.json）
mtdata blueprint etyma scout         -b N -f <scout.json>       # 拆解现有指标/维度名 → 词根
mtdata blueprint etyma certify-init  -b N                       # 认证模板（填 etymaIds）
mtdata blueprint etyma certify       -b N -f <certify.json>
mtdata blueprint etyma class tree    -b N
mtdata blueprint etyma class get     <classId> -b N
mtdata blueprint etyma class save    -b N [--class-id <id>] --name <分类名>     # 有 id=更新，无=新建
```

> `scout`：有命名规则的指标走后端拆解；维度或无规则指标返回参考词根供人工确认。

## 资产探查 asset / 业务线 busiline

```bash
mtdata asset probe -f ./inputs.json -b N        # AI 语义批量探查可复用指标/维度资产
mtdata busiline list                            # 业务线列表（不需要 -b）
```

完整参数补全：`mtdata <模块> <子命令> --help`。

