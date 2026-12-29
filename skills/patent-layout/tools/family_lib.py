#!/usr/bin/env python
"""保护型 1+N 族树 YAML 校验（单份；跨文件一致性见 route_lib.validate_links）。"""
from __future__ import annotations

import re
from typing import Any

from route_lib import (
    BATCHES,
    BATCH_ZH,
    DENSITY,
    MAX_CORE_NOW,
    MAX_SAT_NOW,
    N_CLASS,
    ROLES,
    SOURCE_KINDS,
    TYPES,
    _flag,
    _text,
)


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text)


def validate_family(plan: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    title = _text(plan.get("title"))
    if "专利布局" not in title:
        errors.append("title 必须含「专利布局」")
    if "保护型" not in title and "1+N" not in title and "1＋N" not in title:
        errors.append("title 须点明保护型 1+N")
    if _text(plan.get("strategy") or "protective") != "protective":
        errors.append("strategy 只能是 protective（不做制衡型围别人）")
    if not _text(plan.get("source_disclosure")):
        errors.append("缺 source_disclosure（核心件路径）")
    if _text(plan.get("source_kind") or "disclosure") not in SOURCE_KINDS:
        errors.append("source_kind 须 disclosure|draft|application|patent")
    nodes = plan.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        return errors + ["nodes 不能为空"]
    ids: list[str] = []
    dep_ids: list[str] = []
    deps_seen: list[tuple[str, dict[str, Any]]] = []
    sats: list[dict[str, Any]] = []
    core_feats: list[str] = []
    now_core = now_sat = cores = 0
    for node in nodes:
        if not isinstance(node, dict):
            errors.append("node 须为 mapping")
            continue
        nid = _text(node.get("id"))
        if not nid:
            errors.append("node 缺 id")
            continue
        ids.append(nid)
        role = _text(node.get("role"))
        if role == "fence":
            role = "satellite"
            node["role"] = "satellite"
        if role not in ROLES:
            errors.append(f"{nid} role 须 core|satellite")
            continue
        existing = _flag(node.get("existing"))
        if existing and role != "core":
            errors.append(f"{nid} 只有核心可以标 existing")
        if _text(node.get("patent_type")) not in TYPES:
            errors.append(f"{nid} patent_type 须 invention|utility_model|design")
        if not _text(node.get("title")):
            errors.append(f"{nid} 缺 title")
        necessary = _text(node.get("necessary_features"))
        if not necessary:
            errors.append(f"{nid} 缺 necessary_features")
        dens = _text(node.get("matrix_density"))
        if dens not in DENSITY and not (dens == "" and role == "core"):
            errors.append(f"{nid} matrix_density 须 dense|sparse|unchecked")
        batch = _text(node.get("batch"))
        if not existing or batch:
            if batch not in BATCHES:
                errors.append(f"{nid} batch 须 now|next|reserve")
        if not existing and batch in ("next", "reserve") and not _text(node.get("trigger")):
            errors.append(f"{nid} 列为{BATCH_ZH[batch]}须写 trigger（触发条件）")
        if batch == "now" and node.get("material_ok", True) is False:
            errors.append(f"{nid} material_ok=false 不能列为本轮")
        if batch == "now" and not existing and dens != "sparse":
            errors.append(f"{nid} matrix_density 为 {dens or '空'}，未经核实为 sparse 不得列为本轮")
        blocks = node.get("blocks")
        if blocks is not None and not isinstance(blocks, (list, str)):
            errors.append(f"{nid} blocks 须为绕行路线编号列表")
        disclosure_md = node.get("disclosure_md")
        if disclosure_md is not None and not _text(disclosure_md):
            errors.append(f"{nid} disclosure_md 须为交底稿路径")
        sk = node.get("skeleton") or {}
        if sk and role != "core":
            errors.append(f"{nid} skeleton 只能写在核心节点上")
        if not isinstance(sk, dict):
            errors.append(f"{nid} skeleton 须为 mapping")
            sk = {}
        if role == "core":
            cores += 1
            core_feats.append(necessary)
            if not existing and not _text(node.get("slim_note")):
                errors.append(f"{nid} 核心须写 slim_note（从核心件拿掉什么）")
            if not existing and batch == "now":
                now_core += 1
            for d in sk.get("dependents") or []:
                if not isinstance(d, dict):
                    errors.append(f"{nid} 从属退路须为 mapping")
                    continue
                did = _text(d.get("id"))
                if not did:
                    errors.append(f"{nid} 从属退路缺 id")
                    continue
                if not _text(d.get("text")):
                    errors.append(f"{did} 缺 text")
                deps_seen.append((nid, d))
                dep_ids.append(did)
        else:
            if batch == "now":
                now_sat += 1
            if _text(node.get("n_class")) not in N_CLASS:
                errors.append(f"{nid} n_class 须 improve|alternative|scenario|chain")
            if not _text(node.get("distinct_from_core")):
                errors.append(f"{nid} 外围须写 distinct_from_core（与核心的差异特征）")
            sats.append(node)
    if len(ids) != len(set(ids)):
        errors.append("node id 重复")
    if len(dep_ids) != len(set(dep_ids)):
        errors.append("从属退路 id 重复")
    clash = sorted(set(dep_ids) & set(ids))
    if clash:
        errors.append("从属退路 id 与节点 id 冲突: " + "、".join(clash))
    if cores < 1:
        errors.append("至少 1 个 core")
    if now_core > MAX_CORE_NOW:
        errors.append(f"本轮核心成稿不得超过 {MAX_CORE_NOW}")
    if now_sat > MAX_SAT_NOW:
        errors.append(f"本轮外围成稿不得超过 {MAX_SAT_NOW}")
    known = set(ids) | set(dep_ids)
    parent_of: dict[str, str] = {}
    for cid, d in deps_seen:
        did = _text(d.get("id"))
        parent = _text(d.get("parent")) or cid
        if did not in dep_ids:
            continue
        if parent == did:
            errors.append(f"{did} 不能以自己为 parent")
        elif parent not in known:
            errors.append(f"{did} 的 parent {parent} 不存在")
        else:
            parent_of[did] = parent
    for did in parent_of:
        seen: set[str] = set()
        cur = parent_of[did]
        while cur in parent_of:
            if cur == did or cur in seen:
                errors.append(f"从属退路 {did} 的 parent 链成环")
                break
            seen.add(cur)
            cur = parent_of[cur]
    core_set = {_squash(x) for x in core_feats}
    for s in sats:
        if _squash(_text(s.get("distinct_from_core"))) in core_set:
            errors.append(f"{s.get('id')} distinct_from_core 与核心必要特征逐字相同（外围不能复述核心）")
    return list(dict.fromkeys(errors))
