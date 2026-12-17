#!/usr/bin/env python3
"""Raptor 大前端自定义指标：文档（md / 学城代码块）与线上指标配置互转。

子命令：
  list     列出项目下的指标
  export   把线上指标导出成文档里的 JSON
  preview  离线解析文档，展示每个指标最终的配置与将提交的请求体
  apply    把文档应用到线上（默认只演练，加 --yes 才写入）
  verify   逐字段比对文档与线上
  delete   删除线上指标（默认只演练，加 --yes 才删除）

所有线上请求都在已登录的 Raptor 页面内发起（通过 catdesk browser-action 执行页面脚本），
脚本本身不保存 Cookie。只依赖 Python 3 标准库。
"""

import argparse
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse

ORIGIN = "https://raptor.mws.sankuai.com"
CONFIG_PAGE = ORIGIN + "/front-end-report/metrics/config/metric?appkey={appkey}"
# 文档中存放配置的代码块语言标记
BLOCK_LANG = "raptor-metric"
KM_URL_RE = re.compile(r"https?://km\.sankuai\.com/\S+")
KM_ID_RES = (re.compile(r"/collabpage/(\d+)"), re.compile(r"/wiki/(\d+)"))
FENCE_RE = re.compile(r"^[ \t]*(`{3,})[ \t]*([\w+-]*)[^\n]*\n(.*?)\n[ \t]*\1[ \t]*$", re.S | re.M)

CHANNELS = {
    "owl": {"label": "OWL 自定义指标（Web & 小程序）", "type": "FE_METRIC", "key": "f2s_metric"},
    "babel": {"label": "Babel 自定义指标（CUSTOM）", "type": "PERF_CUSTOM", "key": "metricsName"},
}
CHANNEL_BY_TYPE = {v["type"]: k for k, v in CHANNELS.items()}

# 页面“统计方式”下拉里出现过的取值；选 COUNT 时前端会自动带上 RECKONCOUNT
KNOWN_AGG_METHODS = ("AVG", "COUNT", "RECKONCOUNT", "SUM", "DISTINCT", "TP10", "TP50", "TP90", "TP95", "TP99", "TP999")
# 聚合粒度单位。MIN / DAY 由本工具真实保存并回读过，HOUR 在线上已有指标里见到过；
# SECOND 只在前端选项里见过，apply 时拒绝
SIZE_LABELS = {"SECOND": "秒", "MIN": "分钟", "HOUR": "小时", "DAY": "天"}
UNVERIFIED_SIZE_UNITS = ("SECOND",)

DEFAULTS = {
    "definition": "",
    "unit": "",
    "aggMethods": ["COUNT", "RECKONCOUNT"],
    "aggSizes": [{"size": 1, "unit": "MIN"}, {"size": 1, "unit": "DAY"}],
    "combineTags": [],
    "distinctCombineTags": [],
    "distinctTags": [],
    "visType": "METRIC",
    "dyeing": False,
    "valueWhenEmpty": None,
    "maxValue": None,
    "minValue": None,
    "tags": [],
}
LIMIT_FIELDS = ("valueWhenEmpty", "maxValue", "minValue")
TAG_FIELDS = ("name", "desc", "type", "limit", "mandatory")
# 指标对象里允许出现的全部字段；写错的字段名直接报错，避免配置被悄悄忽略
METRIC_FIELDS = ("name", "title", "channel", "project", "owners", "source") + tuple(DEFAULTS)
# 文档头部（metrics 外层）允许出现的字段
HEADER_ONLY_FIELDS = ("appkey",)
COMPARE_FIELDS = ("name", "title", "channel", "project", "definition", "unit", "aggMethods", "aggSizes",
                  "tags", "combineTags", "distinctCombineTags", "distinctTags", "visType", "dyeing") + LIMIT_FIELDS + ("owners",)
# 这些字段由 metrics/save 保存；name / channel / project 不在其中
SAVE_FIELDS = ("title", "unit", "aggMethods", "aggSizes", "combineTags", "distinctCombineTags", "distinctTags",
               "visType", "dyeing") + LIMIT_FIELDS
FIELD_LABELS = {
    "name": "指标名", "title": "显示名称", "channel": "上报通道", "project": "所属项目", "definition": "指标口径",
    "unit": "单位", "aggMethods": "统计方式", "aggSizes": "聚合粒度", "tags": "维度", "combineTags": "筛选维度组合",
    "distinctCombineTags": "去重维度组合", "distinctTags": "非枚举维度", "visType": "展示类型", "dyeing": "染色监控",
    "valueWhenEmpty": "空值填充", "maxValue": "上限", "minValue": "下限", "owners": "负责人",
}

EXIT_OK, EXIT_ERROR, EXIT_MISMATCH, EXIT_WRITE, EXIT_MANUAL = 0, 1, 2, 3, 4


class MetricError(Exception):
    """给使用者看的错误：说明原因和怎么改。"""


# ---------------------------------------------------------------------------
# 指标对象的校验与归一化
# ---------------------------------------------------------------------------

def _bad(where, message):
    raise MetricError(f"{where}：{message}")


def _as_str(value, field, where, allow_empty=False):
    if not isinstance(value, str):
        _bad(where, f"字段 {field} 应为字符串，实际为 {value!r}")
    value = value.strip()
    if not value and not allow_empty:
        _bad(where, f"字段 {field} 不能为空")
    return value


def _as_number(value, field, where):
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _bad(where, f"字段 {field} 应为数字或 null，实际为 {value!r}")
    return value


def _normalize_tags(value, where, strict):
    if not isinstance(value, list):
        _bad(where, f"字段 tags 应为数组，实际为 {value!r}")
    tags, seen = [], set()
    for i, raw in enumerate(value, 1):
        pos = f"{where} 第 {i} 个维度"
        if not isinstance(raw, dict):
            _bad(pos, f"维度应为对象，实际为 {raw!r}")
        unknown = sorted(set(raw) - set(TAG_FIELDS))
        if unknown:
            _bad(pos, f"无法识别的字段 {unknown}，可用字段为 {list(TAG_FIELDS)}")
        name = _as_str(raw.get("name"), "name", pos)
        if re.search(r"\s", name) or ":" in name:
            _bad(pos, f"维度名 {name!r} 不能包含空白字符或冒号")
        if name in seen:
            _bad(where, f"维度名 {name!r} 重复")
        seen.add(name)
        tag = {
            "name": name,
            "desc": _as_str(raw.get("desc", ""), "desc", pos, allow_empty=True),
            "type": raw.get("type", "codec"),
            "limit": raw.get("limit"),
            "mandatory": bool(raw.get("mandatory", False)),
        }
        if tag["type"] != "codec":
            # 只见过 codec 一种取值，其他值没有验证过
            if strict:
                _bad(pos, f"维度 type 目前只支持 \"codec\"，实际为 {tag['type']!r}")
        limit = tag["limit"]
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
            _bad(pos, f"字段 limit（限制个数）应为非负整数，实际为 {limit!r}")
        tags.append(tag)
    return tags


def _normalize_tag_groups(value, field, where, tag_names):
    if not isinstance(value, list):
        _bad(where, f"字段 {field} 应为数组，实际为 {value!r}")
    groups = []
    for i, group in enumerate(value, 1):
        if not isinstance(group, list):
            _bad(where, f"字段 {field} 的第 {i} 项应为维度名数组，实际为 {group!r}")
        names = []
        for name in group:
            name = _as_str(name, field, where)
            if name not in tag_names:
                _bad(where, f"字段 {field} 引用了未定义的维度 {name!r}，请先在 tags 中定义")
            names.append(name)
        groups.append(names)
    return groups


def _normalize_tag_names(value, field, where, tag_names, strict):
    """校验一维的维度名列表（distinctTags 用）。

    实测：保存接口要求 distinctTags 是维度名的一维数组，写成二维数组会被服务端拒绝（400）。
    读取线上数据时兼容早期工具写出的二维写法，拍平处理。
    """
    if not isinstance(value, list):
        _bad(where, f"字段 {field} 应为维度名数组，如 [\"os\", \"node\"]，实际为 {value!r}")
    names = []
    for i, item in enumerate(value, 1):
        items = item if isinstance(item, list) and not strict and all(isinstance(x, str) for x in item) else [item]
        if isinstance(item, list) and strict:
            _bad(where, f"字段 {field} 的第 {i} 项应为维度名字符串，如 [\"os\", \"node\"]，实际为 {item!r}")
        for name in items:
            name = _as_str(name, field, where)
            if name not in tag_names:
                _bad(where, f"字段 {field} 引用了未定义的维度 {name!r}，请先在 tags 中定义")
            names.append(name)
    return names


