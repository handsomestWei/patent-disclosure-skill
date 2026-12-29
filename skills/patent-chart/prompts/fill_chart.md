# 填格

只在取得并核过的原文窗口里判断。窗口来自：对照专利的 `description_paragraphs.json`、产品页正文、产品/标准用户文件或 intake 粘贴正文。摘要精排、covers 旁路命中和可点击链接只作候选入口；禁止只凭产品名称编结构。

**首轮默认只把独立权利要求写入 payload。** 解读包仍把从权拆进 `claim_features.json`；用户点名「连从权」或审查答复点名从权时，再把从权行写入对照表。独权已经几十行时，不要为凑数把从权一并铺开。

对照专利列必须写 `columns[].path`，指向该号的 `description_paragraphs.json`（或其所在解读目录）。漏填时导出脚本会按公开号回找 `outputs/patent_reader/`，但不要依赖这一步。

核日期后再标覆盖：无效对照的右列公开日须早于左列申请日，才能当在先文献。公开日以著录项为准；经专利 MCP 取著录的，直接用返回里的公开日，并把核对结果写进 `notes`。同日同族、同申请人后公开文本，可专利性可以用来看差异，但须在 `notes` 写明「不能当第 22 条第 2 款在先」。不要把同日文本写成无效路径。

对照结果的主文件是 **单文件 HTML**。写法对齐 Solve Charts / Patlytics / Andy：四列、跨列同色、书面对应说明、可点出处、总览与权项读法。禁止只填「结构对应」那种玩具格。不出 Excel。

## 左列与交接键

- 一表只用一个左侧案件或公开号、文献角色和版本。已有 `claim_features.json` 或本案 `claim_evidence.json` 时，按选定权项复制 `features[].qualified_id`、`claim_no`、`feature_id`、`text`，不要重编号。`left` 带入原有 `case_id`、`version`，本案索引另保留 `stage`、`claims_sha256`、`features_path`。公开文献左侧用完整 `pub_number`。本地会话 `intake.case_id` 须为实际案号。
- `cells` 用 `qualified_id` + `column_id` 定位，驳回点用 `qualified_ids` 列表；若同时传 `feature_ids` 须逐一对应。`belt:claims:v1:C1:F1` 与 `belt:claims:v1:C2:F1` 是两行。旧数据只在 `feature_id` 在整表唯一时可省全号；有歧义、错案、错版、错权或重复格退回核对，不能删全号绕过。`unknown` / `unspecified` 不算同版。
- 检索的 `covers_feature=null` 仅是候选，按原全号带到对应格，导出强制待核；非空也不替代下述核验。取得同版原文并独立核过后另做新格，不能直接把候选改成已核。索引/编号本身不是覆盖或修改依据。

```json
{"scene":"oa","left":{"case_id":"belt","version":"v1"},
 "features":[{"qualified_id":"belt:claims:v1:C1:F1","feature_id":"F1","claim_no":1,"text":"冷却腔"},
             {"qualified_id":"belt:claims:v1:C2:F1","feature_id":"F1","claim_no":2,"text":"密封圈"}],
 "columns":[{"id":"D1","pub_number":"CN123456A","path":"D1/description_paragraphs.json"}],
 "cells":[{"qualified_id":"belt:claims:v1:C2:F1","column_id":"D1","covers_feature":null}],
 "rejections":[{"item":"第1条","qualified_ids":["belt:claims:v1:C2:F1"],"column_ids":["D1"]}]}
```

## 逐格核验（`verification`）与覆盖强度（`strength`）

先记材料状态，再判断覆盖。`已核` 只表示填表人核过所引证据，不能扩大成已核全文。

- `未取得`：没有拿到材料；`未核`：未核对、缺格或无法核实。均填 `strength: 待核`，不填 `covered`、`missing`，不要推断有无披露。
- `已核`：填强、中或弱，并写 `quote` 和具体定位。产品写具体手册页、网页小节或截图位置；标准写版本和条款（如 `§10.1`）；专利图位或权项写如 `附图 2`、`权利要求 3`。这些材料须回原件人工核对，链接不能代替定位。
- `核过未见`、`明确不同`：仅这两类可填 `无`。前者写清实际核对范围，可无摘录；后者须给出相反限定的原句和具体差异。二者均需定位与 `analysis`。
- 引说明书时 `columns[].pub_number` 须和本地文件一致（含 A/B 等版本尾码），`desc_para` 如 `0021`，或 `cite` 写 `[0021]`。逐个检查段号，摘录须连续出自主段；没指定主段时须出自所列某一段。OCR、翻译、跨段拼接或版本存疑时标待核，请人核对原件。
- 导出会补齐缺格并给出 `review_required` 和 `review_reason`。旧格式不推定已核：仅旧强/中/弱有本地同版段落及匹配摘录时保留评分并标 `摘录相符`（程序生成，不代表语义一致）；无、缺省或非法强度不自动作否定判断。

