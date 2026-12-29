"""本包离线执行：同案同版、原文定位和首次提交边界。"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

from check_response_refs import check
from emit_chart import write_chart_bundle

Q1, Q2 = "belt:claims:v1:C1:F1", "belt:claims:v1:C2:F1"


class ResponseRefsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.paths = {k: self.root / k for k in ("claims", "notice", "response", "evidence", "refs")}
        claims = "1. 一种具有冷却腔的壳体。\r\n2. 根据权利要求1所述的壳体，还具有密封圈。\r\n".encode()
        self.paths["claims"].write_bytes(claims)
        self.paths["notice"].write_bytes("通知书\n第1条：权利要求2缺乏创造性。\n".encode())
        self.paths["response"].write_bytes("# 答复\n\n申请人认为权利要求2还限定密封圈。\n".encode())
        self.evidence = {
            "case_id": "belt", "version": "v1", "stage": "pre_filing", "checks_passed": True,
            "claims_sha256": hashlib.sha256(claims).hexdigest(),
            "features": [
                {"qualified_id": qid, "claim_no": n, "feature_id": "F1", "text": text,
                 "refs": [], "locations": [], "upstream": []}
                for n, (qid, text) in enumerate(((Q1, "冷却腔"), (Q2, "密封圈")), 1)
            ],
        }
        self.ref = {"qualified_id": Q2, "notice_item": "第1条", "notice_line": 2,
                    "notice_quote": "第1条：权利要求2缺乏创造性", "response_line": 3,
                    "response_quote": "权利要求2还限定密封圈", "purpose": "argument"}
        self.refs = {"case_id": "belt", "version": "v1", "references": [self.ref]}
        self.save()

    def save(self):
        for key, obj in (("evidence", self.evidence), ("refs", self.refs)):
            self.paths[key].write_text(json.dumps(obj), encoding="utf-8")

    def cli(self, out: Path):
        cmd = [sys.executable, "-B", str(TOOLS / "check_response_refs.py"), "--case-id", "belt", "--version", "v1"]
        for k, v in self.paths.items():
            cmd.extend(["--" + k.replace("_", "-"), str(v)])
        return subprocess.run([*cmd, "--out", str(out)], cwd=self.root, capture_output=True)

    def test_generated_chart_to_response_cli(self):
        payload = {"scene": "oa", "features": self.evidence["features"],
                   "columns": [{"id": "D1", "pub_number": "CN123456A"}],
                   "cells": [{"qualified_id": Q1, "column_id": "D1", "verification": "已核",
                              "strength": "强", "quote": "设有冷却腔", "cite": "图 1"}],
                   "rejections": [{"item": "第1条", "qualified_ids": [Q2], "column_ids": ["D1"]}]}
        self.paths["chart"] = write_chart_bundle(payload, into=self.root, offline=True)["json"]
        self.ref.update(verification="已核", amendment_basis_verified=True)
        self.save()
        out = self.root / "located.json"
        run = self.cli(out)
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(out.read_text(encoding="utf-8"))
        self.assertFalse(report["amendment_basis_verified"])
        row = report["references"][0]
        self.assertEqual((row["qualified_id"], row["claim_no"], row["index_pointer"]), (Q2, 2, "/features/1"))
        self.assertEqual(row["chart_cells"][0]["strength"], "待核")
        self.assertEqual((row["verification"], row["review_required"]), ("未核", True))
        self.assertEqual((row["notice"]["line"], row["response"]["column"]), (2, 6))
        for patch in ({"qualified_ids": [Q1]}, {"item": "第2条"}, {"column_ids": ["D9"]}):
            wrong = {**payload, "rejections": [{**payload["rejections"][0], **patch}]}
            self.paths["chart"].write_text(json.dumps(wrong), encoding="utf-8")
            with self.assertRaises(ValueError):
                check("belt", "v1", self.paths)

    def test_wrong_index_case_version_hash_claim_or_status(self):
        for case, version in (("other", "v1"), ("belt", "v2")):
            with self.assertRaises(ValueError):
                check(case, version, self.paths)
        for patch in ({"checks_passed": False}, {"checks_passed": 1}, {"stage": "current"},
                      {"claims_sha256": "0" * 64}, {"features": []}):
            self.paths["evidence"].write_text(json.dumps({**self.evidence, **patch}), encoding="utf-8")
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                check("belt", "v1", self.paths)
        first, second = self.evidence["features"]
        for patch in ({"qualified_id": Q1}, {"qualified_id": Q2.replace("claims", "draft")},
                      {"claim_no": True}, {"claim_no": 1}, {"feature_id": "F2"}, {"text": "冷却腔"}):
            self.evidence["features"] = [first, {**second, **patch}]
            self.save()
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                check("belt", "v1", self.paths)
        self.evidence["features"] = [first, second, second]
        self.save()
        with self.assertRaises(ValueError):
            check("belt", "v1", self.paths)
        self.evidence["features"] = [first, second]
        self.save()
        self.paths["claims"].write_bytes(self.paths["claims"].read_bytes().replace(b"\r\n", b"\n"))
        with self.assertRaisesRegex(ValueError, "sha256"):
            check("belt", "v1", self.paths)

    def test_bad_reference_or_position_does_not_pass(self):
        for patch in ({"qualified_id": ""}, {"qualified_id": Q1}, {"feature_id": "F2"}, {"claim_no": 1},
                      {"qualified_id": Q2.replace("v1", "v2")}, {"qualified_id": Q2.replace("belt", "wrong")},
                      {"text": "冷却腔"}, {"notice_line": 1}, {"notice_item": "第3条"}, {"notice_quote": "第1条：不同"},
                      {"response_line": True}, {"response_quote": "没有出现"}, {"purpose": "filed"}):
            self.refs["references"] = [{**self.ref, **patch}]
            self.save()
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                check("belt", "v1", self.paths)

    def test_first_filing_requires_exact_file_and_never_confirms_support(self):
        self.ref["purpose"] = "amendment"
        self.save()
        with self.assertRaisesRegex(ValueError, "as-filed"):
            check("belt", "v1", self.paths)
        self.paths["as_filed"] = self.root / "首次提交.md"
        self.paths["as_filed"].write_bytes(self.paths["claims"].read_bytes())
        with self.assertRaisesRegex(ValueError, "as_filed"):
            check("belt", "v1", self.paths)
        self.evidence["stage"] = "as_filed"
        self.save()
        report = check("belt", "v1", self.paths)
        self.assertFalse(report["amendment_basis_verified"])
        self.paths["as_filed"].write_bytes(b"another file")
        with self.assertRaisesRegex(ValueError, "首次提交"):
            check("belt", "v1", self.paths)

    def test_sources_and_existing_reports_are_not_overwritten(self):
        for key in ("claims", "response", "evidence"):
            original = self.paths[key].read_bytes()
            self.assertNotEqual(self.cli(self.paths[key]).returncode, 0)
            self.assertEqual(self.paths[key].read_bytes(), original)
        claims = self.paths["claims"]
        original = claims.read_bytes()
        run = subprocess.run([sys.executable, "-B", str(TOOLS / "compare_claims.py"), "--base", str(claims),
                              "--current", str(self.paths["response"]), "--out", str(claims)], capture_output=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(claims.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
