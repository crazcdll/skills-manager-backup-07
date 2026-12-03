# 本地工作流与草稿格式

Node.js 24；无需模型 API Key 或第三方 ZIP/Markdown 依赖。Git 读取使用官方 @ee/code-cli 的本人会话并在线 whoami 核验；分支缺省时通过代码平台默认分支接口获得分支名和完整 commit，再读取固定 commit 的 raw 原件。学城使用官方 oa-skills CLI。Git 会话缺失或明确失效时工具最多自动调用一次官方 `code-cli auth login --browser`，不通过其他产品缓存或 SSH archive 降级；权限拒绝、网络失败、身份不匹配不重复登录。工具缺失时提示用户按其环境安装/登录，不猜测凭据。

## 命令

以下 `<skill>` 为当前 Skill 目录，`<work>` 为本次新建的独立本地目录。不要直接写原材料仓库。

```shell
node <skill>/scripts/source-helper.mjs plan --source '<来源URL>'
node <skill>/scripts/source-helper.mjs prepare --request <request.json> --workspace <work>
node <skill>/scripts/source-helper.mjs preview --workspace <work> --draft <draft.json>
node <skill>/scripts/source-helper.mjs status --workspace <work>
```

确认前向用户展示 preview.html，说明其当前待确认项。以下命令只在用户明确确认当前预览后执行：

```shell
node <skill>/scripts/source-helper.mjs confirm --workspace <work> --preview-digest <当前preview_digest> --user-confirmed
node <skill>/scripts/source-helper.mjs package --workspace <work> --output <新的包路径.zip>
node <skill>/scripts/source-helper.mjs validate --package <包路径.zip>
```

`package` 不覆盖已存在的输出。`prepare --resume` 仅恢复冻结来源，不重新读取当前分支或学城最新版本；来源更新请用新任务目录。任务目录内有排他锁，不能并发修改；异常遗留锁须确认前次进程结束后由用户处理，不盲目删除。

## request.json

```json
{
  "schema_version": "source-helper-request/v2",
  "source_url": "https://dev.sankuai.com/code/repo-detail/team/repository/file/detail?path=rules.md&branch=refs%2Fheads%2Frules",
  "selection_type": "file"
}
```

本请求只描述来源读取范围。source_url 支持 dev.sankuai.com 文件/目录地址，以及带 path/branch 的 git/code.sankuai.com 仓库地址。文件详情链接和目录列表链接自动推断 `selection_type`；显式值只能与链接类型一致，或用 `path` 将目录范围收窄到其中一个文件。SSH clone URL 和无查询参数的仓库地址仍需另填 path；显式值不能与链接中的值冲突。branch 可显式单独传入 request；缺少分支时 prepare 读取远端默认分支并冻结，不再要求用户手填。目录选择仅该目录内文件；AGENTS.md/agents.md 在所选根目录作为索引分离。

规则集 name、展示名称、描述、Owner、治理域和适用范围不属于本地转换输入。预览和转换包不会生成这些平台字段，平台导入时由用户填写。

Git 和学城优先使用当前官方登录会话；旧版本仍可在本地 request 中显式填写 actor_mis 以绑定会话，但它不是平台 Owner，也不会写入规则集元信息。学城 source_url 使用真实文档地址，可选 step_version。未指定时工具从官方历史列表选择最高有效 stepVersion 并在来源回执中展示；类型 1 不支持，不降级当前正文。类型 3/7 原件均用历史 data.body 原始字符串；类型 7 尚需真实样本验收，不声称已线上可用。

## 固定单元与草稿

prepare 生成 source.json、sources/ 原件、source-receipt.json、semantic-input.json 和待填写 draft.json。不要改写来源文件、单元标识或字节边界。

草稿顶层：

- schema_version 固定 `source-helper-draft/v1`。
- content 仅包含 documents、rules、coverage、resolutions。
- index_entries 包含 `{document_ref,scene}`。scene 说明哪些任务或变更需要读取该文件，优先沿用来源索引中的完整触发条件。旧草稿可保留 group、name，但不会将它们输出为索引列。没有专门条目的文档使用有材料依据的文档说明；说明未能体现触发条件时，补充条目后再确认。
- open_questions 包含 `{question_ref,message}`，有任何未解决问题都不能确认或封包。

