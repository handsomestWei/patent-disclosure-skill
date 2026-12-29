# 按特征精排（covers_feature）

仅当 **对照表派工** 或用户点名「按特征精排 / 能否填进某一特征格」时执行。普通著录检索**不要**读本文件，也不要生成 covers 旁路。

原 `SEARCH-*.md` / 命中 json **格式不动**。本步骤只另写 `SEARCH-*.covers.md` 与 `.covers.json`。

## 输入

- 命中来源，依次看：① 刚完成的检索列表路径（`EPUB_SEARCH_MD:`）及命中（公开号、摘要、链接）；② 没有列表而会话里有专利 MCP，按「命中来源（专利 MCP）」用它补候选；③ 都没有，先跑本包著录检索出列表。摘要尽量写入打分行的 `abstract` / `snippet`（没有独权全文时用摘要，不要编权要）。
- `features`：从 `claim_features.json` 原样带入 `feature_id`、`qualified_id`、`claim_no`、`text`，或用用户给出的 Fk 原文短语。同名 Fk 跨版本时，`rows` 也须指定 `qualified_id`，不得猜配。

### 命中来源（专利 MCP）

会话里有专利 MCP（工具名或描述涉及专利的检索、著录、全文等）时，用它补候选，不跑公布站与海外检索：

- 先读工具描述与入参表。按特征原文里的手段词查，每条特征查一次左右、只取第 1 页就够；带上与左列同类的专利类型。
- 第一次返回先核对：是否真成功（有无 `error` / `code`）、结果是否切题。核对不过或调用失败 → 回退到检索列表（公布站 / 海外检索）。
- 命中写进打分行：`pub_number`、`link`（返回里有详情页才写）、`abstract` / `snippet`。没有检索列表时，出报告不用 `--beside`，改用 `--output-dir`（对照表派工写 `outputs/patent-chart/{案件}/{会话}/`，否则写 `outputs/patent-search/`）。

## 候选排序与原文核验

优先补搜未覆盖的限定及其关系。每条命中 × 指定特征一行 `rows`：保留 `query`、`source`、`searched_at`、`scope`（如「仅第 1 页」）、`retrieved`、`truncated`（不明为 null）。失败不是零命中。保留原语言。同批按特征身份和公开号去重。

| `score` | `candidate` | 摘要排序依据 |
|----|------------------|------|
| 5–4 | true | 摘要高度相关 |
| 3 | true | 同手段、表述不同 |
| 1–2 | false | 仅关键词撞车 |
| 0 | false | 无关 |

仅片段最高 3 分；两者都缺不打分。旧行的 `covers_feature` 只作候选意向。**输出** `covers_feature` 只表示原文支持（true / false / null 待核），分数再高也不自动填表。

进入对照表前独立取得原文。将实际权项或说明书段落放进顶层 `originals`，复核完整限定及关系后才在该行附 `evidence`。示意（虚构）：

```json
{
  "features": [{"feature_id":"F1","qualified_id":"A:claims:v1:C1:F1","claim_no":1,"text":"筋连接两区"}],
  "originals": [{"pub_number":"CN100000001A","section":"description","locator":"[0012]","text":"加强筋连接两区。"}],
  "rows": [{"feature_id":"F1","pub_number":"CN100000001A","abstract":"筋连接两区","score":5,"candidate":true,"scope":"仅第 1 页",
    "evidence":{"feature_id":"F1","qualified_id":"A:claims:v1:C1:F1","pub_number":"CN100000001A","section":"description","locator":"[0012]","quote":"加强筋连接两区","verified":true,"supports":true}}]
}
```

脚本核对特征、同公开号、`claim` / `description`、定位与逐字摘录，不能替人判断语义或验证材料真伪。未取到、仅摘要、定位不符均 `evidence_status: unverified`，不得用摘要冒充原文。

写入打分 JSON（示意）后调用脚本，`--beside` 指向本次列表 md：

```bash
python skills/patent-search/tools/emit_covers_report.py \
  --json outputs/patent-search/covers_payload.json \
  --beside outputs/patent-search/SEARCH-YYYYMMDD-HHMMSS.md
```

有检索列表时，对话里同时给出列表 md 与 covers md 两条路径；没有列表（专利 MCP 补搜）时只给 covers md。covers 不是查新结论，不得写成 FTO / 无效意见。
