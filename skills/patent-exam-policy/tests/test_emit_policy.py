# -*- coding: utf-8 -*-
from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent / "tools"
sys.path.insert(0, str(TOOLS))

import fetch_sources
from emit_policy_html import main as emit_html, render_html
from emit_policy_md import render_md
from policy_contract import check, checked_policy


def _payload() -> dict:
    return {
        "meta": {
            "id": "POLICY-20261208-0000",
            "generated_at": "2026-12-08 00:00",
            "brief_date": "2026-12-08",
            "window_start": "2024-12-08",
            "window_end": "2026-12-08",
            "time_window": "24 个月 · 首跑基线",
            "scope": "全部",
            "status": "简报 · 未改技能",
            "previous_id": "无",
            "draft_path": "",
            "disclaimer": "政策简报只对照公开口径，不是法律意见。",
            "repo": {"url": "https://github.com/handsomestWei/patent-disclosure-skill", "stars": None, "forks": None},
        },
        "funnel": {"stages": [{"k": "窗内列表项", "n": 2}, {"k": "含「专利」", "n": 2}], "note": ""},
        "seed_health": {"total": 1, "checked_at": "2026-12-08", "items": []},
        "quality": [],
        "coverage": {},
        "sources": [
            {
                "id": "S1",
                "track": "申请客体",
                "claim": "局令第84号自 2026-01-01 施行。",
                "evidence_level": "A",
                "layer": "A",
                "delta": "新出现",
                "published_on": "2025-11-14",
                "effective_on": "2026-01-01",
                "source_title": "局令第84号",
                "source_url": "https://www.cnipa.gov.cn/art/2025/11/14/art_99_202568.html",
                "instrument": "局令第84号",
                "section": "",
                "excerpt": "自2026年1月1日起施行。",
                "fetch_status": "verified",
                "fetched_at": "2026-12-08",
                "affects": ["交底"],
            }
        ],
        "calendar": [
            {
                "id": "C1",
                "short": "84号",
                "instrument": "局令第84号",
                "signed_on": "2025-11-10",
                "published_on": "2025-11-14",
                "effective_on": "2026-01-01",
                "status": "现行有效",
                "source_url": "https://www.cnipa.gov.cn/art/2025/11/14/art_99_202568.html",
                "source_ids": ["S1"],
            }
        ],
        "impacts": [
            {
                "id": "I1",
                "depends_on": ["S1"],
                "topic": "AI / 算法 / 大数据申请客体、智力活动规则",
                "sev": "中",
                "writing_advice": "把算法特征放回整体方案写。",
                "draft_fit": "无本稿",
                "fit": "na",
                "map_files": ["skills/patent-disclosure/prompts/invention/disclosure_builder.md"],
            }
        ],
        "application_impacts": [],
        "rejects": [],
        "candidates": [
            {
                "id": "E1",
                "affects": "交底",
                "depends_on": ["S1"],
                "action": "在自检里加第五条第一款检查。",
                "touch_files": ["skills/patent-disclosure/prompts/disclosure_self_check.md"],
                "risk": "低",
                "recommendation": "待定",
            }
        ],
        "ledger": [],
        "checks": [],
        "attention": [],
    }


def _old_snapshot() -> dict:
    # 旧版 FETCH 的 document 只有短摘录，没有 body_text 或独立的施行日字段。
    url = _payload()["sources"][0]["source_url"]
    return {
        "fetched_at": "2026-12-08 16:53",
        "seeds": [{
            "id": "guide_amend_84", "url": url, "final_url": url, "layer": "A",
            "kind": "document", "status": "ok", "http_code": 200, "published_on": "2025-11-14",
            "excerpt": "国家知识产权局令 第八十四号 现予公布，自2026年1月1日起施行。 局长 申长雨 2025年11月10日",
        }],
    }


