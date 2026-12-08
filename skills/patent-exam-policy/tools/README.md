# 政策简报工具

| 脚本 | 作用 |
|------|------|
| `fetch_sources.py` | 读 `references/sources.yaml`，抓国知局栏目列表与文本锚点，写出 `outputs/exam-policy/snapshots/FETCH-*.json` |
| `emit_policy_html.py` | `POLICY-*.json` → 单文件 HTML（主交付）。`--check` 只校验 |
| `emit_policy_md.py` | `POLICY-*.json` → Markdown（沉淀到 `docs/` 用） |

JSON 是唯一事实源。`policy_contract.py` 把提示词里的硬规则变成出页门禁：B 源单独支撑 E*、未施行却标硬性要求、`touch_files` 越出白名单、演示条目，都会 `POLICY_ERROR:`。
