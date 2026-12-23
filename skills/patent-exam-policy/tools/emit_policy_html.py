#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""政策简报 JSON → 单文件 HTML（主交付）。

  python skills/patent-exam-policy/tools/emit_policy_html.py --json outputs/exam-policy/POLICY-….json
  python skills/patent-exam-policy/tools/emit_policy_html.py --json POLICY.json --into outputs/exam-policy --offline
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
HTML_DIR = HERE / "html"
REPO_SLUG = "handsomestWei/patent-disclosure-skill"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from policy_contract import FETCH_LABELS, checked_policy, load_policy  # noqa: E402


def repo_meta(offline: bool) -> dict[str, Any]:
    meta: dict[str, Any] = {"url": f"https://github.com/{REPO_SLUG}", "stars": None, "forks": None}
    if offline:
        return meta
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO_SLUG}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "patent-exam-policy"},
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            body = json.load(resp)
            meta["stars"] = int(body.get("stargazers_count") or 0)
            meta["forks"] = int(body.get("forks_count") or 0)
    except Exception:
        pass
    return meta


def _noscript_html(data: dict[str, Any]) -> str:
    esc = html.escape

    def table(head: list[str], rows: list[list[str]]) -> str:
        th = "".join(f"<th>{esc(h)}</th>" for h in head)
        trs = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
        return f"<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>"

    cal = table(
        ["编号", "文件", "署名", "挂网", "施行", "时效性"],
        [
            [
                esc(c["id"]),
                esc(c["instrument"]),
                esc(c.get("signed_on") or "—"),
                esc(c.get("published_on") or "—"),
                esc(c.get("effective_on") or "—"),
                esc(c.get("status") or "待核") if c.get("snapshot_seed") else "待核",
            ]
            for c in data.get("calendar") or []
        ],
    )
    src = table(
        ["编号", "轨道", "层", "观点摘要", "挂网 / 施行", "信源", "核验", "摘录 / 快照种子"],
        [
            [
                esc(s["id"]),
                esc(s["track"]),
                esc(s["layer"]),
                esc(s["claim"]),
                esc(" / ".join(x for x in (s.get("published_on"), "施行 " + s["effective_on"] if s.get("effective_on") else "") if x)),
                f'<a href="{esc(s["source_url"])}">{esc(s["source_title"])}</a>',
                FETCH_LABELS[s["fetch_status"]],
                esc(s.get("excerpt") or "—") + "<br>" + esc(s.get("snapshot_seed") or ""),
            ]
            for s in data.get("sources") or []
        ],
    )
    imp = table(
        ["编号", "依赖", "主题", "对交底写法", "对本稿"],
        [
            [
                esc(x["id"]),
                esc("、".join(x.get("depends_on") or [])),
                esc(x["topic"]),
                esc(x["writing_advice"]),
                esc(x.get("draft_fit") or "无本稿"),
            ]
            for x in data.get("impacts") or []
        ],
    )
    meta = data["meta"]
    return (
        '<div class="nojs"><h1>政策简报 ' + esc(meta["id"]) + "</h1>"
        f"<p>{esc(meta.get('disclaimer') or '')}</p>"
        f"<p>原文快照：{esc(meta.get('snapshot') or '未指定')}</p>"
        "<p>浏览器未启用脚本，下面只列施行日历、观点与交底影响。启用脚本后可使用筛选、时间轴、详情抽屉与施行日推演。</p>"
        "<h2>施行日历</h2>" + cal + "<h2>观点 ↔ 信源</h2>" + src + "<h2>对交底写法的影响</h2>" + imp + "</div>"
    )


def render_html(data: dict[str, Any], snapshot: dict | None = None) -> str:
    return _render_html(checked_policy(data, snapshot))


def _render_html(data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/").replace("<!--", "<\\!--")
    out = (HTML_DIR / "policy_view.html").read_text(encoding="utf-8-sig")
    out = out.replace("__DOC_TITLE__", html.escape(f"政策简报 · {data['meta']['id']}"))
    out = out.replace("/*__CSS__*/", (HTML_DIR / "policy_view.css").read_text(encoding="utf-8-sig"))
    out = out.replace("<!--__NOSCRIPT__-->", _noscript_html(data))
    out = out.replace("/*__POLICY_DATA__*/", payload)
    out = out.replace("/*__JS__*/", (HTML_DIR / "policy_view.js").read_text(encoding="utf-8-sig"))
    return out


def js_ok() -> bool:
    node = shutil.which("node")
    if not node:
        return True
    return subprocess.run([node, "--check", str(HTML_DIR / "policy_view.js")], capture_output=True).returncode == 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="政策简报 JSON 出单文件 HTML")
    ap.add_argument("--json", required=True, help="POLICY-*.json")
    ap.add_argument("--snapshot", default="", help="本地 FETCH-*.json，默认使用底稿 meta.snapshot")
    ap.add_argument("--into", default="", help="输出目录，默认与 JSON 同目录")
    ap.add_argument("--offline", action="store_true", help="不请求 GitHub star/fork")
    ap.add_argument("--check", action="store_true", help="只校验，不出页面")
    args = ap.parse_args(argv)
    path = Path(args.json)
    out_dir = Path(args.into) if args.into else path.parent
    try:
        data = load_policy(path, out_dir, args.snapshot)
    except Exception as exc:
        print(f"POLICY_ERROR: {exc}", file=sys.stderr)
        return 2
    if args.check:
        sources = data.get("sources") or []
        verified = sum(s["fetch_status"] == "verified" for s in sources)
        print(f"POLICY_CHECK: OK（已核原文 {verified}/{len(sources)}，{len(data.get('calendar') or [])} 条日历）")
        return 0
    if not js_ok():
        print("POLICY_ERROR: policy_view.js 语法检查不过（node --check），未出页面", file=sys.stderr)
        return 2
    old_repo = dict(data["meta"].get("repo") or {})
    fetched = repo_meta(args.offline)
    repo = {**old_repo, **{k: v for k, v in fetched.items() if v is not None}}
    repo.setdefault("stars", None)
    repo.setdefault("forks", None)
    data["meta"]["repo"] = repo
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / f"{data['meta']['id']}.html"
    html_path.write_text(_render_html(data), encoding="utf-8", newline="\n")
    json_path = out_dir / f"{data['meta']['id']}.json"
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"POLICY_HTML: {html_path}")
    print(f"SIZE_KB: {html_path.stat().st_size // 1024}")
    print(f"REPO_STARS: {repo['stars'] if repo.get('stars') is not None else '未取到'}")
    print(f"REPO_FORKS: {repo['forks'] if repo.get('forks') is not None else '未取到'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
