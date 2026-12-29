#!/usr/bin/env python
"""把申请文件目录中的 Markdown 转为 Word。只用本包 md_to_docx 副本。

默认转换：权利要求书.md、说明书.md、说明书摘要.md、说明书附图.md（若存在），随后另存离线核对页。

用法：
  python tools/emit_application_docx.py --dir outputs/patent-application/{案}
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from md_to_docx import convert_md_to_docx
from check_claim_support import check_claim_support
from stdio_utf8 import ensure_utf8_stdio

DEFAULT_STEMS = ("权利要求书", "说明书", "说明书摘要", "说明书附图")

_DELIM_HITS_TOTAL = 0


class LatexDelimError(Exception):
    """行内公式写成普通括号；跳过该文件 Word，与交底 mermaid_render 硬拦截同口径。"""

    def __init__(self, path: Path, n: int) -> None:
        super().__init__(f"latex_delim hits={n} file={path.name}")
        self.path = path
        self.n = n


def _warn_bare_paren_latex(md_path: Path, text: str) -> int:
    """行内公式写成普通括号时提示 ``LATEX_DELIM:``。

    ``(M_{\\mathrm{total}})`` 这类写法 Word 会当纯文本，说明书里尤其要避免。
    返回命中数；``emit_one`` 在命中时**跳过**该文件 Word（``DOCX: ok=0 reason=latex_delim``）。
    """
    global _DELIM_HITS_TOTAL
    try:
        from latex_delimiters import find_bare_paren_latex, format_hits_report
    except ImportError:
        return 0
    hits = find_bare_paren_latex(text)
    if hits:
        _DELIM_HITS_TOTAL += len(hits)
        print(f"LATEX_DELIM_FILE: {md_path.name}", file=sys.stderr)
        print(format_hits_report(hits), file=sys.stderr)
    return len(hits)


def emit_one(md_path: Path, prefer_omml: bool = True) -> Path:
    out = md_path.with_suffix(".docx")
    text = md_path.read_text(encoding="utf-8-sig")
    if md_path.name == "权利要求书.md":
        # 直接运行导出或校验后又改稿，都要对即将写入的文本重新核对。
        review = check_claim_support(md_path.parent, text)
        errors = [f for f in review.findings if f.level == "ERROR"]
        if errors:
            for error in errors:
                print(f"{error.code} 权{error.claim or '整体'}：{error.message}", file=sys.stderr)
            raise ValueError("claim_support 权要溯源未通过，未写出本版 Word；已有同名文件不可视为本版")
    n = _warn_bare_paren_latex(md_path, text)
    if n:
        raise LatexDelimError(md_path, n)
    doc = convert_md_to_docx(text, base_dir=md_path.parent, prefer_omml=prefer_omml)
    doc.save(str(out))
    return out


def main(argv: list[str] | None = None) -> int:
    global _DELIM_HITS_TOTAL
    _DELIM_HITS_TOTAL = 0
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", required=True, type=Path)
    parser.add_argument("--offline", action="store_true", help="不请求 GitHub，核对页只显示仓库链接")
    args = parser.parse_args(argv)
    root = args.dir.expanduser().resolve()
    if not root.is_dir():
        print(f"DOCX: ok=0 reason=missing_dir path={root}")
        return 1
    ok = 0
    fail = 0
    delivery = []
    for stem in DEFAULT_STEMS:
        md = root / f"{stem}.md"
        record = dict(name=f"{stem}.docx", level="info", state="未提供底稿")
        delivery.append(record)
        if not md.is_file():
            continue
        try:
            dest = emit_one(md, prefer_omml=True)
            print(f"DOCX: ok=1 path={dest}")
            record.update(level="written", state="本轮已出具")
            ok += 1
        except LatexDelimError as exc:
            print(f"DOCX: ok=0 path={md} reason=latex_delim hits={exc.n}")
            record.update(level="error", state="未出具 · 公式分隔符错误")
            fail += 1
        except Exception as exc:
            print(f"DOCX: ok=0 path={md} reason={exc}")
            reason = "权要溯源阻断" if str(exc).startswith("claim_support ") else "转换失败"
            record.update(level="error", state=f"未出具 · {reason}")
            fail += 1
    if ok or fail or (not (root / "分案核对稿.md").exists() and any(
        (root / name).is_file() for name in ("application_plan.yaml", "简要说明.md", "问题清单.md")
    )):
        # 仅传本次尝试结果；辅助页异常不改变 Word 出具结果或退出码。
        try:
            from emit_application_review_html import emit
            print(f"APPLICATION_REVIEW_HTML: {emit(root, delivery, offline=args.offline)}")
        except Exception as exc:
            print(f"APPLICATION_REVIEW_HTML_ERROR: {exc}", file=sys.stderr)
    if ok == 0 and fail == 0:
        print("DOCX: ok=0 reason=no_markdown")
        return 1
    if _DELIM_HITS_TOTAL:
        print(f"LATEX_DELIM: hits={_DELIM_HITS_TOTAL}", file=sys.stderr)
    print(f"APPLICATION_DOCX: ok={1 if fail == 0 else 0} written={ok} failed={fail}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
