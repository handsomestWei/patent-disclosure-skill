#!/usr/bin/env python
"""跨包证据引用：给特征、段落和来源加上案件/文献/版本前缀。

用法：
  python tools/evidence_ref.py --case belt --doc disclosure --version 20261226 --feature F1
  python tools/evidence_ref.py --qualify claim_features.json --case CN119961390A --version A
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from stdio_utf8 import ensure_utf8_stdio

SOURCE_ROLES = (
    "case_material",
    "inventor_supplement",
    "as_filed",
    "third_party",
    "style_sample",
    "model_suggestion",
)
SUPPORT_LEVELS = (
    "explicit",
    "directly_determined",
    "pending",
    "unsupported",
)
VERIFICATION = (
    "not_obtained",
    "obtained_unverified",
    "verified",
)
ALLOWED_USE = (
    "discussion",
    "background",
    "embodiment",
    "distinction",
    "claims",
    "post_filing_amendment",
)


def _token(value: str, fallback: str = "unspecified") -> str:
    text = "".join(ch if ch.isalnum() or ch in "-._" else "-" for ch in (value or "").strip())
    text = text.strip("-._")
    return text or fallback


def qualify(
    *,
    case: str = "",
    doc: str = "",
    version: str = "",
    claim: str | int | None = None,
    feature: str = "",
    paragraph: str = "",
) -> str:
    """稳定引用：case:doc:version[:C n][:F n][:P nnnn]。不同案的 F1 不是同一特征。"""
    parts = [_token(case, "case"), _token(doc, "doc"), _token(version)]
    if claim not in (None, ""):
        parts.append(f"C{int(claim)}")
    if feature:
        fid = feature.strip().upper()
        parts.append(fid if fid.startswith("F") else f"F{fid}")
    if paragraph:
        digits = "".join(ch for ch in str(paragraph) if ch.isdigit())
        if digits:
            parts.append(f"P{int(digits):04d}")
    return ":".join(parts)


def attach_feature_refs(data: dict[str, Any], *, case: str = "", doc: str = "", version: str = "") -> dict[str, Any]:
    pub = str(data.get("pub_number") or case or "").strip()
    ver = str(data.get("version") or version or "").strip()
    document = doc or ("publication" if pub else "claims")
    out = dict(data)
    features = []
    for item in data.get("features") or []:
        if not isinstance(item, dict):
            continue
        row = dict(item)
        row["qualified_id"] = qualify(
            case=pub or case,
            doc=document,
            version=ver,
            claim=row.get("claim_no"),
            feature=str(row.get("feature_id") or ""),
        )
        features.append(row)
    out["features"] = features
    out["evidence_case"] = pub or case
    out["evidence_doc"] = document
    out["evidence_version"] = ver or "unspecified"
    return out


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", default="")
    parser.add_argument("--doc", default="")
    parser.add_argument("--version", default="")
    parser.add_argument("--claim", default="")
    parser.add_argument("--feature", default="")
    parser.add_argument("--paragraph", default="")
    parser.add_argument("--qualify", type=Path, help="claim_features.json")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.qualify:
        path = args.qualify.expanduser().resolve()
        if not path.is_file():
            print("EVIDENCE_REF: ok=0")
            print(f"文件不存在：{path}", file=sys.stderr)
            return 1
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            print("EVIDENCE_REF: ok=0")
            print("claim_features.json 须为对象", file=sys.stderr)
            return 1
        qualified = attach_feature_refs(data, case=args.case, doc=args.doc, version=args.version)
        print("EVIDENCE_REF: ok=1 count=" + str(len(qualified.get("features") or [])))
        print(json.dumps(qualified, ensure_ascii=False, indent=2))
        return 0
    ref = qualify(
        case=args.case,
        doc=args.doc,
        version=args.version,
        claim=args.claim or None,
        feature=args.feature,
        paragraph=args.paragraph,
    )
    print("EVIDENCE_REF: ok=1")
    if args.json:
        print(json.dumps({"ref": ref}, ensure_ascii=False))
    else:
        print(ref)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
