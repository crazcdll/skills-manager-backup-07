"""raptor_metric.py 的回归测试。

运行：在 skill 根目录执行 `python3 -m unittest discover -s tests -v`
基准数据 fixtures/captured.json 全部来自页面真实抓包与接口直调记录，
用来保证工具生成的请求体与页面发出的请求一致。
"""

import copy
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "raptor_metric.py")

spec = importlib.util.spec_from_file_location("raptor_metric", SCRIPT)
rm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rm)

APPKEY = "FE_rn_mzg_sales-main"
FIXTURE = json.load(open(os.path.join(HERE, "fixtures", "captured.json"), encoding="utf-8"))


def sort_sizes(body):
    """聚合粒度的先后与含义无关，比较前统一排序。"""
    body = copy.deepcopy(body)
    body["aggSizes"] = sorted(body["aggSizes"], key=lambda s: (s["size"], s["unit"]))
    return body


def detail_from_save(body):
    """把一次保存请求的请求体转换成 queryDetail 的返回形态（线上字段名是 step，请求里是 size）。"""
    return {"result": {
        "id": int(body["metricId"]),
        "scoutMetricKey": {"type": body["type"], "baseKeys": body["baseKeys"]},
        "title": body["title"], "owners": body["owners"], "valueMin": body["minValue"], "valueMax": body["maxValue"],
        "config": {
            "aggMethods": body["aggMethods"],
            "aggSizes": [{"step": s["size"], "unit": s["unit"]} for s in body["aggSizes"]],
            "visType": body["visType"], "combineTags": body["combineTags"],
            "distinctCombineTags": body["distinctCombineTags"], "distinctTags": body["distinctTags"],
            "dyeing": body["dyeing"], "valueWhenEmpty": body["valueWhenEmpty"], "metricUnit": body["metricUnit"],
        },
    }}


def read_for(item, detail, tags):
    return {"items": [item], "details": {str(item["id"]): detail}, "tags": {str(item["id"]): {"result": tags}}, "definitions": {"data": []}}


class PayloadTests(unittest.TestCase):
    """工具生成的请求体必须与页面 / 接口直调发出的真实请求逐字段一致。"""

    def cfg_from_save_body(self, body, name_key="f2s_metric", project_key="f2s_project", definition=""):
        base = body["baseKeys"]
        raw = {"name": base[name_key], "title": body["title"], "unit": body["metricUnit"],
               "aggMethods": body["aggMethods"], "aggSizes": body["aggSizes"],
               "combineTags": body["combineTags"], "distinctCombineTags": body["distinctCombineTags"],
               "distinctTags": body["distinctTags"], "visType": body["visType"], "dyeing": body["dyeing"],
               "valueWhenEmpty": body.get("valueWhenEmpty"), "maxValue": body.get("maxValue"), "minValue": body.get("minValue"),
               "owners": body["owners"], "definition": definition}
        if project_key:
            raw["project"] = base.get(project_key)
        # 维度组合引用的维度需要在 tags 中有定义
        names = [t for group in body["combineTags"] + body["distinctCombineTags"] for t in group]
        raw["tags"] = [{"name": n, "desc": n, "limit": 10} for n in sorted(set(names))]
        return rm.normalize_metric(raw, "test", strict=True)

    def test_create_payload_equals_page_request(self):
        page = FIXTURE["page_create_save"]["request"]
        cfg = self.cfg_from_save_body(page)
        cfg["project"] = None  # 页面这次新建时没有选“指标所属项目”
        mine = rm.save_payload(cfg, APPKEY, None, None, "sunweiyang")
        self.assertEqual(sort_sizes(mine), sort_sizes(page))
        self.assertEqual(mine, page)

    def test_create_payload_carries_project(self):
        cfg = rm.normalize_metric({"name": "catpaw_capture_test_2", "project": "rn_mzg_sales-main"}, "t", strict=True)
        body = rm.save_payload(cfg, APPKEY, None, None, "sunweiyang")
        self.assertEqual(body["baseKeys"], {"f2s_metric": "catpaw_capture_test_2", "f2s_project": "rn_mzg_sales-main"})

    def test_edit_payload_equals_page_request(self):
        page = FIXTURE["page_edit_save_981361"]
        item = {"id": "981361", "type": page["type"], "title": page["title"], "baseKeys": page["baseKeys"]}
        snap, errors = rm.snapshot(read_for(item, detail_from_save(page), FIXTURE["tags_query_981361"]), APPKEY)
        self.assertEqual(errors, [])
        live = snap[("owl", "franchisee_launch_timing")]
        mine = rm.save_payload(live["cfg"], APPKEY, "981361", live["base_keys"], "sunweiyang")
        self.assertEqual(mine, page)

    def test_edit_payload_equals_direct_call(self):
        direct = FIXTURE["direct_edit_save"]["request"]
        cfg = self.cfg_from_save_body(direct)
        mine = rm.save_payload(cfg, APPKEY, "1160900", direct["baseKeys"], "sunweiyang")
        self.assertEqual(sort_sizes(mine), sort_sizes(direct))

    def test_tags_payload_equals_page_and_direct(self):
        page = FIXTURE["page_tags_save_981361"]
        cfg = rm.normalize_metric({"name": "x", "tags": [
            {"name": t["tagName"], "desc": t["desc"], "limit": t["limit"], "mandatory": t["mandatory"]} for t in page["scoutTagList"]]}, "t")
        mine = rm.tags_payload("981361", cfg["tags"])
        key = lambda t: t["tagName"]
        self.assertEqual(sorted(mine["scoutTagList"], key=key), sorted(page["scoutTagList"], key=key))
        direct = FIXTURE["direct_tags_save"]["request"]
        cfg = rm.normalize_metric({"name": "x", "tags": [{"name": "node", "desc": "打点节点", "limit": 50}]}, "t")
        self.assertEqual(rm.tags_payload("1160900", cfg["tags"]), direct)

    def test_definition_payload_equals_page_and_direct(self):
        page = FIXTURE["page_create_definition"]["request"]
        cfg = rm.normalize_metric({"name": "catpaw_capture_test", "definition": page["items"][0]["definition"]}, "t")
        self.assertEqual(rm.definition_payload("1160900", cfg, APPKEY), page)
        direct = FIXTURE["direct_definition"]["request"]
        cfg = rm.normalize_metric({"name": "catpaw_capture_test", "definition": direct["items"][0]["definition"]}, "t")
        self.assertEqual(rm.definition_payload("1160900", cfg, APPKEY), direct)
        # title 传的是指标名而不是显示名称
        cfg = rm.normalize_metric({"name": "abc", "title": "显示名称", "definition": "口径"}, "t")
        self.assertEqual(rm.definition_payload("1", cfg, APPKEY)["items"][0]["title"], "abc")


