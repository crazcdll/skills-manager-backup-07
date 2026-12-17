# 平台行为与接口笔记

记录 Raptor「大前端指标配置页」背后接口的实测行为。

页面：`https://raptor.mws.sankuai.com/front-end-report/metrics/config/metric?appkey=<FE_xxx>`

## 已验证（真实调用并回读确认）

| 行为 | 结论 |
|---|---|
| 请求方式 | 在已登录的 Raptor 页面内用 `fetch`（携带 Cookie）调用即可，请求头带 `M-APPKEY: fe_cat-fe-static`、`M-TRACEID`、`Content-Type: application/json`、`X-Requested-With: XMLHttpRequest` |
| 新建指标 | `POST /scout/api/metrics/save`，不带 `metricId`，响应 `result.id` 为新指标 ID |
| 编辑指标 | 同一接口，带 `metricId`，并额外带 `valueWhenEmpty`、`maxValue`、`minValue` |
| 保存维度 | `POST /scout/api/tags/save`，`{"metricId": "...", "scoutTagList": [...]}`，响应 `result` 为 `{维度名: 序号}` |
| 保存口径 | `POST /api/prism/metric/definition/batch/create`，按 `metricId` 新增或更新；`title` 传的是指标名 |
| 删除指标 | `GET /scout/api/metrics/delete?metricId=<id>`，真实生效 |
| 所属项目 | `baseKeys.f2s_project` 只能在新建时设置；编辑时传入新值会被忽略。前端取所选项目 appkey 去掉开头的 `FE_` 存入 |
| 页面新建顺序 | 保存指标 → 保存口径（页面新建时不保存维度，维度在之后的编辑弹窗里单独保存） |
| 读取 | 列表 `GET /scout/api/metrics/querybyAppkey?appkey=&limit=10000&offset=0&match=`；详情 `GET /scout/api/metrics/queryDetail?type=<type>&metricIds=<id>`；维度 `POST /scout/api/tags/query {"mixMetricId": "<id>"}`；口径 `GET /api/prism/metric/definition/list?appkey=` |
| 通道映射 | OWL 自定义指标（Web & 小程序）= `type: "FE_METRIC"`，指标名在 `baseKeys.f2s_metric`；Babel 自定义指标（CUSTOM）= `type: "PERF_CUSTOM"`，指标名在 `baseKeys.metricsName` |

## 容易踩的坑

- **聚合粒度的字段名两边不一样**：请求体里是 `size`，接口返回里是 `step`。服务端识别的是 `step`，`size` 会被忽略并一律按 1 保存（页面表单只提供 1 分钟 / 1 小时 / 1 天，提交的是 `{size: 1, unit}`）。需要 5 分钟等粒度时走不了这个接口。
- **更新已有指标时维度必须先于指标保存**：筛选/去重维度组合引用了本次新增的维度时，先保存指标会被拒绝（`code 10001`，“索引配置中包含不存在的tag，请刷新页面后重新配置”）。脚本在更新时固定先 `tags/save` 再 `metrics/save`。新建则相反：先保存指标拿到 ID 才能保存维度，新建时维度组合引用尚未创建的维度是允许的。
- **`/scout/api/*` 出错时 `code` 可能仍是 `10000`**，但 `result` 里带有 `status >= 400`，判断成功时要同时看 `result.status`。
- **口径接口的响应没有 `code`/`success`**：成功时 `{"data": "新增: 1, 更新: 1", "error": null}`。
- **保存指标成功的提示不等于失败**：`message` 为“指标保存成功,但没有设置指标上下限.”是正常的。
- **维度保存后立刻查询**，偶尔返回的 `result` 不是数组，等 1–2 秒再查正常。脚本对读取和写入后回读都做了重试。
- **维度的先后顺序由服务端决定**：`tags/query` 返回的顺序稳定、就是页面上的显示顺序，但不按 `id` 排序（例如 981435 返回的 id 依次是 8、6、2、1、5、7、4、3），而且与提交顺序无关（`stage,node` 与 `node,stage` 两种顺序提交，读回都是 `node,stage`）。所以导出沿用接口顺序，比较时忽略顺序；`name` 形如 `<指标ID>:<维度名>`。
- **已有指标的筛选/去重维度组合改不了**：在已有指标上用 `metrics/save` 提交新的 `combineTags` / `distinctCombineTags`，接口返回成功但线上不变。这两项只能在新建时设置。脚本更新时保留线上值并提示到页面上修改。
- **`distinctTags`（非枚举维度）要传一维数组**：如 `["os", "node"]`；传二维非空数组返回 HTTP 400。请求体里不带这个键时，服务端会默认写成 `["babelid"]`，所以脚本始终带上这个键。
- **删除维度用 `GET /scout/api/tags/delete?metricId=<id>&tagName=<维度名>`**：`tagName` 用不带“指标ID:”前缀的维度名（带前缀会返回 `tag不存在`）。成功返回 `{"code":10000,"result":"success"}`。脚本在文档里去掉某个维度时自动调用，被筛选/去重维度组合引用的维度不会删。
- **指标写权限按项目负责人判断**：当前登录人不在 `/scout/api/appkey/queryDetail?appkey=` 返回的 `owners` 里时，保存返回 `code 10001`“无当前appkey下指标修改权限”。演练阶段只读接口都能成功，所以这种权限问题要到真正写入时才会暴露；复制到其他项目前先查一次 `owners`。
- **自定义指标放在不带 `_system` 后缀的 appkey 下**：实测每个项目都有两个 appkey，带 `_system` 后缀的（如 `FE_rn_mzg_sales-order_system`）下是平台的系统指标（`FE_SPEED`、`FE_PV`、`FE_BATCH` 等），自定义指标（`FE_METRIC`）都放在不带后缀的同名 appkey 下（如 `FE_rn_mzg_sales-order`），旧的 `custom_key` 页面也只显示后者。向带 `_system` 后缀的 appkey 新建指标时脚本会提示确认。
- **旧页面的 `projectId` 与 appkey 的对应**：`/scout/api/appkey/queryDetail?appkey=` 返回的 `result.extraMap.rawId` 是旧页面的 `projectId`（如 `FE_rn_mzg_franchisee-stock_system` 对应 `45408`），`result.title` 是项目名。不要按项目名猜 appkey。
- **只读取两类指标的详情**：项目下系统指标很多（一个项目 40 多个），全部读取会让返回内容超过 catdesk 的输出上限而被截断，所以脚本只读取 `FE_METRIC` 和 `PERF_CUSTOM` 两类的详情，`list` 也只列出这两类。
- **重名校验按指标名（`f2s_metric`）进行**：重名时返回 `code 10001`，“保存失败，当前项目下已存在相同的指标 <提交的标题>，请勿重复创建”。已删除的指标留下的记录也会占用指标名，删除后立刻用同一个指标名重建可能失败。
- **删除后指标 ID 可能被复用**：本次测试中删除的 ID 1162358 被下一次新建复用。
- **删除不联动清理**：删除指标后，它的口径记录和维度记录仍留在平台上（成为孤儿记录）。平台本身已存在这类孤儿记录，对已删除的指标 ID 没有实际影响，但删除前仍应让用户知道。
- **页面编辑请求体里的 `creator`、`updater` 填当前登录人**，`owners` 固定为当前登录人。页面要求指标口径 5–500 字（直接调接口不强制，但文档里应遵守）。当前登录人可从页面的 `localStorage.userMis` 或 Cookie `misId` 读取。
- **系统内置指标**（更新人为 `raptor`，如 SeedPageLoad）可以读取，在页面上编辑后点保存不会发出请求。

