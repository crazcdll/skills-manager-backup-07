# 标准大盘模板和配置模式

## 标准 IM 容器大盘结构

基于用骑 MSC 容器 (dashboardId=1008900) 和外卖C (dashboardId=455750) 总结的标准模板。

### 最小可用大盘（4 chart）

| 序号 | Chart 名称 | 类型 | 指标 |
|------|-----------|------|------|
| 1 | 会话详情数据播报 | text | 综合文本卡片（见下方详情） |
| 2 | 灰度命中数量 | line | 美团APP + 外卖APP 两条线 |
| 3 | JS异常数量和影响 | line | errorCount + distinctUser 两条线 |
| 4 | 接口请求成功率 | line | networkSuccess 一条线 |

### 文本卡片标准指标（按优先级）

**核心指标（必配）**：
1. 命中灰度（formula: 美团+外卖）
2. 请求成功率（request/networkSuccess）
3. 消息上屏耗时（frontCustom/MESSAGE_RENDER_COST/AVG）
4. 消息发送量（frontCustom/SEND_MESSAGE/COUNT）
5. 消息发送失败量（frontCustom/SEND_MESSAGE_FAILED/COUNT）
6. 消息发送成功率（formula: SUCCESS/TOTAL）
7. 消息接收量（frontCustom/RECEIVE_MESSAGE/COUNT）

**扩展指标（按需）**：
8. 发送图片消息量（frontCustom/SEND_IMAGE_MESSAGE/COUNT）
9. 图片消息加载失败量（frontCustom/MESSAGE_IMAGE_LOAD_FAIL/COUNT）
10. 消息列表加载耗时（frontCustom/MESSAGE_LIST_RENDER/AVG）
11. 卡片识别失败量（frontCustom/CUSTOM_MESSAGE_UNSUPPORT/COUNT）

**多业务线扩展**（如用骑涵盖外卖+闪购+医药）：
- 为每个业务线添加独立的灰度命中 formula + mobile-custom 指标
- 为每个业务线添加独立的灰度折线图 chart

## 指标配置模板

### frontCustom 自定义指标

```json
{
  "field": "frontend",
  "theme": "frontCustom",
  "desc": "描述文字",
  "dimensions": {
    "project": "<projectId>",
    "metricKey": "<METRIC_KEY>",
    "metric": "COUNT 或 AVG",
    "note": "描述文字"
  },
  "groupBy": "",
  "regularDimensions": [],
  "accumulate": false,
  "accumulateOffset": 0,
  "second": false,
  "sample": "use_chart_sample",
  "regularFlatMap": false,
  "connectNulls": true,
  "nullValue": "null"
}
```

### request 接口指标

```json
{
  "field": "frontend",
  "theme": "request",
  "desc": "请求成功率",
  "dimensions": {
    "page": "-1",
    "request": "all",
    "project": "<projectId>",
    "metric": "networkSuccess",
    "note": "请求成功率"
  }
}
```

metric 可选值：`networkSuccess`(网络成功率), `businessSuccess`(业务成功率), `tp90`, `avgDuration`

### frontException JS异常

```json
{
  "field": "frontend",
  "theme": "frontException",
  "desc": "JS异常数量",
  "dimensions": {
    "errorLevel": "error",
    "errorCategory": "jsError",
    "metric": "errorCount",
    "project": "<projectId>",
    "page": "<pageId>",
    "note": "JS异常数量"
  }
}
```

metric 可选值：`errorCount`(异常数量), `distinctUser`(影响用户数)

### mobile-custom 端监控(灰度)

```json
{
  "field": "mobile",
  "theme": "mobile-custom",
  "desc": "灰度命中次数（美团APP）",
  "dimensions": {
    "app": "10",
    "raptor-metric": "ptim_standard_router",
    "raptor-metric-type": "count",
    "note": "灰度命中次数（美团APP）",
    "10:ptim_standard_router:chatSceneCode": "<sceneCode>",
    "10:ptim_standard_router:hit": "1"
  }
}
```

- app: `10`=美团APP, `11`=外卖APP
- tag 格式: `<app>:<raptor-metric>:<tagName>: <value>`
- chatSceneCode 示例: `26_1001_userServiceProviderSingleChat`(用骑), `26_1025_bcdOrderGroupChat`(三方群聊), `26_1001_userMerchantsSingleChat`(用商)

### formula 公式指标

```json
{
  "field": "aggregate",
  "theme": "formula",
  "desc": "消息发送成功率",
  "dimensions": {
    "note": "消息发送成功率",
    "appkey": "<appKey>"
  },
  "subMetrics": [
    {
      "desc": "消息发送量",
      "field": "frontend",
      "theme": "frontCustom",
      "dimensions": {
        "note": "消息发送量",
        "metricKey": "SEND_MESSAGE",
        "metric": "COUNT",
        "project": "<projectId>"
      }
    },
    {
      "desc": "消息发送成功",
      "field": "frontend",
      "theme": "frontCustom",
      "dimensions": {
        "note": "消息发送成功",
        "metricKey": "SEND_MESSAGE_SUCCESS",
        "metric": "COUNT",
        "project": "<projectId>"
      }
    }
  ],
  "formula": "{2}/{1}",
  "dataType": "percent"
}
```

formula 表达式：`{N}` 引用 subMetrics 中第 N 个（1-indexed）。
- 成功率: `{2}/{1}` (成功数/总数)
- 合计: `{1}+{2}` (美团+外卖)

### pageView PV 指标

```json
{
  "field": "frontend",
  "theme": "pageView",
  "desc": "全量PV",
  "dimensions": {
    "page": "-1",
    "project": "<projectId>",
    "note": "全量PV"
  },
  "regularDimensions": []
}
```

page="-1" 为全量; 正则模式需设 `regularDimensions: ["page"]`。

## Tag 配置原则

1. **对齐参考项目**：不是代码传了就配，只配实际需要在大盘上做筛选/分组的 tag
2. **Tag save 格式**：
```json
{
  "name": "tagName",
  "desc": "tagName",
  "projectId": 41974,
  "metricKey": "SEND_MESSAGE",
  "limit": 10000,
  "inputEnable": false
}
```
3. **查询已有 Tag**：`GET /cat/fe/metric/queryTagsOnly?projectId=<id>&metric=<key>`

## 典型 chatSceneCode 映射

| 业务 | chatSceneCode |
|------|--------------|
| 用骑单聊(外卖) | `26_1001_userServiceProviderSingleChat` |
| 用商单聊(外卖) | `26_1001_userMerchantsSingleChat` |
| 三方群聊(外卖) | `26_1025_bcdOrderGroupChat` |
| 闪购单聊 | `32_1001_userServiceProviderSingleChat` |
| 医药单聊 | `172_1001_userServiceProviderSingleChat` |
