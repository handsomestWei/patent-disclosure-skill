# -*- coding: utf-8 -*-
from __future__ import annotations

import contextlib
import copy
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE.parent / "tools"))

import _fixtures as fx  # noqa: E402
from emit_fence_html import (  # noqa: E402
    DISCLAIMER,
    REPO_SLUG,
    build_view_data,
    check_bundle,
    load_bundle,
    main,
    render_html,
    view_dict,
    write_fence_html,
)
from route_lib import writing_nodes  # noqa: E402

OFFLINE_REPO = {"url": f"https://github.com/{REPO_SLUG}", "stars": None, "forks": None}
STAMP = "2026-12-03 23:27"
EXTERNAL = re.compile(r"<link\b|<script[^>]+src=|@import|url\(\s*['\"]?https?:|fetch\(|XMLHttpRequest|WebSocket", re.I)


def _norm(text: str) -> str:
    return text.replace("\r\n", "\n")


def _render(bundle: dict, case_dir: Path = Path("outputs/case")) -> dict:
    return build_view_data(bundle, case_dir=case_dir, repo=OFFLINE_REPO, generated=STAMP)


class RenderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bundle = fx.running_example()
        self.data = _render(self.bundle)
        self.html = render_html(self.data)

    def test_single_file_and_offline(self) -> None:
        self.assertIsNone(EXTERNAL.search(self.html))
        csp = re.search(r'Content-Security-Policy" content="([^"]+)"', self.html).group(1)
        self.assertIn("connect-src 'none'", csp)
        self.assertIn("default-src 'none'", csp)
        for marker in ("__CSS__", "__JS__", "__FENCE_DATA__", "__NOSCRIPT__", "__DOC_TITLE__"):
            self.assertNotIn(marker, self.html)
        self.assertNotIn("btn-confirm", self.html)
        self.assertNotIn("复制确认口令", self.html)
        self.assertNotIn("复制口令", self.html)

    def test_payload_is_embedded_and_escaped(self) -> None:
        raw = re.search(r'<script id="fence-data" type="application/json">(.*?)</script>', self.html, re.S).group(1)
        data = json.loads(raw)
        self.assertEqual([n["id"] for n in data["nodes"]], ["C1", "P1", "P2", "P3"])
        hostile = copy.deepcopy(self.bundle)
        hostile["family"]["nodes"][1]["title"] = "</script><script>alert(1)</script>"
        out = render_html(_render(hostile))
        self.assertNotIn("</script><script>alert(1)</script>", out)

    def test_view_data(self) -> None:
        d = self.data
        self.assertEqual(d["meta"]["source_kind"], "disclosure")
        self.assertEqual(d["meta"]["case_title"], "快拆滤芯座")
        self.assertEqual([n["id"] for n in writing_nodes(d["nodes"])], ["C1", "P1"])
        self.assertNotIn("confirm", d)
        self.assertEqual([r["id"] for r in d["routes"]], ["R1", "R2", "R3", "R4"])
        self.assertEqual(next(r for r in d["routes"] if r["id"] == "R1")["status"], "blocked")
        self.assertEqual(next(r for r in d["routes"] if r["id"] == "R4")["status"], "idle")
        core = d["nodes"][0]
        self.assertEqual([f["id"] for f in core["independent"]], ["F1", "F2"])
        self.assertEqual([x["id"] for x in d["deps"]], ["K1", "K2"])
        self.assertEqual(d["matrix"]["cells"]["m2|e2"]["node"], "P1")
        self.assertIn("同日提交", d["meta"]["filing_note"])
        self.assertEqual(d["score"]["tier"], "open")
        self.assertEqual(len(d["score"]["rows"]), 13)
        self.assertEqual(len(d["score"]["gates"]), 5)

    def test_noscript_fallback_lists_everything(self) -> None:
        block = re.search(r"<noscript>(.*?)</noscript>", self.html, re.S).group(1)
        for needle in ("C1", "P1", "螺纹锁紧式滤芯座", "R1", "已挡", "商业上不会走"):
            self.assertIn(needle, block)
        self.assertIn(DISCLAIMER, block)

    def test_unscored_page(self) -> None:
        bundle = copy.deepcopy(self.bundle)
        bundle["scorecard"] = {}
        d = _render(bundle)
        self.assertIsNone(d["score"])
        self.assertIn("尚未评分", render_html(d))

    def test_granted_core_start(self) -> None:
        granted = fx.as_granted(self.bundle)
        d = _render(granted)
        core = d["nodes"][0]
        self.assertTrue(core["existing"])
        self.assertEqual(core["batch"], "now")
        self.assertEqual([n["id"] for n in writing_nodes(d["nodes"])], ["P1"])
        self.assertEqual(d["meta"]["source_kind"], "patent")
        # 模型写进 yaml 的提示优先；没写才用既有核心的默认提示。
        self.assertEqual(d["meta"]["filing_note"], granted["family"]["filing_note"])
        self.assertIn("已申请或已授权", _render(fx.without_filing_note(granted))["meta"]["filing_note"])
        self.assertIn("同日提交", _render(fx.without_filing_note(self.bundle))["meta"]["filing_note"])
        html = render_html(d)
        self.assertIn("核心已申请", html)  # 模板里的标签
        self.assertIn("已申请", re.search(r"<noscript>(.*?)</noscript>", html, re.S).group(1))

    def test_disclosure_md_and_missing_family_note(self) -> None:
        bundle = fx.lamp_example()
        bundle["family"]["nodes"][1]["disclosure_md"] = "outputs/layout-demo/x_P1_1.md"
        d = _render(bundle)
        self.assertEqual(d["nodes"][1]["disclosure_md"], "outputs/layout-demo/x_P1_1.md")
        self.assertEqual([n["id"] for n in writing_nodes(d["nodes"])], ["C1", "P1", "P2", "P3"])


