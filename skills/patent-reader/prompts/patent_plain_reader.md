# 专利通俗解读（阅读模式）

## 适用时机

用户意图为**读懂已有专利**（反向阅读），而非撰写交底书。典型触发：

- 专利通俗解读、读专利、看懂专利、反向专利
- 提供专利号 / 专利 PDF / 粘贴权利要求或说明书
- `/patent-read`、`/读专利`

**与主流程关系**：本流程**不**执行 intake → 交底书 Step 1–8。

## 阅读层次

- **速读**：用户只要看懂权一、这篇保护什么。先取证，回答保护范围、技术问题、必要关系和原文位置后结束。不探测 Obsidian，不入库，不做图谱。
- **精读**：权要树、特征、说明书支持与附图。笔记写到 `outputs/patent_reader/`。
- **入库**：用户明确要写入知识库、做图谱或给地图用时，再走下面的库路径探测。

## 是否依赖 Obsidian？

入库和图谱才需要 Obsidian 库（`PATENT_READER_OBSIDIAN_VAULT`）。  
取证与中间产物**一律**写在用户工作区 `outputs/patent_reader/`（与 `outputs/patent-search/`、`outputs/exam-policy/` 同级）。无库时笔记也落在该目录。  
速读、对照表派工、布局派工都不要在取证前询问库路径。用户安装与可选社区插件见 **`docs/obsidian-setup-guide.md`**，仅入库时再引导。

## 第 0 步（仅入库）：探测 Obsidian 与库路径

用户要入库时再运行：

```bash
python skills/patent-reader/tools/vault/check_obsidian_env.py --json
```

| 结果 | Agent 行为 |
|------|------------|
| `status=ready` 且有 `resolved.vault` | 可 `--auto-accept` 写入持久化；本会话设置 `PATENT_READER_OBSIDIAN_VAULT` 后继续 |
| `needs_user_input=true`（未装 / 多库 / 无库） | 取证和速读不暂停。入库前再请用户给出库根路径；用户只要 Markdown / 不要库时，降级写 `outputs/`。**对照表派工 / 布局派工 / 速读**：直接降级继续取证，不要问库路径 |
| 用户提供路径后 | 执行 `--set "路径"`（Windows 可选再加 `--setx`），并在后续 Shell 中带上该环境变量 |

```bash
# 用户给出路径后
python skills/patent-reader/tools/vault/check_obsidian_env.py --set "库路径" --setx

# Windows 当前会话（Agent 后续命令需带上）
# PowerShell: $env:PATENT_READER_OBSIDIAN_VAULT = "库路径"
```

持久化文件：`~/.patent-disclosure-skill/obsidian_vault.txt`（脚本自动读，不单靠环境变量）。

用户明确说「只要 Markdown / 不要 Obsidian」→ 跳过入库增强，写入 `outputs/` 即可。

**被对照表（`patent-chart`）派工时**：不要因 `needs_user_input` 暂停取证。Obsidian 未就绪就降级写 `outputs/patent_reader/`，把 **`claim_features.json`**（以及尽量 `description_paragraphs.json`）跑完再交还路径。对照表默认**连从属权利要求一起拆**成特征行，除非用户明确只要独权。

**被布局（`patent-layout`）派工时**：同样不要问库路径，Obsidian 未就绪就降级写 `outputs/patent_reader/`。把 **`claim_features.json`（含从权）** 和**通俗笔记**跑完再交还路径。不入库、不做图谱、不裁附图、不为布局补全未给出的结构。

## Obsidian 增强（L0–L2）

写笔记前 **`Read`**：

- `skills/patent-reader/prompts/obsidian_ofm_companion.md` — Callout / frontmatter / Mermaid 规范
- 专利类型判定：取证拿到公开号后，**优先自动判别**（公开号种类码 / `tools/patent_type.py --pub …` / `fetch_pdf_status.json` 的 `patent_type`）；用户声明优先于自动结果。若为**实用新型**或**外观设计**：另 `Read` `skills/patent-reader/prompts/type_hooks.md` 与对应 `prompts/fill_*_schema.md`；在 workdir 写入 `structure_schema.json` 或 `appearance_schema.json`（合同见 `references/schemas/`），再写笔记正文。用户未声明时**不得**因「没说类型」而跳过 Schema。
- `references/patent_obsidian_format.md` + `assets/patent_note_template.md`

