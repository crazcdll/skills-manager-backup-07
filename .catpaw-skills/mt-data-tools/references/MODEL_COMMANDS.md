# mtdata model — 数据模型完整参考

> 完整透传 `dsx model`，覆盖**组件模型**、**汇总模型**、**ETL 配置**、**Hive→Doris 同步**。
> 所有命令均需 `-b $BIZ`。模板模式：先 `init` 生成 JSONC，编辑后用 `-f <file>` 提交。

与 `mtdata origin model`（legacy flag 模式，仅组件模型 CRUD）并存。复杂场景（汇总模型 / ETL / H2D）必须用 `mtdata model`；只是简单 flag 改字段，可继续用 `mtdata origin model`（见 ORIGIN_COMMANDS.md）。

---

## 命令清单

```bash
# 直接命令
mtdata model init    [-t relation|sql | --kind summary] -b $BIZ
mtdata model create  -b $BIZ -f <file.json> [--kind summary]
mtdata model get     <modelId> -b $BIZ [--kind component|summary] [-V <ver>]
mtdata model search  -b $BIZ -q <关键词> [--subject <id>] [--label <名>] [--build-type ...]
mtdata model search-related -b $BIZ [--kpi <id> | --dim <id>]
mtdata model update  <modelId> -b $BIZ -f <patch.json>             # 组件模型
mtdata model update  --kind summary --model-id <id> -b $BIZ -f <patch.json>  # 汇总模型
mtdata model certify <modelId> -b $BIZ -V <versionId> [--kind summary] [--approver <mis>] [--msg "<备注>"]
mtdata model h2d      [--init <modelId> | <modelId>] -V <ver> -b $BIZ [-f <h2d.json>]
mtdata model h2d-check <modelId> -V <ver> -b $BIZ
mtdata model refresh-fields <modelId> -b $BIZ [-V <ver>]                  # 同步 Hive 表最新字段到模型（仅 buildType=1 表关系构建）
mtdata model query-dims --kpi <kpiId> -b $BIZ                              # 查指标可用维度（按关联模型分组）；输出必须按 models[] 分组展示，禁止跨模型拍平合并

# summary 子组（汇总模型向导搜索，结果填入模板 selectedInds/selectedDims）
mtdata model summary search-metric -b $BIZ [-q <关键词>] [--class-id <id>] [--process-id <id>] [--relation-model-id <id>] [--inherit-from <id>] [--owner <mis>]
mtdata model summary search-dim    -b $BIZ [--ind-ids <ids>] [--inherit-from <id>] ...

# ETL 子组（仅汇总模型）
mtdata model etl init               -b $BIZ --model-id <id> -V <ver>
mtdata model etl save               -b $BIZ --model-id <id> -f <etl.json>
mtdata model etl detail             -b $BIZ --model-id <id> -V <ver>
mtdata model etl refresh            -b $BIZ --model-id <id> -V <ver>
mtdata model etl test-config-detail -b $BIZ --model-id <id> -V <ver>
mtdata model etl test               -b $BIZ --model-id <id> -V <ver> --case-ids <id> [--use-test-env all]
mtdata model etl result             -b $BIZ --query-id <queryId>
mtdata model etl stop               -b $BIZ --query-id <queryId>
```

完整参数以 `mtdata model <cmd> --help` 为准。详细示例与 `bind-complex-*` / `common-model` 工作流见 `origin-platform-tools` skill。

---

## 工作流 A：组件模型创建并上线

> 组件模型用于将 Hive 表映射为起源资产，关联指标 / 维度。

```bash
# 1. 查数仓规划元数据（必填字段来源）
mtdata blueprint analysis-subject search -b 252      # 分析主题（subjectId）
mtdata blueprint business-process search -b 252      # 业务过程（processId）
mtdata blueprint layer search -b 252                 # 数仓分层（layer）
mtdata blueprint dsn search -b 252 --source hive     # DSN
mtdata blueprint origin-table search -b 252 --source hive --dsn <dsn>  # 表名

# 2. 生成模板并填写
mtdata model init -b 252 -t relation                 # 表关系构建（最常用）
# 编辑 ~/.dsx/model/252/model.relation.tpl.json

# 3. 创建（返回 modelId / modelVersionId）
mtdata model create -b 252 -f ~/.dsx/model/252/model.relation.tpl.json

# 4. 发起上线
mtdata model certify <modelId> -b 252 -V <modelVersionId>
```

构建方式：`-t relation`（表关系，默认）/ `-t sql`（SQL 构建）。`custom` 自定义构建只能在起源平台页面操作。

**字段维护**：Hive 表新增字段后，在 `model update` 绑定新字段之前必须先 `mtdata model refresh-fields <modelId> -b $BIZ` 同步字段列表（仅 `-t relation` 需要）。

**字段恢复**：`refresh-fields` 返回结果中的 `recoverableFields` 列出曾在模型中存在、后被移除、物理表仍有的字段——必须展示给用户确认，再用 `--recover <fieldCode>` （多个逗号分隔）恢复，然后再 `model update` 绑定。

