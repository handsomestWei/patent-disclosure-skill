"""只读同版交底的查新定位稿与公式核验结果；缺证据限制写法，不阻塞旧案。"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


def _text(value: Any) -> str:
    if isinstance(value, date):
        return value.isoformat()
    text = value.strip() if isinstance(value, str) else ""
    return "" if text.lower() in ("-", "无", "待补", "待核", "未钉住", "未锁定", "unknown", "n/a") else text


def _date(value: str) -> date | None:
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def prior_art(disclosure: Path) -> dict[str, Any]:
    """只认绑定本稿主名的唯一结构块，不从正文或其他轮次推断 D1。"""
    stamp = re.search(r"_(\d{14})$", disclosure.stem)
    key = stamp[1] if stamp else disclosure.stem
    note = disclosure.with_name(f"查新与区别定位_{key}.md")
    if not note.is_file():
        return _unavailable("缺同版查新定位稿，不认定 D1")
    try:
        raw = note.read_bytes()
        # 摘要按原始字节，围栏解析与 read_text 的通用换行行为一致。
        text = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        blocks = re.findall(r"^```prior-art[ \t]*\n(.*?)^```[ \t]*$", text, re.M | re.S)
        if len(blocks) != 1:
            return _unavailable("无唯一 prior-art 交接块，旧稿须人工回核", note.name)
        data = json.loads(blocks[0])
    except (ValueError, OSError):
        return _unavailable("定位稿或 prior-art JSON 无法读取", note.name)
    if not isinstance(data, dict) or data.get("disclosure") != disclosure.stem:
        return _unavailable("查新与交底版本不匹配", note.name)
    result = assess_prior_art(data, note.name)
    # 变更追踪只记录本次读到的材料，不参与 D1 或查新范围的判定。
    if "trace" in data:
        result["trace"] = data["trace"]
        result["note_sha256"] = hashlib.sha256(raw).hexdigest()
    return result


def _unavailable(reason: str, source_note: str | None = None) -> dict[str, Any]:
    return {
        "use": "background_only", "d1": None, "level": "未核", "gate": "未核",
        "search_status": "unknown", "scope": "", "date_basis": "未知", "cutoff": "",
        "source_note": source_note, "limits": "", "reason": reason,
    }


def assess_prior_art(data: dict[str, Any], source_note: str) -> dict[str, Any]:
    """按实读范围计算写作上限，不采信输入自行声明的 use。"""
    out = _unavailable("", source_note)

    def downgrade(reason: str) -> dict[str, Any]:
        return {**out, "reason": reason}

    for field in ("gate", "search_status", "scope", "date_basis", "cutoff", "level", "limits"):
        out[field] = _text(data.get(field)) or out[field]
    if out["search_status"] not in ("completed", "partial") or not out["scope"]:
        return downgrade("未检索、失败、零命中或实际检索范围不明")
    d1 = data.get("d1")
    if out["gate"] not in ("过", "带疑点过") or not isinstance(d1, dict):
        return downgrade("D1 未锁定，不能补写最近对比文献")
    if out["level"] not in ("摘要", "权要", "段落", "全文"):
        return downgrade("对比文献核验层级不明")
    if out["date_basis"] not in ("申请日", "有效优先权日", "工作快照"):
        return downgrade("时间基准未核实")
    ref = {k: _text(d1.get(k)) for k in ("id", "published_on", "url", "locator")}
    cutoff, published = _date(out["cutoff"]), _date(ref["published_on"])
    if not cutoff or not published or published >= cutoff:
        return downgrade("缺有效日期或该版本公开日不早于基准日")
    try:
        url = urlsplit(ref["url"])
    except ValueError:
        return downgrade("对比文献网址格式错误")
    if not ref["id"] or not ref["locator"] or url.scheme not in ("http", "https") or not url.hostname:
        return downgrade("缺文献标识、来源链接或实读位置")
    pub = re.search(r"/patent/([A-Z]{2}\d+[A-Z]\d?)(?:/|$)", url.path, re.I)
    if pub and pub[1].upper() != ref["id"].upper():
        return downgrade("对比文献链接与公开号版本不符")
    out["d1"] = ref
    # 时间是工作快照、只核局部、检索不完整或仍有疑点时，最多按实读范围转述。
    full = (out["level"] == "全文" and out["gate"] == "过"
            and out["date_basis"] != "工作快照" and out["search_status"] == "completed")
    out["use"] = "fulltext" if full else "scoped"
    out["reason"] = "" if full else "仅转述实读范围，禁止推断全文未公开或作法律结论"
    return out


def formula_checks(disclosure: Path) -> dict[str, Any] | None:
    """交底工具生成的核验快照只适用于该版交底及当时的公式计划。"""
    report = disclosure.with_suffix(".formula-check.json")
    plans = [disclosure.with_name("formula_plan" + ext) for ext in (".yaml", ".yml", ".json")]
    if not report.is_file() and not any(p.is_file() for p in plans):
        return None
    pending = {"ok": False, "equation_checks": [], "reason": "公式核验缺失、失败或版本不符，请回交底复核"}
    try:
        data = json.loads(report.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or data.get("ok") is not True:
            return pending
        plan = next((p for p in plans if p.name == data.get("plan")), None)
        rows = data.get("equation_checks")
        if (not plan or data.get("disclosure") != disclosure.stem
                or hashlib.sha256(plan.read_bytes()).hexdigest() != data.get("plan_sha256")
                or not isinstance(rows, list) or not rows):
            return pending
        for i, row in enumerate(rows):
            if (not isinstance(row, dict) or row.get("index") != i
                    or not isinstance(row.get("allowed_uses"), list)
                    or row.get("numeric_status") not in ("ok", "skip", "not_run")):
                return pending
    except (OSError, ValueError):
        return pending
    return {"ok": True, "report": report.name, "plan": plan.name, "equation_checks": rows}
