# 专利地图

解读笔记攒多了不好翻？点名后在本机摊开六种图。只读库，**不改技能、不改笔记**。
<!-- 使用 HTML 表格：避免 GitHub 管道表把左列挤窄 -->
<table>
<colgroup>
<col width="1%">
<col>
</colgroup>
<thead>
<tr><th align="left" nowrap width="1%">能力</th><th align="left">说明</th></tr>
</thead>
<tbody>
<tr><td nowrap width="1%"><strong>六种图</strong></td><td>地形看技术扎堆在哪，四象限看申请人站位，引证网看同族怎么串，功效矩阵看手段对功效，仪表盘看这一库的家底，权要特征按已核特征清单聚类；缺清单的文献单列</td></tr>
<tr><td nowrap width="1%"><strong>本机页面</strong></td><td>说一声就起本机页，浏览器打开即可。图上的点来自已读解读笔记；加速副本在 <code>{Documents}/patent-disclosure-skill/patent-map/</code>（和 oa 同级，<code>PATENT_MAP_HOME</code> 可改）</td></tr>
<tr><td nowrap width="1%"><strong>地形怎么摊</strong></td><td>按中文小模型把案例铺到沙盘上（<code>bge-small-zh</code>，本机 ONNX，不用 PyTorch）。模型也落在上面那个目录；没装也能开图，地形先按分类号簇</td></tr>
</tbody>
</table>

用法：「专利地图」或「案例地图」。库里要先有通俗解读笔记；本包不读专利全文。

## 手动比较两份检索快照

已有两次检索的结果时，在仓库根目录运行（单独拷包时去掉 `skills/patent-map/`）：

```bash
python skills/patent-map/tools/compare_snapshots.py 旧.json 新.json
```

只读两个本地 UTF-8 JSON 文件，向标准输出打印 JSON；输入结构错误返回 2，不把坏文件当零命中。无需 vault、模型或第三方库，不开地图、不访问链接、不检索或定时运行。

### 输入约定 `patent-map.search/1`

可直接使用 `patent-search` 的 `EPUB_SEARCH_JSON:` 或 `GP_SEARCH_JSON:` 后面的**单个对象**，分别另存为文件，去掉行首前缀。不是 Markdown、网页接口原始返回或地图索引。旧输出没有 `snapshot_schema` 也能读。以下是补充了可选字段的合成示例：

```json
{
  "snapshot_schema": "patent-map.search/1",
  "source": "本地示例库",
  "scope": "published_records_only",
  "query_mode": "advanced",
  "query": {"title": "油冷", "max_pages": 2},
  "queried_at": "2026-12-01 10:00:00",
  "complete": true,
  "query_version": "检索式-3",
  "family_scheme": "示例库/简单同族",
  "hits": [{
    "pub_number": "CN120000001A",
    "publication_date": "2025-03-05",
    "link": "示例库:CN120000001A",
    "family_id": "F1",
    "version": "公开文本-1",
    "evidence_scope": "abstract_only"
  }]
}
```

- 必填：`source`、`scope`、`query_mode`、非空 `query`、`queried_at`（同一时区，格式如上）和 `hits`（零命中为 `[]`）。保留实际检索式、局别、筛选和页码。`complete` 缺失、非完整、非首页或返回条数不符会提示覆盖待核；海外单页到末页不等于全量。
- `query_version` 是检索方案版本，`version` 是对应公开号的文本版本。`evidence_scope` 沿用解读口径 `full_text`、`partial`、`abstract_only`，另可填 `bibliographic`（仅著录）、`unknown`（默认）。有全文不等于核过权要。没有依据就留空，不从标题、片段或同族补证据。
- 国内 `publication_records[]` 按公开号展开；同申请的公开、授权公告分别保留。补充信息须写到对应公开号上。公开号忽略空白和大小写，支持两字母局别＋数字＋种类码（如 `A`、`B2`）；缺号或不支持的格式列入待核。比较字段相同的重复项只算一次，冲突同号从两侧排除。
- **只有来源和 `family_scheme` 一致且有明确 `family_id` 才合族**，标识及版本均用字符串。原检索结果通常缺少这些字段；只有外部可追溯依据时才在副本补齐。不用申请号、`family_countries`、相同标题或相似度猜同族。

### 怎么看增量

先看 `condition_differences` 和 `uncertain`，结合 `before` / `after` 中的来源、时间和检索条件判断能否比较。`only_after`、`only_before` 只表示该次快照独有的公开号；`changed` 列出同号的申请号、公开日、链接、同族 ID、文本版本或证据范围变化。`family_changes` 按族列一次前后成员，和公开号清单不能相加；为空也可能是缺少同族依据。以上均不是新增公开、撤回、失效或技术内容变化的认定。
