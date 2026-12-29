# -*- coding: utf-8 -*-
from __future__ import annotations

import contextlib
import copy
import io
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE.parent / "tools"))

import _fixtures as fx  # noqa: E402
from check_layout import main as layout_main  # noqa: E402
from family_lib import validate_family  # noqa: E402
from layout_lib import validate_decompose, validate_design_around, validate_matrix  # noqa: E402
from route_lib import build_model, link_warnings, normalize_matrix, validate_links  # noqa: E402


def _run(*argv: str) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = layout_main(list(argv))
    return code, buf.getvalue()


def _node(fam: dict, nid: str) -> dict:
    return next(n for n in fam["nodes"] if n["id"] == nid)


def _row(around: dict, rid: str) -> dict:
    return next(r for r in around["rows"] if r["id"] == rid)


class DecomposeTests(unittest.TestCase):
    def test_needs_source(self) -> None:
        err = validate_decompose({"nodes": [{"id": "D1", "layer": "principle", "summary": "x"}]})
        self.assertTrue(any("source" in e for e in err))

    def test_layer_and_summary(self) -> None:
        err = validate_decompose({"nodes": [{"id": "D1", "layer": "other", "source": "第五章", "summary": ""}]})
        self.assertTrue(any("layer" in e for e in err))
        self.assertTrue(any("summary" in e for e in err))

    def test_cli_ok(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "decompose.yaml"
            p.write_text(
                "nodes:\n  - id: D1\n    layer: principle\n    summary: x\n    source: 第五章\n",
                encoding="utf-8",
            )
            code, out = _run("--decompose", str(p))
        self.assertEqual(code, 0)
        self.assertIn("LAYOUT_OK:decompose", out)


class DesignAroundTests(unittest.TestCase):
    def _features(self) -> list[dict]:
        return [{"id": "F1", "text": "卡扣定位"}, {"id": "F2", "text": "到位后压紧"}]

    def test_unknown_not_satellite(self) -> None:
        err = validate_design_around(
            {
                "features": self._features(),
                "rows": [{"id": "R1", "feature": "F1", "move": "replace", "path": "x", "commercial": "unknown", "disposition": "satellite"}],
            }
        )
        self.assertTrue(any("商业未知" in e for e in err))

    def test_features_required(self) -> None:
        err = validate_design_around({"rows": [{"id": "R1", "feature": "F1", "move": "omit", "path": "x", "commercial": "yes", "disposition": "drop"}]})
        self.assertTrue(any("features" in e for e in err))

    def test_route_id_feature_move_path(self) -> None:
        base = {"feature": "F9", "move": "swap", "commercial": "yes", "disposition": "drop"}
        err = validate_design_around({"features": self._features(), "rows": [dict(base)]})
        joined = "; ".join(err)
        self.assertIn("缺 id", joined)
        self.assertIn("feature", joined)
        self.assertIn("move", joined)
        self.assertIn("path", joined)

    def test_degrade_is_a_move(self) -> None:
        row = {"id": "R1", "feature": "F2", "move": "degrade", "label": "过盈", "path": "y", "commercial": "no", "disposition": "drop"}
        self.assertEqual(validate_design_around({"features": self._features(), "rows": [row]}), [])

    def test_duplicate_route_id(self) -> None:
        row = {"id": "R1", "feature": "F1", "move": "omit", "path": "x", "commercial": "yes", "disposition": "dependent"}
        err = validate_design_around({"features": self._features(), "rows": [row, dict(row)]})
        self.assertTrue(any("路线 id 重复" in e for e in err))


class MatrixTests(unittest.TestCase):
    def _doc(self, **cell) -> dict:
        return {
            "means": [{"id": "m1", "label": "卡扣"}],
            "effects": [{"id": "e1", "label": "不漏"}],
            "cells": [dict({"mean": "m1", "effect": "e1", "density": "unchecked"}, **cell)],
        }

    def test_unchecked_needs_no_evidence(self) -> None:
        self.assertEqual(validate_matrix(self._doc()), [])

    def test_unchecked_must_not_claim_hits(self) -> None:
        err = validate_matrix(self._doc(hits=12))
        self.assertTrue(any("不得写 hits" in e for e in err))

    def test_judged_cell_needs_query_and_hits(self) -> None:
        err = validate_matrix(self._doc(density="sparse"))
        self.assertTrue(any("query" in e for e in err))
        self.assertTrue(any("hits" in e for e in err))
        self.assertTrue(validate_matrix(self._doc(density="sparse", query="卡扣 滤芯", hits=3)))
        err = validate_matrix(self._doc(density="dense", query="卡扣 滤芯", hits="many"))
        self.assertTrue(any("hits" in e for e in err))

    def test_first_page_union_is_not_same_document_support(self) -> None:
        doc = self._doc(scope="sample", query="卡扣 不漏", hits=10, pubs=["A0", "B0"])
        doc["originals"] = [dict(pub_number=f"{prefix}{i}", section="claim", locator="权1", text=text)
                            for prefix, text in (("A", "卡扣"), ("B", "不漏")) for i in range(5)]
        self.assertEqual(validate_matrix(doc), [])
        cell = doc["cells"][0]
        cell.update(density="sparse", note="合并十条")
        self.assertTrue(validate_matrix(doc))
        cell.update(scope="reviewed", relations=[
            dict(mean="m1", effect="e1", pub_number="A0", section="claim", locator="权1",
                 quote="卡扣不漏", mean_phrase="卡扣", effect_phrase="不漏", verified=True, related=True)])
        self.assertTrue(validate_matrix(doc))
        out = normalize_matrix(doc)["cells"]["m1|e1"]
        self.assertEqual((out["hits"], out["support_count"], out["density"]), (10, 0, "unchecked"))

    def test_failure_and_zero_results_are_distinct(self) -> None:
        self.assertEqual(validate_matrix(self._doc(scope="failed")), [])
        self.assertTrue(validate_matrix(self._doc(scope="failed", hits=0)))
        self.assertEqual(validate_matrix(self._doc(scope="sample", query="q", hits=0)), [])

    def test_verified_relation_is_bound_to_cell_source_and_quote(self) -> None:
        doc = fx.running_example()["matrix"]
        cell = doc["cells"][0]
        ref = cell["relations"][0]
        cell["relations"].append(dict(ref))
        self.assertEqual(normalize_matrix(doc)["cells"]["m1|e1"]["support_count"], 1)
        for bad in (dict(mean="m2"), dict(effect="e2"), dict(pub_number=cell["pubs"][1]),
                    dict(section="abstract"), dict(locator="[0013]"), dict(quote="卡扣防漏"),
                    dict(mean_phrase="阀座"), dict(effect_phrase="卡扣"), dict(verified="true"),
                    dict(related=False), dict(related=None)):
            cell["relations"] = [dict(ref, **bad)]
            self.assertTrue(validate_matrix(doc), bad)
        cell["relations"] = [ref]
        cell["scope"] = "sample"
        self.assertTrue(validate_matrix(doc))

    def test_pubs_capped_at_three(self) -> None:
        pubs = ["CN1U", "CN2U", "CN3U", "CN4U"]
        err = validate_matrix(self._doc(density="dense", query="q", hits=30, pubs=pubs))
        self.assertTrue(any("最多 3" in e for e in err))

    def test_duplicate_and_unknown_cell(self) -> None:
        doc = self._doc()
        doc["cells"].append({"mean": "m1", "effect": "e1", "density": "sparse", "query": "q", "hits": 1})
        doc["cells"].append({"mean": "m9", "effect": "e1", "density": "sparse", "query": "q", "hits": 1})
        err = validate_matrix(doc)
        self.assertTrue(any("cell 重复" in e for e in err))
        self.assertTrue(any("mean 未知" in e for e in err))


class FamilyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bundle = fx.running_example()
        self.fam = self.bundle["family"]

    def _errors(self) -> list[str]:
        return validate_family(copy.deepcopy(self.fam))

    def _assert_mentions(self, needle: str) -> None:
        self.assertTrue(any(needle in e for e in self._errors()), needle)

    def test_running_example_is_valid(self) -> None:
        self.assertEqual(self._errors(), [])

    def test_title_and_strategy(self) -> None:
        self.fam["title"] = "族树"
        self._assert_mentions("专利布局")
        self.fam["title"] = "专利布局"
        self._assert_mentions("保护型 1+N")
        self.fam["title"] = "专利布局 · 保护型1+N"
        self.fam["strategy"] = "fencing_others"
        self._assert_mentions("protective")

    def test_source_required(self) -> None:
        self.fam.pop("source_disclosure")
        self._assert_mentions("source_disclosure")
        self.fam["source_disclosure"] = "x.md"
        self.fam["source_kind"] = "guess"
        self._assert_mentions("source_kind")

    def test_batch_required_and_bounded(self) -> None:
        p1 = _node(self.fam, "P1")
        p1.pop("batch")
        self._assert_mentions("batch")
        p1["batch"] = "someday"
        self._assert_mentions("batch")

    def test_legacy_write_this_round_is_not_batch(self) -> None:
        p1 = _node(self.fam, "P1")
        p1.pop("batch")
        p1["write_this_round"] = True
        self._assert_mentions("batch")

    def test_next_and_reserve_need_trigger(self) -> None:
        _node(self.fam, "P2").pop("trigger")
        self._assert_mentions("trigger")
        _node(self.fam, "P2")["trigger"] = "有图后"
        _node(self.fam, "P3").pop("trigger")
        self._assert_mentions("trigger")

    def test_material_not_ok_cannot_be_now(self) -> None:
        _node(self.fam, "P1")["material_ok"] = False
        self._assert_mentions("material_ok=false")

    def test_dense_cannot_be_now(self) -> None:
        p2 = _node(self.fam, "P2")
        p2["batch"] = "now"
        p2["material_ok"] = True
        p2["trigger"] = ""
        p2["matrix_density"] = "dense"
        self._assert_mentions("dense")

    def test_four_classes(self) -> None:
        for cls in ("improve", "alternative", "scenario", "chain"):
            _node(self.fam, "P1")["n_class"] = cls
            self.assertEqual(self._errors(), [], cls)
        _node(self.fam, "P1")["n_class"] = "substitute"
        self._assert_mentions("n_class")

    def test_distinct_required_and_not_verbatim(self) -> None:
        _node(self.fam, "P1").pop("distinct_from_core")
        self._assert_mentions("distinct_from_core")
        core = _node(self.fam, "C1")
        p1 = _node(self.fam, "P1")
        p1["distinct_from_core"] = core["necessary_features"] + " "
        self._assert_mentions("逐字相同")

    def test_core_without_existing_needs_slim_note(self) -> None:
        core = _node(self.fam, "C1")
        core.pop("slim_note")
        self._assert_mentions("slim_note")

    def test_existing_core(self) -> None:
        granted = fx.as_granted(self.bundle)["family"]
        self.assertEqual(validate_family(copy.deepcopy(granted)), [])
        _node(granted, "C1")["slim_note"] = "多余"
        _node(granted, "P1")["existing"] = "yes"
        err = validate_family(granted)
        self.assertTrue(any("只有核心" in e for e in err))

    def test_skeleton_only_on_core(self) -> None:
        _node(self.fam, "P1")["skeleton"] = {"independent": ["F1"]}
        self._assert_mentions("skeleton")

    def test_dependent_parent_must_exist_and_not_cycle(self) -> None:
        core = _node(self.fam, "C1")
        core["skeleton"]["dependents"][1]["parent"] = "K9"
        self._assert_mentions("不存在")
        core["skeleton"]["dependents"][1]["parent"] = "K1"
        core["skeleton"]["dependents"][0]["parent"] = "K2"
        self._assert_mentions("成环")
        core["skeleton"]["dependents"][0]["parent"] = "K1"
        self._assert_mentions("不能以自己为 parent")

    def test_now_limits(self) -> None:
        p2, p3 = _node(self.fam, "P2"), _node(self.fam, "P3")
        p2.update(batch="now", material_ok=True)
        p3.update(batch="now", matrix_density="sparse")
        self.assertEqual(validate_family(copy.deepcopy(self.fam)), [])
        for nid in ("P8", "P9"):
            self.fam["nodes"].append(dict(copy.deepcopy(p3), id=nid, batch="reserve", trigger="t"))
        self.assertEqual(validate_family(copy.deepcopy(self.fam)), [])
        _node(self.fam, "P8")["batch"] = "now"
        self._assert_mentions("不得超过 3")


class LinkTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bundle = fx.running_example()

    def _links(self) -> list[str]:
        b = self.bundle
        return validate_links(b["family"], b["design_around"], b["matrix"])

    def test_running_example_links(self) -> None:
        self.assertEqual(self._links(), [])
        self.assertEqual(link_warnings(self.bundle["family"]), [])

    def test_blocks_must_reference_known_route(self) -> None:
        _node(self.bundle["family"], "P1")["blocks"] = ["R7"]
        self.assertTrue(any("不存在的绕行路线" in e for e in self._links()))
        _node(self.bundle["family"], "P1")["blocks"] = []
        self.assertTrue(any("没有外围" in e for e in self._links()))

    def test_dependent_route_needs_core_or_dependent(self) -> None:
        fam = self.bundle["family"]
        _node(fam, "C1")["blocks"] = []
        self.assertTrue(any("放核心从属" in e for e in self._links()))

    def test_drop_route_cannot_be_blocked(self) -> None:
        _node(self.bundle["family"], "P1")["blocks"] = ["R1", "R4"]
        self.assertTrue(any("处置为不堵" in e for e in self._links()))

    def test_independent_must_reference_feature(self) -> None:
        _node(self.bundle["family"], "C1")["skeleton"]["independent"] = ["F1", "F7"]
        self.assertTrue(any("skeleton.independent" in e for e in self._links()))

    def test_node_density_must_match_cell(self) -> None:
        _node(self.bundle["family"], "P1")["matrix_density"] = "dense"
        self.assertTrue(any("matrix_density" in e for e in self._links()))
        p3 = _node(self.bundle["family"], "P3")
        p3["matrix_density"] = "sparse"
        self.assertTrue(any("不在任何矩阵格" in e for e in self._links()))

    def test_dense_cell_blocks_now(self) -> None:
        for c in self.bundle["matrix"]["cells"]:
            if c.get("node_id") == "P1":
                c["density"] = "dense"
        p1 = _node(self.bundle["family"], "P1")
        p1["matrix_density"] = "dense"
        self.assertTrue(any("不得列为本轮" in e for e in self._links()))

    def test_unknown_cell_node(self) -> None:
        self.bundle["matrix"]["cells"][0]["node_id"] = "P9"
        self.assertTrue(any("node_id 未知" in e for e in self._links()))

    def test_missing_matrix_or_one_unchecked_cell_blocks_now(self) -> None:
        self.assertTrue(validate_links(self.bundle["family"], {}, {}))
        self.bundle["matrix"]["cells"].append(
            dict(mean="m1", effect="e2", density="unchecked", node_id="P1"))
        self.assertTrue(any("不得列为本轮" in e for e in self._links()))
        with self.assertRaises(ValueError):
            build_model(self.bundle)

    def test_warnings(self) -> None:
        fam = self.bundle["family"]
        p3 = _node(fam, "P3")
        p3.update(batch="now", material_ok=True, trigger="")
        self.assertTrue(any("unchecked" in e for e in validate_family(fam)))
        p3["n_class"] = "alternative"
        p3["blocks"] = []
        self.assertTrue(any("没有挡任何绕行路线" in w for w in link_warnings(fam)))

    def test_model_shape(self) -> None:
        self.bundle["design_around"]["features"][0]["qualified_id"] = "A:claims:v1:C1:F1"
        m = build_model(self.bundle)
        self.assertEqual(m["nodes"][0]["independent"][0]["qualified_id"], "A:claims:v1:C1:F1")
        self.assertEqual(m["routes"][0]["qualified_id"], "A:claims:v1:C1:F1")
        self.assertEqual([n["id"] for n in m["nodes"]], ["C1", "P1", "P2", "P3"])
        self.assertEqual(m["coverage"]["blocked"], 3)
        self.assertEqual(m["coverage"]["idle"], 1)
        k2 = next(d for d in m["deps"] if d["id"] == "K2")
        self.assertEqual(k2["parent"], "K1")
        r1 = next(r for r in m["routes"] if r["id"] == "R1")
        self.assertEqual([b["id"] for b in r1["blockers"]], ["P1"])


class LayoutCliTests(unittest.TestCase):
    def test_all_files_together(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), fx.running_example())
            code, out = _run(
                "--decompose", str(d / "decompose.yaml"),
                "--around", str(d / "design_around.yaml"),
                "--matrix", str(d / "matrix.yaml"),
                "--family", str(d / "family.yaml"),
            )
        self.assertEqual(code, 0, out)
        self.assertTrue(out.rstrip().endswith("LAYOUT_OK:1"))
        for label in ("decompose", "around", "matrix", "family"):
            self.assertIn(f"LAYOUT_OK:{label}", out)

    def test_links_error_sets_exit_code(self) -> None:
        bundle = fx.running_example()
        _node(bundle["family"], "P1")["blocks"] = ["R9"]
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), bundle)
            code, out = _run("--family", str(d / "family.yaml"), "--around", str(d / "design_around.yaml"))
        self.assertEqual(code, 2)
        self.assertIn("LAYOUT_ERROR:links:", out)
        self.assertNotIn("LAYOUT_OK:1", out)

    def test_unchecked_now_is_an_error(self) -> None:
        bundle = fx.running_example()
        p3 = _node(bundle["family"], "P3")
        p3.update(batch="now", material_ok=True, trigger="")
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), bundle)
            code, out = _run("--family", str(d / "family.yaml"), "--matrix", str(d / "matrix.yaml"))
        self.assertEqual(code, 2, out)
        self.assertIn("LAYOUT_ERROR:family:", out)
        self.assertNotIn("LAYOUT_OK:1", out)

    def test_no_args(self) -> None:
        code, out = _run()
        self.assertEqual(code, 2)
        self.assertIn("LAYOUT_ERROR", out)

    def test_lamp_example_validates(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), fx.lamp_example())
            code, out = _run("--decompose", str(d / "decompose.yaml"), "--matrix", str(d / "matrix.yaml"), "--family", str(d / "family.yaml"), "--around", str(d / "design_around.yaml"))
        self.assertEqual(code, 0, out)
        self.assertNotIn("LAYOUT_WARN", out)


if __name__ == "__main__":
    unittest.main()
