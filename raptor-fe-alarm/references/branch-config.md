# 分支配置参考

## 表 1：分支静态参数

| 分支 | `scopeType` | `category` | attributes 中标识字段 | 阈值方向 | `raptor-metric-type` 合法值 |
|------|------------|------------|---------------------|---------|----------------------------|
| `WEB_JS` | `frontend-project` | `frontend-project-errorlog` | `category: jsError` | `>` | `errorRate`, `distinctUser` |
| `WEB_JS_NAMED` | `frontend-project` | `frontend-project-errorlog` | `category: jsError` + `secCategory(CUSTOM)` | `>` | `errorRate`, `distinctUser` |
| `MP_JS` | `mp-project` | `mp-project-errorlog` | `type: jsError`（不是 category） | `>` | `errorRate`, `distinctUser` |
| `WEB_API` | `frontend-project` | `frontend-project-resource` | `resourceUrl` | `<` | `networkSuccess`, `businessSuccess` |
| `MP_API` | `mp-project` | `mp-project-resource` | `resourceUrl`(精确匹配) 或无(全量) | `<` | `networkSuccess`, `businessSuccess` |
| `WEB_CUSTOM` | `frontend-project` | `frontend-project-metric` | `raptor-metric` | 用户指定 | `count`, `avg`（小写） |
| `MP_CUSTOM` | `mp-project` | `mp-project-metric` | `raptor-metric` | 用户指定 | `count`, `avg`（小写） |
| `WEB_SPEED` | `frontend-project` | `frontend-project-speed` | `raptor-metric` | `>` | `speedAvg` |

> 🔴 **`scopeType` 和 `category` 必须与工程类型严格匹配，填错接口不报错但告警永远不触发，且不可修改只能删除重建。**

## 表 2：时段定义

| 分支 | 时段名 | startTime → endTime | 策略名后缀 |
|------|-------|-------------------|-----------|
| `WEB_JS` | 高峰 | 09:00→18:00 | `高峰期(09:00-18:00) Critical` |
| `WEB_JS` | 平峰 | 07:00→09:00 + 18:00→23:00 | `平峰期(07:00-09:00,18:00-23:00) Critical` |
| `WEB_JS` | 低峰 | 00:00→07:00 | `低峰期(00:00-07:00) Critical` |
| `MP_JS` | 高峰 | 09:00→23:00 | `高峰期(09:00-23:00) Critical` |
| `MP_JS` | 低峰 | 00:00→09:00 | `低峰期(00:00-09:00) Critical` |
| `WEB_API`/`MP_API` | 全天 | 00:00→23:59 | 无时段后缀 |
| `WEB_CUSTOM` | 全天 | 00:00→23:59 | 无时段后缀 |
| `WEB_SPEED` | 高峰 | 09:00→23:00 | `高峰期(09:00-23:00) P1` |
| `WEB_SPEED` | 低峰 | 00:00→09:00 | `低峰期(00:00-09:00) P1` |

> 平峰期有两段 timeRanges，需在同一个 config 中放两个对象。用户选全天统一时，使用 `00:00→23:59` 单条策略。

## 表 3：历史数据接口

| 分支 | 接口 | 方法 | 关键参数 |
|------|-----|------|---------|
| `WEB_JS` | `/cat/fe/logV2/trend/errorRate` | POST | `projectId`, `startDate`(yyyyMMdd), `endDate`, `granularity:'hour'`, `category:'jsError'`, `level:'error'` |
| `WEB_JS_NAMED` | `/cat/fe/logV2/trend/errorRate` | GET | `projectId`, `timeSize:MINUTE`, `startLong/endLong`(ms), `logType:JS_ERROR`, `queryParam={"SEC_CATEGORY":[...], "LEVEL":[...]}` |
| `MP_JS` | `/cat/fe/mplog/trend/errorRate` | GET | `projectId`, `timeSize:DAILY`, `startLong/endLong`(ms), `logType:JS_ERROR`, `queryParam={"LEVEL":["error"]}` |
| `WEB_API` | `/cat/fe/request/trend` | GET | `projectId`, `timeSize:DAILY`, `start/end`(ms), `resourceUrls`(逗号分隔完整URL) |
| `MP_API` | `/cat/mp/request/trend` | GET | 同 WEB_API 但路径不同，全量模式 `resourceUrls=all` |
| `WEB_CUSTOM` | `/cat/fe/metric/queryTrendsOnly` | POST | `projectId`, `metricKey`, `startStr/endStr`("yyyy-MM-dd HH:mm"), `types`(["COUNT"]或["AVG"]) |
| `WEB_SPEED` | `/cat/fe/speed/trend` | GET | `projectId`, `timeSize:DAILY`, `startLong/endLong`(ms), `speedPoint`(ID字符串) |

> ⚠️ `MP_JS` 不支持 `timeSize=HOUR`。`WEB_API`/`MP_API` HOUR/MINUTE 粒度不能跨天。`WEB_JS_NAMED` 需按天循环拉分钟数据再聚合为小时。`WEB_SPEED` 不支持 `timeSize=HOUR`，分时段需按天循环拉分钟数据。

### 各分支历史数据注意事项

- `WEB_JS`：POST，返回小时粒度，`count` 为小数（×100=百分比），按时段分组计算均值
- `WEB_JS_NAMED`：GET，需按天循环拉分钟数据（接口不支持跨天），用 ThreadPoolExecutor 并行 7 天，聚合为小时粒度再按时段分组
- `MP_JS`：GET，只支持 DAILY 粒度，`count` 为小数（×100=百分比）
- `WEB_API`：GET，先通过域名列表 API 获取 URL，按用户确认的业务线分组，`rate` 为小数（×100=百分比）
- `MP_API`：GET，`resourceUrls=all`，`rate` 为小数（×100=百分比）
- `WEB_CUSTOM`：POST，需按天循环拉分钟数据，聚合为天均值
- `WEB_SPEED`：GET，DAILY 粒度返回 ms 值；分时段需按天循环拉分钟数据
