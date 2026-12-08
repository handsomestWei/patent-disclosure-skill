# -*- coding: utf-8 -*-
"""矩阵查密度用的检索脚本是交底包副本，必须保持一致（口径相同：一词一页）。"""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
DISCLOSURE = PKG.parent / "patent-disclosure"

CRAWL = (
    "cnipa_epub_search.py",
    "cnipa_epub_crawler.py",
    "cnipa_epub_nav.py",
    "cnipa_epub_parse.py",
    "cnipa_epub_wait.py",
    "cnipa_epub_wait.yaml",
    "requirements-cnipa.txt",
)
TOOLS = ("browser.py", "patent_type.py")


@unittest.skipUnless((DISCLOSURE / "tools").is_dir(), "交底包不在同一仓库，无法比对")
class CrawlSyncTests(unittest.TestCase):
    def test_copied_files_match_disclosure_package(self) -> None:
        for name in CRAWL:
            src = DISCLOSURE / "tools" / "crawl" / name
            dst = PKG / "tools" / "crawl" / name
            self.assertTrue(src.is_file(), f"缺少交底包 crawl/{name}")
            self.assertTrue(dst.is_file(), f"缺少本包副本 crawl/{name}")
            self.assertEqual(src.read_bytes(), dst.read_bytes(), f"crawl/{name} 与交底包不一致，请拷贝覆盖")
        for name in TOOLS:
            src = DISCLOSURE / "tools" / name
            dst = PKG / "tools" / name
            self.assertTrue(src.is_file(), f"缺少交底包 {name}")
            self.assertTrue(dst.is_file(), f"缺少本包副本 {name}")
            self.assertEqual(src.read_bytes(), dst.read_bytes(), f"{name} 与交底包不一致，请拷贝覆盖")


class CrawlImportTests(unittest.TestCase):
    def test_search_entry_resolves_modules_from_own_package(self) -> None:
        """在子进程里导入，避免同进程其它包的同名模块串台。"""
        crawl = PKG / "tools" / "crawl"
        tools = PKG / "tools"
        code = (
            "import sys\n"
            f"sys.path.insert(0, {str(crawl)!r})\n"
            f"sys.path.insert(0, {str(tools)!r})\n"
            "import cnipa_epub_search, cnipa_epub_wait, patent_type, stdio_utf8\n"
            "print(cnipa_epub_search.__file__)\n"
            "print(cnipa_epub_wait.__file__)\n"
            "print(patent_type.__file__)\n"
            "print(stdio_utf8.__file__)\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        files = [Path(line.strip()).resolve() for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(files), 4)
        for path in files:
            self.assertEqual(path.parents[1] if path.parent.name == "crawl" else path.parent, tools.resolve(), path)

    def test_no_terms_prints_usage_without_touching_the_site(self) -> None:
        """这份脚本没有 --help（会被当成检索词去公布站）；无参数才只打印用法。"""
        proc = subprocess.run(
            [sys.executable, str(PKG / "tools" / "crawl" / "cnipa_epub_search.py")],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("usage:", proc.stderr)
        self.assertNotIn("EPUB_PROGRESS", proc.stderr)


if __name__ == "__main__":
    unittest.main()
