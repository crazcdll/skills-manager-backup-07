/**
 * 阈值计算模块
 * 对应 SKILL.md 表 4
 */

const LEVELS = ['loose', 'moderate', 'strict'];
const LEVEL_LABELS = { loose: '宽松', moderate: '适中', strict: '严格' };

/**
 * JS 异常率阈值（越低越好，超过触发 >）
 * 宽松 ×4 / 适中 ×3 / 严格 ×2
 */
function calcJsErrorThreshold(avg, level = 'moderate') {
  const multipliers = { loose: 4.0, moderate: 3.0, strict: 2.0 };
  return +(avg * multipliers[level]).toFixed(4);
}

/**
 * API 成功率阈值（越高越好，低于触发 <）
 * 方案 C：均值系数法 + 历史最低值，取更宽松者，硬底线兜底
 */
function calcApiThreshold(avg, min7d, type = 'network', level = 'moderate') {
  const failSpace = 100 - avg;

  // 均值系数法
  const netCoeff  = { loose: 3.0, moderate: 2.0, strict: 1.5 };
  const bizCoeff  = { loose: 4.0, moderate: 3.0, strict: 2.0 };
  const coeff = type === 'network' ? netCoeff[level] : bizCoeff[level];
  const byAvg = avg - failSpace * coeff;

  // 历史最低值法
  const byMin = min7d - 0.1;

  // 取更宽松（更低）的那个
  const raw = Math.min(byAvg, byMin);

  // 硬底线兜底
  const floor = type === 'network' ? 95.0 : 90.0;
  return +Math.max(raw, floor).toFixed(2);
}

/**
 * 自定义指标阈值
 * 方向 > ：宽松 ×4 / 适中 ×3 / 严格 ×2
 * 方向 < ：宽松 ×0.5 / 适中 ×0.7 / 严格 ×0.8
 */
function calcCustomThreshold(avg, operator = '>', level = 'moderate') {
  if (operator === '>') {
    const m = { loose: 4.0, moderate: 3.0, strict: 2.0 };
    return +(avg * m[level]).toFixed(2);
  } else {
    const m = { loose: 0.5, moderate: 0.7, strict: 0.8 };
    return +(avg * m[level]).toFixed(2);
  }
}

/**
 * 性能指标阈值（耗时越低越好，超过触发 >）
 * 宽松 ×1.5 / 适中 ×1.2 / 严格 ×1.1
 */
function calcSpeedThreshold(avg, level = 'moderate') {
  const m = { loose: 1.5, moderate: 1.2, strict: 1.1 };
  return Math.round(avg * m[level]);
}

/**
 * 默认阈值（历史数据全为 0 时使用）
 */
const DEFAULT_THRESHOLDS = {
  WEB_JS: { peak: 1, mid: 2, offpeak: 3 },       // %
  MP_JS:  { peak: 1, offpeak: 3 },                // %
  WEB_SPEED: {
    'first-screen-time': 5000,
    'FCP': 3000,
    'first-contentful-paint': 3000,
    'first-paint': 2000,
    default: 3000,
  },
};

/**
 * 展示阈值表格（供 --dry-run 或交互确认使用）
 */
function formatThresholdTable(rows) {
  // rows: [{label, avg, loose, moderate, strict, unit}]
  const header = ['时段/指标', '7天均值', '宽松', '适中（推荐）', '严格'];
  const widths = header.map(h => h.length * 2);

  rows.forEach(r => {
    const cols = [r.label, `${r.avg}${r.unit||''}`, `${r.loose}${r.unit||''}`, `${r.moderate}${r.unit||''}`, `${r.strict}${r.unit||''}`];
    cols.forEach((c, i) => { widths[i] = Math.max(widths[i], c.length + 2); });
  });

  const line = widths.map(w => '-'.repeat(w)).join('-+-');
  const fmt = (cols) => cols.map((c, i) => c.padEnd(widths[i])).join(' | ');

  const lines = [
    line,
    fmt(header),
    line,
    ...rows.map(r => fmt([
      r.label,
      `${r.avg}${r.unit||''}`,
      `${r.loose}${r.unit||''}`,
      `${r.moderate}${r.unit||''}`,
      `${r.strict}${r.unit||''}`,
    ])),
    line,
  ];
  return lines.join('\n');
}

module.exports = {
  LEVELS,
  LEVEL_LABELS,
  calcJsErrorThreshold,
  calcApiThreshold,
  calcCustomThreshold,
  calcSpeedThreshold,
  DEFAULT_THRESHOLDS,
  formatThresholdTable,
};
