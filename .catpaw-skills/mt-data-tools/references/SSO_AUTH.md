# SSO 认证流程

先用 `mtdata --version` 确认实际运行的版本。已有目标平台登录态时直接使用；无票据或确认认证失效时，再运行 CLI 自带的登录。无需每个会话重新换票、清缓存或重装。

## 按版本选择登录命令

- `0.3.56` 起，`mtdata login --help` 支持 `--platform` 和 `--format` 时，只登录当前任务需要的平台。万象和探数使用 `wanxiang`，魔数 BI 使用 `bi`，万象 DataAgent 使用 `dk`，起源使用 `origin`。XT 任务发生认证错误时选 `xt`；CLI 若提示需要核验万象与 XT 票据归属，按 `mtdata login --platform wanxiang --platform xt --format json` 核对同一账号的两项结果。
- `0.3.54/55` 等未提供 `--platform` 或 `--format` 的版本，使用 `mtdata login` 原有入口，继续用目标平台只读命令验证结果。对更早或定制版本以其 `login --help` 和环境维护说明为准。已工作的旧版不必为了使用本技能强制升级。
- 这些版本由 `mtdata login` 换票和保存。不要运行技能旧包里的 `scripts/sso-from-cli.py`：它可能覆盖默认个人缓存，也不遵循当前会话的身份隔离。`0.3.60` 起不需要 `@dp/sso-auth-cli`；固定在更早版本的环境按维护者已验证的流程处理。

只有目标平台缺票或明确拒绝登录态时（如 `authentication_failed`、401，或身份接口 302 跳转登录），才需要恢复登录。CLI 能确认原身份且具备换票条件时会自动换票；如果还未尝试换票，Agent 可对目标平台做一次非交互登录。已经明确缺 MOA、身份不符或权限不足时，直接按下表处理。以下是 `0.3.60` 及以上的探数示例；先检查 `mtdata login --help` 是否支持 `--verify-query`：

```bash
MEITUAN_SSO_NON_INTERACTIVE=1 mtdata login --verify-query --format json
```

该命令只选万象，并验证同一张票能访问探数项目接口，不提交 SQL。旧版若仅支持 `--platform`，用 `MEITUAN_SSO_NON_INTERACTIVE=1 mtdata login --platform wanxiang --format json`，然后核对项目列表。BI 任务用 `MEITUAN_SSO_NON_INTERACTIVE=1 mtdata login --platform bi --format json`。

PowerShell 中临时设置同一变量：

```powershell
$previous = $env:MEITUAN_SSO_NON_INTERACTIVE
try {
    $env:MEITUAN_SSO_NON_INTERACTIVE = "1"
    mtdata login --verify-query --format json
} finally {
    $env:MEITUAN_SSO_NON_INTERACTIVE = $previous
}
```

`0.3.59` 及更旧版本不要依赖该环境变量阻止交互。其登录失败时，由本人在相同桌面环境执行该版本的 `mtdata login`，或由托管环境维护者按该版本的部署说明核对会话登录。

## 本人授权：浏览器回传优先，贴码备用

`0.3.60/61` 在个人交互终端可能自动尝试浏览器授权；`0.3.62` 起需要本人显式选择。已有可验证票据直接复用，只在静默换票不可用或未解决目标平台的认证问题时考虑再授权。本人使用原账号，在 CLI 运行的同一环境选择以下方式之一；先查 `mtdata login --help`：

- **`--browser`**：具备桌面和本机回传条件时，由本人明确同意后打开官方授权页确认，无需复制授权码。探数：`mtdata login --verify-query --browser --format json`；BI：`mtdata login --platform bi --browser --format json`。
- **`--manual`**：浏览器回传不可用时，在交互终端启动。探数：`mtdata login --verify-query --manual --format json`；BI：`mtdata login --platform bi --manual --format json`。本人打开打印的官方链接，授权码只输入原终端（不回显），不要发给 Agent 或贴到聊天。`0.3.64` 在缺票时仍先试 MOA，`0.3.65` 走手动授权。
- **多个平台**：`--platform` 可重复不代表浏览器只打开一次。正式版 `0.3.65` 的浏览器回退仍按平台处理；不要自动对多个平台接连弹窗。仅当实际 CLI 帮助明确支持「合并同环境的缺票平台为一次官方浏览器授权」，或环境维护者已验证当前构建支持时，才合并同一环境下确实需要的多个平台，例如 `mtdata login --platform bi --platform xt --browser --format json`。此能力是后续 `0.3.66` 候选改动，不代表已发布，也不能仅凭版本号判断。回传后逐项核对同一账号和可访问性；部分失败只处理失败项，不自动逐平台再弹窗。生产和测试分开授权。

仅本人在个人环境发起交互授权时，若继承了 `MEITUAN_SSO_NON_INTERACTIVE=1`，可仅对本次设为 `0`；托管会话不得以此绕过隔离。使用非默认站点时加原站点的 `--site`。如果身份和项目验票都通过，但原查询仍拒绝该票，按 CLI 提示使用 `--refresh` 跳过复用。授权不会补齐 MOA 配置或增加项目权限。

