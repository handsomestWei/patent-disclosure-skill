from __future__ import annotations

import hashlib
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from emit_tracker import main as emit
from init_docket import empty_docket
from track_changes import main as track
from validate_docket import load_docket, main as validate, validate_docket


F1 = "belt:claims:v1:C1:F1"
OTHER = "belt:claims:v2:C1:F1"
CHAIN = (F1, "example", "fig", "check")


class MaterialImpactTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "docket.yaml"
        self.params = self.root / "parameters.json"
        self.params.write_text('{"pitch":4,"width":8}', encoding="utf-8")
        self.file = self.root / "补充.md"
        self.file.write_text("补充说明", encoding="utf-8")
        self.proof = self.root / "review.md"
        self.proof.write_text("已核对原始数据和附图", encoding="utf-8")
        doc = empty_docket(case_id="belt", start_mode="from_application",
                           patent_type="invention", max_rounds=3, application_dir="app")
        doc["rounds"] = [{"n": 1, "notes": "原有记录"}]
        doc["material_tracking"] = {
            "materials": {
                "pitch": {"path": self.params.name, "version": "v1", "pointer": "/pitch"},
                "width": {"path": self.params.name, "version": "v1", "pointer": "/width"},
                "note": {"path": self.file.name, "version": "v1"},
            },
            # 故意逆序声明依赖，且两个权要版本使用相同尾号。
            "records": {
                "check": {"kind": "check", "depends_on": ["fig", F1]},
                "fig": {"kind": "figure", "depends_on": ["example"]},
                "example": {"kind": "embodiment", "depends_on": [F1]},
                F1: {"kind": "feature", "depends_on": ["pitch"]},
                OTHER: {"kind": "feature", "depends_on": ["width"]},
                "search": {"kind": "search", "depends_on": [OTHER, "note"]},
            },
        }
        self.save(doc)
        self.args = ["--yaml", str(self.path)]
        self.log = io.StringIO()
        contexts = [redirect_stdout(self.log), redirect_stderr(self.log)]
        for context in contexts:
            context.__enter__()
            self.addCleanup(context.__exit__, None, None, None)

    def save(self, doc):
        self.path.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")

    def latest(self):
        return load_docket(self.path)["impact_history"][-1]

    def run_track(self, expected, *options):
        code = track(self.args + list(options))
        self.assertEqual(code, expected, self.log.getvalue())

    def confirm(self, expected, *ids):
        self.run_track(expected, "--reviewed", *ids, "--evidence", self.proof.name)

    def baseline(self):
        self.run_track(1)
        self.assertEqual({p["status"] for p in self.latest()["pending"].values()}, {"unconfirmed"})
        self.confirm(0, *CHAIN, OTHER, "search")
        self.assertEqual(self.latest()["pending"], {})

    def test_parameter_change_is_transitive_scoped_and_idempotent(self):
        self.baseline()
        old = load_docket(self.path)
        self.params.write_text('{"pitch":5,"width":8}', encoding="utf-8")
        self.assertEqual(validate(self.args), 2)
        before = self.path.read_bytes()
        self.run_track(1, "--check")
        self.confirm(2, *CHAIN)
        self.assertEqual(self.path.read_bytes(), before)
        self.run_track(1)
        event = self.latest()
        self.assertEqual(event["changed"], ["pitch"])
        self.assertEqual(set(event["pending"]), set(CHAIN))
        self.assertEqual(event["pending"]["fig"], {"status": "needs_review", "causes": ["example"]})
        self.assertEqual(event["observed"]["width"]["sha256"], hashlib.sha256(self.params.read_bytes()).hexdigest())
        self.assertEqual(event["observed"]["width"]["value_sha256"],
                         old["impact_history"][0]["observed"]["width"]["value_sha256"])
        after = self.path.read_bytes()
        self.run_track(1)
        self.assertEqual(after, self.path.read_bytes())
        self.assertEqual(emit(self.args), 0)
        tracker = (self.root / "TRACKER.md").read_text(encoding="utf-8")
        self.assertIn(F1, tracker)
        self.assertNotIn(OTHER, tracker)
        self.assertNotIn("search", tracker)
        self.confirm(2, "fig")
        self.confirm(1, F1)
        self.assertEqual(set(self.latest()["pending"]), set(CHAIN[1:]))
        self.confirm(0, *CHAIN[1:])
        new = load_docket(self.path)
        self.assertEqual(new["impact_history"][:2], old["impact_history"])
        self.assertEqual(new["rounds"], old["rounds"])
        self.assertEqual(new["round"], 1)
        self.assertEqual(validate(self.args), 0)

    def test_whole_file_and_version_only_and_reversion(self):
        self.baseline()
        self.file.write_text("新内容", encoding="utf-8")
        self.run_track(1)
        self.assertEqual(set(self.latest()["pending"]), {"search"})
        self.file.write_text("补充说明", encoding="utf-8")
        self.run_track(1)
        self.confirm(0, "search")
        doc = load_docket(self.path)
        doc["material_tracking"]["materials"]["note"]["version"] = "v2"
        self.save(doc)
        self.run_track(1)
        self.assertEqual(self.latest()["changed"], ["note"])
        self.assertEqual(set(self.latest()["pending"]), {"search"})
        self.assertEqual(load_docket(self.path)["impact_history"][0]["spec"]["materials"]["note"]["version"], "v1")

    def test_missing_file_unknown_version_and_unresolved_reference(self):
        self.baseline()
        self.file.unlink()
        doc = load_docket(self.path)
        spec = doc["material_tracking"]
        spec["materials"]["pitch"]["version"] = "unspecified"
        spec["records"]["fig"]["depends_on"].append("missing")
        self.save(doc)
        self.run_track(1)
        self.assertEqual(set(self.latest()["unknown"]), {"note", "pitch"})
        pending = self.latest()["pending"]
        self.assertNotIn(OTHER, pending)
        self.assertEqual(pending["check"]["status"], "unknown")
        self.assertIn("missing", pending["fig"]["causes"])
        self.confirm(2, F1)
        self.confirm(2, "search")
        self.file.write_text("补充说明", encoding="utf-8")
        self.run_track(1)
        self.assertEqual(self.latest()["pending"]["search"]["status"], "needs_review")
        self.confirm(1, "search")

    def test_missing_or_ambiguous_json_never_matches(self):
        self.baseline()
        for body in ('{"width":8}', '{"pitch":null,"width":8}', '{"pitch":4,"pitch":5}', '{}', ''):
            self.params.write_text(body, encoding="utf-8")
            self.run_track(1)
            self.assertEqual(self.latest()["pending"][F1]["status"], "unknown")
            self.confirm(2, F1)

    def test_changed_dependency_only_marks_affected_branch(self):
        self.baseline()
        doc = load_docket(self.path)
        doc["material_tracking"]["records"]["example"]["depends_on"].append(OTHER)
        self.save(doc)
        self.run_track(1)
        self.assertEqual(self.latest()["changed"], [])
        self.assertEqual(set(self.latest()["pending"]), set(CHAIN[1:]))
        self.run_track(2, "--reviewed", "example", "--evidence", "missing")
        self.run_track(2, "--reviewed", "example")
        self.confirm(2, "F1")

    def test_reordering_references_does_not_invalidate_records(self):
        self.baseline()
        doc = load_docket(self.path)
        doc["material_tracking"]["records"]["search"]["depends_on"].reverse()
        self.save(doc)
        self.run_track(0)
        self.assertEqual(self.latest()["pending"], {})

    def test_qualified_material_version_conflict_is_unknown(self):
        doc = load_docket(self.path)
        spec = doc["material_tracking"]
        material = "belt:disclosure:v2:P0001"
        spec["materials"][material] = spec["materials"].pop("pitch")
        spec["records"][F1]["depends_on"] = [material]
        self.save(doc)
        self.run_track(1)
        self.assertIn(material, self.latest()["unknown"])
        self.assertEqual(self.latest()["pending"][F1]["status"], "unknown")
        self.confirm(2, F1)

    def test_invalid_graph_and_wrong_case_do_not_overwrite_history(self):
        self.baseline()
        base = self.path.read_bytes()
        for deps in ([], ["fig"], ["other:claims:v1:C1:F1"], ["belt:claims:unspecified:C1:F1"]):
            self.path.write_bytes(base)
            doc = load_docket(self.path)
            doc["material_tracking"]["records"][F1]["depends_on"] = deps
            self.save(doc)
            before = self.path.read_bytes()
            self.run_track(2)
            self.assertEqual(before, self.path.read_bytes())
        self.path.write_bytes(base + b"\nmaterial_tracking: {}\n")
        self.run_track(2)

    def test_retirement_is_explicit_and_history_survives(self):
        self.baseline()
        doc = load_docket(self.path)
        spec = doc["material_tracking"]
        del spec["records"]["search"]
        del spec["materials"]["note"]
        self.save(doc)
        self.run_track(2)
        spec["retired"] = ["search", "note"]
        self.save(doc)
        self.run_track(0)
        self.assertIn("search", load_docket(self.path)["impact_history"][0]["spec"]["records"])

    def test_terminal_guard_and_history_mismatch(self):
        self.baseline()
        doc = load_docket(self.path)
        doc["phase"] = "terminal_complete"
        self.save(doc)
        self.assertEqual(validate(self.args), 0)
        self.params.write_text('{"pitch":5,"width":8}', encoding="utf-8")
        self.assertEqual(validate(self.args), 2)
        self.run_track(1)
        self.assertEqual(validate(self.args), 2)
        self.assertEqual(emit(self.args), 0)
        text = (self.root / "TRACKER.md").read_text(encoding="utf-8")
        self.assertIn("历史终态", text)
        self.assertNotIn("清单可关", text)
        doc = load_docket(self.path)
        self.assertEqual(doc["phase"], "terminal_complete")
        doc["impact_history"][-1]["pending"] = {}
        self.assertTrue(validate_docket(doc))
        self.save(doc)
        self.run_track(2)

    def test_untracked_legacy_and_unmapped_material(self):
        doc = load_docket(self.path)
        del doc["material_tracking"]
        self.save(doc)
        self.assertEqual(validate(self.args), 0)
        self.assertEqual(emit(self.args), 0)
        self.run_track(2)
        self.assertNotIn("impact_history", load_docket(self.path))
        doc["material_tracking"] = {"materials": {"m": {"path": self.file.name, "version": "v1"}}, "records": {}}
        self.save(doc)
        self.run_track(1)
        self.assertIn("m", self.latest()["unknown"])


if __name__ == "__main__":
    unittest.main()
