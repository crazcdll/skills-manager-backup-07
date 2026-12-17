# 常见错误速查

| 错误 | 根因 | 解决 |
|-----|------|------|
| 告警创建成功但不触发 | `scopeType`/`category` 填错（如小程序用了 `frontend-project`） | 查 branch-config.md 表 1，删除重建（不可修改） |
| MP_JS 不触发 | attributes 用了 `category` 而非 `type` | 小程序 JS 必须用 `type` 字段 |
| WEB_CUSTOM 不触发 | `alarmType` 传了 `1` | 必须传 `1000` |
| WEB_CUSTOM 指标数据为空 | `metricKey` 大小写错误或 `raptor-metric-type` 传了大写 | Key 区分大小写，type 必须小写 |
| 500 Internal Server Error | `scope` 类型错误或缺少必填字段 | 新建用数字、更新用字符串；检查 `sameGroupBy` |
| WEB_SPEED 报错 | 缺少 `keyBA`/`timeStampBA` | speed 类必填，每条策略独立生成 |
| WEB_SPEED 多条只有一条生效 | 共用 `keyBA` | 每条必须独立生成 |
| MP_API 精确匹配不触发 | `values` 传了 URL 而非接口 ID | 用 `getDimensionMetas` 查 ID |
| MP_API 精确匹配 500 | 缺少 `alertReductionInfo` | 精确匹配需传 `{aggregateEndpoint: false}` |
| `teamIds` 报错 | 传了字符串 | 必须是数字数组 |
| 历史数据接口 400 | 粒度/时间范围不匹配 | MP_JS 不支持 HOUR；API 类 HOUR/MINUTE 不能跨天 |
