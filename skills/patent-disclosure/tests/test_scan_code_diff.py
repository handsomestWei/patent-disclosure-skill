# -*- coding: utf-8 -*-
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from scan_code_diff import scan  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


class ScanCodeDiffTests(unittest.TestCase):
    def test_scan_lists_changed_mechanism_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _git(repo, "init")
            _git(repo, "config", "user.email", "dev@example.com")
            _git(repo, "config", "user.name", "dev")
            (repo / "control.py").write_text("THRESHOLD = 1\n", encoding="utf-8")
            _git(repo, "add", "control.py")
            _git(repo, "commit", "-m", "init")
            (repo / "control.py").write_text("THRESHOLD = 1\n\ndef trigger(distance, rate):\n    return distance and rate\n", encoding="utf-8")
            _git(repo, "add", "control.py")
            _git(repo, "commit", "-m", "require both distance and rate")
            payload = scan(repo, rev_from="HEAD~1", rev_to="HEAD")
            self.assertEqual(payload["commit_count"], 1)
            self.assertIn("control.py", payload["files"])
            self.assertIn("新颖性", payload["note"])


if __name__ == "__main__":
    unittest.main()
