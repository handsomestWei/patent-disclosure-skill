#!/usr/bin/env python
"""列出 Git 提交区间内的文件与摘要，供代码变更挖点。不判断新颖性。

用法：
  python tools/scan_code_diff.py --repo . --since "3 months ago"
  python tools/scan_code_diff.py --repo . --from HEAD~20 --to HEAD --json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from stdio_utf8 import ensure_utf8_stdio

SKIP_PREFIXES = (
    "node_modules/",
    "dist/",
    "build/",
    ".git/",
    "outputs/",
)


def _git(repo: Path, args: list[str]) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "git 失败").strip())
    return result.stdout


def _keep(path: str) -> bool:
    normalized = path.replace("\\", "/")
    return not any(normalized.startswith(prefix) or f"/{prefix}" in f"/{normalized}" for prefix in SKIP_PREFIXES)


def scan(repo: Path, *, since: str = "", rev_from: str = "", rev_to: str = "HEAD", limit: int = 80) -> dict:
    _git(repo, ["rev-parse", "--is-inside-work-tree"])
    log_args = ["log", f"--max-count={limit}", "--date=short", "--pretty=format:%H%x09%ad%x09%s"]
    if since:
        log_args.append(f"--since={since}")
    if rev_from:
        log_args.append(f"{rev_from}..{rev_to or 'HEAD'}")
    commits = []
    for line in _git(repo, log_args).splitlines():
        if not line.strip():
            continue
        commit, date, subject = (line.split("\t", 2) + ["", "", ""])[:3]
        files = [
            path
            for path in _git(repo, ["diff-tree", "--no-commit-id", "--name-only", "-r", commit]).splitlines()
            if path.strip() and _keep(path)
        ]
        commits.append({"commit": commit, "date": date, "subject": subject, "files": files[:40]})
    range_label = f"{rev_from}..{rev_to}" if rev_from else (since or f"latest {limit}")
    files_changed = sorted({path for item in commits for path in item["files"]})
    return {
        "repo": str(repo),
        "range": range_label,
        "commit_count": len(commits),
        "file_count": len(files_changed),
        "commits": commits,
        "files": files_changed[:200],
        "note": "代码差异只证明版本间变化，不能直接证明相对于现有技术的新颖性或创造性。",
    }


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", type=Path)
    parser.add_argument("--since", default="")
    parser.add_argument("--from", dest="rev_from", default="")
    parser.add_argument("--to", dest="rev_to", default="HEAD")
    parser.add_argument("--limit", type=int, default=80)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    repo = args.repo.expanduser().resolve()
    try:
        payload = scan(repo, since=args.since, rev_from=args.rev_from, rev_to=args.rev_to, limit=args.limit)
    except (RuntimeError, OSError) as exc:
        print("CODE_DIFF: ok=0")
        print(str(exc), file=sys.stderr)
        return 1
    print(f"CODE_DIFF: ok=1 commits={payload['commit_count']} files={payload['file_count']}")
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        out = args.out.expanduser().resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
        print(f"CODE_DIFF_JSON: {out}")
    if args.json or not args.out:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