def normalize_metric(raw, where, strict=False):
    """校验并补全一个指标对象。

    strict=True 是写入线上前的检查（会拒绝没有验证过的取值）；
    strict=False 用于解析文档做预览、以及解析线上数据做导出，未知的取值原样保留。
    """
    if not isinstance(raw, dict):
        _bad(where, f"指标应为 JSON 对象，实际为 {raw!r}")
    unknown = sorted(set(raw) - set(METRIC_FIELDS))
    if unknown:
        _bad(where, f"无法识别的字段 {unknown}")
    cfg = {}
    cfg["name"] = _as_str(raw.get("name"), "name", where)
    if re.search(r"\s", cfg["name"]):
        _bad(where, f"字段 name（指标名）不能包含空白字符，实际为 {cfg['name']!r}")
    title = raw.get("title", cfg["name"])
    cfg["title"] = title if isinstance(title, str) and title.strip() else _as_str(title, "title", where)
    channel = raw.get("channel", "owl")
    if channel not in CHANNELS:
        _bad(where, f"字段 channel 只支持 {sorted(CHANNELS)}，实际为 {channel!r}")
    cfg["channel"] = channel
    project = raw.get("project")
    if project is not None:
        project = _as_str(project, "project", where, allow_empty=True) or None
        if channel != "owl" and project:
            _bad(where, "只有 OWL 通道的指标有“所属项目”（project）")
    cfg["project"] = project
    for field in ("definition", "unit"):
        cfg[field] = _as_str(raw.get(field, ""), field, where, allow_empty=True)
    cfg["visType"] = _as_str(raw.get("visType", "METRIC"), "visType", where)
    if strict and cfg["visType"] != "METRIC":
        _bad(where, f"字段 visType 目前只验证过 \"METRIC\"，实际为 {cfg['visType']!r}")
    dyeing = raw.get("dyeing", False)
    if not isinstance(dyeing, bool):
        _bad(where, f"字段 dyeing 应为 true/false，实际为 {dyeing!r}")
    cfg["dyeing"] = dyeing
    for field in LIMIT_FIELDS:
        cfg[field] = _as_number(raw.get(field), field, where)

    methods = raw.get("aggMethods", list(DEFAULTS["aggMethods"]))
    if not isinstance(methods, list) or not methods:
        _bad(where, f"字段 aggMethods 应为非空数组，实际为 {methods!r}")
    methods = [_as_str(m, "aggMethods", where).upper() for m in methods]
    unknown = sorted(set(methods) - set(KNOWN_AGG_METHODS))
    if unknown and strict:
        _bad(where, f"统计方式 {unknown} 没有验证过，目前可用：{[m for m in KNOWN_AGG_METHODS if m != 'RECKONCOUNT']}")
    if "COUNT" in methods and "RECKONCOUNT" not in methods:
        methods.append("RECKONCOUNT")
    cfg["aggMethods"] = methods

    sizes = raw.get("aggSizes", copy.deepcopy(DEFAULTS["aggSizes"]))
    if not isinstance(sizes, list) or not sizes:
        _bad(where, f"字段 aggSizes 应为非空数组，实际为 {sizes!r}")
    norm_sizes = []
    for i, size in enumerate(sizes, 1):
        pos = f"{where} 第 {i} 个聚合粒度"
        if not isinstance(size, dict) or set(size) != {"size", "unit"}:
            _bad(pos, f"应为 {{\"size\": 数字, \"unit\": 单位}}，实际为 {size!r}")
        step, unit = size["size"], size["unit"]
        if not isinstance(step, int) or isinstance(step, bool) or step <= 0:
            _bad(pos, f"size 应为正整数，实际为 {step!r}")
        if unit not in SIZE_LABELS:
            _bad(pos, f"unit 只支持 {sorted(SIZE_LABELS)}，实际为 {unit!r}")
        if strict and unit in UNVERIFIED_SIZE_UNITS:
            _bad(pos, f"聚合粒度单位 {unit} 没有真实保存验证过，目前请使用 MIN、HOUR 或 DAY")
        if strict and step != 1:
            # 实测：服务端识别的是 step 字段，页面提交的 size 会被忽略并按 1 保存，写 5 分钟不会报错但读回是 1 分钟
            _bad(pos, f"聚合粒度只能是 1{SIZE_LABELS[unit]}：页面只支持按单位选择粒度（保存时固定按 1 提交），"
                  f"其他数值会被服务端悄悄存成 1；需要其他粒度请联系 Raptor 平台")
        norm_sizes.append({"size": step, "unit": unit})
    cfg["aggSizes"] = norm_sizes

    cfg["tags"] = _normalize_tags(raw.get("tags", []), where, strict)
    names = {t["name"] for t in cfg["tags"]}
    for field in ("combineTags", "distinctCombineTags"):
        groups = _normalize_tag_groups(raw.get(field, []), field, where, names)
        cfg[field] = groups
    cfg["distinctTags"] = _normalize_tag_names(raw.get("distinctTags", []), "distinctTags", where, names, strict)

    owners = raw.get("owners", [])
    if not isinstance(owners, list):
        _bad(where, f"字段 owners 应为数组，实际为 {owners!r}")
    cfg["owners"] = [_as_str(o, "owners", where) for o in owners]
    source = raw.get("source")
    if source is not None:
        if not isinstance(source, dict):
            _bad(where, f"字段 source 应为对象 {{\"appkey\": ..., \"id\": ...}}，实际为 {source!r}")
        cfg["source"] = dict(source)
    return cfg


def source_appkey(raw):
    """导出时记录的来源项目；手写文档没有这个字段。"""
    source = raw.get("source")
    return source.get("appkey") if isinstance(source, dict) else None


def effective_metrics(entries, resolve_project=None, current_user=None):
    """把文档里的指标变成可直接提交的配置：补所属项目、负责人，并做写入级校验。"""
    out = []
    for raw, where in entries:
        cfg = normalize_metric(raw, where, strict=True)
        if cfg["channel"] == "owl":
            if resolve_project is not None:
                cfg["project"] = resolve_project(cfg["project"], source_appkey(raw))
            if not cfg["project"]:
                _bad(where, "缺少“所属项目”（project），也无法从目标项目推导，请用 --appkey 或 --project 指定")
        if not cfg["owners"] and current_user:
            # 页面行为：负责人为空时填当前登录人
            cfg["owners"] = [current_user]
        out.append(cfg)
    for i, cfg in enumerate(out):
        if any((o["channel"], o["name"]) == (cfg["channel"], cfg["name"]) for o in out[:i]):
            raise MetricError(f"{cfg['name']}：文档里出现了两个同名且同通道的指标")
    return out


# ---------------------------------------------------------------------------
# 与线上请求 / 响应的映射
# ---------------------------------------------------------------------------

def derive_project(appkey):
    """页面逻辑：所属项目 = 所选项目 appkey 去掉开头的 FE_。"""
    return re.sub(r"^FE_", "", appkey) or None


def save_payload(cfg, appkey, metric_id=None, base_keys=None, current_user=""):
    """POST /scout/api/metrics/save 的请求体；字段与页面发出的请求保持一致。"""
    channel = CHANNELS[cfg["channel"]]
    if base_keys is None:
        base_keys = {channel["key"]: cfg["name"]}
        # 所属项目只能在新建时设置，编辑时传入也不会生效，所以编辑一律沿用线上的 baseKeys
        if metric_id is None and cfg["channel"] == "owl" and cfg["project"]:
            base_keys["f2s_project"] = cfg["project"]
    body = {
        "type": channel["type"],
        "appkey": appkey,
        "title": cfg["title"],
        "baseKeys": dict(base_keys),
        "metricUnit": cfg["unit"],
        "combineTags": copy.deepcopy(cfg["combineTags"]),
        "distinctCombineTags": copy.deepcopy(cfg["distinctCombineTags"]),
        "distinctTags": copy.deepcopy(cfg["distinctTags"]),
        "aggMethods": list(cfg["aggMethods"]),
        "aggSizes": copy.deepcopy(cfg["aggSizes"]),
        "visType": cfg["visType"],
        "dyeing": cfg["dyeing"],
        "owners": list(cfg["owners"]) or ([current_user] if current_user else []),
        "creator": current_user,
        "updater": current_user,
    }
    if metric_id is not None:
        body["metricId"] = str(metric_id)
        for field in LIMIT_FIELDS:
            body[field] = cfg[field]
    return body


def tags_payload(metric_id, tags):
    """POST /scout/api/tags/save 的请求体。"""
    return {
        "metricId": str(metric_id),
        "scoutTagList": [
            {"metricId": str(metric_id), "tagName": t["name"], "desc": t["desc"], "type": t["type"],
             "limit": t["limit"], "mandatory": t["mandatory"]}
            for t in tags
        ],
    }


def definition_payload(metric_id, cfg, appkey):
    """POST /api/prism/metric/definition/batch/create 的请求体（title 传的是指标名）。"""
    return {"items": [{"metricId": str(metric_id), "definition": cfg["definition"], "appkey": appkey, "title": cfg["name"]}]}


