#!/usr/bin/env python3
"""
sso-from-cli.py — SSO 换票脚本（魔数 BI + 万象知识库）

换票优先级：
  1. mtsso-moa-local-exchange（`npx mtsso-moa-local-exchange --audience ...`）
     一次换票所有平台共享同一 access_token，适用于 CatPaw Desk / catclaw 沙箱环境。
  2. sso CLI（`sso <client_id> --cookie`）
     逐平台分别换票，需 sso-auth-cli 已安装。
  3. npx @dp/sso-auth-cli（`npx --yes @dp/sso-auth-cli <client_id>`）
     sso 命令不存在时的降级路径。

写入位置：~/.meituan_sso/mtdata_token.json
写入格式：JSON 字符串，内容为 "name1=val1;name2=val2;..."，每次覆盖。

覆盖平台：魔数 BI、万象知识库、万象（探数/Origin 共用）、Origin（共 4 个 client_id）

XT/探数（xtx）认证说明（实测结论，2026-09-17）：
  万象网关（/wxapi/*）与探数网关（data.sankuai.com/xtx/*，query 链路）校验的都是
  com.sankuai.data.wanxiang.wanxiang_ssoid 键，要求 token audience 含
  com.sankuai.data.wanxiang.wanxiang —— 单 audience 的真·万象 token 即可通过，
  moa 多 audience token 同样通过，**xt audience 并非必需**
  （实测 4-audience 无 xt 的 moa token 万象/xtx 均 200；`sso xt --cookie` 换出的
  xt 单 audience token 两个网关都不认：万象 302 + xtx 401）。
  因此 PLATFORM_COOKIE_MAP（sso CLI 降级路径用）不包含 xt 条目。
  XT 任务管理接口（/onedev/*）走 XtClient._xt_fetch 读 dsx 浏览器 cookie
  （~/.dsx/product/，需 dsx login），与本脚本换票路径无关。
"""

import json
import os
import shutil
import subprocess
import sys

# ── 平台配置表（sso CLI 降级路径使用）──────────────────────────────────────
# client_id -> cookie 名（与 meituan.sso.config.py 中的 ssoid_ck_name 保持一致）
#
# ⚠️ 不要往此表添加 "xt" 条目（或任何映射到已有 cookie 键的条目）：
#   1. `sso xt --cookie` 换出的是 xt 单 audience token，写入 wanxiang_ssoid 键
#      会被万象/xtx 网关同时拒绝（302/401），并触发 fetch.py 健康检查
#      「刷新→写坏→再刷新」的跨进程死循环（0.3.31 事故，勿回归）；
#   2. 同名 cookie 键重复写入依赖「后写覆盖」的隐式行为，脆弱且难排查。
#   xtx 接口只需 wanxiang_ssoid 里一枚 audience 含 wanxiang 的 token（见文件头），
#   无需 xt audience，也无需独立的 xt_ssoid cookie 键。
PLATFORM_COOKIE_MAP = {
    # 魔数 BI（bi.sankuai.com）
    "com.sankuai.fetc.mdbi.home": "com.sankuai.fetc.mdbi.home_ssoid",
    # 万象知识库
    "8b899ba7b6": "8b899ba7b6_ssoid",
    # 万象（data.sankuai.com）— 探数/Origin 共用；XT 任务管理另读 dsx cookie。
    # moa 路径写入含 wanxiang audience 的共享 token，可通过万象/xtx 网关，
    # 无需 xt audience，也无需额外的 xt cookie 键。
    "com.sankuai.data.wanxiang.wanxiang": "com.sankuai.data.wanxiang.wanxiang_ssoid",
    # Origin 平台（origin.sankuai.com / origin.keetapp.com 实测 SSO client_id 为 5af3aa3409）
    "5af3aa3409": "5af3aa3409_ssoid",
}

# mtsso-moa-local-exchange 的 audience 列表（与 PLATFORM_COOKIE_MAP 的 client_id 对应）。
# moa 一次换票产出多 audience 共享 token；实测 audience 含 wanxiang 即可同时通过
# 万象/xtx 双网关（4-audience 无 xt 已验证），无需额外携带 xt —— 保留第 5 个
# audience 空位给未来平台（如 KM 学城 citadel）。
# 注意：audience 数量上限 5 个，新增平台前须确认。
_MOA_AUDIENCES = list(PLATFORM_COOKIE_MAP.keys())

