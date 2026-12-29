# 跨包证据引用约定

简单任务不必另写一套案件文件。已有 `claim_features.json`、`description_paragraphs.json`、`application_plan.yaml`、`chart.json`、`docket.yaml` 时，用同一套引用把事实、特征、版本和原文串起来。

## 标识

```
{案件或公开号}:{文献角色}:{版本}:C{权号}:F{特征号}:P{段号}
```

例：`belt:disclosure:20261226:C1:F2`。不同案件都叫 `F1`，不代表是同一个特征。缺版本时写 `unspecified`，不得假装已对齐。

机读生成：

```bash
python skills/patent-application/tools/evidence_ref.py --case belt --doc disclosure --version 20261226 --claim 1 --feature F2
```

## 来源角色

| 值 | 含义 |
|----|------|
| `case_material` | 本案原材料 |
| `inventor_supplement` | 发明人补充 |
| `as_filed` | 已提交文件 |
| `third_party` | 第三方文献 |
| `style_sample` | 风格样本 |
| `model_suggestion` | 模型建议 |

风格样本和模型建议不得写成案事实。提交后的修改依据只能来自 `as_filed`。

## 三个判断分开记

1. 与对比文件是否不同：取决于哪一篇、哪个版本、核到哪一段。
2. 是否为解决本案问题所必需：取决于方案整体和特征配合。
3. 本案材料或原始申请是否支持：取决于来源、组合、版本和阶段。

区别特征不等于全部必要技术特征。未取得、已取得未核、已核未见不能互换。

## 申请稿的证据索引

在 `application_plan.yaml` 顶层写 `case_id: belt` 和 `claim_version: "v2"`。后者标识本版权要，不是计划格式的 `version: 3`，也不必等于交底时间戳。只用明确的案件与版本，另存改稿必须换版。交底的 `prior_art.trace` 随 `APPLICATION_EVIDENCE` 原样交接，不另抄一份技术事实。

下例是 `claim_tree` 中一个特征的补充字段；保留原有 `text`、`status`、`refs`，组合仍单独核对。写完说明书与附图再补 `locations`，行号从 1 开始。

```yaml
id: F1
upstream: ["belt:difference:20261229150000:F2"]
locations:
  - {file: 说明书.md, line: 24, quote: "在同一采样时刻判断两个条件"}
  - {file: 说明书附图.md, line: 3, quote: "图1", image: figures/图1.png}
```

`upstream` 按全号精确引用本案同版的 `fact`、`point` 或 `difference`。原材料 → 技术事实 → 候选点 → 区别特征仅供回溯；正式支持仍取自同版交底或首次提交件，不能用第三方文献、后补实验或候选点替代。没有区别的必要限定也可直接连事实。无依据的关联留空并说明缺口，不硬配 F 号。无图时不用编图位。

```bash
python skills/patent-application/tools/claim_trace.py --dir <本轮申请目录>
python skills/patent-application/tools/claim_trace.py --dir <本轮申请目录> --check
```

第一条重核权要映射、原材料摘要与摘录、各级引用、说明书行及图件后生成内部 `claim_evidence.json`；第二条只读复算，使用前执行。遇到 `ok=0` 不能继续引用旧索引。`linked` 是有上游引用的特征数，不是完整性或法律判断。`checks_passed` 只表示已登记项机械检查通过，组合、技术效果、原始披露仍需人审。

- `features[].qualified_id` 如 `belt:claims:v2:C1:F1`。`refs` 对应 `sources`，`upstream` 指向 `nodes`，`locations` 给出说明书与图件，`combinations` 单列组合。索引含内部摘录，只用于本地交接。
- 案卷以全号登记依赖；对照表和 OA 以全号定位格子、通知书和答复段落。传递索引时同时指定独立核实的案件标识、版本与权要原件。缺原件不能推定索引仍有效。提交后修改须另核 `as_filed` 原件。
