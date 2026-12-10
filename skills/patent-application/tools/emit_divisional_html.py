#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""分案核对稿 → 单文件 HTML（给人看）。Markdown 仍给模型读。

  python skills/patent-application/tools/emit_divisional_html.py --dir outputs/patent-application/<案>
  python skills/patent-application/tools/emit_divisional_html.py --dir outputs/patent-application/<案> --offline
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from divisional_md import find_check_md, parse_path
from stdio_utf8 import ensure_utf8_stdio

HTML_DIR = _HERE / "html"
REPO_SLUG = "handsomestWei/patent-disclosure-skill"
_VIEW_SKIP = ("support_aliases", "headings", "scope_cols", "disc_cols", "cls")


def _empty_repo() -> dict[str, Any]:
    return {"url": f"https://github.com/{REPO_SLUG}", "stars": None, "forks": None}


def repo_meta(offline: bool) -> dict[str, Any]:
    meta = _empty_repo()
    if offline:
        return meta
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO_SLUG}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "patent-application"},
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            body = json.load(resp)
            meta["stars"] = int(body.get("stargazers_count") or 0)
            meta["forks"] = int(body.get("forks_count") or 0)
    except Exception:
        pass
    return meta


def view_contract() -> dict[str, Any]:
    """解析核对稿与页面文案。改中文只改这里。"""
    return {
        "brand": "中国专利.skill",
        "brand_sub": "申请文件 · 分案核对",
        "search_placeholder": "搜索案件、特征、出处",
        "theme_title": "主题",
        "disclaimer": "本页是分案核对给人看的页面，不是法律意见。分案不得超出原申请记载范围；提交时点与资格由代理复核。写作包只读同目录的 Markdown。",
        "noscript": "浏览器未启用脚本。下面列出案件范围与原始披露表。启用脚本后可看切开分流。",
        "fork_caption": "按技术问题切开，不超出原文",
        "pool_caption": "首次提交原文",
        "shared_lead": "共用术语，不单独构成发明：",
        "feat_legend": "带子颜色跟案件走。红带 = 重合或缺失。",
        "bound_feat_col": "必要特征",
        "split_heading": "从原文切开",
        "split_hint": "左为主题，中为特征，右为各案。交叉红带就是没切开。",
        "bound_heading": "特征落点",
        "inspect_hint": "点带子或节点，看它从原文带走了什么、支持是否够。",
        "src_lead": "出处：",
        "overlap_detail": "共用术语可以留，同一必要特征不能切两份。",
        "missing_detail": "首次提交没有这一步。交底新补的不能写进分案权要。",
        "feat_n": "条特征",
        "case_n": "案",
        "no_disc_bar": "尚未核披露",
        "empty_cases": "没有匹配的案件",
        "empty_disc": "没有匹配的条目",
        "empty_gaps": "没有补件条目",
        "overlap_chip": "重合",
        "overlap_warn_lead": "边界没切开：",
        "support_bar_ok": "支持齐",
        "support_bar_pending": "待核",
        "support_bar_missing": "缺",
        "combo_count": "独权组合",
        "mother_child": "母案 / 分案",
        "filed": "已提交",
        "planning": "提交前规划",
        "tabs": {"split": "过程与边界", "disc": "原始披露", "gaps": "补件"},
        "filters": {"case": "案件", "support": "支持"},
        "summary": {
            "family": "家族",
            "disclosure": "原始披露",
            "boundary": "案件边界",
            "go": "能否往下写",
            "overlap": "处重合",
            "no_overlap": "无重合",
            "stop": "停写",
            "hold": "有待核",
            "wait": "待确认",
            "write": "可写",
            "items": "条",
        },
        "theme": {"auto": "跟随系统", "light": "浅色", "dark": "深色"},
        "scope_headers": {"case": "案件", "problem": "技术问题", "combo": "独权组合"},
        "disc_note": "证据栏只填首次提交的权要、说明书段落和图号。聊天、最新交底、修改稿可以帮你定位，但不能当原始出处。跨实施例拼接重点看组合关系，不看各特征是否分别出现过。",
        "disc_headers": {
            "case": "案件",
            "loc": "拟写入位置",
            "feat": "特征或组合",
            "src": "原始出处",
            "support": "支持",
            "why": "推导 / 说明",
        },
        "steps": [
            {"title": "原文披露", "body": "首次提交的权要、说明书、附图，这是分案唯一的事实池。"},
            {"title": "按问题切开", "body": "一案一个技术问题。共用术语可以留，同一发明不能切两份。"},
            {"title": "配独权组合", "body": "各案只带走能单独实施的必要特征。"},
            {"title": "核原始支持", "body": "每条组合回到原文：明确记载、可直接确定、待核、缺失。"},
        ],
        "support": {
            "recorded": "明确记载",
            "implicit": "可直接确定",
            "pending": "待核",
            "missing": "缺失",
        },
        "support_aliases": {
            "明确记载": "recorded",
            "可直接且毫无疑义地确定": "implicit",
            "可直接确定": "implicit",
            "待核": "pending",
            "待确认": "pending",
            "缺失": "missing",
            "无": "missing",
            "没有": "missing",
        },
        "verdict": {
            "keep": "母案保留",
            "write": "可写分案",
            "hold": "先收敛",
            "stop": "停写",
            "wait": "待确认",
        },
        "gap_level": {"missing": "缺失", "pending": "待核", "note": "备忘"},
        "cls": ["cm", "c1", "c2", "c3"],
        "headings": {
            "scope": ["案件范围", "范围表"],
            "disc": ["原始披露", "披露表"],
            "gaps": ["补件", "补件清单"],
            "shared": ["共用术语", "共用披露"],
        },
        "scope_cols": {
            "case": ["案件"],
            "problem": ["技术问题"],
            "combo": ["独权", "特征组合", "必要特征"],
            "io": ["输入", "输出"],
            "figs": ["实施例", "附图"],
            "effect": ["效果"],
        },
        "disc_cols": {
            "case": ["案件"],
            "loc": ["位置", "权项", "说明书"],
            "feat": ["特征", "组合"],
            "src": ["原始", "出处", "段落", "图号"],
            "support": ["支持", "记载", "待核", "缺失"],
            "why": ["推导", "说明", "理由"],
        },
    }


