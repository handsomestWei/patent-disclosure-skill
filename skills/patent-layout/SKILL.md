---
name: patent-layout
description: "保护型 1+N 专利布局：分解 → 突围 → 功效矩阵 → 立项，出单文件 HTML（保护圈 / 族树 / 绕行路线 / 功效矩阵 / 立项校验）；确认后为每件出分件简报并派工交底包。触发：专利布局、专利围栏、族树、保护型 1+N、做围栏、/patent-layout。只护自己的核心，不做制衡型围别人。"
user-invocable: false
---

# 专利布局

## 用途

规划「这一轮写哪几件」：1 件核心 + N 件外围，护自己的技术。分解 → 突围路径 → 技术功效矩阵 → 立项，产出给人确认的单文件布局页面；用户确认后为每件出分件简报，交回交底包去写。本包只调度与出页面，不写交底正文。

## 何时用

须用户点名（专利布局 / 专利围栏 / 族树 / 保护型 1+N / 做围栏 / `/patent-layout`）。写交底、读专利、对照表都不自动进入；交底交付末块只提示口令，须用户再说触发词才进入。

## 输入

核心件（`prompts/intake.md` 判定起点）。格式先归一成可 `Read` 的 `.md` / 权要 JSON，再往下做：

- 已定稿的核心交底（默认；本仓交底产出的 `.md`，或用户自备交底 Word）
- 草稿 + 项目材料，用户点名要做
- 已提交或已定稿的申请文件（权利要求书 / 说明书）
- 已公开或已授权的核心专利：公开号、专利 PDF 或本地全文 → 组合路由派解读包

再加项目材料目录。缺技术事实就问人，不编。不把 Word 丢给交底包去「重新写一篇」。

## 组合路由

本包入口可自动派其他包或先转格式。经本表进入的包视为已点名。派工必须先 **`Read`** 对方 `SKILL.md`，再按其流程跑**该包** `tools/`。细则 `prompts/intake.md`、`references/handoff.md`。

| 用户给了什么 | 先做什么 | 交回本包 | 不要做 |
|---|---|---|---|
| 交底/申请 `.docx`，旁边没有同名 `.md` | 本包 `tools/import_core_docx.py` | 转出的 `.md` 当作核心件 | 不进交底包、不重写成文 |
| 公开号 / 专利 PDF / 本地专利全文 | **`Read` `skills/patent-reader/SKILL.md`**（布局派工） | `claim_features.json` + 通俗笔记路径 | 图谱扩展、入库、海外检索 |
| 已有同号 `claim_features.json`，用户未要求重读 | 跳过解读 | 该 JSON + 已有笔记 | 凭公开号猜权要 |

## 步骤

**先 `Read` `prompts/guardrails.md`，再 `Read` `prompts/intake.md`。** 当前阶段需要时，可一并读取分解、突围、矩阵等相关提示；不要为无关阶段预读全部文件。业务依赖仍按阶段落盘。派工时 **`Read`** 对方 `SKILL.md` 并按该包执行，对方包自己跑自己的 `tools/`。

| 阶段 | 再读 | 产出 |
|------|------|------|
| 起点、案件目录 | `prompts/intake.md` | — |
| 分解 | `prompts/decompose.md` | `decompose.yaml` |
| 突围 | `prompts/design_around.md` | `design_around.yaml` |
| 功效矩阵 | `prompts/matrix.md` | `matrix.yaml` |
| 立项 | `prompts/plan.md` | `family.yaml` + 页面 |
| 弱校验 | `prompts/score.md` | `scorecard.yaml`，立项校验写回页面 |
| 用户确认后 | `prompts/dispatch.md` | `briefs/`，逐件派工交底包 |
| 交付末块 | `prompts/delivery_confirm.md` | — |

```bash
python skills/patent-layout/tools/check_layout.py --family outputs/{案件}/fence/family.yaml --around outputs/{案件}/fence/design_around.yaml --matrix outputs/{案件}/fence/matrix.yaml
python skills/patent-layout/tools/check_scorecard.py -i outputs/{案件}/fence/scorecard.yaml --case-dir outputs/{案件}
python skills/patent-layout/tools/emit_fence_html.py --dir outputs/{案件}/fence
python skills/patent-layout/tools/emit_briefs.py --dir outputs/{案件}/fence
```

机读前缀：`LAYOUT_OK:` / `LAYOUT_ERROR:` / `LAYOUT_WARN:` / `LAYOUT_DOCX_MD:` / `LAYOUT_DOCX_ERROR:` / `SCORECARD_OPEN:` / `SCORECARD_BORDERLINE:` / `SCORECARD_JSON:` / `FENCE_HTML:` / `FENCE_HTML_ERROR:` / `BRIEFS_JSON:` / `BRIEFS_OK:` / `BRIEFS_ERROR:`。交接只传路径：`references/handoff.md`。脚本说明见 `tools/README.md`。

## 护栏

- 细则 `prompts/guardrails.md`。脚本只用本包 `tools/`。
- 只做保护型；本趟只出中国交底。**未确认立项，不分件**；确认只在对话里，不在文件里勾选。
- 未检索不得标空白；公开方案已较多或材料不够的节点不得列为本轮。
- 功效矩阵：有专利 MCP 时用它，否则用本包公布站副本。首页或分词并集 `hits` 仅为候选数；本轮新写节点所有对应格均须核实同篇原文手段与功效的实际关联并判为 `sparse`。缺证标 `unchecked`。
- 覆盖计数不是授权率、价值分；不写「高价值达标」。
- Agent 不读、不回写 HTML；不把 HTML 交给交底包当输入。

## 产出物

`outputs/{案件}/fence/`：**`专利布局-{时间戳}.html`**（主交付，单文件，双击即开）、五份 yaml（机读底稿）、`briefs/`（确认后每件一份分件简报）。交底正文在交底包目录。对话末块标题 **交付后请确认**。
