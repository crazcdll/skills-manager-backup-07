#!/usr/bin/env python3
"""
raptor-metric-tags.py

批量查询/配置 Raptor 自定义指标的 Tag 标签。

功能：
  1. 查询项目所有指标的 Tag 配置状态
  2. 对比两个项目的 Tag 配置差异
  3. 批量为指标添加 Tag

使用方式：
  1. 修改 CONFIG 中的 cookie 和 project_id
  2. 根据需求修改 ACTION（query / compare / save）
  3. python3 raptor-metric-tags.py

依赖：仅 Python 标准库（urllib），无需安装第三方包。
"""

import json, time, urllib.request, urllib.error

# ══════════════════════════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════════════════════════

CONFIG = {
    "cookie": "",               # 浏览器 Cookie
    "project_id": 0,            # 目标项目 ID
    "compare_project_id": 0,    # 对比项目 ID（compare 模式用）
}

# 操作模式: query / compare / save
ACTION = "query"

# save 模式：要配置的 Tag
# 规则：showAvg=True 用于耗时类，showCount=True 用于计数类
TAGS_TO_SAVE = [
    {
        "metricKey": "SEND_MESSAGE",
        "desc": "消息发送量",
        "showCount": True,
        "showAvg": False,
        "tags": [
            {"name": "useDXSDK", "desc": "useDXSDK"},
            {"name": "dxMessageType", "desc": "dxMessageType"},
        ],
    },
    # 添加更多...
]

# query/compare 模式：要检查的指标列表（为空则查全部已知指标）
METRICS_TO_CHECK = [
    "SEND_MESSAGE",
    "SEND_MESSAGE_SUCCESS",
    "DX_SEND_MESSAGE_FAILED",
    "MESSAGE_IMAGE_LOAD_FAIL",
    "MESSAGE_RENDER_COST",
    "MESSAGE_LIST_RENDER",
    "CUSTOM_MESSAGE_UNSUPPORT",
    "RECALL_MESSAGE",
    "SEND_IMAGE_MESSAGE_COST",
    "PAGE_FMP",
    "PRELOAD_DATA_TIME",
]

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
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Cookie": CONFIG["cookie"],
            "Origin": BASE_URL,
            "User-Agent": "Mozilla/5.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode()[:300]}") from e


def query_tags(project_id: int, metric: str) -> list:
    """查询单个指标的 Tag 配置。"""
    resp = http_get(f"/cat/fe/metric/queryTagsOnly?projectId={project_id}&metric={metric}")
    if resp.get("code") == 10000:
        return resp.get("result", [])
    return []


def do_query():
    """查询模式：列出所有指标的 Tag 配置。"""
    pid = CONFIG["project_id"]
    print(f"\n📋 查询项目 {pid} 的 Tag 配置\n")
    print(f"{'指标':<35} {'Tags'}")
    print("-" * 80)

    for metric in METRICS_TO_CHECK:
        tags = query_tags(pid, metric)
        tag_names = ", ".join([t["name"] for t in tags]) if tags else "(无tag)"
        print(f"{metric:<35} {tag_names}")
        time.sleep(0.1)


def do_compare():
    """对比模式：对比两个项目的 Tag 配置差异。"""
    pid_a = CONFIG["project_id"]
    pid_b = CONFIG["compare_project_id"]
    print(f"\n🔍 对比 Tag 配置: 项目 {pid_a} vs {pid_b}\n")
    print(f"{'指标':<30} {'项目A':<30} {'项目B':<30} {'状态'}")
    print("-" * 110)

    for metric in METRICS_TO_CHECK:
        tags_a = query_tags(pid_a, metric)
        tags_b = query_tags(pid_b, metric)
        names_a = sorted([t["name"] for t in tags_a])
        names_b = sorted([t["name"] for t in tags_b])

        str_a = ", ".join(names_a) if names_a else "(无)"
        str_b = ", ".join(names_b) if names_b else "(无)"

        if names_a == names_b:
            status = "✅ 一致"
        elif set(names_b).issubset(set(names_a)):
            status = "⚠️ A多"
        elif set(names_a).issubset(set(names_b)):
            status = "⚠️ B多"
        else:
            status = "❌ 不同"

        print(f"{metric:<30} {str_a:<30} {str_b:<30} {status}")
        time.sleep(0.1)


def do_save():
    """保存模式：批量配置 Tag。"""
    pid = CONFIG["project_id"]
    print(f"\n💾 为项目 {pid} 配置 Tags\n")

    for item in TAGS_TO_SAVE:
        metric_key = item["metricKey"]
        tags = [
            {"name": t["name"], "desc": t.get("desc", t["name"]), "limit": 10000, "inputEnable": False}
            for t in item.get("tags", [])
        ]

        payload = {
            "name": metric_key,
            "desc": item.get("desc", metric_key),
            "showCount": item.get("showCount", True),
            "showAvg": item.get("showAvg", False),
            "tpEnable": False,
            "tags": tags,
            "projectId": pid,
            "metricKey": metric_key,
        }

        try:
            resp = http_post("/cat/fe/metricConfig/save", payload)
            if resp.get("code") == 10000:
                tag_names = ", ".join([t["name"] for t in tags]) if tags else "(无)"
                print(f"  ✓ {metric_key}: {tag_names}")
            else:
                print(f"  ✗ {metric_key}: {resp.get('message', 'unknown error')}")
        except Exception as e:
            print(f"  ✗ {metric_key}: {e}")

        time.sleep(0.3)


def main():
    if ACTION == "query":
        do_query()
    elif ACTION == "compare":
        do_compare()
    elif ACTION == "save":
        do_save()
    else:
        print(f"Unknown ACTION: {ACTION}")


if __name__ == "__main__":
    main()