class LiveParsingTests(unittest.TestCase):
    def snap_981435(self):
        item = {"id": "981435", "type": "FE_METRIC", "title": FIXTURE["detail_981435"]["result"]["title"],
                "baseKeys": FIXTURE["detail_981435"]["result"]["scoutMetricKey"]["baseKeys"]}
        read = {"items": [item], "details": {"981435": FIXTURE["detail_981435"]},
                "tags": {"981435": {"result": FIXTURE["tags_981435"]}}, "definitions": {"data": FIXTURE["defs"]}}
        return rm.snapshot(read, APPKEY)

    def test_live_to_cfg(self):
        snap, errors = self.snap_981435()
        self.assertEqual(errors, [])
        cfg = snap[("owl", "franchisee_launch_duration")]["cfg"]
        self.assertEqual(cfg["title"], "【喵掌柜】启动分段耗时")
        self.assertEqual(cfg["project"], "rn_mzg_sales-main")
        self.assertEqual(cfg["unit"], "ms")
        self.assertEqual(cfg["owners"], ["sunweiyang"])
        self.assertTrue(cfg["definition"].startswith("喵掌柜启动分段耗时"))
        self.assertEqual(cfg["combineTags"], [["seg", "os"]])
        self.assertIsNone(cfg["maxValue"])
        # 维度沿用接口返回的顺序（即页面显示顺序，不按 id 排序），并且去掉了“指标ID:”前缀
        self.assertEqual([t["name"] for t in cfg["tags"]],
                         [t["name"].split(":")[1] for t in FIXTURE["tags_981435"]])

    def test_export_then_import_is_identical(self):
        snap, _ = self.snap_981435()
        cfg = snap[("owl", "franchisee_launch_duration")]["cfg"]
        doc = rm.build_doc([cfg], appkey=APPKEY)
        parsed = rm.parse_doc(rm.render_markdown(doc), "test")
        imported = rm.normalize_metric(parsed["entries"][0][0], "test")
        self.assertEqual(rm.compare(imported, cfg), [])
        again = rm.metric_to_export(imported)
        self.assertEqual(again, doc["metrics"][0])
        # 默认值不出现在导出结果里
        exported = doc["metrics"][0]
        for field in ("distinctTags", "visType", "dyeing", "valueWhenEmpty", "maxValue", "minValue", "channel"):
            self.assertNotIn(field, exported)

    def test_unsupported_type_is_reported_not_fatal(self):
        read = {"items": [{"id": "1", "type": "PERF_CRASH", "title": "x", "baseKeys": {}}], "details": {"1": {"result": {}}},
                "tags": {"1": {"result": []}}, "definitions": {"data": []}}
        snap, errors = rm.snapshot(read, APPKEY)
        self.assertEqual(snap, {})
        self.assertIn("暂不支持的上报通道类型", errors[0])

    def test_detail_missing_is_reported(self):
        read = {"items": [{"id": "980727", "type": "FE_METRIC", "title": "x", "baseKeys": {"f2s_metric": "a"}}],
                "details": {}, "tags": {}, "definitions": {"data": []}}
        snap, errors = rm.snapshot(read, APPKEY)
        self.assertEqual(snap, {})
        self.assertIn("读取指标详情失败", errors[0])


