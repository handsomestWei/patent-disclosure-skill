---
name: patent-chart
description: "权利要求对照表：独权拆成技术特征，逐格比对对比文件/产品/标准，附证据与强弱。用于无效对照、FTO 初筛、侵权/EoU、SEP、可专利性底稿。须点名。不出法律意见。"
user-invocable: false
---

# 权利要求对照表

## 用途

把独权（默认兼从权）拆成技术特征，逐格比对对比文件 / 产品 / 标准，附证据与强弱。用于无效对照、FTO 初筛、侵权/EoU、SEP、可专利性、审查答复驳回映射。本包只填矩阵并导出。左列特征、右列原文、补搜命中由解读包 / 检索包生产。

## 何时用

须用户点名（对照表 / claim chart / 无效对照 / FTO 初筛 / 侵权对照 / `/patent-chart`）。

## 输入

左列须有公开号 / PDF / 权要 / `claim_features.json` / 交底 5.1。按 `prompts/intake.md` 先 `--alloc`，一次提取已有场景和左右列，只追问影响分析的缺项。收齐并写入 `intake.json`，`INTAKE_OK:1` 后才分析。

## 步骤

**先 `Read` `prompts/guardrails.md`，再 `Read` `prompts/intake.md`。**

派工必须先 `Read` 对方 `SKILL.md`，再按其流程跑**该包** `tools/`。解读包被对照表派工时：Obsidian 未就绪则降级 `outputs/patent_reader/`；`claim_features.json` 仍拆从权，**填格默认只写入独权行**，用户点名连从权再加行。

1. `prompts/guardrails.md` → `intake.md`（先 `--alloc`；三件套不齐只提问。收齐并 `INTAKE_OK:1` 后才分析）
2. 缺 `claim_features.json` 或对照专利的 `description_paragraphs.json` → **`Read` `skills/patent-reader/SKILL.md`**。对照表只要这两份文件（从属权也拆进特征行）。不写通俗笔记、不入库、不裁附图。全文按解读包第 1 步取证（有专利 MCP 时先经它取，否则 `fetch_patent_pdf.py`）。都下不来就请用户给 PDF。
3. 用户允许补 D 且有空格 → **`Read` `skills/patent-search/SKILL.md`**，再按其 `covers_rank.md` 出旁路（有专利 MCP 且没有现成检索列表时，候选经它补搜）
4. `prompts/fill_chart.md` 按左列 `qualified_id` 关联各格及驳回点，不能合并跨权同名 F1。逐格填 `verification` 与 `strength`（跨列同色、书面对应说明、完整摘录）；未取得或未核标待核，不计覆盖，不据此排除 FTO 候选。摘要、链接和 `covers_feature=null` 只作入口。
5. `python skills/patent-chart/tools/emit_chart.py --json <payload.json> --into <INTAKE_DIR>`
6. 交付末块 **`Read` `prompts/delivery_confirm.md`**

## 护栏

- 细则 `prompts/guardrails.md`。

## 产出物

`outputs/patent-chart/{案件}/{会话}/`：**`intake.json`**（本轮输入归档）+ **`对照表-{场景}-{时间戳}.html`**（主交付，单文件，双击即开）+ **`chart.json`**（机读底稿）。HTML 含对照表 / 总览 / 权项读法 / 图例；`invalidity` 加「路径备忘」，`fto` 加「风险清单」，`infringement` 加「证据缺口」，`oa` 加「驳回映射」。不出 Excel。对话末块标题 **交付后请确认**。
