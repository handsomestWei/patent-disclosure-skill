"""按案卷声明的材料和有向依赖计算影响；不读写交底或申请包的状态。"""
from __future__ import annotations

import hashlib
import json
import re
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value) and value.strip() == value


def _check_id(key: str, case_id: str) -> None:
    if not _text(key) or any(c.isspace() for c in key):
        raise ValueError(f"无效追踪 id: {key!r}")
    if ":" in key:
        parts = key.split(":")
        if (len(parts) < 3 or parts[0] != case_id or not all(parts)
                or parts[2].lower() in ("unspecified", "unknown")):
            raise ValueError(f"qualified_id 缺少本案标识、角色或明确版本: {key}")


def _order(spec: dict, case_id: str) -> list[str]:
    if not isinstance(spec, dict) or set(spec) - {"materials", "records", "retired"}:
        raise ValueError("material_tracking 仅接受 materials、records 和 retired")
    sources, records = spec.get("materials"), spec.get("records")
    if not isinstance(sources, dict) or not sources or not isinstance(records, dict):
        raise ValueError("materials 须为非空映射，records 须为映射")
    retired = spec.get("retired", [])
    if not isinstance(retired, list) or not all(_text(k) for k in retired):
        raise ValueError("retired 须为 id 列表")
    if sources.keys() & records.keys() or set(retired) & (sources.keys() | records.keys()):
        raise ValueError("材料、记录和已退役 id 不得冲突")
    for key, source in sources.items():
        _check_id(key, case_id)
        if (not isinstance(source, dict) or set(source) - {"path", "version", "pointer"}
                or not _text(source.get("path"))):
            raise ValueError(f"{key} 需要材料 path，另可声明 version、pointer")
        if "pointer" in source and not (_text(source["pointer"]) and source["pointer"].startswith("/")):
            raise ValueError(f"{key} 的 JSON pointer 须以 / 开头")
    graph = {}
    for key, record in records.items():
        _check_id(key, case_id)
        if not isinstance(record, dict) or set(record) != {"kind", "depends_on"} or not _text(record["kind"]):
            raise ValueError(f"{key} 需要 kind 和 depends_on")
        deps = record["depends_on"]
        if not isinstance(deps, list) or not deps or not all(_text(k) for k in deps):
            raise ValueError(f"{key} 需要非空依赖列表")
        for dep in deps:
            _check_id(dep, case_id)
        graph[key] = deps
    try:
        return [key for key in TopologicalSorter(graph).static_order() if key in records]
    except CycleError as exc:
        raise ValueError(f"材料追踪依赖成环: {exc.args[1]}") from exc


def _unique_object(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("JSON 键不唯一")
        result[key] = value
    return result


def _value_digest(raw: bytes, pointer: str) -> str:
    value = json.loads(raw, object_pairs_hook=_unique_object)
    for part in pointer[1:].split("/"):
        if re.search(r"~(?![01])", part):
            raise ValueError("无效 JSON pointer")
        key = part.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list) and re.fullmatch(r"0|[1-9][0-9]*", key):
            value = value[int(key)]
        elif isinstance(value, dict):
            value = value[key]
        else:
            raise ValueError("无对应字段")
    if value is None or value in ([], {}) or isinstance(value, str) and not value.strip():
        raise ValueError("空字段")
    encoded = json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def observe(sources: dict, base: Path) -> dict:
    """同文件的多个参数使用同一份文件字节；不把原文写入案卷。"""
    files = {}
    observed = {}
    for key, source in sources.items():
        path = base / source["path"]
        row = observed[key] = {}
        if path not in files:
            try:
                raw = path.read_bytes() if path.is_file() else b""
                files[path] = (raw, hashlib.sha256(raw).hexdigest())
            except (OSError, ValueError):
                files[path] = (b"", "")
        raw, digest = files[path]
        if not raw.strip():
            row["error"] = "材料缺失、不可读或空白"
            continue
        row["sha256"] = digest
        if "pointer" in source:
            try:
                row["value_sha256"] = _value_digest(raw, source["pointer"])
            except (KeyError, IndexError, ValueError, RecursionError):
                row["error"] = "JSON 字段缺失、为空或不确定"
        version = source.get("version")
        if not _text(version) or version.lower() in {"unspecified", "unknown", "待确认", "未知"}:
            row["error"] = "材料版本未明确"
        elif ":" in key and key.split(":")[2] != version:
            row["error"] = "材料版本与 qualified_id 不一致"
    return observed