class NormalizeTests(unittest.TestCase):
    def test_count_implies_reckoncount(self):
        cfg = rm.normalize_metric({"name": "A", "aggMethods": ["count"]}, "t")
        self.assertEqual(cfg["aggMethods"], ["COUNT", "RECKONCOUNT"])
        self.assertEqual(cfg["title"], "A")
        self.assertIsNone(cfg["project"])

    def test_defaults_match_page_defaults(self):
        cfg = rm.normalize_metric({"name": "A"}, "t")
        self.assertEqual(cfg["aggSizes"], rm.DEFAULTS["aggSizes"])
        self.assertEqual(cfg["aggMethods"], ["COUNT", "RECKONCOUNT"])

    def test_strict_rejects_unverified_values(self):
        with self.assertRaisesRegex(rm.MetricError, "没有验证过"):
            rm.normalize_metric({"name": "A", "aggMethods": ["MEDIAN"]}, "t", strict=True)
        cfg = rm.normalize_metric({"name": "A", "aggMethods": ["MEDIAN"]}, "t")
        self.assertEqual(cfg["aggMethods"], ["MEDIAN"])
        with self.assertRaisesRegex(rm.MetricError, "没有真实保存验证过"):
            rm.normalize_metric({"name": "A", "aggSizes": [{"size": 1, "unit": "SECOND"}]}, "t", strict=True)
        rm.normalize_metric({"name": "A", "aggSizes": [{"size": 1, "unit": "HOUR"}]}, "t", strict=True)
        # 实测：页面固定按 1 提交，服务端识别的是 step；写成 5 分钟不报错但会被存成 1 分钟，所以提前拒绝
        with self.assertRaisesRegex(rm.MetricError, "只能是 1分钟"):
            rm.normalize_metric({"name": "A", "aggSizes": [{"size": 5, "unit": "MIN"}]}, "t", strict=True)

    def test_rejects_mistakes(self):
        bad = [
            ({"name": "A", "aggMethod": ["COUNT"]}, "无法识别的字段"),
            ({"name": "A B"}, "不能包含空白字符"),
            ({"name": "A", "channel": "cat"}, "channel"),
            ({"name": "A", "tags": [{"name": "url"}]}, "limit"),
            ({"name": "A", "tags": [{"name": "url", "limit": "10"}]}, "limit"),
            ({"name": "A", "tags": [{"name": "url", "limit": 10}], "combineTags": [["code"]]}, "未定义的维度"),
            ({"name": "A", "tags": [{"name": "url", "limit": 1}, {"name": "url", "limit": 2}]}, "重复"),
            ({"name": "A", "dyeing": "no"}, "dyeing"),
            ({"name": "A", "maxValue": "10"}, "maxValue"),
            ({"name": "A", "channel": "babel", "project": "p"}, "所属项目"),
            ({"name": "A", "aggSizes": []}, "aggSizes"),
            ({"name": "A", "aggSizes": [{"size": 0, "unit": "MIN"}]}, "size"),
        ]
        for raw, message in bad:
            with self.assertRaisesRegex(rm.MetricError, message, msg=str(raw)):
                rm.normalize_metric(raw, "t")
        with self.assertRaisesRegex(rm.MetricError, "name"):
            rm.normalize_metric({"title": "x"}, "t")

    def test_effective_metrics_fills_owner_and_rejects_duplicates(self):
        cfgs = rm.effective_metrics([({"name": "A"}, "a"), ({"name": "B"}, "b")], lambda p, s: "proj", "mis")
        self.assertEqual([c["owners"] for c in cfgs], [["mis"], ["mis"]])
        self.assertEqual([c["project"] for c in cfgs], ["proj", "proj"])
        with self.assertRaisesRegex(rm.MetricError, "同名"):
            rm.effective_metrics([({"name": "A"}, "a"), ({"name": "A"}, "b")], lambda p, s: "proj", "mis")
        with self.assertRaisesRegex(rm.MetricError, "所属项目"):
            rm.effective_metrics([({"name": "A"}, "a")])


class CompareTests(unittest.TestCase):
    def cfg(self, **overrides):
        raw = {"name": "A", "tags": [{"name": "url", "limit": 10}, {"name": "code", "limit": 20}]}
        raw.update(overrides)
        return rm.normalize_metric(raw, "t")

    def test_insensitive_to_order_where_order_does_not_matter(self):
        a = self.cfg(aggMethods=["COUNT", "AVG"], aggSizes=[{"size": 1, "unit": "MIN"}, {"size": 1, "unit": "DAY"}])
        b = self.cfg(aggMethods=["AVG", "RECKONCOUNT", "COUNT"], aggSizes=[{"size": 1, "unit": "DAY"}, {"size": 1, "unit": "MIN"}])
        self.assertEqual(rm.compare(a, b), [])
        # 组与组之间不分先后
        a["combineTags"], b["combineTags"] = [["url"], ["code"]], [["code"], ["url"]]
        self.assertEqual(rm.compare(a, b), [])

    def test_group_inner_order_is_reported(self):
        # 组内维度顺序是否有含义没有确认过，按有含义处理：宁可多报，不可漏报
        a, b = self.cfg(), self.cfg()
        a["combineTags"], b["combineTags"] = [["url", "code"]], [["code", "url"]]
        self.assertEqual([d[0] for d in rm.compare(a, b)], ["combineTags"])

    def test_sensitive_to_tag_values_not_order(self):
        # 维度顺序由服务端决定，不算差异；维度的属性（如上限）不同才算
        a = self.cfg()
        b = self.cfg(tags=[{"name": "code", "limit": 20}, {"name": "url", "limit": 10}])
        self.assertEqual(rm.compare(a, b), [])
        b = self.cfg(tags=[{"name": "url", "limit": 11}, {"name": "code", "limit": 20}])
        self.assertEqual([d[0] for d in rm.compare(a, b)], ["tags"])

    def test_distinct_tags_is_a_flat_list_of_names(self):
        base = {"name": "A", "tags": [{"name": "os", "limit": 10}, {"name": "node", "limit": 10}]}
        # 实测：保存接口要求 distinctTags 为维度名的一维数组，二维数组会被拒绝（400）
        cfg = rm.normalize_metric(dict(base, distinctTags=["os", "node"]), "t", strict=True)
        self.assertEqual(cfg["distinctTags"], ["os", "node"])
        self.assertEqual(rm.save_payload(cfg, "FE_a", None, None, "me")["distinctTags"], ["os", "node"])
        with self.assertRaisesRegex(rm.MetricError, "维度名字符串"):
            rm.normalize_metric(dict(base, distinctTags=[["os"]]), "t", strict=True)
        with self.assertRaisesRegex(rm.MetricError, "未定义的维度"):
            rm.normalize_metric(dict(base, distinctTags=["nope"]), "t", strict=True)
        # 线上数据是一维形式；早期工具写出的二维写法在读取时拍平
        self.assertEqual(rm.normalize_metric(dict(base, distinctTags=[["os"]]), "t")["distinctTags"], ["os"])

    def test_empty_owners_never_count_as_difference(self):
        a, b = self.cfg(), self.cfg(owners=["someone"])
        a["owners"] = []
        self.assertEqual(rm.compare(a, b), [])
        b["owners"] = []
        a["owners"] = ["me"]
        self.assertEqual(rm.compare(a, b), [])
        a["owners"], b["owners"] = ["me"], ["you"]
        self.assertEqual([d[0] for d in rm.compare(a, b)], ["owners"])

    def test_definition_compared_after_strip(self):
        self.assertEqual(rm.compare(self.cfg(definition=" 口径 "), self.cfg(definition="口径")), [])

    def test_tag_change_kinds(self):
        tags = lambda names: [{"name": n, "desc": "", "type": "codec", "limit": 1, "mandatory": False} for n in names]
        self.assertIsNone(rm.tag_change(tags(["a", "b"]), tags(["a", "b"])))
        self.assertEqual(rm.tag_change(tags(["a", "b", "c"]), tags(["a", "b"])), "write")
        self.assertEqual(rm.tag_change(tags(["a", "b"]), tags(["a", "b", "c"])), "remove")
        self.assertEqual(rm.tag_change(tags(["b", "a"]), tags(["a", "b"])), None)
        changed = tags(["a", "b"])
        changed[0]["limit"] = 2
        self.assertEqual(rm.tag_change(changed, tags(["a", "b"])), "write")


