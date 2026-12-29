# 保护型 1+N · 技术功效矩阵

突围已落盘。做**手段 × 功效**矩阵，用来看哪一格值得立项、哪一格已经挤。

## 格子

- 行：`means`（来自分解的模块 / 结构 / 步骤，用手段词）  
- 列：`effects`（核心件里写过的技术效果，用功效词）  
- 格：`density` 只能是 `dense`（复核范围内方案较多）| `sparse`（复核范围内有具体差异）| `unchecked`（未查或关联待核）

**未检索不得标空白，也不得写成蓝海。** 没查的格子必须 `unchecked`。核心自己也要落在它那一格。

## 填密度

先取样：有专利 MCP 时先读参数，用核心件同类型查「手段＋功效」，核对返回状态与相关性；不可用时用本包副本：

```bash
python skills/patent-layout/tools/crawl/cnipa_epub_search.py --type invention 手段词 功效词
```

1. 本包按词分别查首页，`EPUB_HITS_JSON:` 是公开号并集，不是交集。五篇只提手段、五篇只提功效，`hits: 10`，同篇支持仍为 0 篇。MCP 首页同样只作样本。记 `scope: sample`、实际 `query`、去重取回量 `hits`、至多三个 `pubs`、来源与范围 `note`；密度仍为 `unchecked`。成功零命中写 0；失败写 `scope: failed` 和原因，不写 `hits`；没查省略 `scope`。
2. 关键格（拟判密度或列本轮）按需补检，取得候选原文。把同一公开号的实际权项或段落写入 `originals`。核实**该手段如何产生该功效**后才填 `relations`，绑定本格编号、代表公开号、`claim` / `description`、定位、连续关联摘录和其中两处原词，`verified: true` 表示已核原文，`related: true` 表示确认关系。仅共现、摘要、跨篇拼接、跨段无法定位或无法取证均不填。脚本只检查归属、摘录和确认字段，语义仍须复核。
3. 超出首页取样且已核关联才用 `scope: reviewed`。`note` 写明来源、实际复核范围及差异或拥挤理由，不按条数自动判断。`support_count` 只数经核代表文献，不是总量。缺证（含旧稿）改 `unchecked`；不得断言行业空白。节点回填 `node_id`，只有所有关联格均核为 `sparse` 才可考虑本轮，仍须用户确认。

落盘 `outputs/{案件}/fence/matrix.yaml`（接着突围的虚构示例，公开号和摘录均非真实证据）：

```yaml
version: 2
means:
  - id: m1
    label: 卡扣快拆
  - id: m2
    label: 螺纹旋紧
  - id: m3
    label: 到位检测
effects:
  - id: e1
    label: 单手更换不漏
  - id: e2
    label: 防止未装到位
originals:
  - {pub_number: CN210000001U, section: description, locator: "[0012]", text: "按动卡扣即可单手快拆，阀口同步关闭以防漏。"}
  - {pub_number: CN210000006U, section: claim, locator: 权1, text: "螺纹旋紧至限位时露出标线以防止未装到位。"}
  - {pub_number: CN210000007A, section: description, locator: "[0020]", text: "通过微动开关检测到位，防止未装到位即启动。"}
cells:
  - mean: m1
    effect: e1
    density: sparse
    node_id: C1
    query: 卡扣 滤芯 快拆 密封
    hits: 9
    pubs: [CN210000001U, CN210000002U]
    scope: reviewed
    relations:
      - {mean: m1, effect: e1, pub_number: CN210000001U, section: description, locator: "[0012]", quote: "按动卡扣即可单手快拆，阀口同步关闭以防漏", mean_phrase: 卡扣, effect_phrase: 防漏, verified: true, related: true}
    note: 示意库补查密封阀并核对两件原文，卡扣方案未见本案导向筋组合。
  - mean: m2
    effect: e1
    density: unchecked
    scope: sample
    query: 螺纹 滤芯 接口 密封
    hits: 31
    pubs: [CN210000003U, CN210000004U, CN210000005A]
    note: 仅公布站各词首页并集，未核关联。
  - mean: m2
    effect: e2
    density: sparse
    node_id: P1
    query: 螺纹 旋紧 到限 指示
    hits: 4
    pubs: [CN210000006U]
    scope: reviewed
    relations:
      - {mean: m2, effect: e2, pub_number: CN210000006U, section: claim, locator: 权1, quote: 螺纹旋紧至限位时露出标线以防止未装到位, mean_phrase: 螺纹旋紧, effect_phrase: 防止未装到位, verified: true, related: true}
    note: 示意库补查限位并核权1，标线方案与本案机械止挡不同。
  - mean: m3
    effect: e1
    density: unchecked
  - mean: m3
    effect: e2
    density: sparse
    node_id: P2
    query: 滤芯 霍尔 到位 检测
    hits: 3
    pubs: [CN210000007A]
    scope: reviewed
    relations:
      - {mean: m3, effect: e2, pub_number: CN210000007A, section: description, locator: "[0020]", quote: "通过微动开关检测到位，防止未装到位即启动", mean_phrase: 微动开关检测到位, effect_phrase: 防止未装到位, verified: true, related: true}
    note: 示意库补查并核说明书，微动开关与本案磁环加霍尔不同。
```

此时 `node_id` 可以先空着，立项后回填。

校验：

```bash
python skills/patent-layout/tools/check_layout.py --matrix outputs/{案件}/fence/matrix.yaml
```

成功须见 `LAYOUT_OK:matrix`。然后 **`Read` `plan.md`**。
