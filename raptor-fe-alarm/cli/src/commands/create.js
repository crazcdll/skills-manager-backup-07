/**
 * create 命令 - 创建告警策略
 *
 * 用法示例：
 *   raptor-alarm create --project-id 34338 --type web --alarm js
 *   raptor-alarm create --project-id 39003 --type mp  --alarm api
 *   raptor-alarm create --project-id 34338 --type web --alarm js-named --error-names "消息渲染失败,列表加载异常"
 *   raptor-alarm create --project-id 34338 --type web --alarm custom --metric-key DX_SDK_CONNECTED --metric-type count --operator ">"
 *   raptor-alarm create --project-id 34338 --type web --alarm speed --speed-point first-screen-time
 *   raptor-alarm create --project-id 34338 --type web --alarm api --domains "https://yiyao.meituan.com,https://shangou.meituan.com"
 */

const {
  fetchWebJsHistory, fetchWebJsNamedHistory, fetchMpJsHistory,
  fetchWebApiHistory, fetchWebApiDomains, fetchMpApiHistory,
  fetchCustomHistory, fetchSpeedHistory,
} = require('../lib/history');

const {
  calcJsErrorThreshold, calcApiThreshold, calcCustomThreshold,
  calcSpeedThreshold, DEFAULT_THRESHOLDS, formatThresholdTable,
} = require('../lib/threshold');

const {
  createWebJsStrategies, createMpJsStrategies,
  createWebApiStrategies, createMpApiStrategies,
  createCustomStrategy, createSpeedStrategies,
  listStrategies,
} = require('../lib/strategy');

const SPEED_POINTS = require('../config/speedPoints');

const DEFAULT_TEAM_IDS = [176500];

function parseTeamIds(str) {
  if (!str) return DEFAULT_TEAM_IDS;
  return str.split(',').map(s => parseInt(s.trim(), 10)).filter(n => !isNaN(n));
}

function log(msg) { process.stdout.write(msg + '\n'); }
function err(msg) { process.stderr.write('[ERROR] ' + msg + '\n'); }

/**
 * 重复策略检查
 */
async function checkDuplicate(projectId, scopeType, category, label) {
  try {
    const existing = await listStrategies(projectId, scopeType, category);
    if (existing.length > 0) {
      log(`\n⚠️  发现已有 ${label} 策略（共 ${existing.length} 条）：`);
      existing.forEach(s => log(`   [${s.id}] ${s.title}`));
      log('   如需覆盖请先执行 delete 命令，或使用 --force 跳过此检查。\n');
      return existing;
    }
  } catch (e) {
    // 查询失败不阻断流程
  }
  return [];
}

/**
 * 输出创建结果
 */
function printResults(results) {
  log('\n✅ 创建结果：');
  results.forEach(r => {
    if (r.dryRun) {
      log(`   [DRY-RUN] ${r.name}`);
    } else if (r.code === 10000) {
      log(`   ✓ [${r.strategyId}] ${r.name}`);
    } else {
      log(`   ✗ ${r.name}  code=${r.code}  msg=${r.msg}`);
    }
  });
}

