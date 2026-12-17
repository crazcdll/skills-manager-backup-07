---
name: mrn-alarm-config
description: "MRN 告警配置与基线分析工具。通过 Raptor API 和 raptorfe-cli 为 Android/iOS/HarmonyOS 三端管理 MRN 监控告警，支持阈值告警、智能告警（异常检测）、μ-3σ 基线分析、灰度告警。能力：三端批量创建/编辑/启用/禁用策略、从KM读阈值、天级与分钟级基线分析、全量策略对比与修改方案、灰度告警、智能告警（raptorfe-cli）、接收组管理。触发词：MRN告警、MRN指标告警、MRN三端告警、MRN分业务告警、MRN页面加载成功率、MRN白屏率、MRNJSErrorRate、MRN包下载成功率、MRN基线分析、MRN阈值、分钟级基线、HarmonyOS基线、全量分析告警、整理修改方案、三端阈值对比、MRN灰度告警、灰度版本监控、appVersionCategory、MRN智能告警、智能告警、异常检测告警、anomaly告警、raptorfe-cli、配智能告警。用户说'配个MRN告警''分析基线''配灰度告警''配智能告警''不用固定阈值'等均触发。"

metadata:
  skillhub.creator: "wb_makai02"
  skillhub.updater: "wb_makai02"
  skillhub.version: "V5"
  skillhub.source: "FRIDAY Skillhub"
  skillhub.skill_id: "69207"
---

# MRN 告警配置与基线分析

本技能通过 Raptor 平台 API 和 raptorfe-cli 自动完成 MRN 框架监控告警的全生命周期管理，覆盖 Android / iOS / HarmonyOS 三端，支持分业务和大盘两种粒度。包含五大核心能力：

1. **阈值告警策略配置** — 创建、编辑、查询、启用/禁用阈值告警策略（固定阈值 + 连续 N 分钟触发）
2. **智能告警（异常检测）配置** — 通过 raptorfe-cli 创建/编辑智能告警策略，基于 Horae 时序算法自动学习正常模式，无需手动设阈值
3. **天级基线分析** — 查询30天天级历史数据，按三端分别计算 μ-3σ 动态基线，输出阈值建议
4. **分钟级基线分析** — 查询7天×1440点/天的分钟级时序数据（Cat queryTrends），支持分平台过滤，计算瞬时波动基线，模拟"连续 N 分钟"告警触发逻辑进行回测验证
5. **灰度告警配置** — 通过 Perf 灰度告警系统配置灰度发布期间的分流量组策略，实现自动版本号切换和差异化阈值监控

## 与 MSC 告警的核心区别

MRN Cat 告警与 MSC 容器告警使用不同的 Raptor 项目配置：

| 对比项 | MRN Cat 告警（本技能） | MSC 容器告警 |
|--------|----------------------|-------------|
| scopeType | `mrn` | `scout-project` |
| scope | `MRN` | `com.sankuai.msc.client` / `PERF` |
| category | `MRN-metric` | `scout-metric` |
| 平台维度值 | `android` / `ios` / `Harmony` | `Android` / `iOS` / `HarmonyOS` |
| 维度 key 格式 | `10000:{metricId}:platform` | `{metricId}:os` |
| raptor-metric 属性 | `raptor-MRN-metric` | `raptor-metric` |
| metric-type 属性 | `raptor-metric-type` (值为 `avg`) | `raptor-metric-type` (AVG/avg) |
| templateId | `0` | `0` 或 `57578` |

## 核心能力

1. **从 KM XTable 读取阈值** — 解析 KM 多维表格 API 提取各指标各级别的阈值数据
2. **三端批量创建** — 为 android/ios/Harmony 分别创建独立策略
3. **分业务 + 大盘** — 每个指标每个平台创建分业务（有 groupBy）和大盘（无 groupBy）两条策略
4. **策略命名规范** — 自动按 `[P{level}] {platform} MRN {指标名}{连续时间} {阈值} {分业务|大盘}` 生成
5. **默认禁用 + 统一启用** — 新建策略创建后立即禁用，校验通过后批量启用
6. **编辑已有策略** — GET 完整配置 → 修改 → POST 回传
7. **查询/搜索策略** — 通过 strategyList API 或 strategyId 查询
8. **30天基线分析** — 查询三端各自30天天级历史数据，计算 μ/σ/μ-3σ，输出阈值建议
9. **分析结果回写 XTable** — 将基线分析报告和阈值建议写入 KM 多维表格对应列
10. **智能告警（异常检测）** — 通过 raptorfe-cli 创建/编辑 Scout 智能告警策略，由 Horae 算法自动识别异常点，无需手动设阈值

## 使用前提

本技能有两种工具路径：

**路径一：浏览器 fetch（阈值告警主流程）** — 依赖浏览器 Cookie Session 鉴权，需通过 `catdesk-browser` skill 在 Raptor 页面执行 fetch 请求。

**路径二：raptorfe-cli（智能告警 + Scout 阈值告警）** — 通过 `raptorfe` 命令行工具直接调用 Raptor API，依赖 `RAPTOR_COOKIE` 环境变量或 `--cookie` 参数鉴权。无需打开浏览器。

**Raptor 基础域名**: `https://raptor.mws.sankuai.com`

**raptorfe-cli 安装**:
```bash
npm install -g @mtfe/raptorfe-cli@beta --registry https://r.npm.sankuai.com
```

安装后可执行文件路径：`raptorfe`（如 npx 缓存旧版本，可通过 `/opt/homebrew/Cellar/node/25.9.0_1/bin/raptorfe` 直接调用，或 `node /opt/homebrew/Cellar/node/25.9.0_1/lib/node_modules/@mtfe/raptorfe-cli/dist/cli.js` 调用）。

**路径一操作前必须**:
1. 确保浏览器已打开任意 raptor.mws.sankuai.com 页面，以保证 Cookie 有效
2. 如需读取 KM XTable，还需确保浏览器能访问 km.sankuai.com（同域 session）

**路径二操作前必须**:
1. 确保 raptorfe-cli 已安装（`raptorfe --version` 应返回 ≥1.0.31-beta.6）
2. 确保 Cookie 有效（通过 `--cookie` 参数传入 MOA Cookie，或设置 `RAPTOR_COOKIE` 环境变量）

**常见错误：fetch 返回 HTML 而非 JSON**

如果 fetch 返回了 HTML 内容（通常是登录页或 404 页面），说明浏览器当前不在 Raptor 域名下。处理方式：
1. 先执行 `navigate("https://raptor.mws.sankuai.com/front-end-report/alarm/alarm-strategy/index?alarmAppName=MRN&alarmAppKey=MRN&appkey=MRN")`
2. 等待页面加载完成
3. 重新执行 fetch 请求

## 交互规范

本技能涉及批量创建/修改告警策略，操作不可轻易撤销。遵循以下交互原则：

1. **先反馈方案，等待确认** — 在执行任何创建/编辑/删除操作前，必须向用户输出完整的配置方案（含策略名称、阈值、平台、粒度），等待用户明确说"执行"后再操作
2. **批量操作分步汇报** — 每批操作完成后立即汇报结果（成功/失败数量和明细），不要等全部完成
3. **参照既有策略** — 当用户说"参照 XXX 策略配新的"时，先 GET 该策略完整配置作为模板，deep clone 后修改差异字段
4. **维度值不确定时先验证** — 如果对平台维度值拿不准，先 GET 一条已有的同类型策略确认 attributes 中的实际值

## 工作流程

### 第一步：从 KM XTable 读取阈值

当阈值来源为 KM 文档时，通过 XTable chunkData API 获取多维表格数据。

**重要背景**: KM 多维表格（XTable）使用 Canvas 渲染，无法通过 DOM 选择器直接抓取表格内容。必须通过其底层数据 API 获取。

#### 浏览器导航到 KM 文档

```javascript
// 先导航到目标 KM 文档
navigate("https://km.sankuai.com/collabpage/{contentId}")
// 等待页面完全加载
```

#### 获取 tableId

在 KM 文档页面执行：
```javascript
document.querySelector("[data-xtable-id]").getAttribute("data-xtable-id")
```

如果上述方法返回 null（页面结构变化），可通过 Network 请求发现：
```javascript
// 从浏览器性能记录中查找 XTable API 请求
const entries = performance.getEntriesByType("resource");
const xtableReqs = entries.filter(e => e.name.includes("/xtable/") && e.name.includes("chunkData"));
// 从 URL 中提取 tableId
```

#### 读取表格数据

```
GET /api/collaboration/xtable/{tableId}/chunkData?tableId={tableId}&columnId={colId}&sequence=0&currentVersion=98
```

**注意**: 需逐列请求（每列一个 columnId），然后按行号拼合数据。columnId 通常为 col1, col2, ... 格式。

**表格来源**：用户需提供包含阈值数据的 KM 文档 contentId。如果用户未指定，**必须停下询问**"请提供阈值来源的 KM 文档 ID"。进入文档后通过 `data-xtable-id` 属性或 Network 请求动态获取 tableId。

**表格结构参考**（以历史使用的表格为例，实际结构以用户提供的表格为准）：

| 列 | 内容 |
|----|------|
| col1 | 指标类型 |
| col2 | 监控项名称 + metricId |
| col3 | 状态 |
| col4 | P0 阈值 |
| col5 | P1 阈值 |
| col6 | P2 阈值 |
| col7 | 基线分析 |

| 行 | 指标 | metricId |
|----|------|----------|
| row1 | 预热成功率 | - |
| row2 | 页面加载成功率 | MRNPageLoadSuccess |
| row3 | 页面退出成功率 | MRNPageExitSuccess |
| row4 | 渲染超时白屏率 | - |
| row5 | 用户视角白屏率 | - |
| row6 | JS错误率 | MRNJSErrorRate |
| row7 | 元信息下载成功率 | - |
| row8 | 包下载成功率 | MRNBundleDownload |

> 注意：上述列/行映射仅为参考。如果用户提供的表格结构不同，应先通过 chunkData API 逐列探查实际结构。

#### 阈值解析规则

从表格单元格文本中提取阈值参数：
- `<99.9%(连续5min)` → operator=`<`, text=`0.999`, minute=5, hit=5
- `<97%(连续5min)` → operator=`<`, text=`0.97`, minute=5, hit=5
- `>8‰(连续5min)` → operator=`>`, text=`0.008`, minute=5, hit=5
- `<93%(连续5min)` → operator=`<`, text=`0.93`, minute=5, hit=5

百分比转小数，千分比除以1000。`连续N分钟` 对应 minute=N, hit=N。

### 第二步：确定策略参数

#### 平台维度值（已验证，大小写敏感）

| 平台 | dimension value | 验证来源 |
|------|----------------|---------|
| Android | `android` | 既有策略确认 |
| iOS | `ios` | 策略 756512 验证 |
| HarmonyOS | `Harmony` | 策略 6858189 验证 |

**注意**: 不是 `Android`/`iOS`/`HarmonyOS`，而是 `android`/`ios`/`Harmony`（这是 MRN 项目特有的维度值）。

#### 维度 key 格式

所有维度 key 前缀为 `10000:{metricId}:`：
- 平台: `10000:{metricId}:platform`
- 环境: `10000:{metricId}:env`（固定值 `prod`）
- 分业务: `10000:{metricId}:biz`（用于 groupBy）

#### GroupBy 配置

- **分业务策略**: `groupBys: ["10000:{metricId}:biz"]`
- **大盘策略**: `groupBys: []`

#### 策略命名规范

格式: `[P{level}] {platform} MRN {指标中文名}连续{N}分钟 {operator}{threshold} {分业务|大盘}`

示例：
- `[P3] android MRN 页面加载成功率连续5分钟 <99.9% 分业务`
- `[P3] ios MRN 页面加载成功率连续5分钟 <99.9% 大盘`
- `[P3] Harmony MRN JS错误率连续5分钟 >8‰ 分业务`

**策略名称中的平台名必须与维度配置的值一致**（android/ios/Harmony），不使用常规大小写。

### 第三步：组装策略 JSON

#### 基础模板

```json
{
  "alarmType": 1,
  "scope": "MRN",
  "scopeType": "mrn",
  "category": "MRN-metric",
  "status": 0,
  "triggerType": 1,
  "sameGroupBy": true,
  "attributeInfo": {
    "strategyName": "[P3] android MRN 页面加载成功率连续5分钟 <99.9% 分业务",
    "level": 3,
    "note": "",
    "degradeLink": ""
  },
  "coverage": {
    "id": 0,
    "name": "不下发"
  },
  "contactInfo": {
    "maxTimes": -1,
    "teamIds": [189970],
    "channel": 2,
    "time": { "start": "00:00", "end": "08:00" },
    "acTeamIds": []
  },
  "countryZone": {
    "region": "CN",
    "zone": 8,
    "cityId": 1,
    "regionName": "中国大陆/北京"
  },
  "rules": [
    {
      "id": 1,
      "templateId": 0,
      "nodata": {
        "valid": false,
        "nullNeedAlarm": true,
        "value": 0
      },
      "configs": [
        {
          "timeRanges": [
            {
              "startTime": "00:00",
              "endTime": "23:59",
              "days": [1, 2, 3, 4, 5, 6, 7, 8]
            }
          ],
          "conditions": [
            {
              "subConditions": [
                {
                  "minute": 5,
                  "type": "Absolute",
                  "text": "0.999",
                  "hit": 5,
                  "operator": "<"
                }
              ],
              "patternId": 0
            }
          ]
        }
      ],
      "groupBys": ["10000:MRNPageLoadSuccess:biz"],
      "attributes": {
        "raptor-MRN-metric": { "name": "raptor-MRN-metric", "comparator": null, "values": ["MRNPageLoadSuccess"], "excepts": [] },
        "raptor-metric-type": { "name": "raptor-metric-type", "comparator": null, "values": ["avg"], "excepts": [] },
        "10000:MRNPageLoadSuccess:platform": { "name": "10000:MRNPageLoadSuccess:platform", "comparator": null, "values": ["android"], "excepts": [] },
        "10000:MRNPageLoadSuccess:env": { "name": "10000:MRNPageLoadSuccess:env", "comparator": null, "values": ["prod"], "excepts": [] },
        "10000:MRNPageLoadSuccess:arch_type": { "name": "10000:MRNPageLoadSuccess:arch_type", "comparator": null, "values": ["new"], "excepts": [] }
      }
    }
  ]
}
```

#### 动态字段说明

根据不同指标/平台/粒度，需要动态替换：