def view_dict() -> dict[str, Any]:
    """写入页面 JSON 的文案；解析用别名不进页面。"""
    return {key: value for key, value in view_contract().items() if key not in _VIEW_SKIP}


def build_view_data(
    parsed: dict[str, Any],
    *,
    contract: dict[str, Any],
    directory: Path,
    repo: dict[str, Any] | None = None,
    generated: str | None = None,
) -> dict[str, Any]:
    labels = contract.get("summary") or {}
    support_zh = contract.get("support") or {}
    cases = parsed.get("cases") or []
    disc = parsed.get("disc") or []
    mothers = sum(1 for c in cases if c.get("mother"))
    children = len(cases) - mothers
    overlap_n = sum(1 for f in parsed.get("feats") or [] if f.get("overlap"))
    counts = {"recorded": 0, "implicit": 0, "pending": 0, "missing": 0}
    for row in disc:
        key = str(row.get("support") or "")
        if key in counts:
            counts[key] += 1
    stop_cases = [c for c in cases if c.get("verdict") == "stop"]
    hold = any(c.get("verdict") == "hold" for c in cases)
    wait = any(c.get("verdict") == "wait" for c in cases)
    go = "stop" if stop_cases else "hold" if hold else "wait" if wait else "write"
    stage = parsed.get("meta") or {}
    return {
        "meta": {
            "title": parsed.get("title") or directory.name,
            "dir": directory.name,
            "app_no": stage.get("app_no") or "",
            "filing_date": stage.get("filing_date") or "",
            "stage": stage.get("stage") or "",
            "generated": generated or datetime.now().strftime("%Y-%m-%d %H:%M"),
            "disclaimer": contract.get("disclaimer") or "",
            "repo": repo or _empty_repo(),
            "family": {"mother": mothers, "child": max(children, 0)},
            "disc_count": len(disc),
            "support_counts": counts,
            "overlap": overlap_n,
            "go": go,
            "stop_names": [c.get("name") for c in stop_cases],
            "has_disc": bool(parsed.get("has_disc")),
        },
        "cases": cases,
        "disc": disc,
        "feats": parsed.get("feats") or [],
        "gaps": parsed.get("gaps") or [],
        "shared": parsed.get("shared") or [],
        "pool": parsed.get("pool") or [],
        "dict": view_dict(),
        "labels": labels,
        "support_zh": support_zh,
    }