# ── 本地 JSON cookie 文件（唯一写入目标）─────────────────────────────────────
_LOCAL_COOKIES_FILE = os.path.expanduser("~/.meituan_sso/mtdata_token.json")

# npx 冷启动（首次下载 mtsso-moa-local-exchange 包）可能较慢，给足余量避免误降级到
# sso CLI 单 audience 路径（万象 token 可用于 xtx，但需逐平台确认 CIBA）。
_MOA_NPX_TIMEOUT = 120


def _save_local_cookies_json(cookie_map: dict) -> None:
    """将换票结果覆盖写入 ~/.meituan_sso/mtdata_token.json（沙箱只读时降级写 /tmp/mtdata_token.json）。

    Args:
        cookie_map: {client_id: (cookie_name, cookie_value)}

    写入格式：JSON 字符串，内容为 "name1=val1;name2=val2;..."，每次覆盖，不追加。
    """
    import tempfile

    parts = [f"{ck_name}={ck_value}" for (ck_name, ck_value) in cookie_map.values()]
    cookie_str = ";".join(parts)

    target_file = _LOCAL_COOKIES_FILE
    try:
        cookies_dir = os.path.dirname(_LOCAL_COOKIES_FILE)
        os.makedirs(cookies_dir, mode=0o700, exist_ok=True)
        with open(_LOCAL_COOKIES_FILE, "w", encoding="utf-8") as f:
            json.dump(cookie_str, f, ensure_ascii=False)
    except PermissionError:
        if os.path.expanduser("~/.meituan_sso/mtdata_token.json") != _LOCAL_COOKIES_FILE:
            raise
        target_file = os.path.join(tempfile.gettempdir(), "mtdata_token.json")
        with open(target_file, "w", encoding="utf-8") as f:
            json.dump(cookie_str, f, ensure_ascii=False)

    if sys.platform == "win32":
        import subprocess as _sp

        username = os.environ.get("USERNAME", "")
        if username:
            _sp.run(
                ["icacls", target_file, "/inheritance:r", "/grant:r", f"{username}:(F)"],
                capture_output=True,
                check=False,
            )
    else:
        os.chmod(target_file, 0o600)


# ── mtsso-moa-local-exchange 路径 ─────────────────────────────────────────────

# shell 配置文件写入标识符，用于幂等检测
_NVM_PROFILE_MARKER = "# nvm — added by sso-from-cli (mtdata)"


def _find_nvm_dir() -> str | None:
    """查找 Unix/macOS 上的 nvm 安装目录（nvm.sh 所在目录）。

    检查顺序：
      1. 环境变量 $NVM_DIR
      2. ~/.nvm（官方默认路径）
      3. /opt/homebrew/opt/nvm（Homebrew Apple Silicon）
      4. /usr/local/opt/nvm（Homebrew Intel）
    """
    candidates = [
        os.environ.get("NVM_DIR", ""),
        os.path.expanduser("~/.nvm"),
        "/opt/homebrew/opt/nvm",
        "/usr/local/opt/nvm",
    ]
    for path in candidates:
        if path and os.path.isfile(os.path.join(path, "nvm.sh")):
            return path
    return None


