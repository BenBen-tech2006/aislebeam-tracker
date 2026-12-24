#!/usr/bin/env python3
"""Hợp nhất thay đổi trên web (tick, chuyển cột, sửa task/tiến độ, nhật ký, hỏi–đáp) vào data/*.json.

Web lưu thay đổi ở trạm Apps Script (đọc công khai, không cần mã). File này lấy chúng về và ghi vào repo
để AI agent và lịch sử git luôn thấy trạng thái mới nhất.

  python scripts/pull_web_state.py            # ghi vào data/*.json
  python scripts/pull_web_state.py --dry-run  # chỉ in thay đổi
  python scripts/pull_web_state.py --url URL  # đổi địa chỉ trạm (mặc định data/team.json > assistant.proxy)

Quy tắc hợp nhất (giống phần phủ trên web, assets/app.js > overlay):
- Mục trạng thái web có `base` = trạng thái trong tasks.json lúc người dùng đổi. Chỉ áp dụng khi tasks.json
  vẫn đang ở `base` (hoặc đã bằng trạng thái đích). Nếu ai đó đã commit một trạng thái KHÁC `base` thì bản trong
  repo thắng và mục web bị bỏ qua (cũ).
- Sửa task (edits): mỗi trường có `base` = giá trị trong tasks.json lúc sửa; chỉ áp dụng khi tasks.json vẫn còn
  giá trị đó (cùng quy tắc với trạng thái). Task mới (create) được thêm nếu chưa có id; xoá (deleted) thì bỏ task.
- Tick bước checklist (T-015#3) được áp dụng thẳng.
- Nhật ký và hỏi–đáp ghi trên web được thêm nếu repo chưa có (so date+member+task+text / date+q).
- Ngân sách (tab Ngân sách): mỗi dòng linh kiện sửa trên web là một mục `budget` {fields, base, create, deleted, section};
  áp vào data/budget/budget.json theo cùng quy tắc `base` (repo đã đổi dòng đó sang giá trị khác thì repo thắng).
- Chạy lại nhiều lần không sinh thay đổi thừa.
"""
import argparse, json, sys, urllib.request, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABEL = {"todo": "Cần làm", "doing": "Đang làm", "review": "Chờ duyệt", "blocked": "Bị chặn", "done": "Xong"}
VN = dt.timezone(dt.timedelta(hours=7))

def vn_date(iso):
    try:
        return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(VN).strftime("%Y-%m-%d")
    except Exception:
        return dt.datetime.now(VN).strftime("%Y-%m-%d")

def fetch(url):
    # Apps Script trả 302 sang địa chỉ kết quả; urllib theo chuyển hướng bằng GET, đúng như trạm cần.
    req = urllib.request.Request(url, data=json.dumps({"app": "aislebeam-tracker", "op": "ticks_get"}).encode(), method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))

FIELDS = ("title", "description", "owner", "priority", "due", "progress", "tags", "depends_on", "checklist")
FLABEL = {"title": "tiêu đề", "description": "mô tả", "owner": "người phụ trách", "priority": "ưu tiên", "due": "hạn",
          "progress": "tiến độ", "tags": "tags", "depends_on": "phụ thuộc", "checklist": "checklist"}