示例（假设 D1 的本地说明书包含所引句）：

```json
[
  {"feature_id":"F1","column_id":"D1","verification":"已核","strength":"强","desc_para":"0021","cite":"说明书 [0021]","quote":"壳体与端盖围出冷却腔。","analysis":"对应：壳体和端盖围出冷却腔。差别：所引句中的位置关系一致。依据：说明书 [0021]。"},
  {"feature_id":"F2","column_id":"D1","verification":"未核","strength":"待核"},
  {"feature_id":"F1","column_id":"D2","verification":"未取得","strength":"待核"}
]
```

| 值 | 何时 | 导出 |
|----|------|------|
| 强 | 原文几乎覆盖该限定，且摘录和具体位置可核 | 很强 |
| 中 | 手段对应但术语或限定不完全对齐 | 中等 |
| 弱 | 仅可能同义或片段相关 | 偏弱 |
| 无 | 在明确范围内核过未见，或有证据明确不同 | 无对应 |
| 待核 | 无法判断，不能计入覆盖或据此排除候选 | 待核 |

术语不对齐不得标「强」。无摘录不得标「强」。

各场景共用相同档位。**权项怎么读这些格子，按场景不同**，写在场景页，不另打一套强度。

| 场景 | 缺一格意味着 | 什么时候才接近「整权都盖住」 |
|------|----------------|------------------------------|
| 无效 | 单篇路径待核，不能断言未公开 | 同一份文献对该权**每一个**特征都是很强或中等，才写「单篇路径」。否则只是特征级覆盖，组合须另核 |
| FTO | 保留候选，逐格补证；材料中未见也不等于产品没有 | 该权全部特征均为很强或中等，才标「全部对应，须人审」。单格很强不是高风险结论 |
| 侵权 / EoU | 该特征还缺产品证据，**不是不侵权** | 全部特征均为很强，才标「证据齐、须人审」。弱格和未见格排在证据缺口前面 |

可专利性、SEP 和 OA 同样不能把缺格当作未记载，也不据此作法律结论。

## 跨列同色

同一概念共用一个 `id`（H1、H2…）。权要一边的字面和对照一边的字面**可以不同**（如下行资源 vs CORESET），颜色仍相同。HTML 图例与对照表用语同色底纹。

写在 payload 顶层 `highlights`，某一格还可追加自己的 `highlights`。

```json
{"id": "H1", "label": "冷却腔", "claim": "冷却腔", "evidence": "冷却空腔"}
```

## 对应说明（`analysis`）

有核对依据的格子分三块写，导出时按项换行。待核格可留空或只写待核原因，导出不会补结论：

1. **对应**：权要哪一限定对应摘录哪一句；核过未见须限定核过的范围
2. **差别**：术语不同、更宽/更窄、或未记载的点
3. **依据**：段号、产品页标题或标准条款号。禁止「应当无效」「构成侵权」「不具备新颖性」

另填：

- `covered`：已对应的短语列表
- `missing`：未记载的短语列表
- `cite`：给人看的出处，如 `对比文件1 · 说明书 [0021]`
- `quote`：写入**完整段落**（给详情抽屉核对）。对照表导出时按对应短语截取窗口并着色；同一对照对象截取结果相同则显示「同 Fk」，悬停可看摘录。
- `source_url` 仅供回查；`desc_para` 为说明书主段号

## 场景页（导出自动生成）

同一套 `cells`。场景页由导出脚本按 `scene` 生成，不另写一份表。

| `scene` | HTML 加页签 | 内容 |
|---------|------------|------|
| `invalidity` | 路径备忘 | 特征级覆盖 + 每份文献的单篇路径，缺格待核 |
| `fto` | 风险清单 | 已核正向格按强弱映射；未知风险标待核，保留候选 |
| `infringement` | 证据缺口 | 弱/未见排前，写成待补证据；缺格不是不侵权 |
| `oa` | 驳回映射 | 驳回点 × Fk × D；缺格和未核排前。不写入意见陈述正文 |
| `sep` / `patentability` | （不加） | 对照表 / 总览 / 权项读法 / 图例 |

## 写入 payload 后导出

字段：`scene`、`left`、`features`、`columns`、`cells`、`highlights`；审查答复另加 `rejections`（`item`、`statute`、`qualified_ids` 或旧 `feature_ids`、`column_ids`、`examiner_view`）。

```bash
python skills/patent-chart/tools/emit_chart.py \
  --json outputs/patent-chart/{案件}/{会话}/_payload.json \
  --into outputs/patent-chart/{案件}/{会话} --offline
```

看 `CHART_HTML:`（给人传）以及 `CHART_JSON:`（再导出）。场景页由脚本按 `scene` 追加。对话只给 html 路径。