def live_to_cfg(item, detail, tags, definition, appkey):
    """把线上的一条指标（列表项 + 详情 + 维度 + 口径）转换成指标对象。"""
    detail = detail if isinstance(detail, dict) else {}
    key = detail.get("scoutMetricKey") or {}
    base = key.get("baseKeys") or item.get("baseKeys") or {}
    metric_type = key.get("type") or item.get("type")
    channel = CHANNEL_BY_TYPE.get(metric_type)
    if channel is None:
        raise MetricError(f"暂不支持的上报通道类型 {metric_type!r}")
    config = detail.get("config") or {}
    raw_tags = []
    # 接口返回的顺序就是页面上的显示顺序（稳定，但不按 id 排序），照此导出才能抄出一样的维度顺序
    for tag in tags or []:
        name = str(tag.get("name") or "")
        raw_tags.append({
            "name": name.split(":", 1)[-1],
            "desc": tag.get("desc") or "",
            "type": tag.get("type") or "codec",
            "limit": tag.get("limit"),
            "mandatory": bool(tag.get("mandatory")),
        })
    raw = {
        "name": base.get(CHANNELS[channel]["key"]),
        "title": detail.get("title") or item.get("title"),
        "channel": channel,
        "project": base.get("f2s_project"),
        "definition": definition or "",
        "unit": config.get("metricUnit") or "",
        "aggMethods": config.get("aggMethods") or [],
        "aggSizes": [{"size": s.get("step"), "unit": s.get("unit")} for s in (config.get("aggSizes") or [])],
        "combineTags": config.get("combineTags") or [],
        "distinctCombineTags": config.get("distinctCombineTags") or [],
        "distinctTags": config.get("distinctTags") or [],
        "visType": config.get("visType") or "",
        "dyeing": bool(config.get("dyeing")),
        "valueWhenEmpty": config.get("valueWhenEmpty"),
        "maxValue": detail.get("valueMax"),
        "minValue": detail.get("valueMin"),
        "tags": raw_tags,
        "owners": detail.get("owners") or [],
    }
    cfg = normalize_metric(raw, f"线上指标 {item.get('id')}")
    cfg["source"] = {"appkey": appkey, "id": str(item.get("id"))}
    return cfg


def metric_to_export(cfg):
    """导出到文档的形态：与默认值相同的字段省略，读起来只保留有意义的信息。"""
    out = {"name": cfg["name"]}
    if cfg["title"] != cfg["name"]:
        out["title"] = cfg["title"]
    if cfg["channel"] != "owl":
        out["channel"] = cfg["channel"]
    if cfg["project"]:
        out["project"] = cfg["project"]
    for field in ("definition", "unit", "aggMethods", "aggSizes", "combineTags", "distinctCombineTags", "distinctTags"):
        if cfg[field] != DEFAULTS[field]:
            out[field] = copy.deepcopy(cfg[field])
    if cfg["tags"]:
        out["tags"] = []
        for tag in cfg["tags"]:
            item = {"name": tag["name"], "desc": tag["desc"], "limit": tag["limit"]}
            if tag["type"] != "codec":
                item["type"] = tag["type"]
            if tag["mandatory"]:
                item["mandatory"] = True
            out["tags"].append(item)
    if cfg["visType"] != "METRIC":
        out["visType"] = cfg["visType"]
    if cfg["dyeing"]:
        out["dyeing"] = True
    for field in LIMIT_FIELDS:
        if cfg[field] is not None:
            out[field] = cfg[field]
    if cfg["owners"]:
        out["owners"] = list(cfg["owners"])
    if cfg.get("source"):
        out["source"] = dict(cfg["source"])
    return out


def compare(doc_cfg, live_cfg, skip=()):
    """逐字段比较，返回不一致的 (字段, 文档值, 线上值) 列表。"""
    diffs = []
    for field in COMPARE_FIELDS:
        if field in skip:
            continue
        a, b = doc_cfg[field], live_cfg[field]
        if field == "aggMethods":
            same = sorted(a) == sorted(b)
        elif field == "aggSizes":
            same = sorted((s["size"], s["unit"]) for s in a) == sorted((s["size"], s["unit"]) for s in b)
        elif field in ("combineTags", "distinctCombineTags"):
            # 组与组之间不分先后；组内维度的顺序是否有含义没有确认过，按有含义处理
            same = sorted(tuple(g) for g in a) == sorted(tuple(g) for g in b)
        elif field == "tags":
            # 线上维度的先后由服务端决定（与提交顺序无关，实测），只按维度名对齐后比较
            live_by_name = {t["name"]: t for t in b}
            same = ({t["name"] for t in a} == set(live_by_name)
                    and all(_tag_key(t) == _tag_key(live_by_name[t["name"]]) for t in a))
        elif field == "definition":
            same = a.strip() == b.strip()
        elif field == "owners":
            # 负责人为空表示“应用时填当前登录人”，不代表要清空线上负责人
            same = not (a and b) or sorted(a) == sorted(b)
        else:
            same = a == b
        if not same:
            diffs.append((field, a, b))
    return diffs


def _tag_key(tag):
    return (tag["name"], tag["desc"].strip(), tag["type"], tag["limit"], tag["mandatory"])


def tag_change(doc_tags, live_tags):
    """判断维度的变化类型。

    返回 None（无变化）、"write"（新增或修改维度属性，可按页面行为提交全量维度）、
    "remove"（线上多出维度）。
    维度的先后不参与判断：线上顺序由服务端决定，与提交顺序无关（实测）。
    """
    doc_by_name = {_tag_key(t)[0]: _tag_key(t) for t in doc_tags}
    live_by_name = {_tag_key(t)[0]: _tag_key(t) for t in live_tags}
    if doc_by_name == live_by_name:
        return None
    if set(live_by_name) - set(doc_by_name):
        return "remove"
    return "write"


def size_text(sizes):
    return "、".join(f"{s['size']}{SIZE_LABELS.get(s['unit'], s['unit'])}" for s in sizes)


def tag_text(tag):
    """单个维度的可读形式，展示与差异说明共用。"""
    return f"{tag['name']}（{tag['desc']}，上限 {tag['limit']}{'，必选' if tag['mandatory'] else ''}）"


def describe_value(field, value):
    if field == "aggSizes":
        return size_text(value)
    if field == "tags":
        # 带上描述和上限：维度同名但描述或上限不同的情况很常见，只列名字看不出来差在哪
        return "[" + ", ".join(tag_text(t) for t in value) + "]"
    if field in ("combineTags", "distinctCombineTags"):
        return "[" + ", ".join("×".join(g) for g in value) + "]"
    if isinstance(value, str) and len(value) > 60:
        return value[:60] + "…"
    return json.dumps(value, ensure_ascii=False)


def show(cfg, indent="", pending_owner_hint=False):
    lines = [f"{indent}指标名：{cfg['name']}　显示名称：{cfg['title']}",
             f"{indent}通道：{CHANNELS[cfg['channel']]['label']}" + (
                 f"　所属项目：{cfg['project'] or '（未设置）'}" if cfg["channel"] == "owl" else ""),
             f"{indent}统计方式：{', '.join(cfg['aggMethods'])}　聚合粒度：{size_text(cfg['aggSizes'])}　单位：{cfg['unit'] or '无'}",
             f"{indent}口径：{cfg['definition'] or '（空）'}"]
    if cfg["tags"]:
        parts = []
        for tag in cfg["tags"]:
            parts.append(tag_text(tag))
        lines.append(f"{indent}维度：{'、'.join(parts)}")
    else:
        lines.append(f"{indent}维度：无")
    if cfg["combineTags"]:
        lines.append(f"{indent}筛选维度组合：{'、'.join('×'.join(g) for g in cfg['combineTags'])}")
    if cfg["distinctCombineTags"]:
        lines.append(f"{indent}去重维度组合：{'、'.join('×'.join(g) for g in cfg['distinctCombineTags'])}")
    if cfg["distinctTags"]:
        lines.append(f"{indent}非枚举维度：{'、'.join(cfg['distinctTags'])}")
    limits = ", ".join(f"{FIELD_LABELS[f]} {cfg[f]}" for f in LIMIT_FIELDS if cfg[f] is not None)
    if limits:
        lines.append(f"{indent}{limits}")
    owners = ", ".join(cfg["owners"]) or ("（未设置，应用时填当前登录人）" if pending_owner_hint else "（未设置）")
    lines.append(f"{indent}染色监控：{'开' if cfg['dyeing'] else '关'}　负责人：{owners}")
    return lines


# ---------------------------------------------------------------------------
# 文档（md / 学城）的解析与生成
# ---------------------------------------------------------------------------

def _entries_from_value(value, where):
    """把一个代码块的内容拆成 [(指标对象, 位置说明)] 和头部字段。"""
    if isinstance(value, dict) and "metrics" in value:
        header = {k: v for k, v in value.items() if k != "metrics"}
        unknown = sorted(set(header) - set(HEADER_ONLY_FIELDS) - set(METRIC_FIELDS))
        if unknown:
            _bad(where, f"文档头部有无法识别的字段 {unknown}")
        metrics = value["metrics"]
        if not isinstance(metrics, list) or not metrics:
            _bad(where, "metrics 应为非空数组")
        if any(not isinstance(m, dict) for m in metrics):
            _bad(where, "metrics 里的每一项都应为 JSON 对象")
        entries = []
        # 头部的公共字段下发给每个指标；appkey 只用于确定目标项目，不属于指标本身
        defaults = {k: v for k, v in header.items() if k not in HEADER_ONLY_FIELDS}
        for i, metric in enumerate(metrics, 1):
            merged = copy.deepcopy(defaults)
            merged.update(metric)
            entries.append((merged, f"{where} 第 {i} 个指标"))
        return entries, header
    if isinstance(value, dict) and "name" in value:
        return [(copy.deepcopy(value), where)], {}
    if isinstance(value, list) and value and all(isinstance(m, dict) for m in value):
        return [(copy.deepcopy(m), f"{where} 第 {i} 个指标") for i, m in enumerate(value, 1)], {}
    _bad(where, "内容应为单个指标对象、指标数组，或 {\"appkey\": ..., \"metrics\": [...]}")


