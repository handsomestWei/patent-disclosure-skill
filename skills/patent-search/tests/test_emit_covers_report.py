# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from emit_covers_report import (
    covers_paths_beside,
    main,
    normalize_covers,
    render_covers_report,
    write_covers_report,
)


def _payload() -> dict:
    return {
        "search_md": "outputs/patent-search/SEARCH-20260929-120000.md",
        "ranked_at": "2026-09-29 12:00:00",
        "features": [
            {"feature_id": "F3", "claim_no": 1, "text": "桥接筋连通两区"},
        ],
        "rows": [
            {
                "feature_id": "F3",
                "pub_number": "CN218800002U",
                "covers_feature": True,
                "score": 4,
                "snippet": "连通筋连接第一流道与第二流道",
                "abstract": "连通筋连接第一流道与第二流道",
                "link": "http://epub.cnipa.gov.cn/patent/CN218800002U",
            }
        ],
    }


class CoversReportTests(unittest.TestCase):
    def test_render_keeps_feature_and_link(self) -> None:
        text = render_covers_report(_payload())
        self.assertIn("旁路", text)
        self.assertIn("F3", text)
        self.assertIn("CN218800002U", text)
        self.assertIn("待核", text)
        self.assertNotIn("能填", text)

    def test_old_high_score_is_only_a_candidate_in_both_files(self) -> None:
        payload = _payload()
        qid = "A:claims:v2:C1:F3"
        payload["features"][0]["qualified_id"] = qid
        payload["rows"][0].update(score=5, evidence_status="verified", scope="仅第 1 页")
        with tempfile.TemporaryDirectory() as tmp:
            md, js = write_covers_report(payload, output_dir=Path(tmp))
            row = json.loads(js.read_text(encoding="utf-8"))["rows"][0]
            text = md.read_text(encoding="utf-8")
        self.assertEqual((row["score"], row["candidate"], row["qualified_id"]), (5, True, qid))
        self.assertEqual(row["evidence_status"], "unverified")
        self.assertIsNone(row["covers_feature"])
        for label in (qid, "仅第 1 页", "待核"):
            self.assertIn(label, text)

    def test_snippet_and_missing_abstract(self) -> None:
        p = _payload()
        raw = p["rows"][0]
        raw.pop("abstract")
        self.assertEqual(normalize_covers(p)["rows"][0]["score"], 3)
        raw.pop("snippet")
        row = normalize_covers(p)["rows"][0]
        self.assertIsNone(row["score"])
        self.assertIsNone(row["candidate"])

    def test_independent_evidence_and_dedup(self) -> None:
        p = _payload()
        qid = "A:claims:v1:C1:F3"
        p["features"][0]["qualified_id"] = qid
        src = dict(pub_number="CN218800002U", section="claim", locator="权1")
        p["originals"] = [dict(src, text="其中桥接筋连通两区。")]
        ev = dict(src, feature_id="F3", qualified_id=qid, quote="桥接筋连通两区",
                  verified=True, supports=True)
        p["rows"].append(dict(p["rows"][0], score=1, evidence=ev))
        for verdict in (True, False):
            ev["supports"] = verdict
            row, = normalize_covers(p)["rows"]
            self.assertIs(row["covers_feature"], verdict)
            self.assertEqual(row["score"], 4)
            self.assertIn("权1：桥接筋连通两区", render_covers_report(p))
        for bad in (dict(pub_number="CN2A"), dict(section="abstract"), dict(locator="权2"),
                    dict(quote="别段的句子"), dict(verified="true"), dict(supports=1),
                    dict(feature_id="F2"), dict(qualified_id="A:claims:v2:C1:F3")):
            p["rows"][1]["evidence"] = dict(ev, **bad)
            self.assertIsNone(normalize_covers(p)["rows"][0]["covers_feature"], bad)

    def test_same_local_id_never_merges_versions(self) -> None:
        p = _payload()
        p["features"] = [dict(p["features"][0], qualified_id=q) for q in ("v1:F3", "v2:F3")]
        with self.assertRaisesRegex(ValueError, "qualified_id"):
            normalize_covers(p)
        p["rows"] = [dict(p["rows"][0], qualified_id=q) for q in ("v1:F3", "v2:F3")]
        self.assertEqual(len(normalize_covers(p)["rows"]), 2)

    def test_write_beside_does_not_overwrite_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            search_md = Path(tmp) / "SEARCH-20260929-120000.md"
            search_md.write_text("# 著录检索\n\n列表正文不得被改。\n", encoding="utf-8")
            md_path, json_path = write_covers_report(_payload(), beside=search_md)
            self.assertEqual(md_path.name, "SEARCH-20260929-120000.covers.md")
            self.assertTrue(json_path.is_file())
            self.assertEqual(
                search_md.read_text(encoding="utf-8"),
                "# 著录检索\n\n列表正文不得被改。\n",
            )
            self.assertIn("F3", md_path.read_text(encoding="utf-8"))

    def test_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            search_md = Path(tmp) / "SEARCH-20260929-120000.md"
            search_md.write_text("# list\n", encoding="utf-8")
            src = Path(tmp) / "in.json"
            src.write_text(json.dumps(_payload(), ensure_ascii=False), encoding="utf-8")
            self.assertEqual(main(["--json", str(src), "--beside", str(search_md)]), 0)
            md, js = covers_paths_beside(search_md)
            self.assertTrue(md.is_file())
            self.assertTrue(js.is_file())


if __name__ == "__main__":
    unittest.main()
