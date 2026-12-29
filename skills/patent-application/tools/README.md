# 申请文件工具

`material_gate.py` 对发明和实用新型读取同版 `查新与区别定位_<时间戳>.md` 的 `prior-art` JSON（自定义无时间戳时用交底主名），以及同主名 `.formula-check.json`。缺失、错版或未核不阻塞四件套，但须按 [材料门禁](../prompts/material_gate.md) 降级，不能拿别版结果替代。

| 脚本 | 前缀 | 退出码 |
|------|------|--------|
| `material_gate.py` | `APPLICATION_GATE:`、`APPLICATION_EVIDENCE:` | 0 材料齐全，不代表证据充分；2 缺材料；1 用法错误 |
| `audit_claims.py` | `APPLICATION_CLAIMS:` | 0 无 ERROR；1 有 ERROR |
| `check_claim_support.py` | `CLAIM_SOURCE:`、`APPLICATION_CLAIM_SUPPORT:` | 逐项核对来源与版本；0 无 ERROR，1 有 ERROR；`--json` 提供明细 |
| `claim_trace.py` | `CLAIM_TRACE:` | 跨包交接时从本轮计划生成内部证据索引；`--check` 只读重核。0 表示登记项机械检查通过，1 不得沿用 |
| `plan_figures.py` | `APPLICATION_FIG_PLAN:` | 0 无 ERROR；1 有 ERROR |
| `check_numeral_register.py` | `APPLICATION_NUMERALS:` | 0 无 ERROR；1 有 ERROR |
| `render_invention_figures.py` | `APPLICATION_FIG:` | 0 已出 SVG；PNG 失败不单独当致命（看 png_fail） |
| `check_support.py` | `APPLICATION_SUPPORT:` | 0 无 ERROR；1 有 ERROR |
| `compose_application_figure.py` | `APPLICATION_FIG:` | 0 已出 SVG（PNG 看 png=）；**仅实用新型 / 发明点名图**；外观禁用 |
| `iteration_dialog_log.py` | `LOG_FILE=` | 0 已追加 |
| `distill_ref.py` | `DISTILL_REF:` / `DISTILL_REF_STYLE:` / `DISTILL_REF_CASE:` / `DISTILL_REF_APPLY:` / `DISTILL_REF_BLOCK:` / `DISTILL_REF_SKIP:` / `DISTILL_REF_SUMMARY:` | 0 筛选完成（找不到或不适用只记 skip，不挡写作）；用法错误为 2 |
| `check_design_views.py` | `VIEW_CHECK:` | 0 已写清单（不合格不挡交付） |
| `emit_application_docx.py` | `DOCX:` / `APPLICATION_DOCX:` / `LATEX_DELIM:`，另看下行页面结果 | 0 Word 全部写出；权要结构或溯源失败、公式分隔符有误时跳过对应文件，总退出码 1 |
| `emit_application_review_html.py` | `APPLICATION_REVIEW_HTML:` / `APPLICATION_REVIEW_HTML_ERROR:` | 单独生成申请稿核对页，按前缀区分路径与失败原因 |
| `emit_divisional_html.py` | `DIVISIONAL_HTML:` / `DIVISIONAL_HTML_ERROR:` | 0 已出单文件页；2 无核对稿、解析失败或 JS 语法检查不过 |