def _looks_like_metric_doc(value):
    if isinstance(value, dict):
        return "name" in value or ("metrics" in value and isinstance(value["metrics"], list))
    return isinstance(value, list) and bool(value) and all(isinstance(m, dict) for m in value)


def extract_blocks(text):
    """取出文档里的 (语言, 内容)；优先取 raptor-metric 代码块，没有时回退到 json 代码块。"""
    blocks = [(m.group(2).lower(), m.group(3)) for m in FENCE_RE.finditer(text)]
    tagged = [b for b in blocks if b[0] == BLOCK_LANG]
    if tagged:
        return tagged
    return [b for b in blocks if b[0] == "json"]


def parse_doc(text, source):
    """解析文档，返回 {"appkey": 头部 appkey 或 None, "entries": [(指标对象, 位置)]}。"""
    appkey = None
    entries = []
    blocks = extract_blocks(text)
    if not blocks:
        raise MetricError(
            f"{source} 中没有找到指标配置代码块。请在文档中放入语言标记为 {BLOCK_LANG} 的代码块，例如：\n"
            f"```{BLOCK_LANG}\n{{\"appkey\": \"FE_xxx\", \"metrics\": [{{\"name\": \"XxxRate\", \"aggMethods\": [\"COUNT\", \"AVG\"]}}]}}\n```")
    for i, (lang, body) in enumerate(blocks, 1):
        where = f"第 {i} 个代码块"
        try:
            value = json.loads(body)
        except ValueError as e:
            raise MetricError(f"{source} {where} 不是合法的 JSON：{e}")
        if lang != BLOCK_LANG and not _looks_like_metric_doc(value):
            continue
        block_entries, header = _entries_from_value(value, where)
        if "appkey" in header:
            value_appkey = _as_str(header["appkey"], "appkey", where)
            if appkey is not None and appkey != value_appkey:
                _bad(where, f"头部 appkey 为 {value_appkey}，与其他代码块的 {appkey} 不一致")
            appkey = value_appkey
        entries.extend(block_entries)
    if not entries:
        raise MetricError(f"{source} 中没有指标配置代码块（语言标记 {BLOCK_LANG}，或内容为指标对象的 json 代码块）")
    return {"appkey": appkey, "entries": entries}


def build_doc(metrics, appkey=None):
    if appkey:
        return {"appkey": appkey, "metrics": [metric_to_export(c) for c in metrics]}
    if len(metrics) == 1:
        return metric_to_export(metrics[0])
    return {"metrics": [metric_to_export(c) for c in metrics]}


def render_block(doc):
    return f"```{BLOCK_LANG}\n{json.dumps(doc, ensure_ascii=False, indent=2)}\n```"


def render_markdown(doc):
    comment = f"<!-- Raptor 自定义指标配置：用 raptor-fe-metric-config skill 的 preview / apply / verify 读取，修改后请先 preview -->"
    return f"{comment}\n\n{render_block(doc)}\n"


def load_km(url):
    """读取学城文档的 Markdown 正文。"""
    content_id = None
    for pattern in KM_ID_RES:
        m = pattern.search(url)
        if m:
            content_id = m.group(1)
            break
    if not content_id:
        raise MetricError("无法从学城链接中解析出文档 ID：请提供 https://km.sankuai.com/collabpage/<数字ID> 或 /wiki/<数字ID> 形式的链接")
    if not shutil.which("oa-skills"):
        raise MetricError("未找到 oa-skills 命令，无法读取学城文档；请把文档内容保存为本地 md 文件后重试")
    fd, tmp = tempfile.mkstemp(suffix=".md")
    os.close(fd)
    errors = []
    try:
        # 原生 MD 文档（type=7）用 getMarkdownDocument，正文是纯 Markdown，写回也走同一条命令；
        # 普通富文本文档只能用 getSimpleMarkdown 读取
        for command in ("getMarkdownDocument", "getSimpleMarkdown"):
            try:
                proc = subprocess.run(["oa-skills", "citadel", command, "--contentId", content_id, "--output", tmp],
                                      capture_output=True, text=True, timeout=60)
            except subprocess.TimeoutExpired:
                raise MetricError("读取学城文档超时")
            if proc.returncode == 0:
                with open(tmp, encoding="utf-8") as f:
                    content = f.read()
                if content.strip():
                    return content, f"学城文档 {content_id}"
                errors.append(f"{command}：正文为空")
            else:
                errors.append(f"{command}：{(proc.stderr or proc.stdout).strip()[:200]}")
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    raise MetricError("读取学城文档失败：" + "；".join(errors))


def load_text(ref):
    if ref == "-":
        return sys.stdin.read(), "标准输入"
    if KM_URL_RE.search(ref):
        return load_km(ref)
    path = os.path.expanduser(ref)
    if not os.path.isfile(path):
        raise MetricError(f"文件不存在：{path}")
    with open(path, encoding="utf-8") as f:
        return f.read(), path


# ---------------------------------------------------------------------------
# 浏览器通道：在已登录的 Raptor 页面内发请求
# ---------------------------------------------------------------------------

