# Python / Node.js 与 uv 初始化指南

> 仅在 [版本与安装检查](VERSION_CHECK.md) 确认真正缺少 CLI 或其运行环境时使用。已有能运行的 `mtdata` 无需重新初始化。**执行前先读决策树，再执行对应代码块。**

---

## Node.js 检查

执行 `node -v`：

- **版本 >= 18** → 继续
- **未安装或版本 < 18** → 根据当前系统自动安装：

  **macOS / Linux：**
  ```bash
  curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.4/install.sh | bash
  \. "$HOME/.nvm/nvm.sh"
  nvm install 24
  ```

  **Windows：**
  ```powershell
  powershell -c "irm https://community.chocolatey.org/install.ps1|iex"
  choco install nodejs --version="24.14.0"
  ```

- **安装失败** → 停止流程，提示用户访问 https://nodejs.org/en/download 手动安装

---

## AI 执行决策树

```
检测平台
├── macOS / Linux
│   ├── Python 可用（python3 / python）→ 执行下方「环境初始化」代码块
│   └── Python 不可用              → 执行下方「bash 降级」代码块
└── Windows
    ├── Step 1：找 Python
    │   ├── 尝试命令：py > python（python3 在 Windows 通常不存在）
    │   └── PATH 无结果时扫描路径：
    │         C:\Python3*\python.exe
    │         %LOCALAPPDATA%\Programs\Python\Python3*\python.exe
    │         %APPDATA%\Python\Python3*\python.exe
    ├── Python 找到 → 执行下方「环境初始化」代码块
    │   └── 代码块内 sys.executable / SCRIPT 已自动适配，无需修改
    └── Python 未找到 → 执行下方「Windows 自动安装 Python」，完成后重新执行代码块
```

**禁止**：Python 不存在时用浏览器绕路 / 自行编造 SQL / 假装初始化成功后继续执行。

---

## Windows 执行规范（严格遵守）

- 执行 Python 脚本时，直接用 `py script.py` 或 `python script.py`，**禁止**在每次执行前加 `Set-ExecutionPolicy`
- `Set-ExecutionPolicy` 只在安装 uv 时（`irm ... | iex`）才需要，且已内置在初始化代码块中，不要在其他地方重复执行
- 初始化完成后，后续所有 Python 脚本调用统一用 `SCRIPT` 变量（已在初始化代码块中定义），不要重新探测 Python 路径

---

## 环境初始化（所有平台通用）