## 已验证的写入范围

2026-12-10 在 `FE_rn_mzg_sales-main` 上用真实指标验证过，并用独立脚本读取线上原始数据逐项核对：

| 操作 | 验证过的内容 |
|---|---|
| 新建（OWL 通道） | 统计方式 `SUM`、`DISTINCT`、`COUNT`、`AVG`、`TP90`、`TP99`；粒度 `MIN`、`HOUR`、`DAY`；单位 `ms`；上下限；必选维度与可选维度；筛选/去重维度组合；非枚举维度；指标口径 |
| 更新 | 显示名称、统计方式、聚合粒度、上下限、新增维度、维度上限、指标口径、移除非枚举维度、删除维度（`tags/delete`） |
| 删除 | 删除后回读确认不在列表中 |
| 失败响应 | 重名（`code 10001`）、维度组合引用不存在的维度（`code 10001`）、`distinctTags` 二维（HTTP 400）、无项目权限（`code 10001`）、删除不存在的维度（`tag不存在`） |

## 没有验证过的行为

遇到下列情况时脚本要么拒绝、要么交给人工判断，不要绕过它直接调接口：

| 行为 | 当前处理 |
|---|---|
| 脱离浏览器、只用 Cookie 调用接口 | 不支持，一律走页面内请求 |
| Babel 通道（`PERF_CUSTOM`）真实新建 | 请求体格式来自页面拦截记录，未真实创建过。首次使用时先演练并提示用户这是第一次真实写入 |
| 聚合粒度 `SECOND`，以及 1 以外的粒度（如 5 分钟） | `apply` 拒绝（`MIN`、`HOUR`、`DAY` 已真实保存并回读；页面只支持 1 分钟 / 1 小时 / 1 天） |
| `unit` 下拉选项与存储值的完整对应 | 文档里原样填写平台存储的值（已真实保存过 `"ms"`；线上还见到 `"time,ms"`、`""`） |
| 空值填充 `valueWhenEmpty`、染色监控 `dyeing` 打开、非默认展示类型 | 没有单独验证过，演练时如果用到要提醒用户 |
| 参数非法等其他失败响应 | 只见过上表列出的失败响应。脚本把非成功响应原样打印并停止 |
| 负责人名单之外是否还有其他获得写权限的方式 | 只验证了“不在 `owners` 中被拒绝”。脚本在演练和写入前都会提示，不强行阻止 |
| `tags/save` 能否修改已有维度的描述 | 修改维度上限已验证；修改描述没有单独验证 |
| 修改已有指标的维度组合、删除被维度组合引用的维度 | 接口不生效，脚本保留线上值并提示到页面上修改 |
| 已有指标补设所属项目 | 创建后不可修改，脚本保留线上值 |
| 维度“是否去重”“tag 值”的保存接口 | 不在 `tags/save` 请求体里，保存位置未确认；文档格式不包含这两项 |
| 向学城文档写回代码块 | 脚本不写学城，由 citadel skill 完成，没有端到端试过 |
| 没有任何 Raptor 标签页时自动新开标签页并登录 | 脚本会新开 Raptor 标签页，登录需要用户完成 |

## 相关接口（脚本未使用）

- 项目信息：`GET /scout/api/appkey/queryDetail?appkey=`，可用来确认 appkey 是否存在、是否有权限。
- 可管理的项目列表：`GET /scout/api/appkey/queryWeb?mis=<mis>`。
- 复合指标、公共维度、指标类型的新建接口（`metrics/saveCompound`、`tags/saveCommonTags`、`types/save`）没有调研过。
