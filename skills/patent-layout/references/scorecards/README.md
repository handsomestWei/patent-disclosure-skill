# 立项评分表（可外挂替换）

默认表 [`gbt42748_fence.yaml`](gbt42748_fence.yaml)：法律 / 技术 / 经济（GB/T 42748 三维）+ 围栏可行性。  
用于保护型 1+N **立项之后**的弱校验（至少一篇可写外围、材料够），**不**决定要不要做布局。  
作答表、分件门槛和结论由 `tools/emit_fence_html.py` 写进布局页面的 **立项校验** 页签，不另写说明稿。  
**未决不得正分。** 不发「高价值专利」证书，页面与对话也不写「高价值达标」。

## 加载顺序（后者整表替换，不按题合并）

1. 仓库 `references/scorecards/gbt42748_fence.yaml`
2. 环境变量 `PATENT_LAYOUT_SCORECARD` 指向的 YAML（拆包前的 `PATENT_DISCLOSURE_SCORECARD` 仍认）
3. 案件目录 `fence_scorecard.yaml`（与交底产出同级，或 `fence/` 下）

换表时保持 `id` / `items` / `thresholds` 形状，见 `references/schemas/scorecard.schema.yaml`。门槛行由脚本按 `thresholds` 生成，换表后无需改页面。

```bash
python skills/patent-layout/tools/check_scorecard.py --table
python skills/patent-layout/tools/check_scorecard.py -i outputs/某案/fence/scorecard.yaml --case-dir outputs/某案
```
