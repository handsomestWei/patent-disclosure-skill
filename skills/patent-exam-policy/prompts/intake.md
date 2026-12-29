# 政策简报 · 录入（Intake）

执行前须先 **`Read`** `skills/patent-exam-policy/prompts/guardrails.md`。

## 何时进入

用户显式提到例如：政策简报、政策雷达、审查政策更新、交底口径是否过时、`/政策简报`、`/patent-brief`、`/patent-exam-policy`。  
「技能进化」「自进化」「`/patent-evolve`」「`/技能进化`」也进入本流程，但仍**先出简报**；改技能只当旁路，须再点名。

**禁止**因「写交底 / 读专利」自动进入本流程。

## 先分流

- **旧简报复核**：直接按 `tools/README.md` 对原 POLICY 做 `--offline --check`，保留绑定路径与摘要，不自动换批。
- **仅核一条政策**（如「第 84 号令原文怎么写、何时施行」）：先从 `outputs/exam-policy/snapshots/FETCH-*.json` 或用户指定的本地 FETCH 定位目标 `document`，读上下文；标题、列表或 `references/sources.yaml` 只作线索。用 `python skills/patent-exam-policy/tools/check_fetch.py --url 最终地址 --excerpt 连续原句`，有指定文件加 `--snapshot 路径`。要核挂网/署名/施行日必须分别传 `--published-on` / `--signed-on` / `--effective-on`，不得用一种日期替代另一种。
  - `answer`：人工确认引文确实回答问题。仅答所核事实，附原句、最终 URL、层级、已核日期、抓取时间与快照/种子编号。未施行只提示准备；施行日已到也不等于现行有效。
  - 涉及「现在还有效吗 / 是否必须 / 最新口径」必须加 `--current`。`supplement`、未定位或语义覆盖不足时，说明缺口；允许联网才按 `research.md` 定向补查原文、后续修订/废止及过渡规定。否则标未核或仅供历史参考，不推断现行效力。
  - **到此结束**，不跑全窗口、不写 POLICY、无简报确认尾块，不提采纳或修改技能。
- **完整简报或技能进化**：继续下文。预检和单条命令参数见 `tools/README.md`。

## 简报可选确认（信息不足时问 1–2 个）

```
1) 关注范围：审查工具 / 申请客体 / 程序通识 / 实用新型 / 外观 / 全部（默认）？
2) 时间窗：近 24 个月基线（默认） / 近 12 个月 / 近 6 个月 / 自定义起止？
```

可跳过；跳过则默认：**全部范围 + 近 24 个月基线**，以中国国知局为主。  
默认「全部」必须覆盖实用新型明显创造性、局部外观 / GUI / 相似外观、实施细则，并做施行日历（已公布未施行单独成表）。  
若工作区已有交底定稿（`outputs/` 下带时间戳的 `.md`），简报第 3 节须尝试对照本稿，不必再问。  
若工作区已有申请产出（`outputs/patent-application/`），第 4 节须尝试对照，不必再问。

## 输出约定

- 目录：`outputs/exam-policy/`（已被 gitignore）  
- 主交付：`POLICY-YYYYMMDD-HHMM.html`（单文件，双击即开）  
- 底稿：`POLICY-YYYYMMDD-HHMM.json`（唯一事实源）  
- 沉淀用：`POLICY-YYYYMMDD-HHMM.md`  
- 默认**不**写 `.status.md`、**不**改 prompts  
- 技能进化旁路仅在用户点名后走 `apply_after_confirm.md`

## 下一步

1. **`python skills/patent-exam-policy/tools/check_fetch.py`** → 按请求传时间窗与截止日期，定位可复用快照及缺口
2. **`Read`** `skills/patent-exam-policy/prompts/research.md` → A/B 分层种子、增量、施行日历、按需补抓
3. **`Read`** `skills/patent-exam-policy/prompts/emit_backlog.md` → 写 JSON，出 HTML / Markdown  
4. 展示 **`## 交付后请确认`**（见 guardrails）；**不要**把「全部采纳」当成默认下一步
