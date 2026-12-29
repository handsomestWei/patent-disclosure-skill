# -*- coding: utf-8 -*-
"""独权特征清单校验与笔记表渲染。"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from analyze.claim_features import (
    format_desc_cell,
    normalize_claim_features,
    render_section4_tables,
    upsert_feature_sections,
    validate_claim_features,
    validate_claim_features_file,
)
from analyze.lint_patent_note import main as lint_main
from analyze.validate_claim_features import main as validate_main
from extract.extract_patent_text import main as extract_main, sections_from_text
from extract.fetch_gp_fulltext import write_outputs
from google_patents import parse_detail_html
from vault import write_patent_obsidian_note as writer


def _sample() -> dict:
    return {
        "pub_number": "CN219812345U",
        "source": "agent",
        "features": [
            {
                "feature_id": "F1",
                "claim_no": 1,
                "text": "壳体与端盖围出冷却腔",
                "plain": "壳体和端盖围成冷却腔",
                "desc_paras": ["0021"],
                "figures": ["图1"],
            },
            {
                "feature_id": "F2",
                "claim_no": 1,
                "text": "冷却板分区流道",
                "plain": "冷却板分成两区流道",
                "desc_paras": ["0022", "0023"],
            },
        ],
    }


class ClaimFeaturesTests(unittest.TestCase):
    def test_validate_ok(self) -> None:
        result = validate_claim_features(_sample())
        self.assertTrue(result["passed"])
        self.assertEqual(result["count"], 2)
        normalized = normalize_claim_features(_sample())
        self.assertEqual(normalized["features"][0]["qualified_id"], "CN219812345U:publication:unspecified:C1:F1")
        self.assertEqual(result["verification"], "unverified")
        self.assertEqual(result["checks"][0]["claim_text"], "unverified")
        self.assertEqual(result["checks"][0]["desc_paras"], "unverified")

    def test_duplicate_id_fails(self) -> None:
        raw = _sample()
        raw["features"][1]["feature_id"] = "F1"
        result = validate_claim_features(raw)
        self.assertFalse(result["passed"])
        self.assertTrue(any("duplicate" in x for x in result["issues"]))

    def test_format_desc_range(self) -> None:
        self.assertEqual(format_desc_cell(["0022", "0023"]), "说明书 0022–0023")

    def test_section4_contains_ids(self) -> None:
        md = render_section4_tables(normalize_claim_features(_sample()))
        self.assertIn("| F1 |", md)
        self.assertIn("| F2 |", md)
        self.assertIn("说明书 0021", md)

    def test_upsert_keeps_callout(self) -> None:
        note = (
            "## 四、独立权利要求精读\n\n"
            "> [!patent-claim] 权利要求 1\n\n"
            "> 【CN219812345U·权利要求1】一种总成。\n\n"
            "| 特征 | 大白话 | 说明书依据 |\n"
            "|------|--------|------------|\n"
            "| 旧名 | 旧 | |\n\n"
            "## 五、专利内术语表\n\n"
            "## 六、特征—说明书—附图对照\n\n"
            "| 特征 | 说明书位置 | 附图 |\n"
            "|------|------------|------|\n"
            "| 旧 | | |\n\n"
            "## 七、和现有技术的差别\n"
        )
        out = upsert_feature_sections(note, normalize_claim_features(_sample()))
        self.assertIn("[!patent-claim]", out)
        self.assertIn("| F1 |", out)
        self.assertNotIn("| 旧名 |", out)
        self.assertIn("## 六、", out)
        self.assertIn("图1", out)

    def test_cli_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "claim_features.json"
            raw = {**_sample(), "verified": True, "verification": "verified"}
            raw["features"][0]["verification"] = "verified"
            path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(validate_main(["-i", str(path), "--write"]), 0)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["features"][0]["desc_paras"], ["0021"])
            self.assertNotIn("checks", data)
            self.assertNotIn("verified", data)
            self.assertNotIn("verification", data["features"][0])
            self.assertEqual(data["verification"], "unverified")
            report = json.loads(Path(str(path) + ".lint.json").read_text(encoding="utf-8"))
            self.assertEqual(report["verification"], "unverified")


class ClaimEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.raw = _sample()
        self.pub = self.raw["pub_number"]
        self.manifest = {"pub_number": self.pub, "evidence_scope": "full_text"}
        self.claims = {1: "壳 体 与端\n盖围出冷却腔；冷却板分区流道。", 2: "所述流道设有阀门。"}
        self.desc = {"pub_number": self.pub, "paragraphs": {"21": "段一", "0022": "段二", "0023": "段三"}}

    def validate(self) -> dict:
        return validate_claim_features(
            self.raw, manifest=self.manifest, claims=self.claims, description_paragraphs=self.desc,
        )

    def test_match_ocr_and_cited_numbers_only(self) -> None:
        self.manifest["pub_number"] = " cn 219812345 u "
        self.raw["features"][0]["desc_paras"] = ["说明书 [0021]"]
        report = self.validate()
        self.assertEqual(report["verification"], "verified")
        self.assertEqual(report["checks"][0]["claim_text"], "verified")
        self.assertEqual(report["checks"][0]["desc_paras"], "present")
        self.assertEqual(report["data"]["features"][0]["desc_paras"], ["0021"])

    def test_versioned_feature_handoff_preserves_valid_reference(self) -> None:
        for meta in (self.raw, self.manifest, self.desc):
            meta["version"] = "v2"
        row = self.raw["features"][0]
        row["qualified_id"] = "cooler:third_party:v2:C1:F1:P0021"
        result = self.validate()
        self.assertEqual(result["data"]["verification"], "verified")
        self.assertEqual(result["data"]["features"][0]["qualified_id"], row["qualified_id"])
        self.assertEqual(result["data"]["features"][1]["qualified_id"], f"{self.pub}:publication:v2:C1:F2")
        with patch.dict(row, {"verified": False}):
            self.assertEqual(self.validate()["data"]["verification"], "unverified")
        for field, value in (("version", "v1"), ("pub_number", "CN111111111A"),
                             ("qualified_id", "cooler:third_party:v1:C1:F1")):
            with self.subTest(field=field):
                with patch.dict(row, {field: value}):
                    self.assertEqual(self.validate()["verification"], "failed")
        for version in ("unspecified", "unknown", "", None, True, "v 2"):
            for meta in (self.raw, self.manifest, self.desc):
                meta["version"] = version
            row.pop("qualified_id", None)
            self.assertNotEqual(self.validate()["verification"], "verified")

    def test_writer_rechecks_and_separates_versions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            note = root / "note.md"
            note.write_text("# 解读\n## 四、独立权利要求精读\n\n## 五、专利内术语表\n", encoding="utf-8")
            manifest = root / "source_manifest.json"
            status = root / "status.json"
            sections = root / "raw_sections.jsonl"
            sections.write_text(json.dumps({"kind": "claim", "number": 1, "text": self.claims[1]}), encoding="utf-8")
            config = {"obsidian_vault": str(root / "vault"), "papers_dir": "Research/Patents", "glossary_dir": "Terms"}
            argv = ["--content-file", str(note), "--manifest", str(manifest), "--workdir", str(root),
                    "--no-copy-source-pdf", "--output", str(status)]
            with patch.object(writer, "runtime_config", return_value=config), patch.object(
                writer, "try_obsidian_cli_property", return_value=False,
            ):
                for version in ("U", "v2"):
                    for name, data in (("source_manifest", self.manifest), ("description_paragraphs", self.desc),
                                       ("claim_features", self.raw)):
                        obj = {**data, "version": version} if version == "v2" else data
                        (root / f"{name}.json").write_text(json.dumps(obj), encoding="utf-8")
                    self.assertEqual(writer.main(argv), 0)
                    dest = Path(json.loads(status.read_text(encoding="utf-8"))["written"])
                    content = dest.read_text(encoding="utf-8")
                    self.assertIn(f"version: {version}\n", content)
                    self.assertIn("claim_features_verification: verified", content)
                    side = dest.parent / "claim_features.json"
                    exported = json.loads(side.read_text(encoding="utf-8"))
                    self.assertEqual(exported["version"], version)
                    self.assertEqual(exported["verification"], "verified")
                    self.assertEqual(exported["features"][0]["qualified_id"], f"{self.pub}:publication:{version}:C1:F1")
                self.assertEqual(len(list((root / "vault").rglob("claim_features.json"))), 2)
                sections.unlink()
                self.assertEqual(writer.main(argv), 0)
                self.assertEqual(json.loads(side.read_text(encoding="utf-8"))["verification"], "unverified")
                self.assertIn("claim_features_verification: unverified", dest.read_text(encoding="utf-8"))

    def test_wrong_claim_and_missing_claim(self) -> None:
        self.raw["features"][0]["text"] = "流道设有阀门"
        self.raw["features"][1]["claim_no"] = 7
        report = self.validate()
        self.assertFalse(report["passed"])
        self.assertIn("claim_text_mismatch:F1:claim_1", report["issues"])
        self.assertIn("claim_not_found:F2:claim_7", report["issues"])

    def test_missing_or_malformed_paragraph_does_not_disappear(self) -> None:
        self.raw["features"][1]["desc_paras"] = ["0022", "[9999]", "伪段号", "0023"]
        report = self.validate()
        self.assertEqual(report["verification"], "failed")
        self.assertIn("desc_para_not_found:F2:9999", report["issues"])
        self.assertIn("bad_desc_para:F2:伪段号", report["issues"])

    def test_empty_or_unbound_paragraph_is_not_verified(self) -> None:
        for desc in ({}, {"pub_number": self.pub, "paragraphs": {}}, self.desc["paragraphs"],
                     {**self.desc, "paragraphs": {**self.desc["paragraphs"], "21": " "}}):
            with self.subTest(desc=desc):
                report = validate_claim_features(
                    self.raw, claims=self.claims, manifest=self.manifest, description_paragraphs=desc,
                )
                self.assertEqual(report["verification"], "unverified")
                self.assertEqual(report["checks"][0]["claim_text"], "verified")
                self.assertEqual(report["checks"][0]["desc_paras"], "unverified")

    def test_publication_and_version_conflicts(self) -> None:
        for kwargs in (
            {"manifest": {"pub_number": "CN219812345A"}},
            {"description_paragraphs": {**self.desc, "pub_number": "CN219812346U"}},
            {"claims": {"manifest": {"pub_number": "CN219812345B"}, "claims": []}},
            {"raw_sections": [{"kind": "claim", "number": 1, "pub_number": "CN219812345A", "text": "壳体"}]},
            {"manifest": {**self.manifest, "version": "授权"}, "description_paragraphs": {**self.desc, "version": "公开"}},
            {"manifest": {**self.manifest, "kind_code": "B"}},
        ):
            with self.subTest(kwargs=kwargs):
                evidence = {"manifest": self.manifest, "claims": self.claims, "description_paragraphs": self.desc}
                report = validate_claim_features(self.raw, **{**evidence, **kwargs})
                self.assertFalse(report["passed"])
                self.assertIn("mismatch", report["issues"][0])
                self.assertEqual(report["checks"][0]["claim_text"], "unverified")

    def test_unidentified_or_abstract_only_is_not_evidence(self) -> None:
        for meta in (
            {}, {**self.manifest, "evidence_scope": "abstract_only"},
            {**self.manifest, "claims_parse_failed": True},
        ):
            with self.subTest(meta=meta):
                result = validate_claim_features(
                    self.raw, claims=self.claims, manifest=meta, description_paragraphs=self.desc,
                )
                self.assertEqual(result["verification"], "unverified")
                self.assertEqual(result["checks"][0]["claim_text"], "unverified")
        self.raw["pub_number"] = self.manifest["pub_number"] = self.desc["pub_number"] = "CN219812345"
        self.assertEqual(self.validate()["verification"], "unverified")

    def test_english_word_boundaries_and_original_language(self) -> None:
        pub = "JP7371268B2"
        html = Path(__file__).parent / "fixtures" / "google_patents" / f"detail_{pub}.html"
        detail = parse_detail_html(html.read_text(encoding="utf-8"), pub=pub, url=f"https://example.org/{pub}")
        self.raw["pub_number"] = pub
        for feat, phrase in zip(self.raw["features"], ("positive electrode\n  sheet", "リチウムイオン二次電池")):
            feat.update(text=phrase, desc_paras=[])
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            paths = write_outputs(detail, root)
            paths["sections"].unlink()  # 只剩真实 bundle.claims，含英文译文和日文原文
            path = root / "claim_features.json"
            path.write_text(json.dumps(self.raw), encoding="utf-8")
            report = validate_claim_features_file(path)
            self.assertEqual(report["verification"], "verified")
            self.assertEqual([c["matched_field"] for c in report["checks"]], ["text", "text_original"])
            for feat, phrase in zip(self.raw["features"], ("positiveelectrode sheet", "ectrode sheet")):
                feat["text"] = phrase
            path.write_text(json.dumps(self.raw), encoding="utf-8")
            report = validate_claim_features_file(path)
            self.assertEqual([c["claim_text"] for c in report["checks"]], ["mismatch", "mismatch"])

    def test_description_cannot_leak_into_last_short_claim(self) -> None:
        text = "权利要求书\n1.一种装置。\n2.根据权利要求1所述的装置，设有阀门。\n说 明 书\n[0021]仅说明书中的风机。"
        sections, claims = sections_from_text(text, self.pub, False)
        self.assertEqual(claims[1]["text"], "根据权利要求1所述的装置，设有阀门。")
        # 旧版 RUN 的短权项可能已混入后面的说明书。
        sections[1]["text"] += "\n说明书\n[0021]仅说明书中的风机。"
        self.raw["features"] = [{"claim_no": 2, "text": "仅说明书中的风机"}]
        report = validate_claim_features(self.raw, manifest=self.manifest, raw_sections=sections)
        self.assertIn("claim_text_mismatch:F1:claim_2", report["issues"])

    def test_conflicting_claim_sources_cannot_be_pooled(self) -> None:
        for row in (
            {"section_id": "claim_2", "number": 1, "text": self.claims[1]},
            {"section_id": "claim_1", "number": 1, "text": self.claims[2]},
        ):
            with self.subTest(row=row):
                result = validate_claim_features(
                    self.raw, manifest=self.manifest, claims=self.claims,
                    raw_sections=[{"kind": "claim", **row}],
                )
                self.assertEqual(result["verification"], "failed")
                self.assertIn("conflict", result["issues"][0])

    def test_extract_cli_and_truncated_preview(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "patent.txt"
            run = root / "run"
            src.write_text(
                "摘要\n一种包括其他权项特征的装置，其摘要并不能证明权项有此特征。\n权利要求书\n"
                "1.一种装置，" + "带有壳体，" * 45 + self.claims[1] + "\n2." + self.claims[2]
                + "\n说明书\n[0021]第一段\n[0022]第二段\n[0023]第三段",
                encoding="utf-8",
            )
            self.assertEqual(extract_main(["-i", str(src), "-o", str(run), "--pub-number", self.pub]), 0)
            (run / "synthesis_bundle.json").unlink()
            path = root / "claim_features.json"
            path.write_text(json.dumps(self.raw), encoding="utf-8")
            argv = ["-i", str(path), "--workdir", str(run), "--write"]
            self.assertEqual(validate_main(argv), 0)
            lint = root / "claim_features.json.lint.json"
            self.assertEqual(json.loads(lint.read_text(encoding="utf-8"))["verification"], "verified")
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["verification"], "verified")
            self.assertEqual(saved["version"], "U")
            self.assertEqual(validate_claim_features_file(path, workdir=run)["verification"], "verified")
            self.raw["features"][0]["text"] = "其他权项特征"
            before = json.dumps(self.raw)
            path.write_text(before, encoding="utf-8")
            self.assertEqual(validate_main(argv), 1)
            self.assertEqual(path.read_text(encoding="utf-8"), before)
            (run / "raw_sections.jsonl").unlink()
            self.raw["features"][0]["text"] = "一种装置"  # 预览里有它，但已丢失完整权项
            path.write_text(json.dumps(self.raw), encoding="utf-8")
            self.assertEqual(validate_main(argv), 0)
            report = json.loads(lint.read_text(encoding="utf-8"))
            self.assertEqual(report["verification"], "unverified")
            self.assertTrue(all(c["claim_text"] == "unverified" for c in report["checks"]))

    def test_lint_and_writer_recheck_even_with_stale_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            note, manifest, tree = root / "note.md", root / "source_manifest.json", root / "claim_tree.json"
            note.write_text("## 四、独立权利要求精读\nF1 F2\n## 五、专利内术语表\n", encoding="utf-8")
            manifest.write_text(json.dumps(self.manifest), encoding="utf-8")
            tree.write_text("{}", encoding="utf-8")
            (root / "claim_features.json").write_text(json.dumps(self.raw), encoding="utf-8")
            (root / "description_paragraphs.json").write_text(
                json.dumps({**self.desc, "paragraphs": {"0021": "仅第一段"}}), encoding="utf-8",
            )
            lint = root / "lint.json"
            lint_main(["--note", str(note), "--manifest", str(manifest), "--claim-tree", str(tree),
                       "--output", str(lint)])
            report = json.loads(lint.read_text(encoding="utf-8"))
            self.assertIn("claim_features:desc_para_not_found:F2:0023", report["issues"])
            self.assertEqual(report["claim_features_verification"], "failed")
            lint.write_text('{"passed":true}', encoding="utf-8")
            with patch.object(writer, "runtime_config") as config:
                self.assertEqual(writer.main([
                    "--content-file", str(note), "--manifest", str(manifest),
                    "--workdir", str(root), "--lint-json", str(lint),
                ]), 1)
                config.assert_not_called()

    def test_note_marks_unverified_rows_without_mutating_handoff(self) -> None:
        report = validate_claim_features(self.raw)
        content = "## 四、独立权利要求精读\n\n## 五、专利内术语表\n\n## 六、特征对照\n\n"
        rendered = upsert_feature_sections(content, report["data"], checks=report["checks"])
        self.assertEqual(rendered.count("F1（权项原文未核、段号未核）"), 2)
        self.assertEqual(report["data"]["features"][0]["feature_id"], "F1")


if __name__ == "__main__":
    unittest.main()
