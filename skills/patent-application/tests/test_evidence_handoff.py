"""交底 → 申请：旧案可继续，证据等级与确认记录不能串案或升级。"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG / "tools"))
from check_support import audit_dir
from material_gate import check_case

DISCLOSURE = PKG.parent / "patent-disclosure"


class EvidenceHandoffTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name)
        self.draft = self.case / "测试方法_20261223120000.md"
        self.draft.write_text("# 技术交底书\n**专利类型**：发明\n", encoding="utf-8")
        self.note = self.case / "查新与区别定位_20261223120000.md"
        self.ref = {
            "id": "CN123456789A", "published_on": "2025-03-01",
            "url": "https://example.org/patent/CN123456789A", "locator": "原文 [0012]",
        }
        self.record = {
            "disclosure": self.draft.stem, "gate": "过", "search_status": "completed",
            "scope": "公开文献，卡扣，第一页 10 条", "level": "全文", "d1": self.ref,
            "date_basis": "有效优先权日", "cutoff": "2026-01-01", "limits": "未查外文",
        }

    def gate(self, **changes):
        data = {**self.record, **changes}
        self.note.write_text("定位稿\n```prior-art\n" + json.dumps(data) + "\n```\n", encoding="utf-8")
        result = check_case(self.case)
        self.assertTrue(result["ok"])
        return result["evidence"]["prior_art"]

    def test_no_fallback_to_other_revision_or_note_as_disclosure(self):
        other = self.case / "旧稿_20260101000000.md"
        other.write_text("# 技术交底书\n", encoding="utf-8")
        self.gate()
        self.assertEqual(check_case(self.case, disclosure=other)["evidence"]["prior_art"]["use"], "background_only")
        self.assertEqual(self.gate(disclosure=other.stem)["use"], "background_only")
        self.assertFalse(check_case(self.case, disclosure=self.note)["ok"])
        self.draft.unlink()
        other.unlink()
        self.assertIn("disclosure", check_case(self.case)["missing"])

    def test_legacy_malformed_ambiguous_and_missing_note_do_not_stop_drafting(self):
        for text in (None, "D1=未钉住", "```prior-art\n{bad}\n```", "```prior-art\n{}\n```\n" * 2):
            if text is not None:
                self.note.write_text(text, encoding="utf-8")
            result = check_case(self.case)
            self.assertTrue(result["ok"])
            self.assertEqual(result["evidence"]["prior_art"]["use"], "background_only")
            self.assertIsNone(result["evidence"]["prior_art"]["d1"])

    def test_actual_range_date_and_level_survive_cli(self):
        self.gate(level="摘要", gate="带疑点过", d1={**self.ref, "locator": "公布摘要"})
        run = subprocess.run(
            [sys.executable, "-B", str(PKG / "tools/material_gate.py"), "--case-dir", str(self.case),
             "--disclosure", self.draft.name],
            capture_output=True, encoding="utf-8", check=True,
        )
        line = next(s for s in run.stdout.splitlines() if s.startswith("APPLICATION_EVIDENCE: "))
        art = json.loads(line.split(": ", 1)[1])["prior_art"]
        for field in ("scope", "limits", "cutoff", "date_basis"):
            self.assertEqual(art[field], self.record[field])
        self.assertEqual(art["d1"]["locator"], "公布摘要")
        self.assertEqual(art["use"], "scoped")

    def test_date_version_gate_and_no_results(self):
        self.assertEqual(self.gate()["use"], "fulltext")
        for change in (
            {"gate": "不过"}, {"d1": None}, {"level": "未核"}, {"scope": ""},
            {"date_basis": "材料日期"}, {"cutoff": "2025-03-01"}, {"cutoff": "2024-02-30"},
            {"cutoff": "2024-12-31"}, {"d1": {**self.ref, "published_on": None}},
            {"d1": {**self.ref, "locator": ""}}, {"d1": {**self.ref, "id": "CN123456789B"}},
            {"search_status": "no_hits"}, {"search_status": "failed"}, {"search_status": "not_run"},
        ):
            with self.subTest(change=change):
                art = self.gate(**change)
                self.assertEqual(art["use"], "background_only")
                self.assertIsNone(art["d1"])
                self.assertTrue(art["reason"])
        for change in ({"gate": "带疑点过"}, {"date_basis": "工作快照"}, {"level": "段落"},
                       {"level": "权要"}, {"search_status": "partial"}):
            self.assertEqual(self.gate(**change)["use"], "scoped")

    def test_background_cannot_upgrade_an_abstract_or_borrow_another_document(self):
        (self.case / "权利要求书.md").write_text("1. 一种装置。", encoding="utf-8")
        spec = self.case / "说明书.md"
        path = self.case / "application_plan.yaml"

        def audit(art, pub="CN123456789A", statement="上述方案没有公开卡扣"):
            spec.write_text(f"## 背景技术\n{pub}。{statement}。\n## 发明内容\n未公开。\n", encoding="utf-8")
            path.write_text(yaml.safe_dump({"evidence": {"prior_art": art}}), encoding="utf-8")
            return {f.code for f in audit_dir(self.case) if f.code.startswith("D1_")}

        limited = self.gate(level="摘要")
        self.assertEqual(audit(limited), {"D1_SCOPE"})
        self.assertFalse(audit(limited, statement="该摘要未提及卡扣"))
        self.assertIn("D1_SCOPE", audit({**limited, "use": "fulltext"}))
        self.assertIn("D1_UNVERIFIED", audit(self.gate(gate="不过", d1=None)))
        self.assertIn("D1_UNVERIFIED", audit(self.gate(), pub="CN123456789B"))
        self.assertFalse(audit(self.gate()))

    @unittest.skipUnless(DISCLOSURE.is_dir(), "整仓交接测试")
    def test_disclosure_example_and_formula_report_round_trip(self):
        prompt = (DISCLOSURE / "prompts/prior_art_search.md").read_text(encoding="utf-8")
        example = json.loads(prompt.split("```prior-art\n")[1].split("```")[0])
        example["disclosure"] = self.draft.stem
        art = self.gate(**example)
        self.assertEqual(art["search_status"], "failed")
        self.assertIsNone(art["d1"])
        schema = (DISCLOSURE / "references/schemas/formula_plan.schema.yaml").read_text(encoding="utf-8")
        plan = self.case / "formula_plan.yaml"
        plan.write_text(schema.split("```yaml\n")[1].split("```")[0], encoding="utf-8")
        self.assertFalse(check_case(self.case)["evidence"]["formulas"]["ok"])
        subprocess.run(
            [sys.executable, "-B", str(DISCLOSURE / "tools/check_formula_plan.py"), "-i", str(plan),
             "--eval", "--for-disclosure", str(self.draft)],
            check=True, capture_output=True,
        )
        rows = check_case(self.case)["evidence"]["formulas"]["equation_checks"]
        self.assertIn("embodiment", rows[0]["allowed_uses"])
        self.assertEqual(rows[2]["numeric_status"], "ok")
        self.assertEqual(rows[2]["allowed_uses"], ["discussion"])
        plan.write_text("equations: []\n", encoding="utf-8")
        invalid = check_case(self.case)["evidence"]["formulas"]
        self.assertFalse(invalid["ok"])
        self.assertEqual(invalid["equation_checks"], [])
