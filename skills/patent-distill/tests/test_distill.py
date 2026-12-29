# -*- coding: utf-8 -*-
from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG / "tools"))

from classify_distill import main as classify_main
from classify_inputs import ROLES, classify_file, normalize_patent_text, plan_batch, shown_path
from distill_paths import normalize_profile_id
from distill_validate import validate_dir, validate_playbook, validate_profile
from init_distill import empty_playbook, init_profile, main as init_main
from validate_distill import main as validate_main


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _link(link: Path, target: Path, *, directory: bool = False) -> None:
    """真实文件别名也可用硬链接；循环和悬空链接必须依赖真实符号链接。"""
    try:
        link.symlink_to(target, target_is_directory=directory)
    except OSError as exc:
        if getattr(exc, "winerror", None) != 1314:
            raise
        source = link.parent / target
        if directory or not source.is_file():
            raise unittest.SkipTest("创建真实符号链接需要 Windows 开发者模式或相应权限") from exc
        link.hardlink_to(source)


def _run_cli(root: Path, paths: list[str], *extra: str) -> tuple[int, str]:
    """跑一次 classify_distill，产物写到 root/out，返回 ``(退出码, stderr)``。"""
    buf = io.StringIO()
    with contextlib.redirect_stderr(buf), contextlib.redirect_stdout(io.StringIO()):
        code = classify_main([*paths, "--out-root", str(root / "out"), *extra])
    return code, buf.getvalue()


def _profile(**overrides: object) -> dict:
    base = {
        "schema": "patent-distill",
        "version": 1,
        "profile_id": "acme-inv",
        "patent_type": "invention",
        "ownership": "own",
        "suggested_industry": "电池",
        "industry": "",
        "industry_confirmed": False,
        "samples_confirmed": True,
        "tracks": ["strategy"],
        "inputs": [
            {"role": "disclosure", "path": "disclosure.md"},
            {"role": "application", "path": "application.md"},
        ],
        "evidence": {
            "has_disclosure": True,
            "has_application": True,
            "has_publication": False,
            "publication_pair": False,
            "has_family": False,
        },
        "style": {"enabled": False, "kinds": [], "status": "draft"},
        "strategy": {"enabled": True, "strength": "strong", "status": "confirmed", "callable": True},
    }
    base.update(overrides)
    return base


class ProfileIdTests(unittest.TestCase):
    def test_rejects_blank_and_path(self) -> None:
        with self.assertRaises(ValueError):
            normalize_profile_id(" ")
        with self.assertRaises(ValueError):
            normalize_profile_id("a/b")