---

## 工作流 B：汇总模型创建 + ETL + 上线

> 汇总模型基于已有指标 / 维度组合，需配合 ETL 才能上线。

```bash
# 1. 生成汇总模型模板
mtdata model init -b 252 --kind summary
# 编辑 ~/.dsx/summary-model/252/summary-model.tpl.json，填入 selectedInds / selectedDims

# 2. 搜索可用指标 / 维度（向导接口，与普通 metric/dim search 语义不同）
mtdata model summary search-metric -b 252 -q 订单                       # 可用指标
mtdata model summary search-dim    -b 252 --ind-ids 2010822             # 可搭配维度
# 已有汇总模型扩展时加 --inherit-from <modelId> 继承口径
# 返回结果中的 id 字段即为模板 selectedInds[].id / selectedDims[].id 需填写的值

# 3. 创建汇总模型
mtdata model create --kind summary -b 252 -f ~/.dsx/summary-model/252/summary-model.tpl.json
# → 返回 { modelId, modelVersionId }

# 4. 配置 ETL
mtdata model etl init -b 252 --model-id <modelId> -V <modelVersionId>
# 编辑 ~/.dsx/summary-model/252/etl.tpl.json
mtdata model etl save -b 252 --model-id <modelId> -f ~/.dsx/summary-model/252/etl.tpl.json
# → 自动创建草稿，stderr 输出新 versionId

# 5. 测试 ETL（必须先获取测试用例）
mtdata model etl test-config-detail -b 252 --model-id <modelId> -V <新versionId>
mtdata model etl test -b 252 --model-id <modelId> -V <新versionId> --case-ids 101 --use-test-env all
# 超时（退出码 2）→ mtdata model etl result --query-id <id> 续查；停止 → etl stop

# 6. 发起上线
mtdata model certify <modelId> -b 252 -V <新versionId> --kind summary
```

> 汇总模型 update 后 `versionId` 会变，必须用新 versionId 重新执行 `etl save` + `etl test`。

---

## 工作流 C：H2D 同步（Hive 组件模型 → Doris）

```bash
# 1. 生成 H2D 模板
mtdata model h2d --init <hiveModelId> -V <ver> -b 252
# 编辑 ~/.dsx/model/252/h2d.tpl.json

# 2. 执行同步（返回 Doris 端 modelId）
mtdata model h2d <hiveModelId> -V <ver> -b 252 -f h2d.tpl.json

# 3. 检查 Doris 模型是否为 H2D 生成（H2D 生成的不可编辑）
mtdata model h2d-check <dorisModelId> -V <ver> -b 252
```

---

## 关键参数说明

| 参数 | 作用 | 适用 |
|---|---|---|
| `--kind component` / `--kind summary` | 区分组件模型 / 汇总模型 | `init` / `create` / `update` / `get` / `certify` |
| `--model-id` | 汇总模型 update 用此替代位置参数 | `update --kind summary` |
| `-V <versionId>` | 指定模型版本（在线版本 / 草稿版本） | `get` / `certify` / `etl *` |
| `-t relation\|sql` | 组件模型构建方式 | `init` |
| `--approver <mis>` / `--msg <备注>` | 上线审批配置 | `certify` |
| `--use-test-env all` | 使用测试环境（推荐） | `etl test` |
| `--case-ids <id1,id2>` | 指定 ETL 测试用例 ID（不传则跳过用例验证） | `etl test` |
| `--inherit-from <modelId>` | 继承已有汇总模型的指标 / 维度口径 | `summary-model search-*` |

---

## 平台链接拼接

create / update 成功后，从返回结果提取 ID 拼接平台链接（域名按当前 `dsx env`：production = `https://origin.sankuai.com`，test = `https://origin.bi.test.sankuai.com`）：

| 资源 | 链接模板 |
|---|---|
| 组件模型 | `<域名>/model/detail/2/<modelId>/<modelVersionId>?busiLineId=<biz>` |
| 汇总模型 | `<域名>/model/detail/3/<modelId>/<modelVersionId>?busiLineId=<biz>` |

---

## 上游官方参考

完整领域知识、写操作确认规范、特殊错误处理可查阅官方 **data-origin-metadata-management** skill 的：
- `references/model-examples.md`（组件模型示例）
- `references/summary-model-examples.md`（汇总模型示例与 ETL 详细配置）
- `references/domain-knowledge.md`（领域概念）
- `references/error-codes.md`（CLI 常见错误码 / 已知 bug 处理：`model update` 中文名重复 / `common-model create` engine_type 报错等）
- `references/faq.md`（高频 QA：超时重试策略、写操作幂等性确认等）

---

## summary-model / common-model 顶层子组

CLI 0.3.x 起，除了 `mtdata model summary` 子命令外，还提供两个独立顶层子组：

