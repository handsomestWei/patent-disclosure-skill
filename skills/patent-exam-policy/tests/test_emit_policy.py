# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from emit_policy_html import main as emit_html
from emit_policy_md import render_md
from policy_contract import check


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


class ContractTest(unittest.TestCase):
    def test_ok(self) -> None:
        errs, _warns = check(_payload())
        self.assertEqual(errs, [])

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
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "POLICY-20261208-0000.json"
            src.write_text(json.dumps(_payload(), ensure_ascii=False), encoding="utf-8")
            rc = emit_html(["--json", str(src), "--into", tmp, "--offline"])
            self.assertEqual(rc, 0)
            html = (Path(tmp) / "POLICY-20261208-0000.html").read_text(encoding="utf-8")
            start = html.find('<script id="policy-data"')
            end = html.find("</script>", start)
            payload = html[start:end]
            self.assertNotIn('"demo":true', payload.replace(" ", ""))
            self.assertNotIn("交付后请确认", html)
            self.assertIn("POLICY-20261208-0000", html)
            self.assertIn("/stargazers", html)
            self.assertIn("/fork", html)
            self.assertIn("Star 仓库", html)

    def test_md_has_sections(self) -> None:
        md = render_md(_payload())
        self.assertIn("## 1. 观点 ↔ 信源", md)
        self.assertIn("局令第84号", md)


if __name__ == "__main__":
    unittest.main()
