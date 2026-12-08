# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG / "tools"))

from distill_md import keyed_sections, NOTE_KEYS, parse_blocks, row_dests  # noqa: E402
from distill_spec import choice, load_contract, zh_all, zh_group  # noqa: E402
from emit_distill_html import (  # noqa: E402
    DISCLAIMER,
    REPO_SLUG,
    build_view_data,
    display_cell,
    html_name,
    humanize,
    main,
    render_html,
    write_distill_html,
)
from init_distill import empty_playbook, init_profile  # noqa: E402

OFFLINE_REPO = {"url": f"https://github.com/{REPO_SLUG}", "stars": None, "forks": None}
STAMP = "2026-12-08 17:30"
EXTERNAL = re.compile(
    r"<link\b|<script[^>]+src=|@import|url\(\s*['\"]?https?:|fetch\(|XMLHttpRequest|WebSocket",
    re.I,
)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _dump(path: Path, data: dict) -> None:
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _note() -> str:
    return """# 策略观察

## 材料

| 文件 | 角色 | 强度 |
|------|------|------|
| disclosure.md | disclosure | 交底，对照用 |
| application.md | application | strong |

交底 `disclosure.md`（strong），申请文件 `application.md`。

## 点清单
- 调度队列按负载限频
- 失败任务重排队
- 数值例 3 次重试

## 点与权要对照

| 点 | 独权 | 从属 | 仅说明书 | 交底有但申请无 |
|---|---|---|---|---|
| 负载限频 | 权1 | — | — | — |
| 失败重排队 | — | 权2 | — | — |
| 数值例 | — | — | 实施例3 | — |
| 品牌接口名 | — | — | — | 交底有但申请无 |

## 时间轴
只有申请稿，没有公布与授权对照。

## 观察
独权卡住方法步骤；参数进从属 preferred_param；数值例留在说明书。

## 推测
申请人可能为了规避现有产品名才没写接口名。
"""


def _style_md() -> str:
    return """# 文风

## 适用范围
发明申请文件。建议行业：调度。尚未确认。

## 章节习惯
背景先写问题。实施方式先总后分。
只在一份样本里出现「按图号逐张写附图说明」，标成不稳定。

## 忌语与节奏
短句。避免绝对化效果。不要广告腔。

## 不写入的事实
本文件不含样本技术方案、参数或权要原文。
"""


def _fill_style(directory: Path, application: Path) -> None:
    profile = yaml.safe_load((directory / "profile.yaml").read_text(encoding="utf-8"))
    profile["inputs"] = [{"role": "application", "path": application.as_posix()}]
    profile["evidence"] = {
        "has_disclosure": False,
        "has_application": True,
        "has_publication": False,
        "publication_pair": False,
        "has_family": False,
    }
    profile["style"] = {"enabled": True, "kinds": ["application"], "status": "draft"}
    profile["strategy"] = {"enabled": False, "strength": "none", "status": "draft"}
    profile["suggested_industry"] = "调度"
    _dump(directory / "profile.yaml", profile)
    _write(directory / "style.md", _style_md())
    _write(directory / "sections" / "application.md", "权要用短句。实施方式先总后分。\n")
    _write(directory / "samples.md", f"# 样本\n\n- {application.as_posix()} 申请文件\n")


def _fill_case(directory: Path, disclosure: Path, application: Path) -> None:
    profile = yaml.safe_load((directory / "profile.yaml").read_text(encoding="utf-8"))
    profile["inputs"] = [
        {"role": "application", "path": application.as_posix()},
        {"role": "disclosure", "path": disclosure.as_posix()},
    ]
    profile["evidence"] = {
        "has_disclosure": True,
        "has_application": True,
        "has_publication": False,
        "publication_pair": False,
        "has_family": False,
    }
    profile["style"] = {"enabled": False, "kinds": [], "status": "draft"}
    profile["strategy"] = {
        "enabled": True,
        "strength": "strong",
        "status": "draft",
        "callable": True,
    }
    _dump(directory / "profile.yaml", profile)
    _write(directory / "策略观察.md", _note())
    playbook = empty_playbook(profile)
    playbook["apply"] = {
        "when_writing_disclosure": "本案事实只来自当前交底。必要与优选切开。",
        "when_writing_claims": "独权只收方法步骤，参数不进独权。",
        "when_writing_spec": "先写够独权支持，数值例留说明书。",
    }
    _dump(directory / "playbook.yaml", playbook)


