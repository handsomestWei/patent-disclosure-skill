# 保护型 1+N · 确认后分件写交底

用户已口头确认节点（如「按 C1、P1、P2 写」）。本包不写交底正文：改底稿 → 重出页面 → 出简报 → 逐件**派工交底包**。

## 1. 把确认写进底稿

只处理用户确认里的节点 id，改 `family.yaml` 的 `batch`，使本轮满足：核心 ≤ 2、外围 ≤ 3，且

- 本轮节点 `material_ok` 不为 false  
- 本轮外围 `matrix_density` 是 `sparse`（不是 `dense`，也不该是 `unchecked`）  
- 外围带 `n_class`：`improve` | `alternative` | `scenario` | `chain`  
- 改成 `next` / `reserve` 的节点补上 `trigger`

用户没点到的原「本轮」节点一律降到 `next` 并写触发条件；用户点名改类型的，改 `patent_type`。改完校验：

```bash
python skills/patent-layout/tools/check_layout.py --family outputs/{案件}/fence/family.yaml --around outputs/{案件}/fence/design_around.yaml --matrix outputs/{案件}/fence/matrix.yaml
python skills/patent-layout/tools/emit_fence_html.py --dir outputs/{案件}/fence
```

页面必须反映确认后的批次（顶栏「本轮」件数与本轮节点列表即为确认后的方案）。

## 2. 出分件简报

```bash
python skills/patent-layout/tools/emit_briefs.py --dir outputs/{案件}/fence
```

见 `BRIEFS_JSON:` 与 `BRIEFS_OK:n`。每个本轮节点一份 `outputs/{案件}/fence/briefs/{节点id}.md`，索引在 `briefs/INDEX.md`。节点已不再列为本轮的，旧简报会被脚本清掉。

## 3. 逐件派工交底包

对本轮节点**依次**写，不要并行糊成一份，**禁止**再走「3–5 点融合成一篇」。每件开始前 **`Read` `skills/patent-disclosure/SKILL.md`**，完全按该包流程执行；交底包自己跑它自己的 `tools/`。

交给交底包的只有路径和一句任务说明（见 `references/handoff.md`）：

| 节点 | 交给交底包 | 交底包怎么做 |
|------|-----------|--------------|
| 核心（非既有） | 简报路径 + 核心件路径 + 项目材料目录 | 以核心件为基准迭代：`iteration_context.md` → `correction_handler.md`（或 `merger.md`），**另存新时间戳**；第五章只留简报里的独权必要特征，拿掉的内容按去向处理 |
| 外围 | 简报路径 + 核心件路径 + 项目材料目录 | 按 `n_class` 新写一篇：读该节点类型的 `disclosure_builder.md` + `template_reference.md` |

- **不把 HTML 交给交底包**，也不让它去读 `family.yaml`。它读简报和核心件。
- 交底包**不要**重跑整案挖点。分件查新只针对本件必要特征，写入**该篇** 1.1，不抄核心件的对比清单。
- 材料门禁失败（缺图、缺 schema、材料没有的结构）：该件停下标未决，**继续下一件**，最后在对话里列出。不要编。
- 文件名：`{案件}_{节点id}_{YYYYMMDDHHmmss}.md`（及同名 docx），仍在 `outputs/{案件}/` 下。
- **不要**对布局各件自动进入申请文件或案卷。

## 4. 记回进度

每件写完：

1. 把新时间戳 md 路径写进 `family.yaml` 该节点的 `disclosure_md`
2. 重跑 `check_layout.py --family …` 与 `emit_fence_html.py --dir …`，页面上该节点显示交底稿路径
3. 再派下一件

## 5. 收口

全部本轮节点处理完后，重出一次页面与简报索引（`emit_briefs.py` 会把交底稿路径带进 `INDEX.md`），在对话里列出：节点 id、类别、类型、md 路径、核心从核心件拿掉了什么、哪件因公开方案已较多或材料不够没写。末块 **`Read` `delivery_confirm.md`**。

用户要改方案 → 回 `plan.md` 改底稿再重出页面；**不要无确认再开一批**。
