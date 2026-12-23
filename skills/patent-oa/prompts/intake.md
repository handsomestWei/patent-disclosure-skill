# 审查答复 · 录入

执行前 **`Read`** `skills/patent-oa/prompts/guardrails.md`。

## 触发

用户提到：审查意见、意见陈述、OA 答复、补正通知书、案例入库、审查答复、`/oa`、`/审查答复`。

## 分流

| 意图 | 下一步 |
|------|--------|
| 针对通知书写答复 / 问审查意见怎么回 | **`Read`** `respond_office_action.md`（默认主路径） |
| 采纳草稿 / 出意见陈述 Word | 仍走 `respond_office_action.md` 第 6 步（须已有草稿） |
| 入库 / 脱敏归档历史案 | **`Read`** `ingest_case.md` |
| 配置 / 开启向量 | **`Read`** `configure_embedding.md`（对话问答 → set → selftest） |

面向用户的每次完整回答末块为 **`## 交付后请确认`**，按 **`soft_nudge.md`** 检查库厚度（默认历史案少于 3 篇则写入「案例入库」）。正在入库的这一轮不要再提示。

## 向量配置（默认跳过）

普通答复不询问向量。未配置或 `user_confirmed: false` 时直接标签检索。  
仅当用户点名配置 / 开启向量时，再 **`Read`** `configure_embedding.md`。已确认则可按已有配置检索。
