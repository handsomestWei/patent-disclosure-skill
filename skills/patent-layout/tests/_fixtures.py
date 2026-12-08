# -*- coding: utf-8 -*-
"""测试共用的底稿：prompts 里贯穿的案例、tests/fixtures 里的完整底稿、以及把它改成「核心已授权」起点。"""
from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

import yaml

PKG = Path(__file__).resolve().parents[1]
TOOLS = PKG / "tools"
FIXTURES = PKG / "tests" / "fixtures"
KEYS = ("decompose", "design_around", "matrix", "family", "scorecard")


def prompt_yaml(name: str) -> list[dict[str, Any]]:
    text = (PKG / "prompts" / name).read_text(encoding="utf-8")
    return [yaml.safe_load(b) for b in re.findall(r"```yaml\n(.*?)```", text, re.S)]


def running_example() -> dict[str, Any]:
    """prompts 里贯穿的同一个案例（快拆滤芯座），五份底稿。"""
    return {
        "decompose": prompt_yaml("decompose.md")[0],
        "design_around": prompt_yaml("design_around.md")[0],
        "matrix": prompt_yaml("matrix.md")[0],
        "family": prompt_yaml("plan.md")[0],
        "scorecard": prompt_yaml("score.md")[0],
    }


def lamp_example() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in KEYS:
        path = FIXTURES / f"{key}.yaml"
        out[key] = yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return out


def as_granted(bundle: dict[str, Any]) -> dict[str, Any]:
    """改成「核心已授权」起点：核心标 existing、本轮不重写，外围照旧。"""
    out = copy.deepcopy(bundle)
    fam = out["family"]
    fam["source_kind"] = "patent"
    fam["source_disclosure"] = "outputs/patent_reader/CN210000009B/CN210000009B.md"
    fam["filing_note"] = "核心已授权：外围宜尽快提交，越晚越容易被核心的公开文本挡住。"
    for node in fam["nodes"]:
        if node.get("role") == "core":
            node["existing"] = True
            for key in ("slim", "slim_note", "batch"):
                node.pop(key, None)
    return out


def without_filing_note(bundle: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(bundle)
    out["family"].pop("filing_note", None)
    return out


def write_bundle(root: Path, bundle: dict[str, Any]) -> Path:
    d = root / "fence"
    d.mkdir(parents=True, exist_ok=True)
    for key, doc in bundle.items():
        if doc:
            (d / f"{key}.yaml").write_text(
                yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8"
            )
    return d
