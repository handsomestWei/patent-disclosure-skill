#!/usr/bin/env python
"""按已核 claim_features.json 给地图做权要特征视角。缺失者不混入相似度。"""
from __future__ import annotations

import json
import re
from pathlib import Path


_PUB = re.compile(r"[A-Z]{2}D?[0-9]{6,13}([A-Z][0-9]?)")
_UNKNOWN = {"unspecified", "unknown", "none", "null", "na", "未指定", "未知", "不明", "待定", "待核"}


def _norm_pub(pub: object) -> str:
    return re.sub(r"\s+", "", pub).upper() if isinstance(pub, str) else ""


def _identity(data: dict, pub_field: str) -> tuple[str, str] | None:
    pub = _norm_pub(data.get(pub_field))
    match = _PUB.fullmatch(pub)
    version = data.get("version")
    if not match or not isinstance(version, str):
        return None
    version = version.strip()
    if not re.fullmatch(r"\w[\w.-]*", version) or version.lower() in _UNKNOWN:
        return None
    if re.fullmatch(r"[ABCUYS]\d?", version, re.I):
        version = version.upper()
        if version != match[1]:
            return None
    if any(_norm_pub(data[k]) != pub for k in ("pub", "pub_number") if k in data):
        return None
    if "kind_code" in data and _norm_pub(data["kind_code"]) != match[1]:
        return None
    if data.get("evidence_version", version) != version:
        return None
    return pub, version


def _verified(data: dict, *, required: bool = True) -> bool:
    # passed 只说明结构检查通过；任何相反、未知或类型错误的声明都不能被覆盖。
    return (
        (not required or "verification" in data or "verified" in data)
        and data.get("verification", "verified") == "verified"
        and data.get("verified", True) is True
        and data.get("passed", True) is True
        and not data.get("issues")
        and data.get("evidence_scope") != "abstract_only"
        and data.get("claim_features_verification", "verified") == "verified"
    )


def _checks_agree(data: dict, features: list) -> bool:
    """可选的逐行报告只能否决，不能替代清单的核验状态。"""
    if "checks" not in data:
        return True
    checks = data["checks"]
    return isinstance(checks, list) and len(checks) == len(features) and all(
        isinstance(check, dict) and isinstance(row, dict)
        and check.get("feature_id") == row.get("feature_id")
        and check.get("claim_no") == row.get("claim_no")
        and check.get("claim_text") == "verified"
        and check.get("desc_paras") == ("present" if row.get("desc_paras") else "not_cited")
        for check, row in zip(checks, features)
    )


def _feature_text(data: dict, key: tuple[str, str]) -> str:
    features = data.get("features")
    if not _verified(data) or not isinstance(features, list) or not _checks_agree(data, features):
        return ""
    primary, rows = [], []
    pub, version = key
    for item in features:
        if not isinstance(item, dict) or not _verified(item, required=False):
            return ""
        if _identity({"pub_number": pub, "version": version, **item}, "pub_number") != key:
            return ""
        claim = str(item.get("claim_no", ""))
        text = item.get("text")
        if not re.fullmatch(r"[1-9]\d*", claim) or not isinstance(text, str):
            return ""
        text = text.replace("\u200b", "").strip()
        if not text:
            return ""
        if "qualified_id" in item:
            parts = str(item["qualified_id"]).split(":")
            if (len(parts) not in (5, 6) or not all(parts)
                    or parts[2:5] != [version, f"C{claim}", item.get("feature_id")]
                    or (_PUB.fullmatch(_norm_pub(parts[0])) and _norm_pub(parts[0]) != pub)
                    or (len(parts) == 6 and not re.fullmatch(r"P\d{4}", parts[5]))):
                return ""
        # reader 核的是原文短语，不是 plain 释义。
        rows.append(text)
        if claim == "1":
            primary.append(text)
    return "。".join(primary or rows)[:1200]


