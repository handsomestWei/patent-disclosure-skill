---
name: patent-exam-policy
description: "专利政策单条核查或交底用政策简报：优先复用本地官方快照，说明国知局口径对交底写法/本稿的影响，并提示申请书式。技能进化仅为旁路，须另点名才改文件。"
user-invocable: false
---

# 政策简报（交底用）

## 用途

对照国知局近期口径，说明对交底写法 / 本稿的影响，并提示申请书式（只说明，默认不改申请包）。技能进化仅为旁路：同一套检索，仍先出简报。

## 何时用

须用户点名（核查某条专利政策 / 政策简报 / 政策雷达 / 审查政策更新 / `/政策简报` / `/patent-brief` / `/patent-exam-policy`）。「技能进化 / `/patent-evolve`」同一入口，仍先出简报；只有用户再点名改技能时才 `Read` `apply_after_confirm.md`。

## 输入

信源种子 `references/sources.yaml`（A 可支撑交底口径；B 与地方预审不得单独改技能）。主题→文件：`references/topic_prompt_map.md`（交底表可进 E*；申请表仅简报说明）。口径台账 `references/rule_ledger.yaml`。

## 步骤

1. **`Read`** `prompts/guardrails.md` → `intake.md`
2. **`python skills/patent-exam-policy/tools/check_fetch.py`** 只读预检。单条加 `--url 最终地址 --excerpt 连续原句` 及待核日期，按 `intake.md` 回答或说明缺口后**直接结束**。判断现行效力必须加 `--current` 并补查。复核旧 POLICY 只用原绑定，不重新选快照。
3. **仅完整简报** `Read` `prompts/research.md`：优先复用已有 FETCH 做增量核查；缺口按需补查，缺少可用基线时才完整运行 `python skills/patent-exam-policy/tools/fetch_sources.py`（默认 24 个月）。
4. **`Read`** `prompts/emit_backlog.md` → 写 `POLICY-*.json`（`meta.snapshot` 指向本次本地 FETCH）→ `emit_policy_html.py --check` → `emit_policy_html.py`（主交付）与 `emit_policy_md.py`（沉淀用）
5. **仅当**用户明确要求改交底技能 → **`Read`** `prompts/apply_after_confirm.md`

## 护栏

- 细则 `prompts/guardrails.md`。默认只出简报。用户点名改技能之后，才按 `apply_after_confirm.md` 改交底包白名单。
- 简报以 POLICY JSON 为准，已核原文须可回查到同一份 FETCH 正文、引文与日期。未核不得列为已核或单独支持采纳。禁止演示数据进正式简报；校验不过不得交付。

## 产出物

完整简报写入 `outputs/exam-policy/`：**`POLICY-*.html`**（主交付，单文件，双击即开）+ **`POLICY-*.json`**（底稿）+ **`POLICY-*.md`**（沉淀到 docs/ 用）。对话末块标题 **交付后请确认**（口令「按简报改交底技能」「采纳 E…」「沉淀到 docs/」）。