| 子组 | 定位 | 与 `mtdata model` 的关系 |
|---|---|---|
| `mtdata summary-model` | 汇总模型向导式接口：`search-metric` / `search-dim` / `validate-ind-dim` / `quick-create` | 与 `mtdata model summary search-metric` 等价；快速创建路径推荐 `summary-model quick-create`（自动填充元数据） |
| `mtdata common-model` | 通用模型（Vinci 平台，`modelType=1`）独立 CRUD：`search` / `get` / `init` / `create` / `update` / `online` + `create-etl` / `list-etl` / `edit-etl` | 通用模型与组件模型/汇总模型不互通，必须用本子组操作；ETL 创建流程不与 `model etl` 共享 |

按需 `mtdata summary-model --help` / `mtdata common-model --help`。

---

## 工作流 D：绑定复杂维度 / 复杂指标（bind-complex）

> 修改已有绑定时，**必须先** `mtdata model get <modelId> -b $BIZ [-V 草稿versionId]`，在 `modelFieldInfos` 中找到目标字段行，核对 `refDim.dimBindType`（维度）或 `refIndicators[0].indBindType`（指标）后再选路径：

| dimBindType / indBindType | 操作 |
|---|---|
| `1`（普通绑定） | `mtdata model update` 的 `fieldBindings` DSL |
| 维度 `2`（衍生）/ `3`（枚举）；指标 `2`（复杂） | `bind-complex-dim edit` / `bind-complex-ind edit` |

### bind-complex-dim

```bash
mtdata model bind-complex-dim dim-detail <dimId> -b $BIZ           # 查维度类型（type/isDateType/enumDimDicts）
mtdata model bind-complex-dim bind <modelId> -b $BIZ -V <ver> \\
  --dim-id <id> --formula "queue"                                    # 衍生维度
mtdata model bind-complex-dim bind <modelId> -b $BIZ -V <ver> \\
  --dim-id <id> --enum on --enum-details '[...]'                     # 枚举维度
mtdata model bind-complex-dim edit <modelId> -b $BIZ -V <ver> \\
  --dim-id <id> [--formula|--enum ...]                              # 编辑（先确认 dimBindType=2|3）
```

### bind-complex-ind

```bash
mtdata model bind-complex-ind metric-functions <modelId> -b $BIZ   # ⚠️ 切换聚合方式前必跑，拿动态可用列表〔不能凭经验猜 SUM/COUNT〕
mtdata model bind-complex-ind kpi-detail <kpiId> -b $BIZ            # 确认 kpiCode 已设置
mtdata model bind-complex-ind bind <modelId> -b $BIZ -V <ver> \\
  --kpi-id <id> --metric-function SUM --formula "order_cnt"         # 基础绑定
mtdata model bind-complex-ind bind <modelId> -b $BIZ -V <ver> \\
  --kpi-id <id> --metric-function SUM --formula "order_cnt" \\
  --mandatory-dims 111,222 --filter-formula "city_id > 0"           # 含强制维度 + 过滤
mtdata model bind-complex-ind edit <modelId> -b $BIZ -V <ver> \\
  --kpi-id <id> [--metric-function|--formula ...]                   # 编辑（先确认 indBindType=2）
```

详细示例见 `origin-platform-tools` skill。

---

## 工作流 E：通用模型（common-model）

> 通用模型（Vinci 平台，`modelType=1`）与组件/汇总模型不互通，必须用 `mtdata common-model` 子组操作。模板文件**必须指定独立路径**（禁用默认文件名），推荐 `/tmp/cm-<简称>-<类型>.json`。

```bash
mtdata common-model init --relation|--ddl --output /tmp/cm-xx.json -b $BIZ  # 生成模板
mtdata common-model create -b $BIZ -f /tmp/cm-xx.json                       # 创建（首轮 CLI 探测动态必填字段并写回，两轮提交为预期行为）
# ❗ 若 --relation 创建报 "engine_type cannot be null"：Hive 表未在数据地图注册，改用 --ddl 方式创建
mtdata common-model create -b $BIZ -f /tmp/cm-xx.json --with-etl            # 创建 + 同步配置 ETL（推荐）
mtdata common-model update <modelId> -b $BIZ -f /tmp/cm-xx-patch.json       # 差量更新
mtdata common-model online <modelId> -b $BIZ                                # 上线

# ETL 管理
mtdata common-model create-etl -b $BIZ --model-id <id>   # 初始化 ETL（create 未带 --with-etl 时补做）
mtdata common-model list-etl   -b $BIZ --model-id <id>   # 查 ETL 列表
mtdata common-model edit-etl   -b $BIZ --model-id <id>   # 编辑 ETL
```

> `domainProcessVo` 与 `modelSubject` 二选一，不可同时为空。create 成功后**必须完成 ETL 配置**，否则不产出数据。详细见 `origin-platform-tools` skill。

平台链接：`<域名>/model/detail/1/<modelId>/<versionId>?busiLineId=<biz>`