| 字段路径 | 含义 | 动态规则 |
|----------|------|---------|
| `attributeInfo.strategyName` | 策略名 | 按命名规范生成 |
| `attributeInfo.level` | 告警级别 | P0=0, P1=1, P2=2, P3=3 |
| `rules[0].configs[0].conditions[0].subConditions[0].text` | 阈值 | 从 KM 表格读取 |
| `rules[0].configs[0].conditions[0].subConditions[0].operator` | 比较符 | `<` 或 `>` |
| `rules[0].configs[0].conditions[0].subConditions[0].minute` | 连续分钟数 | 从 KM 表格读取 |
| `rules[0].configs[0].conditions[0].subConditions[0].hit` | 命中次数 | 同 minute |
| `rules[0].groupBys` | 分组 | 分业务: `["10000:{metricId}:biz"]`，大盘: `[]` |
| `rules[0].attributes["raptor-MRN-metric"].values` | 指标 | `["{metricId}"]` |
| `rules[0].attributes["10000:{metricId}:platform"]` | 平台维度 | key 和 values 都含 metricId |
| `rules[0].attributes["10000:{metricId}:env"]` | 环境维度 | key 含 metricId，values 固定 `["prod"]` |

**关键**: 
- attributes 中的维度 key 包含 metricId，不同指标的 key 名不同。切换指标时必须删除旧 key、添加新 key。
- **每个维度对象必须包含 `name` 字段，值等于该维度的 key**（如 `"raptor-MRN-metric": { "name": "raptor-MRN-metric", ... }`）。`name` 为 null 会导致策略被平台自动禁用。
- 建议同时包含 `comparator: null` 和 `excepts: []` 字段以保持与平台返回格式一致。

### 第三.5步：浏览器导航到 Raptor

在执行创建/编辑操作前，确保浏览器在 Raptor 域名下：

```javascript
// 导航到 MRN 项目告警策略列表
navigate("https://raptor.mws.sankuai.com/front-end-report/alarm/alarm-strategy/index?alarmAppName=MRN&alarmAppKey=MRN&appkey=MRN")
// 等待页面加载完成后再执行 fetch
```

**验证 session 有效性**（可选）：
```javascript
const test = await fetch('/raptor/alarmMeta/strategyList?scopeType=mrn&scope=MRN&category=MRN-metric');
const data = await test.json();
// 如果 data.code === 10000，说明 session 有效
```

### 第四步：批量创建策略

每个指标需创建 6 条策略（3 平台 × 2 粒度）：

```javascript
async function createStrategies() {
  const platforms = ['android', 'ios', 'Harmony'];
  const metrics = [
    { id: 'MRNPageLoadSuccess', name: '页面加载成功率', op: '<', text: '0.999', display: '<99.9%' },
    { id: 'MRNPageExitSuccess', name: '页面退出成功率', op: '<', text: '0.97', display: '<97%' },
    { id: 'MRNJSErrorRate', name: 'JS错误率', op: '>', text: '0.008', display: '>8‰', isComposite: true, atomMetrics: ['MRNSoftException', 'MRNFatalException', 'MRNRenderTime'] },
    { id: 'MRNBundleDownload', name: '包下载成功率', op: '<', text: '0.93', display: '<93%' }
  ];
  const minute = 5;
  const hit = 5;
  const level = 3;

  const results = [];

  for (const metric of metrics) {
    for (const platform of platforms) {
      for (const type of ['分业务', '大盘']) {
        const groupBys = type === '分业务' ? [`10000:${metric.id}:biz`] : [];
        const strategyName = `[P${level}] ${platform} MRN ${metric.name}连续${minute}分钟 ${metric.display} ${type}`;

        const body = {
          alarmType: 1,
          scope: "MRN",
          scopeType: "mrn",
          category: "MRN-metric",
          status: 0,
          triggerType: 1,
          sameGroupBy: true,
          attributeInfo: { strategyName, level, note: "", degradeLink: "" },
          coverage: { id: 0, name: "不下发" },
          contactInfo: {
            maxTimes: -1,
            teamIds: [189970],
            channel: 2,
            time: { start: "00:00", end: "08:00" },
            acTeamIds: []
          },
          countryZone: { region: "CN", zone: 8, cityId: 1, regionName: "中国大陆/北京" },
          rules: [{
            id: 1,
            templateId: 0,
            nodata: { valid: false, nullNeedAlarm: true, value: 0 },
            configs: [{
              timeRanges: [{ startTime: "00:00", endTime: "23:59", days: [1,2,3,4,5,6,7,8] }],
              conditions: [{
                subConditions: [{ minute, type: "Absolute", text: metric.text, hit, operator: metric.op }],
                patternId: 0
              }]
            }],
            groupBys,
            attributes: {
              "raptor-MRN-metric": { name: "raptor-MRN-metric", comparator: null, values: [metric.id], excepts: [] },
              "raptor-metric-type": { name: "raptor-metric-type", comparator: null, values: ["avg"], excepts: [] },
              [`10000:${metric.id}:env`]: { name: `10000:${metric.id}:env`, comparator: null, values: ["prod"], excepts: [] },
              // 复合指标(如MRNJSErrorRate)的platform/arch_type必须拆解到全部原子指标
              ...(metric.isComposite
                ? Object.fromEntries(metric.atomMetrics.flatMap(atom => [
                    [`10000:${atom}:platform`, { name: `10000:${atom}:platform`, comparator: null, values: [platform], excepts: [] }],
                    [`10000:${atom}:arch_type`, { name: `10000:${atom}:arch_type`, comparator: null, values: ["new"], excepts: [] }]
                  ]))
                : {
                    [`10000:${metric.id}:platform`]: { name: `10000:${metric.id}:platform`, comparator: null, values: [platform], excepts: [] },
                    [`10000:${metric.id}:arch_type`]: { name: `10000:${metric.id}:arch_type`, comparator: null, values: ["new"], excepts: [] }
                  }
              )
            }
          }]
        };

        const resp = await fetch('/raptor/alarmMeta/editStrategy', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body)
        });
        const data = await resp.json();
        results.push({ strategyName, code: data.code, id: data.result });
        
        // 避免请求过快
        await new Promise(r => setTimeout(r, 500));
      }
    }
  }
  return results;
}
```

### 第五步：新建策略默认禁用处理

Raptor 新建策略默认为 status=1（启用）。如需默认不生效，创建完成后立即批量禁用：

```javascript
async function batchDisable(strategyIds) {
  const results = [];
  for (const id of strategyIds) {
    const resp = await fetch('/raptor/alarmMeta/switchAlarmStrategy', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        status: 0,
        strategyId: id,
        scopeType: "mrn",
        scope: "MRN"
      })
    });
    const data = await resp.json();
    results.push({ id, success: data.code === 10000 });
  }
  return results;
}
```

### 第六步：校验通过后统一启用

```javascript
async function batchEnable(strategyIds) {
  const results = [];
  for (const id of strategyIds) {
    const resp = await fetch('/raptor/alarmMeta/switchAlarmStrategy', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        status: 1,
        strategyId: id,
        scopeType: "mrn",
        scope: "MRN"
      })
    });
    const data = await resp.json();
    results.push({ id, success: data.code === 10000 });
  }
  return results;
}
```

### 第七步：验证与汇报

创建完成后：

1. 使用 `GET /raptor/alarmMeta/strategy?strategyId={id}` 验证每条配置
2. 核对要点：
   - `scope` = `MRN`，`scopeType` = `mrn`，`category` = `MRN-metric`
   - `attributes` 中平台维度 key 和 values 匹配（`10000:{metricId}:platform` → 对应平台值）
   - `groupBys` 与策略名称中的"分业务/大盘"一致
   - 策略名称中的平台名与维度值一致
3. 生成编辑链接: `https://raptor.mws.sankuai.com/front-end-report/alarm/edit/{strategyId}?alarmAppKey=MRN&alarmAppName=`
4. 生成列表链接: `https://raptor.mws.sankuai.com/front-end-report/alarm/alarm-strategy/index?alarmAppName=MRN&alarmAppKey=MRN&appkey=MRN`

## API 参考

### 创建/编辑策略

```
POST /raptor/alarmMeta/editStrategy
Content-Type: application/json
```
- 不含 `strategyId` → 创建新策略
- 含 `strategyId` → 编辑已有策略（必须 GET 完整配置后整体回传）

**返回值**:
```json
{ "code": 10000, "result": 7480889 }
```
- `code: 10000` 表示成功
- `result` 字段即为新创建策略的 `strategyId`（创建时）或已有策略的 `strategyId`（编辑时）
- 批量创建时需收集每次返回的 `result` 值，用于后续的禁用/启用/验证操作

### 查询策略详情

```
GET /raptor/alarmMeta/strategy?strategyId={id}
```

返回完整策略配置 JSON，包含 `attributeInfo`、`rules`、`contactInfo`、`coverage` 等所有字段。用于编辑前获取原始配置或验证创建结果。

### 策略列表

```
GET /raptor/alarmMeta/strategyList?scopeType=mrn&scope=MRN&category=MRN-metric
```

返回该 scope 下所有策略的摘要信息（id、strategyTitle、status、creator 等）。可用于：
- 按 creator 过滤查询某人创建的策略
- 按 strategyTitle 关键字搜索策略
- 获取所有策略 ID 用于批量操作

### 启用/禁用策略

```
POST /raptor/alarmMeta/switchAlarmStrategy
Body: { "status": 0|1, "strategyId": {id}, "scopeType": "mrn", "scope": "MRN" }
```

**注意**: `editStrategy` 接口会忽略 status 字段，必须用 `switchAlarmStrategy` 控制启用状态。

### 删除策略

```
DELETE /raptor/alarmMeta/strategy?strategyId={id}
```

必须使用 HTTP DELETE 方法，POST 方式无法真正删除。

## 已知陷阱

1. **平台维度大小写**: MRN 项目使用 `android`/`ios`/`Harmony`，与 MSC 的 `Android`/`iOS`/`HarmonyOS` 不同。配错会导致告警无数据。验证方法：GET 一条已知正常的同平台策略，检查 attributes 中 platform 维度的实际 values。

2. **维度 key 含 metricId**: 切换指标时，attributes 中的 key 名（如 `10000:MRNPageLoadSuccess:platform`）也需要跟着换。不能仅改 values。常见错误：从 MRNPageLoadSuccess 模板 clone 给 MRNJSErrorRate 时，忘记把 key 中的 metricId 替换。

3. **新建策略默认启用**: Raptor 创建策略后 status=1（启用），即使请求体中传 `"status": 0` 也会被忽略。如需默认不生效，必须在创建成功后立即调用 switchAlarmStrategy 将其禁用。

4. **editStrategy 必须回传完整配置**: 编辑时先 GET 完整 JSON，修改目标字段后整体 POST，否则未传字段会被置空（如 coverage 字段丢失会导致 Raptor 编辑页面白屏）。

5. **conditions 嵌套路径**: 阈值位于 `rules[0].configs[0].conditions[0].subConditions[0]`，不是 `rules[0].conditions[0]`。JSON 结构为 rules → configs → conditions → subConditions 四层嵌套。

6. **sameGroupBy 字段**: 多 rules 时需要 `"sameGroupBy": true`，否则可能报"groupBy维度必须一致"错误。

7. **策略名称与维度值一致性**: 策略名称中的平台标识（如 `[P3] ios MRN ...`）必须与 attributes 中实际配置的 platform 维度值完全一致。曾出现名称写 `iOS` 但维度选 `ios` 导致用户混淆需要返工修改的情况。

8. **XTable Canvas 渲染**: KM 多维表格使用 Canvas 绘制，无法用 `document.querySelectorAll("td")` 等 DOM 方法抓取内容。必须通过 `/api/collaboration/xtable/{tableId}/chunkData` API 获取原始数据。

9. **fetch 返回 HTML**: 如果 fetch Raptor API 后拿到的 response 不是 JSON（通常是 HTML 登录页），说明浏览器不在正确域名或 session 过期。需要先 navigate 到 Raptor 页面再重试。

10. **批量创建时的请求间隔**: 连续快速创建多条策略可能触发服务端限流。建议每次创建后 sleep 500ms（`await new Promise(r => setTimeout(r, 500))`）。

11. **attributes 中 name 字段必须显式赋值**: 创建策略时，`rules[0].attributes` 中每个维度对象的 `name` 字段**必须**显式设置为该维度的 key 值（即与 attributes 的 key 相同）。如果 `name` 为 `null` 或缺失，策略虽然能创建成功，但会被 Raptor 平台自动禁用（status 被系统重置为 0），且无法通过 switchAlarmStrategy 持久启用。

    **正确写法**（每个维度都包含 `name` 字段）：
    ```json
    "attributes": {
      "raptor-MRN-metric": { "name": "raptor-MRN-metric", "comparator": null, "values": ["MRNPageLoadSuccess"], "excepts": [] },
      "raptor-metric-type": { "name": "raptor-metric-type", "comparator": null, "values": ["avg"], "excepts": [] },
      "10000:MRNPageLoadSuccess:platform": { "name": "10000:MRNPageLoadSuccess:platform", "comparator": null, "values": ["android"], "excepts": [] },
      "10000:MRNPageLoadSuccess:env": { "name": "10000:MRNPageLoadSuccess:env", "comparator": null, "values": ["prod"], "excepts": [] },
      "10000:MRNPageLoadSuccess:arch_type": { "name": "10000:MRNPageLoadSuccess:arch_type", "comparator": null, "values": ["new"], "excepts": [] }
    }
    ```

    **错误写法**（name 为 null，会导致策略被自动禁用）：
    ```json
    "attributes": {
      "raptor-MRN-metric": { "name": null, "values": ["MRNPageLoadSuccess"] },
      ...
    }
    ```

    **修复方法**：如果已创建的策略因 name=null 被自动禁用，需要 GET 完整配置 → 遍历 attributes 将所有 `name: null` 改为 key 值 → POST editStrategy 回传 → 再 switchAlarmStrategy 启用。

12. **arch_type 维度**: MRN Cat 告警需要额外配置 `10000:{metricId}:arch_type` 维度，值固定为 `["new"]`，表示新架构。漏配此维度不会导致策略被禁用，但可能影响数据过滤准确性。

13. **复合指标的 platform / arch_type 维度必须拆解为原子指标**: MRNJSErrorRate 是复合指标，Raptor 中**不存在** `10000:MRNJSErrorRate:platform` 和 `10000:MRNJSErrorRate:arch_type` 维度。配置这些维度虽不会报错，但实际无过滤效果。**正确做法**：对其依赖的全部原子指标（MRNSoftException、MRNFatalException、MRNRenderTime）分别设置 platform 和 arch_type 维度。详见下方「复合指标维度配置」章节。

## 复合指标维度配置

MRN Cat 复合指标（当前仅 MRNJSErrorRate）的 platform 和 arch_type 维度在 Raptor 中不直接存在于复合指标本身，**必须通过其依赖的全部原子指标的对应维度来实现过滤**。此规则与 arch_type 维度处理方式一致——两者都需要展开到所有原子指标。

### 复合指标与原子指标映射

| 复合指标 | 依赖的原子指标 | 说明 |
|---------|-------------|------|
| MRNJSErrorRate | MRNSoftException, MRNFatalException, MRNRenderTime | JS错误率 = (Soft + Fatal) / RenderTime |

### 正确的维度配置（以 Harmony 平台为例）

