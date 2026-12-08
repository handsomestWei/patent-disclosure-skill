#!/usr/bin/env python
"""校验分解 / 突围 / 矩阵 / 族树，以及它们之间的引用是否对得上。

  python tools/check_layout.py --decompose outputs/案/fence/decompose.yaml
  python tools/check_layout.py --around outputs/案/fence/design_around.yaml
  python tools/check_layout.py --matrix outputs/案/fence/matrix.yaml
  python tools/check_layout.py --family outputs/案/fence/family.yaml --around … --matrix …
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from family_lib import validate_family
from layout_lib import validate_decompose, validate_design_around, validate_matrix
from route_lib import link_warnings, validate_links
from scorecard_lib import _load_yaml
from stdio_utf8 import ensure_utf8_stdio


def _run(label: str, path: str, fn) -> tuple[int, dict]:
    doc = _load_yaml(Path(path))
    err = fn(doc)
    if err:
        print(f"LAYOUT_ERROR:{label}: " + "; ".join(err))
        return 2, doc
    print(f"LAYOUT_OK:{label}")
    return 0, doc


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--decompose", default="")
    ap.add_argument("--around", default="")
    ap.add_argument("--matrix", default="")
    ap.add_argument("--family", default="")
    args = ap.parse_args(argv)
    if not any((args.decompose, args.around, args.matrix, args.family)):
        print("LAYOUT_ERROR:需要 --decompose / --around / --matrix / --family")
        return 2
    code = 0
    docs: dict[str, dict] = {}
    for label, path, fn in (
        ("decompose", args.decompose, validate_decompose),
        ("around", args.around, validate_design_around),
        ("matrix", args.matrix, validate_matrix),
        ("family", args.family, validate_family),
    ):
        if path:
            got, docs[label] = _run(label, path, fn)
            code = max(code, got)
    # 两份以上一起给时，再查它们之间对不对得上（blocks 引用、处置与由谁挡、节点与矩阵格）。
    if code == 0 and len(docs) >= 2:
        err = validate_links(docs.get("family") or {}, docs.get("around") or {}, docs.get("matrix") or {})
        if err:
            print("LAYOUT_ERROR:links: " + "; ".join(err))
            code = 2
    if code == 0:
        for w in link_warnings(docs.get("family") or {}):
            print(f"LAYOUT_WARN:{w}")
        print("LAYOUT_OK:1")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
