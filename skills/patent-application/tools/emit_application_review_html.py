"""根据本轮底稿和校验输出离线申请稿核对页。单独运行不认领磁盘上的 Word。"""
from __future__ import annotations

import argparse
import base64
import io
import re
import sys
from pathlib import Path

from application_review_data import build_data
from review_page import write_page
from stdio_utf8 import ensure_utf8_stdio


def _preview(root: Path, relative: str) -> str:
    """仅转码稿中明引、在本轮 figures 下的位图；丢弃原件元数据。"""
    from PIL import Image

    path = Path(relative)
    if path.is_absolute() or path.drive or ".." in path.parts or not path.parts or path.parts[0] != "figures":
        raise ValueError("非本轮图件")
    path = (root / path).resolve()
    if not path.is_relative_to(root / "figures") or path.stat().st_size > 20_000_000:
        raise ValueError("图件越界或过大")
    with Image.open(path, formats=("PNG", "JPEG", "WEBP")) as im:
        if im.width * im.height > 32_000_000:
            raise ValueError("图件像素过大")
        im.thumbnail((1600, 1600))
        preview = im.convert("RGBA")
        preview.info.clear()
        buf = io.BytesIO()
        preview.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _images(root: Path, data: dict) -> list[dict]:
    name = "视图选择.md" if data["design"] else "说明书附图.md"
    try:
        text = (root / name).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return []
    images = []
    budget = 16_000_000
    for index, (label, path) in enumerate(re.findall(r"!\[([^\]\n]*)\]\(([^)\n]+)\)", text), 1):
        if index > 24:
            data["notes"].append("仅嵌入前 24 个图位，请回查其余原图。")
            break
        # 只取图号或视图名称，不将路径、Markdown 属性写入快照。
        caption = re.search(r"图\s*\d+|[主后左右俯仰]视图|立体图", label)
        title = caption[0] if caption else f"图位 {index}"
        try:
            src = _preview(root, path.strip("<> "))
            if len(src) > budget:
                raise ValueError("图件总体积过大")
        except (ImportError, OSError, ValueError, SyntaxError, RuntimeError):
            data["checks"].append(dict(title=title, level="warning", text="未嵌入预览，请核对本轮原图、格式和大小。"))
            continue
        images.append(dict(label=title, src=src))
        budget -= len(src)
    return images


def emit(root: Path, delivery: list[dict] | None = None, *, offline: bool = True) -> Path:
    root = root.resolve()
    if not root.is_dir():
        raise ValueError("申请产出目录不存在")
    if (root / "分案核对稿.md").is_file() and not any(
        (root / name).is_file() for name in ("权利要求书.md", "说明书.md", "简要说明.md")
    ):
        raise ValueError("仅有分案核对稿，请使用 emit_divisional_html.py")
    data = build_data(root)
    if data["design"]:
        data["stage"] = ""
    elif delivery is None:
        data["notes"].insert(0, "本次仅生成核对页，未运行 Word 导出；既有文件不计为本轮交付。")
    else:
        data["delivery"] = delivery
    images = _images(root, data)
    return write_page(root, data, images=images, offline=offline)


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", required=True, type=Path)
    parser.add_argument("--offline", action="store_true", help="不请求 GitHub，页面只显示仓库链接")
    args = parser.parse_args()
    try:
        print(f"APPLICATION_REVIEW_HTML: {emit(args.dir, offline=args.offline)}")
    except Exception as exc:
        print(f"APPLICATION_REVIEW_HTML_ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
