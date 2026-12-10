#!/usr/bin/env python3
"""Kiểm thử nghiệm thu W5 trên stack đang chạy (docker compose up).

  python tools/e2e_check.py --duration 60            # nhanh: kịch bản 6 cảnh báo
  python tools/e2e_check.py --duration 3600 --scenario loop --report e2e-1h.md   # nghiệm thu 1 giờ

Đo:
  1. Không mất bản ghi: số telemetry publisher đã gửi == số dòng telemetry_raw trong DB (từng xe).
  2. Trễ agent → topic fused: age_ms.agent + thời gian tới subscriber, p99 < 500 ms.
     Subscriber nối qua WebSocket (cổng 9001) giống dashboard.
  3. 6 cảnh báo bật rồi tắt đúng với kịch bản cố ý của fakepub.
  4. Mọi bản tin fused/kpi/alarm đạt schema W0.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import paho.mqtt.client as mqtt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, os.environ.get("CONTRACTS_DIR") or str(HERE.parents[1] / "contracts"))  # image: /app/contracts
import fakepub  # noqa: E402
from contract import validate_message  # noqa: E402


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * p / 100
    lo = int(k)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--ws-port", type=int, default=9001)
    ap.add_argument("--pg", default="postgresql://mec:mec@localhost:5432/mec")
    ap.add_argument("--duration", type=float, default=60)
    ap.add_argument("--agvs", type=int, default=30)
    ap.add_argument("--rate", type=float, default=10)
    ap.add_argument("--scenario", default="alarms", choices=["none", "alarms", "loop"])
    ap.add_argument("--report", help="ghi báo cáo Markdown")
    a = ap.parse_args()

    lat, invalid, n_fused, n_kpi = [], [], Counter(), 0
    t_start = [time.time() + 1, 1e18]  # cửa sổ đếm fused = lúc publisher chạy
    alarms: list[tuple[float, dict]] = []
    lock = threading.Lock()

    def on_msg(c, u, m):
        rx = time.time()
        nonlocal n_kpi
        try:
            obj = json.loads(m.payload)
        except Exception:  # noqa: BLE001
            invalid.append((m.topic, "JSON hỏng"))
            return
        errs = validate_message(m.topic, obj)
        with lock:
            if errs:
                invalid.append((m.topic, errs[:2]))
            if m.topic.endswith("/fused"):
                if not (t_start[0] <= rx <= t_start[1]):
                    return
                n_fused[obj["agv"]] += 1
                # xe bị kịch bản cố ý cắt telemetry thì độ cũ tăng theo thời gian mất, không phải trễ đường ống
                el = (rx - t_start[0]) % (120 if a.scenario == "loop" else 1e12)
                cut = a.scenario != "none" and any(k == "AGV_LOST" and i == obj["agv"] and s <= el < e + 3.5
                                                   for k, i, s, e in fakepub.SCEN)
                if obj["state"] != "OFFLINE" and obj["age_ms"]["agent"] is not None and not cut:
                    t = fakepub.datetime.fromisoformat(obj["t"].replace("Z", "+00:00")).timestamp()
                    lat.append(obj["age_ms"]["agent"] + (rx - t) * 1000)
            elif m.topic.endswith("/kpi"):
                n_kpi += 1
            elif m.topic.endswith("/alarm"):
                alarms.append((rx, obj))

    sub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="e2e-check", transport="websockets")
    sub.on_message = on_msg
    sub.connect(a.host, a.ws_port)
    sub.subscribe([("wh1/agv/+/fused", 0), ("wh1/kpi", 0), ("wh1/alarm", 1)])
    sub.loop_start()
    time.sleep(1)
    t_start[0] = time.time()

    print(f"chạy publisher giả {a.agvs} AGV × {a.rate:g} Hz trong {a.duration:g} s, kịch bản {a.scenario} …", flush=True)
    summ = fakepub.run(SimpleNamespace(host=a.host, port=1883, site="wh1", agvs=a.agvs, rate=a.rate, duration=a.duration,
                                       scenario=a.scenario, seed=7, summary=None))
    t_start[1] = summ["t1"]
    time.sleep(4)  # chờ ingest ghi nốt (flush 0.25 s) và cảnh báo cuối tắt
    sub.loop_stop()

    import psycopg
    with psycopg.connect(a.pg) as conn:
        rows = conn.execute("""SELECT agv, count(*) FROM telemetry_raw WHERE site='wh1' AND sim
                               AND rx >= to_timestamp(%s) - interval '1 s' AND rx <= to_timestamp(%s) + interval '5 s'
                               GROUP BY agv""", (summ["t0"], summ["t1"])).fetchall()
        fused_rows = conn.execute("SELECT count(*) FROM fused_1s WHERE site='wh1' AND t BETWEEN to_timestamp(%s) AND to_timestamp(%s)",
                                  (summ["t0"], summ["t1"])).fetchone()[0]
        db_alarms = conn.execute("""SELECT type, target_id, raised_t, cleared_t FROM alarms
                                    WHERE raised_t BETWEEN to_timestamp(%s) AND to_timestamp(%s) + interval '5 s'""",
                                 (summ["t0"], summ["t1"])).fetchall()
    in_db = dict(rows)
    lost = {k: v - in_db.get(k, 0) for k, v in summ["sent"].items() if v != in_db.get(k, 0)}
    sent_total, db_total = summ["total"], sum(in_db.values())

    t0 = summ["t0"]
    ev = defaultdict(list)
    raised_ids = {m["id"] for rx, m in alarms if m["state"] == "RAISED" and rx <= summ["t1"]}
    for rx, m in alarms:
        # bỏ cảnh báo còn sót từ lần chạy trước (vd AGV_LOST lúc publisher cũ dừng) và AGV_LOST lúc publisher này dừng
        if m["id"] not in raised_ids:
            continue
        ev[(m["type"], m["target"]["id"])].append((round(rx - t0, 1), m["state"]))
    expect_ok = True
    lines_alarm = []
    if a.scenario != "none":
        for typ, tid, s, e in fakepub.SCEN:
            got = ev.get((typ, tid), [])
            r = next((t for t, st in got if st == "RAISED"), None)
            c = next((t for t, st in got if st == "CLEARED"), None)
            ok = r is not None and c is not None
            expect_ok &= ok
            lines_alarm.append(f"| {typ} | {tid} | {s}–{e} s | {r if r is not None else '–'} s | {c if c is not None else '–'} s | {'đạt' if ok else 'TRƯỢT'} |")
    unexpected = [k for k in ev if (k[0], k[1]) not in {(t, i) for t, i, *_ in fakepub.SCEN}]

    p50, p99, mx = pct(lat, 50), pct(lat, 99), max(lat) if lat else None
    checks = [
        ("Không mất bản ghi telemetry", not lost and db_total == sent_total, f"gửi {sent_total}, DB {db_total}"),
        ("Trễ agent → fused p99 < 500 ms", p99 is not None and p99 < 500, f"p50 {p50:.0f} ms, p99 {p99:.0f} ms, max {mx:.0f} ms" if lat else "không có mẫu"),
        ("Bản tin ra đạt schema W0", not invalid, f"{sum(n_fused.values())} fused, {n_kpi} kpi, {len(alarms)} alarm; {len(invalid)} sai"),
        ("Cảnh báo kịch bản bật + tắt đủ", expect_ok if a.scenario != "none" else True, f"{len(lines_alarm)} luật, {len(unexpected)} cảnh báo ngoài kịch bản"),
        ("fused 2 Hz", abs(sum(n_fused.values()) / max(1, a.agvs) / a.duration - 2) < 0.15, f"{sum(n_fused.values()) / max(1, a.agvs) / a.duration:.2f} bản/xe/s; fused_1s ghi {fused_rows} dòng"),
    ]
    out = [f"# Kiểm thử W5: {a.agvs} AGV × {a.rate:g} Hz, {a.duration:g} s, kịch bản `{a.scenario}`", "",
           "| Kiểm tra | Kết quả | Số liệu |", "|---|---|---|"]
    out += [f"| {n} | {'ĐẠT' if ok else 'TRƯỢT'} | {d} |" for n, ok, d in checks]
    if lines_alarm:
        out += ["", "Cảnh báo (giây tính từ lúc publisher bắt đầu; kịch bản lặp thì chỉ lấy lần đầu):", "",
                "| Loại | Đối tượng | Gây lỗi | Bật lúc | Tắt lúc | |", "|---|---|---|---|---|---|"] + lines_alarm
    if unexpected:
        out += ["", "Cảnh báo ngoài kịch bản: " + ", ".join(f"{t}/{i}" for t, i in unexpected[:20])]
    if lost:
        out += ["", f"Xe thiếu bản ghi: {dict(list(lost.items())[:10])}"]
    if invalid:
        out += ["", f"Ví dụ bản tin sai: {invalid[:3]}"]
    out += ["", f"Cảnh báo trong DB trong khoảng chạy: {len(db_alarms)}"]
    text = "\n".join(out)
    print(text)
    if a.report:
        Path(a.report).write_text(text + "\n", encoding="utf-8")
    return 0 if all(ok for _, ok, _ in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
