---
name: patent-disclosure
description: "中国专利交底书：发明/实用新型/外观设计的专利点挖掘、轻量查新与成文。"
user-invocable: false
---

# 交底书编写

## 用途

挖专利点、轻量查新、写成发明 / 实用新型 / 外观设计交底书。发明 / 实用新型 / 外观是**包内三个目录**，不是三个可触发技能。分步指令在本包 **`prompts/`**。

## 何时用

用户说专利挖掘、交底书、查新、实用新型、外观设计，或 `/patent-disclosure`、`/交底书`。未显式指定类型时**默认发明**。  
「只要专利点 / 只挖点」停在挖点；「只查新」停在查新与区别定位。这两类短任务不写交底、不出 Word。  
「分析 Git 提交 / 代码变更挖掘 / 看最近提交里有什么技术改进」走 `prompts/code_diff_scan.md`，默认停在候选点、证据位置和待问事项。  
「专利布局 / 专利围栏 / 族树 / 做围栏」不走本包，由根路由进入布局包。不要因写申请、读专利、对照表、做布局自动进入。

## 输入

发明人材料、项目目录、可选 `.tex`；类型与联系人在 `prompts/intake.md` 收敛，不全可推断并注明假设。`--type` 与 intake 一致。线稿、CAD、公式、Word 出图、PDF 转 md 用本包 `tools/`。

可选：用户点名的蒸馏档，按 `prompts/distill_ref.md` 读取第五、六章的切法，不提供事实。

## 步骤

| 步骤 | 文件 |
|------|------|
| Step 1 | `prompts/intake.md` |
| Step 2 | `prompts/project_scan.md`；有 `.tex` 再 `Read prompts/tex_scan.md`。用户点名代码变更或 Git 提交时改读 `prompts/code_diff_scan.md`。扫描后若材料明显偏结构或外观、当前仍是默认发明，先给类型建议并问一次，再决定是否成文 |
| Step 3–4 | `prompts/invention/` · `utility_model/` · `design/` 挖点。用户只要专利点时，交付有依据的候选和缺口后结束 |
| 填表 / 线稿 | 仅完整成稿需要。`prompts/fill_*`、`image_gen.md`、`*_lineart_*.md`；用户指定外部生图时再 `Read prompts/image_gen_ext.md`；外观视图口径 `references/design_view_cnipa.md`；外观成文前 `tools/check_design_views.py`；结构案成文前 `tools/check_source_parts.py` |
| Step 5 | `prompts/prior_art_search.md`（轻量查新，LLM 摘要精排）。有专利 MCP 则走 A0 并 `Read prompts/patent_mcp.md`，跳过公布站；否则按数据源规则检索。失败排查再读 `prompts/prior_art_troubleshoot.md` |
| Step 5.5 | 同文件「**D1 锁定与区别特征 Fk**」：主比对钉一篇最接近 + 逐特征表（可 D2 补行）+ **三态门禁**，落 `查新与区别定位_*.md`。用户只查新时，交付定位稿后结束。完整成稿时三态都进 Step 6/7；**不过**仍成文但创造性降级 |
| 旁路 · 蒸馏参考 | 用户点名蒸馏档，或经根路由「组合路由」带来档案路径时，Step 5.5 之后 `prompts/distill_ref.md`；没有则跳过 |
| Step 6 | `prompts/disclosure_preview.md`：**默认不等人**，直接 Step 7。仅用户点名「预览 / 先看方向 / 确认后再写」才停。方向摘要写入定稿回复、**交付后请确认**之前 |
| Step 7 | 对应类型 `disclosure_builder.md`；需要章节范例时再读 `template_reference.md` |
| Step 8 | `prompts/disclosure_self_check.md`，首次定稿和迭代均完成同版证据交接 |
| 迭代 | `iteration_context.md` / `merger.md` / `correction_handler.md`。用户只改一处时做局部复核，不重跑无关查新 |
| 交付对话 | 完整定稿末块 `prompts/delivery_confirm.md`（标题 **交付后请确认**；首篇可提示专利布局口令，不进入布局流程）。挖点和只查新不套此节 |

查新：`prompts/prior_art_search.md`。有专利 MCP 则走 A0、按 `prompts/patent_mcp.md` 检索并跳过公布站；否则脚本 `tools/crawl/cnipa_epub_search.py`（整仓路径 `skills/patent-disclosure/tools/crawl/cnipa_epub_search.py`）。

## 护栏

- 细则在各步 prompt。
- 禁止假 D1，禁止空喊创新性强。未披露部件写入 `uncertain`，不进入权要或说明书。
- 蒸馏档与删除测试或本包规定冲突时，以本案为准，跳过该条并在交付里说明。
- 用户点名专利布局时停本包，由根路由进入布局包；本包交付末块只提示口令，不跑分解或分件。

## 产出物

完整成稿：交底书 Markdown + Word，查新与区别定位稿（发明/实用新型含同版 `prior-art` 交接块），可选 schema / 线稿 / 公式图。有公式计划时另存同版 `.formula-check.json` 供申请包复核。对话末块标题 **交付后请确认**。  
短任务：挖点只交候选与缺口；只查新只交定位稿与证据边界。
