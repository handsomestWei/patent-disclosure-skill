# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG / "tools"))

from divisional_md import load_view_contract, parse_check, parse_path  # noqa: E402
from emit_divisional_html import (  # noqa: E402
    HTML_DIR,
    REPO_SLUG,
    build_view_data,
    html_name,
    main,
    render_html,
    view_dict,
    write_divisional_html,
)

OFFLINE_REPO = {"url": f"https://github.com/{REPO_SLUG}", "stars": None, "forks": None}
STAMP = "2026-12-09 17:30"
FIXTURE = PKG / "tests" / "fixtures" / "divisional_sample"
EXTERNAL = re.compile(
    r"<link\b|<script[^>]+src=|@import|url\(\s*['\"]?https?:|fetch\(|XMLHttpRequest|WebSocket",
    re.I,
)
PRINT_MARK = re.compile(r"btn-print|打印\s*/\s*PDF|window\.print|buildPrint|#print-root")


def _payload(html: str) -> dict:
    raw = re.search(
        r'<script id="divisional-data" type="application/json">(.*?)</script>',
        html,
        re.S,
    ).group(1)
    return json.loads(raw)


class ParseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.contract = load_view_contract()
        self.parsed = parse_path(FIXTURE / "分案核对稿.md", self.contract)

    def test_scope_and_ids(self) -> None:
        names = [c["name"] for c in self.parsed["cases"]]
        self.assertEqual(names, ["母案", "分案一", "分案二", "分案三"])
        self.assertEqual([c["id"] for c in self.parsed["cases"]], ["M", "D1", "D2", "D3"])
        self.assertTrue(self.parsed["cases"][0]["mother"])
        self.assertEqual(
            self.parsed["cases"][0]["combo"],
            ["事件→本体映射", "实体/关系实例化", "分析接口输出"],
        )
        self.assertEqual(self.parsed["meta"]["app_no"], "CN202410000001.X")
        self.assertEqual(self.parsed["meta"]["filing_date"], "2024-03-12")
        self.assertEqual(self.parsed["meta"]["stage"], "filed")

    def test_overlap_and_verdict(self) -> None:
        by_id = {c["id"]: c for c in self.parsed["cases"]}
        self.assertTrue(any(f["name"] == "推理状态更新" and f["overlap"] for f in self.parsed["feats"]))
        self.assertEqual(by_id["M"]["verdict"], "keep")
        self.assertEqual(by_id["D1"]["verdict"], "write")
        self.assertEqual(by_id["D2"]["verdict"], "hold")
        self.assertEqual(by_id["D3"]["verdict"], "stop")

    def test_disc_maps_from_loc_without_case_column(self) -> None:
        rows = self.parsed["disc"]
        self.assertTrue(rows)
        self.assertEqual(rows[0]["case"], "M")
        self.assertEqual(rows[0]["support"], "recorded")
        miss = next(r for r in rows if r["feat"] == "智能体分工校验")
        self.assertEqual(miss["case"], "D3")
        self.assertEqual(miss["support"], "missing")
        implicit = next(r for r in rows if r["feat"] == "历史状态重建")
        self.assertEqual(implicit["support"], "implicit")

    def test_gaps_and_shared(self) -> None:
        self.assertEqual(self.parsed["gaps"][0]["level"], "missing")
        self.assertIn("智能体", self.parsed["gaps"][0]["title"])
        self.assertEqual(self.parsed["shared"][0], "实体")

    def test_two_cases_not_four(self) -> None:
        text = """# 核对

## 案件范围

| 案件 | 技术问题 | 独权必要特征组合 | 输入/输出 | 实施例/附图 | 可验证技术效果 |
|------|----------|------------------|-----------|-------------|---------------|
| 母案 | 问题甲 | A、B | 入→出 | 图1 | 效果 |
| 分案一 | 问题乙 | C | 入→出 | 图2 | 效果 |
"""
        parsed = parse_check(text, self.contract)
        self.assertEqual(len(parsed["cases"]), 2)
        self.assertEqual([c["id"] for c in parsed["cases"]], ["M", "D1"])
        self.assertFalse(any(f["overlap"] for f in parsed["feats"]))
        self.assertEqual(parsed["cases"][1]["verdict"], "write")


class RenderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.contract = load_view_contract()
        self.parsed = parse_path(FIXTURE / "分案核对稿.md", self.contract)
        self.data = build_view_data(
            self.parsed,
            contract=self.contract,
            directory=FIXTURE,
            repo=OFFLINE_REPO,
            generated=STAMP,
        )
        self.html = render_html(self.data)

    def test_single_file_and_offline(self) -> None:
        self.assertIsNone(EXTERNAL.search(self.html))
        csp = re.search(r'Content-Security-Policy" content="([^"]+)"', self.html).group(1)
        self.assertIn("connect-src 'none'", csp)
        self.assertIn("default-src 'none'", csp)
        for marker in ("__CSS__", "__JS__", "__DIVISIONAL_DATA__", "__NOSCRIPT__", "__DOC_TITLE__"):
            self.assertNotIn(marker, self.html)

    def test_no_print_controls(self) -> None:
        self.assertIsNone(PRINT_MARK.search(self.html))
        for path in (
            HTML_DIR / "divisional_view.html",
            HTML_DIR / "divisional_view.js",
            HTML_DIR / "divisional_view.css",
        ):
            self.assertIsNone(PRINT_MARK.search(path.read_text(encoding="utf-8")), path.name)

    def test_template_has_no_case_copy(self) -> None:
        shell = (HTML_DIR / "divisional_view.html").read_text(encoding="utf-8")
        js = (HTML_DIR / "divisional_view.js").read_text(encoding="utf-8")
        for needle in ("明确记载", "母案保留", "过程与边界", "打印"):
            self.assertNotIn(needle, shell)
            self.assertNotIn(needle, js)
        self.assertFalse((HTML_DIR / "divisional_view.yaml").exists())
        self.assertEqual(view_dict()["support"]["recorded"], "明确记载")
        self.assertNotIn("support_aliases", view_dict())

    def test_labels_come_from_contract(self) -> None:
        payload = _payload(self.html)
        self.assertEqual(payload["dict"]["support"]["recorded"], "明确记载")
        self.assertEqual(payload["dict"]["tabs"]["split"], "过程与边界")
        self.assertEqual(payload["dict"]["verdict"]["stop"], "停写")
        self.assertIn("明确记载", self.html)
        self.assertIn("过程与边界", self.html)
        self.assertIn("中国专利.skill", self.html)
        self.assertEqual(payload["meta"]["go"], "stop")
        self.assertEqual(payload["meta"]["overlap"], 1)
        self.assertEqual(len(payload["cases"]), 4)
        js = (HTML_DIR / "divisional_view.js").read_text(encoding="utf-8")
        self.assertIn('class="sk"', js)
        self.assertIn("data-pick-feat", js)
        self.assertNotIn("bound-grid", js)
        self.assertEqual(view_dict()["split_hint"][:4], "左为主题")

    def test_noscript_lists_cases(self) -> None:
        block = re.search(r"<noscript>(.*?)</noscript>", self.html, re.S).group(1)
        self.assertIn("母案", block)
        self.assertIn("分案三", block)
        self.assertIn("智能体分工校验", block)
        self.assertIn(self.contract["disclaimer"][:12], block)

    def test_repo_and_escape(self) -> None:
        self.assertIn("/stargazers", self.html)
        self.assertIn("/fork", self.html)
        hostile = json.loads(json.dumps(self.data))
        hostile["cases"][0]["problem"] = "</script><script>alert(1)</script>"
        out = render_html(hostile)
        self.assertNotIn("</script><script>alert(1)</script>", out)

    def test_write_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "page.html"
            path = write_divisional_html(
                FIXTURE,
                offline=True,
                repo=OFFLINE_REPO,
                generated=STAMP,
                out=out,
            )
            self.assertEqual(path, out)
            self.assertTrue(out.is_file())
            self.assertIn("推理状态更新", out.read_text(encoding="utf-8"))
            code = main(["--dir", str(FIXTURE), "--offline", "--out", str(out), "--generated", STAMP])
            self.assertEqual(code, 0)
            self.assertTrue(html_name("divisional_sample", "20261209-1730").startswith("分案核对-divisional_sample-"))


if __name__ == "__main__":
    unittest.main()
