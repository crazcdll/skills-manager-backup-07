---
name: yx-rules-bootstrap
description: >
  业研编码规范（公司级 L1 + 团队级 L2 双源 + 项目级 L3）仓库接入工具。对给定业务仓库（或其 worktree）：
  公司级——初始化判据（规则索引 + 仓库内官方 skill）不满足则装官方 skill 并按其步骤接入，首次后归官方自更新；
  团队级——**每次进入都同步，双源并行**：① 平台源——经官方 skill mt-code-standards-setup 的 runner 以沙箱模式
  （临时目录落盘）拉取平台绑定的 L2 订阅，规则集文件夹迁入 .mdp/rules/team/；② 知识库源——按仓库所属 L1 团队
  （流程内来自作用域推断，独立调用时查知识库并与用户确认）从知识库仓 {L1}/team-rules/ 同步散文件规则到
  .mdp/rules/team/（diff 先行，无变化零操作）。两组各自生成 AGENTS.md L2 段的 marker 块。
  幂等：公司级判据成立跳过接入、两组团队级均 diff 先行（清单+内容比对，无变化零操作）。
  双入口：① 元析流程内由 yx-repo-scope-bootstrap 在 worktree 创建后（Action 6 后）inline 调用，
  传 worktree 路径与各仓所属团队；② 独立调用，用户传入仓库本地路径。
  项目级存量迁移：检测 .catpaw/rules/ 与 .claude/rules/，编码规则迁入 .mdp/rules/project/（同方向与公司级/平台 L2 同名覆盖、语义去重合并、流程 prompt 原地保留）。公司级更新归官方自更新机制，终态。
  触发词：接入编码规范、规范初始化、rules bootstrap、注入业研规范、初始化 .mdp、同步团队规则

metadata:
  skillhub.creator: "shenyuchen05"
  skillhub.updater: "shenyuchen05"
  skillhub.version: "V1"
  skillhub.source: "FRIDAY Skillhub"
  skillhub.skill_id: "158591"
  skillhub.high_sensitive: "false"
---

# yx-rules-bootstrap — 业研编码规范（公司级 + 团队级双源 + 项目级）仓库接入

**Announce at start:** "我正在使用 yx-rules-bootstrap 为仓库接入业研编码规范（公司级 L1 + 团队级 L2（平台 + 知识库））。"

> 公司级是元析侧的编排壳：接入步骤**委托官方 skill `mt-java-standards-setup`**（业研维护，Friday skillhub id 108658）执行，元析不复述其步骤逻辑，官方升级（V5→V6）时零改动。团队级是元析本体实现，**双源并行**：**平台源**经官方 skill `mt-code-standards-setup`（Friday skillhub id 141006，**用户级安装**）的统一 runner 以**沙箱模式**拉取——runner 按仓库 git origin 判定平台身份（`--repo-root` 只读 origin，worktree 共享 origin 同样适用），落盘重定向到临时目录（`--output-dir`），业务仓**永不出现**平台 manifest 与受管文件契约；**知识库源**仍是知识库仓各 L1 目录下 `team-rules/`。两级的关键不对称：公司级有官方懒更新兜底（首次初始化后可零操作），团队级（两源）没有任何自更新机制，**元析每次进入该仓就是它的更新时机**。

> 团队级在业务仓 `team/` 下的**形态分权**（结构性区分，清空/删除各按形态管辖，互不误伤）：**子目录 = 平台组**（规则集文件夹，如 `adp-billing-l2-standard/`，源在编码规范管理平台的仓库订阅绑定，`auto_follow_latest` 跟随最新 Release）；**散文件 = 知识库组**（直接子层 `*.md`，源在知识库仓 `{L1}/team-rules/`）。两个源的维护面都收敛到极限：知识库规则只需在知识库仓加/改/删规则文件本身；平台规则只需在编码规范管理平台改规则集/订阅/发 Release——都不需要维护任何索引或登记表，L2 索引行由同步时自动生成（平台组逐条解析规则小节+行号，知识库组从 front matter 生成）。

## 输入与入口

| 入口 | 调用方 | 输入 |
|------|--------|------|
| 流程内 | `yx-repo-scope-bootstrap` Parent inline（Skill 工具），Action 6 worktrees 完成后、Action 7 前 | `worktree_specs[]`：每项含 `worktree_path`（绝对路径）与 `team`（该仓所属 L1 团队名，取自作用域确认的 `selected_domains[]`/`active_repos[]` L1 ownership，已过知识库 L1 白名单校验） |
| 独立调用 | 用户显式触发 | `repo_path`（业务仓库本地路径；主仓或 worktree 均可，可多个），可选 `team`（用户直接指定 L1 团队名） |

多仓处理结构：**Phase 1 与 Phase 7 为轮次级（全体仓共享一次），Phase 2-6 按阶段推进——每个 Phase 内逐仓串行，该 Phase 对全部仓处理完才进下一 Phase**（即：2 判完全部仓 → 3/4 接入全部未初始化仓 → 5 拉取全部仓 → 6 同步全部仓；Checklist 按编号线性行进，天然如此）。**跨 Phase 降级守卫**：某仓在某 Phase 失败只标记该仓该组降级，后续 Phase 对该仓其余组照常执行（如仓 X 公司级接入失败，5/6 仍拉取其团队级）——禁止因一组失败在后续 Phase 整体跳过该仓。Phase 7 在全部仓的 2-6 完成后执行（阶段推进下按构造成立）——7a 前置筛选 → 7b 一仓一 subagent 并行迁移 → 7c 聚合。单仓场景 7b 退化为发 1 个 subagent（行为等价）。执行工具分权：主控 inline 执行 Phase 1-6、7a、7c、8；仅 Phase 7b 允许 Task 工具 fan-out。

