# -*- coding: utf-8 -*-
"""蒸馏 Markdown 子集：标题、段落、列表、表格。给人看的 HTML 用。"""
from __future__ import annotations

import re
from typing import Any

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_LIST = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
_SEP = re.compile(r"^\s*\|?\s*:?-{2,}.*\|")
_EMPTY = {"", "—", "–", "-", "无", "/", "n/a", "na", "none"}

DEST_INDEPENDENT = ("独权", "独立权利要求", "独立权")
DEST_DEPENDENT = ("从属", "从权")
DEST_SPEC = ("仅说明书", "说明书", "披露未请求")
DEST_GAP = ("申请无", "交底有", "未写入申请", "未请求保护")

STYLE_KEYS = (
    ("scope", "适用范围"),
    ("habits", "章节习惯"),
    ("taboo", "忌语"),
    ("nofact", "不写入"),
)
NOTE_KEYS = (
    ("materials", "材料"),
    ("points", "点清单"),
    ("matrix", "对照"),
    ("timeline", "时间轴"),
    ("observe", "观察"),
    ("speculate", "推测"),
)


def split_row(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def parse_table(lines: list[str]) -> dict[str, Any]:
    rows = [split_row(line) for line in lines if line.strip()]
    if len(rows) < 2:
        return {"type": "table", "headers": [], "rows": []}
    headers = rows[0]
    body: list[list[str]] = []
    for row in rows[1:]:
        joined = "".join(row)
        if set(joined) <= set("-: |"):
            continue
        while len(row) < len(headers):
            row.append("")
        body.append(row[: len(headers)])
    return {"type": "table", "headers": headers, "rows": body}


def parse_blocks(text: str) -> list[dict[str, Any]]:
    lines = (text or "").replace("\r\n", "\n").split("\n")
    blocks: list[dict[str, Any]] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        heading = _HEADING.match(line)
        if heading:
            blocks.append(
                {
                    "type": "h",
                    "level": len(heading.group(1)),
                    "text": heading.group(2).strip(),
                }
            )
            i += 1
            continue
        if line.strip().startswith("|") and i + 1 < n and _SEP.match(lines[i + 1]):
            table_lines = [line]
            i += 1
            while i < n and lines[i].strip().startswith("|"):
                table_lines.append(lines[i])
                i += 1
            table = parse_table(table_lines)
            table["dest_cols"] = dest_columns(table["headers"])
            table["row_dests"] = [
                row_dests(table["headers"], row, table["dest_cols"]) for row in table["rows"]
            ]
            blocks.append(table)
            continue
        listed = _LIST.match(line)
        if listed:
            items: list[str] = []
            while i < n:
                hit = _LIST.match(lines[i])
                if not hit:
                    break
                items.append(hit.group(3).strip())
                i += 1
            blocks.append({"type": "list", "items": items})
            continue
        para = [line.strip()]
        i += 1
        while i < n:
            nxt = lines[i]
            if not nxt.strip() or _HEADING.match(nxt) or nxt.strip().startswith("|") or _LIST.match(nxt):
                break
            para.append(nxt.strip())
            i += 1
        blocks.append({"type": "p", "text": " ".join(para)})
    for block in blocks:
        blob = _block_text(block)
        block["unstable"] = "不稳定" in blob
    return blocks


def split_sections(text: str) -> list[dict[str, Any]]:
    blocks = parse_blocks(text)
    sections: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    prelude: list[dict[str, Any]] = []
    for block in blocks:
        if block["type"] == "h" and block["level"] <= 2:
            current = {"title": block["text"], "level": block["level"], "blocks": []}
            sections.append(current)
            continue
        if current is None:
            prelude.append(block)
        else:
            current["blocks"].append(block)
    if prelude:
        sections.insert(0, {"title": "", "level": 1, "blocks": prelude})
    return sections


def _norm_title(title: str) -> str:
    return re.sub(r"^\d+[\.、\)]\s*", "", title or "").strip()


def _title_score(title: str, keyword: str) -> int:
    if not keyword:
        return 0
    text = _norm_title(title)
    if text == keyword:
        return 3
    if text.startswith(keyword):
        return 2
    if keyword in text:
        return 1
    return 0


def pick_section(sections: list[dict[str, Any]], keyword: str) -> dict[str, Any] | None:
    ranked = sorted(
        (( _title_score(section.get("title") or "", keyword), i, section) for i, section in enumerate(sections)),
        reverse=True,
    )
    return ranked[0][2] if ranked and ranked[0][0] else None


def keyed_sections(
    text: str, keys: tuple[tuple[str, str], ...]
) -> dict[str, dict[str, Any]]:
    sections = split_sections(text)
    out: dict[str, dict[str, Any]] = {}
    used: set[int] = set()
    for key, keyword in keys:
        ranked = []
        for i, section in enumerate(sections):
            if i in used:
                continue
            score = _title_score(section.get("title") or "", keyword)
            if score:
                ranked.append((score, i, section))
        ranked.sort(key=lambda item: item[0], reverse=True)
        if ranked:
            _score, i, section = ranked[0]
            out[key] = section
            used.add(i)
        else:
            out[key] = {"title": keyword, "level": 2, "blocks": []}
    leftover = [section for i, section in enumerate(sections) if i not in used and (section.get("blocks") or section.get("title"))]
    if leftover:
        out["other"] = leftover
    return out


def dest_columns(headers: list[str]) -> list[str | None]:
    mapped: list[str | None] = []
    for i, header in enumerate(headers):
        kind = classify_header(header)
        if i == 0 and kind is None:
            mapped.append(None)
        else:
            mapped.append(kind)
    return mapped


def classify_header(header: str) -> str | None:
    text = header or ""
    if any(token in text for token in DEST_INDEPENDENT):
        return "independent"
    if any(token in text for token in DEST_DEPENDENT):
        return "dependent"
    if any(token in text for token in DEST_GAP):
        return "gap"
    if any(token in text for token in DEST_SPEC):
        return "spec"
    return None


def classify_cell(text: str) -> str | None:
    raw = text or ""
    if _empty(raw):
        return None
    if any(token in raw for token in DEST_GAP):
        return "gap"
    if "披露未请求" in raw or "仅说明书" in raw:
        return "spec"
    if any(token in raw for token in DEST_INDEPENDENT):
        return "independent"
    if any(token in raw for token in DEST_DEPENDENT):
        return "dependent"
    return None


def row_dests(headers: list[str], row: list[str], dest_cols: list[str | None] | None = None) -> list[str]:
    dests: list[str] = []
    cols = dest_cols or dest_columns(headers)
    for i, cell in enumerate(row):
        if _empty(cell):
            continue
        kind = cols[i] if i < len(cols) else None
        if kind is None:
            kind = classify_cell(cell)
        if kind and kind not in dests:
            dests.append(kind)
    return dests


def first_table(blocks: list[dict[str, Any]]) -> dict[str, Any] | None:
    for block in blocks:
        if block.get("type") == "table" and block.get("headers"):
            return block
    return None


def _empty(text: str) -> bool:
    return str(text or "").strip().lower() in _EMPTY


def _block_text(block: dict[str, Any]) -> str:
    if block.get("type") == "list":
        return "\n".join(str(item) for item in block.get("items") or [])
    if block.get("type") == "table":
        bits = list(block.get("headers") or [])
        for row in block.get("rows") or []:
            bits.extend(str(cell) for cell in row)
        return "\n".join(bits)
    return str(block.get("text") or "")
