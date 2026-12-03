# 业务研发平台统一编码规范 CLI

## 安装

当前源码的 npm 包名为 `@nibfe/mt-coding-standards`，新包尚待 Talos 发布并回读公司源确认；以下安装命令在发布后使用。CLI 命令、Friday Skill 和 mtcli 服务名仍为 `mt-code-standards`。

```shell
npm install -g @nibfe/mt-coding-standards --registry=http://r.npm.sankuai.com
```

## 统一拉取

```shell
mt-code-standards pull --repo-root ./my-project --domain frontend --stage coding
mt-code-standards pull --repository hfe/hotel-web --stage coding --output-dir ./rules
mt-code-standards pull --domain backend --stage cr --json
```

默认 public，一次请求返回领域/阶段匹配的 L1 和可获取的生效 L2。未登记、无 Git、没有 origin 或无可用 L2 时直接返回 L1，无需 bootstrap 参数和第二次请求。匿名保留 active 仓库现有 L2 公开分发策略；认证无可读关联时仅 L1。
public 请求在 `Authorization` 携带平台公开 anon key（内置常量，可用 `RULE_ANON_KEY` 覆盖）：NoCode Functions 网关在执行函数前校验 JWT，缺头直接 401。它只用于过网关，不代表用户身份；格式非法时直接报错且不发起请求。
阶段必须为 design/coding/cr。领域可从可读登记配置获取，否则需明确 frontend/backend；不扫描源码推断。显式错误地址/领域报具体错误；仓库地址支持完整 namespace/repository 和可归一化线上 MCode Git 地址，不接受裸名。
自动发现的 GitHub 等非 MCode origin 按身份不明处理，使用来源目录兜底取 L1，不访问 origin 主机；显式传入非法或不受支持地址仍报错。
`--repo-root` 或 cwd 为来源目录；能找到 Git 根则以 Git 根定位，无地址时用来源绝对路径作显示名称。`--output-dir` 只决定安装基目录，不参与名称兜底。
默认输出为 `<output-dir 或 repo-root 或 cwd>/.mdp/rules/`。

## 认证与 mtcli

```shell
mt-code-standards pull --repository hfe/hotel-web --stage coding --transport direct --mis your-mis
mt-code-standards pull --domain frontend --stage coding --transport mtcli --json
```

direct 使用官方用户票据，保持当前身份；public 不取票、不继承环境票据。public 的可选 --mis 仅自报标识，不作为权限事实。CLI 的执行 Agent 可通过 --execution-agent 明确，或环境识别；未知独立 CLI 记 cli。
mtcli 固定生产服务定义/环境，先核验 dry-run，再调用 `bundles resolve-unified`；部署前必须登记 assets/mtcli-service.json 的新方法和 Schema。不支持时明确停止，不自动切回 direct。
新请求 `rule-bundle-resolve/v1` 调用 `/v1/public/rule-bundles/resolve` 或 `/v1/rule-bundles/resolve`，只支持 rule-distribution 网关。旧 --bootstrap 仅作为 scope=l1 别名，保持所选认证方式。旧服务需升级，不降级重试旧入口。
认证失败、停用、L1缺失、损坏的订阅和服务失败均报具体 code/message/字段问题/request_id，不伪装无 L2 成功。网关在执行函数前拒绝时返回 `RULE_BUNDLE_GATEWAY_AUTH_REJECTED`，提示检查 anon key 或登录票据，不伪造 request_id。

## 上报和安装

CLI 记录 client_type=cli、实际 npm name/version，skill_name/version 为 null；Skill 读取实际发行 SKILL.md，setup 和非 setup 名称分别记录，未知值为 null。平台展示名→完整仓库名→来源绝对路径兜底，配套名称来源，不重复上报路径。
服务端记录实际分发模式、原因、快照、Release、规则 UID、字节数及时间；匿名/自报/认证身份明确区分。服务器 ready/not_modified 不代表本地安装成功，本地结果目前不回传。

前端 L1 索引和正文一起安装在 `.mdp/rules/company/fe/`，索引文件为 `AGENTS.md`。Java L1 对应 `company/java/`，Git 两列索引以 `AGENTS.md` 所在目录为基准。比如 `java/依赖.md` 与 `database/依赖.md` 会安装到各自子目录，索引和正文均保留 Git 原文。L2 在 `team/<fe|java>/<规则集名称>/` 中保存本规则集的索引和正文。同一领域一次交付多套 L1 时，有索引的规则集在领域目录下按规则集名称分开存放。