class DocTests(unittest.TestCase):
    def test_three_shapes_and_header_defaults(self):
        single = '```raptor-metric\n{"name": "A"}\n```'
        self.assertEqual(len(rm.parse_doc(single, "s")["entries"]), 1)
        array = '```raptor-metric\n[{"name": "A"}, {"name": "B"}]\n```'
        doc = rm.parse_doc(array, "s")
        self.assertEqual([e[1] for e in doc["entries"]], ["第 1 个代码块 第 1 个指标", "第 1 个代码块 第 2 个指标"])
        wrapped = '```raptor-metric\n{"appkey": "FE_x", "unit": "ms", "tags": [{"name": "os", "limit": 5}], "metrics": [{"name": "A"}, {"name": "B", "unit": "s"}]}\n```'
        doc = rm.parse_doc(wrapped, "s")
        self.assertEqual(doc["appkey"], "FE_x")
        cfgs = rm.effective_metrics(doc["entries"], lambda p, s: "x")
        self.assertEqual([c["unit"] for c in cfgs], ["ms", "s"])
        self.assertEqual([len(c["tags"]) for c in cfgs], [1, 1])
        self.assertNotIn("appkey", doc["entries"][0][0])

    def test_multiple_blocks_are_merged(self):
        text = '说明\n\n```raptor-metric\n{"appkey": "FE_x", "metrics": [{"name": "A"}]}\n```\n\n```raptor-metric\n{"appkey": "FE_x", "metrics": [{"name": "B"}]}\n```'
        doc = rm.parse_doc(text, "s")
        self.assertEqual(len(doc["entries"]), 2)
        text = text.replace('"FE_x", "metrics": [{"name": "B"}]', '"FE_y", "metrics": [{"name": "B"}]')
        with self.assertRaisesRegex(rm.MetricError, "不一致"):
            rm.parse_doc(text, "s")

    def test_json_block_fallback_only_for_metric_content(self):
        text = '```json\n{"unrelated": true}\n```\n\n```json\n{"name": "A"}\n```'
        self.assertEqual(len(rm.parse_doc(text, "s")["entries"]), 1)
        with self.assertRaisesRegex(rm.MetricError, "没有.*指标配置代码块"):
            rm.parse_doc("# 只有标题\n\n```json\n{\"unrelated\": true}\n```", "s")

    def test_bad_json_and_empty_doc(self):
        with self.assertRaisesRegex(rm.MetricError, "不是合法的 JSON"):
            rm.parse_doc("```raptor-metric\n{\"name\": \"A\",}\n```", "s")
        with self.assertRaisesRegex(rm.MetricError, "没有找到指标配置代码块"):
            rm.parse_doc("# 空文档", "s")

    def test_header_field_typo_is_an_error(self):
        with self.assertRaisesRegex(rm.MetricError, "文档头部有无法识别的字段"):
            rm.parse_doc('```raptor-metric\n{"appkey": "FE_x", "aggMethod": ["COUNT"], "metrics": [{"name": "A"}]}\n```', "s")

    def test_select_entries(self):
        class Args:
            name = ["B"]
        doc = {"entries": [({"name": "A"}, "a"), ({"name": "B"}, "b")]}
        self.assertEqual([raw["name"] for raw, _ in rm.select_entries(doc, Args)], ["B"])
        Args.name = ["C"]
        with self.assertRaisesRegex(rm.MetricError, "没有这些指标"):
            rm.select_entries(doc, Args)


