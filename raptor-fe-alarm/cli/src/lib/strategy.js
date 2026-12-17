/**
 * 策略创建/查询/删除模块
 * 对应 SKILL.md 各分支的「创建策略」章节
 */

const { api } = require('./http');

const EDIT_URL = '/raptor/alarmMeta/editStrategy';
const LIST_URL = '/raptor/alarmMeta/strategyList';

// ─── 公共时段定义 ────────────────────────────────────────────────────────────

function makeTimeRange(startTime, endTime) {
  return {
    startTime, endTime,
    days: [1,2,3,4,5,6,7,8],
    daysExclude: null, monthDays: null, monthDaysExclude: null,
    yearDays: null, yearDaysExclude: null, festival: null, festivalExclude: null,
  };
}

const TR = {
  ALL:          [makeTimeRange('00:00', '23:59')],
  PEAK_WEB_JS:  [makeTimeRange('09:00', '18:00')],
  MID_WEB_JS:   [makeTimeRange('07:00', '09:00'), makeTimeRange('18:00', '23:00')],
  OFF_WEB_JS:   [makeTimeRange('00:00', '07:00')],
  PEAK_MP_JS:   [makeTimeRange('09:00', '23:00')],
  OFF_MP_JS:    [makeTimeRange('00:00', '09:00')],
  PEAK_SPEED:   [makeTimeRange('09:00', '23:00')],
  OFF_SPEED:    [makeTimeRange('00:00', '09:00')],
};

// ─── 公共请求体构建 ──────────────────────────────────────────────────────────

function baseBody(projectId, scopeType, category, strategyName, teamIds, alarmType = 1) {
  return {
    strategyId: 0,
    alarmType,
    scope: projectId,           // 新建时为数字
    scopeType,
    category,
    authSubCategory: null,
    source: null,
    status: 1,
    triggerType: 1,
    attributeInfo: { strategyName, level: 1, degradeLink: '', note: '', tags: null },
    contactInfo: {
      maxTimes: -1,
      teamIds,
      channel: 2,
      time: { start: '00:00', end: '23:59' },
      acTeamIds: [],
    },
    coverage: { id: -3, name: '全部服务', category: null, scope: null, scopeType: null },
    sameGroupBy: true,
    anomalyConditions: null,
    alertReductionInfo: null,
    countryZone: { region: 'CN', zone: 8, cityId: 1, regionName: '中国大陆/北京' },
  };
}

function makeCondition(threshold, operator, minute = 5, hit = 3) {
  return {
    subConditions: [{ minute, type: 'Absolute', text: String(threshold), hit, operator }],
    patternId: 0, sensitivity: null, baseline: null, window: null,
  };
}

function makeRule(timeRanges, attributes, threshold, operator, minute = 5, hit = 3) {
  return {
    configs: [{ timeRanges, conditions: [makeCondition(threshold, operator, minute, hit)] }],
    groupBys: [], aggregates: null,
    attributes,
    nodata: { valid: false, nullNeedAlarm: true, value: 0 },
    independentConfigs: [],
  };
}

// ─── WEB_JS / WEB_JS_NAMED ──────────────────────────────────────────────────

function webJsAttributes(metricType, secCategories = null, level = 'error') {
  const attrs = {
    tag:      { name: 'tag',      comparator: 'ALL', values: ['-1'],      excepts: ['4','5'] },
    category: { name: 'category', comparator: null,  values: ['jsError'], excepts: [] },
    level:    { name: 'level',    comparator: null,  values: [level],     excepts: [] },
    'raptor-metric-type': { name: 'raptor-metric-type', comparator: null, values: [metricType], excepts: [] },
  };
  if (secCategories) {
    attrs.secCategory = { name: 'secCategory', comparator: 'CUSTOM', values: secCategories, excepts: [] };
  }
  return attrs;
}

