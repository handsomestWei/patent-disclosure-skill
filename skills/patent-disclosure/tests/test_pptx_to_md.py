"""PowerPoint tables should remain usable Markdown tables after extraction."""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from pptx_to_md import _run, _shape_text


def presentation_with_table():
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    shape = slide.shapes.add_table(2, 2, Inches(1), Inches(1), Inches(5), Inches(2))
    shape.table.cell(0, 0).text = "项目"
    shape.table.cell(0, 1).text = "技术说明"
    shape.table.cell(1, 0).text = "A | B"
    shape.table.cell(1, 1).text = "第一行\n第二行"
    return presentation, shape


class PptxTableTests(unittest.TestCase):
    def test_table_has_header_separator_and_escapes_cell_pipes(self):
        _, shape = presentation_with_table()
        self.assertEqual(
            _shape_text(shape),
            "| 项目 | 技术说明 |\n| --- | --- |\n| A \\| B | 第一行 第二行 |",
        )

    def test_conversion_preserves_table_structure(self):
        presentation, _ = presentation_with_table()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output = root / "material.pptx", root / "material.md"
            presentation.save(source)
            with contextlib.redirect_stdout(io.StringIO()):
                code = _run(source, output, None)
            self.assertEqual(code, 0)
            text = output.read_text(encoding="utf-8")
            self.assertIn("| 项目 | 技术说明 |\n| --- | --- |\n", text)
            self.assertIn("| A \\| B | 第一行 第二行 |", text)


if __name__ == "__main__":
    unittest.main()
