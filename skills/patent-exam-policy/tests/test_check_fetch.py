# -*- coding: utf-8 -*-
from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))

import check_fetch


class CheckFetchTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.sources = self.root / "sources.yaml"
        self.url = "https://www.cnipa.gov.cn/art/order.html"
        self.quote = "自2026年1月1日起施行。"
        self.doc = {
            "id": "order", "kind": "document", "layer": "A", "status": "ok", "http_code": 200,
            "url": self.url + "?old", "final_url": self.url, "published_on": "2025-11-14",
            "excerpt": "现予公布，" + self.quote + "局长 申长雨 2025年11月10日",
        }
        self.fetch = {"fetched_at": "2025-12-01 10:30", "seeds": [self.doc]}
        self.query = ["--url", self.url, "--excerpt", self.quote]
        self.path = self.write("FETCH-local.json")
        offline = patch("urllib.request.urlopen", side_effect=AssertionError("不得联网"))
        offline.start()
        self.addCleanup(offline.stop)

    def write(self, name: str) -> Path:
        path = self.root / name
        path.write_text(json.dumps(self.fetch, ensure_ascii=False), encoding="utf-8")
        return path

    def invoke(self, *args: str, expected: str = "supplement") -> dict:
        argv = ["--brief-date", "2025-12-01", "--sources", str(self.sources)]
        if "--snapshot" not in args:
            argv.extend(["--snapshot-dir", str(self.root)])
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        with redirect_stdout(io.StringIO()) as out:
            rc = check_fetch.main([*argv, *args])
        result = json.loads(out.getvalue())
        self.assertEqual(result["action"], expected, result)
        self.assertEqual(rc, int(expected == "supplement"))
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        if expected == "supplement":
            self.assertTrue(result["issues"])
            self.assertNotIn("source", result)
        return result

    def test_single_old_excerpt_without_window_or_policy(self) -> None:
        result = self.invoke(*self.query, "--signed-on", "2025-11-10", "--effective-on", "2026-01-01",
                             expected="answer")
        self.assertEqual(result["source"]["snapshot_seed"], "order")
        self.assertEqual(result["source"]["published_on"], "2025-11-14")
        self.assertEqual(result["snapshot_sha256"], hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertIn("尚未施行", result["effective_status"])
        self.assertIn("未核施行日", self.invoke(*self.query, expected="answer")["effective_status"])

    def test_current_status_never_inferred(self) -> None:
        self.doc.update(body_text=self.doc["excerpt"], layer="B")
        self.fetch["fetched_at"] = "2026-01-02 12:00"
        self.write(self.path.name)
        args = [*self.query, "--brief-date", "2026-01-02", "--effective-on", "2026-01-01"]
        result = self.invoke(*args, expected="answer")
        self.assertEqual(result["source"]["layer"], "B")
        self.assertIn("现行效力未核", result["effective_status"])
        self.invoke(*args, "--layer", "A")
        self.assertIn("现行效力", self.invoke(*args, "--current")["issues"][0])

    def test_date_roles_and_original_text(self) -> None:
        for key, value in (("--published-on", "2025-11-10"), ("--signed-on", "2025-11-14"),
                           ("--effective-on", "2025-11-14"), ("--effective-on", "2026-02-30"),
                           ("--url", self.doc["url"]), ("--excerpt", "不存在的条款")):
            with self.subTest(key=key, value=value):
                self.invoke(*self.query, key, value)
        self.doc["published_on"] = ""
        self.write(self.path.name)
        self.invoke(*self.query)
        self.invoke(*self.query, "--effective-on", "2026-01-01", expected="answer")

    def test_reject_bad_sources_and_splicing(self) -> None:
        for change in ({"kind": "column"}, {"status": "failed"}, {"http_code": 404}, {"demo": True},
                       {"body_text": "其他内容", "title": self.quote}, {"body_text": ""},
                       {"final_url": "https://cnipa.gov.cn.example.org/a"}, {"final_url": "http://www.gov.cn/a"},
                       {"published_on": "2025-12-02"}, {"layer": "unknown"}):
            with self.subTest(change=change):
                row = dict(self.doc, **change)
                self.fetch["seeds"] = [row, dict(self.doc, id="other", final_url=self.url + "?v=2")]
                self.write(self.path.name)
                self.invoke(*self.query, "--url", row["final_url"])
        self.fetch["seeds"] = [self.doc, dict(self.doc, id="duplicate")]
        self.write(self.path.name)
        self.invoke(*self.query)

    def test_pinned_missing_corrupt_or_future_never_replaced(self) -> None:
        corrupt = self.root / "FETCH-corrupt.json"
        corrupt.write_text("{", encoding="utf-8")
        for path in (corrupt, self.root / "missing.json"):
            self.invoke(*self.query, "--snapshot", str(path))
        for when in ("2025-12-02 00:00", "not a date", None):
            self.fetch["fetched_at"] = when
            other = self.write("FETCH-future.json")
            self.invoke(*self.query, "--snapshot", str(other))
        result = self.invoke(*self.query, expected="answer")
        self.assertEqual(len(result["skipped"]), 2)

    def test_freshness_and_newest_target_not_filename(self) -> None:
        self.invoke(*self.query, "--brief-date", "2025-12-08", expected="answer")
        self.invoke(*self.query, "--brief-date", "2025-12-09")
        self.fetch["fetched_at"] = "2025-12-01 11:00"
        self.doc["final_url"] += "?other"
        self.write("FETCH-z.json")
        self.invoke(*self.query, expected="answer")
        self.doc.update(final_url=self.url, body_text="新正文不含所需原句")
        newer = self.write("FETCH-a.json")
        result = self.invoke(*self.query)
        self.assertEqual(Path(result["snapshot"]).resolve(), newer)
        self.invoke(*self.query, "--snapshot", str(self.path), expected="answer")

    def baseline(self) -> None:
        column = "https://www.cnipa.gov.cn/col/index.html"
        self.sources.write_text(
            f"documents:\n  - id: order\n    url: {self.doc['url']}\n"
            f"layer_b:\n  - id: list\n    layer: B\n    kind: column\n    url: {column}\n", encoding="utf-8",
        )
        self.fetch.update(window_start="2023-11-30", window_end="2025-12-01")
        self.fetch["seeds"].append({
            "id": "list", "layer": "B", "kind": "column", "url": column, "final_url": column,
            "status": "ok", "http_code": 200,
            "items": [{"title": "只作线索", "url": self.url, "date": "2025-11-14"}],
        })
        self.write(self.path.name)

    def test_reuse_full_baseline_and_report_window_gap(self) -> None:
        self.baseline()
        self.invoke(expected="reuse")
        self.invoke("--current")
        self.invoke("--brief-date", "2025-12-02")
        self.fetch.update(window_start="2025-01-01")
        self.write(self.path.name)
        self.invoke()
        self.invoke("--window-months", "6", expected="reuse")
        self.invoke(*self.query, expected="answer")

    def test_valid_baseline_preferred_over_newer_partial_fetch(self) -> None:
        self.baseline()
        self.fetch["fetched_at"] = "2025-12-01 15:00"
        self.fetch["seeds"][1]["items"] = []
        partial = self.write("FETCH-partial.json")
        result = self.invoke(expected="reuse")
        self.assertEqual(Path(result["snapshot"]).resolve(), self.path)
        self.invoke("--snapshot", str(partial))

    def test_seed_gaps_require_supplement_not_full_query(self) -> None:
        self.baseline()
        doc, column = self.fetch["seeds"]
        for rows in ([doc], [column], [doc, dict(column, items=[])], [doc, column, column],
                     [doc, dict(column, status="browser")], [dict(doc, layer="B"), column],
                     [dict(doc, url=self.url), column], [dict(doc, body_text=""), column]):
            with self.subTest(rows=rows):
                self.fetch["seeds"] = rows
                self.write(self.path.name)
                self.invoke()
        self.fetch["seeds"] = [column]
        self.write(self.path.name)
        self.invoke(*self.query)

    def test_invalid_args_do_not_switch_modes_or_use_remote_paths(self) -> None:
        for args in (["--url", self.url], ["--excerpt", self.quote], ["--max-age-days", "-1"],
                     ["--snapshot-dir", "//server/dir"], ["--snapshot", self.url]):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                check_fetch.main(args)
            self.assertEqual(exc.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