def _impact(spec: dict, observed: dict, previous: dict, order: list[str], reviewed: set[str]) -> dict:
    sources, records = spec["materials"], spec["records"]
    old = previous.get("spec", {"materials": {}, "records": {}})
    for section in ("materials", "records"):
        lost = old[section].keys() - spec[section].keys() - set(spec.get("retired", []))
        if lost:
            raise ValueError(f"不能静默删除 {sorted(lost)}；有意撤下须显式列入 retired")

    changed = []
    unknown = {k: row["error"] for k, row in observed.items() if "error" in row}
    for key, source in sources.items():
        field = "value_sha256" if "pointer" in source else "sha256"
        before = previous.get("observed", {}).get(key, {})
        if previous and (old["materials"].get(key) != source
                         or before.get(field) != observed[key].get(field)
                         or before.get("error") != observed[key].get("error")):
            changed.append(key)

    pending = {}
    used = set()
    dirty = set(changed)
    for key in order:
        record = records[key]
        deps = record["depends_on"]
        used.update(deps)
        missing = [
            dep for dep in deps
            if dep in unknown or (dep not in sources and dep not in records)
            or pending.get(dep, {}).get("status") == "unknown"
        ]
        affected = [dep for dep in deps if dep in dirty]
        prior = previous.get("pending", {}).get(key)
        earlier = old["records"].get(key)
        if (not earlier or earlier["kind"] != record["kind"]
                or set(earlier["depends_on"]) != set(deps) or affected):
            dirty.add(key)
        if key in reviewed:
            if missing or affected or any(dep in pending for dep in deps) or not prior:
                raise ValueError(f"{key} 未待复核、依据不确定或上游尚未复核")
        elif missing:
            pending[key] = {"status": "unknown", "causes": missing}
        elif key not in old["records"]:
            pending[key] = {"status": "unconfirmed", "causes": deps}
        elif key in dirty:
            pending[key] = {"status": "needs_review", "causes": affected or deps}
        elif prior:
            # 文件恢复或上游已复核，也不能自动恢复下游的历史结论。
            pending[key] = {**prior, "status": "needs_review" if prior["status"] == "unknown" else prior["status"]}
    for key in sources.keys() - used:
        unknown.setdefault(key, "未声明下游依赖")
    return {"changed": changed, "unknown": unknown, "pending": pending}


def check_history(data: dict) -> None:
    """重放历史，防止清空 pending 或只改最后一份声明便伪装已复核。"""
    if "material_tracking" not in data and "impact_history" not in data:
        return
    _order(data.get("material_tracking"), data["case_id"])
    history = data.get("impact_history", [])
    if not isinstance(history, list):
        raise ValueError("impact_history 须为列表")
    previous = {}
    for event in history:
        if not _text(event["at"]) or not str(event["round"]).isdigit():
            raise ValueError("影响历史缺少时间或轮次")
        spec, observed = event["spec"], event["observed"]
        order = _order(spec, data["case_id"])
        if observed.keys() != spec["materials"].keys():
            raise ValueError("材料快照不完整")
        for key, row in observed.items():
            if "error" not in row:
                fields = ["sha256"] + (["value_sha256"] if "pointer" in spec["materials"][key] else [])
                if not all(re.fullmatch("[a-f0-9]{64}", row.get(f, "")) for f in fields):
                    raise ValueError(f"{key} 的材料摘要无效")
        review = event.get("review", {})
        ids = set(review.get("ids", []))
        if review and (not ids or not ids <= spec["records"].keys() or not _text(review.get("path"))
                       or not re.fullmatch("[a-f0-9]{64}", review.get("sha256", ""))
                       or spec != previous.get("spec") or observed != previous.get("observed")):
            raise ValueError("复核记录缺少依据或未对应同一快照")
        expected = _impact(spec, observed, previous, order, ids)
        if any(event[k] != v for k, v in expected.items()):
            raise ValueError("影响历史与声明、摘要或复核记录不一致")
        previous = event


def scan(data: dict, base: Path, *, reviewed: tuple[str, ...] = (), evidence: str = "") -> dict | None:
    """返回要追加的事件；完全相同的重复扫描不写入。调用前须校验历史。"""
    spec = data["material_tracking"]
    order = _order(spec, data["case_id"])
    observed = observe(spec["materials"], base)
    previous = (data.get("impact_history") or [{}])[-1]
    same = spec == previous.get("spec") and observed == previous.get("observed")
    if bool(reviewed) != bool(evidence):
        raise ValueError("--reviewed 和 --evidence 须同时提供")
    event = {"spec": spec, "observed": observed}
    if reviewed:
        if not same:
            raise ValueError("须先扫描并核对当前材料快照，再登记复核")
        if not set(reviewed) <= spec["records"].keys():
            raise ValueError("待复核 id 不在本案声明中")
        proof = observe({"proof": {"path": evidence, "version": "review"}}, base)["proof"]
        if "error" in proof:
            raise ValueError("复核依据缺失、不可读或空白")
        event["review"] = {"ids": list(reviewed), "path": evidence, "sha256": proof["sha256"]}
    elif same:
        return None
    event.update(_impact(spec, observed, previous, order, set(reviewed)))
    return event


def unresolved(event: dict) -> bool:
    return bool(event["pending"] or event["unknown"])
