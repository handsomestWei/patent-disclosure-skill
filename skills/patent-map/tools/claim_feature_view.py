#!/usr/bin/env python
"""按已核 claim_features.json 给地图做权要特征视角。缺失者不混入相似度。"""
from __future__ import annotations

import json
import re
from pathlib import Path


def _norm_pub(pub: str) -> str:
    return re.sub(r"\s+", "", pub or "").upper()


def _feature_text(data: dict) -> str:
    rows = []
    for item in data.get("features") or []:
        if not isinstance(item, dict):
            continue
        claim_no = item.get("claim_no")
        if claim_no not in (1, "1", None):
            continue
        text = str(item.get("plain") or item.get("text") or "").strip()
        if text:
            rows.append(text)
    if not rows:
        for item in data.get("features") or []:
            if isinstance(item, dict):
                text = str(item.get("plain") or item.get("text") or "").strip()
                if text:
                    rows.append(text)
    return "。".join(rows)[:1200]


def find_claim_features(vault: Path, rec: dict) -> Path | None:
    note_rel = str(rec.get("note_path") or "")
    pub = _norm_pub(str(rec.get("pub") or ""))
    candidates: list[Path] = []
    if note_rel:
        note = vault / note_rel
        candidates.extend(
            [
                note.parent / "claim_features.json",
                note.parent / f"{pub}_claim_features.json",
            ]
        )
    root = vault / "Research" / "Patents"
    if root.is_dir() and pub:
        for path in root.rglob("claim_features.json"):
            candidates.append(path)
    seen: set[Path] = set()
    for path in candidates:
        resolved = path.resolve() if path.exists() else path
        if resolved in seen or not path.is_file():
            continue
        seen.add(resolved)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        file_pub = _norm_pub(str(data.get("pub_number") or ""))
        if file_pub and pub and file_pub != pub and pub not in _norm_pub(str(path)):
            continue
        if data.get("features"):
            return path
    return None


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
    missing = 0
    present = 0
    if not vault:
        for rec in patents:
            rec["claim_features_status"] = "missing"
            rec["claim_feature_text"] = ""
            rec["claim_feature_cluster"] = ""
            missing += 1
        return {"present": 0, "missing": missing, "clusters": []}
    for rec in patents:
        path = find_claim_features(vault, rec)
        if not path:
            rec["claim_features_status"] = "missing"
            rec["claim_feature_text"] = ""
            rec["claim_feature_cluster"] = ""
            missing += 1
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            rec["claim_features_status"] = "missing"
            rec["claim_feature_text"] = ""
            rec["claim_feature_cluster"] = ""
            missing += 1
            continue
        rec["claim_features_status"] = "present"
        rec["claim_features_path"] = str(path.relative_to(vault)).replace("\\", "/") if vault in path.parents or path.is_relative_to(vault) else path.name
        rec["claim_feature_text"] = _feature_text(data if isinstance(data, dict) else {})
        rec["claim_feature_version"] = str((data or {}).get("version") or "")
        present += 1
    clusters = cluster_claim_features(patents)
    return {"present": present, "missing": missing, "clusters": clusters}


def cluster_claim_features(patents: list[dict], threshold: float = 0.28) -> list[dict]:
    featured = [rec for rec in patents if rec.get("claim_features_status") == "present" and rec.get("claim_feature_text")]
    grams = {rec["pub"]: _bigrams(str(rec.get("claim_feature_text") or "")) for rec in featured}
    parent = {rec["pub"]: rec["pub"] for rec in featured}

    def find(pub: str) -> str:
        while parent[pub] != pub:
            parent[pub] = parent[parent[pub]]
            pub = parent[pub]
        return pub

    pubs = [rec["pub"] for rec in featured]
    for i, left in enumerate(pubs):
        for right in pubs[i + 1 :]:
            if _jaccard(grams[left], grams[right]) >= threshold:
                a, b = find(left), find(right)
                if a != b:
                    parent[b] = a
    groups: dict[str, list[str]] = {}
    for pub in pubs:
        groups.setdefault(find(pub), []).append(pub)
    clusters = []
    for index, members in enumerate(sorted(groups.values(), key=lambda rows: (-len(rows), rows[0])), start=1):
        cid = f"cf-{index}"
        for rec in featured:
            if rec["pub"] in members:
                rec["claim_feature_cluster"] = cid
        clusters.append({"id": cid, "pubs": members, "size": len(members)})
    for rec in patents:
        rec.setdefault("claim_feature_cluster", "")
    return clusters