平台组拉取只依赖仓库身份（git origin → 平台订阅），与团队归属无关，两种入口下均无额外用户交互。

## 范围（本期）

- **做（公司级 L1）**：首次接入（`.mdp/rules/company/java/` 规则文件 + L1 索引 + 根目录指针 + 官方 skill 装入仓库）；初始化判据不满足时重新接入（幂等覆盖）；首次后版本新鲜度归官方自更新，本 skill 不比版本
- **做（团队级 L2 · 平台源）**：每次进入该仓都执行——沙箱拉取平台绑定的 L2 订阅 → diff 先行（无变化零操作）→ 规则集文件夹迁入 `.mdp/rules/team/` + 生成 L2 索引平台组 marker 块。源：编码规范管理平台（订阅绑定 + auto_follow_latest）
- **做（团队级 L2 · 知识库源）**：每次进入该仓都执行——确定所属 L1 团队 → diff 先行检测变化，无变化零操作；有变化才清空重拷 `.mdp/rules/team/` 的散文件并重新生成 L2 索引知识库组 marker 块。源：`bizad_ai_yuanxi_knowledge` 仓各 L1 目录下 `team-rules/`（纯规则文件目录，无索引无登记表）
- **做（项目级 L3 存量迁移）**：轮次级检测（Phase 7，全体仓 2-6 完成后统一执行）——`.catpaw/rules/` 或 `.claude/rules/` 有编码规则且 `project/` 为空的仓进待迁移清单，一仓一 subagent 并行逐文件判定分类后迁入 `project/`；`project/` 已有内容则跳过（L3 归 owner 自维护）
- **不做（永不做）**：不审查代码、不自动 commit、不改 `work_status.json`（产物清单只输出到会话，不落盘元析 artifacts）。`.catpaw/` 下非 rules 内容永不动。不向业务仓写入任何平台管理元数据（manifest/受管契约）。

## Checklist

> Phase 编号为流程顺序，中间产物不校验、不复验——校验逻辑要么在官方 SKILL.md 里（以它为准），要么不需要（重新接入天然幂等覆盖）。

### Phase 1: 环境前置检查（每轮执行一次）

1. **确认 mtskills CLI 可用**：
   ```bash
   mtskills --version
   ```
   失败 → 尝试安装：`npm i -g @mtfe/mtskills --registry=http://r.npm.sankuai.com`；仍失败 → **公司级整体降级**（见失败语义），本轮不接入公司级，不阻塞元析主流程（团队级两组不依赖 CLI，仍可执行）。
2. **确认 Node ≥ 24**：
   ```bash
   node --version
   ```
   解析主版本号 <24 → **平台组降级**（知识库组不依赖 Node，照常执行）。注：官方 runner 自身 engines 仅要求 ≥18，此处为元析侧的更严卡控门槛。
3. **确认用户级 mt-code-standards-setup 可用**：检查 `~/.claude/skills/mt-code-standards-setup/scripts/sync-effective-rules-with-sso.mjs` 存在；不存在 → 在 `$HOME` 下执行一次：
   ```bash
   cd "$HOME" && mtskills i mt-code-standards-setup
   ```
   （mtskills 按 cwd 决定安装层级——在 `$HOME` 执行才落用户级 `~/.claude/skills/`；**与 mt-java 相反，那个必须在目标仓内执行**。该 skill 自带 node_modules，装进业务仓会污染业务 git，必须用户级）安装后复查文件仍不存在 → **平台组降级**，知识库组照常。

### Phase 2: 逐仓公司级幂等判断

4. **公司级初始化判据（两项同时成立才算已初始化）**：
   - `{path}/.mdp/rules/AGENTS.md` 存在
   - `{path}/.claude/skills/mt-java-standards-setup/SKILL.md` 存在（官方 skill 在仓库内——gitignore 了 `.claude/` 或提交遗漏都会导致缺失）
   - `.mdp/rules/` 三层目录（`company/java/`、`team/`、`project/`）作为辅助判据一并检查

   **两项主判据都成立** → 公司级已初始化，跳过 Phase 3/4。公司级版本更新不归本 skill 管——仓库内 `.mdp/rules/AGENTS.md` 的「规范自更新」段（读取超 7 天触发 mtskills pull + 版本比对）自洽闭环。
   **任一不成立** → 未初始化（或结构残缺），走 Phase 3/4 重新接入。目录在位但索引/skill 缺失的部分状态不单独修复——重新接入走官方 skill 的路径判断（`.mdp/` 存在 → 路径 A 合并语义，`.mdp/` 不存在 → 路径 B 新建）自然兜住，避免元析侧长出一套和官方语义并行的修复逻辑。

   注意：**团队级不参与初始化判据**——无论公司级是新接入还是已初始化跳过，每个仓每次都要走 Phase 5（平台组）与 Phase 6（知识库组）同步（两级都没有自更新机制，本 skill 每次进入就是更新时机）。

