#!/usr/bin/env python
"""保护型 1+N 的取值合同与视图模型。

family / design_around / matrix 三份 yaml 归一成节点、从属退路、绕行路线，
并算「哪条绕法被谁挡住」的覆盖计数。页面、分件简报、跨文件校验共用这一份，不要各算各的。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

ROLES = ("core", "satellite")
TYPES = ("invention", "utility_model", "design")
N_CLASS = ("improve", "alternative", "scenario", "chain")
N_CLASS_ZH = {"improve": "改进", "alternative": "替代实现", "scenario": "场景", "chain": "上下游"}
N_CLASS_HINT = {
    "improve": "改进结构或参数组合，能单独实施",
    "alternative": "竞品换一种实现绕开核心时，由它挡住",
    "scenario": "应用场景、工况、产品形态",
    "chain": "检测、接口、制备、使用等上下游",
}
BATCHES = ("now", "next", "reserve")
BATCH_ZH = {"now": "本轮", "next": "下轮", "reserve": "储备"}
MOVES = ("replace", "omit", "equivalent", "degrade")
MOVE_ZH = {"replace": "替换", "omit": "省略", "equivalent": "等同", "degrade": "变劣"}
DISPOSITIONS = ("dependent", "satellite", "drop")
DISP_ZH = {"dependent": "放核心从属", "satellite": "单独立项", "drop": "不堵"}
COMMERCIAL = ("yes", "no", "unknown")
COMMERCIAL_ZH = {"yes": "会", "no": "不会", "unknown": "未知"}
DENSITY = ("dense", "sparse", "unchecked")
DENSITY_ZH = {"dense": "复核范围内方案较多", "sparse": "复核范围内有差异", "unchecked": "未查或关联待核"}
SOURCE_KINDS = ("disclosure", "draft", "application", "patent")
MAX_CORE_NOW = 2
MAX_SAT_NOW = 3
STATUS_ZH = {"blocked": "已挡", "planned": "下轮挡", "open": "未挡", "pending": "待核", "idle": "商业上不会走"}


def _yn(value: Any) -> str:
    if value is True:
        return "yes"
    if value is False:
        return "no"
    return str(value or "unknown").strip().lower()


def _text(value: Any) -> str:
    return str(value or "").strip()


def _flag(value: Any) -> bool:
    return value is True or str(value or "").strip().lower() in ("true", "yes", "y", "1")


def _ids(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        return [x.strip() for x in value.replace("，", ",").split(",") if x.strip()]
    if isinstance(value, (list, tuple)):
        return [str(x).strip() for x in value if str(x).strip()]
    return [str(value).strip()]


def _role(node: dict[str, Any]) -> str:
    return "satellite" if node.get("role") in ("satellite", "fence") else "core"


def display_path(path: Path) -> str:
    """给人看的路径：工作区内用相对路径、正斜杠，和仓库其它机读前缀一致。"""
    try:
        rel = path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except (ValueError, OSError):
        return path.resolve().as_posix()
    return rel or "."


def features_of(around: dict[str, Any] | None) -> dict[str, str]:
    """突围稿里的核心必要特征：F 编号 → 一句话。"""
    feats = (around or {}).get("features") or []
    return {_text(f.get("id")): _text(f.get("text")) for f in feats if isinstance(f, dict)}


def normalize_nodes(
    family: dict[str, Any], features: dict[str, str] | None = None
) -> tuple[list[dict], list[dict]]:
    """族树 → 节点表 + 从属退路表。"""
    features = features or {}
    nodes: list[dict] = []
    deps: list[dict] = []
    for raw in family.get("nodes") or []:
        if not isinstance(raw, dict):
            continue
        role = _role(raw)
        cls = "core" if role == "core" else _text(raw.get("n_class"))
        existing = _flag(raw.get("existing"))
        node = {
            "id": _text(raw.get("id")),
            "role": role,
            "cls": cls,
            "type": _text(raw.get("patent_type")) or "invention",
            "title": _text(raw.get("title")),
            "necessary": _text(raw.get("necessary_features")),
            "distinct": _text(raw.get("distinct_from_core")),
            "why": _text(raw.get("why")),
            "slim_note": _text(raw.get("slim_note")),
            "slim": [
                {"item": _text(s.get("item")), "to": _text(s.get("to")), "how": _text(s.get("how"))}
                for s in raw.get("slim") or []
                if isinstance(s, dict)
            ],
            "batch": _text(raw.get("batch")) or "now",
            "trigger": _text(raw.get("trigger")),
            "existing": existing,
            "disclosure_md": _text(raw.get("disclosure_md")),
            "material_ok": raw.get("material_ok", True) is not False,
            "density": _text(raw.get("matrix_density")),
            "blocks": _ids(raw.get("blocks")),
            "independent": [],
            "cells": [],
        }
        sk = raw.get("skeleton") or {}
        if role == "core":
            sk = sk if isinstance(sk, dict) else {}
            node["independent"] = [{"id": fid, "text": features.get(fid, "")} for fid in _ids(sk.get("independent"))]
            for d in sk.get("dependents") or []:
                if not isinstance(d, dict):
                    continue
                deps.append(
                    {
                        "id": _text(d.get("id")),
                        "core": node["id"],
                        "parent": _text(d.get("parent")) or node["id"],
                        "text": _text(d.get("text")),
                        "note": _text(d.get("note")),
                        "blocks": _ids(d.get("blocks")),
                    }
                )
        nodes.append(node)
    return nodes, deps


def route_status(route: dict[str, Any]) -> str:
    """页面未开推演时的路线状态（与页面脚本同一套规则）。"""
    if any(b["batch"] == "now" for b in route["blockers"]):
        return "blocked"
    if route["blockers"]:
        return "planned"
    if route["commercial"] == "unknown":
        return "pending"
    if route["commercial"] == "no":
        return "idle"
    return "open"


def normalize_routes(
    around: dict[str, Any] | None,
    nodes: list[dict],
    deps: list[dict],
    features: dict[str, str],
) -> list[dict]:
    """突围稿 → 绕行路线表，并挂上由谁挡（节点 / 从属的 blocks）。"""
    node_by_id = {n["id"]: n for n in nodes}
    owners: dict[str, list[dict]] = {}
    for n in nodes:
        for rid in n["blocks"]:
            owners.setdefault(rid, []).append(
                {"id": n["id"], "kind": "core" if n["role"] == "core" else "sat", "batch": n["batch"]}
            )
    for d in deps:
        core = node_by_id.get(d["core"]) or {}
        for rid in d["blocks"]:
            owners.setdefault(rid, []).append({"id": d["id"], "kind": "dep", "batch": core.get("batch", "now")})
    routes = []
    for i, row in enumerate((around or {}).get("rows") or []):
        if not isinstance(row, dict):
            continue
        rid = _text(row.get("id")) or f"R{i + 1}"
        fid = _text(row.get("feature"))
        move = _text(row.get("move"))
        route = {
            "id": rid,
            "feature": fid if fid in features else "",
            "feature_text": features.get(fid, fid),
            "move": move,
            "move_zh": MOVE_ZH.get(move, move),
            "label": _text(row.get("label")) or MOVE_ZH.get(move, move),
            "path": _text(row.get("path")),
            "commercial": _yn(row.get("commercial")),
            "disposition": _text(row.get("disposition")),
            "disp_zh": DISP_ZH.get(_text(row.get("disposition")), _text(row.get("disposition"))),
            "note": _text(row.get("note")),
            "blockers": owners.pop(rid, []),
        }
        route["status"] = route_status(route)
        routes.append(route)
    if owners:
        raise ValueError("blocks 引用了不存在的绕行路线: " + ", ".join(sorted(owners)))
    return routes


def verified_relations(cell: dict, originals: list) -> list[dict]:
    """只认同一公开号同一权项或段落的关联摘录。语义由复核者确认，不从共现推断。"""
    refs = cell.get("relations")
    pubs = cell.get("pubs")
    hits = cell.get("hits")
    if (cell.get("scope") != "reviewed" or type(hits) is not int or hits < 1
            or not isinstance(refs, list) or not isinstance(pubs, list)
            or not isinstance(originals, list) or not 1 <= len(pubs) <= min(3, hits)
            or not all(isinstance(cell.get(k), str) and cell[k].strip() for k in ("query", "note"))):
        return []
    checked = {}
    for ref in refs:
        fields = ("pub_number", "locator", "quote", "mean_phrase", "effect_phrase")
        if not isinstance(ref, dict) or not all(isinstance(ref.get(k), str) and ref[k].strip() for k in fields):
            return []
        pub, _, quote, mean, effect = (ref[k].strip() for k in fields)
        if (ref.get("verified") is not True or ref.get("related") is not True
                or ref.get("mean") != cell.get("mean") or ref.get("effect") != cell.get("effect")
                or pub not in pubs or ref.get("section") not in ("claim", "description")
                or mean not in quote or effect not in quote or mean in effect or effect in mean):
            return []
        texts = {src["text"] for src in originals if isinstance(src, dict) and isinstance(src.get("text"), str)
                 and all(src.get(k) == ref[k] for k in ("pub_number", "section", "locator"))}
        if len(texts) != 1 or quote not in texts.pop():
            return []
        checked.setdefault(pub, ref)
    return list(checked.values())


def normalize_matrix(matrix: dict[str, Any] | None, nodes: list[dict] | None = None) -> dict[str, Any]:
    """矩阵 → 「手段|功效」键的格子表；给了节点表就把格子挂回节点。"""
    node_by_id = {n["id"]: n for n in nodes or []}
    cells: dict[str, dict] = {}
    matrix = matrix or {}
    for c in matrix.get("cells") or []:
        if not isinstance(c, dict):
            continue
        key = f"{_text(c.get('mean'))}|{_text(c.get('effect'))}"
        node_id = _text(c.get("node_id"))
        refs = verified_relations(c, matrix.get("originals") or [])
        density = _text(c.get("density"))
        cells[key] = {
            "density": density if refs and density in DENSITY else "unchecked",
            "scope": _text(c.get("scope")),
            "relations": refs,
            "support_count": len(refs),
            "node": node_id,
            "query": _text(c.get("query")),
            "hits": c.get("hits"),
            "pubs": _ids(c.get("pubs")),
            "note": _text(c.get("note")),
        }
        if node_id in node_by_id:
            node_by_id[node_id]["cells"].append(key)
    return {
        "means": [{"id": _text(m.get("id")), "label": _text(m.get("label"))} for m in (matrix or {}).get("means") or []],
        "effects": [{"id": _text(e.get("id")), "label": _text(e.get("label"))} for e in (matrix or {}).get("effects") or []],
        "cells": cells,
    }


def coverage(routes: list[dict]) -> dict[str, int]:
    """覆盖计数：已挡 / 下轮挡 / 未挡 / 待核 / 不会走。只是可追溯的计数，不是授权率。"""
    c: dict[str, int] = {"blocked": 0, "planned": 0, "open": 0, "pending": 0, "idle": 0}
    for r in routes:
        c[r["status"]] += 1
    c["considered"] = len(routes) - c["idle"]
    return c


def writing_nodes(nodes: list[dict]) -> list[dict]:
    """本轮要写的节点：批次为本轮，且不是已申请 / 已授权的既有核心。"""
    return [n for n in nodes if n["batch"] == "now" and not n["existing"]]


def confirm_command(nodes: list[dict]) -> str:
    ids = [n["id"] for n in writing_nodes(nodes)]
    return "按 " + "、".join(ids) + " 写" if ids else ""


def routes_of(nodes: list[dict], deps: list[dict], routes: list[dict], node_id: str) -> list[dict]:
    """某节点挡住的路线；核心连同它的从属退路一起算。"""
    ids = {node_id}
    if any(n["id"] == node_id and n["role"] == "core" for n in nodes):
        ids |= {d["id"] for d in deps if d["core"] == node_id}
    return [r for r in routes if any(b["id"] in ids for b in r["blockers"])]


def effective_density(densities: list[str]) -> str:
    """本轮要求所有关联格均已核为 sparse。"""
    if "dense" in densities:
        return "dense"
    if not densities or "unchecked" in densities:
        return "unchecked"
    return "sparse"


def node_graph(family: dict[str, Any], features: dict[str, str]) -> tuple[list[dict], list[dict]]:
    """族树 → 节点表 + 从属退路表，并查编号唯一、parent 存在。有问题抛 ValueError。"""
    nodes, deps = normalize_nodes(family, features)
    ids = [n["id"] for n in nodes] + [d["id"] for d in deps]
    if not all(ids):
        raise ValueError("节点或从属退路缺 id")
    if len(ids) != len(set(ids)):
        raise ValueError("节点或从属编号重复")
    known = set(ids)
    for d in deps:
        if d["parent"] not in known:
            raise ValueError(f"{d['id']} 的 parent {d['parent']} 不存在")
    return nodes, deps


def build_model(bundle: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """五份 yaml → 页面与简报共用的模型。引用不一致时抛 ValueError。"""
    family = bundle.get("family") or {}
    around = bundle.get("design_around") or {}
    features = features_of(around)
    nodes, deps = node_graph(family, features)
    routes = normalize_routes(around, nodes, deps, features)
    qids = {_text(f.get("id")): _text(f["qualified_id"]) for f in around.get("features") or []
            if isinstance(f, dict) and f.get("qualified_id")}
    for n in nodes:
        for f in n["independent"]:
            if f["id"] in qids:
                f["qualified_id"] = qids[f["id"]]
    for r in routes:
        if r["feature"] in qids:
            r["qualified_id"] = qids[r["feature"]]
    matrix = normalize_matrix(bundle.get("matrix"), nodes)
    errors = _matrix_errors(nodes, matrix)
    if errors:
        raise ValueError("; ".join(errors))
    return {
        "features": features,
        "qualified_ids": qids,
        "nodes": nodes,
        "deps": deps,
        "routes": routes,
        "matrix": matrix,
        "coverage": coverage(routes),
    }


def validate_links(family: dict[str, Any], around: dict[str, Any], matrix: dict[str, Any]) -> list[str]:
    """跨文件一致性：blocks / skeleton 的引用、处置与由谁挡是否对得上、节点与矩阵格是否一致。

    没给突围稿就不核对 blocks 指向哪条路线。本轮新写节点不能省略矩阵。
    """
    errors: list[str] = []
    around = around or {}
    matrix = matrix or {}
    features = features_of(around)
    route_ids = {_text(r.get("id")) for r in around.get("rows") or [] if isinstance(r, dict)}
    try:
        nodes, deps = node_graph(family or {}, features)
        # 突围稿在场才解析路线：blocks 引用、处置与由谁挡都要靠它核对。
        routes = normalize_routes(around, nodes, deps, features) if route_ids else []
    except ValueError as exc:
        return [str(exc)]
    if route_ids:
        for n in nodes:
            for fid in n["independent"]:
                if fid["id"] not in features:
                    errors.append(f"{n['id']} skeleton.independent 引用了突围里没有的特征 {fid['id']}")
    if route_ids:
        owners: dict[str, list[tuple[str, str]]] = {}
        for n in nodes:
            for rid in n["blocks"]:
                owners.setdefault(rid, []).append((n["role"], n["id"]))
        for d in deps:
            for rid in d["blocks"]:
                owners.setdefault(rid, []).append(("dep", d["id"]))
        for r in routes:
            who = owners.get(r["id"], [])
            disp = r["disposition"]
            if disp == "satellite" and not any(k == "sat" or k == "satellite" for k, _ in who):
                errors.append(f"{r['id']} 处置为单独立项，但没有外围的 blocks 指向它")
            if disp == "dependent" and not any(k in ("core", "dep") for k, _ in who):
                errors.append(f"{r['id']} 处置为放核心从属，但核心与从属的 blocks 都没指向它")
            if disp == "drop" and who:
                errors.append(f"{r['id']} 处置为不堵，却被 {'、'.join(i for _, i in who)} 的 blocks 指向")
    if family:
        errors += _matrix_errors(nodes, normalize_matrix(matrix, nodes))
    return list(dict.fromkeys(errors))


def _matrix_errors(nodes: list[dict], matrix: dict) -> list[str]:
    errors = []
    known = {n["id"] for n in nodes}
    for key, c in matrix["cells"].items():
        if c["node"] and c["node"] not in known:
            errors.append(f"矩阵格 {key.replace('|', '×')} 的 node_id 未知: {c['node']}")
    for n in nodes:
        dens = [matrix["cells"][key]["density"] for key in n["cells"]]
        eff = effective_density(dens)
        if dens and n["density"] != eff:
            errors.append(f"{n['id']} matrix_density 须与所在矩阵格一致：{DENSITY_ZH[eff]}（{eff}）")
        elif not dens and n["density"] not in ("unchecked", ""):
            errors.append(f"{n['id']} 不在任何矩阵格，matrix_density 须写 unchecked")
        if n["batch"] == "now" and not n["existing"] and eff != "sparse":
            errors.append(f"{n['id']} 未全部核为 sparse（{eff}），不得列为本轮")
    return errors


def link_warnings(family: dict[str, Any]) -> list[str]:
    """不挡流程、但该让人看见的疑点（`LAYOUT_WARN:`）。"""
    out: list[str] = []
    for raw in family.get("nodes") or []:
        if not isinstance(raw, dict):
            continue
        nid = _text(raw.get("id"))
        if _role(raw) != "satellite" or _flag(raw.get("existing")):
            continue
        if _text(raw.get("n_class")) == "alternative" and not _ids(raw.get("blocks")):
            out.append(f"{nid} 是替代实现外围，却没有挡任何绕行路线（blocks 为空）")
    return out
