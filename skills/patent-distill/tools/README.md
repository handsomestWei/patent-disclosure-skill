# 本包脚本

| 脚本 | 作用 |
|------|------|
| `classify_distill.py` | 读文件，判断文书与专利类型，够格则文风和思路一起建档；退出码 3 问角色或类型时，用 `--role 路径=角色`、`--patent-type` 带回答案重跑；问拆批或补材料时照提示处理 |
| `classify_inputs.py` | 分类函数，供脚本和测试调用 |
| `init_distill.py` | 只建空骨架。正常入口用 `classify_distill.py` |
| `validate_distill.py` | 校验 `profile.yaml`、文风文件、`playbook.yaml` |
| `emit_distill_html.py` | 把档案写成单文件 HTML。运行时读 `contract.yaml` 的 `zh` 节，把 YAML/观察稿里的机读枚举换成中文。默认再请求一次 GitHub 把 star/fork 写进文件；离线加 `--offline` |
| `distill_validate.py` | 校验函数，供脚本和测试调用 |
| `distill_spec.py` | 读取 `references/contract.yaml` |
| `distill_md.py` | 蒸馏 Markdown 子集解析（标题、段落、列表、表格），出页面用 |
| `distill_paths.py` | 档案 id 与输出目录 |

整仓：

```bash
python skills/patent-distill/tools/validate_distill.py --dir outputs/patent-distill/<档案id>
python skills/patent-distill/tools/emit_distill_html.py --dir outputs/patent-distill/<档案id>
```