documents/rules 与机器 Schema 相同，唯块 provenance 使用 `{origin,unit_refs,reason}`，不手填 source_spans。每条 rule 都要有 `metadata`，字段对应单条规范 YAML：`ruleType`、`description`、`level`、`ruleTitle`、`ruleVersion`、`severity`、`language`、`framework`。新建 L2 固定 `level: L2`；`ruleSetId` 和 `owner` 是平台导入时才补入的字段，不能在本地包中伪造。缺省 metadata 时工具只为预览生成可追溯的默认值，用户确认前仍可修改。coverage 只写 `{unit_ref,disposition,targets,reason}`，工具从固定单元补 source_ref、范围与 Hash。content 的 schema_version、content_contract、agents_index 由工具生成，不能在草稿中手填。

#### Git 命名修订

Git 新稿使用 `rule-local-content/v3`。文件 basename 取自固定来源，规则号取自与该条规则关联的原文标题（例如 `## DB-037 校验查询条件`），单规则文件也可使用 YAML 开头的 `ruleId` / `rule_id`。不要从正文举例、交叉引用、文件序号、标题里的任意数字猜规则号。将每个原文标题所在单元和对应正文准确纳入该条规则的 coverage。

合规项原样保留；文件使用 2–32 位大写英文分类、两位正序号及 ≤120 字符的小写 ASCII 字母/数字主题，词间可用单个连字符分隔。规则使用自己的 2–32 位大写分类和三位正序号。文件、规则的序号分别在本规则集的同分类中唯一，不要求连续。脚本会报告具体不合规项及冲突双方。用户自改时，等待新 Git 提交后在新目录重新 prepare；不要对旧快照使用 resume。只有用户点选“请助手修订/生成”后，才可以在 draft 顶层添加：

```json
{
  "naming_repairs": [
    {"action":"helper_repair","target_ref":"doc_one","value":"DB-07-index-safety.md","reason":"用户选择由助手修订 database.md"},
    {"action":"helper_repair","target_ref":"rule_two","value":"DB-205","reason":"用户授权为缺号的第二条规则生成编号"}
  ]
}
```

明确从平台收到目标名称/编号占用的反馈时，可在用户授权后用 `platform_conflict` 修订这一项，reason 记录平台退回原因，不得用它覆盖没有冲突的有效原名。每次修改重新 preview，展示原材料、最终文件名、编号、索引和修订决定；全部问题解决且用户确认当前摘要后才封包。两个 confirmed 字段由脚本写入内容摘要，不手填。助手不会改写来源仓库。

#### 主分类选择

新草稿的每个 documents、rules 条目都写 `category_key`（2–32 个大写 ASCII 英文字母）和 `category_name`（1–100 个字符的单行可读名称）。同一规则集同一缩写使用同一个名称。一个文件可收录多个不同主分类的规则；按文件的主要职责选择文件分类，逐条按风险选择规则分类。Git 两种序号均按本地确认稿提交；学城沿用平台分配。不写 `subcategory_key` 或补 `general`。

