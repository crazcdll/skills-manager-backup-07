/**
 * list 命令 - 查询已有告警策略
 *
 * 用法：
 *   raptor-alarm list --project-id 34338 --type web --alarm js
 *   raptor-alarm list --project-id 34338 --type web  （列出所有类型）
 */

const { listStrategies } = require('../lib/strategy');

const SCOPE_MAP = {
  web: 'frontend-project',
  mp:  'mp-project',
};

const CATEGORY_MAP = {
  js:     { web: 'frontend-project-errorlog', mp: 'mp-project-errorlog' },
  api:    { web: 'frontend-project-resource', mp: 'mp-project-resource' },
  custom: { web: 'frontend-project-metric',   mp: 'mp-project-metric' },
  speed:  { web: 'frontend-project-speed',    mp: null },
};

function log(msg) { process.stdout.write(msg + '\n'); }
function err(msg) { process.stderr.write('[ERROR] ' + msg + '\n'); }

async function run(args) {
  const projectId = parseInt(args['project-id'] || args.p, 10);
  const type      = (args.type || args.t || '').toLowerCase();
  const alarm     = (args.alarm || args.a || '').toLowerCase();

  if (!projectId || isNaN(projectId)) { err('缺少 --project-id'); process.exit(1); }
  if (!['web', 'mp'].includes(type))  { err('--type 必须为 web 或 mp'); process.exit(1); }

  const scopeType = SCOPE_MAP[type];
  const alarmTypes = alarm ? [alarm] : Object.keys(CATEGORY_MAP);

  log(`\n📋 ProjectID=${projectId}  类型=${type}\n`);

  for (const a of alarmTypes) {
    const category = CATEGORY_MAP[a]?.[type];
    if (!category) continue;

    const strategies = await listStrategies(projectId, scopeType, category);
    if (strategies.length === 0) {
      log(`[${a.toUpperCase()}] 暂无策略`);
    } else {
      log(`[${a.toUpperCase()}] ${strategies.length} 条策略：`);
      strategies.forEach(s => log(`  [${s.id}] ${s.title}`));
    }
  }
}

module.exports = { run };