**标题纪律**：交付笔记的 `##` / `###` / callout 标题只用简洁名称（如「二、连贯叙事」「七、和现有技术的差别」），**禁止**加「（故事线）」「（若能从原文读出）」「（专利内依据）」等给 Agent 的说明。模板里「写作提示 · 勿写入交付稿」仅供撰写时参考，不得原样留在正文。

**实现痕迹禁令（硬性）**：交付笔记与库内索引**禁止**出现脚本/工具文件名（如 `*.py`）、流水线字段路径（如 `context_anchor.ipc_application`）、内部裁图文件名（如 `page_001_xref_01.png`）、Schema 合同名括号（如「结构说明（StructureSchema）」）及「由 `*_schema.json` 入库生成」类脚注。附录「来源」只写「离线 IPC 行业词表」等自然语言；附图说明只写「第 N 页」。结构/外观节标题用「结构说明」「外观要点」；连接关系「自/至」须为「件号 + 名称」。

有库时，`write_patent_obsidian_note.py` 入库会**自动** `bootstrap_vault`（CSS / Bases / 关系图 Groups），并把申请日、公开日、发明人、机构、文内引证公开号、**技术手段/功效**写入 frontmatter（供专利地图）。**勿**再引导用户手动复制 CSS 或单独为「配库」跑初始化；交付对话只引导可选社区插件（见 `obsidian_plugin_guide.md`）。
## 工作流（严格按序）

生成运行 ID：`read-<公开号或slug>-<YYYYMMDDHHmm>`（**RUN**）。  
本轮全部中间产物写在用户工作区 **`outputs/patent_reader/${RUN}/`**。命令在工作区根执行；禁止写到技能安装目录或 `tmp/`。

### 第 1 步：取证与结构化

**有专利 MCP 时（只有公开号、无本地全文时优先走它）**：会话里有专利 MCP（工具名或描述涉及专利的全文、著录、法律状态等）时，用它取这一件的权利要求书与说明书全文，替代下文的 `fetch_patent_pdf.py`：

- 先读工具描述与入参表，按公开号取，只取这一条。首次返回先看是否真成功（有无 `error` / `code`），再认字段：哪段是权利要求、哪段是说明书。
- 全文原样落成 `outputs/patent_reader/${RUN}/source/<公开号>.txt`：依次写摘要、权利要求书、说明书，每段顶格写标题，去掉 HTML 标签，保留原有编号与段号，不删改、不概括。随后走下文「已有全文」入口 extract。
- 取不到、核对不过或该件未收录 → 回退下文默认入口。外观件仍走 `fetch_design_views.py`。海外件默认仍走 `fetch_gp_fulltext.py`；被限流或连不上、而专利 MCP 收录该件时，同样按上面两步取全文落成文本，引文保留原文语种。

**海外公开号**（US / EP / WO / JP / KR 等，不是 `CN…`）：只跑下面一条，一次请求写出 `claim_tree.json`、`raw_sections.jsonl`、`description_paragraphs.json`、`source_manifest.json`、`synthesis_bundle.json`，并下载官方 PDF 到 `source/`：

```bash
python skills/patent-reader/tools/extract/fetch_gp_fulltext.py \
  --pub <海外公开号> -o outputs/patent_reader/${RUN}
# stdout 含 PATENT_TYPE、DESC_PARAS、PDF；状态见 fetch_gp_status.json
```

- 不再跑 `fetch_patent_pdf.py`、`extract_patent_text.py`，也不跑国知局核验和 `fetch_design_views.py`。有 PDF 时附图仍按下文 `extract_patent_figures.py` 裁。
- 权要树的父号取自详情页结构，第 1.55 步仍要校对。
- 机翻文献（`translated_from` 非空，如 Japanese）：笔记用中文写，权要和说明书引文用英文译文，并注明「机翻自日文」；需要原文时取 `text_original`。
- 退出码 4（`GP_FULLTEXT_ERROR: reason=blocked`）：Google Patents 限流，**本轮停止，不重试**，告诉用户稍后再试或提供 PDF / 全文。退出码 1：按 `reason` 说明（`not_found` 未收录、`unavailable` 连不上），请用户提供 PDF。

