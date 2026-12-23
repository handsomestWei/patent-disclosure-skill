---
name: patent-application
description: "申请文件：把已有交底写成权利要求书、说明书、摘要与说明书附图；规划发明母案与分案并核对原始披露。四件套须指定交底目录。内容争议写入问题清单，交付后请确认须摘要清单。已有产出上改稿则另存新时间戳目录。须显式触发。"
user-invocable: false
---

# 申请文件

## 用途

把已有交底写成权利要求书、说明书、摘要与说明书附图（四件套：Markdown + Word + 黑白图）。逐特征核对权要来源，歧义和缺口写入问题清单，不阻塞其他有依据的内容。

## 何时用

须用户点名（申请文件 / 申请底稿 / 申报材料 / 权利要求书 / `/申请底稿` / `/patent-apply`，或发明母案与分案的规划、撰写或核验）。写四件套须**指定交底材料目录**。案卷会稿调度本包时视为已点名，仍须有交底目录。

## 输入

四件套使用同案交底产出：交底书（时间戳 `.md`，有则兼用 `.docx`）；发明用正文（框图/流程在 mermaid 里）；实用新型用 `structure_schema` + `figure_plan` + 入文线稿；外观用 `appearance_schema` + `figure_plan` + 入文实拍/线稿。发明人/申请人未填只记清单，不终止、不挡案卷轮次。发明分案的补充材料见 `prompts/divisional.md`。

可选：用户点名的蒸馏档（文风与权要切法），按 `prompts/distill_ref.md` 读取，只辅助写法，不提供事实。

## 步骤

1. **`Read`** `prompts/guardrails.md` → `intake.md`。发明分案按 `divisional.md` 决定本轮交付。只交规划或核对稿时：写完 `分案核对稿.md` 后跑 `emit_divisional_html.py --dir <产出目录>`，见到 `DIVISIONAL_HTML` 再结束。Agent 不读、不回写 HTML。只写交底时转发明交底流程。
2. 已有申请产出上改稿（未要求整案重写）：**`Read`** `iteration_context.md`；若为发明分案，按 `divisional.md` 核对本轮改动，支持不足时仅交核对稿并出 HTML。材料支持改动时按 `iteration.md` 另存新稿（有蒸馏参考同样先按 `distill_ref.md` 读取），到此结束
3. 按 `prompts/material_gate.md` 跑 `tools/material_gate.py --case-dir <交底目录>`（点名文件加 `--disclosure`）；退出码 2 则停。发明/实用新型先读 `APPLICATION_EVIDENCE`，缺证据不升级。再按需 `Read` `prompts/distill_ref.md`，有蒸馏参考才跑 `tools/distill_ref.py` 并逐条适配
4. 发明 / 实用新型：`claim_strategy.md` → `claims_builder.md`（逐特征和组合溯源，运行 `check_claim_support.py`）→ `figure_plan.md` → `figures.md` → `specification_builder.md` → `numeral_register.md` → `consistency.md`
5. 外观：先 `Read` `references/design_view_cnipa.md`，只走 `design_application.md`；跑本包 `check_design_views.py`
6. 本包 `tools/emit_application_docx.py` 出 Word；**`Read`** `issues.md`，写 `问题清单.md`（不入正式文件），并在**同一条交付回复**末块 **`## 交付后请确认`** 给出路径、摘要条目、请用户先看清单

整仓路径：`python skills/patent-application/tools/…`。

```bash
python skills/patent-application/tools/emit_divisional_html.py --dir outputs/patent-application/{案件标识}_{时间戳}
```

## 护栏

- 细则 `prompts/guardrails.md`。Word 与附图脚本只用本包 `tools/`。
- 正式权要逐项回到同版交底，已提交的修改、分案回到首次提交文件。无支持或待确认的限定不得进入正式稿；不能通过溯源时标明未完成并交问题清单，不称四件套齐备。
- 蒸馏档与交底或本包规定冲突时，以交底和本包为准，跳过该条并在交付里说明。
- Agent 不读、不回写分案核对 HTML；写作包只读 Markdown。四件套与问题清单不另出 HTML。

## 产出物

`outputs/patent-application/{案件标识}_{时间戳}/`：四件套（Markdown + Word + 黑白图）+ 旁路 `问题清单.md`（外观另有 `视图检查清单.md`）。对话末块标题 **交付后请确认**。

发明分案按 `prompts/divisional.md` 先交规划或核对结果，再按用户要求及材料情况进入四件套。写了 `分案核对稿.md` 时另有 **`分案核对-*.html`**（给人看；单文件）。Agent 不读 HTML。
