#!/usr/bin/env python
"""保护型 1+N：把 fence/ 下的 yaml 写成单文件 HTML（保护圈 / 族树 / 绕行路线 / 功效矩阵 / 立项校验）。

  python tools/emit_fence_html.py --dir outputs/案/fence
  python tools/emit_fence_html.py --dir outputs/案/fence --offline
"""
from __future__ import annotations

import argparse
import html
import json
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

_TOOLS = Path(__file__).resolve().parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from family_lib import validate_family
from layout_lib import validate_design_around, validate_matrix
from route_lib import (
    BATCH_ZH,
    BATCHES,
    COMMERCIAL_ZH,
    DENSITY_ZH,
    DISP_ZH,
    MOVE_ZH,
    N_CLASS,
    N_CLASS_HINT,
    N_CLASS_ZH,
    STATUS_ZH,
    _text,
    build_model,
    display_path,
    validate_links,
)
from scorecard_lib import (
    CONCLUSION,
    GROUP_SHORT,
    _load_yaml,
    gate_rows,
    item_score,
    load_table,
    score_answers,
    tier_of,
)
from stdio_utf8 import ensure_utf8_stdio

HTML_DIR = _TOOLS / "html"
REPO_SLUG = "handsomestWei/patent-disclosure-skill"
DISCLAIMER = "保护型 1+N 立项草案，用于决定这一轮写哪几件交底，不是价值评估、授权预测或法律意见。"
FILING_DEFAULT = "核心与本轮外围同日提交。核心正文不写外围细节，避免成为外围的抵触申请；下轮外围宜在核心公布前提交。"
FILING_EXISTING = "核心已申请或已授权：外围宜在核心公布前提交，避免核心成为外围的现有技术。"
ROLE_ZH = {"core": "核心", "satellite": "外围"}
TYPE_ZH = {"invention": "发明", "utility_model": "实用新型", "design": "外观"}
TYPE_SHORT = {"invention": "发明", "utility_model": "实用", "design": "外观"}
SOURCE_ZH = {
    "disclosure": "首篇交底",
    "draft": "草稿 / 项目材料",
    "application": "核心申请文件",
    "patent": "核心专利解读",
}
DENSITY_SHORT = {"dense": "已较多", "sparse": "有差异", "unchecked": "待核"}
STATUS_TAG = {
    "blocked": "已挡",
    "planned": "下轮挡",
    "open": "未挡",
    "pending": "待核",
    "idle": "不会走",
}
STATUS_LONG = {
    "blocked": "已有权要或本轮交底挡住",
    "planned": "已立项，下轮提交后挡住",
    "open": "竞品可借此绕开",
    "pending": "商业上是否会走还不清楚",
    "idle": "商业上不会走，不必堵",
}
VIEW_ZH = {
    "ring": "保护圈",
    "tree": "族树",
    "routes": "绕行路线",
    "matrix": "功效矩阵",
    "check": "立项校验",
}
EXISTING_ZH = {
    "yes": "已申请",
    "core_tag": "核心已申请",
    "blocked_by_core": "核心已申请，权要已挡住",
}


def view_dict() -> dict[str, Any]:
    """页面字典：共用对照来自 route_lib，仅页面用的短标签写在本文件。"""
    return {
        "role": ROLE_ZH,
        "n_class": dict(N_CLASS_ZH),
        "n_class_hint": dict(N_CLASS_HINT),
        "patent_type": TYPE_ZH,
        "patent_type_short": TYPE_SHORT,
        "batch": dict(BATCH_ZH),
        "move": dict(MOVE_ZH),
        "disposition": dict(DISP_ZH),
        "commercial": dict(COMMERCIAL_ZH),
        "density": dict(DENSITY_ZH),
        "density_short": DENSITY_SHORT,
        "source_kind": SOURCE_ZH,
        "route_status": STATUS_TAG,
        "route_status_long": STATUS_LONG,
        "view": VIEW_ZH,
        "existing": EXISTING_ZH,
        "order": {
            "n_class": list(N_CLASS),
            "batch": list(BATCHES),
            "route_status": ["open", "pending", "planned", "blocked", "idle"],
            "view": ["ring", "tree", "routes", "matrix", "check"],
        },
    }