```json
"attributes": {
  "raptor-MRN-metric": { "name": "raptor-MRN-metric", "comparator": null, "values": ["MRNJSErrorRate"], "excepts": [] },
  "raptor-metric-type": { "name": "raptor-metric-type", "comparator": null, "values": ["avg"], "excepts": [] },
  "10000:MRNJSErrorRate:env": { "name": "10000:MRNJSErrorRate:env", "comparator": null, "values": ["prod"], "excepts": [] },
  "10000:MRNSoftException:platform": { "name": "10000:MRNSoftException:platform", "comparator": null, "values": ["Harmony"], "excepts": [] },
  "10000:MRNFatalException:platform": { "name": "10000:MRNFatalException:platform", "comparator": null, "values": ["Harmony"], "excepts": [] },
  "10000:MRNRenderTime:platform": { "name": "10000:MRNRenderTime:platform", "comparator": null, "values": ["Harmony"], "excepts": [] },
  "10000:MRNSoftException:arch_type": { "name": "10000:MRNSoftException:arch_type", "comparator": null, "values": ["new"], "excepts": [] },
  "10000:MRNFatalException:arch_type": { "name": "10000:MRNFatalException:arch_type", "comparator": null, "values": ["new"], "excepts": [] },
  "10000:MRNRenderTime:arch_type": { "name": "10000:MRNRenderTime:arch_type", "comparator": null, "values": ["new"], "excepts": [] }
}
```

### 错误配置（无效，Raptor 中不存在该维度）

```json
"10000:MRNJSErrorRate:platform": { "name": "10000:MRNJSErrorRate:platform", "values": ["Harmony"] }
"10000:MRNJSErrorRate:arch_type": { "name": "10000:MRNJSErrorRate:arch_type", "values": ["new"] }
```

### 配置原则

1. **platform 与 arch_type 保持一致**：两者都必须拆解到全部原子指标，不能一个拆一个不拆
2. **env 维度无需拆解**：`10000:MRNJSErrorRate:env` 是有效维度，直接使用即可
3. **platform 维度值大小写**：`android`（全小写）、`ios`（全小写）、`Harmony`（首字母大写）
4. **非复合指标无需拆解**：MRNPageLoadSuccess、MRNPageExitSuccess、MRNBundleDownload 等原子指标直接使用 `10000:{metricId}:platform` 即可

## 基线分析与阈值制定

本章节描述如何查询三端历史数据，计算 μ-3σ 动态基线，为告警阈值制定提供数据支撑。MRN 框架有两类指标采集系统，查询路径不同：

| 指标类型 | project | 查询路径 | 数据粒度 | 示例指标 |
|---------|---------|---------|---------|---------|
| MRN-Babel | `PERF_MRN` | 路径 A：MCP sdk-perf | 天级（30天） | 预热成功率、白屏率 |
| MRN-Cat | `meituan` | 路径 B：Cat queryTrends | 天级（30天）或分钟级（7天×1440点） | 页面加载成功率、JS错误率 |

**路径选择规则**：查看 XTable 行映射中的 `project` 字段 — `PERF_MRN` 走路径 A，`meituan` 走路径 B。

### 路径 A：MCP sdk-perf（Babel 指标，天级30天）

使用 `sdk-perf` MCP 的 `perf_time_data_post_json` 工具查询 Raptor Prism timeData 接口：

```json
{
  "agg": "DAY",
  "startTime": "2026-04-18",
  "endTime": "2026-05-17",
  "metricsName": "mrn.preload.success.rate",
  "metricsType": "NOTMetricsType",
  "filters": {
    "os": ["Android"]
  },
  "methods": ["avg"],
  "project": "PERF_MRN"
}
```

**三端 OS 维度值**（注意与告警策略 platform 值不同）：

| 平台 | timeData filters.os | 告警策略 platform |
|------|-------------------|-----------------|
| Android | `Android` | `android` |
| iOS | `iOS` | `ios` |
| HarmonyOS | `HarmonyOS` | `Harmony` |

**约束**：
- `filters` 必须是对象格式 `{"os": ["Android"]}`，不是数组
- 必须包含 `methods: ["avg"]` 字段
- `project=meituan` 时此工具返回全 0（已知 bug），必须走路径 B

**验证数据有效性**：
```python
values = [item['value'] for item in data['avg'] if item['value'] is not None]
if all(v == 0 for v in values) or len(values) == 0:
    # 数据无效，切换路径 B
```

### 路径 B：Cat queryTrends（Cat 指标专用）

Cat 指标（project=meituan）无法通过 timeData 接口查询，必须使用 Cat queryTrends API。

**→ 委托 `metric-baseline-analyzer` skill 的路径 D 执行数据采集和统计计算。**

调用时提供以下 MRN 特有参数：

| 参数 | MRN 值 |
|------|--------|
| appId | `10000` |
| metricKey | 见下方指标速查表的 metricId 列 |
| platform tagId | 非复合指标统一 `5001`；复合指标的原子指标各有不同（见下方映射表） |
| Android valueId | 非复合指标 `247960082`；复合指标的原子指标各有不同 |
| iOS valueId | 非复合指标 `247960197`；复合指标的原子指标各有不同 |
| HarmonyOS valueId | 非复合指标 `2227118594`；复合指标的原子指标各有不同 |
| 复合指标 types | MRNJSErrorRate 必须传 `[]`，其余传 `['AVG', 'COUNT']` |

`metric-baseline-analyzer` 路径 D 已内置：queryTrends API 格式、singleParams 包裹、逐天查询（分钟级）、天级跨度查询、Cookie 缓存机制、浏览器 evaluate 方式、统计计算（μ/σ/μ-3σ/μ+3σ）、连续N分钟回测算法。

**统计计算和阈值选择**也由 `metric-baseline-analyzer` Step 2/3 完成，规则：正向指标（成功率类）用 μ-3σ 下限，反向指标（错误率类）用 μ+3σ 上限。三端差异大时分端设阈值。

#### 复合指标分平台分析——原子指标拆解法（MRNJSErrorRate）

**核心问题**：MRNJSErrorRate 是服务端计算的复合指标（分子÷分母），**不能**直接对其添加 tagValueFilters 进行平台过滤（返回空数据或异常数据）。必须拆解为三个原子指标，分别按平台查询 COUNT 数据后逐分钟计算。

**计算公式**：
```
JSErrorRate = (MRNSoftException + MRNFatalException) / MRNPageLoadSuccess × 1000‰
```

**原子指标 platform 维度映射**（各指标 tagId/valueId 互不相同！）：

| 原子指标 | platform tagId | Android valueId | iOS valueId | HarmonyOS valueId | types |
|---------|---------------|-----------------|-------------|-------------------|-------|
| MRNSoftException | 5001 | 247981031 | 247971940 | 2226260860 | `['COUNT']` |
| MRNFatalException | **5004** | 247985282 | 247971948 | 2226193612 | `['COUNT']` |
| MRNPageLoadSuccess | 5001 | 247960082 | 247960197 | 2227118594 | `['COUNT']` |

**关键注意事项**：
1. MRNFatalException 的 platform tagId 是 **5004**（不是 5001），不要假设所有指标共用同一 tagId
2. 各原子指标的 platform valueId 完全不同，**绝对不能**套用其他指标的 valueId
3. 原子指标查询次数时 `types` 参数使用 `['COUNT']`，返回值列名为 `DATA-总数`
4. 每天每平台需并行发起 3 个 API 请求（Soft + Fatal + Success），7天×3平台=63 个请求
5. API 路径为 `/cat/mobile/metric/queryTrends`（不是旧路径 `/api/cat/queryTrends`）
6. 请求体为对象格式 `{ appId: 10000, singleParams: [...] }`（不是数组）

**查询和计算流程**：
```javascript
// 每天每平台：并行查3个原子指标 → 逐分钟计算错误率
const [soft, fatal, success] = await Promise.all([
  queryTrends('MRNSoftException', date, tagId=5001, valueId=androidSoftId),
  queryTrends('MRNFatalException', date, tagId=5004, valueId=androidFatalId),
  queryTrends('MRNPageLoadSuccess', date, tagId=5001, valueId=androidSuccessId),
]);
// 逐分钟：rate_i = (soft_i + fatal_i) / success_i × 1000‰
```

**维度枚举发现命令**（验证/查找新指标的 tagId 和 valueId）：
```
GET /cat/mobile/metric/queryTag?appId=10000&metric={metricKey}
```

**已验证数据示例**（2026-05-18 Android）：
- SoftException=1,251,473 + FatalException=13,324 → 分子=1,264,797
- PageLoadSuccess=985,286,672 → 分母
- 天级 JSErrorRate = 1,264,797 / 985,286,672 × 1000 = 1.284‰ ✓

### 基线分析报告输出格式

分析结果写入 XTable 时严格遵循以下格式：

```
【7天分钟级基线(5.11-5.17)】
Android：μ=99.98%，σ=0.0099%，μ-3σ=99.95%，最低99.92%，日均10.6亿样本。
iOS：μ=99.98%，σ=0.0066%，μ-3σ=99.96%，最低99.93%，日均6.1亿样本。
HarmonyOS：μ=99.90%，σ=0.0416%，μ-3σ=99.78%，最低99.44%，日均4800万样本。
```

**数值精度规范**：
- 百分数（μ、μ-3σ/μ+3σ、最低/最高）：保留 **2位小数**，如 `99.98%`、`96.52%`
- 小数（σ、‰单位数值）：保留 **4位有效数字**，如 `0.0099%`、`0.7231%`、`2.605‰`
- 日均样本量：用"亿"或"万"为单位取整

**格式要点**：
1. 标题行独占一行，含分析周期日期范围和数据点数
2. 每个端独占一行，句号结尾
3. 只保留纯统计数据：μ、σ、μ-3σ（或μ+3σ）、最低值（或最高值）、日均样本量
4. 不包含回测触发信息（归属阈值回测列）
5. 不包含结论段落
6. 反向指标用 μ+3σ 替代 μ-3σ，用"最高"替代"最低"

**XTable 富文本写法**（使用 `paragraph` 节点换行）：

```json
[[[
  {"type":"text","value":"【7天分钟级基线(5.11-5.17)】"},
  {"type":"paragraph","value":" "},
  {"type":"text","value":"Android：μ=99.98%，σ=0.0099%，μ-3σ=99.95%，最低99.92%，日均10.6亿样本。"},
  {"type":"paragraph","value":" "},
  {"type":"text","value":"iOS：μ=99.98%，σ=0.0066%，μ-3σ=99.96%，最低99.93%，日均6.1亿样本。"},
  {"type":"paragraph","value":" "},
  {"type":"text","value":"HarmonyOS：μ=99.90%，σ=0.0416%，μ-3σ=99.78%，最低99.44%，日均4800万样本。"}
]]]
```

**注意**：XTable 富文本中 `\n` 不会渲染为换行，必须使用 `{"type":"paragraph","value":" "}` 节点实现换行。

### 三端阈值建议输出格式

**格式规范（简洁优先）**：

```
Android：<97%（连续5min），样本量>=100
iOS：<97%（连续5min），样本量>=100
HarmonyOS：<87%（连续5min），样本量>=30
```

每端一行，格式为 `{平台}：{方向}{阈值百分比}（连续{N}min）[，样本量>={阈值}]`。

**规则**：
- 阈值基于 μ-3σ 向安全方向取整
- 阈值统一使用百分比形式（如 `<97%`、`>2.2‰`），不使用小数形式（如 ~~<0.97~~）
- 样本量过滤仅在分析时使用了样本量过滤时标注，不需要过滤时省略
- 不附加多余的解释说明（如基线偏低原因、σ值等），保持简洁
- 如有特殊说明需求，放在基线分析列而非阈值列

**连续时间（N）确定规则**：
- 若用户明确指定连续触发时间，直接使用用户指定值
- 若用户未指定，根据基线分析自行推荐：参考 σ 波动幅度和样本量，σ 较大或样本量较少的指标建议较长连续时间（如 5-10min）以避免误报，σ 极小且样本量充足的指标可用较短时间（如 3-5min）
- 默认推荐值为 5min

### 分析结果回写 XTable

使用 `citadel-database` CLI 的 `updateData` 命令将结果写入多维表格：

> 回写 XTable 属于"在已有数据基础上操作"。用户需提供目标 tableId、基线分析列 columnId、三端阈值列 columnId 和目标 rowId。如果用户未指定，**必须停下询问**"请提供要回写的 XTable tableId 和目标列 columnId"。

```bash
# 写入基线分析列（富文本类型，使用 paragraph 换行）
oa-skills citadel-database updateData \
  --tableId {tableId} \
  --rowIds "{rowId}" \
  --columnIds "{baselineColumnId}" \
  --data '[[[{"type":"text","value":"【7天分钟级基线(...)】"},{"type":"paragraph","value":" "},{"type":"text","value":"Android：μ=..."},{"type":"paragraph","value":" "},{"type":"text","value":"iOS：μ=..."},{"type":"paragraph","value":" "},{"type":"text","value":"HarmonyOS：μ=..."}]]]' \
  --force-ciba --mis wb_makai02

# 写入三端阈值列（简洁格式，每行一个平台）
# 格式：{平台}：{方向}{阈值}（连续Nmin），样本量>={阈值}
# 规则：不需要样本量过滤时省略样本量部分
oa-skills citadel-database updateData \
  --tableId {tableId} \
  --rowIds "{rowId}" \
  --columnIds "{thresholdColumnId}" \
  --data '[["Android：<30%（连续5min），样本量>=100\niOS：<97%（连续5min），样本量>=100\nHarmonyOS：<87%（连续5min），样本量>=30"]]' \
  --mis wb_makai02
```

**XTable 列映射参考**（以历史使用的表格为例，实际以用户提供的表格为准）：

| columnId | 列名 | 用途 |
|----------|------|------|
| 1 | 状态 | 多选：完成/待优化/未开启/进行中 |
| 2 | 监控项 | 指标名称 + metricId |
| 3 | 指标类型 | MRN-Babel / MRN-Cat |
| 6 | 告警阈值 | 当前配置的阈值 |
| 7 | 基线分析 | ← 写入基线分析报告 |
| 8 | 阈值回测 | 回测结果（由 backtest skill 填写） |
| 1342241010353 | 三端阈值 | ← 写入三端阈值建议 |

> 上述 columnId 仅为参考。执行前应通过 `oa-skills citadel-database getColumns --tableId {tableId}` 确认实际列结构。

**行映射参考**：

| rowId | 指标 | project | metricsName |
|-------|------|---------|-------------|
| 1 | 预热成功率 | PERF_MRN | mrn.preload.success.rate |
| 2 | 页面加载成功率 | meituan | MRNPageLoadSuccess |
| 3 | 页面退出成功率 | meituan | MRNPageExitSuccess |
| 4 | 渲染超时白屏率 | PERF_MRN | mrn.page.white.screen.timeout.rate |
| 5 | 用户视角白屏率 | PERF_MRN | mrn.page.white.screen.count.rate |
| 6 | JS错误率 | meituan | MRNJSErrorRate |
| 7 | 元信息下载成功率 | PERF_MRN | mrn.metainfo.download.success.rate |
| 8 | 包下载成功率 | meituan | MRNBundleDownload |