def merge(tasks, log, state, qa=None):
    by_id = {t["id"]: t for t in tasks}
    status, ticks = state.get("status", {}), state.get("ticks", {})
    changes, notes = [], {}

    def add_log(tid, member, date, text):
        notes.setdefault(tid, []).append((member, date, text))

    for tid, e in sorted((state.get("edits") or {}).items()):
        t, f, base = by_id.get(tid), e.get("fields") or {}, e.get("base") or {}
        when = vn_date(e.get("at", ""))
        if e.get("deleted"):
            if t:
                tasks.remove(t); del by_id[tid]
                add_log("", e.get("by"), when, f"Xoá task {tid} \"{t.get('title', '')}\" (trên web)")
                changes.append(f"{tid}: xoá")
            continue
        if not t:
            if not e.get("create") or not f.get("title"):
                continue
            t = {"id": tid, "title": "", "description": "", "owner": e.get("by"), "status": e.get("status") or "todo",
                 "priority": "medium", "due": "", "progress": 0, "tags": [], "depends_on": []}
            t.update({k: v for k, v in f.items() if k in FIELDS})
            t["updated"] = when
            tasks.append(t); by_id[tid] = t
            add_log(tid, e.get("by"), when, f"Tạo task \"{t['title']}\" (trên web)")
            changes.append(f"{tid}: tạo mới")
            continue
        done = []
        for k, v in f.items():
            if k not in FIELDS or t.get(k) == v:
                continue
            if not e.get("create") and (k not in base or t.get(k) != base[k]):
                continue  # repo đã đổi trường này sang giá trị khác: bản repo thắng
            old = t.get(k)
            t[k] = v
            done.append(f"tiến độ {old or 0}% → {v}%" if k == "progress" else FLABEL[k])
        if done:
            t["updated"] = when
            add_log(tid, e.get("by"), when, "Sửa " + ", ".join(done) + " (trên web)")
            changes.append(f"{tid}: " + ", ".join(done))

    for tid, e in status.items():
        t = by_id.get(tid)
        if not t or e.get("status") not in LABEL:
            continue
        old = t["status"]
        base = e.get("base") or ""
        if old == e["status"] or (base and old != base):
            continue  # đã khớp, hoặc repo đã đổi sang trạng thái khác (cũ hơn thắng)
        t["status"] = e["status"]
        if e["status"] == "done":
            t["progress"] = 100
        elif old == "done" and t.get("progress", 0) >= 100:
            cl = t.get("checklist") or []
            t["progress"] = round(100 * sum(c["done"] for c in cl) / len(cl)) if cl else 0
        t["updated"] = vn_date(e.get("at", ""))
        txt = f"Chuyển {LABEL[old]} → {LABEL[e['status']]} (đổi trên web)" + (f". Lý do: {e['note']}" if e.get("note") else "")
        add_log(tid, e.get("by"), t["updated"], txt)
        changes.append(f"{tid}: {old} → {e['status']}")

    for key, e in ticks.items():
        tid, _, step = key.partition("#")
        t = by_id.get(tid)
        if not t:
            continue
        if step:
            cl = t.get("checklist") or []
            if not step.isdigit() or int(step) >= len(cl) or cl[int(step)]["done"] == bool(e.get("done")):
                continue
            cl[int(step)]["done"] = bool(e["done"])
            if t["status"] != "done" and tid not in status:
                t["progress"] = round(100 * sum(c["done"] for c in cl) / len(cl))
                if t["status"] == "todo" and any(c["done"] for c in cl):
                    t["status"] = "doing"
            t["updated"] = vn_date(e.get("at", ""))
            add_log(tid, e.get("by"), t["updated"], f"{'Xong' if e['done'] else 'Bỏ tick'} bước {int(step) + 1} (tick trên web)")
            changes.append(f"{key}: {'✓' if e['done'] else '✗'}")
        elif tid not in status and e.get("done") and t["status"] != "done":
            t["status"], t["progress"], t["updated"] = "done", 100, vn_date(e.get("at", ""))
            add_log(tid, e.get("by"), t["updated"], "Tick hoàn thành (đổi trên web)")
            changes.append(f"{tid}: ✓ xong")

    key = lambda l: (l.get("date"), l.get("member"), l.get("task") or "", str(l.get("text", "")).strip())
    have = {key(l) for l in log}
    for l in sorted(state.get("logs") or [], key=lambda x: x.get("id", "")):
        e = {"date": l.get("date"), "member": l.get("member"), "task": l.get("task") or "", "text": str(l.get("text", "")).strip()}
        if e["text"] and key(e) not in have:
            notes.setdefault("\0web", []).append(e); have.add(key(e))
            changes.append(f"nhật ký: {e['member']} {e['date']}")
    if qa is not None:
        qhave = {(x.get("date"), x.get("q")) for x in qa}
        for x in sorted(state.get("qa") or [], key=lambda x: x.get("id", "")):
            if (x.get("date"), x.get("q")) not in qhave:
                qa.insert(0, {k: x.get(k, "") for k in ("date", "member", "from", "q", "a", "model")})
                qhave.add((x.get("date"), x.get("q")))
                changes.append(f"hỏi–đáp: {x.get('q', '')[:40]}")

    members = set()
    for tid, items in notes.items():
        for it in items:
            if tid == "\0web":
                log.insert(0, it); members.add(it["member"])
            else:
                member, date, text = it
                log.insert(0, {"date": date, "member": member, "task": tid, "text": text}); members.add(member)
    members.discard(None); members.discard("")
    return changes, members