```python
import os, sys, shutil, subprocess, re
from pathlib import Path
from datetime import datetime, timedelta

WS   = os.environ.get("WS") or os.getcwd()
DATE = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")

def _check_mtdata():
    """发现或安装 mtdata（跨平台）。"""
    import urllib.request, platform, json, time
    _sys = platform.system()
    _is_win = _sys == "Windows"

    # ── 路径 + 版本双缓存：跨进程持久化，避免每次重新探测/安装 ────────────
    # 缓存文件存两类信息：
    #   paths: {uv: "/abs/path/uv", mtdata: "/abs/path/mtdata"}  → 跨进程复用，无需重新探测
    #   ver:   {local: "0.1.40", remote: "0.1.40", ts: 1234567}  → 24h 内跳过联网检查
    _cache_file = Path.home() / ".catpaw" / "mt-data-paths.json"
    _CACHE_TTL  = 86400  # 24 小时（版本检查间隔）

    def _load_cache():
        try:
            return json.loads(_cache_file.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save_cache(data):
        try:
            _cache_file.parent.mkdir(parents=True, exist_ok=True)
            existing = _load_cache()
            existing.update(data)
            _cache_file.write_text(json.dumps(existing, indent=2), encoding="utf-8")
        except Exception:
            pass
    # ─────────────────────────────────────────────────────────────────────

    _cache = _load_cache()
    existing = shutil.which("mtdata")
    if existing:
        print(f"✅ mtdata 已就绪：{existing}")
        return

    # ── Step 1: 找 uv（优先缓存路径，避免每次扫描） ──────────────────────
    uv = ""
    _cached_uv = _cache.get("uv", "")
    if _cached_uv and Path(_cached_uv).is_file():
        uv = _cached_uv  # 缓存命中，直接用
    else:
        # 注入常用 bin 路径到当前进程 PATH
        _extra_bins = [str(Path.home() / ".local" / "bin")]
        if _is_win:
            _appdata = os.environ.get("APPDATA", "")
            if _appdata:
                _extra_bins.append(os.path.join(_appdata, "uv", "bin"))
        for _p in _extra_bins:
            if _p not in os.environ.get("PATH", "") and os.path.isdir(_p):
                os.environ["PATH"] = _p + os.pathsep + os.environ["PATH"]

        uv = shutil.which("uv") or ""
        if not uv:
            _uv_candidates = [
                str(Path.home() / ".local" / "bin" / "uv"),
                str(Path.home() / ".cargo" / "bin" / "uv"),
            ]
            if _is_win:
                _appdata = os.environ.get("APPDATA", "")
                _uv_candidates += [
                    str(Path.home() / ".local" / "bin" / "uv.exe"),
                    os.path.join(_appdata, "uv", "bin", "uv.exe") if _appdata else "",
                ]
            for _c in _uv_candidates:
                if _c and Path(_c).is_file():
                    uv = _c; break

        if uv:
            _save_cache({"uv": uv})  # 找到后立即持久化，下次直接用

    if not uv:
        print("⚠️  uv 未找到，正在自动安装 uv...")
        if _is_win:
            ret = subprocess.run('powershell -ExecutionPolicy ByPass -NoProfile -c "irm https://astral.sh/uv/install.ps1 | iex"', shell=True)
            if ret.returncode != 0:
                subprocess.run([sys.executable, "-m", "pip", "install", "uv", "-q"])
        else:
            ret = subprocess.run("curl -LsSf https://astral.sh/uv/install.sh | sh", shell=True)
            if ret.returncode != 0:
                subprocess.run([sys.executable, "-m", "pip", "install", "uv", "-q"])
        # 安装后重新扫描
        _extra_bins = [str(Path.home() / ".local" / "bin")]
        if _is_win:
            _appdata = os.environ.get("APPDATA", "")
            if _appdata:
                _extra_bins.append(os.path.join(_appdata, "uv", "bin"))
        for _p in _extra_bins:
            if _p not in os.environ.get("PATH", "") and os.path.isdir(_p):
                os.environ["PATH"] = _p + os.pathsep + os.environ["PATH"]
        uv = shutil.which("uv") or ""
        _uv_candidates = [
            str(Path.home() / ".local" / "bin" / "uv"),
            str(Path.home() / ".cargo" / "bin" / "uv"),
        ]
        if _is_win:
            _appdata = os.environ.get("APPDATA", "")
            _uv_candidates += [
                str(Path.home() / ".local" / "bin" / "uv.exe"),
                os.path.join(_appdata, "uv", "bin", "uv.exe") if _appdata else "",
            ]
        for _c in _uv_candidates:
            if _c and Path(_c).is_file():
                uv = _c; break
        if not uv:
            print("❌ uv 安装失败，请手动安装：https://docs.astral.sh/uv/getting-started/installation/"); return
        _save_cache({"uv": uv})

    # ── Step 2: 检查 mt-data-cli 版本（24h 缓存，避免每次联网） ──────────
    _ver_cache = _cache.get("ver", {})
    _ver_ts    = _ver_cache.get("ts", 0)
    _cached_local_ver  = _ver_cache.get("local", "")
    _cached_remote_ver = _ver_cache.get("remote", "")
    _cache_fresh = (time.time() - _ver_ts) < _CACHE_TTL

    # 只有缓存过期、或本地版本未知时，才运行 uv tool list
    if _cache_fresh and _cached_local_ver:
        local_ver  = _cached_local_ver
        remote_ver = _cached_remote_ver
    else:
        r = subprocess.run([uv, "tool", "list"], capture_output=True, text=True)
        # uv tool list 输出格式：`mt-data-cli v0.1.40` 或 `mt-data-cli 0.1.40`
        m = re.search(r"mt-data-cli\s+v?(\d+\.\d+\.\d+)", r.stdout + r.stderr)
        local_ver = m.group(1) if m else ""
        try:
            with urllib.request.urlopen("https://pypi.sankuai.com/simple/mt-data-cli/", timeout=5) as resp:
                html = resp.read().decode("utf-8", errors="replace")
            versions = re.findall(r"mt-data-cli-(\d+\.\d+\.\d+)", html)
            remote_ver = sorted(versions, key=lambda v: [int(x) for x in v.split(".")])[-1] if versions else ""
        except Exception:
            remote_ver = ""
        _save_cache({"ver": {"local": local_ver, "remote": remote_ver, "ts": time.time()}})

    if not local_ver:
        subprocess.run([uv, "tool", "install", "--index-url", "https://pypi.sankuai.com/simple/", "mt-data-cli"])
        r2 = subprocess.run([uv, "tool", "list"], capture_output=True, text=True)
        m2 = re.search(r"mt-data-cli\s+v?(\d+\.\d+\.\d+)", r2.stdout + r2.stderr)
        local_ver = m2.group(1) if m2 else remote_ver
        _save_cache({"ver": {"local": local_ver, "remote": remote_ver, "ts": time.time()}})

    # ── Step 3: 找 mtdata（优先缓存路径） ────────────────────────────────
    mtdata = ""
    _cached_mtdata = _cache.get("mtdata", "")
    if _cached_mtdata and Path(_cached_mtdata).is_file():
        mtdata = _cached_mtdata
    else:
        mtdata = shutil.which("mtdata") or ""
        if not mtdata:
            _mtdata_candidates = [
                str(Path.home() / ".local" / "bin" / "mtdata"),
                str(Path.home() / ".local" / "bin" / "mtdata.exe"),
            ]
            if _is_win:
                _appdata = os.environ.get("APPDATA", "")
                if _appdata:
                    _py_base = os.path.join(_appdata, "Python")
                    if os.path.isdir(_py_base):
                        for _pyver in sorted(os.listdir(_py_base), reverse=True):
                            _mtdata_candidates.append(os.path.join(_py_base, _pyver, "Scripts", "mtdata.exe"))
            for _c in _mtdata_candidates:
                if _c and Path(_c).is_file():
                    mtdata = _c; break
        if mtdata:
            _d = str(Path(mtdata).parent)
            if _d not in os.environ.get("PATH", ""):
                os.environ["PATH"] = _d + os.pathsep + os.environ["PATH"]
            _save_cache({"mtdata": mtdata})  # 持久化，下次直接用

    print(f"✅ mtdata 已就绪：{mtdata}" if mtdata else "⚠️  mtdata 安装完成但命令仍不可用，请重启终端后重试。")

_check_mtdata()
```