> 上述 rowId 映射仅为参考。执行前应通过 `oa-skills citadel-database queryTableData --tableId {tableId}` 确认实际行数据。

### 基线分析完整流程

1. **确定目标指标** — 用户指定或从 XTable 读取
2. **判断数据采集路径** — Babel 指标走路径 A（MCP sdk-perf），Cat 指标委托 `metric-baseline-analyzer` 路径 D
3. **三端分别采集数据** — 传入 MRN 特有参数（appId=10000、metricKey、platform valueIds），由子 skill 完成 queryTrends 查询和逐天循环
4. **统计计算** — 由 `metric-baseline-analyzer` Step 2 完成（μ/σ/μ-3σ/分位数/最差时段）
5. **生成报告文本** — 按本 skill 的报告格式规范组装（paragraph 换行）
6. **生成阈值建议** — 基于 μ-3σ 向安全方向取整
7. **回写 XTable** — 使用 `citadel-database` CLI 分别写入基线分析列和三端阈值列
8. **可选：回测验证** — 委托 `mrn-strategy-backtest` skill 验证"连续N分钟"触发频次
9. **验证写入** — queryTableData 确认写入成功

### 已知陷阱（基线分析）

> 完整的 queryTrends 陷阱列表（body 格式、逐天查询、Cookie 过期、复合指标 types、连续性判定等）见 `metric-baseline-analyzer` skill 的"常见问题"章节。以下仅列出 MRN 特有的补充：

1. **HarmonyOS 样本量小**：日均样本量远小于 Android/iOS，分钟级波动更大。同一阈值在 Harmony 触发频次可能是 Android 的 10 倍以上，需分平台设阈值。
2. **凌晨低流量时段**：0:00-6:00 样本量骤降，波动加剧，评估时关注工作时段（8:00-22:00）。
3. **浏览器 evaluate 超时**：三端×7天=21 请求默认 30s 会超时，需设 `"timeout": 90000` 或分平台查询。
4. **复合指标不支持直接分平台过滤**：MRNJSErrorRate 对 tagValueFilters 添加 platform 维度时返回空/异常数据。必须拆解为原子指标（MRNSoftException + MRNFatalException + MRNPageLoadSuccess）分别查 COUNT，然后逐分钟手动计算比率。详见上方「原子指标拆解法」章节。
5. **各原子指标 tagId/valueId 不通用**：MRNFatalException 的 platform tagId 是 5004 而非 5001；各指标的 valueId 也完全不同。查询前必须通过 `GET /cat/mobile/metric/queryTag?appId=10000&metric={metricKey}` 确认。
6. **原子指标 types 参数**：查询原子指标次数时 types 传 `['COUNT']`（返回列名 `DATA-总数`），与复合指标整体查询的 `[]` 和非复合指标的 `['AVG']` 均不同。
7. **API 路径已变更**：旧路径 `/api/cat/queryTrends` 已失效（PathNotMatchException），正确路径为 `/cat/mobile/metric/queryTrends`。
8. **请求体格式为对象非数组**：`{ appId: 10000, singleParams: [...] }` 是正确格式，直接传 `[{...}]` 数组会报参数解析错误。
9. **HarmonyOS 数据拐点**：HarmonyOS 某些指标可能因发版修复出现阶跃（如 JSErrorRate 从 98‰ 骤降至 35‰），基线分析时应分段处理或标注拐点日期，取近期稳态数据计算基线。

## 指标速查表

| 指标中文名 | metricId | 方向 | P2阈值示例 | project | metricsName |
|-----------|----------|------|-----------|---------|-------------|
| 预热成功率 | 291968 (Raptor) | 越大越好 (< 告警) | <99.9% | PERF_MRN | mrn.preload.success.rate |
| 页面加载成功率 | MRNPageLoadSuccess | 越大越好 (< 告警) | <99.9%(连续5min) | meituan | MRNPageLoadSuccess |
| 页面退出成功率 | MRNPageExitSuccess | 越大越好 (< 告警) | <97%(连续5min) | meituan | MRNPageExitSuccess |
| 渲染超时白屏率 | - | 越小越好 (> 告警) | >0.7‰ | PERF_MRN | mrn.page.white.screen.timeout.rate |
| 用户视角白屏率 | - | 越小越好 (> 告警) | >2.5‰ | PERF_MRN | mrn.page.white.screen.count.rate |
| JS错误率 | MRNJSErrorRate | 越小越好 (> 告警) | >8‰(连续5min) | meituan | MRNJSErrorRate |
| 元信息下载成功率 | - | 越大越好 (< 告警) | <96% | PERF_MRN | mrn.metainfo.download.success.rate |
| 包下载成功率 | MRNBundleDownload | 越大越好 (< 告警) | <93%(连续5min) | meituan | MRNBundleDownload |

## 典型操作场景

### 场景1：从 KM 文档批量创建某级别告警

完整流程：
1. 导航浏览器到 KM 文档 → 获取 tableId → 逐列请求 chunkData → 解析阈值
2. 向用户输出配置方案表格（指标×平台×粒度），等待确认
3. 导航浏览器到 Raptor → 验证 session → 批量创建策略
4. 收集所有新 strategyId → 批量禁用
5. 向用户汇报创建结果（含编辑链接）
6. 用户确认校验通过后 → 批量启用

### 场景2：参照既有策略创建新策略

完整流程：
1. GET 参照策略的完整配置 JSON
2. Deep clone 后修改差异字段（平台、指标、命名等）
3. **删除** clone 中的 `strategyId` 字段（否则会覆盖原策略）
4. 修改 attributes 中的维度 key（因为 key 含 metricId）
5. 提交创建请求

### 场景3：编辑已有策略

完整流程：
1. GET 策略详情（获取完整 JSON）
2. 修改目标字段（保持其余字段不变）
3. POST 完整 JSON 回 editStrategy
4. 再次 GET 验证修改结果

### 场景4：查询某人创建的所有策略

完整流程：
1. GET strategyList 获取全量列表
2. 按 creator 字段过滤（前端过滤，API 不支持服务端筛选）
3. 输出策略列表（id、名称、状态）

### 场景5：维度值不确定时的验证流程

当对某个维度的可选值拿不准时：
1. 在 strategyList 中找到一条已知正确的同类策略（如已在 Raptor 页面上确认正常的）
2. GET 该策略详情
3. 查看 `rules[0].attributes` 中对应维度的 values
4. 以此为准配置新策略

### 场景5.5：修复 attributes.name=null 导致的自动禁用

**症状**：策略通过 switchAlarmStrategy 启用后不久又被系统自动禁用（status 重置为 0）。

**诊断**：GET 策略详情，检查 `rules[0].attributes` 中各维度的 `name` 字段是否为 null。

**修复流程**：
```javascript
async function fixAttributeNames(strategyIds) {
  var results = [];
  for (var i = 0; i < strategyIds.length; i++) {
    var id = strategyIds[i];
    // 1. 获取完整配置
    var r = await fetch('/raptor/alarmMeta/strategy?strategyId=' + id);
    var d = await r.json();
    var strategy = d.result;
    // 2. 修复 attributes 中所有 name=null 的字段
    var attrs = strategy.rules[0].attributes;
    for (var k in attrs) {
      if (attrs[k].name === null) {
        attrs[k].name = k;  // name 值等于 key
      }
    }
    // 3. 提交修复
    var resp = await fetch('/raptor/alarmMeta/editStrategy', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(strategy)
    });
    var res = await resp.json();
    results.push({ id: id, code: res.code, success: res.code === 10000 });
  }
  return results;
}
```

修复后再调用 switchAlarmStrategy 启用，策略将不再被自动禁用。

### 场景6：三端基线分析并制定阈值

完整流程：
1. 确认目标指标（用户指定或从 XTable 选取）
2. 根据 project 字段选路径 — `PERF_MRN` 走路径 A（MCP sdk-perf），`meituan` 委托 `metric-baseline-analyzer` 路径 D
3. 传入 MRN 参数（appId=10000、metricKey、platform valueIds），由子 skill 完成三端数据采集和统计计算
4. 按本 skill 报告格式规范组装输出 → 回写 XTable（基线分析列 + 三端阈值列）
5. queryTableData 验证写入

### 场景7：基线 → 阈值 → 告警配置 全链路

1. 执行场景6（基线分析）→ 确定各端阈值
2. 向用户输出策略配置方案（指标×平台×粒度×阈值）→ 等待确认
3. 执行场景1（批量创建策略）→ 可配合 backtest skill 回测验证

### 场景8：分平台阈值差异化

当三端 μ-3σ 差异大时（典型：HarmonyOS 样本量少、波动大）：
1. 对三个平台分别分析基线（通过不同 platform valueIds 调用 `metric-baseline-analyzer`）
2. 对比三端 μ、σ、μ-3σ 差异
3. 如 HarmonyOS 的 μ-3σ 远低于大盘阈值 → 分端配置不同阈值

**典型决策参考**：
- 大盘 μ=99.97%、μ-3σ=99.91% → 阈值 <99.9% 连续 5min 合理
- Harmony μ=99.91%、回测7天83次告警 → 放宽到 <99.8%

---

## 辅助能力通用规则

> **文档来源标识（强制）**：所有辅助能力（A/B/C）在输出或更新 KM 文档时，**必须**在文档头部（标题之后、正文之前）通过 CitadelXML 插入来源标识。统一使用：
>
> ```xml
> <blockquote>
> <p>本文档由 mrn-alarm-config skill 自动生成。如需调整，请通过 skill 执行后重新输出。</p>
> </blockquote>
> ```
>
> 操作方式统一为：`getDocumentXml` → 在 `<km-title>` 之后插入上述 blockquote → `updateDocumentByXml` 回传。
>
> 如果目标文档已有该标识块则保留不重复插入；如果没有则在标题之后插入。

---

## 辅助能力 A：同步告警配置清单到文档

> **定位**：将 Raptor 上已配策略的**当前状态**（策略名称 + Raptor 详情链接）以清单形式同步到 KM 文档，供团队查阅和管理。属于"配置台账"性质。
>
> **触发条件**：本能力**不列入主流程**，仅当用户明确要求"把策略/配置输出到文档"、"同步配置清单"、"更新告警配置文档"时才执行。日常配置告警后不主动执行。
>
> **输出文档**：由用户指定目标 contentId。如果用户未指定，**必须停下询问**"请提供要同步到的 KM 文档 ID（contentId）"，不得假设默认值。
>
> **与辅助能力 B 的区别**：本能力只做"现状记录"，不涉及阈值对比分析或修改建议。辅助能力 B 则输出对比分析报告和修改执行方案。

### 文档来源标识

输出的文档**开头**必须包含来源标识段落：

```xml
<blockquote>
<p>本文档由 mrn-alarm-config skill 自动生成。如需调整，请通过 skill 执行后重新输出。</p>
</blockquote>
```

如果是更新已有文档（非新建），则在文档最开头（标题之后、正文之前）追加或更新该标识块。

### 文档结构模板

以用户指定的目标文档为基础，按以下结构写入/更新：

```xml
<km-doc>
<km-title>MRN 监控告警配置规范及告警配置详情</km-title>
<km-catalog style="none" />

<!-- 来源标识 -->
<blockquote>
<p>本文档由 mrn-alarm-config skill 自动生成。如需调整，请通过 skill 执行后重新输出。</p>
</blockquote>

<!-- Raptor 入口链接 -->
<p>Babel指标地址：<a href="...">MRN新架构指标监控</a></p>
<p>Cat指标地址：<a href="...">MRN</a></p>

<!-- 阈值总览表（XTable 引用或静态表格） -->
<h2>告警阈值详情</h2>
...

<!-- 告警配置详情 -->
<h2>告警配置详情</h2>

<!-- 按指标分组的表格，每个 scope/category 一个 h3 -->
<h3>MRN-Cat 指标告警配置详情（{N}条）</h3>
<table responsive="false">
<tr>
  <th colwidth="[204]"><p>指标</p></th>
  <th colwidth="[658]"><p>告警策略</p></th>
</tr>
<!-- 每个指标一组：首行 td rowspan="{策略数}" 显示指标名，后续行只有策略列 -->
<tr>
  <td rowspan="{count}" colwidth="[204]" verticalAlign="middle"><p>{指标中文名}</p></td>
  <td colwidth="[658]"><p><a href="https://raptor.mws.sankuai.com/alarm/mrn/detail?category=MRN-metric&amp;mrn=MRN&amp;page=1&amp;pageSize=20&amp;strategy={strategyId}">{策略名称}</a></p></td>
</tr>
<tr>
  <td colwidth="[658]"><p><a href="...&amp;strategy={strategyId}">{策略名称}</a></p></td>
</tr>
...
</table>
</km-doc>
```

### 策略链接格式

告警策略详情链接统一使用：
```
https://raptor.mws.sankuai.com/alarm/mrn/detail?category=MRN-metric&mrn=MRN&page=1&pageSize=20&strategy={strategyId}
```

XML 中 `&` 必须转义为 `&amp;`，`<` 转义为 `&lt;`，`>` 转义为 `&gt;`。

### 表格合并单元格规则

- 同一指标的所有策略行共享第一列（指标名），通过 `rowspan="{策略总数}"` 合并
- 新增/删除策略时必须同步更新对应 `rowspan` 值和章节标题中的总条数

### 写入流程

> `{contentId}` 为用户指定的目标文档 ID，执行前必须已确认。

1. **获取文档 XML**：`oa-skills citadel getDocumentXml --contentId {contentId} --output /tmp/doc-{contentId}.xml --force-ciba --mis wb_makai02`
2. **修改 XML**：按模板格式插入/更新策略行，调整 rowspan 和标题计数
3. **回传文档**：`oa-skills citadel updateDocumentByXml --contentId {contentId} --file /tmp/doc-{contentId}.xml --step-version {stepVersion} --mis wb_makai02 --force-ciba`

### 注意事项

- 插入新行时无需手动生成 `nodeId`，学城后端会自动分配
- 已有行保留原始 `nodeId` 不变，避免触发协作冲突
- `stepVersion` 必须从 getDocumentXml 返回值中获取，传入过期版本会报冲突错误
- 更新文档前先向用户反馈变更内容（新增哪些行、修改哪些 rowspan），等待确认后执行

---

## 辅助能力 B：全量对比分析与三端独立阈值修改方案

