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

if errs:
    print("\n".join(errs)); sys.exit(1)
print(f"OK – {len(tasks)} task, {len(log)} dòng log, {len(members)} thành viên")
