"""一张表只对应一个左侧文本；本地 F 号不是跨权、跨版本的键。"""
from __future__ import annotations

import re


def feature_key(row: dict) -> str:
    return row.get("qualified_id") or row["feature_id"]


def _part(row: dict, key: str) -> str:
    value = row.get(key)
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{key} 须为字符串")
    return value.strip()


def _check_scope(scope: tuple[str, str, str], row: dict) -> None:
    case, doc, version = scope
    for expected, fields in ((case, ("case_id", "evidence_case")), (doc, ("doc_id", "evidence_doc")),
                             (version, ("version", "evidence_version"))):
        for field in fields:
            if _part(row, field) not in ("", expected):
                raise ValueError(f"{field} 与 qualified_id 冲突：{expected}")
    pub = _part(row, "pub_number")
    if pub and (doc == "publication" or re.fullmatch(r"[A-Z]{2}\d+[A-Z]\d?", case)):
        if re.sub(r"\s", "", pub).upper() != case.upper():
            raise ValueError("左列公开号与 qualified_id 冲突")


def _check_claim(row: dict, number: int) -> None:
    if row.get("claim_no") is not None and str(row["claim_no"]) != str(number):
        raise ValueError(f"claim_no 与特征引用冲突：权 {number}")


class FeatureIndex:
    """解析左列、格子和驳回点，所有显式标识必须一致，绝不回退错配的全号。"""

    def __init__(self, raw: dict, intake: dict | None = None):
        self.scope = None
        self.rows = {}
        self.local = {}
        for row in raw.get("features") or []:
            if not isinstance(row, dict):
                raise ValueError("features 元素须为对象")
            fid = _part(row, "feature_id")
            qid = _part(row, "qualified_id")
            if not re.fullmatch(r"[\w.-]+", fid):
                raise ValueError(f"无效 feature_id：{fid}")
            identity = {"feature_id": fid, "claim_no": row.get("claim_no")}
            if qid:
                match = re.fullmatch(r"([\w.-]+):([\w.-]+):([\w.-]+):C([1-9]\d*):(F[\w.-]+)(?::P\d{4})?", qid)
                if not match or match[5] != fid:
                    raise ValueError(f"qualified_id 与 feature_id 不符或格式错误：{qid}")
                scope = match.groups()[:3]
                if self.scope and self.scope != scope:
                    raise ValueError("左列 qualified_id 混用案件、文献或版本，请分表")
                self.scope = scope
                _check_scope(scope, row)
                number = int(match[4])
                _check_claim(row, number)
                identity.update(qualified_id=qid, claim_no=number)
            key = feature_key(identity)
            group = self.local.setdefault(fid, [])
            if key in self.rows or any(not qid or not r.get("qualified_id")
                                      or r["claim_no"] == identity["claim_no"] for r in group):
                raise ValueError(f"重复特征：{key}")
            group.append(identity)
            self.rows[key] = identity
        if self.scope:
            for obj in (raw, intake or {}):
                left = obj.get("left") or {}
                if not isinstance(left, dict):
                    raise ValueError("left 须为对象")
                _check_scope(self.scope, left)
                # 公开文本的会话目录名可以是委托案别名，不是文献号。
                if obj is not raw and self.scope[1] != "claims":
                    obj = {k: v for k, v in obj.items() if k != "case_id"}
                _check_scope(self.scope, obj)

    def resolve(self, ref: dict) -> dict:
        fid = _part(ref, "feature_id")
        qid = _part(ref, "qualified_id")
        if qid:
            row = self.rows.get(qid)
            if not row or (fid and fid != row["feature_id"]):
                raise ValueError(f"qualified_id 不存在或与 feature_id 冲突：{qid}")
        else:
            group = self.local.get(fid, [])
            if len(group) != 1:
                raise ValueError(f"{fid} 不存在或有歧义，须指定 qualified_id")
            row = group[0]
        if self.scope:
            _check_scope(self.scope, {k: v for k, v in ref.items() if k != "pub_number"})
        if row["claim_no"] is not None:
            _check_claim(ref, row["claim_no"])
        return row

    def rejection(self, item: dict) -> dict:
        def ids(key: str) -> list[str]:
            values = item.get(key)
            if values is None:
                return []
            if isinstance(values, str):
                values = [values]
            if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
                raise ValueError(f"{key} 须为非空编号列表")
            return [v.strip() for v in values]

        local, full = ids("feature_ids"), ids("qualified_ids")
        if "qualified_id" in item:
            if full and full != ids("qualified_id"):
                raise ValueError("驳回点 qualified_id 与 qualified_ids 冲突")
            full = ids("qualified_id")
        if full and local and len(full) != len(local):
            raise ValueError("驳回点 feature_ids 与 qualified_ids 数量不符")
        if self.scope and not (full or local):
            raise ValueError("版本化驳回点须明确指定特征，不能默认映射全部权项")
        rows = []
        for i, value in enumerate(full or local):
            qid = value if full or ":" in value else ""
            fid = local[i] if local and local[i] != qid else ""
            rows.append(self.resolve({**item, "qualified_id": qid, "feature_id": fid}))
        result = {"feature_ids": [r["feature_id"] for r in rows]}
        if any("qualified_id" in r for r in rows):
            if not all("qualified_id" in r for r in rows):
                raise ValueError("同一驳回点不能混用有、无 qualified_id 的特征")
            result["qualified_ids"] = [r["qualified_id"] for r in rows]
        return result
