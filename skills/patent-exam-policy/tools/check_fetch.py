#!/usr/bin/env python
"""只读本地 FETCH。无 URL 时检查简报基线；指定最终 URL 和连续引文时核查单条。"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

from fetch_sources import REPO, SKILL, load_seeds, window_start
from policy_snapshot import load_snapshot, official_url, verify_source


def _day(value: str) -> date:
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError("日期应为 YYYY-MM-DD")
    return day


def _local(value: str) -> str:
    if not value.strip() or "://" in value or value.replace("\\", "/").startswith("//"):
        raise argparse.ArgumentTypeError("仅接受本地路径")
    return value


def _document(snapshot: dict, row: dict, args: argparse.Namespace) -> tuple[dict, str]:
    single = bool(args.url)
    source = {
        "source_url": args.url if single else row.get("final_url"),
        "layer": args.layer or row.get("layer"),
        "excerpt": args.excerpt if single else row.get("body_text", row.get("excerpt")),
        "published_on": args.published_on or row.get("published_on"),
        "signed_on": args.signed_on,
        "effective_on": args.effective_on,
    }
    seed, error = verify_source(source, snapshot)
    if error:
        return {}, error
    if seed is not row or row.get("demo"):
        return {}, "不是目标正文或属于演示数据"
    if source["published_on"] and source["published_on"] > snapshot["fetched_at"][:10]:
        return {}, "挂网日晚于抓取日"
    return source, ""


def _listed(item: dict) -> bool:
    if not isinstance(item, dict) or not item.get("title") or not official_url(item.get("url")):
        return False
    try:
        _day(item.get("date"))
    except (ValueError, TypeError):
        return False
    return True


def _coverage(snapshot: dict, seeds: list[dict], args: argparse.Namespace) -> list[str]:
    issues = []
    try:
        start = _day(snapshot.get("window_start"))
        end = _day(snapshot.get("window_end"))
        if start.isoformat() > window_start(args.brief_date.isoformat(), args.window_months) or end < args.brief_date:
            issues.append(f"快照窗口 {start} 至 {end} 覆盖不足，补查缺失时段")
        if end.isoformat() > snapshot["fetched_at"][:10]:
            issues.append("窗口截止日晚于抓取日")
    except (ValueError, TypeError):
        issues.append("缺少有效的窗口起止日")

    for seed in seeds:
        sid = seed["id"]
        rows = [r for r in snapshot["seeds"] if r.get("id") == sid]
        if len(rows) != 1:
            issues.append(f"{sid}: 种子缺失或重复")
            continue
        row = rows[0]
        kind = seed.get("kind", "document")
        if (row.get("kind") != kind or row.get("url") != seed["url"]
                or row.get("layer") != seed.get("layer", "A") or row.get("demo")
                or row.get("status") != "ok" or row.get("http_code") != 200
                or not official_url(row.get("final_url"))):
            issues.append(f"{sid}: 种子配置不符或未成功抓取官方页面")
        elif kind == "column":
            items = row.get("items")
            if not isinstance(items, list) or not items or not all(map(_listed, items)):
                issues.append(f"{sid}: 栏目条目不足，需补查列表")
        else:
            _, error = _document(snapshot, row, args)
            if error:
                issues.append(f"{sid}: {error}")
    return issues


def check_fetch(args: argparse.Namespace) -> dict:
    result = {
        "action": "supplement", "issues": [], "brief_date": args.brief_date.isoformat(),
        "notice": "仅核快照，不证明现行效力；未施行仅提示准备，B 源不得单独支撑改动，改技能须另行确认。",
    }
    issues = result["issues"]
    if args.current:
        issues.append("判断现行效力须补查官方现行文本、修订、废止和过渡规定")
    if args.brief_date > date.today():
        issues.append("核查日尚未到达")
    seeds = [] if args.url else load_seeds(Path(args.sources))
    if not args.url and not seeds:
        issues.append("没有可核对的种子清单")
        return result
    ids = {s["id"] for s in seeds}
    paths = [args.snapshot] if args.snapshot else sorted(Path(args.snapshot_dir).glob("FETCH-*.json"))
    # 简报优先覆盖完整的近期批次；单条只看目标的最新批次，不回退找一份能通过的旧引文。
    latest = None
    best = None
    skipped = []
    for path in paths:
        meta = {}
        try:
            snapshot = load_snapshot(meta, Path.cwd(), Path.cwd(), str(path))
            if not snapshot or snapshot.get("demo") or not all(isinstance(r, dict) for r in snapshot["seeds"]):
                raise ValueError("演示快照或 seeds 格式错误")
            fetched = datetime.fromisoformat(snapshot.get("fetched_at"))
            _day(snapshot["fetched_at"][:10])
            if fetched.astimezone() > datetime.now().astimezone() or fetched.date() > args.brief_date:
                raise ValueError("抓取时间在未来或晚于核查日")
            rows = [
                r for r in snapshot["seeds"]
                if (r.get("final_url") == args.url if args.url else r.get("id") in ids)
            ]
            if not rows:
                continue
            fresh = (args.brief_date - fetched.date()).days <= args.max_age_days
            gaps = _coverage(snapshot, seeds, args) if not args.url else []
            rank = (fresh, -len(gaps), fetched.astimezone())
            if best is None or rank > best:
                best = rank
                latest = fetched, meta, snapshot, rows, gaps
        except (ValueError, TypeError, OSError, OverflowError) as exc:
            skipped.append(f"{path}: {exc}")
    if skipped:
        result["skipped"] = skipped
    if not latest:
        issues.append("无可用的本地 FETCH 或未覆盖目标（单条须命中正文 final_url）；补抓或标未核")
        return result
    fetched, meta, snapshot, rows, gaps = latest
    result.update(meta, fetched_at=snapshot["fetched_at"])
    if (args.brief_date - fetched.date()).days > args.max_age_days:
        issues.append(f"快照超过 {args.max_age_days} 天，需更新")
    if not args.url:
        issues.extend(gaps)
        if not issues:
            result["action"] = "reuse"
        return result

    documents = [r for r in rows if r.get("kind") == "document"]
    if len(documents) != 1 or sum(r.get("id") == documents[0].get("id") for r in snapshot["seeds"]) != 1:
        issues.append("没有唯一目标正文，栏目、重复文档或重复编号不能作证")
        return result
    source, error = _document(snapshot, documents[0], args)
    if error:
        issues.append(error)
    if not issues:
        result.update(action="answer", source=source)
        if not args.effective_on:
            result["effective_status"] = "未核施行日"
        elif args.effective_on > args.brief_date.isoformat():
            result["effective_status"] = "尚未施行，仅提示准备"
        else:
            result["effective_status"] = "所核施行日已到，现行效力未核"
    return result


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--snapshot", type=_local, help="锁定单一 FETCH，不另选")
    group.add_argument("--snapshot-dir", type=_local, default=str(REPO / "outputs/exam-policy/snapshots"))
    ap.add_argument("--sources", type=_local, default=str(SKILL / "references/sources.yaml"))
    ap.add_argument("--brief-date", type=_day, default=date.today())
    ap.add_argument("--window-months", type=int, default=24)
    ap.add_argument("--max-age-days", type=int, default=7)
    ap.add_argument("--url", help="单条正文 final_url")
    ap.add_argument("--excerpt", help="待核连续引文")
    ap.add_argument("--layer", choices=("A", "B"))
    ap.add_argument("--published-on")
    ap.add_argument("--signed-on")
    ap.add_argument("--effective-on")
    ap.add_argument("--current", action="store_true", help="涉及现行效力，始终提示补查")
    args = ap.parse_args(argv)
    if args.max_age_days < 0 or not 1 <= args.window_months <= 1200:
        ap.error("时效天数须非负，窗口月数须为 1–1200")
    if any(v is not None for v in (args.url, args.excerpt, args.layer, args.published_on, args.signed_on, args.effective_on)):
        if not args.url or not args.excerpt:
            ap.error("单条核查必须同时提供 --url 和 --excerpt")
    try:
        result = check_fetch(args)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:
        ap.error(f"无法核查本地种子或快照：{exc}")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result["action"] == "supplement")


if __name__ == "__main__":
    raise SystemExit(main())