def _feature_index(vault: Path, patents: list[dict]) -> dict:
    """每次扫描只读取一次候选，路径仅用于发现；同号同版的冲突副本不择一猜测。"""
    root = vault / "Research" / "Patents"
    candidates = set(root.rglob("claim_features.json"))
    for rec in patents:
        if rec.get("note_path") and (key := _identity(rec, "pub")):
            parent = (vault / rec["note_path"]).parent
            candidates.update((parent / "claim_features.json", parent / f"{key[0]}_claim_features.json"))
    index = {}
    for path in sorted(candidates):
        try:
            if not path.is_file() or not path.resolve().is_relative_to(vault.resolve()):
                continue
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or not (key := _identity(data, "pub_number")):
            continue
        text = _feature_text(data, key)
        # reader 校验失败时保留原文件，旁路失败报告必须能撤销旧的 verified。
        report_path = path.with_name(path.name + ".lint.json")
        if text and report_path.is_file():
            try:
                report = json.loads(report_path.read_text(encoding="utf-8-sig"))
                if (not isinstance(report, dict) or _identity(report, "pub_number") != key
                        or not _verified(report) or not _checks_agree(report, data["features"])):
                    text = ""
            except (OSError, ValueError):
                text = ""
        if not text or (key in index and index[key][1] != text):
            index[key] = (None, "")
        else:
            index.setdefault(key, (path, text))
    return index


def find_claim_features(vault: Path, rec: dict) -> Path | None:
    if not _verified(rec, required=False) or not (key := _identity(rec, "pub")):
        return None
    return _feature_index(vault, [rec]).get(key, (None, ""))[0]


def _bigrams(text: str) -> set[str]:
    compact = re.sub(r"\s+", "", text)
    if len(compact) < 2:
        return {compact} if compact else set()
    return {compact[i : i + 2] for i in range(len(compact) - 1)}


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def attach_claim_features(patents: list[dict], vault: Path | None) -> dict:
    index = _feature_index(vault, patents) if vault else {}
    present = 0
    for rec in patents:
        rec.update(claim_features_status="missing", claim_feature_text="", claim_feature_cluster="")
        rec.pop("claim_features_path", None)
        rec.pop("claim_feature_version", None)
        key = _identity(rec, "pub")
        path, text = index.get(key, (None, ""))
        if not path or not _verified(rec, required=False):
            continue
        rec["claim_features_status"] = "present"
        rec["claim_features_path"] = path.relative_to(vault).as_posix()
        rec["claim_feature_text"] = text
        rec["claim_feature_version"] = key[1]
        present += 1
    clusters = cluster_claim_features(patents)
    return {"present": present, "missing": len(patents) - present, "clusters": clusters}


def cluster_claim_features(patents: list[dict], threshold: float = 0.28) -> list[dict]:
    featured = []
    for rec in patents:
        rec["claim_feature_cluster"] = ""
        key = _identity(rec, "pub")
        if (key and rec.get("claim_features_status") == "present" and rec.get("claim_feature_text")
                and key[1] == rec.get("claim_feature_version") and _verified(rec, required=False)):
            featured.append(rec)
    grams = [_bigrams(rec["claim_feature_text"]) for rec in featured]
    parent = list(range(len(featured)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, left in enumerate(grams):
        for j in range(i + 1, len(grams)):
            if _jaccard(left, grams[j]) >= threshold:
                a, b = find(i), find(j)
                if a != b:
                    parent[b] = a
    groups: dict[int, list[dict]] = {}
    for i, rec in enumerate(featured):
        groups.setdefault(find(i), []).append(rec)
    clusters = []
    ordered = sorted(groups.values(), key=lambda rows: (-len(rows), rows[0]["pub"], rows[0]["version"]))
    for index, members in enumerate(ordered, start=1):
        cid = f"cf-{index}"
        for rec in members:
            rec["claim_feature_cluster"] = cid
        refs = [{"pub": r["pub"], "version": r["claim_feature_version"]} for r in members]
        clusters.append({"id": cid, "pubs": [r["pub"] for r in members], "members": refs, "size": len(members)})
    return clusters
