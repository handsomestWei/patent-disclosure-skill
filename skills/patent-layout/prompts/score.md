# 保护型 1+N · 立项后弱校验

立项页面已出（`family.yaml` 已落盘）。本步**不是**第一道门，也不决定要不要做布局。用来检查：有没有至少 1 个可写外围、矩阵不是挤的、材料够不够。

对照**已落盘的核心件、family.yaml、matrix.yaml** 与分解 / 突围，逐题给 `0|1|2` 或 `score: null`（未决）。正分必须 `evidence` 引用章节、矩阵格子或节点 id，不编。经济维材料没写 → 未决。

默认表 `references/scorecards/gbt42748_fence.yaml`（案件目录有 `fence_scorecard.yaml` 则用那份；也可用环境变量 `PATENT_LAYOUT_SCORECARD` 指定）。分件门槛看围栏维：至少一篇可独立外围（F1=2）、材料撑得住（F3=2）。法律 / 技术可填作稿件质量证据，**不挡**过门槛。经济未决允许，**不能**单靠经济分算过门槛。

**禁止**把本表说成资产评估、国知局「高价值发明专利」统计达标，或在页面 / 对话里写「高价值达标：是 / 否」。

写 `outputs/{案件}/fence/scorecard.yaml`（依据换成案情）：

```yaml
scorecard_id: gbt42748_fence
disclosure_md: outputs/快拆滤芯座/快拆滤芯座_20261206090000.md
items:
  L1: { score: 2, evidence: "C1 必要特征只留复合定位与轴向压紧两条，检测已转外围" }
  L2: { score: 2, evidence: "第五章两条保护点分别对应 3.2 结构图与 3.3 装配步骤" }
  L3: { score: 2, evidence: "核心件 1.1 最接近文献为单卡扣座，区别落在导向筋" }
  L4: { score: 2, evidence: "独权一层，筋数与导入斜面在 K1、K2 从属" }
  T1: { score: 1, evidence: "省导向筋、筋槽互换仍落入；改螺纹可绕开，靠 P1 补" }
  T2: { score: 2, evidence: "实施例 1 可装配" }
  T3: { score: 2, evidence: "卡扣与导向筋的组合构成区别" }
  E1: { score: null, evidence: "材料未写产品线年限" }
  E2: { score: 1, evidence: "竞品拆解提到螺纹款" }
  E3: { score: null, evidence: "无许可或标准线索" }
  F1: { score: 2, evidence: "P1 螺纹锁紧可脱离核心单独实施" }
  F2: { score: 2, evidence: "P1 为 alternative，P2 为 chain，均不复述核心" }
  F3: { score: 2, evidence: "P1 有竞品拆解图与密封结构" }
```

跑：

```bash
python skills/patent-layout/tools/check_scorecard.py -i outputs/{案件}/fence/scorecard.yaml --case-dir outputs/{案件}
```

以 `SCORECARD_OPEN:` / `SCORECARD_BORDERLINE:` / `SCORECARD_JSON:` 为准（作答合法时退出码为 0；是否过门槛看 `SCORECARD_OPEN`）。`SCORECARD_ERROR:` 或抛出「正分必须写 evidence」就改作答重跑。

## 回写页面

校验结论不另写文件。评分落盘后**重新出页面**，作答表、分件门槛、结论会写进「立项校验」页签和顶部结论卡：

```bash
python skills/patent-layout/tools/emit_fence_html.py --dir outputs/{案件}/fence
```

须再见到 `FENCE_HTML:`。未评分时页面上是「尚未评分」；重出后应消失。

## 三档结论

| 脚本 | 结论句（页面照此显示，对话用同一口径） |
|------|--------|
| `SCORECARD_OPEN:1` | 推荐按「本轮」分件写交底。 |
| 未过门槛且 `SCORECARD_BORDERLINE:1` | 不推荐本趟拆多件，建议先只留核心件；若仍要写，只动仍有落点空间且材料够的节点。 |
| 未过门槛且非临界 | 不推荐做保护型 1+N，先把核心件必要特征或材料补够。 |

## 对话

给出页面路径，说明立项校验已写进该页面。结合门槛说人话（**推荐 / 不推荐**），不要只报脚本字段。可以顺带报一句覆盖计数，但说明它不是授权率，也不是价值分。

回复末块 **`Read` `delivery_confirm.md`**。要改节点或先只留核心件，写进「本方案可调整」。矩阵里公开方案已较多的格子仍不得列为本轮。不要让用户在文件里勾选。不要把申请、案卷、专利地图、对照表列为下一步。

用户确认后 **`Read` `dispatch.md`**。
