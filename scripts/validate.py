#!/usr/bin/env python3
"""Validate data/*.json. Usage: python scripts/validate.py  → prints OK or errors (exit 1)."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errs = []

def load(name):
    try:
        return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))
    except Exception as e:
        errs.append(f"{name}: JSON lỗi – {e}")
        return None

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
team, tasks, log = load("team.json"), load("tasks.json"), load("log.json")
if errs:
    print("\n".join(errs)); sys.exit(1)

members = {m["id"] for m in team.get("members", [])}
if not members:
    errs.append("team.json: không có members")

ids = set()
for i, t in enumerate(tasks):
    where = f"tasks.json[{i}] {t.get('id', '?')}"
    for k in ("id", "title", "owner", "status", "priority", "due", "progress"):
        if k not in t:
            errs.append(f"{where}: thiếu '{k}'")
    if not re.fullmatch(r"T-\d{3,}", str(t.get("id", ""))):
        errs.append(f"{where}: id phải dạng T-001")
    if t.get("id") in ids:
        errs.append(f"{where}: trùng id")
    ids.add(t.get("id"))
    if t.get("owner") not in members:
        errs.append(f"{where}: owner '{t.get('owner')}' không có trong team.json")
    if t.get("status") not in ("todo", "doing", "review", "blocked", "done"):
        errs.append(f"{where}: status sai '{t.get('status')}'")
    if t.get("priority") not in ("high", "medium", "low"):
        errs.append(f"{where}: priority sai '{t.get('priority')}'")
    if t.get("due") and not DATE.match(t["due"]):
        errs.append(f"{where}: due phải YYYY-MM-DD")
    p = t.get("progress")
    if not isinstance(p, (int, float)) or not 0 <= p <= 100:
        errs.append(f"{where}: progress phải 0–100")
    cl = t.get("checklist", [])
    if not isinstance(cl, list) or any(not isinstance(c, dict) or not str(c.get("text", "")).strip() or not isinstance(c.get("done"), bool) for c in cl):
        errs.append(f"{where}: checklist phải là mảng {{text, done:true/false}}")
    for k in ("tags", "depends_on"):
        if not isinstance(t.get(k, []), list):
            errs.append(f"{where}: {k} phải là mảng")

for t in tasks:
    for d in t.get("depends_on", []):
        if d not in ids:
            errs.append(f"{t['id']}: depends_on '{d}' không tồn tại")

for i, l in enumerate(log):
    where = f"log.json[{i}]"
    if not DATE.match(str(l.get("date", ""))):
        errs.append(f"{where}: date phải YYYY-MM-DD")
    if l.get("member") not in members:
        errs.append(f"{where}: member '{l.get('member')}' không có trong team.json")
    if l.get("task") and l["task"] not in ids:
        errs.append(f"{where}: task '{l['task']}' không tồn tại")
    if not str(l.get("text", "")).strip():
        errs.append(f"{where}: text rỗng")

ant_p = ROOT / "data" / "antenna" / "antenna.json"
if ant_p.exists():
    try:
        ant = json.loads(ant_p.read_text(encoding="utf-8"))
        for k in ("design", "specs", "charts", "images"):
            if k not in ant: errs.append(f"antenna.json: thiếu '{k}'")
        refs = [c.get("csv") for c in ant.get("charts", [])] + [s.get("check", {}).get("csv") for s in ant.get("specs", [])] + [i.get("file") for i in ant.get("images", [])] + [ant.get("model_stl")]
        for r in filter(None, refs):
            if not (ROOT / r).exists(): errs.append(f"antenna.json: không thấy file '{r}'")
        for s in ant.get("specs", []):
            m = s.get("measured")
            if m and not isinstance(m.get("value"), (int, float)): errs.append(f"antenna.json {s.get('id')}: measured.value phải là số")
    except Exception as e:
        errs.append(f"antenna.json: JSON lỗi – {e}")

# Mục "Anten thiết kế thực tế": spec + index + từng result.json (schema aislebeam-antenna-result/1)
real = ROOT / "data" / "antenna" / "real"
if (real / "spec.json").exists():
    try:
        rs = json.loads((real / "spec.json").read_text(encoding="utf-8"))
        seen = set()
        for c in rs.get("criteria", []):
            w = f"real/spec.json {c.get('id')}"
            for k in ("id", "kind", "key", "name", "dir", "limit", "unit", "tol", "weight", "hard"):
                if k not in c: errs.append(f"{w}: thiếu '{k}'")
            if c.get("id") in seen: errs.append(f"{w}: trùng id")
            seen.add(c.get("id"))
            if c.get("kind") not in ("element", "array"): errs.append(f"{w}: kind phải element|array")
            if c.get("dir") not in ("min", "max", "range"): errs.append(f"{w}: dir phải min|max|range")
            if c.get("dir") == "range" and not (isinstance(c.get("limit"), list) and len(c["limit"]) == 2): errs.append(f"{w}: range cần limit [thấp, cao]")
            if not isinstance(c.get("tol"), (int, float)) or c.get("tol", 0) <= 0: errs.append(f"{w}: tol phải > 0")
        idx = json.loads((real / "index.json").read_text(encoding="utf-8")) if (real / "index.json").exists() else {"results": []}
        for e in idx.get("results", []):
            w = f"real/index.json {e.get('id')}"
            rp = ROOT / str(e.get("path", ""))
            if not rp.exists(): errs.append(f"{w}: không thấy {e.get('path')}"); continue
            r = json.loads(rp.read_text(encoding="utf-8"))
            if r.get("schema") != "aislebeam-antenna-result/1": errs.append(f"{w}: schema sai")
            if r.get("spec") and not (real / str(r["spec"])).exists(): errs.append(f"{w}: không thấy spec {r['spec']}")
            if r.get("kind") != e.get("kind") or r.get("id") != e.get("id"): errs.append(f"{w}: id/kind lệch với result.json")
            if r.get("member") not in members: errs.append(f"{w}: member '{r.get('member')}' không có trong team.json")
            if not DATE.match(str(r.get("date", ""))): errs.append(f"{w}: date phải YYYY-MM-DD")
            if not isinstance(r.get("metrics"), dict): errs.append(f"{w}: thiếu metrics")
            for k, v in (r.get("metrics") or {}).items():
                vals = v if isinstance(v, list) else [v]
                if any(x is not None and not isinstance(x, (int, float)) for x in vals) and not isinstance(v, str): errs.append(f"{w}: metrics.{k} phải là số, [số, số] hoặc null")
            for f in r.get("files", []):
                if not (ROOT / f.get("path", "")).exists(): errs.append(f"{w}: không thấy file {f.get('path')}")
    except Exception as e:
        errs.append(f"data/antenna/real: JSON lỗi – {e}")

qa_p = ROOT / "data" / "qa.json"
if qa_p.exists():
    try:
        qa = json.loads(qa_p.read_text(encoding="utf-8"))
        if not isinstance(qa, list): errs.append("qa.json: phải là mảng")
        else:
            for i, x in enumerate(qa):
                if not DATE.match(str(x.get("date", ""))): errs.append(f"qa.json[{i}]: date phải YYYY-MM-DD")
                if not str(x.get("q", "")).strip() or not str(x.get("a", "")).strip(): errs.append(f"qa.json[{i}]: thiếu q hoặc a")
    except Exception as e:
        errs.append(f"qa.json: JSON lỗi – {e}")

# Tab Ngân sách: data/budget/budget.json (schema aislebeam-budget/2)
bg_p = ROOT / "data" / "budget" / "budget.json"
if bg_p.exists():
    try:
        bg = json.loads(bg_p.read_text(encoding="utf-8"))
        if bg.get("schema") != "aislebeam-budget/2": errs.append("budget.json: schema phải là aislebeam-budget/2")
        for k in ("rate", "tax", "reserve", "budget", "nodes"):
            if not isinstance(bg.get("params", {}).get(k), (int, float)): errs.append(f"budget.json: params.{k} phải là số")
        seen_ids = set()
        for sec in bg.get("sections", []):
            if sec.get("id") not in ("butler", "mcu", "conlai"): errs.append(f"budget.json: mục '{sec.get('id')}' không hợp lệ")
            for r in sec.get("rows", []):
                w = f"budget.json {r.get('id')}"
                if not re.fullmatch(r"[a-z]{1,2}-[a-z0-9]{2,18}", str(r.get("id", ""))): errs.append(f"{w}: id phải dạng b-01")
                if r.get("id") in seen_ids: errs.append(f"{w}: trùng id")
                seen_ids.add(r.get("id"))
                if not str(r.get("part", "")).strip(): errs.append(f"{w}: thiếu tên linh kiện")
                if not isinstance(r.get("qty"), (int, float)) or r["qty"] < 0: errs.append(f"{w}: qty phải là số ≥ 0")
                if r.get("qty3") not in (None, "") and (not isinstance(r["qty3"], (int, float)) or r["qty3"] < 0): errs.append(f"{w}: qty3 để trống hoặc là số ≥ 0")
                if not isinstance(r.get("price"), (int, float)) or r["price"] < 0: errs.append(f"{w}: price phải là số ≥ 0")
                if r.get("cur") not in ("VND", "USD"): errs.append(f"{w}: cur phải VND|USD")
                if r.get("scale") not in ("node", "fixed"): errs.append(f"{w}: scale phải node|fixed")
                if r.get("url") and not re.match(r"https?://", r["url"]): errs.append(f"{w}: url phải bắt đầu bằng http(s)://")
    except Exception as e:
        errs.append(f"budget.json: JSON lỗi – {e}")

if errs:
    print("\n".join(errs)); sys.exit(1)
print(f"OK – {len(tasks)} task, {len(log)} dòng log, {len(members)} thành viên")
