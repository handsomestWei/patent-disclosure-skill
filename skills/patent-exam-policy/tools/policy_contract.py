# -*- coding: utf-8 -*-
"""政策简报 JSON 合同：出页之前的硬性门禁。"""
from __future__ import annotations

from typing import Any

ALLOWED_TOUCH = (
    "skills/patent-disclosure/prompts/",
    "skills/patent-disclosure/references/",
    "skills/patent-disclosure/SKILL.md",
)
LISTS = ("sources", "calendar", "impacts", "application_impacts", "rejects", "candidates", "ledger", "checks")
DELTAS = ("新出现", "仍有效", "已废止")


def check(data: dict[str, Any]) -> tuple[list[str], list[str]]:
    """errs 阻断出页，warns 只提示。"""
    errs: list[str] = []
    warns: list[str] = []
    seen: set[str] = set()
    for key in LISTS:
        for row in data.get(key) or []:
            rid = str(row.get("id", ""))
            if not rid:
                errs.append(f"{key} 有条目缺编号")
                continue
            if rid in seen:
                errs.append(f"编号重复：{rid}")
            seen.add(rid)
            if row.get("demo"):
                errs.append(f"{rid} 仍标 demo，正式简报不得带演示条目")

    srcs = {s["id"]: s for s in data.get("sources") or [] if s.get("id")}
    today = (data.get("meta") or {}).get("brief_date") or ""
    if (data.get("meta") or {}).get("demo"):
        errs.append("meta.demo 必须为 false 或不出现")
    for s in data.get("sources") or []:
        sid = s.get("id", "?")
        if not str(s.get("source_url", "")).startswith("https://"):
            errs.append(f"{sid} 的信源 URL 必须是 https 绝对地址")
        if s.get("fetch_status") == "verified" and not s.get("excerpt"):
            errs.append(f"{sid} 标了「已核原文」却没有摘录")
        if s.get("delta") not in DELTAS:
            errs.append(f"{sid} 的增量取值非法：{s.get('delta')}")

    for key in ("impacts", "application_impacts", "rejects", "candidates"):
        for row in data.get(key) or []:
            for dep in row.get("depends_on") or []:
                if dep not in srcs:
                    errs.append(f"{row.get('id')} 依赖了不存在的信源 {dep}")

    for c in data.get("calendar") or []:
        for dep in c.get("source_ids") or []:
            if dep not in srcs:
                errs.append(f"{c.get('id')} 关联了不存在的信源 {dep}")
        if today and c.get("effective_on", "") > today and c.get("hard_requirement_for_disclosure"):
            errs.append(f"{c.get('id')} 尚未施行，不能标成当前交底硬性要求")

    for e in data.get("candidates") or []:
        eid = e.get("id", "?")
        for f in e.get("touch_files") or []:
            if f.startswith("skills/patent-application/"):
                errs.append(f"{eid} 禁止写入申请包：{f}")
            elif not f.startswith(ALLOWED_TOUCH):
                errs.append(f"{eid} 越出交底包白名单：{f}")
        strong = [
            srcs[d]
            for d in e.get("depends_on") or []
            if d in srcs and srcs[d].get("layer") == "A" and srcs[d].get("evidence_level") == "A"
        ]
        if not strong:
            warns.append(f"{eid} 只有 B 级信源，页面里会禁用")
    return list(dict.fromkeys(errs)), list(dict.fromkeys(warns))
