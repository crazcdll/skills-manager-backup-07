#!/usr/bin/env python3
"""
raptor-dashboard-setup.py

通用 Raptor 大盘配置脚本：创建图表 → 添加指标 → 移入分组。
支持所有图表类型和指标类型（frontCustom/request/frontException/mobile-custom/formula/pageView）。

使用方式：
  1. 修改 CONFIG 区域填入认证和项目信息
  2. 修改 CHARTS 区域定义要创建的图表和指标
  3. python3 raptor-dashboard-setup.py

依赖：仅 Python 标准库（urllib），无需安装第三方包。
"""

import json, time, urllib.request, urllib.error

# ══════════════════════════════════════════════════════════════════
# CONFIG — 按需修改
# ══════════════════════════════════════════════════════════════════

CONFIG = {
    "dashboard_id": 0,          # 目标大盘 ID（URL 中 dashboard=xxx）
    "project_id": "0",          # Raptor 项目 ID
    "appkey": "",               # 项目 appKey（formula 指标需要）
    "page_id": "",              # 页面 ID（frontException 需要）
    "group_id": -1,             # 目标分组 ID（-1=Root）
    "all_group_ids": [-1],      # 大盘内所有分组 ID
    "mis_id": "",               # 操作人 MIS
    "cookie": "",               # 浏览器 Cookie（含 ssoid）
}

# ══════════════════════════════════════════════════════════════════
# CHARTS — 定义要创建的图表
#
# 每项：
#   name      — 图表名称
#   type      — 图表类型: line / text
#   metrics   — 指标列表，每个指标结构见下方示例
# ══════════════════════════════════════════════════════════════════

CHARTS = [
    # ── 示例：文本卡片 ──
    {
        "name": "会话详情数据播报",
        "type": "text",
        "metrics": [
            # frontCustom COUNT
            {
                "kind": "frontCustom",
                "desc": "消息发送量",
                "metricKey": "SEND_MESSAGE",
                "metric": "COUNT",
            },
            # frontCustom AVG
            {
                "kind": "frontCustom",
                "desc": "消息上屏耗时",
                "metricKey": "MESSAGE_RENDER_COST",
                "metric": "AVG",
            },
            # request
            {
                "kind": "request",
                "desc": "请求成功率",
                "metric": "networkSuccess",
                "page": "-1",
                "request": "all",
            },
            # formula
            {
                "kind": "formula",
                "desc": "消息发送成功率",
                "formula": "{2}/{1}",
                "dataType": "percent",  # 可选: percent / number
                "subMetrics": [
                    {"desc": "消息发送量", "metricKey": "SEND_MESSAGE", "metric": "COUNT"},
                    {"desc": "消息发送成功", "metricKey": "SEND_MESSAGE_SUCCESS", "metric": "COUNT"},
                ],
            },
            # mobile-custom
            {
                "kind": "mobile-custom",
                "desc": "灰度命中次数（美团APP）",
                "app": "10",
                "raptor_metric": "ptim_standard_router",
                "tags": {"chatSceneCode": "26_1025_bcdOrderGroupChat", "hit": "1"},
            },
        ],
    },
    # ── 示例：折线图 ──
    {
        "name": "JS异常数量和影响",
        "type": "line",
        "metrics": [
            {
                "kind": "frontException",
                "desc": "JS异常数量",
                "metric": "errorCount",
            },
            {
                "kind": "frontException",
                "desc": "异常影响用户数",
                "metric": "distinctUser",
            },
        ],
    },
]

# ══════════════════════════════════════════════════════════════════
# 执行逻辑（通常无需修改）
# ══════════════════════════════════════════════════════════════════

BASE_URL = "https://raptor.mws.sankuai.com"


def post(path: str, payload) -> dict:
    req = urllib.request.Request(
        BASE_URL + path,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Requested-With": "XMLHttpRequest",
            "m-appkey": "fe_cat-fe-static",
            "mis-id": CONFIG["mis_id"],
            "Cookie": CONFIG["cookie"],
            "Origin": BASE_URL,
            "Referer": BASE_URL + "/",
            "User-Agent": "Mozilla/5.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode()[:300]}") from e


