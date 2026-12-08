# 交接（路径不是摘要）

本包只调度。跨解读 / 交底包时，对话与底稿里只传**路径、节点 id 和一句任务说明**。

## 派工解读（`patent` 起点：已公开或已授权的核心专利）

- 先 **`Read` `skills/patent-reader/SKILL.md`**，再按其「布局派工」跑**该包** `tools/`。禁止未读对方 SKILL 就直接调其 `tools/`。
- 本包只要 `claim_features.json`（独权 + 从权，逐条特征）和通俗笔记的路径。不为布局做图谱扩展或入库、不裁附图。
- 已有同号 `claim_features.json` 且用户未要求重读 → 跳过解读。
- Obsidian 未就绪则降级到 `outputs/patent_reader/`，继续做；布局派工不要问库路径。
- 中国件全文用解读包 `fetch_patent_pdf.py`；用户已给 PDF / 本地全文则跳过下载。失败则请用户给 PDF 或权要文本。
- 拿不到权要就停；不凭标题猜权要，不让解读包「补全常见结构」。

## 派工交底（确认后分件）

每个本轮节点一份简报：`outputs/{案件}/fence/briefs/{节点id}.md`，只由 `tools/emit_briefs.py` 生成，不要手写或手改。

必传：

- `case_id`
- 节点 id、角色（核心 / 外围）、`patent_type`
- **简报路径**
- **核心件路径**（`family.yaml` 的 `source_disclosure`）
- 项目材料目录（用户给过的）
- 一句任务说明：核心是「以核心件为基准迭代、另存新时间戳」；外围是「按类别新写一篇」

禁止传：

- HTML 路径当输入。页面约 100KB，样式脚本占大半，只给人看
- 让交底包去读 `family.yaml`（两包会绑在一起）
- 把简报里的必要特征「概括成要点」代替简报路径
- 「请补全合理结构 / 常见连接方式」等诱导编造
- 聊天长摘要当技术事实

进入交底包之后：该包 **`Read` 自己的 `SKILL.md`**，以磁盘上的简报、核心件 md 和材料为准。协调者回到布局时 **`Read` 新产物路径**，不要凭记忆核对。

## 交底执行期间

协调者不另写交底正文。每件交付后：

1. 把新时间戳 md 路径写进 `family.yaml` 该节点的 `disclosure_md`
2. 重跑 `check_layout.py --family …` 与 `emit_fence_html.py --dir …`，页面上该节点显示交底稿路径
3. 再派下一件

材料门禁失败（缺图、缺 schema、材料没有的结构）：该节点标未决，继续下一件，最后在对话里列出。

## 回到布局

用户要改方案 → 改 `family.yaml`（`batch` 等字段）→ `check_layout.py` → `emit_fence_html.py` → 需要时 `emit_briefs.py`。不要无确认再开一批。