## 验证目标平台

- 登录 JSON 有 `platforms` 时，检查本次任务所需平台的状态。`verified` 表示已核实服务端身份，`prepared` 只表示取得票据，仍需目标平台只读命令验证。`status=partial` 时，其他平台失败不阻塞已可用的目标平台；退出码为零也不代表每个平台都通过。
- 万象／探数：执行 `mtdata whoami --verify --format json`；`0.3.54` 等不支持 `--format` 的版本执行 `mtdata whoami --verify`。确认 `identity_verified=true`、实际 MIS 符合预期。探数还须确认 `query_projects_accessible=true`（若返回该字段），并用 `mtdata query projects --format json` 核对目标项目在列表中。登录指定了万象站点时，核对 `whoami --help` 后使用同一 `--site`；`query projects` 用同一 `--base-url`。
- BI：用 `mtdata bi spaces --format json` 确认访问；指定站点登录时给 `bi spaces` 传同一 `--base-url`。这个检查无需先验证万象。其他平台选对应的只读命令。
- 认证恢复后，已有查询继续用原查询 ID、项目和站点查状态或结果。

## 根据失败原因处理

| 登录现象 | 处理 |
| --- | --- |
| 个人环境报 `tool_config_missing`、MOA `exchange_failed`，或 `personal_auth_blocked` 的原因为 `no_terminal` / `non_interactive` | 停止 Agent 自动登录和轮询，不再跑普通 `login`。按本机能力由本人选择上面的浏览器回传或手动授权；探数旧版没有 `--verify-query` 时选 `--platform wanxiang`，授权后单独核对身份与项目。 |
| `browser_blocked` 为 `gateway`、`expected_identity`、`agent_credentials`、`agent_config`、`sandbox`，或托管会话报 `identity_mismatch` | 停止重试，交由维护者核对实际运行进程是否收到会话凭据、绑定了正确身份。桌面若报 `agent_config`，让维护者判断检测到的 Agent 配置是否仍在使用。不要自动清理配置、移除身份约束，或改用个人浏览器票、DSX 票。 |
| 个人环境没有图形桌面（`no_display`） | `--manual` 需要交互终端，不要求 CLI 环境有图形桌面；本人可在有浏览器的设备打开授权链接，再回原终端输入授权码。 |
| 个人会话身份无法核实（`identity_unverified`）或身份不符 | 停止自动续票和回查，先由本人核对原账号，再用该账号恢复登录。不能用其他账号的票据回查。 |
| 万象身份接口返回 302/401，或 MIS 已核实但探数项目接口返回登录跳转或 401 | 若还未尝试换票，用同站点的 `mtdata login --verify-query --format json` 核验。自动换票已明确失败时，个人按上面的本人授权流程处理，托管环境由维护者核对原会话凭据。仍失败就暂停 SQL 操作。 |
| 已确认业务权限拒绝（403 / `permission_denied`） | 检查实际身份、项目及资源授权。其他平台有票不代表当前资源有权限；重装和重复登录不会增加权限。 |
| 网络、服务异常，或本人授权超时、取消 | 暂停同一查询的自动轮询。网络和服务恢复后再验证；授权已超时或取消且仍需登录时，由本人重新发起。 |
| 命令找不到、缺少所需参数，或登录在自动升级时报 `No module named pip` | 按 [版本与安装检查](VERSION_CHECK.md) 处理。先恢复原 CLI 入口，再发起登录。 |

票据被拒绝、缺 MOA、身份无法核实（`identity_unverified`）、身份不符或权限不足时，暂停原 ID 的所有状态、结果和日志轮询。`polling_blocked=true` 表示此轮读不到状态，不代表 SQL 已失败；不要等冷却时间后自动再试。老版本没有结构化字段时按错误文字判断。确认登录或权限恢复后，只在原项目和站点回查原 ID。

托管环境验收新版时，在实际目标频道的新会话中核对 CLI 版本；固定版本的启动脚本不会随新会话自动升级。需要验证从空缓存登录时，在临时目录安装同版 CLI 和 SDK，用隔离的 `MTDATA_COOKIE_DIR` 和会话下发的身份。验收以实际 MIS、`identity_verified=true` 和目标项目只读查询为准。

`--refresh` 从 `0.3.62` 起提供，仅在确需跳过复用时使用，以帮助为准。

## 仅 DSX 透传使用独立登录

普通 `mtdata login` 不刷新 DSX 票据。只有个人环境下实际透传 DSX 的命令返回 `AUTH_REQUIRED`，才让本人在同一交互终端授权：`mtdata login --help` 明确支持 `--dsx-only` 时优先用它，否则用 `dsx login`（正式版 `0.3.65` 没有 `--dsx-only`）。仅确需同时验证原生 SSO 并登录 DSX 时，才用帮助明确支持的 `mtdata login --with-dsx`；`dsx.status=failed` 不会使已核实的原生票据失效。工作区未初始化的 `NOT_FOUND`、普通 403、原生接口认证失败均不应触发 DSX 登录。托管、绑定身份的会话不得改用个人浏览器或 DSX 票据。