def get(path: str) -> dict:
    req = urllib.request.Request(
        BASE_URL + path,
        headers={
            "Cookie": CONFIG["cookie"],
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def build_metric_info(m: dict) -> dict:
    """根据 kind 构造 addMetric 所需的 metricInfo。"""
    kind = m["kind"]
    pid = CONFIG["project_id"]

    if kind == "frontCustom":
        return {
            "field": "frontend",
            "theme": "frontCustom",
            "desc": m["desc"],
            "dimensions": {
                "project": pid,
                "metricKey": m["metricKey"],
                "metric": m["metric"],
                "note": m["desc"],
            },
            "groupBy": "",
            "regularDimensions": [],
            "accumulate": False,
            "accumulateOffset": 0,
            "second": False,
            "sample": "use_chart_sample",
            "regularFlatMap": False,
            "connectNulls": True,
            "nullValue": "null",
        }

    elif kind == "request":
        return {
            "field": "frontend",
            "theme": "request",
            "desc": m["desc"],
            "dimensions": {
                "page": m.get("page", "-1"),
                "request": m.get("request", "all"),
                "project": pid,
                "metric": m["metric"],
                "note": m["desc"],
            },
            "groupBy": "",
            "connectNulls": True,
            "nullValue": "null",
            "sample": "use_chart_sample",
        }

    elif kind == "frontException":
        return {
            "field": "frontend",
            "theme": "frontException",
            "desc": m["desc"],
            "dimensions": {
                "errorLevel": "error",
                "errorCategory": "jsError",
                "metric": m["metric"],
                "project": pid,
                "page": CONFIG.get("page_id", ""),
                "note": m["desc"],
            },
            "connectNulls": True,
            "nullValue": "null",
            "sample": "use_chart_sample",
        }

    elif kind == "mobile-custom":
        app = m["app"]
        raptor_metric = m.get("raptor_metric", "ptim_standard_router")
        dims = {
            "app": app,
            "raptor-metric": raptor_metric,
            "raptor-metric-type": "count",
            "note": m["desc"],
        }
        for tag_name, tag_value in m.get("tags", {}).items():
            dims[f"{app}:{raptor_metric}:{tag_name}"] = tag_value
        return {
            "field": "mobile",
            "theme": "mobile-custom",
            "desc": m["desc"],
            "dimensions": dims,
            "connectNulls": True,
            "nullValue": "null",
            "sample": "use_chart_sample",
        }

    elif kind == "formula":
        sub_metrics = []
        for sm in m.get("subMetrics", []):
            sub_metrics.append({
                "desc": sm["desc"],
                "field": "frontend",
                "theme": "frontCustom",
                "dimensions": {
                    "note": sm["desc"],
                    "metricKey": sm["metricKey"],
                    "metric": sm["metric"],
                    "project": pid,
                },
            })
        info = {
            "field": "aggregate",
            "theme": "formula",
            "desc": m["desc"],
            "dimensions": {
                "note": m["desc"],
                "appkey": CONFIG["appkey"],
            },
            "subMetrics": sub_metrics,
            "formula": m.get("formula", "{1}"),
            "connectNulls": True,
            "nullValue": "null",
            "sample": "use_chart_sample",
        }
        if m.get("dataType"):
            info["dataType"] = m["dataType"]
        return info

    elif kind == "pageView":
        info = {
            "field": "frontend",
            "theme": "pageView",
            "desc": m["desc"],
            "dimensions": {
                "page": m.get("page", "-1"),
                "project": pid,
                "note": m["desc"],
            },
            "regularDimensions": ["page"] if m.get("use_regex") else [],
            "connectNulls": True,
            "nullValue": "null",
            "sample": "use_chart_sample",
        }
        return info

    else:
        raise ValueError(f"Unknown metric kind: {kind}")


def create_chart(name: str, chart_type: str = "line") -> int:
    resp = post("/raptor/dashboard/addNewChart", {
        "dashboardId": CONFIG["dashboard_id"],
        "chartType": chart_type,
        "name": name,
        "desc": "",
    })
    if resp.get("code") != 10000 or not resp.get("result"):
        raise RuntimeError(f"创建图表失败: {resp}")
    return resp["result"]


def add_metric(chart_id: int, metric_info: dict) -> None:
    resp = post("/raptor/dashboard/addMetric", {
        "chartId": chart_id,
        "metricInfo": metric_info,
    })
    if resp.get("code") != 10000:
        raise RuntimeError(f"添加指标失败: {resp}")


def move_to_group(chart_id: int) -> None:
    if CONFIG["group_id"] == -1 and CONFIG["all_group_ids"] == [-1]:
        return  # 默认 Root，无需移动
    payload = [
        {
            "dashboardId": CONFIG["dashboard_id"],
            "groupId": gid,
            "chartIds": [chart_id] if gid == CONFIG["group_id"] else [],
        }
        for gid in CONFIG["all_group_ids"]
    ]
    resp = post("/raptor/dashboard/moveChartsOfGroups", payload)
    if resp.get("code") != 10000:
        raise RuntimeError(f"移入分组失败: {resp}")


def main():
    print(f"\n🚀 Raptor 大盘配置")
    print(f"   dashboardId={CONFIG['dashboard_id']}  projectId={CONFIG['project_id']}")
    print(f"   图表数量: {len(CHARTS)}  目标分组: groupId={CONFIG['group_id']}\n")

    created, failed = [], []

    for chart_def in CHARTS:
        name = chart_def["name"]
        chart_type = chart_def.get("type", "line")
        metrics = chart_def["metrics"]
        print(f"── {name} ({chart_type}, {len(metrics)} 指标) ──")

        try:
            chart_id = create_chart(name, chart_type)
            print(f"  ✓ 图表创建  chartId={chart_id}")
            time.sleep(0.3)

            for m in metrics:
                metric_info = build_metric_info(m)
                add_metric(chart_id, metric_info)
                print(f"  ✓ 指标添加  {m['desc']}")
                time.sleep(0.2)

            move_to_group(chart_id)
            print(f"  ✓ 移入分组")
            time.sleep(0.2)

            created.append({"name": name, "chart_id": chart_id})

        except Exception as e:
            print(f"  ✗ 错误: {e}")
            failed.append({"name": name, "error": str(e)})

        time.sleep(0.2)

    print(f"\n{'='*50}")
    print(f"✅ 完成！成功 {len(created)}，失败 {len(failed)}")
    for c in created:
        print(f"   {c['name']}: chartId={c['chart_id']}")
    if failed:
        print("\n❌ 失败：")
        for f in failed:
            print(f"   {f['name']}: {f['error']}")

    print(f"\n📊 大盘链接: https://raptor.mws.sankuai.com/frontend/dashboard?dashboard={CONFIG['dashboard_id']}")


if __name__ == "__main__":
    main()
