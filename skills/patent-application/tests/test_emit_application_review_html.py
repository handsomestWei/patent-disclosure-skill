"""申请稿核对页：Word 被拦仍出页、旧 Word 不认领、外观无权要、图件边界与离线。"""
from __future__ import annotations

import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG / "tools"))

from emit_application_docx import main as emit_main  # noqa: E402
from emit_application_review_html import emit  # noqa: E402


def embedded(path: Path) -> dict:
    html = path.read_text(encoding="utf-8")
    return json.loads(re.search(r'id="data">(.*?)</script>', html, re.S)[1])


class ApplicationReviewHtmlTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "outputs" / "patent-application" / "散热装置_20261227090000"
        self.root.mkdir(parents=True)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def pages(self):
        return sorted(self.root.glob("申请稿核对-*.html"))

    def run_docx(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = emit_main(["--dir", str(self.root), "--offline"])
        return code, out.getvalue(), err.getvalue()

    def test_blocked_claims_word_still_gets_page_and_old_word_is_not_claimed(self):
        self.write("权利要求书.md", "1. 一种装置，其特征在于，设有导热板。")
        self.write("说明书摘要.md", "# 摘要\n\n一种装置。")
        (self.root / "权利要求书.docx").write_bytes(b"old")
        code, out, _ = self.run_docx()
        self.assertEqual(code, 1)
        self.assertIn("APPLICATION_REVIEW_HTML:", out)
        page, = self.pages()
        delivery = {d["name"]: d for d in embedded(page)["delivery"]}
        self.assertEqual(delivery["权利要求书.docx"]["state"], "未出具 · 权要溯源阻断")
        self.assertEqual(delivery["说明书摘要.docx"]["state"], "本轮已出具")
        self.assertEqual(delivery["说明书.docx"]["state"], "未提供底稿")
        self.assertEqual((self.root / "权利要求书.docx").read_bytes(), b"old")

    def test_page_failure_does_not_change_word_result(self):
        self.write("说明书摘要.md", "# 摘要\n\n一种装置。")
        with patch("emit_application_review_html.emit", side_effect=OSError("磁盘已满")):
            code, out, err = self.run_docx()
        self.assertEqual(code, 0)
        self.assertNotIn("APPLICATION_REVIEW_HTML:", out)
        self.assertIn("APPLICATION_REVIEW_HTML_ERROR: 磁盘已满", err)
        self.assertTrue((self.root / "说明书摘要.docx").is_file())

    def test_standalone_page_makes_no_delivery_claim_and_keeps_old_page(self):
        self.write("权利要求书.md", "1. 一种装置，其特征在于，设有导热板。")
        first = emit(self.root)
        before = first.read_bytes()
        second = emit(self.root)
        self.assertNotEqual(first, second)
        self.assertEqual(first.read_bytes(), before)
        data = embedded(second)
        self.assertNotIn("delivery", data)
        self.assertIn("既有文件不计为本轮交付", data["notes"][0])

    def test_design_page_has_no_claims(self):
        self.write("简要说明.md", "产品名称：杯子。")
        data = embedded(emit(self.root))
        self.assertTrue(data["design"])
        self.assertEqual((data["claims"], data["stage"]), ([], ""))

    def test_divisional_plan_only_is_refused(self):
        self.write("分案核对稿.md", "# 分案核对稿")
        with self.assertRaisesRegex(ValueError, "emit_divisional_html"):
            emit(self.root)

    def test_only_referenced_figures_inside_run_are_embedded(self):
        from PIL import Image

        (self.root / "figures").mkdir()
        Image.new("RGB", (40, 30), "white").save(self.root / "figures" / "图1.png")
        Image.new("RGB", (40, 30), "white").save(self.root.parent / "机密.png")
        self.write("权利要求书.md", "1. 一种装置，其特征在于，设有导热板。")
        self.write("说明书附图.md", "![图1](figures/图1.png)\n\n![图2](../机密.png)\n\n![图3](figures/缺失.png)")
        page = emit(self.root)
        data = embedded(page)
        self.assertEqual([i["label"] for i in data["images"]], ["图1"])
        self.assertTrue(data["images"][0]["src"].startswith("data:image/png;base64,"))
        missing = [c["title"] for c in data["checks"] if "未嵌入预览" in c["text"]]
        self.assertEqual(missing, ["图2", "图3"])
        html = page.read_text(encoding="utf-8")
        self.assertNotIn("机密", html)
        self.assertNotRegex(html, r'(?:src|href)="https?:')

    def test_review_of_own_draft_is_isolated_from_application(self):
        from extract_draft import extract

        self.write("权利要求书.md", "1. 一种装置，其特征在于，设有导热板。")
        self.write("问题清单.md", "原稿记录：已核对交底与首次提交文件。")
        source = self.root / "权利要求书.md"
        application = emit(self.root)
        self.assertFalse(embedded(application).get("external"))
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        with self.assertRaisesRegex(ValueError, "另建空的审稿目录"):
            extract(source, self.root)

        review = self.root.parent / "review" / "散热装置_20261227100000"
        extract(source, review)
        for tool, flags in (("check_review.py", []), ("emit_review.py", ["--offline"])):
            subprocess.run([sys.executable, str(PKG / "tools" / tool), "--dir", str(review), *flags],
                           check=True, capture_output=True)
        page, = review.glob("审稿核对-*.html")
        data = embedded(page)
        self.assertTrue(data["external"])
        self.assertEqual(data["claims"][0]["features"], [])
        self.assertIn("未提供交底，不判断发明点是否遗漏", data["notes"])
        self.assertIn("未提供首次提交文件，未核修改依据", data["notes"])
        self.assertTrue((review / "审稿意见.md").is_file())
        self.assertFalse(list(review.glob("*.docx")))
        self.assertFalse(list(review.glob("申请稿核对-*.html")))
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})


if __name__ == "__main__":
    unittest.main()
