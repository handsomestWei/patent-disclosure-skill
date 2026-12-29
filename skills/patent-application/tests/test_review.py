# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import sys
import tempfile
import unittest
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
            self.assertEqual(payload["claim_count"], 2)
            self.assertTrue((out / "权利要求书.md").is_file())
            self.assertTrue((out / "draft.md").is_file())

    def test_pasted_draft_is_preserved_and_review_directory_cannot_be_reused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            source = out / "input.md"
            original = (EXAMPLE / "claims.md").read_bytes()
            source.write_bytes(original)
            self.assertEqual(extract(source, out)["claim_count"], 2)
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
        self.assertIn("AMENDMENT_SCOPE", codes)
        self.assertNotIn("AS_FILED_MISSING", codes)

    def test_missing_sources_stay_unchecked(self) -> None:
        findings = mechanical_findings((EXAMPLE / "claims.md").read_text(encoding="utf-8"))
        codes = {item["code"] for item in findings}
        self.assertIn("DISCLOSURE_MISSING", codes)
        self.assertIn("AS_FILED_MISSING", codes)
        self.assertNotIn("LOGIC_AND_TO_OR", codes)

    def test_compare_detects_relation_change(self) -> None:
        payload = compare_files(EXAMPLE / "as_filed.md", EXAMPLE / "claims.md", None)
        kinds = [kind for row in payload["changes"] for kind in row["change"]]
        self.assertIn("relation_change", kinds)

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
