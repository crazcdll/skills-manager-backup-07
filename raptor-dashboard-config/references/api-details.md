# Raptor API 详细参考

## 认证

所有 API 需要 Cookie 认证，必须包含 `ssoid`。从浏览器 DevTools → Network → 任意请求 → Request Headers → Cookie 复制。

通用 Headers:
```
Content-Type: application/json
X-Requested-With: XMLHttpRequest
m-appkey: fe_cat-fe-static
Cookie: <your_cookie>
Origin: https://raptor.mws.sankuai.com
Referer: https://raptor.mws.sankuai.com/
```

## 大盘 & 图表 API

### 获取大盘图表列表

```
GET /raptor/dashboard/charts?dashboardId=<id>&isCore=false
```

Response:
```json
{
  "result": [
    {"id": 9736603, "name": "会话详情数据播报", "grayLink": 0, "metricNum": 0, "ref": false, "dashboardId": 0}
  ],
  "message": "success",
  "code": 10000
}
```

### 获取图表详细配置

```
GET /raptor/dashboard/chartInfos?id=<chartId>&isCore=false&dashboardId=<dashboardId>
```

Response 包含完整的 `metricInfos` 数组，每个 metric 含 `field`, `theme`, `dimensions`, `subMetrics` 等。

### 创建新图表

```
POST /raptor/dashboard/addNewChart
Body: {"dashboardId": 1025615, "chartType": "line", "name": "图表名", "desc": ""}
```

chartType: `line`(折线图), `text`(文本卡片), `pie`(饼图), `top`(排名图)

Response: `{"result": <chartId>, "code": 10000}`

### 添加指标到图表

```
POST /raptor/dashboard/addMetric
Body: {
  "chartId": <chartId>,
  "metricInfo": { ... }  // 见 dashboard-patterns.md 中的模板
}
```

### 更新已有指标

```
POST /raptor/dashboard/updateMetric
Body: {
  "chartId": <chartId>,
  "metricInfo": { "id": <metricId>, ...完整字段... }
}
```

注意：updateMetric 需要传完整的 metricInfo（包含 id），建议先 chartInfos 获取当前配置再修改。

### 删除图表

```
DELETE /raptor/dashboard/chart?id=<chartId>
```

### 移动图表到分组

```
POST /raptor/dashboard/moveChartsOfGroups
Body: [
  {"dashboardId": 1025615, "groupId": -1, "chartIds": []},
  {"dashboardId": 1025615, "groupId": 2, "chartIds": [<newChartId>]},
  {"dashboardId": 1025615, "groupId": 7, "chartIds": []}
]
```

⚠️ 必须传大盘内所有分组的完整列表，只有目标分组的 chartIds 包含新图表 ID。
groupId=-1 代表 Root（未分组）。

## 自定义指标 API

### 查询项目所有已上报的自定义指标

```
POST /raptor/metric/getDimensionMetas
Body: {"projectId": "<projectId>", "field": "frontend", "theme": "frontCustom"}
```

Response:
```json
{
  "result": [
    {"metricKey": "SEND_MESSAGE", "desc": "消息发送量"}
  ],
  "code": 10000
}
```

### 查询指标 Tag

```
GET /cat/fe/metric/queryTagsOnly?projectId=<id>&metric=<metricKey>
```

Response:
```json
{
  "code": 10000,
  "result": [
    {
      "id": 1,
      "name": "useDXSDK",
      "desc": "useDXSDK",
      "projectId": 41974,
      "metricKey": "SEND_MESSAGE",
      "limit": 10000,
      "inputEnable": false,
      "tagValues": []
    }
  ]
}
```

### 保存/更新指标配置（含 Tag）

```
POST /cat/fe/metricConfig/save
Body: {
  "name": "SEND_MESSAGE",
  "desc": "消息发送量",
  "showCount": true,
  "showAvg": false,
  "tpEnable": false,
  "tags": [
    {"name": "useDXSDK", "desc": "useDXSDK", "limit": 10000, "inputEnable": false},
    {"name": "dxMessageType", "desc": "dxMessageType", "limit": 10000, "inputEnable": false}
  ],
  "projectId": 41974,
  "metricKey": "SEND_MESSAGE"
}
```

规则：
- `showCount: true` — 计数类指标
- `showAvg: true` — 耗时/均值类指标
- `tpEnable: false` — 一般关闭 TP 统计
- tags 为空数组 `[]` 表示不配置 tag

### 删除指标配置

```
DELETE /cat/fe/metricConfig/delete?projectId=<id>&metricKey=<key>
```

## 常用查询场景

### 完整复制一个大盘配置

```python
# 1. 获取图表列表
charts = GET /raptor/dashboard/charts?dashboardId=<srcDashboardId>&isCore=false

# 2. 逐个获取详情
for chart in charts:
    info = GET /raptor/dashboard/chartInfos?id=<chart.id>&isCore=false&dashboardId=<srcDashboardId>
    # info.result.metricInfos 包含所有指标的完整配置

# 3. 替换 projectId/pageId/appkey/chatSceneCode 后创建到新大盘
```

### 对比两个项目的 Tag 配置

```python
METRICS = ["SEND_MESSAGE", "SEND_MESSAGE_SUCCESS", ...]
for metric in METRICS:
    tags_a = GET /cat/fe/metric/queryTagsOnly?projectId=<A>&metric=<metric>
    tags_b = GET /cat/fe/metric/queryTagsOnly?projectId=<B>&metric=<metric>
    # 对比 tags
```

## 错误处理

| 错误 | 原因 | 解决 |
|------|------|------|
| HTTP 401 | Cookie 过期 | 重新从浏览器复制 Cookie |
| code != 10000 | 业务错误 | 检查 message 字段 |
| "保存失败" (metricConfig/save) | 指标无实际上报数据 | 等待应用部署产生数据后再配置 |
| 图表无折线 | 指标无数据 | 项目未上线或未上报该指标 |
