---
name: patent-reader
description: "专利通俗解读：中国或海外（美欧日韩等）公开号 / PDF 成通俗笔记、图谱与 Obsidian 入库。"
user-invocable: false
---

# 专利通俗解读

## 用途

把公开号 / PDF / 全文读成通俗笔记、图谱，并可写入 Obsidian。独权拆成稳定特征行（`claim_features.json`），说明书段落可机读（`description_paragraphs.json`），给对照表当输入。海外公开号（US / EP / WO / JP / KR 等）一次请求取结构化全文，机翻文献同时保留原文。

## 何时用

用户说读专利、给出公开号或 PDF 且目标是「读懂」，或 `/patent-read`、`/读专利`。用户给的公开号本身是海外号，即按海外件读，不另需口令；只读这一件，不顺带做海外检索。对照表派工缺 `claim_features.json` 或 `description_paragraphs.json` 时由对照表点名进入。对照表只要这两份文件，不写笔记、不入库。布局包派工缺 `claim_features.json` 时由布局点名进入：要特征行和通俗笔记，不入库、不做图谱。

按目的分三层，能停就停：
- **速读**：用户只要看懂权一、这篇保护什么。先取证并回答保护范围、技术问题、必要关系和原文位置。不配 Obsidian，不入库，不做图谱。
- **精读**：权要树、特征、说明书支持与附图。
- **入库**：用户要沉淀到库，或明确要图谱 / 地图字段时，再探测 Obsidian 并入库。

## 输入

公开号（中国或海外）、专利 PDF、或粘贴的权利要求/说明书。对照表派工时默认把从属权也拆进 `claim_features.json`，并保留 `description_paragraphs.json`。布局派工同样拆从权，并写出通俗笔记。

## 步骤

1. **`Read`** `prompts/patent_plain_reader.md`。速读先取证作答。对照表派工按「对照表派工」段完成特征核验，不写笔记。布局派工完成特征核验与通俗笔记，不入库、不做图谱
2. 精读或入库、且为实用新型或外观：**`Read`** `prompts/type_hooks.md` + `prompts/fill_*`
3. 仅入库时再读 `obsidian_ofm_companion.md`；精读和入库做 `patent_reader_self_check.md`

工具在本包 **`tools/`**（`extract/` · `analyze/` · `vault/` · `google_patents/`）。中国件 PDF：`tools/extract/fetch_patent_pdf.py`；海外件全文：`tools/extract/fetch_gp_fulltext.py`；有专利 MCP 时全文先经它取，落成文本后走 `tools/extract/extract_patent_text.py`（见 `prompts/patent_plain_reader.md` 第 1 步）；入库：`tools/vault/write_patent_obsidian_note.py`。特征行校验：`tools/analyze/validate_claim_features.py`。`tools/google_patents/` 与检索包同名目录内容一致，改动须同步两处。

## 护栏

- 笔记、PDF 与特征行只用本包 `tools/`。
- 写出特征行后按第 1.62 步校验同一公开号（含种类码）的对应权项原文及引用段号。缺原文标「未核」，不得用标题、摘要或权要树预览补写权项；段号存在不等于支持该特征。
- Google Patents 请求不重试：限流（退出码 4 / 「限流」报错）即停止本轮取证，请用户稍后再试或提供 PDF。

## 产出物

工作区 **`outputs/patent_reader/`**：速读可只在对话作答并保留取证文件；精读出通俗笔记和特征行；入库再写图谱与 Obsidian。海外件另有 `source/{公开号}.gp_detail.json` 与 `fetch_gp_status.json`。有库且用户要入库时才写入 Obsidian。