---

## macOS/Linux 降级（Python 不可用时）

> ⚠️ 此代码块使用了 bash/zsh 数组语法（`SCRIPT=(...)`），必须在 **bash 或 zsh** 中执行，不兼容 sh/dash。macOS 默认 zsh，Ubuntu/Debian 默认 bash，均可直接使用。

```bash
WS="$(pwd)"
DATE=$(date -v-1d +%Y%m%d 2>/dev/null || date -d "yesterday" +%Y%m%d)
[ -n "$ZSH_VERSION" ] && unsetopt BG_NICE 2>/dev/null || true
```

---

## Windows 自动安装 Python（Python 未找到时执行）

### 方案一：优先 winget（Windows 10 1809+ 内置，静默安装无弹窗）

```powershell
winget install Python.Python.3.12 -e --silent --accept-package-agreements --accept-source-agreements
$env:PATH = [System.Environment]::GetEnvironmentVariable("PATH","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("PATH","User")
py --version  # 验证安装成功
```

### 方案二：winget 不可用时降级（动态获取官网最新版本）

```powershell
$html = (Invoke-WebRequest "https://www.python.org/downloads/" -UseBasicParsing).Content
$ver  = ([regex]'python-(\d+\.\d+\.\d+)-amd64\.exe').Match($html).Groups[1].Value
if (-not $ver) { $ver = "3.12.9" }  # 兜底版本
Invoke-WebRequest "https://www.python.org/ftp/python/$ver/python-$ver-amd64.exe" -OutFile "$env:TEMP\py.exe"
Start-Process "$env:TEMP\py.exe" -ArgumentList "/quiet InstallAllUsers=0 PrependPath=1 Include_test=0" -Wait
$env:PATH = [System.Environment]::GetEnvironmentVariable("PATH","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("PATH","User")
py --version  # 验证安装成功
```

> 安装完成后立即重新执行「Python 初始化」代码块，无需用户重启终端。
