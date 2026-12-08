# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from cnipa_http import parse_column


class ParseColumnTest(unittest.TestCase):
    def test_col99_snippet(self) -> None:
        html = (Path(__file__).parent / "fixtures" / "col99_snippet.html").read_text(encoding="utf-8")
        parsed = parse_column(html, "https://www.cnipa.gov.cn/col/col99/index.html")
        self.assertEqual(parsed["total_record"], 88)
        self.assertEqual(parsed["unitid"], "4186")
        self.assertEqual(len(parsed["items"]), 2)
        self.assertEqual(parsed["items"][0]["date"], "2026-07-30")
        self.assertIn("85", parsed["items"][0]["title"])
        self.assertTrue(parsed["items"][1]["url"].endswith("art_99_202568.html"))


if __name__ == "__main__":
    unittest.main()