def _empty_repo() -> dict[str, Any]:
    return {"url": f"https://github.com/{REPO_SLUG}", "stars": None, "forks": None}


def repo_meta(offline: bool) -> dict[str, Any]:
    """生成时请求一次 GitHub 取 star / fork 并写进文件；页面打开后不再联网。"""
    meta = _empty_repo()
    if offline:
        return meta
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO_SLUG}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "patent-layout"},
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            body = json.load(resp)
            meta["stars"] = int(body.get("stargazers_count") or 0)
            meta["forks"] = int(body.get("forks_count") or 0)
    except Exception:
        pass
    return meta


def load_bundle(fence_dir: Path) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for key in ("family", "design_around", "matrix", "decompose", "scorecard"):
        path = fence_dir / f"{key}.yaml"
        if path.is_file():
            out[key] = _load_yaml(path)
        elif key == "family":
            raise FileNotFoundError(f"缺少 {path}")
        else:
            out[key] = {}
    return out


def check_bundle(bundle: dict[str, dict[str, Any]]) -> list[str]:
    """出页面前把会误导覆盖计数的错拦住；完整校验仍以 check_layout.py 为准。"""
    family = bundle.get("family") or {}
    if not family:
        return ["缺少 family.yaml"]
    around = bundle.get("design_around") or {}
    matrix = bundle.get("matrix") or {}
    errors = list(validate_family(family))
    if around.get("rows"):
        errors += validate_design_around(around)
    if matrix.get("cells"):
        errors += validate_matrix(matrix)
    errors += validate_links(family, around, matrix)
    return list(dict.fromkeys(errors))


def _score(answers: dict[str, Any], case_dir: Path) -> dict[str, Any] | None:
    if not answers:
        return None
    table = load_table(case_dir)
    res = score_answers(table, answers)
    raw = answers.get("items") or {}
    rows = []
    for item in table["items"]:
        iid = str(item["id"])
        cell = raw.get(iid) or {}
        rows.append(
            {
                "group": item["group"],
                "group_zh": GROUP_SHORT.get(str(item["group"]), str(item["group"])),
                "id": iid,
                "prompt": _text(item.get("prompt_zh")),
                "score": item_score(raw, iid),
                "evidence": _text(cell.get("evidence") if isinstance(cell, dict) else ""),
            }
        )
    tier = tier_of(res)
    return {
        "rows": rows,
        "gates": gate_rows(table, answers, res),
        "tier": tier,
        "conclusion": CONCLUSION[tier],
        "earned": res["earned"],
        "max": res["max_possible"],
        "table_title": _text(table.get("title_zh")),
        "disclaimer": _text(table.get("disclaimer_zh")),
    }


def build_view_data(
    bundle: dict[str, dict[str, Any]],
    *,
    case_dir: Path,
    repo: dict[str, Any] | None = None,
    generated: str | None = None,
) -> dict[str, Any]:
    family = bundle["family"]
    model = build_model(bundle)
    nodes = model["nodes"]
    existing = any(n["existing"] for n in nodes if n["role"] == "core")
    return {
        "meta": {
            "case_id": _text(family.get("case_id")) or case_dir.name,
            "case_title": _text(family.get("case_title")) or _text(family.get("title")),
            "protect_target": _text(family.get("protect_target")) or _text(family.get("case_title")),
            "source": _text(family.get("source_disclosure")),
            "source_kind": _text(family.get("source_kind")) or "disclosure",
            "geography_note": _text(family.get("geography_note")) or "本趟只出中国交底。",
            "filing_note": _text(family.get("filing_note")) or (FILING_EXISTING if existing else FILING_DEFAULT),
            "generated": generated or datetime.now().strftime("%Y-%m-%d %H:%M"),
            "disclaimer": DISCLAIMER,
            "repo": repo or _empty_repo(),
        },
        "features": [{"id": k, "text": v, "qualified_id": model["qualified_ids"].get(k)}
                     for k, v in model["features"].items()],
        "nodes": nodes,
        "deps": model["deps"],
        "routes": model["routes"],
        "matrix": model["matrix"],
        "score": _score(bundle.get("scorecard") or {}, case_dir),
        "dict": view_dict(),
    }