根据[规范 §4.1/5.1](https://km.sankuai.com/collabpage/2786025690)优先检查与正文匹配的方向。以下是推荐候选，允许自定义缩写和名称：

| 方向 | 推荐分类 |
| --- | --- |
| 后端语言 | JAVA（Java 语言） |
| 通用风险 | DB（数据库）、DEP（依赖管理）、SEC（安全编码）、HA（高可用）、ARCH（架构）、FUND（资金安全） |
| 前端 | LANG（语言与类型）、UI（界面与交互）、STATE（状态管理）、DATA（数据处理）、PERF（性能）、PLAT（平台兼容） |

先读要求及触发条件，识别此条规则主要防止的风险，再给出推荐缩写和可读名称；多个方向交叉时只选一个，关联关系保留在正文。不能仅凭文件名猜测或替用户确认。没有足够依据时在预览列出待确认项。用户可通过对话改分类，之后重新生成预览并确认。新 Git 草稿生成 v3，学城沿用 v2；已封包 v1/v2 仍按原合同和哈希核验，旧未确认草稿应先补主分类再预览。

旧草稿中成对的 `metadata.category` 和 `metadata.status` 会在重新生成预览时校验并从新输出中去掉，不改动草稿和来源快照。新预览需重新确认。已确认的旧包仍可原样校验和渲染，保留原字段、顺序及哈希，无需迁移。

原文块示意（替换真实单元与内容）：

```json
{
  "type": "markdown",
  "text": "固定单元里的原文或唯一匹配摘录",
  "provenance": {
    "origin": "source_extract",
    "unit_refs": ["固定读取器输出的unit_ref"],
    "reason": ""
  }
}
```

Git 可从单个或连续单元唯一匹配精确摘录；工具计算原始字节范围。学城仅从固定历史 JSON 的节点/文本值映射，不以原始 JSON Hash 代替文本验证。多位置相同文本需要缩小单元范围；不得随便取第一个。

生成或用户修改内容需要 origin=agent_generated/user_modified、非空原因和相关 unit_refs。示例块另含 role=good/bad/neutral、language、code、caption。规则至少一个要求 markdown 块；缺少 good/bad 时分别填写 omissions，并在 resolutions 记录用户决定。

每个源单元恰好一条 coverage：included/support 关联本来源文档或规则；support 要说明用途；excluded 没有 targets 且需要原因和 exclusion resolution。每条规则必须被覆盖目标关联。不可识别的学城组件显示为 unsupported，不能默默作为已解析内容纳入；应说明并让用户补成支持的文字来源，或明确排除。

## 预览与确认

短字段逐行显示；正文已提供的同一描述只展示一次。若旧草稿把原文编号单列为首个摘录，预览从冻结 Git 标题核实编号与标题后将其还原到标题行。来源中用 `severity: [强制/建议]` 描述执行级别时只按执行级别解读，不推导 P0–P3。页面统一说明原文摘取，AI 补充和用户修改在对应正文或代码块上单独标识。

同侧相邻代码块放在同一个推荐/错误写法模块中，各自保留语言、说明和代码；中间有正文或切换正反例时按原顺序分组。预览分组不会改变草稿、证据范围或转换包的代码块。

preview 输出正文卡片、单条规范元数据、示例语言与高亮、来源标识、「规则文件 / 触发条件」两列文件索引、排除决定和待确认项。该索引原样写入转换包 AGENTS.md；已确认的旧三列、四列索引仍可读取。规则目录可按编号或标题筛选，确认针对完整内容。HTML 不加载外部资源，用户提供内容经转义；Markdown 为本地受限展示，不是新事实来源。

待确认规则可以暂留 execution_level 为空或暂缺省略原因，preview 会显示校验问题；最终 confirm 必须通过全部校验，不能将暂缺值带入转换包。平台元信息不进入本地 content_digest；平台填写规则集名称、Owner 或适用范围后，按平台流程进行再次校验。

confirm 验证当前内容与已显示 preview_digest 相符，未回复或旧版本确认不能使用。确认记录仅证明本地流程绑定，不是身份签名。package 会重新生成并验证转换载荷、检查确认 Hash、写 STORE ZIP，再解包回读检查；不触发任何平台请求。转换包需在平台填写规则集元信息后才能形成平台标准包。

## 正式 Markdown 的支持边界

形成可审核候选前，本地检查文档/规则标题和正文的输出语义。支持 ATX/setext、CR/LF/CRLF、合法顶层代码围栏、非容器简单缩进代码及常见标题格式/数值与 ASCII 实体。普通无标题结构的 Rule ID 引用和代码示例可保留；如果正文标题会被误认成另一条正式规则，需要用户明确调整后重新确认。

本版本不是完整 CommonMark 实现。原始 HTML 块、标题中的原始 HTML/未知命名实体、引用或列表内部的围栏，以及含容器的缩进代码/标题歧义会给出明确提示。不能为绕过校验自动删改或转义用户已确认内容；应说明具体位置，让用户决定改为明确文字或独立代码块。

Markdown 标题资源预算：ATX/setext 的原始标题文本在任何复杂 inline 正则之前最多允许 2048 个 Unicode codepoint。超限明确拒绝并要求本地整理、重新确认，不截断或改写原文；这不降低普通正文块或代码示例的既有大小上限。中文与 emoji 按 codepoint 计数。

来源失败提示区分认证与权限：401 登录失效返回 SOURCE_AUTH_REQUIRED；403 或代码平台明确的 REPO_GUEST 权限拒绝返回 SOURCE_PERMISSION_DENIED，提示申请访问授权而非反复登录。学城安全屋错误保留经脱敏的明确恢复指引（如“请携带安全屋Token后重试”），不输出票据值、SQL、堆栈或完整原始错误流。

## 职责与确认边界

本 Skill 负责规范接入材料准备；平台校验并进入现有审核流程，发布与下载权限由平台既有流程管理。未明确确认当前预览，不生成 confirmation 或最终包；工具不自动上传或发布，本地内容确认不能替代平台审核。
