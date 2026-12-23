"""核对权要特征在同版交底或首次提交文件中的出处，不代替技术语义判断。

python tools/check_claim_support.py --index <交底.md 或原始文件.docx>
python tools/check_claim_support.py --dir <申请目录> [--json] [--write-review]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from zipfile import BadZipFile

import yaml

from audit_claims import Finding, REFERENCE, audit, references, split_claims, summarize
from disclosure_evidence import formula_checks
from stdio_utf8 import ensure_utf8_stdio


def _text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _compact(text: str) -> str:
    # 保留英文词界、数字间隔、否定、比较符和逻辑连词。
    return re.sub(r"(?<=[\u3400-\u9fff]) | (?=[\u3400-\u9fff])", "", " ".join(text.split()))


def source_index(path: Path) -> tuple[str, list[str]]:
    """行号从 1 开始。DOCX 按正文 XML 顺序含表格段落，不把页眉页脚当依据。"""
    data = path.read_bytes()
    if path.suffix.lower() == ".docx":
        from docx import Document
        from docx.oxml.ns import qn
        from docx.opc.exceptions import PackageNotFoundError
        from lxml.etree import XMLSyntaxError

        try:
            body = Document(io.BytesIO(data)).element.body
            lines = ["".join(t.text or "" for t in p.iter(qn("w:t"))) for p in body.iter(qn("w:p"))]
        except (BadZipFile, KeyError, PackageNotFoundError, XMLSyntaxError) as exc:
            raise ValueError("DOCX 正文不可读") from exc
    elif path.suffix.lower() in (".md", ".txt"):
        lines = data.decode("utf-8-sig").splitlines()
    else:
        raise ValueError("仅核对 Markdown、TXT 或 DOCX；扫描件先与原件核对转录")
    return hashlib.sha256(data).hexdigest(), lines


def _under(directory: Path, name: str) -> Path:
    if not name:
        raise ValueError("缺少来源路径")
    path = Path(name)
    if not path.is_absolute():
        path = directory / path
    path = path.resolve()
    if not path.is_relative_to(directory) or not path.is_file():
        raise ValueError(f"文件不在指定材料目录或不存在：{name}")
    return path


def _load_sources(root: Path, plan: dict, support: dict) -> tuple[dict, Path | None]:
    stage = support.get("stage")
    if stage not in ("pre_filing", "as_filed"):
        raise ValueError("须明确 pre_filing（提交前）或 as_filed（首次提交文本）")
    filed = stage == "as_filed"
    folder = _text(support.get("original_dir") if filed else plan.get("case_dir"))
    if not folder:
        raise ValueError("缺少首次提交目录 original_dir" if filed else "缺少交底目录 case_dir")
    directory = Path(folder).resolve()
    selected = _text(plan.get("disclosure"))
    if not filed and not selected:
        raise ValueError("缺少门禁选定的交底文件 disclosure")
    # 门禁可返回主文件名，也可返回相对工作区的完整路径。
    draft = Path(selected) if selected else None
    if draft and draft.parent == Path(".") and _text(plan.get("case_dir")):
        draft = Path(plan["case_dir"]) / draft
    sources = {}
    entries = support.get("sources")
    if not isinstance(entries, list) or not entries:
        raise ValueError("缺少 claim_support.sources 来源清单")
    for item in entries:
        sid = _text(item.get("id")) if isinstance(item, dict) else ""
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", sid) or sid in sources:
            raise ValueError(f"来源 ID 非法或重复：{sid}")
        path = _under(directory, _text(item.get("file")))
        if path.is_relative_to(root.resolve()) or path.name.startswith("查新与区别定位_"):
            raise ValueError(f"{sid} 不得引用当前申请产物或查新定位稿")
        if filed:
            if (item.get("role") not in ("original_claims", "original_spec", "original_figures")
                    or (draft and path.with_suffix("") == draft.resolve().with_suffix(""))):
                raise ValueError(f"{sid} 提交后只能引用首次提交文件，不得用交底或事后补充")
        elif item.get("role") != "disclosure" or path != draft.resolve():
            raise ValueError(f"{sid} 须对应门禁选定的同版交底")
        digest, lines = source_index(path)
        if digest != item.get("sha256"):
            raise ValueError(f"{sid} 文件版本与 SHA-256 不符，请重新回读原件并核对映射")
        sources[sid] = (item["file"], lines)
    return sources, None if filed else draft


@dataclass
class Review:
    findings: list[Finding] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)

    def error(self, claim: int | None, code: str, message: str) -> None:
        self.findings.append(Finding("ERROR", claim, code, message))


def _section(lines: list[str], line: int, section: str) -> bool:
    """Markdown 的最近同级或上级标题；不能用另一节中碰巧出现的原句代替。"""
    parents = {}
    for raw in lines[:line]:
        match = re.match(r"^ {0,3}(#{1,6})\s+(.+)$", raw)
        if match:
            depth = len(match[1])
            parents = {k: v for k, v in parents.items() if k < depth}
            parents[depth] = _compact(match[2])
    return section in parents.values()


def _locate(ref: dict, sources: dict) -> str:
    sid = _text(ref.get("source"))
    if sid not in sources:
        raise ValueError(f"未登记来源 {sid}")
    name, lines = sources[sid]
    line = ref.get("line")
    if type(line) is not int or not 1 <= line <= len(lines):
        raise ValueError(f"{sid} 行号不存在：{line}")
    actual = _compact(lines[line - 1])
    quote = _compact(_text(ref.get("quote")))
    if not re.search(r"\w", quote) or quote not in actual:
        raise ValueError(f"{sid}:{line} 缺少匹配的连续原文摘录")
    # 不能通过剪掉「不」或截取数字的一部分制造逐字命中；有歧义时要求扩大摘录。
    for match in re.finditer(re.escape(quote), actual):
        prefix, suffix = actual[:match.start()], actual[match.end():]
        if (prefix.endswith(("不", "未", "不得", "禁止", "无需", "并非", "不能"))
                or (re.match(r"[A-Za-z0-9_]", quote) and re.search(r"[A-Za-z0-9_]$", prefix))
                or (re.search(r"[A-Za-z0-9_]$", quote) and re.match(r"[A-Za-z0-9_]", suffix))
                or (quote[0].isdigit() and re.search(r"[\d.<>≤≥=±+-]$", prefix))
                or (quote[-1].isdigit() and re.match(r"\.\d", suffix))):
            continue
        break
    else:
        raise ValueError(f"{sid}:{line} 摘录可能截断否定、词或数值边界，请保留完整限定")
    section = _compact(_text(ref.get("section")))
    if "section" in ref and (not section or not _section(lines, line, section)):
        raise ValueError(f"{sid}:{line} 摘录不属于章节「{section}」")
    anchor = _compact(_text(ref.get("anchor")))
    if "anchor" in ref and (not anchor or not re.search(
        rf"(?<![A-Za-z0-9]){re.escape(anchor)}(?![A-Za-z0-9]|\.\d)", actual
    )):
        raise ValueError(f"{sid}:{line} 未找到所标章节、步骤、公式或部件「{anchor}」")
    return f"{sid} {name}:{line} {section} {anchor}「{quote}」"


def _check_entry(review: Review, number: int, entry: dict, label: str, sources: dict,
                 formulas: dict | None, *, combination: bool = False, filed: bool = False) -> None:
    status = _text(entry.get("status"))
    reason = _text(entry.get("reason"))
    text = _text(entry.get("text"))
    start = len(review.findings)
    if status not in ("explicit", "inherent"):
        review.error(number, "CLAIM_UNSUPPORTED", f"{label} 支持状态「{status or '缺失'}」不能用于正式权要")
    refs = entry.get("refs")
    locations = []
    quotes = []
    if not isinstance(refs, list) or not refs:
        review.error(number, "CLAIM_SOURCE", f"{label} 缺少原文定位 refs")
    else:
        for ref in refs:
            try:
                locations.append(_locate(ref if isinstance(ref, dict) else {}, sources))
                quotes.append(_compact(ref["quote"]))
            except ValueError as exc:
                review.error(number, "CLAIM_SOURCE", f"{label} {exc}")
    # 等价改写不能靠子串相似度推断；推导与组合必须单独陈述依据。
    needs_review = combination or status == "inherent" or _compact(text) not in quotes
    if needs_review and reason.lower() in ("", "-", "无", "待确认", "待补充", "同上", "tbd"):
        review.error(number, "CLAIM_REASON", f"{label} 缺少组合、推导或改写依据")
    cites_formula = any(re.search(r"式\s*[(（]\d+[）)]|\\tag\{", q) for q in locations)
    if "formula_index" in entry or (not filed and cites_formula):
        idx = entry.get("formula_index")
        rows = (formulas or {}).get("equation_checks", [])
        if (type(idx) is not int or not 0 <= idx < len(rows)
                or "claim" not in rows[idx]["allowed_uses"]):
            review.error(number, "CLAIM_FORMULA", f"{label} 公式 {idx} 无同版 claim 用途")
    valid = len(review.findings) == start
    if valid and needs_review:
        review.findings.append(Finding("WARNING", number, "CLAIM_REVIEW", f"{label} 请人工复核组合、推导或改写：{reason}"))
    review.rows.append((number, label, text or reason, status, "；".join(locations),
                        "未通过" if not valid else "须人审" if needs_review else "定位相符"))


# 只跳过纯书式，前序部分的技术限定和「且、或、仅、不」等不能被忽略。
_FORM = re.compile(r"(?:[\s，,；;、：:。]|其特征在于|包括以下步骤|步骤[一二三四五六七八九十百零\d]+|包括)+")


def _check_features(review: Review, number: int, body: str, item: dict, sources: dict,
                    formulas: dict | None, dependent: bool, filed: bool) -> None:
    features = item.get("features")
    if not isinstance(features, list) or not features:
        review.error(number, "CLAIM_FEATURES", "缺少本权项特征映射，不能仅引用父权")
        return
    body = _compact(body)
    if dependent:
        match = REFERENCE.match(body, 2 if body.startswith("根据") else 0)
        if match:
            body = re.sub(r"^(?:中?任意?一项?)?所述的?(?:方法|系统|装置|设备|产品|介质)?", "", body[match.end():])
    else:
        body = re.sub(r"^一种(?:方法|系统|装置|设备|产品|介质)(?=[，,])", "", body)
    cursor = 0
    seen = set()
    for feature in features:
        feature = feature if isinstance(feature, dict) else {}
        fid = _text(feature.get("id"))
        if not fid or fid in seen:
            review.error(number, "CLAIM_FEATURE_ID", f"本项特征 ID 为空或重复：{fid}")
        seen.add(fid)
        text = _compact(_text(feature.get("text")))
        pos = body.find(text, cursor)
        if not re.search(r"\w", text) or pos < 0 or _FORM.fullmatch(text) or re.search(r"[；;。].+", text):
            review.error(number, "CLAIM_TEXT", f"{fid} 须按顺序逐个映射本项限定原句，不能合并多个分句：{text}")
        else:
            gap = body[cursor:pos]
            if gap and not _FORM.fullmatch(gap):
                review.error(number, "CLAIM_GAP", f"{fid} 前存在未映射限定：{gap}")
            cursor = pos + len(text)
        _check_entry(review, number, feature, fid, sources, formulas, filed=filed)
    tail = body[cursor:]
    if tail and not _FORM.fullmatch(tail):
        review.error(number, "CLAIM_GAP", f"仍有未映射限定：{tail}")
    combo = item.get("combination")
    if dependent or len(features) > 1 or re.search(r"且|或|同时|仅当", body) or combo is not None:
        if not isinstance(combo, dict):
            review.error(number, "CLAIM_COMBINATION", "缺少组合依据，不能用各特征分别有出处代替")
        else:
            _check_entry(review, number, combo, "组合", sources, formulas, combination=True, filed=filed)


def check_claim_support(root: Path, text: str | None = None) -> Review:
    review = Review()
    try:
        if text is None:
            text = (root / "权利要求书.md").read_text(encoding="utf-8-sig")
        review.findings.extend(f for f in audit(text) if f.level == "ERROR")
        plan = yaml.safe_load((root / "application_plan.yaml").read_text(encoding="utf-8-sig"))
        support = plan.get("claim_support") if isinstance(plan, dict) else None
        if not isinstance(support, dict) or not isinstance(plan.get("claim_tree"), dict):
            raise ValueError("需要 application_plan.yaml 的 claim_support 和 claim_tree，旧稿先补溯源")
        sources, draft = _load_sources(root, plan, support)
        formulas = formula_checks(draft) if draft else None
    except (OSError, ValueError, yaml.YAMLError, RuntimeError) as exc:
        review.error(None, "CLAIM_PLAN", str(exc))
        return review
    claims = dict(split_claims(text))
    mapped = {}
    for group in ("independent", "dependents"):
        entries = plan["claim_tree"].get(group, [])
        if not isinstance(entries, list):
            review.error(None, "CLAIM_TREE", f"{group} 应为列表")
            continue
        for item in entries:
            n = item.get("id") if isinstance(item, dict) else None
            if type(n) is not int or n not in claims or n in mapped:
                review.error(None, "CLAIM_TREE", f"计划权号无效、重复或正文不存在：{n}")
                continue
            features = item.get("features")
            mapped[n] = {_compact(_text(f.get("text"))) for f in features if isinstance(f, dict)} \
                if isinstance(features, list) else set()
            dependent = group == "dependents"
            actual = references(claims[n])
            if dependent:
                refs = item.get("refers")
                if (not actual or not isinstance(refs, list) or not all(type(i) is int for i in refs)
                        or sorted(refs) != actual):
                    review.error(n, "CLAIM_PARENT", f"从属引用与计划不符，正文引用 {actual}")
            elif actual:
                review.error(n, "CLAIM_PARENT", "独权不得包含从属引用")
            _check_features(review, n, claims[n], item, sources, formulas, dependent, draft is None)
    for n, body in claims.items():
        if n not in mapped:
            review.error(n, "CLAIM_UNMAPPED", "权项未在 claim_tree 中映射")
            continue
        # 只核对直接父权完整限定的重复，不用子串代替语义判断。
        for parent in references(body):
            if mapped[n] and mapped[n].issubset(mapped.get(parent, set())):
                review.error(n, "CLAIM_NO_ADDITION", f"所列限定均已出现在权{parent}，请定位真实新增限定")
    return review


def _update_section(path: Path, title: str, lines: list[str]) -> None:
    """只替换本工具的区块，保留人工核对及其他检查结果。"""
    begin, end = "<!-- claim-support:start -->", "<!-- claim-support:end -->"
    original = path.read_text(encoding="utf-8") if path.is_file() else ""
    if original.count(begin) != original.count(end) or original.count(begin) > 1:
        raise ValueError(f"{path.name} 的溯源区块标记不完整，请先核对")
    section = "\n".join([begin, "## " + title, "", *lines, end])
    if begin in original:
        before, rest = original.split(begin)
        _, after = rest.split(end)
        updated = before + section + after
    else:
        updated = (original or "# " + path.stem) + "\n\n" + section + "\n"
    if original != updated:
        path.write_text(updated, encoding="utf-8")


def write_review(root: Path, review: Review) -> None:
    def escape(value) -> str:
        return str(value).replace("<", "&lt;").replace("|", r"\|").replace("\n", " ")

    table = ["| 权项 | 特征 | 限定或组合 | 支持状态 | 来源及摘录 | 核对 |", "|---|---|---|---|---|---|"]
    table.extend("| " + " | ".join(map(escape, row)) + " |" for row in review.rows)
    if not review.rows:
        table = ["无可核对的映射，见问题清单。"]
    _update_section(root / "对照表.md", "逐特征溯源（定位相符不代表语义支持）", table)
    issues = [f"- {f.level} `{f.code}` {f'权{f.claim}' if f.claim else '整体'}：{escape(f.message)}"
              for f in review.findings]
    _update_section(root / "问题清单.md", "权要来源核对", issues or ["未发现机械错误，仍须人工复核。"])


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--index", type=Path, help="只读输出 SHA-256 和带行号原文")
    mode.add_argument("--dir", type=Path, help="申请产出目录")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--write-review", action="store_true", help="更新内部对照表和问题清单")
    args = parser.parse_args(argv)
    try:
        if args.index:
            digest, lines = source_index(args.index)
            print(f"CLAIM_SOURCE: sha256={digest} lines={len(lines)}")
            for i, line in enumerate(lines, 1):
                print(f"{i}\t{line}")
            return 0
        review = check_claim_support(args.dir)
        if args.write_review and args.dir.is_dir():
            write_review(args.dir, review)
    except (OSError, ValueError) as exc:
        print(f"APPLICATION_CLAIM_SUPPORT: ok=0 errors=1 warnings=0\n{exc}")
        return 1
    errors, warnings = summarize(review.findings)
    print(f"APPLICATION_CLAIM_SUPPORT: ok={int(not errors)} errors={errors} warnings={warnings}")
    if args.json:
        print(json.dumps(asdict(review), ensure_ascii=False, indent=2))
    else:
        for f in review.findings:
            print(f"{f.level}\t{f.code}\t{f.claim or '-'}\t{f.message}")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