L2 的「规则文件 / 触发条件」索引按发布绑定把第一列映射到已安装文件，路径相对于同一规则集的 `AGENTS.md`。例如来源路径 `rules/ASYNC.md` 对应的正式文件名为 `001-ASYNC.md` 时，在安装索引中显示后者，触发条件保留原文。未绑定或本次未下载的文件会保留原文并给出告警。

升级后首次拉取会核对旧清单并迁移受管索引，清理空的旧目录。已编辑的受管索引或新位置已有的自建文件会阻止覆盖。`project/` 继续用于项目自管 L3。
生效包 manifest v8、L1 manifest v5 在旧内容 Hash 之外绑定 resolution 上下文，兼容读取旧清单；内包继续校验 effective-rule-bundle/v4 或 l1-bootstrap-bundle/v3 和 scope-domain-ruleset/v1。
模式切换时原子替换规则和索引，仅移除旧清单认领且未修改的文件；保护未知文件、人工修改、L3 和不同仓库身份。无仓库请求不能清理已有其他 canonical 的正式规则。索引沿用规则集 AGENTS.md 合同，缓存同样核对索引 Hash。
成功 receipt 为 mt-rule-bundle-install/v1，状态 installed/not_modified；展示名或选择原因变化而内容未变时只原子更新清单上下文。

## 发布

本仓库根目录同时是 npm 包根目录和 Friday Skill 根目录。Talos 构建使用 Node.js 20；当前已在 Node.js 20.20.2 下验证 `build`、测试和 pack 入口。`build` 只执行语法、包结构、Skill 合同与 mtcli Schema 检查，不生成构建产物：

```shell
nvm use 20
npm run build
npm test
npm pack --dry-run
PACKAGE_DIR=$(mktemp -d /private/tmp/mt-code-standards-package.XXXXXX)
VERIFY_DIR=$(mktemp -d /private/tmp/mt-code-standards-install.XXXXXX)
PACKAGE_TGZ=$(npm pack --silent --pack-destination "$PACKAGE_DIR")
mnpm install --prefix "$VERIFY_DIR" "$PACKAGE_DIR/$PACKAGE_TGZ"
"$VERIFY_DIR/node_modules/.bin/mt-code-standards" --version
```

npm 只通过 Talos 应用 `1000376` 发布，不在本地执行 `npm publish` 或 `mnpm publish`；`mnpm` 仅用于公司源安装与发布结果查询。Talos 构建环境使用 Node.js 20（当前验证版本为 20.20.2），发布插件的包名必须为 `@nibfe/mt-coding-standards`。npm 版本由 Talos 流水线自动递增并回写，开发者不在本地执行 `npm version`，也不为发布手工修改 `package.json`、`package-lock.json` 或 `SKILL.md` 的版本。npm 包与 Friday Skill 分别发布、分别管理版本；以 Talos 发布回执和公司 npm 源中的实际版本为准。不要直接套用其他项目的 `npmVersionType`、`npmDistTag`、`usePackageJsonVersion`、`onlyPushProdVersion` 或生产依赖选项；以应用 `1000376` 的实际 Talos 配置和本包合同为准。

本次包名调整须由维护人在 Talos 应用 `1000376` 核对新包发布权限、发布插件包名及实际版本，再发布新包并更新 CLIHub 的 npm 安装配置。旧包 `@nibfe/mt-code-standards` 不会自动改名或迁移；升级前先卸载旧全局包，再安装新包，避免两包竞争同一 `mt-code-standards` 命令。旧包保留策略及线上安装状态需单独核验，本次未执行下架或迁移。

Friday 上维护两个既有条目，均复用本仓库的同一套源码，不在仓库中维护第二份 Setup 源码：

- `mt-code-standards`：Friday Skill ID 为 `150847`，从仓库根目录直接发布。
- `mt-code-standards-setup`：Setup Skill ID 为 `141006`，通过固定脚本生成一次性临时包；脚本只修改
  `SKILL.md` 的顶层名称和 `agents/openai.yaml` 的默认调用令牌，运行期 Schema、npm 包名和 CLI 命令保持 canonical 值。

两个 Friday 版本均与 npm 版本相互独立。一次 `npm run pub` 依次更新两个既有条目，不要再次创建同名条目：canonical Skill 从仓库根目录直接推送，Setup Skill 从一次性临时包推送。

