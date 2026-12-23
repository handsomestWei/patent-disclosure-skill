"""逐特征溯源从文档示例一直检查到实际导出。"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from docx import Document

PKG = Path(__file__).resolve().parents[1]
TOOLS = PKG / "tools"
sys.path.insert(0, str(TOOLS))

from check_claim_support import check_claim_support, source_index, write_review
from check_support import audit_dir
from emit_application_docx import emit_one


class ClaimSupportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name) / "交底 材料"
        self.app = Path(tmp.name) / "申请"
        self.case.mkdir()
        self.app.mkdir()
        schema = (PKG / "references/schemas/application_plan.schema.yaml").read_text(encoding="utf-8")
        sample = schema.split("### 示例：交底原文", 1)[1]
        disclosure, claims, plan = re.findall(r"```(?:text|yaml)\n(.*?)```", sample, re.S)
        self.plan = yaml.safe_load(plan)
        self.plan["case_dir"] = str(self.case)
        self.draft = self.case / self.plan["disclosure"]
        self.draft.write_text(disclosure, encoding="utf-8")
        self.claims = self.app / "权利要求书.md"
        self.claims.write_text(claims, encoding="utf-8")
        (self.app / "说明书.md").write_text("技术领域\n散热装置。", encoding="utf-8")
        self.source = self.plan["claim_support"]["sources"][0]
        self.source["sha256"] = hashlib.sha256(self.draft.read_bytes()).hexdigest()
        self.ind = self.plan["claim_tree"]["independent"][0]
        self.dep = self.plan["claim_tree"]["dependents"][0]
        self.feature = self.dep["features"][0]
        self.plan_file = self.app / "application_plan.yaml"
        self.save()

    def save(self):
        self.plan_file.write_text(yaml.safe_dump(self.plan, allow_unicode=True), encoding="utf-8")

    def errors(self):
        self.save()
        return {f.code for f in check_claim_support(self.app).findings if f.level == "ERROR"}

    def run_tool(self, script, *args):
        return subprocess.run(
            [sys.executable, "-B", str(TOOLS / script), *map(str, args)],
            encoding="utf-8", capture_output=True, timeout=30,
        )

    def test_documented_plan_cli_reports_and_clean_word(self):
        index = self.run_tool("check_claim_support.py", "--index", self.draft)
        self.assertEqual(index.returncode, 0, index.stderr)
        self.assertIn(self.source["sha256"], index.stdout)
        self.assertIn("4\t导热板贴合壳体内壁", index.stdout)
        run = self.run_tool("check_claim_support.py", "--dir", self.app, "--json")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        result = json.loads(run.stdout.split("\n", 1)[1])
        self.assertEqual(len(result["rows"]), 6)
        self.assertEqual([f["code"] for f in result["findings"]], ["CLAIM_REVIEW"] * 2)
        self.assertFalse((self.app / "对照表.md").exists())
        output = emit_one(self.claims)
        text = "".join(p.text for p in Document(output).paragraphs)
        self.assertIn("导热板设有通孔", text)
        self.assertNotIn("M1", text)
        self.assertNotIn("claim_support", text)

    def test_missing_or_extra_claim_and_dependency_mismatch(self):
        self.dep["refers"] = [3]
        self.assertIn("CLAIM_PARENT", self.errors())
        self.dep["id"] = 3
        self.assertTrue({"CLAIM_TREE", "CLAIM_UNMAPPED"} <= self.errors())
        self.dep["id"] = 1
        self.assertIn("CLAIM_TREE", self.errors())

    def test_dependent_requires_new_feature_and_combination(self):
        self.dep["features"] = []
        self.assertIn("CLAIM_FEATURES", self.errors())
        self.dep["features"] = [self.feature]
        self.dep.pop("combination")
        self.assertIn("CLAIM_COMBINATION", self.errors())

    def test_individual_locations_do_not_prove_combination(self):
        self.ind.pop("combination")
        self.assertIn("CLAIM_COMBINATION", self.errors())
        self.ind["combination"] = {"status": "explicit", "reason": "不能只拼两段"}
        self.assertIn("CLAIM_SOURCE", self.errors())

    def test_cannot_clip_negation_or_value_or_use_s10_for_s1(self):
        with self.draft.open("a", encoding="utf-8") as stream:
            stream.write("S10：不触发重排，临界值为15.2毫米。\n")
        self.source["sha256"] = source_index(self.draft)[0]
        self.feature["reason"] = "检查源文定位"
        for quote, anchor in (("触发重排", "S10"), ("5.2毫米", "S10"),
                              ("15", "S10"), ("不触发重排", "S1")):
            with self.subTest(quote=quote, anchor=anchor):
                self.feature["refs"] = [{"source": "M1", "line": 6, "anchor": anchor, "quote": quote}]
                self.assertIn("CLAIM_SOURCE", self.errors())

    def test_multi_dependency_expands_direct_parents(self):
        with self.claims.open("a", encoding="utf-8") as stream:
            stream.write("3. 根据权利要求1至2中任一项所述的装置，其特征在于，导热板贴合壳体内壁。\n")
        third = {"id": 3, "refers": [1, 2], "features": [self.ind["features"][-1]],
                 "combination": self.ind["combination"]}
        self.plan["claim_tree"]["dependents"].append(third)
        self.assertIn("CLAIM_NO_ADDITION", self.errors())
        with self.draft.open("a", encoding="utf-8") as stream:
            stream.write("上述有孔及无孔两种装置中，壳体为铝合金。\n")
        self.source["sha256"] = source_index(self.draft)[0]
        self.claims.write_text(self.claims.read_text(encoding="utf-8").rsplit("，", 1)[0] + "，壳体为铝合金。\n",
                               encoding="utf-8")
        third["features"] = [{"id": "F5", "status": "explicit", "text": "壳体为铝合金",
                              "refs": [{"source": "M1", "line": 6, "quote": "壳体为铝合金"}]}]
        third["combination"] = {"status": "explicit", "reason": "两种装置均使用铝合金壳体",
                                "refs": [{"source": "M1", "line": 6, "quote": "上述有孔及无孔两种装置中，壳体为铝合金"}]}
        self.assertFalse(self.errors())
        third["refers"] = [1]
        self.assertIn("CLAIM_PARENT", self.errors())

    def test_omitted_and_changed_claim_fragments(self):
        text = self.claims.read_text(encoding="utf-8")
        for added in ("不", "仅在高温时", "并且", "连接传感器；"):
            with self.subTest(added=added):
                self.claims.write_text(text.replace("导热板设有", added + "导热板设有"), encoding="utf-8")
                self.assertIn("CLAIM_GAP", self.errors())
        self.claims.write_text(text.replace("导热板设有", "壳体设有"), encoding="utf-8")
        self.assertIn("CLAIM_TEXT", self.errors())
        self.claims.write_text(text, encoding="utf-8")
        self.ind["features"].pop(0)
        self.assertIn("CLAIM_GAP", self.errors())  # 前序技术对象也须有据

    def test_inherent_and_paraphrase_need_reason(self):
        self.feature["status"] = "inherent"
        self.assertIn("CLAIM_REASON", self.errors())
        self.feature["reason"] = "原文直接写明通孔位于导热板上"
        self.assertFalse(self.errors())
        self.feature["status"] = "explicit"
        self.feature.pop("reason")
        self.feature["refs"][0]["quote"] = "通孔"
        self.assertIn("CLAIM_REASON", self.errors())

    def test_wrong_locator_section_quote_and_id(self):
        ref = self.ind["features"][0]["refs"][0]
        for change in ({"line": 4}, {"line": 0}, {"line": True}, {"section": "3.2 结构"},
                       {"anchor": "S1"}, {"anchor": "式(1)"}, {"anchor": "支架（2）"},
                       {"quote": "不存在"}, {"source": "M2"}):
            with self.subTest(change=change):
                self.ind["features"][0]["refs"] = [{**ref, **change}]
                self.assertIn("CLAIM_SOURCE", self.errors())

    def test_changed_version_unrelated_file_and_self_reference(self):
        self.draft.write_text(self.draft.read_text(encoding="utf-8") + "\n新版本", encoding="utf-8")
        self.assertIn("CLAIM_PLAN", self.errors())
        self.source["sha256"] = source_index(self.draft)[0]
        self.assertFalse(self.errors())
        self.plan["disclosure"] = "旧版.md"
        self.assertIn("CLAIM_PLAN", self.errors())
        self.plan.update(case_dir=str(self.app), disclosure="说明书.md")
        self.source.update(file="说明书.md", sha256=source_index(self.app / "说明书.md")[0])
        self.assertIn("CLAIM_PLAN", self.errors())

    def test_as_filed_requires_original_not_later_disclosure(self):
        support = self.plan["claim_support"]
        support.update(stage="as_filed", original_dir=str(self.case))
        self.assertIn("CLAIM_PLAN", self.errors())
        self.source["role"] = "original_spec"
        self.assertIn("CLAIM_PLAN", self.errors())  # 改个角色不能把交底变成原始申请
        original = self.case / "首次提交说明书.md"
        original.write_bytes(self.draft.read_bytes())
        self.source["file"] = original.name
        self.assertFalse(self.errors())
        self.source["role"] = "later_amendment"
        self.assertIn("CLAIM_PLAN", self.errors())

    def test_formula_claim_permission_requires_current_snapshot(self):
        self.feature["formula_index"] = 0
        self.assertIn("CLAIM_FORMULA", self.errors())
        plan = self.case / "formula_plan.yaml"
        plan.write_text("equations: [{tag: 1}]", encoding="utf-8")
        report = self.draft.with_suffix(".formula-check.json")
        row = {"index": 0, "numeric_status": "ok", "allowed_uses": ["discussion"]}
        snapshot = {"disclosure": self.draft.stem, "plan": plan.name, "ok": True,
                    "plan_sha256": hashlib.sha256(plan.read_bytes()).hexdigest(), "equation_checks": [row]}
        report.write_text(json.dumps(snapshot), encoding="utf-8")
        self.assertIn("CLAIM_FORMULA", self.errors())
        row["allowed_uses"] = ["claim"]
        report.write_text(json.dumps(snapshot), encoding="utf-8")
        self.assertFalse(self.errors())
        plan.write_text("equations: []", encoding="utf-8")
        self.assertIn("CLAIM_FORMULA", self.errors())

    def test_docx_index_includes_tables_in_order(self):
        path = self.case / "结构.docx"
        doc = Document()
        doc.add_paragraph("技术交底书")
        doc.add_table(1, 1).cell(0, 0).text = "S10：采集数据"
        doc.add_paragraph("说明")
        doc.save(path)
        digest, lines = source_index(path)
        self.assertEqual(digest, hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(lines, ["技术交底书", "S10：采集数据", "说明"])

    def test_unsupported_blocks_claims_word_and_updates_only_managed_sections(self):
        for name in ("对照表.md", "问题清单.md"):
            (self.app / name).write_text("人工记录，保留。", encoding="utf-8")
        for status in ("needs_confirmation", "unsupported", "unknown", ""):
            with self.subTest(status=status):
                self.feature["status"] = status
                self.assertIn("CLAIM_UNSUPPORTED", self.errors())
                self.assertTrue(any(f.code == "CLAIM_UNSUPPORTED" for f in audit_dir(self.app)))
        run = self.run_tool("check_support.py", "--dir", self.app)
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("权2", run.stdout)
        run = self.run_tool("emit_application_docx.py", "--dir", self.app)
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertFalse(self.claims.with_suffix(".docx").exists())
        self.assertTrue((self.app / "说明书.docx").is_file())
        self.feature["status"] = "explicit"
        self.save()
        write_review(self.app, check_claim_support(self.app))
        for name in ("对照表.md", "问题清单.md"):
            content = (self.app / name).read_text(encoding="utf-8")
            self.assertIn("人工记录，保留。", content)
            self.assertEqual(content.count("<!-- claim-support:start -->"), 1)
            self.assertNotIn("CLAIM_UNSUPPORTED", content)
        self.assertIn("M1", (self.app / "对照表.md").read_text(encoding="utf-8"))

    def test_no_plan_or_invalid_plan_cannot_export_claims(self):
        self.plan_file.unlink()
        with self.assertRaisesRegex(ValueError, "claim_support"):
            emit_one(self.claims)
        self.plan_file.write_text("claim_support: [", encoding="utf-8")
        self.assertIn("CLAIM_PLAN", {f.code for f in check_claim_support(self.app).findings})


if __name__ == "__main__":
    unittest.main()
