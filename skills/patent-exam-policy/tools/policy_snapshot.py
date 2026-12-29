# -*- coding: utf-8 -*-
"""只读本地 FETCH；核验单位是一次成功抓到的 document，不是整份 JSON 的文本合集。"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


def load_snapshot(meta: dict, policy_dir: Path, out_dir: Path, override: str = "") -> dict | None:
    """命令行路径相对 cwd，底稿内路径相对底稿；另存后仍指向原文件。"""
    ref = override or meta.get("snapshot")
    if not ref:
        if meta.get("snapshot_sha256"):
            raise ValueError("缺少与 snapshot_sha256 对应的 FETCH 快照路径")
        return None
    if not isinstance(ref, str) or "://" in ref or ref.replace("\\", "/").startswith("//"):
        raise ValueError("snapshot 必须为本地 FETCH 文件路径")
    path = (Path(ref) if override else policy_dir / ref).resolve()
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if meta.get("snapshot_sha256") and meta["snapshot_sha256"] != digest:
        raise ValueError("FETCH 快照内容已变更，snapshot_sha256 不符，请重新核对原文")
    snapshot = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("seeds"), list):
        raise ValueError("FETCH 快照缺少 seeds 列表")
    try:
        meta["snapshot"] = Path(os.path.relpath(path, out_dir)).as_posix()
    except ValueError:  # Windows 跨盘符不能构造相对路径
        meta["snapshot"] = path.as_posix()
    meta["snapshot_sha256"] = digest
    return snapshot


def https_url(url: Any) -> bool:
    if not isinstance(url, str) or re.search(r"[\s\\\x00-\x1f]", url):
        return False
    try:
        parts = urlsplit(url)
        return parts.scheme == "https" and bool(parts.hostname) and parts.username is None and parts.port in (None, 443)
    except ValueError:
        return False


def _compact(value: Any) -> str:
    return "".join(value.split()) if isinstance(value, str) else ""


def _date_pattern(value: str) -> str:
    d = date.fromisoformat(value)
    if d.isoformat() != value:
        raise ValueError
    month = f"0?{d.month}" if d.month < 10 else str(d.month)
    day = f"0?{d.day}" if d.day < 10 else str(d.day)
    return rf"(?<!\d){d.year:04d}(?:年{month}月{day}日|-{month}-{day}(?!\d))"


def _date_error(item: dict, seed: dict, text: str) -> str:
    # 挂网日只认页面元数据，不能从 URL、栏目、标题、会议日或署名倒推。
    if not item.get("published_on") and not item.get("effective_on"):
        return "缺少可核对的挂网日或施行日"
    for key in ("published_on", "effective_on", "signed_on"):
        value = item.get(key)
        if value in (None, ""):
            continue
        try:
            when = _date_pattern(value)
        except (TypeError, ValueError):
            return f"{key} 不是有效的 YYYY-MM-DD 日期"
        if key == "published_on":
            if value != seed.get("published_on"):
                return "published_on 与快照挂网日不符或快照未记录挂网日"
        elif key == "effective_on":
            action = r"(?:施行|实施|生效|启用|执行)"
            # 去空白后「发布时间：A 施行日期：B」中的 A 不能反过来匹配「A施行」。
            clause = rf"(?<!发布时间[：:]){when}起?(?:正式)?{action}(?!日期|时间|日[：:])"
            label = rf"{action}(?:日期|时间|日)[：:]{when}"
            if not re.search(rf"{clause}|{label}", text):
                return "effective_on 未在同一原文中找到对应的施行表述"
        elif not re.search(rf"(?:署名(?:日期|日)?|签署(?:日期|日)?|局长[：:]?[\u4e00-\u9fff]{{2,5}}|国家知识产权局)[：:]?{when}", text):
            return "signed_on 未在同一原文中找到对应的署名表述"
    return ""


def official_url(url: Any) -> bool:
    return https_url(url) and ("." + urlsplit(url).hostname).endswith(".gov.cn")


def verify_source(source: dict, snapshot: dict) -> tuple[dict | None, str]:
    """简报与单条核查共用；仅成功时回填抓取时间及种子编号。"""
    url = source.get("source_url")
    if not official_url(url):
        return None, "source_url 不是受支持的官方 HTTPS 地址"
    # 不把重定向前的 url、栏目本身或 items[].url 当成实际抓取的正文。
    rows = [
        r for r in snapshot.get("seeds", [])
        if isinstance(r, dict) and r.get("kind") == "document" and r.get("status") == "ok"
        and r.get("http_code") == 200 and r.get("final_url") == url and _compact(r.get("id"))
    ]
    if len(rows) != 1:
        return None, "source_url 在快照中无唯一成功抓取的正文（核对 final_url，列表不算原文）"
    seed = rows[0]
    if seed.get("layer") not in ("A", "B") or source.get("layer") != seed["layer"]:
        return None, "来源层级与快照不符或未知"
    if seed["layer"] == "B" and source.get("evidence_level") == "A":
        return None, "B 层信源不能提升为 A 级证据"
    # 旧 FETCH 只留了约 220 字，不能用标题/备注补全，更不能拼接不同文档。
    text = _compact(seed.get("body_text", seed.get("excerpt")))
    quote = _compact(source.get("excerpt"))
    if not re.search(r"\w", quote) or quote not in text:
        return None, "excerpt 摘录为空或不是同一快照原文的连续片段"
    problem = _date_error(source, seed, text)
    if problem:
        return None, problem
    fetched = snapshot.get("fetched_at")
    try:
        day = datetime.fromisoformat(fetched).date().isoformat()
    except (TypeError, ValueError):
        return None, "快照 fetched_at 缺失或无效"
    if source.get("fetched_at") not in (None, "", day, fetched):
        return None, "fetched_at 与快照抓取时间不符"
    source["fetched_at"] = fetched
    source["snapshot_seed"] = seed["id"]
    return seed, ""


def bind_snapshot(data: dict, snapshot: dict | None, errs: list[str], warns: list[str]) -> None:
    """仅修改交付副本。旧底稿未指定快照则降级；指定快照后不一致必须修正或主动降级。"""
    verified = {}
    for source in data.get("sources") or []:
        sid = source.get("id", "?")
        source.pop("snapshot_seed", None)
        status = source.get("fetch_status")
        if status in ("listed", "attach", "failed", "unverified"):
            continue
        if status != "verified" or snapshot is None:
            reason = "未指定 FETCH 快照" if status == "verified" else "未知抓取状态"
            source["fetch_status"] = "unverified"
            warns.append(f"{sid} {reason}，降为未核原文")
            continue
        seed, error = verify_source(source, snapshot)
        if error:
            errs.append(f"{sid} {error}；请补齐快照或将 fetch_status 降为 unverified")
        else:
            verified[sid] = seed

    today = data["meta"].get("brief_date") if data.get("meta") else None
    for cal in data.get("calendar") or []:
        cal.pop("snapshot_seed", None)
        if not cal.get("effective_on"):
            continue
        # 允许日历关联解读/配套通知，但只有主链接对应的同一份正文能为其日期作证。
        for sid in cal.get("source_ids") or []:
            seed = verified.get(sid)
            if not seed or seed["final_url"] != cal.get("source_url"):
                continue
            problem = _date_error(cal, seed, _compact(seed.get("body_text", seed.get("excerpt"))))
            if problem:
                errs.append(f"{cal.get('id')} {problem}")
            else:
                cal["snapshot_seed"] = seed["id"]
                if today and cal["effective_on"] > today:
                    cal["status"] = "尚未生效"
                    cal["already_effective"] = False
            break