async function run(args) {
  const projectId  = parseInt(args['project-id'] || args.p, 10);
  const type       = (args.type || args.t || '').toLowerCase();   // web | mp
  const alarm      = (args.alarm || args.a || '').toLowerCase();  // js | js-named | api | custom | speed
  const level      = args.level || 'moderate';                    // loose | moderate | strict
  const teamIds    = parseTeamIds(args['team-ids']);
  const splitPeriod = args['split-period'] !== 'false';           // 默认分时段
  const dryRun     = !!args['dry-run'];
  const force      = !!args.force;

  if (!projectId || isNaN(projectId)) {
    err('缺少 --project-id 参数（数字，如 34338）');
    process.exit(1);
  }
  if (!['web', 'mp'].includes(type)) {
    err('--type 必须为 web 或 mp');
    process.exit(1);
  }
  if (!alarm) {
    err('--alarm 必须指定告警类型：js | js-named | api | custom | speed');
    process.exit(1);
  }

  log(`\n📋 配置参数：ProjectID=${projectId}  类型=${type}  告警=${alarm}  档位=${level}  分时段=${splitPeriod}  通知组=${teamIds}`);
  if (dryRun) log('🔍 DRY-RUN 模式：只计算阈值，不实际创建策略\n');

  // ── WEB_JS ──────────────────────────────────────────────────────────────────
  if (type === 'web' && alarm === 'js') {
    if (!force) await checkDuplicate(projectId, 'frontend-project', 'frontend-project-errorlog', 'WEB_JS');

    log('⏳ 拉取 7 天 JS 异常率历史数据...');
    const hist = await fetchWebJsHistory(projectId);

    const thresholds = {};
    const rows = [];
    for (const [key, label] of [['peak','高峰期(09-18)'], ['mid','平峰期(07-09,18-23)'], ['offpeak','低峰期(00-07)']]) {
      const s = hist[key];
      const loose    = s.avg > 0 ? calcJsErrorThreshold(s.avg, 'loose')    : DEFAULT_THRESHOLDS.WEB_JS[key];
      const moderate = s.avg > 0 ? calcJsErrorThreshold(s.avg, 'moderate') : DEFAULT_THRESHOLDS.WEB_JS[key];
      const strict   = s.avg > 0 ? calcJsErrorThreshold(s.avg, 'strict')   : DEFAULT_THRESHOLDS.WEB_JS[key];
      thresholds[key] = level === 'loose' ? loose : level === 'strict' ? strict : moderate;
      rows.push({ label, avg: s.avg.toFixed(4), loose: `>${loose}%`, moderate: `>${moderate}%`, strict: `>${strict}%`, unit: '' });
    }

    log('\n' + formatThresholdTable(rows));
    log(`\n选用档位：${level}  阈值：高峰>${thresholds.peak}%  平峰>${thresholds.mid}%  低峰>${thresholds.offpeak}%`);

    const results = await createWebJsStrategies({ projectId, teamIds, thresholds, splitPeriod, dryRun });
    printResults(results);
  }

  // ── WEB_JS_NAMED ─────────────────────────────────────────────────────────────
  else if (type === 'web' && alarm === 'js-named') {
    const errorNames = (args['error-names'] || '').split(',').map(s => s.trim()).filter(Boolean);
    const errorLevel = args['error-level'] || 'error';
    if (!errorNames.length) {
      err('--error-names 必须指定错误名称（逗号分隔，如 "消息渲染失败,列表加载异常"）');
      process.exit(1);
    }

    log(`⏳ 拉取 7 天 JS 异常率历史数据（过滤：${errorNames.join(',')} / ${errorLevel}）...`);
    const hist = await fetchWebJsNamedHistory(projectId, errorNames, errorLevel);

    const thresholds = {};
    const rows = [];
    for (const [key, label] of [['peak','高峰期(09-18)'], ['mid','平峰期(07-09,18-23)'], ['offpeak','低峰期(00-07)']]) {
      const s = hist[key];
      const moderate = s.avg > 0 ? calcJsErrorThreshold(s.avg, 'moderate') : 0.1;
      thresholds[key] = s.avg > 0 ? calcJsErrorThreshold(s.avg, level) : 0.1;
      rows.push({ label, avg: s.avg.toFixed(4), loose: `>${calcJsErrorThreshold(s.avg||0.025,'loose')}%`, moderate: `>${moderate}%`, strict: `>${calcJsErrorThreshold(s.avg||0.025,'strict')}%`, unit: '' });
    }

    log('\n' + formatThresholdTable(rows));
    const results = await createWebJsStrategies({ projectId, teamIds, thresholds, splitPeriod, secCategories: errorNames, level: errorLevel, dryRun });
    printResults(results);
  }

  // ── MP_JS ────────────────────────────────────────────────────────────────────
  else if (type === 'mp' && alarm === 'js') {
    if (!force) await checkDuplicate(projectId, 'mp-project', 'mp-project-errorlog', 'MP_JS');

    log('⏳ 拉取 7 天小程序 JS 异常率历史数据...');
    const hist = await fetchMpJsHistory(projectId);

    const thresholds = {};
    const rows = [];
    for (const [key, label] of [['peak','高峰期(09-23)'], ['offpeak','低峰期(00-09)']]) {
      const s = hist[key] || hist.all;
      const loose    = s.avg > 0 ? calcJsErrorThreshold(s.avg, 'loose')    : DEFAULT_THRESHOLDS.MP_JS[key];
      const moderate = s.avg > 0 ? calcJsErrorThreshold(s.avg, 'moderate') : DEFAULT_THRESHOLDS.MP_JS[key];
      const strict   = s.avg > 0 ? calcJsErrorThreshold(s.avg, 'strict')   : DEFAULT_THRESHOLDS.MP_JS[key];
      thresholds[key] = level === 'loose' ? loose : level === 'strict' ? strict : moderate;
      rows.push({ label, avg: s.avg.toFixed(4), loose: `>${loose}%`, moderate: `>${moderate}%`, strict: `>${strict}%`, unit: '' });
    }

    log('\n' + formatThresholdTable(rows));
    const results = await createMpJsStrategies({ projectId, teamIds, thresholds, splitPeriod, dryRun });
    printResults(results);
  }

  // ── WEB_API ──────────────────────────────────────────────────────────────────
  else if (type === 'web' && alarm === 'api') {
    const domainsArg = args.domains || '';
    let groups = [];

    if (domainsArg) {
      // 用户直接指定域名
      const domainList = domainsArg.split(',').map(s => s.trim()).filter(Boolean);
      log('⏳ 拉取各域名 7 天 API 成功率历史数据...');
      const { allUrls } = await fetchWebApiDomains(projectId);

      for (const domain of domainList) {
        const urls = allUrls.filter(u => u.value.startsWith(domain)).map(u => u.value).slice(0, 30);
        if (!urls.length) { log(`⚠️  域名 ${domain} 下未找到接口，跳过`); continue; }
        const hist = await fetchWebApiHistory(projectId, urls.join(','));
        const netT = calcApiThreshold(hist.net.avg, hist.net.min, 'network',  level);
        const bizT = calcApiThreshold(hist.biz.avg, hist.biz.min, 'business', level);
        log(`   ${domain}  网络均值=${hist.net.avg.toFixed(2)}%  业务均值=${hist.biz.avg.toFixed(2)}%  → 网络阈值<${netT}%  业务阈值<${bizT}%`);
        groups.push({ name: domain.replace(/https?:\/\//, ''), comparator: 'BEGIN_WITH', matchValues: [domain], netThreshold: String(netT), bizThreshold: String(bizT) });
      }
    } else {
      // 自动查询域名列表
      log('⏳ 查询项目域名列表...');
      const { domains, allUrls } = await fetchWebApiDomains(projectId);
      log(`   发现 ${domains.length} 个域名：${domains.join(', ')}`);
      log('⏳ 拉取各域名 7 天 API 成功率历史数据...');

      for (const domain of domains) {
        const urls = allUrls.filter(u => u.value.startsWith(domain)).map(u => u.value).slice(0, 30);
        if (!urls.length) continue;
        const hist = await fetchWebApiHistory(projectId, urls.join(','));
        const netT = calcApiThreshold(hist.net.avg, hist.net.min, 'network',  level);
        const bizT = calcApiThreshold(hist.biz.avg, hist.biz.min, 'business', level);
        log(`   ${domain}  网络均值=${hist.net.avg.toFixed(2)}%  业务均值=${hist.biz.avg.toFixed(2)}%  → 网络阈值<${netT}%  业务阈值<${bizT}%`);
        groups.push({ name: domain.replace(/https?:\/\//, ''), comparator: 'BEGIN_WITH', matchValues: [domain], netThreshold: String(netT), bizThreshold: String(bizT) });
      }
    }

    if (!groups.length) { err('未找到可配置的域名，退出'); process.exit(1); }
    const results = await createWebApiStrategies({ projectId, teamIds, groups, dryRun });
    printResults(results);
  }

  // ── MP_API ───────────────────────────────────────────────────────────────────
  else if (type === 'mp' && alarm === 'api') {
    if (!force) await checkDuplicate(projectId, 'mp-project', 'mp-project-resource', 'MP_API');

    log('⏳ 拉取 7 天小程序 API 成功率历史数据...');
    const hist = await fetchMpApiHistory(projectId);
    const netT = calcApiThreshold(hist.net.avg, hist.net.min, 'network',  level);
    const bizT = calcApiThreshold(hist.biz.avg, hist.biz.min, 'business', level);
    log(`   网络均值=${hist.net.avg.toFixed(2)}%  业务均值=${hist.biz.avg.toFixed(2)}%`);
    log(`   → 网络阈值<${netT}%  业务阈值<${bizT}%`);

    const results = await createMpApiStrategies({ projectId, teamIds, netThreshold: String(netT), bizThreshold: String(bizT), dryRun });
    printResults(results);
  }

  // ── CUSTOM ───────────────────────────────────────────────────────────────────
  else if (alarm === 'custom') {
    const metricKey  = args['metric-key'];
    const metricType = (args['metric-type'] || 'count').toUpperCase();
    const operator   = args.operator || '>';
    const strategyName = args.name || `IM业务_${metricKey}_${metricType}告警 P1`;
    const minute     = parseInt(args.minute || '5', 10);
    const hit        = parseInt(args.hit || '3', 10);

    if (!metricKey) { err('--metric-key 必须指定指标 Key（如 DX_SDK_CONNECTED）'); process.exit(1); }

    log(`⏳ 拉取 7 天自定义指标 ${metricKey} 历史数据...`);
    const hist = await fetchCustomHistory(projectId, metricKey, metricType);

    if (hist.avg === 0) {
      err('历史数据全为 0，无法自动计算阈值。请通过 --threshold 手动指定。');
      process.exit(1);
    }

    const loose    = calcCustomThreshold(hist.avg, operator, 'loose');
    const moderate = calcCustomThreshold(hist.avg, operator, 'moderate');
    const strict   = calcCustomThreshold(hist.avg, operator, 'strict');
    const threshold = args.threshold || (level === 'loose' ? loose : level === 'strict' ? strict : moderate);

    log(`   7天均值=${hist.avg.toFixed(2)}  最大=${hist.max.toFixed(2)}  最小=${hist.min.toFixed(2)}`);
    log(`   宽松=${operator}${loose}  适中=${operator}${moderate}  严格=${operator}${strict}`);
    log(`   选用：${operator}${threshold}`);

    const results = await createCustomStrategy({
      projectId, teamIds, metricKey, metricType, threshold: String(threshold),
      operator, strategyName, minute, hit, isMP: type === 'mp', dryRun,
    });
    printResults(results);
  }

  // ── WEB_SPEED ────────────────────────────────────────────────────────────────
  else if (type === 'web' && alarm === 'speed') {
    const speedName  = args['speed-point'] || 'first-screen-time';
    const speedPoint = SPEED_POINTS[speedName];
    if (!speedPoint) {
      err(`未知的 speedPoint: ${speedName}。可用值：${Object.keys(SPEED_POINTS).join(', ')}`);
      process.exit(1);
    }

    log(`⏳ 拉取 7 天性能指标 ${speedName} 历史数据...`);
    const hist = await fetchSpeedHistory(projectId, speedPoint, splitPeriod);

    const thresholds = {};
    if (splitPeriod) {
      for (const key of ['peak', 'offpeak']) {
        const s = hist[key];
        thresholds[key] = s.avg > 0 ? calcSpeedThreshold(s.avg, level) : (DEFAULT_THRESHOLDS.WEB_SPEED[speedName] || DEFAULT_THRESHOLDS.WEB_SPEED.default);
        log(`   ${key}: 均值=${s.avg.toFixed(0)}ms  阈值>${thresholds[key]}ms`);
      }
    } else {
      const s = hist.all;
      thresholds.all = s.avg > 0 ? calcSpeedThreshold(s.avg, level) : (DEFAULT_THRESHOLDS.WEB_SPEED[speedName] || DEFAULT_THRESHOLDS.WEB_SPEED.default);
      log(`   全天: 均值=${s.avg.toFixed(0)}ms  阈值>${thresholds.all}ms`);
    }

    const results = await createSpeedStrategies({ projectId, teamIds, speedPoint, thresholds, splitPeriod, metricName: speedName, dryRun });
    printResults(results);
  }

  else {
    err(`不支持的组合：type=${type} alarm=${alarm}`);
    err('支持的组合：web+js, web+js-named, web+api, web+custom, web+speed, mp+js, mp+api, mp+custom');
    process.exit(1);
  }
}

module.exports = { run };
