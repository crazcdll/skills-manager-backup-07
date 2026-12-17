/**
 * 历史数据拉取模块
 * 对应 SKILL.md 表 3
 */

const { api } = require('./http');

const DAY = 86400000;

function daysAgo(n) {
  return Date.now() - n * DAY;
}

function pad(n) {
  return String(n).padStart(2, '0');
}

function fmtDate(ts) {
  const d = new Date(ts);
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}`;
}

function fmtDateStr(ts) {
  const d = new Date(ts);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function avg(arr) {
  return arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : 0;
}

function stats(arr) {
  if (!arr.length) return { avg: 0, min: 0, max: 0, count: 0 };
  return {
    avg: arr.reduce((a, b) => a + b, 0) / arr.length,
    min: Math.min(...arr),
    max: Math.max(...arr),
    count: arr.length,
  };
}

// 时段分组辅助
function groupByPeriod(hourlyMap, periods) {
  // periods: { name: [hours...] }
  const result = {};
  for (const [name, hours] of Object.entries(periods)) {
    const vals = hours.flatMap(h => hourlyMap[pad(h)] || []);
    result[name] = stats(vals);
  }
  return result;
}

/**
 * WEB_JS：拉取 7 天小时粒度 JS 异常率
 * 返回 { peak, mid, offpeak } 各时段 stats（单位 %）
 */
async function fetchWebJsHistory(projectId) {
  const endDate = new Date(daysAgo(1));
  const startDate = new Date(daysAgo(8));

  const d = await api.post('/cat/fe/logV2/trend/errorRate', {
    projectId,
    startDate: fmtDate(startDate),
    endDate: fmtDate(endDate),
    granularity: 'hour',
    category: 'jsError',
    level: 'error',
  });

  const rows = d?.result?.chart?.rows || [];
  const hourlyMap = {};
  rows.forEach(row => {
    const h = pad(new Date(row.timestamp).getHours());
    if (!hourlyMap[h]) hourlyMap[h] = [];
    if (row.count != null && !isNaN(row.count)) {
      hourlyMap[h].push(row.count * 100); // 转为百分比
    }
  });

  return groupByPeriod(hourlyMap, {
    peak:    [9,10,11,12,13,14,15,16,17],          // 09-17
    mid:     [7,8,18,19,20,21,22],                  // 07-08, 18-22
    offpeak: [0,1,2,3,4,5,6],                       // 00-06
  });
}

/**
 * WEB_JS_NAMED：按错误名称过滤，逐天拉取分钟数据聚合为小时
 */
async function fetchWebJsNamedHistory(projectId, secCategories, level = 'error') {
  const queryParam = encodeURIComponent(JSON.stringify({
    SEC_CATEGORY: secCategories,
    LEVEL: [level],
  }));

  const dayResults = await Promise.all(
    Array.from({ length: 7 }, (_, i) => {
      const dayEnd   = daysAgo(i);
      const dayStart = daysAgo(i + 1);
      return api.get('/cat/fe/logV2/trend/errorRate', {
        projectId,
        webVersion: 'all',
        pageId: -1,
        logType: 'JS_ERROR',
        timeSize: 'MINUTE',
        startLong: dayStart,
        endLong: dayEnd,
        queryParam,
      });
    })
  );

  const hourlyMap = {};
  dayResults.forEach(d => {
    const rows = d?.result?.chart?.rows || [];
    rows.forEach(row => {
      const h = pad(new Date(row.timestamp).getHours());
      if (!hourlyMap[h]) hourlyMap[h] = [];
      if (row.count != null && !isNaN(row.count)) {
        hourlyMap[h].push(row.count * 100);
      }
    });
  });

  return groupByPeriod(hourlyMap, {
    peak:    [9,10,11,12,13,14,15,16,17],
    mid:     [7,8,18,19,20,21,22],
    offpeak: [0,1,2,3,4,5,6],
  });
}

/**
 * MP_JS：小程序 JS 异常率（天粒度）
 * 返回 { peak, offpeak } stats（单位 %）
 * 注意：接口只支持 DAILY，无法按小时分组，用全天均值代替
 */
async function fetchMpJsHistory(projectId) {
  const now = Date.now();
  const d = await api.get('/cat/fe/mplog/trend/errorRate', {
    projectId,
    webVersion: 'all',
    pageId: -1,
    logType: 'JS_ERROR',
    queryParam: encodeURIComponent(JSON.stringify({ LEVEL: ['error'] })),
    timeSize: 'DAILY',
    startLong: daysAgo(8),
    endLong: daysAgo(1),
  });

  const rows = d?.result?.chart?.rows || [];
  const vals = rows
    .map(r => r.count)
    .filter(v => v != null && !isNaN(v))
    .map(v => v * 100);

  const s = stats(vals);
  // 小程序无小时粒度，peak/offpeak 均用全天均值（保持接口一致）
  return { peak: s, offpeak: s, all: s };
}

/**
 * WEB_API：拉取 7 天 API 成功率
 * @param {number} projectId
 * @param {string} resourceUrls - 逗号分隔的完整 URL 列表
 * 返回 { net: stats, biz: stats }（单位 %）
 */
async function fetchWebApiHistory(projectId, resourceUrls) {
  const d = await api.get('/cat/fe/request/trend', {
    projectId,
    webVersion: 'all',
    pageId: -1,
    metric: 'TP90',
    statusCodeId: -1,
    mpVerId: -1,
    mpLibVerId: -1,
    isPerfInMp: false,
    perfBundleId: 3763,
    dyeingId: '',
    timeSize: 'DAILY',
    start: daysAgo(8),
    end: daysAgo(1),
    resourceUrls: encodeURIComponent(resourceUrls),
  });

  const charts = d?.result?.charts || [];
  const netRows = charts.find(c => c.title === '请求调用')?.rows || [];
  const bizRows = charts.find(c => c.title === '业务成功率(AVG)')?.rows || [];

  const toVals = rows => rows
    .map(r => r.rate)
    .filter(v => v != null && !isNaN(v))
    .map(v => v * 100);

  return {
    net: stats(toVals(netRows)),
    biz: stats(toVals(bizRows)),
  };
}

/**
 * WEB_API：查询项目域名列表
 */
async function fetchWebApiDomains(projectId) {
  const d = await api.get('/cat/fe/request/meta/list', {
    projectId,
    pageId: -1,
  });

  const urls = d?.result?.urls || [];
  const FILTER_KEYWORDS = ['s3plus', 'img-cn', 'msp.meituan', 'aegis', 'neixin', 's3.meituan'];
  const domains = new Set();
  urls.forEach(u => {
    try {
      const url = new URL(u.value);
      if (!FILTER_KEYWORDS.some(k => url.hostname.includes(k))) {
        domains.add(url.origin);
      }
    } catch (e) { /* ignore */ }
  });
  return { domains: [...domains].sort(), allUrls: urls };
}

/**
 * MP_API：拉取小程序全量 API 成功率
 */
async function fetchMpApiHistory(projectId) {
  const d = await api.get('/cat/mp/request/trend', {
    projectId,
    webVersion: 'all',
    pageId: -1,
    metric: 'TP90',
    statusCodeId: -1,
    mpVerId: -1,
    mpLibVerId: -1,
    isPerfInMp: false,
    perfBundleId: 3763,
    dyeingId: '',
    timeSize: 'DAILY',
    start: daysAgo(8),
    end: daysAgo(1),
    resourceUrls: 'all',
  });

  const charts = d?.result?.charts || [];
  const netRows = charts.find(c => c.title === '请求调用')?.rows || [];
  const bizRows = charts.find(c => c.title === '业务成功率(AVG)')?.rows || [];

  const toVals = rows => rows
    .map(r => r.rate)
    .filter(v => v != null && !isNaN(v))
    .map(v => v * 100);

  return {
    net: stats(toVals(netRows)),
    biz: stats(toVals(bizRows)),
  };
}

/**
 * MP_API：查询小程序接口 ID 列表
 */
async function fetchMpApiResourceIds(projectId, keyword) {
  const d = await api.post('/raptor/dashboard/getDimensionMetas', {
    type: 1,
    field: 'frontend',
    theme: 'mp-project-resource',
    targetDimension: 'resourceUrl',
    existedDimensions: { scopeType: 'mp-project', scope: String(projectId), resourceUrl: '' },
  });

  const items = d?.result || [];
  const regex = keyword ? new RegExp(keyword, 'i') : null;
  const matched = regex ? items.filter(i => regex.test(i.desc)) : items;

  // 过滤测试环境
  return matched
    .filter(i => !/(test|st)\.sankuai\.com/.test(i.desc))
    .map(i => ({ id: i.name, url: i.desc }));
}

/**
 * WEB_CUSTOM / MP_CUSTOM：逐天拉取自定义指标，聚合为天粒度
 */
async function fetchCustomHistory(projectId, metricKey, metricType) {
  const dayResults = await Promise.all(
    Array.from({ length: 7 }, (_, i) => {
      const dayEnd   = daysAgo(i);
      const dayStart = daysAgo(i + 1);
      return api.post('/cat/fe/metric/queryTrendsOnly', {
        projectId,
        webVersion: 'all',
        singleParams: [{
          projectId,
          metricKey,
          startStr: `${fmtDateStr(dayStart)} 00:00`,
          endStr:   `${fmtDateStr(dayEnd)} 23:59`,
          types: [metricType.toUpperCase()],
          tagValueFilters: [],
          groupBy: null,
        }],
        needExtraFilter: false,
      }).then(d => {
        const rows = d?.result?.[0]?.trends?.[0]?.rows || [];
        const vals = rows.map(r => r.value).filter(v => v != null && !isNaN(v));
        return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
      });
    })
  );

  const dailyValues = dayResults.filter(v => v !== null);
  return stats(dailyValues);
}

/**
 * WEB_SPEED：拉取性能指标历史数据
 * @param {string} speedPoint - speedPoint ID 字符串，如 '25'
 * @param {boolean} byPeriod - 是否按高低峰分组（需逐天拉分钟数据）
 */
async function fetchSpeedHistory(projectId, speedPoint, byPeriod = false) {
  if (!byPeriod) {
    const d = await api.get('/cat/fe/speed/trend', {
      projectId,
      webVersion: 'all',
      pageId: -1,
      speedPoint,
      timeSize: 'DAILY',
      startLong: daysAgo(8),
      endLong: daysAgo(1),
    });
    const rows = d?.result?.chart?.rows || [];
    const vals = rows.map(r => r.value).filter(v => v != null && v > 0);
    return { all: stats(vals) };
  }

  // 分时段：逐天拉分钟数据
  const dayResults = await Promise.all(
    Array.from({ length: 7 }, (_, i) => {
      const dayEnd   = daysAgo(i);
      const dayStart = daysAgo(i + 1);
      return api.get('/cat/fe/speed/trend', {
        projectId,
        webVersion: 'all',
        pageId: -1,
        speedPoint,
        timeSize: 'MINUTE',
        startLong: dayStart,
        endLong: dayEnd,
      });
    })
  );

  const hourlyMap = {};
  dayResults.forEach(d => {
    const rows = d?.result?.chart?.rows || [];
    rows.forEach(row => {
      const h = pad(new Date(row.timestamp).getHours());
      if (!hourlyMap[h]) hourlyMap[h] = [];
      if (row.value != null && !isNaN(row.value) && row.value > 0) {
        hourlyMap[h].push(row.value);
      }
    });
  });

  return groupByPeriod(hourlyMap, {
    peak:    Array.from({ length: 14 }, (_, i) => i + 9),  // 09-22
    offpeak: Array.from({ length: 9 },  (_, i) => i),      // 00-08
  });
}

module.exports = {
  fetchWebJsHistory,
  fetchWebJsNamedHistory,
  fetchMpJsHistory,
  fetchWebApiHistory,
  fetchWebApiDomains,
  fetchMpApiHistory,
  fetchMpApiResourceIds,
  fetchCustomHistory,
  fetchSpeedHistory,
};