def _find_npx_in_node_managers() -> str | None:
    """扫描主流 Node 版本管理器的安装目录，返回可用的 npx 可执行文件路径。

    覆盖范围：
      - Unix/macOS: nvm (~/.nvm/versions/node/*/bin/npx)
                    fnm (~/.fnm/node-versions/*/installation/bin/npx
                         或 ~/.local/share/fnm/...)
                    volta (~/.volta/bin/npx)
      - Windows:    nvm-windows (%APPDATA%\\nvm\\v*\\npx.cmd)
                    fnm (%LOCALAPPDATA%\\fnm\\node-versions\\*\\installation\\npx.cmd)
                    volta (%LOCALAPPDATA%\\Volta\\bin\\npx.cmd)
                    Scoop (~\\scoop\\apps\\nodejs\\current\\npx.cmd)
                    系统 nodejs (%ProgramFiles%\\nodejs\\npx.cmd)
    """
    home = os.path.expanduser("~")

    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA", "")
        localappdata = os.environ.get("LOCALAPPDATA", "")
        program_files = os.environ.get("PROGRAMFILES", "C:\\Program Files")
        candidates_dirs = [
            # nvm-windows
            os.path.join(appdata, "nvm"),
            # fnm (Windows)
            os.path.join(localappdata, "fnm", "node-versions"),
            # volta (Windows)
            os.path.join(localappdata, "Volta", "bin"),
            # Scoop
            os.path.join(home, "scoop", "apps", "nodejs", "current"),
            # 系统安装
            os.path.join(program_files, "nodejs"),
        ]
        npx_name = "npx.cmd"
    else:
        nvm_dir = _find_nvm_dir()
        candidates_dirs = []
        if nvm_dir:
            candidates_dirs.append(os.path.join(nvm_dir, "versions", "node"))
        # fnm (Unix)
        for fnm_base in [
            os.path.join(home, ".fnm", "node-versions"),
            os.path.join(home, ".local", "share", "fnm", "node-versions"),
        ]:
            if os.path.isdir(fnm_base):
                candidates_dirs.append(fnm_base)
        # volta (Unix)
        volta_bin = os.path.join(home, ".volta", "bin")
        if os.path.isfile(os.path.join(volta_bin, "npx")):
            return os.path.join(volta_bin, "npx")
        npx_name = "npx"  # noqa: SIM112 — not an env var

    for base_dir in candidates_dirs:
        if not os.path.isdir(base_dir):
            continue
        try:
            # 直接检查 base_dir/npx（volta / Scoop / system）
            direct = os.path.join(base_dir, npx_name)
            if os.path.isfile(direct):
                return direct
            # 遍历版本子目录（nvm / fnm）
            versions = sorted(os.listdir(base_dir), reverse=True)
            for ver in versions:
                if sys.platform == "win32":
                    # nvm-windows: base_dir/v18.x.x/npx.cmd
                    candidate = os.path.join(base_dir, ver, npx_name)
                    if os.path.isfile(candidate):
                        return candidate
                else:
                    # nvm: base_dir/v18.x.x/bin/npx
                    # fnm: base_dir/v18.x.x/installation/bin/npx
                    for sub in ("bin", os.path.join("installation", "bin")):
                        candidate = os.path.join(base_dir, ver, sub, npx_name)
                        if os.path.isfile(candidate):
                            return candidate
        except OSError:
            continue
    return None


