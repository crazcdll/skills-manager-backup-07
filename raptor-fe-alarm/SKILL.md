---
name: raptor-fe-alarm
description: IM平台告警配置助手。为 Web 工程或小程序工程在 Raptor 平台配置告警策略，支持：(1) JS 异常率告警（Web/小程序均支持，Web 额外支持按错误名称+等级过滤）；(2) API 成功率告警（Web/小程序均支持，Web 按业务线域名分组，小程序全量监控）；(3) 自定义指标告警（Web 工程，监控 COUNT 或 AVG 趋势）。全程拉取7天历史数据、自动分析阈值、通过 API 批量创建告警策略。当用户提到"配置 Raptor 告警"、"配置 JS 异常告警"、"配置 API 告警"、"配置接口成功率告警"、"配置自定义指标告警"、"前端告警"、"小程序告警"、"Web 告警"、"帮我配置告警"时使用。不适用于：仅查询已有告警列表、后端 Java/Go 服务告警配置、非 Raptor 平台（如 CAT、Sentry）的告警配置。

metadata:
  skillhub.creator: "gaoyuqian02"
  skillhub.updater: "gaoyuqian02"
  skillhub.version: "V5"
  skillhub.source: "FRIDAY Skillhub"
  skillhub.skill_id: "6951"
  skillhub.high_sensitive: "false"
---

# IM平台告警配置助手

全程通过 `mt-sso-requests` Python 脚本完成，禁止使用浏览器 UI 操作。

**适用**：为前端 Web / 小程序工程在 Raptor 平台**新建或修改**告警策略（JS 异常率、API 成功率、自定义指标、性能指标）。

**不适用**：仅查询已有告警（直接用「通用 API」章节）、后端服务告警、非 Raptor 平台告警。

**参考文档**（按需读取，不要一次性全部加载）：

- `references/branch-config.md`：分支静态参数（表 1）、时段定义（表 2）、历史数据接口（表 3）
- `references/threshold-rules.md`：阈值计算规则（JS/API/自定义/性能）
- `references/api-templates.md`：请求体公共字段、speedPoint 枚举、项目枚举
- `references/branch-attributes.md`：各分支 attributes 差异（核心差异）
- `references/troubleshooting.md`：常见错误速查

---

## 第一步：收集工程信息

向用户一次性询问：ProjectID（数字）、工程类型（Web/小程序）、告警类型、通知组 ID（默认 `176500`）、是否分时段。

根据回答确定分支：

| 分支 | 工程类型 | 告警类型 |
|------|---------|---------|
| `WEB_JS` | Web | JS 异常率（全量） |
| `WEB_JS_NAMED` | Web | JS 异常率（按错误名称过滤） |
| `MP_JS` | 小程序 | JS 异常率 |
| `WEB_API` | Web | API 成功率 |
| `MP_API` | 小程序 | API 成功率 |
| `WEB_CUSTOM` | Web | 自定义指标 |
| `MP_CUSTOM` | 小程序 | 自定义指标 |
| `WEB_SPEED` | Web | 性能指标 |

各分支额外需要的参数：
- `WEB_JS_NAMED`：错误名称（`secCategory`，逗号分隔）+ 异常等级（默认 `error`）
- `WEB_API`：按域名分组（`BEGIN_WITH`）还是按接口路径（`END_WITH`）
- `MP_API`：全量监控还是精确匹配（需先查接口 ID）
- `WEB_CUSTOM` / `MP_CUSTOM`：指标 Key、监控类型（COUNT/AVG）、阈值方向（`>`/`<`）
- `WEB_SPEED`：指标名（查 `references/api-templates.md` speedPoint 枚举转 ID）

信息缺失时：缺 ProjectID 则查 `references/api-templates.md` 项目枚举或让用户在 Raptor URL 中找；缺工程类型则追问；缺告警类型则展示支持列表。

---

## 通用依赖与初始化

所有脚本共用：

```python
from meituan.sso.meituan_requests import MeituanRequests
from concurrent.futures import ThreadPoolExecutor, as_completed
import json, time

mr = MeituanRequests()
BASE = "https://raptor.mws.sankuai.com"
HEADERS = {"x-requested-with": "XMLHttpRequest", "m-appkey": "fe_cat-fe-static"}
```

安装依赖（已安装可跳过）：`UV_INDEX_URL=https://pypi.sankuai.com/simple/ uv add mt-sso-requests`

---

## 通用 API

### 查询策略列表

```python
resp = mr.get(f"{BASE}/raptor/alarmMeta/strategyList",
    params={"scopeType": "{查branch-config表1}", "scope": project_id, "pageSize": 2000, "pageNum": 1},
    headers=HEADERS)
strategies = resp.json().get("result") or []
```

### 查询策略详情

