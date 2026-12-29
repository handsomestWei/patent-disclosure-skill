# 材料变更与定向复核

在 `docket.yaml` 顶层维护下列声明。只登记能定位的技术材料；缺联系人等非阻塞著录事项仍走 `issues`。路径相对 **docket.yaml 所在目录**（或本机绝对路径），与派工时的工作区路径区分。不需要申请包另出交接文件。

```yaml
material_tracking:
  materials:
    pitch: {path: inputs/parameters.json, pointer: /pitch, version: v1}
    width: {path: inputs/parameters.json, pointer: /width, version: v1}
  records:
    "belt:claims:v1:C1:F1": {kind: feature, depends_on: [pitch]}
    example-1: {kind: embodiment, depends_on: ["belt:claims:v1:C1:F1"]}
    fig-1: {kind: figure, depends_on: [example-1]}
    check-1: {kind: check, depends_on: [fig-1, "belt:claims:v1:C1:F1"]}
    search-2: {kind: search, depends_on: [width]}
```

- `materials` 用稳定逻辑 id。`version` 用明确字符串（日期请加引号），是该逻辑材料的版本。整文件按原始字节 SHA-256 检测；同文件多个参数可指定 JSON Pointer（支持数组、`~0`、`~1`），同时保存整文件和选中值摘要。只有选中值、逻辑版本、路径或选取位置改变才影响该参数。例：仅把 `{"pitch": 4, "width": 8}` 的 pitch 改为 5，复核 F1、实施例、图和校验，不重跑 search-2。不要给未变参数一并升级逻辑版本。非 JSON 整文件不能自动区分参数；需粒度更细时让材料提供方分别落盘。
- `records` 键直接用完整 `qualified_id`（本例 `case_id: belt`），没有才用本案稳定局部 id。`depends_on` 只按完整键精确匹配，指向材料或其他记录；不得用尾号、路径相似或聊天推断关系。依赖方向是“本记录使用了谁”。声明变更也会触发下游；换版替代旧 id 时同步改引用，并把撤下的 id 列在 `material_tracking.retired: [旧id]`，不要删除历史。首轮产物未出可先填 `records: {}`，交接后补齐。
- 已有申请包的 `claim_evidence.json` 时，请申请包先复核本轮索引。按 `nodes` 和 `features[].upstream` 把显式关联登记到 `records`；将原始材料本身登记到 `materials`，对应事实依赖该材料，说明书段落及图件依赖相关权要特征。不能只监视导出的索引，否则重建前发现不了原件变化。没有登记的关系不得推断为已覆盖。

## 执行

```bash
python skills/patent-docket/tools/track_changes.py --yaml outputs/docket/belt/docket.yaml
python skills/patent-docket/tools/track_changes.py --yaml outputs/docket/belt/docket.yaml --reviewed belt:claims:v1:C1:F1 example-1 fig-1 check-1 --evidence reviews/round-2.md
python skills/patent-docket/tools/track_changes.py --yaml outputs/docket/belt/docket.yaml --check
```

1. 初次扫描建立基线，新记录为 `unconfirmed`。后续修改落盘后先扫描，读取 `impact_history` 末项的 `changed`、`unknown` 和 `pending`（直接原因见 `causes`）。`needs_review` 表示旧结果不能沿用，`unknown` 表示缺文件、版本、字段或引用等；材料没有任何下游也须补映射。按原因沿依赖核对原文，不自动改正文、原校验、议题或轮次。
2. 由负责的包实际复核或重做，**仅对已确认的 id** 登记 `--reviewed` 和非空依据文件 `--evidence`；上游须先确认或同批确认。材料变化后必须先重新扫描，缺失、重复扫描、内容回退、只核上游都不能消掉下游待办。工具仅记录依据路径与摘要，不判断其技术内容。保存历版原件和复核文件，摘要不能恢复原文。
3. 扫描有变化或登记复核才追加 `impact_history`，不要手改。`--check` 只读。退出码 **0**：声明范围内无待办；**1**：有待办或只读发现不同步，继续定向处理；**2**：无声明、声明错误、依赖环、复核不合规等，先修正，不得据旧状态收口。`validate_docket.py` 主查结构和同步，进行中可带待办，`terminal_complete` 不可。`emit_tracker.py` 展示最近快照。
4. 老案没有上述字段仍按原流程校验；不要将未追踪说成“未变化”。接入时只以能核实的当前文件建基线，不补造过往。扫描仅覆盖声明的文件与关系，不遍历目录发现新文件，不能证明映射完整、权要有效或查新充分。
