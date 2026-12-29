"""从单轮申请产物构造只读核对数据；不生成报告、不改变任何交付判定。"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import yaml

from audit_claims import audit, references, split_claims
from check_claim_support import Review, check_claim_support
from check_design_views import check_case
from check_support import CN_CHARS, _abstract_plain, audit_dir
from disclosure_evidence import assess_prior_art, formula_checks, prior_art
from divisional_md import parse_blocks


_KINDS = {"invention": "发明", "utility_model": "实用新型", "design": "外观设计"}
_STAGES = {"pre_filing": "提交前", "as_filed": "提交后（首次提交文件）"}
_STATUS = ("explicit", "inherent", "needs_confirmation", "unsupported")
_BAD_INPUT = (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError,
              RuntimeError, OverflowError, yaml.YAMLError)
_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\|(?<![\w/])/(?!/)[^/\s]+/)[^，。；「」\n|<>]*")
_CLAIM = re.compile(r"权(?:利要求|项|号)?\s*[:：]?\s*(\d{1,6})(?!\d)")


def _text(value) -> str:
    return str(value).strip() if type(value) in (str, int, float) else ""


def _short(value, limit=200) -> str:
    text = " ".join(_PATH.sub("〔路径已省略〕", _text(value)).split())
    return text if len(text) <= limit else text[:limit] + "…"


def _plain(value) -> str:
    return _PATH.sub("〔路径已省略〕", _text(value))


def _name(value) -> str:
    return _text(value).replace("\\", "/").rsplit("/", 1)[-1]


def _dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _list(value) -> list:
    return value if isinstance(value, list) else []


def _file(root: Path, stem: str) -> Path | None:
    return next((root / (stem + ext) for ext in (".yaml", ".yml", ".json")
                 if (root / (stem + ext)).is_file()), None)


def _spec_location(lines: list[str], text: str) -> str:
    # 仅逐字定位，不因申请稿内有相似句就推定原始披露成立。
    if text:
        for number, line in enumerate(lines, 1):
            pos = line.find(text)
            if pos >= 0:
                start = max(0, pos - 36)
                excerpt = ("…" if start else "") + line[start:]
                return f"说明书.md 第{number}行：{_short(excerpt)}"
    return "未定位" if lines else "说明书未能读取"


def _source(item: dict) -> dict:
    digest = _text(item.get("sha256"))
    version = "SHA-256 " + digest[:12] if re.fullmatch("[0-9a-f]{64}", digest) else "版本未核"
    return {"source": _name(item.get("file")), "version": version}


def _refs(entry: dict, sources: dict) -> list[dict]:
    """只投影同次核验已定位的 refs，不解析 Review.rows 的人读串，也不复制原件。"""
    result = []
    for ref in _list(entry.get("refs")):
        ref = _dict(ref)
        source = sources.get(_text(ref.get("source")))
        if source:
            unit = "段" if source["source"].lower().endswith(".docx") else "行"
            loc = f"第{_text(ref.get('line'))}{unit}"
            location = " · ".join(filter(None, (_short(ref.get("section")), loc, _short(ref.get("anchor")))))
            result.append({**source, "location": location, "quote": _short(ref.get("quote"), 240)})
    return result


class _Package:
    def __init__(self, root: Path):
        self.root = root
        self.notes = []
        self.issues = []
        self.checks = []
        self.claims = []
        self.plan = self.mapping(root / "application_plan.yaml")
        self.support = _dict(self.plan.get("claim_support"))
        self.sources = {_text(s.get("id")): _source(s) for s in _list(self.support.get("sources"))
                        if isinstance(s, dict)}

    def read(self, name: str) -> str:
        path = self.root / name
        try:
            return path.read_text(encoding="utf-8-sig") if path.is_file() else ""
        except _BAD_INPUT:
            self.issue("READ_ERROR", f"{name} 未能读取", "warning", location=name)
            return ""

    def mapping(self, path: Path | None) -> dict:
        if not path or not path.is_file():
            return {}
        try:
            value = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
            if isinstance(value, dict) and value:
                return value
        except _BAD_INPUT:
            pass
        self.issue("DATA_INVALID", f"{path.name} 未能解析", "error", location=path.name,
                   action="核对文件编码、格式及本轮版本，修复后重跑检查。")
        return {}

    def check(self, title, text, level="info", claim=None):
        row = {"title": _short(title), "text": _short(text, 600), "level": level}
        if claim is not None:
            row["claim"] = claim
        self.checks.append(row)

    def issue(self, code, title, level, claim=None, feature="", *, location="", excerpt="",
              evidence="", impact="", action="", confirmer=""):
        where = " · ".join(filter(None, (f"权{claim}" if claim is not None else "", feature)))
        self.issues.append({
            "code": code, "title": _short(title, 300), "level": level, "claim": claim,
            "feature": _plain(feature), "location": _short(location or where or "申请包"),
            "excerpt": _short(excerpt), "evidence": _short(evidence),
            "impact": _short(impact or ("当前核验未通过。" if level == "error" else "尚需人工核对。")),
            "action": _short(action or "对照本轮原件核实并记录结论，修改后重新核验。"),
            "confirmer": _short(confirmer or "代理师"),
        })

    def technical(self, kind: str):
        text = self.read("权利要求书.md")
        spec = self.read("说明书.md")
        try:
            bodies = split_claims(text)
            structure = audit(text) if text else []
        except _BAD_INPUT:
            bodies, structure = [], []
            self.issue("CLAIMS_INVALID", "权项编号或引用未能解析", "error", location="权利要求书.md")
        review = Review()
        if text and self.plan:
            try:
                review = check_claim_support(self.root, text)
            except _BAD_INPUT + (ImportError,):
                review.error(None, "CLAIM_PLAN", "溯源检查中断，原件或映射未能解析")
        elif not self.plan and not (self.root / "application_plan.yaml").is_file():
            review.error(None, "CLAIM_PLAN", "缺少 application_plan.yaml，未运行来源核验")
        if not text:
            self.issue("NO_CLAIMS_FILE", "权利要求书.md 缺失、为空或不可读", "error")
        if not spec:
            self.issue("NO_SPEC_FILE", "说明书.md 缺失、为空或不可读", "error")

        error = next((f for f in review.findings if f.code == "CLAIM_PLAN"), None)
        verified = bool(text and self.plan and not error)
        if not verified:
            self.notes.append("来源未核验，未沿用旧版摘录或支持结论。")
        if error:
            # YAML、OSError 可能包含原件路径及整行内容，不能透传异常。
            reason = error.message
            if "SHA-256" in reason:
                reason = "来源版本与登记的 SHA-256 不符，请回读原件并更新映射。"
            elif "文件不在指定材料目录" in reason or "Errno" in reason:
                reason = "来源文件缺失、不可读或不在指定材料目录。"
            self.issue("CLAIM_PLAN", reason, "error", location="application_plan.yaml")
        for source in self.sources.values():
            self.notes.append(f"{'已核版本' if verified else '计划登记（未核）'}："
                              f"{source['source']} · {source['version']}")
        self.claim_tree(bodies, spec.splitlines(), review)
        if bodies and not any(c["features"] for c in self.claims):
            self.notes.append("未取得可关联本轮权项的特征映射，不能据此判断有无支持。")
        self.check("权项结构", f"识别 {len(bodies)} 项。编号、引用、先行基础及待补标记"
                   + ("已检查。" if bodies else "未能核对。"), "info" if bodies else "warning")
        for f in structure:
            self.finding(f, f.claim, "权利要求书.md")
        for f in review.findings:
            if f.code != "CLAIM_PLAN" and f not in structure:
                self.finding(f, f.claim, "application_plan.yaml")
        self.evidence(verified)
        self.figures(kind)
        if text and spec:
            try:
                # audit_dir 前缀包含该 Review 的全部发现；上面已用带权号的原对象收录。
                extra = audit_dir(self.root, claim_review=review)[len(review.findings):]
            except _BAD_INPUT:
                self.issue("CROSS_INCOMPLETE", "跨文件核验中断，图文、标号或摘要未能完整比较", "error")
                return
            for f in extra:
                step = f.code.startswith("STEP_") or f.code == "NO_FLOW_STEPS"
                match = _CLAIM.search(f.message) if f.code in ("CLAIM_MARK_MISSING", "CLAIM_UNLISTED") else None
                claim = 1 if step else int(match[1]) if match else None
                title = ("步骤与流程图" if step else "摘要" if "ABSTRACT" in f.code else
                         "背景技术" if f.code.startswith("D1_") else "图文与标号")
                self.finding(f, claim, title)
                self.check(title, f.message, f.level.lower(), claim)
        else:
            self.notes.append("权要与说明书跨文件检查未运行。")

    def claim_tree(self, bodies, spec, review):
        tree = _dict(self.plan.get("claim_tree"))
        entries = [item for key in ("independent", "dependents") for item in _list(tree.get(key))
                   if isinstance(item, dict) and type(item.get("id")) is int]
        counts = Counter(item["id"] for item in entries)
        numbers = Counter(n for n, _ in bodies)
        mapped = {item["id"]: item for item in entries if counts[item["id"]] == numbers[item["id"]] == 1}
        # 键始终含权号；不同权项的 F1 不能互借结论。失效映射不展示旧引文。
        rows = {(n, label): verdict for n, label, _, _, _, verdict in review.rows}
        for n, body in bodies:
            item = mapped.get(n, {})
            parents = references(body)
            features = _list(item.get("features"))
            labels = Counter(_text(_dict(f).get("id")) for f in features)
            errors = [f for f in review.findings if f.claim == n and f.level == "ERROR"]

            def project(entry, label):
                status = _text(entry.get("status"))
                reason = _short(entry.get("reason"))
                verdict = rows.get((n, label))
                failed = {f.code for f in errors if f.message.startswith(label + " ")}
                ambiguous = not label or labels[label] > 1 or (label == "组合" and labels[label])
                located = verdict and not ambiguous and not failed.intersection({"CLAIM_SOURCE", "CLAIM_TEXT"})
                if any(f.code == "CLAIM_GAP" or (label == "组合" and f.code in ("CLAIM_TEXT", "CLAIM_PARENT"))
                       for f in errors):
                    located = False
                if (not verdict or ambiguous or status not in _STATUS or
                        (status in ("explicit", "inherent") and (verdict == "未通过" or not located))):
                    status = "unverified"
                    reason = "未核验，见问题清单。" + reason
                return {"status": status, "reason": reason, "refs": _refs(entry, self.sources) if located else [],
                        "text": _plain(entry.get("text"))}

            claim = {"id": n, "text": _plain(body), "parents": parents, "features": [], "combination": None}
            for raw in features:
                label = _text(_dict(raw).get("id"))
                feature = project(_dict(raw), label)
                feature.update(id=_plain(label), spec=_spec_location(spec, feature["text"]))
                claim["features"].append(feature)
            combo = item.get("combination")
            if (combo is not None or parents or len(features) > 1 or re.search(r"且|或|同时|仅当", body)
                    or (not features and re.search(r"[；;]\s*\S", body))
                    or any(f.code == "CLAIM_COMBINATION" for f in errors)):
                result = project(_dict(combo), "组合")
                result["text"] = result["text"] or claim["text"]
                if not combo:
                    result["reason"] = "缺少组合依据，不能由单项出处推定共同使用。"
                    if not any(f.code == "CLAIM_COMBINATION" for f in errors):
                        self.issue("CLAIM_COMBINATION", "未找到本项组合依据", "warning", n, "组合",
                                   excerpt=body, action="逐一核对联合条件、选择关系及各直接引用路径。")
                claim["combination"] = result
            self.claims.append(claim)

    def finding(self, f, number, location):
        claim = next((c for c in self.claims if c["id"] == number), {})
        label, entry = "", {}
        if f.code.startswith("CLAIM_") and claim:
            if f.code == "CLAIM_COMBINATION" or f.message.startswith("组合 "):
                label, entry = "组合", claim["combination"] or {}
            else:
                for feature in claim["features"]:
                    if f.message.startswith(feature["id"] + " "):
                        label, entry = feature["id"], feature
                        break
        confirm = entry.get("status") == "needs_confirmation"
        evidence = "；".join(f"{r['source']} {r['location']}「{r['quote']}」" for r in entry.get("refs", []))
        action = ("请发明人核实该限定的实际条件并补充同版依据。" if confirm else
                  "逐条核实组合关系及各引用路径的共同使用依据。" if label == "组合" else
                  "对照原文上下文复核推导或改写是否成立。" if f.code == "CLAIM_REVIEW" else "")
        where = re.search(r"(?:图|步骤|件号)\s*\d+", f.message)
        self.issue(f.code, f.message, f.level.lower(), number, label,
                   location=(where[0] if where and not label else "" if number is not None else location),
                   excerpt=entry.get("text") or claim.get("text"), evidence=evidence, action=action,
                   impact="不能作为正式权要依据。" if f.code in ("CLAIM_UNSUPPORTED", "CLAIM_FORMULA") else "",
                   confirmer="发明人" if confirm else "代理师")

    def evidence(self, verified):
        draft = None
        if verified and self.support.get("stage") == "pre_filing" and self.sources:
            # 仅核验器已确认与 disclosure 一致的交底，绝不按目录时间猜版本。
            draft = Path(self.plan["case_dir"].strip()) / self.support["sources"][0]["file"].strip()
        evidence = _dict(self.plan.get("evidence"))
        registered = _dict(evidence.get("prior_art"))
        art = prior_art(draft) if draft else None
        if art and art["d1"]:
            ref = art["d1"]
            text = (f"{ref['id']}（公开日 {ref['published_on']}），实读：{art['level']} · {ref['locator']}。"
                    f"检索范围：{art['scope']}；{art['date_basis']} {art['cutoff']}。{art['limits']} {art['reason']}")
            self.check("查新 · D1", text, "info" if art["use"] == "fulltext" else "warning")
            if registered and any(art[k] != registered.get(k) for k in ("d1", "level", "use", "source_note")):
                self.issue("D1_VERSION", "计划与同版查新定位稿不符，须重核背景表述", "warning",
                           location="说明书.md · 背景技术", evidence=text)
        else:
            text = art["reason"] if art else "未核到同版查新定位稿。"
            if registered:
                recorded = assess_prior_art(registered, _name(registered.get("source_note")))
                if recorded["d1"]:
                    text += f" 计划登记：{recorded['d1']['id']} · {recorded['level']}，未回核。"
            self.check("查新 · D1", text.rstrip("。") + "。仅作背景线索。", "warning")
        report = formula_checks(draft) if draft else None
        if not report or not report["ok"]:
            if report or evidence.get("formulas"):
                self.issue("FORMULA_UNVERIFIED", "公式核验缺失、失败或版本不符，不继承旧用途", "warning",
                           location="公式核验记录")
            self.check("公式核验", "未取得有效同版记录，不能推定允许用于权要。", "warning" if report else "info")
            return
        equations = _list(self.mapping(draft.with_name(report["plan"])).get("equations"))
        uses = {"claim": "权要", "embodiment": "实施例", "discussion": "讨论", "implemented": "实施事实",
                "disclosure": "交底转述"}
        for i, row in enumerate(report["equation_checks"]):
            eq = _dict(equations[i]) if i < len(equations) else {}
            allowed = "、".join(uses.get(_text(u), _text(u)) for u in row["allowed_uses"]) or "无"
            numeric = {"ok": "相符", "skip": "跳过", "not_run": "未运行"}[row["numeric_status"]]
            trans = row.get("transcription_verified")
            state = {"confirmed": "已确认", "not_required": "无需确认", "pending": "待确认"}.get(
                _text(row.get("confirmation_status")), "未核")
            text = (f"来源：{_short(eq.get('source_ref'), 70) or _text(row.get('origin')) or '未记载'}；"
                    f"转录：{'已核' if trans is True else '未核' if trans is False else '未记载'}；"
                    f"数值代算：{numeric}；人工核算：{_short(eq.get('math_review'), 80) or '未记载'}；"
                    f"本案支持：{_short(row.get('case_support_ref'), 80) or '未记载'}；发明人：{state}；"
                    f"允许用途：{allowed}。" + ("" if "claim" in row["allowed_uses"] else "不得用于权要。"))
            title = f"公式 · 索引 {i}"
            self.check(title, text, "warning" if state in ("待确认", "未核") else "info")
            if state == "待确认":
                self.issue("FORMULA_CONFIRM", f"{title} 尚待发明人确认", "warning", location=title,
                           evidence=text, confirmer="发明人", action="核实实际采用的公式及对应版本，记录允许用途。")

    def figures(self, kind):
        abstract = self.read("说明书摘要.md")
        if abstract:
            count = len(CN_CHARS.findall(_abstract_plain(abstract)))
            self.check("摘要字数", f"约 {count} 字（上限 300 字）。", "error" if count > 300 else "info")
        figures = self.root / "figures"
        for stem in ("invention_figures", "figure_plan"):
            plan = self.mapping(_file(figures, stem))
            for fig in _list(plan.get("figures")):
                fig = _dict(fig)
                nodes = list(_list(fig.get("nodes")))
                for col in _list(fig.get("columns")) + _list(fig.get("extras")):
                    nodes.extend(_list(_dict(col).get("nodes")))
                labels = "；".join(_short(_dict(node).get("label")) for node in nodes)
                self.check(f"图{_text(fig.get('fig'))} · {'图框' if stem == 'invention_figures' else '计划'}",
                           labels or _text(fig.get("title")) or _text(fig.get("kind")) or "未标注")
        captions = self.read("说明书附图.md")
        if captions:
            numbers = dict.fromkeys(re.findall(r"图\s*\d+", captions))
            self.check("说明书附图", "、".join(numbers) or "未定位图号", "info" if numbers else "warning")
        else:
            self.notes.append("未取得说明书附图.md，图文仅按可用的附图计划和图号核对。")
        register = self.mapping(_file(self.root, "件号登记表"))
        for raw in _list(register.get("parts")):
            part = _dict(raw)
            nums = "、".join(_text(i) for i in _list(part.get("figures")))
            self.check("件号 " + _text(part.get("id")), f"{_text(part.get('name'))} · 图{nums or '号未登记'}")
        if kind == "实用新型":
            self.notes.append("部件引出线与跨图位置仍须逐图人工核实。")
            if not register:
                self.issue("NO_REGISTER", "缺件号登记表，标号一致性未核", "warning")
        self.manual("标号核对.md", comparison=True)
        self.manual("对照表.md", comparison=True)

    def design(self):
        for name in ("简要说明.md", "视图选择.md", "实拍与线稿对应表.md"):
            content = self.read(name)
            if content:
                self.check(Path(name).stem, re.sub(r"!\[[^]]*\]\([^)]*\)", "", content))
            elif name != "实拍与线稿对应表.md":
                self.issue("DESIGN_MISSING", f"{name} 缺失或不可读", "warning", location=name)
        rows = []
        if _file(self.root, "appearance_schema") and _file(self.root, "figure_plan"):
            try:
                rows, _ = check_case(self.root)
            except _BAD_INPUT:
                self.issue("VIEW_INVALID", "本轮外观视图计划未能解析", "warning")
        if not rows:
            for block in parse_blocks(self.read("视图检查清单.md")):
                for cells in block.get("rows", []):
                    if len(cells) >= 4:
                        rows.append(dict(zip(("kind", "item", "verdict", "note"), cells)))
                for line in block.get("items", [block.get("text", "")]):
                    if block["type"] not in ("list", "p") or line.startswith((">", "不合格 ")):
                        continue
                    verdict = "不合格" if "不合格" in line else "待核"
                    rows.append({"kind": "视图记录", "item": "视图检查清单.md", "verdict": verdict, "note": line})
            if rows:
                self.notes.append("视图结论取自本轮视图检查清单，未重新核验原图。")
        if not rows:
            self.issue("VIEW_UNVERIFIED", "视图覆盖和实虚线范围未核：缺清单或未能解析", "warning")
        for row in rows:
            title = f"{row['kind']} · {row['item']}"
            level = {"通过": "info", "不合格": "error"}.get(row["verdict"], "warning")
            self.check(title, f"{row['verdict']}：{row['note']}", level)
            if level != "info":
                self.issue("DESIGN_VIEW", title, level, location=row["item"], evidence=row["note"],
                           action="对照原图和视图选择核实，禁止自行补画省略面。", confirmer="设计人、代理师")
        self.notes.append("各视比例、投影关系、图幅及图片照片是否混用须对照原图人工核实。")

    def manual(self, name, *, comparison=False):
        text = self.read(name)
        if not text:
            if name != "标号核对.md":
                self.notes.append(f"{name} 缺失或为空，未取得人工记录。")
            return
        # 同次已重跑来源核验，不把上一次自动区块再算作人工证据。
        text = re.sub(r"<!-- claim-support:start -->.*?<!-- claim-support:end -->", "", text, flags=re.S)
        if "<!-- claim-support:" in text:
            self.issue("REVIEW_BLOCK", f"{name} 自动区块损坏，未合并该文件记录", "warning", location=name)
            return
        for block in parse_blocks(text):
            if block["type"] == "h":
                continue
            records = [dict(zip(block["headers"], row)) for row in block.get("rows", [])]
            for fields in records or [{"问题": s} for s in block.get("items", [block.get("text", "")])]:
                line = "；".join(f"{k}：{v}" if len(fields) > 1 else v for k, v in fields.items() if v)
                if not line or line.startswith(("件号 ↔", "未见结构性串号")):
                    continue
                match = _CLAIM.search(line)
                number = int(match[1]) if match else None
                if comparison:
                    self.check(Path(name).stem + " · 记录", line, claim=number)
                    if not re.search(r"待核|待确认|缺失|不一致|ERROR|WARNING", line):
                        continue
                    if any(i["code"] in line and i["title"] in line for i in self.issues):
                        continue
                feat = re.search(r"(?<![A-Za-z0-9])F\d+(?![A-Za-z0-9])", line)
                feature = fields.get("特征") or (feat[0] if feat else "")
                title = fields.get("问题") or fields.get("待确认事项") or line
                self.issue("MANUAL", title, "warning", number, feature, location=fields.get("位置") or name,
                           excerpt=fields.get("原文") or line, evidence=fields.get("依据") or fields.get("原文缺口"),
                           impact=fields.get("影响") or fields.get("可能影响"),
                           action=fields.get("建议动作") or fields.get("补件动作") or fields.get("建议"),
                           confirmer=fields.get("确认人") or ("发明人" if "发明人" in line else "代理师"))


def build_data(root: Path) -> dict:
    """仅返回可序列化的审阅字段；申请稿版本不是 application_plan 的 schema 版本。"""
    package = _Package(root)
    plan = package.plan
    kind = _text(plan.get("patent_type"))
    kind = _KINDS.get(kind, kind if kind in _KINDS.values() else "类型未核")
    if kind == "类型未核" and any((root / f).is_file() for f in ("简要说明.md", "视图选择.md", "视图检查清单.md")):
        kind = "外观设计"
    design = kind == "外观设计"
    if design:
        package.design()
    else:
        package.technical(kind)
    package.manual("问题清单.md")
    for raw in _list(plan.get("open_questions")):
        question = _short(raw)
        if question and not any(question in i["title"] for i in package.issues):
            package.issue("OPEN_QUESTION", question, "warning", location="application_plan.yaml", confirmer="发明人")
    stamp = re.search(r"_(\d{14})$", root.name)
    version = _text(plan.get("draft_version")) or _text(plan.get("application_version"))
    stage = _STAGES.get(_text(package.support.get("stage")), "阶段未核")
    case_name = root.name[:stamp.start()] if stamp else root.name
    title = _text(plan.get("title")) or _text(plan.get("principal_claim")) or case_name
    return {"title": _short(title), "kind": kind, "design": design, "stage": "不适用" if design else stage,
            "version": _short(version) or (stamp[1] if stamp else "版本未标注"), "claims": package.claims,
            "issues": package.issues, "checks": package.checks, "notes": package.notes}
