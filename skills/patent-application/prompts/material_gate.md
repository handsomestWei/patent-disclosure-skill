# 申请文件 · 材料门禁

只拦**缺文件**。内容争议不要在这一步停。

```bash
python skills/patent-application/tools/material_gate.py --case-dir <交底目录>
```

可选：`--disclosure`、`--type invention|utility_model|design`。指定某份交底或复核旧版时传 `--disclosure <文件名>`，不要改用目录最新稿。

以退出码和 `APPLICATION_GATE:` 为准。PowerShell 红字不是失败。

| 退出码 | 动作 |
|--------|------|
| 0 | 继续 |
| 2 | **终止**，列出缺失项，引导交底技能 |
| 1 | 修正路径后再跑 |

| 类型 | 必须存在 |
|------|----------|
| 发明 | 交底书 `.md` 或 `.docx` |
| 实用新型 | 交底 + `structure_schema` + `figure_plan` + 入文线稿文件 |
| 外观 | 交底 + `appearance_schema` + `figure_plan` + 入文线稿 + 入文实拍 |

## 读证据边界（发明 / 实用新型）

`ok=1` 只代表材料门禁通过。将输出 `APPLICATION_EVIDENCE:` 后的 JSON 原样记入 `application_plan.yaml` 的 `evidence`，连同选中的交底文件路径一起保存。无此行按未核处理。不要把内部字段写进正式文书。

**查新**：回读 `prior_art.source_note` 的实读位置，核对交底 1.1 与同一版文献；`scope`、`limits`、`date_basis`、`cutoff`、`gate` 和 `level` 不随成文升级。以 `prior_art.use` 为使用上限：

- `background_only`：未锁定 D1、检索失败、零命中、时点不明、缺同版定位稿或数据异常。只写本案材料有据的背景，不补公开号、不作未公开判断。
- `scoped`：只能转述 `d1.locator` 处确有的内容。仅摘要可说「该摘要未提及」，或省略负面判断；不得扩成「该专利没有公开」。工作快照不是法定时点。
- `fulltext`：记录显示已通读同版全文；仍须核对原文及组合关系，只论有具体依据的差异。不能推断其他文献、领域整体或可授权性。其他文献不继承 D1 等级。

**公式**：有计划时，核对 `formulas.plan` 原文件和 `formulas.equation_checks`，按零基 `index` 对应式子。仅 `formulas.ok=true` 且 `allowed_uses` 明列相应用途时采用：实施例 `embodiment`、已实施事实 `implemented`、区别特征 `fk`、权要 `claim`，互不推定。`discussion` / `disclosure` 不能直接用于申请。数值 `ok` 只核对该组代入，`skip` / `not_run` 不是通过。回读材料、确认记录及版本，提交后另核原始申请。

快照缺失、计划改变、出处与正文不符或有未核事项时，不按旧计划、自拟建议或分数补齐事实，也不能换成文字或参数绕过。将 `reason`、实际缺口、受影响的权项/实施例和建议复核动作记入问题清单；仍可写有依据的部分。
