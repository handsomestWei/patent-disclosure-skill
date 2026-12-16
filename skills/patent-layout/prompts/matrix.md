# 保护型 1+N · 技术功效矩阵

突围已落盘。做**手段 × 功效**矩阵，用来看哪一格值得立项、哪一格已经挤。

## 格子

- 行：`means`（来自分解的模块 / 结构 / 步骤，用手段词）  
- 列：`effects`（核心件里写过的技术效果，用功效词）  
- 格：`density` 只能是 `dense`（公开方案已较多）| `sparse`（仍有落点空间）| `unchecked`（尚未检索）

**未检索不得标空白，也不得写成蓝海。** 没查的格子必须 `unchecked`。核心自己也要落在它那一格。

## 填密度

对「手段词 + 功效词」检索。**有专利 MCP 时按下文「用专利 MCP 填密度」**；否则用本包副本，**一词一页**：

```bash
python skills/patent-layout/tools/crawl/cnipa_epub_search.py --type invention 手段词 功效词
```

读 MCP 命中或 `EPUB_HITS_JSON:`，每格记下：

| 字段 | 写什么 |
|------|--------|
| `query` | 实际用的检索词 |
| `hits` | 本次取回的条数（只是一页，不是总量） |
| `pubs` | 最多 3 个代表公开号 |
| `note` | 为什么判成这一档，一句；用了专利 MCP 的写明数据库名 |

命中多且方案接近 → `dense`；有区别空间 → `sparse`；检索失败或没跑 → `unchecked`，**不写** `query` / `hits`。不要把核心件的对比清单整段复制进矩阵。

### 用专利 MCP 填密度

会话里有专利 MCP（工具名或描述涉及专利的检索、著录、全文等）时，用它替代上面的公布站副本：

- **先读后调**：读工具描述与入参表。第一格只取第 1 页，读返回核对是否真成功（有无 `error` / `code`）、结果是否切题；核对通过后其余格照用，不再逐格试探。
- **每格查一次就够**：只取第 1 页，条数与公布站一页相当（约 10 条；工具不能自定条数的，用它默认的第一页），不翻页、不补详情。带上核心件的专利类型；语义入口给一句「手段＋功效」，关键词入口从最保守形态写起，试了几次都不通就退到不带字段的词。
- **口径不变**：`hits` 仍写本次取回的条数，整张矩阵同一口径。返回里的精确总数写进 `note`（如「精确总数约 230」）；封顶值（如恒为 2000）与「本页是否取满」都不当总量。
- **回退**：调用失败或核对不过 → 该格先用公布站副本查一次；仍失败就标 `unchecked`。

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
