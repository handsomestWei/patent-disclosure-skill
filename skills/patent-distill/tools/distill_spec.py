# -*- coding: utf-8 -*-
"""读取 references/contract.yaml。"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_CONTRACT = Path(__file__).resolve().parents[1] / "references" / "contract.yaml"


@lru_cache(maxsize=1)
def load_contract() -> dict[str, Any]:
    data = yaml.safe_load(_CONTRACT.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError("contract.yaml 须为对象")
    return data


def choice(name: str) -> set[str]:
    raw = load_contract()[name]
    if not isinstance(raw, list):
        raise ValueError(f"contract.{name} 须为列表")
    return {str(item) for item in raw}


def _str_map(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    return {str(key): str(value) for key, value in raw.items()}


def zh_group(name: str) -> dict[str, str]:
    """合同 zh.<name>：一组机读键 → 中文。"""
    return _str_map((load_contract().get("zh") or {}).get(name))


def zh_all() -> dict[str, str]:
    """全部显示用中文，后写的组覆盖先写的组（如同名 none）。"""
    zh = load_contract().get("zh") or {}
    out: dict[str, str] = {}
    if not isinstance(zh, dict):
        return out
    for mapping in zh.values():
        out.update(_str_map(mapping))
    return out


def zh_fields() -> dict[str, dict[str, str]]:
    """playbook 字段名 → 中文，按 claims/spec/disclosure/layout/apply 分组。"""
    raw = load_contract().get("zh_field") or {}
    if not isinstance(raw, dict):
        return {}
    return {str(group): _str_map(mapping) for group, mapping in raw.items()}