**仅有中国公开号、无本地全文/PDF 时**（**禁止**每次现写下载脚本）：先跑固化入口，再 extract：

```bash
python skills/patent-reader/tools/extract/fetch_patent_pdf.py \
  --pub <公开号> -o outputs/patent_reader/${RUN}
# → outputs/patent_reader/${RUN}/source/<公开号>.pdf
# 源优先级与备选见 references/patent_pdf_sources.yaml
# stdout / fetch_pdf_status.json 含 PATENT_TYPE（公开号种类码自动判别）
```

取证成功后若尚未知类型，可再确认：

```bash
python skills/patent-reader/tools/patent_type.py --pub <公开号>
```

实用 / 外观 → 按 `type_hooks.md` 填 Schema（**有公开号即应自动触发**，勿等用户口头说类型）。

失败时按报错处理，不要编造 PDF 直链：「未收录」（新公开专利尚未上 Google）或「连不上」（检查网络后重试一次）→ 请用户提供 PDF。报「限流（HTTP 503 / 429）」时不重试，直接请用户提供 PDF 或稍后再试。全文只走 Google Patents，正常 3 秒内完成；不要改走国知局下全文。

**对照表派工**：取证成功后只跑 `extract_patent_text.py`（海外公开号用 `fetch_gp_fulltext.py` 的产出，不再 extract），校对权要树，写出 `claim_features.json`（含从权）和 `description_paragraphs.json`，**按第 1.62 步核验后**把路径与未核项交回对照表。不写通俗笔记，不入库，不裁附图，不写技术功效。海外件特征行 `text` 保留英文原句，`plain` 写中文。

**布局派工**：取证与特征行同对照表派工（含从权）。随后写出通俗笔记，把 `claim_features.json` 与笔记路径交回布局包。不入库，不做图谱，不裁附图，不写技术功效进地图。海外件特征行口径同对照表。

**外观设计（公开号 `CN…S`）**：Google 多无 PDF，`fetch_patent_pdf.py` 会报「有详情页但没有 PDF」。改用：

```bash
python skills/patent-reader/tools/extract/fetch_design_views.py \
  --pub <公开号> -o outputs/patent_reader/${RUN}
# → figures/images/view_*.jpg + figures/manifest.json + source/*_design_brief.json
```

依赖与本包国知局爬虫相同（`skills/patent-reader/tools/crawl/requirements-cnipa.txt` + Chromium）。取证后继续 `type_hooks` → AppearanceSchema；附图以 `figures/manifest.json` 为准（无需再跑 PDF 附图裁切）。

用户已提供 PDF/全文路径，或上文经专利 MCP 落成全文时：**跳过** `fetch_patent_pdf`，直接 extract。

```bash
python skills/patent-reader/tools/extract/extract_patent_text.py \
  -i <全文或 ${RUN}/source/<公开号>.pdf> -o outputs/patent_reader/${RUN} --pub-number <若有>
```

**PDF 附图（有 PDF 时执行；caption+bbox + 质量门）**：

```bash
python skills/patent-reader/tools/extract/extract_patent_figures.py \
  -i <patent.pdf> -o outputs/patent_reader/${RUN}/figures
# 人工确认后少丢可用图：追加 --include-review
```

- 读 `FIGURES_MANIFEST`：`decision=insert` 可嵌入；`placeholder` 仅用 `[!figure]` 占位。
- `quality=review` 默认 placeholder；加 `--include-review`（抽取或入库）可按 insert 处理。
- 写笔记第六节：`insert` → `![[images/…]]`；其余 → `[!figure]`。

### 第 1.5 步：技术落地线索 + 可视化草稿

```bash
python skills/patent-reader/tools/analyze/build_context_anchor.py -w outputs/patent_reader/${RUN}

python skills/patent-reader/tools/analyze/build_claim_mermaid.py \
  --claim-tree outputs/patent_reader/${RUN}/claim_tree.json \
  --pub-number <公开号> \
  -o outputs/patent_reader/${RUN}/claim_mermaid.mmd
```

- 第三节**树形结构**（◆/├─/└─）由入库脚本按**已校对**的 `claim_tree.json` 渲染；**「本项新增」列优先用你写的 `claim_deltas.json`**（见 1.6），勿再「mermaid + 表」双份主展示；`claim_mermaid.mmd` 仅作可选附件。

