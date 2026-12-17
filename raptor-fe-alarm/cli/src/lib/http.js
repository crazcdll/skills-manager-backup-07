/**
 * HTTP 客户端 - 复用美团 SSO 认证
 * 通过 mt-sso-requests 的 Python 脚本获取 cookie，或直接读取浏览器 cookie
 */

const { execSync } = require('child_process');
const https = require('https');
const http = require('http');

const BASE_URL = 'https://raptor.mws.sankuai.com';

let _cookie = null;

/**
 * 获取 SSO cookie（优先从环境变量读取，其次尝试 mtcurl 获取）
 */
function getCookie() {
  if (_cookie) return _cookie;

  // 优先从环境变量读取
  if (process.env.RAPTOR_COOKIE) {
    _cookie = process.env.RAPTOR_COOKIE;
    return _cookie;
  }

  // 尝试通过 mtcurl 获取 cookie（需要已登录）
  try {
    const result = execSync(
      `mtcurl -v --max-time 5 "https://raptor.mws.sankuai.com" 2>&1 | grep -i "cookie:" | head -1`,
      { encoding: 'utf8', timeout: 10000 }
    ).trim();
    if (result) {
      _cookie = result.replace(/^.*cookie:\s*/i, '').trim();
      return _cookie;
    }
  } catch (e) {
    // ignore
  }

  throw new Error(
    '未找到认证 cookie。请通过以下方式之一提供：\n' +
    '  1. 环境变量：export RAPTOR_COOKIE="your_cookie_here"\n' +
    '  2. 确保浏览器已登录 raptor.mws.sankuai.com 且 mtcurl 可用'
  );
}

/**
 * 发起 HTTP 请求
 */
function request(method, path, { body, params } = {}) {
  return new Promise((resolve, reject) => {
    let url = BASE_URL + path;
    if (params) {
      const qs = new URLSearchParams(params).toString();
      url += (path.includes('?') ? '&' : '?') + qs;
    }

    const parsed = new URL(url);
    const isHttps = parsed.protocol === 'https:';
    const lib = isHttps ? https : http;

    const bodyStr = body ? JSON.stringify(body) : undefined;
    const headers = {
      'x-requested-with': 'XMLHttpRequest',
      'm-appkey': 'fe_cat-fe-static',
      'accept': 'application/json, text/plain, */*',
      'cookie': getCookie(),
    };
    if (bodyStr) {
      headers['Content-Type'] = 'application/json';
      headers['Content-Length'] = Buffer.byteLength(bodyStr);
    }

    const options = {
      hostname: parsed.hostname,
      port: parsed.port || (isHttps ? 443 : 80),
      path: parsed.pathname + parsed.search,
      method,
      headers,
    };

    const req = lib.request(options, (res) => {
      let data = '';
      res.on('data', chunk => { data += chunk; });
      res.on('end', () => {
        try {
          resolve(JSON.parse(data));
        } catch (e) {
          reject(new Error(`响应解析失败: ${data.slice(0, 200)}`));
        }
      });
    });

    req.on('error', reject);
    req.setTimeout(30000, () => {
      req.destroy(new Error('请求超时（30s）'));
    });

    if (bodyStr) req.write(bodyStr);
    req.end();
  });
}

const api = {
  get: (path, params) => request('GET', path, { params }),
  post: (path, body) => request('POST', path, { body }),
  delete: (path) => request('DELETE', path),
};

module.exports = { api, getCookie };