class ValidateTests(unittest.TestCase):
    def test_strong_confirmed_profile_ok(self) -> None:
        self.assertEqual(validate_profile(_profile()), [])

    def test_third_party_cannot_confirm(self) -> None:
        profile = _profile(
            ownership="third_party",
            inputs=[{"role": "publication", "path": "pub.pdf"}],
            evidence={
                "has_disclosure": False,
                "has_application": False,
                "has_publication": True,
                "publication_pair": False,
                "has_family": False,
            },
            strategy={"enabled": True, "strength": "observe", "status": "confirmed"},
        )
        errors = validate_profile(profile)
        self.assertTrue(any("draft" in item for item in errors))

    def test_strength_must_match_inputs(self) -> None:
        profile = _profile(strategy={"enabled": True, "strength": "weak", "status": "draft"})
        errors = validate_profile(profile)
        self.assertTrue(any("strong" in item for item in errors))

    def test_playbook_rejects_todo_and_long_claim(self) -> None:
        profile = _profile()
        playbook = empty_playbook(profile)
        playbook["status"] = "confirmed"
        playbook["strength"] = "strong"
        errors = validate_playbook(playbook, profile)
        self.assertTrue(any("when_writing_claims" in item for item in errors))
        playbook["apply"] = {
            "when_writing_disclosure": "本案事实只来自当前交底。",
            "when_writing_claims": "独权只收必要特征。",
            "when_writing_spec": "先写够独权支持。",
        }
        playbook["claims"]["independent_grain"] = "x" * 90
        errors = validate_playbook(playbook, profile)
        self.assertTrue(any("过长" in item for item in errors))

    def test_playbook_rejects_sample_sentence_and_param(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            application = root / "application.md"
            _write(
                application,
                "1. 一种纠偏方法，其特征在于，仅当距离和变化率同时超过阈值时反向调节。\n"
                "实施例中距离阈值为 4 mm。\n",
            )
            directory = init_profile(
                profile_id="acme-inv",
                patent_type="invention",
                ownership="own",
                tracks=["strategy"],
                root=root / "out",
            )
            profile = _profile(
                inputs=[{"role": "application", "path": application.as_posix()}],
                evidence={
                    "has_disclosure": False,
                    "has_application": True,
                    "has_publication": False,
                    "publication_pair": False,
                    "has_family": False,
                },
                strategy={"enabled": True, "strength": "weak", "status": "draft", "callable": True},
            )
            (directory / "profile.yaml").write_text(
                yaml.safe_dump(profile, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            _write(directory / "策略观察.md", "观察：独权卡住双条件。\n")
            playbook = empty_playbook(profile)
            playbook["status"] = "draft"
            playbook["strength"] = "weak"
            playbook["must_not_copy"] = ["样本事实", "样本参数", "样本部件"]
            playbook["apply"] = {
                "when_writing_disclosure": "本案事实只来自当前交底。",
                "when_writing_claims": "独权只收必要特征。",
                "when_writing_spec": "先写够独权支持。",
            }
            playbook["apply"]["when_writing_claims"] = "仅当距离和变化率同时超过阈值时反向调节"
            (directory / "playbook.yaml").write_text(
                yaml.safe_dump(playbook, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            errors = validate_dir(directory)
            self.assertTrue(any("样本原句或参数" in item for item in errors))
            playbook["apply"]["when_writing_claims"] = "阈值取 4 mm。"
            (directory / "playbook.yaml").write_text(
                yaml.safe_dump(playbook, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            errors = validate_dir(directory)
            self.assertTrue(any("样本原句或参数" in item for item in errors))
            playbook["apply"]["when_writing_claims"] = "独权只收必要特征。"
            (directory / "playbook.yaml").write_text(
                yaml.safe_dump(playbook, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            self.assertEqual(validate_dir(directory), [])

    def test_layout_needs_family(self) -> None:
        profile = _profile()
        playbook = empty_playbook(profile)
        playbook["status"] = "confirmed"
        playbook["strength"] = "strong"
        playbook["apply"] = {
            "when_writing_disclosure": "按必要和优选切开。",
            "when_writing_claims": "参数不进独权。",
            "when_writing_spec": "实施例先撑权要。",
        }
        playbook["layout"] = {"enabled": True, "pattern": "core_plus_peripheral"}
        errors = validate_playbook(playbook, profile)
        self.assertTrue(any("layout.enabled" in item for item in errors))


class DirTests(unittest.TestCase):
    def test_skeleton_is_not_deliverable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = init_profile(
                profile_id="acme-inv",
                patent_type="invention",
                ownership="own",
                tracks=["style", "strategy"],
                root=Path(tmp),
            )
            errors = validate_dir(directory)
            self.assertTrue(errors)

    def test_filled_style_and_strategy_ok(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            disclosure = root / "disclosure.md"
            application = root / "application.md"
            _write(disclosure, "交底")
            _write(application, "申请")
            directory = init_profile(
                profile_id="acme-inv",
                patent_type="invention",
                ownership="own",
                tracks=["style"],
                root=root / "out",
            )
            profile = _profile(
                tracks=["style"],
                inputs=[{"role": "application", "path": application.as_posix()}],
                evidence={
                    "has_disclosure": False,
                    "has_application": True,
                    "has_publication": False,
                    "publication_pair": False,
                    "has_family": False,
                },
                style={"enabled": True, "kinds": ["application"], "status": "confirmed"},
                strategy={"enabled": False, "strength": "none", "status": "draft"},
            )
            (directory / "profile.yaml").write_text(
                yaml.safe_dump(profile, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            _write(directory / "style.md", "# 文风\n\n短句，先问题后结构。\n")
            _write(directory / "sections" / "application.md", "权要用短句。\n")
            _write(
                directory / "samples.md",
                f"# 样本\n\n{application.as_posix()}\n",
            )
            self.assertEqual(validate_dir(directory), [])
            self.assertEqual(validate_main(["--dir", str(directory)]), 0)

    def test_init_rejects_style_from_others(self) -> None:
        code = init_main(
            ["--profile-id", "x", "--patent-type", "invention", "--ownership", "third_party", "--tracks", "style"]
        )
        self.assertEqual(code, 2)


class ClassifyTests(unittest.TestCase):
    def test_disclosure_and_application_default_both(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            disclosure = root / "交底.md"
            application = root / "申请.md"
            _write(disclosure, "# 技术交底书\n\n本发明技术方案\n现有技术存在的缺点\n欲保护点\n")
            _write(application, "权利要求书\n\n1. 一种方法，其特征在于\n技术领域\n")
            files = [classify_file(disclosure), classify_file(application)]
            self.assertEqual([item["role"] for item in files], ["disclosure", "application"])
            planned = plan_batch(files, batch_id="case", ownership="")
            self.assertEqual(planned["patent_type"], "invention")
            self.assertEqual(planned["asks"], [])
            self.assertEqual(planned["style"]["tracks"], ["style"])
            self.assertEqual(planned["style"]["inputs"][0]["role"], "application")
            self.assertEqual(len(planned["cases"]), 1)
            self.assertEqual(planned["cases"][0]["strategy"]["strength"], "strong")
            self.assertEqual(
                [item["role"] for item in planned["cases"][0]["inputs"]],
                ["application", "disclosure"],
            )
            code = classify_main([str(disclosure), str(application), "--out-root", str(root / "out")])
            self.assertEqual(code, 0)
            saved = yaml.safe_load((root / "out" / "交底" / "profile.yaml").read_text(encoding="utf-8"))
            self.assertEqual(saved["tracks"], ["style"])
            case = yaml.safe_load((root / "out" / "交底" / "cases" / "申请" / "profile.yaml").read_text(encoding="utf-8"))
            self.assertEqual(case["tracks"], ["strategy"])

    def test_publication_defaults_to_observe_strategy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pub = Path(tmp) / "CN119961390A.pdf"
            _write(pub, "国家知识产权局\n申请公布号 CN119961390A\n权利要求书\n其特征在于\n")
            item = classify_file(pub)
            self.assertEqual(item["role"], "publication_a")
            self.assertEqual(item["patent_type"], "invention")
            planned = plan_batch([item], batch_id="pub", ownership="")
            self.assertEqual(planned["asks"], [])
            self.assertIsNone(planned["style"])
            self.assertEqual(planned["cases"][0]["tracks"], ["strategy"])
            self.assertEqual(planned["cases"][0]["strategy"]["strength"], "observe")

    def test_type_conflict_asks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            invention = root / "a.md"
            utility = root / "b.md"
            _write(invention, "# 技术交底书\n本发明\n欲保护点\n现有技术存在的缺点\n")
            _write(utility, "# 技术交底书\n本实用新型\n欲保护点\n现有技术存在的缺点\n")
            planned = plan_batch(
                [classify_file(invention), classify_file(utility)],
                batch_id="mix",
                ownership="",
            )
            self.assertTrue(any("patent_type" in ask for ask in planned["asks"]))

    def test_two_applications_merge_style_and_split_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "甲申请.md"
            second = root / "乙申请.md"
            text = "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n"
            _write(first, text)
            _write(second, text)
            planned = plan_batch([classify_file(first), classify_file(second)], batch_id="batch", ownership="")
            self.assertEqual(len(planned["style"]["inputs"]), 2)
            self.assertEqual(len(planned["cases"]), 2)
            self.assertEqual(
                {item["profile_id"] for item in planned["cases"]},
                {"甲申请", "乙申请"},
            )

    def test_grant_front_page_is_publication_b(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "CN112540831B.pdf"
            _write(
                path,
                "国家知识产权局\n申请公布号 CN 112540831 A\n授 权 公 告 号 CN 112540831 B\n权利要求书\n其特征在于\n",
            )
            item = classify_file(path)
            self.assertEqual(item["role"], "publication_b")
            self.assertEqual(item["grant_pub"], "CN112540831B")
            self.assertEqual(item["laid_open_pub"], "CN112540831A")
            planned = plan_batch([item], batch_id="grant", ownership="third_party")
            evidence = planned["cases"][0]["evidence"]
            self.assertEqual(evidence["pair_in_batch"], False)
            self.assertEqual(planned["cases"][0]["strategy"]["callable"], False)

    def test_normalize_rejoins_page_break(self) -> None:
        raw = (
            "5.一种神经网络处理器的控制方法，其特征在于，所述方法应用于多核神经网络处理\n"
            "权　利　要　求　书 1/3 页\n"
            "2\n"
            "CN111191777B\n"
            "器中，所述方法包括：\n"
        )
        text = normalize_patent_text(raw)
        self.assertIn("神经网络处理器中，所述方法包括：", text)
        self.assertNotIn("权利要求书", text)
        self.assertNotIn("， ", normalize_patent_text("处理器， 其特征在于"))

    def test_cited_prior_art_number_is_not_own_kind(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "说明书.md"
            _write(
                spec,
                "## 技术领域\n本发明涉及调度。\n## 背景技术\n中国专利申请（公布号：CN216060518U）公开了结构。\n## 具体实施方式\n",
            )
            item = classify_file(spec)
            self.assertEqual(item["role"], "application")
            self.assertEqual(item["patent_type"], "invention")
            self.assertNotIn("种类码", item.get("type_reason") or "")

    def test_four_piece_application_is_one_case(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            disclosure = root / "交底.md"
            app_dir = root / "example_case_20261126"
            app_dir.mkdir()
            _write(disclosure, "# 技术交底书\n\n本发明技术方案\n现有技术存在的缺点\n欲保护点\n")
            _write(app_dir / "权利要求书.md", "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n")
            _write(
                app_dir / "说明书.md",
                "## 技术领域\n本发明涉及调度。\n## 背景技术\n中国专利申请（公布号：CN119781913A）公开了排序。\n## 发明内容\n## 附图说明\n## 具体实施方式\n",
            )
            _write(app_dir / "说明书摘要.md", "# 说明书摘要\n本发明采集指标并派发。\n")
            _write(app_dir / "说明书附图.md", "# 说明书附图\n图1为系统示意图。\n")
            files = [
                classify_file(disclosure),
                classify_file(app_dir / "权利要求书.md"),
                classify_file(app_dir / "说明书.md"),
                classify_file(app_dir / "说明书摘要.md"),
                classify_file(app_dir / "说明书附图.md"),
            ]
            self.assertEqual(files[0]["role"], "disclosure")
            self.assertEqual({item["role"] for item in files[1:]}, {"application"})
            planned = plan_batch(files, batch_id="batch", ownership="")
            self.assertEqual(planned["asks"], [])
            self.assertEqual(len(planned["cases"]), 1)
            self.assertEqual(planned["cases"][0]["profile_id"], "example_case_20261126")
            roles = [item["role"] for item in planned["cases"][0]["inputs"]]
            self.assertEqual(roles.count("application"), 4)
            self.assertEqual(roles.count("disclosure"), 1)
            self.assertEqual(len(planned["style"]["inputs"]), 4)
            self.assertEqual(validate_profile(planned["cases"][0]), [])
            self.assertEqual(validate_profile(planned["style"]), [])

    def test_unknown_file_asks_role(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            note = Path(tmp) / "note.md"
            _write(note, "今天开会讨论进度。")
            planned = plan_batch([classify_file(note)], batch_id="note", ownership="")
    def test_role_answer_closes_the_ask(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            note = root / "项目技术方案.md"
            application = root / "申请.md"
            _write(note, "# 智能仓储调度项目技术方案\n\n## 方案\n按货架热力分区派单。\n")
            _write(application, "权利要求书\n\n1. 一种调度方法，其特征在于\n本发明\n技术领域\n")
            common = [str(note), str(application), "--profile-id", "case", "--out-root", str(root / "out")]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                self.assertEqual(classify_main(list(common)), 3)
            self.assertIn("DISTILL_ASK: role", buf.getvalue())
            self.assertFalse((root / "out").exists())
            self.assertEqual(classify_main(common + ["--role", f"{note}=disclosure"]), 0)
            saved = yaml.safe_load(
                (root / "out" / "case" / "cases" / "申请" / "profile.yaml").read_text(encoding="utf-8")
            )
            self.assertEqual([item["role"] for item in saved["inputs"]], ["application", "disclosure"])
            self.assertTrue(saved["evidence"]["has_disclosure"])
            self.assertEqual(saved["strategy"]["strength"], "strong")

    def test_patent_type_answer_closes_the_ask(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            application = root / "申请.md"
            _write(application, "权利要求书\n\n1. 一种方法，其特征在于\n技术领域\n背景技术\n")
            common = [str(application), "--profile-id", "case", "--out-root", str(root / "out")]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                self.assertEqual(classify_main(list(common)), 3)
            self.assertIn("DISTILL_ASK: patent_type", buf.getvalue())
            self.assertEqual(classify_main(common + ["--patent-type", "utility_model"]), 0)
            saved = yaml.safe_load((root / "out" / "case" / "profile.yaml").read_text(encoding="utf-8"))
            self.assertEqual(saved["patent_type"], "utility_model")

    def test_bad_answers_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            note = root / "note.md"
            _write(note, "今天开会讨论进度。")
            common = [str(note), "--out-root", str(root / "out")]
            self.assertEqual(classify_main(list(common) + ["--role", "disclosure"]), 2)
            self.assertEqual(classify_main(list(common) + ["--role", "note.md=patent"]), 2)
            missing = root / "别的文件.md"
            self.assertEqual(classify_main(list(common) + ["--role", f"{missing}=disclosure"]), 2)
            self.assertFalse((root / "out").exists())

    def test_patent_type_does_not_override_kind_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pub = root / "CN112540831B.pdf"
            _write(pub, "国家知识产权局\n授 权 公 告 号 CN 112540831 B\n权利要求书\n其特征在于\n")
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = classify_main(
                    [
                        str(pub),
                        "--out-root",
                        str(root / "out"),
                        "--ownership",
                        "third_party",
                        "--patent-type",
                        "utility_model",
                    ]
                )
            self.assertEqual(code, 2)
            self.assertIn("种类码", buf.getvalue())
            self.assertFalse((root / "out").exists())

    def test_patent_type_answer_overrides_word_detected_type(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "甲申请.md"
            second = root / "乙申请.md"
            _write(first, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            _write(second, "权利要求书\n\n1. 一种装置，其特征在于\n本实用新型\n技术领域\n")
            common = [str(first), str(second), "--profile-id", "batch", "--out-root", str(root / "out")]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                self.assertEqual(classify_main(list(common)), 3)
            self.assertIn("请拆开", buf.getvalue())
            self.assertEqual(classify_main(common + ["--patent-type", "invention"]), 0)
            saved = yaml.safe_load(
                (root / "out" / "batch" / "cases" / "乙申请" / "profile.yaml").read_text(encoding="utf-8")
            )
            self.assertEqual(saved["patent_type"], "invention")

    def test_role_answer_overrides_detected_role(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            draft = root / "草稿.md"
            application = root / "申请.md"
            _write(draft, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n")
            _write(application, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            code = classify_main(
                [
                    str(draft),
                    str(application),
                    "--profile-id",
                    "batch",
                    "--out-root",
                    str(root / "out"),
                    "--role",
                    f"{draft}=disclosure",
                ]
            )
            self.assertEqual(code, 0)
            saved = yaml.safe_load(
                (root / "out" / "batch" / "cases" / "申请" / "profile.yaml").read_text(encoding="utf-8")
            )
            self.assertEqual([item["role"] for item in saved["inputs"]], ["application", "disclosure"])

    def test_kind_code_wins_when_text_contradicts_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pub = root / "稿.md"
            _write(pub, "国家知识产权局\n授 权 公 告 号 CN 112540831 B\n本实用新型涉及调度。\n")
            common = [str(pub), "--out-root", str(root / "out"), "--ownership", "third_party"]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                self.assertEqual(classify_main(list(common)), 3)
            self.assertIn("DISTILL_ASK: patent_type", buf.getvalue())
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = classify_main(common + ["--patent-type", "utility_model"])
            self.assertEqual(code, 2)
            self.assertIn("种类码", buf.getvalue())
            self.assertFalse((root / "out").exists())
            self.assertEqual(classify_main(common + ["--patent-type", "invention"]), 0)
            profiles = sorted((root / "out").rglob("profile.yaml"))
            self.assertEqual(len(profiles), 1)
            saved = yaml.safe_load(profiles[0].read_text(encoding="utf-8"))
            self.assertEqual(saved["patent_type"], "invention")

    def test_role_answer_keeps_equals_and_edge_spaces_in_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            equals = root / "x=y.md"
            spaced = root / " 前空格.md"
            application = root / "申请.md"
            for path in (equals, spaced):
                _write(path, "# 项目技术方案\n按区域排程。\n")
            _write(application, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = classify_main(
                    [
                        str(equals),
                        str(application),
                        "--profile-id",
                        "case",
                        "--out-root",
                        str(root / "out"),
                        "--role",
                        f"{equals}=disclosure",
                    ]
                )
            self.assertEqual(code, 0)
            self.assertIn(f"DISTILL_ROLE: {equals.as_posix()} disclosure", out.getvalue())
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = classify_main(
                    [
                        str(spaced),
                        str(application),
                        "--profile-id",
                        "spaced",
                        "--out-root",
                        str(root / "out"),
                        "--role",
                        f"{spaced}=disclosure",
                    ]
                )
            self.assertEqual(code, 0)
            self.assertIn(f"DISTILL_ROLE: {spaced.as_posix()} disclosure", out.getvalue())

    def test_conflicting_role_answers_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            note = root / "x.md"
            application = root / "申请.md"
            _write(note, "# 项目技术方案\n按区域排程。\n")
            _write(application, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            common = [str(note), str(application), "--profile-id", "case", "--out-root", str(root / "out")]
            (root / "sub").mkdir()
            alias = str(root / "sub" / ".." / "x.md")
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = classify_main(list(common) + ["--role", f"{note}=disclosure", "--role", f"{alias}=application"])
            self.assertEqual(code, 2)
            self.assertIn("不同角色", buf.getvalue())
            self.assertFalse((root / "out").exists())
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = classify_main(list(common) + ["--role", f"{note}=disclosure", "--role", f"{alias}=disclosure"])
            self.assertEqual(code, 0)
            self.assertIn(f"DISTILL_ROLE: {note.as_posix()} disclosure", out.getvalue())
            self.assertNotIn("原判 disclosure", out.getvalue())

    def test_alias_answer_hitting_the_same_file_twice_is_rejected(self) -> None:
        # 用别名作答、同时命中同一文件的两个条目、又要改判：说不清落到哪一个，报错
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            note = root / "x.md"
            application = root / "申请.md"
            _write(note, "# 项目技术方案\n按区域排程。\n")
            _write(application, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            (root / "sub").mkdir()
            alias = str(root / "sub" / ".." / "x.md")
            _link(root / "link.md", note)
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = classify_main(
                    [
                        str(note),
                        alias,
                        str(application),
                        "--out-root",
                        str(root / "out"),
                        "--role",
                        f"{root / 'link.md'}=disclosure",
                    ]
                )
            self.assertEqual(code, 2)
            self.assertIn("同一文件传了两次", buf.getvalue())
            self.assertFalse((root / "out").exists())

    def test_duplicate_inputs_without_role_answers_are_not_rejected(self) -> None:
        # 不带角色回答时保持原有行为：重复的位置参数照常建档，不新增拦截
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            application = root / "申请.md"
            _write(application, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            (root / "sub").mkdir()
            alias = str(root / "sub" / ".." / "申请.md")
            common = [str(application), alias, "--profile-id", "case", "--out-root", str(root / "out")]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(classify_main(list(common)), 0)
            self.assertTrue((root / "out" / "case" / "profile.yaml").exists())

    def test_manual_role_on_unreadable_file_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            broken = root / "broken.docx"
            broken.write_bytes(b"not a zip")
            common = [
                str(broken),
                "--out-root",
                str(root / "out"),
                "--role",
                f"{broken}=application",
                "--patent-type",
                "invention",
            ]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = classify_main(list(common))
            self.assertEqual(code, 2)
            self.assertIn("读不到正文", buf.getvalue())
            self.assertFalse((root / "out").exists())

    def test_parse_role_keeps_whitespace_only_path(self) -> None:
        from classify_inputs import parse_role_args

        roles, error = parse_role_args(["   =disclosure"])
        self.assertEqual(error, "")
        self.assertEqual(roles, [("   ", "disclosure")])

    def test_kind_code_protection_follows_the_upstream_detector(self) -> None:
        # 保护的范围与工具原有的取号规则一致：同一行的「授权公告号 CN…」或文件名里的号才认得出。
        # 标签带冒号、或标签与号码分占两行时工具认不出，人工指定的类型照常生效。
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            same_line = root / "甲.md"
            colon = root / "乙.md"
            split_lines = root / "丙.md"
            _write(same_line, "国家知识产权局\n授权公告号 CN219123459U\n本发明涉及调度。\n")
            _write(colon, "授权公告号：CN219123459U\n本发明涉及调度。\n")
            _write(split_lines, "授权公告号\nCN219123459U\n本发明涉及调度。\n")
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = classify_main(
                    [str(same_line), "--out-root", str(root / "out"), "--ownership", "third_party", "--patent-type", "invention"]
                )
            self.assertEqual(code, 2)
            self.assertIn("种类码是 U", buf.getvalue())
            self.assertFalse((root / "out").exists())
            for index, path in enumerate((colon, split_lines)):
                code = classify_main(
                    [str(path), "--out-root", str(root / f"out{index}"), "--ownership", "third_party", "--patent-type", "utility_model"]
                )
                self.assertEqual(code, 0, index)
                saved = yaml.safe_load(next((root / f"out{index}").rglob("profile.yaml")).read_text(encoding="utf-8"))
                self.assertEqual(saved["patent_type"], "utility_model", index)

    def test_short_profile_id_prefix_still_works(self) -> None:
        # --p 原是 --profile-id 的唯一缩写；新增 --patent-type 后不能让它变成歧义前缀
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            application = root / "申请.md"
            _write(application, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            for index, form in enumerate((["--p", "case"], ["--p=case"], ["--pr", "case"], ["--profile", "case"])):
                out_root = root / f"out{index}"
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = classify_main([str(application), *form, "--out-root", str(out_root)])
                self.assertEqual(code, 0, form)
                self.assertTrue((out_root / "case" / "profile.yaml").exists(), form)

    def test_partial_answer_still_asks_for_the_rest(self) -> None:
        # 一次只答一问：剩下那一问照旧用退出码 3 追问，不写产物；答齐后建档
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            neutral = root / "neutral.md"
            unknown = root / "unknown=材料.md"
            _write(neutral, "权利要求书\n\n1. 一种方法，其特征在于\n")
            _write(unknown, "今天开会讨论进度。")
            common = [str(neutral), str(unknown), "--profile-id", "case", "--out-root", str(root / "out")]
            role = ["--role", f"{unknown}=disclosure"]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                self.assertEqual(classify_main(list(common) + role), 3)
            self.assertIn("DISTILL_ASK: patent_type", buf.getvalue())
            self.assertNotIn("DISTILL_ASK: role", buf.getvalue())
            self.assertFalse((root / "out").exists())
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                self.assertEqual(classify_main(list(common) + ["--patent-type", "invention"]), 3)
            self.assertIn("DISTILL_ASK: role", buf.getvalue())
            self.assertFalse((root / "out").exists())
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(classify_main(common + role + ["--patent-type", "invention"]), 0)
            saved = yaml.safe_load(next((root / "out").rglob("profile.yaml")).read_text(encoding="utf-8"))
            self.assertEqual(saved["patent_type"], "invention")

    def test_role_answer_matching_detected_role_needs_no_text(self) -> None:
        # 原判已由文件名认出角色：原样确认不算改动，不要求正文可读，产物与不确认时相同
        import shutil

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pub = root / "CN119123460B.md"
            _write(pub, "")
            common = [str(pub), "--out-root", str(root / "out"), "--ownership", "third_party"]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(classify_main(list(common)), 0)
            plain = yaml.safe_load(next((root / "out").rglob("profile.yaml")).read_text(encoding="utf-8"))
            shutil.rmtree(root / "out")
            self.assertEqual(classify_main(common + ["--role", f"{pub}=publication_b"]), 0)
            confirmed = yaml.safe_load(next((root / "out").rglob("profile.yaml")).read_text(encoding="utf-8"))
            self.assertEqual(confirmed, plain)

    def test_files_named_like_the_short_option_still_work(self) -> None:
        # 参数结束符 -- 之后是文件名：即使长得像 --p 也不能被改写成选项
        import os

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root / "--p", "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            _write(root / "--p=样例", "权利要求书\n\n1. 一种装置，其特征在于\n本发明\n技术领域\n")
            previous = os.getcwd()
            os.chdir(root)
            try:
                for index, name in enumerate(("--p", "--p=样例")):
                    out_root = root / f"out{index}"
                    out = io.StringIO()
                    with contextlib.redirect_stdout(out):
                        code = classify_main(["--profile-id", "case", "--out-root", str(out_root), "--", name])
                    self.assertEqual(code, 0, name)
                    self.assertTrue((out_root / "case" / "profile.yaml").exists(), name)
            finally:
                os.chdir(previous)

    def test_role_answer_pointing_to_a_symlink_loop_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            application = root / "申请.md"
            _write(application, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            loop = root / "循环.md"
            _link(loop, loop)
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = classify_main([str(application), "--out-root", str(root / "out"), "--role", f"{loop}=application"])
            self.assertEqual(code, 2)
            self.assertIn("不在本批输入里", buf.getvalue())
            self.assertFalse((root / "out").exists())

    def test_kind_code_guard_reads_the_same_source_as_classification(self) -> None:
        # 自动判类型把正文和文件名拼在一起取号；回答阶段的保护必须用同一份依据
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            named = root / "授权公告号 CN225620141U.md"
            _write(named, "申请公布号 CN125620142A\n本发明涉及调度。\n")
            command = [str(named), "--out-root", str(root / "out"), "--ownership", "third_party"]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                self.assertEqual(classify_main(list(command)), 3)
            self.assertIn("DISTILL_ASK: patent_type", buf.getvalue())
            self.assertEqual(classify_main(command + ["--patent-type", "utility_model"]), 0)
            saved = yaml.safe_load(next((root / "out").rglob("profile.yaml")).read_text(encoding="utf-8"))
            self.assertEqual(saved["patent_type"], "utility_model")
            single = root / "授权公告号 CN123456U.md"
            _write(single, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = classify_main(
                    [str(single), "--out-root", str(root / "out2"), "--ownership", "third_party", "--patent-type", "invention"]
                )
            self.assertEqual(code, 2)
            self.assertIn("种类码是 U", buf.getvalue())
            self.assertFalse((root / "out2").exists())

    def test_missing_material_after_full_answers_is_an_error(self) -> None:
        # 回答已齐，剩下的是「缺申请文件或公开文本」这类参数答不了的提示：退出 2，不写产物
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            note = root / "方案交底.md"
            _write(note, "# 项目技术方案\n\n## 欲保护点\n本发明涉及调度。\n现有技术存在的缺点：效率低。\n")
            # 不带回答时保持原样：退出码 3 并提示补材料
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                self.assertEqual(classify_main([str(note), "--out-root", str(root / "out")]), 3)
            self.assertIn("DISTILL_ASK: 文风收录申请文件", buf.getvalue())
            common = [str(note), "--out-root", str(root / "out"), "--role", f"{note}=disclosure", "--patent-type", "invention"]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = classify_main(list(common))
            self.assertEqual(code, 2)
            self.assertIn("DISTILL_ERROR: 文风收录申请文件", buf.getvalue())
            self.assertNotIn("DISTILL_ASK", buf.getvalue())
            self.assertFalse((root / "out").exists())

    def test_duplicate_input_with_a_confirming_role_answer_is_not_rejected(self) -> None:
        # 同一文件传两次、回答只是确认原判：产物与不带回答时相同；要改判才拒绝
        import shutil

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            application = root / "申请.md"
            _write(application, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            (root / "sub").mkdir()
            alias = str(root / "sub" / ".." / "申请.md")
            common = [str(application), alias, "--profile-id", "case", "--out-root", str(root / "out")]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(classify_main(list(common)), 0)
            plain = {p.relative_to(root / "out").as_posix(): p.read_bytes() for p in sorted((root / "out").rglob("*")) if p.is_file()}
            shutil.rmtree(root / "out")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(classify_main(common + ["--role", f"{application}=application"]), 0)
            answered = {p.relative_to(root / "out").as_posix(): p.read_bytes() for p in sorted((root / "out").rglob("*")) if p.is_file()}
            self.assertEqual(answered, plain)
            shutil.rmtree(root / "out")
            # 用同时命中两个条目的别名去改判：说不清落到哪一个，报错
            _link(root / "link.md", application)
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = classify_main(common + ["--role", f"{root / 'link.md'}=disclosure"])
            self.assertEqual(code, 2)
            self.assertIn("同一文件传了两次", buf.getvalue())
            self.assertFalse((root / "out").exists())

    def test_split_required_by_kind_codes_is_not_a_pending_question(self) -> None:
        # 种类码互相矛盾的批次，任何 --patent-type 都答不了：带回答后「请拆开」是报错，不是追问
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            granted = root / "授权公告.md"
            utility = root / "实用新型公告.md"
            _write(granted, "国家知识产权局\n授权公告号 CN119123459B\n本发明涉及调度。\n")
            _write(utility, "国家知识产权局\n授权公告号 CN219123459U\n本实用新型涉及调度。\n")
            unknown = root / "unknown.md"
            _write(unknown, "今天开会讨论进度。")
            common = [str(granted), str(utility), "--profile-id", "case", "--out-root", str(root / "out")]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                self.assertEqual(classify_main(list(common)), 3)
            self.assertIn("请拆开", buf.getvalue())
            answers = (
                ["--role", f"{granted}=publication_b"],
                ["--patent-type", "invention"],
                ["--patent-type", "utility_model"],
                ["--patent-type", "design"],
            )
            for index, extra in enumerate(answers):
                buf = io.StringIO()
                with contextlib.redirect_stderr(buf):
                    code = classify_main(list(common) + extra)
                self.assertEqual(code, 2, index)
                self.assertIn("DISTILL_ERROR:", buf.getvalue())
                self.assertNotIn("DISTILL_ASK", buf.getvalue())
            self.assertFalse((root / "out").exists())
            # 还有一个角色没答：只追问那个角色，不把「请拆开」当作追问
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = classify_main(
                    [
                        str(granted),
                        str(utility),
                        str(unknown),
                        "--profile-id",
                        "case",
                        "--out-root",
                        str(root / "out"),
                        "--role",
                        f"{granted}=publication_b",
                    ]
                )
            self.assertEqual(code, 3)
            self.assertIn("DISTILL_ASK: role", buf.getvalue())
            self.assertNotIn("请拆开", buf.getvalue())

    def test_read_permission_error_does_not_create_profile(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "材料.md"
            _write(path, "权利要求书")
            with patch("classify_distill.classify_file", side_effect=PermissionError("拒绝访问")):
                code, err = _run_cli(root, [str(path)], "--role", f"{path}=application")
            self.assertEqual(code, 2)
            self.assertIn("DISTILL_ERROR: 读不到文件", err)
            self.assertFalse((root / "out").exists())

    def test_unreadable_input_is_an_error_when_answers_are_given(self) -> None:
        import os

        if os.name != "posix" or os.geteuid() == 0:
            self.skipTest("需要 POSIX 权限且不以 root 运行")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            locked = root / "仅所有者可读.md"
            _write(locked, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            locked.chmod(0)
            try:
                buf = io.StringIO()
                with contextlib.redirect_stderr(buf):
                    code = classify_main([str(locked), "--out-root", str(root / "out"), "--role", f"{locked}=application"])
                self.assertEqual(code, 2)
                self.assertIn("DISTILL_ERROR: 读不到文件", buf.getvalue())
                self.assertFalse((root / "out").exists())
            finally:
                locked.chmod(0o600)

    def test_type_question_is_recognized_even_if_a_file_name_says_split(self) -> None:
        # 追问还是提示，按「还缺什么数据」判断，不看提示文字：文件名里可能带「请拆开」字样
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            neutral = root / "限位槽（请拆开核对）.md"
            _write(neutral, "权利要求书\n\n1. 一种方法，其特征在于\n")
            common = [str(neutral), "--profile-id", "case", "--out-root", str(root / "out")]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                self.assertEqual(classify_main(list(common)), 3)
            self.assertIn("DISTILL_ASK: patent_type", buf.getvalue())
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                self.assertEqual(classify_main(common + ["--role", f"{neutral}=application"]), 3)
            self.assertIn("DISTILL_ASK: patent_type", buf.getvalue())
            self.assertNotIn("DISTILL_ERROR", buf.getvalue())
            self.assertFalse((root / "out").exists())
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(classify_main(common + ["--patent-type", "invention"]), 0)
            saved = yaml.safe_load(next((root / "out").rglob("profile.yaml")).read_text(encoding="utf-8"))
            self.assertEqual(saved["patent_type"], "invention")

    def test_input_stage_errors_are_reported_when_answers_are_given(self) -> None:
        # 文件名过长、DOCX 压缩流损坏：带回答时报错退出 2，不再抛栈回溯
        import os
        import struct
        import zipfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            application = root / "申请.md"
            _write(application, "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
            too_long = root / ("长" * 86 + ".md")
            corrupt = root / "损坏.docx"
            with zipfile.ZipFile(corrupt, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("word/document.xml", "<w:document><w:p><w:r><w:t>正文</w:t></w:r></w:p></w:document>")
            data = bytearray(corrupt.read_bytes())
            with zipfile.ZipFile(corrupt) as archive:
                header = archive.infolist()[0].header_offset
            name_length, extra_length = struct.unpack("<HH", data[header + 26 : header + 30])
            data[header + 30 + name_length + extra_length] = 0x07  # DEFLATE 块类型 3：保留值，解压必失败
            corrupt.write_bytes(bytes(data))
            for index, name in enumerate((str(too_long), str(corrupt))):
                buf = io.StringIO()
                with contextlib.redirect_stderr(buf):
                    code = classify_main([name, "--profile-id", "case", "--out-root", str(root / f"out{index}"), "--patent-type", "invention"])
                self.assertEqual(code, 2, index)
                self.assertIn("DISTILL_ERROR:", buf.getvalue())
                self.assertNotIn("Traceback", buf.getvalue())
                self.assertFalse((root / f"out{index}").exists())
            if os.name == "posix" and os.geteuid() != 0:
                closed = root / "不透明目录"
                closed.mkdir()
                _write(closed / "申请.md", "权利要求书\n\n1. 一种方法，其特征在于\n本发明\n技术领域\n")
                closed.chmod(0o600)
                try:
                    buf = io.StringIO()
                    with contextlib.redirect_stderr(buf):
                        code = classify_main([str(closed / "申请.md"), "--out-root", str(root / "out9"), "--role", f"{closed / '申请.md'}=application"])
                    self.assertEqual(code, 2)
                    self.assertIn("DISTILL_ERROR:", buf.getvalue())
                    self.assertNotIn("Traceback", buf.getvalue())
                finally:
                    closed.chmod(0o700)

    def test_split_conflict_is_an_error_whatever_else_is_in_the_batch(self) -> None:
        # 种类码互相矛盾的批次，任何 --patent-type 都答不了：多一份无类型文件、或补答完角色，都报错而不是追问
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            texts = {
                "granted": "国家知识产权局\n授权公告号 CN119123459B\n本发明涉及输送装配。\n",
                "utility": "国家知识产权局\n授权公告号 CN219123459U\n本实用新型涉及输送装配。\n",
                "contradict": "国家知识产权局\n授权公告号 CN119123458B\n本实用新型涉及输送装配。\n",
                "neutral": "权利要求书\n\n1. 一种定位件，其特征在于具有导轨槽。\n技术领域\n",
                "unknown": "今天开会讨论装配节拍。\n",
                "word_inv": "权利要求书\n\n1. 一种滚轮座，其特征在于具有双向限位槽。\n技术领域\n本发明涉及输送装配。\n",
                "word_um": "权利要求书\n\n1. 一种限位架，其特征在于具有卡扣槽。\n技术领域\n本实用新型涉及输送装配。\n",
            }
            for name, text in texts.items():
                _write(root / f"{name}.md", text)
            cases = (
                (("granted", "utility", "neutral"), ("granted", "publication_b")),
                (("granted", "utility", "unknown"), ("unknown", "disclosure")),
                (("granted", "utility", "contradict"), ("granted", "publication_b")),
                (("word_inv", "word_um", "neutral"), ("word_inv", "application")),
            )
            for names, (target, role) in cases:
                code, err = _run_cli(root, [str(root / f"{name}.md") for name in names], "--role", f"{root / target}.md={role}")
                self.assertEqual(code, 2, names)
                self.assertIn("DISTILL_ERROR:", err)
                self.assertNotIn("DISTILL_ASK", err)
                self.assertFalse((root / "out").exists())
            # 还有角色没答：只追问那个角色，不把「请拆开」当作追问
            names = ("granted", "utility", "neutral", "unknown")
            code, err = _run_cli(root, [str(root / f"{name}.md") for name in names], "--role", f"{root / 'granted.md'}=publication_b")
            self.assertEqual(code, 3)
            self.assertIn("DISTILL_ASK: role", err)
            self.assertNotIn("请拆开", err)
            self.assertNotIn("DISTILL_ERROR", err)

    def test_role_question_is_asked_only_when_some_role_would_be_accepted(self) -> None:
        # 读不到正文、或与批内另一条目是同一个文件的无角色条目：任何 --role 都会被拒，直接报错，不追问
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root / "empty.md", "")
            (root / "broken.docx").write_bytes(b"not a zip")
            _write(root / "unknown.md", "今天开会讨论装配节拍。\n")
            _write(root / "plain.md", "国家知识产权局\n")
            os.link(root / "plain.md", root / "CN119123459B.md")
            (root / "sub").mkdir()
            for names in (("empty.md",), ("broken.docx",)):
                code, err = _run_cli(root, [str(root / name) for name in names], "--patent-type", "invention")
                self.assertEqual(code, 2, names)
                self.assertIn("DISTILL_ERROR:", err)
                self.assertNotIn("DISTILL_ASK", err)
                self.assertFalse((root / "out").exists())
            # 同一文件传两次：按各自的名字作答指向明确，照常追问，也答得上
            twice = [str(root / "unknown.md"), str(root / "sub" / ".." / "unknown.md")]
            code, err = _run_cli(root, twice, "--patent-type", "invention")
            self.assertEqual(code, 3)
            self.assertIn("DISTILL_ASK: role", err)
            code, err = _run_cli(
                root,
                twice,
                "--patent-type",
                "invention",
                "--role",
                f"{twice[0]}=application",
                "--role",
                f"{twice[1]}=application",
            )
            self.assertEqual(code, 0)
            # 同一 inode、不同文件名：按其中一个名字作答指向明确，照常追问，也能建档
            pair = [str(root / "plain.md"), str(root / "CN119123459B.md")]
            code, err = _run_cli(root, pair, "--patent-type", "invention")
            self.assertEqual(code, 3)
            self.assertIn("DISTILL_ASK: role", err)
            code, err = _run_cli(root, pair, "--patent-type", "invention", "--role", f"{root / 'plain.md'}=publication_b")
            self.assertEqual(code, 0)
            self.assertTrue((root / "out").exists())

    def test_kind_code_comes_from_classification_even_if_rereading_fails(self) -> None:
        # 保护用的是分类那一次认出的种类码：之后的读取失败不能让它消失
        from unittest import mock

        import classify_inputs

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root / "稿.md", "国家知识产权局\n授权公告号 CN128771613B\n本发明涉及调度。\n")
            with mock.patch.object(classify_inputs, "_read_text", return_value=""):
                code, err = _run_cli(root, [str(root / "稿.md")], "--patent-type", "utility_model")
            self.assertEqual(code, 2)
            self.assertIn("种类码是 B", err)
            self.assertFalse((root / "out").exists())

    def test_type_question_is_asked_only_when_some_type_would_be_accepted(self) -> None:
        # 认出的种类码不止一种，或只有交底：任何 --patent-type 都建不了档，直接报错，不追问
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root / "b_contra.md", "国家知识产权局\n授权公告号 CN119123459B\n本实用新型涉及输送装配。\n")
            _write(root / "u_contra.md", "国家知识产权局\n授权公告号 CN219123459U\n本发明涉及输送装配。\n")
            _write(root / "disc.md", "技术交底书\n欲保护点：限位槽对称布置。\n")
            code, err = _run_cli(root, [str(root / "b_contra.md"), str(root / "u_contra.md")], "--role", f"{root / 'b_contra.md'}=publication_b")
            self.assertEqual(code, 2)
            self.assertIn("种类码不止一种", err)
            self.assertNotIn("DISTILL_ASK", err)
            code, err = _run_cli(root, [str(root / "disc.md")], "--role", f"{root / 'disc.md'}=disclosure")
            self.assertEqual(code, 2)
            self.assertIn("DISTILL_ERROR: 文风收录申请文件", err)
            self.assertNotIn("DISTILL_ASK", err)
            self.assertFalse((root / "out").exists())

    def test_role_answer_cannot_traverse_dangling_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            draft = root / "draft.md"
            _write(draft, "今天开会讨论装配节拍与治具方案。\n")
            dangling = root / "dangling_dir"
            _link(dangling, Path("no_such_dir"), directory=True)
            bad = dangling / ".." / draft.name
            code, err = _run_cli(root, [str(draft)], "--role", f"{bad}=disclosure")
            self.assertEqual(code, 2)
            self.assertIn("不在本批输入里", err)
            self.assertFalse((root / "out").exists())

    def test_role_answer_must_name_an_existing_path(self) -> None:
        # --role 的路径必须真实存在：借不存在的目录、普通文件写 ..，不能算批内文件
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root / "app.md", "权利要求书\n\n1. 一种滚轮座，其特征在于具有双向限位槽。\n技术领域\n本发明涉及输送装配。\n")
            _write(root / "draft.md", "今天开会讨论装配节拍与治具方案。\n")
            _write(root / "plain_file.txt", "not a dir")
            (root / "sub").mkdir()
            files = [str(root / "app.md"), str(root / "draft.md")]
            previous = os.getcwd()
            os.chdir(root)
            try:
                invalid = [
                    "ghost/../draft.md",
                    "plain_file.txt/../draft.md",
                    "ghost/../sub/../draft.md",
                    f"{files[1]}/",
                    f"{files[1]}/.",
                    "draft.md/",
                    "draft.md/.",
                ]
                if os.name == "nt":
                    invalid += [name.replace("/", "\\") for name in invalid]
                for bad in invalid:
                    code, err = _run_cli(root, files, "--role", f"{bad}=disclosure")
                    self.assertEqual(code, 2, bad)
                    self.assertIn("不在本批输入里", err)
                    self.assertFalse((root / "out").exists())
                code, err = _run_cli(root, files, "--role", "sub/../draft.md=disclosure")
            finally:
                os.chdir(previous)
            self.assertEqual(code, 0)
            self.assertTrue((root / "out").exists())

    def test_exit_3_always_leaves_an_answer_that_is_accepted(self) -> None:
        # 不变量：人工路径退出 3 时，问到的每一项都至少有一个合法答案不会被拒
        import shutil

        texts = {
            "app_typed": "权利要求书\n\n1. 一种滚轮座，其特征在于具有双向限位槽。\n技术领域\n本发明涉及输送装配。\n",
            "app_neutral": "权利要求书\n\n1. 一种定位件，其特征在于具有导轨槽。\n技术领域\n",
            "pub_b": "国家知识产权局\n授权公告号 CN119123459B\n本发明涉及输送装配。\n",
            "pub_u": "国家知识产权局\n授权公告号 CN219123459U\n本实用新型涉及输送装配。\n",
            "b_contra": "国家知识产权局\n授权公告号 CN119123458B\n本实用新型涉及输送装配。\n",
            "disc_neutral": "技术交底书\n欲保护点：限位槽对称布置。\n",
            "unknown": "今天开会讨论装配节拍。\n",
            "empty": "",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in texts.items():
                _write(root / f"{name}.md", text)
            paths = {name: str(root / f"{name}.md") for name in texts}
            names = list(paths)

            def run(batch: tuple[str, ...], *extra: str) -> tuple[int, str]:
                result = _run_cli(root, [paths[name] for name in batch], *extra)
                shutil.rmtree(root / "out", ignore_errors=True)
                return result

            batches = [(name,) for name in names] + [(a, b) for index, a in enumerate(names) for b in names[index + 1 :]]
            # 只查带回答的运行：不带回答时的追问是上游原有行为
            role_answer = ("--role", f"{paths['unknown']}=disclosure")
            prefixes = (role_answer, ("--patent-type", "invention"), role_answer + ("--patent-type", "invention"))
            for batch in batches:
                for prefix in prefixes:
                    code, err = run(batch, *prefix)
                    if code != 3:
                        continue
                    for line in err.splitlines():
                        if not line.startswith("DISTILL_ASK: role "):
                            continue
                        for path in line[len("DISTILL_ASK: role ") :].split("、"):
                            accepted = [role for role in ROLES if run(batch, *prefix, "--role", f"{path}={role}")[0] != 2]
                            self.assertTrue(accepted, (batch, prefix, path))
                    if any(line.startswith("DISTILL_ASK: patent_type ") for line in err.splitlines()):
                        accepted = [kind for kind in ("invention", "utility_model", "design") if run(batch, *prefix, "--patent-type", kind)[0] != 2]
                        self.assertTrue(accepted, (batch, prefix))

    def test_role_answer_matches_the_spelling_given_on_the_command_line(self) -> None:
        # 同一文件的两种写法各占一个位置：--role 按命令行原样写法对号；完全相同的写法传两次仍然说不清落到哪一个
        import shutil

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root / "app.md", "权利要求书\n\n1. 一种滚轮座，其特征在于具有双向限位槽。\n技术领域\n本发明涉及输送装配。\n")
            previous = os.getcwd()
            os.chdir(root)
            try:
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    code = classify_main(["app.md", "./app.md", "--out-root", str(root / "out"), "--role", "./app.md=disclosure"])
                self.assertEqual(code, 0)
                roles = [line.split()[1:3] for line in out.getvalue().splitlines() if line.startswith("DISTILL_ROLE: ")]
                self.assertEqual(roles, [["app.md", "application"], ["app.md", "disclosure"]])
                shutil.rmtree(root / "out")
                code, err = _run_cli(root, ["app.md", "app.md"], "--role", "app.md=disclosure")
                self.assertEqual(code, 2)
                self.assertIn("同一文件传了两次", err)
                self.assertFalse((root / "out").exists())
            finally:
                os.chdir(previous)

    def test_role_question_uses_the_spelling_given_on_the_command_line(self) -> None:
        # 追问按命令行原样写法问，照着抄下来作答就能分别指到每一项
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root / "draft.md", "今天开会讨论装配节拍与治具方案。\n")
            (root / "sub").mkdir()
            previous = os.getcwd()
            os.chdir(root)
            try:
                code, err = _run_cli(root, ["draft.md", "./draft.md"], "--patent-type", "invention")
                self.assertEqual(code, 3)
                self.assertIn("DISTILL_ASK: role draft.md、./draft.md", err)
                code, err = _run_cli(
                    root,
                    ["draft.md", "./draft.md"],
                    "--patent-type",
                    "invention",
                    "--role",
                    "draft.md=application",
                    "--role",
                    "./draft.md=application",
                )
                self.assertEqual(code, 0)
                self.assertTrue((root / "out").exists())
                code, err = _run_cli(root, ["sub/../draft.md"], "--patent-type", "invention")
                self.assertEqual(code, 3)
                self.assertIn("DISTILL_ASK: role sub/../draft.md", err)
                # 全角空格是普通文件名的一部分：照常按原样追问，照抄能答对
                _write(root / "说明书\u3000稿.md", "今天开会讨论装配节拍与治具方案。\n")
                code, err = _run_cli(root, ["说明书\u3000稿.md"], "--patent-type", "invention")
                self.assertEqual(code, 3)
                self.assertIn("DISTILL_ASK: role 说明书\u3000稿.md", err)
                code, err = _run_cli(root, ["说明书\u3000稿.md"], "--patent-type", "invention", "--role", "说明书\u3000稿.md=application")
                self.assertEqual(code, 0)
            finally:
                os.chdir(previous)

    def test_role_question_is_asked_only_with_a_spelling_the_system_can_open(self) -> None:
        # 位置参数以目录形式结尾时，不能要求照抄这样的写法作答。
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root / "draft.md", "今天开会讨论装配节拍与治具方案。\n")
            previous = os.getcwd()
            os.chdir(root)
            try:
                invalid = ["draft.md/", "draft.md/."]
                if os.name == "nt":
                    invalid.extend(["draft.md\\", "draft.md\\."])
                for name in invalid:
                    code, err = _run_cli(root, [name], "--patent-type", "invention")
                    self.assertEqual(code, 2, name)
                    self.assertIn("路径写法无效", err)
                    self.assertIn("请改成 draft.md 再跑", err)
                    self.assertNotIn("DISTILL_ASK", err)
                    self.assertFalse((root / "out").exists())
                    # 不带回答时的追问是上游原有行为
                    code, err = _run_cli(root, [name])
                    self.assertEqual(code, 3, name)
                    self.assertIn("DISTILL_ASK: role draft.md", err)
            finally:
                os.chdir(previous)

    def test_shown_path_escapes_every_unprintable_character(self) -> None:
        # 提示里展示路径：控制字符、终端控制序列、方向控制符、没法按 UTF-8 输出的码点都换成转义序列
        self.assertEqual(shown_path("a\x9b\u202e\udcffb c.md"), "a\\x9b\\u202e\\udcffb c.md")
        self.assertEqual(shown_path("稿\n件.md"), "稿\\n件.md")
        # 各种空格是文件名的正常部分，原样保留
        self.assertEqual(shown_path("专利\u3000稿.md"), "专利\u3000稿.md")
        self.assertEqual(shown_path("a\u00a0b.md"), "a\u00a0b.md")

    def test_missing_file_error_cannot_forge_an_extra_ask(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            code, err = _run_cli(root, [str(root / "不存在\nDISTILL_ASK: role 假提示.md")], "--patent-type", "invention")
            self.assertEqual(code, 2)
            self.assertEqual(len(err.splitlines()), 1)
            self.assertTrue(err.startswith("DISTILL_ERROR:"))
            self.assertFalse((root / "out").exists())

    def test_unprintable_characters_in_a_file_name_cannot_forge_an_extra_ask(self) -> None:
        # Win32 不能建含冒号或换行的普通文件，但允许 Unicode 行分隔符。
        marker = "DISTILL_ASK" if os.name == "nt" else "DISTILL_ASK:"
        forged_names = [f"原始稿{ch}{marker} patent_type 假提示.md" for ch in ("\x85", "\u2028", "\u2029")]
        if os.name == "posix":
            forged_names.extend(["原始稿\nDISTILL_ASK: patent_type 假提示.md", os.fsdecode(b"draft-\xff.md")])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root / "style.md", "权利要求书\n\n1. 一种支座，其特征在于包括底板。\n技术领域\n本发明\n")
            for name in forged_names:
                _write(root / name, "今天开会讨论装配节拍与治具方案。\n")
                tricky = str(root / name)
                # 人工路径的提示一行一条记录：文件名里没法原样显示的字符换成转义序列
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = classify_main(
                        [tricky, str(root / "style.md"), "--out-root", str(root / "out"), "--patent-type", "invention"]
                    )
                self.assertEqual(code, 2, shown_path(name))
                self.assertIn("提示里没法原样问", err.getvalue())
                self.assertEqual(len(err.getvalue().splitlines()), 1, shown_path(name))
                self.assertFalse(any(line.startswith("DISTILL_ASK") for line in err.getvalue().splitlines()), shown_path(name))
                self.assertFalse(any(line.startswith("DISTILL_ASK") for line in out.getvalue().splitlines()), shown_path(name))
                self.assertEqual(sum(line.startswith("DISTILL_ROLE: ") for line in out.getvalue().splitlines()), 2)
                self.assertFalse((root / "out").exists())
            # 类型追问里的路径只是说明：换行转成转义序列，仍然只有一条记录，照常可答
            separator = "\u2028" if os.name == "nt" else "\n"
            path = root / f"稿{separator}件.md"
            _write(path, "权利要求书\n\n1. 一种定位件，其特征在于具有导轨槽。\n技术领域\n")
            neutral = str(path)
            code, err = _run_cli(root, [neutral], "--role", f"{neutral}=application")
            self.assertEqual(code, 3)
            self.assertEqual(err.count("DISTILL_ASK"), 1)
            self.assertIn("DISTILL_ASK: patent_type", err)
            self.assertIn(r"稿\u2028件.md" if os.name == "nt" else r"稿\n件.md", err)
            code, err = _run_cli(root, [neutral], "--role", f"{neutral}=application", "--patent-type", "invention")
            self.assertEqual(code, 0)

    def test_alias_confirmation_does_not_claim_a_position(self) -> None:
        # 用别名同时确认同一文件的两个位置，不占位置：之后按原样写法改其中任何一个都可以
        import shutil

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root / "申请.md", "权利要求书\n\n1. 一种滚轮座，其特征在于具有双向限位槽。\n技术领域\n本发明涉及输送装配。\n")
            _link(root / "link.md", Path("申请.md"))
            previous = os.getcwd()
            os.chdir(root)
            try:
                for target in ("申请.md", "./申请.md"):
                    for answers in (
                        ["link.md=application", f"{target}=disclosure"],
                        [f"{target}=disclosure", "link.md=application"],
                    ):
                        shutil.rmtree(root / "out", ignore_errors=True)
                        out = io.StringIO()
                        args = ["申请.md", "./申请.md", "--out-root", str(root / "out")]
                        for answer in answers:
                            args += ["--role", answer]
                        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                            code = classify_main(args)
                        self.assertEqual(code, 0, (target, answers))
                        roles = [line.split()[2] for line in out.getvalue().splitlines() if line.startswith("DISTILL_ROLE: ")]
                        expected = ["disclosure", "application"] if target == "申请.md" else ["application", "disclosure"]
                        self.assertEqual(roles, expected, (target, answers))
            finally:
                os.chdir(previous)


if __name__ == "__main__":
    unittest.main()
