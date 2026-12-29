"""从本轮申请计划生成内部 claim_evidence.json；--check 重新读取原件，不改文件。"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml

from audit_claims import split_claims
from check_claim_support import _compact, _locate, _under, check_claim_support, source_index
from disclosure_evidence import prior_art
from evidence_ref import qualify
from stdio_utf8 import ensure_utf8_stdio


def _token(value, label: str) -> str:
    if (not isinstance(value, str) or not re.fullmatch(r"[^\W_](?:[\w.-]*[^\W_])?", value)
            or value.lower() in {"unspecified", "unknown", "待核", "未知"}):
        raise ValueError(f"{label} 须为明确的标识或版本字符串")
    return value


def _fid(value) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"F[1-9]\d*", value):
        raise ValueError(f"无效特征编号：{value}")
    return value


def _links(row: dict, allowed: dict, *, required=False) -> list[str]:
    refs = row.get("upstream", [])
    if (not isinstance(refs, list) or (required and not refs)
            or any(not isinstance(ref, str) or ref not in allowed for ref in refs)
            or len(set(refs)) != len(refs)):
        raise ValueError(f"上游标识缺失、重复或与本案版本不符：{refs}")
    return refs


def _location(base: Path, loc: dict, *, original=False) -> dict:
    if not isinstance(loc, dict) or not isinstance(loc.get("file"), str):
        raise ValueError("定位缺少 file")
    name = loc["file"]
    if Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError("定位文件须在本轮材料目录内")
    if not original and name not in ("说明书.md", "说明书附图.md"):
        raise ValueError("下游定位只允许说明书或说明书附图")
    path = _under(base.resolve(), name)
    if original and path.suffix.lower() == ".csv":
        data = path.read_bytes()
        digest, lines = hashlib.sha256(data).hexdigest(), data.decode("utf-8-sig").splitlines()
    else:
        digest, lines = source_index(path)
    if original or "sha256" in loc:
        if loc.get("sha256") != digest:
            raise ValueError(f"材料版本与 SHA-256 不符：{name}")
    _locate({**loc, "source": "ref"}, {"ref": (name, lines)})
    result = dict(file=name, sha256=digest, line=loc["line"], quote=loc["quote"])
    if name == "说明书附图.md" and not original:
        image = loc.get("image")
        if not isinstance(image, str) or not image.startswith("figures/") or f"]({image})" not in lines[loc["line"] - 1]:
            raise ValueError("附图定位须命中同一行的 figures/ 图件引用")
        asset = _under((base / "figures").resolve(), image[len("figures/"):])
        if not asset.is_relative_to(base.resolve()):
            raise ValueError("图件越出本轮目录")
        result.update(image=image, image_sha256=hashlib.sha256(asset.read_bytes()).hexdigest())
    return result


def _upstream(plan: dict, case: str) -> tuple[dict, dict]:
    """交底阶段的事实链只用于定位，提交后的正式支持仍由 claim_support 独立核对。"""
    evidence = plan.get("evidence", {})
    registered = evidence.get("prior_art", {}) if isinstance(evidence, dict) else None
    if not isinstance(registered, dict):
        raise ValueError("evidence.prior_art 须为对象")
    if "trace" not in registered:
        return {}, {}
    base = Path(plan["case_dir"]).resolve()
    draft = Path(plan["disclosure"])
    draft = _under(base, draft.name if draft.parent == Path(".") else str(draft.resolve()))
    art = prior_art(draft)
    if not art.get("note_sha256") or registered != art:
        raise ValueError("查新定位稿或交接内容已变化，请重跑材料门禁")
    trace = art["trace"]
    stamp = re.search(r"_(\d{14})$", draft.stem)
    version = stamp[1] if stamp else draft.stem
    if not isinstance(trace, dict) or trace.get("case_id") != case or trace.get("version") != version:
        raise ValueError("技术事实与交底案件或版本不符")
    _token(version, "交底版本")
    if trace.get("disclosure_sha256") != source_index(draft)[0]:
        raise ValueError("交底内容已变化，请复核技术事实")
    nodes, parents = {}, {}
    for role in ("fact", "point", "difference"):
        group = {}
        rows = trace.get(role, [])
        if not isinstance(rows, list) or (role == "fact" and not rows):
            raise ValueError(f"无效的 {role} 列表")
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("text"), str) or not row["text"].strip():
                raise ValueError(f"{role} 缺少原文或描述")
            qid = qualify(case=case, doc=role, version=version, feature=_fid(row.get("id")))
            if qid in group or row.get("qualified_id", qid) != qid:
                raise ValueError(f"重复或冲突的技术事实编号：{qid}")
            node = {"text": row["text"], "upstream": _links(row, parents, required=role != "fact")}
            if role == "fact":
                if row.get("source_role") not in ("case_material", "inventor_supplement"):
                    raise ValueError("本案事实须来自本案材料或发明人补充")
                source = _location(base, row.get("source"), original=True)
                if (base / source["file"]).resolve() in (draft, (base / art["source_note"]).resolve()):
                    raise ValueError("交底或定位稿本身不是上游原始材料")
                node.update(source_role=row["source_role"], source=source)
            if role == "difference":
                if not art["d1"]:
                    raise ValueError("未锁定 D1，不能登记为区别特征")
                node.update(d1=art["d1"], level=art["level"], use=art["use"])
            group[qid] = node
        nodes.update(group)
        parents = group
    context = {k: art[k] for k in ("source_note", "note_sha256", "scope", "limits", "use", "level")}
    context.update(disclosure=draft.name, disclosure_sha256=trace["disclosure_sha256"])
    return nodes, context


def build_index(root: Path) -> dict:
    root = root.resolve()
    raw_plan = (root / "application_plan.yaml").read_bytes()
    plan = yaml.safe_load(raw_plan.decode("utf-8-sig"))
    if not isinstance(plan, dict):
        raise ValueError("申请计划须为对象")
    case = _token(plan.get("case_id"), "case_id")
    version = _token(plan.get("claim_version"), "claim_version")
    claims = (root / "权利要求书.md").read_bytes()
    review = check_claim_support(root, claims.decode("utf-8-sig"))
    errors = [item for item in review.findings if item.level == "ERROR"]
    if errors:
        raise ValueError(f"权要来源核对未通过：{errors[0].code} {errors[0].message}")
    nodes, context = _upstream(plan, case)
    support = plan["claim_support"]
    features, combinations = [], []
    for group in ("independent", "dependents"):
        for claim in plan["claim_tree"].get(group, []):
            number = claim["id"]
            for row in claim["features"]:
                fid = _fid(row["id"])
                qid = qualify(case=case, doc="claims", version=version, claim=number, feature=fid)
                if row.get("qualified_id", qid) != qid:
                    raise ValueError(f"权项、版本或特征标识不一致：{qid}")
                locations = row.get("locations", [])
                if not isinstance(locations, list):
                    raise ValueError(f"{qid} 的 locations 须为数组")
                features.append(dict(qualified_id=qid, claim_no=number, feature_id=fid,
                                     text=row["text"], refs=row["refs"], support=row["status"],
                                     upstream=_links(row, nodes),
                                     locations=[_location(root, loc) for loc in locations]))
            if claim.get("combination"):
                combinations.append(dict(claim_no=number, refers=claim.get("refers", []),
                                         combination=claim["combination"]))
    return dict(case_id=case, version=version, stage=support["stage"], checks_passed=True,
                claims_sha256=hashlib.sha256(claims).hexdigest(), plan_sha256=hashlib.sha256(raw_plan).hexdigest(),
                sources=support["sources"], context=context, nodes=nodes, features=features,
                combinations=combinations, review_required=True)


def review_links(root: Path, index_path: Path, case: str, version: str, issues: list[dict]) -> dict:
    """只读匹配待审原文与全号，不将撰写阶段的核验结论带入审稿。"""
    case, version = _token(case, "case_id"), _token(version, "version")
    index_bytes = index_path.read_bytes()
    index = json.loads(index_bytes.decode("utf-8-sig"))
    if (not isinstance(index, dict) or index.get("case_id") != case or index.get("version") != version
            or index.get("stage") not in ("pre_filing", "as_filed") or index.get("checks_passed") is not True
            or not isinstance(index.get("features"), list) or not index["features"]):
        raise ValueError("索引未通过机械核对或案件、版本不符")
    raw = (root / "draft.md").read_bytes()
    extraction = json.loads((root / "extract.json").read_text(encoding="utf-8-sig"))
    if (not isinstance(extraction, dict) or extraction.get("kind") != "text"
            or not extraction.get("source_sha256") or index.get("claims_sha256") != extraction["source_sha256"]
            or hashlib.sha256(raw).hexdigest() != extraction.get("draft_sha256")):
        raise ValueError("待审文本或原始权要版本不符")
    bodies = dict(split_claims(raw.decode("utf-8-sig")))
    available = {}
    for i, row in enumerate(index["features"]):
        if not isinstance(row, dict) or type(row.get("claim_no")) is not int:
            raise ValueError("特征缺权号")
        number = row["claim_no"]
        qid = qualify(case=case, doc="claims", version=version, claim=number, feature=_fid(row.get("feature_id")))
        text = row.get("text")
        if (qid != row.get("qualified_id") or qid in available or not isinstance(text, str)
                or not text.strip() or _compact(text) not in _compact(bodies.get(number, ""))):
            raise ValueError(f"特征与来稿原文不符：{qid}")
        available[qid] = i
    links = {}
    for issue in issues:
        ids = issue.get("features", [])
        if not isinstance(ids, list):
            raise ValueError("审稿 features 必须为数组")
        for qid in ids:
            if not isinstance(qid, str) or qid not in available:
                raise ValueError(f"未知或未限定案件和版本的审稿特征：{qid}")
            links[qid] = f"/features/{available[qid]}"
    return {"case_id": case, "version": version, "pointers": links, "review_required": True,
            "index_sha256": hashlib.sha256(index_bytes).hexdigest()}


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    dest = args.dir / "claim_evidence.json"
    try:
        data = build_index(args.dir)
        if args.check:
            if json.loads(dest.read_text(encoding="utf-8-sig")) != data:
                raise ValueError("索引与本轮材料不一致，请复核后重建")
        else:
            if dest.is_symlink():
                raise ValueError("拒绝写入链接文件")
            dest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        linked = sum(bool(f["upstream"]) for f in data["features"])
        print(f"CLAIM_TRACE: ok=1 linked={linked}/{len(data['features'])} review_required=1 path={dest}")
        return 0
    except (KeyError, TypeError, ValueError, OSError, yaml.YAMLError) as exc:
        print(f"CLAIM_TRACE: ok=0 不可沿用已有索引：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