class PlanTests(unittest.TestCase):
    def live(self, **overrides):
        raw = {"name": "A", "project": "p", "owners": ["me"], "tags": [{"name": "url", "limit": 10}], "definition": "口径"}
        raw.update(overrides)
        cfg = rm.normalize_metric(raw, "live", strict=True)
        return {"item": {"id": "100"}, "cfg": cfg, "base_keys": {"f2s_metric": "A", "f2s_project": "p"}}

    def test_create_steps(self):
        cfg = rm.normalize_metric({"name": "A", "project": "p", "tags": [{"name": "url", "limit": 10}], "definition": "口径"}, "d", strict=True)
        plan = rm.plan_one(cfg, None, APPKEY, "me")
        self.assertEqual(plan["action"], "新建")
        self.assertEqual([s["name"] for s in plan["steps"]], ["保存指标", "保存维度（1 个）", "保存口径"])
        self.assertEqual(plan["steps"][0]["body"]["baseKeys"], {"f2s_metric": "A", "f2s_project": "p"})
        self.assertEqual(plan["steps"][1]["body"]["metricId"], "__NEW_ID__")
        self.assertTrue(plan["steps"][2]["needsNewId"])
        self.assertFalse(plan["steps"][0]["needsNewId"])
        self.assertTrue(plan["steps"][0]["captureId"])

    def test_create_without_tags_definition_or_limits(self):
        cfg = rm.normalize_metric({"name": "A", "project": "p"}, "d", strict=True)
        self.assertEqual(len(rm.plan_one(cfg, None, APPKEY, "me")["steps"]), 1)
        cfg = rm.normalize_metric({"name": "A", "project": "p", "maxValue": 10}, "d", strict=True)
        plan = rm.plan_one(cfg, None, APPKEY, "me")
        self.assertEqual([s["name"] for s in plan["steps"]], ["保存指标", "补写上下限（编辑保存）"])
        self.assertEqual(plan["steps"][1]["body"]["maxValue"], 10)
        self.assertTrue(plan["notes"])

    def test_identical(self):
        live = self.live()
        plan = rm.plan_one(copy.deepcopy(live["cfg"]), live, APPKEY, "me")
        self.assertEqual((plan["action"], plan["steps"], plan["notes"]), ("一致", [], []))

    def test_update_only_changed_parts(self):
        live = self.live()
        doc = copy.deepcopy(live["cfg"])
        doc["unit"] = "ms"
        doc["definition"] = "新口径"
        plan = rm.plan_one(doc, live, APPKEY, "me")
        self.assertEqual(plan["action"], "更新")
        self.assertEqual([s["url"] for s in plan["steps"]], ["/scout/api/metrics/save", "/api/prism/metric/definition/batch/create"])
        self.assertEqual(plan["steps"][0]["body"]["metricId"], "100")
        self.assertEqual(plan["steps"][0]["body"]["baseKeys"], live["base_keys"])
        doc = copy.deepcopy(live["cfg"])
        doc["tags"][0]["limit"] = 50
        plan = rm.plan_one(doc, live, APPKEY, "me")
        self.assertEqual([s["url"] for s in plan["steps"]], ["/scout/api/tags/save"])

    def test_tags_are_saved_before_metric_on_update(self):
        # 实测：维度组合引用了本次新增的维度时，先保存指标会被服务端拒绝（code 10001），所以维度在前
        live = self.live(tags=[{"name": "a", "limit": 1}])
        doc = copy.deepcopy(live["cfg"])
        doc["tags"].append({"name": "new", "desc": "", "type": "codec", "limit": 5, "mandatory": False})
        doc["combineTags"], doc["title"] = [["new"]], "新标题"
        plan = rm.plan_one(doc, live, APPKEY, "me")
        self.assertEqual([s["url"] for s in plan["steps"]],
                         ["/scout/api/tags/save", "/scout/api/metrics/save"])
        self.assertEqual(plan["descs"], ["保存维度：新增维度 new", "保存指标：显示名称"])
        self.assertEqual(plan["skip"], ["combineTags"])

    def test_tag_groups_on_existing_metric_are_kept_as_live(self):
        # 实测：已有指标的筛选/去重维度组合无法通过保存接口修改（返回成功但线上不变），保留线上值并交给人工
        live = self.live(tags=[{"name": "a", "limit": 1}, {"name": "b", "limit": 1}], combineTags=[["a"]])
        doc = copy.deepcopy(live["cfg"])
        doc["combineTags"], doc["title"] = [["a", "b"]], "新标题"
        plan = rm.plan_one(doc, live, APPKEY, "me")
        self.assertEqual([s["url"] for s in plan["steps"]], ["/scout/api/metrics/save"])
        self.assertEqual(plan["steps"][0]["body"]["combineTags"], [["a"]])
        self.assertEqual(plan["steps"][0]["body"]["title"], "新标题")
        self.assertEqual(plan["skip"], ["combineTags"])
        self.assertIn("无法通过保存接口修改", plan["notes"][0])
        self.assertEqual(plan["action"], "更新")
        self.assertEqual([(f, d) for f, d, _ in rm.compare(doc, live["cfg"])], [("title", "新标题"), ("combineTags", [["a", "b"]])])
        doc = copy.deepcopy(live["cfg"])
        doc["combineTags"] = [["a", "b"]]
        plan = rm.plan_one(doc, live, APPKEY, "me")
        self.assertEqual((plan["action"], plan["steps"]), ("需人工处理", []))

    def test_immutable_and_unremovable_fields(self):
        live = self.live()
        doc = copy.deepcopy(live["cfg"])
        doc["project"] = "other"
        plan = rm.plan_one(doc, live, APPKEY, "me")
        self.assertEqual((plan["action"], plan["steps"]), ("需人工处理", []))
        self.assertEqual(plan["skip"], ["project"])
        self.assertEqual(rm.compare(doc, live["cfg"], skip=plan["skip"]), [])
        doc = copy.deepcopy(live["cfg"])
        doc["definition"] = ""
        plan = rm.plan_one(doc, live, APPKEY, "me")
        self.assertEqual(plan["action"], "需人工处理")
        self.assertIn("没有删除口径的接口", plan["notes"][0])

    def test_tag_removal_uses_delete_api_unless_referenced_and_order_is_ignored(self):
        # 实测：GET /scout/api/tags/delete?metricId=&tagName= 可以删除维度（tagName 用不带“指标ID:”前缀的维度名）
        live = self.live(tags=[{"name": "a", "limit": 1}, {"name": "b", "limit": 1}, {"name": "c", "limit": 1}], combineTags=[["a"]])
        doc = copy.deepcopy(live["cfg"])
        doc["tags"] = [t for t in doc["tags"] if t["name"] != "b"]
        plan = rm.plan_one(doc, live, APPKEY, "me")
        self.assertEqual(plan["action"], "更新")
        self.assertEqual([(s["method"], s["url"]) for s in plan["steps"]], [("GET", "/scout/api/tags/delete?metricId=100&tagName=b")])
        self.assertEqual(plan["descs"], ["删除维度 b（不可恢复）"])
        # 被筛选/去重维度组合引用的维度不删，交给人工
        doc = copy.deepcopy(live["cfg"])
        doc["tags"] = [t for t in doc["tags"] if t["name"] != "a"]
        plan = rm.plan_one(doc, live, APPKEY, "me")
        self.assertEqual((plan["action"], plan["steps"]), ("需人工处理", []))
        self.assertIn("被筛选/去重维度组合引用", plan["notes"][0])
        # 既删除又新增维度时，删除之后再按全量保存新增的维度
        doc = copy.deepcopy(live["cfg"])
        doc["tags"] = [t for t in doc["tags"] if t["name"] != "c"] + [{"name": "new", "desc": "", "type": "codec", "limit": 5, "mandatory": False}]
        plan = rm.plan_one(doc, live, APPKEY, "me")
        self.assertEqual([s["url"] for s in plan["steps"]], ["/scout/api/tags/delete?metricId=100&tagName=c", "/scout/api/tags/save"])
        # 线上维度顺序由服务端决定，与提交顺序无关（实测），顺序不同不算差异
        doc = copy.deepcopy(live["cfg"])
        doc["tags"].reverse()
        plan = rm.plan_one(doc, live, APPKEY, "me")
        self.assertEqual(plan["action"], "一致")
        self.assertEqual(plan["steps"], [])

    def test_failed_step_list_keeps_earlier_successes(self):
        class FailingBridge:
            def run(self, job):
                return {"ok": False, "newId": None, "results": [
                    {"name": "保存指标", "ok": True}, {"name": "保存口径", "ok": False, "text": "boom"}]}
        with self.assertRaisesRegex(rm.MetricError, "(?s)保存口径.*boom.*保存指标"):
            rm._run_steps(FailingBridge(), {"steps": [1, 2]}, "指标 A")

    def detail_of(self, cfg, base_keys, unit=None):
        """按线上 queryDetail 的返回形态构造一个指标的详情。"""
        return {"result": {"id": 100, "scoutMetricKey": {"type": "FE_METRIC", "baseKeys": base_keys}, "title": cfg["title"],
                           "owners": cfg["owners"], "valueMin": None, "valueMax": None,
                           "config": {"aggMethods": cfg["aggMethods"],
                                      "aggSizes": [{"step": s["size"], "unit": s["unit"]} for s in cfg["aggSizes"]],
                                      "visType": cfg["visType"], "combineTags": cfg["combineTags"],
                                      "distinctCombineTags": cfg["distinctCombineTags"], "distinctTags": cfg["distinctTags"],
                                      "dyeing": cfg["dyeing"], "valueWhenEmpty": None,
                                      "metricUnit": cfg["unit"] if unit is None else unit}}}

    def test_after_check_retries_when_reads_are_not_ready_yet(self):
        live = self.live()
        calls = []
        outer = self

        class FlakyBridge:
            def run(self, job):
                calls.append(job["kind"])
                # 第一次读取时详情不可用、维度没返回，第二次恢复正常
                ready = len(calls) > 1
                read = {"ok": True, "items": [dict(live["item"], type="FE_METRIC", title="A", baseKeys=live["base_keys"])],
                        "details": {"100": outer.detail_of(live["cfg"], live["base_keys"]) if ready else {"httpStatus": 500}},
                        "tags": {"100": {"result": live["cfg"]["tags"] if ready else None}},
                        "definitions": {"error": None, "data": [{"metricId": "100", "definition": live["cfg"]["definition"]}]}}
                return read
        written = [{"cfg": copy.deepcopy(live["cfg"]), "id": "100", "skip": []}]
        original_sleep = rm.time.sleep
        rm.time.sleep = lambda seconds: None
        try:
            problems = rm._after_check(FlakyBridge(), APPKEY, written)
        finally:
            rm.time.sleep = original_sleep
        self.assertEqual(problems, [])
        self.assertEqual(len(calls), 2)

    def test_after_check_reports_real_mismatch_after_retries(self):
        live = self.live()
        calls = []
        outer = self

        class StableBridge:
            def run(self, job):
                calls.append(job["kind"])
                # 线上单位与文档不同，重试多少次都应如实报告
                return {"ok": True, "items": [dict(live["item"], type="FE_METRIC", title="A", baseKeys=live["base_keys"])],
                        "details": {"100": outer.detail_of(live["cfg"], live["base_keys"], unit="s")},
                        "tags": {"100": {"result": live["cfg"]["tags"]}},
                        "definitions": {"error": None, "data": [{"metricId": "100", "definition": live["cfg"]["definition"]}]}}
        doc_cfg = copy.deepcopy(live["cfg"])
        doc_cfg["unit"] = "ms"
        original_sleep = rm.time.sleep
        rm.time.sleep = lambda seconds: None
        try:
            problems = rm._after_check(StableBridge(), APPKEY, [{"cfg": doc_cfg, "id": "100", "skip": []}])
        finally:
            rm.time.sleep = original_sleep
        self.assertEqual(len(calls), 3)
        self.assertEqual(len(problems), 1)
        self.assertIn("单位", problems[0])


