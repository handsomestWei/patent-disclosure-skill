# -*- coding: utf-8 -*-
from __future__ import annotations

import contextlib
import copy
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE.parent / "tools"))

import _fixtures as fx  # noqa: E402
import yaml  # noqa: E402
from check_scorecard import main as check_main  # noqa: E402
from scorecard_lib import (  # noqa: E402
    DEFAULT_TABLE,
    _load_yaml,
    gate_rows,
    load_table,
    resolve_table_path,
    score_answers,
    tier_of,
)


def _answers(overrides: dict | None = None) -> dict:
    items = {
        "L1": {"score": 2, "evidence": "第五章必要特征与 3.4 步骤对应"},
        "L2": {"score": 2, "evidence": "第三与第五章逐条可指"},
        "L3": {"score": 2, "evidence": "1.1 最接近文献区别在卡扣顺序"},
        "L4": {"score": 2, "evidence": "独权一层，优选在实施例"},
        "T1": {"score": 2, "evidence": "替换外壳仍须用到锁合机构"},
        "T2": {"score": 2, "evidence": "主路径可实施"},
        "T3": {"score": 2, "evidence": "与对比文件结构关系不同"},
        "E1": {"score": None, "evidence": "材料未写寿命"},
        "E2": {"score": None, "evidence": "材料未写竞品"},
        "E3": {"score": None, "evidence": "无许可事实"},
        "F1": {"score": 2, "evidence": "锁合机构与外观轮廓可分件"},
        "F2": {"score": 2, "evidence": "P1 n_class=improve"},
        "F3": {"score": 2, "evidence": "结构图已有铰链局部"},
    }
    if overrides:
        items.update(overrides)
    return {"scorecard_id": "gbt42748_fence", "disclosure_md": "x.md", "items": items}


class ScorecardTests(unittest.TestCase):
    def test_table_loads(self) -> None:
        table = load_table()
        self.assertEqual(table["id"], "gbt42748_fence")
        self.assertGreaterEqual(len(table["items"]), 10)
        # 默认表必须是本包自己的那一份，不是交底包的。
        self.assertEqual(DEFAULT_TABLE.parents[2].name, "patent-layout")

    def test_open_when_satellite_and_material(self) -> None:
        r = score_answers(load_table(), _answers())
        self.assertTrue(r["open_fence"], r["reasons"])
        self.assertEqual(tier_of(r), "open")

    def test_closed_when_no_independent_satellite(self) -> None:
        r = score_answers(load_table(), _answers({"F1": {"score": 0, "evidence": "拆不开"}, "F2": {"score": 0, "evidence": "无分类"}, "F3": {"score": 1, "evidence": "只有口号"}}))
        self.assertFalse(r["open_fence"])
        self.assertEqual(tier_of(r), "closed")
        self.assertTrue(any("F1" in x for x in r["reasons"]))

    def test_borderline(self) -> None:
        r = score_answers(load_table(), _answers({"F1": {"score": 0, "evidence": "拆不开"}}))
        self.assertFalse(r["open_fence"])
        self.assertEqual(tier_of(r), "borderline")

    def test_search_unscored_does_not_block(self) -> None:
        r = score_answers(load_table(), _answers({"L3": {"score": None, "evidence": "未查新"}}))
        self.assertTrue(r["open_fence"], r["reasons"])

    def test_positive_needs_evidence(self) -> None:
        with self.assertRaises(ValueError):
            score_answers(load_table(), _answers({"F1": {"score": 2, "evidence": ""}}))

    def test_gate_rows_follow_thresholds(self) -> None:
        answers = _answers({"F3": {"score": None, "evidence": "材料不足"}})
        r = score_answers(load_table(), answers)
        rows = gate_rows(load_table(), answers, r)
        self.assertEqual([g["label"] for g in rows][:3], ["围栏合计 ≥ 4", "F1 = 2（至少一篇可独立外围）", "F3 = 2（材料撑得住外围）"])
        self.assertEqual([g["ok"] for g in rows], [True, True, False, True, True])
        self.assertEqual(rows[2]["value"], "未决")

    def test_env_override_and_legacy_name(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            custom = Path(td) / "table.yaml"
            table = copy.deepcopy(_load_yaml(DEFAULT_TABLE))
            table["id"] = "custom_fence"
            custom.write_text(yaml.safe_dump(table, allow_unicode=True), encoding="utf-8")
            with patch.dict(os.environ, {"PATENT_LAYOUT_SCORECARD": str(custom)}):
                self.assertEqual(load_table()["id"], "custom_fence")
            with patch.dict(os.environ, {"PATENT_DISCLOSURE_SCORECARD": str(custom)}):
                self.assertEqual(load_table()["id"], "custom_fence")

    def test_case_dir_overlay_wins(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            custom = Path(td) / "fence" / "fence_scorecard.yaml"
            table = copy.deepcopy(_load_yaml(DEFAULT_TABLE))
            table["id"] = "case_fence"
            custom.parent.mkdir(parents=True)
            custom.write_text(yaml.safe_dump(table, allow_unicode=True), encoding="utf-8")
            self.assertEqual(resolve_table_path(td), custom)
            self.assertEqual(load_table(td)["id"], "case_fence")
            self.assertEqual(load_table()["id"], "gbt42748_fence")

    def test_cli_table_and_answers(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(check_main(["--table"]), 0)
        self.assertIn("SCORECARD_OK:1", buf.getvalue())
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "scorecard.yaml"
            path.write_text(yaml.safe_dump(_answers(), allow_unicode=True), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = check_main(["-i", str(path)])
        self.assertEqual(code, 0)
        self.assertIn("SCORECARD_OPEN:1", buf.getvalue())
        self.assertIn("SCORECARD_GATES:", buf.getvalue())

    def test_cli_rejects_mismatched_table_id(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "scorecard.yaml"
            answers = _answers()
            answers["scorecard_id"] = "other"
            path.write_text(yaml.safe_dump(answers, allow_unicode=True), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = check_main(["-i", str(path)])
        self.assertEqual(code, 2)
        self.assertIn("SCORECARD_ERROR", buf.getvalue())

    def test_example_answer_opens(self) -> None:
        r = score_answers(load_table(), fx.running_example()["scorecard"])
        self.assertTrue(r["open_fence"], r["reasons"])
        r = score_answers(load_table(), fx.lamp_example()["scorecard"])
        self.assertTrue(r["open_fence"], r["reasons"])


if __name__ == "__main__":
    unittest.main()