```python
resp = mr.get(f"{BASE}/raptor/alarmMeta/strategy",
    params={"strategyId": sid}, headers=HEADERS)
detail = resp.json().get("result")
```

### 创建/更新策略

POST `/raptor/alarmMeta/editStrategy`，请求体结构见「通用请求体模板」。新建 `strategyId=0`，更新时透传详情中的值。

### 删除策略

```python
resp = mr.delete(f"{BASE}/raptor/alarmMeta/strategy",
    params={"strategyId": sid, "authSubCategory": "undefined"}, headers=HEADERS)
```

### 查询 Web 域名列表（WEB_API 按域名分组时用）

```python
resp = mr.get(f"{BASE}/cat/fe/request/meta/list",
    params={"projectId": project_id, "pageId": -1}, headers=HEADERS)
urls = (resp.json().get("result") or {}).get("urls") or []
# 按 urlparse 提取 origin，过滤 s3plus/img-cn/msp.meituan/aegis/neixin/s3.meituan
```

### 查询小程序接口 ID（MP_API 精确匹配时用）

```python
resp = mr.post(f"{BASE}/raptor/dashboard/getDimensionMetas", json={
    "type": 1, "field": "frontend", "theme": "mp-project-resource",
    "targetDimension": "resourceUrl",
    "existedDimensions": {"scopeType": "mp-project", "scope": str(project_id), "resourceUrl": ""}
}, headers={**HEADERS, "Content-Type": "application/json"})
items = resp.json().get("result") or []  # name=接口ID, desc=完整URL
```

### 重复策略检查（创建前必须执行）

调用策略列表 API，按 `category` 过滤。存在同名/同时段策略时告知用户，询问跳过/覆盖/继续。不得静默创建重复策略。

---

## 通用请求体模板

所有分支创建策略共用，按分支填入差异字段（查 `references/branch-config.md` 和 `references/branch-attributes.md`）：

```python
def make_rule(time_ranges, attributes, threshold, operator, minute=5, hit=3):
    return {
        "configs": [{"timeRanges": time_ranges, "conditions": [{"subConditions": [
            {"minute": minute, "type": "Absolute", "text": str(threshold), "hit": hit, "operator": operator}
        ], "patternId": 0, "sensitivity": None, "baseline": None, "window": None}]}],
        "groupBys": [], "aggregates": None,
        "attributes": attributes,
        "nodata": {"valid": False, "nullNeedAlarm": True, "value": 0},
        "independentConfigs": []
    }

def make_body(strategy_name, scope_type, category, project_id, rules, team_id=176500, alarm_type=1, extra_fields=None):
    body = {
        "strategyId": 0, "alarmType": alarm_type,
        "scope": project_id,
        "scopeType": scope_type, "category": category,
        "authSubCategory": None, "source": None, "status": 1, "triggerType": 1,
        "attributeInfo": {"strategyName": strategy_name, "level": 1, "degradeLink": "", "note": "", "tags": None},
        "contactInfo": {"maxTimes": -1, "teamIds": [team_id], "channel": 2, "time": {"start": "00:00", "end": "23:59"}, "acTeamIds": []},
        "coverage": {"id": -3, "name": "全部服务", "category": None, "scope": None, "scopeType": None},
        "rules": rules,
        "sameGroupBy": True, "anomalyConditions": None, "alertReductionInfo": None,
        "countryZone": {"region": "CN", "zone": 8, "cityId": 1, "regionName": "中国大陆/北京"}
    }
    if extra_fields:
        body.update(extra_fields)
    return body
```

---

## 执行流程（所有分支统一）

### Step 1：重复检查

调用策略列表 API，按 category 过滤，存在同名策略则告知用户。

### Step 2：拉取 7 天历史数据

读取 `references/branch-config.md` 表 3 确定接口路径和参数，调用对应接口获取历史数据。

### Step 3：计算阈值并展示

读取 `references/threshold-rules.md` 确定计算公式，计算三档阈值展示给用户选择（宽松/适中/严格/自定义）。同时展示 7 天均值、最大值、最小值。

### Step 4：创建策略

1. 读取 `references/branch-config.md` 表 1 确定 `scopeType`、`category`
2. 读取 `references/branch-attributes.md` 构造 attributes
3. 读取 `references/branch-config.md` 表 2 构造 timeRanges
4. 调用 `make_rule` + `make_body` 组装请求体
5. POST `/raptor/alarmMeta/editStrategy`
6. 用 ThreadPoolExecutor 并行创建多条策略
7. 成功响应：`{"result": {strategyId}, "code": 10000}`

### 修改已有策略

先调用策略列表 → 拉详情 → 修改目标字段（如阈值 `subConditions[].text`、degradeLink 等）→ 整体透传回 `editStrategy`。`scope` 从详情返回时已是字符串，直接透传不要改类型。

### 遇到错误时

读取 `references/troubleshooting.md` 查找对应错误的根因和解决方案。
