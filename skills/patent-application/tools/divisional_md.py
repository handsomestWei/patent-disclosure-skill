# -*- coding: utf-8 -*-
"""解析分案核对稿 Markdown，抽出案件范围表、原始披露表、补件与共用术语。"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_LIST = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
_SEP = re.compile(r"^\s*\|?\s*:?-{2,}.*\|")
_COMBO_SPLIT = re.compile(r"[、；;·]|,(?!\d)")
_EMPTY = {"", "—", "–", "-", "无", "/", "n/a", "na", "none", "（空）", "(空)"}
_FILE_NAMES = ("分案核对稿.md",)
_CLS_DEFAULT = ("cm", "c1", "c2", "c3")


def load_view_contract() -> dict[str, Any]:
    from emit_divisional_html import view_contract

    return view_contract()


def find_check_md(directory: Path) -> Path | None:
    for name in _FILE_NAMES:
        path = directory / name
        if path.is_file():
            return path
    matches = sorted(directory.glob("*核对稿*.md"))
    return matches[0] if matches else None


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
            blocks.append({"type": "h", "level": len(heading.group(1)), "text": heading.group(2).strip()})
            i += 1
            continue
        if line.strip().startswith("|") and i + 1 < n and _SEP.match(lines[i + 1]):
            table_lines = [line]
            i += 1
            while i < n and lines[i].strip().startswith("|"):
                table_lines.append(lines[i])
                i += 1
            blocks.append(parse_table(table_lines))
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
    return blocks


def _hit_any(text: str, needles: list[str]) -> bool:
    return any(n and n in text for n in needles)


def _col(headers: list[str], keys: list[str]) -> int | None:
    scored: list[tuple[int, int]] = []
    for i, header in enumerate(headers):
        score = sum(1 for key in keys if key and key in header)
        if score:
            scored.append((score, i))
    if not scored:
        return None
    scored.sort(reverse=True)
    return scored[0][1]


def _cell(row: list[str], index: int | None) -> str:
    if index is None or index < 0 or index >= len(row):
        return ""
    return (row[index] or "").strip()


def _blank(text: str) -> bool:
    return text.strip() in _EMPTY


def split_combo(text: str) -> list[str]:
    raw = (text or "").strip()
    if _blank(raw):
        return []
    parts = [p.strip() for p in _COMBO_SPLIT.split(raw) if p.strip() and not _blank(p.strip())]
    return parts or [raw]


def _section_after(blocks: list[dict[str, Any]], names: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    grab = False
    start_level = 2
    for block in blocks:
        if block.get("type") == "h":
            title = str(block.get("text") or "")
            if _hit_any(title, names):
                grab = True
                start_level = int(block.get("level") or 2)
                continue
            if grab and int(block.get("level") or 2) <= start_level:
                break
        if grab:
            out.append(block)
    return out


def _first_table(blocks: list[dict[str, Any]]) -> dict[str, Any] | None:
    for block in blocks:
        if block.get("type") == "table" and block.get("headers"):
            return block
    for block in blocks:
        if block.get("type") == "table":
            return block
    return None


def _lists(blocks: list[dict[str, Any]]) -> list[str]:
    items: list[str] = []
    for block in blocks:
        if block.get("type") == "list":
            items.extend(block.get("items") or [])
        elif block.get("type") == "p" and block.get("text"):
            items.append(str(block["text"]))
    return items


def _map_support(raw: str, contract: dict[str, Any]) -> str:
    text = (raw or "").strip()
    aliases = contract.get("support_aliases") or {}
    if text in aliases:
        return str(aliases[text])
    for alias, key in aliases.items():
        if alias and alias in text:
            return str(key)
    keys = contract.get("support") or {}
    for key, zh in keys.items():
        if zh and (text == zh or zh in text):
            return str(key)
    return "pending" if text else "pending"


def _case_id(name: str, index: int) -> str:
    text = name.strip()
    if "母案" in text or text in {"母", "M", "m"}:
        return "M"
    m = re.search(r"分案\s*([一二三四五六七八九十\d]+)", text)
    if m:
        raw = m.group(1)
        digits = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5", "六": "6", "七": "7", "八": "8", "九": "9", "十": "10"}
        num = digits.get(raw, raw)
        return "D" + num
    return "C" + str(index + 1)


def _is_mother(name: str, cid: str) -> bool:
    return cid == "M" or "母案" in name


def _meta_from_text(text: str) -> dict[str, str]:
    meta = {"app_no": "", "filing_date": "", "stage": ""}
    no = re.search(r"(申请号|原申请号)\s*[:：]?\s*([A-Za-z]{0,2}\d[\d.xX]+)", text)
    if no:
        meta["app_no"] = no.group(2)
    day = re.search(r"(申请日)\s*[:：]?\s*(\d{4}[-./年]\d{1,2}[-./月]\d{1,2}日?)", text)
    if day:
        meta["filing_date"] = day.group(2).replace("年", "-").replace("月", "-").replace("日", "").replace(".", "-").replace("/", "-")
    if "已提交" in text:
        meta["stage"] = "filed"
    elif "提交前" in text or "规划" in text:
        meta["stage"] = "planning"
    return meta


def parse_check(text: str, contract: dict[str, Any] | None = None) -> dict[str, Any]:
    contract = contract or load_view_contract()
    blocks = parse_blocks(text)
    title = ""
    for block in blocks:
        if block.get("type") == "h":
            title = str(block.get("text") or "")
            break
    headings = contract.get("headings") or {}
    scope_cols = contract.get("scope_cols") or {}
    disc_cols = contract.get("disc_cols") or {}
    scope_blocks = _section_after(blocks, headings.get("scope") or ["案件范围"])
    disc_blocks = _section_after(blocks, headings.get("disc") or ["原始披露"])
    gap_blocks = _section_after(blocks, headings.get("gaps") or ["补件"])
    shared_blocks = _section_after(blocks, headings.get("shared") or ["共用术语"])
    scope_table = _first_table(scope_blocks) or _first_table(
        [b for b in blocks if b.get("type") == "table"]
    )
    disc_table = _first_table(disc_blocks)
    if disc_table is scope_table:
        disc_table = None
        tables = [b for b in blocks if b.get("type") == "table"]
        if len(tables) > 1:
            disc_table = tables[1]

    cases: list[dict[str, Any]] = []
    if scope_table:
        headers = scope_table.get("headers") or []
        i_case = _col(headers, scope_cols.get("case") or ["案件"])
        i_prob = _col(headers, scope_cols.get("problem") or ["技术问题"])
        i_combo = _col(headers, scope_cols.get("combo") or ["独权"])
        i_io = _col(headers, scope_cols.get("io") or ["输入"])
        i_figs = _col(headers, scope_cols.get("figs") or ["实施例"])
        i_effect = _col(headers, scope_cols.get("effect") or ["效果"])
        for idx, row in enumerate(scope_table.get("rows") or []):
            name = _cell(row, i_case) or f"案件{idx + 1}"
            combo = split_combo(_cell(row, i_combo))
            cid = _case_id(name, idx)
            cases.append(
                {
                    "id": cid,
                    "name": name,
                    "problem": _cell(row, i_prob),
                    "combo": combo,
                    "io": _cell(row, i_io),
                    "figs": _cell(row, i_figs),
                    "effect": _cell(row, i_effect),
                    "cls": (contract.get("cls") or list(_CLS_DEFAULT))[idx % 4],
                    "mother": _is_mother(name, cid),
                }
            )

    by_name = {c["name"]: c["id"] for c in cases}
    by_id = {c["id"]: c for c in cases}

    disc: list[dict[str, Any]] = []
    if disc_table:
        headers = disc_table.get("headers") or []
        i_case = _col(headers, disc_cols.get("case") or ["案件"])
        i_loc = _col(headers, disc_cols.get("loc") or ["位置"])
        i_feat = _col(headers, disc_cols.get("feat") or ["特征"])
        i_src = _col(headers, disc_cols.get("src") or ["原始"])
        i_sup = _col(headers, disc_cols.get("support") or ["记载", "待核", "缺失", "支持"])
        i_why = _col(headers, disc_cols.get("why") or ["推导"])
        if i_sup == i_feat:
            i_sup = None
        for row in disc_table.get("rows") or []:
            feat = _cell(row, i_feat)
            if _blank(feat):
                continue
            case_name = _cell(row, i_case)
            cid = _resolve_case(case_name, _cell(row, i_loc), feat, cases, by_name)
            sup_raw = _cell(row, i_sup) if i_sup is not None else ""
            if not sup_raw:
                aliases = contract.get("support_aliases") or {}
                zh_vals = list((contract.get("support") or {}).values())
                for cell in row:
                    if cell in aliases or cell in zh_vals:
                        sup_raw = cell
                        break
            disc.append(
                {
                    "case": cid or "",
                    "loc": _cell(row, i_loc),
                    "feat": feat,
                    "src": _cell(row, i_src),
                    "support": _map_support(sup_raw, contract),
                    "why": _cell(row, i_why),
                }
            )

    owners: dict[str, list[str]] = {}
    for case in cases:
        for feat in case["combo"]:
            owners.setdefault(feat, []).append(case["id"])
    feats: list[dict[str, Any]] = []
    seen = set()
    for case in cases:
        for feat in case["combo"]:
            if feat in seen:
                continue
            seen.add(feat)
            own = owners.get(feat) or []
            support = _feat_support(feat, own, disc)
            feats.append(
                {
                    "name": feat,
                    "owner": own,
                    "support": support,
                    "overlap": len(own) > 1,
                }
            )
    for row in disc:
        name = row["feat"]
        if name in seen:
            continue
        seen.add(name)
        own = [row["case"]] if row["case"] else []
        feats.append(
            {
                "name": name,
                "owner": own,
                "support": row["support"],
                "overlap": False,
            }
        )

    overlap_ids = {cid for f in feats if f["overlap"] for cid in f["owner"]}
    for case in cases:
        n = {"recorded": 0, "implicit": 0, "pending": 0, "missing": 0, "total": 0}
        for row in disc:
            if row["case"] == case["id"]:
                n[row["support"]] = n.get(row["support"], 0) + 1
                n["total"] += 1
        case["support"] = n
        empty = not case["combo"] or "待确认" in case["problem"]
        if n["missing"]:
            case["verdict"] = "stop"
        elif case["id"] in overlap_ids:
            case["verdict"] = "hold"
        elif empty:
            case["verdict"] = "wait"
        elif case["mother"]:
            case["verdict"] = "keep"
        else:
            case["verdict"] = "write"
        case["overlap"] = case["id"] in overlap_ids

    gaps = []
    gap_zh = contract.get("gap_level") or {}
    for item in _lists(gap_blocks):
        level = "note"
        gap_title = item
        gap_text = ""
        for key, zh in gap_zh.items():
            if item.startswith(str(zh)):
                level = str(key)
                gap_title = item[len(str(zh)) :].lstrip(" ：:·-")
                break
        if "：" in gap_title:
            gap_title, gap_text = gap_title.split("：", 1)
        elif "。" in gap_title:
            gap_title, gap_text = gap_title.split("。", 1)
            gap_text = gap_text.strip()
        gaps.append({"level": level, "title": gap_title.strip() or item, "text": gap_text.strip()})

    shared = [x for x in _lists(shared_blocks) if not _blank(x)]
    pool = []
    for case in cases:
        pool.extend(case["combo"][:1] or [case["name"]])
    # unique preserve order
    seen_pool = []
    for item in pool:
        if item not in seen_pool:
            seen_pool.append(item)

    return {
        "title": title,
        "meta": _meta_from_text(text),
        "cases": cases,
        "disc": disc,
        "feats": feats,
        "gaps": gaps,
        "shared": shared,
        "pool": seen_pool,
        "has_disc": bool(disc),
    }


def _resolve_case(
    case_name: str,
    loc: str,
    feat: str,
    cases: list[dict[str, Any]],
    by_name: dict[str, str],
) -> str:
    if case_name in by_name:
        return by_name[case_name]
    blob = " ".join(part for part in (case_name, loc) if part)
    ranked = sorted(cases, key=lambda c: len(str(c.get("name") or "")), reverse=True)
    for case in ranked:
        name = str(case.get("name") or "")
        if name and name in blob:
            return str(case["id"])
    return _match_case_by_feat(feat, cases)


def _match_case_by_feat(feat: str, cases: list[dict[str, Any]]) -> str:
    for case in cases:
        for combo in case["combo"]:
            if combo and (combo in feat or feat in combo):
                return str(case["id"])
    return ""


def _feat_support(feat: str, owners: list[str], disc: list[dict[str, Any]]) -> str:
    rank = {"missing": 3, "pending": 2, "implicit": 1, "recorded": 0}
    best = "recorded"
    found = False
    for row in disc:
        if row["case"] not in owners and owners:
            continue
        if feat in row["feat"] or row["feat"] in feat:
            found = True
            if rank.get(row["support"], 0) > rank.get(best, 0):
                best = row["support"]
    return best if found else "recorded"


def parse_path(path: Path, contract: dict[str, Any] | None = None) -> dict[str, Any]:
    return parse_check(path.read_text(encoding="utf-8"), contract)