# 在页面内执行的脚本。__JOB__ 会被替换成任务对象。
# 请求头与页面自身发出的请求一致；鉴权依赖浏览器的 SSO 登录态 Cookie。
_PAGE_JS = r"""
(async () => {
  if (location.origin !== '__ORIGIN__') {
    return JSON.stringify({ok: false, error: 'NOT_RAPTOR', message: '当前标签页不是 Raptor 页面'});
  }
  const job = __JOB__;
  const headers = {
    'M-APPKEY': 'fe_cat-fe-static',
    'M-TRACEID': String(Date.now()) + String(Math.floor(Math.random() * 1000000)),
    'Content-Type': 'application/json',
    'X-Requested-With': 'XMLHttpRequest'
  };
  const request = async (method, url, body) => {
    const options = {method, credentials: 'include', headers};
    if (body !== undefined) options.body = body;
    const resp = await fetch(url, options);
    const text = await resp.text();
    let json = null;
    try { json = JSON.parse(text); } catch (e) {}
    return {status: resp.status, json, text: text.slice(0, 400)};
  };
  const get = (url) => request('GET', url);
  const post = (url, body) => request('POST', url, JSON.stringify(body));
  // /scout/api/* 出错时可能 code 仍是 10000，但 result 里带有 HTTP 状态码
  const scoutOk = (j) => !!j && j.code === 10000 && j.success === true &&
    !(j.result && typeof j.result === 'object' && !Array.isArray(j.result) && j.result.status >= 400);
  const prismOk = (j) => !!j && j.error === null && j.data !== undefined;

  const admin = await get('/scout/api/access/isAdmin');
  if (!scoutOk(admin.json)) {
    return JSON.stringify({ok: false, error: 'NOT_LOGIN', message: 'Raptor 登录态失效或当前账号无权访问，请在浏览器中重新登录 Raptor',
      httpStatus: admin.status, sample: admin.text});
  }
  const user = localStorage.getItem('userMis') ||
    (document.cookie.split(';').map(s => s.trim()).find(s => s.startsWith('misId=')) || '').split('=')[1] || '';

  if (job.kind === 'read') {
    const list = await get('/scout/api/metrics/querybyAppkey?appkey=' + encodeURIComponent(job.appkey) + '&limit=10000&offset=0&match=');
    if (!scoutOk(list.json)) {
      return JSON.stringify({ok: false, error: 'READ_FAILED', message: '读取指标列表失败', httpStatus: list.status, sample: list.text});
    }
    // 只读取工具管理的两类指标（OWL / Babel 自定义指标）的详情；项目下往往还有大量系统内置指标，全部读取会让返回内容超过 catdesk 的输出上限而被截断
    const types = job.types || ['FE_METRIC', 'PERF_CUSTOM'];
    const all = (list.json.result && list.json.result.items) || [];
    const items = all.filter(it => types.includes(it.type)).map(it => Object.assign({}, it, {id: String(it.id)}));
    const skipped = all.filter(it => !types.includes(it.type));
    const wanted = new Set(job.ids || []);
    const needDetail = items.length <= 60 || wanted.size > 0;
    const details = {}, tags = {};
    for (const it of items) {
      if (!needDetail || (wanted.size > 0 && !wanted.has(it.id))) continue;
      const d = await get('/scout/api/metrics/queryDetail?type=' + encodeURIComponent(it.type) + '&metricIds=' + it.id);
      details[it.id] = d.status === 200 ? d.json : {httpStatus: d.status, text: d.text};
      // 维度保存后立刻查询，偶尔会返回非数组的结果，这里重试几次
      let tagJson = null;
      for (let i = 0; i < 4; i++) {
        const r = await post('/scout/api/tags/query', {mixMetricId: it.id});
        tagJson = r.json;
        if (scoutOk(tagJson) && Array.isArray(tagJson.result)) break;
        await new Promise(resolve => setTimeout(resolve, 1200));
      }
      tags[it.id] = tagJson;
    }
    const defs = await get('/api/prism/metric/definition/list?appkey=' + encodeURIComponent(job.appkey));
    const appkeyDetail = (await get('/scout/api/appkey/queryDetail?appkey=' + encodeURIComponent(job.appkey))).json;
    const projects = user ? (await get('/scout/api/appkey/queryWeb?mis=' + encodeURIComponent(user))).json : null;
    // 只保留用得到的字段，控制返回体积
    const slim = (d) => { if (!d || !d.result) return d; const r = d.result; return {code: d.code, success: d.success, result: {
      id: r.id, title: r.title, owners: r.owners, creator: r.creator, updater: r.updater, updateTime: r.updateTime,
      valueMin: r.valueMin, valueMax: r.valueMax, scoutMetricKey: r.scoutMetricKey, config: r.config}}; };
    const slimProjects = (projects && projects.result) ? projects.result.map(p => ({appkey: p.appkey, title: p.title, owners: p.owners, extraMap: p.extraMap, id: p.id})) : projects;
    return JSON.stringify({ok: true, user, items, total: list.json.result.total, otherTypes: [...new Set(skipped.map(it => it.type))],
      details: Object.fromEntries(Object.entries(details).map(([k, v]) => [k, v && v.result ? slim(v) : v])), tags, definitions: defs.json,
      appkeyDetail: appkeyDetail && appkeyDetail.result ? Object.assign({}, appkeyDetail, {result: slim(appkeyDetail)}) : appkeyDetail,
      projects: slimProjects});
  }

  if (job.kind === 'steps') {
    const results = [];
    let newId = null;
    for (const st of job.steps) {
const fill = (v) => typeof v === 'string' ? v.split('__NEW_ID__').join(String(newId)) :
Array.isArray(v) ? v.map(fill) : (v && typeof v === 'object') ?
Object.fromEntries(Object.entries(v).map(([k, x]) => [k, fill(x)])) : v;
const name = fill(st.name);
let result;
try {
if (st.needsNewId && newId === null) {
result = {name, ok: false, error: '新建指标后没有拿到指标 ID，已停止后续步骤'};
} else {
// 请求体保持为对象，由 post 负责序列化；这里不能再转成字符串，否则会被双重序列化
const r = st.method === 'GET' ? await get(fill(st.url)) : await post(fill(st.url), st.body == null ? null : fill(st.body));
          const ok = st.api === 'prism' ? prismOk(r.json) : scoutOk(r.json);
          result = {name, ok, httpStatus: r.status, json: r.json, text: r.text};
          if (ok && st.captureId && newId === null && r.json && r.json.result && r.json.result.id != null) {
            newId = String(r.json.result.id);
          }
        }
      } catch (e) {
        result = {name, ok: false, error: String(e)};
      }
      results.push(result);
      if (!result.ok) break;
    }
    const ok = results.length > 0 && results.length === job.steps.length && results.every(r => r.ok);
    return JSON.stringify({ok, newId, results});
  }
  return JSON.stringify({ok: false, error: 'UNKNOWN_JOB', message: '未知的任务类型'});
})()
"""


class BrowserBridge:
    """通过 catdesk browser-action 在 Raptor 页面内执行脚本。"""

    def __init__(self):
        self._catdesk = shutil.which("catdesk")
        if not self._catdesk:
            raise MetricError("未找到 catdesk 命令，无法访问 Raptor；请在 CatPaw 中运行")

    def _action(self, payload):
        cmd = [self._catdesk, "browser-action", json.dumps(payload, ensure_ascii=False)]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            raise MetricError("catdesk browser-action 执行超时")
        out = (proc.stdout or "").strip()
        try:
            data = json.loads(out)
        except ValueError:
            raise MetricError(f"catdesk 返回的内容不是完整的 JSON（可能是返回内容过大被截断）：{(out or proc.stderr)[-300:]}")
        if not data.get("success"):
            raise MetricError(f"catdesk browser-action 执行失败：{json.dumps(data.get('error') or data, ensure_ascii=False)[:300]}")
        return data.get("data") or {}

    def _active_url(self):
        tabs = self._action({"action": "tab_list"}).get("tabs") or []
        active = next((t for t in tabs if t.get("active")), None)
        return str(active.get("url") or "") if active else ""

    def ensure_page(self):
        """保证当前标签页是 Raptor：优先切到已打开的 Raptor 标签页，不去改动用户正在看的其他页面。"""
        if self._active_url().startswith(ORIGIN + "/"):
            return
        tabs = self._action({"action": "tab_list"}).get("tabs") or []
        raptor = next((t for t in tabs if str(t.get("url") or "").startswith(ORIGIN + "/")), None)
        if raptor is not None:
            self._action({"action": "tab_switch", "index": raptor["index"]})
        else:
            self._action({"action": "tab_new", "url": ORIGIN + "/"})

    def run(self, job):
        """执行一个任务并返回结果对象。标签页刚被唤醒时脚本可能早于页面加载执行，所以遇到这种情况会重试。"""
        script = _PAGE_JS.replace("__ORIGIN__", ORIGIN).replace("__JOB__", json.dumps(job, ensure_ascii=False))
        result = None
        for attempt in range(4):
            if attempt:
                time.sleep(1.5)
            data = self._action({"action": "evaluate", "script": script})
            result = data.get("result")
            if not isinstance(result, str):
                raise MetricError(f"页面脚本没有返回结果：{json.dumps(data, ensure_ascii=False)[:300]}")
            try:
                parsed = json.loads(result)
            except ValueError:
                raise MetricError(f"页面脚本返回了无法解析的内容：{result[:300]}")
            if parsed.get("error") != "NOT_RAPTOR":
                return parsed
            if attempt == 0:
                self.ensure_page()
        return parsed


# ---------------------------------------------------------------------------
# 线上数据的读取
# ---------------------------------------------------------------------------

def read_appkey(bridge, appkey, ids=None):
    """读取一个项目下的指标列表，以及每个指标的详情、维度、口径。"""
    job = {"kind": "read", "appkey": appkey}
    if ids:
        job["ids"] = [str(i) for i in ids]
    data = bridge.run(job)
    if not data.get("ok"):
        raise MetricError(data.get("message") or "读取线上指标失败")
    return data


def _prism_ok(json_body):
    return isinstance(json_body, dict) and json_body.get("error") is None and json_body.get("data") is not None


def snapshot(read, appkey):
    """把 read_appkey 的结果整理成 {(通道, 指标名): {"item", "cfg", "base_keys"}}，解析不了的记到 errors。"""
    snap, errors = {}, []
    details = read.get("details") or {}
    all_tags = read.get("tags") or {}
    definitions = {}
    for d in (_prism_ok(read.get("definitions")) and read["definitions"].get("data")) or []:
        definitions[str(d.get("metricId"))] = d.get("definition") or ""
    for item in read.get("items") or []:
        mid = str(item.get("id"))
        try:
            detail = details.get(mid)
            if not isinstance(detail, dict) or not isinstance(detail.get("result"), dict):
                raise MetricError(f"读取指标详情失败（{json.dumps(detail, ensure_ascii=False)[:200] if detail is not None else '无返回'}）")
            tags_json = all_tags.get(mid)
            if not isinstance(tags_json, dict) or not isinstance(tags_json.get("result"), list):
                raise MetricError("读取维度失败")
            cfg = live_to_cfg(item, detail["result"], tags_json["result"], definitions.get(mid, ""), appkey)
            snap[(cfg["channel"], cfg["name"])] = {
                "item": item,
                "cfg": cfg,
                "base_keys": dict((detail["result"].get("scoutMetricKey") or {}).get("baseKeys") or item.get("baseKeys") or {}),
            }
        except MetricError as e:
            errors.append(f"指标 {mid}（{item.get('title')}）：{e}")
    return snap, errors


def find_live(snap, cfg):
    """按通道 + 指标名在线上找同名指标；同名但通道不同的情况直接报错。"""
    found = snap.get((cfg["channel"], cfg["name"]))
    if found:
        return found
    for (channel, name), value in snap.items():
        if name == cfg["name"]:
            raise MetricError(f"{cfg['name']}：线上已存在同名指标，但上报通道是 {CHANNELS[channel]['label']}，与文档不一致，请人工确认")
    return None


