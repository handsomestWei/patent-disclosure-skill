#!/usr/bin/env python
"""Local GitHub-like README preview. No push needed.

Renders README.md via GitHub Markdown API (same sanitizer as github.com),
wraps it in github-markdown-css at repo-home width (content + About sidebar),
and screenshots a section.

Usage:
  python scripts/preview_readme.py
  python scripts/preview_readme.py --section 子技能列表
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
TMP = ROOT / "tmp"
CSS_URL = (
    "https://cdnjs.cloudflare.com/ajax/libs/github-markdown-css/"
    "5.8.1/github-markdown-light.min.css"
)
API = "https://api.github.com/markdown"
DEFAULT_REPO = os.environ.get(
    "GITHUB_REPOSITORY", "handsomestWei/patent-disclosure-skill"
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--section", default="子技能列表", help="h2 text to screenshot")
    p.add_argument("--repo", default=DEFAULT_REPO)
    p.add_argument("--width", type=int, default=1280, help="viewport width")
    return p.parse_args()


def github_markdown(text: str, repo: str) -> str:
    body = json.dumps({"text": text, "mode": "gfm", "context": repo}).encode()
    req = urllib.request.Request(
        API,
        data=body,
        method="POST",
        headers={
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "patent-disclosure-skill-readme-preview",
        },
    )
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def local_markdown(text: str) -> str:
    import markdown

    return markdown.markdown(
        text,
        extensions=["extra", "sane_lists", "nl2br"],
    )


def wrap_html(rendered: str, base_href: str, css_href: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>README preview</title>
<base href="{base_href}">
<link rel="stylesheet" href="{css_href}">
<style>
  html, body {{ margin: 0; background: #fff; }}
  .page {{
    max-width: 1280px;
    margin: 0 auto;
    padding: 24px 32px;
    display: grid;
    grid-template-columns: minmax(0, 1fr) 296px;
    gap: 24px;
    box-sizing: border-box;
  }}
  .sidebar {{
    border: 1px solid #d1d9e0;
    border-radius: 6px;
    padding: 16px;
    color: #656d76;
    height: fit-content;
    font: 14px -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans",
      Helvetica, Arial, sans-serif;
  }}
</style>
</head>
<body>
  <div class="page">
    <article class="markdown-body">{rendered}</article>
    <aside class="sidebar">About<br>sidebar mimic<br>296px</aside>
  </div>
</body>
</html>
"""


def screenshot(html_path: pathlib.Path, out_path: pathlib.Path, section: str, width: int) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 900, "device_scale_factor": 2})
        page.goto(html_path.resolve().as_uri(), wait_until="domcontentloaded")
        page.locator("h2", has_text=section).wait_for()
        table = page.locator("h2", has_text=section).locator("xpath=following::table[1]")
        table.scroll_into_view_if_needed()
        table.screenshot(path=str(out_path))
        browser.close()


def main() -> int:
    args = parse_args()
    TMP.mkdir(exist_ok=True)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    try:
        rendered = github_markdown(readme, args.repo)
        source = "github-api"
    except urllib.error.URLError as e:
        print(f"GitHub API failed ({e}); falling back to local markdown", file=sys.stderr)
        rendered = local_markdown(readme)
        source = "local-markdown"

    html_path = TMP / "readme-preview.html"
    png_path = TMP / "readme-preview-skills.png"
    html_path.write_text(
        wrap_html(
            rendered,
            base_href=ROOT.resolve().as_uri().rstrip("/") + "/",
            css_href=CSS_URL,
        ),
        encoding="utf-8",
    )
    screenshot(html_path, png_path, args.section, args.width)
    print(f"source={source}")
    print(f"html={html_path}")
    print(f"png={png_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