/**
 * 创建 WEB_JS 或 WEB_JS_NAMED 策略
 * @param {object} opts
 * @param {number} opts.projectId
 * @param {number[]} opts.teamIds
 * @param {object} opts.thresholds - { peak, mid, offpeak } 或 { all }
 * @param {boolean} opts.splitPeriod - 是否分时段
 * @param {string[]|null} opts.secCategories - 按错误名称过滤时传入
 * @param {string} opts.level - 异常等级
 * @param {boolean} opts.dryRun
 */
async function createWebJsStrategies(opts) {
  const {
    projectId, teamIds, thresholds, splitPeriod = true,
    secCategories = null, level = 'error', dryRun = false,
  } = opts;

  const namePrefix = secCategories
    ? `JS Error[${secCategories.join(',')}][${level}]异常率告警`
    : 'JS Error异常率告警';

  const periods = splitPeriod
    ? [
        { name: `${namePrefix}-高峰期(09:00-18:00) Critical`, tr: TR.PEAK_WEB_JS, key: 'peak' },
        { name: `${namePrefix}-平峰期(07:00-09:00,18:00-23:00) Critical`, tr: TR.MID_WEB_JS, key: 'mid' },
        { name: `${namePrefix}-低峰期(00:00-07:00) Critical`, tr: TR.OFF_WEB_JS, key: 'offpeak' },
      ]
    : [{ name: namePrefix + ' Critical', tr: TR.ALL, key: 'all' }];

  const bodies = periods.map(p => {
    const threshold = thresholds[p.key] ?? thresholds.all ?? thresholds.peak;
    const body = baseBody(projectId, 'frontend-project', 'frontend-project-errorlog', p.name, teamIds);
    body.rules = [
      makeRule(p.tr, webJsAttributes('errorRate',    secCategories, level), threshold, '>'),
      makeRule(p.tr, webJsAttributes('distinctUser', secCategories, level), 10,        '>'),
    ];
    return { name: p.name, body };
  });

  if (dryRun) return bodies.map(b => ({ name: b.name, dryRun: true, body: b.body }));

  return Promise.all(bodies.map(b =>
    api.post(EDIT_URL, b.body)
      .then(d => ({ name: b.name, code: d.code, strategyId: d.result, msg: d.message }))
  ));
}

// ─── MP_JS ──────────────────────────────────────────────────────────────────

function mpJsAttributes(metricType) {
  return {
    tag:   { name: 'tag',   comparator: 'ALL', values: ['-1'],      excepts: ['4','5'] },
    type:  { name: 'type',  comparator: null,  values: ['jsError'], excepts: [] },
    level: { name: 'level', comparator: null,  values: ['error'],   excepts: [] },
    'raptor-metric-type': { name: 'raptor-metric-type', comparator: null, values: [metricType], excepts: [] },
  };
}

async function createMpJsStrategies(opts) {
  const { projectId, teamIds, thresholds, splitPeriod = true, dryRun = false } = opts;

  const periods = splitPeriod
    ? [
        { name: 'JS Error异常率告警-高峰期(09:00-23:00) Critical', tr: TR.PEAK_MP_JS, key: 'peak' },
        { name: 'JS Error异常率告警-低峰期(00:00-09:00) Critical', tr: TR.OFF_MP_JS,  key: 'offpeak' },
      ]
    : [{ name: 'JS Error异常率告警 Critical', tr: TR.ALL, key: 'all' }];

  const bodies = periods.map(p => {
    const threshold = thresholds[p.key] ?? thresholds.all;
    const body = baseBody(projectId, 'mp-project', 'mp-project-errorlog', p.name, teamIds);
    body.rules = [
      makeRule(p.tr, mpJsAttributes('errorRate'),    threshold, '>'),
      makeRule(p.tr, mpJsAttributes('distinctUser'), 10,        '>'),
    ];
    return { name: p.name, body };
  });

  if (dryRun) return bodies.map(b => ({ name: b.name, dryRun: true }));
  return Promise.all(bodies.map(b =>
    api.post(EDIT_URL, b.body)
      .then(d => ({ name: b.name, code: d.code, strategyId: d.result, msg: d.message }))
  ));
}

