# mtdata batch — ETL 批计算任务本地开发流

> **范式**：本地工作区驱动（类 Git）。`batch` 与 `mtdata xt` 针对同一平台，**可混用**，各有优势。

---

## batch vs xt 优劣对比

| 维度 | `mtdata batch` | `mtdata xt job test` |
|---|---|---|
| **参数复杂度** | 低：自动从本地工作区读取 version/testId | 高：每步显式传 `--version`/`--test-id` |
| **跨会话稳定性** | ⚠️ 依赖本地文件，会话结束后文件丢失则失效 | ✅ 无状态，任何时间均可调用 |
| **适用场景** | 开发者本地迭代改代码（pull→push→test 连贯） | AI Agent 自动化、CI/CD、多轮对话 |
| **上线能力** | ❌ 无，仅覆盖开发/测试阶段 | ✅ 完整 publish 流程 |
| **测试用例管理** | ✅ 12 个子命令，工作区驱动操作简洁 | ✅ API 驱动，支持更细粒度查询 |

**混用示例**：`batch pull` → 改代码 → `batch push` → **`xt job test run`**（Agent 侧拿到 version_id 后直接调）

---

## 何时选哪个

- **开发者本地改代码**：全程用 `batch`，流程最顺
- **Agent 多轮对话**：`batch push/linter` 之后，测试监控切 `xt job test`（不依赖本地文件）
- **只需查询任务信息/上线**：直接用 `xt job`，无需 `batch`

只看现有脚本时，用 `mtdata xt job get code <dsn.table> --output <目标目录>`：走 XT 原生 SSO，不要求 DSX 登录，也不初始化 Batch 工作区。确需工作区时才用 `batch`。

## 先确认当前 CLI 的实现

- **正式版 `0.3.65`**：`batch pull/status` 仍透传 DSX。`pull` 读取远端任务并写入本地工作区，要有独立 DSX 票据；`status` 只检查本地文件，但仍需要 DSX 可执行文件。
- **后续 `0.3.66` 候选，未发布**：仅当实际 `mtdata batch pull --help` 明确写「通过 XT 原生接口」且 `mtdata batch status --help` 写「不请求 XT、不要求登录」，或维护者已验收该构建时，才按原生路径处理：`pull` 用 XT SSO 拉取当前任务代码或 `--version-id` 指定版本到本地，拒绝覆盖有改动的工作区；`status` 的业务路径只读本地，不调用 XT 或 DSX，也不要求登录（不涉及 CLI 全局的升级、遥测行为）。不能只凭 `--version` 判断；`push`、`deploy` 等其他透传命令仍依赖 DSX。
- **排错**：`batch status` 返回 `NOT_FOUND` 且提示工作区未初始化时，先核对工作区根、任务名及 `--project`；确需工作区再 `pull`，不要因 `NOT_FOUND` 重登。只有实际 DSX 透传返回 `AUTH_REQUIRED` 时，个人环境才按 [SSO 认证流程](SSO_AUTH.md) 独立登录 DSX。托管会话不回退到个人登录；支持原生 `pull/status` 的构建在托管会话要显式设置隔离的 `MTDATA_BATCH_WORKSPACE`。

---

## 完整开发流程（顺序依赖）

```bash
# 1. 初始化工作区（二选一）
mtdata batch init -p <项目组> -t <任务名> --dsn <dsn>   # 新建任务
mtdata batch pull -n <dsn.table>                         # 拉取已有任务

# 2. 本地编辑 SQL 文件

# 3. 查看变更
mtdata batch diff -n <dsn.table>
mtdata batch status -n <dsn.table>

# 4. 提交版本（写入远端，同时生成本地 test_record.json）
mtdata batch push -n <dsn.table> -m "修改说明"

# 5. 静态代码检查（两种模式）
mtdata batch linter -n <dsn.table> -s check_with_raw_code  # push 前检测本地代码（不绑定版本）
mtdata batch linter -n <dsn.table>                         # push 后检测，结果与版本绑定（推荐）

# 6. 发起测试（⚠️ 读取本地 manifest + test_record.json）
mtdata batch test -n <dsn.table> -r
mtdata batch linter-bind -n <dsn.table>   # 必须紧跟 test -r 执行

# 7. 查看/停止测试
mtdata batch test -n <dsn.table> -i       # 查看状态和日志
mtdata batch test -n <dsn.table> -k       # 停止测试

# 8. 上线（切换到 xt）
mtdata xt job publish pre-check <dsn.table> -V <version_id> --test-id <test_id>
mtdata xt job publish submit <dsn.table> -V <version_id> --test-id <test_id> --reviewer <MIS> [--yes]
```

> **跨会话失败恢复**：`test -i/-k` 报找不到 `test_record.json` 时，改用：
> ```bash
> mtdata xt job test status <dsn.table> --test-id <id>
> mtdata xt job test stop <dsn.table> --test-id <id>
> ```

---

## 工作区管理

`batch workspace` 仍是 DSX 透传。支持原生 `pull/status` 的构建可用 `MTDATA_BATCH_WORKSPACE` 独立指定工作区根，不必调用它来初始化。此变量只供原生命令使用；设置后该构建会拒绝 Batch 的 DSX 透传，以免在另一个工作区执行。需要混用时，先确认两种实现实际使用同一工作区，不要在有本地改动时直接切换。

```bash
mtdata batch workspace          # 查看当前工作区路径
mtdata batch workspace --path <dir>   # 修改工作区根目录
mtdata batch workspace --reset        # 重置为默认路径（~/.dsx/batch）
mtdata batch revert -n <dsn.table>    # 放弃本地修改，恢复远端最新版本
```

---

## 测试用例管理（batch case）

**首次配置工作流**（有顺序依赖）：
```
case template → 编辑 test-case-config.json → case init
→ 查看 case-init.json 中各 _schema → 填写 query_fields/validate_expr → case configure
→ case run → case result
```

```bash
# 查询
mtdata batch case list -n <dsn.table>                         # 列出所有用例
mtdata batch case status -n <dsn.table> -t <testId>           # 查询该次 test -r 中各用例执行状态（-t 为 batch test -r 返回的 testId）

# 创建与配置
mtdata batch case template -n <dsn.table>               # 生成配置骨架文件
mtdata batch case init -n <dsn.table>                   # 读 test-case-config.json 批量建用例
mtdata batch case update -n <dsn.table>                 # 从 case-list.json 刷新字段
mtdata batch case configure -n <dsn.table>              # 读 case-init.json 写入 query_sql 配置

# 执行
mtdata batch case run -n <dsn.table> [-c <caseId>]      # 执行用例（不传 -c 则全部执行）
mtdata batch case result -n <dsn.table> -e <executionId> # 查看执行详情

# 标注 / 清理
mtdata batch case pass -n <dsn.table> -e <executionId>              # 标记通过；加 --no-pass 标记不通过
mtdata batch case stop -n <dsn.table> -e <executionId>              # 停止执行中的用例
mtdata batch case delete -n <dsn.table> -c <caseId>                 # 删除用例（-c 为用例 ID）
mtdata batch case update-engine -n <dsn.table> -c <caseId> -e spark # 更新执行引擎
```

---

## 关键约束

- `-n` 参数格式：`<dsn>.<table>`，使用 **DSN 前缀**（含 `h`），如 `hmart_waimai.dim_date`
- `push` 前必须先 `pull`（或 `init`），否则无本地工作区
- `linter-bind` 必须在 `test -r` 之后**立即**调用，不能延迟
- `batch` 没有上线命令，上线流程完整在 `mtdata xt job publish` 下