class BundleGateTests(unittest.TestCase):
    def test_check_bundle_rejects_broken_links(self) -> None:
        bundle = fx.running_example()
        bundle["family"]["nodes"][1]["blocks"] = ["R9"]
        self.assertTrue(any("不存在的绕行路线" in e for e in check_bundle(bundle)))
        bundle["family"]["nodes"][1]["blocks"] = ["R1"]
        bundle["family"]["nodes"][1].pop("distinct_from_core")
        self.assertTrue(any("distinct_from_core" in e for e in check_bundle(bundle)))

    def test_write_refuses_invalid_bundle(self) -> None:
        bundle = fx.running_example()
        bundle["family"]["nodes"][1]["blocks"] = ["R9"]
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), bundle)
            with self.assertRaises(ValueError):
                write_fence_html(d, repo=OFFLINE_REPO)

    def test_missing_family(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(FileNotFoundError):
                load_bundle(Path(td))


class CliTests(unittest.TestCase):
    def _main(self, *argv: str) -> tuple[int, str]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(list(argv))
        return code, buf.getvalue()

    def test_offline_write(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), fx.running_example())
            code, out = self._main("--dir", str(d), "--offline", "--generated", STAMP)
            self.assertEqual(code, 0, out)
            self.assertIn("FENCE_HTML:", out)
            self.assertIn("REPO_STARS: 未取到", out)
            self.assertIn("REPO_FORKS: 未取到", out)
            files = list(d.glob("专利布局-*.html"))
            self.assertEqual(len(files), 1)
            raw = files[0].read_bytes()
            self.assertNotIn(b"\r\n", raw)
            self.assertIn(STAMP.encode("utf-8"), raw)

    def test_out_and_error(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = fx.write_bundle(Path(td), fx.running_example())
            target = Path(td) / "nested" / "页面.html"
            code, out = self._main("--dir", str(d), "--offline", "--out", str(target))
            self.assertEqual(code, 0, out)
            self.assertTrue(target.is_file())
            (d / "family.yaml").unlink()
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf), contextlib.redirect_stdout(io.StringIO()):
                code = main(["--dir", str(d), "--offline"])
            self.assertEqual(code, 2)
            self.assertIn("FENCE_HTML_ERROR:", buf.getvalue())


class PageDictTests(unittest.TestCase):
    """页面中文对照由 emit 注入，不在 fence_view.js 写死。"""

    def test_payload_dict_from_emit(self) -> None:
        data = _render(fx.running_example())
        self.assertEqual(data["dict"]["batch"]["now"], "本轮")
        self.assertEqual(data["dict"]["view"]["ring"], "保护圈")
        self.assertEqual(data["dict"], view_dict())
        html = render_html(data)
        raw = re.search(r'<script id="fence-data" type="application/json">(.*?)</script>', html, re.S).group(1)
        payload = json.loads(raw)
        self.assertEqual(payload["dict"]["n_class"]["alternative"], "替代实现")
        self.assertEqual(payload["dict"]["source_kind"]["patent"], "核心专利解读")

    def test_repo_counts_baked_in(self) -> None:
        data = build_view_data(
            fx.running_example(),
            case_dir=Path("outputs/case"),
            repo={"url": f"https://github.com/{REPO_SLUG}", "stars": 12, "forks": 3},
            generated=STAMP,
        )
        raw = re.search(
            r'<script id="fence-data" type="application/json">(.*?)</script>',
            render_html(data),
            re.S,
        ).group(1)
        payload = json.loads(raw)
        self.assertEqual(payload["meta"]["repo"]["stars"], 12)
        self.assertEqual(payload["meta"]["repo"]["forks"], 3)

    def test_js_does_not_hardcode_zh_maps(self) -> None:
        js = (_HERE.parent / "tools" / "html" / "fence_view.js").read_text(encoding="utf-8")
        for needle in (
            "invention: '发明'",
            "improve: '改进'",
            "disclosure: '首篇交底'",
            "blocked: { zh: '已挡'",
            "dense: '已较多'",
        ):
            self.assertNotIn(needle, js, needle)


class FixturePageTests(unittest.TestCase):
    """tests/fixtures 里的完整底稿能渲染出覆盖计数。"""

    def test_fixture_renders_coverage(self) -> None:
        data = _render(fx.lamp_example())
        cov = {}
        for r in data["routes"]:
            cov[r["status"]] = cov.get(r["status"], 0) + 1
        self.assertEqual(cov, {"blocked": 3, "planned": 1, "pending": 1, "open": 1})
        self.assertEqual([n["id"] for n in writing_nodes(data["nodes"])], ["C1", "P1", "P2", "P3"])
        self.assertEqual(data["score"]["tier"], "open")
        self.assertEqual(len(data["nodes"]), 8)
        self.assertEqual(len(data["deps"]), 5)


if __name__ == "__main__":
    unittest.main()
