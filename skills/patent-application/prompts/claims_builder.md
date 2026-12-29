# 申请文件 · 权利要求书

先有 `application_plan.yaml` 的 `claim_tree`。正式权要里禁止待确认标记、质量分。

1. 先独立权利要求 1，再按 `claim_tree.dependents` 的 `id` 顺序写从属。「……，其特征在于……」。独立权项不引用其他权项；从属只引用在先权项。
2. 实用新型件号与 `structure_schema.parts` 同一张表。
3. 发明方法独权用「包括以下步骤：」+「步骤一，…；步骤二，…」。按原始披露写全解决技术问题所必需的动作、对象、条件和先后关系，优选限定放从属。主流程图按序号逐步对应，框内可用短标签；不得为匹配标签或通过脚本而删改独权的技术限定。不要另编 S1 或 201。从属展开某步时用「步骤一…的方法如下：」「步骤11」这类嵌套，仍不要改用 S1。
4. 发明系统独立权项只写模块名称及连接/功能关系，**不**写（10）（20），**不**与引出线对齐。第二条「一种…系统 / 装置」独立权项不要写成从属。
5. 计算公式默认放说明书。交底有公式计划时，按 `material_gate.md` 核 `claim` 用途；只把有本案支持的计算关系写成文字限定，符号含义与计划一致，不把整段 LaTeX 写进权要。未核建议不得改成文字绕过。
6. 去掉宣传语（词库 `references/promo_terms.yaml`）。效果放说明书有益效果与实施例。参数表、对照表只写说明书，不要写进权要。
7. 「所述」须有前置：该词在本项更早位置或在先引用权项中已出现。不要一上来就「所述匹配分」。
8. 非中文技术名词与说明书同词；权要集内**第一次**写成「中文全称（缩写）」（如中央处理器（CPU）），其后用「所述CPU」。不要每项从属再展开，不要写英文全称。

分份：`权利要求书.md`。

按 `references/schemas/application_plan.schema.yaml` 的示例，将每条权项实际限定按序填入 `claim_tree` 的 `features`，包括技术性前序、独权及从属新增限定。组合和从属引用另填 `combination`，不得把两个分别出现的条件拼成已披露的联合触发。来源 ID、状态、摘录和推导理由只进内部计划。

有 `prior_art.trace`、案卷交接或后续对照与答复需要时，按 [证据索引](../references/evidence.md#申请稿的证据索引) 登记 `case_id`、`claim_version` 和特征的 `upstream`。按来源原文建立关联，不按相同 F 号合并。

```bash
python skills/patent-application/tools/audit_claims.py <产出>/权利要求书.md
python skills/patent-application/tools/check_claim_support.py --dir <产出> --write-review
```

`APPLICATION_CLAIMS` 查结构，`APPLICATION_CLAIM_SUPPORT` 查原文映射。任一 `ok=0`，先回核来源和权要；无支持的限定不得入正式稿，必要事实无法确认按 `guardrails.md` 交未完成结果。`CLAIM_REVIEW` 表示需复核推导、组合或改写，机器通过不等于语义支持或授权。
