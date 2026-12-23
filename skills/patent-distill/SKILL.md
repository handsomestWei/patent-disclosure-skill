---
name: patent-distill
description: "专利蒸馏：把多份申请合并成一份文风；按案件从交底与权要的对照抽出权要选择思路。"
user-invocable: false
---

# 专利蒸馏

## 用途

申请文件合并成一份文风。每个案件单独一份策略观察和 `playbook.yaml`。文风只学怎么写。思路只学这一案怎么切保护点。

## 何时用

专利蒸馏、蒸文风、蒸思路、`/专利蒸馏`、`/patent-distill`。用户只要一次性模仿、只需一张简短风格卡时，写出风格要点后即可结束，不强制完整建档和页面。需要复用、跨案对照或学习权要策略时，再走完整档案。

## 输入

工作区内的交底书、申请文件或公开全文。脚本判断文书角色和专利类型。申请文件合并文风；思路按案件拆开。只有公开号、没有文件则停。金奖示例与下载入口见 `examples/README.md`，使用前先把全文下载到本地。

## 步骤

1. **`Read`** `prompts/guardrails.md` → `prompts/intake.md`
2. `tools/classify_distill.py` 读入文件并建档。退出码 3 时只补问 `DISTILL_ASK` 那一项，带上回答重跑：问 `role` 加 `--role 路径=角色`（disclosure / application / publication / publication_a / publication_b；路径照 `DISTILL_ASK` 里问的写法原样填），问 `patent_type` 加 `--patent-type invention|utility_model|design`；提示「请拆开」就分两批各建一个档案；提示缺材料（只有交底）就补申请文件或公开文本，不要靠参数硬答；工具认得出的公开号种类码与 `--patent-type` 不一致时会报 `DISTILL_ERROR`，按提示拆成两个档案
3. 有 `DISTILL_STYLE` 则 **`Read`** `prompts/style_distill.md`，写批次根目录的 `style.md`、`sections/application.md`、`samples.md`
4. 每一行 `DISTILL_CASE` **`Read`** `prompts/strategy_distill.md`，只写该案的 `策略观察.md` 与 `playbook.yaml`
5. `tools/validate_distill.py --dir <批次目录>`，见到 `DISTILL_OK` 再出页面
6. `tools/emit_distill_html.py --dir <批次目录>`，见到 `DISTILL_HTML` 再交付。程序读档案里的 Markdown / YAML，按 `references/contract.yaml` 的 `zh` 节把机读枚举换成中文后写入单文件 HTML。写作包仍读同目录 Markdown / YAML。Agent 不读、不回写 HTML
7. 对话末块按 `prompts/delivery_confirm.md`。文风样本超过 4 份时，只在这段总结里提示参考上限，输入阶段照常全部合并。经根路由「组合路由」进入时不单独收尾，把档案目录交给写作包

```bash
python skills/patent-distill/tools/classify_distill.py 交底.md 申请.md
python skills/patent-distill/tools/validate_distill.py --dir outputs/patent-distill/<档案id>
python skills/patent-distill/tools/emit_distill_html.py --dir outputs/patent-distill/<档案id>
```

枚举以 `references/contract.yaml` 为准。机读前缀：`DISTILL_ROLE:` / `DISTILL_TYPE:` / `DISTILL_TRACKS:` / `DISTILL_ASK:` / `DISTILL_DIR:` / `DISTILL_PROFILE:` / `DISTILL_OK:` / `DISTILL_HTML:` / `DISTILL_ERROR:` / `DISTILL_HTML_ERROR:`。

## 护栏

- 细则 `prompts/guardrails.md`。脚本只用本包 `tools/`。
- 不代下载全文。`playbook.yaml` 不抄样本事实。观察档保持 `draft`。
- Agent 不读、不回写 HTML；写作包只读 Markdown / YAML。

## 产出物

`outputs/patent-distill/{批次}/`：**`专利蒸馏-{档案}-{时间戳}.html`**（主交付，单文件，双击即开；总览 / 文风 / 思路对照表）、`batch.yaml`；有申请文件时根目录是合并文风（`style.md` 等）。`cases/{案件}/` 各有一份思路档案（`策略观察.md`、`playbook.yaml`）。写作包只读 Markdown / YAML。对话末块标题 **交付后请确认**。
