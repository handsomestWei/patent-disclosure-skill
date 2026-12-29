"""同一件专利的权项原文和说明书段号索引；不对段落的语义支持作判断。"""
from __future__ import annotations

import re
from typing import Any

try:
    from shared.common import before_description_heading
except ImportError:
    from ..shared.common import before_description_heading


_PUB = re.compile(r"[A-Z]{2}D?[0-9]{6,13}([A-Z][0-9]?)")
_CJK = r"\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff"
_WORD = r"[A-Za-z0-9_]"


def _compact(value: Any) -> str:
    return re.sub(r"\s+", "", str(value or "")).upper()


def publication_version(meta: dict) -> str:
    """原始公布文本无另列修订号时，完整公开号的种类码就是文本版本。"""
    match = _PUB.fullmatch(_compact(meta.get("pub_number")))
    if "version" not in meta:
        return match[1] if match else ""
    value = meta["version"]
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if not re.fullmatch(r"\w[\w.-]*", value) or value.lower() in {
        "unspecified", "unknown", "none", "null", "na", "未指定", "未知", "不明", "待定", "待核",
    }:
        return ""
    return value.upper() if re.fullmatch(r"[ABCUYS]\d?", value, re.I) else value


def _text(value: Any) -> str:
    """消除中文 OCR 断字、换行；保留英文词界、大小写、数值和标点。"""
    if not isinstance(value, str):
        return ""
    s = " ".join(value.replace("\u200b", "").split())
    return re.sub(rf"(?<=[{_CJK}]) | (?=[{_CJK}])", "", s)


def _phrase_pattern(text: str) -> re.Pattern[str]:
    phrase = _text(text)
    left = rf"(?<!{_WORD})" if re.match(_WORD, phrase) else ""
    right = rf"(?!{_WORD})" if re.search(_WORD + "$", phrase) else ""
    return re.compile(left + re.escape(phrase) + right)


