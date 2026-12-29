"""审稿页：清单联动、来稿版本不符停用原文、缺件说明、脱敏与失败隔离。"""
from __future__ import annotations

import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import emit_review  # noqa: E402
from emit_review_html import build_review_data, emit  # noqa: E402

EXAMPLE = ROOT / "examples" / "and_or_review"
ISSUE = {
    "id": "R1", "severity": "high", "title": "独权把同时成立改成了择一", "location": "权利要求1",
    "excerpt": "当所述偏移距离大于距离阈值或所述偏移距离变化率大于正的变化率阈值时",
    "features": ["F1"], "evidence": "R17 试车便签要求同一拍两个条件同时成立",
    "impact": "新增单条件路径", "action": "核对试车记录并索取首次提交文件", "confirmer": "发明人",
}


def embedded(path: Path) -> dict:
    html = path.read_text(encoding="utf-8")
    return json.loads(re.search(r'id="data">(.*?)</script>', html, re.S)[1])


class ReviewHtmlTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "belt_20261227"
        self.root.mkdir()
        shutil.copy(EXAMPLE / "claims.md", self.root / "draft.md")

    def run_cli(self, issues, *flags):
        path = self.root / "issues.json"
        path.write_text(json.dumps({"issues": issues}, ensure_ascii=False), encoding="utf-8")
        argv = ["emit_review.py", "--dir", str(self.root), "--issues", str(path), "--draft", "claims.md", "--offline", *flags]
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", argv), patch.object(emit_review, "ensure_utf8_stdio"), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = emit_review.main()
        return code, out.getvalue(), err.getvalue()

    def test_cli_writes_page_linked_to_claim(self):
        code, out, _ = self.run_cli([ISSUE], "--has-disclosure")
        self.assertEqual(code, 0)
        page = Path(re.search(r"REVIEW_HTML: (.+)", out)[1].strip())
        self.assertTrue(page.name.startswith("审稿核对-"))
        data = embedded(page)
        self.assertEqual([c["id"] for c in data["claims"]], list(range(1, 10)))
        self.assertEqual([c["parents"] for c in data["claims"]],
                         [[], [1], [2], [3], [1], [5], [1], [], [8]])
        issue, = data["issues"]
        self.assertEqual((issue["claim"], issue["level"]), (1, "error"))
        self.assertIn(issue["excerpt"], data["claims"][0]["text"])
        self.assertIn("未提供首次提交文件，未核修改依据", data["notes"])

    def test_title_is_claim_subject_and_feature_id_is_short(self):
        self.run_cli([{**ISSUE, "features": ["belt:claims:current:C1:F1", "F2"]}])
        data = build_review_data(self.root)
        self.assertEqual(data["title"], "一种传送带纠偏方法")
        self.assertEqual(data["issues"][0]["feature"], "F1、F2")
        self.assertNotIn(self.root.name, json.dumps(data, ensure_ascii=False))
        (self.root / "draft.md").unlink()
        self.assertEqual(build_review_data(self.root)["title"], "待审申请稿")

    def test_changed_draft_disables_original_text(self):
        self.run_cli([ISSUE])
        (self.root / "draft.md").write_text("1. 另一版来稿。", encoding="utf-8")
        data = build_review_data(self.root)
        self.assertEqual(data["claims"], [])
        self.assertTrue(any("版本不符" in n for n in data["notes"]))
        self.assertIn("摘录未定位", data["issues"][0]["location"])

    def test_missing_draft_keeps_issue_list(self):
        (self.root / "draft.md").unlink()
        _, out, _ = self.run_cli([ISSUE])
        self.assertIn("REVIEW_HTML:", out)
        data = build_review_data(self.root)
        self.assertEqual(len(data["issues"]), 1)
        self.assertTrue(any("正文缺失" in n for n in data["notes"]))
        self.assertIn("未提供交底，不判断发明点是否遗漏", data["notes"])

    def test_page_is_offline_escaped_and_hides_local_paths(self):
        hostile = {**ISSUE, "title": "</script><script>alert(1)</script>",
                   "evidence": r"见 D:\cases\secret\交底.md，联系 a@example.com"}
        self.run_cli([hostile])
        first = emit(self.root)
        second = emit(self.root)
        self.assertNotEqual(first, second)
        html = first.read_text(encoding="utf-8")
        self.assertNotIn("<script>alert(1)", html)
        self.assertNotIn("secret", html)
        self.assertNotIn("a@example.com", html)
        self.assertNotRegex(html, r'(?:src|href)="https?:')
        self.assertIn("connect-src 'none'", html)
        self.assertEqual(embedded(first)["issues"][0]["title"], hostile["title"])

    def test_repo_counts_are_written_once_and_failure_keeps_link(self):
        self.run_cli([ISSUE])
        self.assertEqual(embedded(emit(self.root))["repo"],
                         {"url": "https://github.com/handsomestWei/patent-disclosure-skill", "stars": None, "forks": None})
        body = io.BytesIO(b'{"stargazers_count": 1234, "forks_count": 56}')
        with patch("review_page.urllib.request.urlopen", return_value=body) as call:
            repo = embedded(emit(self.root, offline=False))["repo"]
        self.assertEqual((repo["stars"], repo["forks"], call.call_count), (1234, 56, 1))
        self.assertIsNone(call.call_args[0][0].data)
        with patch("review_page.urllib.request.urlopen", side_effect=OSError("断网")):
            self.assertIsNone(embedded(emit(self.root, offline=False))["repo"]["stars"])

    def test_page_failure_keeps_markdown_and_json(self):
        with patch("emit_review_html.emit", side_effect=OSError("磁盘已满")):
            code, out, err = self.run_cli([ISSUE])
        self.assertEqual(code, 0)
        self.assertNotIn("REVIEW_HTML:", out)
        self.assertIn("REVIEW_HTML_ERROR: 磁盘已满", err)
        self.assertTrue((self.root / "审稿意见.md").is_file())
        self.assertTrue((self.root / "review.json").is_file())


if __name__ == "__main__":
    unittest.main()
