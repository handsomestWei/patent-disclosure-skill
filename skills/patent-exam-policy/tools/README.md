# 政策简报工具

| 脚本 | 作用 |
|------|------|
| `fetch_sources.py` | 读 `references/sources.yaml`，抓国知局栏目列表与文本锚点，写出 `outputs/exam-policy/snapshots/FETCH-*.json` |
| `emit_policy_html.py` | `POLICY-*.json` → 单文件 HTML（主交付）。`--check` 只校验 |
| `emit_policy_md.py` | `POLICY-*.json` → Markdown（沉淀到 `docs/` 用） |

POLICY JSON 是简报底稿；核验依据是单独保存的本地 FETCH 文件。HTML（含 `--check`、无脚本表格和另存 JSON）与 Markdown 共用门禁。脚本只出简报，不会应用 E*。

### 离线复核示例

在仓库根目录执行，文件名换成实际值。`--snapshot` 相对当前工作目录；也可在 POLICY 的 `meta` 中写 `"snapshot": "snapshots/FETCH-20261208-1653.json"`（相对 POLICY 文件），这样三条命令都可省略 `--snapshot`。不自动猜测最新快照。

```powershell
$brief = "outputs/exam-policy/POLICY-20261208-1653.json"
$fetch = "outputs/exam-policy/snapshots/FETCH-20261208-1653.json"
python skills/patent-exam-policy/tools/emit_policy_html.py --json $brief --snapshot $fetch --offline --check
python skills/patent-exam-policy/tools/emit_policy_html.py --json $brief --snapshot $fetch --offline
python skills/patent-exam-policy/tools/emit_policy_md.py --json $brief --snapshot $fetch
```

- `verified` 要求 `source_url` 精确命中唯一成功的 `seeds[]` 正文（`kind: document`、`status: ok`、HTTP 200、官方 `.gov.cn` 的 `final_url`、层级一致）。栏目 `items[]`、跳转前 URL、种子标题和备注均不能作证。
- 新 FETCH 在文档行内保留 `body_text`（网页去标签文本，非附件），可按导出的 `snapshot_seed` 查同一行；旧 FETCH 仅可在其 `excerpt` 内核验。引文须为连续原句，只忽略空白。挂网日只比 `published_on`；施行、署名须能在该正文定位到相应日期表述。至少有可核的挂网日或施行日。`fetched_at` 缺省取快照时间，已填则须匹配快照日期或完整时间。
- 旧底稿没有快照引用时，声明的 `verified` 降为 `unverified` 并告警；未知状态也按未核处理。`listed` / `attach` / `failed` 不自动升级。显式文件缺失、内容不符、证据错配均报 `POLICY_ERROR`、退出 2，不导出；应先补抓原文或主动降级。`--check` 不写文件；HTML 会另存同名 JSON，保留旧底稿可用 `--into` 指定另一目录。
- 另存的 JSON 会重算快照相对路径并记录 `meta.snapshot_sha256`；复跑会检查文件内容是否变更。确需换快照时，重新核对底稿后移除旧摘要再指定新文件。摘要只用于发现本地变更，不证明来源真实性、法律效力或观点正确性。
- 缺少可用的已核 A 级信源时，E* 仅搁置；未施行或未核规则不得列为当前硬性要求。演示条目、越界的 `touch_files` 仍阻断导出。
