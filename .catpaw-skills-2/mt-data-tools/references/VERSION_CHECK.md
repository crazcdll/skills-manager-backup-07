# 版本与安装检查

首次使用只核对当前会话实际执行的 CLI：

```bash
mtdata --version
```

命令存在时，以 `mtdata <命令路径> --help` 判断参数是否可用。已经能执行当前任务的版本继续使用；版本旧或暂时无法查包仓，不影响已有可用的 CLI。

若命令找不到，先检查 PATH（例如 macOS／Linux 的 `~/.local/bin`，或 Windows 已配置的 uv 工具目录）；确实未安装且环境允许安装时，再执行：

```bash
uv tool install --index-url https://pypi.sankuai.com/simple/ mt-data-cli
```

缺少 Python 或 uv 时见 [初始化指南](python-setup.md)。托管环境缺少 CLI 或需要变更固定版本，由环境维护者按部署配置安装。

只有当前任务需要新版功能、已确认命中某版缺陷，或用户要求升级时，才需要升级。通常执行一次 `mtdata upgrade`；如果已遇到下列缺 `pip` 的错误，直接按原安装方式处理。

## 升级时报 No module named pip

如果 `mtdata login` 在自动升级阶段报此错，登录还没开始。托管环境的固定版本由维护者按部署配置更新。个人环境先定位当前入口（macOS/Linux 用 `command -v mtdata` 并查看软链目标），再区分安装方式：

- **由 `uv tool` 管理**：用 `uv tool list`、`uv tool dir` 核对包和实际目录。若当前入口指向其中的 `mt-data-cli`，缺 `pip` 属正常。例如旧版 `0.3.47` 误用 `python -m pip` 时，用下列命令更新原工具。此命令也能解除个人环境的旧版本固定；单用 `uv tool upgrade` 会保留原来的精确版本限制。

```bash
uv tool install --upgrade --default-index https://pypi.sankuai.com/simple/ "mt-data-cli>=0.3.64"
```

- **由 `uv pip` 装进独立虚拟环境**：对原解释器执行 `uv pip install --python <原解释器> --index-url https://pypi.sankuai.com/simple/ mt-data-cli==<已发布版本> mt-local-data==<同一版本>`，避免另装一份工具。

升级后用原入口执行 `--version`（例如 `~/.local/bin/mtdata --version`），再用同一入口的 `login --help` 核对所需参数。如果裸命令仍命中另一份 CLI，先使用已核对的绝对路径。无需给工具环境补装 `pip` 或清理登录缓存。真正的认证失败按 [SSO 认证流程](SSO_AUTH.md) 处理。
