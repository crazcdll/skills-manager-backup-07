# mtdata hetu — 河图权限申请完整命令参考

> 河图（Hetu）= 美团数据平台权限系统。本工具支持搜索表、检查权限、提交权限申请，覆盖**个人**与**项目组（生产）**两类申请，并支持新老两套申请入口（legacy / CLC 跨 BU）。
> 复用已有登录态；需要恢复登录时按 [SSO 认证流程](SSO_AUTH.md) 处理。

---

## 命令总览

| 命令 | 用途 |
| --- | --- |
| `mtdata hetu apply` | 提交权限申请（核心命令，单/多表，支持入口自动降级） |
| `mtdata hetu check` | 检查表权限状态（自动同时检查个人 + 所属项目组） |
| `mtdata hetu search` | 搜索表元信息（uri / db_url / engine_type） |
| `mtdata hetu bu list` | 列出 CLC 可用 BU 身份 |
| `mtdata hetu bu set <ID>` | 设置默认 CLC BU 身份（缓存到本地配置） |

`-f / --format`（auto/json/table/plain/tsv）必须放在子命令组之后：`mtdata hetu -f json apply <表>`。

---

## 两种申请入口

| 入口 | 后端 API | 何时使用 |
| --- | --- | --- |
| **legacy** | `/hetu/security/tableApply` | 默认入口；同 BU 内、参数最简单 |
| **CLC** | `/wxapi/hetu/apply/clc/*` | 跨 BU 申请；需账号开通（`is_clc=true`），字段更严格（结构化理由 + `bu_config_id`） |

`mtdata hetu apply --entry` 三种取值：

- `auto`（**默认**）：先走 legacy；失败时调 `/clc/user/info` 判断是否开通 CLC，若开通则自动降级重试 CLC，否则原样抛出 legacy 错误。
- `legacy`：仅走老入口，失败不降级。
- `clc`：仅走新入口，账号未开通会直接报错。

> **建议**：日常用默认 `auto` 即可，无须关心两种入口。仅当老入口报"非本 BU 表"或类似跨 BU 错误时才会触发 CLC 降级。

---

## apply — 提交权限申请

### 必填 / 常用参数

```bash
mtdata hetu apply <表名...> \
    [-r "<用途说明>"] \
    [-d <有效期天数>] \
    [-t person|proj_prod_person] [-p <项目组>] \
    [--entry auto|legacy|clc] \
    [--bu <bu_config_id>] \
    [--frequency once|low|high] \
    [--deadline YYYY-MM-DD] [--feedback-date YYYY-MM-DD] \
    [--check] [--show-reason]
```

| 参数 | 说明 |
| --- | --- |
| `<表名...>` | 一个或多个表（空格分隔），如 `mart_waimai.dim_date` |
| `-r / --reason` | 简短用途说明。legacy 自动展开成四段式；CLC 展开为结构化字段并自动补齐字数（每段 ≥ 15 字） |
| `-d / --days` | 有效期天数。个人申请默认 90，项目生产账号惯例传 0（永久） |
| `-t / --type` | `person`（个人，默认）或 `proj_prod_person`（项目组生产账号） |
| `-p / --project` | 项目组名（`proj_prod_person` 必填，如 `hmart-waimai`），支持 tab 补全 |
| `-m / --mis` | 申请人 MIS，缺省从 SSO 推导 |
| `-c / --check` | 只检查权限状态，不提交申请 |
| `--show-reason` | 仅打印生成的申请理由（调试用，不真实提交） |

### CLC 入口专属参数

| 参数 | 说明 |
| --- | --- |
| `--entry clc` | 强制走 CLC（跨 BU）入口 |
| `--bu / -b <ID>` | 申请人 BU 身份 ID。缺省时按 `缓存 → 唯一 BU 自动选 → 多 BU 交互/报错` 顺序处理 |
| `--frequency` | 使用频次：`once` 单次 / `low` 低频（默认）/ `high` 自动化高频 |
| `--deadline` | 期望审批完成时间（`YYYY-MM-DD`），默认为今天 + 3 工作日 |
| `--feedback-date` | 预计数据应用效果反馈时间（`YYYY-MM-DD`），默认为今天 + 14 天 |

### 申请类型说明

- `person`：个人申请，临时使用，默认有效期 90 天。**仅当个人已有权限才跳过申请**。
- `proj_prod_person`：项目组个人，用于 ETL/线上服务，惯例永久（`-d 0`）。**仅当该项目组已有权限才跳过**（个人权限不影响项目组申请）。

### 输出字段

成功（单表）：

```json
{
  "table_name": "mart_waimai.dim_date",
  "status": "[Y] 申请已提交",
  "workflow_id": "4006238568",
  "approval_url": "https://data.sankuai.com/hetu/security/approveDetail/4006238568",
  "engine": "Hive"
}
```

CLC 入口额外字段：`"entry": "clc"`、`"bu": "核心本地商业-外卖(8)"`。

多表自动以 table 形式展示，包含 `表名 / 状态 / 引擎 / 工单ID / 入口 / 备注`。

### 状态码

| 状态 | 含义 |
| --- | --- |
| `[Y] 申请已提交` | 已生成工单，可点击 `approval_url` 跟踪 |
| `[Y] 已有权限` | 个人申请且已有权限，自动跳过 |
| `[Y] 项目组 X 已有权限` | 项目组申请且该组已有权限 |
| `[N] 表不存在` | 搜索不到表（检查表名拼写、跨 BU 时尝试 `--entry clc`） |
| `[N] 申请失败` | 提交失败，看 `message` 字段；CLC 失败可能是理由字数不足 |
| `[N] 缺少理由` | CLC 入口必须提供 `-r`（字段有严格字数校验） |