class TargetTests(unittest.TestCase):
    def args(self, appkey=None, project=None):
        return type("Args", (), {"appkey": appkey, "project": project})()

    def doc(self):
        return rm.parse_doc('```raptor-metric\n{"appkey": "FE_a", "metrics": [{"name": "A", "project": "a", "source": {"appkey": "FE_a", "id": "1"}}]}\n```', "s")

    def test_same_project_keeps_document_project(self):
        appkey, resolve, _ = rm.resolve_target(self.doc(), self.args())
        self.assertEqual(appkey, "FE_a")
        raw = self.doc()["entries"][0][0]
        self.assertEqual(resolve(raw["project"], rm.source_appkey(raw)), "a")

    def test_copy_to_another_project_derives_project(self):
        with redirect_stderr(io.StringIO()):  # “复制到另一个项目”的提示走 stderr，测试中不输出
            _, resolve, _ = rm.resolve_target(self.doc(), self.args(appkey="FE_b"))
        raw = self.doc()["entries"][0][0]
        self.assertEqual(resolve(raw["project"], rm.source_appkey(raw)), "b")
        self.assertEqual(resolve(None, None), "b")

    def test_explicit_project_override(self):
        with redirect_stderr(io.StringIO()):
            _, resolve, _ = rm.resolve_target(self.doc(), self.args(appkey="FE_b", project="custom"))
        self.assertEqual(resolve("a", "FE_a"), "custom")

    def test_appkey_is_required(self):
        doc = rm.parse_doc('```raptor-metric\n{"name": "A"}\n```', "s")
        with self.assertRaisesRegex(rm.MetricError, "--appkey"):
            rm.resolve_target(doc, self.args())

    def test_prepare_keeps_live_values_for_omitted_fields(self):
        snap = {}
        live_cfg = rm.normalize_metric({"name": "A", "project": "old", "owners": ["owner"]}, "l")
        snap[("owl", "A")] = {"item": {"id": "1"}, "cfg": live_cfg, "base_keys": {"f2s_metric": "A", "f2s_project": "old"}}
        entries = [({"name": "A"}, "e")]
        cfgs = rm._prepare(None, entries, lambda p, s: "new", "me", snap)
        self.assertEqual((cfgs[0]["project"], cfgs[0]["owners"]), ("old", ["owner"]))
        cfgs = rm._prepare(None, entries, lambda p, s: "new", "me", {})
        self.assertEqual((cfgs[0]["project"], cfgs[0]["owners"]), ("new", ["me"]))

    def test_same_name_other_channel_conflicts(self):
        cfg = rm.normalize_metric({"name": "A"}, "t")
        other = rm.normalize_metric({"name": "A", "channel": "babel"}, "t")
        snap = {("babel", "A"): {"cfg": other}}
        with self.assertRaisesRegex(rm.MetricError, "上报通道"):
            rm.find_live(snap, cfg)


