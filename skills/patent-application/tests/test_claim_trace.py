"""交底、申请、独立审稿和 OA 在同一组原件上交接，不能用同名 F1 替代全号。"""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PKG = Path(__file__).resolve().parents[1]
TOOLS = PKG / "tools"
sys.path.insert(0, str(TOOLS))

from claim_trace import build_index
from extract_draft import extract
from material_gate import check_case


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TraceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.case = self.root / "case"
        self.app = self.root / "application"
        self.case.mkdir()
        (self.app / "figures").mkdir(parents=True)
        self.raw = self.case / "试车记录.md"
        self.raw.write_text("试车\n辊端安装滑座，滑座沿输送方向移动。\n", encoding="utf-8")
        self.draft = self.case / "带式输送_20261229120000.md"
        self.text = "一种带式输送装置"
        self.draft.write_text("# 技术交底书\n**专利类型**：发明\n一种带式输送装置包括滑座。\n", encoding="utf-8")
        self.note = self.case / "查新与区别定位_20261229120000.md"
        self.fact = "belt:fact:20261229120000:F1"
        self.point = "belt:point:20261229120000:F1"
        self.diff = "belt:difference:20261229120000:F2"
        self.qid = "belt:claims:v2:C1:F2"
        self.trace = {
            "case_id": "belt", "version": "20261229120000", "disclosure_sha256": digest(self.draft),
            "fact": [{"id": "F1", "text": "辊端安装滑座", "source_role": "case_material",
                      "source": {"file": self.raw.name, "sha256": digest(self.raw), "line": 2,
                                 "quote": "辊端安装滑座"}}],
            "point": [{"id": "F1", "text": "滑座调节辊端", "upstream": [self.fact]}],
            "difference": [{"id": "F2", "text": "采用滑座", "upstream": [self.point]}],
        }
        self.art = {
            "disclosure": self.draft.stem, "gate": "带疑点过", "scope": "首轮摘要", "level": "摘要",
            "search_status": "partial", "date_basis": "工作快照", "cutoff": "2026-12-29",
            "d1": {"id": "CN123456789A", "published_on": "2024-01-01",
                   "url": "https://example.org/patent/CN123456789A", "locator": "摘要"},
            "trace": self.trace,
        }
        self.claims = self.app / "权利要求书.md"
        self.claims.write_text("1. 一种带式输送装置，其特征在于，包括滑座。", encoding="utf-8")
        (self.app / "说明书.md").write_text("实施方式\n辊端安装滑座。", encoding="utf-8")
        self.image = self.app / "figures/图1.svg"
        self.image.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
        (self.app / "说明书附图.md").write_text("![图1](figures/图1.svg)", encoding="utf-8")
        ref = {"source": "M1", "line": 3, "quote": "一种带式输送装置包括滑座"}
        self.feature = {"id": "F2", "text": "包括滑座", "status": "explicit", "reason": "原文记载组成",
                        "refs": [ref], "upstream": [self.diff],
                        "locations": [{"file": "说明书.md", "line": 2, "quote": "辊端安装滑座"},
                                      {"file": "说明书附图.md", "line": 1, "quote": "图1", "image": "figures/图1.svg"}]}
        self.plan = {
            "version": 3, "case_id": "belt", "claim_version": "v2",
            "case_dir": str(self.case), "disclosure": self.draft.name,
            "claim_support": {"stage": "pre_filing", "sources": [
                {"id": "M1", "role": "disclosure", "file": self.draft.name, "sha256": digest(self.draft)}]},
            "claim_tree": {"independent": [{"id": 1, "features": [
                {"id": "F1", "text": self.text, "status": "explicit", "refs": [ref], "reason": "主题名称"},
                self.feature], "combination": {"refs": [ref], "status": "explicit", "reason": "同一装置组成"}}]},
        }
        self.index = self.app / "claim_evidence.json"
        self.save()

    def save(self):
        self.note.write_text("```prior-art\n" + json.dumps(self.art) + "\n```\n", encoding="utf-8")
        self.plan["evidence"] = check_case(self.case)["evidence"]
        (self.app / "application_plan.yaml").write_text(yaml.safe_dump(self.plan, allow_unicode=True), encoding="utf-8")

    def cli(self, script, *args, ok=True):
        run = subprocess.run([sys.executable, "-B", str(TOOLS / script), *map(str, args)],
                             capture_output=True, timeout=20, cwd=self.root)
        self.assertEqual(run.returncode == 0, ok, run.stdout + run.stderr)

    def test_complete_path_and_stale_sources(self):
        self.cli("claim_trace.py", "--dir", self.app)
        self.cli("claim_trace.py", "--dir", self.app, "--check")
        data = json.loads(self.index.read_text(encoding="utf-8"))
        row = data["features"][1]
        self.assertEqual(row["qualified_id"], self.qid)
        self.assertEqual(row["locations"][1]["image_sha256"], digest(self.image))
        self.assertEqual(row["upstream"], [self.diff])
        self.assertEqual(data["nodes"][self.diff]["use"], "scoped")
        self.assertEqual(data["nodes"][self.diff]["upstream"], [self.point])
        self.assertEqual(data["nodes"][self.point]["upstream"], [self.fact])
        self.assertEqual(data["nodes"][self.fact]["source"]["line"], 2)
        for path in (self.raw, self.note, self.image, self.claims, self.app / "说明书.md"):
            with self.subTest(path=path):
                old = path.read_bytes()
                path.write_bytes(old + b"\n")
                self.cli("claim_trace.py", "--dir", self.app, "--check", ok=False)
                path.write_bytes(old)

    def test_reject_wrong_case_version_role_or_unlocked_difference(self):
        for wrong in ("F2", self.diff.replace("belt", "other"), self.diff.replace("20261229", "20261228")):
            self.feature["upstream"] = [wrong]
            self.save()
            with self.assertRaisesRegex(ValueError, "上游标识"):
                build_index(self.app)
        self.feature["upstream"] = [self.diff]
        self.trace["fact"][0]["source_role"] = "style_sample"
        self.save()
        with self.assertRaisesRegex(ValueError, "本案事实"):
            build_index(self.app)
        self.trace["fact"][0]["source_role"] = "case_material"
        self.art["d1"] = None
        self.save()
        with self.assertRaisesRegex(ValueError, "未锁定 D1"):
            build_index(self.app)

    def test_old_case_has_no_invented_nodes(self):
        del self.art["trace"]
        del self.feature["upstream"]
        self.save()
        self.assertEqual(build_index(self.app)["nodes"], {})

    def test_review_matches_original_bytes_without_inheriting_verification(self):
        self.cli("claim_trace.py", "--dir", self.app)
        review = self.root / "review"
        extract(self.claims, review)
        (review / "issues.json").write_text(json.dumps([{"features": [self.qid]}]), encoding="utf-8")
        args = ("--dir", review, "--evidence", self.index, "--case-id", "belt", "--version", "v2", "--offline")
        self.cli("emit_review.py", *args)
        data = json.loads((review / "review.json").read_text(encoding="utf-8"))
        self.assertEqual(data["evidence_links"]["pointers"][self.qid], "/features/1")
        self.assertFalse(data["meta"]["has_disclosure"])
        (review / "draft.md").write_text("1. 另一版本。", encoding="utf-8")
        self.cli("emit_review.py", *args, ok=False)

    def test_chart_and_response_use_actual_application_index(self):
        oa = PKG.parent / "patent-oa/tools/check_response_refs.py"
        if not oa.is_file():
            self.skipTest("只安装了申请包")
        self.cli("claim_trace.py", "--dir", self.app)
        index = json.loads(self.index.read_text(encoding="utf-8"))
        entry = {"notice_item": "第1条", "purpose": "argument", "qualified_id": self.qid,
                 "notice_line": 1, "notice_quote": "第1条：权利要求1", "response_line": 1,
                 "response_quote": "权利要求1包括滑座"}
        refs = {"case_id": "belt", "version": "v2", "references": [entry]}
        chart = {"scene": "oa", "features": index["features"], "columns": [{"id": "D1"}],
                 "rejections": [{"item": "第1条", "qualified_ids": [self.qid], "column_ids": ["D1"]}]}
        (self.root / "notice").write_text(entry["notice_quote"], encoding="utf-8")
        (self.root / "response").write_text(entry["response_quote"], encoding="utf-8")
        (self.root / "refs").write_text(json.dumps(refs), encoding="utf-8")
        (self.root / "chart").write_text(json.dumps(chart), encoding="utf-8")
        self.cli(oa, "--case-id", "belt", "--version", "v2", "--claims", self.claims, "--evidence", self.index,
                 "--refs", "refs", "--notice", "notice", "--response", "response", "--chart", "chart", "--out", "result")
        result = json.loads((self.root / "result").read_text(encoding="utf-8"))
        self.assertEqual(result["references"][0]["index_pointer"], "/features/1")
        self.assertFalse(result["amendment_basis_verified"])