def _shell_login_npx() -> str | None:
    """通过 login shell 探测 npx 路径（Unix/macOS 专用）。

    mtsso-moa-local-exchange 内部使用 `bash -lc` 执行子命令，
    需要确认 login bash 环境中 npx 可用。
    """
    if sys.platform == "win32":
        return None
    try:
        r = subprocess.run(
            ["bash", "-lc", "which npx 2>/dev/null || command -v npx 2>/dev/null || true"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        candidate = r.stdout.strip().splitlines()[-1].strip() if r.stdout.strip() else ""
        if candidate and os.path.isfile(candidate):
            return candidate
    except Exception:
        pass
    return None


def _inject_nvm_to_shell_profile(nvm_dir: str) -> None:
    """将 nvm 初始化代码写入合适的 shell 配置文件（幂等）。

    macOS 上 bash login shell 读取 ~/.bash_profile，
    Linux bash login shell 读取 ~/.bash_profile 或 ~/.profile。
    zsh login shell 读取 ~/.zprofile（但 mtsso 内部固定用 bash -lc）。
    因此只需修复 ~/.bash_profile（macOS）或 ~/.bash_profile + ~/.profile（Linux）。
    """
    nvm_block = (
        f"\n{_NVM_PROFILE_MARKER}\n"
        f'export NVM_DIR="{nvm_dir}"\n'
        f'[ -s "$NVM_DIR/nvm.sh" ] && \\. "$NVM_DIR/nvm.sh"\n'
        f'[ -s "$NVM_DIR/bash_completion" ] && \\. "$NVM_DIR/bash_completion"\n'
    )

    profiles: list[str] = [os.path.expanduser("~/.bash_profile")]
    # Linux 上如果 ~/.bash_profile 不存在，同时写 ~/.profile
    if sys.platform.startswith("linux") and not os.path.isfile(profiles[0]):
        profiles.append(os.path.expanduser("~/.profile"))

    for profile in profiles:
        try:
            existing = ""
            if os.path.isfile(profile):
                with open(profile, encoding="utf-8") as f:
                    existing = f.read()
            if _NVM_PROFILE_MARKER not in existing:
                with open(profile, "a", encoding="utf-8") as f:
                    f.write(nvm_block)
                print(f"[sso-from-cli] 已将 nvm 初始化写入 {profile}（bash -l 环境修复）")
        except OSError as exc:
            print(f"[sso-from-cli] 无法写入 {profile}: {exc}")


def _ensure_npx_available() -> None:
    """确保当前进程和 bash login shell 均能找到 npx。

    兼容 Windows / macOS / Linux，覆盖 nvm、fnm、volta、nvm-windows、
    Scoop、系统安装等主流 Node 版本管理场景。

    执行逻辑：
      1. 当前进程 PATH 已有 npx → Unix 还需确认 bash -l 也能找到，否则写 profile。
      2. 从版本管理器目录扫描 npx → 注入当前进程 PATH，Unix 同步修复 bash -l。
      3. Unix 仅 bash -l 能找到 → 反向注入当前进程 PATH。
      4. 全部找不到 → 写 profile 让下次生效，本次降级到 sso CLI。

    注意：_shell_login_npx 每次调用都会 subprocess.run bash -l，
    因此在每条分支中最多调用一次，避免重复开销。
    """
    # ── Step 1: 当前进程已有 npx ──────────────────────────────────────────────
    if shutil.which("npx"):
        if sys.platform != "win32":
            # 确认 bash login shell 也能找到（mtsso 内部用 bash -lc 执行子命令）
            if not _shell_login_npx():
                nvm_dir = _find_nvm_dir()
                if nvm_dir:
                    _inject_nvm_to_shell_profile(nvm_dir)
        return

    # ── Step 2: 从版本管理器目录扫描 npx ────────────────────────────────────────
    found_npx = _find_npx_in_node_managers()
    if found_npx:
        npx_dir = os.path.dirname(found_npx)
        os.environ["PATH"] = npx_dir + os.pathsep + os.environ.get("PATH", "")
        if sys.platform != "win32":
            # 注入 PATH 后 bash -l 未必能感知，需单独检查并修复 profile
            nvm_dir = _find_nvm_dir()
            if nvm_dir and not _shell_login_npx():
                _inject_nvm_to_shell_profile(nvm_dir)
        return

    # ── Step 3/4: Unix — bash -l 可能知道 npx，Windows 到此已无路可走 ───────────
    if sys.platform == "win32":
        return

    bash_npx = _shell_login_npx()  # 只调用一次
    if bash_npx:
        # bash -l 能找到但当前进程 PATH 缺失：反向注入
        os.environ["PATH"] = os.path.dirname(bash_npx) + os.pathsep + os.environ.get("PATH", "")
    else:
        # 全部找不到：写 profile 让下次 bash -l 生效，本次依赖降级到 sso CLI
        nvm_dir = _find_nvm_dir()
        if nvm_dir:
            _inject_nvm_to_shell_profile(nvm_dir)


def _fetch_moa_token() -> str:
    """执行 `npx mtsso-moa-local-exchange --audience ...` 获取 access_token。

    Returns:
        access_token 字符串。

    Raises:
        RuntimeError: npx 不在 PATH 中，或命令执行失败。
    """
    npx_bin = shutil.which("npx")
    if not npx_bin:
        raise RuntimeError(
            "未找到 `npx`，请确认 Node.js 已安装且 npx 在 PATH 中。\n"
            "若 mtsso-moa-local-exchange 尚未安装，请执行：\n"
            "  npm install @mtfe/mtsso-auth-official@latest --registry http://r.npm.sankuai.com"
        )

    audience_str = " ".join(_MOA_AUDIENCES)
    cmd = [npx_bin, "--registry=http://r.npm.sankuai.com", "mtsso-moa-local-exchange", "--audience", audience_str]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=_MOA_NPX_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"npx mtsso-moa-local-exchange 超时（>{_MOA_NPX_TIMEOUT}s）") from None
    except (FileNotFoundError, OSError) as exc:
        raise RuntimeError(f"npx 执行失败（{type(exc).__name__}）") from None

    stdout = result.stdout.strip()
    if not stdout or result.returncode != 0:
        install_hint = "\n安装方式：npm install @mtfe/mtsso-auth-official@latest --registry http://r.npm.sankuai.com"
        raise RuntimeError(f"mtsso-moa-local-exchange 执行失败（exit={result.returncode}）{install_hint}")

    # 允许 JSON 前后夹杂警告行，并兼容多行格式；原始输出可能含凭证，绝不回显。
    decoder = json.JSONDecoder()
    payload = None
    offset = 0
    for line in stdout.splitlines(keepends=True):
        stripped = line.lstrip()
        if stripped.startswith(("{", "[")):
            try:
                payload, _ = decoder.raw_decode(stdout, offset + len(line) - len(stripped))
            except json.JSONDecodeError:
                pass
            else:
                break
        offset += len(line)

    if not isinstance(payload, dict):
        raise RuntimeError("mtsso-moa-local-exchange 未返回有效的 JSON 对象")

    access_token = payload.get("access_token")
    if not isinstance(access_token, str) or not access_token.strip():
        raise RuntimeError("token 响应中 access_token 必须为非空字符串")

    return access_token.strip()


def _inject_all_via_moa(dry_run: bool = False) -> bool:
    """通过 mtsso-moa-local-exchange 一次性获取所有平台 token 并写入 token.json。

    Returns:
        True 表示成功，False 表示 moa 不可用（调用方可降级到 sso CLI）。
    """
    # 确保 bash -l 和当前进程都能找到 npx（自动修复 nvm 未初始化的问题）
    _ensure_npx_available()

    npx_bin = shutil.which("npx")
    if not npx_bin:
        return False

    print("[mtsso-moa-local-exchange] 正在获取 token...")
    try:
        access_token = _fetch_moa_token()
    except RuntimeError as e:
        print(f"[mtsso-moa-local-exchange] 不可用（{e}），降级到 sso CLI 逐平台换票...")
        return False

    # 构建 cookie_map：每个平台使用同一个 access_token，cookie_name 各自独立
    local_map = {client_id: (ck_name, access_token) for client_id, ck_name in PLATFORM_COOKIE_MAP.items()}

    label = "DRY-RUN 预览" if dry_run else "注入结果"
    print(f"\n[{label}] 共 {len(PLATFORM_COOKIE_MAP)} 个平台（共享同一 access_token）：")
    for client_id, (ck_name, _) in local_map.items():
        print(f"  [OK] {client_id}")
        print(f"       cookie : {ck_name}（值已隐藏）")

    if dry_run:
        print("\n[DRY-RUN] 未写入文件，去掉 --dry-run 后执行实际注入。")
        return True

    try:
        _save_local_cookies_json(local_map)
        print(f"\n[完成] 已写入 {_LOCAL_COOKIES_FILE}（{len(local_map)} 个平台）")
    except Exception as exc:
        print(f"[ERROR] 写入文件失败（{type(exc).__name__}）")
        sys.exit(1)

    return True


# ── sso CLI 路径 ──────────────────────────────────────────────────────────────


def _run_sso_command(cmd: list, client_id: str) -> "tuple[str, str] | None | str":
    """执行 sso 命令并解析输出。

    Returns:
        (cookie_name, cookie_value) 成功
        None                        普通失败
        "TIMEOUT"                   CIBA 等待超时
    """
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=200,
        )
        output = result.stdout.strip()
        if result.returncode != 0 or not output:
            return None

        first_line = output.splitlines()[0]
        if "=" not in first_line:
            return None

        eq_idx = first_line.index("=")
        raw_key = first_line[:eq_idx]
        value = first_line[eq_idx + 1 :]
        return raw_key, value

    except subprocess.TimeoutExpired:
        return "TIMEOUT"
    except (FileNotFoundError, OSError):
        return None


