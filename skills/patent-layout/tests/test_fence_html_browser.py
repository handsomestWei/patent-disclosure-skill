# -*- coding: utf-8 -*-
"""页面冒烟：无头 Chromium 打开生成的页面，逐页签点一遍，不出现脚本报错。没有可用浏览器时跳过。"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE.parent / "tools"))

import _fixtures as fx  # noqa: E402
from emit_fence_html import REPO_SLUG, build_view_data, render_html  # noqa: E402

TABS = ("保护圈", "族树", "绕行路线", "功效矩阵", "立项校验")


def _write_page(path: Path, bundle: dict) -> None:
    data = build_view_data(
        bundle,
        case_dir=path.parent,
        repo={"url": f"https://github.com/{REPO_SLUG}", "stars": None, "forks": None},
        generated="2026-12-06 10:00",
    )
    path.write_text(render_html(data), encoding="utf-8")


class FencePageBrowserTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            from browser import launch_chromium
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("未安装 playwright")
        self._pw = sync_playwright().start()
        try:
            self._browser, _ = launch_chromium(self._pw, headless=True)
        except RuntimeError as exc:
            self._pw.stop()
            self.skipTest(f"没有可用浏览器：{exc}")
        self.page = self._browser.new_page(viewport={"width": 1440, "height": 900})
        self.page.set_default_timeout(8000)
        self.errors: list[str] = []
        self.page.on("pageerror", lambda e: self.errors.append(f"pageerror: {e}"))
        self.page.on("console", lambda m: self.errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)

    def tearDown(self) -> None:
        self._browser.close()
        self._pw.stop()

    def _open(self, path: Path) -> None:
        self.page.goto(path.as_uri())
        self.page.wait_for_selector("#app:not([hidden])")
        self.page.wait_for_timeout(300)

    def _click_node(self, node_id: str) -> None:
        """点节点圆点靠边的位置，避开圆心的编号文字；先滚进视口（推演条会把保护圈往下顶）。"""
        el = self.page.query_selector(f'#ring-stage [data-node="{node_id}"] .ring-hit')
        el.scroll_into_view_if_needed()
        box = el.bounding_box()
        if node_id.startswith("C"):
            # 核心是一道空心圆环（只有描边可点）：点正上方环带，而不是包围盒的空白处。
            self.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + 6)
        else:
            self.page.mouse.click(box["x"] + box["width"] * 0.9, box["y"] + box["height"] / 2)

    def test_lamp_page_tabs_and_interactions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            lamp = Path(td) / "lamp.html"
            _write_page(lamp, fx.lamp_example())
            granted = Path(td) / "granted.html"
            _write_page(granted, fx.as_granted(fx.running_example()))

            self._open(lamp)
            self.assertIn("绕行路线 6 条", self.page.inner_text("#h-meta"))
            self.assertIsNone(self.page.query_selector("#btn-confirm"))
            self.assertNotIn("复制确认口令", self.page.inner_text("body"))
            self.assertNotIn("复制口令", self.page.inner_text("body"))
            for i, tab in enumerate(TABS, 1):
                self.page.click(f'.tab:has-text("{tab}")')
                self.page.wait_for_timeout(200)
                self.assertGreater(len(self.page.inner_text("#view")), 40, tab)
                self.assertEqual(
                    self.page.eval_on_selector_all(".tab.on", "els => els.map(e => e.textContent)"), [f"{tab}{i}"]
                )
            self.assertIn("推荐分件", self.page.inner_text("#summary"))

            self.page.click('.tab:has-text("功效矩阵")')
            self.page.click('.mcell[data-cell="m1|e1"]')
            self.page.wait_for_selector("#drawer.open")
            body = self.page.inner_text("#dr-body")
            self.assertIn("已核同篇关联", body)
            self.assertIn("TEST1 权1：冲击时摩擦打滑保护减速器", body)
            self.page.keyboard.press("Escape")

            # 选中外围 → 抽屉显示必要特征、差异与它挡住的路线
            self.page.click('.tab:has-text("保护圈")')
            self._click_node("P3")
            self.page.wait_for_selector("#drawer.open")
            self.assertIn("CN109176595B", self.page.inner_text("#dr-head h2"))
            body = self.page.inner_text("#dr-body")
            self.assertIn("挡住的绕行路线 · 1", body)
            self.assertIn("与核心的差异", body)
            self.page.keyboard.press("Escape")
            self.page.wait_for_function("() => !document.querySelector('#drawer').classList.contains('open')")

            # 推演：去掉 P3 后 R2 漏出，已挡数下降；复位后恢复
            self.page.keyboard.press("w")
            self.page.wait_for_selector("#whatif-bar:not([hidden])")
            before = self.page.inner_text(".cov .big")
            self._click_node("P3")
            after = self.page.inner_text(".cov .big")
            self.assertNotEqual(before, after)
            self.assertIn("P3", self.page.inner_text("#whatif-bar"))
            self.page.click('[data-act="reset"]')
            self.assertEqual(self.page.inner_text(".cov .big"), before)

            # 深色
            self.page.click("#btn-theme")
            self.page.click("#btn-theme")
            self.assertEqual(self.page.eval_on_selector("html", "e => e.dataset.theme"), "dark")
            self.assertEqual(self.errors, [])

            # 族树：根卡片（核心件）与核心分支同排、落在首屏内；收起圆钮用真实鼠标点得动
            self.page.click('.tab:has-text("族树")')
            self.page.wait_for_timeout(250)
            root = self.page.query_selector(".tn.root").bounding_box()
            first = self.page.evaluate(
                "() => { const r = document.querySelector('.tree > ul.br > li.bi').getBoundingClientRect(); return {top: r.top, height: r.height}; }"
            )
            self.assertLess(root["y"] + root["height"], 900)
            self.assertLess(root["x"], self.page.query_selector(".tn.core").bounding_box()["x"])
            self.assertAlmostEqual(root["y"] + root["height"] / 2, first["top"] + first["height"] / 2, delta=2)
            self.page.click(".tn.core .tgl")
            self.page.wait_for_timeout(200)
            self.assertTrue(self.page.eval_on_selector(".tn.core", "e => e.closest('li').classList.contains('collapsed')"))
            self.assertLess(self.page.query_selector(".tn.root").bounding_box()["y"], root["y"])
            self.page.click(".tn.core .tgl")
            self.page.wait_for_timeout(200)
            self.assertFalse(self.page.eval_on_selector(".tn.core", "e => e.closest('li').classList.contains('collapsed')"))
            self.assertEqual(self.errors, [])

            # 已授权核心起点：核心不计入本轮，本轮列表只有外围
            self._open(granted)
            self.assertIn("已申请 1", self.page.inner_text("#h-meta"))
            self.assertIsNone(self.page.query_selector("#btn-confirm"))
            self.assertEqual(self.page.locator(".now-row").count(), 1)
            self.page.click('.tab:has-text("族树")')
            self.page.wait_for_timeout(200)
            tree = self.page.inner_text("#view")
            self.assertIn("核心专利解读", tree)
            self.assertIn("核心已申请", tree)
            self.assertNotIn("从核心件拿掉", tree)
            self.page.click('.tab:has-text("保护圈")')
            self._click_node("C1")
            self.page.wait_for_selector("#drawer.open")
            body = self.page.inner_text("#dr-body")
            self.assertIn("核心已申请或已授权，本轮不重写", body)
            self.assertIn("核心件说明", body)
            self.assertIn("独权必要特征", body)
            self.assertIn("从属退路 · 2 条", body)
            self.assertIn("挡住的绕行路线 · 2", body)
            self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
