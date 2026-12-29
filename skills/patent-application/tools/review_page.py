"""申请稿核对与独立审稿共用的单文件页面输出。"""
from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "html"
REPO_SLUG = "handsomestWei/patent-disclosure-skill"
_ABSOLUTE = re.compile(
    r"(?:file:///?|[A-Za-z]:[\\/]|\\\\|(?<![\w:/])/(?!/))"
    r"""[^\n，；。'"<>|]*?[\\/][^\n，；。'"<>|]*"""
)
_CONTACT = re.compile(r"[\w.+-]+@[\w.-]+\.\w+|(?<!\d)1[3-9]\d{9}(?!\d)")
_SECRET = re.compile(r"(?i)(?:api[_-]?key|password|token|密钥|联系方式|联系人|联系电话|邮箱)\s*[:=：]\s*[^，；。\n]+")


def _clean(value):
    if isinstance(value, str):
        text = _ABSOLUTE.sub("（本机路径已隐藏）", value)
        return _SECRET.sub("（已隐藏）", _CONTACT.sub("（已隐藏）", text))
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, dict):
        return {key: _clean(v) for key, v in value.items()}
    return value


def repo_meta(offline: bool) -> dict:
    """只取技能仓库的公开计数，请求不带任何案件内容；取不到时只留链接。"""
    meta = {"url": f"https://github.com/{REPO_SLUG}", "stars": None, "forks": None}
    if offline:
        return meta
    request = urllib.request.Request(
        f"https://api.github.com/repos/{REPO_SLUG}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "patent-review-page"},
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            body = json.load(response)
        meta.update(stars=int(body["stargazers_count"]), forks=int(body["forks_count"]))
    except Exception:
        pass
    return meta


def write_page(root: Path, data: dict, *, images: list | None = None, offline: bool = True) -> Path:
    now = datetime.now()
    payload = _clean(data)
    payload["generated"] = now.strftime("%Y-%m-%d %H:%M:%S")
    payload["images"] = images or []
    payload["repo"] = repo_meta(offline)
    # JSON 作为非执行数据嵌入，最后插入，避免材料中的占位符被二次替换。
    encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    template, css, js = [
        (ASSETS / f"review_view.{suffix}").read_text(encoding="utf-8")
        for suffix in ("html", "css", "js")
    ]
    html = template.replace("/*STYLE*/", css).replace("/*CODE*/", js).replace("/*DATA*/", encoded)
    prefix = "审稿核对" if data.get("external") else "申请稿核对"
    stamp = now.strftime("%Y%m%d%H%M%S")
    for index in range(1000):
        suffix = f"-{index}" if index else ""
        path = root / f"{prefix}-{stamp}{suffix}.html"
        try:
            with path.open("x", encoding="utf-8") as out:
                out.write(html)
            return path
        except FileExistsError:
            continue
    raise FileExistsError("同秒已生成过多审阅页，请稍后重试")
