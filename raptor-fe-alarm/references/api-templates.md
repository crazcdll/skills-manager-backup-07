# API 模板与枚举

## 创建策略请求体公共字段

```javascript
{
  strategyId: 0,          // 新建固定 0
  alarmType: 1,           // WEB_CUSTOM/MP_CUSTOM 用 1000
  scope: {projectId},     // 新建时数字类型；更新时从详情返回的字符串直接透传
  status: 1, triggerType: 1,
  authSubCategory: null, source: null,
  coverage: {id: -3, name: '全部服务', category: null, scope: null, scopeType: null},
  contactInfo: {
    maxTimes: -1, teamIds: [176500], channel: 2,
    time: {start: '00:00', end: '23:59'}, acTeamIds: []
  },
  sameGroupBy: true, anomalyConditions: null, alertReductionInfo: null,
  countryZone: {region: 'CN', zone: 8, cityId: 1, regionName: '中国大陆/北京'}
}
```

timeRange 公共字段：`{days:[1,2,3,4,5,6,7,8], daysExclude:null, monthDays:null, monthDaysExclude:null, yearDays:null, yearDaysExclude:null, festival:null, festivalExclude:null}`

condition 公共字段：`{patternId:0, sensitivity:null, baseline:null, window:null}`

## speedPoint 枚举

| 指标名 | ID | 说明 |
|-------|-----|------|
| `first-screen-time` | `25` | 首屏时间 |
| `FCP` | `26` | Raptor FCP |
| `first-contentful-paint` | `24` | W3C FCP |
| `first-paint` | `23` | FP |
| `domComplete` | `17` | DOM 完成 |
| `domInteractive` | `14` | DOM 可交互 |
| `domContentLoadedEventEnd` | `16` | DCL 结束 |
| `loadEventStart` | `18` | load 开始 |
| `loadEventEnd` | `19` | load 结束 |
| `responseStart` | `11` | TTFB |
| `routeFST` | `27` | SPA 路由首屏 |
| `TitansPageLoad` | `28` | Titans 页面加载 |
| `h5EnvPrepare` | `29` | H5 环境准备 |
| `pagePreprocess` | `30` | 页面预处理 |
| `webviewPrepare` | `31` | WebView 准备 |
| `urlPreprocess` | `32` | URL 预处理 |
| `dns` | `20` | DNS |
| `tcp` | `21` | TCP |
| `request` | `22` | 请求耗时 |

## 常用项目枚举（IM 业务）

```json
[
  {"id": 39003, "name": "com.sankuai.implatform.fe.waimai", "displayName": "外卖IM会话页"},
  {"id": 34338, "name": "com.sankuai.implatform.web.imworkbench", "displayName": "IM 工作台"},
  {"id": 31703, "name": "com.sankuai.waimaieim.fe.chat", "displayName": "服务零售会话页"},
  {"id": 36331, "name": "com.sankuai.waimaieim.fe.chatlist", "displayName": "会话列表页（外闪医）"},
  {"id": 38793, "name": "com.sankuai.implatform.fe.shangou", "displayName": "闪购 IM 会话页"}
]
```
