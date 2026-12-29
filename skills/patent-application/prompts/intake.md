# 申请文件 · 录入

本页用于撰写、迭代和分案。若用户点名审稿，直接 **`Read`** `prompts/review/intake.md` 并结束本流程，不要求交底目录。其余任务先 **`Read`** `prompts/guardrails.md`。

## 触发

申请文件、申请底稿、申报材料、权利要求书、说明书五部分、把交底改成申请、`/申请底稿`、`/patent-apply`。

已有申请四件套上改独权、附图、说明书、点名补图：走 `iteration_context.md`，不要从门禁空写。

## 发明母案与分案

用户点名规划、撰写或核验发明分案时，先 **`Read`** `divisional.md`。规划或核验可先依据已有材料交付范围表和缺口清单。已有申请上改稿时先定位上一版目录，再复核本轮涉及的分案内容。下方门禁用于继续写四件套。

## 场景补充

未命中则跳过，不要当主流程。

| 场景 | 何时读 | 读什么 |
|------|--------|--------|
| AI 实施细节 | 交底正文已写模型、训练或推理；或用户点名 AI 实施细节、模型输入输出、训练步骤；或发明分案且交底是模型或智能体方案 | `references/ai_implementation.md` |
| 蒸馏参考 | 用户点名蒸馏档目录或档案 id，或经根路由「组合路由」带来档案路径 | `prompts/distill_ref.md`（门禁通过后、权要策略之前） |

## 交底路径（强制）

必须给出交底产出目录（常见 `outputs/{案件标识}/`）。给的是文件则取其父目录。无路径则只问一次，仍没有则终止。迭代时可沿用上一版 `application_plan.yaml` 的 `case_dir`。

先读交底。若双条件是否同时成立、步骤先后、输入输出方向等会改变独权写法且材料未写清，只问这一类关键事实，不自行选定。联系人缺失不挡撰写。

不要把仓库 `examples/*/knowledge/` 当成交底产出。

## 下一步

1. **`Read`** `material_gate.md`，运行 `tools/material_gate.py --case-dir <目录>`；用户指定文件时加 `--disclosure <文件名>`，按该版读取证据
2. `ok=0` → 终止并引导交底技能
3. `ok=1` 后：`invention` / `utility_model` → `claim_strategy.md`；`design` → `design_application.md`
