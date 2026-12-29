"""核对工作台只读数据：本版正文与出处、独立组合、旁路记录及缺件降级。"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG / "tools"))

from application_review_data import build_data
from check_claim_support import check_claim_support, write_review
from check_design_views import render_checklist


class ReviewDataTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name) / "交底"
        self.root = Path(tmp.name) / "散热装置_20261226090000"
        self.case.mkdir()
        self.root.mkdir()
        schema = (PKG / "references/schemas/application_plan.schema.yaml").read_text(encoding="utf-8")
        disclosure, claims, plan = re.findall(r"```(?:text|yaml)\n(.*?)```", schema.split("### 示例：交底原文")[1], re.S)
        self.plan = yaml.safe_load(plan)
        self.plan["case_dir"] = str(self.case)
        self.draft = self.case / self.plan["disclosure"]
        self.draft.write_text(disclosure + "未引用的内部材料\n", encoding="utf-8")
        self.source = self.plan["claim_support"]["sources"][0]
        self.source["sha256"] = hashlib.sha256(self.draft.read_bytes()).hexdigest()
        self.ind = self.plan["claim_tree"]["independent"][0]
        self.dep = self.plan["claim_tree"]["dependents"][0]
        self.claims = self.root / "权利要求书.md"
        self.claims.write_text(claims, encoding="utf-8")
        (self.root / "说明书.md").write_text("# 具体实施方式\n导热板设有通孔。", encoding="utf-8")
        self.plan_path = self.root / "application_plan.yaml"
        self.save()

    def save(self):
        self.plan_path.write_text(yaml.safe_dump(self.plan, allow_unicode=True), encoding="utf-8")

    def data(self):
        data = build_data(self.root)
        raw = json.dumps(data, ensure_ascii=False)
        self.assertNotIn(self.case.name + "\\\\", raw)
        self.assertNotIn(self.root.parent.name, raw)
        self.assertNotIn("未引用的内部材料", raw)
        for row in data["issues"] + data["checks"]:
            self.assertIn(row["level"], ("info", "warning", "error"))
        for row in data["issues"]:
            self.assertEqual(set(row), set("title level code claim feature location excerpt evidence impact action confirmer".split()))
        return data

    def test_single_read_only_review_actual_parents_and_independent_combination(self):
        self.ind.pop("combination")
        self.dep["features"][0].update(id="F1", status="needs_confirmation")
        self.save()
        before = {p: p.read_bytes() for p in self.root.iterdir()}
        with patch("check_support.check_claim_support", side_effect=AssertionError("重复核验原件")):
            data = self.data()
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.iterdir()})
        self.assertEqual((data["title"], data["kind"], data["stage"], data["version"]),
                         ("散热装置", "实用新型", "提交前", "20261226090000"))
        first, second = data["claims"]
        self.assertEqual(second["parents"], [1])
        self.assertTrue(all(f["status"] == "explicit" for f in first["features"]))
        self.assertEqual(first["combination"]["status"], "unverified")
        self.assertEqual(first["combination"]["refs"], [])
        self.assertEqual(second["combination"]["status"], "explicit")
        self.assertEqual(first["features"][0]["refs"][0]["quote"], "一种散热装置")
        feature = second["features"][0]
        self.assertEqual(feature["status"], "needs_confirmation")
        self.assertIn("第2行", feature["spec"])
        ref, = feature["refs"]
        self.assertIn("第5行", ref["location"])
        self.assertEqual(ref["source"], self.draft.name)
        self.assertIn(self.source["sha256"][:12], ref["version"])
        issue, = [i for i in data["issues"] if i["code"] == "CLAIM_UNSUPPORTED"]
        self.assertEqual((issue["claim"], issue["feature"], issue["confirmer"]), (2, "F1", "发明人"))
        self.assertIn(ref["quote"], issue["evidence"])
        self.assertEqual([i["feature"] for i in data["issues"] if i["code"] == "CLAIM_COMBINATION"], ["组合"])

    def test_missing_damaged_or_changed_sources_never_reuse_automatic_sections(self):
        write_review(self.root, check_claim_support(self.root))
        self.draft.write_text("新版本", encoding="utf-8")
        data = self.data()
        self.assertTrue(any("SHA-256" in i["title"] for i in data["issues"]))
        for claim in data["claims"]:
            for row in claim["features"] + [claim["combination"]]:
                self.assertEqual(row["status"], "unverified")
                self.assertEqual(row["refs"], [])
        self.assertNotIn("定位相符", json.dumps(data, ensure_ascii=False))
        self.source["file"] = str(self.draft.parent / "未找到.md")
        self.save()
        self.assertIn("CLAIM_PLAN", [i["code"] for i in self.data()["issues"]])
        self.plan_path.unlink()
        for raw in (None, b"claim_tree: [", b"\xff", b"claim_tree: {independent: [null]}", b"[]"):
            with self.subTest(raw=raw):
                if raw is not None:
                    self.plan_path.write_bytes(raw)
                data = self.data()
                self.assertEqual(len(data["claims"]), 2)
                self.assertEqual(data["claims"][1]["parents"], [1])
                self.assertTrue(any(i["level"] == "error" for i in data["issues"]))

    def test_unmatched_text_bad_locator_and_duplicate_finding(self):
        self.ind["features"][0]["refs"][0]["quote"] = "未定位的伪引文"
        self.dep["features"][0]["text"] = "过期原句"
        self.save()
        data = self.data()
        for c in data["claims"]:
            self.assertEqual(c["features"][0]["status"], "unverified")
            self.assertFalse(c["features"][0]["refs"])
        self.assertNotIn("未定位的伪引文", json.dumps(data, ensure_ascii=False))
        self.claims.write_text("1. 一种装置，其特征在于，待确认。\n3. 根据权利要求1至2中任一项所述的装置。", encoding="utf-8")
        data = self.data()
        self.assertEqual(data["claims"][1]["parents"], [1, 2])
        self.assertEqual([i["code"] for i in data["issues"]].count("NUMBER_SEQUENCE"), 1)

    def test_as_filed_multiple_references_and_no_later_material(self):
        self.plan["claim_support"].update(stage="as_filed", original_dir=str(self.case))
        self.source.update(file="首次提交说明书.md", role="original_spec")
        other = {**self.source, "id": "M2", "role": "original_claims", "file": "首次提交权利要求.md"}
        self.plan["claim_support"]["sources"].append(other)
        for entry in (self.source, other):
            (self.case / entry["file"]).write_bytes(self.draft.read_bytes())
        self.ind["features"][0]["refs"].append({"source": "M2", "line": 3, "quote": "一种散热装置"})
        self.save()
        data = self.data()
        self.assertIn("首次提交", data["stage"])
        refs = data["claims"][0]["features"][0]["refs"]
        self.assertEqual([r["source"] for r in refs], [self.source["file"], other["file"]])
        self.source["role"] = "disclosure"
        self.save()
        self.assertEqual(self.data()["claims"][0]["features"][0]["refs"], [])

    def test_same_version_abstract_only_and_formula_permission(self):
        art = {"disclosure": self.draft.stem, "gate": "过", "search_status": "completed",
               "scope": "公开文献前两页", "level": "摘要", "date_basis": "申请日", "cutoff": "2026-01-01",
               "d1": {"id": "CN123456789A", "published_on": "2025-01-01", "locator": "公布摘要",
                      "url": "https://example.org/patent/CN123456789A"}}
        (self.case / "查新与区别定位_20261223100000.md").write_text(
            "```prior-art\n" + json.dumps(art) + "\n```", encoding="utf-8")
        self.plan["evidence"] = {"prior_art": {**art, "use": "fulltext", "level": "全文"}}
        self.ind["features"][0]["formula_index"] = 0
        self.save()
        plan = self.case / "formula_plan.yaml"
        plan.write_text("equations: [{source_ref: 原件式一, math_review: 量纲一致}]", encoding="utf-8")
        row = {"index": 0, "numeric_status": "ok", "allowed_uses": ["discussion"], "origin": "source",
               "transcription_verified": True, "confirmation_status": "pending", "case_support_ref": "记录A"}
        snapshot = {"ok": True, "disclosure": self.draft.stem, "plan": plan.name,
                    "plan_sha256": hashlib.sha256(plan.read_bytes()).hexdigest(), "equation_checks": [row]}
        self.draft.with_suffix(".formula-check.json").write_text(json.dumps(snapshot), encoding="utf-8")
        data = self.data()
        checks = "".join(c["text"] for c in data["checks"])
        for phrase in ("公布摘要", "仅转述实读范围", "原件式一", "量纲一致", "记录A", "代算：相符", "发明人：待确认",
                       "不得用于权要"):
            self.assertIn(phrase, checks)
        self.assertNotIn("实读：全文", checks)
        self.assertTrue({"CLAIM_FORMULA", "D1_VERSION"} <= {i["code"] for i in data["issues"]})
        plan.write_text("equations: []", encoding="utf-8")
        self.assertNotIn("量纲一致", json.dumps(self.data(), ensure_ascii=False))

    def test_figures_manual_fields_and_broken_figures(self):
        self.claims.write_text("1. 一种方法，其特征在于，包括以下步骤：步骤一，触发重排。", encoding="utf-8")
        (self.root / "说明书摘要.md").write_text("优" * 310, encoding="utf-8")
        (self.root / "figures").mkdir()
        figures = self.root / "figures/invention_figures.yaml"
        figures.write_text("figures: [{fig: 1, kind: flowchart, nodes: [{label: '步骤一，不触发重排'}]}]", encoding="utf-8")
        (self.root / "件号登记表.yaml").write_text("parts: [{id: '7', name: 卡盘, claims: [1]}]", encoding="utf-8")
        (self.root / "问题清单.md").write_text(
            "| 权项 | 特征 | 问题 | 可能影响 | 补件动作 | 确认人 |\n|---|---|---|---|---|---|\n"
            "| 1 | F2 | 缺阈值 | 范围变化 | 索取日志 | 发明人 |\n", encoding="utf-8")
        (self.root / "对照表.md").write_text("人工核定：参见实施例三。", encoding="utf-8")
        write_review(self.root, check_claim_support(self.root))
        data = self.data()
        manual, = [i for i in data["issues"] if i["code"] == "MANUAL"]
        self.assertEqual((manual["claim"], manual["feature"], manual["impact"], manual["action"]),
                         (1, "F2", "范围变化", "索取日志"))
        self.assertIn("实施例三", str(data["checks"]))
        self.assertTrue({"STEP_RISK", "ABSTRACT_TOO_LONG", "CLAIM_MARK_MISSING"} <= {i["code"] for i in data["issues"]})
        figures.write_text("figures: [", encoding="utf-8")
        self.assertTrue(any(i["code"] == "CROSS_INCOMPLETE" for i in self.data()["issues"]))

    def test_design_without_plan_does_not_import_claim_checks(self):
        self.plan_path.unlink()
        (self.root / "简要说明.md").write_text("产品名称：杯子。", encoding="utf-8")
        rows = [{"kind": "漏视", "item": "左视图", "verdict": "不合格", "note": "无原图"},
                {"kind": "虚线不一致", "item": "主视图", "verdict": "待核", "note": "未锁定实线/虚线范围"}]
        (self.root / "视图检查清单.md").write_text(render_checklist(rows), encoding="utf-8")
        data = self.data()
        self.assertTrue(data["design"])
        self.assertEqual(data["claims"], [])
        self.assertEqual([i["level"] for i in data["issues"] if i["code"] == "DESIGN_VIEW"], ["error", "warning"])
        self.assertIn("杯子", str(data["checks"]))
        self.assertNotIn("权要", str(data))
        self.assertNotIn("D1", str(data))


if __name__ == "__main__":
    unittest.main()
