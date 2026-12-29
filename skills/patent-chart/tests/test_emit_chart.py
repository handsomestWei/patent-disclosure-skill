# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from emit_chart import (
    DISCLAIMER,
    _find_reader_by_pub,
    chart_html_name,
    chart_warnings,
    dump_yaml,
    main,
    normalize_chart,
    render_chart_md,
    write_chart_bundle,
)


def _payload() -> dict:
    return {
        "scene": "invalidity",
        "left": {"pub_number": "CN219812345U", "features_path": "outputs/patent_reader/run/claim_features.json"},
        "features": [
            {"feature_id": "F1", "claim_no": 1, "text": "壳体与端盖围出冷却腔"},
            {"feature_id": "F3", "claim_no": 1, "text": "桥接筋连通两区"},
            {"feature_id": "F4", "claim_no": 2, "text": "根据权利要求1所述的装置，还包括密封圈"},
        ],
        "columns": [
            {
                "id": "D1",
                "label": "CN216600001U",
                "pub_number": "CN216600001U",
                "source_url": "http://epub.cnipa.gov.cn/patent/CN216600001U",
            }
        ],
        "highlights": [
            {"id": "H1", "label": "冷却腔", "claim": "冷却腔", "evidence": "冷却空腔"},
        ],
        "cells": [
            {
                "feature_id": "F1",
                "column_id": "D1",
                "strength": "强",
                "quote": "壳体与端盖形成冷却空腔，并且在周向均布多条加强筋以承受热负荷。" * 2,
                "analysis": "对应：权要的冷却腔对应说明书里的冷却空腔。\n差别：对照未写端盖如何密封。\n依据：说明书 [0021]。",
                "source_url": "http://epub.cnipa.gov.cn/patent/CN216600001U",
                "desc_para": "0021",
                "cite": "对比文件1 · 说明书 [0021]",
                "covered": ["冷却腔", "壳体与端盖"],
                "missing": ["密封结构"],
            },
            {
                "feature_id": "F3",
                "column_id": "D1",
                "strength": "无",
                "quote": "",
                "analysis": "",
                "source_url": "",
                "desc_para": "",
            },
            {
                "feature_id": "F4",
                "column_id": "D1",
                "strength": "弱",
                "quote": "周向均布加强筋。",
                "analysis": "对应：仅加强筋片段。\n差别：未见密封圈。\n依据：说明书 [0021]。",
                "source_url": "http://epub.cnipa.gov.cn/patent/CN216600001U",
                "desc_para": "0021",
                "cite": "对比文件1 · 说明书 [0021]",
                "covered": ["加强筋"],
                "missing": ["密封圈"],
            },
        ],
    }


def _with_description(raw: dict, folder: Path, paragraphs: dict | None = None) -> dict:
    path = folder / "description_paragraphs.json"
    data = {
        "pub_number": raw["columns"][0]["pub_number"],
        "paragraphs": paragraphs or {"0021": raw["cells"][0]["quote"]},
    }
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    raw["columns"][0]["path"] = str(path)
    return raw


def _product(scene: str = "fto") -> dict:
    raw = _payload()
    raw["scene"] = scene
    raw["columns"] = [{"id": "D1", "label": "冷却器 A 型", "source_url": "https://example.invalid/a"}]
    for c in (raw["cells"][0], raw["cells"][2]):
        c.update(verification="已核", cite="A 型产品手册第 3 页 · 结构", desc_para="", source_url="")
    return raw