### Phase 3: 安装官方 skill 到仓库（仅未初始化仓）

5. **在仓库根（worktree 根）执行安装**（注意：必须在目标仓库目录内执行，`mtskills i` 按当前目录决定安装层级，装到 `{repo}/.claude/skills/`；**不要**在 home 或 workspace 目录执行，那会装到用户级，破坏官方自更新链路的仓库相对路径依赖）：
   ```bash
   cd "{worktree_path}" && mtskills i mt-java-standards-setup
   ```
   - 安装失败（SSO/网络）→ 重试一次；仍失败 → 该仓降级（见失败语义），继续下一仓。
   - 安装后校验：`{worktree_path}/.claude/skills/mt-java-standards-setup/SKILL.md` 存在。

### Phase 4: 按官方 skill 执行接入（仅未初始化仓）

6. **Read 官方 SKILL.md 并按其步骤执行**：`Read {worktree_path}/.claude/skills/mt-java-standards-setup/SKILL.md`，以其「接入步骤（首次）」为准，在该仓库根执行。官方 skill 何时装好、路径 A/B 怎么判断、索引怎么合并、根目录指针怎么融合、`.gitignore` 怎么检查、结束后提示什么——**全部以官方 SKILL.md 为唯一权威，本 skill 不复述、不复验、不补充**（官方 skill 会迭代，复述即漂移源）。
   - 官方步骤中的「停下询问负责人」类交互（如路径 A 冲突处理）：流程内入口时向用户 AskUserQuestion 呈现两版差异；独立入口时同样询问。
   - 官方 skill 执行完成即视为接入完成，本 skill 不做额外产物校验。
   - 公司级终态（本 skill 依赖的形态契约）：L1 平铺在 `.mdp/rules/company/java/*.md`（29 文件），`.mdp/rules/AGENTS.md` 三层骨架 + 「规范自更新」+「规范查阅流程」段 + L1 静态索引表，根目录 AGENTS.md/CLAUDE.md 指针。后续 Phase 只在此形态上叠加，不改写。

### Phase 5: 平台级 L2 同步（每仓每次，沙箱模式）

平台 L2 的源是编码规范管理平台的**仓库订阅绑定**：平台按仓库身份（git origin 归一化的 canonical_key）查库决定该仓订阅哪些 L2 规则集，`auto_follow_latest` 自动跟随最新 Release——元析侧零登记表、零硬编码映射。本 Phase 经官方 runner 拉取，**全程不向业务仓写入平台管理元数据**（manifest 只在沙箱存活，读完即删）。

7. **沙箱拉取**（在任意目录执行均可；repo-root 传目标仓/worktree 绝对路径）：
   ```bash
   TMP_PLAT="$(mktemp -d)"
   node ~/.claude/skills/mt-code-standards-setup/scripts/sync-effective-rules-with-sso.mjs \
     --repo-root "{worktree_path}" \
     --output-dir "$TMP_PLAT" \
     --domain backend --stage coding --execution-agent claude
   ```
   - **默认 public 传输**（匿名公开分发，零交互、零 SSO 票据依赖，适合流程内自动化）——不传任何 direct/SSO 参数。已实测：public 模式下平台 L2 正常下发。
   - `--output-dir` 是沙箱模式的关键：产物落 `$TMP_PLAT/.mdp/rules/`（`company/`、`team/java/<规则集>/`、`.mt-effective-rule-bundle.json`），业务仓不被触碰。worktree 同样适用——runner 只读 `--repo-root` 的 git origin 判定平台身份，不复制仓库内容。
   - runner 失败（网络/服务未就绪/参数错误）→ 该仓平台组降级（仓内旧版原样保留），`rm -rf "$TMP_PLAT"` 收场，继续 Phase 6/7，**不阻塞知识库组**。
8. **解析拉取结果**：读 runner 结束时打到 stdout 的 JSON receipt，取 `authentication_mode`、`delivery_mode`（`l1_l2`/`l1_only`）与 warnings；stdout 解析失败时以文件系统实况兜底（`$TMP_PLAT/.mdp/rules/team/java/` 下有无规则集目录）。
   - `delivery_mode: l1_only` → 平台对该仓无 L2 分发（未订阅，或该团队 L2 非公开分发）：仓内无既有平台组 → 正常跳过（不算失败）；仓内已有平台组文件夹 → 按第 9 步的对齐语义清理（订阅被取消的残留）。汇总中注明「平台无 L2」；若用户语境表明该团队在平台有规则集却拉不到（疑似非公开），提示可独立调用以 direct 传输补拉（CIBA 大象确认为阻塞交互，流程内不做）。
9. **迁入与对齐（diff 先行，无变化零操作）**：沙箱布局为 `team/java/<规则集>/`（java 为 `--domain backend` 决定的中间层，frontend 时为 fe）——**迁入时剥离中间层**，规则集文件夹直接落 `team/` 下：
   - 沙箱有、仓内同路径逐文件 diff 全一致 → 该规则集零操作
   - 沙箱有、仓内缺失或有内容差异 → 以沙箱为准拷入 `{path}/.mdp/rules/team/<规则集>/`
   - 仓内有、沙箱没有的平台组子目录 → 删除（订阅取消的残留；只删平台组子目录，team/ 散文件与本机制无关）
   - 迁入的规则集文件夹是**部署副本**：本地手改会被下轮同步覆盖，改平台规则去编码规范管理平台改
