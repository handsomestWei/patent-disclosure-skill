"""独权特征清单：加载、校验、渲染第四节/第六节表。不写入 Canvas。"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .claim_evidence import ClaimEvidence

FEATURE_ID_RE = re.compile(r"^F\d+$")
PARA_RE = re.compile(r"(?:说明书\s*)?(?:\[(\d{1,4})\]|(\d{1,4}))")


def _as_int(value: Any) -> int | None:
    if isinstance(value, (bool, float)):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _paras(raw: Any, fid: str, issues: list[str]) -> list[str]:
    out: list[str] = []
    if raw is None:
        return out
    if not isinstance(raw, list):
        issues.append(f"bad_desc_paras:{fid}")
        return out
    for item in raw:
        match = PARA_RE.fullmatch(str(item).strip())
        number = int(match[1] or match[2]) if match else 0
        if not number:
            issues.append(f"bad_desc_para:{fid}:{item}")
        else:
            out.append(f"{number:04d}")
    return list(dict.fromkeys(out))


def _str_list(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    return [str(x).strip() for x in raw if str(x).strip()]


def normalize_claim_features(raw: Any, *, issues: list[str] | None = None) -> dict:
    if issues is None:
        issues = []
    if isinstance(raw, list):
        raw = {"features": raw}
    if not isinstance(raw, dict):
        return {"pub_number": "", "source": "", "features": []}
    features_in = raw.get("features") or raw.get("items") or []
    if not isinstance(features_in, list):
        features_in = []
    features: list[dict] = []
    for i, item in enumerate(features_in, start=1):
        if not isinstance(item, dict):
            issues.append(f"bad_feature:{i}")
            continue
        fid = str(item.get("feature_id") or item.get("id") or f"F{i}").strip()
        claim_no = _as_int(item.get("claim_no") or item.get("claim") or item.get("number"))
        phrase = item.get("text") or item.get("phrase")
        text = " ".join(phrase.split()) if isinstance(phrase, str) else ""
        row = {
            "feature_id": fid,
            "claim_no": claim_no,
            "text": text,
            "plain": re.sub(r"\s+", " ", str(item.get("plain") or "").strip()),
            "desc_paras": _paras(item.get("desc_paras", item.get("paragraphs")), fid, issues),
            "part_ids": _str_list(item.get("part_ids")),
            "figures": _str_list(item.get("figures")),
        }
        for key in ("source_role", "support", "verification", "locator", "excerpt", "allowed_use"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                row[key] = value.strip()
        features.append(row)
    pub = str(raw.get("pub_number") or "").strip()
    case = str(raw.get("case_id") or pub).strip()
    version = str(raw.get("version") or "unspecified").strip() or "unspecified"
    doc = str(raw.get("doc_id") or ("publication" if pub else "claims")).strip()
    for row in features:
        claim = row.get("claim_no")
        fid = row["feature_id"]
        bits = [case or "case", doc or "claims", version]
        if claim:
            bits.append(f"C{claim}")
        bits.append(fid if str(fid).upper().startswith("F") else f"F{fid}")
        row["qualified_id"] = ":".join(bits)
    out = {
        "pub_number": pub,
        **{k: raw[k] for k in ("version", "kind_code", "case_id", "doc_id") if k in raw},
        "source": str(raw.get("source") or "").strip(),
        "features": features,
    }
    return out


def validate_claim_features(
    raw: Any,
    *,
    claims: list | dict | None = None,
    description_paragraphs: dict | None = None,
    manifest: dict | None = None,
    raw_sections: list | None = None,
) -> dict:
    """claims 可传整个 synthesis_bundle、权项行或权号→正文；passed 不代表已核。"""
    issues: list[str] = []
    data = normalize_claim_features(raw, issues=issues)
    evidence = ClaimEvidence(
        data, manifest=manifest, claims=claims, raw_sections=raw_sections,
        description_paragraphs=description_paragraphs,
    )
    # 文献或来源有冲突时，不允许从其中任一份材料标出「已核」。
    source_conflict = bool(evidence.issues)
    checks: list[dict] = []
    seen: set[str] = set()
    if not data["features"]:
        issues.append("empty_features")
    for feat in data["features"]:
        fid = feat["feature_id"]
        if not FEATURE_ID_RE.fullmatch(fid):
            issues.append(f"bad_feature_id:{fid}")
        if fid in seen:
            issues.append(f"duplicate_feature_id:{fid}")
        seen.add(fid)
        if feat["claim_no"] is None:
            issues.append(f"missing_claim_no:{fid}")
        elif feat["claim_no"] <= 0:
            issues.append(f"bad_claim_no:{fid}")
        if not feat["text"].replace("\u200b", "").strip():
            issues.append(f"missing_text:{fid}")
        if source_conflict:
            checks.append({
                "feature_id": fid, "claim_no": feat["claim_no"],
                "claim_text": "unverified", "desc_paras": "unverified",
            })
        else:
            checks.append(evidence.check(feat))
    issues.extend(evidence.issues)
    verified = all(
        c["claim_text"] == "verified" and c["desc_paras"] in ("present", "not_cited")
        for c in checks
    )
    return {
        "passed": not issues,
        "verification": "failed" if issues else "verified" if verified else "unverified",
        "checks": checks,
        "issues": issues,
        "warnings": evidence.warnings,
        "count": len(data["features"]),
        "data": data,
    }


def validate_claim_features_file(
    path: Path,
    *,
    workdir: Path | None = None,
    manifest: dict | None = None,
    bundle_path: Path | None = None,
) -> dict:
    """CLI、笔记 lint 和入库共用；只取同一 RUN 的完整权项，不读权要树预览。"""
    root = workdir or path.parent

    def read_object(src: Path) -> dict:
        if not src.is_file():
            return {}
        obj = json.loads(src.read_text(encoding="utf-8-sig"))
        if not isinstance(obj, dict):
            raise ValueError(f"{src.name} 应为 JSON 对象")
        return obj

    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    source = read_object(root / "source_manifest.json")
    if manifest and source:
        for key in ("pub_number", "version", "kind_code", "evidence_scope"):
            target = re.sub(r"\s+", "", str(manifest.get(key) or "")).upper()
            actual = re.sub(r"\s+", "", str(source.get(key) or "")).upper()
            if target and target != actual:
                raise ValueError(f"source_manifest_mismatch:{key}:{target}!={actual}")
    bundle = read_object(bundle_path or root / "synthesis_bundle.json")
    desc = read_object(root / "description_paragraphs.json")
    sections = []
    raw_path = root / "raw_sections.jsonl"
    if raw_path.is_file():
        with raw_path.open(encoding="utf-8-sig") as stream:
            for line in stream:
                if line.strip():
                    row = json.loads(line)
                    if isinstance(row, dict) and row.get("kind") == "claim":
                        sections.append(row)
    return validate_claim_features(
        raw, claims=bundle, description_paragraphs=desc,
        manifest=source or manifest, raw_sections=sections,
    )


def load_claim_features(path: Path | None) -> dict | None:
    if path is None or not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return normalize_claim_features(raw)


def format_desc_cell(paras: list[str]) -> str:
    if not paras:
        return ""
    nums = [int(p) for p in paras]
    if len(nums) == 1:
        return f"说明书 {paras[0]}"
    if len(nums) == 2 and nums[1] == nums[0] + 1:
        return f"说明书 {paras[0]}–{paras[1]}"
    # 连续区间压缩
    runs: list[str] = []
    start = prev = nums[0]
    for n in nums[1:]:
        if n == prev + 1:
            prev = n
            continue
        runs.append(
            f"说明书 {start:04d}" if start == prev else f"说明书 {start:04d}–{prev:04d}"
        )
        start = prev = n
    runs.append(
        f"说明书 {start:04d}" if start == prev else f"说明书 {start:04d}–{prev:04d}"
    )
    return " / ".join(runs)


def render_section4_tables(data: dict) -> str:
    groups: dict[int, list[dict]] = {}
    unknown: list[dict] = []
    for feat in data.get("features") or []:
        n = feat.get("claim_no")
        if n is None:
            unknown.append(feat)
            continue
        groups.setdefault(int(n), []).append(feat)
    chunks: list[str] = []
    for claim_no in sorted(groups):
        rows = [
            "| 特征 | 大白话 | 说明书依据 |",
            "|------|--------|------------|",
        ]
        for feat in groups[claim_no]:
            rows.append(
                f"| {feat['feature_id']} | {feat.get('plain') or feat['text']} | "
                f"{format_desc_cell(feat.get('desc_paras') or [])} |"
            )
        chunks.append("\n".join(rows))
    if unknown:
        rows = [
            "| 特征 | 大白话 | 说明书依据 |",
            "|------|--------|------------|",
        ]
        for feat in unknown:
            rows.append(
                f"| {feat['feature_id']} | {feat.get('plain') or feat['text']} | "
                f"{format_desc_cell(feat.get('desc_paras') or [])} |"
            )
        chunks.append("\n".join(rows))
    return "\n\n".join(chunks)


def render_section6_table(data: dict) -> str:
    rows = [
        "| 特征 | 说明书位置 | 附图 |",
        "|------|------------|------|",
    ]
    for feat in data.get("features") or []:
        figs = "、".join(feat.get("figures") or [])
        rows.append(
            f"| {feat['feature_id']} | {format_desc_cell(feat.get('desc_paras') or [])} | {figs} |"
        )
    return "\n".join(rows)


_SEC4 = re.compile(r"(^##\s*四、\s*独立权利要求精读\s*\n)([\s\S]*?)(?=^##\s*五、|\Z)", re.M)
_SEC6 = re.compile(r"(^##\s*六、\s*特征[^\n]*\n)([\s\S]*?)(?=^##\s*七、|\Z)", re.M)
_FEATURE_TABLE = re.compile(
    r"\|[^\n]*特征[^\n]*\|[^\n]*\n\|[-:| ]+\|[\s\S]*?(?=\n(?:\|[^\n]*特征[^\n]*\||> |## |\Z))"
)


def upsert_feature_sections(content: str, data: dict, *, checks: list[dict] | None = None) -> str:
    """用特征清单重写第四节特征表与第六节对照表；保留 callout / 引文。"""
    if not data.get("features"):
        return content
    if checks:
        # 只给笔记中的行加提示，跨包清单中的 F 编号与原句不变。
        labels = {}
        for check in checks:
            notes = []
            if check["claim_text"] == "unverified":
                notes.append("权项原文未核")
            if check["desc_paras"] == "unverified":
                notes.append("段号未核")
            if notes:
                labels[check["feature_id"]] = f"（{'、'.join(notes)}）"
        data = {"features": [
            {**f, "feature_id": f["feature_id"] + labels.get(f["feature_id"], "")}
            for f in data["features"]
        ]}
    sec4_tables = render_section4_tables(data)
    sec6_table = render_section6_table(data)

    def repl4(m: re.Match[str]) -> str:
        body = m.group(2)
        if _FEATURE_TABLE.search(body):
            body = _FEATURE_TABLE.sub("", body)
            body = re.sub(r"\n{3,}", "\n\n", body).rstrip() + "\n\n" + sec4_tables + "\n\n"
        else:
            body = body.rstrip() + "\n\n" + sec4_tables + "\n\n"
        return m.group(1) + body

    def repl6(m: re.Match[str]) -> str:
        body = m.group(2)
        if _FEATURE_TABLE.search(body):
            body = _FEATURE_TABLE.sub(sec6_table + "\n\n", body, count=1)
        else:
            body = sec6_table + "\n\n" + body.lstrip()
        return m.group(1) + body

    if _SEC4.search(content):
        content = _SEC4.sub(repl4, content, count=1)
    if _SEC6.search(content):
        content = _SEC6.sub(repl6, content, count=1)
    return content