### 第 1.55 步：校对 `claim_tree.json`（Agent 主路径 · 父号/独立权）

抽取脚本只会用正则猜独立权与父号，**遇「如权利要求1或2所述」「权1至3」等极易错**。你必须在写 `claim_deltas` / 第三节前完成校对：

1. 打开 `claim_tree.json`，对照权要原文（`raw_sections.jsonl` / PDF / 全文）。
2. 逐项核对并改写节点字段：
   - `is_independent`：是否独立权（真/假）
   - `parent`：从属权的**直接**父号（单值）；独立权必须为 `null`
   - 若节点已有 `parent_candidates`（多引用列表）：从中择一写入 `parent`，并在 `review.notes` 说明选型理由
3. 多引用规则（硬性）：
   - 「权 A 或 B」→ 选**依赖链上更合理的直接限定对象**（通常选独立权，或原文主述的那一项）；**不要**留多个 parent
   - 「权 A 至 C」→ 一般挂到区间内被进一步限定的那一项，拿不准时挂**最小编号且已存在的独立权/父权**
4. 回写同一文件，并增加：

```json
{
  "roots": [1],
  "nodes": [
    {
      "number": 1,
      "is_independent": true,
      "parent": null,
      "text_preview": "…"
    },
    {
      "number": 5,
      "is_independent": false,
      "parent": 1,
      "parent_candidates": [1, 2],
      "text_preview": "如权利要求1或2所述的…"
    }
  ],
  "review": {
    "by": "agent",
    "status": "reviewed",
    "notes": "权5「1或2」挂到独立权1；权12 父号由4改为6",
    "corrections": [
      {"claim": 5, "to_parent": 1, "reason": "或引多项，挂独立权1"}
    ]
  }
}
```

5. **再跑校验**（有 issues 必须修到通过；`multi_parent_candidates` 为警告，校对后可保留 candidates）：

```bash
python skills/patent-reader/tools/analyze/validate_claim_tree.py \
  -i outputs/patent_reader/${RUN}/claim_tree.json \
  --write \
  --require-review
```

- `--write`：规范化 roots / 悬空父号后再写回。
- 未写 `review.by=agent|human` 时 `--require-review` 会失败——用于防止跳过校对。

### 第 1.6 步：`claim_deltas.json`（Agent 主路径 · 本项新增）

在**已校对**的 `claim_tree.json` 上，为每一项权利要求写一句大白话「相对父权/独立权多了什么」（独立权写骨架要点）。**禁止**照抄「如权利要求…所述」「其特征在于」套话。

写入 `outputs/patent_reader/${RUN}/claim_deltas.json`：

```json
{
  "source": "agent",
  "deltas": [
    {"claim": 1, "delta": "基膜+至少一面涂覆层，涂层含陶瓷与纤维素"},
    {"claim": 2, "delta": "限定纤维素分子量 5万～250万"},
    {"claim": 3, "delta": "非衍生化纤维素经碱尿素溶解后涂布"}
  ]
}
```

- 每句建议 12～40 字；从属权只写**增量**，不要重复父权已有内容。
- 也可写在 `note_plan.json` 的 `claim_deltas` 字段（同结构）；或写入 `claim_tree.json` 各 node 的 `delta` 字段。
- 入库时**优先**用本文件；缺省权号才用脚本启发式从 `text_preview` 截句（效果较差）。

### 第 1.62 步：`claim_features.json`（Agent 主路径 · 独权特征行）

按已校对的权号，从 `raw_sections.jsonl` 中 `kind=claim` 的正文或 `synthesis_bundle.json` 的 `claims` 拆出稳定技术特征行，供对照表当左列，也供第四节 / 第六节表。**只取同一文献同一版本**，`pub_number` 保留完整种类码（如 A、B、B2）。`text_preview` 只截取前 200 字，不是完整权项。只有标题、摘要或预览时标「权项原文未核」，不要据此补写权项或断言某限定不存在。

写入 `outputs/patent_reader/${RUN}/claim_features.json`：