def _batch(tmp: Path) -> Path:
    disclosure = tmp / "disclosure.md"
    application = tmp / "application.md"
    _write(disclosure, "# 技术交底书\n欲保护点\n")
    _write(application, "权利要求书\n1. 一种方法，其特征在于\n")
    root = tmp / "out" / "demo-batch"
    style_dir = init_profile(
        profile_id="demo-batch",
        patent_type="invention",
        ownership="own",
        tracks=["style"],
        root=tmp / "out",
        force=True,
    )
    _fill_style(style_dir, application)
    case_dir = init_profile(
        profile_id="alpha",
        patent_type="invention",
        ownership="own",
        tracks=["strategy"],
        root=style_dir / "cases",
        force=True,
    )
    _fill_case(case_dir, disclosure, application)
    _dump(
        style_dir / "batch.yaml",
        {
            "schema": "patent-distill-batch",
            "version": 1,
            "batch_id": "demo-batch",
            "patent_type": "invention",
            "style_dir": ".",
            "cases": [{"case_id": "alpha", "dir": "cases/alpha"}],
        },
    )
    return root


class ParseTests(unittest.TestCase):
    def test_row_dests(self) -> None:
        headers = ["点", "独权", "从属", "仅说明书", "交底有但申请无"]
        self.assertEqual(row_dests(headers, ["限频", "权1", "—", "—", "—"]), ["independent"])
        self.assertEqual(row_dests(headers, ["重试", "—", "权2", "—", "—"]), ["dependent"])
        self.assertEqual(row_dests(headers, ["数值", "—", "—", "实施例3", "—"]), ["spec"])
        self.assertEqual(row_dests(headers, ["品牌", "—", "—", "—", "交底有但申请无"]), ["gap"])

    def test_parse_table_and_unstable(self) -> None:
        blocks = parse_blocks(_style_md() + "\n\n" + _note())
        tables = [b for b in blocks if b["type"] == "table"]
        dest = next(t for t in tables if "独权" in (t.get("headers") or []))
        self.assertEqual(dest["row_dests"][0], ["independent"])
        unstable = [b for b in blocks if b.get("unstable")]
        self.assertTrue(unstable)

    def test_observe_not_swallowed_by_doc_title(self) -> None:
        note = keyed_sections(_note(), NOTE_KEYS)
        texts = [b.get("text") for b in (note["observe"].get("blocks") or [])]
        self.assertTrue(any("独权卡住方法步骤" in str(t) for t in texts))
        self.assertEqual(note["observe"]["title"], "观察")
        spec = [b.get("text") for b in (note["speculate"].get("blocks") or [])]
        self.assertTrue(any("接口名" in str(t) for t in spec))


class RenderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = _batch(Path(self.tmp.name))
        self.data = build_view_data(self.root, repo=OFFLINE_REPO, generated=STAMP)
        self.html = render_html(self.data)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_single_file_and_offline(self) -> None:
        self.assertIsNone(EXTERNAL.search(self.html))
        csp = re.search(r'Content-Security-Policy" content="([^"]+)"', self.html).group(1)
        self.assertIn("connect-src 'none'", csp)
        self.assertIn("default-src 'none'", csp)
        for marker in ("__CSS__", "__JS__", "__DISTILL_DATA__", "__NOSCRIPT__", "__DOC_TITLE__"):
            self.assertNotIn(marker, self.html)

    def test_payload_and_views(self) -> None:
        raw = re.search(
            r'<script id="distill-data" type="application/json">(.*?)</script>',
            self.html,
            re.S,
        ).group(1)
        data = json.loads(raw)
        self.assertEqual(data["meta"]["batch_id"], "demo-batch")
        self.assertEqual(data["cases"][0]["case_id"], "alpha")
        self.assertEqual(data["cases"][0]["dest_counts"]["independent"], 1)
        self.assertEqual(data["cases"][0]["dest_counts"]["gap"], 1)
        self.assertIn("进独权", self.html)
        self.assertIn("专利蒸馏", self.html)
        self.assertIn(DISCLAIMER[:12], self.html)
        self.assertIn("/stargazers", self.html)
        self.assertIn("/fork", self.html)
        self.assertIn("Star 仓库", self.html)
        self.assertIn("function enumChips", self.html)
        self.assertIn(".tg.val", self.html)
        self.assertEqual(data["meta"]["repo"]["stars"], None)
        self.assertEqual(data["meta"]["repo"]["forks"], None)
        self.assertEqual(data["dict"]["role"]["disclosure"], "交底")
        self.assertEqual(data["dict"]["label"]["strong"], "强")
        self.assertIn("交底", self.html)
        self.assertIn("申请文件", self.html)
        self.assertIn("优选参数", self.html)
        self.assertIn("disclosure.md", self.html)
        materials = (data["cases"][0]["note"]["materials"].get("blocks") or [])
        table = next(b for b in materials if b.get("type") == "table")
        self.assertEqual(table["rows"][0][1], "交底")
        self.assertEqual(table["rows"][1][1], "申请文件")
        self.assertEqual(table["rows"][1][2], "强")

    def test_humanize_keeps_paths(self) -> None:
        self.assertEqual(humanize("disclosure"), "交底")
        self.assertEqual(humanize("application"), "申请文件")
        self.assertEqual(humanize("strong"), "强")
        self.assertEqual(humanize("从属，preferred_param"), "从属，优选参数")
        self.assertEqual(humanize("disclosure.md"), "disclosure.md")
        self.assertIn("disclosure.md", humanize("交底 `disclosure.md`（strong）"))
        self.assertIn("强", humanize("交底 `disclosure.md`（strong）"))
        self.assertEqual(
            display_cell("outputs/patent-application/foo/说明书.md"),
            "说明书.md",
        )

    def test_runtime_loads_zh_from_contract(self) -> None:
        self.assertEqual(zh_group("input_role")["disclosure"], "交底")
        self.assertEqual(zh_group("strength")["strong"], "强")
        self.assertEqual(zh_all()["preferred_param"], "优选参数")
        skip = {
            "schema_profile",
            "schema_playbook",
            "version",
            "style_sample_hint",
            "zh",
            "zh_field",
        }
        labels = zh_all()
        for name, values in load_contract().items():
            if name in skip or not isinstance(values, list):
                continue
            for item in values:
                self.assertIn(str(item), labels, f"contract.zh 缺 {name}.{item}")
        self.assertEqual(choice("strength"), {"none", "weak", "strong", "observe"})

    def test_repo_counts_baked_in(self) -> None:
        data = build_view_data(
            self.root,
            repo={"url": f"https://github.com/{REPO_SLUG}", "stars": 12, "forks": 3},
            generated=STAMP,
        )
        out = render_html(data)
        raw = re.search(
            r'<script id="distill-data" type="application/json">(.*?)</script>',
            out,
            re.S,
        ).group(1)
        payload = json.loads(raw)
        self.assertEqual(payload["meta"]["repo"]["stars"], 12)
        self.assertEqual(payload["meta"]["repo"]["forks"], 3)

    def test_escapes_script(self) -> None:
        hostile = json.loads(json.dumps(self.data))
        hostile["style"]["sections"]["scope"]["blocks"][0]["text"] = "</script><script>alert(1)</script>"
        out = render_html(hostile)
        self.assertNotIn("</script><script>alert(1)</script>", out)

    def test_write_and_cli(self) -> None:
        out = Path(self.tmp.name) / "page.html"
        path = write_distill_html(
            self.root,
            offline=True,
            repo=OFFLINE_REPO,
            generated=STAMP,
            out=out,
        )
        self.assertEqual(path, out)
        self.assertTrue(out.is_file())
        self.assertIn("中国专利.skill", out.read_text(encoding="utf-8"))
        code = main(["--dir", str(self.root), "--offline", "--out", str(out), "--generated", STAMP])
        self.assertEqual(code, 0)
        self.assertTrue(html_name("demo-batch", "20261208-1730").startswith("专利蒸馏-demo-batch-"))


if __name__ == "__main__":
    unittest.main()
