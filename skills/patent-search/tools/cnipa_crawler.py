# -*- coding: utf-8 -*-
"""公布站高级查询爬虫（patent-search 独立实现，不 import 交底 crawl）。

分页策略（2026-12 实测）：
1. 提交查询后解析**当前结果页**，不要再整页提交要第 1 页。``AdvancedQuery`` 不认分页参数。
2. 分页只在 ``/Dxb/PageQuery``（XHR）。续页靠 ``searchAfter`` =「上一页末条公开日;申请号」，
   都去掉点号；带了它，服务端不看 ``pageNum``。每页只认 3 / 10 条，传别的数按 3 条回。
3. 翻页点站点自己的「下页」，以这次分页请求的状态码为准。请求失败时站点分页条照样前进，
   页面记录不变；重试仍点「下页」，续页键由站点按页面末条重算，不会跳页。
4. 结果页刚出来几秒内发分页请求会回 400 或不回；被风控时所有分页请求（站点自己的也一样）都回 400，
   且每次拖约 10 秒。退避重试后仍失败就 ``complete=false`` 停下，报告停在第几页。
5. 页数多时先用站点的「每页 10 条」，少翻三分之二的页。
6. 分页条翻不动但「共 N 页」还没到时，才在页面里用同一请求补页，之后一直补页到结束；
   站点算出的续页键与本模块不一致时不补页。

-------------------------------------------------------------------------------
站点防护特征（实测，改站时请重新验证）
分析 by Claude Opus 5 Extra High
-------------------------------------------------------------------------------
站点为**瑞数类动态 cookie 防护**：首访返回挑战 JS 并**自跳转一次**，由 JS 计算后种下
动态 cookie 才放行真实 DOM。cookie 名随机成对（形如 ``NOh8RTWx6K2dS`` / ``…T``），
**不可硬编码**。由此有三条硬约束：

- **UA 用本机浏览器自己的**（见 ``_new_context`` → ``browser.browser_user_agent``），只把
  ``HeadlessChrome`` 换成 ``Chrome``。带 ``HeadlessChrome`` 时首页 DOM 仅 39 字节、检索框不出现；
  写死旧版本号（如内核 154 却报 Chrome/120）时页面能打开，**表单提交却回 400**（6 字节正文，
  页面变成 39 字节空白），等满超时才报错。
- **gate 轮询必须吞掉** ``Execution context was destroyed``：自跳转会销毁执行上下文。
- **纯 HTTP 直连不可行**：把浏览器 cookie 搬进 requests 并配齐请求头，实测只回 202 挑战页；
  该 cookie 需页面内 JS 持续参与。故必须在浏览器上下文内发请求（本模块翻页回退即如此）。

gate 用 ``wait_until="commit"`` + 短轮询，且**直接打开 /Advanced**：实测无需先过首页。
先首页再高级页、并用 ``load`` + 3 秒步进轮询的老写法实测 23.9 秒，改后 3.4 秒。

限流绑定**会话**而非 IP：连续无间隔提交约第 3 次即被拒，且同 context 内不可恢复
（重新 gate 实测 41.5 秒仍过不去），换新 context 才行。本模块是「单次查询 + 翻 1–3 页」，
页间已有 ``page_delay_ms``；若将来改成多查询循环，需按会话级限流重新设计节流。

提交结果按查询文档（POST ``/Dxb/…``）的状态码分三类（``EpubSubmitError.reason``）：

- ``waf_rejected``：非 200 且非 5xx，防护拒绝。冷却后换新会话重试一次。
- ``submit_not_sent``：点击后 20 秒内没发出查询就重点一次，仍不发再换新会话。

检索框一出现就提交（零点几秒内）会被回 400；等页面 ``load`` 完成再静置 2 秒才提交，
同一 IP、同一轻查询实测 200（0.6–1.3 秒返回）。
- ``backend_error``：5xx。宽条件（如只填 ``B25J`` 这类大类）后端可能 300 秒后回 504，不重试。
- ``backend_timeout``：限时内没有回文档，同样不重试，提示缩窄条件。

gate 超时（放行耗时多在 6–15 秒，偶有超过 45 秒的长尾）也换新会话重试一次。
"""
from __future__ import annotations

