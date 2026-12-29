# 审查答复工具

案例笔记（Obsidian）+ 可选向量检索。**向量不是必须的**。

## 对话配置（推荐）

Agent 按 `skills/patent-oa/prompts/configure_embedding.md` 问答；写文件命令示例：

```bash
python skills/patent-oa/tools/config.py recommend
python skills/patent-oa/tools/config.py skip-vector
# 或：预设 + Key（Key → 文档目录 embedding.secrets.yaml）
python skills/patent-oa/tools/config.py set --preset zhipu --api-key "sk-..."
# 或：自定义
python skills/patent-oa/tools/config.py set --provider openai_compatible \
  --model embedding-3 --dimensions 1024 \
  --base-url https://open.bigmodel.cn/api/paas/v4 \
  --api-key "sk-..."
# set 默认自检；也可单独：
python skills/patent-oa/tools/config.py selftest
python skills/patent-oa/tools/config.py status
python skills/patent-oa/tools/rebuild_vectors.py --confirm
```

- 配置：`{Documents}/patent-disclosure-skill/oa/embedding.config.yaml`  
- 密钥：同目录 `embedding.secrets.yaml`（勿提交）  
- 自检失败仍可用标签检索。

## Provider

| provider | 典型 preset |
|----------|-------------|
| `openai_compatible` | `zhipu` / `dashscope` / `openai` |
| `minimax` | `minimax` |
| `local` | `local` |

## 入库 / 检索（优先 PDF）

```bash
python skills/patent-oa/tools/search_cases.py --pdf notice.pdf --defect inventiveness --top-k 5
python skills/patent-oa/tools/ingest_case.py -i path/to/case.md
python skills/patent-oa/tools/refresh_vault.py   # 索引 + Bases + 关联 Canvas
python skills/patent-oa/tools/refresh_vault.py --inventory  # 只读：历史案数量（答复末尾引导用）
python skills/patent-oa/tools/emit_opinion_docx.py -i outputs/oa/案/会话/意见陈述_时间戳.md
python skills/patent-oa/tools/emit_chart.py --json outputs/oa/案/会话/_payload.json --into outputs/oa/案/会话
```

意见陈述 Word：**仅用户确认采纳某份草稿后**，按 `assets/opinion_statement.md` 写递交 md，再跑本包 `emit_opinion_docx.py`（`md_to_docx.py` 是本包副本）。不做官方电子表单、不排版权要替换页。普通括号包 LaTeX 时 stderr 打印 `LATEX_DELIM:`，**不阻断**出 Word（陈述书可能引用权要原文括号）。

对照表 HTML：`emit_chart.py` / `chart_refs.py` / `highlights.py` / `write_intake.py` 与 `html/` 模板是 `skills/patent-chart/tools/` 的副本。仓库内更新对照包后，运行 `python skills/patent-oa/tests/test_chart_tools_sync.py --sync` 同步；不带参数运行测试会逐字节比对。独立安装无需对照包。

## 本案引用核对

`response_refs.json` 是内部交接清单，一条引用写一个对象；`notice_line`、`response_line` 为 UTF-8 原文从 1 起算的行号（计空行）。摘录必须在该行内唯一、连续且逐字相同，通知书摘录包含条目编号；可同时给 `claim_no`、`feature_id`、`text` 供核对。

```json
{"case_id":"belt","version":"v1","references":[
  {"qualified_id":"belt:claims:v1:C2:F1","purpose":"argument",
   "notice_item":"第1条","notice_line":2,"notice_quote":"第1条：权利要求2缺乏创造性",
   "response_line":3,"response_quote":"权利要求2还限定密封圈"}
]}
```

在本包下运行（文件路径按实际替换）：

```bash
python tools/check_response_refs.py --case-id belt --version v1 --evidence claim_evidence.json --claims 权利要求书.md --refs response_refs.json --notice 通知书.extracted.txt --response 意见陈述草稿.md --chart chart.json --out response_check.json
```

- 有 OA 表时核 `item × qualified_id` 及对应列，无表省略 `--chart`。`--claims` 是索引指向的原始文件，按字节核 SHA-256，权项用 `1.`、`1、` 或 `1．` 起行。要求明确同案同版、`checks_passed=true`、特征短语在对应权项中。缺索引时不伪造清单，沿用原人工流程。
- `purpose=amendment` 还须加 `--as-filed 首次提交权利要求.md`，只接受 `stage=as_filed` 且文件字节与 `--claims` 相符。`pre_filing` 只能作争辩线索。程序不认证首次提交身份，不核对说明书、组合支持或语义；需要人工核对原始申请。`compare_claims.py --base 首次提交权利要求.md --current 当前.md --proposed 拟修改.md --json` 另查修改差异。
- 成功返回 0，按清单输出文件摘要、索引指针、行列及摘录，仍为 `verification=未核`、`amendment_basis_verified=false`。只检查显式列出的引用，不保证无遗漏。失败返回 2，不能据此引用；`--out` 仅新建，省略时输出 JSON 到标准输出。内部清单和报告均不得写入递交正文或历史案例库。

Obsidian 结构：`oa/cases/history/` · `oa/pending/` · `oa/drafts/` + `_OA索引` / `_OA看板.base` / `_OA关联.canvas`。

见 `skills/patent-oa/prompts/`、[docs/vault.md](../docs/vault.md) 与 [SKILL.md](../SKILL.md)。
