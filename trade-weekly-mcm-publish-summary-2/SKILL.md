---
name: trade-weekly-mcm-publish-summary
description: "统计交易前端团队本周 MCM 上线发布情况。按团队成员 MIS 列表查询指定时间范围内（默认上周五到本周四）的 MCM 变更计划，输出带链接的汇总表格和按负责人统计，并提取每个需求的 PRD 和 ONES 链接。**本 skill 被激活（包括仅 @ 引用而不附加任何文字）时，不询问、不等用户补充输入，直接按默认参数执行完整统计流程**。当用户需要查团队本周上线、MCM 发布汇总、谁有发布、上线统计时使用。触发词：MCM 统计、上线统计、本周发布、团队发布汇总、查本周上线、MCM 发布情况、谁有发布、发布汇总、统计下。"

metadata:
  skillhub.creator: "zhangce07"
  skillhub.updater: "zhangce07"
  skillhub.version: "V8"
  skillhub.source: "FRIDAY Skillhub"
  skillhub.skill_id: "122249"
  skillhub.high_sensitive: "false"
---

# 交易前端团队 MCM 上线发布统计

查询团队成员在指定时间范围内的 MCM 变更计划，输出带链接的发布汇总表，并提取每个需求的 PRD 和 ONES 链接。

## ⚡ 直接执行原则（必须遵守）

**本 skill 被激活时立即开始执行统计，无需用户再发任何文字确认。** 无论用户是 @ 引用、发送触发词（如「统计下」）还是仅提及 skill 名称，都视为完整的执行指令：

- 成员列表 → 使用下方默认列表（用户另有指定时除外）
- 时间范围 → 实时计算「上周五 00:00:00 ~ 本周四 23:59:59」（用户另有指定时除外）
- 认证未登录 → 主动发起 `mcm login` 并等待授权后继续
- 禁止回复「需要我做什么」或等待用户补充指令

## 前置依赖

- `mcm-cli` 命令行工具（`mcm --version` 检查，需 >= 0.1.33）
- 已登录（`mcm whoami` 确认认证状态）

### 参考文档

- **mcm-cli 官方 Skill 文档**：https://friday.sankuai.com/skills/skill-detail?activeTab=overview&id=3708
  - 遇到命令参数、输出格式、认证等问题时，优先参考此文档

## 使用方式

skill 激活后直接使用以下默认配置执行（用户显式指定时才覆盖）：
- **团队成员 MIS 列表**：使用下方默认列表
- **时间范围**：默认为「上周五 00:00:00 ~ 本周四 23:59:59」，每次执行前实时计算

### 默认团队成员 MIS 列表

```text
baolilei      鲍立磊
liuxin62      刘欣
liulichao     刘立超
zhangce07     张策
wangyu193     王宇
liyanyan25    李炎炎
huangshuiqing 黄水清
wangshicheng05 王事成
```

## 执行流程

### Step 1: 确定时间范围

默认时间范围为「上周周五 00:00:00 ~ 本周四 23:59:59」。用户可指定其他时间范围。

> **重要：每次统计必须实时执行 `date` 命令获取当前日期，严禁复用同一会话（session）早前统计时获取的日期。**
> 该 skill 常在长期 agent 会话中反复执行，相邻两次统计可能间隔数天甚至数周，直接沿用会话上下文中的旧日期会导致统计范围整体错误。

获取当前日期并计算时间范围（推荐用 Python，避免 `date -v` 隐式语义的跨星期 bug）：

```bash
python3 -c '
from datetime import date, timedelta
today = date.today()
mon = today - timedelta(days=today.weekday())   # 本周一（一周起点）
fri = mon - timedelta(days=3)                   # 上周五
thu = mon + timedelta(days=3)                   # 本周四
print("今天:", today)
print(f"{fri} 00:00:00 ~ {thu} 23:59:59")
'
```

> **不要使用** `date -v-thu -v-fri`：它只在周四~周日运行时正确，周一~周三运行会把统计范围整体提前一周。也不要使用 GNU `date -d "last friday"`：周五当天运行会返回 7 天前。

### Step 2: 查询每人的发布

对列表中每个 MIS 执行：

```bash
mcm plan list --creator <mis> --start "<startTime>" --end "<endTime>" -s 50 -f json
```