def select_entries(doc, args):
    entries = doc["entries"]
    if getattr(args, "name", None):
        wanted = set(args.name)
        entries = [(raw, where) for raw, where in entries if isinstance(raw, dict) and raw.get("name") in wanted]
        missing = wanted - {raw.get("name") for raw, _ in entries}
        if missing:
            raise MetricError(f"文档中没有这些指标：{sorted(missing)}")
    return entries


def resolve_target(doc, args):
    """确定目标项目，并返回推导“所属项目”的函数。

    文档头部写的是哪个项目，默认就应用到哪个项目；用 --appkey 指定别的项目即“复制到另一个项目”，
    此时所属项目按新项目推导（所属项目创建后不可修改，抄错无法补救）。
    """
    header = doc.get("appkey")
    override = getattr(args, "appkey", None)
    if override and header and override != header:
        print(f"提示：文档来自 {header}，本次应用到 {override}（复制到另一个项目），所属项目将按 {override} 推导", file=sys.stderr)
    appkey = override or header
    if not appkey:
        raise MetricError("文档头部没有 appkey，请用 --appkey 指定要应用到的项目（形如 FE_xxx）")
    project_override = getattr(args, "project", None)
    source_appkeys = {raw.get("source", {}).get("appkey") for raw, _ in doc["entries"] if isinstance(raw.get("source"), dict)}

    def resolve(project, source_appkey=None):
        if project_override is not None:
            return project_override or None
        if source_appkey and source_appkey != appkey:
            return derive_project(appkey)
        return project or derive_project(appkey)

    return appkey, resolve, source_appkeys


# ---------------------------------------------------------------------------
# 应用计划
# ---------------------------------------------------------------------------

def _step(name, method, url, body=None, api="scout", capture_id=False, needs_new_id=False):
    return {"name": name, "method": method, "url": url, "body": body, "api": api,
            "captureId": capture_id, "needsNewId": needs_new_id}


def plan_one(cfg, live, appkey, user):
    """根据文档配置与线上现状，决定一个指标要做什么。live 为 None 表示线上不存在。"""
    plan = {"cfg": cfg, "doc": cfg, "action": "一致", "descs": [], "notes": [], "steps": [], "skip": []}
    if live is None:
        plan["action"] = "新建"
        plan["steps"].append(_step("保存指标", "POST", "/scout/api/metrics/save", save_payload(cfg, appkey, None, None, user), capture_id=True))
        if cfg["tags"]:
            plan["steps"].append(_step(f"保存维度（{len(cfg['tags'])} 个）", "POST", "/scout/api/tags/save", tags_payload("__NEW_ID__", cfg["tags"]), needs_new_id=True))
        if cfg["definition"]:
            plan["steps"].append(_step("保存口径", "POST", "/api/prism/metric/definition/batch/create", definition_payload("__NEW_ID__", cfg, appkey), api="prism", needs_new_id=True))
        if any(cfg[f] is not None for f in LIMIT_FIELDS):
            # 页面新建时不提交上下限，上下限是在之后的编辑里设置的，所以这里补一次编辑保存
            keys = {CHANNELS[cfg["channel"]]["key"]: cfg["name"]}
            if cfg["channel"] == "owl" and cfg["project"]:
                keys["f2s_project"] = cfg["project"]
            plan["steps"].append(_step("补写上下限（编辑保存）", "POST", "/scout/api/metrics/save", save_payload(cfg, appkey, "__NEW_ID__", keys, user), needs_new_id=True))
            plan["notes"].append("上下限通过“新建后再编辑一次”写入（已真实执行验证过），请留意回读结果")
        return plan

    item, live_cfg, base_keys = live["item"], live["cfg"], live["base_keys"]
    mid = str(item["id"])
    plan["live"] = live
    diffs = compare(cfg, live_cfg)
    if not diffs:
        return plan
    changed = [f for f, _, _ in diffs]
    manual = []
    if "project" in changed:
        plan["skip"].append("project")
        manual.append(f"所属项目线上为 {live_cfg['project'] or '（未设置）'}，文档为 {cfg['project'] or '（未设置）'}；该字段创建后不可修改，保持线上值")
    if "definition" in changed and not cfg["definition"]:
        plan["skip"].append("definition")
        manual.append("线上已有指标口径而文档为空；没有删除口径的接口，保留线上口径")
    save_fields = [f for f in changed if f in SAVE_FIELDS or (f == "owners" and cfg["owners"])]
    locked = [f for f in ("combineTags", "distinctCombineTags") if f in changed]
    if locked:
        # 实测：已有指标的筛选/去重维度组合无法通过保存接口修改（接口返回成功但线上不变），
        # 所以不提交这两项的文档值，保持线上值并交给人工在页面上修改
        plan["skip"].extend(locked)
        manual.append(f"{'、'.join(FIELD_LABELS[f] for f in locked)}在已有指标上无法通过保存接口修改"
                      "（实测接口返回成功但线上不变），保持线上值；如需修改请在页面上操作")
        cfg = dict(cfg, **{f: copy.deepcopy(live_cfg[f]) for f in locked})
        plan["cfg"] = cfg
        save_fields = [f for f in save_fields if f not in locked]
    save_step = (_step("保存指标", "POST", "/scout/api/metrics/save", save_payload(cfg, appkey, mid, base_keys, user)) if save_fields else None)
    save_desc = "保存指标：" + "、".join(FIELD_LABELS[f] for f in save_fields) if save_fields else None
    tag_kind = tag_change(cfg["tags"], live_cfg["tags"])
    if tag_kind == "write":
        added = [t["name"] for t in cfg["tags"] if t["name"] not in {x["name"] for x in live_cfg["tags"]}]
        text = "新增维度 " + "、".join(added) if added and len(added) == len(cfg["tags"]) - len(live_cfg["tags"]) else "新增或修改维度"
        # 维度必须先于指标保存：筛选/去重维度组合里可能引用本次新增的维度，
        # 实测反过来会被服务端拒绝（code 10001“索引配置中包含不存在的tag”）
        plan["steps"].append(_step(f"保存维度（{text}）", "POST", "/scout/api/tags/save", tags_payload(mid, cfg["tags"])))
        plan["descs"].append("保存维度：" + text)
    elif tag_kind == "remove":
        extra = [x["name"] for x in live_cfg["tags"] if x["name"] not in {t["name"] for t in cfg["tags"]}]
        # 被筛选/去重维度组合引用的维度不能删：已有指标的维度组合无法通过保存接口修改
        used = {n for group in (live_cfg["combineTags"] or []) + (live_cfg["distinctCombineTags"] or []) for n in group or []}
        blocked = [n for n in extra if n in used]
        if blocked:
            manual.append(f"线上多出的维度 {blocked} 被筛选/去重维度组合引用，无法删除（维度组合在已有指标上无法修改），请人工确认")
            extra = [n for n in extra if n not in blocked]
        for n in extra:
            plan["steps"].append(_step(f"删除维度 {n}", "GET", f"/scout/api/tags/delete?metricId={mid}&tagName={urllib.parse.quote(n)}"))
            plan["descs"].append(f"删除维度 {n}（不可恢复）")
        # 既删除维度又新增/修改其他维度时，剩余维度仍按页面行为全量提交
        remaining = {_tag_key(x)[0] for x in live_cfg["tags"] if x["name"] not in extra}
        if extra and {_tag_key(t)[0] for t in cfg["tags"]} != remaining:
            plan["steps"].append(_step("保存维度（修改维度）", "POST", "/scout/api/tags/save", tags_payload(mid, cfg["tags"])))
            plan["descs"].append("保存维度：修改维度")
    if save_step:
        plan["steps"].append(save_step)
        plan["descs"].append(save_desc)
    if "definition" in changed and cfg["definition"]:
        plan["steps"].append(_step("保存口径", "POST", "/api/prism/metric/definition/batch/create", definition_payload(mid, cfg, appkey), api="prism"))
        plan["descs"].append("保存口径")
    plan["notes"].extend(manual)
    plan["action"] = "更新" if plan["steps"] else ("需人工处理" if manual else "一致")
    return plan


def _print_plan(plans, appkey, user):
    counts = {}
    for plan in plans:
        counts[plan["action"]] = counts.get(plan["action"], 0) + 1
    print(f"目标项目：{appkey}　当前登录人：{user}")
    for i, plan in enumerate(plans, 1):
        cfg = plan["cfg"]
        print(f"\n[{i}] {cfg['name']}　——　{plan['action']}")
        for line in show(cfg, indent="      "):
            print(line)
        if plan.get("live"):
            print(f"      线上指标 ID：{plan['live']['item']['id']}")
        for field, doc_value, live_value in compare(plan["doc"], plan["live"]["cfg"]) if plan.get("live") else []:
            keep = "（文档值不会被写入，保持线上值）" if field in plan["skip"] else ""
            print(f"      差异·{FIELD_LABELS[field]}：文档 {describe_value(field, doc_value)}　｜　线上 {describe_value(field, live_value)}{keep}")
        for desc in plan["descs"]:
            print(f"      将执行：{desc}")
        for note in plan["notes"]:
            print(f"      注意：{note}")
    print("\n汇总：" + "，".join(f"{k} {v} 个" for k, v in counts.items()) if counts else "没有需要处理的指标")


