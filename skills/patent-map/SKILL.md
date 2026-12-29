---
name: patent-map
description: "专利地图：基于通俗解读已入库的 Obsidian 案例，点名后打开六种图。地形按 bge-small-zh 向量摊开，另有权要特征视角。"
user-invocable: false
---

# 专利地图

## 用途

把已经解读入库的案例摊成六种图（语义地形、申请人、引证、功效矩阵、仪表盘、权要特征），给代理师找相近案子、看申请人重叠和文内引证。本包只读 vault、起本地页。空白点只表示「库里没读到」。权要特征视角只聚类已关联 `claim_features.json` 的文献，缺失者单列。

## 何时用

须用户点名（专利地图 / 案例地图 / `/专利地图` / `/patent-map`）。解读继续只入库。

## 输入

仅当用户明确要比较两份已有检索快照时，按 `README.md` 的「手动比较两份检索快照」运行 `python skills/patent-map/tools/compare_snapshots.py 旧.json 新.json`，不需要 vault，也不启动下方服务。先报告条件、版本与覆盖缺口，再列命中及同族成员差异；不自动发起检索。

已有解读入库的 vault（与解读同一份：`PATENT_READER_OBSIDIAN_VAULT` 或 `~/.patent-disclosure-skill/obsidian_vault.txt`）。取数优先扫 `Research/Patents/**/*_解读_*.md`。若本机 `obsidian` CLI 可用且库已打开，用 `obsidian vaults` / `base:query` 核对，不替代磁盘扫描。

## 步骤

1. 只启动本地地图时，读 `prompts/intake.md` 并确认库路径即可
2. 涉及数据口径、缺失项或重建索引时，再读 `prompts/guardrails.md`
3. 启动：

```bash
python skills/patent-map/tools/serve_map.py
```

stdout 机读前缀：`MAP_URL:` / `MAP_PORT:` / `MAP_VAULT:` / `MAP_SOURCE:` / `MAP_CACHE:` / `MAP_MODEL:`。端口由系统随机分配（`127.0.0.1:0`）。对话里把 URL 发给用户。

地形图按解读短文向量摊开。加载名 `BAAI/bge-small-zh-v1.5`，磁盘只装 **Qdrant ONNX**（见 `prompts/guardrails.md` 取数）。数据与模型默认目录：`{Documents}/patent-disclosure-skill/patent-map/`（与 oa 同级）。未装 `fastembed` 时图仍能开，地形退回 IPC 簇。

可选：

```bash
pip install -r skills/patent-map/tools/requirements.txt
python skills/patent-map/tools/ensure_model.py
```

单独拷走本包时：`python tools/serve_map.py`。

## 护栏

- 细则 `prompts/guardrails.md`。地图脚本只用本包 `tools/`；解读笔记直接读 vault 文件。

## 产出物

本机页面 URL（`MAP_URL`）。索引与模型在 `{Documents}/patent-disclosure-skill/patent-map/`。本包**不设**「交付后请确认」。
