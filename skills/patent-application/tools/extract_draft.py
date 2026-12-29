#!/usr/bin/env python
"""把申请稿转成可审 Markdown。默认只读，不改原件。

用法：
  python tools/extract_draft.py --input 申请稿.docx --out-dir outputs/patent-application/review/案_时间戳
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from zipfile import BadZipFile

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from stdio_utf8 import ensure_utf8_stdio
from audit_claims import split_claims

CLAIM_HEAD = re.compile(r"(?m)^(?:#{1,3}\s*)?(?:权利要求书|权\s*利\s*要\s*求)\s*$")
SPEC_HEAD = re.compile(r"(?m)^(?:#{1,3}\s*)?(?:说明书)(?!摘要|附图)\s*$")
ABSTRACT_HEAD = re.compile(r"(?m)^(?:#{1,3}\s*)?(?:说明书摘要|摘要)\s*$")
FIG_HEAD = re.compile(r"(?m)^(?:#{1,3}\s*)?(?:说明书附图|附图说明)\s*$")


def read_text(path: Path, *, data: bytes | None = None) -> tuple[str, str]:
    suffix = path.suffix.lower()
    if data is None:
        data = path.read_bytes()
    if suffix in {".md", ".txt"}:
        return data.decode("utf-8-sig"), "text"
    if suffix == ".docx":
        from docx import Document
        from docx.oxml.ns import qn
        from docx.opc.exceptions import PackageNotFoundError
        from lxml.etree import XMLSyntaxError

        try:
            body = Document(io.BytesIO(data)).element.body
            lines = ["".join(t.text or "" for t in p.iter(qn("w:t"))) for p in body.iter(qn("w:p"))]
        except (BadZipFile, KeyError, PackageNotFoundError, XMLSyntaxError) as exc:
            raise ValueError("DOCX 正文不可读") from exc
        return "\n".join(lines), "docx"
    if suffix == ".pdf":
        try:
            import fitz
        except ImportError as exc:
            raise ValueError(
                "PDF 需要 pymupdf。可先 pip install -r skills/patent-disclosure/tools/requirements-pdf.txt，或改提供 Word / Markdown。"
            ) from exc
        doc = fitz.open(path)
        pages = []
        for index, page in enumerate(doc, start=1):
            text = (page.get_text("text") or "").strip()
            pages.append(f"<!-- page {index} -->\n{text}")
        return "\n\n".join(pages), "pdf"
    raise ValueError("仅支持 Markdown、TXT、DOCX、PDF")


def _section(text: str, start: re.Pattern[str], stops: list[re.Pattern[str]]) -> str:
    match = start.search(text)
    if not match:
        return ""
    begin = match.end()
    end = len(text)
    for stop in stops:
        found = stop.search(text, begin)
        if found:
            end = min(end, found.start())
    return text[begin:end].strip()


def split_sections(text: str) -> dict[str, str]:
    claims = _section(text, CLAIM_HEAD, [SPEC_HEAD, ABSTRACT_HEAD, FIG_HEAD])
    spec = _section(text, SPEC_HEAD, [ABSTRACT_HEAD, FIG_HEAD, CLAIM_HEAD])
    abstract = _section(text, ABSTRACT_HEAD, [FIG_HEAD, CLAIM_HEAD, SPEC_HEAD])
    figures = _section(text, FIG_HEAD, [CLAIM_HEAD, SPEC_HEAD, ABSTRACT_HEAD])
    if not claims:
        parsed = split_claims(text)
        if parsed:
            claims = "\n\n".join(f"{number}. {body}" for number, body in parsed)
    return {
        "claims": claims,
        "specification": spec,
        "abstract": abstract,
        "figures": figures,
        "full": text,
    }


def extract(path: Path, out_dir: Path) -> dict:
    # 分件稿与提取结果可能同名；也不能让上轮的材料记录参与本轮审稿。
    if out_dir.is_dir():
        source = path.resolve()
        for item in out_dir.iterdir():
            if item.name != "input.md" or item.resolve() != source:
                raise ValueError("请另建空的审稿目录，不得复用原稿、申请产出或上轮审稿目录")
    original = path.read_bytes()
    text, kind = read_text(path, data=original)
    sections = split_sections(text)
    claims = split_claims(sections["claims"] or text)
    out_dir.mkdir(parents=True, exist_ok=True)
    draft_md = out_dir / "draft.md"
    claims_md = out_dir / "权利要求书.md"
    spec_md = out_dir / "说明书.md"
    draft_md.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    if sections["claims"]:
        claims_md.write_text(sections["claims"].rstrip() + "\n", encoding="utf-8")
    elif claims:
        claims_md.write_text(
            "\n\n".join(f"{number}. {body}" for number, body in claims) + "\n",
            encoding="utf-8",
        )
    if sections["specification"]:
        spec_md.write_text(sections["specification"].rstrip() + "\n", encoding="utf-8")
    payload = {
        "source": str(path),
        "kind": kind,
        "claim_count": len(claims),
        "has_specification": bool(sections["specification"]),
        "has_abstract": bool(sections["abstract"]),
        "draft": str(draft_md),
        "claims_path": str(claims_md) if claims_md.is_file() else "",
        "specification_path": str(spec_md) if spec_md.is_file() else "",
    }
    if kind == "text":
        payload["source_sha256"] = hashlib.sha256(original).hexdigest()
        payload["draft_sha256"] = hashlib.sha256(draft_md.read_bytes()).hexdigest()
    (out_dir / "extract.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", "-i", required=True, type=Path)
    parser.add_argument("--out-dir", "-o", required=True, type=Path)
    args = parser.parse_args()
    source = args.input.expanduser().resolve()
    if not source.is_file():
        print("REVIEW_EXTRACT: ok=0")
        print(f"文件不存在：{source}", file=sys.stderr)
        return 1
    try:
        payload = extract(source, args.out_dir.expanduser().resolve())
    except ValueError as exc:
        print("REVIEW_EXTRACT: ok=0")
        print(str(exc), file=sys.stderr)
        return 1
    print(
        f"REVIEW_EXTRACT: ok=1 claims={payload['claim_count']} "
        f"spec={1 if payload['has_specification'] else 0} kind={payload['kind']}"
    )
    print(f"REVIEW_DIR: {args.out_dir.expanduser().resolve()}")
    return 0 if payload["claim_count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