def noscript_html(data: dict) -> str:
    """禁用脚本时的降级：只列节点与绕行路线，保证表格照样能读。"""
    esc = html.escape

    def batch_zh(n: dict) -> str:
        return EXISTING_ZH["yes"] if n["existing"] else BATCH_ZH[n["batch"]]

    rows = "".join(
        f"<tr><td>{esc(n['id'])}</td><td>{esc(batch_zh(n))}</td><td>{esc(n['title'])}</td><td>{esc(n['necessary'])}</td></tr>"
        for n in data["nodes"]
    )
    rts = "".join(
        f"<tr><td>{esc(r['id'])}</td><td>{esc(r['path'])}</td><td>{esc(STATUS_ZH[r['status']])}</td>"
        f"<td>{esc('、'.join(b['id'] for b in r['blockers']))}</td></tr>"
        for r in data["routes"]
    )
    return (
        '<div class="nojs"><p>浏览器未启用脚本，下面只列节点与绕行路线。启用脚本后可查看保护圈、族树与功效矩阵。</p>'
        f'<p>{esc(data["meta"]["disclaimer"])}</p>'
        f"<table><thead><tr><th>编号</th><th>批次</th><th>标题</th><th>必要特征</th></tr></thead><tbody>{rows}</tbody></table>"
        f"<table><thead><tr><th>路线</th><th>竞品可能怎么做</th><th>状态</th><th>由谁挡</th></tr></thead><tbody>{rts}</tbody></table></div>"
    )


def render_html(data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/").replace("<!--", "<\\!--")
    out = (HTML_DIR / "fence_view.html").read_text(encoding="utf-8-sig")
    out = out.replace("__DOC_TITLE__", html.escape(f"专利布局 · 保护型 1+N · {data['meta']['case_title']}"))
    out = out.replace("/*__CSS__*/", (HTML_DIR / "fence_view.css").read_text(encoding="utf-8-sig"))
    out = out.replace("<!--__NOSCRIPT__-->", noscript_html(data))
    out = out.replace("/*__FENCE_DATA__*/", payload)
    out = out.replace("/*__JS__*/", (HTML_DIR / "fence_view.js").read_text(encoding="utf-8-sig"))
    return out


def write_fence_html(
    fence_dir: Path,
    *,
    offline: bool = True,
    repo: dict[str, Any] | None = None,
    generated: str | None = None,
    out: Path | None = None,
) -> Path:
    fence_dir = fence_dir.resolve()
    bundle = load_bundle(fence_dir)
    errors = check_bundle(bundle)
    if errors:
        raise ValueError("底稿未通过校验，先跑 check_layout.py: " + "; ".join(errors))
    data = build_view_data(
        bundle,
        case_dir=fence_dir.parent,
        repo=repo or repo_meta(offline),
        generated=generated,
    )
    path = out or (fence_dir / f"专利布局-{datetime.now().strftime('%Y%m%d-%H%M%S')}.html")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_html(data))
    return path


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description="写出保护型 1+N 单文件 HTML")
    ap.add_argument("--dir", required=True, help="outputs/{案件}/fence")
    ap.add_argument("--offline", action="store_true", help="不请求 GitHub，页面只显示仓库链接")
    ap.add_argument("--generated", default="", help="页面显示的生成时间（默认取当前时间）")
    ap.add_argument("--out", default="", help="输出路径（默认 fence/专利布局-{时间戳}.html）")
    args = ap.parse_args(argv)
    try:
        repo = repo_meta(args.offline)
        path = write_fence_html(
            Path(args.dir),
            repo=repo,
            generated=args.generated or None,
            out=Path(args.out) if args.out else None,
        )
    except Exception as exc:
        print(f"FENCE_HTML_ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"FENCE_HTML: {display_path(path)}")
    print(f"SIZE_KB: {path.stat().st_size // 1024}")
    print(f"REPO_STARS: {repo['stars'] if repo.get('stars') is not None else '未取到'}")
    print(f"REPO_FORKS: {repo['forks'] if repo.get('forks') is not None else '未取到'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
