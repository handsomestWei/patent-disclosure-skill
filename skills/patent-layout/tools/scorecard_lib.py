#!/usr/bin/env python
"""加载评分表定义、核验作答、立项后弱校验（是否建议写下外围）。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

_TOOLS = Path(__file__).resolve().parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

DEFAULT_TABLE = _TOOLS.parent / "references" / "scorecards" / "gbt42748_fence.yaml"

# 门槛与结论句只在这里定义一次；页面、简报、对话都照它说。
GROUP_SHORT = {"legal": "法律", "technical": "技术", "economic": "经济", "fence": "围栏"}
ITEM_HINT = {"F1": "至少一篇可独立外围", "F3": "材料撑得住外围"}
CONCLUSION = {
    "open": "推荐按「本轮」分件写交底。",
    "borderline": "不推荐本趟拆多件，建议先只留核心件；若仍要写，只动仍有落点空间且材料够的节点。",
    "closed": "不推荐做保护型 1+N，先把核心件必要特征或材料补够。",
}
# 兼容拆包前的环境变量名。
ENV_SCORECARD = ("PATENT_LAYOUT_SCORECARD", "PATENT_DISCLOSURE_SCORECARD")


def _load_yaml(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
    else:
        import yaml

        data = yaml.safe_load(text) or {}
    if not isinstance(data, dict):
        raise ValueError(f"根须为 mapping: {path}")
    return data


def resolve_table_path(case_dir: str | Path | None = None) -> Path:
    if case_dir:
        cd = Path(case_dir).expanduser()
        for rel in ("fence_scorecard.yaml", "fence/fence_scorecard.yaml"):
            p = cd / rel
            if p.is_file():
                return p
    for name in ENV_SCORECARD:
        env = (os.environ.get(name) or "").strip()
        if env:
            p = Path(env).expanduser()
            if p.is_file():
                return p
            raise FileNotFoundError(env)
    return DEFAULT_TABLE


def load_table(case_dir: str | Path | None = None) -> dict[str, Any]:
    path = resolve_table_path(case_dir)
    table = _load_yaml(path)
    table["_source"] = str(path)
    validate_table(table)
    return table


def validate_table(table: dict[str, Any]) -> None:
    for key in ("id", "title_zh", "disclaimer_zh", "groups", "items", "thresholds"):
        if key not in table:
            raise ValueError(f"评分表缺 {key}")
    ids = [str(it.get("id") or "") for it in table["items"]]
    if len(ids) != len(set(ids)) or not all(ids):
        raise ValueError("items.id 必须唯一且非空")
    gids = {str(g.get("id") or "") for g in table["groups"]}
    for it in table["items"]:
        if it.get("group") not in gids:
            raise ValueError(f"item {it.get('id')} group 不在 groups 内")
        if it.get("missing") not in ("unscored", "zero"):
            raise ValueError(f"item {it.get('id')} missing 须 unscored|zero")


def item_by_id(table: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(it["id"]): it for it in table["items"]}


def _cell(raw: dict[str, Any], iid: str) -> dict[str, Any]:
    cell = raw.get(iid) or {}
    if not isinstance(cell, dict):
        return {"score": cell}
    return cell


def item_score(raw: dict[str, Any], iid: str) -> int | None:
    s = _cell(raw, iid).get("score", None)
    if s is None or s == "" or str(s).lower() in ("unscored", "null", "none"):
        return None
    return int(s)


def score_answers(table: dict[str, Any], answers: dict[str, Any]) -> dict[str, Any]:
    catalog = item_by_id(table)
    raw = answers.get("items") or {}
    if not isinstance(raw, dict):
        raise ValueError("作答 items 须为 mapping")
    earned: dict[str, int] = {}
    max_possible: dict[str, int] = {}
    unscored: list[str] = []
    notes: dict[str, str] = {}
    for iid, spec in catalog.items():
        grp = str(spec["group"])
        max_possible[grp] = max_possible.get(grp, 0) + 2
        cell = _cell(raw, iid)
        evidence = str(cell.get("evidence") or "").strip()
        notes[iid] = evidence
        score = item_score(raw, iid)
        if score is None:
            if spec.get("missing") == "zero":
                earned.setdefault(grp, 0)
            else:
                unscored.append(iid)
            continue
        if score not in (0, 1, 2):
            raise ValueError(f"{iid} score 须为 0|1|2")
        if score > 0 and not evidence:
            raise ValueError(f"{iid} 正分必须写 evidence（引用交底/查新，不编）")
        earned[grp] = earned.get(grp, 0) + score
    for g in (x["id"] for x in table["groups"]):
        earned.setdefault(g, 0)
        max_possible.setdefault(g, 0)
    decision = decide(table, earned, raw, catalog)
    return {
        "scorecard_id": table.get("id"),
        "earned": earned,
        "max_possible": max_possible,
        "unscored": unscored,
        "open_fence": decision["open_fence"],
        "borderline": decision["borderline"],
        "reasons": decision["reasons"],
        "notes": notes,
    }


def _earned_on(earned: dict[str, int], groups: list[str]) -> int:
    return sum(int(earned.get(g, 0)) for g in groups)


def decide(
    table: dict[str, Any],
    earned: dict[str, int],
    raw: dict[str, Any],
    catalog: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    th = (table.get("thresholds") or {}).get("open_fence") or {}
    reasons: list[str] = []
    req_groups = list(th.get("require_scored_groups") or [])
    for g in req_groups:
        if all(item_score(raw, iid) is None for iid, spec in catalog.items() if spec.get("group") == g):
            reasons.append(f"分组 {g} 全部未决")
    for iid, need in (th.get("min_item") or {}).items():
        got = item_score(raw, str(iid))
        if got is None or got < int(need):
            reasons.append(f"{iid} 未达到 {need}")
    target = th.get("min_earned_on") or {}
    groups = list(target.get("groups") or ["legal", "technical", "fence"])
    need_val = int(target.get("value") or 16)
    got_val = _earned_on(earned, groups)
    if got_val < need_val:
        reasons.append(f"{'+'.join(groups)} 合计 {got_val} < {need_val}")
    open_fence = not reasons
    bth = (table.get("thresholds") or {}).get("borderline") or {}
    b_groups = list((bth.get("min_earned_on") or {}).get("groups") or groups)
    b_need = int((bth.get("min_earned_on") or {}).get("value") or 12)
    borderline = (not open_fence) and _earned_on(earned, b_groups) >= b_need
    return {"open_fence": open_fence, "borderline": borderline, "reasons": reasons}


def tier_of(result: dict[str, Any]) -> str:
    """三档结论：open 推荐分件 / borderline 临界 / closed 不推荐。"""
    if result["open_fence"]:
        return "open"
    return "borderline" if result["borderline"] else "closed"


def gate_rows(table: dict[str, Any], answers: dict[str, Any], result: dict[str, Any]) -> list[dict[str, Any]]:
    """分件门槛逐条（满足 / 不满足）。默认表下与旧说明稿的两张表同义。"""
    th = (table.get("thresholds") or {}).get("open_fence") or {}
    catalog = item_by_id(table)
    raw = answers.get("items") or {}
    rows: list[dict[str, Any]] = []
    target = th.get("min_earned_on") or {}
    groups = [str(g) for g in target.get("groups") or []]
    if groups:
        need = int(target.get("value") or 0)
        got = _earned_on(result["earned"], groups)
        names = "+".join(GROUP_SHORT.get(g, g) for g in groups)
        rows.append({"label": f"{names}合计 ≥ {need}", "value": str(got), "ok": got >= need})
    for iid, need in (th.get("min_item") or {}).items():
        iid = str(iid)
        got = item_score(raw, iid)
        label = f"{iid} = {need}"
        if iid in ITEM_HINT:
            label += f"（{ITEM_HINT[iid]}）"
        rows.append({"label": label, "value": "未决" if got is None else str(got), "ok": got is not None and got >= int(need)})
    econ = [item_score(raw, iid) for iid, spec in catalog.items() if str(spec.get("group")) == "economic"]
    if th.get("economic_unscored_ok", True):
        value = "有未决" if any(x is None for x in econ) else "均已作答"
        rows.append({"label": "经济未决允许", "value": value, "ok": True})
    if th.get("economic_cannot_open_alone", True):
        rows.append({"label": "经济不能单独算过门槛", "value": "未用经济分充当门槛", "ok": True})
    return rows
