# Troubleshooting Guide

## uv 安装问题

### macOS / Linux

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

安装后重启终端，或 `source ~/.bashrc` / `source ~/.zshrc`。

### Windows

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

国内网络超时时，可用 pip 安装：`pip install uv`。

### uv 安装成功但 mtdata 找不到

按 [版本与安装检查](VERSION_CHECK.md) 查找实际工具目录。已有 CLI 时用该目录中的入口执行 `--version`，避免重复安装或自动修改用户的 PATH 配置。

---

## 沙箱环境安装持久化（类 OpenClaw）

若沙箱重启后找不到 CLI，先检查已配置的 `UV_TOOL_BIN_DIR` 和固定版本。已有可用入口就直接用。确实缺失时，请环境维护者按部署配置补齐固定版本和 PATH；支持持久化工具目录的环境可配置 `UV_TOOL_DIR` 和 `UV_TOOL_BIN_DIR`，实际挂载路径以本环境为准。

## 起源与数据集成命令报错（metric/dim/subject/model/ingest/file/approval/project）

原生子命令使用 `mtdata` SSO；部分旧子命令仍透传 DSX，以实际命令和帮助为准。只读请求能确认原身份且具备续票条件时可自动换票；提交结果不明确时先查原记录，不直接重发。只有个人环境的 DSX 透传返回 `AUTH_REQUIRED` 才处理独立登录，见 [SSO 认证流程](SSO_AUTH.md)；普通 403 先核对资源权限。托管会话不得回退个人登录。

## Batch 工作区与独立认证

`batch status` 报 `NOT_FOUND` 且提示未初始化：核对工作区根、项目和任务名；确需工作区才 `pull`。原生 `pull` 的认证错误查 XT SSO，旧版 DSX 透传的 `AUTH_REQUIRED` 才查 DSX 登录。按 [批任务参考](BATCH_COMMANDS.md) 确认实际能力，不能仅看 `0.3.66` 版本号。

---

## Authentication Errors (401 / 302 / SSO 认证失败)

先确认 `mtdata --version`、目标平台和业务站点，保留错误类型。按 [SSO 认证流程](SSO_AUTH.md) 区分缺票、MOA 缺配置、身份不符和权限拒绝。登录结果以目标平台的身份及只读访问验证为准。

恢复前暂停同一查询的轮询；恢复后用原查询 ID、项目和站点继续查询。旧版本 `mtdata doctor` 可能仍建议升级两次或手动注入，认证排障以此处链接的流程为准。

## 502 Bad Gateway

**Symptom**: 部分命令（如 `table search`、`table schemas`）偶尔返回 502。

上游服务临时抖动，稍等片刻重试即可。如持续出现请联系数据平台团队。
