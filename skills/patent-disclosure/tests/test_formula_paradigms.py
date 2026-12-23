"""公式范式加载与 formula_plan 校验。"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import yaml

SHARED_PKG = Path(__file__).resolve().parents[1]
SHARED = SHARED_PKG / "tools"
ROOT = SHARED_PKG.parent.parent if SHARED_PKG.parent.name == "skills" else SHARED_PKG.parent
sys.path.insert(0, str(SHARED))

from check_formula_plan import check_plan, equation_verified
from formula_paradigms import load_paradigms, paradigm_by_id


class FormulaParadigmsTests(unittest.TestCase):
    def test_default_library_rich(self):
        cfg = load_paradigms()
        self.assertGreaterEqual(len(cfg["paradigms"]), 15)
        self.assertTrue(paradigm_by_id(cfg, "weighted_sum"))
        self.assertTrue(paradigm_by_id(cfg, "dual_threshold"))
        self.assertTrue(paradigm_by_id(cfg, "stoichiometric_reaction"))
        self.assertTrue(cfg.get("combos"))

    def test_case_override_merges(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "formula_paradigms.yaml"
            p.write_text(
                "version: 1\nparadigms:\n"
                "  - id: my_custom\n    name_zh: 自定义\n"
                "    when_zh: 测试\n    latex: 's = x'\n    notes_zh: ''\n",
                encoding="utf-8",
            )
            cfg = load_paradigms(td)
            self.assertTrue(paradigm_by_id(cfg, "weighted_sum"))
            self.assertTrue(paradigm_by_id(cfg, "my_custom"))

    def test_check_plan_ok_and_forbid_tilde(self):
        plan_ok = {
            "paradigm_ids": ["weighted_sum", "dual_threshold"],
            "plain_zh": "匹配分加权后按双条件触发",
            "equations": [
                {
                    "tag": 1,
                    "paradigm_id": "weighted_sum",
                    "latex": r"s = \alpha x + \beta y",
                    "role": "score",
                }
            ],
            "numeric_example": {"given": {"x": 1, "y": 1}, "result": {"s": 1}},
        }
        r = check_plan(plan_ok)
        self.assertTrue(r["ok"], r)

        plan_bad = {
            "paradigm_ids": ["weighted_sum"],
            "equations": [
                {
                    "tag": 1,
                    "paradigm_id": "weighted_sum",
                    "latex": r"s = \tilde{a}",
                    "role": "score",
                }
            ],
            "numeric_example": {"given": {"a": 1}, "result": {"s": 1}},
        }
        r2 = check_plan(plan_bad)
        self.assertFalse(r2["ok"])
        self.assertTrue(any("tilde" in e for e in r2["errors"]))

    def test_source_plan_without_paradigm_ok(self) -> None:
        plan = {
            "plain_zh": "材料主式：状态转移",
            "equations": [
                {
                    "tag": 1,
                    "origin": "source",
                    "source_ref": "设计说明 式(3)",
                    "latex": r"x_{t+1} = A x_t + B u_t",
                    "role": "other",
                }
            ],
            "omitted": [
                {"ref": "论文 式(8)", "reason": "对照实验"},
            ],
        }
        r = check_plan(plan)
        self.assertTrue(r["ok"], r)
        self.assertFalse(any("paradigm_ids 为空" in e for e in r["errors"]))

    def test_source_accent_is_warning_not_error(self) -> None:
        plan = {
            "equations": [
                {
                    "tag": 1,
                    "origin": "source",
                    "source_ref": "原文 式(1)",
                    "latex": r"s = \tilde{a}",
                }
            ],
        }
        r = check_plan(plan)
        self.assertTrue(r["ok"], r)
        self.assertTrue(any("tilde" in w for w in r["warnings"]))

    def test_agent_still_requires_paradigm(self) -> None:
        plan = {
            "plain_zh": "补写打分",
            "equations": [
                {
                    "tag": 1,
                    "origin": "agent",
                    "latex": r"s = x + y",
                    "role": "score",
                }
            ],
            "numeric_example": {"given": {"x": 1, "y": 1}, "result": {"s": 2}},
        }
        r = check_plan(plan)
        self.assertFalse(r["ok"])
        self.assertTrue(any("agent" in e for e in r["errors"]))

    def test_pdf_text_defaults_unverified_warning(self) -> None:
        plan = {
            "plain_zh": "从 PDF 文本层抄的主式",
            "equations": [
                {
                    "tag": 1,
                    "origin": "source",
                    "source_kind": "pdf_text",
                    "source_ref": "方案.pdf 第 3 页",
                    "latex": r"s = \alpha x",
                }
            ],
        }
        r = check_plan(plan)
        self.assertTrue(r["ok"], r)
        self.assertTrue(any("verified=false" in w and "Fk" in w for w in r["warnings"]))

    def test_no_implicit_transcription(self) -> None:
        for kind in ("tex", "md", "word_text", "other"):
            self.assertIsNone(equation_verified({"source_ref": "式(1)"}, "source", kind))
        self.assertIsNone(equation_verified({}, "agent", ""))
        self.assertIsNone(equation_verified({"verified": True}, "agent", "tex"))
        self.assertIsNone(equation_verified({"verified": True}, "source", "tex"))
        self.assertFalse(equation_verified({}, "source", "pdf_text"))

    def test_invalid_source_kind_errors(self) -> None:
        plan = {
            "equations": [
                {
                    "tag": 1,
                    "origin": "source",
                    "source_kind": "omml",
                    "source_ref": "x",
                    "latex": r"s = x",
                }
            ],
        }
        r = check_plan(plan)
        self.assertFalse(r["ok"])
        self.assertTrue(any("source_kind" in e for e in r["errors"]))


class FormulaUseTests(unittest.TestCase):
    def setUp(self):
        self.agent = {
            "origin": "agent", "paradigm_id": "weighted_sum", "latex": "s = x + y",
            "revision": "r2", "case_support_ref": "设计说明 §3",
            "inventor_confirmation": {"status": "confirmed", "ref": "纪要 §4", "revision": "r2"},
            "math_review": "均无量纲，两个 0–1 相加不超过 2",
            "uses": ["embodiment", "fk", "claim"],
        }

    def check(self, eq):
        return check_plan({
            "equations": [eq],
            "numeric_example": {"given": {"x": 1, "y": 1}, "result": {"s": 2}},
        }, eval_numeric=True)

    def test_legacy_verification_does_not_authorize_facts(self):
        for extra, origin, transcription, uses in (
            ({"paradigm_id": "weighted_sum"}, "agent", None, ["discussion"]),
            ({"source_ref": "材料 式(1)"}, "source", True, ["disclosure"]),
            ({}, "source", None, ["discussion"]),
        ):
            r = self.check({"latex": "s = x + y", "verified": True, **extra})
            self.assertTrue(r["ok"], r)
            c = r["equation_checks"][0]
            self.assertEqual(c["origin"], origin)
            self.assertIs(c["transcription_verified"], transcription)
            self.assertEqual(c["numeric_status"], "ok")
            self.assertIsNone(c["case_support_ref"])
            self.assertNotEqual(c["confirmation_status"], "confirmed")
            self.assertEqual(c["allowed_uses"], uses)

    def test_agent_requires_both_evidence_and_versioned_confirmation(self):
        for change in (
            {"case_support_ref": ""}, {"math_review": ""}, {"revision": "r3"},
            {"case_support_ref": "待补"}, {"case_support_ref": True}, {"math_review": "未核"},
            {"inventor_confirmation": {"status": "pending"}},
            {"inventor_confirmation": {"status": "not_required"}},
            {"inventor_confirmation": {"status": "confirmed", "revision": "r2"}},
            {"transcription_verified": True}, {"uses": ["implemented"]},
            {"uses": "fk"}, {"uses": ["unknown"]},
        ):
            with self.subTest(change=change):
                r = self.check({**self.agent, **change})
                self.assertFalse(r["ok"], r)
                self.assertEqual(r["equation_checks"][0]["allowed_uses"], [])

    def test_confirmed_only_requested_uses_and_implementation_evidence(self):
        r = self.check(self.agent)
        self.assertTrue(r["ok"], r)
        c = r["equation_checks"][0]
        self.assertEqual(c["confirmation_status"], "confirmed")
        self.assertIsNone(c["transcription_verified"])
        self.assertEqual(c["allowed_uses"], self.agent["uses"])
        implemented = {**self.agent, "uses": ["implemented"], "implementation_ref": "测试报告 §2"}
        self.assertTrue(self.check(implemented)["ok"])

    def test_transcription_alone_only_allows_attributed_quote(self):
        eq = {"origin": "source", "source_ref": "外部论文 式(3)", "source_kind": "word_text",
              "latex": "s = x + y", "transcription_verified": True}
        self.assertEqual(self.check(eq)["equation_checks"][0]["allowed_uses"], ["disclosure"])
        for use in ("embodiment", "implemented", "fk", "claim"):
            self.assertFalse(self.check({**eq, "uses": [use]})["ok"], use)

    def test_derived_needs_checked_source_and_derivation(self):
        eq = {
            "origin": "derived", "latex": "s = x + y", "source_ref": "设计说明 §3",
            "derivation": "总量为两部分之和", "transcription_verified": True,
            "case_support_ref": "本案设计说明 §3", "math_review": "同量纲、非负数",
            "inventor_confirmation": {"status": "not_required"}, "uses": ["fk"],
        }
        self.assertTrue(self.check(eq)["ok"])
        for change in ({"source_ref": ""}, {"derivation": ""}, {"verified": False},
                       {"transcription_verified": False}, {"transcription_verified": "false"}):
            self.assertFalse(self.check({**eq, **change})["ok"], change)

    def test_documented_plan_runs_offline(self):
        schema = SHARED_PKG / "references" / "schemas" / "formula_plan.schema.yaml"
        example = schema.read_text(encoding="utf-8").split("```yaml", 1)[1].split("```", 1)[0]
        r = check_plan(yaml.safe_load(example), eval_numeric=True)
        self.assertTrue(r["ok"], r)
        checks = r["equation_checks"]
        self.assertEqual([c["numeric_status"] for c in checks], ["ok"] * 3)
        self.assertEqual(checks[-1]["allowed_uses"], ["discussion"])


if __name__ == "__main__":
    unittest.main()
