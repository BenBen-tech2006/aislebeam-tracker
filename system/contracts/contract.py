#!/usr/bin/env python3
"""AisleBeam data contract v1: validator dùng chung cho W2–W7.

Thư viện:
    from contract import validate_message, validate_file_kind
    errs = validate_message("wh1/agv/AGV-17/fused", payload_dict)   # [] nếu hợp lệ

CLI:
    python contract.py                      # tự kiểm tra: schema, examples/valid phải đạt, examples/invalid phải trượt
    python contract.py TOPIC FILE.json      # kiểm 1 payload theo topic
    python contract.py --kind registry FILE # kiểm file cấu hình (registry | alarm-rules | beam-schedule)
    some_cmd | python contract.py --jsonl   # mỗi dòng: {"topic": "...", "payload": {...}}  (log mosquitto_sub -F)

Chỉ cần: pip install jsonschema>=4.18
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

HERE = Path(__file__).resolve().parent
SCHEMAS = HERE / "schemas"

# topic → (tên schema, tên trường trong payload phải khớp với phần {id} của topic)
TOPICS: list[tuple[re.Pattern, str, str | None]] = [
    (re.compile(r"^(?P<site>[a-z0-9][a-z0-9-]{0,15})/agv/(?P<id>[^/]+)/telemetry$"), "agv-telemetry", "agv"),
    (re.compile(r"^(?P<site>[a-z0-9][a-z0-9-]{0,15})/agv/(?P<id>[^/]+)/state$"), "agv-state", "agv"),
    (re.compile(r"^(?P<site>[a-z0-9][a-z0-9-]{0,15})/agv/(?P<id>[^/]+)/fused$"), "agv-fused", "agv"),
    (re.compile(r"^(?P<site>[a-z0-9][a-z0-9-]{0,15})/ran/(?P<id>[^/]+)/ue$"), "ran-ue", "cell"),
    (re.compile(r"^(?P<site>[a-z0-9][a-z0-9-]{0,15})/ran/(?P<id>[^/]+)/ue_map$"), "ran-ue-map", "cell"),
    (re.compile(r"^(?P<site>[a-z0-9][a-z0-9-]{0,15})/node/(?P<id>[^/]+)/status$"), "node-status", "node"),
    (re.compile(r"^(?P<site>[a-z0-9][a-z0-9-]{0,15})/alarm$"), "alarm", None),
    (re.compile(r"^(?P<site>[a-z0-9][a-z0-9-]{0,15})/kpi$"), "kpi", None),
    (re.compile(r"^(?P<site>[a-z0-9][a-z0-9-]{0,15})/rescue/alert$"), "rescue-alert", None),
]
FILE_KINDS = {"registry", "alarm-rules", "beam-schedule"}

_schemas: dict[str, dict] = {}
_validators: dict[str, Draft202012Validator] = {}


def _load() -> None:
    if _schemas:
        return
    resources = []
    for p in sorted(SCHEMAS.glob("*.schema.json")):
        s = json.loads(p.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(s)
        _schemas[p.name.removesuffix(".schema.json")] = s
        resources.append((s["$id"], Resource.from_contents(s)))
    reg = Registry().with_resources(resources)
    for name, s in _schemas.items():
        _validators[name] = Draft202012Validator(s, registry=reg, format_checker=FormatChecker())


def _errors(name: str, obj) -> list[str]:
    _load()
    out = []
    for e in sorted(_validators[name].iter_errors(obj), key=lambda e: list(e.absolute_path)):
        path = "/".join(str(x) for x in e.absolute_path) or "(gốc)"
        out.append(f"{path}: {e.message}")
    return out


def schema_for_topic(topic: str) -> tuple[str, str | None, str | None]:
    """Trả (tên schema, id trong topic, trường cần khớp). Ném ValueError nếu topic lạ."""
    for rx, name, field in TOPICS:
        m = rx.match(topic)
        if m:
            return name, m.groupdict().get("id"), field
    raise ValueError(f"topic không thuộc hợp đồng v1: {topic}")


def validate_message(topic: str, payload) -> list[str]:
    """Kiểm 1 bản tin MQTT. payload là dict hoặc bytes/str JSON. Trả danh sách lỗi (rỗng = đạt)."""
    try:
        name, tid, field = schema_for_topic(topic)
    except ValueError as e:
        return [str(e)]
    if isinstance(payload, (bytes, str)):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError as e:
            return [f"JSON lỗi: {e}"]
    errs = _errors(name, payload)
    if field and isinstance(payload, dict) and payload.get(field) != tid:
        errs.append(f"{field}='{payload.get(field)}' không khớp id trong topic '{tid}'")
    return errs


def validate_file_kind(kind: str, obj) -> list[str]:
    if kind not in FILE_KINDS:
        return [f"kind phải là một trong {sorted(FILE_KINDS)}"]
    errs = _errors(kind, obj)
    if kind == "registry" and not errs:
        errs += _registry_semantics(obj)
    if kind == "alarm-rules" and not errs:
        types = [r["type"] for r in obj["rules"]]
        dup = {t for t in types if types.count(t) > 1}
        if dup:
            errs.append(f"rules: trùng type {sorted(dup)}")
    return errs


def _registry_semantics(r: dict) -> list[str]:
    errs = []
    for key, field in (("agvs", "agv"), ("agvs", "imsi"), ("nodes", "id")):
        vals = [x[field] for x in r[key]]
        dup = {v for v in vals if vals.count(v) > 1}
        if dup:
            errs.append(f"{key}: trùng {field} {sorted(dup)}")
    if [b["idx"] for b in r["beams"]] != list(range(8)):
        errs.append("beams: idx phải là 0..7 theo thứ tự")
    degs = [b["deg"] for b in r["beams"]]
    if degs != sorted(degs):
        errs.append("beams: deg phải tăng dần theo idx")
    cells = set(r.get("cells", []))
    for n in r["nodes"]:
        if "cell" in n and cells and n["cell"] not in cells:
            errs.append(f"nodes {n['id']}: cell {n['cell']} không có trong cells")
        if not (0 <= n["x"] <= r["map"]["w"] and 0 <= n["y"] <= r["map"]["d"]):
            errs.append(f"nodes {n['id']}: nằm ngoài kho")
    return errs


# ---------- tự kiểm tra ----------

def _example_target(p: Path) -> tuple[str, str]:
    """Ví dụ đặt tên <kind-hoặc-topic>__<mô tả>.json; topic thay '/' bằng '~'."""
    head = p.name.split("__", 1)[0].removesuffix(".json")
    if head in FILE_KINDS:
        return "kind", head
    return "topic", head.replace("~", "/")


def _check(p: Path) -> list[str]:
    obj = json.loads(p.read_text(encoding="utf-8"))
    how, target = _example_target(p)
    return validate_file_kind(target, obj) if how == "kind" else validate_message(target, obj)


def selftest() -> int:
    _load()
    fails = 0
    valid = sorted((HERE / "examples" / "valid").glob("*.json")) + sorted((HERE / "config").glob("*.json"))
    for p in valid:
        if p.parent.name == "config":
            kind = "registry" if p.name.startswith("registry") else "alarm-rules"
            errs = validate_file_kind(kind, json.loads(p.read_text(encoding="utf-8")))
        else:
            errs = _check(p)
        if errs:
            fails += 1
            print(f"FAIL (phải đạt) {p.relative_to(HERE)}")
            for e in errs:
                print(f"    {e}")
    for p in sorted((HERE / "examples" / "invalid").glob("*.json")):
        if not _check(p):
            fails += 1
            print(f"FAIL (phải trượt) {p.relative_to(HERE)}")
    n = len(valid) + len(list((HERE / "examples" / "invalid").glob("*.json")))
    covered = {_example_target(p)[1] for p in (HERE / "examples" / "valid").glob("*.json")}
    names = {schema_for_topic(t)[0] if "/" in t else t for t in covered}
    missing = (set(_schemas) - {"common"}) - names - {"registry", "alarm-rules"}
    if missing:
        fails += 1
        print(f"FAIL thiếu ví dụ hợp lệ cho schema: {sorted(missing)}")
    print("OK" if not fails else f"{fails} lỗi", f"({len(_schemas)} schema, {n} file)")
    return 1 if fails else 0


def main(argv: list[str]) -> int:
    if not argv:
        return selftest()
    if argv[0] == "--jsonl":
        bad = 0
        for i, line in enumerate(sys.stdin, 1):
            if not line.strip():
                continue
            rec = json.loads(line)
            errs = validate_message(rec["topic"], rec["payload"])
            if errs:
                bad += 1
                print(f"dòng {i} {rec['topic']}: " + "; ".join(errs))
        print("OK" if not bad else f"{bad} bản tin lỗi")
        return 1 if bad else 0
    if argv[0] == "--kind" and len(argv) == 3:
        errs = validate_file_kind(argv[1], json.loads(Path(argv[2]).read_text(encoding="utf-8")))
    elif len(argv) == 2:
        errs = validate_message(argv[0], Path(argv[1]).read_bytes())
    else:
        print(__doc__)
        return 2
    print("OK" if not errs else "\n".join(errs))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
