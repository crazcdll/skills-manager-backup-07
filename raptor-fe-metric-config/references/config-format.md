# 配置格式

一个指标对应一个 JSON 对象。放在 md 或学城文档中时，使用语言标记为 `raptor-metric` 的代码块：

````markdown
```raptor-metric
{
  "appkey": "FE_rn_mzg_sales-main",
  "metrics": [
    {
      "name": "CartQueryRetryRate",
      "title": "加车后购物车查询重试率",
      "aggMethods": ["COUNT", "AVG"],
      "definition": "加车后购物车查询触发重试的比例，AVG 即重试率。value 1=触发重试，0=未重试。",
      "tags": [
        { "name": "aligned", "desc": "重试后快照是否一致，1/0", "limit": 10 }
      ]
    }
  ]
}
```
````

## 三种写法

| 写法 | 适用场景 |
|---|---|
| `{"appkey": "...", "project": "...", "metrics": [ {...}, {...} ]}` | 推荐。`metrics` 外层的其他字段（如 `unit`、`aggMethods`）是这些指标的公共默认值，指标内写了就以指标内为准 |
| `{ "name": "...", ... }` | 文档里只有一个指标 |
| `[ {...}, {...} ]` | 多个指标，不需要头部 |

一个文件里可以有多个 `raptor-metric` 代码块，它们会被合并；头部的 `appkey` 必须一致。文档里没有 `raptor-metric` 代码块时，会读取内容是指标对象的 ```json 代码块。

## 字段

| 字段 | 对应页面上的项 | 说明 |
|---|---|---|
| `name` | 指标名 | 必填。上报时使用的 key，同一通道下唯一，不能包含空白字符 |
| `title` | 显示名称 | 省略时与 `name` 相同 |
| `channel` | 上报通道 | `owl`（OWL 自定义指标，Web & 小程序，默认）或 `babel`（Babel 自定义指标 CUSTOM） |
| `project` | 指标所属项目 | 仅 OWL 通道。不带 `FE_` 前缀的项目名；省略时按目标项目推导 |
| `definition` | 指标口径 | 文字说明 |
| `aggMethods` | 统计方式 | 数组，如 `["COUNT", "AVG"]`、`["COUNT", "TP50", "TP90"]`。写 `COUNT` 时自动带上 `RECKONCOUNT` |
| `aggSizes` | 聚合粒度 | `[{"size": 1, "unit": "MIN"}]`，`unit` 可用 `MIN`、`HOUR`、`DAY`。`size` 只能是 `1`：页面只支持按单位选粒度，其他数值会被服务端存成 1 |
| `unit` | 指标单位 | 平台存储的值原样填写，例如 `"ms"`、`"time,ms"`、`""` |
| `tags` | 维度 | 见下文 |
| `combineTags` | 筛选维度组合 | 二维数组，如 `[["node", "os"]]`，引用的维度须在 `tags` 中定义。只能新建时设置，已有指标上修改不生效 |
| `distinctCombineTags` | 去重维度组合 | 同上，只能新建时设置 |
| `distinctTags` | 非枚举维度 | **一维**维度名数组，如 `["os", "node"]`（保存接口只接受一维，写成二维会被拒绝）；引用的维度须在 `tags` 中定义 |
| `valueWhenEmpty` / `maxValue` / `minValue` | 空值填充 / 上限 / 下限 | 数字，省略表示不设置 |
| `dyeing` | 染色监控 | `true` / `false`，默认 `false` |
| `visType` | 展示类型 | 默认 `"METRIC"`，目前只验证过这一个值 |
| `owners` | 负责人 | mis 数组。省略时：新建填当前登录人，更新沿用线上值 |
| `source` | — | 导出时自动记录的来源 `{"appkey": "...", "id": "..."}`，只作备注，不提交到线上 |

### 维度 `tags`

```json
{ "name": "url", "desc": "请求路径", "limit": 1000, "mandatory": false }
```

| 字段 | 对应页面上的项 | 说明 |
|---|---|---|
| `name` | 维度名 | 必填，不能包含空白字符和冒号 |
| `desc` | 维度描述 | 可省略 |
| `limit` | 限制个数 | 必填，非负整数 |
| `mandatory` | 是否必选 | 默认 `false` |
| `type` | — | 默认 `"codec"`，目前只验证过这一个值 |

维度的先后顺序由服务端决定，与提交顺序无关，比较和导出都不关心顺序。`combineTags` 等字段里引用的维度名必须已在本指标的 `tags` 中定义。

## 默认值

导出时与默认值相同的字段会被省略，所以导出的 JSON 里通常看不到下面这些字段；手写时同样可以省略：

| 字段 | 默认值 |
|---|---|
| `channel` | `"owl"` |
| `definition`、`unit` | `""` |
| `aggMethods` | `["COUNT", "RECKONCOUNT"]` |
| `aggSizes` | `[{"size": 1, "unit": "MIN"}, {"size": 1, "unit": "DAY"}]` |
| `tags`、`combineTags`、`distinctCombineTags`、`distinctTags` | `[]` |
| `visType` | `"METRIC"` |
| `dyeing` | `false` |
| `valueWhenEmpty`、`maxValue`、`minValue` | 不设置 |
| `owners` | 见上表 |

## 常见错误

| 报错 | 原因与改法 |
|---|---|
| `无法识别的字段 ['aggMethod']` | 字段名写错。字段名拼错不会被忽略，而是直接报错 |
| `文档头部有无法识别的字段` | `metrics` 外层只能放 `appkey` 和指标字段的公共默认值 |
| `字段 limit（限制个数）应为非负整数` | 维度必须写 `limit` |
| `引用了未定义的维度` | `combineTags` 等字段引用的维度名不在 `tags` 中 |
| `统计方式 [...] 没有验证过` | `aggMethods` 目前可用 `AVG`、`COUNT`、`SUM`、`DISTINCT`、`TP10`、`TP50`、`TP90`、`TP95`、`TP99`、`TP999` |
| `聚合粒度单位 SECOND 没有真实保存验证过` | 改用 `MIN`、`HOUR` 或 `DAY` |
| `聚合粒度只能是 1分钟…` | `size` 写了 1 以外的数值，改成 1 |
| `字段 distinctTags … 应为维度名字符串` | 非枚举维度要写成一维数组 `["os", "node"]`，不能写成二维 |
| `… 已存在相同的指标 …` | 重名按指标名（`name`）判断，不是显示名称；已删除指标留下的记录也会占用指标名，换一个 `name` |
| `没有找到指标配置代码块` | 代码块的语言标记要写成 `raptor-metric` |
| `头部 appkey 为 X，与其他代码块的 Y 不一致` | 同一文件里只能对应一个目标项目 |