class ContractTest(unittest.TestCase):
    def test_ok(self) -> None:
        self.assertEqual(check(_payload(), _old_snapshot()), ([], []))

    def test_no_splicing_url_quote_or_date(self) -> None:
        snapshot = _old_snapshot()
        row = snapshot["seeds"][0]
        snapshot["seeds"].append(dict(row, id="other", final_url=row["url"] + "?v=2"))
        row.update(excerpt="第一条 本办法另有规定。", title=_payload()["sources"][0]["excerpt"])
        with self.assertRaisesRegex(ValueError, "excerpt"):
            render_md(_payload(), snapshot)
        row.update(excerpt="自2026年1月1日起施行。", published_on="")
        with self.assertRaisesRegex(ValueError, "published_on"):
            render_html(_payload(), snapshot)
        row.update(published_on="2025-11-14", body_text="第一条 本办法另有规定。")
        self.assertTrue(any("excerpt" in e for e in check(_payload(), snapshot)[0]))

    def test_only_actual_document_can_verify(self) -> None:
        for change in (
            {"kind": "column"}, {"status": "failed"}, {"status": "browser"}, {"status": None},
            {"http_code": 404}, {"http_code": None}, {"final_url": "https://www.cnipa.gov.cn/other"},
            {"layer": "B"}, {"layer": None}, {"excerpt": ""}, {"body_text": ""},
        ):
            with self.subTest(change=change):
                snapshot = _old_snapshot()
                snapshot["seeds"][0].update(change)
                self.assertTrue(check(_payload(), snapshot)[0])

    def test_dates_have_distinct_meanings(self) -> None:
        for key, value in (
            ("effective_on", "2025-11-10"), ("published_on", "2026-01-01"),
            ("signed_on", "2026-01-01"), ("fetched_at", "2026-12-07"),
            ("effective_on", "2026-02-30"), ("excerpt", " \n\t"),
        ):
            with self.subTest(field=key):
                data = _payload()
                data["sources"][0][key] = value
                self.assertTrue(any(key in e for e in check(data, _old_snapshot())[0]))
        data = _payload()
        data["calendar"][0]["signed_on"] = "2025-11-14"
        self.assertTrue(any("C1 signed_on" in e for e in check(data, _old_snapshot())[0]))
        data["sources"][0].update(published_on="", effective_on="")
        self.assertTrue(any("挂网日或施行日" in e for e in check(data, _old_snapshot())[0]))

    def test_publication_next_to_effective_label_is_not_effective_date(self) -> None:
        data, snapshot = _payload(), _old_snapshot()
        data["calendar"] = []
        source = data["sources"][0]
        source.update(excerpt="本办法另有规定。", effective_on=source["published_on"])
        snapshot["seeds"][0]["excerpt"] = "发布时间：2025-11-14 施行日期：2026-01-01 本办法另有规定。"
        self.assertTrue(any("effective_on" in e for e in check(data, snapshot)[0]))
        source["effective_on"] = "2026-01-01"
        self.assertEqual(check(data, snapshot), ([], []))

    def test_verified_future_rule_is_not_in_force(self) -> None:
        data = _payload()
        data["meta"]["brief_date"] = "2025-12-01"
        result = checked_policy(data, _old_snapshot())
        self.assertEqual(result["calendar"][0]["status"], "尚未生效")
        self.assertIn("搁置", result["candidates"][0]["recommendation"])
        self.assertIn("尚未生效", render_md(data, _old_snapshot()))

    def test_unknown_and_unfetched_never_upgraded(self) -> None:
        for status in ("listed", "failed", "attach", "unknown", None):
            with self.subTest(status=status):
                data = _payload()
                data["sources"][0].update(fetch_status=status, snapshot_seed="fake")
                result = checked_policy(data, _old_snapshot())
                self.assertNotEqual(result["sources"][0]["fetch_status"], "verified")
                self.assertNotIn("snapshot_seed", result["sources"][0])
                self.assertNotIn("snapshot_seed", result["calendar"][0])
                self.assertIn("搁置", result["candidates"][0]["recommendation"])

    def test_layer_b_cannot_support_candidate_or_hard_requirement(self) -> None:
        data, snapshot = _payload(), _old_snapshot()
        snapshot["seeds"][0]["layer"] = "B"
        data["sources"][0].update(layer="B", evidence_level="B")
        errs, warns = check(data, snapshot)
        self.assertFalse(errs)
        self.assertTrue(any("B 源" in w for w in warns))
        data["calendar"][0]["hard_requirement_for_disclosure"] = True
        self.assertTrue(any("A 级" in e for e in check(data, snapshot)[0]))

    def test_reject_demo(self) -> None:
        data = _payload()
        data["meta"]["demo"] = True
        errs, _ = check(data)
        self.assertTrue(any("demo" in e for e in errs))

    def test_reject_unenforced(self) -> None:
        data = _payload()
        data["calendar"][0]["effective_on"] = "2027-04-01"
        data["calendar"][0]["hard_requirement_for_disclosure"] = True
        errs, _ = check(data)
        self.assertTrue(any("尚未施行" in e for e in errs))

    def test_reject_application_touch(self) -> None:
        data = _payload()
        data["candidates"][0]["touch_files"] = ["skills/patent-application/prompts/claims_builder.md"]
        errs, _ = check(data)
        self.assertTrue(any("申请包" in e for e in errs))