def _run_steps(bridge, plan, label):
    result = bridge.run({"kind": "steps", "steps": plan["steps"]})
    results = result.get("results") or []
    if not result.get("ok"):
        done = [r["name"] for r in results if r.get("ok")]
        failed = results[-1] if results else {}
        detail = failed.get("error") or failed.get("text") or json.dumps(failed.get("json"), ensure_ascii=False)
        if "已存在相同的指标" in detail or "无当前appkey下指标修改权限" in detail:
            hint = ("。重名校验按指标名（不是显示名称）进行，已删除的指标留下的记录也会占用指标名；"
                    "如果是刚删除的指标，请换一个指标名") if "已存在相同的指标" in detail else \
                "。当前登录人不是目标项目的负责人，请让项目负责人把自己加进去，或请负责人代为执行"
            detail += hint
        raise MetricError(
            f"{label} 在“{failed.get('name', '未知步骤')}”这一步失败：{detail}\n"
            f"该指标之前已成功的步骤：{done or '无'}。失败后不会自动回滚，请核对线上状态。")
    return result


def _after_check(bridge, appkey, written):
    """写入后回读线上配置，与文档逐字段比对。

    最多读三次（间隔 2s、2s、4s），只要还有不一致就再读一次，应对保存后短时间读不到最新数据的情况；
    返回最后一次读取时仍然不一致的项。
    """
    problems = []
    for attempt in range(3):
        time.sleep(2 if attempt < 2 else 4)
        snap, errors = snapshot(read_appkey(bridge, appkey), appkey)
        problems = list(errors)
        for item in written:
            cfg, skip = item["cfg"], item["skip"]
            found = None
            try:
                found = find_live(snap, cfg)
            except MetricError as e:
                problems.append(str(e))
            if found is None:
                problems.append(f"{cfg['name']}：写入后在线上没有找到")
            elif str(found["item"]["id"]) != str(item["id"]):
                problems.append(f"{cfg['name']}：写入后按名称找到的是另一个指标 ID {found['item']['id']}")
            else:
                for field, doc_value, live_value in compare(cfg, found["cfg"], skip=skip):
                    problems.append(f"{cfg['name']}：{FIELD_LABELS[field]} 文档为 {describe_value(field, doc_value)}，线上为 {describe_value(field, live_value)}")
        # 保存后短时间内可能读不到最新数据（列表延迟、维度查询返回异常），有异常就等一会儿再读一次
        if not problems or attempt == 2:
            break
    return problems


# ---------------------------------------------------------------------------
# 子命令
# ---------------------------------------------------------------------------

def cmd_list(args):
    bridge = BrowserBridge()
    read = read_appkey(bridge, args.appkey)
    snap, errors = snapshot(read, args.appkey)
    if args.json:
        print(json.dumps({"user": read.get("user"), "items": read.get("items"), "details": read.get("details"),
                          "tags": read.get("tags"), "errors": errors}, ensure_ascii=False, indent=2))
        return EXIT_ERROR if errors else EXIT_OK
    items = read.get("items") or []
    others = [t or "未知" for t in read.get("otherTypes") or []]
    print(f"项目 {args.appkey} 的自定义指标 {len(items)} 个（平台全部指标 {read.get('total', len(items))} 个，其余为{'、'.join(others) or '其他'}类型，不在此列出；当前登录人：{read.get('user') or '未知'}）")
    by_id = {str(v["item"]["id"]): v["cfg"] for v in snap.values()}
    for item in read.get("items") or []:
        channel = CHANNEL_BY_TYPE.get(item.get("type"))
        name = (item.get("baseKeys") or {}).get(CHANNELS[channel]["key"]) if channel else ""
        print(f"\nID {item['id']}　{item.get('title')}　类型：{item.get('type')}" + (f"　指标名：{name}" if name else ""))
        if str(item["id"]) in by_id:
            for line in show(by_id[str(item["id"])], indent="    "):
                print(line)
        else:
            reason = next((e for e in errors if e.startswith(f"指标 {item['id']}（")), "未知原因")
            print(f"    （无法解析：{reason}）")
    return EXIT_OK


def cmd_export(args):
    bridge = BrowserBridge()
    read = read_appkey(bridge, args.appkey)
    snap, errors = snapshot(read, args.appkey)
    wanted_ids = {str(i) for i in (args.id or [])}
    wanted_names = set(args.name or [])
    filtered = bool(wanted_ids or wanted_names)
    metrics = [v["cfg"] for v in snap.values()
               if (not wanted_ids or str(v["item"]["id"]) in wanted_ids)
               and (not wanted_names or v["cfg"]["name"] in wanted_names)]
    missing = (wanted_ids - {str(v["item"]["id"]) for v in snap.values()}) | (wanted_names - {c["name"] for c in metrics})
    if missing:
        raise MetricError(f"项目 {args.appkey} 下没有找到：{sorted(missing)}")
    if not metrics:
        raise MetricError(f"项目 {args.appkey} 下没有可导出的自定义指标" + (f"；无法解析的指标：{errors}" if errors else ""))
    # 按线上列表的顺序输出
    order = {str(item["id"]): i for i, item in enumerate(read.get("items") or [])}
    metrics.sort(key=lambda c: order.get(c["source"]["id"], 0))
    doc = build_doc(metrics, appkey=args.appkey)
    skipped = errors if not filtered else []
    if args.out:
        path = os.path.expanduser(args.out)
        content = (json.dumps(doc, ensure_ascii=False, indent=2) + "\n") if path.endswith(".json") else render_markdown(doc)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"已导出 {len(metrics)} 个指标到 {path}")
    else:
        print(render_markdown(doc))
    if skipped:
        print(f"以下指标无法解析，未导出：{skipped}", file=sys.stderr)
    return EXIT_OK


def cmd_preview(args):
    text, source = load_text(args.file)
    doc = parse_doc(text, source)
    entries = select_entries(doc, args)
    appkey = args.appkey or doc.get("appkey")

    def resolve(project, source_appkey=None):
        # 预览不联网，按文档里的目标项目推导，规则与 apply 一致
        if args.project:
            return args.project
        if source_appkey and source_appkey != appkey:
            return derive_project(appkey)
        return project or derive_project(appkey)

    cfgs = effective_metrics(entries, resolve)
    derived = derive_project(appkey) if appkey else None
    print(f"来源：{source}" + (f"　目标项目：{appkey}" if appkey else "　目标项目：未指定（只按文档内容预览）"))
    for i, cfg in enumerate(cfgs, 1):
        print(f"\n[{i}]")
        for line in show(cfg, indent="    ", pending_owner_hint=True):
            print(line)
        if args.payload:
            print("    新建时将提交的请求体：")
            print("    POST /scout/api/metrics/save")
            print("    " + json.dumps(save_payload(cfg, appkey or "<appkey>", None, None, "<当前登录人>"), ensure_ascii=False))
            if cfg["tags"]:
                print("    POST /scout/api/tags/save")
                print("    " + json.dumps(tags_payload("<新建的指标ID>", cfg["tags"]), ensure_ascii=False))
            if cfg["definition"]:
                print("    POST /api/prism/metric/definition/batch/create")
                print("    " + json.dumps(definition_payload("<新建的指标ID>", cfg, appkey or "<appkey>"), ensure_ascii=False))
    for cfg in cfgs:
        if derived and cfg["channel"] == "owl" and cfg["project"] != derived and not args.project:
            print(f"\n注意：{cfg['name']} 的所属项目为 {cfg['project']}，与目标项目 {appkey} 对应的 {derived} 不一致。"
                  f"所属项目创建后不可修改；如果要按目标项目推导，请删掉该指标的 project 字段。")
    return EXIT_OK


def _prepare(args, entries, resolve, user, snap):
    """把文档里的指标变成待应用的配置。文档没写的字段，线上已存在时沿用线上值，避免误改。"""
    cfgs = effective_metrics(entries, resolve, user)
    for (raw, _), cfg in zip(entries, cfgs):
        live = find_live(snap, cfg)
        if live is None:
            continue
        if not raw.get("owners"):
            cfg["owners"] = list(live["cfg"]["owners"])
        if raw.get("project") is None and cfg["channel"] == "owl":
            cfg["project"] = live["cfg"]["project"]
    return cfgs