class ClaimEvidence:
    """原始片段与 bundle 分别按权号取证，不能拼接不同权项、译文和原文。"""

    def __init__(
        self,
        features: dict,
        *,
        manifest: dict | None,
        claims: list | dict | None,
        raw_sections: list | None,
        description_paragraphs: dict | None,
    ):
        self.issues: list[str] = []
        self.warnings: list[str] = []
        self.claims: dict[int, dict[str, str]] = {}
        self.bound: set[tuple[int, str]] = set()
        self.pub = _compact(features.get("pub_number"))
        self.version = publication_version(features)
        self._seen_pub = self.pub
        self._seen_version = self.version
        self._bind(features, "features")

        # 两条抽取路径的 raw_sections.jsonl 行均无公开号，由同目录清单绑定。
        manifest = manifest or {}
        bundle = claims if isinstance(claims, dict) and ("claims" in claims or "manifest" in claims) else {}
        bundle_meta = bundle.get("manifest") or {}
        if not isinstance(bundle_meta, dict):
            raise ValueError("synthesis_bundle.manifest 应为 JSON 对象")
        raw_bound = self._bind(manifest, "manifest")
        bundle_bound = self._bind(bundle_meta, "bundle.manifest")
        if any(key in bundle for key in ("pub_number", "version", "kind_code")):
            bundle_bound = self._bind(bundle, "bundle")
        desc = description_paragraphs or {}
        self.desc_bound = self._bind(desc, "description_paragraphs")
        paras = desc.get("paragraphs", desc)
        self.paragraphs = {
            str(k).zfill(4): _text(v)
            for k, v in (paras.items() if isinstance(paras, dict) else ())
            if re.fullmatch(r"\d{1,4}", str(k))
        }
        # RUN 目录被复用时，摘要或解析失败不能从残留文件「恢复」权项。
        metas = (manifest, bundle_meta)
        if any(m.get("description_paragraph_count") == 0 for m in metas):
            self.paragraphs.clear()
        if any(m.get("evidence_scope") == "abstract_only" for m in metas):
            self.paragraphs.clear()
            self.warnings.append("abstract_only:未核原文")
            return
        if any(m.get("claims_parse_failed") or m.get("claim_count") == 0 for m in metas):
            self.warnings.append("no_claim_text:未核权项原文")
            return

        for row in raw_sections or []:
            if isinstance(row, dict) and row.get("kind") == "claim":
                self._add(row, raw_bound, "raw_sections")
        rows = bundle.get("claims") if bundle else claims
        if isinstance(rows, dict):
            rows = [{"number": k, "text": v} for k, v in rows.items()]
        for row in rows or []:
            if isinstance(row, dict) and row.get("kind", "claim") == "claim":
                self._add(row, bundle_bound if bundle else raw_bound, "claims")

    def _bind(self, meta: dict, label: str) -> bool:
        """不从其他文件猜测缺失的种类码；CN…A 与 CN…B、US…B1 与 B2 不可通用。"""
        pub = _compact(meta.get("pub_number"))
        version = publication_version(meta)
        if "version" in meta and not version:
            self.issues.append(f"invalid_version:{label}")
        if pub and self._seen_pub and pub != self._seen_pub:
            self.issues.append(f"pub_number_mismatch:{label}:{pub}!={self._seen_pub}")
        self._seen_pub = self._seen_pub or pub
        if version and self._seen_version and version != self._seen_version:
            self.issues.append(f"version_mismatch:{label}:{version}!={self._seen_version}")
        self._seen_version = self._seen_version or version
        match = _PUB.fullmatch(pub)
        kind = _compact(meta.get("kind_code"))
        if match:
            if kind and kind != match[1]:
                self.issues.append(f"version_mismatch:{label}:{kind}!={match[1]}")
            if re.fullmatch(r"[ABCUYS]\d?", version) and version != match[1]:
                self.issues.append(f"version_mismatch:{label}:{version}!={match[1]}")
        return bool(match and pub == self.pub and version and version == self.version)

    def _add(self, row: dict, bound: bool, source: str) -> None:
        section = re.fullmatch(r"claim_(\d+)", str(row.get("section_id", "")))
        number = str(row.get("number", section[1] if section else ""))
        if not number.isdecimal() or int(number) <= 0:
            return
        n = int(number)
        if row.get("section_id") and (not section or int(section[1]) != n):
            self.issues.append(f"claim_number_conflict:{source}:{number}:{row['section_id']}")
            return
        if any(key in row for key in ("pub_number", "version", "kind_code")):
            bound = self._bind(row, f"{source}.claim_{n}")
        # claim_tree.nodes[].text_preview 只有前 200 字，既不能证实也不能排除。
        texts = self.claims.setdefault(n, {})
        for key in ("text", "text_original"):
            body = row.get(key)
            if not isinstance(body, str):
                continue
            value = _text(before_description_heading(body))
            if not value:
                continue
            if key in texts and texts[key] != value:
                self.issues.append(f"claim_source_conflict:{source}:claim_{n}:{key}")
            texts[key] = value
            if bound:
                self.bound.add((n, key))

    def check(self, feat: dict) -> dict:
        fid, n = feat["feature_id"], feat["claim_no"]
        check = {"feature_id": fid, "claim_no": n, "claim_text": "unverified", "desc_paras": "unverified"}
        texts = self.claims.get(n)
        if not texts:
            if n and n not in self.claims and any(self.claims.values()):
                self.issues.append(f"claim_not_found:{fid}:claim_{n}")
            else:
                self.warnings.append(f"claim_text_unverified:{fid}:缺权项原文")
        elif _text(feat["text"]):
            pattern = _phrase_pattern(feat["text"])
            matches = [key for key, text in texts.items() if pattern.search(text)]
            matched = next((key for key in matches if (n, key) in self.bound), None)
            if not matches:
                self.issues.append(f"claim_text_mismatch:{fid}:claim_{n}")
                check["claim_text"] = "mismatch"
            elif not matched:
                self.warnings.append(f"claim_text_unverified:{fid}:公开号或版本未核")
            else:
                check["claim_text"] = "verified"
                check["matched_field"] = matched

        refs = feat["desc_paras"]
        if not refs:
            self.warnings.append(f"no_desc_paras:{fid}")
            check["desc_paras"] = "not_cited"
        elif not self.paragraphs:
            self.warnings.append(f"desc_paras_unverified:{fid}:缺说明书段落")
        else:
            missing = [p for p in refs if p not in self.paragraphs]
            empty = [p for p in refs if p in self.paragraphs and not self.paragraphs[p]]
            for p in missing:
                self.issues.append(f"desc_para_not_found:{fid}:{p}")
            for p in empty:
                self.warnings.append(f"desc_paras_unverified:{fid}:{p}:缺段落原文")
            if missing:
                check["desc_paras"] = "missing"
            elif not self.desc_bound:
                self.warnings.append(f"desc_paras_unverified:{fid}:公开号或版本未核")
            elif not empty:
                check["desc_paras"] = "present"
        return check
