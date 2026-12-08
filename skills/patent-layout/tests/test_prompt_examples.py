# -*- coding: utf-8 -*-
"""prompts 里贯穿的示例必须是合法底稿；文档里写到的脚本路径必须真实存在。"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE.parent / "tools"))

import _fixtures as fx  # noqa: E402
from family_lib import validate_family  # noqa: E402
from layout_lib import validate_decompose, validate_design_around, validate_matrix  # noqa: E402
from route_lib import link_warnings, validate_links  # noqa: E402
from scorecard_lib import load_table, score_answers  # noqa: E402

PKG = _HERE.parent
DOCS = [
    PKG / "SKILL.md",
    PKG / "README.md",
    *sorted((PKG / "prompts").glob("*.md")),
    *sorted((PKG / "references").rglob("*.md")),
    PKG / "tools" / "README.md",
]
TOOL_PATH = re.compile(r"skills/patent-layout/tools/([A-Za-z0-9_./-]+\.(?:py|html|css|js|yaml))")


class PromptExampleTests(unittest.TestCase):
    def test_running_example_is_valid_and_coherent(self) -> None:
        b = fx.running_example()
        self.assertEqual(validate_decompose(b["decompose"]), [])
        self.assertEqual(validate_design_around(b["design_around"]), [])
        self.assertEqual(validate_matrix(b["matrix"]), [])
        self.assertEqual(validate_family(b["family"]), [])
        self.assertEqual(validate_links(b["family"], b["design_around"], b["matrix"]), [])
        self.assertEqual(link_warnings(b["family"]), [])
        r = score_answers(load_table(), b["scorecard"])
        self.assertTrue(r["open_fence"], r["reasons"])
        self.assertEqual(r["unscored"], ["E1", "E3"])

    def test_examples_use_every_new_class_and_move(self) -> None:
        b = fx.running_example()
        classes = {n.get("n_class") for n in b["family"]["nodes"] if n.get("role") == "satellite"}
        self.assertTrue({"alternative", "scenario", "chain"} <= classes)
        moves = {r["move"] for r in b["design_around"]["rows"]}
        self.assertIn("degrade", moves)
        batches = {n.get("batch") for n in b["family"]["nodes"]}
        self.assertEqual(batches, {"now", "next", "reserve"})


class DocReferenceTests(unittest.TestCase):
    def test_script_paths_exist(self) -> None:
        for doc in DOCS:
            for rel in TOOL_PATH.findall(doc.read_text(encoding="utf-8")):
                self.assertTrue((PKG / "tools" / rel).is_file(), f"{doc.name}: tools/{rel} 不存在")

    def test_prompt_order_is_complete(self) -> None:
        for name in ("guardrails", "intake", "decompose", "design_around", "matrix", "plan", "score", "dispatch", "delivery_confirm"):
            self.assertTrue((PKG / "prompts" / f"{name}.md").is_file(), name)
        skill = (PKG / "SKILL.md").read_text(encoding="utf-8")
        for section in ("## 用途", "## 何时用", "## 输入", "## 组合路由", "## 步骤", "## 护栏", "## 产出物"):
            self.assertIn(section, skill)
        table_rows = [l for l in skill.splitlines() if l.startswith("| ") and "prompts/" in l]
        self.assertEqual(len(table_rows), 8)

    def test_no_legacy_markdown_or_flags_in_prompts(self) -> None:
        for doc in (PKG / "prompts").glob("*.md"):
            text = doc.read_text(encoding="utf-8")
            self.assertNotIn("write_this_round", text, doc.name)
            self.assertNotIn("dependents_hint", text, doc.name)
            self.assertNotIn("专利布局.md", text, doc.name)
        guard = (PKG / "prompts" / "guardrails.md").read_text(encoding="utf-8")
        self.assertIn("不是价值评估", guard)

    def test_handoff_targets_exist_when_in_repo(self) -> None:
        skill = (PKG / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("skills/patent-reader/SKILL.md", skill)
        self.assertIn("布局派工", (PKG / "prompts" / "intake.md").read_text(encoding="utf-8"))
        for rel in ("skills/patent-reader/SKILL.md", "skills/patent-disclosure/SKILL.md"):
            target = PKG.parent.parent / rel
            if (PKG.parent.parent / "skills" / rel.split("/")[1]).is_dir():
                self.assertTrue(target.is_file(), rel)

    def test_machine_prefixes_documented(self) -> None:
        skill = (PKG / "SKILL.md").read_text(encoding="utf-8")
        for prefix in ("LAYOUT_OK:", "LAYOUT_ERROR:", "LAYOUT_WARN:", "LAYOUT_DOCX_MD:", "SCORECARD_OPEN:", "FENCE_HTML:", "BRIEFS_JSON:"):
            self.assertIn(prefix, skill)


if __name__ == "__main__":
    unittest.main()
