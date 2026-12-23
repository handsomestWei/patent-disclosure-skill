# -*- coding: utf-8 -*-
"""政策简报 JSON 合同：出页之前的硬性门禁。"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from policy_snapshot import bind_snapshot, https_url, load_snapshot

ALLOWED_TOUCH = (
    "skills/patent-disclosure/prompts/",
    "skills/patent-disclosure/references/",
    "skills/patent-disclosure/SKILL.md",
)
LISTS = ("sources", "calendar", "impacts", "application_impacts", "rejects", "candidates", "ledger", "checks")
DELTAS = ("新出现", "仍有效", "已废止")
FETCH_LABELS = {"verified": "已核原文", "unverified": "未核原文", "listed": "仅列表", "attach": "附件待抽取", "failed": "抓取失败"}


def _strong(source: dict, today: str) -> bool:
    return (
        source.get("layer") == source.get("evidence_level") == "A"
        and source.get("delta") != "已废止" and bool(source.get("snapshot_seed"))
        and (not source.get("effective_on") or source["effective_on"] <= today)
    )


def _validate(data: dict[str, Any], snapshot: dict | None) -> tuple[list[str], list[str]]:
    errs: list[str] = []
    warns: list[str] = []
    bind_snapshot(data, snapshot, errs, warns)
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
        if not https_url(s.get("source_url")):
            errs.append(f"{sid} 的信源 URL 必须是 https 绝对地址")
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
        if c.get("hard_requirement_for_disclosure"):
            if not today or not c.get("effective_on") or c["effective_on"] > today:
                errs.append(f"{c.get('id')} 尚未施行或日期未知，不能标成当前交底硬性要求")
            if not c.get("snapshot_seed") or not any(
                srcs[d].get("snapshot_seed") == c["snapshot_seed"] and _strong(srcs[d], today)
                for d in c.get("source_ids") or [] if d in srcs
            ):
                errs.append(f"{c.get('id')} 当前硬性要求缺少同一原文的已核 A 级信源")

    for e in data.get("candidates") or []:
        eid = e.get("id", "?")
        for f in e.get("touch_files") or []:
            if f.startswith("skills/patent-application/"):
                errs.append(f"{eid} 禁止写入申请包：{f}")
            elif not f.startswith(ALLOWED_TOUCH):
                errs.append(f"{eid} 越出交底包白名单：{f}")
        if not any(_strong(srcs[d], today) for d in e.get("depends_on") or [] if d in srcs):
            e["recommendation"] = "搁置（缺少可用的已核 A 级信源）"
            warns.append(f"{eid} 缺少可用的已核 A 级信源，B 源不得单独支撑")
    return list(dict.fromkeys(errs)), list(dict.fromkeys(warns))


def check(data: dict, snapshot: dict | None = None) -> tuple[list[str], list[str]]:
    """保留只读检查接口；原始输入不能当作已通过门禁的交付数据。"""
    return _validate(deepcopy(data), snapshot)


def checked_policy(data: dict, snapshot: dict | None = None) -> dict:
    """HTML、Markdown、回写 JSON 共用同一份核验结果。"""
    result = deepcopy(data)
    errors, warnings = _validate(result, snapshot)
    for warning in warnings:
        print(f"POLICY_WARN: {warning}")
    if errors:
        raise ValueError("\nPOLICY_ERROR: ".join(errors))
    return result


def load_policy(path: Path, out_dir: Path, snapshot_path: str = "") -> dict:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    snapshot = load_snapshot(data["meta"], path.parent, out_dir, snapshot_path)
    return checked_policy(data, snapshot)
