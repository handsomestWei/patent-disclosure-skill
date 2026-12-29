"""合成 SEARCH 结果；不启动地图、浏览器或检索服务。"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from compare_snapshots import SCHEMA, compare_snapshots  # noqa: E402


def snapshot(*hits, day=1, **overrides):
    return {
        "source": "http://epub.cnipa.gov.cn/Advanced", "scope": "published_records_only",
        "query_mode": "advanced", "query": {"title": "油冷", "max_pages": 2},
        "queried_at": f"2026-12-{day:02d} 10:00:00", "complete": True, "hits": list(hits),
        **overrides,
    }


def record(pub, **extra):
    return {"pub_number": pub, "publication_date": "2025-03-05", "link": f"local:{pub}", **extra}


class SnapshotDiffTests(unittest.TestCase):
    def test_cnipa_application_is_not_a_family_or_a_single_version(self):
        a = record("CN120000001A")
        b = record("CN120000001B")
        hit = dict(a, application_number="202411111111.1", publication_records=[a],
                   evidence_scope="full_text", version="原始公开")
        result = compare_snapshots(snapshot(hit), snapshot(dict(hit, publication_records=[a, b]), day=2))
        self.assertEqual(result["only_before"], [])
        self.assertEqual(result["changed"], [])
        self.assertEqual(result["family_changes"], [])
        added, = result["only_after"]
        self.assertEqual(added, dict(b, application_number=hit["application_number"], version="",
                                     evidence_scope="unknown", family_id=""))
        self.assertTrue(any("family_id" in i.get("missing_or_invalid", []) for i in result["uncertain"]["after"]))

    def test_last_page_is_not_full_coverage_and_countries_are_not_ids(self):
        a = record("US11450918B2", family_countries=["JP", "US"])
        b = record("JP7371268B2", family_countries=["JP", "US"])
        gp = dict(source_id="google_patents", source="https://patents.google.com/",
                  query_mode="google_patents", family_scheme="example", query_version="q1")
        old = snapshot(a, **gp, query={"q": "battery", "page": 1}, complete=False)
        new = snapshot(b, **gp, query={"q": "battery", "page": 2}, day=2, page=2, complete=True)
        result = compare_snapshots(old, new)
        self.assertEqual(result["condition_differences"], ["query.page"])
        self.assertEqual(result["family_changes"], [])
        for side in ("before", "after"):
            self.assertIn("未确认完整覆盖", [i.get("reason") for i in result["uncertain"][side]])
        self.assertEqual(result["only_before"][0]["pub_number"], a["pub_number"])
        self.assertEqual(result["only_after"][0]["pub_number"], b["pub_number"])

    def test_one_family_many_members_and_independent_evidence(self):
        config = dict(snapshot_schema=SCHEMA, query_version="q1", family_scheme="example/simple")
        a = record("CN120000001A", family_id="F1", version="v1", evidence_scope="abstract_only")
        b = record("CN120000002A", family_id="F1", version="v1", evidence_scope="partial")
        c = record("US11450918B2", family_id="F1", version="v1", evidence_scope="bibliographic")
        updated = dict(a, pub_number=" cn 120000001 a ", version="v2", evidence_scope="full_text")
        result = compare_snapshots(snapshot(a, **config), snapshot(c, updated, b, b, day=2, **config))
        self.assertEqual(result["uncertain"], {"before": [], "after": [], "comparison": []})
        self.assertEqual([r["pub_number"] for r in result["only_after"]], [b["pub_number"], c["pub_number"]])
        change, = result["changed"]
        self.assertEqual(change["fields"], ["version", "evidence_scope"])
        self.assertEqual(change["before"]["evidence_scope"], "abstract_only")
        self.assertEqual(result["family_changes"], [
            {"family_id": "F1", "before": ["CN120000001A"], "after": ["CN120000001A", "CN120000002A", "US11450918B2"]}
        ])

    def test_source_scheme_and_query_changes_are_visible(self):
        a = record("CN120000001A", family_id="F")
        old = snapshot(a, day=2, query_version="1", family_scheme="simple")
        new = snapshot(source="另一来源", query={"title": "水冷"}, query_version="2", family_scheme="extended")
        result = compare_snapshots(old, new)
        self.assertEqual(result["condition_differences"],
                         ["source", "query_version", "family_scheme", "query.max_pages", "query.title"])
        self.assertEqual(result["family_changes"], [])
        self.assertTrue(any("时间未晚于" in issue for issue in result["uncertain"]["comparison"]))

    def test_bad_rows_do_not_create_false_deltas(self):
        a = record("CN120000001A", family_id="F")
        b = dict(a, family_id="other")
        for hits in ([a, b], [dict(a, publication_records=[b])]):
            with self.subTest(hits=hits):
                result = compare_snapshots(snapshot(a), snapshot(*hits, {}, record("CN120000001"), day=2))
                self.assertFalse(result["only_after"] or result["only_before"] or result["changed"])
                issues = result["uncertain"]["after"]
                self.assertEqual(sum("公开号" in i.get("reason", "") for i in issues), 2)
                self.assertTrue(any("冲突" in i.get("reason", "") for i in issues))

    def test_invalid_contract_is_not_an_empty_snapshot(self):
        for data in ({}, snapshot(query={}), snapshot(hits=None), snapshot(complete="false"),
                     snapshot(snapshot_schema="future"), snapshot(queried_at="昨日"),
                     snapshot({"publication_records": {}}), snapshot(record("CN120000001A", evidence_scope="已核"))):
            with self.subTest(data=data), self.assertRaises(ValueError):
                compare_snapshots(snapshot(), data)

    def test_cli_reads_bom_and_writes_only_stdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, content in (("旧.json", snapshot()), ("新.json", snapshot(record("CN120000001A"), day=2))):
                (folder / name).write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8-sig")
            original = {p.name: p.read_bytes() for p in folder.iterdir()}
            cmd = [sys.executable, "-B", str(TOOLS / "compare_snapshots.py"), "旧.json"]
            run = subprocess.run([*cmd, "新.json"], cwd=tmp, capture_output=True, check=True)
            self.assertEqual(json.loads(run.stdout)["only_after"][0]["pub_number"], "CN120000001A")
            self.assertEqual(original, {p.name: p.read_bytes() for p in folder.iterdir()})
            for bad in ("不存在.json", "https://example.invalid/search.json", r"\\example.invalid\file.json"):
                run = subprocess.run([*cmd, bad], cwd=tmp, capture_output=True)
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, b"")


if __name__ == "__main__":
    unittest.main()
