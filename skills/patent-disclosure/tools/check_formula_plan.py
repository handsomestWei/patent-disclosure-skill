#!/usr/bin/env python
"""校验案件 formula_plan：逐式核对来源、用途声明、范式与数值例。ok 不代表事实已核。

用法：
  python tools/check_formula_plan.py -i outputs/某案/formula_plan.yaml
  python tools/check_formula_plan.py -i plan.yaml --eval
  python tools/check_formula_plan.py -i plan.yaml --case-dir outputs/某案
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from formula_chem import check_chemistry, latex_looks_chemical
from formula_eval import eval_equation
from formula_paradigms import (
    combo_by_id,
    load_paradigms,
    paradigm_by_id,
)
from formula_units import check_additive_units, check_score_weights
from stdio_utf8 import ensure_utf8_stdio


def _load(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
    else:
        try:
            import yaml
        except ImportError as exc:
            raise SystemExit("需要 PyYAML") from exc
        data = yaml.safe_load(text) or {}
    if not isinstance(data, dict):
        raise SystemExit("formula_plan 根须为 mapping")
    return data


def equation_origin(eq: dict[str, Any]) -> str:
    """无 origin 且已填 paradigm_id 时按 agent（旧计划）。"""
    raw = str(eq.get("origin") or "").strip().lower()
    if raw in ("source", "derived", "agent"):
        return raw
    if raw:
        return "invalid"
    if str(eq.get("paradigm_id") or "").strip():
        return "agent"
    return "source"


_SOURCE_KINDS = frozenset({"tex", "md", "word_text", "pdf_text", "other"})
_USES = frozenset({"discussion", "disclosure", "embodiment", "implemented", "fk", "claim"})


def equation_source_kind(eq: dict[str, Any], origin: str) -> str:
    """tex | md | word_text | pdf_text | other | ""。agent 可空。"""
    raw = str(eq.get("source_kind") or "").strip().lower()
    if raw:
        return raw
    if origin == "agent":
        return ""
    return ""


def _text(value: Any) -> str:
    """不把布尔值或常见占位符当成定位、版本或核对记录。"""
    text = value.strip() if isinstance(value, str) else ""
    if text.lower() in ("-", "n/a", "none", "unknown", "pending", "tbd", "无", "未知", "待补", "待确认", "未核"):
        return ""
    return text


def _legacy_verified(value: Any) -> bool | None:
    s = str(value).strip().lower()
    if s in ("true", "yes", "1"):
        return True
    if s in ("false", "no", "0"):
        return False
    return None


def equation_verified(eq: dict[str, Any], origin: str, kind: str) -> bool | None:
    """仅指原式/推导起点的转录核对。无原式、无定位或未声明均不得推定已核。"""
    if origin not in ("source", "derived"):
        return None
    value = eq.get("transcription_verified", _legacy_verified(eq.get("verified")))
    if value is True and _text(eq.get("source_ref")):
        return True
    if value is False or kind == "pdf_text":
        return False
    return None


def _equation_check(
    eq: dict[str, Any], index: int, origin: str, kind: str,
    errors: list[str], warnings: list[str],
) -> dict[str, Any]:
    """检查声明与定位是否齐备；不判断材料真伪，不从一次代算推断本案采纳。"""
    label = f"equations[{index}]"
    source = _text(eq.get("source_ref"))
    support = _text(eq.get("case_support_ref"))
    verified = equation_verified(eq, origin, kind)
    if "transcription_verified" in eq:
        flag = eq["transcription_verified"]
        if not isinstance(flag, bool) or (origin == "agent" and flag):
            errors.append(f"{label}.transcription_verified 须为布尔值，agent 不得标为已转录核对")
        if "verified" in eq and flag is not _legacy_verified(eq["verified"]):
            errors.append(f"{label}.transcription_verified 与旧 verified 冲突")
    if origin == "agent" and "verified" in eq:
        warnings.append(f"{label} agent 无原式，忽略旧 verified")
    if origin in ("source", "derived") and verified is not True:
        state = "verified=false" if verified is False else "转录未核实或缺 source_ref"
        warnings.append(f"{label} {state}（{kind or '来源类别未填'}）：不得作实施事实、Fk 或权要依据")
        if kind == "word_text":
            warnings.append(f"{label} Word 文本提取可能丢失公式域，须对照原域或原图")
    if origin == "derived" and not (source and _text(eq.get("derivation"))):
        errors.append(f"{label} derived 须有 source_ref 及等价推导 derivation；新增选择按 agent")

    confirmation = eq.get("inventor_confirmation", {})
    if not isinstance(confirmation, dict):
        errors.append(f"{label}.inventor_confirmation 须为 mapping")
        confirmation = {}
    status = confirmation.get("status", "pending" if origin == "agent" else "unknown")
    if status == "confirmed":
        revision = _text(eq.get("revision"))
        if not revision or not _text(confirmation.get("ref")) or revision != _text(confirmation.get("revision")):
            errors.append(f"{label} 发明人确认须有 inventor_confirmation.ref 且 revision 与本式一致")
            status = "pending"
    elif status not in ("pending", "unknown", "not_required") or (
        origin == "agent" and status == "not_required"
    ):
        errors.append(f"{label}.inventor_confirmation.status 无效；agent 不可免确认")
        status = "unknown"

    # 旧计划最多按有出处的原文转述。只审核明确申请的用途，不自动扩展到其他用途。
    can_quote = origin == "source" and bool(source)
    uses = eq.get("uses", ["disclosure" if can_quote else "discussion"])
    if not isinstance(uses, list) or not uses or any(not isinstance(u, str) or u not in _USES for u in uses):
        errors.append(f"{label}.uses 须为非空列表，可选 {sorted(_USES)}")
        uses = []
    restricted = set(uses) - {"discussion"}
    if can_quote:
        restricted.discard("disclosure")
    if restricted:
        missing = []
        if not _text(eq.get("origin")) or (origin != "agent" and verified is not True):
            missing.append("明确 origin 及转录核对")
        if not support:
            missing.append("case_support_ref")
        if status not in ("confirmed", "not_required"):
            missing.append("发明人确认 inventor_confirmation")
        if not _text(eq.get("math_review")):
            missing.append("math_review")
        if "implemented" in restricted and not _text(eq.get("implementation_ref")):
            missing.append("已实施记录 implementation_ref")
        if missing:
            errors.append(f"{label} 不得用于 {sorted(restricted)}：缺 " + "、".join(missing))
    elif uses == ["discussion"]:
        warnings.append(f"{label} 仅供讨论，不得写为已实施事实、Fk 或权要依据")
    return {
        "index": index, "origin": origin, "transcription_verified": verified,
        "numeric_status": "not_run", "case_support_ref": support or None,
        "confirmation_status": status, "allowed_uses": uses,
    }


def _selected_tags(cfg: dict[str, Any], pids: list[str]) -> set[str]:
    tags: set[str] = set()
    for pid in pids:
        p = paradigm_by_id(cfg, pid)
        if not p:
            continue
        for t in p.get("tags") or []:
            tags.add(str(t).strip().lower())
    return tags


def check_plan(
    plan: dict[str, Any],
    case_dir: str | Path | None = None,
    *,
    eval_numeric: bool = False,
) -> dict[str, Any]:
    cfg = load_paradigms(case_dir)
    rules = cfg.get("rules") or {}
    errors: list[str] = []
    warnings: list[str] = []

    pids = [str(x).strip() for x in (plan.get("paradigm_ids") or []) if str(x).strip()]
    combo_id = str(plan.get("combo_id") or "").strip()
    if combo_id:
        combo = combo_by_id(cfg, combo_id)
        if not combo:
            errors.append(f"未知 combo_id: {combo_id}")
        else:
            for pid in combo.get("paradigm_ids") or []:
                if str(pid) not in pids:
                    warnings.append(f"combo {combo_id} 含 {pid}，但 paradigm_ids 未列出（建议补全）")

    eqs = plan.get("equations") or []
    if not isinstance(eqs, list):
        errors.append("equations 须为列表")
        eqs = []

    origins: list[str] = []
    for eq in eqs:
        if not isinstance(eq, dict):
            origins.append("invalid")
        else:
            origins.append(equation_origin(eq))

    has_agent = any(o == "agent" for o in origins)
    has_source = any(o in ("source", "derived") for o in origins)

    if has_agent and not pids:
        derived: list[str] = []
        for eq, o in zip(eqs, origins):
            if not isinstance(eq, dict) or o != "agent":
                continue
            epid = str(eq.get("paradigm_id") or "").strip()
            if epid:
                derived.append(epid)
        if derived:
            warnings.append("含 agent 式但根级 paradigm_ids 为空（已按各式 paradigm_id 校验）")
            pids = list(dict.fromkeys(derived))
        else:
            errors.append("含 origin: agent 的公式但 paradigm_ids / paradigm_id 为空")

    for pid in pids:
        if not paradigm_by_id(cfg, pid):
            errors.append(f"未知 paradigm_id: {pid}")

    omitted = plan.get("omitted")
    if omitted is None:
        omitted = []
    if omitted and not isinstance(omitted, list):
        errors.append("omitted 须为列表")
        omitted = []
    elif isinstance(omitted, list):
        for i, item in enumerate(omitted):
            if not isinstance(item, dict):
                errors.append(f"omitted[{i}] 须为 mapping")
                continue
            ref = str(item.get("ref") or item.get("source_ref") or "").strip()
            reason = str(item.get("reason") or item.get("reason_zh") or "").strip()
            if not ref:
                warnings.append(f"omitted[{i}] 缺 ref")
            if not reason:
                warnings.append(f"omitted[{i}] 缺 reason")

    forbid = list(rules.get("forbid_accent_commands") or [])
    if rules.get("forbid_accents", True) and not forbid:
        forbid = [r"\tilde", r"\hat", r"\bar", r"\breve", r"\vec"]

    latex_blobs: list[str] = []
    checks: list[dict[str, Any]] = []
    for i, eq in enumerate(eqs):
        if not isinstance(eq, dict):
            errors.append(f"equations[{i}] 须为 mapping")
            continue
        origin = origins[i]
        if origin == "invalid":
            errors.append(
                f"equations[{i}].origin 须为 source、derived 或 agent，收到 {eq.get('origin')!r}"
            )
        epid = str(eq.get("paradigm_id") or "").strip()
        if origin == "agent":
            if not epid:
                errors.append(f"equations[{i}] origin=agent 但未填 paradigm_id")
            elif not paradigm_by_id(cfg, epid):
                errors.append(f"equations[{i}].paradigm_id 未知: {epid}")
            elif epid not in pids:
                warnings.append(f"equations[{i}] 使用 {epid} 但未列入 paradigm_ids")
        elif origin == "source":
            if not str(eq.get("source_ref") or "").strip():
                warnings.append(f"equations[{i}] origin=source 建议填写 source_ref")
            if epid and not paradigm_by_id(cfg, epid):
                warnings.append(
                    f"equations[{i}] source 式的 paradigm_id={epid} 不在库中（可选标签，已忽略）"
                )
        kind = equation_source_kind(eq, origin)
        if kind and kind not in _SOURCE_KINDS:
            errors.append(
                f"equations[{i}].source_kind 须为 tex|md|word_text|pdf_text|other，收到 {eq.get('source_kind')!r}"
            )
            kind = ""
        if origin in ("source", "derived") and not kind:
            warnings.append(f"equations[{i}] origin={origin} 建议填写 source_kind")
        checks.append(_equation_check(eq, i, origin, kind, errors, warnings))
        lx = str(eq.get("latex") or "")
        if not lx.strip():
            errors.append(f"equations[{i}] 缺 latex")
        latex_blobs.append(lx)
        normalized = lx.replace("\\\\", "\\")
        for cmd in forbid:
            token = cmd if str(cmd).startswith("\\") else f"\\{cmd}"
            if token not in normalized:
                continue
            msg = f"equations[{i}] 含禁用装饰音 {token}"
            if origin == "agent":
                errors.append(msg)
            elif origin == "source":
                warnings.append(msg + "（source 式保真；成文若改记号须填 original_latex）")
            else:
                warnings.append(msg)

    plain = str(plan.get("plain_zh") or "").strip()
    if eqs and not plain:
        warnings.append("建议填写 plain_zh（主关系人话）")

    if rules.get("require_numeric_example", True) and (eqs or pids):
        ne = plan.get("numeric_example") or {}
        missing_ne = not isinstance(ne, dict) or not (ne.get("given") or ne.get("result"))
        if missing_ne:
            if has_agent:
                errors.append("缺少 numeric_example.given / result（可算数值例）")
            elif has_source:
                warnings.append(
                    "origin=source 建议补 numeric_example；复杂式可手算或从缺，勿为代算改写公式"
                )

    syms = plan.get("symbols") or []
    max_sym = int(rules.get("max_free_symbols") or 0)
    if max_sym and isinstance(syms, list) and len(syms) > max_sym:
        warnings.append(f"symbols 共 {len(syms)} 个，超过建议上限 {max_sym}")

    # 裸 max(1, …) 启发式
    blob = "\n".join(latex_blobs)
    if re.search(r"max\s*\(\s*1\s*,", blob, re.I):
        warnings.append("检测到 max(1, …)：请确认 1 与分母同量纲，否则改用 ε")

    tags = _selected_tags(cfg, pids)
    ne = plan.get("numeric_example") or {}
    given = ne.get("given") if isinstance(ne, dict) else None
    result = ne.get("result") if isinstance(ne, dict) else None

    eval_details: list[dict[str, Any]] = []
    if eval_numeric and eqs:
        any_ok = False
        for check in checks:
            i = check["index"]
            lx = str(eqs[i].get("latex") or "")
            detail = eval_equation(lx, given, result)
            detail["index"] = i
            eval_details.append(detail)
            st = detail.get("status")
            check["numeric_status"] = st
            if st == "ok":
                any_ok = True
            elif st == "mismatch":
                errors.append(
                    f"equations[{i}] 数值例代算失败：{detail.get('reason')}"
                )
            else:
                warnings.append(
                    f"equations[{i}] 未自动代算：{detail.get('reason')}（请手算）"
                )
        if eval_details and not any_ok and not any(
            d.get("status") == "mismatch" for d in eval_details
        ):
            warnings.append(
                "所有公式均未能自动代算（求和/范数/分位等复杂式属预期）；请按 §8.2 手算 numeric_example"
            )

    chem_force = "chemistry" in tags or "stoich" in tags
    chem_latex = any(
        isinstance(eq, dict) and latex_looks_chemical(str(eq.get("latex") or ""))
        for eq in eqs
    )
    chem_details: dict[str, Any] | None = None
    if chem_force or chem_latex:
        chem_details = check_chemistry(eqs, given=given, force=chem_force)
        errors.extend(chem_details.get("errors") or [])
        warnings.extend(chem_details.get("warnings") or [])

    if "score" in tags or "normalize" in tags:
        warnings.extend(check_score_weights(pids, given))

    if "physics" in tags or "si" in tags or isinstance(syms, list):
        warnings.extend(check_additive_units(eqs, syms if isinstance(syms, list) else None))

    if errors:
        for check in checks:
            check["allowed_uses"] = []
    out: dict[str, Any] = {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "equation_checks": checks,
        "paradigm_count": len(cfg.get("paradigms") or []),
        "sources": cfg.get("_sources"),
        "tags": sorted(tags),
    }
    if eval_numeric:
        out["eval"] = eval_details
    if chem_details is not None:
        out["chemistry"] = {
            "checked_reactions": chem_details.get("checked_reactions"),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-i", "--input", required=True, help="formula_plan.yaml|json")
    ap.add_argument("--case-dir", default="", help="案件目录（加载覆盖范式）")
    ap.add_argument("--for-disclosure", type=Path, help="定稿后配合 --eval 保存同版公式核验结果，供申请包读取")
    ap.add_argument(
        "--eval",
        dest="eval_numeric",
        action="store_true",
        help="对可解析的简单式代入 numeric_example 核对 result（复杂式跳过并警告）",
    )
    args = ap.parse_args(argv)

    path = Path(args.input)
    if not path.is_file():
        raise SystemExit(f"找不到: {path}")
    draft = args.for_disclosure
    if draft is not None:
        if (not args.eval_numeric or not draft.is_file() or draft.suffix.lower() not in (".md", ".docx")
                or draft.resolve().parent != path.resolve().parent
                or path.name not in ("formula_plan.yaml", "formula_plan.yml", "formula_plan.json")):
            ap.error("--for-disclosure 需要 --eval、同目录交底 md/docx 和 formula_plan.yaml/yml/json")
        plan_digest = hashlib.sha256(path.read_bytes()).hexdigest()
    case = args.case_dir.strip() or str(path.parent)
    plan = _load(path)
    result = check_plan(plan, case_dir=case, eval_numeric=args.eval_numeric)
    if draft is not None:
        report = draft.with_suffix(".formula-check.json")
        snapshot = {
            "disclosure": draft.stem, "plan": path.name, "plan_sha256": plan_digest,
            "ok": result["ok"], "equation_checks": result["equation_checks"],
        }
        report.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        result["report"] = str(report)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
