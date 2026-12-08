# 专利布局脚本

与 `prompts/`、`references/schemas/` 配套。查密度用本包 `crawl/`，不要从这里调其他子技能的 `tools/`。

| 脚本 | 作用 |
|------|------|
| `import_core_docx.py` | 用户自备交底/申请 Word → Markdown（不进交底包）；底层 `docx_to_md.py` 与交底包逐字节一致 |
| `check_layout.py` | 校验 decompose / design_around / matrix / family；多份一起给时再核对它们之间的引用与处置是否对得上 |
| `check_scorecard.py` | 立项后弱校验（默认表可整表替换） |
| `emit_fence_html.py` | 出单文件布局页面（主交付） |
| `emit_briefs.py` | 给每个本轮节点出分件简报 |
| `route_lib.py` / `layout_lib.py` / `family_lib.py` / `scorecard_lib.py` | 给上面入口用，不要单独当 CLI |
| `html/` | 页面骨架、样式、脚本；只在生成时用，不随页面分发 |
| `crawl/`、`browser.py`、`patent_type.py` | 交底包检索脚本的副本，供矩阵查密度；与交底包逐字节一致（`tests/test_crawl_sync.py`） |

```bash
python skills/patent-layout/tools/import_core_docx.py -i 用户交底.docx -o outputs/案/用户交底.md
python skills/patent-layout/tools/check_layout.py --decompose outputs/案/fence/decompose.yaml
python skills/patent-layout/tools/check_layout.py --family outputs/案/fence/family.yaml --around outputs/案/fence/design_around.yaml --matrix outputs/案/fence/matrix.yaml
python skills/patent-layout/tools/check_scorecard.py -i outputs/案/fence/scorecard.yaml --case-dir outputs/案
python skills/patent-layout/tools/emit_fence_html.py --dir outputs/案/fence
python skills/patent-layout/tools/emit_briefs.py --dir outputs/案/fence
python skills/patent-layout/tools/crawl/cnipa_epub_search.py --type invention 手段词 功效词
```

| 前缀 | 含义 |
|------|------|
| `LAYOUT_OK:` / `LAYOUT_ERROR:` / `LAYOUT_WARN:` | 底稿校验通过 / 不通过 / 不挡流程的疑点 |
| `LAYOUT_DOCX_MD:` / `LAYOUT_DOCX_MEDIA:` / `LAYOUT_DOCX_ERROR:` | Word 转出的 md / 图片目录 / 转换失败 |
| `SCORECARD_OPEN:` / `SCORECARD_BORDERLINE:` / `SCORECARD_JSON:` | 过门槛 / 临界 / 作答明细 |
| `FENCE_HTML:` / `FENCE_HTML_ERROR:` | 页面路径 / 生成失败（先改底稿） |
| `BRIEFS_JSON:` / `BRIEFS_OK:` / `BRIEFS_ERROR:` | 简报清单 / 份数 / 失败 |

`emit_fence_html.py` 与 `emit_briefs.py` 出东西前会再校验一遍底稿，引用对不上直接报错，不生成误导覆盖计数的页面。页面默认请求一次 GitHub 把 star / fork 数写进文件，离线加 `--offline`；页面打开后不联网。

单独拷走本包时：`python tools/check_layout.py …`。

副本说明：为保持与交底包逐字节一致，`crawl/` 脚本头部的用法示例仍写交底包路径；在本包里请换成 `skills/patent-layout/tools/crawl/…`。依赖同交底包：`pip install playwright`，有系统 Chrome / Edge 即可（`python tools/browser.py --probe`）。
