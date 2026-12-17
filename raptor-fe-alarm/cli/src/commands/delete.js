/**
 * delete 命令 - 删除告警策略
 *
 * 用法：
 *   raptor-alarm delete --strategy-id 7309548
 *   raptor-alarm delete --strategy-id 7309548,7309549   （批量）
 */

const { deleteStrategy } = require('../lib/strategy');

function log(msg) { process.stdout.write(msg + '\n'); }
function err(msg) { process.stderr.write('[ERROR] ' + msg + '\n'); }

async function run(args) {
  const idsArg = args['strategy-id'] || args.id || '';
  if (!idsArg) { err('缺少 --strategy-id（支持逗号分隔批量删除）'); process.exit(1); }

  const ids = String(idsArg).split(',').map(s => s.trim()).filter(Boolean);
  log(`\n🗑️  准备删除 ${ids.length} 条策略：${ids.join(', ')}\n`);

  const results = await Promise.all(ids.map(id => deleteStrategy(id)));
  results.forEach(r => {
    if (r.code === 10000) {
      log(`  ✓ [${r.strategyId}] 删除成功`);
    } else {
      log(`  ✗ [${r.strategyId}] 删除失败  code=${r.code}  msg=${r.msg}`);
    }
  });
}

module.exports = { run };
