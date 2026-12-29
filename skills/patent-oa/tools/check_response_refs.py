#!/usr/bin/env python
"""核对本案同版特征、通知书和答复的原文位置，不认定技术对应或修改依据。"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from chart_refs import FeatureIndex
from compare_claims import references, split_claims
from emit_chart import normalize_chart
from stdio_utf8 import ensure_utf8_stdio


def _object(data: bytes, label: str) -> dict:
    obj = json.loads(data.decode("utf-8-sig"))
    if not isinstance(obj, dict):
        raise ValueError(f"{label} 须为 JSON 对象")
    return obj


def _rows(obj: dict, field: str) -> list[dict]:
    rows = obj.get(field)
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise ValueError(f"{field} 须为非空对象列表")
    return rows


def _text(row: dict, field: str) -> str:
    value = row.get(field)
    if not isinstance(value, str) or not value.strip() or "�" in value:
        raise ValueError(f"缺少或无效的 {field}")
    return value


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _index(evidence: dict, claims: bytes, digest: str) -> tuple[FeatureIndex, dict[str, dict]]:
    if evidence.get("stage") not in ("pre_filing", "as_filed") or evidence.get("checks_passed") is not True:
        raise ValueError("索引 stage 无效或 checks_passed 未通过")
    if evidence.get("claims_sha256") != digest:
        raise ValueError("claims_sha256 与权利要求文件原始字节不符")
    parts = split_claims(claims.decode("utf-8-sig"))
    bodies = dict(parts)
    if not parts or len(bodies) != len(parts):
        raise ValueError("权利要求未分项或权号重复")
    rows = _rows(evidence, "features")
    scope = (evidence["case_id"], "claims", evidence["version"])
    index = FeatureIndex(evidence)
    if index.scope != scope:
        raise ValueError("索引须为本案同版 claims 特征")
    result = {}
    for i, row in enumerate(rows):
        no = row.get("claim_no")
        fid = _text(row, "feature_id")
        qid = _text(row, "qualified_id")
        if (type(no) is not int or no not in bodies or not re.fullmatch(r"F[1-9]\d*", fid)
                or qid != ":".join((*scope, f"C{no}", fid))):
            raise ValueError(f"索引权号或特征标识不符：{qid}")
        if _compact(_text(row, "text")) not in _compact(bodies[no]):
            raise ValueError(f"索引原文不在所引权项：{qid}")
        result[qid] = {**row, "index_pointer": f"/features/{i}"}
    return index, result


def _locate(lines: list[str], ref: dict, kind: str) -> dict:
    line = ref.get(f"{kind}_line")
    quote = _text(ref, f"{kind}_quote")
    if type(line) is not int or not 1 <= line <= len(lines) or quote not in lines[line - 1]:
        raise ValueError(f"{kind} 原文与所指行不符：{line}")
    if lines[line - 1].find(quote) != lines[line - 1].rfind(quote):
        raise ValueError(f"{kind} 行内摘录重复，请加长摘录")
    return {"line": line, "column": lines[line - 1].index(quote) + 1, "quote": quote}


def _chart_links(raw: dict, features: dict, evidence: dict) -> dict:
    """按通知书条目和全号找格，不能把整张表的格子当成该条目的依据。"""
    if raw.get("scene") != "oa":
        raise ValueError("仅接受 scene=oa 的对照表")
    chart = normalize_chart(raw)
    for obj in (raw, raw.get("left") or {}):
        for key in ("claims_sha256", "stage"):
            if key in obj and obj[key] != evidence[key]:
                raise ValueError(f"对照表 {key} 与索引不符")
    for row in _rows(raw, "features"):
        qid = _text(row, "qualified_id")
        if qid not in features or _compact(_text(row, "text")) != _compact(features[qid]["text"]):
            raise ValueError(f"对照表特征与索引不符：{qid}")
    cells = {(c["qualified_id"], c["column_id"]): c for c in chart["cells"]}
    columns = {c["id"] for c in chart["columns"]}
    links = {}
    for rejection in chart["rejections"]:
        item = _text(rejection, "item")
        for qid in rejection.get("qualified_ids", []):
            key = (item, qid)
            if key in links:
                raise ValueError(f"重复驳回映射：{key}")
            links[key] = []
            for col in rejection["column_ids"]:
                if col not in columns:
                    raise ValueError(f"未知对照列：{col}")
                cell = cells[qid, col]
                links[key].append({k: cell[k] for k in ("column_id", "verification", "strength", "review_reason")})
    return links


def check(case_id: str, version: str, paths: dict[str, Path]) -> dict:
    for token in (case_id, version):
        if not token.strip() or token.lower() in ("unspecified", "unknown", "待核", "未知"):
            raise ValueError("须指定明确的本案标识和版本")
    data = {k: path.read_bytes() for k, path in paths.items()}
    files = {k: {"path": str(paths[k]), "sha256": hashlib.sha256(blob).hexdigest()} for k, blob in data.items()}
    evidence = _object(data["evidence"], "索引")
    refs = _object(data["refs"], "引用清单")
    for obj in (evidence, refs):
        if obj.get("case_id") != case_id or obj.get("version") != version:
            raise ValueError("索引、引用清单与指定 case_id / version 不一致")
    index, features = _index(evidence, data["claims"], files["claims"]["sha256"])
    if "as_filed" in data and (evidence["stage"] != "as_filed" or data["as_filed"] != data["claims"]):
        raise ValueError("首次提交须用 as_filed 索引，且权要与指定首次提交原件字节一致")
    for key in ("stage", "claims_sha256"):
        if key in refs and refs[key] != evidence[key]:
            raise ValueError(f"引用清单 {key} 与索引不符")
    links = _chart_links(_object(data["chart"], "对照表"), features, evidence) if "chart" in data else None
    notice = data["notice"].decode("utf-8-sig").splitlines()
    response = data["response"].decode("utf-8-sig").splitlines()
    rows = []
    for ref in _rows(refs, "references"):
        qid = _text(ref, "qualified_id")
        identity = index.resolve(ref)
        feature = features.get(qid)
        if not feature or ("text" in ref and _compact(_text(ref, "text")) != _compact(feature["text"])):
            raise ValueError(f"引用特征与索引不符：{qid}")
        purpose = _text(ref, "purpose")
        if purpose not in ("argument", "amendment"):
            raise ValueError("purpose 须为 argument 或 amendment")
        if purpose == "amendment" and "as_filed" not in data:
            raise ValueError("修改定位必须另指定 --as-filed 首次提交权利要求")
        item = _text(ref, "notice_item")
        source = _locate(notice, ref, "notice")
        if item not in source["quote"]:
            raise ValueError(f"通知书摘录不含条目编号：{item}")
        target = _locate(response, ref, "response")
        for loc in (source, target):
            numbers = references(loc["quote"])
            if numbers and identity["claim_no"] not in numbers:
                raise ValueError(f"摘录明示的权号与引用不符：{qid}")
        row = {**identity, "text": feature["text"], "purpose": purpose, "notice_item": item,
               "notice": source, "response": target, "verification": "未核", "review_required": True,
               "index_pointer": feature["index_pointer"]}
        if links is not None:
            if (item, qid) not in links:
                raise ValueError(f"驳回映射缺少 {item} × {qid}")
            row["chart_cells"] = links[item, qid]
        rows.append(row)
    return {"case_id": case_id, "version": version, "stage": evidence["stage"], "files": files,
            "references": rows, "amendment_basis_verified": False,
            "scope": "只核标识、文件与原文位置；语义、首次提交身份、支持关系及修改依据须人审。"}


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--version", required=True)
    names = ("evidence", "claims", "refs", "notice", "response", "chart", "as_filed")
    for name in names:
        parser.add_argument("--" + name.replace("_", "-"), type=Path, required=name not in ("chart", "as_filed"))
    parser.add_argument("--out", type=Path, help="仅新建，省略时输出 JSON 到标准输出")
    args = parser.parse_args(argv)
    try:
        paths = {key: getattr(args, key) for key in names if getattr(args, key)}
        result = check(args.case_id, args.version, paths)
        text = json.dumps(result, ensure_ascii=False, indent=2)
        if args.out:
            with args.out.open("x", encoding="utf-8") as stream:
                stream.write(text + "\n")
            print(f"RESPONSE_REFS: located={len(result['references'])} review_required=1")
        else:
            print(text)
    except (ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
