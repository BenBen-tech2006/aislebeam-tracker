#!/usr/bin/env python3
"""Hợp nhất trạng thái đổi trên web (tick, chuyển cột Kanban) vào data/tasks.json + data/log.json.

Web lưu thay đổi ở trạm Apps Script (đọc công khai, không cần mã). File này lấy chúng về và ghi vào repo
để AI agent và lịch sử git luôn thấy trạng thái mới nhất.

  python scripts/pull_web_state.py            # ghi vào data/*.json
  python scripts/pull_web_state.py --dry-run  # chỉ in thay đổi
  python scripts/pull_web_state.py --url URL  # đổi địa chỉ trạm (mặc định data/team.json > assistant.proxy)

Quy tắc hợp nhất (giống phần phủ trên web, assets/app.js > overlay):
- Mục trạng thái web có `base` = trạng thái trong tasks.json lúc người dùng đổi. Chỉ áp dụng khi tasks.json
  vẫn đang ở `base` (hoặc đã bằng trạng thái đích). Nếu ai đó đã commit một trạng thái KHÁC `base` thì bản trong
  repo thắng và mục web bị bỏ qua (cũ).
- Tick bước checklist (T-015#3) được áp dụng thẳng.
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

def merge(tasks, log, state):
    by_id = {t["id"]: t for t in tasks}
    status, ticks = state.get("status", {}), state.get("ticks", {})
    changes, notes = [], {}

    def add_log(tid, member, date, text):
        notes.setdefault(tid, []).append((member, date, text))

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

    members = {m for m in (x[0] for v in notes.values() for x in v) if m}
    for tid, items in notes.items():
        for member, date, text in items:
            log.insert(0, {"date": date, "member": member, "task": tid, "text": text})
    return changes, members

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
    tasks, log = json.loads(tp.read_text(encoding="utf-8")), json.loads(lp.read_text(encoding="utf-8"))
    member_ids = {m["id"] for m in team["members"]}
    changes, members = merge(tasks, log, state)
    if members - member_ids:
        sys.exit(f"Trạm có người lạ {sorted(members - member_ids)}, dừng để khỏi làm hỏng log.")
    if not changes:
        print("Không có thay đổi từ web."); return
    print("\n".join(changes))
    if not a.dry_run:
        tp.write_text(json.dumps(tasks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        lp.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Đã ghi {len(changes)} thay đổi. Chạy tiếp: python scripts/validate.py")

if __name__ == "__main__":
    main()
