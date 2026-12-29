# -*- coding: utf-8 -*-
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE.parent / "tools"))

import _fixtures as fx  # noqa: E402
import yaml  # noqa: E402
from emit_briefs import main, render_brief, write_briefs  # noqa: E402
from route_lib import build_model  # noqa: E402

STAMP = "2026-12-06 10:00"


def _brief(bundle: dict, nid: str) -> str:
    model = build_model(bundle)
    node = next(n for n in model["nodes"] if n["id"] == nid)
    return render_brief(model, bundle["family"], node, generated=STAMP)


class BriefContentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bundle = fx.running_example()

    def test_core_brief(self) -> None:
        self.bundle["design_around"]["features"][0]["qualified_id"] = "A:claims:v1:C1:F1"
        text = _brief(self.bundle, "C1")
        for needle in (
            "**C1**（核心）", "核心件 | `outputs/快拆滤芯座/快拆滤芯座_20261206090000.md`",
            "**F1** 卡扣与导向筋共同对滤芯周向定位", "**K1** 导向筋沿周向均布至少三条 —— 挡 R2",
            "  - **K2** 导向筋的自由端设导入斜面", "从核心件拿掉", "到位检测 → P2（转为外围）",
            "**R3 筋槽互换**", "由 核心独权 挡", "另存新时间戳", "第五章只留上面的独权必要特征",
            "**m1 × e1**", "检索词「卡扣 滤芯 快拆 密封」，候选 9，已核同篇关联 1 篇",
            "CN210000001U [0012]：按动卡扣", "A:claims:v1:C1:F1",
        ):
            self.assertIn(needle, text)
        self.assertNotIn("与核心的差异", text)
        self.assertIn("不自动进入申请文件或案卷", text)
        self.assertIn("记回 `family.yaml`", text)

    def test_satellite_brief(self) -> None:
        text = _brief(self.bundle, "P1")
        for needle in (
            "**P1**（外围 · 替代实现）", "与核心的差异", "核心用卡扣快拆；本件用螺纹旋紧",
            "类别写法：**替代实现**", "**R1 螺纹旋紧**", "由 本件 挡", "技术方案要真的覆盖上面列出的绕行路线",
            "不把核心的必要特征再写一遍", "查新只搜本件的必要特征",
        ):
            self.assertIn(needle, text)
        self.assertNotIn("独权必要特征", text)

    def test_satellite_without_routes_says_so(self) -> None:
        text = _brief(self.bundle, "P2")
        self.assertIn("延伸保护，不对应具体绕行路线", text)
        self.assertIn("为何先放下", text)

    def test_disclosure_md_is_reported(self) -> None:
        bundle = copy.deepcopy(self.bundle)
        bundle["family"]["nodes"][1]["disclosure_md"] = "outputs/快拆滤芯座/filter-seat_P1_1.md"
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), bundle)
            result = write_briefs(d, generated=STAMP)
            index = (d / "briefs" / "INDEX.md").read_text(encoding="utf-8")
        self.assertEqual(result["items"][1]["disclosure_md"], "outputs/快拆滤芯座/filter-seat_P1_1.md")
        self.assertIn("| 未出稿 |", index)
        self.assertIn("`outputs/快拆滤芯座/filter-seat_P1_1.md` |", index)


class WriteBriefsTests(unittest.TestCase):
    def test_only_this_round_and_paths_relative_to_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cwd = os.getcwd()
            os.chdir(td)
            try:
                d = fx.write_bundle(Path(td), fx.running_example())
                result = write_briefs(d, generated=STAMP)
            finally:
                os.chdir(cwd)
            self.assertEqual([it["id"] for it in result["items"]], ["C1", "P1"])
            self.assertEqual(result["items"][0]["path"], "fence/briefs/C1.md")
            self.assertEqual(result["dir"], "fence/briefs")
            names = sorted(p.name for p in (d / "briefs").iterdir())
            self.assertEqual(names, ["C1.md", "INDEX.md", "P1.md"])
            index = (d / "briefs" / "INDEX.md").read_text(encoding="utf-8")
            self.assertIn("| C1 | 核心 | 发明 | `fence/briefs/C1.md` | 未出稿 |", index)

    def test_stale_brief_of_demoted_node_is_removed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), fx.running_example())
            write_briefs(d, generated=STAMP)
            keep = d / "briefs" / "NOT_A_NODE.md"
            keep.write_text("别人的文件", encoding="utf-8")
            fam = yaml.safe_load((d / "family.yaml").read_text(encoding="utf-8"))
            next(n for n in fam["nodes"] if n["id"] == "P1").update(batch="next", trigger="补图后")
            (d / "family.yaml").write_text(yaml.safe_dump(fam, allow_unicode=True, sort_keys=False), encoding="utf-8")
            result = write_briefs(d, generated=STAMP)
            self.assertFalse((d / "briefs" / "P1.md").exists())
            self.assertTrue(keep.is_file())
            self.assertEqual(result["removed"], ["P1"])
            self.assertEqual([it["id"] for it in result["items"]], ["C1"])

    def test_refuses_when_nothing_to_write(self) -> None:
        bundle = fx.as_granted(fx.running_example())
        next(n for n in bundle["family"]["nodes"] if n["id"] == "P1").update(batch="next", trigger="t")
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), bundle)
            with self.assertRaises(ValueError):
                write_briefs(d)
            buf = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
                code = main(["--dir", str(d)])
        self.assertEqual(code, 2)
        self.assertIn("BRIEFS_ERROR:", err.getvalue())

    def test_refuses_invalid_bundle(self) -> None:
        bundle = fx.running_example()
        bundle["family"]["nodes"][1]["blocks"] = ["R9"]
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), bundle)
            with self.assertRaises(ValueError):
                write_briefs(d)

    def test_no_briefs_on_unsubstantiated_sparse_or_missing_matrix(self) -> None:
        bundle = fx.running_example()
        bundle["matrix"]["cells"][0].pop("relations")
        for matrix in (bundle["matrix"], {}):
            with tempfile.TemporaryDirectory() as td:
                d = fx.write_bundle(Path(td), dict(bundle, matrix=matrix))
                with self.assertRaises(ValueError):
                    write_briefs(d)
                self.assertFalse((d / "briefs").exists())

    def test_lamp_example_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), fx.lamp_example())
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = main(["--dir", str(d), "--generated", STAMP])
            out = buf.getvalue()
            self.assertEqual(code, 0, out)
            self.assertIn("BRIEFS_OK:4", out)
            payload = json.loads(out.split("BRIEFS_JSON:", 1)[1].splitlines()[0])
            self.assertEqual([it["id"] for it in payload["items"]], ["C1", "P1", "P2", "P3"])
            self.assertEqual([it["n_class"] for it in payload["items"]], [None, "improve", "improve", "alternative"])
            core = (d / "briefs" / "C1.md").read_text(encoding="utf-8")
            self.assertIn("  - **K4** 碟簧对合叠置", core)
            self.assertIn("双电机同侧 → P2（转为外围）", core)
            p3 = (d / "briefs" / "P3.md").read_text(encoding="utf-8")
            self.assertIn("**R2 双关节改拓扑**", p3)
            self.assertIn("由 本件 挡", p3)


if __name__ == "__main__":
    unittest.main()
