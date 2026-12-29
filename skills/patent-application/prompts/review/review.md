# 专利审稿 · 核对

在提取完成后执行。先跑机械核对，再按材料做语义判断。

## 机械核对

```bash
python skills/patent-application/tools/audit_claims.py outputs/patent-application/review/{案件标识}_{时间戳}/权利要求书.md
python skills/patent-application/tools/check_review.py --dir outputs/patent-application/review/{案件标识}_{时间戳} --disclosure <交底或研发材料> --as-filed <首次提交>
```

仅在本轮提供相应材料时加 `--disclosure`、`--as-filed`；同版说明书另存时加 `--spec <说明书文本>`。参数使用提取后的文本。没有权项时跳过权要检查并注明未核范围。检查报出的问题写入清单，不代改。

## 语义核对

按影响从高到低看这些事，有则写入问题，没有则不凑数：

1. 必要技术特征、特征组合及从属退路是否遗漏。
2. 独权是否把可选取值、具体品牌、实现细节或单一实施例不必要地写死。
3. 独权、从属、说明书、实施例与附图是否有对应依据。
4. 技术理解是否偏差：方向颠倒、输入输出交换、条件改变、遗漏边界值。
5. 公式、参数、量纲、术语、件号、引用关系是否一致。
6. 修改前后保护范围可能怎样变化；有首次提交文件才核原始依据。
7. 对查新或对比文件的负面判断，是否超出实际阅读范围。

每条问题至少写：原句及位置、相关特征、证据或缺口、可能影响、建议动作、确认人。特征编号带案件和版本，见 `references/evidence.md`。

## 例子

权 1 从「条件 A 且 B」改成「条件 A 或 B」。如果原文仅公开两条件同时满足，改写后新增仅 A、仅 B 两条触发路径。分别寻找两条路径的原始依据，找不到则标待核。

## 落盘

把问题写成 `outputs/patent-application/review/{案件标识}_{时间戳}/issues.json`（数组），然后：

```bash
python skills/patent-application/tools/emit_review.py --dir outputs/patent-application/review/{案件标识}_{时间戳} --issues outputs/patent-application/review/{案件标识}_{时间戳}/issues.json --draft <来稿文件名>
```

独立审阅本包同版 `权利要求书.md` 且用户提供[证据索引](../../references/evidence.md#申请稿的证据索引)时，先按原件复核索引。问题的 `features` 使用完整 `qualified_id`，没有关联的留空。上述命令追加 `--evidence <claim_evidence.json> --case-id <案号> --version <权要版本>`。只记录定位，不继承已核状态；冲突时先核版本，不强配特征。外来稿不要求索引。

默认写出 `审稿意见.md`、`review.json`，并附 `审稿核对-*.html`。只需重出页面时，从同轮 `review.json` 和 `draft.md` 生成：

```bash
python skills/patent-application/tools/emit_review_html.py --dir outputs/patent-application/review/{案件标识}_{时间戳}
```

对话给出 `审稿意见.md`、`review.json` 路径，说明核验范围，按影响摘要问题。`REVIEW_HTML:` 给出本轮页面路径；`REVIEW_HTML_ERROR:` 或无成功结果时明确告知未生成及已知原因，保留已出的 Markdown 和 JSON。末块 **`Read`** `prompts/review/delivery_confirm.md`，交付即结束，不进入撰写、迭代或 Word 导出。
