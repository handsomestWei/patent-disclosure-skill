# -*- coding: utf-8 -*-
"""对照导出脚本是对照包副本，必须保持一致。"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

OA_TOOLS = Path(__file__).resolve().parents[1] / "tools"
CHART_TOOLS = Path(__file__).resolve().parents[2] / "patent-chart" / "tools"
COPIED = ("emit_chart.py", "chart_refs.py", "highlights.py", "write_intake.py")
HTML = ("chart_view.html", "chart_view.css", "chart_view.js")


class ChartToolsSyncTests(unittest.TestCase):
    @unittest.skipUnless(CHART_TOOLS.is_dir(), "独立分发时没有对照包可供比对")
    def test_copied_files_match_chart_package(self) -> None:
        for name in COPIED:
            src = CHART_TOOLS / name
            dst = OA_TOOLS / name
            self.assertTrue(src.is_file(), f"缺少对照包 {name}")
            self.assertTrue(dst.is_file(), f"缺少本包副本 {name}")
            self.assertEqual(
                src.read_bytes(),
                dst.read_bytes(),
                f"{name} 与 skills/patent-chart/tools/ 不一致，请拷贝覆盖",
            )
        for name in HTML:
            src = CHART_TOOLS / "html" / name
            dst = OA_TOOLS / "html" / name
            self.assertTrue(src.is_file(), f"缺少对照包 html/{name}")
            self.assertTrue(dst.is_file(), f"缺少本包副本 html/{name}")
            self.assertEqual(
                src.read_bytes(),
                dst.read_bytes(),
                f"html/{name} 与 skills/patent-chart/tools/html/ 不一致，请拷贝覆盖",
            )
        self.assertFalse((OA_TOOLS / "xlsx_minimal.py").exists(), "xlsx_minimal.py 已废弃，请删除本包副本")

    def test_oa_cli_keeps_bad_quote_and_missing_cell_pending(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            session = Path(tmp)
            desc = session / "description_paragraphs.json"
            desc.write_text(json.dumps({"pub_number": "CN123456A", "paragraphs": {"0001": "壳体设有端盖。"}}), encoding="utf-8")
            payload = {
                "scene": "oa",
                "features": [{"feature_id": f"F{i}", "claim_no": 1, "text": t}
                             for i, t in enumerate(("端盖", "密封圈", "冷却腔"), 1)],
                "columns": [{"id": "D1", "pub_number": "CN123456A", "path": str(desc)}],
                "cells": [{"feature_id": f"F{i}", "column_id": "D1", "verification": "已核",
                           "strength": "强", "desc_para": "0001", "quote": t}
                          for i, t in enumerate(("端盖", "密封圈"), 1)],
                "rejections": [{"item": "第1条", "feature_ids": ["F1", "F2", "F3"], "column_ids": ["D1"]}],
            }
            src = session / "payload.json"
            src.write_text(json.dumps(payload), encoding="utf-8")
            subprocess.run(
                [sys.executable, "-B", str(OA_TOOLS / "emit_chart.py"), "--offline", "--json", str(src), "--into", tmp],
                cwd=tmp, check=True, capture_output=True,
            )
            chart = json.loads((session / "chart.json").read_text(encoding="utf-8"))
            html = next(session.glob("对照表-审查答复-*.html")).read_text(encoding="utf-8")
            self.assertNotIn("已核对照原文", html)
            match = re.search(r'<script id="chart-data" type="application/json">(.*?)</script>', html, re.S)
            self.assertIsNotNone(match)
            view = json.loads(match.group(1))
            self.assertEqual([c["strength"] for c in chart["cells"]], ["强", "待核", "待核"])
            for cell in chart["cells"]:
                shown = view["cells"][cell["feature_id"] + "|D1"]
                self.assertEqual((shown["s"], shown["verification"]), (cell["strength"], cell["verification"]))
            self.assertEqual(view["rejections"][0]["item"], "第1条")


if __name__ == "__main__":
    if sys.argv[1:] == ["--sync"]:
        for name in (*COPIED, *(f"html/{name}" for name in HTML)):
            shutil.copyfile(CHART_TOOLS / name, OA_TOOLS / name)
    else:
        unittest.main()