```json
{
  "pub_number": "CN219812345U",
  "version": "U",
  "source": "agent",
  "features": [
    {
      "feature_id": "F1",
      "claim_no": 1,
      "text": "壳体与端盖围出冷却腔",
      "plain": "壳体和端盖围成冷却腔",
      "desc_paras": ["0021"],
      "part_ids": [],
      "figures": ["图1"]
    }
  ]
}
```

- `text` 必须是该权号下连续的**原文短语**，禁止意译、合并两条限定或借用其他权项。海外机翻件区分 `text` 译文与 `text_original` 原文，注明实际引用语种。
- `feature_id` 全局唯一，形如 `F1`、`F2`；从属权默认不拆，用户点名才加行。**对照表派工 / 布局派工除外**：默认把从属权也拆进 `claim_features.json`。
- `desc_paras` 用说明书四位段号；对不上就留空，不要编段号。
- 第四节表的「特征 / 大白话 / 说明书依据」与第六节对照表必须用这些 `F` 编号。入库会按本文件重写这两张表；**不要**把 Fk 画进 Canvas。

```bash
python skills/patent-reader/tools/analyze/validate_claim_features.py \
  -i outputs/patent_reader/${RUN}/claim_features.json \
  --workdir outputs/patent_reader/${RUN} \
  --write
```

默认从清单所在目录取证，旁路报告为 `claim_features.json.lint.json`。**退出码 0 / `passed=true` 只表示无硬错误**，还须读 `verification` 与逐行 `checks`：

- `failed`：公开号或版本冲突、错权、短语不符、引用段号不存在等。回到原件核实并修正后重跑；禁止强行改公开号、删段号来让检查通过。
- `unverified`：缺原文或不能确认归属。逐行标出「权项原文未核」或「段号未核」，交接时说明缺什么；不得当作已核。旧清单仍可做结构检查。
- `verified`：只确认对应权项有该短语，且所引段号在本件 `description_paragraphs.json` 中有正文。`desc_paras=not_cited` 表示未引段落；`present` **不等于语义支持**，仍须逐段阅读，确认与特征的具体关系。

原始公布文本未另列修订号时，解读包以完整公开号自带的种类码为文本版本（如 `U`、`B2`），不从路径、时间或其他文献补全。另有修订号时，清单、来源清单、使用的全文与所引段落须同版；`unknown`、`unspecified` 等不是版本。已有 `qualified_id` 须与版本、权号和特征编号一致，不要自行改写已绑定的引用。

`--write` 在无硬错误时把版本和本次 `verification` 写回清单。入库时再取原文复核，笔记记录 `version`、`claim_features_verification`，同目录保存本次清单；自定义修订本按版本分目录。不要手填 `verified`，不要拿历史报告、单行通过或 `plain` 意译当核验结果。地图只消费整份已核的权项原文。

### 第 1.65 步：`tech_effect.json`（Agent 主路径 · 技术功效矩阵）

为专利地图抽出**技术手段 × 技术功效**。对照权利要求与说明书，写 `outputs/patent_reader/${RUN}/tech_effect.json`，并写入笔记 frontmatter 同名字段。

先 `Read` `skills/patent-reader/references/tech_effect_hints.yaml`：能套用词表就套用同一写法，套不上再自拟 **4～16 字**短标签（同一库内同一技术不要换说法）。

```json
{
  "source": "agent",
  "tech_means": ["湿法成膜", "基膜掺无机颗粒"],
  "tech_effects": ["涂层附着力", "耐热"],
  "tech_effect_pairs": [
    "湿法成膜 → 涂层附着力",
    "基膜掺无机颗粒 → 涂层附着力",
    "湿法成膜 → 耐热"
  ]
}
```

- 手段 = 怎么做（工艺 / 结构 / 配方 / 算法），功效 = 达到什么（耐热、降内阻、吞吐量…）。
- 一对一写成 `手段 → 功效`；一篇 **1～6 对**。不要把 IPC 或领域名拿来充数。
- 也可写在 `note_plan.json` 的 `tech_effect` 对象里。入库会把 JSON 合并进 frontmatter，供地图直接读字段。

### 第 2 步：公开检索 → 充实 `public_clues.json`（Agent 主路径）

对 `context_anchor.json` → `web_search_queries` 执行 **WebSearch**（中国专利可用国知局脚本）得到候选。

