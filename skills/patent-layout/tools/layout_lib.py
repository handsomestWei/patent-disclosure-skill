#!/usr/bin/env python
"""保护型 1+N 单份底稿校验：分解 / 突围 / 功效矩阵。"""
from __future__ import annotations

from typing import Any

from route_lib import COMMERCIAL, DENSITY, DISPOSITIONS, MOVES, _text, _yn, verified_relations

LAYERS = {"principle", "module", "chain", "scenario"}


def _id_and_text(items: Any, label: str, text_key: str) -> tuple[list[str], list[str]]:
    """每一项都要有 id 和一句话；返回 (ids, errors)。"""
    ids: list[str] = []
    errors: list[str] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"{label}[{i}] 须为 mapping")
            continue
        iid = _text(item.get("id"))
        if not iid:
            errors.append(f"{label}[{i}] 缺 id")
            continue
        ids.append(iid)
        if not _text(item.get(text_key)):
            errors.append(f"{label} {iid} 缺 {text_key}")
    if len(ids) != len(set(ids)):
        errors.append(f"{label} id 重复")
    return ids, errors


def validate_decompose(doc: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    nodes = doc.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        return ["decompose.nodes 不能为空"]
    ids: list[str] = []
    for n in nodes:
        if not isinstance(n, dict):
            errors.append("decompose 节点须为 mapping")
            continue
        nid = _text(n.get("id"))
        if not nid:
            errors.append("decompose 缺 id")
            continue
        ids.append(nid)
        if _text(n.get("layer")) not in LAYERS:
            errors.append(f"{nid} layer 须 principle|module|chain|scenario")
        if not _text(n.get("summary")):
            errors.append(f"{nid} 缺 summary")
        if not _text(n.get("source")):
            errors.append(f"{nid} 缺 source（核心件章节或材料路径）")
    if len(ids) != len(set(ids)):
        errors.append("decompose id 重复")
    return errors


def validate_design_around(doc: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    feats = doc.get("features")
    if not isinstance(feats, list) or not feats:
        errors.append("design_around.features 不能为空（核心独权逐条必要特征，编号 F1、F2…）")
        fids: list[str] = []
    else:
        fids, ferr = _id_and_text(feats, "features", "text")
        errors += ferr
    rows = doc.get("rows")
    if not isinstance(rows, list) or not rows:
        errors.append("design_around.rows 不能为空")
        return errors
    rids: list[str] = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"rows[{i}] 须为 mapping")
            continue
        rid = _text(row.get("id"))
        tag = rid or f"rows[{i}]"
        if not rid:
            errors.append(f"{tag} 缺 id（绕行路线编号 R1、R2…）")
        else:
            rids.append(rid)
        if fids and _text(row.get("feature")) not in fids:
            errors.append(f"{tag} feature 须指向 features 里的编号（一条路线只针对一条特征）")
        if _text(row.get("move")) not in MOVES:
            errors.append(f"{tag} move 须 replace|omit|equivalent|degrade")
        commercial = _yn(row.get("commercial"))
        if commercial not in COMMERCIAL:
            errors.append(f"{tag} commercial 须 yes|no|unknown")
        disp = _text(row.get("disposition"))
        if disp not in DISPOSITIONS:
            errors.append(f"{tag} disposition 须 dependent|satellite|drop")
        if commercial == "unknown" and disp == "satellite":
            errors.append(f"{tag} 商业未知不得立项为 satellite")
        if not _text(row.get("path")):
            errors.append(f"{tag} 缺 path（竞品可能怎么做）")
    if len(rids) != len(set(rids)):
        errors.append("绕行路线 id 重复")
    return errors


def validate_matrix(doc: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    means = doc.get("means") or []
    effects = doc.get("effects") or []
    if not isinstance(means, list) or not means:
        errors.append("matrix.means 不能为空")
        mids: list[str] = []
    else:
        mids, merr = _id_and_text(means, "means", "label")
        errors += merr
    if not isinstance(effects, list) or not effects:
        errors.append("matrix.effects 不能为空")
        eids: list[str] = []
    else:
        eids, eerr = _id_and_text(effects, "effects", "label")
        errors += eerr
    cells = doc.get("cells")
    if not isinstance(cells, list) or not cells:
        errors.append("matrix.cells 不能为空（没查过的格子标 unchecked，不要省略）")
        return errors
    seen: set[tuple[str, str]] = set()
    for c in cells:
        if not isinstance(c, dict):
            errors.append("matrix.cells 每格须为 mapping")
            continue
        m, e = _text(c.get("mean")), _text(c.get("effect"))
        tag = f"{m}×{e}"
        if m not in mids:
            errors.append(f"cell mean 未知: {m}")
        if e not in eids:
            errors.append(f"cell effect 未知: {e}")
        if (m, e) in seen:
            errors.append(f"cell 重复: {tag}")
        seen.add((m, e))
        dens = _text(c.get("density"))
        if dens not in DENSITY:
            errors.append(f"{tag} cell density 须 dense|sparse|unchecked")
            continue
        hits = c.get("hits")
        scope = c.get("scope")
        if dens == "unchecked" and scope not in ("sample", "reviewed"):
            if scope not in (None, "failed"):
                errors.append(f"{tag} scope 须 sample|reviewed|failed 或省略")
            if hits is not None or c.get("relations"):
                errors.append(f"{tag} 未查或失败不得写 hits 或关联依据")
            continue
        if not _text(c.get("query")):
            errors.append(f"{tag} 已判为 {dens}，须写 query（实际用的检索词）")
        if isinstance(hits, bool) or not isinstance(hits, int) or hits < 0:
            errors.append(f"{tag} 已判为 {dens}，须写 hits（实际取回的候选数，整数）")
        pubs = c.get("pubs") or []
        if not isinstance(pubs, list):
            errors.append(f"{tag} pubs 须为列表")
        elif len(pubs) > 3:
            errors.append(f"{tag} pubs 最多 3 个代表公开号")
        if dens != "unchecked" or c.get("relations"):
            if not verified_relations(c, doc.get("originals") or []):
                errors.append(f"{tag} 须 reviewed、note 及同篇原文关联依据；仅有样本请改 unchecked 并移除 relations")
    return errors