def _html_data(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    match = re.search(r'<script id="chart-data" type="application/json">(.*?)</script>', text, re.S)
    assert match, "HTML 未内联 chart-data"
    return json.loads(match.group(1))


def _html_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


Q1, Q2 = "belt:claims:v1:C1:F1", "belt:claims:v1:C2:F1"


def _qualified() -> dict:
    return {
        "scene": "oa", "left": {"case_id": "belt", "version": "v1"},
        "features": [
            {"feature_id": "F1", "qualified_id": Q1, "claim_no": 1, "text": "壳体具有冷却腔"},
            {"feature_id": "F1", "qualified_id": Q2, "claim_no": 2, "text": "根据权利要求1所述的装置，具有密封圈"},
        ],
        "columns": [{"id": "D1", "pub_number": "CN123456A"}],
        "cells": [{"qualified_id": Q2, "column_id": "D1", "verification": "已核", "strength": "强",
                   "quote": "装置具有密封圈", "cite": "附图 2", "covered": ["密封圈"]}],
        "rejections": [{"item": "第1条", "qualified_ids": [Q2], "column_ids": ["D1"]}],
    }


class QualifiedTests(unittest.TestCase):
    def test_repeated_local_id_has_separate_cells_warnings_and_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_chart_bundle(_qualified(), into=Path(tmp))
            chart = json.loads(_html_text(paths["json"]))
            data = _html_data(paths["html"])
            self.assertEqual(normalize_chart(chart), chart)
            self.assertEqual([c["qualified_id"] for c in chart["cells"]], [Q2, Q1])
            self.assertEqual(chart["rejections"][0]["qualified_ids"], [Q2])
            self.assertEqual(data["claims"][1]["chain_fids"], [Q1, Q2])
            self.assertEqual(data["cells"][Q1 + "|D1"]["s"], "待核")
            self.assertEqual(data["cells"][Q2 + "|D1"]["s"], "强")
            self.assertIn(Q1 + " × D1", render_chart_md(chart))
            self.assertIn("UNVERIFIED:" + Q1 + "/D1", chart_warnings(chart))
            self.assertTrue(any("密封圈" in h["claim"] for h in chart["highlights"]))
            original = paths["json"].read_bytes()
            self.assertNotEqual(main(["--offline", "--json", str(paths["json"]), "--into", tmp]), 0)
            self.assertEqual(original, paths["json"].read_bytes())

    def test_mismatch_ambiguity_duplicate_rejected(self):
        for change in (
            lambda r: r.update(case_id="other"),
            lambda r: r["left"].update(version="v0"),
            lambda r: r["features"][1].update(claim_no=1),
            lambda r: r["features"][1].update(qualified_id=Q2.replace("v1", "v2")),
            lambda r: r["cells"][0].update(qualified_id=Q1.replace("belt", "other")),
            lambda r: r["cells"][0].update(qualified_id="", feature_id="F1"),
            lambda r: r["cells"][0].update(feature_id="F2"),
            lambda r: r["cells"][0].update(claim_no=1),
            lambda r: r["cells"].append(dict(r["cells"][0])),
            lambda r: r["rejections"][0].update(qualified_ids=[], feature_ids=["F1"]),
            lambda r: r["rejections"][0].update(qualified_ids=[Q2.replace("v1", "v3")]),
            lambda r: r["rejections"][0].update(feature_ids=["F2"]),
        ):
            raw = _qualified()
            change(raw)
            with self.subTest(payload=raw), self.assertRaises(ValueError):
                normalize_chart(raw)
        with tempfile.TemporaryDirectory() as tmp:
            session = Path(tmp)
            (session / "intake.json").write_text('{"case_id":"other"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                normalize_chart(_qualified(), session=session)

    def test_search_candidate_cannot_inherit_strength(self):
        for key in ("cells", "columns"):
            raw = _qualified()
            raw[key][0]["covers_feature"] = None
            chart = normalize_chart(raw)
            cell = chart["cells"][0]
            self.assertIsNone(cell["covers_feature"])
            self.assertEqual((cell["strength"], cell["verification"], cell["covered"]), ("待核", "未核", []))
            self.assertEqual(normalize_chart(chart)["cells"], chart["cells"])

    def test_reader_id_with_paragraph_and_unique_old_reference(self):
        raw = _qualified()
        qid = "CN123456A:publication:A:C2:F1:P0012"
        raw["left"] = {"pub_number": "CN123456A", "version": "A"}
        raw["features"] = [{**raw["features"][1], "qualified_id": qid}]
        raw["cells"][0].update(qualified_id="", feature_id="F1")
        raw["rejections"][0].update(feature_ids=["F1"], qualified_ids=[])
        chart = normalize_chart(raw)
        self.assertEqual(chart["cells"][0]["qualified_id"], qid)
        self.assertEqual(chart["rejections"][0]["qualified_ids"], [qid])
        raw["left"]["pub_number"] = "CN123456B"
        with self.assertRaises(ValueError):
            normalize_chart(raw)


class EmitChartTests(unittest.TestCase):
    def test_md_has_disclaimer_and_pending(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            text = render_chart_md(normalize_chart(_with_description(_payload(), Path(tmp))))
        self.assertIn("不构成法律意见", text)
        self.assertIn("F3 × D1", text)
        self.assertIn("| F1 |", text)
        self.assertIn("很强", text)
        self.assertIn("对照表-{场景}-{时间戳}.html", text)
        self.assertNotIn(".xlsx", text)
        self.assertNotIn("应当无效", text)
        self.assertIn(DISCLAIMER[:12], text)
        self.assertIn("冷却空腔", text)
        self.assertIn("冷却腔", text)
        self.assertNotIn("对上了", text)

    def test_yaml_dump_features(self) -> None:
        y = dump_yaml(normalize_chart(_payload()))
        self.assertIn("feature_id: F1", y)
        self.assertIn("scene: invalidity", y)
        self.assertIn("id: H1", y)

    def test_bundle_html_not_xlsx(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = _with_description(_payload(), Path(tmp))
            paths = write_chart_bundle(raw, output_dir=Path(tmp), case_id="demo", offline=True)
            self.assertTrue(paths["html"].is_file())
            self.assertTrue(paths["json"].is_file())
            self.assertFalse((paths["dir"] / "chart.md").exists())
            self.assertFalse((paths["dir"] / "chart.yaml").exists())
            self.assertFalse(list(paths["dir"].glob("*.docx")))
            self.assertFalse(list(paths["dir"].glob("*.xlsx")))
            html = _html_text(paths["html"])
            data = _html_data(paths["html"])
            self.assertIn("冷却空腔", html)
            self.assertIn("不构成法律意见", html)
            self.assertNotIn("应当无效", html)
            self.assertNotIn("Very Strong", html)
            self.assertEqual(data["meta"]["scene"], "invalidity")
            self.assertEqual(data["meta"]["scene_zh"], "无效对照")
            self.assertEqual(data["cells"]["F1|D1"]["s"], "强")
            self.assertEqual(data["cells"]["F1|D1"]["verification"], "摘录相符")
            self.assertIn("0021", data["cells"]["F1|D1"]["paras"])
            claim2 = next(c for c in data["claims"] if c["no"] == 2)
            self.assertFalse(claim2["ind"])
            self.assertEqual(claim2["parent"], 1)
            self.assertIn("F1", claim2["chain_fids"])
            self.assertIn("F4", claim2["fids"])

    def test_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in.json"
            src.write_text(json.dumps(_payload(), ensure_ascii=False), encoding="utf-8")
            out = Path(tmp) / "out"
            self.assertEqual(
                main(["--json", str(src), "--output-dir", str(out), "--case-id", "demo", "--offline"]),
                0,
            )
            self.assertTrue(list(out.glob("demo_*/对照表-无效对照-*.html")))
            self.assertTrue(list(out.glob("demo_*/chart.json")))
            self.assertFalse(list(out.glob("demo_*/chart.md")))
            self.assertFalse(list(out.glob("demo_*/*.xlsx")))

    def test_cjk_wrap_spaces_tidied(self) -> None:
        raw = _payload()
        raw["cells"][0]["quote"] = "以及皮肤固定 座，所述外壳"
        chart = normalize_chart(raw)
        self.assertIn("皮肤固定座", chart["cells"][0]["quote"])
        self.assertNotIn("固定 座", chart["cells"][0]["quote"])

    def test_chart_clips_quote(self) -> None:
        para = (
            "一种持续血糖监测装置，包括外壳、置于所述外壳内的助针组件，以及皮肤固定座，"
            "所述外壳的一端设有开口，所述监测装置还包括设置于所述助针组件一端的触发罩，"
            "所述触发罩具有用于与皮肤接触的抵顶部，所述助针组件能够朝向所述开口运动。"
            "上述结构用于说明截取窗口，前后还铺了不相关的实施例文字。" * 2
        )
        raw = _payload()
        raw["features"] = [
            {"feature_id": "F1", "claim_no": 1, "text": "所述壳体组件包括外壳"},
            {"feature_id": "F2", "claim_no": 1, "text": "所述外壳的一端设有开口"},
            {"feature_id": "F3", "claim_no": 1, "text": "所述壳体组件包括外壳"},
        ]
        raw["highlights"] = []
        raw["cells"] = [
            {
                "feature_id": "F1",
                "column_id": "D1",
                "strength": "中",
                "quote": para,
                "analysis": "对应：外壳。\n差别：无壳体组件名称。\n依据：说明书 [0009]。",
                "desc_para": "0009",
                "cite": "对比文件1 · 说明书 [0009]",
                "covered": ["外壳"],
            },
            {
                "feature_id": "F2",
                "column_id": "D1",
                "strength": "中",
                "quote": para,
                "analysis": "对应：开口。\n差别：无。\n依据：说明书 [0009]。",
                "desc_para": "0009",
                "cite": "对比文件1 · 说明书 [0009]",
                "covered": ["开口"],
            },
            {
                "feature_id": "F3",
                "column_id": "D1",
                "strength": "中",
                "quote": para,
                "analysis": "对应：外壳。\n差别：无。\n依据：说明书 [0009]。",
                "desc_para": "0009",
                "cite": "对比文件1 · 说明书 [0009]",
                "covered": ["外壳"],
            },
        ]
        with tempfile.TemporaryDirectory() as tmp:
            _with_description(raw, Path(tmp), {"0009": para})
            paths = write_chart_bundle(raw, output_dir=Path(tmp), case_id="clip", offline=True)
            data = _html_data(paths["html"])
        clip1 = data["cells"]["F1|D1"]["clip"] or data["cells"]["F1|D1"]["quote"]
        clip2 = data["cells"]["F2|D1"]["clip"] or data["cells"]["F2|D1"]["quote"]
        self.assertIn("开口", clip2)
        self.assertIn("外壳", clip1)
        self.assertTrue(data["cells"]["F2|D1"]["clip"])
        self.assertLess(len(clip2), len(para))
        self.assertNotEqual(clip1, clip2)

    def test_into_session_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            session = Path(tmp) / "20260929-120000"
            session.mkdir()
            (session / "intake.json").write_text("{}", encoding="utf-8")
            src = Path(tmp) / "in.json"
            src.write_text(json.dumps(_payload(), ensure_ascii=False), encoding="utf-8")
            self.assertEqual(main(["--json", str(src), "--into", str(session), "--offline"]), 0)
            self.assertTrue((session / "对照表-无效对照-20260929-120000.html").is_file())
            self.assertTrue((session / "intake.json").is_file())
            self.assertFalse((session / "chart.xlsx").exists())
            self.assertFalse(list(Path(tmp).glob("demo_*")))

    def test_html_named_with_scene_and_stamp(self) -> None:
        self.assertEqual(
            chart_html_name({"scene": "patentability"}, "20260929-232749"),
            "对照表-可专利性-20260929-232749.html",
        )
        self.assertEqual(
            chart_html_name({"scene": "infringement"}, "20260929-232749-2"),
            "对照表-侵权对照-20260929-232749-2.html",
        )
        with tempfile.TemporaryDirectory() as tmp:
            session = Path(tmp) / "20260929-232749"
            paths = write_chart_bundle(_payload(), into=session, offline=True)
            self.assertEqual(paths["html"].name, "对照表-无效对照-20260929-232749.html")
            raw = _payload()
            raw["scene"] = "fto"
            paths = write_chart_bundle(raw, into=session, offline=True)
            self.assertEqual(paths["html"].name, "对照表-FTO初筛-20260929-232749.html")

    def test_oa_rejection_view(self) -> None:
        raw = _payload()
        raw["scene"] = "oa"
        raw["rejections"] = [
            {
                "id": "R1",
                "item": "第1条",
                "statute": "专利法第22条第3款",
                "examiner_view": "审查员认为权利要求1相对于对比文件1不具备创造性。",
                "feature_ids": ["F1", "F3"],
                "column_ids": ["D1"],
            }
        ]
        chart = normalize_chart(raw)
        self.assertEqual(chart["rejections"][0]["item"], "第1条")
        self.assertEqual(
            chart_html_name(chart, "20260930-093000"),
            "对照表-审查答复-20260930-093000.html",
        )
        with tempfile.TemporaryDirectory() as tmp:
            session = Path(tmp) / "20260930-093000"
            paths = write_chart_bundle(raw, into=session, offline=True)
            html = _html_text(paths["html"])
            data = _html_data(paths["html"])
        self.assertEqual(paths["html"].name, "对照表-审查答复-20260930-093000.html")
        self.assertEqual(data["meta"]["scene"], "oa")
        self.assertEqual(data["rejections"][0]["item"], "第1条")
        self.assertIn("专利法第22条第3款", data["rejections"][0]["statute"])
        self.assertNotIn("应当无效", html)

    def test_fto_risk_in_html(self) -> None:
        raw = _product()
        chart = normalize_chart(raw)
        self.assertEqual(chart["cells"][0]["risk"], "高")
        self.assertTrue(chart["cells"][0]["review_required"])
        self.assertEqual(chart["cells"][1]["risk"], "待核")
        self.assertTrue(chart["cells"][1]["review_required"])
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_chart_bundle(raw, output_dir=Path(tmp), case_id="fto", offline=True)
            data = _html_data(paths["html"])
            html = _html_text(paths["html"])
        self.assertEqual(data["meta"]["scene"], "fto")
        self.assertEqual(data["cells"]["F1|D1"]["risk"], "高")
        self.assertTrue(data["cells"]["F1|D1"]["review"])
        self.assertEqual(data["docs"][0]["kind"], "product")
        self.assertIn("须人审", html)
        self.assertNotIn("可以自由实施", html)
        self.assertNotIn("构成侵权", html)

    def test_infringement_gap_view(self) -> None:
        raw = _product("infringement")
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_chart_bundle(raw, output_dir=Path(tmp), case_id="eou", offline=True)
            html = _html_text(paths["html"])
            data = _html_data(paths["html"])
        self.assertEqual(data["meta"]["scene"], "infringement")
        self.assertEqual(data["cells"]["F4|D1"]["miss"], ["密封圈"])
        self.assertEqual(data["cells"]["F3|D1"]["s"], "待核")
        self.assertIn("密封圈", html)
        self.assertNotIn("构成侵权", html)

    def test_patentability_has_no_scene_tab(self) -> None:
        raw = _payload()
        raw["scene"] = "patentability"
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_chart_bundle(raw, output_dir=Path(tmp), case_id="pat", offline=True)
            data = _html_data(paths["html"])
        self.assertEqual(data["meta"]["scene"], "patentability")
        self.assertEqual(data["docs"][0]["kind"], "patent")
        self.assertFalse(data["rejections"])

    def test_sep_uses_standard_kind_and_excerpt_source(self) -> None:
        raw = _payload()
        raw["scene"] = "sep"
        raw["columns"][0] = {
            "id": "S1",
            "label": "GB/T 1234-2020",
            "pub_number": "GB/T 1234-2020",
            "kind": "standard",
            "source_url": "",
        }
        raw["cells"][0]["column_id"] = "S1"
        raw["cells"][0]["verification"] = "已核"
        raw["cells"][0]["cite"] = "§10.1"
        raw["cells"][0]["desc_para"] = ""
        raw["cells"][1]["column_id"] = "S1"
        raw["cells"][2]["column_id"] = "S1"
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_chart_bundle(raw, output_dir=Path(tmp), case_id="sep", offline=True)
            data = _html_data(paths["html"])
        self.assertEqual(data["docs"][0]["kind"], "standard")
        self.assertEqual(data["meta"]["scene"], "sep")
        self.assertEqual(data["cells"]["F1|S1"]["s"], "强")
        self.assertEqual(data["sources"]["S1"]["kind"], "excerpt")
        self.assertTrue(data["sources"]["S1"]["paras"])

    def test_unpublished_left_fallback(self) -> None:
        raw = _payload()
        raw["left"] = {"pub_number": "", "title": ""}
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_chart_bundle(raw, output_dir=Path(tmp), case_id="local", offline=True)
            data = _html_data(paths["html"])
        self.assertEqual(data["meta"]["left"]["pub"], "未公开方案")

    def test_cite_without_url_is_not_missing_source(self) -> None:
        raw = _payload()
        raw["scene"] = "sep"
        raw["cells"][0]["source_url"] = ""
        raw["cells"][0]["desc_para"] = ""
        raw["cells"][0]["cite"] = "标准 §10.1"
        chart = normalize_chart(raw)
        self.assertEqual(chart["cells"][0]["cite"], "标准 §10.1")
        with tempfile.TemporaryDirectory() as tmp:
            data = _html_data(write_chart_bundle(raw, output_dir=Path(tmp), case_id="cite", offline=True)["html"])
        self.assertEqual(data["cells"]["F1|D1"]["cite"], "标准 §10.1")
        self.assertFalse(data["cells"]["F1|D1"]["paras"])

    def test_multi_para_cite_split_buttons(self) -> None:
        raw = _payload()
        raw["cells"][0]["cite"] = "对比文件1 · 说明书 [0006][0090]"
        raw["cells"][0]["desc_para"] = ""
        with tempfile.TemporaryDirectory() as tmp:
            html_path = write_chart_bundle(raw, output_dir=Path(tmp), case_id="paras", offline=True)["html"]
            html = _html_text(html_path)
            data = _html_data(html_path)
        self.assertEqual(data["cells"]["F1|D1"]["paras"], ["0006", "0090"])
        self.assertIn("function jumpCite(", html)
        self.assertIn("data-para=", html)
        self.assertIn("srcJump", html)

    def test_self_contained_csp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html = _html_text(write_chart_bundle(_payload(), output_dir=Path(tmp), case_id="csp", offline=True)["html"])
        self.assertIn("connect-src 'none'", html)
        self.assertIn("script-src 'unsafe-inline'", html)
        self.assertNotIn("http://api.github.com", html)

    def test_unknown_never_becomes_a_negative_finding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for fields in ({}, {"strength": "无"}, {"strength": "无法判断"}, {"strength": "强"},
                           {"strength": "无", "analysis": "对应：对照材料未见该限定。\n差别：该特征未记载。\n依据：已核对照原文。"}):
                with self.subTest(fields=fields):
                    raw = _payload()
                    raw["features"] = raw["features"][:1]
                    raw["cells"] = [{"feature_id": "F1", "column_id": "D1", **fields}]
                    paths = write_chart_bundle(raw, into=Path(tmp), offline=True)
                    text = _html_text(paths["html"])
                    cell = json.loads(paths["json"].read_text(encoding="utf-8"))["cells"][0]
                    self.assertEqual((cell["strength"], cell["verification"]), ("待核", "未核"))
                    self.assertTrue(cell["review_required"])
                    self.assertEqual(cell["analysis"], "")
                    self.assertNotIn("已核对照原文", text)
                    self.assertNotIn("该特征未记载", text)
                    self.assertIn("待核 · 未核", text.split("</noscript>")[0])
                    view = _html_data(paths["html"])["cells"]["F1|D1"]
                    self.assertEqual((view["s"], view["verification"]), ("待核", "未核"))
                    self.assertEqual(view["review_reason"], cell["review_reason"])

    def test_no_documents_or_missing_cells(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = _product()
            raw["cells"] = raw["cells"][:1]
            paths = write_chart_bundle(raw, into=Path(tmp))
            data = _html_data(paths["html"])
            cells = json.loads(paths["json"].read_text(encoding="utf-8"))["cells"]
            self.assertEqual(len(cells), 3)
            self.assertEqual(data["cells"]["F3|D1"]["s"], "待核")
            self.assertTrue(data["cells"]["F3|D1"]["review"])
            self.assertIn("缺格", cells[1]["review_reason"])
            raw["columns"] = []
            paths = write_chart_bundle(raw, into=Path(tmp))
            self.assertEqual(_html_data(paths["html"])["docs"], [])
            self.assertIn("缺少对照对象，待核", _html_text(paths["html"]))
            self.assertNotIn("已核对照原文", _html_text(paths["html"]))
            self.assertTrue(all(c["strength"] == "待核" for c in normalize_chart(raw)["cells"]))

    def test_verification_is_separate_from_strength(self) -> None:
        for status, strength, expected in [
            ("未取得", "强", "待核"), ("未核", "中", "待核"), ("不详", "强", "待核"),
            ("已核", "非法", "待核"), ("已核", "无", "待核"), ("明确不同", "强", "待核"),
            ("核过未见", "无", "无"), ("明确不同", "无", "无"), ("已核", "中", "中"),
        ]:
            with self.subTest(status=status, strength=strength):
                raw = _product()
                item = raw["cells"][0]
                item.update(verification=status, strength=strength, analysis="手册第 3 页只列风冷结构。")
                if status == "核过未见":
                    item["quote"] = ""
                chart = normalize_chart(raw)
                cell = chart["cells"][0]
                self.assertEqual(cell["strength"], expected)
                if expected == "待核":
                    self.assertEqual(cell["verification"], "未取得" if status == "未取得" else "未核")
                    self.assertEqual(cell["risk"], "待核")
                    self.assertTrue(cell["review_required"])
                    self.assertFalse(cell["covered"] or cell["missing"])
                else:
                    self.assertEqual(cell["verification"], status)
                self.assertEqual(normalize_chart(chart)["cells"], chart["cells"])

    def test_manual_sources_need_specific_location_quote_and_verification(self) -> None:
        for scene, cite in (("fto", "产品手册 · 第 3 页"), ("sep", "§10.1"), ("oa", "附图 2")):
            for override in ({"cite": ""}, {"cite": "见链接"}, {"quote": ""}, {"verification": ""},
                             {"strength": "无", "verification": "核过未见", "analysis": ""},
                             {"strength": "无", "verification": "明确不同", "quote": ""},
                             {"cite": "https://example.invalid/10.1"}, {}):
                with self.subTest(scene=scene, override=override):
                    raw = _product(scene)
                    raw["cells"][0].update(cite=cite, source_url="https://example.invalid/evidence")
                    raw["cells"][0].update(override)
                    cell = normalize_chart(raw)["cells"][0]
                    self.assertEqual(cell["strength"], "待核" if override else "强")

    def test_text_match_does_not_override_unknown_input(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = _with_description(_payload(), Path(tmp))
            for fields in ({"strength": None}, {"strength": "无"}, {"strength": "非法"},
                           {"verification": "未取得"}, {"verification": "未核"}, {"verification": "非法"}):
                with self.subTest(fields=fields):
                    raw["cells"][0] = {**_payload()["cells"][0], **fields}
                    self.assertEqual(normalize_chart(raw)["cells"][0]["strength"], "待核")

    def test_local_paragraph_and_quote_validation_precedes_json_and_html(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            raw = _with_description(_payload(), folder, {"0021": "冷却 空腔由壳体限定。", "0022": "仅公开风机。"})
            raw["scene"] = "oa"
            # 实际导出经 intake 回取同版本路径，不能先写出未核的强判断。
            column = raw["columns"][0]
            right = {"pub_number": column["pub_number"], "path": column.pop("path")}
            (folder / "intake.json").write_text(json.dumps({"right": [right]}), encoding="utf-8")
            for para, cite, quote, expected in [
                ("21", "[0021]", "冷却空腔", "强"),
                ("", "[0021][0022]", "仅公开风机", "强"),
                ("0021", "[0021]", "仅公开风机", "待核"),
                ("0021", "[0022]", "冷却空腔", "待核"),
                ("0021", "[0021][0022]", "仅公开风机", "待核"),
                ("", "[0021][9999]", "冷却空腔", "待核"),
                ("9999", "", "冷却空腔", "待核"),
                ("", "", "冷却空腔", "待核"),
                ("0021", "[0021]", "", "待核"),
            ]:
                with self.subTest(para=para, cite=cite, quote=quote):
                    raw["cells"][0].update(desc_para=para, cite=cite, quote=quote, verification="已核")
                    paths = write_chart_bundle(raw, into=folder)
                    cell = json.loads(paths["json"].read_text(encoding="utf-8"))["cells"][0]
                    data = _html_data(paths["html"])
                    view = data["cells"]["F1|D1"]
                    self.assertEqual(cell["strength"], expected)
                    self.assertEqual(view["s"], expected)
                    self.assertEqual(view["verification"], cell["verification"])
                    self.assertEqual(view["review"], expected == "待核")
                    self.assertEqual(data["sources"]["D1"]["kind"], "patent")

    def test_missing_malformed_and_wrong_version_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder / "description_paragraphs.json"
            raw = _payload()
            raw["columns"][0]["path"] = str(path)
            raw["cells"][0]["verification"] = "已核"
            wrong = {"pub_number": "CN216600001B", "paragraphs": {"0021": raw["cells"][0]["quote"] + "错误版本专有内容"}}
            for body in (None, "{", "[]", json.dumps(wrong), json.dumps({"paragraphs": wrong["paragraphs"]})):
                with self.subTest(body=body):
                    if body is not None:
                        path.write_text(body, encoding="utf-8")
                    paths = write_chart_bundle(raw, into=folder)
                    view = _html_data(paths["html"])
                    self.assertEqual(view["cells"]["F1|D1"]["s"], "待核")
                    self.assertEqual(view["sources"]["D1"]["kind"], "excerpt")
                    self.assertNotIn("错误版本专有内容", _html_text(paths["html"]))

    def test_find_reader_by_pub_number(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "outputs" / "patent_reader" / "read-CN123456A-1"
            folder.mkdir(parents=True)
            (folder / "description_paragraphs.json").write_text(
                json.dumps({"pub_number": "CN123456A", "paragraphs": {"0001": "冷却空腔"}}, ensure_ascii=False),
                encoding="utf-8",
            )
            self.assertEqual(_find_reader_by_pub("CN123456A", root), folder)
            self.assertIsNone(_find_reader_by_pub("CN000000A", root))
            self.assertIsNone(_find_reader_by_pub("CN123456", root))

    def test_empty_analysis_warning_skips_none_cells(self) -> None:
        raw = _payload()
        raw["cells"][0]["analysis"] = ""
        with tempfile.TemporaryDirectory() as tmp:
            notes = chart_warnings(normalize_chart(_with_description(raw, Path(tmp))))
        joined = " ".join(n for n in notes if n.startswith("EMPTY_ANALYSIS:"))
        self.assertIn("EMPTY_ANALYSIS:F1/D1", joined)
        self.assertNotIn("F3/D1", joined)
        self.assertTrue(any(n.startswith("UNVERIFIED:F3/D1") for n in notes))


class OfflineViewTests(unittest.TestCase):
    def test_missing_cell_in_actual_html_views(self) -> None:
        """可选浏览器回归：只用已安装的 Chromium，离线打开本次导出的文件。"""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("本机未安装 Playwright")
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            if not Path(pw.chromium.executable_path).is_file():
                self.skipTest("本机未安装 Playwright Chromium")
            browser = pw.chromium.launch(executable_path=pw.chromium.executable_path, headless=True)
            page = browser.new_page(offline=True)
            page.set_default_timeout(3000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            for scene, tab in (("fto", "risk"), ("infringement", "gaps"), ("invalidity", "path"),
                               ("oa", "oa"), ("sep", ""), ("patentability", "")):
                with self.subTest(scene=scene):
                    raw = _product(scene)
                    raw["features"] = raw["features"][:2]
                    raw["cells"] = raw["cells"][:1]
                    raw["cells"][0]["cite"] = "§10.1" if scene == "sep" else "图 2"
                    path = write_chart_bundle(raw, into=Path(tmp))["html"]
                    page.goto(path.as_uri())
                    summary = page.locator("#summary").inner_text()
                    self.assertIn("1/2", summary)
                    self.assertIn("待核 · 保留候选" if scene == "fto" else "待核 1 格", summary)
                    for name in filter(None, ("chart", "matrix", "claims", tab)):
                        page.locator(f'[data-view="{name}"]').click()
                        text = page.locator("#view").inner_text()
                        self.assertIn("待核", text)
                        self.assertNotIn("不构成落入候选", text)
                        self.assertNotIn("未见对应原文", text)
                    page.locator('[data-view="chart"]').click()
                    page.locator('td.ev[data-f="F3"]').click()
                    detail = page.locator("#drawer.open #dr-body")
                    detail.wait_for(state="visible")
                    self.assertIn("缺格", detail.inner_text())
                    page.keyboard.press("Escape")
                    page.locator('#filters [data-act="pending"]').click()
                    self.assertTrue(page.locator('#row-F3').is_visible())
                    self.assertEqual(page.locator('#row-F1').is_visible(), scene in ("fto", "infringement"))
            raw = _product()
            raw["cells"][1].update(verification="核过未见", cite="A 型手册第 3 页", analysis="只核过手册第 3 页。")
            page.goto(write_chart_bundle(raw, into=Path(tmp) / "negative")["html"].as_uri())
            self.assertIn("核过未见", page.locator('#row-F3').inner_text())
            self.assertIn("须人审", page.locator("#summary").inner_text())
            raw["cells"][1].update(verification="已核", strength="中", quote="加强筋支撑两区。")
            page.goto(write_chart_bundle(raw, into=Path(tmp) / "complete")["html"].as_uri())
            self.assertIn("全部对应 · 须人审", page.locator("#summary").inner_text())
            raw = _product()
            raw["columns"] = []
            page.goto(write_chart_bundle(raw, into=Path(tmp))["html"].as_uri())
            self.assertIn("缺少对照对象", page.locator("#summary").inner_text())
            path = write_chart_bundle(_qualified(), into=Path(tmp) / "qualified")["html"]
            page.goto(path.as_uri())
            page.locator('[data-view="oa"]').click()
            self.assertEqual(page.locator('#view [data-row]').count(), 1)
            self.assertIn("C2:F1", page.locator('#view [data-row]').inner_text())
            page.locator(f'#view [data-f="{Q2}"]').click()
            self.assertIn("密封圈", page.locator("#drawer.open #dr-body").inner_text())
            page.reload()
            self.assertIn(Q2, page.locator("#drawer.open #dr-head").inner_text())
            self.assertFalse(errors)
            browser.close()


if __name__ == "__main__":
    unittest.main()
