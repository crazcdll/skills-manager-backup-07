# mtdata quality — 数据质量命令参考

> 基于 `mtdata quality` CLI 的 DQC 数据质量监控工具，支持查询已有监控规则、生成并配置新监控项、上下线管理和告警反馈。

---

## 只读查询

### dqc — 查看 DQC 监控规则

```bash
mtdata quality dqc <schema.table> [--column <字段名>]
```

查看表上已配置的 DQC 监控规则。`--column` 可过滤到具体字段。

```bash
mtdata quality dqc mart_waimai.fact_ord_info_d
mtdata quality dqc mart_waimai.fact_ord_info_d --column order_id
```

---

### etyma — 业务词根

```bash
mtdata quality etyma --biz $BIZ [--name <中文词根>]
```

查询业务词根信息。`--name` 可按中文名过滤。

```bash
mtdata quality etyma --biz 252
mtdata quality etyma --biz 252 --name 订单
```

---

### business-process — 业务过程

```bash
mtdata quality business-process --biz $BIZ --domain <数据域>
```

查询指定数据域下的业务过程列表。

```bash
mtdata quality business-process --biz 252 --domain 交易
```

---

### alerts — 查询 DQ 告警记录

```bash
mtdata quality alerts [--query <关键词>] [--receiver <mis-id>] [--begin-date <yyyy-MM-dd>] [--end-date <yyyy-MM-dd>]
                      [--monitor-projects <项目组>] [--monitor-owner <mis-id>] [--level P2|P1|P0|S]
                      [--ack-status 0|1|2] [--page N] [--page-size N]
```

查询 DQ 监控项告警记录。默认查当前用户前一天至今的告警，可按监控对象关键词、项目组、告警级别等过滤。

```bash
mtdata quality alerts                                          # 查当前用户近期告警
mtdata quality alerts --query mart_waimai.fact_ord_info_d      # 按监控对象关键词过滤
mtdata quality alerts --level P0 --ack-status 0                # 仅看 P0 级别未处理告警
mtdata quality alerts --monitor-projects hmart-waimai           # 按项目组过滤
```

---

## 监控项配置流程

配置新监控项的典型流程：`pull`（查看已有） → `init`（生成模板） → 编辑 `.jsonc` → `save`（保存） → `online`（上线）。

### pull — 拉取线上已配置的监控项

```bash
mtdata quality pull --dsn <dsn> --table <table>
```

将线上已配置的监控项拉取到本地，以 `.jsonc` 格式保存。

```bash
mtdata quality pull --dsn hmart_waimai --table fact_ord_info_d
```

---

### init — 生成监控项配置模板

```bash
mtdata quality init --dsn <dsn> --table <table> --template <模板类型>
```

生成指定类型的监控项配置模板文件（`.jsonc`）。

**支持的 11 种模板类型：**

| 模板类型 | 说明 |
|----------|------|
| `data-count` | 数据量监控 |
| `column-null` | 字段空值监控 |
| `column-repeat` | 字段重复值监控 |
| `column-length` | 字段长度监控 |
| `column-enum` | 字段枚举值监控 |
| `column-value` | 字段值范围监控 |
| `column-indicator` | 字段指标监控 |
| `mul-column` | 多字段联合监控 |
| `special-char` | 特殊字符监控 |
| `semantic` | 语义监控 |
| `task-ready-time` | 任务就绪时间监控 |

> 生成的 `.jsonc` 文件中 `dtColumn`/`dtFormat` 若为占位符，无分区表需清空后再执行 `save`。

```bash
mtdata quality init --dsn hmart_waimai --table fact_ord_info_d --template data-count
mtdata quality init --dsn hmart_waimai --table fact_ord_info_d --template column-null
```

---

### save — 保存配置到线上

```bash
mtdata quality save --file <file.jsonc>
```

将本地编辑好的 `.jsonc` 配置文件保存到线上，返回 `monitorId`。新建监控时 `.jsonc` 中 `monitorId` 应为 `0`，提交后返回实际分配 ID；非 `0` 时为更新操作。

```bash
mtdata quality save --file ./fact_ord_info_d_data-count.jsonc
```

---

### online — 批量上线监控项

```bash
mtdata quality online --monitor-ids <id[,id,...]>
```

```bash
mtdata quality online --monitor-ids 12345
mtdata quality online --monitor-ids 12345,12346,12347
```

---

### offline — 批量下线监控项

```bash
mtdata quality offline --monitor-ids <id[,id,...]>
```

```bash
mtdata quality offline --monitor-ids 12345
```

---

### ack — ACK/反馈告警

```bash
mtdata quality ack --alert-id <id>                                                    # 确认（未处理 → 处理中）
mtdata quality ack --alert-id <id> --valid <true|false> --reason <1-6>               # 反馈（处理中 → 已反馈）
mtdata quality ack --alert-id <id> --valid false --reason 6 --other-reason "说明"    # reason=6 时补充文字
```

`--reason` 枚举：`1`=阈值不合理 `2`=数据偶发波动 `3`=上游异常 `4`=平台问题 `5`=开发逻辑问题 `6`=其他。`--valid true` 表示有效告警，`false` 表示误报。

```bash
mtdata quality ack --alert-id 67890
mtdata quality ack --alert-id 67890 --valid false --reason 1
```
