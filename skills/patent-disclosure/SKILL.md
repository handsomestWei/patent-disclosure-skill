---
name: patent-disclosure
description: "中国专利交底书：发明/实用新型/外观设计的专利点挖掘、轻量查新与成文。发明和实用新型可按机构模板完成题名优化、验证仿真、工程线图和原生公式 Word 定稿。"
user-invocable: false
---

# 交底书编写

## 用途

挖专利点、轻量查新、写成发明 / 实用新型 / 外观设计交底书。发明 / 实用新型 / 外观是**包内三个目录**，不是三个可触发技能。分步指令在本包 **`prompts/`**。

## 何时用

用户说专利挖掘、交底书、查新、实用新型、外观设计，或 `/patent-disclosure`、`/交底书`。未显式指定类型时**默认发明**。  
「专利布局 / 专利围栏 / 族树 / 做围栏」不走本包，由根路由进入布局包。不要因写申请、读专利、对照表、做布局自动进入。

## 输入

发明人材料、项目目录、可选 `.tex`；类型与联系人在 `prompts/intake.md` 收敛，不全可推断并注明假设。`--type` 与 intake 一致。线稿、CAD、公式、Word 出图、PDF 转 md 用本包 `tools/`。

可选：用户点名的蒸馏档，按 `prompts/distill_ref.md` 读取第五、六章的切法，不提供事实。

## 工程定稿

发明和实用新型的新写、实质重构，以及指定机构模板的完整交底，按 [工程技术交底书定稿](references/engineering-disclosure.md) 执行。先用本包现有的材料扫描、类型挖掘、查新和结构工具，定稿时使用其中的题名、九大章节、可复现验证、原生公式、附图及交付规则。用户只要求局部修改时按指定范围编辑。用户选用特定模板时保留该模板。

工程定稿直接交付 .docx，附上实际验证结果和仍缺失的技术事实。下表中旧排版、公式图片和交付对话的约定适用于选择了旧流程的任务及对应外观分支。

## 步骤

| 步骤 | 文件 |
|------|------|
| Step 1 | `prompts/intake.md` |
| Step 2 | `prompts/project_scan.md`；有 `.tex` 再 `Read prompts/tex_scan.md` |
| Step 3–4 | `prompts/invention/` · `utility_model/` · `design/` 挖点 |
| 填表 / 线稿 | `prompts/fill_*`、`image_gen.md`、`*_lineart_*.md`；外观视图口径 `references/design_view_cnipa.md`；外观成文前 `tools/check_design_views.py`；结构案成文前 `tools/check_source_parts.py` |
| Step 5 | `prompts/prior_art_search.md`（轻量查新：3～4 个手段短语，LLM 摘要精排。有专利检索 MCP 则跳过公布站；否则一词一页） |
| Step 5.5 | 同文件「**D1 锁定与区别特征 Fk**」：主比对钉一篇最接近 + 逐特征表（可 D2 补行）+ **三态门禁**，落 `查新与区别定位_*.md`。三态都进 Step 6/7；**不过**仍成文但创造性降级 |
| 旁路 · 蒸馏参考 | 用户点名蒸馏档，或经根路由「组合路由」带来档案路径时，Step 5.5 之后 `prompts/distill_ref.md`；没有则跳过 |
| Step 6 | `prompts/disclosure_preview.md`：**默认不等人**，直接 Step 7。仅用户点名「预览 / 先看方向 / 确认后再写」才停。方向摘要写入定稿回复、**交付后请确认**之前 |
| Step 7 | 对应类型 `disclosure_builder.md` + `template_reference.md` |
| Step 8 | `prompts/disclosure_self_check.md` |
| 迭代 | `iteration_context.md` / `merger.md` / `correction_handler.md` |
| 交付对话 | 定稿回复末块 `prompts/delivery_confirm.md`（标题固定 **交付后请确认**；首篇可提示专利布局口令，不进入布局流程） |

查新：`prompts/prior_art_search.md`。有专利检索 MCP 则走 A0、跳过公布站；否则脚本 `tools/crawl/cnipa_epub_search.py`（整仓路径 `skills/patent-disclosure/tools/crawl/cnipa_epub_search.py`）。

## 护栏

- 细则在各步 prompt。
- 禁止假 D1，禁止空喊创新性强。未披露部件写入 `uncertain`，不进入权要或说明书。
- 蒸馏档与删除测试或本包规定冲突时，以本案为准，跳过该条并在交付里说明。
- 用户点名专利布局时停本包，由根路由进入布局包；本包交付末块只提示口令，不跑分解或分件。

## 产出物

交底书 Markdown + Word，查新与区别定位稿，可选 schema / 线稿 / 公式图。对话末块标题 **交付后请确认**。
