# 保护型 1+N · 立项

矩阵已落盘。**先写出推荐方案，等人点头后再分头写交底，不要直接批量开写。**

只根据分解、突围、矩阵、核心件与材料，不编新结构。`strategy` 只能是 `protective`。本步写 `family.yaml`，页面由脚本从它生成；**不再另写 Markdown 说明稿，禁止手写或改写 HTML**。

## 立项（只做保护型）

**核心 1 件（默认，最多 2）**，沿用核心件的类型：

- 要新写的核心：`slim_note` 加 `slim` 写清从核心件**拿掉**哪些点、各去了哪里；`skeleton.independent` 写留在独权的 `F` 编号；`skeleton.dependents` 写从属退路 `K1…`（可用 `parent` 嵌套），每条注明它挡哪条路线。
- 既有核心（`existing: true`，已申请或已授权）：不写 `slim*`，`skeleton` 照它现有的权要填，本轮不重写。

**外围 N**，四类，互不吞并：

| `n_class` | 写什么 |
|---|---|
| `improve` | 改进结构或参数组合，须能单独实施 |
| `alternative` | 替代实现。竞品换一种做法就能绕开核心、从属盖不住的，由它去挡；突围里 `replace` / `equivalent` 且商业上会走的路线是它的来源。仍是护自己，不是围别人 |
| `scenario` | 应用场景 / 工况 / 产品形态 |
| `chain` | 上下游：检测、接口、制备、使用 |

- 外围若只是核心独权下位 → **不要**单独立节点，写进核心的 `skeleton.dependents`。
- 每件写 `blocks`：它挡住哪几条绕行路线。标了「单独立项」的路线必须有外围去挡；「放核心从属」的由核心独权（核心的 `blocks`）或某条从属去挡。
- `distinct_from_core`（外围必填）：与核心的差异特征。不能把核心的必要特征再说一遍。
- `why`：为何单独立项；不列本轮的，写为何先放下。
- 批次 `batch`：`now` 本轮 / `next` 下轮 / `reserve` 储备。`next`、`reserve` 必须写 `trigger`（触发条件，如「量产前」「竞品出现时」）。
- **列为本轮的条件**：新写核心及外围都有对应格，所有关联格均有同篇依据、复核为 `sparse`，且材料够（`material_ok: true`）。否则放 `next` 或 `reserve` 并写触发条件。综合密度先看是否有 `dense`，再看有无 `unchecked`；无对应格也记 `unchecked`。本轮合计核心 ≤ 2、外围 ≤ 3。
- `geography_note`：本趟只出中国交底。
- `filing_note`：提交顺序提示，见下。

### 提交顺序提示（写进 `filing_note`）

- 新写核心时默认写：「核心与本轮外围同日提交。核心正文不写外围细节，避免成为外围的抵触申请；下轮外围宜在核心公布前提交。」
  原因：自己先申请、后公布的核心，会构成后申请外围的抵触申请（只影响新颖性）；核心公布后又成为外围的现有技术。所以外围宜同日或在核心公布前提交，核心正文不要把外围细节写全。
- 既有核心：「核心已申请或已授权：外围宜在核心公布前提交，避免核心成为外围的现有技术。」
- 结构类核心可加一句「可评估同日申请发明 + 实用新型」，但不自动安排。
- 这只是提示，具体由代理人定。页面会照此标注。

### 写给人看的字段

`title`、`necessary_features`、`why`、`distinct_from_core`、`slim_note`、`note` 会直接显示在页面上，用人读的用语：

| 不要写 | 改成 |
|--------|------|
| 本趟建议成文 | 这一轮打算写 |
| 本趟不成文 | 这一轮先放下 |
| 核心缩权 | 从核心件拿掉 |
| 从属退路 | 可放从属的 |
| 密 / dense | 公开方案已较多 |
| 疏 / sparse | 复核范围内有具体差异 |
| 未查 / unchecked | 未查或关联待核 |

落盘 `outputs/{案件}/fence/family.yaml`（接着矩阵的示例，换成案情）。`title` 必须含「专利布局」，并点明保护型 1+N：