### 示例

```bash
# 最常用：个人申请，自动入口
mtdata hetu apply mart_waimai.dim_date

# 补充用途说明（跨 BU 场景必填，否则 CLC 降级时会缺理由）
mtdata hetu apply mart_waimai.dim_date -r "分析订单趋势"

# 项目组生产账号（永久）
mtdata hetu apply dw.dim_mt_poi -t proj_prod_person -p hmart-waimai -d 0

# 强制 CLC 入口 + 指定 BU
mtdata hetu apply mart_other_bu.tbl --entry clc --bu 13 -r "联合分析跨 BU 用户画像"

# 高频自动化场景
mtdata hetu apply mart_x.fact -r "DAU 报表自动化拉取" --frequency high

# 批量
mtdata hetu apply table1 table2 table3 -r "X 项目数据预研"

# 仅检查不申请（与 hetu check 等价但走 apply 路径）
mtdata hetu apply mart_waimai.dim_date --check

# 调试理由生成（不真实提交）
mtdata hetu apply mart_waimai.dim_date -r "测试" --entry clc --show-reason
```

---

## check — 检查权限状态

```bash
mtdata hetu check <表名...> [-p <项目组>]... [-d|--detail]
```

- 默认：自动获取用户所属项目组并**同时检查个人 + 所有项目组权限**，返回汇总状态。
- `-p / --project`：手动指定项目组（可多次），不再自动拉取。
- `-d / --detail`：展开列出每个权限来源（个人 + 各项目组分别 Y/N）。
- `hetu check` 不按字段核验权限。需要确认某个字段是否授权时，到河图「我的权限」查看该表的字段授权记录。

### 示例

```bash
mtdata hetu check mart_waimai.dim_date              # 自动检测全部
mtdata hetu check mart_waimai.dim_date -d           # 展开权限来源
mtdata hetu check t1 t2 -p hmart-waimai             # 只查指定项目组
mtdata hetu check t1 -p proj-a -p proj-b            # 多项目组
```

---

## search — 搜索表

```bash
mtdata hetu search <表名>
```

返回 `uri / db_url / engine_type` 等元信息。多用于排障——如果 search 都搜不到，apply 必然报"表不存在"。仅走 legacy 入口；跨 BU 表需用 `mtdata datamap table search`。

---

## bu — 管理 CLC BU 身份

CLC（跨 BU）申请要求每次请求携带 `bu_config_id`（申请人 BU 身份）。本工具按 `显式 --bu → 本地缓存 → 唯一 BU 自动选 → 多 BU 交互选择` 的顺序解析。`bu` 子命令组用于手动管理本地缓存。

### bu list

```bash
mtdata hetu bu list
```

调用 `/clc/user/info`，输出当前账号的 `is_clc` 状态与全部 `bu_list`，并标注本地默认 BU。

### bu set

```bash
mtdata hetu bu set <bu_config_id>
```

把指定 BU 写入本地配置（`~/.meituan_local_config.json` 的 `hetu.default_bu`），与当前 MIS 绑定。换账号自动失效。

设置后，后续 `mtdata hetu apply --entry clc` 或 auto 降级到 CLC 时无需再传 `--bu`。

---

## 调试

### HETU_DEBUG 环境变量

```bash
HETU_DEBUG=1 mtdata hetu apply mart_x.tbl --entry clc -r "..."
```

会在 stderr 打印 CLC `apply_permission` 的**完整请求体**和**完整响应体**（JSON 格式），用于排查后端响应结构变化。仅 CLC 入口生效。

> ⚠️ 此模式仍会真实提交工单，需要时记得手工撤回。

### 常见错误

| 错误信息 | 排查 |
| --- | --- |
| `表不存在` | 表名拼写、跨 BU 表请加 `--entry clc` 或 `auto` 触发降级 |
| `当前账号未开通 CLC（跨 BU）申请入口` | `--entry clc` 但账号未开通；改用 `legacy` 或 `auto`，或申请开通 |
| `proj_prod_person 模式必须通过 -p 指定项目组` | 加 `-p hmart-waimai` 等 |
| `当前有多个可用 BU，请通过 --bu 指定` | 非交互终端中要么 `--bu <ID>`，要么先 `mtdata hetu bu set <ID>` |
| `CLC 入口必须提供 --reason` | 加 `-r "<用途>"`，CLC 字段有严格字数校验 |
| `参数错误, 缺少uri` | 工具内部 bug 兜底，更新版本：`mtdata upgrade` |

### 工单跟踪 / 撤回

`apply` 输出的 `approval_url` 直接指向河图工单审批页：
`https://data.sankuai.com/hetu/security/approveDetail/<workflow_id>`

需要撤回工单时打开该链接手动操作。

---

## 非库表权限场景指引

`mtdata hetu` 仅覆盖 **Hive / Doris / MySQL 库表**权限申请（河图体系）。以下场景属于**将军令（jiangjunling）资源体系**，目前不在本 CLI 范围内：

| 场景 | 典型触发 |
|---|---|
| 魔数仪表板 / `bi.sankuai.com` 链接 | 申请查看/编辑/导出仪表板 |
| MTBI 数据集 / `mtbi.sankuai.com` | 申请业务数据集 |
| BI 报表 | 报表查看/订阅权限 |
| 行列鉴权 | 维度级数据访问限制 |
| 主动授权（管理员） | 给某人/项目组直接授权 |
| 续期 / 回收 | 一键续期、撤销权限 |
| 申请管理 | 查我的申请、申请进度、取消申请 |

→ 切到 `jiangjunling-permission-application` skill 处理（基于 `python3 ./scripts <cmd>`，需切到该 skill 的主目录执行；待其改造为 CLI 后将合并进本 ref）。
