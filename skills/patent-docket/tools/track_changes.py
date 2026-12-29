"""扫描本案声明的材料，追加影响快照或登记有依据的人工复核。"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

import yaml

from material_impact import scan, unresolved
from stdio_utf8 import ensure_utf8_stdio
from validate_docket import load_docket, validate_docket


class SnapshotDumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        # 当前声明可编辑；历史必须是独立副本，不能通过 YAML 锚点回写。
        return True


def _save(path: Path, data: dict, original: bytes) -> None:
    text = yaml.dump(data, Dumper=SnapshotDumper, allow_unicode=True, sort_keys=False)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        temp.write_text(text, encoding="utf-8")
        if path.read_bytes() != original:
            raise ValueError("扫描期间案卷被修改，请重读后再操作")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yaml", type=Path, required=True)
    parser.add_argument("--reviewed", nargs="+", default=[], help="已实际复核的完整记录 id")
    parser.add_argument("--evidence", default="", help="复核依据文件，相对案卷目录")
    parser.add_argument("--check", action="store_true", help="只读检查，不追加快照")
    args = parser.parse_args(argv)
    path = args.yaml
    try:
        original = path.read_bytes()
        data = load_docket(path)
        errors = validate_docket(data, check_completion=False)
        if errors:
            raise ValueError("; ".join(errors))
        if "material_tracking" not in data:
            raise ValueError("未声明 material_tracking，无法判断材料影响")
        if args.check and (args.reviewed or args.evidence):
            raise ValueError("--check 不可同时登记复核")
        event = scan(data, path.parent, reviewed=tuple(args.reviewed), evidence=args.evidence)
        if event and not args.check:
            now = datetime.now().isoformat(timespec="seconds")
            data["updated_at"] = now
            data.setdefault("impact_history", []).append({"at": now, "round": data["round"], **event})
            _save(path, data, original)
        latest = event or data["impact_history"][-1]
        needs_action = unresolved(latest) or bool(event and args.check)
        summary = {
            "snapshot": ("stale" if args.check else "appended") if event else "unchanged",
            "changed": event["changed"] if event else [],
            "unknown": latest["unknown"],
            "pending": latest["pending"],
        }
        print("DOCKET_REVIEW:" if needs_action else "DOCKET_TRACKED:", json.dumps(summary, ensure_ascii=False))
        return 1 if needs_action else 0
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f"DOCKET_ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