**海外公开号**：线索包不生成检索词，只在 `search_plan.facts` 给出局别、申请人、名称、CPC、摘要和第一条独立权要（机翻件附原文）。由你推断后，把检索词写进 `search_plan.queries`（每条含 `query` / `group` / `region` / `lang` / `purpose`），`status` 改为 `done`，再执行：

- **本国市场**（`group: market`）：按局别判断专利面向的市场与当地语言（如 JP → 日本 / 日文；EP → 欧洲，以英文为主；WO 没有单一市场，跟随申请人所在国）。检索词用当地语言的技术词；当地网站有国家域名时加 `site:`。
- **申请人所在国**（`group: applicant_home`）：读申请人名称和说明书判断；与本国市场语言不同才补一组，判不准就不补。日韩文献里的片假名、韩文公司名常是外国公司音译，不能单凭文字判国别。
- 检索词取本案技术词（英文或原文），不整句照抄权要；每组 1～2 条，申请人名加引号。
- 不用国知局脚本；「同申请人其他专利」需要时提示用户走检索包海外检索，本步不发请求。
- 每条线索把命中它的检索词的 `group` / `region` / `lang` 写成 `region_group` / `region` / `lang`（`lang` 写中文，如「日文」）；两组以外偶然搜到的其他地区页面写 `region_group: "other"`，筛选时只保留置信度「高」的。
- 外文页面：`summary` 用中文写要点；`anchor_fits` 的 `fit` 可在中文后附一句原文短句。

得到候选后：

1. **先**跑校验+筛选（置信度高→低，**默认最多 3 条**）：

```bash
python skills/patent-reader/tools/analyze/validate_public_clues.py \
  -i outputs/patent_reader/${RUN}/public_clues.json \
  -o outputs/patent_reader/${RUN}/public_clues.lint.json \
  --write-filtered
```

2. **再由你（Agent）自主规划**打开每条 URL 并写回同文件（**主路径，勿依赖入库脚本爬虫**）：
   - 按站点选型：静态页可用 WebFetch / `mcp_web_fetch`；强反爬或 SPA 用浏览器类工具；打不开则标失败，勿编造正文。
   - 每条补全字段（可复现、可入库）：

```json
[
  {
    "title": "……",
    "url": "https://…",
    "confidence": "中",
    "reason": "与权利要求/实施例的对应关系…",
    "page_title": "页面标题（若可得）",
    "summary": "200～800 字可读摘要，只写页面上能核验的内容",
    "status": "agent_fetched",
    "related_claims": [1, 6],
    "related_features": ["涂覆层含陶瓷和纤维素"],
    "anchor_fits": [
      {
        "kind": "feature",
        "key": "涂覆层含陶瓷和纤维素",
        "fit": "页面写在纸基上涂布纤维素溶液（未出现本案数值区间）"
      },
      {
        "kind": "claim",
        "key": "1",
        "fit": "公开制备流程与权1「涂覆隔膜」同主题，但基材表述为纸基"
      },
      {
        "kind": "term",
        "key": "纤维素",
        "fit": "文中举例棉浆溶解后用于隔膜涂层"
      }
    ],
    "fetch_note": "选用的读取方式；失败原因（可选）"
  }
]
```

- `status`：`agent_fetched`（已读）/ `fetch_failed`（打不开）/ `draft`（仅有链接）。
- `related_claims` / `related_features`：弱匹配建议，**标注为推测**，不得写成说明书证据。
- **`anchor_fits`（硬性 · 大模型主路径）**：你（Agent）**读完该线索页面/摘要全文后**，对照本案权要与特征表，为**真正有对应的**锚点各写一句贴合点（`fit`≤40～80字）。
  - `kind`：`feature` | `claim` | `term`；`key` 必须能对上笔记里的特征名 / 权号 / 术语。
  - **只写页面上能核验的对应**；摘要未点名的数值/尺寸特征不要硬编 `fit`（可省略该条，或入库后由脚本归入「另涉」）。
  - 入库旁注**优先使用** `anchor_fits`；缺省时脚本才用启发式从 `summary` 抽句（效果较差）。
  - 特征表若在写笔记时才定稿：第 4 步入库前应用最终特征名**回填/修订** `anchor_fits` 再写 `public_clues.json`。
