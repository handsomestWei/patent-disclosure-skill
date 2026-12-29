#!/usr/bin/env python
"""校验 claim_features.json（独权特征行，对照表左列）。

用法：
  python skills/patent-reader/tools/analyze/validate_claim_features.py -i claim_features.json
  python skills/patent-reader/tools/analyze/validate_claim_features.py -i claim_features.json --workdir RUN --write

默认从输入目录读取 source_manifest.json、raw_sections.jsonl、synthesis_bundle.json
和 description_paragraphs.json。退出码 0 表示无硬错误；原文是否已核看 verification。
"""
from __future__ import annotations

from pathlib import Path as _Path
import sys as _sys

_PR_ROOT = _Path(__file__).resolve().parents[1]
if str(_PR_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_PR_ROOT))

import argparse
import json
import sys
from pathlib import Path

try:
    from analyze.claim_features import validate_claim_features_file
except ImportError:
    from tools.patent_reader.analyze.claim_features import validate_claim_features_file


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-i", "--input", required=True, type=Path)
    ap.add_argument("-w", "--workdir", type=Path, help="同一公开号及版本的取证目录，默认 -i 所在目录")
    ap.add_argument(
        "-o",
        "--output",
        default=None,
        type=Path,
        help="校验报告 JSON（默认旁路 .lint.json）",
    )
    ap.add_argument(
        "--write",
        action="store_true",
        help="无硬错误时将规范化清单及本次 verification 写回 -i，逐行 checks 只写入报告",
    )
    args = ap.parse_args(argv)

    if args.workdir and not args.workdir.is_dir():
        print(f"FAIL missing {args.workdir}", file=sys.stderr)
        return 2
    try:
        result = validate_claim_features_file(args.input, workdir=args.workdir)
    except (ValueError, OSError) as e:
        print(f"FAIL 未核：{e}", file=sys.stderr)
        return 2

    data = result.pop("data")
    report = {"pub_number": data["pub_number"], "version": data.get("version"), **result}
    out_path = args.output or Path(str(args.input) + ".lint.json")
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.write and report["passed"]:
        args.input.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"WROTE normalized features → {args.input}")

    status = {"verified": "OK", "unverified": "未核", "failed": "FAIL"}[report["verification"]]
    print(
        f"{status} claim_features verification={report['verification']} "
        f"count={report['count']} issues={len(report['issues'])} "
        f"warnings={len(report['warnings'])}"
    )
    for x in report["issues"]:
        print(f"  issue: {x}")
    for x in report["warnings"][:12]:
        print(f"  warn: {x}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
