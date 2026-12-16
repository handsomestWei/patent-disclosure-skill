# 按特征精排（covers_feature）

仅当 **对照表派工** 或用户点名「按特征精排 / 能否填进某一特征格」时执行。普通著录检索**不要**读本文件，也不要生成 covers 旁路。

原 `SEARCH-*.md` / 命中 json **格式不动**。本步骤只另写 `SEARCH-*.covers.md` 与 `.covers.json`。

## 输入

- 命中来源，依次看：① 刚完成的检索列表路径（`EPUB_SEARCH_MD:`）及命中（公开号、摘要、链接）；② 没有列表而会话里有专利 MCP，按「命中来源（专利 MCP）」用它补候选；③ 都没有，先跑本包著录检索出列表。摘要尽量写入打分行的 `abstract` / `snippet`（没有独权全文时用摘要，不要编权要）。
- 特征清单：`claim_features.json` 或用户给出的 Fk 原文短语。

### 命中来源（专利 MCP）

会话里有专利 MCP（工具名或描述涉及专利的检索、著录、全文等）时，用它补候选，不跑公布站与海外检索：

- 先读工具描述与入参表。按特征原文里的手段词查，每条特征查一次左右、只取第 1 页就够；带上与左列同类的专利类型。
- 第一次返回先核对：是否真成功（有无 `error` / `code`）、结果是否切题。核对不过或调用失败 → 回退到检索列表（公布站 / 海外检索）。
- 命中写进打分行：`pub_number`、`link`（返回里有详情页才写）、`abstract` / `snippet`。没有检索列表时，出报告不用 `--beside`，改用 `--output-dir`（对照表派工写 `outputs/patent-chart/{案件}/{会话}/`，否则写 `outputs/patent-search/`）。

## 打分

对每条命中 × 每个空格/指定 Fk，判断「这段摘要能否填进该特征格」：

| 分 | `covers_feature` | 含义 |
|----|------------------|------|
| 5–4 | true | 摘要明确覆盖该限定 |
| 3 | true | 同手段、表述不同 |
| 1–2 | false | 仅关键词撞车 |
| 0 | false | 无关 |

禁止无摘要却标 true。术语可能同义时最高 3 分。海外检索命中只有 `snippet`（命中片段，不是摘要）：仅凭片段最高 3 分；要打 4–5 分，先交解读包 `fetch_gp_fulltext.py` 取该件全文。

写入打分 JSON（示意）后调用脚本，`--beside` 指向本次列表 md：

```bash
python skills/patent-search/tools/emit_covers_report.py \
  --json outputs/patent-search/covers_payload.json \
  --beside outputs/patent-search/SEARCH-YYYYMMDD-HHMMSS.md
```

有检索列表时，对话里同时给出列表 md 与 covers md 两条路径；没有列表（专利 MCP 补搜）时只给 covers md。covers 不是查新结论，不得写成 FTO / 无效意见。
