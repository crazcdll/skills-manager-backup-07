# 提示词：把 3 个系统指标配置到我自己的 bundle

把下面这段话发给使用 `raptor-fe-metric-config` skill 的助手，把【】里的内容换成自己的：

```
使用 raptor-fe-metric-config skill，把 examples/system-metrics-3.md 里的 3 个指标（HttpRequestSuccessRate、SeedPageError、SeedPageLoad）配置到我的 bundle。

我的 bundle 信息：【填 appkey（如 FE_rn_mzg_xxx），或旧版 custom_key 页面链接（含 projectId）】

要求：
1. 先确认目标 appkey：我给的是链接时，按 references/platform-notes.md 里的方法查出对应的 appkey，不要按项目名猜；目标应是不带 _system 后缀的自定义指标 appkey。
2. 先演练（apply 不加 --yes），把每个指标是“新建”还是“更新”、将执行哪些步骤、有没有权限提示告诉我，等我确认后再加 --yes 写入。
3. 写入后自动 verify，并告诉我每个指标的线上 ID 和最终结果；写入失败时原样给出平台返回的内容，不要自行重试。
4. 如果我不是目标 appkey 的负责人，直接告诉我负责人是谁、需要谁把我加进去，不要尝试其他办法。
```
