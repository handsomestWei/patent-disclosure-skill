#!/usr/bin/env python
"""把用户自备的交底/申请 Word 转成本包能读的 Markdown。不进交底包。

  python tools/import_core_docx.py -i 交底.docx -o outputs/案/交底.md
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from docx_to_md import _run  # noqa: E402
from stdio_utf8 import ensure_utf8_stdio  # noqa: E402

_COMMENT = re.compile(r"<!--.*?-->", re.S)


def _body_len(md: Path) -> int:
    text = _COMMENT.sub("", md.read_text(encoding="utf-8")).strip()
    return len(text)


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-i", "--input", required=True, type=Path, help="输入 .docx")
    ap.add_argument("-o", "--output", required=True, type=Path, help="输出 .md")
    ap.add_argument("--media-dir", type=Path, default=None, help="图片目录（默认与 md 同级 {主名}_media）")
    args = ap.parse_args(argv)
    src = args.input
    if src.suffix.lower() == ".doc":
        print("LAYOUT_DOCX_ERROR:旧版 .doc 不支持，请另存为 .docx")
        return 2
    if src.suffix.lower() != ".docx":
        print("LAYOUT_DOCX_ERROR:只接受 .docx")
        return 2
    if not src.is_file():
        print(f"LAYOUT_DOCX_ERROR:输入文件不存在: {src}")
        return 2
    out = args.output
    media = args.media_dir
    if media is None:
        media = out.parent / f"{out.stem}_media"
    code = _run(src, out, media)
    if code != 0:
        print("LAYOUT_DOCX_ERROR:转换失败")
        return code
    if _body_len(out) < 40:
        print("LAYOUT_DOCX_ERROR:转换结果过短，请确认文件能打开且含正文")
        return 2
    print(f"LAYOUT_DOCX_MD:{out.resolve()}")
    print(f"LAYOUT_DOCX_MEDIA:{media.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