`pub` 会自己切换到 Node.js 24：当前 Node 不是 24 时，按 `nvm`（`$NVM_DIR` 或 `~/.nvm`）、`fnm`、`n`、Homebrew `node@24` 依次查找已安装的 Node.js 24，并用该版本重新执行本命令，同时把它的 `bin` 放到 `PATH` 首位，让后续 `npm` / `mtskills` 也落在同一套全局目录里；等价于先手动 `nvm use 24`。找不到 Node.js 24 时正式发布直接报错并提示手动切换，dry-run 仍可跑。

可先 dry-run：只校验根目录 `SKILL.md` 的 canonical 身份，并在系统临时目录生成和删除 Setup 包，不安装工具、不联网、也不调用 `mtskills`：

```shell
npm run pub -- --dry-run
npm run pub
```

正式发布先跑一次仓库校验，再从公司 npm 源全局更新 `@mtfe/mtskills`（只更新一次），然后推送 canonical Skill，最后生成并推送 Setup 临时包；任一步失败即停止，不会继续后续发布。更新全局发布工具是该命令的明确副作用；脚本不会发布 npm、提交或推送 Git。临时包在成功或失败后都会删除。发布完成后仍须分别从 Friday 回读 ID `150847` 与 `141006` 的实际版本和文件内容；源码提交或命令调用成功不能替代线上回读。

只发布 Setup Skill 时仍可单独执行 `npm run skill:publish:setup -- --dry-run` / `npm run skill:publish:setup`，该入口自带校验与工具安装。

npm、Friday、CatX 和 mtcli 是独立发布单元；按 [接入说明](references/mtcli-integration.md) 分别回读和验收，本仓库提交不会自动完成任一线上发布。


## 下发执行观测

`mt-code-standards` 和 `mt-code-standards-setup` 的共享 Runner 在启动及结束时上报独立执行事件。
服务端收到请求、成功下发回执、客户端安装完成是三个不同事实；旧版不更新也可继续下发，但没有客户端执行终态。
匿名客户端事件不能证明用户身份或真实 AI 采用。CLI 独立分组，help/version 不记执行。

先部署数据库及 rule-distribution 的事件接收与统计，再更新两个 Friday Skill；npm 由 Talos 管理版本。
本改动不要求修改现有 resolve 请求或响应正文，不自动发布。mtcli 保持原有严格头合同，其客户端运行可统计，
HTTP 与 run 的关联在该传输下尚不可用；不得把客户端 request_count 当服务端收到的请求数。

事件队列位于用户目录 `.mt-code-standards/download-events-v1/`，最多 100 条/30 天/每事件 8 次尝试；
每轮至多 2 次发送、每次 350ms，指数退避且不在下载流程中循环等待。开始和结束分别 flush。
队列故障、旧服务不支持、无网络均不影响安装。`MT_CODE_STANDARDS_OBSERVATION=off` 可关闭采集。
测试运行该开关并注入观测 fetch，可避免访问线上服务。程序内调用 syncWithOfficialSso 不默认上报，
需要执行观测时使用 runSkill 或显式传入 observation；不要额外包两层 start/finish。
## 查询目录与固定版本拉取

使用公共入口，无需仓库、MIS 或登录。目录按规则集分页；读取后续页直到覆盖 `total`。选择 `downloadable: true` 的版本，下载时传目录返回的完整 `release_id`。指定版本没有 `AGENTS.md` 时仍安装规则正文，安装结果会提示缺少索引，不会生成或借用其他版本的索引。正文缺失或内容哈希校验失败仍会阻止安装。

```shell
mt-code-standards catalog --page 1 --page-size 100 --json
mt-code-standards pull --mode explicit --selection-file selections.json --stage coding --output-dir ./project
```

`selections.json` 的格式如下，替换其中占位符。可以仅选 L2，或在一次请求中混合领域；一个规则集只能选一个版本。

```json
{"selections":[{"rule_set_id":"frontend-l1","release_id":"<完整版本标识>"}]}
```

显式模式按已校验的 manifest 更新所选规则集，保留其他受管规则和用户文件。回执的 `snapshot_id` 是这次下载，`installed_snapshot_id` 是保留其他规则集后的本地结果。显式安装目录继续用显式模式更新；如需切回按仓库自动选择，请指定独立输出目录。该功能依赖支持 `rule-bundle-resolve/v2` 的分发服务；旧服务不会自动回退为仓库拉取。
