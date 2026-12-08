# -*- coding: utf-8 -*-
"""用户自备交底 Word → 本包 Markdown；docx_to_md.py 与交底包逐字节一致。"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
DISCLOSURE = PKG.parent / "patent-disclosure"
TOOLS = PKG / "tools"


class DocxSyncTests(unittest.TestCase):
    @unittest.skipUnless((DISCLOSURE / "tools" / "docx_to_md.py").is_file(), "交底包不在同一仓库")
    def test_docx_to_md_matches_disclosure(self) -> None:
        src = DISCLOSURE / "tools" / "docx_to_md.py"
        dst = TOOLS / "docx_to_md.py"
        self.assertEqual(src.read_bytes(), dst.read_bytes())


class ImportCoreDocxTests(unittest.TestCase):
    def test_rejects_old_doc(self) -> None:
        import io
        import sys

        sys.path.insert(0, str(TOOLS))
        import import_core_docx as m  # noqa: E402

        with tempfile.TemporaryDirectory() as td:
            fake = Path(td) / "a.doc"
            fake.write_bytes(b"x")
            out = Path(td) / "a.md"
            buf = io.StringIO()
            old = sys.stdout
            sys.stdout = buf
            try:
                code = m.main(["-i", str(fake), "-o", str(out)])
            finally:
                sys.stdout = old
        self.assertEqual(code, 2)
        self.assertIn("LAYOUT_DOCX_ERROR:", buf.getvalue())

    def test_converts_minimal_docx(self) -> None:
        try:
            import mammoth  # noqa: F401
            from docx import Document
        except ImportError:
            self.skipTest("mammoth 或 python-docx 未安装")
        import io
        import sys

        sys.path.insert(0, str(TOOLS))
        import import_core_docx as m  # noqa: E402

        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "交底.docx"
            doc = Document()
            doc.add_heading("一种滤芯快拆座", level=1)
            doc.add_paragraph("第五章 本发明的滤芯插入后由卡扣定位，到位后轴向压紧密封圈。")
            doc.save(src)
            out = Path(td) / "交底.md"
            buf = io.StringIO()
            old = sys.stdout
            sys.stdout = buf
            try:
                code = m.main(["-i", str(src), "-o", str(out)])
            finally:
                sys.stdout = old
            printed = buf.getvalue()
            self.assertEqual(code, 0, printed)
            self.assertIn("LAYOUT_DOCX_MD:", printed)
            self.assertIn("LAYOUT_DOCX_MEDIA:", printed)
            text = out.read_text(encoding="utf-8")
            self.assertIn("卡扣定位", text)
            self.assertGreater(len(text), 40)


if __name__ == "__main__":
    unittest.main()