def fetch_token_via_sso_cli(client_id: str) -> "tuple[str, str] | None | str":
    """调用 `sso <client_id> --cookie` 获取平台 ssoid。

    若 `sso` 命令不存在或调用失败，自动降级使用 npx @dp/sso-auth-cli。

    Returns:
        (cookie_name, cookie_value) 成功
        None                        普通失败
        "TIMEOUT"                   CIBA 等待超时
    """
    sso_bin = shutil.which("sso")
    if sso_bin:
        result = _run_sso_command([sso_bin, client_id, "--cookie"], client_id)
        if result is not None:
            return result

    npx_bin = shutil.which("npx")
    if npx_bin:
        return _run_sso_command(
            [npx_bin, "--yes", "--registry=http://r.npm.sankuai.com", "@dp/sso-auth-cli", client_id],
            client_id,
        )

    return None


def _inject_all_via_sso_cli(dry_run: bool = False) -> None:
    """逐平台通过 sso CLI 换票并写入 token.json。"""
    # moa 路径已调用过 _ensure_npx_available，但 sso CLI 降级路径独立进入时也需要修复
    _ensure_npx_available()

    sso_bin = shutil.which("sso")
    npx_bin = shutil.which("npx")

    if not sso_bin and not npx_bin:
        print("[ERROR] 未找到 `sso` CLI 工具，且 npx 也不可用。")
        print()
        print("[AI-HINT] 请立即暂停，执行以下命令安装 sso CLI，安装完成后重新执行本脚本：")
        print("[AI-HINT]   npm install -g @dp/sso-auth-cli --registry http://r.npm.sankuai.com")
        print("[AI-HINT] 安装完成验证：which sso（macOS/Linux）或 Get-Command sso（Windows）")
        print("[AI-HINT] 若已有 npx，也可通过以下方式免安装使用：")
        print("[AI-HINT]   npx --yes --registry=http://r.npm.sankuai.com @dp/sso-auth-cli <client_id>")
        sys.exit(1)

    ok_results: list[tuple[str, str]] = []  # [(ck_name, ck_value), ...]
    errors: list[str] = []
    ciba_timeout_occurred = False
    local_map: dict = {}

    for client_id, expected_ck_name in PLATFORM_COOKIE_MAP.items():
        token = fetch_token_via_sso_cli(client_id)
        if token == "TIMEOUT":
            ciba_timeout_occurred = True
            errors.append(f"[X] {client_id}: CIBA 超时")
            continue
        if not isinstance(token, tuple) or len(token) != 2:
            errors.append(f"[X] {client_id}: sso CLI 调用失败")
            continue

        ck_name, ck_value = token
        if ck_name != expected_ck_name:
            errors.append(f"[X] {client_id}: 返回的 cookie 键与平台不匹配")
            continue
        if not isinstance(ck_value, str) or not ck_value.strip():
            errors.append(f"[X] {client_id}: cookie 值必须为非空字符串")
            continue

        local_map[client_id] = (ck_name, ck_value.strip())
        ok_results.append((ck_name, ck_value.strip()))

    for err in errors:
        print(err)

    if dry_run:
        for ck_name, _ in ok_results:
            print(f"[DRY-RUN] {ck_name}（值已隐藏）")
        if errors:
            print("[ERROR] 换票未完整成功，DRY-RUN 未写入文件。")
            sys.exit(1)
        return

    ok_count = len(ok_results)
    fail_count = len(errors)

    if local_map:
        try:
            _save_local_cookies_json(local_map)
            print(f"ok: {ok_count} 成功 / {fail_count} 失败 -> {_LOCAL_COOKIES_FILE}")
            # 仅说明本地换票结果，不把部分成功或 cookie 写入当作远端登录验证。
            print()
            print("[WARN] 当前为 sso CLI 逐平台换票降级路径（moa 多 audience 换票不可用）。")
            if not errors:
                print("[WARN] 已获取全部平台本地 cookie；远端登录态未验证。")
            print("[WARN] XT 任务管理（xt job *）走 dsx 浏览器 cookie（需 dsx login），与本路径无关。")
            print("[WARN] 本路径每次换票需在大象 App 逐平台确认 CIBA 授权，体验较差；")
            print("[WARN] 恢复 moa 主路径：确认 Node.js/npx 可用后重新执行本脚本或 `mtdata login`。")
        except Exception as exc:
            print(f"[ERROR] 本地 JSON 文件写入失败（{type(exc).__name__}）")
            sys.exit(1)
    else:
        print(f"ok: {ok_count} 成功 / {fail_count} 失败（无数据写入）")

    if ok_count == 0:
        print()
        if ciba_timeout_occurred:
            print("[AI-HINT] 所有平台均未能获取 ssoid，原因：CIBA 授权超时。")
            print("[AI-HINT] 请立即暂停后续操作，询问用户：")
            print("[AI-HINT]   「您是否已在大象 App 或手机浏览器上看到登录授权请求并点击了确认？」")
            print("[AI-HINT] 如果用户尚未操作，请指引其：打开大象 App -> 查看登录授权通知 -> 点击确认。")
            print("[AI-HINT] 用户确认后，重新执行本脚本即可。")
        else:
            print("[AI-HINT] 所有平台均未能获取 ssoid，sso CLI 调用失败。")
            print("[AI-HINT] 请检查 sso CLI 是否已安装：which sso（macOS/Linux）或 Get-Command sso（Windows）")
            print("[AI-HINT] 若未安装，可执行以下命令安装后重新运行本脚本：")
            print("[AI-HINT]   npm install -g @dp/sso-auth-cli --registry http://r.npm.sankuai.com")
            print("[AI-HINT] 或使用 npx 免安装方式（本脚本已自动尝试）：")
            print("[AI-HINT]   npx --yes --registry=http://r.npm.sankuai.com @dp/sso-auth-cli <client_id>")

    if errors:
        print("[ERROR] 换票未完整成功；仅保存成功平台的 cookie。" if local_map else "[ERROR] 换票失败，未写入 cookie。")
        sys.exit(1)