// ─── WEB_API ─────────────────────────────────────────────────────────────────

async function createWebApiStrategies(opts) {
  const {
    projectId, teamIds, groups, dryRun = false,
    // groups: [{ name, comparator, matchValues, netThreshold, bizThreshold }]
  } = opts;

  const strategies = [];
  for (const g of groups) {
    strategies.push(
      { label: `IM业务_${g.name}_API_网络成功率告警 P1`, metricType: 'networkSuccess',  threshold: g.netThreshold, comparator: g.comparator, matchValues: g.matchValues },
      { label: `IM业务_${g.name}_API_业务成功率告警 P1`, metricType: 'businessSuccess', threshold: g.bizThreshold, comparator: g.comparator, matchValues: g.matchValues },
    );
  }

  const bodies = strategies.map(s => {
    const body = baseBody(projectId, 'frontend-project', 'frontend-project-resource', s.label, teamIds);
    body.rules = [{
      configs: [{ timeRanges: TR.ALL, conditions: [makeCondition(s.threshold, '<', 5, 4)] }],
      groupBys: [], aggregates: null,
      attributes: {
        resourceUrl:          { name: 'resourceUrl',          comparator: s.comparator, values: s.matchValues, excepts: [] },
        'raptor-metric-type': { name: 'raptor-metric-type',   comparator: null,         values: [s.metricType], excepts: [] },
      },
      nodata: { valid: false, nullNeedAlarm: true, value: 0 },
      independentConfigs: [],
    }];
    return { name: s.label, body };
  });

  if (dryRun) return bodies.map(b => ({ name: b.name, dryRun: true }));
  return Promise.all(bodies.map(b =>
    api.post(EDIT_URL, b.body)
      .then(d => ({ name: b.name, code: d.code, strategyId: d.result, msg: d.message }))
  ));
}

// ─── MP_API ──────────────────────────────────────────────────────────────────

async function createMpApiStrategies(opts) {
  const { projectId, teamIds, netThreshold, bizThreshold, resourceIds = null, dryRun = false } = opts;

  const strategies = [
    { name: 'IM业务_小程序_API_网络成功率告警 P1', metricType: 'networkSuccess',  threshold: netThreshold },
    { name: 'IM业务_小程序_API_业务成功率告警 P1', metricType: 'businessSuccess', threshold: bizThreshold },
  ];

  const bodies = strategies.map(s => {
    const body = baseBody(projectId, 'mp-project', 'mp-project-resource', s.name, teamIds);
    const attributes = { 'raptor-metric-type': { name: 'raptor-metric-type', comparator: null, values: [s.metricType], excepts: [] } };
    if (resourceIds) {
      attributes.resourceUrl = { name: 'resourceUrl', comparator: 'EQUALS', values: resourceIds, excepts: [] };
      body.alertReductionInfo = { aggregateEndpoint: false };
    }
    body.rules = [{
      configs: [{ timeRanges: TR.ALL, conditions: [makeCondition(s.threshold, '<', 5, 4)] }],
      groupBys: [], aggregates: null,
      attributes,
      nodata: { valid: false, nullNeedAlarm: true, value: 0 },
      independentConfigs: [],
    }];
    return { name: s.name, body };
  });

  if (dryRun) return bodies.map(b => ({ name: b.name, dryRun: true }));
  return Promise.all(bodies.map(b =>
    api.post(EDIT_URL, b.body)
      .then(d => ({ name: b.name, code: d.code, strategyId: d.result, msg: d.message }))
  ));
}

// ─── WEB_CUSTOM / MP_CUSTOM ──────────────────────────────────────────────────

