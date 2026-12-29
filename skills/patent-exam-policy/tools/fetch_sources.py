#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""读 sources.yaml，抓栏目列表与文本锚点，写出快照与种子健康。

  python skills/patent-exam-policy/tools/fetch_sources.py
  已有快照的离线核验用 emit_policy_html.py --json POLICY.json --snapshot FETCH.json --offline --check。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
REPO = SKILL.parent.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from cnipa_http import FetchError, http_get, parse_article, parse_column  # noqa: E402


def _load_yaml(path: Path) -> dict[str, Any]:
    try:
        import yaml  # type: ignore
    except ImportError:
        yaml = None
    text = path.read_text(encoding="utf-8")
    if yaml:
        return yaml.safe_load(text) or {}
    return _lite_yaml(text)


def _lite_yaml(text: str) -> dict[str, Any]:
    """够用的缩进 YAML：只解析本包 sources.yaml 的列表结构。"""
    try:
        import yaml  # type: ignore

        return yaml.safe_load(text) or {}
    except Exception:
        pass
    # 无 PyYAML 时退回：按 "- id:" 切条目。字段均为标量。
    sections: dict[str, list[dict[str, Any]]] = {"columns": [], "documents": [], "layer_b": []}
    cur_sec = ""
    item: dict[str, Any] | None = None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if line.endswith(":") and not line.startswith(" "):
            if item and cur_sec in sections:
                sections[cur_sec].append(item)
            item = None
            key = line[:-1]
            cur_sec = key if key in sections else ""
            continue
        if cur_sec and line.strip().startswith("- id:"):
            if item:
                sections[cur_sec].append(item)
            item = {"id": line.split(":", 1)[1].strip()}
            continue
        if item and ":" in line:
            k, v = line.strip().split(":", 1)
            val = v.strip().strip("'\"")
            if k == "topics":
                inner = val.strip("[]")
                item[k] = [x.strip() for x in inner.split(",") if x.strip()]
            elif val in ("true", "false"):
                item[k] = val == "true"
            else:
                item[k] = val
    if item and cur_sec in sections:
        sections[cur_sec].append(item)
    return sections


def load_seeds(path: Path) -> list[dict[str, Any]]:
    data = _load_yaml(path)
    return [seed for key in ("columns", "documents", "layer_b") for seed in data.get(key) or []]


def window_start(today: str, months: int) -> str:
    return (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=int(months * 30.44))).strftime("%Y-%m-%d")


def in_window(date: str, start: str, end: str) -> bool:
    return bool(date) and start <= date <= end


def patentish(title: str) -> bool:
    return "专利" in title or "审查指南" in title or "外观设计" in title or "实用新型" in title


def check_seed(seed: dict[str, Any]) -> dict[str, Any]:
    url = seed["url"]
    kind = seed.get("kind", "document")
    access = seed.get("access", "http")
    row = {
        "id": seed["id"],
        "title": seed["title"],
        "url": url,
        "kind": kind,
        "layer": seed.get("layer", "A"),
        "access": access,
        "status": "ok",
        "note": seed.get("note") or "",
        "http_code": None,
        "final_url": url,
        "total_record": None,
        "listed": 0,
        "items": [],
        "published_on": "",
        "excerpt": "",
    }
    try:
        code, final, html = http_get(url)
        row["http_code"] = code
        row["final_url"] = final
        if kind == "column":
            if "cnipa.gov.cn" in (final or url):
                parsed = parse_column(html, final)
                row["total_record"] = parsed["total_record"]
                row["items"] = parsed["items"]
                row["listed"] = len(parsed["items"])
                if parsed["total_record"] == 0 and not parsed["items"]:
                    row["status"] = "empty"
                    row["note"] = row["note"] or "栏目首页无条目"
            else:
                row["note"] = row["note"] or "非国知局栏目，只探可达；条目须浏览器打开"
        else:
            art = parse_article(html)
            row["published_on"] = art.get("published_on") or ""
            row["excerpt"] = art.get("excerpt") or ""
            row["body_text"] = art["body_text"]
            if "404" in (art.get("title") or ""):
                row["status"] = "404"
    except FetchError as exc:
        row["status"] = "browser" if access == "browser" else exc.status
        row["note"] = (row["note"] + " " if row["note"] else "") + (exc.detail or exc.status)
        row["http_code"] = exc.code
        if access == "browser" and exc.status in ("tls", "failed", "redirect"):
            row["status"] = "browser"
    return row


def build_funnel(rows: list[dict[str, Any]], start: str, end: str) -> dict[str, Any]:
    listed: list[dict[str, str]] = []
    for row in rows:
        for it in row.get("items") or []:
            if in_window(it.get("date") or "", start, end):
                listed.append(it)
    patent = [x for x in listed if patentish(x.get("title") or "")]
    return {
        "stages": [
            {"k": "窗内列表项", "n": len(listed)},
            {"k": "含「专利」", "n": len(patent)},
        ],
        "note": "前两级由栏目首页实测；「判定相关 / 进简报」由 Agent 写 POLICY JSON 时补。",
        "window_start": start,
        "window_end": end,
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="抓政策简报种子，写出快照")
    ap.add_argument("--sources", default=str(SKILL / "references" / "sources.yaml"))
    ap.add_argument("--into", default=str(REPO / "outputs" / "exam-policy" / "snapshots"))
    ap.add_argument("--window-months", type=int, default=24)
    ap.add_argument("--brief-date", default="")
    args = ap.parse_args(argv)
    today = args.brief_date or datetime.now().strftime("%Y-%m-%d")
    start = window_start(today, args.window_months)
    rows = [check_seed(s) for s in load_seeds(Path(args.sources))]
    health_items = []
    for r in rows:
        if r["status"] == "ok":
            continue
        health_items.append(
            {
                "title": r["title"],
                "status": r["status"],
                "url": r["url"],
                "note": r["note"],
                "fix": "",
            }
        )
    snapshot = {
        "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "brief_date": today,
        "window_start": start,
        "window_end": today,
        "window_months": args.window_months,
        "seeds": rows,
        "seed_health": {"total": len(rows), "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "items": health_items},
        "funnel": build_funnel(rows, start, today),
    }
    out_dir = Path(args.into)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    path = out_dir / f"FETCH-{stamp}.json"
    path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    bad = len(health_items)
    print(f"FETCH_JSON: {path}")
    print(f"SEED_HEALTH: {len(rows) - bad}/{len(rows)} 正常" + (f" · {bad} 个异常" if bad else ""))
    for h in health_items:
        print(f"  {h['status']}: {h['title']} · {h['url']}")
    stages = snapshot["funnel"]["stages"]
    print("FUNNEL: " + " → ".join(f"{s['k']} {s['n']}" for s in stages))
    return 0 if bad == 0 else 0  # 异常记入快照，不阻断出简报


if __name__ == "__main__":
    raise SystemExit(main())
