#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""蒸馏档案 → 单文件 HTML（给人看的主交付）。Markdown / YAML 仍给写作包读。

  python skills/patent-distill/tools/emit_distill_html.py --dir outputs/patent-distill/<档案>
  python skills/patent-distill/tools/emit_distill_html.py --dir outputs/patent-distill/<档案> --offline
"""
from __future__ import annotations

import argparse
import html
import json
import re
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

from distill_md import NOTE_KEYS, STYLE_KEYS, first_table, keyed_sections, parse_blocks
from distill_spec import load_contract, zh_all, zh_fields, zh_group
from distill_validate import load_yaml, validate_batch
from stdio_utf8 import ensure_utf8_stdio

HTML_DIR = _HERE / "html"
REPO_SLUG = "handsomestWei/patent-disclosure-skill"
DISCLAIMER = (
    "本页是蒸馏观察给人看的页面，不是法律意见。"
    "文风不含样本技术方案。推测栏不进入 playbook。"
    "写作包只读同目录的 Markdown / YAML。"
)

_TOKEN = re.compile(r"`[^`]+`|[A-Za-z][A-Za-z0-9_]*")
_ENUM_GROUPS = (
    "independent_grain",
    "independent_count",
    "dependent_layer",
    "leave_in_spec",
    "never_in_independent",
    "point_split",
    "points_per_disclosure",
    "support_rule",
    "figure_binding",
    "layout_pattern",
)


def view_dict() -> dict[str, Any]:
    """运行时从 contract.yaml 的 zh 节组装页面字典，不在代码里写死中文。"""
    enum: dict[str, str] = {}
    for name in _ENUM_GROUPS:
        enum.update(zh_group(name))
    nested = {
        "dest": zh_group("dest"),
        "status": zh_group("status"),
        "strength": zh_group("strength"),
        "role": zh_group("input_role"),
        "type": zh_group("patent_type"),
        "ownership": zh_group("ownership"),
        "enum": enum,
        "bool": zh_group("bool"),
        "label": zh_all(),
    }
    return nested


def humanize(text: Any) -> str:
    """把机读枚举换成中文。路径、扩展名、代码块里的键保持原样。"""
    raw = str(text or "")
    if not raw:
        return raw
    labels = zh_all()
    trimmed = raw.strip()
    if trimmed in labels:
        return labels[trimmed]

    def repl(match: re.Match[str]) -> str:
        token = match.group(0)
        if token.startswith("`"):
            return token
        zh = labels.get(token)
        if not zh:
            return token
        start = match.start()
        before = raw[start - 1] if start else ""
        after = raw[match.end() : match.end() + 1]
        if before in {".", "/", "\\"} or after in {".", "/", "\\"}:
            return token
        return zh

    return _TOKEN.sub(repl, raw)


def display_cell(text: Any) -> str:
    raw = str(text or "").strip()
    if ("/" in raw or "\\" in raw) and Path(raw).suffix:
        raw = Path(raw).name
    return humanize(raw)


def humanize_blocks(blocks: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for block in blocks or []:
        item = dict(block)
        kind = item.get("type")
        if kind in {"p", "h"}:
            item["text"] = humanize(item.get("text"))
        elif kind == "list":
            item["items"] = [humanize(row) for row in item.get("items") or []]
        elif kind == "table":
            item["headers"] = [humanize(h) for h in item.get("headers") or []]
            item["rows"] = [[display_cell(c) for c in row] for row in item.get("rows") or []]
        out.append(item)
    return out


def humanize_sections(keyed: dict[str, Any]) -> dict[str, Any]:
    for value in keyed.values():
        items = value if isinstance(value, list) else [value]
        for section in items:
            if isinstance(section, dict) and "blocks" in section:
                section["blocks"] = humanize_blocks(section.get("blocks"))
    return keyed


def _empty_repo() -> dict[str, Any]:
    return {"url": f"https://github.com/{REPO_SLUG}", "stars": None, "forks": None}


def repo_meta(offline: bool) -> dict[str, Any]:
    """生成时请求一次 GitHub 取 star / fork 并写进文件；页面打开后不再联网。"""
    meta = _empty_repo()
    if offline:
        return meta
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO_SLUG}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "patent-distill"},
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            body = json.load(resp)
            meta["stars"] = int(body.get("stargazers_count") or 0)
            meta["forks"] = int(body.get("forks_count") or 0)
    except Exception:
        pass
    return meta


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _short_path(raw: str) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    return Path(text).name or text


def _zh_enum(value: Any) -> str:
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, list):
        return "、".join(_zh_enum(item) for item in value) or "—"
    text = str(value or "").strip()
    if not text:
        return "—"
    return zh_all().get(text, text)


def _kv(block: dict[str, Any] | None, labels: dict[str, str]) -> list[dict[str, str]]:
    data = block if isinstance(block, dict) else {}
    rows = []
    for key, label in labels.items():
        if key not in data:
            continue
        rows.append({"k": label, "v": _zh_enum(data.get(key))})
    return rows


def load_style(directory: Path) -> dict[str, Any] | None:
    profile_path = directory / "profile.yaml"
    if not profile_path.is_file():
        return None
    profile = load_yaml(profile_path)
    style = profile.get("style") if isinstance(profile.get("style"), dict) else {}
    if style.get("enabled") is not True:
        return None
    keyed = humanize_sections(keyed_sections(_read(directory / "style.md"), STYLE_KEYS))
    samples_blocks = humanize_blocks(parse_blocks(_read(directory / "samples.md")))
    sample_rows = []
    for item in profile.get("inputs") or []:
        if not isinstance(item, dict):
            continue
        sample_rows.append(
            {
                "path": str(item.get("path") or ""),
                "name": _short_path(str(item.get("path") or "")),
                "role": str(item.get("role") or ""),
                "role_zh": zh_group("input_role").get(str(item.get("role") or ""), str(item.get("role") or "")),
            }
        )
    return {
        "profile_id": str(profile.get("profile_id") or directory.name),
        "patent_type": str(profile.get("patent_type") or ""),
        "patent_type_zh": zh_group("patent_type").get(str(profile.get("patent_type") or ""), str(profile.get("patent_type") or "")),
        "status": str(style.get("status") or "draft"),
        "status_zh": zh_group("status").get(str(style.get("status") or "draft"), str(style.get("status") or "")),
        "industry": str(profile.get("industry") or profile.get("suggested_industry") or ""),
        "industry_confirmed": profile.get("industry_confirmed") is True,
        "samples_confirmed": profile.get("samples_confirmed") is True,
        "sample_count": len(sample_rows),
        "sections": keyed,
        "application": humanize_blocks(parse_blocks(_read(directory / "sections" / "application.md"))),
        "samples_md": samples_blocks,
        "samples": sample_rows,
    }


def load_case(directory: Path, *, case_id: str = "") -> dict[str, Any]:
    profile = load_yaml(directory / "profile.yaml")
    strategy = profile.get("strategy") if isinstance(profile.get("strategy"), dict) else {}
    note = keyed_sections(_read(directory / "策略观察.md"), NOTE_KEYS)
    matrix_section = note.get("matrix") or {}
    table = first_table(matrix_section.get("blocks") or [])
    playbook_path = directory / "playbook.yaml"
    playbook = None
    if playbook_path.is_file() and strategy.get("callable") is True:
        raw = load_yaml(playbook_path)
        fields = zh_fields()
        playbook = {
            "status": str(raw.get("status") or ""),
            "strength": str(raw.get("strength") or ""),
            "must_not_copy": [str(item) for item in (raw.get("must_not_copy") or [])],
            "claims": _kv(raw.get("claims"), fields.get("claims") or {}),
            "spec": _kv(raw.get("spec"), fields.get("spec") or {}),
            "disclosure": _kv(raw.get("disclosure"), fields.get("disclosure") or {}),
            "layout": _kv(raw.get("layout"), fields.get("layout") or {}),
            "apply": _kv(raw.get("apply"), fields.get("apply") or {}),
        }
    inputs = []
    for item in profile.get("inputs") or []:
        if not isinstance(item, dict):
            continue
        inputs.append(
            {
                "path": str(item.get("path") or ""),
                "name": _short_path(str(item.get("path") or "")),
                "role": str(item.get("role") or ""),
                "role_zh": zh_group("input_role").get(str(item.get("role") or ""), str(item.get("role") or "")),
            }
        )
    dest_counts = {"independent": 0, "dependent": 0, "spec": 0, "gap": 0}
    rows = (table or {}).get("row_dests") or []
    for dests in rows:
        for dest in dests:
            if dest in dest_counts:
                dest_counts[dest] += 1
    humanize_sections(note)
    if table:
        table = dict(table)
        table["headers"] = [humanize(h) for h in table.get("headers") or []]
        table["rows"] = [[display_cell(c) for c in row] for row in table.get("rows") or []]
    return {
        "case_id": case_id or str(profile.get("profile_id") or directory.name),
        "patent_type": str(profile.get("patent_type") or ""),
        "patent_type_zh": zh_group("patent_type").get(str(profile.get("patent_type") or ""), ""),
        "ownership": str(profile.get("ownership") or ""),
        "ownership_zh": zh_group("ownership").get(str(profile.get("ownership") or ""), ""),
        "strength": str(strategy.get("strength") or "none"),
        "strength_zh": zh_group("strength").get(str(strategy.get("strength") or "none"), ""),
        "status": str(strategy.get("status") or "draft"),
        "status_zh": zh_group("status").get(str(strategy.get("status") or "draft"), ""),
        "callable": strategy.get("callable") is True,
        "inputs": inputs,
        "note": note,
        "matrix": table,
        "dest_counts": dest_counts,
        "point_count": len((table or {}).get("rows") or []),
        "playbook": playbook,
    }


def build_view_data(
    directory: Path,
    *,
    repo: dict[str, Any] | None = None,
    generated: str | None = None,
) -> dict[str, Any]:
    directory = directory.resolve()
    batch_path = directory / "batch.yaml"
    style = None
    cases: list[dict[str, Any]] = []
    batch_id = directory.name
    patent_type = ""
    if batch_path.is_file():
        batch = load_yaml(batch_path)
        batch_id = str(batch.get("batch_id") or batch_id)
        patent_type = str(batch.get("patent_type") or "")
        if batch.get("style_dir") == ".":
            style = load_style(directory)
        for row in batch.get("cases") or []:
            if not isinstance(row, dict):
                continue
            rel = str(row.get("dir") or "")
            if not rel:
                continue
            cases.append(load_case(directory / rel, case_id=str(row.get("case_id") or "")))
    else:
        profile = load_yaml(directory / "profile.yaml")
        batch_id = str(profile.get("profile_id") or batch_id)
        patent_type = str(profile.get("patent_type") or "")
        style = load_style(directory)
        strategy = profile.get("strategy") if isinstance(profile.get("strategy"), dict) else {}
        if strategy.get("enabled") is True:
            cases.append(load_case(directory, case_id=batch_id))
    if not patent_type:
        if style:
            patent_type = str(style.get("patent_type") or "")
        elif cases:
            patent_type = str(cases[0].get("patent_type") or "")
    hint = int(load_contract().get("style_sample_hint") or 4)
    sample_count = int((style or {}).get("sample_count") or 0)
    tracks = []
    if style:
        tracks.append("style")
    if cases:
        tracks.append("strategy")
    return {
        "meta": {
            "batch_id": batch_id,
            "patent_type": patent_type,
            "patent_type_zh": zh_group("patent_type").get(patent_type, patent_type),
            "tracks": tracks,
            "sample_count": sample_count,
            "style_sample_hint": hint,
            "sample_over_hint": bool(style) and sample_count > hint,
            "case_count": len(cases),
            "generated": generated or datetime.now().strftime("%Y-%m-%d %H:%M"),
            "disclaimer": DISCLAIMER,
            "repo": repo or _empty_repo(),
        },
        "style": style,
        "cases": cases,
        "dict": view_dict(),
    }


def noscript_html(data: dict[str, Any]) -> str:
    esc = html.escape
    meta = data["meta"]
    parts = [
        '<div class="nojs">',
        f"<h1>专利蒸馏 · {esc(meta['batch_id'])}</h1>",
        f"<p>{esc(meta['disclaimer'])}</p>",
        "<p>浏览器未启用脚本，下面只列文风要点与点—权要对照。启用脚本后可切换页签、筛选去向、打印。</p>",
    ]
    style = data.get("style")
    if style:
        parts.append("<h2>文风</h2>")
        for key, _label in STYLE_KEYS:
            section = (style.get("sections") or {}).get(key) or {}
            parts.append(f"<h3>{esc(section.get('title') or _label)}</h3>")
            for block in section.get("blocks") or []:
                if block.get("type") == "p":
                    parts.append(f"<p>{esc(block.get('text') or '')}</p>")
                elif block.get("type") == "list":
                    items = "".join(f"<li>{esc(item)}</li>" for item in block.get("items") or [])
                    parts.append(f"<ul>{items}</ul>")
    for case in data.get("cases") or []:
        parts.append(f"<h2>思路 · {esc(case['case_id'])}</h2>")
        table = case.get("matrix") or {}
        if table.get("headers"):
            th = "".join(f"<th>{esc(h)}</th>" for h in table["headers"])
            trs = []
            for row in table.get("rows") or []:
                trs.append("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in row) + "</tr>")
            parts.append(
                f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"
            )
        observe = ((case.get("note") or {}).get("observe") or {}).get("blocks") or []
        for block in observe:
            if block.get("type") == "p":
                parts.append(f"<p>{esc(block.get('text') or '')}</p>")
    parts.append("</div>")
    return "".join(parts)


def render_html(data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/").replace("<!--", "<\\!--")
    title = f"专利蒸馏 · {data['meta']['batch_id']}"
    out = (HTML_DIR / "distill_view.html").read_text(encoding="utf-8-sig")
    out = out.replace("__DOC_TITLE__", html.escape(title))
    out = out.replace("/*__CSS__*/", (HTML_DIR / "distill_view.css").read_text(encoding="utf-8-sig"))
    out = out.replace("<!--__NOSCRIPT__-->", noscript_html(data))
    out = out.replace("/*__DISTILL_DATA__*/", payload)
    out = out.replace("/*__JS__*/", (HTML_DIR / "distill_view.js").read_text(encoding="utf-8-sig"))
    return out


def html_name(batch_id: str, stamp: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in batch_id).strip("-") or "distill"
    return f"专利蒸馏-{safe}-{stamp}.html"


def js_ok() -> bool:
    node = shutil.which("node")
    if not node:
        return True
    return subprocess.run(
        [node, "--check", str(HTML_DIR / "distill_view.js")],
        capture_output=True,
    ).returncode == 0


def write_distill_html(
    directory: Path,
    *,
    offline: bool = True,
    repo: dict[str, Any] | None = None,
    generated: str | None = None,
    out: Path | None = None,
    require_valid: bool = True,
) -> Path:
    directory = directory.resolve()
    if require_valid:
        errors = validate_batch(directory)
        if errors:
            raise ValueError("档案未通过校验，先跑 validate_distill.py: " + "; ".join(errors))
    data = build_view_data(
        directory,
        repo=repo or repo_meta(offline),
        generated=generated,
    )
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    if generated:
        bits = generated.replace(":", "").replace(" ", "-")
        stamp = "".join(ch for ch in bits if ch.isalnum() or ch == "-")[:15] or stamp
    path = out or (directory / html_name(str(data["meta"]["batch_id"]), stamp))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_html(data))
    return path


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="写出专利蒸馏单文件 HTML")
    parser.add_argument("--dir", required=True, help="outputs/patent-distill/<档案>")
    parser.add_argument("--offline", action="store_true", help="不请求 GitHub star/fork")
    parser.add_argument("--generated", default="", help="页面显示的生成时间")
    parser.add_argument("--out", default="", help="输出路径（默认档案目录/专利蒸馏-{id}-{时间戳}.html）")
    args = parser.parse_args(argv)
    if not js_ok():
        print("DISTILL_HTML_ERROR: distill_view.js 语法检查不过（node --check），未出页面", file=sys.stderr)
        return 2
    try:
        repo = repo_meta(args.offline)
        path = write_distill_html(
            Path(args.dir),
            offline=args.offline,
            repo=repo,
            generated=args.generated or None,
            out=Path(args.out) if args.out else None,
        )
    except Exception as exc:
        print(f"DISTILL_HTML_ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"DISTILL_HTML: {path.as_posix()}")
    print(f"SIZE_KB: {path.stat().st_size // 1024}")
    print(f"REPO_STARS: {repo['stars'] if repo.get('stars') is not None else '未取到'}")
    print(f"REPO_FORKS: {repo['forks'] if repo.get('forks') is not None else '未取到'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