- **`summary` 写法（硬性）**：写成 3～8 条要点或两三句连贯短文；**禁止**粘贴导航/页脚/面包屑/整页纯文本；化学式写在同一行（如 `Al2O3/勃姆石涂覆`，勿拆成多行单字）。不要用行首 `>`（会在 Obsidian 变成引用竖线）。
- 无可靠结果时写 `[]`，附录 B「未发现…」。
- **禁止**把推测线索写进一至八主结论。

入库脚本只做**结构化落地与 L1–L4 融合**（`clues/`、导航入口、各节折叠旁注、权/特征点对点、附录 B、Canvas）。**贴合句以 Agent `anchor_fits` 为准**；脚本 HTTP 抓取仅为**降级**：仅当某条缺少 `summary` 且显式传入 `--fetch-clues-fallback` 时才尝试。

### 第 3 步：`note_plan.json`

含 `context_anchor_ref`、`public_clues_ref`、`grounding`；可选内嵌 `claim_deltas`（若未单独写 `claim_deltas.json`）、`tech_effect`（若未单独写 `tech_effect.json`）。

### 第 4 步：写解读笔记

遵循 **L0 Callout 模板**（`[!patent-meta]`、`[!grounding]`、`[!warning]-`）。

**说明书段落依据（硬性）**：引用原文段落时写 **`说明书 0002`** 或区间 **`说明书 0002–0004`**（四位编号，用 en-dash `–`）。**禁止**再写裸 `[0002]`（Obsidian 会误染成假链接）。  
入库会生成同目录 `{公开号}_说明书段落.md`（仅含本篇引用到的段；文首含页面预览**使用说明**），并把上述写法改成**单条**可悬停预览 wikilink，例如 `[[…#^p0002|说明书 0002]]`、`[[…#^r0002-0004|说明书 0002–0004]]`。  
正文可写「权2–3」「图1–3」：入库改为 `[[…_权项锚点#^claim-N|权N]]`（旁路笔记）、`[[#图N|图N]]`（附图区标题）。悬停预览需开启「页面预览」并**按住 Ctrl**。

第三节可先留简表或占位；**入库会按 `claim_tree` + `claim_deltas` 重写第三节树形表**。第四节独立权精读仍须你写 callout 与特征表。

若有 `figures/manifest.json`：
- `decision=insert` → 第六节 `![[images/…]]`（入库脚本也会自动补嵌）
- `decision=placeholder` → `[!figure]` 占位，**不要**当正式插图

术语：第五节优先 `[[Research/术语/术语名|术语]]`。入库脚本会合并 `glossary_candidates` **与笔记第五节表/已有 wikilink** 再建 stub、反链与 Canvas（避免 extract 抽不到术语时术语网空白）。

### 第 5 步：lint

```bash
python skills/patent-reader/tools/analyze/lint_patent_note.py \
  --note <笔记.md> \
  --manifest outputs/patent_reader/${RUN}/source_manifest.json \
  --claim-tree outputs/patent_reader/${RUN}/claim_tree.json \
  --claim-features outputs/patent_reader/${RUN}/claim_features.json \
  --plan outputs/patent_reader/${RUN}/note_plan.json \
  --context-anchor outputs/patent_reader/${RUN}/context_anchor.json \
  --figures-manifest outputs/patent_reader/${RUN}/figures/manifest.json \
  --output outputs/patent_reader/${RUN}/lint.json
```

- `section3_missing_mermaid_optional`、`insert_figure_not_referenced:*` 为 **warnings**（不阻断）；issues 须修到 passed。
- 有 ≥2 条独立权时第三节应补 mermaid。

### 第 6 步：写入 Obsidian