```bash
python skills/patent-application/tools/material_gate.py --case-dir outputs/{案件}
python skills/patent-application/tools/render_invention_figures.py \
  --plan outputs/patent-application/{案}/figures/invention_figures.yaml \
  --out-dir outputs/patent-application/{案}/figures
python skills/patent-application/tools/audit_claims.py outputs/patent-application/{案}/权利要求书.md
python skills/patent-application/tools/check_claim_support.py --index outputs/{案件}/{交底文件名}.md
python skills/patent-application/tools/check_claim_support.py --dir outputs/patent-application/{案} --write-review
python skills/patent-application/tools/plan_figures.py \
  --claims outputs/patent-application/{案}/权利要求书.md \
  --out outputs/patent-application/{案}/figures/figure_plan.yaml
python skills/patent-application/tools/check_support.py --dir outputs/patent-application/{案}
python skills/patent-application/tools/compose_application_figure.py \
  --source <线稿或场景图> --fig 3 --out-dir outputs/patent-application/{案}/figures
python skills/patent-application/tools/check_design_views.py \
  --case-dir outputs/{案件} \
  --out outputs/patent-application/{案}/视图检查清单.md
python skills/patent-application/tools/emit_application_docx.py --dir outputs/patent-application/{案}
# 仅重出核对页、跳过 Word 或外观设计时单独运行
python skills/patent-application/tools/emit_application_review_html.py --dir outputs/patent-application/{案}
# 分案核对稿专用
python skills/patent-application/tools/emit_divisional_html.py --dir outputs/patent-application/{案}
```

首次和迭代均先校验、整理 `问题清单.md`，再跑 `emit_application_docx.py --dir`。默认在尝试出具 Word 后附一份离线单文件 `申请稿核对-*.html`，Word 被拦仍出页。单独出页只用本轮底稿与核验记录，不把已有 Word 认作本轮交付。回复给出页面路径或明确失败；页面不改变 Word 结论，不作改稿输入。

`emit_divisional_html.py` 读同目录 `分案核对稿.md`，用本文件 `view_dict()` 把界面文案写进单文件 HTML。Agent 不读 HTML。

`check_claim_support.py` 只读本案 `application_plan.yaml` 和已登记材料。见[逐项映射与示例](../references/schemas/application_plan.schema.yaml)。`--index` 在本机显示原文和摘要，注意不要外发。`--write-review` 与 `check_support.py` 均更新两份内部 Markdown 的溯源区块。`emit_application_docx.py` 写权要前重新核验，不会删除旧 Word。旧稿可单跑 `audit_claims.py` 做结构检查；重新导出正式权要前先补映射。外观设计无需权要。

`claim_trace.py --dir <本轮目录>` 生成 [claim_evidence.json](../references/evidence.md#申请稿的证据索引)。交接前加 `--check` 复核。审本包同版权要原文可在 `emit_review.py` 后加 `--evidence <索引> --case-id <案号> --version <版本>`，仅建立索引指针，不传递核验结论。

宣传语词库：`references/promo_terms.yaml`（`lexicon.py` 加载；权要与摘要共用）。增删词条不必改脚本。  
`check_design_views.py` 与 `references/design_view_cnipa.md` 是交底包副本，禁止只改一边。测试 `tests/test_design_view_sync.py` 会比对。

`distill_ref.py` 只读蒸馏档，不写任何文件。测试见 `tests/test_distill_ref.py`。

```bash
python skills/patent-application/tools/distill_ref.py --ref <档案目录或档案id> --type invention --stage application
```

## 独立审稿

按[审稿录入](../prompts/review/intake.md)在新目录运行 `extract_draft.py`，用 `audit_claims.py` 和 `check_review.py` 核对权项，有对照版本时用 `compare_claims.py`。按[审稿流程](../prompts/review/review.md)复核并写 `issues.json`，引用格式见[证据约定](../references/evidence.md)。

```bash
python skills/patent-application/tools/emit_review.py --dir outputs/patent-application/review/{案件标识}_{时间戳} --issues outputs/patent-application/review/{案件标识}_{时间戳}/issues.json --draft <来稿文件名>
# 只从同轮 review.json 和 draft.md 重出审稿核对页
python skills/patent-application/tools/emit_review_html.py --dir outputs/patent-application/review/{案件标识}_{时间戳}
```

交付 `审稿意见.md`、`review.json` 和 `REVIEW_HTML:` 返回的 `审稿核对-*.html`。若报 `REVIEW_HTML_ERROR:` 或未生成，明确说明失败，保留已出的清单和 JSON。审稿不调用四件套导出脚本。
