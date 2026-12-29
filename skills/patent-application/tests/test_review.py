# -*- coding: utf-8 -*-
from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from check_review import mechanical_findings  # noqa: E402
from compare_claims import compare_files  # noqa: E402
from emit_review import render_markdown  # noqa: E402
from evidence_ref import attach_feature_refs, qualify  # noqa: E402
from extract_draft import extract, split_sections  # noqa: E402

EXAMPLE = ROOT / "examples" / "and_or_review"


class ReviewToolTests(unittest.TestCase):
    def test_qualify_keeps_cases_apart(self) -> None:
        left = qualify(case="belt", doc="disclosure", version="v1", claim=1, feature="F1")
        right = qualify(case="cart", doc="disclosure", version="v1", claim=1, feature="F1")
        self.assertEqual(left, "belt:disclosure:v1:C1:F1")
        self.assertNotEqual(left, right)

    def test_attach_feature_refs(self) -> None:
        data = attach_feature_refs(
            {"pub_number": "CN119961390A", "version": "A", "features": [{"feature_id": "F1", "claim_no": 1}]},
        )
        self.assertEqual(data["features"][0]["qualified_id"], "CN119961390A:publication:A:C1:F1")

    def test_extract_markdown_claims(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            payload = extract(EXAMPLE / "claims.md", out)
            self.assertEqual(payload["claim_count"], 9)
            self.assertTrue((out / "权利要求书.md").is_file())
            self.assertTrue((out / "draft.md").is_file())

    def test_pasted_draft_is_preserved_and_review_directory_cannot_be_reused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            source = out / "input.md"
            original = (EXAMPLE / "claims.md").read_bytes()
            source.write_bytes(original)
            self.assertEqual(extract(source, out)["claim_count"], 9)
            with self.assertRaisesRegex(ValueError, "另建空的审稿目录"):
                extract(source, out)
            self.assertEqual(source.read_bytes(), original)

    def test_split_sections_from_headed_draft(self) -> None:
        text = "权利要求书\n\n1. 一种方法，其特征在于，采集信号。\n\n说明书\n\n本发明采集信号。\n"
        sections = split_sections(text)
        self.assertIn("采集信号", sections["claims"])
        self.assertIn("本发明", sections["specification"])

    def test_and_to_or_and_preferred_value(self) -> None:
        findings = mechanical_findings(
            (EXAMPLE / "claims.md").read_text(encoding="utf-8"),
            disclosure=(EXAMPLE / "disclosure.md").read_text(encoding="utf-8"),
            as_filed=(EXAMPLE / "as_filed.md").read_text(encoding="utf-8"),
        )
        codes = {item["code"] for item in findings}
        self.assertIn("LOGIC_AND_TO_OR", codes)
        self.assertIn("PREFERRED_VALUE_IN_CLAIM1", codes)
        self.assertEqual({item["claim"] for item in findings if item["code"] == "AMENDMENT_SCOPE"}, {1, 9})
        self.assertNotIn("AS_FILED_MISSING", codes)

    def test_missing_sources_stay_unchecked(self) -> None:
        findings = mechanical_findings((EXAMPLE / "claims.md").read_text(encoding="utf-8"))
        codes = {item["code"] for item in findings}
        self.assertIn("DISCLOSURE_MISSING", codes)
        self.assertIn("AS_FILED_MISSING", codes)
        self.assertNotIn("LOGIC_AND_TO_OR", codes)

    def test_trial_log_has_both_single_condition_counterexamples(self) -> None:
        with (EXAMPLE / "B17_R17_trace.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        seen = set()
        for clip, samples in groupby(rows, key=lambda r: r["Clip"]):
            with self.subTest(clip=clip):
                window = list(samples)
                self.assertEqual(len(window), 5)
                times = [datetime.fromisoformat(r["Time"]) for r in window]
                self.assertEqual([(b - a).total_seconds() for a, b in zip(times, times[1:])], [0.05] * 4)
                offsets = [30 - Decimal(r["Gap_mm"]) for r in window]
                self.assertTrue(all(x * offsets[-1] > 0 for x in offsets))
                distance = abs(offsets[-1])
                rate = (distance - abs(offsets[0])) / Decimal("0.20")
                seen.add((distance > 4, rate > 2))
                direction = "Q_L" if offsets[-1] > 0 else "Q_R"
                self.assertEqual(window[-1]["Start"], direction if distance > 4 and rate > 2 else "-")
        self.assertTrue({(True, False), (False, True), (True, True)} <= seen)

    def test_compare_distinguishes_logic_timing_and_new_device_claim(self) -> None:
        payload = compare_files(EXAMPLE / "as_filed.md", EXAMPLE / "claims.md", None)
        changes = {row["claim"]: row for row in payload["changes"]}
        self.assertEqual(set(changes), {1, 6, 9})
        self.assertIn("relation_change", changes[1]["change"])
        self.assertIn("added_limitation", changes[1]["change"])
        self.assertIn("停止时起", changes[6]["base"])
        self.assertIn("启动时起", changes[6]["other"])
        self.assertEqual(changes[9]["change"], ["added"])

    def test_emit_markdown_lists_required_fields(self) -> None:
        text = render_markdown(
            [
                {
                    "id": "R1",
                    "severity": "high",
                    "title": "且改或",
                    "excerpt": "距离或变化率",
                    "location": "权利要求1",
                    "features": ["belt:draft:v1:C1:F1"],
                    "evidence": "交底仅公开同时成立",
                    "impact": "新增仅满足其中一个条件的路径",
                    "action": "分别核两条路径的原始依据",
                    "confirmer": "发明人",
                }
            ],
            {"draft": "claims.md", "has_disclosure": True, "has_as_filed": False},
        )
        self.assertIn("原句：距离或变化率", text)
        self.assertIn("确认人：发明人", text)
        self.assertIn("未提供，未核修改依据", text)


if __name__ == "__main__":
    unittest.main()
