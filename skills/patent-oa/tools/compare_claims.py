#!/usr/bin/env python
"""对照两份或三份权利要求，标出新增、删除、替换、关系变化和引用变化。

用法：
  python tools/compare_claims.py --base 首次提交.md --current 当前稿.md
  python tools/compare_claims.py --base 首次.md --current 当前.md --proposed 拟修改.md --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from stdio_utf8 import ensure_utf8_stdio

CLAIM_START = re.compile(r"(?m)^\s*(\d+)\s*[.、．]\s*")
_CLAIM_ITEM = r"\d+(?:\s*[-–—~～至到]\s*(?:权利要求\s*)?\d+)?"
REFERENCE = re.compile(
    rf"权利要求\s*(?:{_CLAIM_ITEM}(?:\s*(?:[、,，]|以及|或者?|和|及|与)\s*(?:权利要求\s*)?{_CLAIM_ITEM})*)"
)
_RANGE_ITEM = re.compile(r"(\d+)(?:\s*[-–—~～至到]\s*(?:权利要求\s*)?(\d+))?")
AND_RE = re.compile(r"且|同时|并且|以及")
OR_RE = re.compile(r"或者|或|之一")
ONLY_RE = re.compile(r"仅当|只有|仅在")
NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def split_claims(text: str) -> list[tuple[int, str]]:
    matches = list(CLAIM_START.finditer(text))
    claims: list[tuple[int, str]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        claims.append((int(match.group(1)), text[match.end() : end].strip()))
    return claims


def references(body: str) -> list[int]:
    result: list[int] = []
    for match in REFERENCE.finditer(body):
        span = match.group(0)
        for item in _RANGE_ITEM.finditer(span):
            start = int(item.group(1))
            finish = int(item.group(2) or start)
            lo, hi = min(start, finish), max(start, finish)
            if hi - lo <= 500:
                result.extend(range(lo, hi + 1))
            else:
                result.extend((lo, hi))
    return sorted(set(result))


def _load(path: Path) -> dict[int, str]:
    text = path.read_text(encoding="utf-8")
    return {number: body for number, body in split_claims(text)}


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _relation(text: str) -> str:
    compact = _compact(text)
    has_and = bool(AND_RE.search(compact) or ONLY_RE.search(compact))
    has_or = bool(OR_RE.search(compact))
    if has_and and has_or:
        return "mixed"
    if has_and:
        return "and"
    if has_or:
        return "or"
    return "plain"


def _kind(old: str, new: str) -> list[str]:
    kinds: list[str] = []
    if _compact(old) == _compact(new):
        return ["unchanged"]
    old_rel, new_rel = _relation(old), _relation(new)
    if old_rel != new_rel and {old_rel, new_rel} & {"and", "or", "mixed"}:
        kinds.append("relation_change")
    old_refs, new_refs = set(references(old)), set(references(new))
    if old_refs != new_refs:
        kinds.append("dependency_change")
    old_nums, new_nums = set(NUM_RE.findall(old)), set(NUM_RE.findall(new))
    if new_nums - old_nums:
        kinds.append("added_limitation")
    if old_nums - new_nums:
        kinds.append("generalization")
    if _compact(new) in _compact(old) and _compact(new) != _compact(old):
        kinds.append("deletion")
    elif _compact(old) in _compact(new) and _compact(new) != _compact(old):
        kinds.append("addition")
    if not kinds:
        kinds.append("replacement")
    return kinds


def compare_pair(base: dict[int, str], other: dict[int, str], label: str) -> list[dict]:
    rows: list[dict] = []
    numbers = sorted(set(base) | set(other))
    for number in numbers:
        if number not in other:
            rows.append(
                {
                    "pair": label,
                    "claim": number,
                    "change": ["deleted"],
                    "base": base[number],
                    "other": "",
                }
            )
            continue
        if number not in base:
            rows.append(
                {
                    "pair": label,
                    "claim": number,
                    "change": ["added"],
                    "base": "",
                    "other": other[number],
                }
            )
            continue
        kinds = _kind(base[number], other[number])
        if kinds == ["unchanged"]:
            continue
        rows.append(
            {
                "pair": label,
                "claim": number,
                "change": kinds,
                "base": base[number],
                "other": other[number],
                "base_relation": _relation(base[number]),
                "other_relation": _relation(other[number]),
            }
        )
    return rows


def compare_files(base: Path, current: Path | None, proposed: Path | None) -> dict:
    base_claims = _load(base)
    result = {"base": str(base), "pairs": [], "changes": []}
    if current:
        result["current"] = str(current)
        rows = compare_pair(base_claims, _load(current), "base_to_current")
        result["pairs"].append("base_to_current")
        result["changes"].extend(rows)
    if proposed:
        result["proposed"] = str(proposed)
        anchor = _load(current) if current else base_claims
        label = "current_to_proposed" if current else "base_to_proposed"
        rows = compare_pair(anchor, _load(proposed), label)
        result["pairs"].append(label)
        result["changes"].extend(rows)
        if current:
            filed_rows = compare_pair(base_claims, _load(proposed), "base_to_proposed")
            result["pairs"].append("base_to_proposed")
            result["changes"].extend(filed_rows)
    return result


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path, help="首次提交或对照底稿")
    parser.add_argument("--current", type=Path, help="当前稿")
    parser.add_argument("--proposed", type=Path, help="拟修改稿")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--out", type=Path, help="仅新建，不覆盖原件或历史对照")
    args = parser.parse_args()
    base = args.base.expanduser().resolve()
    current = args.current.expanduser().resolve() if args.current else None
    proposed = args.proposed.expanduser().resolve() if args.proposed else None
    if not base.is_file():
        print("CLAIM_DIFF: ok=0")
        print(f"底稿不存在：{base}", file=sys.stderr)
        return 1
    if current and not current.is_file():
        print("CLAIM_DIFF: ok=0")
        print(f"当前稿不存在：{current}", file=sys.stderr)
        return 1
    if proposed and not proposed.is_file():
        print("CLAIM_DIFF: ok=0")
        print(f"拟修改稿不存在：{proposed}", file=sys.stderr)
        return 1
    if not current and not proposed:
        print("CLAIM_DIFF: ok=0")
        print("须提供 --current 或 --proposed", file=sys.stderr)
        return 1
    payload = compare_files(base, current, proposed)
    relation_n = sum(1 for row in payload["changes"] if "relation_change" in row["change"])
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        try:
            with args.out.expanduser().open("x", encoding="utf-8") as stream:
                stream.write(text + "\n")
        except OSError as exc:
            print("CLAIM_DIFF: ok=0")
            print(f"无法新建对照文件：{exc}", file=sys.stderr)
            return 1
    print(f"CLAIM_DIFF: ok=1 changes={len(payload['changes'])} relation={relation_n}")
    if args.json or not args.out:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
