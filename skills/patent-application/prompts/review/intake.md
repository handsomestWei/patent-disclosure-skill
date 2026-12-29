# 专利审稿 · 录入

先读 `prompts/review/guardrails.md`。一次收齐已有材料，只问影响本轮审稿的缺项。

## 触发

审稿、专利审稿、帮我审申请稿、代理稿核对、回稿检查。须用户点名。

## 输入

| 材料 | 作用 | 缺失时 |
|------|------|--------|
| 待审申请稿 Word / PDF / Markdown | 本轮主审对象 | 没有则停，请用户给路径或粘贴正文 |
| 交底书或研发材料 | 核是否漏点、写窄、理解偏差 | 不判断漏点或理解偏差，写明未对照发明人方案 |
| 上一版申请稿 | 看修改前后范围变化 | 跳过版本对照 |
| 首次提交文件 | 核提交后修改依据 | 不得声称已核修改依据 |

审稿无需交底目录。只有来稿时只做文内一致性检查。审本包生成的稿件也须重新核对，不沿用原稿的「已核」状态，不读取核对页。

## 落盘

另建本轮审稿目录，不能写入原稿或申请产出目录。粘贴正文时先原样保存为本轮 `input.md`。本包分件稿以指定版本的权利要求书为主稿，同版说明书另作对照。

```bash
python skills/patent-application/tools/extract_draft.py --input <来稿> --out-dir outputs/patent-application/review/{案件标识}_{YYYYMMDDHHmmss}
```

确认提取成功且有权项再运行权要检查。未定位权项时说明缺口，按实际可读范围复核，不把未检出当作通过。PDF 缺 pymupdf 时，请用户改给 Word / Markdown，或先安装 `skills/patent-disclosure/tools/requirements-pdf.txt`。

## 下一步

**`Read`** `prompts/review/review.md`。有上一版或首次提交文件时，同时 **`Read`** `prompts/review/amendment_impact.md`，运行 `compare_claims.py` 核对变化。
