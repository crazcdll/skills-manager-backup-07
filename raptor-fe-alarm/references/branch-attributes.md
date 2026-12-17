# 各分支 attributes 差异

创建策略时各分支 `make_rule` 的 `attributes` 参数不同，这是各分支唯一的核心差异。

## WEB_JS

```python
attrs = {
    "tag":      {"name": "tag",      "comparator": "ALL",  "values": ["-1"], "excepts": ["4","5"]},
    "category": {"name": "category", "comparator": None,   "values": ["jsError"], "excepts": []},
    "level":    {"name": "level",    "comparator": None,   "values": ["error"],   "excepts": []},
    "raptor-metric-type": {"name": "raptor-metric-type", "comparator": None, "values": [metric_type], "excepts": []}
}
# metric_type: "errorRate" 或 "distinctUser"
# 每条策略含两个 rule：rule[0] 监控异常率(> threshold)，rule[1] 监控影响用户数(> 10)
```

## WEB_JS_NAMED

与 WEB_JS 相同，额外增加 `secCategory` 字段，`level.values` 改为用户指定的等级：

```python
attrs["secCategory"] = {"name": "secCategory", "comparator": "CUSTOM", "values": ["{错误名称数组}"], "excepts": []}
attrs["level"]["values"] = ["{用户指定等级}"]  # 如 "info"/"error"/"warn"
# comparator 必须为 "CUSTOM"，否则过滤失效
```

## MP_JS

```python
attrs = {
    "tag":   {"name": "tag",   "comparator": "ALL",  "values": ["-1"], "excepts": ["4","5"]},
    "type":  {"name": "type",  "comparator": None,   "values": ["jsError"], "excepts": []},  # ⚠️ 用 type 不是 category
    "level": {"name": "level", "comparator": None,   "values": ["error"],   "excepts": []},
    "raptor-metric-type": {"name": "raptor-metric-type", "comparator": None, "values": [metric_type], "excepts": []}
}
```

## WEB_API

```python
attrs = {
    "resourceUrl":        {"name": "resourceUrl",        "comparator": "{BEGIN_WITH或END_WITH}", "values": ["{域名或路径}"], "excepts": []},
    "raptor-metric-type": {"name": "raptor-metric-type", "comparator": None, "values": ["{networkSuccess或businessSuccess}"], "excepts": []}
}
# BEGIN_WITH=按域名分组，values传域名数组如["https://yiyao.meituan.com"]
# END_WITH=按接口路径，values传路径数组如["/api/health/getConfig"]
```

## MP_API（全量模式）

```python
attrs = {
    "raptor-metric-type": {"name": "raptor-metric-type", "comparator": None, "values": ["{networkSuccess或businessSuccess}"], "excepts": []}
}
# 无 resourceUrl 字段
```

## MP_API（精确匹配模式）

```python
attrs = {
    "resourceUrl":        {"name": "resourceUrl",        "comparator": "EQUALS", "values": ["{接口ID数组}"], "excepts": []},
    "raptor-metric-type": {"name": "raptor-metric-type", "comparator": None, "values": ["{networkSuccess或businessSuccess}"], "excepts": []}
}
# values 传接口 ID 字符串（如 "273169307"），不是 URL
# 需在 make_body 中设置 alertReductionInfo: {"aggregateEndpoint": false}
```

## WEB_CUSTOM / MP_CUSTOM

```python
attrs = {
    "raptor-metric":      {"name": "raptor-metric",      "values": ["{metricKey}"],  "excepts": []},
    "raptor-metric-type": {"name": "raptor-metric-type", "values": ["{count或avg}"], "excepts": []}
}
# alarmType 必须为 1000（不是 1）
# raptor-metric-type 值必须小写
```

## WEB_SPEED

```python
attrs = {
    "raptor-metric":      {"name": "raptor-metric",      "values": ["{speedPointId}"], "excepts": []},
    "raptor-metric-type": {"name": "raptor-metric-type", "values": ["speedAvg"],       "excepts": []}
}
# alarmType=1，但 make_body 需要额外传 extra_fields:
# {"keyBA": str(random.randint(0,2147483647)).zfill(16), "timeStampBA": int(time.time()*1000)}
# 每条策略必须独立生成 keyBA，不能共用
```
