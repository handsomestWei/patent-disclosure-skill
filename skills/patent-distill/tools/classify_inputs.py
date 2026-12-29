# -*- coding: utf-8 -*-
"""从本地文件判断文书角色和专利类型，并决定默认蒸哪些档。"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from distill_validate import evidence_from_inputs, expected_strength

_PUB_RE = re.compile(r"(?i)(?:CN|ZL)\s*(\d{7,12})\s*([ABCUYS])\d?")
_KIND = {"A": "invention", "B": "invention", "C": "invention", "U": "utility_model", "Y": "utility_model", "S": "design"}
_APPLICATION_PIECES = {"权利要求书", "说明书", "说明书摘要", "说明书附图"}
_SPEC_HEADINGS = ("技术领域", "背景技术", "发明内容", "附图说明", "具体实施方式", "说明书摘要")


def read_preview(path: Path, limit: int = 24000) -> str:
    return normalize_patent_text(_raw_text(path, max_pages=8))[:limit]


def _docx_text(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml")
    except (OSError, zipfile.BadZipFile, KeyError):
        return ""
    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError:
        return ""
    parts = [node.text or "" for node in root.iter() if node.text]
    return "\n".join(parts)


def _pdf_text(path: Path, *, max_pages: int | None = 8) -> str:
    try:
        head = path.read_bytes()[:5]
    except OSError:
        return ""
    if not head.startswith(b"%PDF"):
        return path.read_text(encoding="utf-8", errors="replace")
    try:
        from pypdf import PdfReader
    except ImportError:
        try:
            from PyPDF2 import PdfReader  # type: ignore
        except ImportError:
            return ""
    try:
        reader = PdfReader(str(path))
        pages = reader.pages if max_pages is None else reader.pages[:max_pages]
        return "\n".join((page.extract_text() or "") for page in pages)
    except Exception:
        return ""


def normalize_patent_text(text: str) -> str:
    """去掉汉字间空格、页眉页码，并把跨页切开的句子接回去。"""
    cleaned = text.replace("\u00a0", " ").replace("\u3000", " ")
    cleaned = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", cleaned)
    cleaned = re.sub(r"CN\s*(\d{6,12})\s*([A-Za-z])", r"CN\1\2", cleaned, flags=re.I)
    cleaned = re.sub(r"(?<=[，。；：、！？])\s+(?=[\u4e00-\u9fffA-Za-z0-9])", "", cleaned)
    header = re.compile(r"(权利要求书|说明书)\s*\d+\s*/\s*\d+\s*页")
    pub_only = re.compile(r"^CN\d{6,12}[A-Z]$", re.I)
    new_block = re.compile(r"^(\d+\.|\[\d+\]|技术领域|背景技术|发明内容|附图说明|具体实施方式|摘要)")
    sentence_end = ("。", "；", "！", "？", "：")
    lines: list[str] = []
    for line in cleaned.splitlines():
        line = header.sub("", line).strip()
        if not line or re.fullmatch(r"\d+", line) or pub_only.match(line):
            continue
        lines.append(line)
    if not lines:
        return ""
    merged = [lines[0]]
    for line in lines[1:]:
        prev = merged[-1]
        if new_block.match(line) or prev.endswith(sentence_end):
            merged.append(line)
        else:
            merged[-1] = prev + line
    return "\n".join(merged)


def _raw_text(path: Path, *, max_pages: int | None) -> str:
    suffix = path.suffix.lower()
    if suffix in {".md", ".txt", ".markdown"}:
        return path.read_text(encoding="utf-8", errors="replace")
    if suffix == ".docx":
        return _docx_text(path)
    if suffix == ".pdf":
        return _pdf_text(path, max_pages=max_pages)
    return path.read_text(encoding="utf-8", errors="replace")


def read_full_text(path: Path, limit: int = 400000) -> str:
    return normalize_patent_text(_raw_text(path, max_pages=None))[:limit]


def _kind_letter(text: str, name: str) -> str:
    grant = re.search(r"授权公告号\s*(CN\d{6,12}[A-Za-z])", text, re.I)
    if grant:
        return grant.group(1)[-1].upper()
    laid = re.search(r"申请公布号\s*(CN\d{6,12}[A-Za-z])", text, re.I)
    if laid:
        return laid.group(1)[-1].upper()
    named = _PUB_RE.search(name)
    if named:
        return named.group(2).upper()
    return ""


def _listed_pubs(text: str, name: str) -> dict[str, str]:
    grant = re.search(r"授权公告号\s*(CN\d{6,12}[A-Za-z])", text, re.I)
    laid = re.search(r"申请公布号\s*(CN\d{6,12}[A-Za-z])", text, re.I)
    named = _PUB_RE.search(name)
    pubs = {
        "grant_pub": grant.group(1).upper() if grant else "",
        "laid_open_pub": laid.group(1).upper() if laid else "",
    }
    if named and not pubs["grant_pub"] and named.group(2).upper() in {"B", "C", "U", "S"}:
        pubs["grant_pub"] = f"CN{named.group(1)}{named.group(2).upper()}"
    if named and not pubs["laid_open_pub"] and named.group(2).upper() == "A":
        pubs["laid_open_pub"] = f"CN{named.group(1)}{named.group(2).upper()}"
    return pubs


def _patent_type_of(text: str, name: str) -> tuple[str, str]:
    letter = _kind_letter(text, name)
    from_letter = _KIND.get(letter, "")
    from_words = ""
    if re.search(r"外观设计|外观专利", text):
        from_words = "design"
    elif re.search(r"实用新型", text):
        from_words = "utility_model"
    elif re.search(r"发明公布|发明授权|发明专利|发明交底|本发明", text):
        from_words = "invention"
    if from_letter and from_words and from_letter != from_words:
        return "", f"公开号种类码是{letter}，正文却写成另一类型"
    if from_letter:
        return from_letter, f"公开号种类码 {letter}"
    if from_words:
        return from_words, "正文类型词"
    return "", "未见专利类型"


def _scores(text: str, name: str = "") -> dict[str, int]:
    disclosure = 0
    application = 0
    publication = 0
    if re.search(r"技术交底书", text):
        disclosure += 3
    elif re.search(r"交底书", text):
        disclosure += 2
    if re.search(r"欲保护点|技术关键点", text):
        disclosure += 2
    if re.search(r"现有技术存在的缺点|本发明技术方案", text):
        disclosure += 2
    if re.search(r"(?m)^#{0,3}\s*权利要求书\s*$|^\s*权利要求书\s*$", text):
        application += 4
    elif "权利要求书" in text:
        application += 1
    if re.search(r"其特征在于", text):
        application += 2
    for heading in _SPEC_HEADINGS:
        if heading in text:
            application += 1
    stem = Path(name).stem if name else ""
    if stem in _APPLICATION_PIECES:
        application += 3
    if re.search(r"国家知识产权局", text):
        publication += 2
    if re.search(r"申请公布号|授权公告号|公开（公告）号|公开\(公告\)号", text):
        publication += 3
    if _PUB_RE.search(text):
        publication += 2
    return {"disclosure": disclosure, "application": application, "publication": publication}


def classify_file(path: Path) -> dict[str, str]:
    text = read_preview(path)
    name = path.name
    scores = _scores(text, name)
    if _PUB_RE.search(name) and scores["publication"] < 3:
        scores["publication"] += 3
    patent_type, type_reason = _patent_type_of(text + "\n" + name, name)
    role = ""
    reason = ""
    published = bool(re.search(r"申请公布号|授权公告号|公开（公告）号|公开\(公告\)号|国家知识产权局", text))
    if scores["publication"] >= 3 and scores["publication"] >= scores["disclosure"] and (
        scores["publication"] > scores["application"] or (published and scores["publication"] >= scores["application"])
    ):
        letter = _kind_letter(text, name)
        if letter in {"B", "C"}:
            role = "publication_b"
        elif letter == "A":
            role = "publication_a"
        elif re.search(r"授权公告号", text):
            role = "publication_b"
        elif re.search(r"申请公布号|发明公布", text):
            role = "publication_a"
        else:
            role = "publication"
        reason = "公开单行本著录"
    elif scores["disclosure"] >= 3 and scores["disclosure"] > scores["application"]:
        role = "disclosure"
        reason = "交底书结构"
    elif scores["application"] >= 3 and scores["application"] >= scores["disclosure"]:
        role = "application"
        reason = "权利要求或说明书结构"
    else:
        reason = "正文不足以判断文书"
    if not text.strip() and not role:
        reason = "读不到正文，且文件名也不足以判断"
    pubs = _listed_pubs(text, name)
    return {
        "path": path.as_posix(),
        "role": role,
        "patent_type": patent_type,
        "reason": reason if role else reason,
        "type_reason": type_reason,
        "grant_pub": pubs["grant_pub"],
        "laid_open_pub": pubs["laid_open_pub"],
    }


def _case_id(stem: str, used: set[str]) -> str:
    text = re.sub(r'[\\/:*?"<>|\s]+', "-", stem).strip(".-") or "case"
    base = text[:80]
    candidate = base
    number = 2
    while candidate in used:
        suffix = f"-{number}"
        candidate = f"{base[: 80 - len(suffix)]}{suffix}"
        number += 1
    used.add(candidate)
    return candidate


def _pub_digits(path: str) -> str:
    match = _PUB_RE.search(path)
    return match.group(1) if match else ""


def _shell(
    *,
    profile_id: str,
    patent_type: str,
    ownership: str,
    tracks: list[str],
    inputs: list[dict[str, str]],
    detected: list[dict[str, str]],
) -> dict[str, Any]:
    evidence = evidence_from_inputs(inputs)
    evidence["has_family"] = False
    grants = [str(item.get("grant_pub") or "") for item in detected if item.get("grant_pub")]
    laids = [str(item.get("laid_open_pub") or "") for item in detected if item.get("laid_open_pub")]
    evidence["grant_pub"] = grants[0] if grants else ""
    evidence["laid_open_pub"] = laids[0] if laids else ""
    roles = {str(item.get("role") or "") for item in inputs}
    evidence["pair_in_batch"] = "publication_a" in roles and "publication_b" in roles
    style_on = tracks == ["style"]
    strategy_on = tracks == ["strategy"]
    profile: dict[str, Any] = {
        "schema": "patent-distill",
        "version": 1,
        "profile_id": profile_id,
        "patent_type": patent_type,
        "ownership": ownership,
        "suggested_industry": "",
        "industry": "",
        "industry_confirmed": False,
        "samples_confirmed": False,
        "tracks": tracks,
        "inputs": inputs,
        "evidence": evidence,
        "style": {
            "enabled": style_on,
            "kinds": ["application"] if style_on else [],
            "status": "draft",
        },
        "strategy": {"enabled": strategy_on, "strength": "none", "status": "draft"},
        "detected": detected,
    }
    if strategy_on:
        profile["strategy"]["strength"] = expected_strength(profile)
    profile["strategy"]["callable"] = bool(strategy_on and profile["strategy"]["strength"] != "observe")
    return profile


def _application_groups(applications: list[dict[str, str]]) -> list[list[dict[str, str]]]:
    buckets: dict[str, list[dict[str, str]]] = {}
    groups: list[list[dict[str, str]]] = []
    for application in applications:
        stem = Path(application["path"]).stem
        parent = str(Path(application["path"]).parent)
        if stem in _APPLICATION_PIECES:
            buckets.setdefault(parent or stem, []).append(application)
        else:
            groups.append([application])
    groups.extend(buckets.values())
    return groups


def _group_case_id(group: list[dict[str, str]], used: set[str]) -> str:
    first = Path(group[0]["path"])
    if len(group) > 1 or first.stem in _APPLICATION_PIECES:
        parent_name = first.parent.name.strip()
        if parent_name and parent_name not in {".", ""}:
            return _case_id(parent_name, used)
    return _case_id(first.stem, used)


def _attach_disclosure(
    group: list[dict[str, str]],
    disclosures: list[dict[str, str]],
    used_disclosures: set[str],
    *,
    sole_pair: bool,
) -> list[dict[str, str]]:
    match = None
    for application in group:
        app_stem = Path(application["path"]).stem
        match = next(
            (
                item
                for item in disclosures
                if item["path"] not in used_disclosures
                and (
                    Path(item["path"]).stem == app_stem
                    or app_stem in Path(item["path"]).stem
                    or Path(item["path"]).stem in app_stem
                )
            ),
            None,
        )
        if match is not None:
            break
    if match is None and sole_pair and disclosures and disclosures[0]["path"] not in used_disclosures:
        match = disclosures[0]
    if match is None:
        return []
    used_disclosures.add(match["path"])
    return [match]


def group_cases(files: list[dict[str, str]]) -> list[dict[str, Any]]:
    applications = [item for item in files if item.get("role") == "application"]
    disclosures = [item for item in files if item.get("role") == "disclosure"]
    publications = [item for item in files if str(item.get("role") or "").startswith("publication")]
    used_disclosures: set[str] = set()
    used_ids: set[str] = set()
    cases: list[dict[str, Any]] = []
    app_groups = _application_groups(applications)
    sole_pair = len(app_groups) == 1 and len(disclosures) == 1
    for group in app_groups:
        attached = _attach_disclosure(group, disclosures, used_disclosures, sole_pair=sole_pair)
        cases.append(
            {
                "case_id": _group_case_id(group, used_ids),
                "files": [*group, *attached],
                "kind": "application",
            }
        )
    grouped: dict[str, list[dict[str, str]]] = {}
    for item in publications:
        key = _pub_digits(item["path"]) or Path(item["path"]).stem
        grouped.setdefault(key, []).append(item)
    for key, group in grouped.items():
        cases.append({"case_id": _case_id(key, used_ids), "files": group, "kind": "publication"})
    return cases


def plan_batch(
    files: list[dict[str, str]],
    *,
    batch_id: str,
    ownership: str,
) -> dict[str, Any]:
    asks: list[str] = []
    usable = [item for item in files if item.get("role")]
    if len(usable) != len(files):
        missing = [item["path"] for item in files if not item.get("role")]
        asks.append("role " + "、".join(missing))
    types = {item["patent_type"] for item in usable if item.get("patent_type")}
    if len(types) == 1:
        agreed = next(iter(types))
        for item in usable:
            if not item.get("patent_type"):
                item["patent_type"] = agreed
                item["type_reason"] = "同批其他文件"
        types = {agreed}
    if len(types) > 1:
        asks.append("patent_type 材料分属不同类型，请拆开")
    if usable and not types:
        asks.append("patent_type " + "、".join(item["path"] for item in usable))
    patent_type = next(iter(types)) if len(types) == 1 else ""
    publications = [item for item in usable if str(item.get("role") or "").startswith("publication")]
    applications = [item for item in usable if item.get("role") == "application"]
    pub_ownership = ownership if ownership in {"own", "third_party"} else "third_party"
    if asks or not patent_type:
        return {"asks": asks, "patent_type": patent_type, "style": None, "cases": []}
    cases_in = group_cases(usable)
    case_profiles = []
    for case in cases_in:
        case_ownership = "own" if case["kind"] == "application" else pub_ownership
        case_profiles.append(
            _shell(
                profile_id=case["case_id"],
                patent_type=patent_type,
                ownership=case_ownership,
                tracks=["strategy"],
                inputs=[{"role": item["role"], "path": item["path"]} for item in case["files"]],
                detected=case["files"],
            )
        )
    style = None
    if applications:
        style = _shell(
            profile_id=batch_id,
            patent_type=patent_type,
            ownership="own",
            tracks=["style"],
            inputs=[{"role": "application", "path": item["path"]} for item in applications],
            detected=applications,
        )
    if style is None and not case_profiles:
        asks.append("文风收录申请文件；思路按案件收录申请文件或公开文本")
    return {"asks": asks, "patent_type": patent_type, "style": style, "cases": case_profiles}


ROLES = ("disclosure", "application", "publication", "publication_a", "publication_b")


def parse_role_args(values: list[str]) -> tuple[list[tuple[str, str]], str]:
    """``--role 路径=角色`` → ``[(路径, 角色), ...]``，保持命令行先后顺序；写法不对时第二项是报错文案。

    路径原样保留（可以含等号、空格），只按最后一个等号切出角色。
    """
    roles: list[tuple[str, str]] = []
    for raw in values:
        path, sep, role = str(raw or "").rpartition("=")
        role = role.strip().lower()
        if not sep or not path or not role:
            return [], f"--role 写法为 路径=角色，收到：{shown_path(str(raw or ''))}"
        if role not in ROLES:
            return [], f"未知角色 {shown_path(role)}（可选 {' / '.join(ROLES)}）"
        roles.append((path, role))
    return roles, ""


def _is_real_file(path: str) -> bool:
    """角色回答必须指向普通文件，且不能靠折叠无效的目录部分命中。"""
    import os

    if os.name == "nt":
        # Win32 在访问文件前就会折叠尾部的 /. 和中途的 ..。
        # 先保留原始末段，再逐个检查被 .. 消去的目录；合法的 sub/../ 仍可作答。
        if os.path.basename(path) in ("", ".", ".."):
            return False
        for parent in Path(path).parents:
            if parent.name == ".." and not parent.parent.is_dir():
                return False
    return os.path.isfile(path)


def _same_file(left: str, right: str) -> bool:
    """两种写法是否指向同一个已存在的文件，由操作系统判定（同 inode）。

    不做词法折叠：借不存在的目录、普通文件或悬空链接写出的 ``..`` 路径不算批内文件。
    """
    import os

    try:
        return os.path.samefile(left, right)
    except (OSError, ValueError):
        # 不存在的路径、非目录穿越、循环符号链接等都不算同一个文件
        return False


def _given_spellings(files: list[dict[str, str]], spellings: list[str] | None) -> list[str]:
    """每个条目在命令行里的原始写法；没给时用档案里的路径。"""
    if spellings is not None:
        return list(spellings)
    return [item["path"] for item in files]


def _role_hits(raw_path: str, files: list[dict[str, str]], given: list[str]) -> list[int]:
    """``--role`` 的路径对得上的条目序号：原始写法一模一样的优先，对不上再看是不是同一个文件。

    ``Path("x.md")``、``Path("./x.md")``、``Path("x.md/.")`` 是同一个路径，但命令行里是三种写法；
    条目的 ``path`` 只存了规范化之后的那一种。所以精确对号只认命令行里的原始写法。
    """
    exact = [index for index, spelling in enumerate(given) if spelling == raw_path]
    if exact:
        return exact
    return [index for index, item in enumerate(files) if _same_file(raw_path, item["path"])]


def _breaks_line(ch: str) -> bool:
    """原样放进提示会出问题的字符：ASCII 与 C1 控制字符、Unicode 的行分隔符和段分隔符、
    没法按 UTF-8 输出的代理码点（文件名里不是 UTF-8 的字节会以这种码点出现）。"""
    code = ord(ch)
    return code < 32 or 127 <= code < 160 or code in (0x2028, 0x2029) or 0xD800 <= code <= 0xDFFF


def _one_line(text: str) -> bool:
    """能不能原样放进一行提示：不含会分行或没法原样输出的字符。"""
    return not any(_breaks_line(ch) for ch in text)


def shown_path(text: str) -> str:
    """提示里展示路径用的写法：看不见的字符换成转义序列，保证提示始终是一行、也不夹带终端控制字符。

    各种空格（含不换行空格、全角空格）是文件名的正常部分，原样保留。
    """
    import unicodedata

    return "".join(ch if ch.isprintable() or unicodedata.category(ch) == "Zs" else repr(ch)[1:-1] for ch in text)


def _unaskable_reason(files: list[dict[str, str]], given: list[str], index: int) -> str:
    """第 ``index`` 个无角色条目发不出角色追问的原因；能问返回空串。

    追问只按命令行原样写法问，照着抄下来的回答要能落到这一个条目，所以原样写法必须
    能原样放进一行提示、操作系统按原样认得出、并且批内只有这一个条目这么写。
    """
    spelling = given[index]
    if not _one_line(spelling):
        return (
            f"文件名里有换行、制表符等控制字符，或有没法按 UTF-8 显示的字节，提示里没法原样问："
            f"{shown_path(spelling)}，请改名后重跑"
        )
    if not _is_real_file(spelling):
        return f"路径写法无效，--role 没法照原样作答：{shown_path(spelling)}，请改成 {shown_path(files[index]['path'])} 再跑"
    if _role_hits(spelling, files, given) != [index]:
        return f"同一文件传了两次：{shown_path(files[index]['path'])}，--role 不知该落到哪一个，请只保留一个"
    return ""


def _read_text(path: str) -> str:
    """与分类时相同的正文预览；读不到或解不开都返回空串。"""
    try:
        return read_preview(Path(path))
    except Exception:  # 权限、路径过长、DOCX 压缩流损坏等
        return ""


# 分类认出种类码时，_patent_type_of 会把字母写进 type_reason
_KIND_REASON = re.compile(r"公开号种类码(?:是)?\s*([A-Z])")


def _kind_of(item: dict[str, str]) -> tuple[str, str]:
    """``(公开号种类码, 对应的专利类型)``：取分类那一次的结果，不重读文件。

    重读会在读取失败时丢掉已经认出的码，让人工指定的类型绕过保护，所以只读分类结果。
    """
    match = _KIND_REASON.search(str(item.get("type_reason") or ""))
    letter = match.group(1) if match else ""
    return letter, _KIND.get(letter, "")


def kinds_of(files: list[dict[str, str]]) -> list[tuple[str, str]]:
    """``files`` 每一项的种类码；要在人工回答改写 ``type_reason`` 之前调用。"""
    return [_kind_of(item) for item in files]


def apply_answers(
    files: list[dict[str, str]],
    *,
    roles: list[tuple[str, str]] | None = None,
    patent_type: str = "",
    spellings: list[str] | None = None,
) -> list[str]:
    """把用户对 ``DISTILL_ASK`` 的回答写回分类结果；人工指定优先于自动判断。

    ``spellings`` 是命令行里各文件的原样写法；``--role`` 的路径与它一模一样时指向明确。
    角色按命令行顺序匹配到批内文件，同一条输入只能有一个角色；「原判」只记自动判断的结果。
    要改角色的文件必须读得到正文；与原判一致的确认不需要。专利类型在没有判出、或只凭正文类型词判出时改写；
    工具认得出的公开号种类码对应的类型与指定不一致时不改，改为报错（类型不同应拆成两个档案）。
    """
    errors: list[str] = []
    given = _given_spellings(files, spellings)
    picked: dict[int, str] = {}
    for raw_path, role in roles or []:
        if not _is_real_file(raw_path):
            # 系统按原样打不开的写法（普通文件后面加 / 或 /. 等）不算批内文件
            errors.append(f"--role 指向的文件不在本批输入里：{shown_path(raw_path)}")
            continue
        hits = _role_hits(raw_path, files, given)
        if not hits:
            errors.append(f"--role 指向的文件不在本批输入里：{shown_path(raw_path)}")
            continue
        if len(hits) > 1:
            # 用别名同时对上多个条目：只是确认原判时不用改任何东西；要改判就说不清落到哪一个
            if any(str(files[i].get("role") or "") != role for i in hits):
                errors.append(
                    f"同一文件传了两次：{shown_path(files[hits[0]]['path'])}，--role {role} 不知道该落到哪一个，请只保留一个"
                )
            continue
        # 写法与某一个条目一模一样时指向明确，就是它，哪怕它与别的条目是同一个文件
        index = hits[0]
        if index in picked and picked[index] != role:
            errors.append(f"同一文件给了不同角色：{shown_path(files[index]['path'])}（{picked[index]} 与 {role}）")
            continue
        picked[index] = role
    for index, role in picked.items():
        item = files[index]
        auto_role = str(item.get("role") or "")
        if auto_role == role:
            continue  # 与原判一致，只是确认，不要求正文可读
        if not _read_text(item["path"]).strip():
            errors.append(f"读不到正文，不能靠人工指定角色建档：{shown_path(item['path'])}，请换成可读的文件")
            continue
        item["role"] = role
        item["reason"] = "人工指定" if not auto_role else f"人工指定（原判 {auto_role}）"
    if patent_type:
        for item in files:
            detected = str(item.get("patent_type") or "")
            if detected == patent_type:
                continue
            letter, kind_type = _kind_of(item)
            if kind_type and kind_type != patent_type:
                errors.append(
                    f"{shown_path(item['path'])} 的公开号种类码是 {letter}（{kind_type}），"
                    f"与 --patent-type {patent_type} 不一致；类型不同的材料请拆成两个档案"
                )
                continue
            item["patent_type"] = patent_type
            item["type_reason"] = "人工指定" if not detected else f"人工指定（原判 {detected}）"
    return errors


def triage_manual_asks(
    files: list[dict[str, str]],
    planned: dict[str, Any],
    kinds: list[tuple[str, str]],
    spellings: list[str] | None = None,
) -> tuple[list[str], list[str]]:
    """带回答重跑时，把 ``plan_batch`` 的 ``asks`` 分成 ``(还能用参数关掉的追问, 参数答不了的错误)``。

    退出码 3 只留给确实答得上的追问，所以逐项核对可答前提，不看提示文字：
    - 缺角色：无角色的文件要读得到正文，并且能按命令行原样写法问出来、照抄作答只落到它一个。
      否则直接报错：读不到正文、同一种写法传两次、写法系统打不开（普通文件后面加 / 或 /.）、文件名含换行。
    - 缺类型：全部可用文件都没有类型时才追问；分类认出的种类码不止一种时，任何 ``--patent-type`` 都会被拒。
    - 只有交底：类型怎么答都建不了档，「缺申请文件或公开文本」是报错。
    - 类型不止一种：「请拆开」是报错；还有角色没答时先只追问角色。
    提示是一行一条记录：路径里有控制字符时不追问（角色回答要照抄路径），报错文字里把控制字符转成转义序列。
    """
    given = _given_spellings(files, spellings)
    missing = [index for index, item in enumerate(files) if not item.get("role")]
    unanswerable: list[str] = []
    spellable: dict[int, str] = {}
    for index in missing:
        path = files[index]["path"]
        if not _read_text(path).strip():
            unanswerable.append(f"读不到正文，不能靠人工指定角色建档：{shown_path(path)}，请换成可读的文件")
            continue
        reason = _unaskable_reason(files, given, index)
        if reason:
            unanswerable.append(reason)
        else:
            spellable[index] = given[index]
    if unanswerable:
        return [], unanswerable

    pending: list[str] = []
    if missing:
        pending.append("role " + "、".join(spellable[index] for index in missing))
    usable = [item for item in files if item.get("role")]
    types = {item["patent_type"] for item in usable if item.get("patent_type")}
    if usable and not types:
        if not missing and all(item.get("role") == "disclosure" for item in usable):
            # 只有交底：类型怎么答都建不了档
            return [], ["文风收录申请文件；思路按案件收录申请文件或公开文本"]
        kind_types = sorted({kind for _, kind in kinds if kind})
        if len(kind_types) > 1:
            if not pending:
                return [], [
                    f"公开号种类码不止一种（{' / '.join(kind_types)}），任何 --patent-type 都会被拒，请拆成两个档案"
                ]
        else:
            pending.append("patent_type " + "、".join(shown_path(item["path"]) for item in usable))
    if pending:
        return pending, []
    return [], list(planned.get("asks") or [])