class EmitTest(unittest.TestCase):
    def test_html_has_no_demo_banner(self) -> None:
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            src = Path(tmp) / "POLICY-20261208-0000.json"
            src.write_text(json.dumps(_payload(), ensure_ascii=False), encoding="utf-8")
            rc = emit_html(["--json", str(src), "--into", tmp, "--offline"])
            self.assertEqual(rc, 0)
            html = (Path(tmp) / "POLICY-20261208-0000.html").read_text(encoding="utf-8")
            start = html.find('<script id="policy-data"')
            end = html.find("</script>", start)
            payload = html[start:end]
            self.assertNotIn('"demo":true', payload.replace(" ", ""))
            self.assertIn('"fetch_status":"unverified"', payload)
            self.assertNotIn('"fetch_status":"verified"', payload)
            self.assertIn("未核原文", html.split("</noscript>")[0])
            self.assertNotIn("交付后请确认", html)
            self.assertIn("POLICY-20261208-0000", html)
            self.assertIn("/stargazers", html)
            self.assertIn("/fork", html)
            self.assertIn("Star 仓库", html)

    def test_md_has_sections(self) -> None:
        md = render_md(_payload())
        self.assertIn("## 1. 观点 ↔ 信源", md)
        self.assertIn("局令第84号", md)
        self.assertIn("未核原文", md)
        self.assertNotIn("已核原文", md)


