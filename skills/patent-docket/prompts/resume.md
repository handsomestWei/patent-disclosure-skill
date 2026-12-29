# 续跑已有案卷

`outputs/docket/{case_id}/docket.yaml` 已存在时用本文，不要 `init_docket.py` 覆盖。

1. **`Read` `docket.yaml`** 与已有 `TRACKER.md`。先核对 `paths.*` 和用户新交文件，更新路径及材料声明。已有 `material_tracking` 时，即使文件名没变也按 `references/material_tracking.md` 运行 `track_changes.py --yaml …`，再重读 yaml，退出 2 禁止派工。老案未追踪时不能断言无变化。
2. `python skills/patent-docket/tools/validate_docket.py --yaml {路径}` 后用 `emit_tracker.py` 刷新。结构或同步失败先修正。
3. `phase` 已是 `terminal_*`：只向用户报告历史终态、残留 issues 和新增待复核 id；新变更导致 `terminal_complete` 校验失败时不得沿用已完成结论或删待办。**不要**自动开第 4 轮。用户明确「新开一轮案卷」才新 `case_id` 或用户点名重置（须新 yaml，旧文件保留）。
4. `phase` 为 `ask_human`：先 **`Read` `prompts/ask_human.md`**。用户本轮已回答则改条目 status，回到 `triage`。
5. 其他 phase：按根 `SKILL.md` 阶段表 **只读一份** 对应 prompt，从中断点继续。

禁止把 resume 当成 from_zero 重跑 Step 1–8。
