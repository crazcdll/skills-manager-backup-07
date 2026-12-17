# raptor-alarm CLI

Raptor 前端告警配置命令行工具。**零依赖**，纯 Node.js 内置模块实现。

自动完成：拉取 7 天历史数据 → 计算合理阈值 → 批量创建告警策略，无需手动操作 Raptor UI。

## 安装

```bash
# 全局安装（推荐）
npm install -g .

# 或直接运行
node src/index.js <command>
```

## 认证

CLI 通过 Cookie 调用 Raptor API，支持两种方式：

```bash
# 方式 1：环境变量（推荐，适合自动化）
export RAPTOR_COOKIE="your_cookie_here"

# 方式 2：依赖 mtcurl（需已登录浏览器）
# 确保 mtcurl 可用且浏览器已登录 raptor.mws.sankuai.com
```

获取 Cookie：浏览器登录 raptor.mws.sankuai.com → F12 → Network → 任意请求 → 复制 Request Headers 中的 Cookie 值。

## 命令速查

### create - 创建告警策略

```bash
# Web 工程 JS 异常率（分时段，适中档）
raptor-alarm create -p 34338 -t web -a js

# Web 工程 JS 异常率（严格档，全天统一）
raptor-alarm create -p 34338 -t web -a js --level strict --split-period false

# Web 工程按错误名称过滤的 JS 告警
raptor-alarm create -p 34338 -t web -a js-named --error-names "消息渲染失败,列表加载异常"

# Web 工程 API 成功率（自动查询所有域名）
raptor-alarm create -p 34338 -t web -a api

# Web 工程 API 成功率（指定域名）
raptor-alarm create -p 34338 -t web -a api --domains "https://yiyao.meituan.com,https://shangou.meituan.com"

# Web 工程自定义指标（COUNT 超过触发）
raptor-alarm create -p 34338 -t web -a custom --metric-key DX_SDK_CONNECTED --metric-type count --operator ">"

# Web 工程首屏时间告警
raptor-alarm create -p 34338 -t web -a speed --speed-point first-screen-time

# 小程序 JS 异常率
raptor-alarm create -p 39003 -t mp -a js

# 小程序 API 成功率（全量）
raptor-alarm create -p 39003 -t mp -a api

# DRY-RUN：只计算阈值，不实际创建
raptor-alarm create -p 34338 -t web -a js --dry-run
```

### list - 查询已有策略

```bash
# 查询所有类型
raptor-alarm list -p 34338 -t web

# 查询指定类型
raptor-alarm list -p 34338 -t web -a js
```

### delete - 删除策略

```bash
# 删除单条
raptor-alarm delete --strategy-id 7309548

# 批量删除
raptor-alarm delete --strategy-id 7309548,7309549,7309550
```

## 参数说明

| 参数 | 简写 | 说明 | 默认值 |
|------|------|------|--------|
| `--project-id` | `-p` | Raptor ProjectID（必填） | — |
| `--type` | `-t` | 工程类型：`web` \| `mp` | — |
| `--alarm` | `-a` | 告警类型：`js` \| `js-named` \| `api` \| `custom` \| `speed` | — |
| `--level` | | 阈值档位：`loose` \| `moderate` \| `strict` | `moderate` |
| `--team-ids` | | 通知组 ID，逗号分隔 | `176500` |
| `--split-period` | | 是否分时段 | `true` |
| `--dry-run` | | 只计算阈值，不创建 | `false` |
| `--force` | | 跳过重复策略检查 | `false` |

## 支持的告警类型

| 分支 | 工程类型 | 告警类型 | 命令示例 |
|------|---------|---------|---------|
| WEB_JS | web | JS 异常率（全量） | `-t web -a js` |
| WEB_JS_NAMED | web | JS 异常率（按错误名称） | `-t web -a js-named` |
| MP_JS | mp | JS 异常率 | `-t mp -a js` |
| WEB_API | web | API 成功率 | `-t web -a api` |
| MP_API | mp | API 成功率 | `-t mp -a api` |
| WEB_CUSTOM | web | 自定义指标 | `-t web -a custom` |
| MP_CUSTOM | mp | 自定义指标 | `-t mp -a custom` |
| WEB_SPEED | web | 性能指标 | `-t web -a speed` |

## 常见工程 ID

| ProjectID | 工程名 | 类型 |
|-----------|--------|------|
| 34338 | IM 工作台 | web |
| 39003 | 外卖IM会话页 | mp |
| 31703 | 服务零售会话页 | mp |
| 36331 | 会话列表页（外闪医） | mp |
| 38793 | 闪购 IM 会话页 | mp |

## 调试

```bash
# 开启详细错误堆栈
DEBUG=1 raptor-alarm create -p 34338 -t web -a js
```