> **定位**：将所有已配策略的**当前阈值**与 XTable 中最新的**三端独立基线建议阈值**逐条对比，输出系统性问题总结 + 逐策略修改/禁用明细表，并在用户确认后批量执行修改。属于"优化决策 + 执行"性质。
>
> **触发条件**：本能力**不列入主流程**，仅当用户明确要求"全量分析告警策略"、"整理告警修改方案"、"三端独立阈值对比"、"输出修改方案"时才执行。
>
> **数据来源**：需要从已有 KM 文档读取策略配置和 XTable 阈值建议。如果用户未指定来源文档和表格 ID，**必须停下询问**"请提供策略配置来源的 KM 文档 ID 和 XTable tableId"。
>
> **输出文档**：全新输出的修改方案报告。如果用户未指定输出文档 ID，则通过 `oa-skills citadel createDocument` 在用户空间下自动新建文档保存。
>
> **与辅助能力 A 的区别**：辅助能力 A 只记录"现状清单"（有哪些策略、链接是什么）；本能力做"诊断 + 处方"（现有阈值哪里不合理、应该怎么改、改完验证）。

### 两种辅助能力速览

| 对比项 | 辅助能力 A：同步配置清单 | 辅助能力 B：三端阈值修改方案（本章节） |
|--------|------------------------|--------------------------------------|
| 性质 | 配置台账（现状记录） | 优化方案（诊断 + 执行） |
| 触发场景 | "把策略输出到文档"、"同步配置清单" | "全量分析告警"、"整理修改方案" |
| 输出内容 | 策略列表 + Raptor 链接 | 系统性问题总结 + 逐策略修改明细 + 操作汇总 |
| 文档格式 | CitadelXML（合并单元格表格） | CitadelMD（分析报告） |
| 目标文档 | 用户指定（询问） | 全新输出，自动新建 |
| 是否执行修改 | 否（仅记录） | 是（用户确认后批量修改阈值/禁用） |

### 文档来源标识

按通用规则，通过 CitadelXML 在标题之后插入 blockquote 来源标识（见「辅助能力通用规则」）。

### 完整工作流程

#### 第一步：获取现有告警策略配置

> 需要用户提供来源文档 contentId。如果用户未指定，停下询问。

1. 从用户指定的来源文档「告警配置详情」章节读取所有已配策略（策略ID、策略名称、当前阈值）
2. 分为两类：MRN-Cat（scope=MRN, scopeType=mrn）和 MRN-Babel（scope=MRN新架构指标监控, scopeType=scout-project）
3. 统计总条数

#### 第二步：获取 XTable 最新三端阈值建议

> 需要用户提供 tableId 和「三端阈值」列的 columnId。如果用户未指定，停下询问。

1. 从用户指定的 XTable 读取「三端阈值」列
2. 解析每行的三端独立阈值格式：`Android：<0.9995（连续5min）\niOS：<0.9996（连续5min）\nHarmonyOS：<0.9978（连续5min）`
3. 将百分比/千分比阈值转换为小数形式，记录各端目标值

#### 第三步：逐策略对比分析

对每条策略执行：
1. 从策略名称中提取平台（android/ios/Harmony → 对应 Android/iOS/HarmonyOS 阈值）
2. 对比当前阈值 vs 该端建议阈值
3. 判定操作类型：
   - **收紧阈值**：建议值比当前更严格
   - **放宽阈值**：建议值比当前更宽松
   - **保持/微调**：差异 <0.5%
   - **禁用策略**：建议为"—"或用户明确要求禁用
   - **暂不处理**：用户指定排除的指标

#### 第四步：组装文档内容

按以下结构生成 CitadelXML 格式报告（通过 `getDocumentXml` + `updateDocumentByXml` 写入）：

```xml
<km-doc>
<km-title>MRN 告警策略优化方案-三端独立阈值</km-title>
<blockquote>
<p>本文档由 mrn-alarm-config skill 自动生成。如需调整，请通过 skill 执行后重新输出。</p>
</blockquote>

<h2>一、系统性问题总结</h2>
<ol>
<li><strong>三端统一阈值不适配各端基线</strong>：{描述问题}</li>
<li><strong>阈值与基线严重偏离</strong>：{描述问题}</li>
<li><strong>HarmonyOS 特殊性未考虑</strong>：{描述问题}</li>
<li><strong>操作汇总</strong></li>
</ol>
<!-- 操作汇总表格 -->
<table>
<tr>
  <th><p>操作类型</p></th>
  <th><p>数量</p></th>
  <th><p>说明</p></th>
</tr>
<tr><td><p>修改阈值</p></td><td><p>{N} 条</p></td><td><p>Cat {n1}条 + Babel {n2}条</p></td></tr>
<tr><td><p>禁用策略</p></td><td><p>{N} 条</p></td><td><p>{说明}</p></td></tr>
<tr><td><p>暂不处理</p></td><td><p>{N} 条</p></td><td><p>{原因}</p></td></tr>
<tr><td><p><strong>总计</strong></p></td><td><p><strong>{N} 条</strong></p></td><td><p>—</p></td></tr>
</table>

<h2>二、MRN-Cat 指标修改方案（{N}条，排除{排除项}）</h2>
<h3>2.x {指标中文名}（{metricId}）— {N}条</h3>
<!-- 逐策略修改明细表 -->
<table>
<tr>
  <th><p>序号</p></th>
  <th><p>策略ID</p></th>
  <th><p>策略名称</p></th>
  <th><p>当前阈值</p></th>
  <th><p>建议修改为</p></th>
  <th><p>操作类型</p></th>
</tr>
<tr>
  <td><p>{seq}</p></td>
  <td><p>{strategyId}</p></td>
  <td><p>{name}</p></td>
  <td><p>{current}</p></td>
  <td><p>{target}</p></td>
  <td><p>{type}</p></td>
</tr>
</table>
<p><strong>分析</strong>：{基于基线数据的分析说明}</p>

<h2>三、MRN-Babel 指标修改方案（{N}条）</h2>
<h3>3.x {指标中文名}（{metricsName}）— {N}条</h3>
<!-- 同上表格格式 -->
<p><strong>分析</strong>：{分析说明}</p>
</km-doc>
```

#### 第五步：写入文档

> 修改方案属于全新输出内容。如果用户指定了目标文档 ID 则写入该文档；如果未指定，则自动在用户空间下新建文档。

**用户未指定目标文档时（自动新建）**：
```bash
# 新建文档（标题从方案 XML 中提取）
oa-skills citadel createDocument --title "MRN 告警策略优化方案-三端独立阈值" --mis wb_makai02 --force-ciba
# 记录返回的 contentId，后续用于写入
```

**写入文档内容**：
```bash
# 获取文档当前XML（新建文档也需要获取初始 XML 和 stepVersion）
oa-skills citadel getDocumentXml --contentId {targetContentId} --output /tmp/doc-{targetContentId}.xml --force-ciba --mis wb_makai02

# 替换整个文档内容为新方案
# 回传文档
oa-skills citadel updateDocumentByXml --contentId {targetContentId} --file /tmp/doc-{targetContentId}.xml --step-version {stepVersion} --mis wb_makai02 --force-ciba
```

#### 第六步：执行修改（用户确认后）

用户确认方案后，按报告中的策略列表批量执行：

**阈值修改**：通过浏览器 evaluate 在 Raptor 页面执行 fetch：
```javascript
(async function(){
  async function modS(id, th) {
    var r = await fetch('/raptor/alarmMeta/strategy?strategyId=' + id)
      .then(function(x) { return x.json() });
    var s = r.result;
    s.rules[0].configs[0].conditions[0].subConditions[0].text = th;
    var res = await fetch('/raptor/alarmMeta/editStrategy', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(s)
    }).then(function(x) { return x.json() });
    return { id: id, code: res.code };
  }
  var tasks = [[strategyId1, 'threshold1'], [strategyId2, 'threshold2'], ...];
  var results = [];
  for (var i = 0; i < tasks.length; i++) {
    results.push(await modS(tasks[i][0], tasks[i][1]));
  }
  return results;
})()
```

**禁用策略**：
```javascript
(async function(){
  var ids = [strategyId1, strategyId2];
  var results = [];
  for (var i = 0; i < ids.length; i++) {
    var res = await fetch('/raptor/alarmMeta/switchAlarmStrategy', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        status: 0,
        strategyId: ids[i],
        scopeType: '{scopeType}',  // mrn 或 scout-project
        scope: '{scope}'           // MRN 或 MRN新架构指标监控
      })
    }).then(function(x) { return x.json() });
    results.push({ id: ids[i], code: res.code });
  }
  return results;
})()
```

**执行注意事项**：
- MRN-Cat 策略需先导航到 `https://raptor.mws.sankuai.com/alarm/mrn?category=MRN-metric&mrn=MRN`
- MRN-Babel 策略需导航到 `https://raptor.mws.sankuai.com/alarm/mrn?category=MRN-metric&mrn=MRN%E6%96%B0%E6%9E%B6%E6%9E%84%E6%8C%87%E6%A0%87%E7%9B%91%E6%8E%A7`
- 两类策略的 scopeType/scope 不同（见「与 MSC 告警的核心区别」表格）
- Babel 策略的 scopeType 为 `scout-project`，scope 为 `MRN新架构指标监控`
- 使用 jq 构建 JSON 传入 browser-action 避免引号嵌套问题：`CMD=$(jq -n --arg s "$(cat script.js)" '{"action":"evaluate","script":$s}') && catdesk browser-action "$CMD"`
- 每批建议不超过 6 条，避免超时
- 每批执行后立即验证并汇报结果

#### 第七步：验证

执行完成后抽样验证：
```javascript
(async function(){
  var ids = [sample_ids];
  var results = [];
  for (var i = 0; i < ids.length; i++) {
    var r = await fetch('/raptor/alarmMeta/strategy?strategyId=' + ids[i])
      .then(function(x) { return x.json() });
    var s = r.result;
    results.push({
      id: ids[i],
      threshold: s.rules[0].configs[0].conditions[0].subConditions[0].text,
      status: s.status
    });
  }
  return results;
})()
```

### 交互规范

1. **先输出完整方案，等待确认** — 第四步完成后，向用户展示完整修改方案表格，等待用户说"执行"
2. **支持排除项** — 用户可指定排除某些指标（如"先忽略JS错误率"），被排除的指标标记为"暂不处理"
3. **支持临时调整** — 用户可在确认前修改个别策略的操作（如"渲染超时白屏率 HarmonyOS 改为禁用"）
4. **分批汇报** — 按指标分批执行，每批完成后汇报成功/失败明细
5. **最终汇总** — 全部执行后输出总结（修改N条、禁用N条、全部成功/部分失败）

---

## 辅助能力 C：分时段告警优化方案

> **定位**：基于分钟级回测数据，识别凌晨低流量时段的噪声误报问题，输出"日间收窄 + 夜间放宽"的分时段优化方案，并在用户确认后执行策略修改和新建。属于"时段优化"性质。
>
> **触发条件**：本能力**不列入主流程**，仅当用户明确要求"分时段优化"、"夜间告警放宽"、"凌晨误报优化"、"分时段方案输出到文档"时才执行。
>
> **输出文档**：全新输出的分时段优化方案报告。如果用户未指定输出文档 ID，则通过 `oa-skills citadel createDocument` 在用户空间下自动新建文档保存。
>
> **与辅助能力 A/B/D/E 的区别**：A 做配置台账记录，B 做三端阈值对比修改方案，D 管理接收组人员，E 配置灰度发布告警；C 专注时段维度优化（利用 Raptor timeRanges 能力实现日间/夜间差异化监控）。

### 六项辅助能力速览

| 对比项 | A：同步配置清单 | B：三端阈值修改 | C：分时段优化（本章节） | D：接收组管理 | E：灰度告警 | F：智能告警 |
|--------|---------------|---------------|----------------------|-------------|-------------|------------|
| 性质 | 配置台账 | 阈值优化 | 时段优化 | 运维操作 | 灰度发布保障 | 异常检测告警配置 |
| 触发场景 | "输出策略文档" | "全量分析告警" | "凌晨误报优化" | "加人到告警组" | "配灰度告警" | "配智能告警"、"异常检测" |
| 工具路径 | 浏览器 fetch | 浏览器 fetch | 浏览器 fetch | 浏览器 fetch | Perf API | raptorfe-cli |
| 输出 | 策略清单文档 | 修改方案文档 | 分时段方案文档 | 成员变更 | 灰度策略组 | 智能告警策略 |

### 文档来源标识

输出的文档**开头**（标题之后、正文之前）必须包含来源标识：

```xml
<blockquote>
<p>本文档由 mrn-alarm-config skill 自动生成。如需调整，请通过 skill 执行后重新输出。</p>
</blockquote>
```

### 完整工作流程

#### 第一步：回测数据分析——识别凌晨误报

1. 委托 `mrn-strategy-backtest` skill 或 `metric-baseline-analyzer` skill 获取目标平台 7 天分钟级回测数据
2. 按时段统计告警触发分布：凌晨（00:00-07:00）vs 日间（07:00-23:59）
3. 对每个指标计算：
   - 总告警事件数
   - 凌晨告警占比（凌晨事件数 / 总事件数）
   - 凌晨最差值（凌晨时段触达的极端值）
4. **判定规则**：凌晨占比 ≥80% 且凌晨最差值未显著偏离基线 → 判定为"低流量噪声触发"，纳入分时段优化范围
5. 不满足判定条件的指标排除，维持现有配置不变

#### 第二步：制定分时段方案

对每个纳入优化的指标，生成两类操作：

**操作一：修改现有策略的生效时间**
- 将原策略的 `timeRanges` 从全天（00:00-23:59）收窄为日间（07:00-23:59）
- 其余配置完全不变（级别、阈值、通知方式、维度）

**操作二：新建夜间策略**
- 基于原策略 deep clone，修改 3 个字段：
  - `timeRanges`：改为 00:00-06:59
  - `strategyName`：追加「(夜间)」后缀
  - `conditions[0].subConditions[0].text`：按凌晨最差值放宽阈值（在最差值基础上留 1-2% 缓冲）
- 其余字段完全一致（级别、通知方式、维度、groupBy、scope 等）

**夜间阈值计算规则**：
- 取凌晨时段回测最差值
- 在最差值基础上向安全方向留缓冲（正向指标下调 1-2%，反向指标上调 1-2‰）
- 确保夜间阈值比凌晨最差值更宽松，避免历史噪声仍然触发

**策略命名规范**：
- 日间策略保持原名不变
- 夜间策略格式：`[P{level}] {platform} MRN {指标名}连续{N}分钟 {operator}{threshold} {分业务|大盘}(夜间)`

#### 第三步：组装文档内容

按以下结构生成 CitadelXML 格式报告：