- `--creator`：按创建人筛选（仅返回该人发起的计划）
- `--start` / `--end`：时间范围
- `-s 50`：每页 50 条
- `-f json`：JSON 格式输出

> **重要**：MCM 接口的 `--start`/`--end` 实际按变更的创建/更新时间筛选，会把跨周仍在 `RUNNING`/`WAIT_RUNNING` 状态的老变更也返回（其 `planStartTime` 可能在本周之前）。因此**必须在客户端二次过滤**：仅保留 `planStartTime` 落在 `[startTime, endTime]` 区间内的计划。
>
> 过滤逻辑（Python 示例）：
> ```python
> from datetime import datetime
> week_start = datetime.strptime("2026-08-07 00:00:00", "%Y-%m-%d %H:%M:%S")
> week_end = datetime.strptime("2026-08-13 23:59:59", "%Y-%m-%d %H:%M:%S")
> # planStartTime 格式为 "2026-08-12T06:20:00.000+00:00"，取前 19 位并按 UTC+8 解析
> ps = datetime.strptime(item["planStartTime"][:19], "%Y-%m-%dT%H:%M:%S")
> if week_start <= ps <= week_end:
>     keep(item)
> ```
>
> 注意 `planStartTime` 是 UTC（`+00:00`），需按北京时间（UTC+8）对齐后再与本地时间范围比较；或将本地范围换算成 UTC 后比较。两端对齐即可，不必精确到秒。

### Step 3: 查询每条变更的详情，提取 PRD 和 ONES 链接

对每条变更计划，调用详情接口获取 PRD 和 ONES 链接：

```bash
mcm plan detail <planId> -f json
```

从返回的 JSON 中提取：

> **重要：一张 MCM 单据可能包含多个需求**。description 中可能出现多个「需求PRD/Ones」表格行（例如【酒店】10.22上线 一单含 4 个需求），提取时必须用 `re.findall` 遍历全部行，不能只取第一个。多需求单据在 Step 4 的汇总表中直接拆成多行，每需求一行。

> **负责人取自需求块**：每个需求块中有「负责人」行，填写的是该需求真实负责的同学（一单多需求时各需求负责人可能不同，不一定等于单据创建人）。汇总表「负责人」列直接取需求块的「负责人」值。旧模板可能没有该行（无需兜底回退，缺失时显示「—」即可，历史单据不再追溯）。

1. **ONES 链接**：`planContent.onesLink`（直接 URL）或 `planContent.onesIssue`（Issue ID，需拼链接）
2. **PRD 链接**：从 `planContent.description` HTML 中提取，按以下优先级：
   - **优先**：查找表格行 `需求PRD/Ones`，提取同行下一个 `<td>` 中的链接
     - 正则（必须用 `findall` 取全部行，一单可有多需求）：`需求PRD.*?</td>.*?<td[^>]*>(.*?)</td>`，再从每个匹配到的 cell 中提取 `href`
     - 这是最可靠的方式，大部分前端上线模板使用此格式
     - 每个需求块由相邻的表格行组成，按出现顺序配对：「需求PRD/Ones」行 + 「负责人」行 + 「主要改动点&影响范围」行，各自的内容归属同一需求
   - **备选**：若无上述表格行或行内无链接，使用以下启发式规则：
     - 使用正则匹配 `href="(https?://km\.sankuai\.com/(collabpage|page)/\d+)"`
     - 过滤掉模板通用链接（出现在几乎所有计划中的链接）：
       - `2719653030`（交易紧急止损SOP）
       - `2730541093`（上线规范/酒）
       - `2753993729`（餐）
       - `2569577290`（综）
       - `2730136094`（景）
       - `1247807532`（模板链接）
       - `1215929361`（模板链接）
     - 剩余唯一链接中，锚点文字包含「PRD」或链接裸挂在正文中的即为 PRD 链接
     - 若无法确认标题，可用 citadel CLI 查询文档标题辅助判断（需 Node >= 18）：
       ```bash
       oa-skills citadel getSimpleMarkdown --contentId <id> 2>&1 | head -3
       ```

