#!/usr/bin/env python
"""只读比较两个 patent-search 结果对象；输出命中差异，不推断法律状态。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path


SCHEMA = "patent-map.search/1"
CONDITIONS = ("source", "source_id", "scope", "query_mode", "query_version", "family_scheme")
FIELDS = ("application_number", "publication_date", "link", "family_id", "version", "evidence_scope")
SCOPES = {"bibliographic", "abstract_only", "partial", "full_text", "unknown"}


def _text(value) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("著录、版本和来源字段须为字符串或 null")
    return value.strip()


def _pub(row: dict) -> str:
    return re.sub(r"\s+", "", _text(row.get("pub_number"))).upper()


def _records(hits: list):
    for i, hit in enumerate(hits):
        if not isinstance(hit, dict):
            raise ValueError(f"hits[{i}] 须为对象")
        records = hit.get("publication_records", [])
        if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
            raise ValueError(f"hits[{i}].publication_records 须为对象数组")
        # 国内结果按申请号合并，首条通常同时出现在外层和子表。
        primary = _pub(hit)
        if not records or (primary and all(_pub(r) != primary for r in records)):
            yield f"hits[{i}]", hit
        for j, rec in enumerate(records):
            # 仅同一公开号可复用外层的证据、版本、日期、链接与同族标识。
            base = {"application_number": hit.get("application_number")}
            if primary and _pub(rec) == primary:
                base = hit
                if any(_text(hit.get(k)) and k in rec and _text(rec[k]) != _text(hit[k]) for k in FIELDS):
                    yield f"hits[{i}]", hit  # 让内外层冲突走同号隔离
            yield f"hits[{i}].publication_records[{j}]", {**base, **rec}


def _snapshot(data: dict) -> tuple[dict, dict, list, set]:
    if not isinstance(data, dict) or data.get("snapshot_schema", SCHEMA) != SCHEMA:
        raise ValueError(f"只接受检索结果对象或 {SCHEMA}")
    if not isinstance(data.get("hits"), list) or not isinstance(data.get("query"), dict) or not data["query"]:
        raise ValueError("须提供非空 query 对象和 hits 数组（零命中传 []）")
    meta = {k: _text(data.get(k)) for k in CONDITIONS}
    if not all(meta[k] for k in ("source", "scope", "query_mode")):
        raise ValueError("缺少 source、scope 或 query_mode")
    try:
        time = datetime.strptime(_text(data.get("queried_at")), "%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise ValueError("queried_at 须为 YYYY-MM-DD HH:MM:SS") from exc
    complete = data.get("complete")
    if complete is not None and not isinstance(complete, bool):
        raise ValueError("complete 须为布尔值或 null")
    query = data["query"]
    issues = []
    if not meta["query_version"]:
        issues.append({"reason": "检索版本未知"})
    # GP 的 complete 仅表示已到末页，不代表这一页包含前面的命中。
    count_mismatch = any(k in data and data[k] != len(data["hits"]) for k in ("returned", "matched_count"))
    if count_mismatch or complete is not True or data.get("page", 1) != 1 or query.get("page", 1) != 1:
        issues.append({"reason": "未确认完整覆盖", "note": data.get("completeness_note")})
    meta.update(queried_at=time.isoformat(sep=" "), complete=complete, query=query)
    rows = {}
    conflicts = set()
    for path, rec in _records(data["hits"]):
        pub = _pub(rec)
        if not re.fullmatch(r"[A-Z]{2}[0-9]+[A-Z][0-9]?", pub):
            issues.append({"path": path, "pub_number": pub, "reason": "缺少可识别的完整公开号，未比较"})
            continue
        row = {k: _text(rec.get(k)) for k in FIELDS}
        row["pub_number"] = pub
        if row["family_id"].lower() in {"unknown", "n/a", "none", "null", "-", "未知", "待核"}:
            row["family_id"] = ""
        row["evidence_scope"] = row["evidence_scope"] or "unknown"
        if row["evidence_scope"] not in SCOPES:
            raise ValueError(f"{path}.evidence_scope 不在约定范围")
        if pub in rows and rows[pub] != row:
            conflicts.add(pub)
            issues.append({"path": path, "pub_number": pub, "reason": "同号记录冲突，两侧均不比较"})
        else:
            rows[pub] = row
    for pub, row in sorted(rows.items()):
        missing = [k for k in ("link", "version", "family_id") if not row[k]]
        if row["family_id"] and not meta["family_scheme"]:
            missing.append("family_scheme")
        if row["evidence_scope"] == "unknown":
            missing.append("evidence_scope")
        try:
            date.fromisoformat(row["publication_date"])
        except ValueError:
            missing.append("publication_date")
        if missing:
            issues.append({"pub_number": pub, "missing_or_invalid": missing})
    return meta, rows, issues, conflicts


def _families(rows: dict) -> dict:
    groups = defaultdict(set)
    for pub, row in rows.items():
        if row["family_id"]:
            groups[row["family_id"]].add(pub)
    return groups


def compare_snapshots(before: dict, after: dict) -> dict:
    old, left, old_issues, old_conflicts = _snapshot(before)
    new, right, new_issues, new_conflicts = _snapshot(after)
    for pub in old_conflicts | new_conflicts:
        left.pop(pub, None)
        right.pop(pub, None)
    differences = [k for k in CONDITIONS if old[k] != new[k]]
    for key in sorted(old["query"].keys() | new["query"].keys()):
        if key not in old["query"] or key not in new["query"] or old["query"][key] != new["query"][key]:
            differences.append(f"query.{key}")
    warnings = []
    if differences:
        warnings.append("检索条件或版本不同，命中差异不可直接归因于时间")
    if new["queried_at"] <= old["queried_at"]:
        warnings.append("后次时间未晚于前次，按参数顺序比较")
    changed = []
    for pub in sorted(left.keys() & right.keys()):
        fields = [k for k in left[pub] if left[pub][k] != right[pub][k]]
        if fields:
            changed.append({"fields": fields, "before": left[pub], "after": right[pub]})
    family_changes = []
    if old["family_scheme"] and not {"source", "source_id", "family_scheme"}.intersection(differences):
        a, b = _families(left), _families(right)
        for fid in sorted(a.keys() | b.keys()):
            if a[fid] != b[fid]:
                family_changes.append({"family_id": fid, "before": sorted(a[fid]), "after": sorted(b[fid])})
    else:
        warnings.append("同族标识体系缺失或来源、体系不同，未跨快照合族")
    return {
        "schema": "patent-map.search-diff/1",
        "limit": "仅比较两份快照的命中与著录；非新增公开、撤回、失效或全文核验结论。",
        "before": old, "after": new, "condition_differences": differences,
        "uncertain": {"comparison": warnings, "before": old_issues, "after": new_issues},
        "only_after": [right[k] for k in sorted(right.keys() - left.keys())],
        "only_before": [left[k] for k in sorted(left.keys() - right.keys())],
        "changed": changed, "family_changes": family_changes,
    }


def _load(filename: str) -> dict:
    if filename.replace("\\", "/").startswith("//") or "://" in filename:
        raise ValueError("仅接受本地 JSON 文件")
    path = Path(filename)
    if not path.is_file():
        raise ValueError(f"不是本地文件：{path}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", help="前次检索 JSON")
    parser.add_argument("after", help="后次检索 JSON")
    args = parser.parse_args(argv)
    try:
        report = compare_snapshots(_load(args.before), _load(args.after))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
