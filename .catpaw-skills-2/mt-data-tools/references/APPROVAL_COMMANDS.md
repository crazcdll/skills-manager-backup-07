# mtdata approval — 审批工单完整命令参考

> 统一管理起源平台工单（workorder）和万象平台工单（ticket）的审批操作。
> `mtdata approval origin` 和 `mtdata approval ticket` 的常用命令由 CLI 原生执行。
> 复用目标平台已有登录态，缺票时按 [SSO 认证流程](SSO_AUTH.md) 处理；仅个人环境中实际透传 DSX 且返回 `AUTH_REQUIRED` 时，按该流程独立授权 DSX；托管会话不回退到个人凭据。

---

## A：起源工单（origin / dsx workorder）

起源平台指标/维度/模型等对象的变更工单，均需 `-b $BIZ`（业务线 ID）。

### list — 查看工单列表

```bash
mtdata approval origin list -b $BIZ                        # 默认：待我审批
mtdata approval origin list -b $BIZ --all                  # 所有工单（不限审批人）
mtdata approval origin list -b $BIZ --state 0              # 按状态过滤（见下表）
mtdata approval origin list -b $BIZ --creator <mis>        # 按申请人过滤
mtdata approval origin list -b $BIZ --keyword <关键词>     # 关键词搜索
```

状态值说明：`-3` 草稿 / `-2` 已撤回 / `-1` 已驳回 / `0` 流程中 / `1` 已完成

### get — 工单详情

```bash
mtdata approval origin get <workOrderId> -b $BIZ
```

返回工单基础信息、当前审批节点、历史审批记录。`workOrderId` 从 `list` 结果获取。

### approve — 通过工单

```bash
mtdata approval origin approve <workOrderId> -b $BIZ
mtdata approval origin approve <workOrderId> -b $BIZ -m "审批意见"
```

### reject — 驳回工单

```bash
mtdata approval origin reject <workOrderId> -b $BIZ -m "驳回原因"
```

建议填写 `-m` 说明原因，方便申请人修改后重新提交。

### revoke — 撤回工单

```bash
mtdata approval origin revoke <workOrderId> -b $BIZ
```

仅申请人可操作，工单必须处于流程中（state=0）。

---

## B：万象工单（ticket / dsx ticket）

万象平台（数据集成等）审批工单，**不需要 `-b`**，工单范围由登录用户决定。

### list — 查看工单列表

```bash
mtdata approval ticket list                                 # 默认：待我审批（pending）
mtdata approval ticket list --scope done                   # 我已审批的
mtdata approval ticket list --scope apply                  # 我申请的
mtdata approval ticket list --query <关键词>               # 关键词搜索
mtdata approval ticket list --type <typeId>                # 按工单类型过滤（逗号分隔）
mtdata approval ticket list --scope apply --status 1       # 1=审批中 2=已通过 3=已驳回 4=已撤销
mtdata approval ticket search --status processing --size 50 # 0.3.62 起：查本人申请且审批中的工单
```

### show — 工单详情

```bash
mtdata approval ticket show <workflowId>
```

返回工单基础信息、审批节点列表、当前待审批节点 ID。

### approve — 通过工单

```bash
mtdata approval ticket approve <workflowId>
mtdata approval ticket approve <workflowId> --remark "审批意见"
mtdata approval ticket approve <workflowId> --task-id <nodeId>    # 指定审批节点（默认自动获取）
```

### reject — 驳回工单

```bash
mtdata approval ticket reject <workflowId> --reason "驳回理由"   # --reason 必填
mtdata approval ticket reject <workflowId> --reason "原因" --task-id <nodeId>
```

### revoke — 撤销工单

```bash
mtdata approval ticket revoke <workflowId>
```

仅申请人可操作，工单状态必须为"审批中"。

### types — 工单类型列表

```bash
mtdata approval ticket types                               # 所有工单类型
mtdata approval ticket types --category metric,dim        # 按关键词过滤
```

返回 `typeId` 可用于 `list --type` 过滤。

---

## C：万象工单三步审批流程速记

适用于"帮我审批/驳回工单"的对话式场景。基于 `mtdata approval ticket` CLI；等价的 MCP 工具版（`mcp_tool_data_platform_wanxiang_*`）见 `data-common-workflow-approve`。

1. **列表**：`mtdata approval ticket list` 拉待审批；展示工单号 / 类型 / 申请人 / 当前节点。
2. **详情**：`mtdata approval ticket show <workflowId>`；从 `tasks` 数组中找 `status=1`（进行中）的节点，记录其 `id` 作为 `--task-id`（如未指定，CLI 会自动取当前节点）。
3. **审批**：`mtdata approval ticket approve <workflowId> [--remark "意见"]` 或 `reject <workflowId> --reason "原因"`。执行前向用户复述工单摘要并确认。

### 状态速查

工单 `status`：`1` 审批中 / `2` 已通过 / `3` 已驳回 / `4` 已撤销 / `5` 已过期。
节点 `task.status`：`0` 未开始 / `1` 进行中（当前节点）/ `2` 已完成 / `3` 已驳回 / `4` 已撤销。

### 常见错误

| 错误 | 原因 / 解决 |
|---|---|
| `5000 工单已结束` | 工单 status ≠ 1，先 `show` 确认状态 |
| `4000 参数错误` | 字段类型/名称错误（`workflowId` 字符串、`workflowTaskId` 整数；命名驼峰） |
| 找不到当前节点 | `show` 返回的 `tasks` 中无 `status=1`，工单可能已结束或撤销 |

完整对话式流程见 `data-common-workflow-approve` skill。