```bash
python skills/patent-reader/tools/vault/write_patent_obsidian_note.py \
  --content-file <笔记.md> \
  --manifest outputs/patent_reader/${RUN}/source_manifest.json \
  --context-anchor outputs/patent_reader/${RUN}/context_anchor.json \
  --bundle outputs/patent_reader/${RUN}/synthesis_bundle.json \
  --public-clues outputs/patent_reader/${RUN}/public_clues.json \
  --workdir outputs/patent_reader/${RUN} \
  --lint-json outputs/patent_reader/${RUN}/lint.json \
  --output outputs/patent_reader/${RUN}/write_status.json
# workdir 内若有 claim_deltas.json，第三节「本项新增」优先采用（也可 --claim-deltas 显式指定）
# workdir 内若有 tech_effect.json，技术功效字段写入 frontmatter（也可 --tech-effect 显式指定）
# 可选：--include-review（入库时把 review 图当 insert）
# 可选：--strict-figures（要求笔记已嵌入，禁止只靠自动补嵌）
# 官方 PDF 默认拷到笔记目录 source/；不需要时加 --no-copy-source-pdf
```

自动：`bootstrap_vault`（CSS / Bases / 关系图）、frontmatter 标签、`*.canvas` 图谱（叙事/著录/权项/术语/相关专利/**公开线索卡**）、第三节树形表（**本项新增优先 `claim_deltas`**）、`clues/` 落地（用第 2 步 Agent 已写的 summary/`anchor_fits`）、**说明书段落锚点笔记 + 引用 wikilink 改写**、**官方 PDF → `source/`（默认）**、扫描件整页预览、术语反链。线索脚本抓取默认关闭，仅 `--fetch-clues-fallback`。无 vault 时仍写 `outputs/`。入库可加 `--scan-pages`。

可选单独生成 Canvas：

```bash
python skills/patent-reader/tools/vault/build_patent_canvas.py \
  --note-rel Research/Patents/<领域>/<公开号>/<文件>.md \
  --manifest outputs/patent_reader/${RUN}/source_manifest.json \
  -o Research/Patents/<领域>/<公开号>/<公开号>_图谱.canvas
```

### 第 7 步：交付

1. 笔记路径、Canvas 路径、索引页路径  
2. 一句话结论、证据范围、应用场景要点  
3. 仅当本轮已入库时，再 **`Read`** `skills/patent-reader/prompts/obsidian_plugin_guide.md`，向用户出示插件安装引导。速读和未入库的精读不要引导配库。

### 第 8 步（交付后常问 · 推荐）：库内专利关联

交付第 7 步后，**只要库内已有 ≥2 篇解读笔记，就必须用一句话反问**（勿静默跳过）：

> 库里已有其它专利解读，要不要做一次「专利关联」？会按同申请人 / IPC / 共术语等规则连边，并生成全局 `Research/Patents/_专利关联.canvas`（不构成法律意见）。

| 用户态度 | Agent 行为 |
|----------|------------|
| 明确同意 / 「要关联」 / 「好」 | 执行下方命令；可先 `--dry-run` 预览边再写入 |
| 拒绝 / 「不用」 | **跳过**，结束本轮 |
| 「先看看有哪些边」 | 仅 `--dry-run`，再问是否写入 |
| 库内不足 2 篇 | 可省略反问，或说明「再解读一篇后可做关联」 |

```bash
# 预览
python skills/patent-reader/tools/vault/link_patent_notes.py \
  --focus-pub <本轮公开号> --dry-run \
  -o outputs/patent_reader/${RUN}/patent_links.preview.json

# 写入（双向回写 related_pubs + 相关专利节 + 单篇图谱 + 全局 _专利关联.canvas）
python skills/patent-reader/tools/vault/link_patent_notes.py \
  --focus-pub <本轮公开号> \
  -o outputs/patent_reader/${RUN}/patent_links.json
```

**可选增强（模型边）**：若 dry-run 后仍有「疑似相关但规则分不够」的对，Agent 可阅读两篇笔记后写 `model_links.json`：

```json
[
  {
    "pub_a": "CNxxx",
    "pub_b": "CNyyy",
    "relation": "improvement",
    "score": 0.75,
    "rationale": "独立权均含…；B 增加…"
  }
]
```

再执行：

```bash
python skills/patent-reader/tools/vault/link_patent_notes.py \
  --focus-pub <本轮公开号> \
  --model-scores outputs/patent_reader/${RUN}/model_links.json \
  -o outputs/patent_reader/${RUN}/patent_links.json
```

**约束**：无 vault 时跳过本步；关联仅为辅助导航，须在相关专利节保留免责提示；**禁止**把关联写成侵权/无效结论。

## 与国知局查新的一致性

公开号、摘要须先检索核验；**禁止虚构**链接。
