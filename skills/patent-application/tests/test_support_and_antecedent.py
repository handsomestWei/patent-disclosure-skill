# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
if str(PKG / "tools") not in sys.path:
    sys.path.insert(0, str(PKG / "tools"))

from audit_claims import audit, summarize
from check_support import _check_steps, audit_dir


class SaidAntecedentTests(unittest.TestCase):
    def test_said_without_first_mention_warns(self) -> None:
        text = (
            "1. 一种调度方法，其特征在于采集节点指标。\n"
            "2. 根据权利要求1所述的方法，其特征在于所述匹配分大于阈值。\n"
        )
        codes = [item.code for item in audit(text) if item.level == "WARNING"]
        self.assertIn("SAID_ANTECEDENT", codes)

    def test_said_after_introduce_passes(self) -> None:
        text = (
            "1. 一种调度方法，其特征在于计算匹配分。\n"
            "2. 根据权利要求1所述的方法，其特征在于所述匹配分大于阈值。\n"
        )
        codes = [item.code for item in audit(text) if item.code == "SAID_ANTECEDENT"]
        self.assertEqual(codes, [])


class StepAlignmentTests(unittest.TestCase):
    @staticmethod
    def flow(*labels: str) -> dict:
        return {
            "fig": 2, "kind": "flowchart", "abstract": True,
            "nodes": [
                {"id": f"step{i + 1}", "row": i, "col": 0, "shape": "rect", "label": label}
                for i, label in enumerate(labels)
            ],
        }

    def test_six_support_cases(self) -> None:
        cases = [
            ("步骤一，采集节点负载", ["步骤一，采集节点负载"], []),
            ("步骤一，采集节点负载", ["步骤一，采集节点的负载"], []),
            ("步骤一，触发重排", ["步骤一，不触发重排"], [("ERROR", "STEP_RISK")]),
            ("步骤一，触发重排", ["步骤一，停止派发"], [("WARNING", "STEP_REVIEW")]),
            ("S1，采集压力", ["步骤一，采集温度"], [("WARNING", "STEP_UNPARSED")]),
            ("步骤一，采集节点负载", ["步骤一，采集节点负载", "步骤二，停止派发"], [("ERROR", "STEP_MISMATCH")]),
        ]
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "figures").mkdir()
            (root / "说明书.md").write_text("图2为主流程。", encoding="utf-8")
            (root / "说明书摘要.md").write_text("摘要附图：图2。", encoding="utf-8")
            for claim, labels, expected in cases:
                with self.subTest(claim=claim, labels=labels):
                    (root / "权利要求书.md").write_text(f"1. 一种方法，包括以下步骤：{claim}。", encoding="utf-8")
                    (root / "figures" / "invention_figures.json").write_text(
                        json.dumps({"figures": [self.flow(*labels)]}), encoding="utf-8"
                    )
                    # 本组只提供图文，无申请计划；溯源缺失必须与图文结果分别报告。
                    all_findings = audit_dir(root)
                    self.assertEqual([f.level for f in all_findings if f.code == "CLAIM_PLAN"], ["ERROR"])
                    findings = [f for f in all_findings if f.code != "CLAIM_PLAN"]
                    self.assertEqual([(f.level, f.code) for f in findings], expected)
                    if claim.startswith("S1"):
                        self.assertIn("未能比较", findings[0].message)

    def test_explicit_limits_in_both_directions(self) -> None:
        prefix = "在接收到来自各工作节点的实时观测值并根据历史状态数据计算出本轮节点综合负载以后，\n"
        for a, b in (
            ("执行", "未执行"), ("触发重排", "禁止触发重排"), ("A且B", "A或B"),
            ("全部节点", "至少一个节点"), ("输入信号", "输出信号"),
            ("先采集再派发", "先派发再采集"), ("A→B", "B→A"), ("A>B", "B>A"),
            ("检测前", "检测后"), ("大于阈值", "不大于阈值"), ("不低于5", "低于5"),
            ("x>0.5", "x>=0.5"), ("x<-1", "x≤-1"), ("x≤0.5", "x≤0.6"), ("范围[0,1)", "范围[0,1]"),
            (prefix + "触发重排", prefix + "不触发重排"),
        ):
            for claim, label in ((a, b), (b, a)):
                with self.subTest(claim=claim, label=label):
                    findings = _check_steps(f"步骤一，{claim}", {"figures": [self.flow(f"步骤1，{label}")]})
                    self.assertEqual([(f.level, f.code) for f in findings], [("ERROR", "STEP_RISK")])

    def test_same_direction_wording_does_not_block(self) -> None:
        for a, b in (
            ("先采集再派发", "先采集后派发"), ("检测之前", "检测前"),
            ("A并且B", "A与B"), ("所有节点", "全部节点"), ("不低于5", "≥5"),
        ):
            with self.subTest(claim=a, label=b):
                findings = _check_steps(f"步骤一，{a}", {"figures": [self.flow(f"步骤一，{b}")]})
                self.assertEqual([(f.level, f.code) for f in findings], [("WARNING", "STEP_REVIEW")])

    def test_short_labels_and_references_are_not_new_steps(self) -> None:
        claim = "步骤一，采集节点负载；步骤二，基于步骤一的结果，在负载不低于阈值时触发重排。"
        flow = self.flow("步骤1，采集节点的负载", "步骤2，触发重排")
        findings = _check_steps(claim, {"figures": [flow]})
        self.assertEqual([(f.level, f.code) for f in findings], [("WARNING", "STEP_REVIEW")])
        self.assertIn("步骤2", findings[0].message)
        self.assertIn("比较", findings[0].message)
        self.assertNotIn("不同义", findings[0].message)

    def test_structure_errors_are_not_overwritten(self) -> None:
        first, second = "步骤一，采集", "步骤二，派发"
        claim = f"{first}；{second}"
        for text, labels in (
            (claim, (second, first)), (claim, (first, first, second)), (claim, (first,)),
            (claim, (first, "派发")), (claim, (first, "步骤二，")), (claim, (claim,)),
            (f"{first}；{first}；{second}", (first, second)),
            (f"{first}；步骤三，派发", (first, "步骤三，派发")),
            (f"{first}；S2，派发", (first, second)),
        ):
            with self.subTest(text=text, labels=labels):
                findings = _check_steps(text, {"figures": [self.flow(*labels)]})
                self.assertIn(("ERROR", "STEP_MISMATCH"), [(f.level, f.code) for f in findings])
        for key, value in (("id", "step1"), ("id", "step3"), ("id", ""), ("row", -1)):
            with self.subTest(key=key, value=value):
                flow = self.flow(first, second)
                flow["nodes"][1][key] = value
                findings = _check_steps(claim, {"figures": [flow]})
                self.assertIn(("ERROR", "STEP_MISMATCH"), [(f.level, f.code) for f in findings])

    def test_only_compare_the_main_flow(self) -> None:
        claim = "步骤一，触发重排"
        main, other = self.flow(claim), self.flow("步骤一，不触发重排")
        other.update(fig=3, abstract=False)
        self.assertEqual(_check_steps(claim, {"figures": [main, other]}), [])
        main["abstract"] = False
        for figures in ([main, other], [self.flow("S1，触发重排")], []):
            self.assertIn("未能比较", _check_steps(claim, {"figures": figures})[0].message)
        self.assertEqual(_check_steps("一种装置，包括采集模块。", {}), [])


