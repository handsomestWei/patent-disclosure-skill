# -*- coding: utf-8 -*-
"""读入本地文件，合并申请文风，并按案件拆开思路档案。"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from classify_inputs import (
    apply_answers,
    classify_file,
    kinds_of,
    parse_role_args,
    plan_batch,
    read_full_text,
    shown_path,
    triage_manual_asks,
)
from distill_paths import default_output_root, normalize_profile_id
from init_distill import empty_playbook, init_profile
from stdio_utf8 import ensure_utf8_stdio


def _suggest_id(paths: list[Path]) -> str:
    stem = re.sub(r'[\\/:*?"<>|\s]+', "-", paths[0].stem).strip(".-")
    return (stem or "distill")[:80]


def _dump(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _expand_profile_id_prefix(tokens: list[str]) -> list[str]:
    """``--p``、``--p=值`` 原是 ``--profile-id`` 的唯一缩写；新增 ``--patent-type`` 后 argparse 会判成歧义，先还原。

    参数结束符 ``--`` 之后都是文件名，不再改写。
    """
    out: list[str] = []
    for token in tokens:
        if token == "--":
            return out + tokens[len(out):]
        if token == "--p":
            out.append("--profile-id")
        elif token.startswith("--p="):
            out.append("--profile-id" + token[3:])
        else:
            out.append(token)
    return out


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="按文件自动判断并新建蒸馏档案")
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--profile-id", default="")
    parser.add_argument("--ownership", default="", choices=["", "own", "third_party"])
    parser.add_argument("--out-root", default="")
    parser.add_argument("--force", action="store_true")
    parser.add_argument(
        "--role",
        action="append",
        default=[],
        metavar="路径=角色",
        help="人工指定文书角色，用来回答 DISTILL_ASK 的 role；可重复，同一条输入只能给一个角色。"
        " 按最后一个等号切分，路径含空格时整体加引号，以 - 开头时写成 --role=-名=角色。"
        " 角色：disclosure / application / publication / publication_a / publication_b",
    )
    parser.add_argument(
        "--patent-type",
        default="",
        choices=["invention", "utility_model", "design"],
        help="人工指定本批专利类型，用来回答 DISTILL_ASK 的 patent_type",
    )
    tokens = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(_expand_profile_id_prefix(tokens))
    roles, role_error = parse_role_args(args.role)
    if role_error:
        print(f"DISTILL_ERROR: {role_error}", file=sys.stderr)
        return 2
    files = []
    spellings = []  # 命令行里各文件的原样写法，--role 按它对号
    for raw in args.paths:
        path = Path(raw)
        try:
            if not path.is_file():
                print(f"DISTILL_ERROR: 文件不存在: {shown_path(raw)}", file=sys.stderr)
                return 2
            files.append(classify_file(path))
            spellings.append(raw)
        except Exception as exc:  # 输入阶段的任何异常：读不了、解不开、文件名过长
            if not (roles or args.patent_type):
                raise  # 不带回答时保持原样
            print(f"DISTILL_ERROR: 读不到文件 {shown_path(raw)}：{shown_path(str(exc))}", file=sys.stderr)
            return 2
    # 种类码取分类那一次的结果，要在人工回答改写 type_reason 之前
    kinds = kinds_of(files)
    answer_errors = apply_answers(files, roles=roles, patent_type=args.patent_type, spellings=spellings)
    for err in answer_errors:
        print(f"DISTILL_ERROR: {err}", file=sys.stderr)
    if answer_errors:
        return 2
    batch_id = args.profile_id.strip() or _suggest_id([Path(item) for item in args.paths])
    try:
        batch_id = normalize_profile_id(batch_id)
    except ValueError as exc:
        print(f"DISTILL_ERROR: {exc}", file=sys.stderr)
        return 2
    planned = plan_batch(files, batch_id=batch_id, ownership=args.ownership)
    for item in files:
        type_note = str(item.get("type_reason") or "")
        suffix = f"；专利类型：{type_note}" if type_note.startswith("人工指定") else ""
        # 人工路径的提示一行一条记录：文件名里的控制字符换成转义序列；不带回答时保持原样
        shown = shown_path(item["path"]) if (roles or args.patent_type) else item["path"]
        print(
            f"DISTILL_ROLE: {shown} {item['role'] or '-'} "
            f"{item['patent_type'] or '-'} {item['reason']}{suffix}"
        )
    if planned["asks"]:
        if roles or args.patent_type:
            pending, block_errors = triage_manual_asks(files, planned, kinds, spellings)
            if block_errors or not pending:
                # 参数答不了的提示：拆批、缺申请文件或公开文本等
                for err in block_errors or planned["asks"]:
                    print(f"DISTILL_ERROR: {err}", file=sys.stderr)
                return 2
            for ask in pending:
                print(f"DISTILL_ASK: {ask}", file=sys.stderr)
            return 3
        for ask in planned["asks"]:
            print(f"DISTILL_ASK: {ask}", file=sys.stderr)
        return 3
    root = Path(args.out_root) if args.out_root else default_output_root()
    style = planned["style"]
    try:
        if style is not None:
            batch_dir = init_profile(
                profile_id=batch_id,
                patent_type=style["patent_type"],
                ownership="own",
                tracks=["style"],
                root=root,
                force=args.force,
            )
            _dump(batch_dir / "profile.yaml", style)
        else:
            batch_dir = root / batch_id
            if batch_dir.exists() and any(batch_dir.iterdir()) and not args.force:
                raise FileExistsError(f"档案已存在: {batch_dir}")
            batch_dir.mkdir(parents=True, exist_ok=True)
        case_rows = []
        for case in planned["cases"]:
            case_dir = init_profile(
                profile_id=case["profile_id"],
                patent_type=case["patent_type"],
                ownership=case["ownership"],
                tracks=["strategy"],
                root=batch_dir / "cases",
                force=args.force,
            )
            _dump(case_dir / "profile.yaml", case)
            playbook = case_dir / "playbook.yaml"
            if case["strategy"].get("callable") is True:
                _dump(playbook, empty_playbook(case))
            elif playbook.is_file():
                playbook.unlink()
            parts = []
            for item in case.get("inputs") or []:
                source = str(item.get("path") or "")
                if source and Path(source).is_file():
                    parts.append(read_full_text(Path(source)))
            if parts:
                (case_dir / "全文.txt").write_text("\n\n".join(parts), encoding="utf-8")
            laid = str((case.get("evidence") or {}).get("laid_open_pub") or "")
            grant = str((case.get("evidence") or {}).get("grant_pub") or "")
            if laid and grant and not (case.get("evidence") or {}).get("pair_in_batch"):
                print(f"DISTILL_NOTE: 扉页同时有 {laid} 与 {grant}，本批只有其中一份，时间轴不比较两稿")
            case_rows.append({"case_id": case["profile_id"], "dir": f"cases/{case['profile_id']}"})
            print(f"DISTILL_CASE: {case['profile_id']} {case_dir.as_posix()}")
    except (ValueError, FileExistsError) as exc:
        print(f"DISTILL_ERROR: {exc}", file=sys.stderr)
        return 2
    _dump(
        batch_dir / "batch.yaml",
        {
            "schema": "patent-distill-batch",
            "version": 1,
            "batch_id": batch_id,
            "patent_type": planned["patent_type"],
            "style_dir": "." if style is not None else "",
            "cases": case_rows,
        },
    )
    print(f"DISTILL_TYPE: {planned['patent_type']}")
    if style is not None:
        print("DISTILL_STYLE: " + batch_dir.as_posix())
    print(f"DISTILL_DIR: {batch_dir.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
