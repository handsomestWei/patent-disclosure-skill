# 政策简报 · 落盘

前置：已按 `research.md` 完成检索与抓取。  
**先 `Read`** `skills/patent-exam-policy/references/topic_prompt_map.md` 与 `references/rule_ledger.yaml`。

## 落盘

路径：`outputs/exam-policy/`（创建目录若不存在）。  
**JSON 是唯一事实源**。先 `Write` `POLICY-YYYYMMDD-HHMM.json`，再跑脚本出 HTML / Markdown。不要手写一套表、再抄一套 JSON。

```
python skills/patent-exam-policy/tools/emit_policy_html.py --json outputs/exam-policy/POLICY-….json --into outputs/exam-policy
python skills/patent-exam-policy/tools/emit_policy_md.py --json outputs/exam-policy/POLICY-….json --into outputs/exam-policy
```

校验不过（`POLICY_ERROR:`）禁止交付 HTML。正式简报不得带 `demo: true` 或虚构局令。

合同字段见 `references/schemas/exam_policy_backlog.schema.yaml`。页面字段以 JSON 为准：漏斗、种子健康、原文摘录、署名/挂网/施行、口径台账均可写入 JSON。

## 文档结构（必须，Markdown 由脚本从 JSON 生成）

须含第 0–7 节（第 4 节申请书式；第 5 节另议含申请程序；第 6 节进化附录默认不执行）。主交付是 **HTML**；对话里摘第 3、4 节要点，完整表以 HTML 为准。

## JSON 要点

- `meta.brief_date`、`window_start` / `window_end`：首跑 24 个月基线；开窗 = 发布日 ∪ 施行日。  
- `sources[].source_url` 必须是抓取时的最终 https 地址；`fetch_status`：`verified` / `listed` / `attach` / `failed`。`verified` 必须带 `excerpt`。  
- `calendar[]`：署名日与挂网日分开；未施行不得 `hard_requirement_for_disclosure: true`。  
- `impacts[].topic` 须能在交底表找到。无本稿则 `draft_fit: 无本稿`。  
- `application_impacts` 可空数组，但简报第 4 节不能省略（脚本会写「本窗无单独的申请书式影响」）。  
- `candidates`：B 源不得作为唯一依赖；`touch_files` 必须在交底包白名单。默认 `recommendation: 搁置`。  
- `ledger`：从 `rule_ledger.yaml` 带入本趟核验日。  
- `seed_health` / `funnel`：从 `FETCH-*.json` 抄前两级，后两级按实际入选填写。  
- 实用新型明显创造性、局部外观 / GUI / 相似外观、实施细则：时间窗内有官方更新必须有对应行；没有则在 `coverage` 写「已检索、窗内无新稿」。

## 质量自检（写完前勾选）

- [ ] 已对照上次 POLICY JSON（或注明无历史）  
- [ ] 每条观点均有完整 `https://` URL，且无 `demo`  
- [ ] 无「据悉/网传」而无 URL 的行  
- [ ] 已扫实用新型明显创造性、局部外观 / GUI / 相似外观、实施细则  
- [ ] 施行日历已填（含未施行或「本窗无」）  
- [ ] 交底主题能在交底表中找到（或标仅背景）  
- [ ] 申请书式已填或明确「本窗无单独影响」  
- [ ] B 源 / 司法 / 预审 / 申请程序项未当成改技能唯一依据  
- [ ] `emit_policy_html.py` 退出码 0  
- [ ] 未改任何技能正文（含申请包）  
- [ ] 回复用户时用简短说明 + 指出 **HTML** 路径
