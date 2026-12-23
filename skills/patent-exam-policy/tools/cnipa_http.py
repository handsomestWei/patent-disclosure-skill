# -*- coding: utf-8 -*-
"""国知局栏目抓取：gzip、CDATA 列表、文本锚点状态。不假装读过 WAF/TLS 挡住的页。"""
from __future__ import annotations

import gzip
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from html import unescape
from typing import Any

UA = "Mozilla/5.0 (compatible; patent-exam-policy/1.0; +https://github.com/handsomestWei/patent-disclosure-skill)"
CTX = ssl.create_default_context()
RECORD_RE = re.compile(r"<record>\s*<!\[CDATA\[(.*?)\]\]>\s*</record>", re.S | re.I)
ITEM_RE = re.compile(
    r'<a[^>]+href="([^"]+)"[^>]*>\s*(.*?)\s*</a>\s*<span>\s*(\d{4}-\d{2}-\d{2})\s*</span>',
    re.S | re.I,
)
TOTAL_RE = re.compile(r"totalRecord\s*:\s*(\d+)")
UNIT_RE = re.compile(r"unitid\s*[:=]\s*['\"]?(\d+)", re.I)
TAG_RE = re.compile(r"<!--[\s\S]*?-->|<script[\s\S]*?</script>|<style[\s\S]*?</style>|<[^>]+>", re.I)
WS_RE = re.compile(r"\s+")
PUB_RE = re.compile(r"发布时间\s*[：:]\s*(\d{4}-\d{2}-\d{2})")
TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S | re.I)


class FetchError(Exception):
    def __init__(self, status: str, detail: str = "", url: str = "", code: int | None = None) -> None:
        super().__init__(detail or status)
        self.status = status
        self.detail = detail
        self.url = url
        self.code = code


def _decode(raw: bytes) -> str:
    if raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass
    return raw.decode("utf-8", "replace")


def http_get(url: str, timeout: int = 25, referer: str = "https://www.cnipa.gov.cn/") -> tuple[int, str, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xml,text/xml,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": referer,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
            raw = resp.read()
            enc = (resp.headers.get("Content-Encoding") or "").lower()
            if enc == "gzip":
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            return int(resp.status), resp.geturl(), _decode(raw)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise FetchError("404", "Not Found", url, 404) from exc
        raise FetchError("http", f"HTTP {exc.code}", url, exc.code) from exc
    except ssl.SSLError as exc:
        raise FetchError("tls", str(exc), url) from exc
    except Exception as exc:
        msg = str(exc)
        if "handshake" in msg.lower() or "SSL" in msg:
            raise FetchError("tls", msg, url) from exc
        if "redirect" in msg.lower() or "302" in msg:
            raise FetchError("redirect", msg, url) from exc
        raise FetchError("failed", msg, url) from exc


def abs_url(href: str, base: str = "https://www.cnipa.gov.cn/") -> str:
    href = unescape(href.strip())
    if href.startswith("//"):
        return "https:" + href
    return urllib.parse.urljoin(base, href)


def parse_column(html: str, page_url: str) -> dict[str, Any]:
    items: list[dict[str, str]] = []
    seen: set[str] = set()
    for blob in RECORD_RE.findall(html):
        m = ITEM_RE.search(blob)
        if not m:
            continue
        href, title, date = m.group(1), unescape(TAG_RE.sub("", m.group(2))).strip(), m.group(3)
        url = abs_url(href, page_url)
        if url in seen:
            continue
        seen.add(url)
        items.append({"title": WS_RE.sub(" ", title), "url": url, "date": date})
    total_m = TOTAL_RE.search(html)
    unit_m = UNIT_RE.search(html)
    return {
        "total_record": int(total_m.group(1)) if total_m else len(items),
        "unitid": unit_m.group(1) if unit_m else "",
        "items": items,
    }


def strip_text(html: str) -> str:
    return WS_RE.sub(" ", unescape(TAG_RE.sub(" ", html))).strip()


def parse_article(html: str) -> dict[str, str]:
    title_m = TITLE_RE.search(html)
    title = WS_RE.sub(" ", unescape(title_m.group(1))).strip() if title_m else ""
    body = re.search(r"<body\b[^>]*>(.*?)(?:</body>|$)", html, re.I | re.S)
    text = strip_text(body.group(1) if body else TITLE_RE.sub("", html))
    pub_m = PUB_RE.search(text)
    excerpt = ""
    for needle in ("国家知识产权局令", "现予公布", "为贯彻落实", "现将", "第一条"):
        i = text.find(needle)
        if i >= 0:
            excerpt = text[i : i + 220]
            break
    if not excerpt and len(text) > 80:
        excerpt = text[max(0, text.find("发布时间")) : max(0, text.find("发布时间")) + 220] or text[:220]
    return {
        "title": title,
        "published_on": pub_m.group(1) if pub_m else "",
        "excerpt": excerpt.strip(),
        "body_text": text,
    }