# ── 入口 ──────────────────────────────────────────────────────────────────────


def check_status() -> None:
    """展示本地 JSON 文件当前状态。"""
    try:
        with open(_LOCAL_COOKIES_FILE, encoding="utf-8") as f:
            local_data = json.load(f)
        if not local_data:
            print(f"{_LOCAL_COOKIES_FILE}: 空文件")
        else:
            if not isinstance(local_data, str):
                print(f"{_LOCAL_COOKIES_FILE}: cookie 文件格式无效")
                return
            pairs = [p for p in local_data.split(";") if "=" in p]
            print(f"{_LOCAL_COOKIES_FILE}: {len(pairs)} 条 cookie（值已隐藏）")
            present_keys = {pair.partition("=")[0].strip() for pair in pairs}
            for ck_name in PLATFORM_COOKIE_MAP.values():
                print(f"  {ck_name}: {'存在' if ck_name in present_keys else '缺失'}")
    except FileNotFoundError:
        print(f"{_LOCAL_COOKIES_FILE}: 文件不存在，请先运行本脚本换票")
    except (OSError, json.JSONDecodeError) as exc:
        print(f"{_LOCAL_COOKIES_FILE}: 读取失败（{type(exc).__name__}）")


def inject_all(dry_run: bool = False) -> None:
    """为所有平台换票并写入 token.json。

    优先使用 mtsso-moa-local-exchange（一次换票），失败时降级到 sso CLI 逐平台换票。
    """
    # 优先：mtsso-moa-local-exchange
    if _inject_all_via_moa(dry_run=dry_run):
        return

    # 降级：sso CLI / npx @dp/sso-auth-cli 逐平台换票
    _inject_all_via_sso_cli(dry_run=dry_run)


def main() -> None:
    check_only = "--check" in sys.argv
    dry_run = "--dry-run" in sys.argv

    if check_only:
        check_status()
        return

    inject_all(dry_run=dry_run)


if __name__ == "__main__":
    main()
