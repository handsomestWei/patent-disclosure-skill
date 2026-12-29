---
name: patent-application
description: "申请文件：从交底撰写或迭代权利要求书、说明书、摘要与说明书附图；规划发明母案与分案并核对原始披露；独立审阅申请稿或代理回稿。须显式触发。撰写四件套须有交底目录，审稿只需来稿，不代改。"
user-invocable: false
---

# 申请文件

## 用途

把已有交底写成申请文件四件套（Markdown + Word + 黑白图），逐特征核对权要来源，歧义和缺口写入问题清单，不阻塞其他有依据的内容。也可独立审稿，按影响列出可定位、可复核的问题。

## 何时用

- 审稿 / 专利审稿 / 帮我审申请稿 / 代理稿核对 / 回稿检查：须明确要求审阅。成稿时自动附核对页，不自动进入审稿。
- 申请文件 / 申请底稿 / 申报材料 / 权利要求书 / `/申请底稿` / `/patent-apply`，或发明母案与分案的规划、撰写或核验：须点名。案卷会稿调度只视为点名撰写。

## 输入

审稿只需待审申请稿（Word / PDF / Markdown 或正文），可审代理回稿或本包生成的指定版本。交底或研发材料、上一版、首次提交文件均可选。

写四件套须**指定交底材料目录**，迭代可沿用上一版记录。

四件套使用同案交底产出：交底书（时间戳 `.md`，有则兼用 `.docx`）；发明用正文（框图/流程在 mermaid 里）；实用新型用 `structure_schema` + `figure_plan` + 入文线稿；外观用 `appearance_schema` + `figure_plan` + 入文实拍/线稿。发明人/申请人未填只记清单，不终止、不挡案卷轮次。发明分案的补充材料见 `prompts/divisional.md`。

可选：用户点名的蒸馏档（文风与权要切法），按 `prompts/distill_ref.md` 读取，只辅助写法，不提供事实。

## 步骤

**先按意图分流。** 点名审稿时只走 **`Read`** `prompts/review/intake.md` 及其指引，提取来稿、核对、交付即结束。无需交底目录，不走下列撰写流程。仅要求重出申请稿核对页时按第 6 步单独出页。

1. **`Read`** `prompts/guardrails.md` → `intake.md`。发明分案按 `divisional.md` 决定本轮交付。只交规划或核对稿时：写完 `分案核对稿.md` 后跑 `emit_divisional_html.py --dir <产出目录>`，见到 `DIVISIONAL_HTML` 再结束。Agent 不读、不回写 HTML。只写交底时转发明交底流程。
2. 已有申请产出上改稿（未要求整案重写）：**`Read`** `iteration_context.md` → `iteration.md`，按需读 `distill_ref.md`。发明分案先核本轮改动，支持不足时仅交分案核对稿和专页。另存新稿、用 `compare_claims.py` 对照权要改动并校验后，按第 6 步交付，保留修订记录。
3. 按 `prompts/material_gate.md` 跑 `tools/material_gate.py --case-dir <交底目录>`（点名文件加 `--disclosure`）；退出码 2 则停。发明/实用新型先读 `APPLICATION_EVIDENCE`，缺证据不升级。再按需 `Read` `prompts/distill_ref.md`，有蒸馏参考才跑 `tools/distill_ref.py` 并逐条适配
4. 发明 / 实用新型：`claim_strategy.md` → `claims_builder.md`（逐特征和组合溯源，运行 `check_claim_support.py`）→ `figure_plan.md` → `figures.md` → `specification_builder.md` → `numeral_register.md` → `consistency.md`
5. 外观：跳过第 4 步，`Read` `references/design_view_cnipa.md` → `design_application.md`，跑本包 `check_design_views.py`。
6. 首次成稿和迭代另存均在校验后 **`Read`** `issues.md`，整理 `问题清单.md`，再跑 `emit_application_docx.py --dir <本轮目录>`。默认同时生成 `申请稿核对-*.html`，即使权要 Word 被拦截也生成。外观、跳过 Word 或单独重出页面用 `emit_application_review_html.py --dir <本轮目录>`，不据已有 Word 推定本轮出具。

整仓路径：`python skills/patent-application/tools/…`。

```bash
python skills/patent-application/tools/emit_divisional_html.py --dir outputs/patent-application/{案件标识}_{时间戳}
```

## 护栏

- 审稿默认只读，不覆盖、不代改、不自动入库或外发，不沿用原稿的「已核」状态。只有来稿时只核文内一致性；缺首次提交文件不得声称已核修改依据。见 `prompts/review/guardrails.md`。
- 撰写细则 `prompts/guardrails.md`。脚本只用本包 `tools/`。
- 正式权要逐项回到同版交底，已提交的修改、分案回到首次提交文件。无支持或待确认的限定不得进入正式稿；不能通过溯源时标明未完成并交问题清单，不称四件套齐备。
- 蒸馏档与交底或本包规定冲突时，以交底和本包为准，跳过该条并在交付里说明。
- 核对页只供人审阅，不是正式申请文件。Agent 不读、不回写 HTML；改稿依据原件、Markdown、YAML 和核验记录。

## 产出物

审稿单独写 `outputs/patent-application/review/{案件标识}_{时间戳}/`：`审稿意见.md`、`review.json`，默认附 `审稿核对-*.html`。不生成四件套。

`outputs/patent-application/{案件标识}_{时间戳}/`：本版申请文件、`问题清单.md`（外观另有 `视图检查清单.md`）和一份可离线打开的单文件 `申请稿核对-*.html`。对话末块 **交付后请确认** 给出清单路径、关键待决事项及 `APPLICATION_REVIEW_HTML:` 返回的页面路径；若报 `APPLICATION_REVIEW_HTML_ERROR:` 或未生成，明确说明失败。

发明分案按 `prompts/divisional.md` 先交规划或核对结果，再按用户要求及材料情况进入四件套。写了 `分案核对稿.md` 时另有 **`分案核对-*.html`**（给人看；单文件）。Agent 不读 HTML。
