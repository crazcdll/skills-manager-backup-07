#!/usr/bin/env node
/**
 * raptor-alarm CLI 入口
 *
 * 命令：
 *   create   创建告警策略
 *   list     查询已有策略
 *   delete   删除策略
 *   help     显示帮助
 */

const HELP = `
raptor-alarm - Raptor 前端告警配置 CLI

用法：
  raptor-alarm <command> [options]

命令：
  create    创建告警策略（自动拉取历史数据、计算阈值、批量创建）
  list      查询工程已有告警策略
  delete    删除告警策略

通用选项：
  --project-id, -p   Raptor ProjectID（必填，如 34338）
  --type, -t         工程类型：web | mp（必填）
  --alarm, -a        告警类型：js | js-named | api | custom | speed

create 专用选项：
  --level            阈值档位：loose | moderate（默认）| strict
  --team-ids         通知组 ID，逗号分隔（默认 176500）
  --split-period     是否分时段：true（默认）| false
  --dry-run          只计算阈值，不实际创建
  --force            跳过重复策略检查

  JS 异常率（--alarm js-named）：
    --error-names    错误名称，逗号分隔（如 "消息渲染失败,列表加载异常"）
    --error-level    异常等级：error（默认）| info | warn

  API 成功率（--alarm api，web 工程）：
    --domains        指定域名，逗号分隔（不填则自动查询所有域名）

  自定义指标（--alarm custom）：
    --metric-key     指标 Key（如 DX_SDK_CONNECTED，必填）
    --metric-type    监控类型：count（默认）| avg
    --operator       阈值方向：>（默认）| <
    --threshold      手动指定阈值（历史数据为 0 时必填）
    --name           策略名称（不填则自动生成）
    --minute         检测窗口分钟数（默认 5）
    --hit            触发次数（默认 3）

  性能指标（--alarm speed，web 工程）：
    --speed-point    指标名（默认 first-screen-time）
                     可选：first-screen-time | FCP | first-contentful-paint |
                           first-paint | domComplete | routeFST | TitansPageLoad 等

delete 专用选项：
  --strategy-id, --id   策略 ID，逗号分隔支持批量（如 7309548,7309549）

认证：
  export RAPTOR_COOKIE="your_cookie_here"
  或确保浏览器已登录 raptor.mws.sankuai.com 且 mtcurl 可用

示例：
  # Web 工程 JS 异常率（分时段，适中档）
  raptor-alarm create -p 34338 -t web -a js

  # 小程序 API 成功率（严格档）
  raptor-alarm create -p 39003 -t mp -a api --level strict

  # Web 工程按错误名称过滤的 JS 告警
  raptor-alarm create -p 34338 -t web -a js-named --error-names "消息渲染失败"

  # 自定义指标告警（COUNT 超过触发）
  raptor-alarm create -p 34338 -t web -a custom --metric-key DX_SDK_CONNECTED --metric-type count --operator ">"

  # 首屏时间告警（全天统一）
  raptor-alarm create -p 34338 -t web -a speed --speed-point first-screen-time --split-period false

  # 查询已有策略
  raptor-alarm list -p 34338 -t web

  # 删除策略
  raptor-alarm delete --strategy-id 7309548,7309549

  # DRY-RUN（只看阈值，不创建）
  raptor-alarm create -p 34338 -t web -a js --dry-run
`;

/**
 * 简单参数解析（不依赖第三方库）
 * 支持 --key value, --key=value, -k value, --flag（布尔）
 */
function parseArgs(argv) {
  const args = {};
  let i = 0;
  while (i < argv.length) {
    const arg = argv[i];
    if (arg.startsWith('--')) {
      const key = arg.slice(2);
      if (key.includes('=')) {
        const [k, v] = key.split('=');
        args[k] = v;
      } else if (i + 1 < argv.length && !argv[i + 1].startsWith('-')) {
        args[key] = argv[i + 1];
        i++;
      } else {
        args[key] = true;
      }
    } else if (arg.startsWith('-') && arg.length === 2) {
      const key = arg.slice(1);
      if (i + 1 < argv.length && !argv[i + 1].startsWith('-')) {
        args[key] = argv[i + 1];
        i++;
      } else {
        args[key] = true;
      }
    }
    i++;
  }
  return args;
}

async function main() {
  const [,, command, ...rest] = process.argv;

  if (!command || command === 'help' || command === '--help' || command === '-h') {
    process.stdout.write(HELP + '\n');
    process.exit(0);
  }

  const args = parseArgs(rest);

  try {
    switch (command) {
      case 'create':
        await require('./commands/create').run(args);
        break;
      case 'list':
        await require('./commands/list').run(args);
        break;
      case 'delete':
        await require('./commands/delete').run(args);
        break;
      default:
        process.stderr.write(`未知命令：${command}\n运行 raptor-alarm help 查看帮助\n`);
        process.exit(1);
    }
  } catch (e) {
    process.stderr.write(`[ERROR] ${e.message}\n`);
    if (process.env.DEBUG) process.stderr.write(e.stack + '\n');
    process.exit(1);
  }
}

main();
