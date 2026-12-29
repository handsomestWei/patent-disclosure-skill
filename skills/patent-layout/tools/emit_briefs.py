#!/usr/bin/env python
"""给每个本轮节点出一份分件简报，交给交底包当带约束的输入材料。

  python tools/emit_briefs.py --dir outputs/案/fence

写出 fence/briefs/{节点id}.md 与 fence/briefs/INDEX.md。简报只由本脚本从 yaml 渲染：
模型把要说的话写进 yaml 字段（why / distinct_from_core / note …），不要手改简报。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

_TOOLS = Path(__file__).resolve().parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from emit_fence_html import check_bundle, load_bundle
from route_lib import (
    BATCH_ZH,
    DENSITY_ZH,
    N_CLASS_HINT,
    N_CLASS_ZH,
    _text,
    build_model,
    display_path,
    routes_of,
    writing_nodes,
)
from stdio_utf8 import ensure_utf8_stdio

TYPE_ZH = {"invention": "发明", "utility_model": "实用新型", "design": "外观设计"}
CORE_RULES = (
    "以核心件为基准做迭代（交底包 `iteration_context.md` → `correction_handler.md` 或 `merger.md`），**另存新时间戳**，不覆盖核心件。",
    "第五章只留上面的独权必要特征。从核心件拿掉的内容按「去向」处理：下放从属的写成从属退路，转外围的不在本件展开，其余删除。",
    "不重跑整案挖点；第三、六章按新的第五章联动调整。",
)
SAT_WRITE = {
    "improve": "按「改进」写：改进了核心里的哪个结构或参数组合，能脱离核心单独实施。",
    "alternative": "按「替代实现」写：给出与核心不同的另一种实现，竞品这样绕开核心时由本件挡住。",
    "scenario": "按「场景」写：核心用到哪个工况、场景或产品形态上，不改核心本身。",
    "chain": "按「上下游」写：检测、接口、制备、装配或使用方法里，核心之外的一环。",
}
COMMON_RULES = (
    "查新只搜本件的必要特征，结果写进本篇 1.1；不抄核心件的对比清单。",
    "不对这一件再开一轮布局；不自动进入申请文件或案卷。",
    "文件名：`{案件}_{节点id}_{YYYYMMDDHHmmss}.md`（及同名 docx），写在 `outputs/{案件}/` 下。",
    "写完后把 md 路径记回 `family.yaml` 本节点的 `disclosure_md`，再重出布局页面。",
)


def _numbered(rules: list[str]) -> list[str]:
    return [f"{i}. {x}" for i, x in enumerate(rules, 1)]


def _cell_lines(mx: dict[str, Any], node: dict[str, Any]) -> list[str]:
    means = {m["id"]: m["label"] for m in mx["means"]}
    effects = {e["id"]: e["label"] for e in mx["effects"]}
    out = []
    for key in node["cells"]:
        c = mx["cells"][key]
        m, e = key.split("|", 1)
        line = f"- **{m} × {e}**（{means.get(m, m)} × {effects.get(e, e)}）· {DENSITY_ZH.get(c['density'], c['density'])}"
        if c["query"]:
            hits = c["hits"] if c["hits"] is not None else "—"
            line += f"：检索词「{c['query']}」，候选 {hits}，已核同篇关联 {c['support_count']} 篇"
        if c["pubs"]:
            line += "，代表 " + "、".join(c["pubs"])
        out.append(line + "。")
        for r in c["relations"]:
            out.append(f"  - {r['pub_number']} {r['locator']}：{r['quote']}")
        if c["note"]:
            out.append(f"  - 判断依据：{c['note']}")
    return out


def _route_lines(routes: list[dict[str, Any]], deps: list[dict[str, Any]], self_id: str) -> list[str]:
    dep_text = {d["id"]: d["text"] for d in deps}
    out = []
    for r in routes:
        by = []
        for b in r["blockers"]:
            if b["kind"] == "dep":
                by.append(f"{b['id']}（{dep_text.get(b['id'], '')}）")
            elif b["kind"] == "core":
                by.append("核心独权")
            else:
                by.append("本件" if b["id"] == self_id else f"外围 {b['id']}")
        out.append(
            f"- **{r['id']} {r['label']}**（{r['move_zh']} · 针对 {r['feature'] or '—'} {r['feature_text']}）：{r['path']}"
            f" —— 由 {'、'.join(by) or '无人'} 挡"
        )
        if r["note"]:
            out.append(f"  - 说明：{r['note']}")
    return out


def _dep_tree_lines(model: dict[str, Any], node: dict[str, Any]) -> list[str]:
    own = [d for d in model["deps"] if d["core"] == node["id"]]
    parent_of = {d["id"]: d["parent"] for d in own}

    def depth(did: str) -> int:
        k, p = 0, parent_of[did]
        while p in parent_of:
            k, p = k + 1, parent_of[p]
        return k

    out = ["从属退路（写在从属口径与实施例，不进独权）：", ""]
    for d in own:
        blocked = "，".join(r["id"] for r in model["routes"] if any(b["id"] == d["id"] for b in r["blockers"]))
        line = f"{'  ' * depth(d['id'])}- **{d['id']}** {d['text']}"
        if d["note"]:
            line += f"（{d['note']}）"
        if blocked:
            line += f" —— 挡 {blocked}"
        out.append(line)
    return out


def render_brief(model: dict[str, Any], family: dict[str, Any], node: dict[str, Any], *, generated: str) -> str:
    is_core = node["role"] == "core"
    kind = "核心" if is_core else f"外围 · {N_CLASS_ZH.get(node['cls'], node['cls'])}"
    L: list[str] = [f"# 分件简报 · {node['id']} {node['title']}", ""]
    L += [
        "> 由 `tools/emit_briefs.py` 从布局底稿生成，是写这一件交底时的**约束输入**。",
        "> 技术事实只认核心件与项目材料；本简报不提供事实，材料没有的结构标未决，不编。",
        "",
        "## 这一件是什么",
        "",
        "| 项 | 内容 |",
        "|---|---|",
        f"| 节点 | **{node['id']}**（{kind}） |",
        f"| 类型 | {TYPE_ZH.get(node['type'], node['type'])} |",
        f"| 拟题 | {node['title']} |",
        f"| 批次 | {BATCH_ZH[node['batch']]} |",
        f"| 核心件 | `{_text(family.get('source_disclosure'))}` |",
        f"| 简报生成 | {generated} |",
        "",
        "## 必要特征（第五章保护点只留这些）",
        "",
        node["necessary"],
        "",
    ]
    if is_core:
        if node["independent"]:
            L += ["独权必要特征（突围稿里的编号）：", ""]
            for f in node["independent"]:
                source = f"（`{f['qualified_id']}`）" if f.get("qualified_id") else ""
                L.append(f"- **{f['id']}** {f['text']}{source}")
            L.append("")
        if any(d["core"] == node["id"] for d in model["deps"]):
            L += _dep_tree_lines(model, node) + [""]
        if node["slim_note"] or node["slim"]:
            L += ["从核心件拿掉（不要原样留在独权里）：", ""]
            if node["slim_note"]:
                L.append(f"- {node['slim_note']}")
            for s in node["slim"]:
                to = f"→ {s['to']}" if s["to"] else "→ 不写入本件"
                how = f"（{s['how']}）" if s["how"] else ""
                L.append(f"- {s['item']} {to}{how}")
            L.append("")
    else:
        if node["distinct"]:
            L += ["与核心的差异（本件必须能与核心区分开）：", "", node["distinct"], ""]
        write_how = SAT_WRITE.get(node["cls"]) or N_CLASS_HINT.get(node["cls"], "")
        L += [f"类别写法：**{N_CLASS_ZH.get(node['cls'], node['cls'])}** —— {write_how}", ""]
    blocked = routes_of(model["nodes"], model["deps"], model["routes"], node["id"])
    L += ["要挡住的绕行路线（技术方案必须真的覆盖这些绕法）：", ""]
    if blocked:
        L += _route_lines(blocked, model["deps"], node["id"])
    else:
        L.append("- 独权与从属退路暂未对应绕行路线。" if is_core else "- 这件是延伸保护，不对应具体绕行路线。")
    L.append("")
    if node["why"]:
        L += ["为何单独立项" if node["batch"] == "now" else "为何先放下", "", node["why"], ""]
    L += ["功效矩阵位置（分件查新的起点，仍须按本件必要特征重新查）：", ""]
    L += _cell_lines(model["matrix"], node) or ["- 未落在任何矩阵格。"]
    L.append("")
    L += ["写法约束", ""]
    if is_core:
        L += _numbered(list(CORE_RULES) + list(COMMON_RULES))
    else:
        rules = [
            f"按本件类别新写一篇交底，走交底包对应类型的成文流程（`disclosure_builder.md` + `template_reference.md`）。",
            "不把核心的必要特征再写一遍；本件要能与核心区分开，并能脱离核心单独实施。",
        ]
        if blocked:
            rules.append("技术方案要真的覆盖上面列出的绕行路线。")
        rules.append("缺图 / 缺 schema：按交底包对应类型的填表与线稿提示词补；材料没有就停，标未决。")
        L += _numbered(rules + list(COMMON_RULES))
    L += [
        "",
        "底稿：上一级目录的 `family.yaml` / `design_around.yaml` / `matrix.yaml`。布局页面只给人看，不要读。",
        "",
    ]
    return "\n".join(L)


def write_briefs(fence_dir: Path, *, generated: str | None = None) -> dict[str, Any]:
    fence_dir = fence_dir.resolve()
    bundle = load_bundle(fence_dir)
    errors = check_bundle(bundle)
    if errors:
        raise ValueError("底稿未通过校验，先跑 check_layout.py: " + "; ".join(errors))
    family = bundle["family"]
    model = build_model(bundle)
    todo = writing_nodes(model["nodes"])
    if not todo:
        raise ValueError("本轮没有要写的节点；先把节点批次改为 now 再出简报")
    stamp = generated or datetime.now().strftime("%Y-%m-%d %H:%M")
    out_dir = fence_dir / "briefs"
    out_dir.mkdir(parents=True, exist_ok=True)
    now_ids = {n["id"] for n in todo}
    items: list[dict[str, Any]] = []
    removed: list[str] = []
    # 节点改回下轮 / 储备后旧简报不再有效：只删以已知节点 id 命名的那一份，别的不碰。
    for n in model["nodes"]:
        if n["id"] not in now_ids:
            stale = out_dir / f"{n['id']}.md"
            if stale.is_file():
                stale.unlink()
                removed.append(n["id"])
    for n in todo:
        path = out_dir / f"{n['id']}.md"
        with path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(render_brief(model, family, n, generated=stamp))
        items.append(
            {
                "id": n["id"],
                "role": n["role"],
                "n_class": None if n["role"] == "core" else n["cls"],
                "patent_type": n["type"],
                "path": display_path(path),
                "disclosure_md": n["disclosure_md"],
            }
        )
    idx = [
        "# 分件简报索引",
        "",
        f"生成于 {stamp}。只列本轮要写的节点；每份简报是写该件交底时的约束输入，由 `tools/emit_briefs.py` 生成。",
        "",
        "| 节点 | 角色 | 类型 | 简报 | 交底稿 |",
        "|---|---|---|---|---|",
    ]
    for it in items:
        if it["role"] == "core":
            role = "核心"
        else:
            role = f"外围 · {N_CLASS_ZH.get(it['n_class'] or '', it['n_class'])}"
        done = f"`{it['disclosure_md']}`" if it["disclosure_md"] else "未出稿"
        idx.append(f"| {it['id']} | {role} | {TYPE_ZH.get(it['patent_type'], it['patent_type'])} | `{it['path']}` | {done} |")
    with (out_dir / "INDEX.md").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(idx) + "\n")
    return {"dir": display_path(out_dir), "items": items, "removed": removed}


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description="写出本轮各节点的分件简报")
    ap.add_argument("--dir", required=True, help="outputs/{案件}/fence")
    ap.add_argument("--generated", default="", help="简报显示的生成时间（默认取当前时间）")
    args = ap.parse_args(argv)
    try:
        result = write_briefs(Path(args.dir), generated=args.generated or None)
    except Exception as exc:
        print(f"BRIEFS_ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"BRIEFS_JSON:{json.dumps(result, ensure_ascii=False)}")
    print(f"BRIEFS_OK:{len(result['items'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
