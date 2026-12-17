---
name: raptor-dashboard-config
description: "Raptor 大盘完整配置 Skill。覆盖大盘创建、图表配置、自定义指标注册、Tag 标签配置、公式指标、文本卡片数据播报等全流程。支持场景：(1) 从零配置一个完整大盘（含文本卡片+折线图）(2) 为已有大盘添加/修改图表和指标 (3) 配置自定义指标的 Tag 标签用于筛选分组 (4) 创建公式指标（如成功率=成功数/总数）(5) 对齐已有大盘配置到新项目。当用户提到：配置大盘、创建大盘、Raptor 大盘、添加指标、配置 Tag、自定义指标、frontCustom、公式指标、formula、文本卡片、数据播报、对齐大盘、大盘配置总结、metric config 时触发。"

metadata:
  skillhub.creator: "limengrong02"
  skillhub.updater: "limengrong02"
  skillhub.version: "V1"
  skillhub.source: "FRIDAY Skillhub"
  skillhub.skill_id: "80328"
  skillhub.high_sensitive: "false"
---

# Raptor 大盘配置 Skill

## 概览

Raptor 是美团内部前端监控平台。大盘(Dashboard) 是展示项目运行状况的核心视图，包含多个图表(Chart)，每个图表包含多条指标(Metric)。

## 大盘结构

```
Dashboard (大盘)
├── Chart 1: 文本卡片 (type=text) — 数据播报概览
│   ├── Metric: formula (公式指标)
│   ├── Metric: frontCustom (自定义指标)
│   ├── Metric: mobile-custom (端监控指标)
│   └── Metric: request (接口指标)
├── Chart 2: 折线图 (type=line) — 趋势监控
│   ├── Metric 1
│   └── Metric 2
└── Chart N: ...
```

## 指标类型

| field | theme | 用途 | 关键 dimensions |
|-------|-------|------|----------------|
| frontend | frontCustom | 自定义业务指标 | `project`, `metricKey`, `metric`(COUNT/AVG) |
| frontend | request | 接口成功率/耗时 | `project`, `page`(-1=全部), `request`(url/all), `metric`(networkSuccess/businessSuccess/tp90/avgDuration) |
| frontend | frontException | JS异常 | `project`, `page`(pageId), `metric`(errorCount/distinctUser), `errorLevel`, `errorCategory` |
| frontend | pageView | PV页面访问 | `project`, `page`(-1/正则) |
| mobile | mobile-custom | 端监控(灰度等) | `app`(10=美团/11=外卖), `raptor-metric`, `raptor-metric-type`, tag filters |
| aggregate | formula | 公式计算 | `appkey`, 通过 `subMetrics` 引用子指标 |

## 核心 API

所有 API 基础 URL: `https://raptor.mws.sankuai.com`

认证方式：Cookie（从浏览器 DevTools Network 面板复制），必须包含 `ssoid`。

### 大盘 & 图表

| API | 用途 |
|-----|------|
| `GET /raptor/dashboard/charts?dashboardId=<id>&isCore=false` | 获取大盘所有图表列表 |
| `GET /raptor/dashboard/chartInfos?id=<chartId>&isCore=false&dashboardId=<id>` | 获取图表详细配置（含所有指标） |
| `POST /raptor/dashboard/addNewChart` | 创建新图表 |
| `POST /raptor/dashboard/addMetric` | 向图表添加指标 |
| `POST /raptor/dashboard/updateMetric` | 更新已有指标 |
| `DELETE /raptor/dashboard/chart?id=<chartId>` | 删除图表 |
| `POST /raptor/dashboard/moveChartsOfGroups` | 将图表移入分组 |

### 自定义指标配置

| API | 用途 |
|-----|------|
| `POST /raptor/metric/getDimensionMetas` | 查询项目所有已上报的自定义指标 |
| `GET /cat/fe/metric/queryTagsOnly?projectId=<id>&metric=<key>` | 查询指标已配置的 Tag |
| `POST /cat/fe/metricConfig/save` | 保存/更新指标配置（含 Tag） |
| `DELETE /cat/fe/metricConfig/delete?projectId=<id>&metricKey=<key>` | 删除指标配置 |

## 执行流程

### 流程 A：从零配置完整大盘

1. **确认基本信息**：dashboardId, projectId, appKey, pageId, chatSceneCode
2. **查询已有指标**：调用 getDimensionMetas 获取项目已上报的所有指标
3. **规划图表结构**：参考 [references/dashboard-patterns.md](references/dashboard-patterns.md)
4. **创建图表并添加指标**：使用 `scripts/raptor-dashboard-setup.py`
5. **配置 Tag**：按需为指标注册 Tag 标签

### 流程 B：对齐已有大盘到新项目

1. **获取参考大盘配置**：用 chartInfos API 获取每个图表的完整 dimensions
2. **对比差异**：新项目 projectId/pageId/chatSceneCode 不同
3. **替换参数创建**：保持结构一致，替换项目相关参数
4. **验证**：确认指标有数据（无数据则折线图不显示）

### 流程 C：配置自定义指标 Tag

1. **查询代码中 `owl.setMetric` 的 tag 参数**：确定代码实际上报了哪些 tag
2. **对齐参考项目**：只注册参考项目已配置的 tag（不是代码传了就全配）
3. **调用 save API 注册**

## 关键注意事项

- **指标必须有实际上报数据**才能在平台配置，否则返回"保存失败"
- **Tag 配置应对齐参考项目**，不要因为代码传了某个 tag 就全部注册
- **公式指标**：`field=aggregate, theme=formula`，需要 `subMetrics` 数组和 `formula` 表达式（如 `{2}/{1}`）
- **文本卡片**：chartType=`text`，可混合多种 theme 的指标
- **折线图**：chartType=`line`，同一图表内指标量级应接近
- **端监控(mobile-custom)**：tag 格式为 `<app>:<raptor-metric>:<tagName>: <tagValue>`
- **moveChartsOfGroups**：需传大盘内所有分组的 ID 列表，只有目标分组的 chartIds 包含新图表
- **Cookie 有效期**：约 24h，过期后重新从浏览器复制

## 脚本

| 脚本 | 用途 |
|------|------|
| `scripts/raptor-dashboard-setup.py` | 通用大盘配置脚本（创建图表+添加指标+分组） |
| `scripts/raptor-metric-tags.py` | 批量配置/查询指标 Tag |
| `scripts/raptor-query.py` | 查询大盘/图表/指标配置（只读） |

## 参考文档

- [references/dashboard-patterns.md](references/dashboard-patterns.md) — 标准大盘模板和配置模式
- [references/api-details.md](references/api-details.md) — API 请求/响应详细格式