def noscript_html(data: dict[str, Any]) -> str:
    esc = html.escape
    d = data.get("dict") or {}
    meta = data["meta"]
    scope_h = d.get("scope_headers") or {}
    disc_h = d.get("disc_headers") or {}
    parts = [
        '<div class="nojs">',
        f"<h1>{esc(meta['title'])}</h1>",
        f"<p>{esc(meta['disclaimer'])}</p>",
        f"<p>{esc(d.get('noscript') or '')}</p>",
        "<h2>" + esc((d.get("tabs") or {}).get("split") or "") + "</h2>",
        "<table><thead><tr><th>"
        + esc(scope_h.get("case") or "")
        + "</th><th>"
        + esc(scope_h.get("problem") or "")
        + "</th><th>"
        + esc(scope_h.get("combo") or "")
        + "</th></tr></thead><tbody>",
    ]
    for case in data.get("cases") or []:
        parts.append(
            "<tr><td>"
            + esc(case.get("name") or "")
            + "</td><td>"
            + esc(case.get("problem") or "")
            + "</td><td>"
            + esc("、".join(case.get("combo") or []))
            + "</td></tr>"
        )
    parts.append("</tbody></table>")
    if data.get("disc"):
        parts.append("<h2>" + esc((d.get("tabs") or {}).get("disc") or "") + "</h2>")
        parts.append(
            "<table><thead><tr><th>"
            + esc(disc_h.get("case") or "")
            + "</th><th>"
            + esc(disc_h.get("feat") or "")
            + "</th><th>"
            + esc(disc_h.get("support") or "")
            + "</th></tr></thead><tbody>"
        )
        zh = d.get("support") or {}
        name_of = {c["id"]: c["name"] for c in data.get("cases") or []}
        for row in data["disc"]:
            parts.append(
                "<tr><td>"
                + esc(name_of.get(row.get("case"), row.get("case") or ""))
                + "</td><td>"
                + esc(row.get("feat") or "")
                + "</td><td>"
                + esc(zh.get(row.get("support"), row.get("support") or ""))
                + "</td></tr>"
            )
        parts.append("</tbody></table>")
    parts.append("</div>")
    return "".join(parts)


def render_html(data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/").replace("<!--", "<\\!--")
    title = data["meta"]["title"]
    out = (HTML_DIR / "divisional_view.html").read_text(encoding="utf-8-sig")
    out = out.replace("__DOC_TITLE__", html.escape(title))
    out = out.replace("/*__CSS__*/", (HTML_DIR / "divisional_view.css").read_text(encoding="utf-8-sig"))
    out = out.replace("<!--__NOSCRIPT__-->", noscript_html(data))
    out = out.replace("/*__DIVISIONAL_DATA__*/", payload)
    out = out.replace("/*__JS__*/", (HTML_DIR / "divisional_view.js").read_text(encoding="utf-8-sig"))
    return out


def html_name(slug: str, stamp: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in slug).strip("-") or "divisional"
    return f"分案核对-{safe}-{stamp}.html"


def js_ok() -> bool:
    node = shutil.which("node")
    if not node:
        return True
    return subprocess.run(
        [node, "--check", str(HTML_DIR / "divisional_view.js")],
        capture_output=True,
    ).returncode == 0


def write_divisional_html(
    directory: Path,
    *,
    offline: bool = True,
    repo: dict[str, Any] | None = None,
    generated: str | None = None,
    out: Path | None = None,
) -> Path:
    directory = directory.resolve()
    md = find_check_md(directory)
    if md is None:
        raise FileNotFoundError("目录里没有分案核对稿.md")
    contract = view_contract()
    parsed = parse_path(md, contract)
    if not parsed.get("cases"):
        raise ValueError("核对稿里没有解析到案件范围表")
    data = build_view_data(
        parsed,
        contract=contract,
        directory=directory,
        repo=repo or repo_meta(offline),
        generated=generated,
    )
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    if generated:
        bits = generated.replace(":", "").replace(" ", "-")
        stamp = "".join(ch for ch in bits if ch.isalnum() or ch == "-")[:15] or stamp
    path = out or (directory / html_name(str(data["meta"]["dir"]), stamp))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_html(data))
    return path


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="写出分案核对单文件 HTML")
    parser.add_argument("--dir", required=True, help="含分案核对稿.md 的产出目录")
    parser.add_argument("--offline", action="store_true", help="不请求 GitHub star/fork")
    parser.add_argument("--generated", default="", help="页面显示的生成时间")
    parser.add_argument("--out", default="", help="输出路径")
    args = parser.parse_args(argv)
    if not js_ok():
        print("DIVISIONAL_HTML_ERROR: divisional_view.js 语法检查不过（node --check），未出页面", file=sys.stderr)
        return 2
    try:
        repo = repo_meta(args.offline)
        path = write_divisional_html(
            Path(args.dir),
            offline=args.offline,
            repo=repo,
            generated=args.generated or None,
            out=Path(args.out) if args.out else None,
        )
    except Exception as exc:
        print(f"DIVISIONAL_HTML_ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"DIVISIONAL_HTML: {path.as_posix()}")
    print(f"SIZE_KB: {path.stat().st_size // 1024}")
    print(f"REPO_STARS: {repo['stars'] if repo.get('stars') is not None else '未取到'}")
    print(f"REPO_FORKS: {repo['forks'] if repo.get('forks') is not None else '未取到'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