class CliTests(unittest.TestCase):
    def run_cli(self, argv, stdin=None):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = rm.main(argv)
        return code, out.getvalue(), err.getvalue()

    def doc(self):
        return rm.render_markdown({"appkey": "FE_b", "metrics": [
            {"name": "NewRate", "title": "新指标", "aggMethods": ["COUNT", "AVG"], "unit": "ms", "definition": "口径",
             "tags": [{"name": "url", "desc": "路径", "limit": 100}], "combineTags": [["url"]]},
            {"name": "Copied", "source": {"appkey": "FE_a", "id": "9"}}]})

    def test_preview_is_offline_and_shows_final_config(self):
        path = os.path.join(HERE, "_preview_sample.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.doc())
        try:
            code, out, err = self.run_cli(["preview", "--file", path, "--payload"])
        finally:
            os.remove(path)
        self.assertEqual(code, rm.EXIT_OK, err)
        self.assertIn("目标项目：FE_b", out)
        self.assertIn("统计方式：COUNT, AVG, RECKONCOUNT", out)
        self.assertIn('"f2s_project": "b"', out)  # 复制到另一个项目时按目标项目推导
        self.assertIn("POST /scout/api/metrics/save", out)
        self.assertNotIn("错误", err)

    def test_preview_via_stdin_and_name_filter(self):
        sys.stdin, real = io.StringIO(self.doc()), sys.stdin
        try:
            code, out, err = self.run_cli(["preview", "--file", "-", "--name", "Copied"])
        finally:
            sys.stdin = real
        self.assertEqual(code, rm.EXIT_OK, err)
        self.assertIn("Copied", out)
        self.assertNotIn("NewRate", out)

    def test_apply_requires_a_target_appkey(self):
        path = os.path.join(HERE, "_apply_sample.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("```raptor-metric\n{\"name\": \"A\"}\n```")
        try:
            code, out, err = self.run_cli(["apply", "--file", path])
        finally:
            os.remove(path)
        self.assertEqual(code, rm.EXIT_ERROR)
        self.assertIn("--appkey", err)
        self.assertEqual(out, "")  # 没有目标项目时不会打印任何写入计划

    def test_unknown_field_explains_which_one(self):
        raw = rm.parse_doc('```raptor-metric\n{"name": "A", "limit": 1}\n```', "s")["entries"][0][0]
        with self.assertRaisesRegex(rm.MetricError, "无法识别的字段 \\['limit'\\]"):
            rm.normalize_metric(raw, "t")

    def test_page_script_has_no_leftover_placeholders(self):
        script = rm._PAGE_JS.replace("__ORIGIN__", rm.ORIGIN).replace("__JOB__", '{"kind":"read"}')
        self.assertNotIn("__", script.replace("__NEW_ID__", ""))
        for endpoint in ("/scout/api/access/isAdmin", "/scout/api/metrics/querybyAppkey", "/scout/api/metrics/queryDetail",
                         "/scout/api/tags/query", "/api/prism/metric/definition/list", "/scout/api/appkey/queryDetail",
                         "/scout/api/appkey/queryWeb"):
            self.assertIn(endpoint, script)


class PageScriptTests(unittest.TestCase):
    """在 node 里真正执行页面脚本，用假的 fetch 记录发出的请求。其他测试用替身代替浏览器，盖不到这一层。"""

    PRELUDE = r"""
const calls = [];
const replies = __REPLIES__;
globalThis.location = {origin: '__ORIGIN__'};
globalThis.localStorage = {getItem: () => 'tester'};
globalThis.document = {cookie: ''};
globalThis.fetch = async (url, opts) => {
  const raw = opts && opts.body;
  let body;
  try { body = raw === undefined ? undefined : JSON.parse(raw); } catch (e) { body = '__NOT_JSON__'; }
  calls.push({url, method: (opts && opts.method) || 'GET', body, isString: typeof raw === 'string' && typeof body === 'string'});
  const key = Object.keys(replies).find(k => url.startsWith(k));
  return {status: 200, text: async () => JSON.stringify(key ? replies[key] : {code: 1})};
};
"""

    def run_page(self, job, replies):
        node = shutil.which("node")
        if not node:
            self.skipTest("未安装 node，无法执行页面脚本")
        script = (self.PRELUDE.replace("__ORIGIN__", rm.ORIGIN).replace("__REPLIES__", json.dumps(replies))
                  + rm._PAGE_JS.replace("__ORIGIN__", rm.ORIGIN).replace("__JOB__", json.dumps(job, ensure_ascii=False))
                  + ".then(r => console.log(JSON.stringify({page: JSON.parse(r), calls})));")
        proc = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout.strip().splitlines()[-1])

    def test_write_steps_send_each_body_exactly_once_serialized(self):
        save = {"type": "FE_METRIC", "appkey": "FE_a", "title": "t", "aggMethods": ["COUNT"], "baseKeys": {"f2s_metric": "m"}}
        job = {"kind": "steps", "steps": [
            {"name": "保存指标", "method": "POST", "url": "/scout/api/metrics/save", "body": save, "captureId": True},
            {"name": "保存维度", "method": "POST", "url": "/scout/api/tags/save", "needsNewId": True,
             "body": {"metricId": "__NEW_ID__", "scoutTagList": [{"metricId": "__NEW_ID__", "tagName": "node", "limit": 5}]}},
            {"name": "保存口径", "method": "POST", "url": "/api/prism/metric/definition/batch/create", "api": "prism", "needsNewId": True,
             "body": {"items": [{"metricId": "__NEW_ID__", "definition": "口径", "appkey": "FE_a"}]}},
        ]}
        out = self.run_page(job, {
            "/scout/api/access/isAdmin": {"code": 10000, "success": True, "result": True},
            "/scout/api/metrics/save": {"code": 10000, "success": True, "result": {"id": 4242}},
            "/scout/api/tags/save": {"code": 10000, "success": True, "result": {"node": 1}},
            "/api/prism/metric/definition/batch/create": {"error": None, "data": "新增: 1, 更新: 0"},
        })
        self.assertTrue(out["page"]["ok"], out)
        self.assertEqual(out["page"]["newId"], "4242")
        posts = [c for c in out["calls"] if c["method"] == "POST"]
        self.assertEqual([c["url"] for c in posts], [s["url"] for s in job["steps"]])
        self.assertFalse(any(c["isString"] for c in posts), "请求体被重复序列化成字符串")
        self.assertEqual(posts[0]["body"], save)
        self.assertEqual(posts[1]["body"], {"metricId": "4242", "scoutTagList": [{"metricId": "4242", "tagName": "node", "limit": 5}]})
        self.assertEqual(posts[2]["body"], {"items": [{"metricId": "4242", "definition": "口径", "appkey": "FE_a"}]})

    def test_write_steps_stop_after_first_failure(self):
        job = {"kind": "steps", "steps": [
            {"name": "保存指标", "method": "POST", "url": "/scout/api/metrics/save", "body": {"a": 1}, "captureId": True},
            {"name": "保存维度", "method": "POST", "url": "/scout/api/tags/save", "needsNewId": True, "body": {"metricId": "__NEW_ID__"}},
        ]}
        out = self.run_page(job, {
            "/scout/api/access/isAdmin": {"code": 10000, "success": True, "result": True},
            "/scout/api/metrics/save": {"code": 10000, "success": True, "result": {"status": 400, "message": "Bad Request"}},
        })
        self.assertFalse(out["page"]["ok"])
        self.assertEqual([r["ok"] for r in out["page"]["results"]], [False])
        self.assertEqual([c["url"] for c in out["calls"] if c["method"] == "POST"], ["/scout/api/metrics/save"])


if __name__ == "__main__":
    unittest.main()