import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from playwright.sync_api import (
    Browser,
    BrowserContext,
    Error,
    Page,
    Playwright,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from browser import browser_user_agent, launch_chromium
from cnipa_parse import (
    EpubSearchHit,
    application_number_for_epub_query,
    publication_number_for_epub_query,
    parse_reported_page_size,
    parse_reported_total,
    parse_reported_total_pages,
    parse_search_result_html,
)
from patent_type import TYPE_ALL, epub_checkbox_states, normalize_patent_type
from search_config import load_search_config, resolve_max_pages, resolve_page_budget

EPUB_BASE = "http://epub.cnipa.gov.cn/"
EPUB_ADVANCED = EPUB_BASE.rstrip("/") + "/Advanced"
EPUB_ADVANCED_CHECKBOX = {
    "fmgb": "isFmgb",
    "fmsq": "isFmsq",
    "xxsq": "isXx",
    "wgsq": "isWg",
}
EPUB_TITLE_RESULT = "专利查询结果展示"
EPUB_TITLE_NO_HIT = "无查询结果"

FIELD_SELECTORS = {
    "class_code": ["#e51"],
    "title": ["#ti"],
    "abstract": [
        "#abs",
        "input#abs",
        "textarea#abs",
        "#ab",
        "input[name='ab']",
        "input[name='abs']",
        "input[name='catalogInfo.Ab']",
        "textarea#ab",
        "textarea[name='ab']",
    ],
    "inventor": ["#e72"],
    "applicant": [
        "#e71_73",
        "input[name='catalogInfo.E71_73']",
        "#pa",
        "#e10",
        "input[name='pa']",
        "input[name='e10']",
    ],
    "application_number": ["#an", "#e21", "input[name='an']", "input[name='catalogInfo.An']"],
    "publication_number": ["#pn", "#e11", "input[name='pn']"],
}
FIELD_LABELS = {
    "abstract": ["摘要/简要说明", "摘要", "简要说明"],
    "title": ["名称"],
    "class_code": ["分类号"],
    "inventor": ["发明（设计）人", "发明人", "设计人"],
    "applicant": ["申请（专利权）人", "申请人"],
    "application_number": ["申请号"],
    "publication_number": ["公布（公告）号", "公布号", "公告号"],
}
_FIND_FIELD_BY_LABEL_JS = """(needles) => {
    const wanted = (needles || []).map((s) => String(s).replace(/\\s+/g, '')).filter(Boolean);
    if (!wanted.length) return null;
    const compact = (s) => String(s || '').replace(/\\s+/g, '');
    const pick = (el) => {
        if (!el) return null;
        if (el.id) return '#' + el.id;
        const name = el.getAttribute('name');
        if (name && !/[\\s"'\\]]/.test(name)) {
            const tag = (el.tagName || 'input').toLowerCase();
            return tag + '[name="' + name + '"]';
        }
        return null;
    };
    const nodes = Array.from(document.querySelectorAll(
        'label, dt, th, td, span, div, p, li, strong, b'
    ));
    for (const el of nodes) {
        const text = compact(el.innerText || el.textContent || '');
        if (!text || text.length > 24) continue;
        if (!wanted.some((n) => text === n || text.startsWith(n))) continue;
        const forId = el.getAttribute('for');
        if (forId) {
            const byFor = document.getElementById(forId);
            const sel = pick(byFor);
            if (sel) return sel;
        }
        const nested = el.querySelector('input[type="text"], input:not([type]), textarea');
        const nestedSel = pick(nested);
        if (nestedSel) return nestedSel;
        const row = el.closest('tr, li, .form-item, .el-form-item, dd, div');
        const inRow = row && row.querySelector('input[type="text"], input:not([type]), textarea');
        const rowSel = pick(inRow);
        if (rowSel) return rowSel;
        let sib = el.nextElementSibling;
        for (let i = 0; i < 4 && sib; i += 1) {
            const hit = sib.matches && sib.matches('input, textarea')
                ? sib
                : sib.querySelector && sib.querySelector('input[type="text"], textarea');
            const sibSel = pick(hit);
            if (sibSel) return sibSel;
            sib = sib.nextElementSibling;
        }
    }
    return null;
}"""

_RESULT_PAGE_READY_JS = """(titles) => {
    const t = document.title.trim();
    if (t === titles.noHit) return true;
    if (t !== titles.result) return false;
    const r = document.querySelector("#result");
    if (!r) return false;
    if (r.querySelector("div.item, h1.title")) return true;
    const html = r.innerHTML;
    if (
        html.includes("无查询结果") ||
        html.includes("没有找到") ||
        html.includes("未检索到") ||
        html.includes("0条")
    ) {
        return true;
    }
    return false;
}"""
# 站点「下页」：XHR POST 到 #query_form 的 action（/Dxb/PageQuery），站点脚本先把
# searchAfter 填成上一页末条的「公开日;申请号」（去掉点号）再发；页码只用于显示。
_NEXT_PAGE_PICK = """() => {
    const candidates = Array.from(document.querySelectorAll(
        'a.next_page, a[rel="next"], button[rel="next"], a, button, ' +
        'input[type="button"], input[type="submit"], span[onclick], li[onclick]'
    ));
    const disabled = (element) => {
        const own = `${element.className || ""} ${element.getAttribute("aria-disabled") || ""}`.toLowerCase();
        const parent = element.parentElement
            ? `${element.parentElement.className || ""} ${element.parentElement.getAttribute("aria-disabled") || ""}`.toLowerCase()
            : "";
        return element.disabled || element.hasAttribute("disabled") ||
            own.includes("disabled") || parent.includes("disabled") ||
            own.includes("btn_dis") || parent.includes("btn_dis") ||
            own.includes("layui-disabled") || parent.includes("layui-disabled");
    };
    for (const element of candidates) {
        if (disabled(element)) continue;
        const text = (element.innerText || element.value || "").replace(/\\s+/g, "").trim();
        const rel = (element.getAttribute("rel") || "").toLowerCase();
        const title = (element.getAttribute("title") || "").replace(/\\s+/g, "").trim();
        const aria = (element.getAttribute("aria-label") || "").replace(/\\s+/g, "").trim();
        const classes = `${element.className || ""} ${element.parentElement?.className || ""}`.toLowerCase();
        const explicit = rel === "next" || title.includes("下一页") || aria.includes("下一页") ||
            text.startsWith("下一页") || text.startsWith("下页");
        const pagerSymbol = [">", "›", "»"].includes(text);
        const classNext = /(^|[\\s_-])next([\\s_-]|$)/.test(classes);
        if (!explicit && !pagerSymbol && !classNext) continue;
        return {element, label: text || title || aria || rel || "next"};
    }
    return null;
}"""
_FIND_NEXT_PAGE_JS = (
    "() => { const hit = (" + _NEXT_PAGE_PICK + ")();"
    " return hit ? {found: true, label: hit.label} : {found: false, label: ''}; }"
)
_NEXT_PAGE_MARK = "data-pds-next"
_MARK_NEXT_PAGE_JS = (
    "() => { document.querySelectorAll('[" + _NEXT_PAGE_MARK + "]')"
    ".forEach((el) => el.removeAttribute('" + _NEXT_PAGE_MARK + "'));"
    " const hit = (" + _NEXT_PAGE_PICK + ")();"
    " if (!hit) return {found: false, label: ''};"
    " hit.element.setAttribute('" + _NEXT_PAGE_MARK + "', '1');"
    " return {found: true, label: hit.label}; }"
)
_CLICK_NEXT_PAGE_JS = (
    "() => { const hit = (" + _NEXT_PAGE_PICK + ")();"
    " if (!hit) return false; hit.element.click(); return true; }"
)
_PAGE_QUERY_ACTION_JS = "() => document.querySelector('#query_form')?.action || ''"
_SITE_SEARCH_AFTER_JS = "() => document.querySelector('#searchAfter')?.value ?? null"
_LIST_SHOWS_JS = """(keys) => {
    const html = document.querySelector("#result")?.innerHTML || "";
    return keys.every((key) => html.includes(key));
}"""
_PAGE_SIZE_OPTIONS_JS = """() => {
    const el = document.querySelector("#sizeSelect");
    if (!el) return null;
    const options = Array.from(el.options, (o) => Number.parseInt(o.value, 10))
        .filter((n) => Number.isFinite(n) && n > 0);
    return {value: el.value, options};
}"""
_RESTORE_PAGE_SIZE_JS = """(size) => {
    const select = document.querySelector("#sizeSelect");
    if (select) select.value = size;
    const field = document.querySelector("#pageSize");
    if (field) field.value = size;
}"""
# 分页条翻不动时补一页：与站点「下页」同一请求，同走 XHR，不改动页面表单。
_PAGE_QUERY_JS = """(arg) => new Promise((resolve) => {
    const form = document.querySelector("#query_form");
    if (!form) return resolve({status: 0, error: "missing_query_form", text: ""});
    const data = new FormData(form);
    const put = (id, value) => {
        const el = form.querySelector("#" + id);
        data.set(el && el.name ? el.name : id, String(value));
    };
    put("pageNum", arg.pageNum);
    put("pageSize", arg.pageSize);
    put("searchAfter", arg.searchAfter);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", form.action, true);
    xhr.timeout = arg.timeoutMs;
    xhr.setRequestHeader("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8");
    xhr.setRequestHeader("X-Requested-With", "XMLHttpRequest");
    xhr.onload = () => resolve({status: xhr.status, text: xhr.responseText || ""});
    xhr.onerror = () => resolve({status: 0, error: "network_error", text: ""});
    xhr.ontimeout = () => resolve({status: 0, error: "timeout", text: ""});
    xhr.send(new URLSearchParams(data).toString());
})"""
_PAGER_PLAN_JS = """() => {
    const totalText = (document.querySelector(".page_total")?.textContent || "")
        + "\\n" + (document.body?.innerText || "");
    const pages = /共\\s*([\\d,]+)\\s*页/.exec(totalText);
    const per = /每页\\s*(\\d+)\\s*条/.exec(document.body?.innerText || "");
    const sizeEl = document.querySelector("#pageSize");
    const size = Number.parseInt((sizeEl && sizeEl.value) || (per && per[1]) || "", 10);
    return {
        total_pages: pages ? Number.parseInt(pages[1].replace(/,/g, ""), 10) : null,
        page_size: Number.isFinite(size) && size > 0 ? size : null
    };
}"""
#: 提交后等查询文档的上限（毫秒）。宽条件时后端可能要一两分钟才回。
_SUBMIT_RESPONSE_TIMEOUT_MS = 150_000
#: 点击后等查询请求发出的上限（毫秒）。检索框出现时页面脚本可能还没挂好，点击会落空。
_SUBMIT_SENT_TIMEOUT_MS = 20_000
#: 点击前等页面加载完成的上限（毫秒）。
_PAGE_SCRIPTS_TIMEOUT_MS = 15_000
_PAGE_SCRIPTS_READY_JS = "() => document.readyState === 'complete'"
#: 放行后检索框一出现就提交会被回 400：页面加载完成后再静置这么久（毫秒）才提交。
_PAGE_SETTLE_MS = 2_000
#: 换新会话重试前的冷却（秒）：刚被拒时立刻换会话仍会被挡在 gate 外。
_FRESH_SESSION_COOLDOWN_SEC = 8.0
#: 结果页出来后到第一次分页请求的最短间隔（毫秒）。实测 2–5 秒内发出常回 400 或不回，6 秒后多能放行。
_PAGE_QUERY_SETTLE_MS = 8_000
#: 等分页响应的上限（毫秒）。被风控时 400 要拖约 10 秒才回。
_PAGE_QUERY_TIMEOUT_MS = 30_000
#: 切换每页条数时等响应的上限（毫秒）。失败只是保持原条数，不必久等。
_PAGE_SIZE_SWITCH_TIMEOUT_MS = 15_000
#: 分页响应回来后，等站点把新记录画进 #result 的上限（毫秒）。
_PAGE_RENDER_TIMEOUT_MS = 20_000


class EpubSubmitError(RuntimeError):
    """提交高级查询失败。

    ``reason``：``waf_rejected`` / ``submit_not_sent`` / ``backend_error`` / ``backend_timeout``。
    """

    def __init__(self, reason: str, message: str, *, status: int | None = None) -> None:
        self.reason = reason
        self.status = status
        shown = status if status is not None else "-"
        super().__init__(f"reason={reason} status={shown} {message}")


@dataclass
class PagedSearchResult:
    hits: list[EpubSearchHit]
    pages_scanned: int
    complete: bool
    stop_reason: str
    total_reported: int | None = None
    total_pages: int | None = None
    page_size_actual: int | None = None
    first_page_hit_count: int | None = None
    page_budget: int | None = None
    pages_remaining: int | None = None
    hit_count_estimate: int | None = None
    html_bytes: int = 0
    filled_fields: dict[str, str] | None = None


def _max_wait_sec() -> float:
    """gate 轮询上限（秒）。

    默认 30：站点放行通常在 3–4 秒内完成，180 秒只会让真卡住时白等。
    仍可用 ``EPUB_WAF_MAX_WAIT_SEC`` 上调。
    """
    return float(os.environ.get("EPUB_WAF_MAX_WAIT_SEC", "30"))


def _headed() -> bool:
    return os.environ.get("PLAYWRIGHT_HEADED", "").strip() in ("1", "true", "yes")


_GATE_POLL_STEP_SEC = 0.25
_GATE_GOTO_TIMEOUT_MS = 30_000


def _gate(
    page: Page,
    url: str,
    selectors: tuple[str, ...],
    *,
    what: str,
    max_wait_sec: float | None = None,
) -> None:
    """打开页面并等到检索字段出现。

    三处要点（站点是瑞数类动态 cookie 防护，实测）：

    1. 字段已在就**不重新 goto**，避免整页重载。
    2. ``wait_until="commit"``：只等文档开始提交。站点首访会返回挑战 JS 并**自跳转一次**，
       等 ``load`` 只是白等资源。
    3. 轮询**先查再等**，且必须吞掉 ``Execution context was destroyed``——
       自跳转会销毁执行上下文，裸调用 ``query_selector`` 会在这里抛错。
    """
    limit = max_wait_sec if max_wait_sec is not None else _max_wait_sec()
    for sel in selectors:
        if page.query_selector(sel):
            return
    try:
        page.goto(url, wait_until="commit", timeout=_GATE_GOTO_TIMEOUT_MS)
    except (PlaywrightTimeoutError, Error) as exc:
        if "ERR_BLOCKED_BY_CLIENT" in str(exc):
            raise RuntimeError(
                "浏览器拦截了 http 页面（多为 Chrome「始终使用安全连接」），没有发出请求"
            ) from exc
        # 自跳转期间 goto 可能报错，后面以字段是否出现为准
    deadline = time.monotonic() + limit
    # 次数与时间双重上限：``wait_for_timeout`` 在测试替身上不会真的等待，
    # 只靠时间判断会空转到超时。
    max_polls = int(limit / _GATE_POLL_STEP_SEC) + 2
    for _ in range(max_polls):
        for sel in selectors:
            try:
                if page.query_selector(sel):
                    return
            except Error:
                pass
        if time.monotonic() >= deadline:
            break
        page.wait_for_timeout(int(_GATE_POLL_STEP_SEC * 1000))
    raise TimeoutError(
        f"{limit}s 内未出现{what}；可增大 EPUB_WAF_MAX_WAIT_SEC 或设置 PLAYWRIGHT_HEADED=1"
    )


def wait_for_epub_home_ready(page: Page, *, max_wait_sec: float | None = None) -> None:
    _gate(page, EPUB_BASE, ("#searchStr",), what="检索框 #searchStr", max_wait_sec=max_wait_sec)


def wait_for_epub_advanced_ready(page: Page, *, max_wait_sec: float | None = None) -> None:
    _gate(
        page,
        EPUB_ADVANCED,
        ("#e51", "#advForm"),
        what="高级查询页",
        max_wait_sec=max_wait_sec,
    )


def _safe_page_content(page: Page, *, max_attempts: int = 10) -> str:
    last_err: Exception | None = None
    for i in range(max_attempts):
        try:
            return page.content()
        except Error as e:
            msg = str(e).lower()
            last_err = e
            if "navigating" not in msg and "changing" not in msg:
                raise
            try:
                page.wait_for_load_state("load", timeout=20_000)
            except Exception:
                pass
            page.wait_for_timeout(400 + 200 * i)
    if last_err:
        raise last_err
    raise RuntimeError("_safe_page_content: 未返回内容")


def _wait_result_page_ready(page: Page) -> None:
    page.wait_for_function(
        _RESULT_PAGE_READY_JS,
        arg={"result": EPUB_TITLE_RESULT, "noHit": EPUB_TITLE_NO_HIT},
        timeout=120_000,
    )


def _hit_key(hit: EpubSearchHit) -> str:
    return (
        hit.pub_number
        or hit.application_number
        or hit.link
        or (hit.title or "")[:120]
        or hit.raw_html[:120]
    )


def search_after_for(hit: EpubSearchHit) -> str | None:
    """站点续页键：本页末条「公开日;申请号」，都去掉点号，如 ``20261110;2026106226235``。"""
    date = re.sub(r"\D", "", hit.publication_date or "")
    number = re.sub(r"[^0-9X]", "", (hit.application_number or "").upper())
    if len(date) != 8 or not number:
        return None
    return f"{date};{number}"


def _merge_hits(target: list[EpubSearchHit], incoming: list[EpubSearchHit]) -> None:
    seen = {_hit_key(hit) for hit in target}
    for hit in incoming:
        key = _hit_key(hit)
        if key in seen:
            continue
        seen.add(key)
        target.append(hit)


def apply_epub_advanced_type_filter(page: Page, patent_type: str = TYPE_ALL) -> None:
    states = epub_checkbox_states(patent_type)
    for home_id, want in states.items():
        cid = EPUB_ADVANCED_CHECKBOX.get(home_id)
        if not cid:
            continue
        box = page.query_selector(f"#{cid}")
        if not box:
            continue
        try:
            if want:
                box.check(force=True)
            else:
                box.uncheck(force=True)
        except Error:
            page.evaluate(
                """({id, checked}) => {
                    const el = document.getElementById(id);
                    if (!el) return;
                    el.checked = checked;
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                    el.dispatchEvent(new Event('click', { bubbles: true }));
                }""",
                {"id": cid, "checked": want},
            )


def apply_epub_advanced_catalog_filter(page: Page, catalog_id: str) -> None:
    if catalog_id not in EPUB_ADVANCED_CHECKBOX:
        raise ValueError(f"unknown CNIPA publication catalog: {catalog_id}")
    for home_id, advanced_id in EPUB_ADVANCED_CHECKBOX.items():
        box = page.query_selector(f"#{advanced_id}")
        if not box:
            raise RuntimeError(f"CNIPA advanced-search checkbox missing: #{advanced_id}")
        want = home_id == catalog_id
        try:
            if want:
                box.check(force=True)
            else:
                box.uncheck(force=True)
        except Error:
            page.evaluate(
                """({id, checked}) => {
                    const el = document.getElementById(id);
                    if (!el) return;
                    el.checked = checked;
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                }""",
                {"id": advanced_id, "checked": want},
            )


def _label_selector_for_field(page: Page, field: str) -> str | None:
    needles = FIELD_LABELS.get(field) or []
    if not needles:
        return None
    try:
        found = page.evaluate(_FIND_FIELD_BY_LABEL_JS, needles)
    except Error:
        return None
    return str(found).strip() if found else None


def fill_advanced_field(page: Page, field: str, value: str | None) -> bool:
    text = (value or "").strip()
    if not text:
        return False
    selectors = list(FIELD_SELECTORS.get(field, []))
    for selector in selectors:
        if page.query_selector(selector):
            page.fill(selector, text)
            return True
    labeled = _label_selector_for_field(page, field)
    if labeled and labeled not in selectors and page.query_selector(labeled):
        page.fill(labeled, text)
        return True
    return False


def _adapt_advanced_fields(fields: dict[str, str]) -> dict[str, str]:
    adapted: dict[str, str] = {}
    for field, value in fields.items():
        if field not in FIELD_SELECTORS:
            continue
        text = (value or "").strip()
        if not text:
            continue
        if field == "application_number":
            text = application_number_for_epub_query(text) or text
        elif field == "publication_number":
            text = publication_number_for_epub_query(text) or text
        adapted[field] = text
    return adapted


def submit_advanced_query(page: Page, fields: dict[str, str], *, patent_type: str = TYPE_ALL) -> dict[str, str]:
    apply_epub_advanced_type_filter(page, patent_type)
    fields = _adapt_advanced_fields(fields)
    filled: dict[str, str] = {}
    for field, value in fields.items():
        if fill_advanced_field(page, field, value):
            filled[field] = value
    if not filled:
        raise ValueError("advanced search needs at least one filled field")
    _submit_and_wait(page, lambda: _click_advanced_submit(page))
    return filled


def _is_query_request(request) -> bool:
    try:
        return (
            request.resource_type == "document"
            and request.method == "POST"
            and "/Dxb/" in request.url
        )
    except Error:
        return False


def _is_query_document(response) -> bool:
    try:
        return _is_query_request(response.request)
    except Error:
        return False


def _wait_page_scripts(page: Page) -> None:
    try:
        page.wait_for_function(_PAGE_SCRIPTS_READY_JS, timeout=_PAGE_SCRIPTS_TIMEOUT_MS)
    except (PlaywrightTimeoutError, Error):
        pass
    page.wait_for_timeout(_PAGE_SETTLE_MS)


def _click_advanced_submit(page: Page) -> None:
    btn = page.locator("#advForm button[onclick*='adv_Query']")
    if btn.count():
        btn.first.click(no_wait_after=True)
        return
    form = page.query_selector("#advForm")
    if form is None:
        raise RuntimeError("高级查询未找到 #advForm")
    submit_btn = form.query_selector("button")
    if submit_btn is None:
        raise RuntimeError("高级查询未找到提交按钮")
    submit_btn.click(no_wait_after=True)


def _submit_and_wait(page: Page, click: Callable[[], None]) -> None:
    """点提交后先确认查询已发出，再看查询文档状态码；非 200 立即归类报错，不等满结果页超时。"""
    _wait_page_scripts(page)
    for attempt in (1, 2):
        sent = False
        try:
            with page.expect_response(
                _is_query_document, timeout=_SUBMIT_RESPONSE_TIMEOUT_MS
            ) as info:
                with page.expect_request(_is_query_request, timeout=_SUBMIT_SENT_TIMEOUT_MS):
                    click()
                sent = True
            break
        except PlaywrightTimeoutError as exc:
            if sent:
                raise EpubSubmitError(
                    "backend_timeout",
                    f"{_SUBMIT_RESPONSE_TIMEOUT_MS // 1000} 秒内公布站未返回结果，请缩窄检索条件",
                ) from exc
            if attempt == 2:
                raise EpubSubmitError(
                    "submit_not_sent", "点击提交后未发出查询，页面脚本可能未就绪"
                ) from exc
            print("EPUB_SEARCH_NOTE: submit_not_sent reclick=1", file=sys.stderr, flush=True)
            _wait_page_scripts(page)
    status = int(info.value.status)
    if status >= 500:
        raise EpubSubmitError(
            "backend_error", "公布站后端出错或超时，请缩窄检索条件", status=status
        )
    if status != 200:
        raise EpubSubmitError(
            "waf_rejected", "公布站防护拒绝了本次提交", status=status
        )
    _wait_result_page_ready(page)


def submit_advanced_inventor_search(page: Page, inventor: str, *, catalog_id: str | None = None) -> dict[str, str]:
    if catalog_id:
        apply_epub_advanced_catalog_filter(page, catalog_id)
        if not fill_advanced_field(page, "inventor", inventor):
            raise RuntimeError("CNIPA advanced-search inventor field #e72 missing")
        _submit_and_wait(
            page,
            lambda: page.locator("#advForm button[onclick*='adv_Query']").click(
                no_wait_after=True
            ),
        )
        return {"inventor": inventor.strip()}
    return submit_advanced_query(page, {"inventor": inventor}, patent_type=TYPE_ALL)


def has_next_result_page(page: Page) -> bool:
    found = page.evaluate(_FIND_NEXT_PAGE_JS)
    return bool(found and found.get("found"))


def _note(message: str) -> None:
    print(f"EPUB_SEARCH_NOTE: {message}", file=sys.stderr, flush=True)


def _page_query_matcher(page: Page) -> Callable[[object], bool]:
    """匹配站点分页请求的响应：POST 到 #query_form 的 action。"""
    try:
        action = str(page.evaluate(_PAGE_QUERY_ACTION_JS) or "")
    except Error:
        action = ""
    path = action.split("?", 1)[0] if action else ""

    def matches(response) -> bool:
        try:
            if response.request.method != "POST":
                return False
            url = response.url.split("?", 1)[0]
            return url == path if path else "/Dxb/PageQuery" in url
        except Error:
            return False

    return matches


def _wait_list_shows(page: Page, hits: list[EpubSearchHit]) -> None:
    """等站点把这批记录画进 #result；下一次「下页」要从页面上的末条取续页键。"""
    keys = [hit.pub_number for hit in (hits[0], hits[-1]) if hit.pub_number] if hits else []
    if not keys:
        return
    try:
        page.wait_for_function(_LIST_SHOWS_JS, arg=keys, timeout=_PAGE_RENDER_TIMEOUT_MS)
    except (PlaywrightTimeoutError, Error):
        _note("page_render_slow")


def _site_page_query(
    page: Page, trigger: Callable[[], None], *, timeout_ms: int = _PAGE_QUERY_TIMEOUT_MS
) -> tuple[int, str]:
    """触发站点自己的分页请求，返回 (状态码, 响应正文)；没等到响应时状态码为 0。"""
    try:
        with page.expect_response(_page_query_matcher(page), timeout=timeout_ms) as info:
            trigger()
        response = info.value
        status = int(response.status)
        return status, (response.text() if status == 200 else "")
    except (PlaywrightTimeoutError, Error) as exc:
        _note(f"page_query_error {type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
        return 0, ""


def advance_to_next_result_page(
    page: Page,
    *,
    retries: int = 2,
    backoff_ms: int = 1500,
) -> tuple[str, str]:
    """点站点自己的「下页」，返回 (状态, 本页 HTML 片段)。

    状态：``advanced`` / ``last_page``（没有可点的「下页」）/ ``http_400`` / ``stalled``。
    以分页请求的状态码为准，不等页面文字变化。请求失败时站点分页条照样前进一格，
    重试仍点「下页」：续页键由站点按页面上的末条重新取，内容不会跳页。
    """
    status = 0
    for attempt in range(max(0, retries) + 1):
        found = page.evaluate(_MARK_NEXT_PAGE_JS)
        if not (found and found.get("found")):
            return "last_page", ""
        target = page.locator(f"[{_NEXT_PAGE_MARK}]").first

        def press() -> None:
            # 浮层挡住或分页条刚重画时真实点击会落空，改在页面里重新找「下页」再点
            try:
                target.click(timeout=5_000)
            except Error:
                page.evaluate(_CLICK_NEXT_PAGE_JS)

        status, text = _site_page_query(page, press)
        if status == 200:
            _wait_list_shows(page, parse_search_result_html(text))
            return "advanced", text
        _note(f"page_query status={status or 'none'} attempt={attempt + 1}")
        if attempt < retries:
            page.wait_for_timeout(backoff_ms * (2**attempt))
    return ("http_400" if status == 400 else "stalled"), ""


def replay_result_page(
    page: Page,
    *,
    page_num: int,
    page_size: int,
    search_after: str,
) -> tuple[str, str]:
    """站点分页条翻不动时，用同一请求补一页；只试一次，返回 (状态, 本页 HTML 片段)。"""
    result = page.evaluate(
        _PAGE_QUERY_JS,
        {
            "pageNum": page_num,
            "pageSize": page_size,
            "searchAfter": search_after,
            "timeoutMs": _PAGE_QUERY_TIMEOUT_MS,
        },
    )
    status = int(result.get("status") or 0) if isinstance(result, dict) else 0
    text = str(result.get("text") or "") if isinstance(result, dict) else ""
    if status == 200 and text.strip():
        return "advanced", text
    _note(f"page_replay status={status or 'none'}")
    return ("http_400" if status == 400 else "stalled"), ""


def switch_to_larger_page_size(
    page: Page, current: int, *, retries: int = 1, backoff_ms: int = 1500
) -> int:
    """用站点自己的「每页 N 条」换成最大档，少翻几次页；失败则恢复原档并返回原条数。"""
    try:
        info = page.evaluate(_PAGE_SIZE_OPTIONS_JS)
    except Error:
        return current
    options = [int(n) for n in (info or {}).get("options") or [] if int(n) > 0]
    best = max(options, default=current)
    if best <= current:
        return current
    for attempt in range(max(0, retries) + 1):
        status, text = _site_page_query(
            page,
            lambda: page.select_option("#sizeSelect", str(best), timeout=10_000),
            timeout_ms=_PAGE_SIZE_SWITCH_TIMEOUT_MS,
        )
        hits = parse_search_result_html(text) if status == 200 else []
        if hits:
            _wait_list_shows(page, hits)
            _note(f"page_size {current}->{best}")
            return best
        _note(f"page_size_switch status={status or 'none'} attempt={attempt + 1}")
        try:
            page.evaluate(_RESTORE_PAGE_SIZE_JS, str(current))
        except Error:
            pass
        if attempt < retries:
            page.wait_for_timeout(backoff_ms * (2**attempt))
    return current


def _read_pager_plan(page: Page, html: str) -> tuple[int | None, int | None]:
    total_pages = parse_reported_total_pages(html)
    page_size = parse_reported_page_size(html)
    try:
        info = page.evaluate(_PAGER_PLAN_JS)
    except Exception:
        info = None
    if isinstance(info, dict):
        raw_pages = info.get("total_pages")
        raw_size = info.get("page_size")
        try:
            if raw_pages is not None and int(raw_pages) > 0:
                total_pages = int(raw_pages)
        except (TypeError, ValueError):
            pass
        try:
            if raw_size is not None and int(raw_size) > 0:
                page_size = int(raw_size)
        except (TypeError, ValueError):
            pass
    return total_pages, page_size


def _count_fits(hit_count: int, total_pages: int, page_size: int) -> bool:
    """翻完时条数应落在「前几页满页、末页至少 1 条」的区间里，否则有漏页或重页。"""
    return (total_pages - 1) * page_size < hit_count <= total_pages * page_size


def _hit_count_estimate(
    *,
    total_pages: int | None,
    page_size_actual: int | None,
    pages_scanned: int,
    hit_count: int,
    complete: bool,
) -> int | None:
    if complete or (total_pages and pages_scanned >= total_pages):
        return hit_count
    if total_pages and page_size_actual and total_pages > 1:
        return (total_pages - 1) * page_size_actual
    return None


def _finish_pages(
    *,
    hits: list[EpubSearchHit],
    pages_scanned: int,
    complete: bool,
    stop_reason: str,
    total_reported: int | None,
    total_pages: int | None,
    page_size_actual: int | None,
    first_page_hit_count: int | None,
    page_budget: int | None,
    html_bytes: int,
) -> PagedSearchResult:
    remaining = None
    if total_pages is not None:
        remaining = max(0, total_pages - pages_scanned)
    return PagedSearchResult(
        hits=hits,
        pages_scanned=pages_scanned,
        complete=complete,
        stop_reason=stop_reason,
        total_reported=total_reported,
        total_pages=total_pages,
        page_size_actual=page_size_actual,
        first_page_hit_count=first_page_hit_count,
        page_budget=page_budget,
        pages_remaining=remaining,
        hit_count_estimate=_hit_count_estimate(
            total_pages=total_pages,
            page_size_actual=page_size_actual,
            pages_scanned=pages_scanned,
            hit_count=len(hits),
            complete=complete,
        ),
        html_bytes=html_bytes,
    )


def collect_result_pages(
    page: Page,
    *,
    max_pages: int,
    want_complete: bool = False,
    cfg: dict | None = None,
) -> PagedSearchResult:
    settings = cfg or load_search_config()
    fallback_size = int(settings.get("page_size") or 3)
    delay_ms = int(settings["page_delay_ms"])
    retries = int(settings["http_error_retries"])
    backoff_ms = int(settings["http_error_backoff_ms"])

    if page.title().strip() == EPUB_TITLE_NO_HIT:
        return _finish_pages(
            hits=[],
            pages_scanned=1,
            complete=True,
            stop_reason="last_page",
            total_reported=0,
            total_pages=0,
            page_size_actual=fallback_size,
            first_page_hit_count=0,
            page_budget=1,
            html_bytes=0,
        )

    ready_at = time.monotonic()
    html = _safe_page_content(page)
    html_bytes = len(html)
    total_reported = parse_reported_total(html)
    total_pages, shown_size = _read_pager_plan(page, html)
    size_known = shown_size is not None
    page_size = shown_size or fallback_size

    def budget_for(pages: int | None) -> int:
        return resolve_page_budget(
            requested=None if want_complete else max_pages,
            want_complete=want_complete,
            total_pages=pages,
            cfg=settings,
        )

    def settle() -> None:
        left = _PAGE_QUERY_SETTLE_MS - int((time.monotonic() - ready_at) * 1000)
        if left > 0:
            page.wait_for_timeout(left)

    page_budget = budget_for(total_pages)
    if page_budget > 1 and total_pages and total_pages > 1:
        settle()
        larger = switch_to_larger_page_size(
            page, page_size, retries=min(1, retries), backoff_ms=backoff_ms
        )
        if larger != page_size:
            html = _safe_page_content(page)
            html_bytes += len(html)
            total_pages, shown_size = _read_pager_plan(page, html)
            page_size = shown_size or larger
            size_known = True
            page_budget = budget_for(total_pages)

    page_hits = parse_search_result_html(html)
    hits: list[EpubSearchHit] = []
    _merge_hits(hits, page_hits)
    pages_scanned = 1
    first_page_hit_count = len(hits)
    # 站点自己算出的续页键与本模块算法一致时才放心补页；页面已落后时只能继续补页。
    keyset_agrees: bool | None = None
    replaying = False

    def finish(complete: bool, reason: str) -> PagedSearchResult:
        if complete and total_pages and not _count_fits(len(hits), total_pages, page_size):
            _note(f"count_mismatch hits={len(hits)} pages={total_pages} size={page_size}")
            complete, reason = False, "count_mismatch"
        return _finish_pages(
            hits=hits,
            pages_scanned=pages_scanned,
            complete=complete,
            stop_reason=reason,
            total_reported=total_reported,
            total_pages=total_pages,
            page_size_actual=page_size,
            first_page_hit_count=first_page_hit_count,
            page_budget=page_budget,
            html_bytes=html_bytes,
        )

    while True:
        if total_pages and pages_scanned >= total_pages:
            return finish(True, "last_page")
        if not total_pages and size_known and len(page_hits) < page_size:
            return finish(True, "last_page")
        if pages_scanned >= page_budget:
            if not total_pages and not has_next_result_page(page):
                return finish(True, "last_page")
            hard = want_complete and total_pages is None
            return finish(False, "max_pages_hard" if hard else "max_pages")

        expected = search_after_for(page_hits[-1]) if page_hits else None
        if pages_scanned == 1:
            settle()
        else:
            page.wait_for_timeout(delay_ms)
        status, fragment = ("stalled", "")
        if not replaying:
            status, fragment = advance_to_next_result_page(
                page, retries=retries, backoff_ms=backoff_ms
            )
            if status == "advanced" and expected:
                try:
                    site_key = page.evaluate(_SITE_SEARCH_AFTER_JS)
                except Error:
                    site_key = None
                if site_key:
                    keyset_agrees = site_key == expected
                    if not keyset_agrees:
                        _note(f"keyset_differs site={site_key} ours={expected}")
            if status == "last_page" and not total_pages:
                return finish(True, "last_page")
        if status != "advanced":
            if not expected or keyset_agrees is False:
                return finish(False, "stalled" if status == "last_page" else status)
            status, fragment = replay_result_page(
                page,
                page_num=pages_scanned + 1,
                page_size=page_size,
                search_after=expected,
            )
            if status != "advanced":
                return finish(False, status)
            replaying = True

        html_bytes += len(fragment)
        page_hits = parse_search_result_html(fragment)
        if not page_hits:
            return finish(not total_pages, "last_page" if not total_pages else "stalled")
        known = {_hit_key(hit) for hit in hits}
        if any(_hit_key(hit) in known for hit in page_hits):
            return finish(False, "repeated_page")
        _merge_hits(hits, page_hits)
        pages_scanned += 1


def _launch_browser(p: Playwright) -> Browser:
    browser, _label = launch_chromium(p, headless=not _headed())
    return browser


def _new_context(browser: Browser) -> BrowserContext:
    return browser.new_context(
        user_agent=browser_user_agent(browser),
        locale="zh-CN",
        viewport={"width": 1280, "height": 900},
    )


def _worth_fresh_session(exc: Exception) -> bool:
    if isinstance(exc, EpubSubmitError):
        return exc.reason in ("waf_rejected", "submit_not_sent")
    return isinstance(exc, TimeoutError)


def search_advanced(
    fields: dict[str, str],
    *,
    patent_type: str = TYPE_ALL,
    max_pages: int | None = None,
    want_complete: bool = False,
    playwright_factory: Callable[[], Playwright] | None = None,
    cfg: dict | None = None,
) -> PagedSearchResult:
    settings = cfg or load_search_config()
    page_limit = resolve_max_pages(
        requested=max_pages,
        want_complete=want_complete,
        cfg=settings,
    )
    patent_type = normalize_patent_type(patent_type, default=TYPE_ALL)
    pw_gen = playwright_factory or sync_playwright
    with pw_gen() as p:
        browser = _launch_browser(p)
        try:
            for attempt in (1, 2):
                context = _new_context(browser)
                try:
                    page = context.new_page()
                    # 直接去高级查询页：实测无需先过首页即可放行，省掉一次整页加载。
                    wait_for_epub_advanced_ready(page)
                    filled = submit_advanced_query(page, fields, patent_type=patent_type)
                    result = collect_result_pages(
                        page,
                        max_pages=page_limit,
                        want_complete=want_complete,
                        cfg=settings,
                    )
                    result.filled_fields = filled
                    return result
                except (TimeoutError, EpubSubmitError) as exc:
                    if attempt == 2 or not _worth_fresh_session(exc):
                        raise
                    cause = getattr(exc, "reason", "gate_timeout")
                    print(
                        f"EPUB_SEARCH_NOTE: fresh_session_retry cause={cause} "
                        f"cooldown_s={_FRESH_SESSION_COOLDOWN_SEC:g}",
                        file=sys.stderr,
                        flush=True,
                    )
                finally:
                    context.close()
                time.sleep(_FRESH_SESSION_COOLDOWN_SEC)
        finally:
            browser.close()
    raise RuntimeError("CNIPA advanced search did not start")