class SupportCheckTests(unittest.TestCase):
    def test_step_review_and_abstract_length(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "figures").mkdir()
            (root / "权利要求书.md").write_text(
                "1. 一种方法，包括以下步骤：步骤一，采集；步骤二，打分。\n",
                encoding="utf-8",
            )
            (root / "说明书.md").write_text(
                "本发明涉及调度。图1为框图。图2为流程。采集模块用于采集。\n",
                encoding="utf-8",
            )
            (root / "说明书摘要.md").write_text("公开。" + "字" * 320, encoding="utf-8")
            (root / "figures" / "invention_figures.yaml").write_text(
                """
figures:
  - fig: 1
    kind: block_diagram
    columns:
      - id: a
        nodes:
          - {id: n1, label: 采集模块}
  - fig: 2
    kind: flowchart
    nodes:
      - {id: s1, label: "步骤一，采集"}
      - {id: s2, label: "步骤二，派发"}
""",
                encoding="utf-8",
            )
            findings = audit_dir(root)
            codes = {item.code for item in findings}
            self.assertIn("STEP_REVIEW", codes)
            self.assertIn("ABSTRACT_TOO_LONG", codes)

    def test_aligned_steps_pass_step_check(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "figures").mkdir()
            (root / "权利要求书.md").write_text(
                "1. 一种方法，包括以下步骤：步骤一，采集；步骤二，打分。\n",
                encoding="utf-8",
            )
            (root / "说明书.md").write_text(
                "图1为框图。图2为流程。采集模块用于采集。\n",
                encoding="utf-8",
            )
            (root / "说明书摘要.md").write_text(
                "本发明涉及调度。现有按队列派发不足。本发明通过采集与打分完成派发。",
                encoding="utf-8",
            )
            (root / "figures" / "invention_figures.yaml").write_text(
                """
figures:
  - fig: 1
    kind: block_diagram
    columns:
      - id: a
        nodes:
          - {id: n1, label: 采集模块}
  - fig: 2
    kind: flowchart
    abstract: true
    nodes:
      - {id: s1, label: "步骤一，采集"}
      - {id: s2, label: "步骤二，打分"}
""",
                encoding="utf-8",
            )
            codes = {item.code for item in audit_dir(root)}
            self.assertNotIn("STEP_MISMATCH", codes)
            self.assertNotIn("ABSTRACT_TOO_LONG", codes)
            self.assertNotIn("MODULE_MISSING_SPEC", codes)


if __name__ == "__main__":
    unittest.main()