```xml
<km-doc>
<km-title>{平台} 告警分时段优化方案</km-title>
<blockquote>
<p>本文档由 mrn-alarm-config skill 自动生成。如需调整，请通过 skill 执行后重新输出。</p>
</blockquote>

<h1>背景</h1>
<p>基于 7 天分钟级回测数据（{日期范围}），{平台} 平台以下 {N} 个指标在凌晨时段（00:00-07:00）出现集中频发告警，判断为低流量噪声触发的误报，非真实业务异动：</p>
<!-- 背景表格：指标 | 当前阈值 | 告警事件数 | 凌晨占比 | 凌晨最差值 -->
<table>
<tr>
  <th><p>指标</p></th>
  <th><p>当前阈值</p></th>
  <th><p>告警事件数</p></th>
  <th><p>凌晨占比</p></th>
  <th><p>凌晨最差值</p></th>
</tr>
<tr>
  <td><p>{指标名}</p></td>
  <td><p>avg {op} {threshold}（连续{N}min）</p></td>
  <td><p>{count} 次</p></td>
  <td><p>{percent}%</p></td>
  <td><p>{value}@{date} {time}</p></td>
</tr>
...
</table>
<p>根因：凌晨用户样本量极低，单个异常请求对分钟级成功率影响被放大，属于「低流量噪声触发」。</p>

<h1>优化方案</h1>
<p>利用 Raptor 策略 rules[].configs[].timeRanges 的分时段能力，将现有 {N} 条 {平台} 策略的生效时间收窄至日间，同时新建 {N} 条夜间策略使用放宽阈值，实现分时段差异化监控。</p>

<h2>操作一：修改现有 {N} 条策略的生效时间</h2>
<p>仅修改 timeRanges 字段，其余配置（P{level} 级别、阈值、通知方式、维度）全部保持不变。</p>
<!-- 修改表格：strategyId | 策略名 | 修改前 | 修改后 -->
<table>
<tr>
  <th><p>strategyId</p></th>
  <th><p>策略名</p></th>
  <th><p>修改前</p></th>
  <th><p>修改后</p></th>
</tr>
<tr>
  <td><p>{id}</p></td>
  <td><p>{name}</p></td>
  <td><p>00:00-23:59</p></td>
  <td><p>07:00-23:59</p></td>
</tr>
...
</table>

<h2>操作二：新建 {N} 条夜间策略</h2>
<p>基于现有策略 deep clone，仅修改以下 3 个字段，其余配置完全一致：timeRanges 改为 00:00-06:59，策略名追加「(夜间)」后缀，阈值按回测最差值放宽。</p>
<!-- 新建表格：新策略名 | timeRanges | 夜间阈值 | 原阈值 | 阈值依据 -->
<table>
<tr>
  <th><p>新策略名</p></th>
  <th><p>timeRanges</p></th>
  <th><p>夜间阈值</p></th>
  <th><p>原阈值</p></th>
  <th><p>阈值依据</p></th>
</tr>
<tr>
  <td><p>{name}(夜间)</p></td>
  <td><p>00:00-06:59</p></td>
  <td><p>avg {op} {nightThreshold}</p></td>
  <td><p>avg {op} {dayThreshold}</p></td>
  <td><p>凌晨最差 {worstValue}，设 {nightThreshold} 留缓冲</p></td>
</tr>
...
</table>
<p>新建策略其余字段与现有策略完全一致：级别 P{level}、通知方式 channel=2（仅大象）、维度 platform={platform} + env=prod、连续{N}分钟触发（minute={N}, hit={N}）、scope=MRN、category=MRN-metric。</p>

<h2>操作步骤汇总</h2>
<!-- 步骤表格：步骤 | 操作 | 数量 -->
<table>
<tr>
  <th><p>步骤</p></th>
  <th><p>操作</p></th>
  <th><p>数量</p></th>
</tr>
<tr><td><p>1</p></td><td><p>GET {N} 条现有策略完整配置</p></td><td><p>{N} 次查询</p></td></tr>
<tr><td><p>2</p></td><td><p>修改 timeRanges 为 07:00-23:59，POST editStrategy（含 strategyId）</p></td><td><p>{N} 次编辑</p></td></tr>
<tr><td><p>3</p></td><td><p>基于原配置 clone，改 timeRanges/策略名/阈值，POST editStrategy（不含 strategyId）</p></td><td><p>{N} 次新建</p></td></tr>
<tr><td><p>4</p></td><td><p>GET 验证 {2N} 条策略配置正确性</p></td><td><p>{N} 次验证</p></td></tr>
</table>

<h1>预期效果</h1>
<p>按回测数据模拟，日间策略（07:00-23:59）触发次数不变，保留真实异动检出能力；夜间策略（00:00-06:59）阈值放宽后，预计消除约 {percent}%+ 的凌晨误报。</p>
<p>其他平台回测结果均为零告警或阈值安全，无需分时段处理，维持现有配置不变。</p>
</km-doc>
```

#### 第四步：写入文档

> 分时段优化方案属于全新输出内容。如果用户指定了目标文档 ID 则写入该文档；如果未指定，则自动新建文档。

**用户未指定目标文档时（自动新建）**：
```bash
oa-skills citadel createDocument --title "{平台} 告警分时段优化方案" --mis wb_makai02 --force-ciba
# 记录返回的 contentId
```

**写入文档内容**：
```bash
# 获取文档当前XML
oa-skills citadel getDocumentXml --contentId {targetContentId} --output /tmp/doc-{targetContentId}.xml --force-ciba --mis wb_makai02

# 整体覆盖写入（方案文档每次全量刷新）
oa-skills citadel updateDocumentByXml --contentId {targetContentId} --file /tmp/doc-{targetContentId}.xml --step-version {stepVersion} --mis wb_makai02 --force-ciba
```

#### 第五步：执行策略修改（用户确认后）

**修改现有策略 timeRanges**：
```javascript
(async function(){
  async function modTimeRange(id, start, end) {
    var r = await fetch('/raptor/alarmMeta/strategy?strategyId=' + id)
      .then(function(x) { return x.json() });
    var s = r.result;
    s.rules[0].configs[0].timeRanges[0].startTime = start;
    s.rules[0].configs[0].timeRanges[0].endTime = end;
    var res = await fetch('/raptor/alarmMeta/editStrategy', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(s)
    }).then(function(x) { return x.json() });
    return { id: id, code: res.code };
  }
  var tasks = [[id1, '07:00', '23:59'], [id2, '07:00', '23:59'], ...];
  var results = [];
  for (var i = 0; i < tasks.length; i++) {
    results.push(await modTimeRange(tasks[i][0], tasks[i][1], tasks[i][2]));
    await new Promise(r => setTimeout(r, 500));
  }
  return results;
})()
```

**新建夜间策略**：
```javascript
(async function(){
  async function cloneWithNight(srcId, newName, nightThreshold) {
    var r = await fetch('/raptor/alarmMeta/strategy?strategyId=' + srcId)
      .then(function(x) { return x.json() });
    var s = r.result;
    // 删除 strategyId（新建）
    delete s.strategyId;
    delete s.id;
    // 修改策略名
    s.attributeInfo.strategyName = newName;
    // 修改时段
    s.rules[0].configs[0].timeRanges[0].startTime = '00:00';
    s.rules[0].configs[0].timeRanges[0].endTime = '06:59';
    // 修改阈值
    s.rules[0].configs[0].conditions[0].subConditions[0].text = nightThreshold;
    var res = await fetch('/raptor/alarmMeta/editStrategy', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(s)
    }).then(function(x) { return x.json() });
    return { name: newName, code: res.code, newId: res.result };
  }
  var tasks = [
    [srcId1, 'newName1', 'nightThreshold1'],
    [srcId2, 'newName2', 'nightThreshold2'],
    ...
  ];
  var results = [];
  for (var i = 0; i < tasks.length; i++) {
    results.push(await cloneWithNight(tasks[i][0], tasks[i][1], tasks[i][2]));
    await new Promise(r => setTimeout(r, 500));
  }
  return results;
})()
```

#### 第六步：验证

1. GET 验证所有修改后的策略 timeRanges 是否为 07:00-23:59
2. GET 验证所有新建策略的 timeRanges（00:00-06:59）、阈值、策略名是否正确
3. 确认新建策略自动启用（status=1）

#### 第七步：同步配置清单（可选）

执行完成后，可选择触发辅助能力 A 将新策略同步到用户指定的告警配置文档中。

### timeRanges 字段说明

Raptor 策略的 `rules[0].configs[0].timeRanges` 支持分时段生效：

```json
{
  "timeRanges": [
    {
      "startTime": "07:00",
      "endTime": "23:59",
      "days": [1, 2, 3, 4, 5, 6, 7, 8]
    }
  ]
}
```

- `startTime` / `endTime`：HH:mm 格式，表示当日生效时间段
- `days`：`[1,2,3,4,5,6,7,8]` 表示周一到周日全覆盖（8 为补充值，保持与 Raptor 默认一致）
- 全天生效：`00:00-23:59`
- 日间生效：`07:00-23:59`
- 夜间生效：`00:00-06:59`

### 交互规范

1. **先输出分析结论** — 展示回测数据（凌晨占比、最差值），说明哪些指标需要分时段优化、哪些无需处理
2. **再输出完整方案** — 列出操作一（修改哪些策略的 timeRanges）和操作二（新建哪些夜间策略及阈值）
3. **等待确认后执行** — 用户说"执行"后分步操作：先修改现有策略 → 再新建夜间策略 → 最后验证
4. **支持参数调整** — 用户可调整日间/夜间分界时间（默认 07:00）、夜间阈值缓冲量
5. **执行后可选同步** — 完成后询问是否将新策略同步到配置清单文档（辅助能力 A）

### 适用场景判断

以下情况适合使用分时段优化：
- 某平台回测告警高度集中在凌晨（占比 ≥80%）
- 凌晨最差值未严重偏离基线（非真实故障）
- 该平台凌晨样本量显著低于日间（低流量放大效应）

以下情况**不适合**分时段优化：
- 告警均匀分布在全天各时段
- 凌晨告警确为真实业务异动
- 指标全天基线本身不稳定（应走辅助能力 B 调整阈值）

---

## 辅助能力 D：告警接收组成员管理

> **定位**：管理 Raptor 告警策略关联的告警接收组（alarmTeam）成员，支持查询当前成员、添加/移除 MIS 或大象群。属于"运维操作"性质。
>
> **触发条件**：本能力**不列入主流程**，仅当用户明确要求"加人到告警组"、"修改告警接收组"、"告警通知加人"、"查看接收组成员"、"从接收组移除某人"时才执行。
>
> **与辅助能力 A/B/C 的区别**：A 做配置台账记录，B 做三端阈值对比修改方案，C 做分时段优化，D 专注告警接收组的人员增删管理。

### 核心概念

Raptor 告警的通知对象不是直接配置在策略的 `contactInfo` 中，而是通过**告警接收组（alarmTeam）**间接关联：

- 每条策略的 `contactInfo.alarmTeamIds` 字段引用一个或多个接收组 ID
- 接收组维护成员列表，成员可以是 MIS ID（如 `"tianbin03"`）或大象群 ID（如 `"dx70543639366"`）
- 修改接收组成员后，所有引用该组的策略自动生效，无需逐条修改策略

### MRN 告警接收组映射

| 告警类型 | alarmTeamId | 接收组名称 | 关联策略数 |
|----------|-------------|-----------|-----------|
| MRN-Cat（scope=MRN, scopeType=mrn） | 189970 | MRN 新架构告警配置 | 27 条 |
| MRN-Babel（scope=MRN新架构指标监控, scopeType=scout-project） | 192013 | 容器框架告警运营及优化告警配置 | 18 条 |

### API 说明

#### 查询接收组成员

```
GET https://raptor.mws.sankuai.com/raptor/alarmMeta/alarmTeamMembers?alarmTeamId={id}&type=3
```

响应格式：
```json
{
  "code": 0,
  "result": ["dx70543639366", "tianbin03", "wb_makai02", ...]
}
```

- `type=3` 表示查询告警接收组类型
- 返回的 `result` 数组包含所有成员（MIS ID 和大象群 ID 混合）

#### 编辑接收组成员

```
POST https://raptor.mws.sankuai.com/raptor/alarmMeta/editAlarmTeam
Content-Type: application/json

{
  "id": 189970,
  "name": "MRN 新架构告警配置",
  "members": ["dx70543639366", "tianbin03", "wb_makai02", ...],
  "type": 3
}
```

**关键注意事项**：
- `members` 是**全量替换**，不是增量操作。必须先查询现有成员，合并后再提交
- `name` 字段必须与现有名称一致，否则会被修改
- `type` 固定为 3

### 完整工作流程

#### 第一步：确认目标接收组

根据用户需求确定要操作的接收组：
- 如果用户说"MRN Cat 告警"或"MRN 新架构" → alarmTeamId=189970
- 如果用户说"MRN Babel 告警"或"容器框架" → alarmTeamId=192013
- 如果用户说"所有 MRN 告警" → 两个组都操作

#### 第二步：查询现有成员

先确保浏览器在 Raptor 域名下（参见「使用前提」中的导航和错误处理说明）：

```javascript
// 导航到 Raptor 任意页面以确保 Cookie 有效
navigate("https://raptor.mws.sankuai.com/front-end-report/alarm/alarm-strategy/index?alarmAppName=MRN&alarmAppKey=MRN&appkey=MRN")
```

然后执行查询：

```javascript
(async function(){
  var teamId = {alarmTeamId};
  var r = await fetch('/raptor/alarmMeta/alarmTeamMembers?alarmTeamId=' + teamId + '&type=3')
    .then(function(x) { return x.json() });
  if (r.code !== 0) { return { error: 'API returned code ' + r.code, raw: r }; }
  return { teamId: teamId, members: r.result, count: r.result.length };
})()
```

> 如果 fetch 返回 HTML 而非 JSON，说明 Cookie 失效，需重新导航到 Raptor 页面后重试。

#### 第三步：计算新成员列表

- **添加成员**：将新 MIS/大象群 ID 合并到现有列表（去重）
- **移除成员**：从现有列表中过滤掉指定 MIS/大象群 ID
- 向用户展示变更前后对比，等待确认

#### 第四步：执行更新（用户确认后）

```javascript
(async function(){
  var res = await fetch('/raptor/alarmMeta/editAlarmTeam', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      id: {alarmTeamId},
      name: '{alarmTeamName}',
      members: ['{member1}', '{member2}', ...],
      type: 3
    })
  }).then(function(x) { return x.json() });
  return res;
})()
```

如果需要同时更新两个组，分两次执行（每次使用对应的 id 和 name）。

#### 第五步：验证

再次查询成员列表，确认变更生效：

```javascript
(async function(){
  var ids = [189970, 192013];
  var results = [];
  for (var i = 0; i < ids.length; i++) {
    var r = await fetch('/raptor/alarmMeta/alarmTeamMembers?alarmTeamId=' + ids[i] + '&type=3')
      .then(function(x) { return x.json() });
    results.push({ teamId: ids[i], members: r.result, count: r.result.length });
  }
  return results;
})()
```

### 交互规范

1. **先展示当前成员** — 查询后列出现有成员列表
2. **展示变更计划** — 明确标注将添加/移除哪些成员，展示变更前后对比
3. **等待确认后执行** — 用户说"执行"后提交 editAlarmTeam
4. **执行后验证** — 再次查询确认变更生效，向用户汇报最终成员列表

### 成员格式说明

- **MIS ID**：直接使用 MIS 账号字符串，如 `"tianbin03"`、`"wb_makai02"`
- **大象群 ID**：以 `dx` 前缀开头的数字字符串，如 `"dx70543639366"`
- 两种类型可混合存在于同一个 members 数组中

