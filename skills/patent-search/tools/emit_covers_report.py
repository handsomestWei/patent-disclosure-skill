# -*- coding: utf-8 -*-
"""特征覆盖精排旁路报告。不改动 SEARCH-*.md 列表正文。"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


def _text(value: Any, empty: str = "—") -> str:
    if value is None:
        return empty
    if isinstance(value, bool):
        return "是" if value else "否"
    text = str(value).strip()
    return text if text else empty


def _md_escape(value: Any) -> str:
    return _text(value).replace("|", "\\|").replace("\n", " ")


def _string(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _verified(row: dict, originals: list, feature: dict | None) -> bool:
    """只核输入原文与摘录的归属；语义判断须由复核者独立给出。"""
    ev = row.get("evidence")
    if not feature or not _string(feature.get("text")) or not isinstance(ev, dict):
        return False
    quote = _string(ev.get("quote"))
    key = ("pub_number", "section", "locator")
    if not (
        ev.get("verified") is True and isinstance(ev.get("supports"), bool)
        and quote and _string(ev.get("locator")) and ev.get("section") in ("claim", "description")
        and _string(ev.get("pub_number")) and ev["pub_number"] == row.get("pub_number")
        and _string(ev.get("feature_id")) and ev["feature_id"] == row.get("feature_id")
        and _string(ev.get("qualified_id")) == _string(row.get("qualified_id"))
    ):
        return False
    texts = {_string(src.get("text")) for src in originals if isinstance(src, dict)
             and all(src.get(k) == ev[k] for k in key)}
    return len(texts) == 1 and quote in texts.pop()


def normalize_covers(payload: dict[str, Any]) -> dict[str, Any]:
    """旧 covers_feature 仅作候选意向；原文覆盖必须重新核验，未知不是否定。"""
    features = payload.get("features") or []
    rows: dict[tuple, dict] = {}
    for raw in payload.get("rows") or []:
        row = dict(raw)
        for key in ("query", "source", "searched_at", "scope", "retrieved", "truncated"):
            row.setdefault(key, payload.get(key))
        fid, qid = _string(row.get("feature_id")), _string(row.get("qualified_id"))
        matches = [f for f in features if fid and f.get("feature_id") == fid
                   and (not qid or _string(f.get("qualified_id")) == qid)]
        if len(matches) != 1 and any(f.get("feature_id") == fid for f in features):
            raise ValueError(f"{fid} 的 qualified_id 有歧义或不匹配")
        feature = matches[0] if matches else None
        if feature and feature.get("qualified_id"):
            row["qualified_id"] = qid = feature["qualified_id"]
        abstract, snippet = _string(row.get("abstract")), _string(row.get("snippet"))
        score = row.get("score")
        if type(score) is int and 0 <= score <= 5 and (abstract or snippet):
            row["score"] = score if abstract else min(score, 3)
        else:
            row["score"] = None
        candidate = row.get("candidate", row.get("covers_feature"))
        row["candidate"] = None
        if row["score"] is not None:
            row["candidate"] = candidate if isinstance(candidate, bool) else row["score"] >= 3
        verified = _verified(row, payload.get("originals") or [], feature)
        row["evidence_status"] = "verified" if verified else "unverified"
        row["covers_feature"] = row["evidence"]["supports"] if verified else None
        if not verified:
            row["evidence"] = None
        row["evidence_depth"] = row["evidence"]["section"] if verified else (
            "abstract" if abstract else "snippet" if snippet else "unknown")
        pub = _string(row.get("pub_number"))
        key = (fid, qid, pub) if pub and fid else (len(rows),)
        prev = rows.get(key)
        if prev:
            if verified and prev["evidence"] and prev["covers_feature"] != row["covers_feature"]:
                raise ValueError(f"{qid or fid} / {pub} 原文判断冲突，须复核")
            # 排序和证据各自择优，不能让高分摘要挤掉独立核验。
            if prev["score"] is not None and (row["score"] is None or prev["score"] > row["score"]):
                row, prev = prev, row
            if not row["evidence"] and prev["evidence"]:
                for field in ("evidence", "evidence_status", "covers_feature", "evidence_depth"):
                    row[field] = prev[field]
        rows[key] = row
    return {**payload, "rows": list(rows.values())}


def covers_paths_beside(search_md: Path) -> tuple[Path, Path]:
    stem = search_md.stem
    parent = search_md.parent
    return parent / f"{stem}.covers.md", parent / f"{stem}.covers.json"


def render_covers_report(payload: dict[str, Any]) -> str:
    return _render(normalize_covers(payload))


def _render(payload: dict[str, Any]) -> str:
    features = list(payload.get("features") or [])
    rows = list(payload.get("rows") or [])
    search_md = _text(payload.get("search_md"), empty="")
    lines = [
        f"# 特征覆盖精排 {Path(str(payload.get('report_name') or 'covers')).stem}",
        "",
        "> 本文件是著录检索列表的旁路，**不是**检索清单本身。列表见同一次的 `SEARCH-*.md`。",
        "",
        f"- **生成时间**：{_text(payload.get('ranked_at'))}",
        f"- **对应列表**：{search_md or '—'}",
        f"- **特征数**：{len(features)}",
        f"- **打分行数**：{len(rows)}",
        "",
        "## 特征",
        "",
        "| 特征 | qualified_id | 权号 | 原文短语 |",
        "| --- | --- | ---: | --- |",
    ]
    for feat in features:
        lines.append(
            f"| {_md_escape(feat.get('feature_id'))} | {_md_escape(feat.get('qualified_id'))} | "
            f"{_md_escape(feat.get('claim_no'))} | "
            f"{_md_escape(feat.get('text'))} |"
        )
    lines.extend(["", "## 按特征精排", "", "摘要与片段只作候选排序；原文覆盖须另取权项或说明书核验，待核不代表不覆盖。", ""])
    if not rows:
        lines.append("无打分行。")
        lines.append("")
        return "\n".join(lines)

    by_feat: dict[str, list[dict]] = {}
    for row in rows:
        fid = row.get("qualified_id") or _string(row.get("feature_id")) or "（未标）"
        by_feat.setdefault(fid, []).append(row)

    for fid, items in by_feat.items():
        lines.append(f"### {fid}")
        lines.append("")
        lines.append("| 公开号 | 候选 | 排序分 | 摘要/片段 | 检索范围 | 原文覆盖 | 原文定位及摘录 |")
        lines.append("| --- | --- | ---: | --- | --- | --- | --- |")
        for item in items:
            link = str(item.get("link") or "").strip()
            pub = _text(item.get("pub_number"))
            pub_cell = f"[{pub}]({link})" if link else pub
            flag = {True: "支持", False: "不支持", None: "待核"}[item["covers_feature"]]
            ev = item["evidence"]
            ref = f"{ev['section']} {ev['locator']}：{ev['quote']}" if ev else ""
            snippet = _md_escape(item.get("abstract") or item.get("snippet"))
            lines.append(
                f"| {pub_cell} | {_text(item['candidate'])} | {_md_escape(item['score'])} | {snippet} | "
                f"{_md_escape(item.get('scope') or '未知')} | {flag} | {_md_escape(ref)} |"
            )
        lines.append("")
    return "\n".join(lines)


def write_covers_report(
    payload: dict[str, Any],
    *,
    beside: Path | None = None,
    output_dir: Path | None = None,
) -> tuple[Path, Path]:
    when = datetime.now()
    payload = normalize_covers(payload)
    payload.setdefault("ranked_at", when.strftime("%Y-%m-%d %H:%M:%S"))
    if beside:
        md_path, json_path = covers_paths_beside(Path(beside))
    else:
        folder = Path(output_dir) if output_dir else Path.cwd()
        folder.mkdir(parents=True, exist_ok=True)
        stamp = when.strftime("%Y%m%d-%H%M%S")
        md_path = folder / f"SEARCH-{stamp}.covers.md"
        json_path = folder / f"SEARCH-{stamp}.covers.json"
    payload["report_name"] = md_path.name
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(_render(payload), encoding="utf-8")
    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return md_path, json_path


def _load(path: Path | None) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8") if path else sys.stdin.read()
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("JSON 须为对象")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="落盘 covers_feature 旁路 md/json")
    parser.add_argument("--json", dest="json_path", help="打分结果 JSON；缺省读 stdin")
    parser.add_argument(
        "--beside",
        help="对应的 SEARCH-*.md 路径；写出 SEARCH-*.covers.md / .covers.json",
    )
    parser.add_argument("--output-dir", help="无 --beside 时的目录")
    args = parser.parse_args(argv)
    try:
        payload = _load(Path(args.json_path) if args.json_path else None)
        md_path, json_path = write_covers_report(
            payload,
            beside=Path(args.beside) if args.beside else None,
            output_dir=Path(args.output_dir) if args.output_dir else None,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"EPUB_SEARCH_COVERS_MD: {md_path}", flush=True)
    print(f"EPUB_SEARCH_COVERS_JSON: {json_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