async function createCustomStrategy(opts) {
  const {
    projectId, teamIds, metricKey, metricType, threshold, operator,
    strategyName, minute = 5, hit = 3, isMP = false, dryRun = false,
  } = opts;

  const scopeType = isMP ? 'mp-project' : 'frontend-project';
  const category  = isMP ? 'mp-project-metric' : 'frontend-project-metric';
  const body = baseBody(projectId, scopeType, category, strategyName, teamIds, 1000);
  body.rules = [{
    configs: [{ timeRanges: TR.ALL, conditions: [makeCondition(threshold, operator, minute, hit)] }],
    groupBys: [], aggregates: null,
    attributes: {
      'raptor-metric':      { name: 'raptor-metric',      values: [metricKey],              excepts: [] },
      'raptor-metric-type': { name: 'raptor-metric-type', values: [metricType.toLowerCase()], excepts: [] },
    },
    nodata: { valid: false, nullNeedAlarm: true, value: 0 },
    independentConfigs: [],
  }];

  if (dryRun) return [{ name: strategyName, dryRun: true }];
  const d = await api.post(EDIT_URL, body);
  return [{ name: strategyName, code: d.code, strategyId: d.result, msg: d.message }];
}

// ─── WEB_SPEED ───────────────────────────────────────────────────────────────

async function createSpeedStrategies(opts) {
  const { projectId, teamIds, speedPoint, thresholds, splitPeriod = true, metricName, dryRun = false } = opts;

  const periods = splitPeriod
    ? [
        { name: `IM业务_${metricName}告警-高峰期(09:00-23:00) P1`, tr: TR.PEAK_SPEED, key: 'peak' },
        { name: `IM业务_${metricName}告警-低峰期(00:00-09:00) P1`, tr: TR.OFF_SPEED,  key: 'offpeak' },
      ]
    : [{ name: `IM业务_${metricName}告警 P1`, tr: TR.ALL, key: 'all' }];

  const bodies = periods.map(p => {
    const threshold = thresholds[p.key] ?? thresholds.all;
    const keyBA       = String(Math.floor(Math.random() * 2147483648)).padStart(16, '0');
    const timeStampBA = Date.now();
    const body = baseBody(projectId, 'frontend-project', 'frontend-project-speed', p.name, teamIds);
    body.authSubCategory = '';
    body.alertReductionInfo = { aggregateEndpoint: false };
    body.keyBA       = keyBA;
    body.timeStampBA = timeStampBA;
    body.rules = [{
      configs: [{ timeRanges: p.tr, conditions: [makeCondition(threshold, '>', 5, 3)] }],
      groupBys: [], aggregates: null,
      attributes: {
        'raptor-metric':      { name: 'raptor-metric',      values: [speedPoint], excepts: [] },
        'raptor-metric-type': { name: 'raptor-metric-type', values: ['speedAvg'], excepts: [] },
      },
      nodata: { valid: false, nullNeedAlarm: true, value: 0 },
      independentConfigs: [],
    }];
    return { name: p.name, body };
  });

  if (dryRun) return bodies.map(b => ({ name: b.name, dryRun: true }));
  // speed 策略必须串行创建（keyBA 防重）
  const results = [];
  for (const b of bodies) {
    const d = await api.post(EDIT_URL, b.body);
    results.push({ name: b.name, code: d.code, strategyId: d.result, msg: d.message });
  }
  return results;
}

// ─── 查询 / 删除 ─────────────────────────────────────────────────────────────

async function listStrategies(projectId, scopeType, category) {
  const d = await api.get(LIST_URL, { scopeType, scope: projectId, pageSize: 50, pageNum: 1 });
  const list = d?.result || [];
  return list.filter(s => s.category === category).map(s => ({ id: s.id, title: s.strategyTitle }));
}

async function deleteStrategy(strategyId) {
  const d = await api.delete(`/raptor/alarmMeta/strategy?strategyId=${strategyId}&authSubCategory=undefined`);
  return { strategyId, code: d.code, msg: d.message };
}

module.exports = {
  createWebJsStrategies,
  createMpJsStrategies,
  createWebApiStrategies,
  createMpApiStrategies,
  createCustomStrategy,
  createSpeedStrategies,
  listStrategies,
  deleteStrategy,
};
