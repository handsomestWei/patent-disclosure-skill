# 查新故障排查（按需读取）

仅在公布站探测失败、检索失败、结果页异常，或需要判断 stderr 是否算失败时读取。正常命中后不要读本文件。

## 探测与安装

- `--probe` 的 stdout JSON：`playwright=false` 时**本会话最多一次** `pip install playwright`（或 `pip install -r requirements.txt`），再 `--probe`。
- `ok=true`（已有 Chrome / Edge / 自带 Chromium）→ **直接检索**。
- `ok=false` 且已有 Playwright 包、本机无 Chrome/Edge 时，才允许**一次** `python -m playwright install chromium`，然后再检索。
- 探测或启动仍失败 → 进入 `prior_art_search.md` 的 **B**（WebSearch）。

## 结果判读

- **stderr ≠ 失败**：退出码 **0** 且 stdout 有 `EPUB_HITS_JSON:` 即为成功。PowerShell 把 stderr 显示为 `NativeCommandError` 或中文乱码时，仍以该行 JSON 为准。脚本已 UTF-8 输出。
- 成功时 **stdout 仅一行** `EPUB_HITS_JSON:` + JSON 数组。`EPUB_PROGRESS:` / `EPUB_MERGE:` / `EPUB_NOTE:` / `EPUB_HINT:` / `EPUB_CLASS_HINT:` / `BROWSER:` / `CNIPA_EPUB_ERROR:` 等在 stderr。

## 第二轮失败与 0 条

| stage | 含义 | 后续 |
|-------|------|------|
| `goto` | 页面打不开 | 高级查询：`hint=keep_round1`，保留第一轮，按保底回补 |
| `gate` | 页到了但检索框不出现 | 同上 |
| `submit` | 已提交但结果页不来 | 同上 |
| （退出码 0 且 `EPUB_HITS_JSON: []`） | 真的 0 条 | 减少分类号或换更短核心词后重试，再按保底处理 |

| 场景 | 正例 | 反例 |
|------|------|------|
| 第二轮超时 | 导航失败，保留第一轮 | 写成「检索不到」 |
| 检索渠道 | 公布公告站 | 需登录的专利检索及分析系统 |

## 三种失败，分开处理

1. **导航失败**（退出码非 0，stderr 有 `CNIPA_EPUB_ERROR:` `stage=goto|gate|submit`）：看 `hint=`。`skip_epub`（通常是第一轮首页打不开）→ 才进入 **B**。`keep_round1`（通常是第二轮高级查询）→ **保留第一轮 JSON**，按 3b.4 回补。
2. **真 0 条**（退出码 0，`EPUB_HITS_JSON: []`）：换词 / 减分类号 / 回补。
3. **无 Playwright 且安装失败**：进入 **B**。探测或启动仍失败 → **B**。

**降级条件**（满足才进入 **B**）：第一轮 `hint=skip_epub`、无 Playwright 且安装失败、第一轮 stdout **无** `EPUB_HITS_JSON:`、第一轮 **`EPUB_HITS_JSON` 为空数组**且无法按分类号回补、或条目经人工核对明显与主题无关。第二轮超时/导航失败单独不触发 §B。退出码为 0 且 JSON 非空时，stderr / 乱码 / NativeCommandError 仍算成功。等待上限见 `tools/crawl/cnipa_epub_wait.yaml`。