---

## 辅助能力 E：灰度告警配置

> **定位**：为 MRN 框架指标配置灰度发布期间的专用告警策略，利用 Perf 灰度告警系统实现"自动切换版本号 + 分流量组差异化阈值"的灰度监控。属于"灰度发布保障"性质。
>
> **触发条件**：本能力**不列入主流程**，仅当用户明确要求"配灰度告警"、"灰度版本监控"、"灰度告警配置"、"灰度流量组"、"版本 diff 告警"、"appVersionCategory"时才执行。
>
> **参考文档**：https://km.sankuai.com/collabpage/1990537665
>
> **系统入口**：https://perf.sankuai.com/perf/tools/alarm?tab=gray
>
> **与辅助能力 A/B/C/D 的区别**：A 做配置台账记录，B 做三端阈值优化，C 做分时段优化，D 管理接收组，E 专注灰度发布期间的版本维度告警配置。

### 六项辅助能力速览

| 对比项 | A：同步配置清单 | B：三端阈值修改 | C：分时段优化 | D：接收组管理 | E：灰度告警配置（本章节） | F：智能告警 |
|--------|---------------|---------------|-------------|-------------|------------------------|------------|
| 性质 | 配置台账 | 阈值优化 | 时段优化 | 运维操作 | 灰度发布保障 | 异常检测告警 |
| 触发场景 | "输出策略文档" | "全量分析告警" | "凌晨误报优化" | "加人到告警组" | "配灰度告警" | "配智能告警" |
| 工具路径 | 浏览器 fetch | 浏览器 fetch | 浏览器 fetch | 浏览器 fetch | Perf API + Raptor | raptorfe-cli |
| 输出 | 策略清单文档 | 修改方案文档 | 分时段方案文档 | 成员变更 | 灰度告警策略组 | 智能告警策略 |

### 灰度告警原理

Perf 灰度告警系统通过订阅发布系统（EventCenter）的灰度发布事件，根据实时灰度流量和应用灰度版本信息，实现：

1. **自动切换告警策略组** — 不同灰度流量区间（如 0%-10%、10%-100%）对应不同的告警策略组，系统自动根据当前灰度进度切换生效的策略组
2. **自动更新版本筛选维度** — 无需手动修改策略中的 appVersion 条件，系统根据灰度事件自动更新为当前灰度版本号

**解决的核心问题**：
- 每次灰度发布都需要手动修改告警策略的版本号筛选条件 → 自动化
- 灰度阶梯放量过程中，不同流量需要不同阈值 → 分流量组差异化策略

### 灰度告警与常规告警的区别

| 对比项 | 常规 MRN 告警（本 SKILL 主流程） | 灰度告警（本章节） |
|--------|-------------------------------|-----------------|
| 管理平台 | Raptor 告警策略 | Perf 灰度告警系统 |
| 版本维度 | 不配版本号（全量监控） | 自动填充灰度版本号 |
| 策略生效逻辑 | 始终生效 | 按灰度流量百分比自动切换 |
| 阈值策略 | 统一阈值 | 低流量严格、高流量可适度放宽 |
| 需要配置的额外信息 | 无 | 版本字段名、EventCenter 项目 ID、流量组 |

### 关键概念

#### 灰度类型

| 灰度类型 | 说明 | 适用场景 |
|---------|------|---------|
| 客户端全量版本监控 | 监控 APP 线上全量包版本号 | 版本发布后的全量监控 |
| 客户端灰度版本监控 | 监控 APP 全量版本号 + 灰度版本号 + 独立灰度版本号 | 灰度发布期间 |
| 动态包监控（Diva） | 通过 Diva 发布的动态包版本号 | MRN Bundle 动态发布 |

#### 版本字段

灰度告警中"版本字段"决定告警策略中哪个维度会被自动更新为灰度版本号：

| 版本字段 | 说明 | 适用场景 |
|---------|------|---------|
| `appVersion` | APP 客户端版本号 | 客户端灰度发布 |
| `bundleVersion` | 动态包版本号 | MRN Bundle/Diva 发布 |

#### 灰度流量组

灰度流量组定义了不同灰度放量阶段的监控策略：

- **目标流量组 1**：0%-10%（灰度初期，样本少，阈值可适度放宽避免噪声）
- **目标流量组 2**：10%-100%（灰度中后期，流量充分，使用标准阈值）

> 流量区间为**左开右闭**：(0%, 10%] 和 (10%, 100%]

#### EventCenter 项目 ID

灰度告警依赖 EventCenter 的发布事件来触发策略切换。需要配置对应业务的 EventCenter 项目 ID。

查找方式：访问 https://event.sankuai.com/project ，搜索项目名称获取 ID。

#### appVersionCategory 字段（版本 diff 告警）

Perf 为每条实时数据标注"最新客户端版本号"分类：

| 原始值 | 含义 | 说明 |
|--------|------|------|
| 1 | 最新全量版本 | APP 线上最新的正式版本 |
| 2 | 次新全量版本 | APP 线上次新的正式版本 |
| 3 | 最新灰度版本 | APP 线上的最新灰度版本 |

利用此字段可配置复合指标实现"灰度版本 vs 全量版本"的 diff 告警。

### 完整工作流程

#### 第一步：创建灰度专用告警策略

灰度告警策略本质是普通 Raptor 告警策略，但有以下特殊要求：

1. **策略中必须包含版本维度筛选条件**（如 `appVersion`），但**不要手动填版本号值**，灰度系统会自动更新
2. **建议专门创建灰度用策略**，不要将已有全版本监控策略直接添加到灰度告警中
3. **按流量组分组创建多条策略**，不同流量区间使用不同阈值

**策略命名规范**（灰度）：
```
【应用灰度 %{start}-%{end}】{platform} MRN {指标名}-P{level}
```

示例：
- `【应用灰度 %0-%10】android MRN 页面加载成功率-P2`
- `【应用灰度 %10-%100】android MRN 页面加载成功率-P2`

**MRN 灰度告警的 Raptor 配置要点**：

```json
{
  "scope": "MRN",
  "scopeType": "mrn",
  "category": "MRN-metric",
  "rules": [{
    "attributes": {
      "raptor-MRN-metric": { "name": "raptor-MRN-metric", "values": ["{metricId}"] },
      "raptor-metric-type": { "name": "raptor-metric-type", "values": ["avg"] },
      "10000:{metricId}:platform": { "name": "10000:{metricId}:platform", "values": ["{platform}"] },
      "10000:{metricId}:env": { "name": "10000:{metricId}:env", "values": ["prod"] },
      "10000:{metricId}:arch_type": { "name": "10000:{metricId}:arch_type", "values": ["new"] }
    }
  }]
}
```

> ⚠️ **重要**：灰度策略的维度配置与常规策略相同（platform、env、arch_type），灰度版本号条件由 Perf 灰度系统自动注入，**不需要**在策略 JSON 中手动添加 appVersion 维度。

**灰度阈值策略建议**：

| 流量区间 | 阈值策略 | 原因 |
|---------|---------|------|
| 0%-10% | 比标准阈值**放宽 1-2%** | 样本量小，波动大，避免噪声误报 |
| 10%-100% | 使用**标准阈值**或适度收紧 | 流量充分，可正常监控 |

**创建灰度策略与常规策略的差异**：
- 常规策略：通常每指标每平台 2 条（分业务+大盘）
- 灰度策略：每指标每平台 × 每流量组 = N 条（如 2 个流量组则 4 条/指标/平台）

#### 第二步：通过 Perf 灰度告警系统关联策略

> ⚠️ **注意**：灰度告警的策略组管理在 Perf 系统（perf.sankuai.com）而非 Raptor 完成。Perf 灰度告警系统有独立的 UI 和 API。

**系统入口**：https://perf.sankuai.com/perf/tools/alarm?tab=gray

**配置灰度告警需要的信息**：

| 参数 | 说明 | 获取方式 |
|------|------|---------|
| 策略名称 | 灰度告警策略组名称 | 用户自定义 |
| 灰度类型 | 客户端全量/灰度/Diva | 根据场景选择 |
| 版本字段 | appVersion 或 bundleVersion | 取决于策略中要自动更新的版本维度 key |
| EventCenter 项目 ID | 发布事件来源 | event.sankuai.com 搜索 |
| 流量组定义 | 如 0%-10%、10%-100% | 用户指定 |
| 关联策略 ID | 每个流量组关联的 Raptor 策略 | 第一步创建后获取 |

**Perf 灰度告警 API**（通过浏览器 evaluate 在 perf.sankuai.com 执行）：

```javascript
// 创建灰度告警配置
(async function(){
  var body = {
    name: "MRN {platform} 灰度告警",
    grayType: "CLIENT_GRAY",  // CLIENT_ALL | CLIENT_GRAY | DIVA
    versionField: "appVersion",
    eventCenterId: {projectId},
    groups: [
      {
        minPercent: 0,
        maxPercent: 10,
        strategyIds: [{strategyId1}, {strategyId2}]
      },
      {
        minPercent: 10,
        maxPercent: 100,
        strategyIds: [{strategyId3}, {strategyId4}]
      }
    ]
  };
  var res = await fetch('/perf/api/alarm/gray/create', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  }).then(function(x) { return x.json() });
  return res;
})()
```

> ⚠️ **API 注意事项**：
> - Perf 灰度告警 API 域名为 `perf.sankuai.com`，不是 Raptor
> - 调用前需要先 navigate 到 Perf 页面确保 Cookie 有效
> - 灰度告警创建后**默认关闭**，需要手动开启
> - `grayType` 值：`CLIENT_ALL`=客户端全量版本, `CLIENT_GRAY`=客户端灰度版本, `DIVA`=动态包
> - 用户只能关联自己有权限编辑的告警策略

#### 第三步：开启灰度告警

灰度告警策略创建后默认处于关闭状态，需要手动开启：

```javascript
// 开启灰度告警
(async function(){
  var res = await fetch('/perf/api/alarm/gray/switch', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      id: {grayAlarmId},
      enabled: true
    })
  }).then(function(x) { return x.json() });
  return res;
})()
```

#### 第四步：验证

1. 访问 https://perf.sankuai.com/perf/tools/alarm?tab=gray 确认灰度告警已创建
2. 确认状态为"已开启"
3. 确认流量组和关联策略正确
4. 等待下次灰度发布事件触发，验证版本号自动更新

### 版本 Diff 告警配置（进阶）

利用 `appVersionCategory` 字段实现"灰度版本 vs 全量版本"的 diff 告警：

**原理**：配置复合指标，公式为"灰度版本指标值 - 全量版本指标值"，对 diff 值配置阈值告警。

**配置步骤**：
1. 在 Perf 复合指标配置页面创建复合指标
2. 指标 A：选择目标指标 + `appVersionCategory=3`（最新灰度版本）
3. 指标 B：选择目标指标 + `appVersionCategory=1`（最新全量版本）
4. 复合公式：A - B
5. 对复合指标配置阈值告警

**适用范围**：目前版本 diff 告警仅支持 MSC 容器指标。MRN 指标如有此需求，需通过 TT 联系 Perf 团队开通。

**复合指标配置文档**：https://km.sankuai.com/collabpage/1228341333

### 典型场景

#### 场景 E1：为 MRN 页面加载成功率配置灰度告警

完整流程：
1. 为 android/ios/Harmony 三平台各创建 2 条灰度策略（0%-10% 流量组 + 10%-100% 流量组）= 6 条
2. 低流量组（0%-10%）阈值放宽：`<99.8%`（常规为 `<99.9%`）
3. 高流量组（10%-100%）使用标准阈值：`<99.9%`
4. 在 Perf 灰度告警系统创建配置，关联策略到对应流量组
5. 配置版本字段为 `appVersion`，关联 EventCenter 项目 ID
6. 开启灰度告警

#### 场景 E2：MRN Bundle 动态发布灰度监控

完整流程：
1. 为包下载成功率创建灰度策略，版本字段使用 `bundleVersion`
2. 灰度类型选择 `DIVA`（动态包监控）
3. 关联 Diva 发布系统的 EventCenter 项目 ID
4. 配置流量组和对应策略

### 已知限制

1. **Raptor 数据源复合指标不支持灰度告警**：Raptor 数据源的复合指标暂不支持配置灰度告警。Perf 数据源的复合指标不受影响。
2. **灰度发布进度为 0% 时不触发**：发布进度必须 ≥0%（实际开始放量）才会触发灰度告警策略切换
3. **灰度告警从开关开启后的第一个发布事件起生效**：开启灰度告警前已进行的发布事件不会追溯
4. **不要将全版本监控策略添加到灰度告警**：灰度告警会自动修改策略的版本号条件，全版本策略会被修改为仅监控灰度版本

### 交互规范

1. **确认灰度场景** — 确认用户要监控的灰度类型（客户端全量/灰度/Diva）
2. **确认必要参数** — 版本字段名、EventCenter 项目 ID、流量组划分
3. **先创建 Raptor 策略** — 按流量组×平台批量创建策略，等待用户确认
4. **再配置 Perf 灰度告警** — 创建灰度告警配置并关联策略
5. **最后开启** — 提醒用户灰度告警需手动开启
6. **不确定时询问** — EventCenter 项目 ID、灰度类型等必须由用户提供，不可猜测

## 辅助能力 F：智能告警（异常检测）配置

> **工具路径**：raptorfe-cli（命令行），**不使用**浏览器 fetch。
>
> **告警类型**：`strategyType=anomaly`（区别于阈值告警的 `strategyType=threshold`）
>
> **算法原理**：底层使用 Horae 时序异常检测算法，自动学习指标的周期性和趋势特征，对每个时间点预测"正常范围"，超出范围的点标记为异常。**无需手动设定固定阈值**，算法根据历史数据自动判断。
>
> **适用场景**：指标波动规律复杂、难以用固定阈值覆盖的场景（如不同时段基线差异大、周末与工作日模式不同），或用户明确表示"不想手动设阈值""用智能告警"。

### 智能告警 vs 阈值告警对比

| 对比项 | 阈值告警 (threshold) | 智能告警 (anomaly) |
|--------|---------------------|-------------------|
| 策略类型 | `strategyType=threshold` | `strategyType=anomaly` |
| 工具路径 | 浏览器 fetch（Raptor API） | raptorfe-cli 命令行 |
| 阈值设定 | 手动指定固定阈值（如 <99.9%） | 算法自动学习，无需设阈值 |
| 触发逻辑 | "连续 N 分钟超阈值" 即触发 | "窗口内 ≥N 个异常点" 即触发 |
| 历史数据要求 | 无 | ≥7 天历史数据 |
| 生效时间 | 创建后即时生效 | 创建后**次日**生效 |
| scope 值 (MRN) | `MRN` | `raptor_new_frontend`（Scout 口径） |
| 时段差异化 | 不支持自动适配 | 算法自动适配不同时段 |
| 关键参数 | threshold, duration, operator | upper-points/win, lower-points/win |

### 核心概念

