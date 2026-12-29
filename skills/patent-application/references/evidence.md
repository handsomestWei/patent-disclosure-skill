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
