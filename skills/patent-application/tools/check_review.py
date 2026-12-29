#!/usr/bin/env python
"""申请稿的机械核对。语义是否写对仍靠 prompts/review/review.md。

用法：
  python tools/check_review.py --dir outputs/patent-application/review/案_时间戳
  python tools/check_review.py --claims 权利要求书.md --disclosure 交底.md --as-filed 首次提交.md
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
from audit_claims import audit, split_claims
from compare_claims import _relation, compare_pair

VALUE_RE = re.compile(
    r"\d+(?:\.\d+)?\s*(?:毫米|mm|厘米|cm|秒|ms|%|℃|°C|千克|kg|赫兹|Hz)",
    re.I,
)
PREFERRED_HINT = re.compile(r"现场|优选|示例|常用|例如|比如|可选")
AND_HINT = re.compile(r"同时|且|并且|仅当|只有两者|都超过")
OR_HINT = re.compile(r"或者|或满足|之一即可|任一")
FIG_REF = re.compile(r"图\s*([0-9]+)")
NUMERAL = re.compile(r"(?<!\d)(\d{1,3})(?!\d)")


def _read(path: Path | None) -> str:
    if path is None or not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def _claims_text(directory: Path | None, claims: Path | None) -> str:
    if claims and claims.is_file():
        return claims.read_text(encoding="utf-8")
    if directory:
        for name in ("权利要求书.md", "draft.md"):
            path = directory / name
            if path.is_file():
                return path.read_text(encoding="utf-8")
    return ""


def mechanical_findings(
    claims_text: str,
    *,
    disclosure: str = "",
    specification: str = "",
    as_filed: str = "",
) -> list[dict]:
    findings: list[dict] = []
    parsed = split_claims(claims_text)
    claim_map = {number: body for number, body in parsed}
    for item in audit(claims_text):
        findings.append(
            {
                "level": item.level,
                "code": item.code,
                "claim": item.claim,
                "message": item.message,
                "source": "audit_claims",
            }
        )
    claim1 = claim_map.get(1, "")
    source = disclosure or as_filed
    if claim1 and source:
        source_rel = _relation(source)
        claim_rel = _relation(claim1)
        if AND_HINT.search(source) and (claim_rel == "or" or OR_HINT.search(claim1)) and not AND_HINT.search(claim1):
            findings.append(
                {
                    "level": "ERROR",
                    "code": "LOGIC_AND_TO_OR",
                    "claim": 1,
                    "message": "对照材料写的是条件同时成立，权利要求1改成了择一或「或」。须分别核仅满足其中一个条件的路径有没有原始依据。",
                    "source": "logic",
                    "excerpt": claim1[:180],
                }
            )
        elif source_rel == "or" and claim_rel == "and":
            findings.append(
                {
                    "level": "WARNING",
                    "code": "LOGIC_OR_TO_AND",
                    "claim": 1,
                    "message": "对照材料允许择一，权利要求1收成了同时成立。确认是否不必要地缩小了保护范围。",
                    "source": "logic",
                    "excerpt": claim1[:180],
                }
            )
        preferred_values = []
        for match in VALUE_RE.finditer(source):
            window = source[max(0, match.start() - 24) : match.end() + 12]
            if PREFERRED_HINT.search(window) or PREFERRED_HINT.search(source[max(0, match.start() - 40) : match.start()]):
                preferred_values.append(re.sub(r"\s+", "", match.group(0)))
        claim_values = {re.sub(r"\s+", "", m.group(0)) for m in VALUE_RE.finditer(claim1)}
        leaked = [value for value in preferred_values if value in claim_values or value.replace("毫米", "mm") in claim_values]
        if leaked:
            findings.append(
                {
                    "level": "WARNING",
                    "code": "PREFERRED_VALUE_IN_CLAIM1",
                    "claim": 1,
                    "message": "权利要求1写入了对照材料中的现场或优选取值：" + "、".join(dict.fromkeys(leaked)),
                    "source": "narrowing",
                    "excerpt": claim1[:180],
                }
            )
    if claim1 and specification:
        claim_figs = set(FIG_REF.findall(claim1 + specification[:200]))
        spec_figs = set(FIG_REF.findall(specification))
        missing = sorted(claim_figs - spec_figs, key=lambda x: int(x))
        if missing and FIG_REF.search(specification):
            findings.append(
                {
                    "level": "WARNING",
                    "code": "FIGURE_GAP",
                    "claim": None,
                    "message": "文中出现的图号在说明书中未找到对应：" + "、".join(f"图{n}" for n in missing),
                    "source": "consistency",
                }
            )
    if as_filed:
        base = {number: body for number, body in split_claims(as_filed)}
        current = claim_map
        for row in compare_pair(base, current, "as_filed_to_draft"):
            if "relation_change" in row["change"] or "added" in row["change"]:
                findings.append(
                    {
                        "level": "WARNING",
                        "code": "AMENDMENT_SCOPE",
                        "claim": row["claim"],
                        "message": "相对首次提交文本，权利要求"
                        + str(row["claim"])
                        + "发生了"
                        + "、".join(row["change"])
                        + "。提交后修改须回到原始申请记载。",
                        "source": "amendment",
                        "excerpt": (row.get("other") or "")[:180],
                    }
                )
    elif claims_text:
        findings.append(
            {
                "level": "INFO",
                "code": "AS_FILED_MISSING",
                "claim": None,
                "message": "未提供首次提交文件，不得声称已核修改依据。",
                "source": "amendment",
            }
        )
    if not disclosure:
        findings.append(
            {
                "level": "INFO",
                "code": "DISCLOSURE_MISSING",
                "claim": None,
                "message": "未提供交底或研发材料，本轮只做文内一致性检查，不判断是否漏掉发明人方案。",
                "source": "intake",
            }
        )
    return findings


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path)
    parser.add_argument("--claims", type=Path)
    parser.add_argument("--disclosure", type=Path)
    parser.add_argument("--spec", type=Path)
    parser.add_argument("--as-filed", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    directory = args.dir.expanduser().resolve() if args.dir else None
    claims_text = _claims_text(directory, args.claims.expanduser().resolve() if args.claims else None)
    if not claims_text:
        print("REVIEW_CHECK: ok=0 errors=1 warnings=0")
        print("未找到权利要求文本", file=sys.stderr)
        return 1
    disclosure = _read(args.disclosure.expanduser().resolve() if args.disclosure else None)
    specification = _read(args.spec.expanduser().resolve() if args.spec else None)
    if not specification and directory and (directory / "说明书.md").is_file():
        specification = (directory / "说明书.md").read_text(encoding="utf-8")
    as_filed = _read(args.as_filed.expanduser().resolve() if args.as_filed else None)
    findings = mechanical_findings(
        claims_text,
        disclosure=disclosure,
        specification=specification,
        as_filed=as_filed,
    )
    errors = sum(item["level"] == "ERROR" for item in findings)
    warnings = sum(item["level"] == "WARNING" for item in findings)
    print(f"REVIEW_CHECK: ok={1 if errors == 0 else 0} errors={errors} warnings={warnings} findings={len(findings)}")
    payload = {"findings": findings, "has_disclosure": bool(disclosure), "has_as_filed": bool(as_filed)}
    if directory:
        (directory / "mechanical.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for item in findings:
            loc = f"权利要求{item['claim']}" if item.get("claim") else "整体"
            print(f"{item['level']}\t{loc}\t{item['code']}\t{item['message']}")
    return 0 if errors == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
