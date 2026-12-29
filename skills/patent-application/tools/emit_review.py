#!/usr/bin/env python
"""把审稿问题写成 审稿意见.md 与 review.json，并另存离线审稿核对页。不改原稿。

用法：
  python tools/emit_review.py --dir outputs/patent-application/review/案_时间戳 --issues outputs/patent-application/review/案_时间戳/issues.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from stdio_utf8 import ensure_utf8_stdio

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}


def _load_issues(path: Path | None, directory: Path) -> list[dict]:
    if path and path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
    elif (directory / "issues.json").is_file():
        data = json.loads((directory / "issues.json").read_text(encoding="utf-8"))
    elif (directory / "mechanical.json").is_file():
        data = json.loads((directory / "mechanical.json").read_text(encoding="utf-8"))
        findings = data.get("findings") or []
        issues = []
        for index, item in enumerate(findings, start=1):
            level = str(item.get("level") or "WARNING")
            severity = {"ERROR": "high", "WARNING": "medium", "INFO": "info"}.get(level, "medium")
            issues.append(
                {
                    "id": f"R{index}",
                    "severity": severity,
                    "title": item.get("code") or "机械核对",
                    "excerpt": item.get("excerpt") or "",
                    "location": f"权利要求{item['claim']}" if item.get("claim") else "整体",
                    "features": [],
                    "evidence": item.get("message") or "",
                    "impact": "",
                    "action": "人工复核后决定是否改稿",
                    "confirmer": "代理人或发明人",
                }
            )
        return issues
    else:
        data = []
    if isinstance(data, dict):
        data = data.get("issues") or data.get("findings") or []
    if not isinstance(data, list):
        raise ValueError("问题清单须为数组")
    return [item for item in data if isinstance(item, dict)]


def render_markdown(issues: list[dict], meta: dict) -> str:
    lines = [
        "# 审稿意见",
        "",
        "本稿只列可定位、可复核的问题，不代替修改，也不构成超范围或授权结论。",
        "",
        f"- 来稿：{meta.get('draft') or '未登记'}",
        f"- 交底或研发材料：{'已提供' if meta.get('has_disclosure') else '未提供，未判断是否漏掉发明人方案'}",
        f"- 首次提交文件：{'已提供' if meta.get('has_as_filed') else '未提供，未核修改依据'}",
        "",
    ]
    if not issues:
        lines.append("本轮未列出问题。机械核对通过不等于可以提交。")
        lines.append("")
        return "\n".join(lines)
    ordered = sorted(issues, key=lambda item: SEVERITY_ORDER.get(str(item.get("severity") or "medium"), 9))
    for item in ordered:
        lines.extend(
            [
                f"## {item.get('id') or ''} {item.get('title') or '未命名问题'}".strip(),
                "",
                f"- 影响：{item.get('severity') or 'medium'}",
                f"- 位置：{item.get('location') or '未定位'}",
                f"- 原句：{item.get('excerpt') or '（无摘录）'}",
                f"- 相关特征：{'、'.join(item.get('features') or []) or '未映射'}",
                f"- 证据或缺口：{item.get('evidence') or '待核'}",
                f"- 可能影响：{item.get('impact') or '待评估'}",
                f"- 建议动作：{item.get('action') or '复核原文'}",
                f"- 确认人：{item.get('confirmer') or '发明人或代理人'}",
                "",
            ]
        )
    return "\n".join(lines)


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", required=True, type=Path)
    parser.add_argument("--issues", type=Path)
    parser.add_argument("--draft", default="")
    parser.add_argument("--evidence", type=Path, help="可选：待审权要的 claim_evidence.json")
    parser.add_argument("--case-id")
    parser.add_argument("--version")
    parser.add_argument("--has-disclosure", action="store_true")
    parser.add_argument("--has-as-filed", action="store_true")
    parser.add_argument("--offline", action="store_true", help="不请求 GitHub，核对页只显示仓库链接")
    args = parser.parse_args()
    directory = args.dir.expanduser().resolve()
    directory.mkdir(parents=True, exist_ok=True)
    try:
        issues = _load_issues(args.issues.expanduser().resolve() if args.issues else None, directory)
        links = None
        if args.evidence or args.case_id or args.version:
            if not (args.evidence and args.case_id and args.version):
                raise ValueError("关联索引须同时指定 --evidence、--case-id、--version")
            from claim_trace import review_links

            links = review_links(directory, args.evidence, args.case_id, args.version, issues)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("REVIEW_EMIT: ok=0")
        print(str(exc), file=sys.stderr)
        return 1
    mechanical = {}
    mech_path = directory / "mechanical.json"
    if mech_path.is_file():
        mechanical = json.loads(mech_path.read_text(encoding="utf-8"))
    meta = {
        "draft": args.draft,
        "has_disclosure": bool(args.has_disclosure or mechanical.get("has_disclosure")),
        "has_as_filed": bool(args.has_as_filed or mechanical.get("has_as_filed")),
    }
    draft = directory / "draft.md"
    if draft.is_file():
        meta["draft_sha256"] = hashlib.sha256(draft.read_bytes()).hexdigest()
    payload = {"meta": meta, "issues": issues}
    if links is not None:
        payload["evidence_links"] = links
    (directory / "review.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (directory / "审稿意见.md").write_text(render_markdown(issues, meta), encoding="utf-8")
    print(f"REVIEW_EMIT: ok=1 issues={len(issues)}")
    print(f"REVIEW_MD: {directory / '审稿意见.md'}")
    try:
        from emit_review_html import emit
        print(f"REVIEW_HTML: {emit(directory, offline=args.offline)}")
    except Exception as exc:
        # 清单和 JSON 已写出；辅助页失败只报告，不改变本次结果。
        print(f"REVIEW_HTML_ERROR: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
