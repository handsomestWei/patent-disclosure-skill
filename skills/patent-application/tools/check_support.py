#!/usr/bin/env python
"""权要 / 说明书 / 附图机械对照。语义是否写够仍靠 prompts/consistency.md。

用法：
  python tools/check_support.py --dir outputs/patent-application/{案}
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from stdio_utf8 import ensure_utf8_stdio
from audit_claims import split_claims
from check_claim_support import Review, check_claim_support, write_review
from disclosure_evidence import assess_prior_art
from lexicon import promo_pattern
from check_numeral_register import check_register, _load_mapping as _load_register
from plan_figures import validate_plan as validate_figure_plan

PROMO = promo_pattern()
# 只认分步起点，不把「基于步骤一的结果」当成新步骤。S1 仅用于报告未解析。
STEP_LABEL = re.compile(
    r"(?:^|(?<=[：:；;。\n])|(?<=在于)|(?<=包括))\s*"
    r"(?:步骤\s*([一二三四五六七八九十百零〇\d]+)|(?:步骤\s*)?[Ss]\d+)\s*[，,、：:]?\s*"
)
CN_DIGITS = str.maketrans("零〇一二三四五六七八九", "00123456789")
STEP_PUNCT = str.maketrans("，（）＜＞＝～", ",()<>=~")
STEP_SIGNALS = {
    "否定": re.compile(r"不再|不予|不得|不能|无需|禁止|并非|没有|未曾|未能|[不未非无]"),
    "许可或开关": re.compile(r"允许|禁止|启用|禁用|开启|关闭"),
    "逻辑": re.compile(r"和/或|与/或|并且|以及|或者|[且或与和]"),
    "量词": re.compile(r"全部|所有|每个|至少一个|至少一|至多一个|任意一个|任一|至少|至多"),
    "比较": re.compile(r"[<>≤≥≠=](?:[+-]?\d+(?:\.\d+)?)?"),
    "区间": re.compile(r"[\[(][+-]?[\w.∞]+[,~至][+-]?[\w.∞]+[\])]"),
    "先后顺序": re.compile(r"之前|之后|先|,?然后|后|,?再|前"),
    "输入输出方向": re.compile(r"输入|输出|接收|发送至?|流向|从|到|→|←"),
}
# 同向措辞只提示复核，不因标记不同而拦截。
SIGNAL_SIDE = {
    "之前": "前", "之后": "后", "然后": "后", "再": "后",
    "开启": "启用", "关闭": "禁用", "与/或": "和/或", "或者": "或",
    "和": "且", "与": "且", "以及": "且", "并且": "且",
    "每个": "全部", "所有": "全部", "任意一个": "任一",
    "接收": "输入", "发送": "输出", "发送至": "输出",
}
FIG_REF = re.compile(r"图\s*([0-9]+)")
CN_CHARS = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")


@dataclass
class Finding:
    level: str
    code: str
    message: str


def _load_plan(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    import yaml

    data = yaml.safe_load(text) or {}
    return data if isinstance(data, dict) else {}


def _first_independent_system(claims: dict[int, str]) -> str:
    for number, body in claims.items():
        if number == 1:
            continue
        if "权利要求" in body.replace(" ", "")[:20]:
            continue
        if "系统" in body[:40] or "装置" in body[:40]:
            return body
    return ""


def _step_number(raw: str | None) -> int | None:
    if not raw:
        return None
    if raw.isdecimal():
        return int(raw)
    m = re.fullmatch(r"(?:([1-9])百0?)?(?:([1-9]?)十)?([1-9]?)", raw.translate(CN_DIGITS))
    if not m:
        return None
    hundreds, tens, units = m.groups()
    tens_value = int(tens or 1) if tens is not None else 0
    return 100 * int(hundreds or 0) + 10 * tens_value + int(units or 0)


def _steps(text: str) -> list[tuple[int | None, str]]:
    # 保留重复、原序和完整限定（含换行及小数），不按字数截断。
    matches = list(STEP_LABEL.finditer(text))
    steps = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[match.end() : end].strip().rstrip("；;。.")
        steps.append((_step_number(match.group(1)), body))
    return steps


def _step_text(text: str) -> str:
    text = re.sub(r"\s+", "", text).translate(STEP_PUNCT)
    return re.sub(r"(?<=[\u4e00-\u9fff])(?<![目标])的(?=[\u4e00-\u9fff])", "", text)


def _signal_text(text: str) -> str:
    # 仅供定位敏感词；不同表述仍交人工复核。先识别「不大于」等完整比较符。
    text = re.sub(r"<-(?![\d.])", "←", text.replace("->", "→"))
    text = re.sub(r">=|大于或?等于|不小于|不低于|不少于", "≥", text)
    text = re.sub(r"<=|小于或?等于|不大于|不高于|不超过|不多于", "≤", text)
    text = re.sub(r"!=|不等于", "≠", text)
    text = re.sub(r"大于|高于|超过|多于", ">", text)
    text = re.sub(r"小于|低于|少于", "<", text)
    return re.sub(r"等于|==", "=", text)


def _signals(pattern: re.Pattern[str], text: str) -> list[str]:
    words = (word.lstrip(",") for word in pattern.findall(text))
    return [SIGNAL_SIDE.get(word, word) for word in words]


def _step_difference(number: int, claim: str, label: str) -> Finding | None:
    a, b = _step_text(claim), _step_text(label)
    if a == b:
        return None
    a, b = _signal_text(a), _signal_text(b)
    risks = []
    for name, pattern in STEP_SIGNALS.items():
        left, right = _signals(pattern, a), _signals(pattern, b)
        if not left and not right:
            continue
        risks.append(name)
        # 只拦截相同上下文中的显式限定变化；短标签省略条件不能直接定为矛盾。
        x, y = pattern.split(a), pattern.split(b)
        if name == "否定":
            changed = x != y and "".join(x) == "".join(y)
        else:
            changed = left != right and x == y
        # 「先 A 后 B」或「A → B」两端对调时，标记本身并未变化。
        if name in {"先后顺序", "输入输出方向", "比较"} and left == right and x != y:
            changed = all(x[-2:]) and x[:-2] == y[:-2] and x[-2:] == y[-2:][::-1]
        if changed:
            return Finding("ERROR", "STEP_RISK", f"步骤{number} {name}差异，核对独权「{claim}」与图框「{label}」。")
    focus = "、".join(risks) or "动作、对象及限定"
    return Finding("WARNING", "STEP_REVIEW", f"步骤{number} 独权「{claim}」与图框「{label}」措辞有别，请复核{focus}。")


def _check_steps(claim1: str, plan: dict[str, Any]) -> list[Finding]:
    claims = _steps(claim1)
    flows = [f for f in plan.get("figures") or [] if isinstance(f, dict) and f.get("kind") == "flowchart"]
    if not flows:
        if claims or "包括以下步骤" in claim1:
            return [Finding("WARNING", "NO_FLOW_STEPS", "未能比较：未找到主流程图节点数据。")]
        return []
    if len(flows) > 1:
        flows = [f for f in flows if f.get("abstract") is True]
        if len(flows) != 1:
            return [Finding("WARNING", "STEP_UNPARSED", "未能比较：多张流程图无法唯一确定主图，请核对 abstract。")]
    nodes = flows[0].get("nodes") or []
    if not isinstance(nodes, list) or not nodes or not all(isinstance(n, dict) for n in nodes):
        return [Finding("ERROR", "STEP_MISMATCH", "未能比较：主流程图 nodes 为空或格式错误。")]
    labels = [_steps(str(n.get("label") or "")) for n in nodes]
    if any(len(group) != 1 for group in labels):
        return [Finding("ERROR", "STEP_MISMATCH", "未能比较：主流程图每框应有且仅有一个可见步骤编号。")]
    flow = [group[0] for group in labels]
    for source, steps in (("独权", claims), ("主流程图", flow)):
        numbers = [n for n, _ in steps]
        if not numbers or all(n is None for n in numbers):
            return [Finding("WARNING", "STEP_UNPARSED", f"未能比较：{source}未解析到「步骤一，…」式编号。")]
        if numbers != list(range(1, len(steps) + 1)) or any(not body for _, body in steps):
            return [Finding("ERROR", "STEP_MISMATCH", f"未能比较：{source}步骤序 {numbers} 缺号、重复、错序或正文为空。")]
    if len(claims) != len(flow):
        return [Finding("ERROR", "STEP_MISMATCH", f"独权 {len(claims)} 步与主流程图 {len(flow)} 步数量不一致。")]
    ids = [str(n.get("id") or "").strip() for n in nodes]
    if any("id" in n for n in nodes) and (not all(ids) or len(set(ids)) != len(ids)):
        return [Finding("ERROR", "STEP_MISMATCH", "主流程图节点 ID 缺失或重复。")]
    if any("row" in n for n in nodes):
        try:
            rows = [int(n.get("row") or 0) for n in nodes]
        except (TypeError, ValueError):
            return [Finding("ERROR", "STEP_MISMATCH", "主流程图 row 应为整数。")]
        if any(a >= b for a, b in zip(rows, rows[1:])):
            return [Finding("ERROR", "STEP_MISMATCH", "主流程图 row 重复或与步骤次序不一致。")]
    findings = []
    for number, (node_id, claim, label) in enumerate(zip(ids, claims, flow), 1):
        match = re.fullmatch(r"(?:step|s)(\d+)", node_id, re.I)
        if match and int(match.group(1)) != number:
            findings.append(Finding("ERROR", "STEP_MISMATCH", f"节点 {node_id} 与图框步骤{number} 编号冲突。"))
        diff = _step_difference(number, claim[1], label[1])
        if diff:
            findings.append(diff)
    return findings


def _block_labels(plan: dict[str, Any]) -> list[str]:
    labels: list[str] = []
    for fig in plan.get("figures") or []:
        if not isinstance(fig, dict) or fig.get("kind") != "block_diagram":
            continue
        for col in list(fig.get("columns") or []) + list(fig.get("extras") or []):
            if not isinstance(col, dict):
                continue
            for node in col.get("nodes") or []:
                if isinstance(node, dict) and node.get("label"):
                    labels.append(str(node["label"]).strip())
    return labels


def _fig_numbers(plan: dict[str, Any]) -> list[int]:
    nums: list[int] = []
    for fig in plan.get("figures") or []:
        if isinstance(fig, dict) and fig.get("fig") is not None:
            try:
                nums.append(int(fig["fig"]))
            except (TypeError, ValueError):
                continue
    return nums


def _abstract_plain(text: str) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"[#>*_`]", "", text)
    return text


def _check_background(root: Path, spec: str) -> list[Finding]:
    """只定位越过交接边界的明显说法；引用是否支持技术判断仍由人核对。"""
    section = re.search(
        r"^[ \t#*]*背景技术[ \t*：:]*\n(.*?)(?=^[ \t#*]*(?:发明内容|实用新型内容|附图说明|具体实施方式)|\Z)",
        spec, re.M | re.S,
    )
    if not section:
        return []
    body = section[1]
    findings = []
    path = root / "application_plan.yaml"
    use = "background_only"
    cited = set(re.findall(r"[A-Z]{2}\s*\d{5,}[A-Z]\d?", body))
    if path.is_file():
        import yaml

        try:
            evidence = _load_plan(path).get("evidence")
        except (OSError, ValueError, yaml.YAMLError):
            evidence = None
            findings.append(Finding("WARNING", "D1_UNVERIFIED", "申请计划无法读取，查新依据未核。"))
        art = evidence.get("prior_art") if isinstance(evidence, dict) else None
        if isinstance(art, dict) and art.get("source_note"):
            checked = assess_prior_art(art, art["source_note"])
            if checked["use"] == art.get("use") and checked["d1"]:
                use = checked["use"]
                if any("".join(pub.split()) != checked["d1"]["id"] for pub in cited):
                    use = "background_only"  # 其他文献不能继承 D1 的核验等级
    if use == "background_only" and (cited or re.search(r"最接近的?现有技术", body)):
        findings.append(Finding("WARNING", "D1_UNVERIFIED", "背景点名对比文献但无同版 D1 依据，须回核或移除。"))
    if use != "fulltext":
        for sentence in re.split(r"[。；\n]", body):
            if re.search(r"(?:没有|未曾?)(?:公开|披露|记载|提及)", sentence) and not re.search(r"摘要(?:中)?未提及", sentence):
                findings.append(Finding("WARNING", "D1_SCOPE", f"未核全文，请确认否定仅限实读范围或省略：「{sentence.strip()}」。"))
                break
    return findings


def audit_dir(root: Path, *, write_claim_review: bool = False,
              claim_review: Review | None = None) -> list[Finding]:
    findings: list[Finding] = []
    claims_path = root / "权利要求书.md"
    spec_path = root / "说明书.md"
    abstract_path = root / "说明书摘要.md"
    plan_path = root / "figures" / "invention_figures.yaml"
    if not plan_path.is_file():
        plan_path = root / "figures" / "invention_figures.json"

    if not claims_path.is_file():
        return [Finding("ERROR", "NO_CLAIMS_FILE", "未找到权利要求书.md")]
    if not spec_path.is_file():
        return [Finding("ERROR", "NO_SPEC_FILE", "未找到说明书.md")]

    claims_text = claims_path.read_text(encoding="utf-8-sig")
    spec_text = spec_path.read_text(encoding="utf-8")
    claims = dict(split_claims(claims_text))
    claim1 = claims.get(1, "")
    plan = _load_plan(plan_path) if plan_path.is_file() else {}

    review = claim_review if claim_review is not None else check_claim_support(root, claims_text)
    for item in review.findings:
        prefix = f"权{item.claim}：" if item.claim else ""
        findings.append(Finding(item.level, item.code, prefix + item.message))
    if write_claim_review:
        try:
            write_review(root, review)
        except (ValueError, OSError) as exc:
            findings.append(Finding("ERROR", "CLAIM_REPORT", str(exc)))

    findings.extend(_check_background(root, spec_text))
    findings.extend(_check_steps(claim1, plan))

    sys_claim = _first_independent_system(claims)
    for label in _block_labels(plan):
        if label and label not in spec_text:
            findings.append(
                Finding("ERROR", "MODULE_MISSING_SPEC", f"框图模块「{label}」未出现在说明书。")
            )
        if sys_claim and label and label not in sys_claim:
            findings.append(
                Finding("WARNING", "MODULE_MISSING_CLAIM", f"框图模块「{label}」未出现在系统独立权项。")
            )

    fig_nums = _fig_numbers(plan)
    if not fig_nums:
        fig_nums = []
        for png in sorted((root / "figures").glob("图*.png")):
            match = re.search(r"图(\d+)", png.name)
            if match:
                fig_nums.append(int(match.group(1)))
    spec_figs = {int(n) for n in FIG_REF.findall(spec_text)}
    for num in fig_nums:
        if num not in spec_figs:
            findings.append(
                Finding("ERROR", "FIG_UNMENTIONED", f"说明书未点到图{num}（附图说明或实施例）。")
            )

    if abstract_path.is_file():
        plain = _abstract_plain(abstract_path.read_text(encoding="utf-8"))
        nchars = len(CN_CHARS.findall(plain))
        if nchars > 300:
            findings.append(
                Finding("ERROR", "ABSTRACT_TOO_LONG", f"摘要约 {nchars} 字，应不超过 300 字。")
            )
        if PROMO.search(plain):
            findings.append(
                Finding("WARNING", "ABSTRACT_PROMO", "摘要含宣传性措辞。")
            )
        if "摘要附图" not in abstract_path.read_text(encoding="utf-8") and not (
            root / "figures" / "摘要附图.png"
        ).is_file():
            findings.append(Finding("WARNING", "NO_ABSTRACT_FIG", "未找到摘要附图.png。"))
    else:
        findings.append(Finding("WARNING", "NO_ABSTRACT", "未找到说明书摘要.md。"))

    app_plan_path = root / "figures" / "figure_plan.yaml"
    if not app_plan_path.is_file():
        app_plan_path = root / "figures" / "figure_plan.json"
    if app_plan_path.is_file():
        app_plan = _load_plan(app_plan_path)
        findings.extend(
            Finding(item.level, item.code, item.message) for item in validate_figure_plan(app_plan)
        )
        planned_figs = {
            int(item["fig"]): item
            for item in (app_plan.get("figures") or [])
            if isinstance(item, dict) and item.get("fig") is not None
        }
        inv_figs = set(fig_nums)
        for fig, item in planned_figs.items():
            kind = str(item.get("kind") or "")
            if str(item.get("source") or "") == "pending":
                continue
            has_file = (root / "figures" / f"图{fig}.png").is_file() or (
                root / "figures" / f"图{fig}.svg"
            ).is_file()
            if kind in {"flowchart", "block_diagram", "source_image"} and fig not in inv_figs and not has_file:
                findings.append(
                    Finding("ERROR", "FIG_PLAN_MISSING", f"figure_plan 图{fig}（{kind}）未写入 invention_figures 也未出图。")
                )
            if kind == "lineart" and not has_file:
                findings.append(
                    Finding("WARNING", "FIG_PLAN_MISSING", f"figure_plan 图{fig} 线稿尚未升格出图。")
                )

    register_path = None
    for name in ("件号登记表.yaml", "件号登记表.yml", "件号登记表.json"):
        cand = root / name
        if cand.is_file():
            register_path = cand
            break
    if register_path is not None:
        schema_path = None
        for name in ("structure_schema.yaml", "structure_schema.yml", "structure_schema.json"):
            cand = root / name
            if cand.is_file():
                schema_path = cand
                break
        fig_plan_path = app_plan_path if app_plan_path.is_file() else None
        if fig_plan_path is None:
            for name in ("figure_plan.yaml", "figure_plan.json"):
                cand = root / name
                if cand.is_file():
                    fig_plan_path = cand
                    break
        register = _load_register(register_path)
        schema = _load_register(schema_path) if schema_path else None
        fig_plan = _load_register(fig_plan_path) if fig_plan_path else None
        if fig_plan is not None:
            for item in fig_plan.get("figures") or []:
                if isinstance(item, dict) and "use_in_disclosure" not in item:
                    item["use_in_disclosure"] = True
        findings.extend(check_register(register, schema=schema, figure_plan=fig_plan, claims_text=claims_text, spec_text=spec_text))

    return findings


def summarize(findings: list[Finding]) -> tuple[int, int]:
    errors = sum(item.level == "ERROR" for item in findings)
    warnings = sum(item.level == "WARNING" for item in findings)
    return errors, warnings


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    root = args.dir.expanduser().resolve()
    if not root.is_dir():
        print("APPLICATION_SUPPORT: ok=0 errors=1 warnings=0")
        print(f"目录不存在：{root}", file=sys.stderr)
        return 1
    findings = audit_dir(root, write_claim_review=True)
    errors, warnings = summarize(findings)
    ok = errors == 0
    numeral_codes = {
        "DUP_ID",
        "EMPTY_ID",
        "EMPTY_NAME",
        "SCHEMA_MISSING",
        "REGISTER_EXTRA",
        "NAME_MISMATCH",
        "FIG_UNREGISTERED",
        "FIG_UNKNOWN",
        "COVERS_MISMATCH",
        "CLAIM_MARK_MISSING",
        "CLAIM_UNLISTED",
        "SPEC_MARK_MISSING",
        "SPEC_UNFLAGGED",
        "SPEC_UNCHECKED",
        "EMPTY_REGISTER",
        "CROSS_NAME",
        "MARK_UNREGISTERED",
        "NAME_SPLIT",
        "OCCURRENCE_NAME",
    }
    numeral = [item for item in findings if item.code in numeral_codes]
    report = root / "标号核对.md"
    lines = ["# 标号核对", "", "件号 ↔ 部件名 ↔ 权要/说明书每一次「名称（号）」。机器通过不等于可提交。", ""]
    if not numeral:
        lines.append("未见结构性串号、未登记号或跨图名称冲突。")
    else:
        for item in numeral:
            lines.append(f"- **{item.level}** `{item.code}` {item.message}")
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"APPLICATION_SUPPORT: ok={1 if ok else 0} errors={errors} warnings={warnings}")
    if args.json:
        print(json.dumps([asdict(item) for item in findings], ensure_ascii=False, indent=2))
    elif not findings:
        print("PASS: 机械对照未发现问题。机器通过不等于充分公开。")
    else:
        for item in findings:
            print(f"{item.level}\t{item.code}\t{item.message}")
        print(f"汇总: {errors} 个错误, {warnings} 个警告。机器通过不等于充分公开。")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
