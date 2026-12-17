#!/usr/bin/env python3
"""
raptor-query.py

Raptor 大盘/图表/指标配置只读查询工具。
用于了解已有大盘的完整配置，便于复制或对齐。

功能：
  1. 列出大盘所有图表
  2. 查询图表详细配置（含所有指标 dimensions）
  3. 查询项目所有已上报的自定义指标
  4. 导出大盘完整配置为 JSON

使用方式：
  1. 修改 CONFIG 中的 cookie
  2. 设置 ACTION 和对应参数
  3. python3 raptor-query.py

依赖：仅 Python 标准库。
"""

import json, urllib.request, urllib.error

# ══════════════════════════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════════════════════════

CONFIG = {
    "cookie": "",               # 浏览器 Cookie
    "dashboard_id": 0,          # 大盘 ID
    "project_id": "",           # 项目 ID（查自定义指标用）
}

# 操作: list_charts / chart_detail / list_metrics / export_all
ACTION = "list_charts"

# chart_detail 模式用
CHART_ID = 0

# ══════════════════════════════════════════════════════════════════
# 执行逻辑
# ══════════════════════════════════════════════════════════════════

BASE_URL = "https://raptor.mws.sankuai.com"


def http_get(path: str) -> dict:
    req = urllib.request.Request(
        BASE_URL + path,
        headers={"Cookie": CONFIG["cookie"], "Accept": "application/json", "User-Agent": "Mozilla/5.0"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def http_post(path: str, payload: dict) -> dict:
    req = urllib.request.Request(
        BASE_URL + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Cookie": CONFIG["cookie"],
            "User-Agent": "Mozilla/5.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def list_charts():
    """列出大盘所有图表。"""
    did = CONFIG["dashboard_id"]
    resp = http_get(f"/raptor/dashboard/charts?dashboardId={did}&isCore=false")
    charts = resp.get("result", [])
    print(f"\n📊 大盘 {did} 图表列表 ({len(charts)} 个)\n")
    print(f"{'ID':<12} {'名称'}")
    print("-" * 60)
    for c in charts:
        print(f"{c['id']:<12} {c['name']}")


def chart_detail():
    """查询图表详细配置。"""
    did = CONFIG["dashboard_id"]
    cid = CHART_ID
    resp = http_get(f"/raptor/dashboard/chartInfos?id={cid}&isCore=false&dashboardId={did}")
    r = resp.get("result", {})
    metrics = r.get("metricInfos", [])

    print(f"\n📈 图表: {r.get('name')} (id={cid}, type={r.get('chartType')})")
    print(f"   指标数: {len(metrics)}\n")

    for m in metrics:
        dims = m.get("dimensions", {})
        print(f"  [{m['id']}] {m.get('desc', '')}")
        print(f"      field={m.get('field')}, theme={m.get('theme')}")
        print(f"      dimensions: {json.dumps(dims, ensure_ascii=False)}")
        if m.get("subMetrics"):
            for sm in m["subMetrics"]:
                print(f"      SUB: {sm.get('desc', '')} → {json.dumps(sm.get('dimensions', {}), ensure_ascii=False)}")
        if m.get("formula"):
            print(f"      formula: {m['formula']}")
        print()


def list_metrics():
    """查询项目所有已上报的自定义指标。"""
    pid = CONFIG["project_id"]
    resp = http_post("/raptor/metric/getDimensionMetas", {
        "projectId": pid,
        "field": "frontend",
        "theme": "frontCustom",
    })
    metrics = resp.get("result", [])
    print(f"\n📦 项目 {pid} 自定义指标 ({len(metrics)} 个)\n")
    print(f"{'metricKey':<40} {'desc'}")
    print("-" * 80)
    for m in metrics:
        print(f"{m.get('metricKey', ''):<40} {m.get('desc', '')}")


def export_all():
    """导出大盘完整配置。"""
    did = CONFIG["dashboard_id"]
    charts_resp = http_get(f"/raptor/dashboard/charts?dashboardId={did}&isCore=false")
    charts = charts_resp.get("result", [])

    export = {"dashboardId": did, "charts": []}
    for c in charts:
        detail = http_get(f"/raptor/dashboard/chartInfos?id={c['id']}&isCore=false&dashboardId={did}")
        r = detail.get("result", {})
        export["charts"].append({
            "chartId": c["id"],
            "name": r.get("name"),
            "chartType": r.get("chartType"),
            "metricInfos": r.get("metricInfos", []),
        })

    out_file = f"/tmp/raptor_dashboard_{did}_export.json"
    with open(out_file, "w") as f:
        json.dump(export, f, ensure_ascii=False, indent=2)
    print(f"\n✅ 已导出到 {out_file}")
    print(f"   图表数: {len(export['charts'])}")
    total_metrics = sum(len(c["metricInfos"]) for c in export["charts"])
    print(f"   指标总数: {total_metrics}")


def main():
    if ACTION == "list_charts":
        list_charts()
    elif ACTION == "chart_detail":
        chart_detail()
    elif ACTION == "list_metrics":
        list_metrics()
    elif ACTION == "export_all":
        export_all()
    else:
        print(f"Unknown ACTION: {ACTION}")


if __name__ == "__main__":
    main()
