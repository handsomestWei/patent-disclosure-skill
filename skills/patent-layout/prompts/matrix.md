# 保护型 1+N · 技术功效矩阵

突围已落盘。做**手段 × 功效**矩阵，用来看哪一格值得立项、哪一格已经挤。

## 格子

- 行：`means`（来自分解的模块 / 结构 / 步骤，用手段词）  
- 列：`effects`（核心件里写过的技术效果，用功效词）  
- 格：`density` 只能是 `dense`（公开方案已较多）| `sparse`（仍有落点空间）| `unchecked`（尚未检索）

**未检索不得标空白，也不得写成蓝海。** 没查的格子必须 `unchecked`。核心自己也要落在它那一格。

## 填密度

对「手段词 + 功效词」检索：用户环境有专利检索 MCP 就用它（`query` 写实际检索式，数据源名称写进 `note`）；否则用本包副本，**一词一页**：

```bash
python skills/patent-layout/tools/crawl/cnipa_epub_search.py --type invention 手段词 功效词
```

读 MCP 命中或 `EPUB_HITS_JSON:`，每格记下：

| 字段 | 写什么 |
|------|--------|
| `query` | 实际用的检索词 |
| `hits` | 这一页返回的条数（只是一页，不是总量） |
| `pubs` | 最多 3 个代表公开号 |
| `note` | 为什么判成这一档，一句 |

命中多且方案接近 → `dense`；有区别空间 → `sparse`；检索失败或没跑 → `unchecked`，**不写** `query` / `hits`。不要把核心件的对比清单整段复制进矩阵。

`dense` 的格子可以立项，但**不得列为本轮**。立项后把落在这一格的节点编号回填到 `node_id`。

落盘 `outputs/{案件}/fence/matrix.yaml`（接着突围的示例；公开号为示意）：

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
cells:
  - mean: m1
    effect: e1
    density: sparse
    node_id: C1
    query: 卡扣 滤芯 快拆 密封
    hits: 9
    pubs: [CN210000001U, CN210000002U]
    note: 多为单卡扣无导向筋，卡扣加导向筋的组合少见。
  - mean: m2
    effect: e1
    density: dense
    query: 螺纹 滤芯 接口 密封
    hits: 31
    pubs: [CN210000003U, CN210000004U, CN210000005A]
    note: 螺纹旋紧是常规做法，公开方案很多。
  - mean: m2
    effect: e2
    density: sparse
    node_id: P1
    query: 螺纹 旋紧 到限 指示
    hits: 4
    pubs: [CN210000006U]
    note: 带到位指示的少。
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
    note: 多为机械微动开关，磁环加霍尔的少。
```

此时 `node_id` 可以先空着，立项后回填。

校验：

```bash
python skills/patent-layout/tools/check_layout.py --matrix outputs/{案件}/fence/matrix.yaml
```

成功须见 `LAYOUT_OK:matrix`。然后 **`Read` `plan.md`**。
