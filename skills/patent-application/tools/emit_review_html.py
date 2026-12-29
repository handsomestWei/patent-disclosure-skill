"""从本轮 review.json 和 draft.md 另存审稿核对页，不访问原件路径。"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from audit_claims import audit, references, split_claims
from extract_draft import ABSTRACT_HEAD, CLAIM_HEAD, FIG_HEAD, SPEC_HEAD, split_sections
from review_page import write_page
from stdio_utf8 import ensure_utf8_stdio

LEVELS = {"high": "error", "medium": "warning", "low": "low", "info": "info"}
LABELS = {
    "AS_FILED_MISSING": "缺少首次提交文件",
    "DISCLOSURE_MISSING": "缺少交底材料",
    "LOGIC_AND_TO_OR": "同时成立改为择一",
    "AMENDMENT_SCOPE": "修改依据需复核",
    "PREFERRED_VALUE_IN_CLAIM1": "独权写入优选取值",
}


def _title(claims: list[dict]) -> str:
    """取首项独权的主题名称；目录名只是内部代号，不给人当标题看。"""
    body = next((c["text"] for c in claims if not c["parents"]), "")
    subject = re.split(r"[，,；;：:。\n]|其特征", body.strip())[0].strip()
    return subject[:60] or "待审申请稿"


def _feature(value) -> str:
    """页面只显示特征号；带案件和版本的完整编号留在 review.json。"""
    return str(value).rsplit(":", 1)[-1]


def build_review_data(root: Path) -> dict:
    review = json.loads((root / "review.json").read_text(encoding="utf-8-sig"))
    meta = review["meta"]
    draft = root / "draft.md"
    source = draft.read_bytes() if draft.is_file() else b""
    digest = hashlib.sha256(source).hexdigest() if source else ""
    notes = [
        "已提供交底或研发材料" if meta.get("has_disclosure") is True else "未提供交底，不判断发明点是否遗漏",
        "已提供首次提交文件，修改依据须逐项复核" if meta.get("has_as_filed") is True else "未提供首次提交文件，未核修改依据",
    ]
    text = source.decode("utf-8-sig")
    if not text:
        notes.append("来稿正文缺失，仅展示审稿记录")
    elif meta.get("draft_sha256") and meta["draft_sha256"] != digest:
        notes.append("来稿版本不符，已停用原文联动，请重新审稿")
        text = ""
    elif not meta.get("draft_sha256"):
        notes.append("旧记录未登记来稿摘要，须核对版本")
    # 无权要标题的单独权要稿也可读；不得把后面的整份说明书带入末项。
    if CLAIM_HEAD.search(text):
        raw = split_sections(text)["claims"]
    else:
        stop = min((m.start() for p in (SPEC_HEAD, ABSTRACT_HEAD, FIG_HEAD) if (m := p.search(text))),
                   default=len(text))
        raw = text[:stop]
    claims = [dict(id=n, text=body, parents=references(body), features=[], combination=None)
              for n, body in split_claims(raw)]
    checks = []
    if claims:
        checks.append(dict(title="权项结构", level="info", text=f"解析到 {len(claims)} 项；结构检查不代表技术支持已确认。"))
        checks.extend(dict(title=f.code, level=f.level.lower(), claim=f.claim, text=f.message)
                      for f in audit(raw))
    else:
        notes.append("未能定位权项，结构检查未运行")
    checks.extend(dict(title="材料范围", level="info", text=n) for n in notes)
    issues = []
    for i in review["issues"]:
        location = str(i.get("location") or "未定位")
        match = re.search(r"权(?:利要求)?\s*(\d+)", location)
        number = int(match[1]) if match else None
        title = i.get("title") or "未命名问题"
        row = {k: str(i.get(k) or "") for k in ("excerpt", "evidence", "impact", "action", "confirmer")}
        row.update(title=LABELS.get(title, title), location=location, level=LEVELS.get(i.get("severity"), "warning"),
                   code=i.get("id"), claim=number, feature="、".join(map(_feature, i.get("features") or [])))
        if number and row["excerpt"] and not any(c["id"] == number and row["excerpt"] in c["text"] for c in claims):
            row["location"] += " · 摘录未定位"
        issues.append(row)
    name = Path(str(meta.get("draft") or "").replace("\\", "/")).name
    return dict(title=_title(claims), kind=name or "待审申请稿", design=False, external=True,
                version=f"来稿摘要 {digest[:12]}" if text else "原文未联动", stage="只读审稿",
                notes=notes, claims=claims, issues=issues, checks=checks)


def emit(root: Path, *, offline: bool = True) -> Path:
    return write_page(root, build_review_data(root), offline=offline)


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--offline", action="store_true", help="不请求 GitHub，页面只显示仓库链接")
    args = parser.parse_args()
    try:
        print(f"REVIEW_HTML: {emit(args.dir.resolve(), offline=args.offline)}")
    except Exception as exc:
        print(f"REVIEW_HTML_ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