10. **生成 L2 索引的平台组 marker 块**（`.mdp/rules/AGENTS.md`，逐条解析、带行号锚点）：
    - 解析沙箱内平台 L2 规则文件：按 `## ` 小节切分（文件头 `# ` 不算小节），每节从 `- 稳定标识：` 行提取规则 ID，节标题作名称，「规则要求」段的「适用于」句作触发场景，记录小节起止行号。**一个文件可含多条规则**（多规则单文件是平台规则集的常见组织形态），逐条各生成一行。
    - 索引行格式（**路径以仓库根为基准**，与 L1/L3 行同一基准——`.mdp/rules/team/…` 形态；带行号锚点，子 Agent 召回时按行范围精准摘小节不必读全文。**禁止用相对 `.mdp/rules/` 的路径**：索引表内基准不统一会同时破坏 AI 路径解析与下游 `engineering_rule_sources.is_engineering_rule_source` 的 `/.mdp/rules/` 前缀识别，导致 ER 校验链断链）：
      ```markdown
      <!-- yx-rules:platform-l2 | release: {release_id} -->
      > 本组编号体系（如 CQ/PROC/SEC 三位数）独立于 L1 公司级（两位数），`SEC-001` 与 L1 `SEC-01` 无关。

      | 名称 | 触发场景 | 路径 |
      |------|----------|------|
      | `CQ-001 金额精确表达` | 金额/余额/费率计算，禁止 double 中转 | `.mdp/rules/team/adp-billing-l2-standard/CQ-01-fund-00.md#L7-L34` |
      | …（每条规则一行，单文件多规则则多行同路径不同行号） |
      <!-- /yx-rules:platform-l2 -->
      ```
    - marker 外内容（含知识库组 marker 块）一律不碰；平台组每次全量重写自己 marker 块内的内容。L2 段若为旧版形态（无任何 `yx-rules` marker，含 `_暂无团队级规范_` 占位）→ **一次性整段升级为双组骨架**（平台组块 + 知识库组块），升级仅发生在旧→新形态转换那一轮，此后稳态只动 marker 块内；升级时同步把 L2 段引导行从官方单源措辞（「由团队在 `.mdp/rules/team/` 下维护」）更新为双源说明：`> 双源：规则集子目录 = 平台订阅（编码规范管理平台，auto_follow_latest）；散文件 = 知识库团队规则（知识库仓 {L1}/team-rules/）。同名规范以更高层级为准。`
    - **双组骨架的知识库组空态占位**：骨架中的知识库组块固定写入 `_暂无知识库团队级规则_` 占位（对齐官方模板 `_暂无团队级规范_` 空态风格——显式声明「该组暂无规则」优于空缺，避免读者误判索引缺失）。知识库源为空、Phase 6 跳过时该占位原样保留：**这是预期空态而非缺陷，不要删除**；团队往知识库仓写入规则后，下轮同步自动替换为索引表。两个 marker 块（HTML 注释形态，渲染不可见）是双组分段幂等重写的稳定锚点——平台组与知识库组各自只重写自己块内内容、永不越界，锚点必须始终存在，即使组内容为空。
    - 行号自洽性：内容不变 → diff 零操作 → 索引不重生成；内容变 → 必重拷并重生成，行号随内容重算——两态都不会产生行号漂移。
    - 规则引用了精简 L1 不存在的条目时（如 CQ-014 引用「L1 HA-S004」）在组内备注一行，防 AI 空找。
11. **L1 新鲜度信号（只读不写）**：沙箱 `company/java/*` 与仓内平铺 `.mdp/rules/company/java/*` 同名文件逐字节 cmp——全部一致则静默；有差异输出 ⚠（git master 频道与平台 release 频道出现分叉，指示官方 skill 或平台侧有单边更新），**本 skill 不据此改写公司级**（L1 归官方机制）。
12. **清理沙箱**：`rm -rf "$TMP_PLAT"`。

### Phase 6: 知识库团队级 L2 同步（每仓每次都执行，与公司级是否新接入无关）

知识库规则源在知识库仓 `bizad_ai_yuanxi_knowledge` 各 L1 目录下的 `team-rules/`——**纯规则文件目录，无 INDEX、无登记表**（维护者只在这里加/改/删 `*.md`）。规则文件格式镜像公司级：front matter（含 `description`——开头写触发场景）+ 正文按 `### 规则编号` 小节组织。

13. **确定该仓所属 L1 团队**：
    - **流程内入口**：直接取入参 `worktree_specs[].team`（来自作用域确认的 L1 ownership，已过白名单校验，无需再查）。
    - **独立调用入口**：
      - 用户已传 `team` → 直接用。
      - 未传 → 查知识库：检索各 L1 的 `overview/代码结构.md` 仓库职责表（及 L1 `overview/仓库地图.md`），以仓库名/`git remote origin` URL 为键匹配。
        - **唯一命中** → AskUserQuestion 向用户确认："仓库 X 推断属于团队「Y」，确认按该团队同步团队级规则？"（选项：确认 / 换团队 / 跳过团队级）
        - **多命中/查不到** → AskUserQuestion 列出候选团队（多命中时列出全部命中项 + 常见相关团队），由用户选定；用户也可选择跳过团队级。
        - 用户确认/选定的团队名为准——不静默推断，不静默跳过。
    - 本 Phase 的团队确认只管辖知识库组；平台组（Phase 5）按仓库订阅走，不参与此确认。
14. **定位知识库仓**：优先复用元析流程已 clone 的知识库仓（`wiki_local_path`）或本机标准 clone 位置；找不到时按 git URL clone 到临时目录，用完即删。知识库仓只读，不写、不 commit。
15. **读取团队规则源并同步（diff 先行，无变化零操作）**：
    - `{knowledge_repo}/{L1目录}/team-rules/` 不存在，或目录里除 README.md 外没有任何规则 `*.md` 文件 → **正常跳过，不算失败**：输出 `{repo}: 团队「{L1}」暂无团队级规则，跳过知识库组`。知识库组 marker 块维持现状——已有空态占位（`_暂无知识库团队级规则_`）则原样保留，不删除不改动。各 L1 的 team-rules/ 目录已预建（含 README 使用说明），团队往里写第一条规则 `*.md` 即自动生效。
    - 存在规则文件 → 先做**变化检测**，再决定是否动手：
      - 变化检测（纯读操作）：① 源目录规则文件清单（`*.md`，排除 README.md）与 `{path}/.mdp/rules/team/` **直接子层散文件**清单比对（平台组子目录不参与本组清单）；② 逐文件 `diff` 内容；③ `.mdp/rules/AGENTS.md` 的知识库组 marker 块状态（存在且与源一致）。**三项全部满足** → 无变化，输出 `{repo}: 团队级规则已是最新（N 条），知识库组零操作结束`。
      - 有任何变化（新增/删除/内容差异/知识库组 marker 缺失或过期）→ 执行同步：
        - 清空 `{path}/.mdp/rules/team/` 的**散文件**（直接子层 `*.md` 与 `.gitkeep`——有真实规则后就不再需要占位）；**子目录（平台组规则集文件夹）一律不碰**
        - 拷入 `{knowledge_repo}/{L1目录}/team-rules/` 下的全部规则文件（`*.md`，排除 README.md；**覆盖型规则**——与公司级文件完全同名、用于按 L2>L1 压住公司版的文件——原样拷入，同名正是覆盖机制生效的前提）
        - 生成/重写 L2 索引的**知识库组 marker 块**：读取每个规则文件的 front matter（名称取文件名去扩展名，触发场景取 `description` 开头摘要），拼成索引表（格式镜像 L1 段：名称/触发场景/路径，路径指 `.mdp/rules/team/`；**按语义域分组**——与公司级 L1 段分类方式一致，每个语义域一个粗体分组标题 + 各组一张表，自扩语义域按同风格命名，分组依据为文件名分类码），整块写入：
          ```markdown
          <!-- yx-rules:knowledge-l2 -->
          …（知识库组索引表）
          <!-- /yx-rules:knowledge-l2 -->
          ```
          只重写本 marker 块内的内容；front matter、「规范自更新」「规范查阅流程」、L1 段、平台组 marker 块**一律不动**（官方更新流程只动 L1，平台组归 Phase 5，元析只动两个团队级 marker 块与 L3 段，三方互不干扰）
        - 有 diff → 计入该仓改动清单
    - 覆盖语义：业务仓库内 team/ 散文件与 AGENTS.md 知识库组是部署副本，本地手改会被覆盖——源在知识库仓，改规则去源改。

### Phase 7: 存量规则迁移（轮次级阶段，所有仓的 2-6 完成后统一执行）

迁移目标：仓库根下 `.catpaw/rules/` 与 `.claude/rules/` 里的**编码规则**，迁入 `.mdp/rules/project/`（L3 项目级）。此为通用能力——任意新仓库首次被本 skill 处理时自动完成，不限于特定仓库。本 Phase 分三段：**7a 主控筛选 → 7b 一仓一 subagent 并行迁移 → 7c 主控聚合**；第 16-19 步按顺序构成完整迁移规范：第 16 步是 7a 的筛选判据，第 17-19 步是 7b 中 subagent 的执行规范（判定标准、命名规则、索引联动语义全部在此，subagent 照此执行）。

**7a 前置筛选（主控，bash 级，对全部仓一次跑完）**——判据见第 16 步：

16. **迁移条件检测（幂等判据）**：`.catpaw/rules/` 或 `.claude/rules/` 存在且有 `*.md`，**且** `.mdp/rules/project/` 为空（只有 `.gitkeep` 或无文件）→ 进待迁移清单。project/ 已有内容 = 已迁移过或 owner 已自维护 → 整仓排除（后续 owner 自维护，本 skill 不再触碰 L3）。两处 rules 都不存在 → 无可迁，排除。**筛选结果 = 待迁移仓清单**（通常 0~N 个）；清单为空 → 跳过 7b/7c 直接进 Phase 8。每仓的迁移判定与执行成本集中、无跨仓依赖，这正是迁移段可并行的结构性依据。

**7b 并行迁移（一仓一个迁移 subagent，Task 工具 fan-out 同时发出；单仓场景发 1 个）**——subagent 契约：

- **输入（主控组装，一次性给足，subagent 自洽执行不回问）**：① 仓绝对路径（`worktree_path`）；② 两个源目录的 `*.md` 文件清单；③ 比对基准说明——同方向比对对象为本仓 `.mdp/rules/company/java/` 与 `.mdp/rules/team/` 下**实际存在**的规则文件（以仓内现状为准，公司级随官方迭代、平台组随订阅变化，主控不传静态清单）；④ 本 Phase 第 17-19 步执行规范全文
- **行为**：完全按第 17-19 步执行（逐文件判分类 → 同方向比对 → 语义去重合并 → 按官方格式重写 → L3 索引联动 → 根目录收口 → 精确删除已迁源文件）
- **输出（固定结构回执）**：① 迁移清单（第 18 步表格原文，含跳过项及依据）；② 改动文件清单（新增/修改/删除路径列表）；③ `status: done / fail(原因)`
- **失败语义**：一个 subagent 失败只标记该仓迁移降级（skip + 原因），不影响其他仓的 agent；源文件无损保障——执行序先写 project/ 再删源文件，删源是最后一步，agent 中途失败时源文件保持原样、下轮重试（幂等判据仍在）
- **并行收益依据**：迁移核心耗时在逐文件 Read + 语义方向比对（LLM 判断），各仓互不依赖，总耗时从「各仓之和」降为「≈ 最慢一仓」；主控上下文不再承载逐文件判定细节，只收摘要回执

第 17-19 步执行规范（7b 中 subagent 按此执行）：

17. **逐文件读内容、判定分类**（这是迁移的核心判断，必须 Read 每个文件的完整内容，禁止只看文件名）：
    - **跳过：非编码规则**——CatPaw 流程 prompt（特征：front matter description 含「当模型call」「作为新任务流程」「prompt」、正文是 Role/执行步骤/阶段指令）原地保留不迁；工具使用说明、模板类文档同理。判定标准就一条：**「约束写代码时的行为」才是编码规则**。
    - **同方向判定**：与 `.mdp/rules/company/java/` 下**当前已落的公司级规则**及 `.mdp/rules/team/` 下**平台组规则文件**逐个比对语义方向（如线程池规则 ≈ HA-07、SQL 规则 ≈ DB-02、日志 ≈ JAVA-06、资金幂等 ≈ 平台组 CQ-003）——方向相同即认定「同内容」，不要求条目粒度一致。比对基准取仓库现状（公司级规则集随官方迭代增减、平台组随订阅变化，比对时以本仓实际文件为准）。
    - `.catpaw/rules/` 与 `.claude/rules/` 内部**同方向的文件对**（如两处都有 mafka 规则）先做语义去重合并：保留约束并集，冲突取更严格/更近版本，仓库特定值（appkey/路径/工具类）以本仓为准。
18. **输出迁移清单（无需用户确认，输出后直接按第 19 步执行）**，格式：
    ```text
    {repo} 存量迁移清单（判定依据逐条可追溯）：
    | 源文件 | 处置 | 依据 |
    | .claude/rules/mafka-rule.md | → MQ-01-消息队列使用规范.md（合并 .catpaw 同方向版） | 语义去重：两版约束并集 |
    | .claude/rules/ddd-design-rule.md | → ARCH-01-DDD分层规范.md | 公司级与平台组无此方向，新命名 |
    | .claude/rules/threadpool-rule.md | → HA-07-JVM与线程池高可用规范.md | 与公司级 HA-07 同方向，同名覆盖（保留本仓 AsyncTaskThreadPoolUtil 等特有约束） |
    | .catpaw/rules/元析启动.md | 跳过（原地保留） | 流程 prompt，非编码规则 |
    ```
19. **执行迁移**（subagent 按清单立即执行）：
    - 每个目标文件按官方同构格式重写：front matter（`ruleType: Model Request` / `description` 开头写触发场景 / `category: 项目编码规范` / `priority`）+ 正文 `### {编号} [强制/推荐]` 小节 + good case——**内容重组而非原样搬运**（原文件散乱的条目收进小节体系；语义合并的写并集）
    - 命名严格执行统一规范：与公司级同方向 → **与公司级文件完全同名**（L3 压住 L1，项目特有约束保留）；与平台组规则同方向 → **文件名以平台规则的稳定 ID 起头**（如 `CQ-002-xxx.md`，进入 L3>L2 同名比较压住平台版）；两者皆无的方向 → `{大写语义域}-{两位序号}-{名称}规范.md`（语义域可自扩 ARCH/MW/TEST 等）；同一仓库内多个同方向合并为一文件
    - **同步维护 L3 索引**：把迁移产出的条目写入 `.mdp/rules/AGENTS.md` 的 L3 段（替换 `_暂无项目级规范_` 占位，格式同 L1/L2 索引表）——L3 索引同样从 front matter 自动生成，**同样按语义域分组**（分类码相同的归一组，分组方式与公司级 L1 段完全一致；覆盖型规则归入被覆盖规则所属语义域分组）
    - 迁移完成后：**只删除已迁移清单内的源文件**（逐个精确删除，禁止 `rm *.md` 通配——rules 目录里可能混有判定跳过的流程 prompt 等留守文件）；源文件清空的 rules 目录删除目录本身，仍有留守文件的保留目录；`.catpaw/` 与 `.claude/` 下的其他内容（templates、ai-framework、arch-test、auto-review、skills、settings 等）**一律不动**
    - **收口根目录索引（收敛到总索引，防死链与误伤）**：迁移后根 CLAUDE.md / AGENTS.md 中指向旧 rules 路径的规范索引/任务路由表**逐条处理**——指向已迁移规则文件的条目**统一收敛为「编码规范总索引 → `.mdp/rules/AGENTS.md`（L1 公司级 + L2 团队级 + L3 项目级）」一行**，禁止逐条改指具体 project/ 文件：按任务匹配具体规则的导航已由 `.mdp/rules/AGENTS.md` 各层索引表的「触发场景」列承载，根目录逐条维护必然两处重复、随迭代漂移。总索引行已存在则不重复添加。行内同时含非规则指向的（如「本文档」「`ai_doc/`」）保留该行、仅去掉规则文件指向；**留守文件（流程 prompt/导航/未迁内容）的条目保持原路径不动**；禁止整段删除式收口（会把留守文件的引用一起抹掉，导致其无人可达）
    - 产物计入该仓改动清单（含删除的 rules 目录）——该清单由 subagent 回执返回

**7c 聚合（主控）**：收齐全部 subagent 回执后，按仓合并迁移清单与改动清单，生成轮次级迁移结果表；任一 agent 未返回即视为该仓 fail（超时语义与 Task 工具一致）。聚合结果作为 Phase 8 汇总中「项目级」行的数据源。

### Phase 8: 输出与收尾

20. **逐仓汇总输出接入清单（不 commit）**——「项目级」行数据源为 7c 聚合结果，其余行为各 Phase 逐仓处理时的暂存记录，示例：
   ```text
   ✅ {repo}: 业研规范接入完成
      公司级: 新接入（skill V5）/ 已初始化跳过 / 重新接入 / 降级（原因）
      平台L2: 同步 N 条（{规则集名}，release {id}）/ 无订阅跳过 / 已是最新零操作 / 订阅取消清理 M 个规则集 / 降级（原因）
      团队L2: 同步 N 条规则（{L1}）/ 团队暂无规则，跳过 / 已是最新 / 用户跳过
      项目级: 迁移 N 条规则（含合并 M 对、跳过 K 个流程 prompt）/ 已迁移跳过 / 无可迁跳过
      改动: .mdp/rules/{company,team,project}/, .mdp/rules/AGENTS.md, [删除: .claude/rules/, .catpaw/rules/], [新接入时: 官方skill, AGENTS.md, CLAUDE.md]
      信号: [⚠ L1 分叉：git master 与平台 release 不一致 N 文件]（仅异常时输出）
      提示: 以上改动请随本次需求分支一并 commit（勿单独提交）
   ```
   - 流程内入口：接入改动留在 worktree 分支，随业务 PR 提交；不写 `work_status.json`、不写元析 artifacts。
   - 独立入口：列出 `git status --short` 概览，提示用户自行 review + commit（可建议 commit message：`chore: 接入业研 Java 编码规范（L1+L2双源+L3迁移）`）。

## 失败语义（统一）

- **降级不硬停**：本 skill 任何失败（CLI 不可用、安装失败、官方 skill 执行中的环境性失败、Node/平台 runner 前置不满足、平台拉取失败、知识库仓不可用）→ 该仓对应组标记 skip + 原因，输出 ⚠ 提示行，**不阻塞元析主流程**（规范接入是增强能力，不是需求交付的前置条件）。公司级与两组团队级独立降级：任一组失败不影响其余组照常执行。
- 流程内入口时，全部仓全部组失败也仅输出汇总警告，不触发 bootstrap 的 hard-stop 语义。
- 官方 skill 内的「询问负责人」交互、Phase 6 独立调用的团队确认交互除外——那不是失败，是必须的用户决策点。

## 硬性约束

- **不自动 commit**：任何入口下都不执行 git commit/add，只提示（业务仓库与知识库仓都不 commit）。
- **不重复实现官方逻辑**：规则文件内容、索引模板、查阅流程、自更新机制、接入后的产物校验全部以官方 SKILL.md 为准；公司级本 skill 只做编排，不复述官方步骤、不做额外校验。平台 L2 拉取**委托官方 runner**（mt-code-standards-setup 的 sync-effective-rules-with-sso.mjs），本 skill 不复述其请求/校验/落盘逻辑，只消费其沙箱产物与 stdout receipt。官方 skill 升级后接入行为自动跟随，元析零改动。
- **安装层级分权**：`mt-java-standards-setup` 只装仓库级（目标仓 `.claude/skills/`，自更新段读仓库相对路径）；`mt-code-standards-setup` 只装用户级（`~/.claude/skills/`，自带 node_modules，进业务仓会污染业务 git）。绝不装错。
- **沙箱纪律（平台组）**：平台拉取必须 `--output-dir` 到临时目录，manifest 与平台受管文件契约（`.mt-*.json`、`company/java/<规则集名>/` 布局）**永不落业务仓**；沙箱用完即删。检测到业务仓内出现 `.mt-effective-rule-bundle.json` 或 `company/java/` 下的规则集子目录 → 说明有人绕过本 skill 直跑官方 runner（双 L1 布局会与官方自更新互毁），输出 ⚠ 告警，本轮按现状继续（不删不修），提示用户二选一收敛。
- **team/ 形态分权**：**子目录 = 平台组**（Phase 5 唯一写入者，订阅镜像），**散文件 = 知识库组**（Phase 6 唯一写入者）。两组的清空/删除操作各自只作用于本组形态：知识库组清空只清散文件，平台组对齐只增删子目录——结构性互不误伤。
- **AGENTS.md 分段分权写入**：元析只写两个团队级 marker 块（`yx-rules:platform-l2` / `yx-rules:knowledge-l2`）与 L3 段（后者仅迁移执行时）——front matter、「规范自更新」、「规范查阅流程」、L1 段、marker 外手写内容一律不碰，与官方更新流程（只动 L1）三方互不干扰。L3 段迁移完成后的修正归 owner。
- **公司级已初始化零操作**：初始化判据（`.mdp/rules/AGENTS.md` + 仓库内官方 skill）两项同时成立 → 跳过公司级接入；任一缺失 → 重新接入（幂等覆盖），不做单独修复、不比对版本（版本新鲜度归官方自更新）。
- **团队级两组每次都检测**：不参与公司级初始化判据、无自更新机制，每仓每次进入都做 diff 先行检测——无变化零操作，有变化才动手；平台组以沙箱为准对齐（含删除取消订阅的残留规则集），知识库组以知识库仓为准清空重拷散文件。两个源各自暂无规则均正常跳过不算失败。
- **团队归属不静默**（仅知识库组）：流程内取作用域确认结果；独立调用查知识库后必须经用户确认（或用户直接指定），禁止静默推断、静默跳过。平台组按仓库订阅走，无此交互。
- **知识库仓只读**：`bizad_ai_yuanxi_knowledge` 是知识库团队规则的唯一源，本 skill 对它只 clone/pull/读，不写不 commit；改团队规则去知识库仓改，业务仓库里的散文件是部署副本（手改会被同步覆盖）。平台规则源同理：改订阅/规则集去编码规范管理平台，仓内规则集文件夹是部署副本。
- **迁移不动 rules 外的任何东西**：`.catpaw/`、`.claude/` 下除 `rules/` 外的子目录与文件（templates、ai-framework、arch-test、auto-review、skills、settings、config.properties 等）一律不动；迁移后仅删除空的 `rules/` 目录本身。流程 prompt 类文件（元析启动/单测/质检等）原地保留不迁。
- **迁移一次性**：`project/` 有内容即不再迁移——即使 `.catpaw/rules/`、`.claude/rules/` 后来又出现新文件（视为 owner 自管期间的产物，归 owner 处置）。
- **不写元析状态**：不碰 `work_status.json`、`.yx-bootstrap-state.json`、artifacts 仓。

## 团队级规则源维护约定

### 知识库源（知识库仓侧）

- 位置：`{L1目录}/team-rules/`（如 `到家投放/team-rules/`）。17 个 L1 目录已全部预建，各含一份 README.md（使用说明+规则文件模板，维护者照着写即可）。目录里除 README 外没有任何规则 `*.md` 时视为该团队暂无规则，同步自动跳过。
- 维护动作：新增/修改/删除团队规则 = 在该目录下加/改/删规则 `*.md`，commit 知识库仓，**完**。团队归属（哪个仓库用哪套规则）由元析作用域推断或用户确认给出，无需登记表。
- 规则文件格式（保证「规范查阅流程」三段式召回对 L2 原样生效）：
  - 文件名与官方公司级规则**完全同模式**：`{大写语义域}-{两位序号}-{名称}规范.md`，语义域用官方那套（JAVA/DB/SEC/HA/DEP）+ 团队可自扩（ARCH 架构、TEST 测试等，大写字母码）
  - 两种意图、同一套命名：**覆盖公司级/平台组** → 与被覆盖对象同名/同稳定 ID 起头（如团队版 `HA-05-缓存高可用规范.md` 覆盖公司级 HA-05，进入「L3>L2>L1」优先级比较压住公司版）；**团队增量** → 官方没用的语义域+序号起名（如 `ARCH-01-诊断查询防腐层规范.md`，与现有任何文件都不同名，并行各自生效）
  - front matter：`ruleType: Model Request` / `description`（**开头写触发场景**，同步时提取为 L2 索引的「触发场景」列）/ `category: 团队编码规范` / `priority`
  - 正文：说明段 + `### {编号} [强制/推荐] {标题}` 小节——编号形态对齐官方小节（`N001`、`HA-C001`、`ARCH-01-01` 均可），覆盖型规则沿用被覆盖文件的编号体系（约束 + good case）

### 平台源（编码规范管理平台侧）

- 订阅绑定：哪个仓库订哪个 L2 规则集在平台维护（平台按仓库 git origin 归一化的 canonical_key 查库）；团队在平台改订阅/改规则集/发 Release，`auto_follow_latest` 自动跟随，元析侧零登记表零改动。
- 本 skill 对平台**只拉不写**：拉取走官方 runner 的 public 匿名分发（direct/SSO 属独立调用场景，流程内不做）。
- 仓内 `team/<规则集>/` 是部署副本，手改会被下轮同步覆盖；单文件多规则、规则集文件夹形态均由平台侧决定，本 skill 只解析（逐小节+行号）不重组。
