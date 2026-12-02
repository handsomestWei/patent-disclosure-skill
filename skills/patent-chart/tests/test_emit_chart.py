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
    NONE_ANALYSIS,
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


def _html_data(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    match = re.search(r'<script id="chart-data" type="application/json">(.*?)</script>', text, re.S)
    assert match, "HTML 未内联 chart-data"
    return json.loads(match.group(1))


def _html_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class EmitChartTests(unittest.TestCase):
    def test_md_has_disclaimer_and_pending(self) -> None:
        text = render_chart_md(normalize_chart(_payload()))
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
            paths = write_chart_bundle(_payload(), output_dir=Path(tmp), case_id="demo", offline=True)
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
        raw = _payload()
        raw["scene"] = "fto"
        chart = normalize_chart(raw)
        self.assertEqual(chart["cells"][0]["risk"], "高")
        self.assertTrue(chart["cells"][0]["review_required"])
        self.assertEqual(chart["cells"][1]["risk"], "未见")
        self.assertFalse(chart["cells"][1]["review_required"])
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
        raw = _payload()
        raw["scene"] = "infringement"
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_chart_bundle(raw, output_dir=Path(tmp), case_id="eou", offline=True)
            html = _html_text(paths["html"])
            data = _html_data(paths["html"])
        self.assertEqual(data["meta"]["scene"], "infringement")
        self.assertEqual(data["cells"]["F4|D1"]["miss"], ["密封圈"])
        self.assertEqual(data["cells"]["F3|D1"]["s"], "无")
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
        raw["cells"][0]["cite"] = "§10.1"
        raw["cells"][0]["desc_para"] = ""
        raw["cells"][1]["column_id"] = "S1"
        raw["cells"][2]["column_id"] = "S1"
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_chart_bundle(raw, output_dir=Path(tmp), case_id="sep", offline=True)
            data = _html_data(paths["html"])
        self.assertEqual(data["docs"][0]["kind"], "standard")
        self.assertEqual(data["meta"]["scene"], "sep")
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

    def test_none_cell_gets_analysis(self) -> None:
        chart = normalize_chart(_payload())
        none = next(cell for cell in chart["cells"] if cell["feature_id"] == "F3")
        self.assertEqual(none["strength"], "无")
        self.assertEqual(none["analysis"], NONE_ANALYSIS)
        self.assertTrue(none["analysis"].startswith("对应："))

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

    def test_empty_analysis_warning_skips_none_cells(self) -> None:
        raw = _payload()
        raw["cells"][0]["analysis"] = ""
        notes = chart_warnings(normalize_chart(raw))
        joined = " ".join(notes)
        self.assertIn("EMPTY_ANALYSIS:F1/D1", joined)
        self.assertNotIn("F3/D1", joined)


if __name__ == "__main__":
    unittest.main()
