#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""政策简报 JSON → Markdown（用于沉淀到 docs/）。主交付仍是 HTML。"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from policy_contract import FETCH_LABELS, checked_policy, load_policy


def _cell(v: Any) -> str:
    return str(v or "").replace("|", "\\|").replace("\n", " ")


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    line = "| " + " | ".join(headers) + " |"
    sep = "| " + " | ".join("---" for _ in headers) + " |"
    body = "\n".join("| " + " | ".join(_cell(c) for c in r) + " |" for r in rows)
    return "\n".join([line, sep, body]) if rows else line + "\n" + sep + "\n| （无） |"


def render_md(data: dict[str, Any], snapshot: dict | None = None) -> str:
    return _render_md(checked_policy(data, snapshot))


def _render_md(data: dict[str, Any]) -> str:
    m = data["meta"]
    srcs = data.get("sources") or []
    cals = data.get("calendar") or []
    imps = data.get("impacts") or []
    apps = data.get("application_impacts") or []
    rejs = data.get("rejects") or []
    cands = data.get("candidates") or []
    lines = [
        f"# 政策简报 {m['id']}",
        "",
        f"- **生成时间**：{m.get('generated_at', '')}",
        f"- **时间窗**：{m.get('time_window', '')}",
        f"- **关注范围**：{m.get('scope', '')}",
        f"- **上次简报**：{m.get('previous_id') or '无'}",
        f"- **状态**：{m.get('status', '简报 · 未改技能')}",
        f"- **原文快照**：{m.get('snapshot') or '未指定'}",
        f"- **本稿**：交底 {m.get('draft_path') or '无'}；申请产出 {m.get('application_draft_path') or '无'}",
        "",
        m.get("disclaimer") or "",
        "",
        "## 0. 相对上次",
        "",
        _table(
            ["编号", "增量", "说明"],
            [[s["id"], s.get("delta"), s.get("claim")] for s in srcs],
        ),
        "",
        "## 1. 观点 ↔ 信源",
        "",
        _table(
            ["编号", "轨道", "观点摘要", "层/证据", "挂网", "施行", "增量", "信源标题", "信源 URL", "核验", "快照种子", "摘录"],
            [
                [
                    s["id"],
                    s.get("track"),
                    s.get("claim"),
                    f"{s.get('layer')}/{s.get('evidence_level')}",
                    s.get("published_on"),
                    s.get("effective_on"),
                    s.get("delta"),
                    s.get("source_title"),
                    s.get("source_url"),
                    FETCH_LABELS[s["fetch_status"]],
                    s.get("snapshot_seed"),
                    s.get("excerpt"),
                ]
                for s in srcs
            ],
        ),
        "",
        "## 2. 施行日历",
        "",
        _table(
            ["编号", "文件", "署名日", "挂网日", "施行日", "时效性", "信源 URL"],
            [
                [
                    c["id"], c.get("instrument"), c.get("signed_on"), c.get("published_on"), c.get("effective_on"),
                    c.get("status") if c.get("snapshot_seed") else "待核", c.get("source_url"),
                ]
                for c in cals
            ],
        )
        if cals
        else "本窗未列施行日历条目。",
        "",
        "## 3. 对交底写法的影响",
        "",
        _table(
            ["编号", "依赖信源", "主题", "对交底写法", "对本稿", "相关文件"],
            [
                [
                    x["id"],
                    "、".join(x.get("depends_on") or []),
                    x.get("topic"),
                    x.get("writing_advice"),
                    x.get("draft_fit") or "无本稿",
                    "、".join(x.get("map_files") or []),
                ]
                for x in imps
            ],
        ),
        "",
        "## 4. 对申请文件写法的影响",
        "",
        _table(
            ["编号", "依赖信源", "主题", "对申请文件写法", "对本稿", "相关文件"],
            [
                [
                    x["id"],
                    "、".join(x.get("depends_on") or []),
                    x.get("topic"),
                    x.get("writing_advice"),
                    x.get("draft_fit") or "无本稿",
                    "、".join(x.get("map_files") or []),
                ]
                for x in apps
            ],
        )
        if apps
        else "本窗无单独的申请书式影响。",
        "",
        "## 5. 另议",
        "",
        _table(
            ["编号", "影响面", "项", "理由"],
            [[x["id"], x.get("affects"), x.get("item"), x.get("reason")] for x in rejs],
        ),
        "",
        "## 6. 技能进化旁路（附录，默认不执行）",
        "",
        _table(
            ["编号", "影响面", "依赖信源", "建议动作", "可能改动的文件", "风险/备注", "建议"],
            [
                [
                    e["id"],
                    e.get("affects"),
                    "、".join(e.get("depends_on") or []),
                    e.get("action"),
                    "、".join(e.get("touch_files") or []),
                    e.get("risk"),
                    e.get("recommendation") or "搁置",
                ]
                for e in cands
            ],
        )
        if cands
        else "本窗无附录 E*。",
        "",
        "## 7. 结束话术",
        "",
        "本稿为政策简报，对照官网口径，未改技能。法规解读 ≠ 法律意见；重要案件仍须代理人复核。",
        "",
    ]
    return "\n".join(str(x) for x in lines)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="政策简报 JSON 出 Markdown")
    ap.add_argument("--json", required=True)
    ap.add_argument("--snapshot", default="", help="本地 FETCH-*.json，默认使用底稿 meta.snapshot")
    ap.add_argument("--into", default="")
    args = ap.parse_args(argv)
    path = Path(args.json)
    out_dir = Path(args.into) if args.into else path.parent
    try:
        data = load_policy(path, out_dir, args.snapshot)
    except Exception as exc:
        print(f"POLICY_ERROR: {exc}", file=sys.stderr)
        return 2
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"{data['meta']['id']}.md"
    md_path.write_text(_render_md(data), encoding="utf-8", newline="\n")
    print(f"POLICY_MD: {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
