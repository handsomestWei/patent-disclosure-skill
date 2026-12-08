# Schema 合同说明

五份底稿都在 `outputs/{案件}/fence/`，由模型按 `prompts/` 写入，`tools/check_layout.py` 校验，`tools/emit_fence_html.py` 与 `tools/emit_briefs.py` 读取。字段细则见对应 schema 文件的注释。

| 文件 | 用途 | 校验 |
|------|------|------|
| `decompose.yaml` | 技术分解 | `--decompose` |
| `design_around.yaml` | 核心必要特征与绕行路线（全面覆盖 / 等同列表） | `--around` |
| `matrix.yaml` | 技术功效矩阵（含每格检索依据） | `--matrix` |
| `family.yaml` | 保护型 1+N 族树：节点、从属骨架、批次、由谁挡 | `--family` |
| `scorecard.yaml` | 立项后弱校验作答；表定义在 `references/scorecards/` | `check_scorecard.py` |

三份以上一起给 `check_layout.py` 时，还会核对它们之间的引用（`blocks`、`skeleton.independent`、`node_id`）与处置是否对得上。

共同约定：

- 编号：分解 `D`、核心必要特征 `F`、绕行路线 `R`、核心 `C`、外围 `P`、从属退路 `K`、手段 `m`、功效 `e`。编号一旦写出不再改。
- 写给人看的字段（`title` / `necessary_features` / `why` / `distinct_from_core` / `note` …）直接进页面，用人读的用语。
- 布尔与枚举一律小写：`yes|no|unknown`、`now|next|reserve`、`dense|sparse|unchecked`。
- 未检索不得标空白；未决不得给正分；材料没有的不编。