3. **ONES 链接格式**：
   - `onesLink` 有值时直接使用
   - 仅有 `onesIssue` 时拼接为 `https://ones.sankuai.com/ones/product/18762/testdetail/<onesIssue>`
   - 也需在 description HTML 中搜索 `ones.sankuai.com` 链接作为补充，注意 ONES 链接存在多种格式，均需识别：
     - `https://ones.sankuai.com/ones/product/<productId>/testdetail/<issueId>`
     - `https://ones.sankuai.com/ones/product/<productId>/workItem/task/detail/<issueId>`（任务）
     - `https://ones.sankuai.com/ones/product/<productId>/workItem/requirement/detail/<issueId>`（需求）
     - productId 不固定（如 18762、20645 等），不要硬编码

> **注意**：mcm-cli 的 `plan detail` 输出可能较大（几十KB），可重定向到临时文件后用脚本提取关键字段。

### Step 4: 汇总输出

将所有查询结果汇总为以下格式：

#### 汇总表

每张 MCM 单据在主表中占一行或多行：

- **单需求单据**：占 1 行，各链接正常填入
- **多需求单据**（description 中含多个「需求PRD/Ones」行）：**直接在主表拆成多行**，每个需求占 1 行；发布名称填单据名，但需加需求序号或需求名标注区分；同一单据的多行状态、计划时间、MCM 链接相同

| # | 负责人 | 发布名称 | 状态 | 计划时间 | PRD | ONES | MCM |
|---|------|---------|------|---------|-----|------|-----|
| 1 | 张策 | 【酒店】xxx 上线 | ✅ 成功 | 7/29 | [PRD](km链接) | [ONES](ones链接) | [1049847](https://mcm.mws.sankuai.com/#/mine/plan/detail/1049847) |
| 2 | 李炎炎 | 【酒店】10.22上线 — 1.提单页pv埋点参数 | ✅ 成功 | 10/22 10:30 | [PRD](km链接) | — | [1096630](https://mcm.mws.sankuai.com/#/mine/plan/detail/1096630) |
| 3 | 颜怡 | 【酒店】10.22上线 — 2.提单页/境外单详住宿偏好模块 | ✅ 成功 | 10/22 10:30 | [PRD](km链接) | — | [1096630](https://mcm.mws.sankuai.com/#/mine/plan/detail/1096630) |
| 4 | 王宇 | 【酒店】10.22上线 — 3.隐私号弹窗文案 | ✅ 成功 | 10/22 10:30 | [PRD](km链接) | — | [1096630](https://mcm.mws.sankuai.com/#/mine/plan/detail/1096630) |

> **「负责人」列**：直接取需求块的「负责人」行；缺失时填「—」。

> 多需求单据的行序号 `#` 连续编号，发布名称用「单据名 — N.需求简述」格式；需求简述取自对应需求块的「主要改动点&影响范围」描述（同一需求块内，需求PRD/Ones 行与主要改动点行是相邻表格行，按出现顺序配对）。需求无 PRD/ONES 时相应单元格填「—」。

#### 按负责人统计

- 刘立超：2 条
- 颜怡：4 条
- ...

> 按需求的「负责人」聚合（而非单据创建人）。「无发布记录的同学」也按负责人口径标注。

#### 状态映射

| MCM 状态 | 显示 | Emoji |
|---------|------|-------|
| SUCCEED | 成功 | ✅ |
| RUNNING | 执行中 | 🔄 |
| WAIT_RUNNING | 待执行 | ⏳ |
| AUDITING | 审核中 | 🔍 |
| PLANNING | 计划中 | 📝 |
| STOPPED | 已停止 | ⛔ |
| REJECTED | 已驳回 | ❌ |

## 注意事项

1. **无发布记录的同学**：在按人统计中标注「本周无创建发布」
2. **实时获取日期**：每次统计前必须先执行 Step 1 获取当前日期，同一长期会话中不得复用之前统计的日期或时间范围
3. **MCM 链接格式**：`https://mcm.mws.sankuai.com/#/mine/plan/detail/<planId>`
4. **时间格式**：`yyyy-MM-dd HH:mm:ss`，北京时间 (UTC+8)
5. **每页条数**：默认 50 条，若团队成员发布较多可适当调大
6. **跨周变更过滤**：Step 2 必须按 `planStartTime` 在本周区间内做客户端二次过滤，避免把上周及更早创建、本周仍在执行中的老变更计入本周统计
7. **PRD/ONES 缺失**：若某条变更未找到 PRD 或 ONES 链接，该单元格显示「—」
8. **无权限文档**：部分学城文档可能因权限或高密级无法访问，标注「（无权限）」即可