```yaml
version: 2
title: 专利布局 · 保护型1+N
strategy: protective
case_id: filter-seat
case_title: 快拆滤芯座
protect_target: 滤芯接口 · 单手更换后不漏
source_disclosure: outputs/快拆滤芯座/快拆滤芯座_20261206090000.md
source_kind: disclosure
geography_note: 本趟只出中国交底。
filing_note: 核心与本轮外围同日提交。核心正文不写螺纹与检测细节，避免成为外围的抵触申请；下轮外围宜在核心公布前提交。
nodes:
  - id: C1
    role: core
    patent_type: invention
    title: 一种卡扣与导向筋复合定位的滤芯座
    necessary_features: 卡扣与导向筋共同对滤芯周向定位；滤芯插入到位后轴向压紧密封圈。
    slim_note: 从核心件拿掉到位检测与转接座两处。
    slim:
      - item: 到位检测
        to: P2
        how: 转为外围
      - item: 转接座
        to: P3
        how: 转为外围
    skeleton:
      independent: [F1, F2]
      dependents:
        - id: K1
          text: 导向筋沿周向均布至少三条
          blocks: [R2]
        - id: K2
          parent: K1
          text: 导向筋的自由端设导入斜面
    blocks: [R3]
    why: 效果来自「卡扣加导向筋」这一组合。收成独权后，省导向筋、筋槽互换都还落在里面。
    matrix_density: sparse
    material_ok: true
    batch: now
  - id: P1
    role: satellite
    n_class: alternative
    patent_type: utility_model
    title: 螺纹锁紧式滤芯座
    necessary_features: 接口设内螺纹与到位限位台，旋紧到位后密封圈被轴向压紧。
    distinct_from_core: 核心用卡扣快拆；本件用螺纹旋紧，并带到位限位台。
    blocks: [R1]
    why: 竞品改螺纹即可绕开核心，从属盖不住。
    matrix_density: sparse
    material_ok: true
    batch: now
  - id: P2
    role: satellite
    n_class: chain
    patent_type: invention
    title: 滤芯插入到位检测装置
    necessary_features: 座体内设磁环与霍尔元件，按磁场变化判定滤芯是否插到位。
    distinct_from_core: 检测装置，不涉及卡扣与密封结构。
    why: 材料只有一句话，等结构图补齐再写。
    matrix_density: sparse
    material_ok: false
    batch: next
    trigger: 拿到检测模块的结构图与装配方位后
  - id: P3
    role: satellite
    n_class: scenario
    patent_type: utility_model
    title: 多接口滤芯转接座
    necessary_features: 转接座一端对接座体卡扣，另一端设不同规格的滤芯接口。
    distinct_from_core: 应用形态，不改核心的定位与密封结构。
    why: 产品规划只提了一句，且这一格尚未检索。
    matrix_density: unchecked
    material_ok: true
    batch: reserve
    trigger: 产品规划明确转接座型号、补检索后
```

## 校验

三份一起给，脚本除了逐份校验，还会核对它们之间对不对得上（`blocks` 引用、处置与由谁挡、节点与矩阵格）：

```bash
python skills/patent-layout/tools/check_layout.py --family outputs/{案件}/fence/family.yaml --around outputs/{案件}/fence/design_around.yaml --matrix outputs/{案件}/fence/matrix.yaml
```

- `LAYOUT_ERROR:…`：逐条改底稿再跑，不带错往下走。
- `LAYOUT_WARN:…`：不挡流程的疑点（如替代实现未关联绕行路线）。能改就改；用户明确要求保留的，在对话里说一句。

## 出页面

```bash
python skills/patent-layout/tools/emit_fence_html.py --dir outputs/{案件}/fence
```

成功见 `FENCE_HTML:` 路径与 `SIZE_KB:`。见 `FENCE_HTML_ERROR:` 就按提示先改底稿。

页面就是给人确认的立项方案：保护圈、族树、绕行路线、功效矩阵，外加稍后写入的立项校验。

## 对话

只说三件：这是保护型 1+N 方案；页面路径；一句覆盖计数（「绕行路线 4 条：已挡 3 条，商业上不会走 1 条」）。说明**立项校验在评分后写进同一页面**。公开方案已较多的格子不要列为本轮。不要让用户在文件里勾选。

然后立刻 **`Read` `score.md`**：作答、跑脚本、重出页面，再按三档建议说话。**未确认不得进入 dispatch。**
