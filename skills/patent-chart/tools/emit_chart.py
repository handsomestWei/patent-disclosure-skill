# -*- coding: utf-8 -*-
"""对照表落盘：对照表-{场景}-{时间戳}.html 主交付 + chart.json 底稿。

单文件 HTML：样式、脚本、数据全部内联；不连网、不起服务，双击即开。
不出 xlsx / yaml / md / docx。仓库 star 在生成时取一次写进文件。
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

from chart_refs import FeatureIndex, feature_key
from highlights import (
    clip_needles,
    clip_quote,
    ensure_highlights,
    format_analysis,
    normalize_highlights,
    paint_runs,
    strength_label,
    tidy_cjk_wrap,
)

STRENGTHS = ("强", "中", "弱", "无")
SCENES = ("invalidity", "fto", "infringement", "sep", "patentability", "oa")
SCENE_ZH = {
    "invalidity": "无效对照",
    "fto": "FTO 初筛",
    "infringement": "侵权 / EoU",
    "sep": "标准必要专利",
    "patentability": "可专利性",
    "oa": "审查答复",
}
SCENE_FILE = {
    "invalidity": "无效对照",
    "fto": "FTO初筛",
    "infringement": "侵权对照",
    "sep": "标准必要",
    "patentability": "可专利性",
    "oa": "审查答复",
}
SCENE_KIND = {
    "patentability": "patent",
    "invalidity": "patent",
    "oa": "patent",
    "fto": "product",
    "infringement": "product",
    "sep": "standard",
}
RISK_FROM_STRENGTH = {"强": "高", "中": "中", "弱": "低", "无": "须人审", "待核": "待核"}
REPO_SLUG = "handsomestWei/patent-disclosure-skill"
CONCEPT_PALETTE = [
    ("BFDBFE", "2563EB"),
    ("A5F3FC", "0891B2"),
    ("FED7AA", "EA580C"),
    ("BBF7D0", "16A34A"),
    ("FECDD3", "E11D48"),
    ("FEF08A", "CA8A04"),
    ("DDD6FE", "7C3AED"),
    ("FECACA", "DC2626"),
    ("99F6E4", "0D9488"),
    ("F5D0FE", "C026D3"),
    ("D9F99D", "65A30D"),
    ("C7D2FE", "4F46E5"),
]
SECTION_HEADS = ("技术领域", "背景技术", "发明内容", "实用新型内容", "附图说明", "具体实施方式")
_STAMP_IN_NAME = re.compile(r"(\d{8}-\d{6}(?:-\d+)?)$")
_PARA_TAG = re.compile(r"\[(\d{4})\]")
_PATENT_LOC = re.compile(r"(?:附?图|权利要求|fig\.?|claim)\s*\d+|第\s*\d+\s*页\s*第?\s*\d+\s*行", re.I)
_STANDARD_LOC = re.compile(r"§\s*\d|第\s*\d+(?:\.\d+)*\s*[章节条款]|(?:条款|表|图)\s*\d|\d+\.\d+")
_CLAIM_REF = re.compile(r"根据权利要求\s*(\d+)")
_NON_ASCII_NL = re.compile(r"(?<=[^\x00-\x7F])\n|\n(?=[^\x00-\x7F])")
HERE = Path(__file__).resolve().parent
HTML_DIR = HERE / "html"
ReaderSources = dict[str, tuple[Path | None, dict[str, str]]]

DISCLAIMER = (
    "本对照表是特征—证据底稿，**不构成法律意见**，"
    "不构成无效、侵权、自由实施或可专利性结论。重大决策请咨询专利代理师或律师。"
)


def _file_stamp(folder: Path, fallback: str) -> str:
    found = _STAMP_IN_NAME.search(folder.name)
    return found.group(1) if found else fallback


def chart_html_name(chart: dict[str, Any], stamp: str) -> str:
    scene = SCENE_FILE.get(str(chart.get("scene") or ""), "对照")
    return f"对照表-{scene}-{stamp}.html"


def default_output_dir(start: Path | None = None) -> Path:
    here = (start or Path(__file__).resolve()).resolve()
    cursor = here if here.is_dir() else here.parent
    for parent in [cursor, *cursor.parents]:
        if (parent / ".git").exists() or (parent / "outputs").is_dir():
            return parent / "outputs" / "patent-chart"
    return Path.cwd() / "outputs" / "patent-chart"


def repo_root(start: Path | None = None) -> Path:
    here = (start or Path(__file__).resolve()).resolve()
    cursor = here if here.is_dir() else here.parent
    for parent in [cursor, *cursor.parents]:
        if (parent / ".git").exists() and (parent / "skills").is_dir():
            return parent
        if (parent / "outputs").is_dir() and (parent / "skills").is_dir():
            return parent
    return Path.cwd()


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    if text == "":
        return '""'
    if any(c in text for c in ":#{}[]&*?|>'!%@,") or "\n" in text or text.strip() != text:
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return text


def dump_yaml(obj: Any, indent: int = 0) -> str:
    pad = "  " * indent
    if isinstance(obj, dict):
        if not obj:
            return pad + "{}\n"
        chunks: list[str] = []
        for key, val in obj.items():
            if isinstance(val, (dict, list)):
                chunks.append(f"{pad}{key}:\n{dump_yaml(val, indent + 1)}")
            else:
                chunks.append(f"{pad}{key}: {_yaml_scalar(val)}\n")
        return "".join(chunks)
    if isinstance(obj, list):
        if not obj:
            return pad + "[]\n"
        chunks = []
        for item in obj:
            if isinstance(item, dict):
                inner = dump_yaml(item, indent + 1)
                first, _, rest = inner.partition("\n")
                chunks.append(f"{pad}- {first.lstrip()}")
                if rest:
                    chunks.append("\n" + rest if not rest.startswith("\n") else rest)
                    if not rest.endswith("\n"):
                        chunks.append("\n")
            else:
                chunks.append(f"{pad}- {_yaml_scalar(item)}\n")
        return "".join(chunks)
    return pad + _yaml_scalar(obj) + "\n"


def _list_str(value: Any) -> list[str]:
    if isinstance(value, str) and value.strip():
        return [tidy_cjk_wrap(value.strip())]
    out = []
    for item in value or []:
        text = tidy_cjk_wrap(str(item).strip())
        if text:
            out.append(text)
    return out


def _normalize_rejections(raw: dict[str, Any], index: FeatureIndex) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for item in raw.get("rejections") or []:
        if not isinstance(item, dict):
            continue
        items.append(
            {
                "id": str(item.get("id") or "").strip(),
                "item": str(item.get("item") or item.get("notice_item") or "").strip(),
                "statute": str(item.get("statute") or "").strip(),
                "examiner_view": tidy_cjk_wrap(str(item.get("examiner_view") or item.get("view") or "")),
                **index.rejection(item),
                "column_ids": _list_str(item.get("column_ids")),
            }
        )
    return items


def _paragraph_numbers(cell: dict) -> list[str]:
    numbers = _PARA_TAG.findall(cell["cite"].replace("【", "[").replace("】", "]"))
    para = cell["desc_para"]
    if not numbers and re.fullmatch(r"\d{4}", para):
        numbers = [para]
    return list(dict.fromkeys(numbers))


def _evidence_issue(cell: dict, col: dict, paragraphs: dict[str, str]) -> str:
    """定位和引文核对不判断技术语义；非说明书材料由填表人明确确认。"""
    cite, quote = cell["cite"], cell["quote"]
    if cell["verification"] != "核过未见" and quote in ("", "无", "待核", "未知", "未取得", "未核", "—"):
        return "缺少原文摘录"
    if "�" in quote:
        return "摘录文本异常，请核对原件"
    if col["kind"] == "patent":
        numbers = _paragraph_numbers(cell)
        para = cell["desc_para"]
        if para and para not in numbers:
            return "段号无效或与出处不一致"
        if numbers:
            if not paragraphs:
                return "未取得可核对的同公开号、同版本说明书段落"
            if any(n not in paragraphs for n in numbers):
                return "所引段号不存在或段落为空"
            if any("�" in paragraphs[n] for n in numbers):
                return "所引段落文本异常，请核对原件"
            # 指定主段时不能拿同文献的另一段替代。只容忍排版空白，不拼接段落。
            targets = [para] if para else numbers
            excerpt = " ".join(quote.split())
            if excerpt and not any(excerpt in " ".join(tidy_cjk_wrap(paragraphs[n]).split()) for n in targets):
                return "摘录与所引段落不符，请核对原件"
            return ""
        if not _PATENT_LOC.search(cite):
            return "缺少可核的说明书段号、权项或图位"
    elif col["kind"] == "standard":
        if not _STANDARD_LOC.search(cite):
            return "缺少标准条款或图表编号"
    elif len(cite) < 2 or cite in (
        col["label"], col["pub_number"], "产品页", "产品页面", "说明书", "截图", "未知",
        "待核", "未核", "无出处", "产品链接", "见链接", "链接", "官网", "网页", "摘要",
    ):
        return "缺少产品页具体位置或图位"
    if re.match(r"^(?:https?://|www\.)", cite, re.I) or cite in (cell["source_url"], col["source_url"]):
        return "链接不能代替具体定位"
    if cell["verification"] in ("", "摘录相符"):
        return "须明确核对所引原件"
    return ""


def _assess_cell(cell: dict, col: dict | None, paragraphs: dict[str, str], scene: str) -> None:
    strength, status = cell["strength"], cell["verification"]
    reason = ""
    if not col or not col["id"] or not (col["pub_number"] or col["label"]):
        reason = "缺少对照对象"
    elif status in ("未取得", "未核"):
        reason = cell["review_reason"] or ("未取得材料" if status == "未取得" else "尚未核对")
    elif strength not in STRENGTHS:
        reason = "缺少有效覆盖强度"
    elif status in ("核过未见", "明确不同"):
        if strength != "无" or not cell["analysis"]:
            reason = "须注明核对范围或具体差异，且强度为无"
    elif strength == "无" or status not in ("", "已核", "摘录相符"):
        reason = "核验状态缺失或与强度不符"
    if not reason and col is not None:
        reason = _evidence_issue(cell, col, paragraphs)
    if reason:
        cell["verification"] = "未取得" if status == "未取得" else "未核"
        cell["strength"] = "待核"
        # 未核短语不能在详情、证据缺口或 OA 映射中标成已对应/未记载。
        cell["covered"] = []
        cell["missing"] = []
    else:
        # 旧格式只在本地段号、版本和摘录相符时沿用正向评分，不推定核过全文。
        cell["verification"] = status or "摘录相符"
        if strength == "无":
            cell["covered"] = []
            reason = status
        elif strength == "弱":
            reason = "覆盖偏弱"
        elif scene in ("fto", "infringement") and strength == "强":
            reason = "须人审"
    cell["review_reason"] = reason
    cell["review_required"] = bool(reason)
    cell["risk"] = RISK_FROM_STRENGTH[cell["strength"]] if scene in ("fto", "infringement") else ""


def _normalize_claim_tree(raw: dict[str, Any], features: list[dict[str, Any]]) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    tree = raw.get("claim_tree") if isinstance(raw.get("claim_tree"), dict) else {}
    for item in tree.get("nodes") or []:
        if not isinstance(item, dict):
            continue
        try:
            number = int(item.get("number"))
        except (TypeError, ValueError):
            continue
        parent_raw = item.get("parent")
        parent: int | None
        try:
            parent = int(parent_raw) if parent_raw not in (None, "", 0, "0") else None
        except (TypeError, ValueError):
            parent = None
        if parent == number:
            parent = None
        independent = item.get("is_independent")
        nodes.append(
            {
                "number": number,
                "is_independent": bool(independent) if independent is not None else parent is None,
                "parent": parent,
            }
        )
    if nodes:
        return {"nodes": nodes}
    by_claim: dict[int, str] = {}
    for feat in features:
        try:
            no = int(feat.get("claim_no") or 0)
        except (TypeError, ValueError):
            continue
        if no and no not in by_claim:
            by_claim[no] = str(feat.get("text") or "")
    inferred = []
    for no, text in sorted(by_claim.items()):
        match = _CLAIM_REF.search(text)
        parent = int(match.group(1)) if match else None
        if parent == no or parent not in by_claim:
            parent = None
        inferred.append({"number": no, "is_independent": parent is None, "parent": parent})
    return {"nodes": inferred}


def normalize_chart(raw: dict[str, Any], *, session: Path | None = None) -> dict[str, Any]:
    return _prepare_chart(raw, session)[0]


def _prepare_chart(raw: dict[str, Any], session: Path | None) -> tuple[dict[str, Any], ReaderSources]:
    scene = str(raw.get("scene") or "patentability").strip().lower()
    if scene not in SCENES:
        scene = "patentability"
    default_kind = SCENE_KIND.get(scene, "patent")
    intake = _intake_of(session)
    index = FeatureIndex(raw, intake)
    features = [
        {**identity, "text": tidy_cjk_wrap(str(item.get("text") or "").strip())}
        for identity, item in zip(index.rows.values(), raw.get("features") or [])
    ]
    columns = []
    for item in raw.get("columns") or []:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or default_kind).strip() or default_kind
        columns.append(
            {
                "id": str(item.get("id") or "").strip(),
                "label": str(item.get("label") or item.get("pub_number") or item.get("name") or "").strip(),
                "pub_number": str(item.get("pub_number") or item.get("name") or "").strip(),
                "source_url": str(item.get("source_url") or item.get("url") or "").strip(),
                "kind": kind if kind in ("patent", "product", "standard") else default_kind,
                "path": str(item.get("path") or "").strip(),
                **({"covers_feature": None} if item.get("covers_feature", False) is None else {}),
            }
        )
    sources = _reader_sources(columns, session)
    by_id = {col["id"]: col for col in columns}
    if len(by_id) != len(columns) or any("|" in cid for cid in by_id):
        raise ValueError("重复列或列号包含分隔符 |")
    items = []
    present = set()
    for item in raw.get("cells") or []:
        if not isinstance(item, dict):
            continue
        identity = index.resolve(item)
        key = (feature_key(identity), str(item.get("column_id") or "").strip())
        if key in present:
            raise ValueError(f"重复对照格：{key}")
        present.add(key)
        items.append((identity, item))
    for fid, identity in index.rows.items():
        for col in columns:
            if (fid, col["id"]) not in present:
                items.append((identity, {
                    "column_id": col["id"],
                    "verification": "未核", "review_reason": "缺格，尚未核对",
                }))
    cells = []
    for identity, item in items:
        cid = str(item.get("column_id") or "").strip()
        para = str(item.get("desc_para") or "").strip()
        analysis = format_analysis(item["analysis"]) if isinstance(item.get("analysis"), str) else ""
        # 再导出旧 chart.json 时去掉旧脚本填入的固定断言。
        if analysis == "对应：对照材料未见该限定。\n差别：该特征未记载。\n依据：已核对照原文。":
            analysis = ""
        cell = {
            **identity,
            "column_id": cid,
            "strength": str(item.get("strength") or "").strip(),
            "verification": str(item.get("verification") or "").strip(),
            "review_reason": str(item.get("review_reason") or "").strip(),
            "quote": tidy_cjk_wrap(item["quote"].strip()) if isinstance(item.get("quote"), str) else "",
            "analysis": analysis,
            "source_url": str(item.get("source_url") or "").strip(),
            "desc_para": para.zfill(4) if para.isdigit() else para,
            "covered": _list_str(item.get("covered")),
            "missing": _list_str(item.get("missing")),
            "cite": tidy_cjk_wrap(item["cite"].strip()) if isinstance(item.get("cite"), str) else "",
            "highlights": normalize_highlights(item.get("highlights")),
        }
        if item.get("covers_feature", False) is None or by_id.get(cid, {}).get("covers_feature", False) is None:
            cell.update(covers_feature=None, analysis="", review_reason="仅检索候选，须回原件核对")
            if cell["verification"] != "未取得":
                cell["verification"] = "未核"
        elif identity.get("qualified_id") and index.scope[2].lower() in ("unknown", "unspecified", "待核", "未知"):
            cell.update(verification="未核", review_reason="左列特征版本待核")
        _assess_cell(cell, by_id.get(cid), sources.get(cid, (None, {}))[1], scene)
        cells.append(cell)
    left = raw.get("left") if isinstance(raw.get("left"), dict) else {}
    binding = {}
    if index.scope:
        binding.update(zip(("case_id", "doc_id", "version"), index.scope))
        for obj in (raw, left, intake, intake.get("left") or {}):
            for field in ("claims_sha256", "stage"):
                if field in obj:
                    if binding.setdefault(field, obj[field]) != obj[field]:
                        raise ValueError(f"左侧权要 {field} 冲突")
    chart = {
        "scene": scene,
        **binding,
        "left": {
            "pub_number": str(left.get("pub_number") or "").strip(),
            "features_path": str(left.get("features_path") or "").strip(),
            "title": str(left.get("title") or "").strip(),
            **{key: left[key] for key in ("case_id", "doc_id", "version", "claims_sha256", "stage") if key in left},
        },
        "features": features,
        "columns": columns,
        "cells": cells,
        "rejections": _normalize_rejections(raw, index),
        "highlights": normalize_highlights(raw.get("highlights")),
        "claim_tree": _normalize_claim_tree(raw, features),
        "disclaimer": DISCLAIMER,
    }
    return ensure_highlights(chart), sources


def _cell_map(chart: dict[str, Any]) -> dict[tuple[str, str], dict]:
    out: dict[tuple[str, str], dict] = {}
    for cell in chart.get("cells") or []:
        out[(feature_key(cell), cell["column_id"])] = cell
    return out


def _hls_for(chart: dict[str, Any], cell: dict | None) -> list[dict[str, str]]:
    base = list(chart.get("highlights") or [])
    if cell:
        base.extend(cell.get("highlights") or [])
    return base


def _cite(cell: dict) -> str:
    if cell.get("cite"):
        return str(cell["cite"])
    para = cell.get("desc_para") or ""
    if para:
        return f"说明书 [{para}]"
    return ""


def _para_tag(cell: dict) -> str:
    para = str(cell.get("desc_para") or "").strip()
    if para:
        return f"[{para}]"
    cite = _cite(cell)
    if "【" in cite:
        return cite
    if "[" in cite and "]" in cite:
        start = cite.find("[")
        end = cite.find("]", start)
        if end > start:
            return cite[start : end + 1]
    return ""


def _clip_needles_for(chart: dict[str, Any], feat: dict, cell: dict) -> list[str]:
    feat_text = str(feat.get("text") or "")
    related = []
    for item in _hls_for(chart, cell):
        claim = str(item.get("claim") or "")
        evid = str(item.get("evidence") or "")
        if claim and claim in feat_text:
            related.append(item)
        elif evid and evid in feat_text:
            related.append(item)
    return clip_needles(cell, related)


def _quote_preview(chart: dict[str, Any], feat: dict, cell: dict) -> str:
    quote = cell.get("quote") or ""
    if not quote:
        return ""
    clipped = clip_quote(quote, _clip_needles_for(chart, feat, cell))
    tag = _para_tag(cell)
    if tag and not clipped.startswith(tag):
        return f"{tag} {clipped}"
    return clipped


def _pending(chart: dict[str, Any]) -> list[str]:
    cmap = _cell_map(chart)
    pending: list[str] = []
    for feat in chart.get("features") or []:
        fid = feature_key(feat)
        for col in chart.get("columns") or []:
            cell = cmap.get((fid, col["id"]))
            if cell is None or cell.get("review_required"):
                reason = (cell or {}).get("review_reason") or "缺格"
                pending.append(f"{fid} × {col['id']}（{reason}）")
    if not chart.get("columns"):
        pending.append("缺少对照对象，待核")
    return pending


def _paint_md(text: str, highlights: list[dict[str, str]], *, side: str) -> str:
    parts = []
    for chunk, hid in paint_runs(text, highlights, side=side):
        parts.append(f"**{chunk}**" if hid else chunk)
    return "".join(parts) or text


def _md_cell(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ")


def render_chart_md(chart: dict[str, Any]) -> str:
    scene = SCENE_ZH.get(chart["scene"], chart["scene"])
    left = (chart.get("left") or {}).get("pub_number") or "（未标公开号）"
    cols = chart.get("columns") or []
    pending = _pending(chart)
    cmap = _cell_map(chart)
    hls = chart.get("highlights") or []
    lines = [
        f"# 权利要求对照表 · {scene}",
        "",
        f"> {DISCLAIMER}",
        "",
        "预览用。**给人看、给人传的主文件是同目录 `对照表-{场景}-{时间戳}.html`**（对照表 / 总览 / 权项读法 / 场景页 / 图例）。",
        "",
        f"- **场景**：{scene}（`{chart['scene']}`）",
        f"- **左列专利**：{left}",
        "",
        "## 覆盖总览",
        "",
    ]
    head = ["特征", "权要原文"] + [c["label"] or c["id"] for c in cols]
    lines.append("| " + " | ".join(head) + " |")
    lines.append("| " + " | ".join(["---"] * len(head)) + " |")
    for feat in chart.get("features") or []:
        fid = feature_key(feat)
        bits = [fid, _md_cell(feat.get("text") or "")]
        for col in cols:
            cell = cmap.get((fid, col["id"])) or {}
            bits.append(f"{strength_label(cell.get('strength'))} · {cell.get('verification', '未核')}")
        lines.append("| " + " | ".join(bits) + " |")
    lines.extend(["", "## 待核清单", ""])
    if pending:
        for item in pending:
            lines.append(f"- {item}")
    else:
        lines.append("- 无（仍须人审，不得视为结论）")
    if hls:
        lines.extend(["", "## 同色图例", ""])
        for h in hls:
            lines.append(
                f"- **{h['id']}** {h.get('label') or ''}：权要「{h.get('claim') or ''}」↔ 对照「{h.get('evidence') or ''}」"
            )
    return "\n".join(lines).rstrip() + "\n"


def repo_meta(offline: bool) -> dict[str, Any]:
    meta: dict[str, Any] = {"url": f"https://github.com/{REPO_SLUG}", "stars": None}
    if offline:
        return meta
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO_SLUG}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "patent-chart"},
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            meta["stars"] = int(json.load(resp).get("stargazers_count"))
    except Exception:
        pass
    return meta


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _reader_dir(path_text: str, root: Path) -> Path | None:
    if not path_text:
        return None
    p = Path(path_text)
    if not p.is_absolute():
        p = (root / path_text).resolve()
    if p.is_dir():
        return p
    return p.parent if p.is_file() else None


def _description(reader: Path | None, pub: str) -> dict[str, str]:
    if not reader or not pub:
        return {}
    try:
        data = _read_json(reader / "description_paragraphs.json")
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or str(data.get("pub_number") or "").strip().upper() != pub.upper():
        return {}
    raw = data.get("paragraphs")
    if not isinstance(raw, dict):
        return {}
    return {
        n: text for n, text in raw.items()
        if re.fullmatch(r"\d{4}", n) and isinstance(text, str) and text.strip()
    }


def _find_reader_by_pub(pub: str, root: Path) -> Path | None:
    """columns.path 漏填时，按公开号找回 outputs/patent_reader 里的说明书段落。"""
    key = str(pub or "").strip()
    if not key:
        return None
    base = root / "outputs" / "patent_reader"
    if not base.is_dir():
        return None
    hits: list[Path] = []
    for folder in base.iterdir():
        if not folder.is_dir():
            continue
        if _description(folder, key):
            hits.append(folder)
    if not hits:
        return None
    return max(hits, key=lambda item: item.stat().st_mtime)


def resolve_reader(col: dict[str, Any], intake_right: dict[str, Any], root: Path) -> Path | None:
    path_text = str(col.get("path") or intake_right.get("path") or "").strip()
    if path_text:
        return _reader_dir(path_text, root)
    return _find_reader_by_pub(str(col.get("pub_number") or ""), root)


def _reader_sources(columns: list[dict], session: Path | None) -> ReaderSources:
    root = repo_root()
    right = {r.get("pub_number"): r for r in _intake_of(session).get("right") or [] if isinstance(r, dict)}
    result = {}
    for col in columns:
        if col["kind"] == "patent":
            pub = col["pub_number"]
            reader = resolve_reader(col, right.get(pub, {}), root)
            paragraphs = _description(reader, pub)
            result[col["id"]] = (reader if paragraphs else None, paragraphs)
    return result


def chart_warnings(chart: dict[str, Any]) -> list[str]:
    notes: list[str] = []
    if not chart.get("columns"):
        notes.append("NO_COLUMNS:缺少对照对象，待核")
    unverified = [f"{feature_key(c)}/{c['column_id']}" for c in chart.get("cells") or [] if c["strength"] == "待核"]
    if unverified:
        notes.append("UNVERIFIED:" + ",".join(unverified[:12]) + ("…" if len(unverified) > 12 else ""))
    empty = [
        f"{feature_key(cell)}/{cell.get('column_id')}"
        for cell in chart.get("cells") or []
        if cell.get("strength") in ("强", "中", "弱") and not str(cell.get("analysis") or "").strip()
    ]
    if empty:
        notes.append("EMPTY_ANALYSIS:" + ",".join(empty[:12]) + ("…" if len(empty) > 12 else ""))
    missing_path = [
        str(col.get("id") or col.get("pub_number") or "")
        for col in chart.get("columns") or []
        if (col.get("kind") or SCENE_KIND.get(chart.get("scene") or "", "patent")) == "patent"
        and not str(col.get("path") or "").strip()
    ]
    if missing_path:
        notes.append("MISSING_PATH:" + ",".join(missing_path) + "（将按公开号回找 patent_reader）")
    return notes


def _title_from_claims(reader: Path | None) -> str:
    if not reader or not (reader / "claim_tree.json").exists():
        return ""
    nodes = _read_json(reader / "claim_tree.json").get("nodes") or []
    if not nodes:
        return ""
    head = tidy_cjk_wrap(str(nodes[0].get("text_preview") or "")).split("，")[0]
    return head[2:] if head.startswith("一种") else head


def _load_reader_tree(features_path: str, root: Path) -> dict[str, Any]:
    reader = _reader_dir(features_path, root)
    if not reader or not (reader / "claim_tree.json").exists():
        return {}
    return _read_json(reader / "claim_tree.json")


def _clean_para(text: str) -> tuple[str, str, str]:
    lines = [ln.strip() for ln in (text or "").split("\n") if ln.strip()]
    before = after = ""
    if len(lines) > 1 and lines[-1] in SECTION_HEADS:
        after = lines.pop()
    if len(lines) > 1 and lines[0] in SECTION_HEADS:
        before = lines.pop(0)
    body = tidy_cjk_wrap("\n".join(lines))
    body = _NON_ASCII_NL.sub("", body).replace("\n", " ")
    return before, body, after


def _cited_source(raw: dict[str, str], cited: set[str], meta: dict) -> dict | None:
    if not raw or not cited:
        return None
    keys = sorted(raw.keys())
    index = {k: i for i, k in enumerate(keys)}
    keep: dict[str, int] = {}
    for num in cited:
        if num not in index:
            continue
        i = index[num]
        keep[num] = 1
        for j in (i - 1, i + 1):
            if 0 <= j < len(keys):
                keep.setdefault(keys[j], 0)
    paras = []
    for num in sorted(keep):
        before, body, after = _clean_para(raw[num])
        item: dict = {"n": num, "t": body, "c": keep[num]}
        if before:
            item["hb"] = before
        if after:
            item["ha"] = after
        paras.append(item)
    if not paras:
        return None
    return {**meta, "kind": "patent", "total": len(keys), "paras": paras}


def _excerpt_source(col: dict, cells: list[dict], meta: dict) -> dict | None:
    paras = []
    seen: set[str] = set()
    for cell in cells:
        quote = str(cell.get("quote") or "").strip()
        if not quote or quote in seen:
            continue
        seen.add(quote)
        loc = str(cell.get("cite") or cell.get("desc_para") or f"摘录{len(paras) + 1}")
        paras.append({"n": str(len(paras) + 1), "t": quote, "c": 1, "loc": loc})
    if not paras:
        return None
    return {**meta, "kind": "excerpt", "total": len(paras), "paras": paras}


def _analysis_rows(text: str) -> list[dict[str, str]]:
    rows = []
    for line in (text or "").split("\n"):
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^(对应|差别|依据|覆盖|未记载|备注)[：:]\s*(.*)$", line)
        rows.append({"k": m.group(1), "v": m.group(2)} if m else {"k": "", "v": line})
    return rows


def _chain(no: int, parent_of: dict[int, int | None]) -> list[int]:
    chain = [no]
    while parent_of.get(chain[0]) and parent_of[chain[0]] not in chain:
        chain.insert(0, parent_of[chain[0]])
    return chain


def _intake_of(session: Path | None) -> dict:
    if not session or not (session / "intake.json").exists():
        return {}
    try:
        data = _read_json(session / "intake.json")
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def build_view_data(
    chart: dict[str, Any],
    *,
    session: Path | None = None,
    repo: dict | None = None,
    generated: str | None = None,
    readers: ReaderSources | None = None,
) -> dict[str, Any]:
    if readers is None:
        chart, readers = _prepare_chart(chart, session)
    root = repo_root()
    intake = _intake_of(session)
    left = chart.get("left") or {}
    left_pub = left.get("pub_number") or ""
    left_title = left.get("title") or _title_from_claims(_reader_dir(left.get("features_path") or "", root))
    if not left_title:
        left_title = "未公开方案" if not left_pub else ""
    feat_by_id = {feature_key(f): f for f in chart.get("features") or []}
    cells: dict[str, dict] = {}
    cited: dict[str, set[str]] = {}
    cells_by_col: dict[str, list[dict]] = {}
    for cell in chart.get("cells") or []:
        feat = feat_by_id.get(feature_key(cell)) or {}
        quote = cell.get("quote") or ""
        clip = clip_quote(quote, _clip_needles_for(chart, feat, cell)) if quote else ""
        paras = _paragraph_numbers(cell) if cell["column_id"] in readers else []
        cited.setdefault(cell["column_id"], set()).update(paras)
        cells_by_col.setdefault(cell["column_id"], []).append(cell)
        cells[f"{feature_key(cell)}|{cell['column_id']}"] = {
            "s": cell["strength"],
            "verification": cell["verification"],
            "review_reason": cell["review_reason"],
            "risk": cell.get("risk") or "",
            "review": bool(cell.get("review_required")),
            "quote": quote,
            "clip": clip if clip != quote else "",
            "ana": _analysis_rows(cell.get("analysis") or ""),
            "cov": cell.get("covered") or [],
            "miss": cell.get("missing") or [],
            "cite": _cite(cell),
            "paras": paras,
            "url": cell.get("source_url") or "",
        }

    right_by_pub = {str(r.get("pub_number") or ""): r for r in intake.get("right") or []}
    docs, sources = [], {}
    for col in chart.get("columns") or []:
        r = right_by_pub.get(col.get("pub_number") or "", {})
        kind = col.get("kind") or r.get("kind") or SCENE_KIND.get(chart.get("scene") or "", "patent")
        reader, paragraphs = readers.get(col["id"], (None, {}))
        pub = col.get("pub_number") or col.get("label") or col["id"]
        title = _title_from_claims(reader) if kind == "patent" else (col.get("label") or "")
        if str(title).strip() == str(pub).strip():
            title = ""
        doc = {
            "id": col["id"],
            "kind": kind,
            "pub": pub,
            "title": title,
            "url": col.get("source_url") or r.get("url") or "",
        }
        docs.append(doc)
        meta = {"pub": doc["pub"], "title": doc["title"]}
        src = _cited_source(paragraphs, cited.get(col["id"], set()), meta)
        if not src:
            src = _excerpt_source(col, cells_by_col.get(col["id"], []), meta)
        if src:
            sources[col["id"]] = src

    features = [
        {"id": feature_key(f), "claim": int(f.get("claim_no") or 0), "text": f.get("text") or "",
         "feature_id": f["feature_id"], "qualified_id": f.get("qualified_id")}
        for f in chart.get("features") or []
    ]
    tree = chart.get("claim_tree") or {}
    if not (tree.get("nodes") or []):
        tree = _normalize_claim_tree(
            {"claim_tree": _load_reader_tree(left.get("features_path") or "", root)},
            chart.get("features") or [],
        )
    nodes = tree.get("nodes") or []
    parent_of = {int(n["number"]): (int(n["parent"]) if n.get("parent") else None) for n in nodes}
    independent = {int(n["number"]): bool(n.get("is_independent")) for n in nodes}
    by_claim: dict[int, list[str]] = {}
    for f in features:
        by_claim.setdefault(f["claim"], []).append(f["id"])
    claims = []
    for no in sorted(by_claim):
        chain = [c for c in _chain(no, parent_of) if c in by_claim]
        claims.append(
            {
                "no": no,
                "ind": independent.get(no, parent_of.get(no) is None),
                "parent": parent_of.get(no),
                "fids": by_claim[no],
                "chain": chain,
                "chain_fids": [fid for c in chain for fid in by_claim[c]],
            }
        )

    concepts = []
    for i, h in enumerate(chart.get("highlights") or []):
        bg, fg = CONCEPT_PALETTE[i % len(CONCEPT_PALETTE)]
        concepts.append(
            {
                "id": h["id"],
                "claim": h.get("claim") or "",
                "evidence": h.get("evidence") or "",
                "bg": h.get("bg") or bg,
                "fg": h.get("fg") or fg,
            }
        )

    scene = chart.get("scene") or "patentability"
    folder = session or Path(".")
    return {
        "meta": {
            "scene": scene,
            "scene_zh": SCENE_ZH.get(scene, scene),
            "scene_file": SCENE_FILE.get(scene, "对照"),
            "session": folder.name,
            "case": folder.parent.name if folder.parent.name else folder.name,
            "generated": generated or datetime.now().strftime("%Y-%m-%d %H:%M"),
            "left": {"pub": left_pub or "未公开方案", "title": left_title},
            "disclaimer": (chart.get("disclaimer") or DISCLAIMER).replace("**", ""),
            "notes": intake.get("notes") or "",
            "features_path": left.get("features_path") or "",
            "repo": repo or {"url": f"https://github.com/{REPO_SLUG}", "stars": None},
        },
        "docs": docs,
        "claims": claims,
        "features": features,
        "cells": cells,
        "concepts": concepts,
        "sources": sources,
        "rejections": chart.get("rejections") or [],
    }


def noscript_html(data: dict) -> str:
    esc = html.escape
    docs = data["docs"]
    feats = {f["id"]: f for f in data["features"]}
    rows = []
    for cl in data["claims"]:
        rows.append(f'<tr><th colspan="{2 + len(docs)}">权利要求 {cl["no"]}</th></tr>')
        for fid in cl["fids"]:
            tds = []
            for d in docs:
                c = data["cells"].get(fid + "|" + d["id"]) or {}
                tds.append(
                    f'<td>{strength_label(c.get("s"))} · {esc(c.get("verification", "未核"))} '
                    f'{esc(c.get("review_reason", ""))} {esc(c.get("cite", ""))}</td>'
                )
            rows.append(f"<tr><td>{esc(fid)}</td><td>{esc(feats[fid]['text'])}</td>{''.join(tds)}</tr>")
    head = "".join(f"<th>{esc(d['id'])} {esc(d['pub'])}</th>" for d in docs)
    missing = "" if docs else "<p>缺少对照对象，待核。</p>"
    return (
        '<div class="nojs"><p>浏览器未启用脚本，下面只显示核验状态、覆盖强弱与出处。待核不等于未披露，不能据此排除候选。</p>'
        f'{missing}<p>{esc(data["meta"]["disclaimer"])}</p>'
        f'<table><thead><tr><th>特征</th><th>权要原文</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
    )


def render_html(data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/").replace("<!--", "<\\!--")
    meta = data["meta"]
    out = (HTML_DIR / "chart_view.html").read_text(encoding="utf-8-sig")
    title_left = meta["left"]["pub"]
    out = out.replace("__DOC_TITLE__", html.escape(f"对照表 · {meta['scene_zh']} · {title_left}"))
    out = out.replace("/*__CSS__*/", (HTML_DIR / "chart_view.css").read_text(encoding="utf-8-sig"))
    out = out.replace("<!--__NOSCRIPT__-->", noscript_html(data))
    out = out.replace("/*__CHART_DATA__*/", payload)
    out = out.replace("/*__JS__*/", (HTML_DIR / "chart_view.js").read_text(encoding="utf-8-sig"))
    return out


def write_chart_bundle(
    raw: dict[str, Any],
    *,
    output_dir: Path | None = None,
    case_id: str = "chart",
    into: Path | None = None,
    repo: dict | None = None,
    offline: bool = True,
) -> dict[str, Path]:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    if into:
        folder = Path(into)
        folder.mkdir(parents=True, exist_ok=True)
    else:
        folder = (output_dir or default_output_dir()) / f"{case_id}_{stamp}"
        folder.mkdir(parents=True, exist_ok=True)
    stamp = _file_stamp(folder, stamp)
    chart, readers = _prepare_chart(raw, folder)
    if chart.get("doc_id") == "claims" and case_id != "chart" and chart["case_id"] != case_id:
        raise ValueError("case_id 与本案权利要求 qualified_id 冲突")
    json_path = folder / "chart.json"
    json_path.write_text(json.dumps(chart, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    view = build_view_data(
        chart,
        session=folder,
        readers=readers,
        repo=repo or repo_meta(offline),
        generated=datetime.now().strftime("%Y-%m-%d %H:%M"),
    )
    html_path = folder / chart_html_name(chart, stamp)
    html_path.write_text(render_html(view), encoding="utf-8")
    return {"dir": folder, "html": html_path, "json": json_path}


def _load(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in {".yaml", ".yml"}:
        raise ValueError("请传入 JSON（chart.json 或 Agent 打分对象），不要把 yaml 再喂给本脚本")
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("JSON 须为对象")
    return data


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="写出对照表 html + json")
    ap.add_argument("--json", required=True, help="chart JSON")
    ap.add_argument("--output-dir", help="默认 outputs/patent-chart")
    ap.add_argument("--case-id", default="chart")
    ap.add_argument("--into", help="写入该会话目录（与 intake.json 同层）")
    ap.add_argument("--offline", action="store_true", help="不请求 GitHub，页面只显示仓库链接")
    args = ap.parse_args(argv)
    try:
        raw = _load(Path(args.json))
        if args.into:
            dest = Path(args.into) / "chart.json"
            if dest.exists() and dest.samefile(args.json):
                raise ValueError("请另选会话目录，不得覆盖输入原件")
        repo = repo_meta(args.offline)
        paths = write_chart_bundle(
            raw,
            output_dir=Path(args.output_dir) if args.output_dir else None,
            case_id=args.case_id,
            into=Path(args.into) if args.into else None,
            repo=repo,
            offline=args.offline,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"CHART_DIR: {paths['dir']}", flush=True)
    print(f"CHART_HTML: {paths['html']}", flush=True)
    print(f"CHART_JSON: {paths['json']}", flush=True)
    print(f"SIZE_KB: {paths['html'].stat().st_size / 1024:.0f}", flush=True)
    stars = (repo or {}).get("stars") if "repo" in locals() else None
    print(f"REPO_STARS: {stars if stars is not None else '未取到'}", flush=True)
    for note in chart_warnings(_read_json(paths["json"])):
        print(note, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