**上涨情形 (upper)**：指标值高于预测范围上界时的异常检测。`--upper-points` 和 `--upper-win` 配合使用，表示"在 upper-win 个时间窗口内出现 upper-points 个异常点即触发告警"。

**下跌情形 (lower)**：指标值低于预测范围下界时的异常检测。`--lower-points` 和 `--lower-win` 配合使用，含义同上。

**上涨/下跌可独立配置或同时配置**。对于成功率类指标（如页面加载成功率），一般只关注下跌；对于耗时类指标，一般只关注上涨；对于样本量，可能两个方向都需要关注。

### MRN 智能告警的 scope 映射

智能告警通过 raptorfe-cli 创建时，scope 不再使用 `MRN`，而使用 `raptor_new_frontend`：

| 参数 | 阈值告警（浏览器 fetch） | 智能告警（raptorfe-cli） |
|------|------------------------|------------------------|
| scope | `MRN新架构指标监控` 或 `MRN` | `raptor_new_frontend` |
| --scope 参数 | 不适用 | `raptor_new_frontend` |

### raptorfe-cli 命令参考

#### 前置：获取 Cookie

所有 raptorfe-cli 命令都需要有效的 Raptor Cookie。获取方式：

```bash
# 方式一：通过环境变量
export RAPTOR_COOKIE="your_cookie_string"
raptorfe alert list --scope raptor_new_frontend

# 方式二：通过 --cookie 参数
raptorfe alert list --scope raptor_new_frontend --cookie "your_cookie_string"
```

Cookie 获取方法：在浏览器打开 https://raptor.mws.sankuai.com 后，从 DevTools > Application > Cookies 复制完整 Cookie 字符串。

#### 指标查询命令

在创建智能告警前，需要先查询指标的 metric-id：

```bash
# 搜索指标（模糊匹配）
raptorfe alert metric search --scope raptor_new_frontend --keyword "页面加载成功率" --cookie "$RAPTOR_COOKIE"

# 查询指标支持的聚合方式
raptorfe alert metric methods --scope raptor_new_frontend --metric-id {metricId} --cookie "$RAPTOR_COOKIE"

# 查询指标的维度列表（tag keys）
raptorfe alert metric tags --scope raptor_new_frontend --metric-id {metricId} --cookie "$RAPTOR_COOKIE"

# 查询指标某个维度的可选值（tag values）
raptorfe alert metric tag-values --scope raptor_new_frontend --metric-id {metricId} --tag-key platform --cookie "$RAPTOR_COOKIE"
```

#### 创建智能告警

```bash
raptorfe alert create-anomaly \
  --name "MRN 页面加载成功率-智能告警-android" \
  --scope raptor_new_frontend \
  --metric-id {metricId} \
  --metric-type AVG \
  --metric-period min \
  --level P2 \
  --lower-points 3 \
  --lower-win 5 \
  --group-bys "platform" \
  --filters '[{"key":"platform","op":"=","value":"android"}]' \
  --team-ids {teamId1},{teamId2} \
  --channel DAXIANG \
  --notify-start "09:00" \
  --notify-end "23:00" \
  --status 1 \
  --cookie "$RAPTOR_COOKIE"
```

**核心参数说明**：

| 参数 | 必填 | 说明 |
|------|------|------|
| `--name` | ✅ | 策略名称 |
| `--scope` | ✅ | 项目 scope，MRN 用 `raptor_new_frontend` |
| `--metric-id` | ✅ | 指标 ID，通过 `metric search` 获取 |
| `--metric-type` | ✅ | 聚合方式：COUNT / AVG / TP10 / TP25 / TP50 / TP75 / TP90 / TP95 / TP99 / MAX / MIN / SUM |
| `--metric-period` | ✅ | 数据粒度：min（分钟级） / hour（小时级） / day（天级） |
| `--level` | ✅ | 告警级别：P0-P9 |
| `--lower-points` | ❌ | 下跌异常点数（窗口内出现 N 个异常点即触发） |
| `--lower-win` | ❌ | 下跌检测窗口大小 |
| `--upper-points` | ❌ | 上涨异常点数 |
| `--upper-win` | ❌ | 上涨检测窗口大小 |
| `--group-bys` | ❌ | 分组维度，逗号分隔（如 `platform,mscAppId`） |
| `--filters` | ❌ | 维度过滤条件，JSON 数组格式 |
| `--team-ids` | ✅ | 接收组 ID，逗号分隔 |
| `--channel` | ❌ | 通知渠道：DAXIANG（默认） / EMAIL / PHONE |
| `--notify-start` | ❌ | 通知开始时间（如 `09:00`） |
| `--notify-end` | ❌ | 通知结束时间（如 `23:00`） |
| `--status` | ❌ | 1=启用, 0=停用（默认 1） |
| `--strategy-id` | ❌ | 传入已有策略 ID 则为编辑模式（>0） |

#### 编辑智能告警

通过 `--strategy-id` 参数指定已有策略 ID 即可编辑：

```bash
raptorfe alert create-anomaly \
  --strategy-id {existingStrategyId} \
  --name "MRN 页面加载成功率-智能告警-android（已调整）" \
  --scope raptor_new_frontend \
  --metric-id {metricId} \
  --metric-type AVG \
  --metric-period min \
  --level P1 \
  --lower-points 5 \
  --lower-win 7 \
  --team-ids {teamId} \
  --cookie "$RAPTOR_COOKIE"
```

> ⚠️ 编辑模式下需传入完整参数（metric-id、metric-type 等），不支持只修改部分字段。

#### 查询告警策略

```bash
# 查询单个策略详情
raptorfe alert get --scope raptor_new_frontend --strategy-id {strategyId} --cookie "$RAPTOR_COOKIE"

# 列出所有策略
raptorfe alert list --scope raptor_new_frontend --cookie "$RAPTOR_COOKIE"
```

#### 查询告警接收组

```bash
# 查询团队列表
raptorfe alert team list --scope raptor_new_frontend --cookie "$RAPTOR_COOKIE"

# 查询团队成员
raptorfe alert team members --scope raptor_new_frontend --team-id {teamId} --cookie "$RAPTOR_COOKIE"
```

#### 创建阈值告警（CLI 方式）

raptorfe-cli 也支持创建阈值告警，命令为 `alert create`（区别于智能告警的 `alert create-anomaly`）：

```bash
raptorfe alert create \
  --name "MRN 页面加载成功率-阈值告警-android" \
  --scope raptor_new_frontend \
  --metric-id {metricId} \
  --metric-type AVG \
  --metric-period min \
  --level P2 \
  --conditions '[{"op":"<","threshold":99.9,"duration":5}]' \
  --group-bys "platform" \
  --filters '[{"key":"platform","op":"=","value":"android"}]' \
  --team-ids {teamId} \
  --cookie "$RAPTOR_COOKIE"
```

### 完整工作流程

#### 第一步：确认场景适用性

在用户请求创建智能告警前，确认以下条件：

1. **历史数据 ≥7 天** — 智能告警需要至少 7 天的历史上报数据才能建立基线模型。对于新指标/新业务，建议先使用阈值告警过渡。
2. **次日生效** — 智能告警创建后次日才会开始检测，不会立即生效。如需立即监控，应先创建阈值告警作为兜底。
3. **确认上涨/下跌方向** — 根据指标语义确认需要检测哪个方向的异常（成功率→下跌，耗时→上涨）。

#### 第二步：查询指标信息

```bash
# 1. 搜索指标获取 metric-id
raptorfe alert metric search --scope raptor_new_frontend --keyword "页面加载成功率" --cookie "$RAPTOR_COOKIE"

# 2. 确认支持的聚合方式
raptorfe alert metric methods --scope raptor_new_frontend --metric-id {metricId} --cookie "$RAPTOR_COOKIE"

# 3. 确认维度信息（用于 filters 和 group-bys）
raptorfe alert metric tags --scope raptor_new_frontend --metric-id {metricId} --cookie "$RAPTOR_COOKIE"

# 4. 确认维度可选值（如 platform 有哪些值）
raptorfe alert metric tag-values --scope raptor_new_frontend --metric-id {metricId} --tag-key platform --cookie "$RAPTOR_COOKIE"
```

#### 第三步：获取接收组 ID

```bash
raptorfe alert team list --scope raptor_new_frontend --cookie "$RAPTOR_COOKIE"
```

#### 第四步：创建智能告警策略

针对每个平台分别创建（三端批量创建模式）：

```bash
# Android
raptorfe alert create-anomaly \
  --name "MRN {指标名}-智能告警-android" \
  --scope raptor_new_frontend \
  --metric-id {metricId} \
  --metric-type AVG \
  --metric-period min \
  --level P2 \
  --lower-points 3 --lower-win 5 \
  --group-bys "platform" \
  --filters '[{"key":"platform","op":"=","value":"android"}]' \
  --team-ids {teamId} \
  --channel DAXIANG \
  --notify-start "09:00" --notify-end "23:00" \
  --status 1 \
  --cookie "$RAPTOR_COOKIE"

# iOS
raptorfe alert create-anomaly \
  --name "MRN {指标名}-智能告警-ios" \
  --scope raptor_new_frontend \
  --metric-id {metricId} \
  --metric-type AVG \
  --metric-period min \
  --level P2 \
  --lower-points 3 --lower-win 5 \
  --group-bys "platform" \
  --filters '[{"key":"platform","op":"=","value":"ios"}]' \
  --team-ids {teamId} \
  --channel DAXIANG \
  --notify-start "09:00" --notify-end "23:00" \
  --status 1 \
  --cookie "$RAPTOR_COOKIE"

# HarmonyOS
raptorfe alert create-anomaly \
  --name "MRN {指标名}-智能告警-Harmony" \
  --scope raptor_new_frontend \
  --metric-id {metricId} \
  --metric-type AVG \
  --metric-period min \
  --level P2 \
  --lower-points 3 --lower-win 5 \
  --group-bys "platform" \
  --filters '[{"key":"platform","op":"=","value":"Harmony"}]' \
  --team-ids {teamId} \
  --channel DAXIANG \
  --notify-start "09:00" --notify-end "23:00" \
  --status 1 \
  --cookie "$RAPTOR_COOKIE"
```

#### 第五步：验证

```bash
# 查看刚创建的策略
raptorfe alert list --scope raptor_new_frontend --cookie "$RAPTOR_COOKIE"

# 查看单个策略详情
raptorfe alert get --scope raptor_new_frontend --strategy-id {strategyId} --cookie "$RAPTOR_COOKIE"
```

也可引导用户在 Raptor 页面确认：`https://raptor.mws.sankuai.com/raptor/alarm/strategy/list?scope=raptor_new_frontend`

### MRN 常用指标的智能告警推荐配置

| 指标 | metric-type | 检测方向 | 推荐 points/win | 理由 |
|------|-------------|---------|-----------------|------|
| 页面加载成功率 | AVG | 下跌 (lower) | 3/5 | 成功率下降敏感度高 |
| 页面退出成功率 | AVG | 下跌 (lower) | 3/5 | 同上 |
| 白屏率 | AVG | 上涨 (upper) | 3/5 | 白屏率上升即异常 |
| JSErrorRate | AVG | 上涨 (upper) | 3/5 | JS 错误率上升 |
| 包下载成功率 | AVG | 下跌 (lower) | 3/5 | 下载失败需关注 |
| 渲染超时率 | AVG | 上涨 (upper) | 3/5 | 超时率上升 |
| 页面加载耗时 | TP90 / TP95 | 上涨 (upper) | 3/5 | 耗时增长需关注 |

### 典型场景

#### 场景 F1：为 MRN 页面加载成功率创建三端智能告警

用户说："帮我配个智能告警，监控 MRN 页面加载成功率，三端都要"

执行流程：
1. 搜索指标获取 metric-id
2. 查询接收组获取 team-ids
3. 为 android/ios/Harmony 三端各创建一条智能告警
4. lower-points=3, lower-win=5（成功率只关注下跌）
5. 创建完成后列出策略清单供用户确认

#### 场景 F2：从阈值告警迁移为智能告警

用户说："现有阈值告警误报太多，换成智能告警"

执行流程：
1. 先查询现有阈值告警配置（通过浏览器 fetch 或 `raptorfe alert list`）
2. 提取指标 ID、平台、接收组等信息
3. 为每条阈值告警创建对应的智能告警
4. 智能告警创建后通知用户：智能告警次日生效，建议**保留阈值告警 1-2 天作为过渡**
5. 次日确认智能告警正常运行后，再禁用原阈值告警

#### 场景 F3：同时配置阈值告警 + 智能告警

用户说："阈值告警和智能告警都配上，双保险"

执行流程：
1. 通过浏览器 fetch 创建阈值告警（路径一）
2. 通过 raptorfe-cli 创建智能告警（路径二）
3. 两类告警可独立运行，不冲突
4. 建议阈值告警设为 P2，智能告警设为 P3（或反之），避免同一事件收到两条 P1

### 已知限制

1. **历史数据要求 ≥7 天** — 新指标/新业务上线初期不适合直接使用智能告警，建议先用阈值告警过渡至少 7 天。
2. **次日生效** — 智能告警创建或修改后，**次日才开始检测**。当天不会生效。
3. **scope 不同** — 智能告警的 scope 为 `raptor_new_frontend`（Scout 口径），与阈值告警的 `MRN` 不同，不要混淆。
4. **编辑需传完整参数** — `create-anomaly --strategy-id` 编辑模式不支持增量修改，需传入所有参数。
5. **不支持 timeRanges** — 智能告警没有"分时段配置"能力（辅助能力 C 不适用于智能告警），算法会自动学习时段模式。
6. **filters 格式** — `--filters` 参数必须是 JSON 数组字符串，注意 shell 转义：`'[{"key":"platform","op":"=","value":"android"}]'`

### 交互规范

1. **确认告警类型** — 当用户说"配个告警"时，主动询问"需要阈值告警还是智能告警？"，并简要解释两者区别。如用户说"智能告警""异常检测""不用固定阈值"，则使用本章节流程。
2. **Cookie 获取** — raptorfe-cli 需要 Cookie 鉴权。优先检查环境变量 `RAPTOR_COOKIE` 是否已设置；如未设置，引导用户从浏览器获取 Cookie 或通过浏览器 skill 在 Raptor 页面提取 Cookie。
3. **先查后建** — 创建前必须执行 `metric search` 和 `team list`，获取正确的 metric-id 和 team-ids。
4. **逐条创建，逐条反馈** — 三端批量创建时，每条命令执行后检查返回结果，确认成功后再执行下一条。如某条失败，立即反馈并排查原因。
5. **提醒次日生效** — 每次创建智能告警后，**必须提醒用户**：智能告警次日才会生效，当天无法检测异常。
6. **建议保留阈值告警过渡** — 如用户从阈值告警迁移到智能告警，建议保留原阈值告警 1-2 天，确认智能告警正常后再禁用。
7. **不确定时询问** — metric-id、team-ids、检测方向（上涨/下跌）、告警级别等必须确认，不可猜测。