def cmd_apply(args):
    text, source = load_text(args.file)
    doc = parse_doc(text, source)
    entries = select_entries(doc, args)
    appkey, resolve, _ = resolve_target(doc, args)
    bridge = BrowserBridge()
    bridge.ensure_page()
    read = read_appkey(bridge, appkey)
    user = read.get("user") or ""
    detail = read.get("appkeyDetail")
    if not (isinstance(detail, dict) and detail.get("code") == 10000):
        raise MetricError(f"无法读取项目 {appkey} 的信息，请确认 appkey 是否正确、当前账号是否有权限")
    snap, errors = snapshot(read, appkey)
    if errors:
        print(f"提示：以下线上指标无法解析，比对时已忽略：{errors}", file=sys.stderr)
    cfgs = _prepare(args, entries, resolve, user, snap)
    derived = derive_project(appkey)
    plans = []
    for cfg in cfgs:
        if cfg["channel"] == "owl" and cfg["project"] != derived and not args.project:
            print(f"提示：{cfg['name']} 的所属项目为 {cfg['project']}，与目标项目 {appkey} 对应的 {derived} 不一致；"
                  f"所属项目创建后不可修改，请确认这是有意为之", file=sys.stderr)
        plans.append(plan_one(cfg, find_live(snap, cfg), appkey, user))
    print(f"来源：{source}")
    _print_plan(plans, appkey, user)
    todo = [p for p in plans if p["steps"]]
    manual = [p for p in plans if p["notes"]]
    owners = (detail.get("result") or {}).get("owners") or []
    if todo and user and owners and user not in owners:
        # 实测：不在负责人名单里时保存被拒绝（无当前appkey下指标修改权限）；演练阶段只读接口都正常，所以要提前提示
        print(f"提示：当前登录人 {user} 不在项目 {appkey} 的负责人名单中（{'、'.join(owners)}），"
              f"写入很可能被平台拒绝（无当前appkey下指标修改权限）。请先让负责人把 {user} 加为项目负责人，或请负责人代为执行",
              file=sys.stderr)
    if any(p["action"] == "新建" for p in todo) and appkey.endswith("_system"):
        # 实测：带 _system 后缀的 appkey 下是平台的系统指标，各自定义指标都放在不带后缀的同名 appkey 下，旧的 custom_key 页面也只读后者
        print(f"提示：{appkey} 带 _system 后缀，这类 appkey 下通常只有平台的系统指标，自定义指标一般放在不带后缀的 "
              f"{appkey[:-len('_system')]} 下，旧的 custom_key 页面也只显示后者。请和用户确认目标 appkey 没有选错", file=sys.stderr)
    if not args.yes:
        print("\n当前为演练，没有写入线上。确认以上计划无误后，加 --yes 执行。")
        return EXIT_OK
    if not todo:
        print("\n没有需要写入线上的内容。")
        return EXIT_MANUAL if manual else EXIT_OK
    written = []
    for plan in todo:
        cfg = plan["cfg"]
        print(f"\n→ {cfg['name']}：{plan['action']}")
        result = _run_steps(bridge, plan, f"指标 {cfg['name']}")
        mid = result.get("newId") or (str(plan["live"]["item"]["id"]) if plan.get("live") else None)
        if not mid:
            raise MetricError(f"指标 {cfg['name']} 的请求已成功，但没有拿到指标 ID，无法回读核对；请到页面上确认")
        print("  已完成：" + "、".join(r["name"] for r in result["results"]) + f"（指标 ID {mid}）")
        written.append({"cfg": cfg, "id": mid, "skip": plan["skip"]})
    problems = _after_check(bridge, appkey, written)
    if problems:
        print("\n写入后回读线上，发现以下不一致：")
        for problem in problems:
            print(f"  - {problem}")
        print("已写入的指标 ID：" + "、".join(f"{w['id']}（{w['cfg']['name']}）" for w in written))
        return EXIT_WRITE
    print("\n写入完成，已回读线上配置并与文档逐字段核对一致：" + "、".join(f"{w['id']}（{w['cfg']['name']}）" for w in written))
    if manual:
        print("\n以下内容没有自动处理，需要人工确认：")
        for plan in manual:
            for note in plan["notes"]:
                print(f"  - {plan['cfg']['name']}：{note}")
        return EXIT_MANUAL
    return EXIT_OK


def cmd_verify(args):
    text, source = load_text(args.file)
    doc = parse_doc(text, source)
    entries = select_entries(doc, args)
    appkey, resolve, _ = resolve_target(doc, args)
    bridge = BrowserBridge()
    read = read_appkey(bridge, appkey)
    snap, errors = snapshot(read, appkey)
    cfgs = _prepare(args, entries, resolve, None, snap)
    print(f"目标项目：{appkey}　来源：{source}　共比对 {len(cfgs)} 个指标")
    bad = 0
    for cfg in cfgs:
        try:
            live = find_live(snap, cfg)
        except MetricError as e:
            print(f"\n[冲突] {e}")
            bad += 1
            continue
        if live is None:
            print(f"\n[缺失] {cfg['name']}：线上不存在该指标")
            bad += 1
            continue
        diffs = compare(cfg, live["cfg"])
        if not diffs:
            print(f"\n[一致] {cfg['name']}（指标 ID {live['item']['id']}）")
            continue
        print(f"\n[不一致] {cfg['name']}（指标 ID {live['item']['id']}）")
        for field, doc_value, live_value in diffs:
            if field in ("combineTags", "distinctCombineTags"):
                print(f"    {FIELD_LABELS[field]}：文档 {describe_value(field, doc_value)}　｜　线上 {describe_value(field, live_value)}（已有指标上这项无法通过保存接口修改，请在页面上调整）")
            else:
                print(f"    {FIELD_LABELS[field]}：文档 {describe_value(field, doc_value)}　｜　线上 {describe_value(field, live_value)}")
        bad += 1
    if errors:
        print(f"\n提示：以下线上指标无法解析，未参与比对：{errors}", file=sys.stderr)
    print("\n结果：" + (f"{bad} 个指标与文档不一致" if bad else "全部一致"))
    return EXIT_MISMATCH if bad else EXIT_OK


def cmd_delete(args):
    metric_id = str(args.id)
    bridge = BrowserBridge()
    read = read_appkey(bridge, args.appkey, ids=[metric_id])
    item = next((i for i in read.get("items") or [] if str(i["id"]) == metric_id), None)
    if item is None:
        raise MetricError(f"项目 {args.appkey} 下没有 ID 为 {metric_id} 的指标")
    snap, _ = snapshot(read, args.appkey)
    found = next((v for v in snap.values() if str(v["item"]["id"]) == metric_id), None)
    print(f"将从项目 {args.appkey} 删除：ID {metric_id}　{item.get('title')}　类型：{item.get('type')}")
    if found:
        for line in show(found["cfg"], indent="    "):
            print(line)
    print("注意：删除不可恢复，而且不会联动清理该指标的口径和维度记录（会在平台上留下孤儿记录）。")
    if not args.yes:
        print("当前为演练，没有删除。确认后加 --yes 执行。")
        return EXIT_OK
    plan = {"steps": [_step("删除指标", "GET", "/scout/api/metrics/delete?metricId=" + metric_id)]}
    _run_steps(bridge, plan, f"指标 {metric_id}")
    time.sleep(2)
    again = read_appkey(bridge, args.appkey)
    if any(str(i["id"]) == metric_id for i in again.get("items") or []):
        print(f"删除请求已成功，但回读时指标 {metric_id} 仍在列表中，请到页面确认", file=sys.stderr)
        return EXIT_WRITE
    print(f"已删除指标 {metric_id}，回读确认已不在列表中。")
    return EXIT_OK


def main(argv=None):
    parser = argparse.ArgumentParser(prog="raptor_metric.py", description="Raptor 大前端自定义指标：文档与线上配置互转")
    sub = parser.add_subparsers(dest="command", required=True)

    def with_names(p, appkey=False):
        p.add_argument("--name", action="append", help="只处理文档中的这个指标，可重复")
        p.add_argument("--appkey", help="目标项目，形如 FE_xxx；不填则用文档头部的 appkey")
        p.add_argument("--project", help="覆盖“所属项目”（不带 FE_ 前缀）")

    p = sub.add_parser("list", help="列出项目下的指标")
    p.add_argument("--appkey", required=True)
    p.add_argument("--json", action="store_true", help="输出原始数据")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("export", help="把线上指标导出成文档 JSON")
    p.add_argument("--appkey", required=True)
    p.add_argument("--id", action="append", help="只导出这个指标 ID，可重复")
    p.add_argument("--name", action="append", help="只导出这个指标名，可重复")
    p.add_argument("--out", help="写入文件（.json 为纯 JSON，其他为带代码块的 md）；不填则输出到屏幕")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("preview", help="离线解析文档并展示最终配置（不联网）")
    p.add_argument("--file", required=True, help="md 文件路径、学城链接，或 -（标准输入）")
    p.add_argument("--payload", action="store_true", help="同时输出新建时将提交的请求体")
    with_names(p)
    p.set_defaults(func=cmd_preview)

    p = sub.add_parser("apply", help="把文档应用到线上（默认演练）")
    p.add_argument("--file", required=True, help="md 文件路径、学城链接，或 -（标准输入）")
    p.add_argument("--yes", action="store_true", help="真正写入线上；不加只演练")
    with_names(p)
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser("verify", help="逐字段比对文档与线上")
    p.add_argument("--file", required=True, help="md 文件路径、学城链接，或 -（标准输入）")
    with_names(p)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("delete", help="删除线上指标（默认演练）")
    p.add_argument("--appkey", required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--yes", action="store_true", help="真正删除；不加只演练")
    p.set_defaults(func=cmd_delete)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except MetricError as e:
        print(f"错误：{e}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