class SnapshotCliTest(unittest.TestCase):
    """仅替换 HTTP 传输层；真实执行采集、解析、落盘、两个 CLI 及另存后复核。"""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.policy = self.root / "input.json"
        self.out = self.root / "export"
        self.data = _payload()
        source = self.data["sources"][0]
        seeds = self.root / "sources.yaml"
        seeds.write_text(
            "columns:\n  - id: dept_rules\n    title: 部门规章\n    kind: column\n"
            "    url: https://www.cnipa.gov.cn/col/col99/index.html\n"
            "documents:\n  - id: guide_amend_84\n    title: 局令第84号\n"
            "    kind: document\n    layer: A\n    url: https://www.cnipa.gov.cn/before-redirect\n",
            encoding="utf-8",
        )
        column = (HERE / "fixtures" / "col99_snippet.html").read_text(encoding="utf-8")
        article = (
            "<html><head><title>局令第八十四号</title></head><body>"
            "<script>发布时间：2026-01-01</script><span>发布时间：</span>2025-11-14"
            "<p>国家知识产权局令 第八十四号 现予公布，自2026年1月1日起施行。</p>"
            "<p>局长 申长雨 2025年11月10日</p>" + "条文。" * 100 +
            "<p>审查应当针对要求保护的<b>解决方案</b>进行。</p></body></html>"
        )
        with patch.object(fetch_sources, "http_get", side_effect=[
            (200, "https://www.cnipa.gov.cn/col/col99/index.html", column),
            (200, source["source_url"], article),
        ]), redirect_stdout(io.StringIO()):
            rc = fetch_sources.main(["--sources", str(seeds), "--into", str(self.root / "snapshots")])
        self.assertEqual(rc, 0)
        self.snapshot = next((self.root / "snapshots").glob("FETCH-*.json"))
        self.fetch = json.loads(self.snapshot.read_text(encoding="utf-8"))
        source.update(excerpt="审查应当针对要求保护的\n解决方案进行。", fetched_at=self.fetch["fetched_at"][:10])

    def run_cli(self, fmt: str, *args: str, path: Path | None = None) -> subprocess.CompletedProcess:
        self.policy.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(TOOLS / f"emit_policy_{fmt}.py"),
             "--json", str(path or self.policy), "--into", str(self.out),
             *(["--offline"] if fmt == "html" else []), *args],
            cwd=HERE, capture_output=True, encoding="utf-8", timeout=20,
        )

    def test_full_body_and_portable_exports(self) -> None:
        doc = self.fetch["seeds"][1]
        self.assertNotIn("解决方案", doc["excerpt"])
        self.assertIn("解决方案", doc["body_text"])
        self.assertEqual(doc["published_on"], "2025-11-14")
        args = ["--snapshot", str(self.snapshot)]
        check_only = self.run_cli("html", *args, "--check")
        self.assertEqual(check_only.returncode, 0, check_only.stderr)
        self.assertIn("已核原文 1/1", check_only.stdout)
        self.assertFalse(self.out.exists())
        html = self.run_cli("html", *args)
        self.assertEqual(html.returncode, 0, html.stderr)
        exported = next(self.out.glob("POLICY-*.json"))
        output = json.loads(exported.read_text(encoding="utf-8"))
        self.assertEqual((self.out / output["meta"]["snapshot"]).resolve(), self.snapshot)
        self.assertEqual(output["sources"][0]["snapshot_seed"], doc["id"])
        self.assertEqual(output["sources"][0]["fetch_status"], "verified")
        page = exported.with_suffix(".html").read_text(encoding="utf-8")
        embedded = page.split('<script id="policy-data" type="application/json">')[1].split("</script>")[0]
        self.assertEqual(json.loads(embedded), output)
        self.assertIn("已核原文", page.split("</noscript>")[0])
        md = self.run_cli("md", path=exported)
        self.assertEqual(md.returncode, 0, md.stderr)
        text = exported.with_suffix(".md").read_text(encoding="utf-8")
        for value in ("已核原文", "guide_amend_84", "解决方案", self.snapshot.name):
            self.assertIn(value, text)
        self.snapshot.write_text("{}", encoding="utf-8")
        self.assertIn("snapshot_sha256", self.run_cli("html", "--check", path=exported).stderr)

    def test_cli_rejects_unbound_evidence_before_writing(self) -> None:
        self.data["meta"]["snapshot"] = f"snapshots/{self.snapshot.name}"
        column, doc = self.fetch["seeds"]
        for key, value in (
            ("source_url", doc["final_url"] + "?fake=1"),
            ("source_url", doc["url"]),
            ("source_url", column["items"][0]["url"]),
            ("excerpt", "这句话从未出现在原文中。"),
            ("published_on", "2025-11-10"),
            ("effective_on", "2025-11-14"),
        ):
            source = self.data["sources"][0]
            original = source.get(key)
            source[key] = value
            with self.subTest(field=key, value=value):
                for fmt, args in (("html", ["--check"]), ("html", []), ("md", [])):
                    result = self.run_cli(fmt, *args)
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertIn("POLICY_ERROR: S1", result.stderr)
                    self.assertIn(key, result.stderr)
                    self.assertFalse(self.out.exists())
            source[key] = original

    def test_missing_snapshot_fails_closed(self) -> None:
        for fmt in ("html", "md"):
            result = self.run_cli(fmt, "--snapshot", str(self.root / "FETCH-missing.json"))
            self.assertEqual(result.returncode, 2)
            self.assertIn("FETCH-missing.json", result.stderr)
            self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