BG_FIELDS = ("block", "ref", "part", "store", "url", "pkg", "qty", "qty3", "scale", "cur", "price", "tax", "conf", "note")

def bg_canon(row):
    if row is None:
        return None
    def norm(k):
        v = row.get(k)
        if k in ("qty", "price"):
            return float(v or 0)
        if k == "qty3":
            return "" if v in (None, "") else float(v)
        if k == "tax":
            return int(bool(v))
        return str(v if v is not None else "")
    return tuple(norm(k) for k in BG_FIELDS)

def merge_budget(doc, state):
    """Áp các dòng ngân sách sửa trên web vào doc (data/budget/budget.json). Trả về danh sách thay đổi."""
    changes = []
    sections = {s["id"]: s for s in doc["sections"]}
    where = {r["id"]: (s, r) for s in doc["sections"] for r in s["rows"]}
    for rid, e in sorted((state.get("budget") or {}).items(), key=lambda kv: kv[1].get("at", "")):
        f, base = e.get("fields") or {}, e.get("base")
        sec = sections.get(e.get("section"))
        if rid in where:
            s, row = where[rid]
            if e.get("deleted"):
                if base is None or bg_canon(row) == bg_canon(base):
                    s["rows"].remove(row); del where[rid]; changes.append(f"ngân sách {rid}: xoá \"{row.get('part', '')}\"")
                continue
            if bg_canon(row) == bg_canon(f) or not (base is None or bg_canon(row) == bg_canon(base)):
                continue
            for k in BG_FIELDS:
                if k in f:
                    row[k] = f[k]
            changes.append(f"ngân sách {rid}: sửa \"{row.get('part', '')}\"")
        elif e.get("create") and not e.get("deleted") and sec is not None:
            row = {"id": rid, **{k: f.get(k, "") for k in BG_FIELDS}}
            sec["rows"].append(row); where[rid] = (sec, row)
            changes.append(f"ngân sách {rid}: thêm \"{row.get('part', '')}\" vào {sec['title']}")
    return changes

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--url")
    a = ap.parse_args()
    team = json.loads((ROOT / "data/team.json").read_text(encoding="utf-8"))
    url = a.url or (team.get("ticks") or {}).get("proxy") or (team.get("assistant") or {}).get("proxy")
    if not url:
        sys.exit("Không có địa chỉ trạm (data/team.json > assistant.proxy).")
    state = fetch(url)
    if not state.get("ok"):
        sys.exit("Trạm trả lỗi: " + json.dumps(state, ensure_ascii=False)[:300])
    tp, lp = ROOT / "data/tasks.json", ROOT / "data/log.json"
    qp = ROOT / "data/qa.json"
    tasks, log = json.loads(tp.read_text(encoding="utf-8")), json.loads(lp.read_text(encoding="utf-8"))
    qa = json.loads(qp.read_text(encoding="utf-8")) if qp.exists() else []
    qa_n = len(qa)
    member_ids = {m["id"] for m in team["members"]}
    changes, members = merge(tasks, log, state, qa)
    if members - member_ids:
        sys.exit(f"Trạm có người lạ {sorted(members - member_ids)}, dừng để khỏi làm hỏng log.")
    bp = ROOT / "data/budget/budget.json"
    bdoc = json.loads(bp.read_text(encoding="utf-8")) if bp.exists() else None
    bchanges = merge_budget(bdoc, state) if bdoc else []
    if not changes and not bchanges:
        print("Không có thay đổi từ web."); return
    print("\n".join(changes + bchanges))
    if bchanges and not a.dry_run:
        if bdoc.get("updated"):
            bdoc["updated"] = dt.datetime.now(VN).strftime("%Y-%m-%d")
        bp.write_text(json.dumps(bdoc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if changes and not a.dry_run:
        tp.write_text(json.dumps(tasks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        lp.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if len(qa) != qa_n:
            qp.write_text(json.dumps(qa[:200], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not a.dry_run:
        print(f"Đã ghi {len(changes) + len(bchanges)} thay đổi. Chạy tiếp: python scripts/validate.py")

if __name__ == "__main__":
    main()
