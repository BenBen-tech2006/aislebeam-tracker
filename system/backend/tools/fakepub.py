#!/usr/bin/env python3
"""Publisher giả đơn giản cho backend MEC (W5), dùng trong lúc chờ giả lập W4.

Phát đúng hợp đồng v1: telemetry 10 Hz (pin/radio/rtt 1 Hz), state (retain), ran/G1/ue 1 Hz,
ran/G1/ue_map (retain), node/N1..N3/status 1 Hz. Mọi bản tin có "sim": true.
Kênh vô tuyến chỉ là mô hình đồ chơi (khoảng cách tới nút gần nhất), KHÔNG dùng số này cho thuyết minh.

Kịch bản --scenario:
  none    chạy đều
  alarms  một lần, từ giây 10: cố ý gây đủ 6 loại cảnh báo rồi trả về bình thường
  loop    lặp kịch bản alarms mỗi 120 s (để demo dashboard)

  python fakepub.py --host localhost --agvs 30 --duration 120 --scenario alarms
"""
from __future__ import annotations

import argparse
import json
import math
import random
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

NODES = {"N1": (11.35, 0.3), "N2": (29.35, 0.3), "N3": (47.35, 0.3)}
BEAMS = [-67.1, -41.1, -23.2, -7.6, 7.6, 23.2, 41.1, 67.1]
AISLES = [2.0, 6.85, 11.35, 15.85, 20.35, 24.85, 29.35, 33.85, 38.35, 42.85, 47.35, 51.85, 57.0]  # x giữa các dãy kệ v7
Y_LO, Y_HI = 3.0, 35.5

# Kịch bản cảnh báo: (loại, đối tượng, bắt đầu s, kết thúc s) tính từ mốc kịch bản
SCEN = [
    ("LOW_SINR", "AGV-05", 10, 16),
    ("KPI_DL", "AGV-07", 10, 22),
    ("HIGH_RTT", "AGV-09", 10, 14),
    ("AGV_LOST", "AGV-11", 10, 16),
    ("SYNC_MISS", "N2", 10, 13),
    ("LOW_BATT", "AGV-13", 10, 20),
]


def iso(ts: float) -> str:
    d = datetime.fromtimestamp(ts, tz=timezone.utc)
    return d.strftime("%Y-%m-%dT%H:%M:%S.") + f"{d.microsecond // 1000:03d}Z"


class Agv:
    def __init__(self, i: int, rng: random.Random):
        self.id = f"AGV-{i:02d}"
        self.imsi = f"00101{i:010d}"
        self.rnti = 0x4600 + i
        self.rng = rng
        self.speed = rng.uniform(1.0, 1.8)
        a = rng.randrange(len(AISLES))
        self.x, self.y = AISLES[a], rng.uniform(Y_LO, Y_HI)
        self.hd = 90.0
        self.path = self._new_path(a)
        self.batt = rng.uniform(45, 95)
        self.seq = 0
        self.task_n = rng.randint(1000, 9000)

    def _new_path(self, a: int) -> list[tuple[float, float]]:
        b = self.rng.randrange(len(AISLES))
        ycross = self.rng.choice([Y_LO - 1.0, Y_HI + 1.0])
        return [(AISLES[a], ycross), (AISLES[b], ycross), (AISLES[b], self.rng.uniform(Y_LO + 2, Y_HI - 2))]

    def step(self, dt: float) -> None:
        if not self.path:
            a = min(range(len(AISLES)), key=lambda k: abs(AISLES[k] - self.x))
            self.path = self._new_path(a)
            self.task_n += 1
        tx, ty = self.path[0]
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        s = self.speed * dt
        if d <= s:
            self.x, self.y = tx, ty
            self.path.pop(0)
        else:
            self.x += dx / d * s
            self.y += dy / d * s
        if d > 1e-6:
            self.hd = math.degrees(math.atan2(dy, dx)) % 360
        self.batt = max(5.0, self.batt - 0.0006 * dt * 10)

    def link(self) -> tuple[str, int, float]:
        """Nút gần nhất, beam_idx theo góc, SINR đồ chơi."""
        n, (nx, ny) = min(NODES.items(), key=lambda kv: math.hypot(self.x - kv[1][0], self.y - kv[1][1]))
        d = math.hypot(self.x - nx, self.y - ny)
        ang = math.degrees(math.atan2(self.x - nx, max(self.y - ny, 0.1)))
        beam = min(range(8), key=lambda k: abs(BEAMS[k] - ang))
        in_aisle = any(abs(self.x - a) < 1.2 for a in AISLES) and Y_LO < self.y < Y_HI
        sinr = 24 - 18 * math.log10(max(d, 3) / 3) - (3 if in_aisle else 0) + self.rng.gauss(0, 1.2)
        return n, beam, max(-5.0, min(30.0, sinr))


def dl_from_sinr(sinr: float, share: float) -> float:
    se = min(5.5, 0.75 * math.log2(1 + 10 ** (sinr / 10)))
    # 100 MHz / 273 PRB, 2000 slot/s, ~50 % slot DL, 25 % overhead; share = tỉ lệ slot của UE
    return max(0.3, 2000 * 273 * 12 * 14 * se * 0.75 * 0.5 / 1e6 * share)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--site", default="wh1")
    ap.add_argument("--agvs", type=int, default=30)
    ap.add_argument("--rate", type=float, default=10.0, help="Hz telemetry vị trí")
    ap.add_argument("--duration", type=float, default=0, help="giây; 0 = chạy mãi")
    ap.add_argument("--scenario", choices=["none", "alarms", "loop"], default="none")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--summary", help="ghi số bản tin đã gửi (JSON) khi kết thúc")
    args = ap.parse_args()
    run(args)


def run(args, stop_flag=None) -> dict:
    rng = random.Random(args.seed)
    site = args.site
    agvs = [Agv(i + 1, rng) for i in range(args.agvs)]
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"fakepub-{site}-{rng.randrange(1 << 30)}")
    c.max_queued_messages_set(0)
    c.connect(args.host, args.port, keepalive=30)
    c.loop_start()

    def pub(topic, obj, qos=0, retain=False):
        c.publish(topic, json.dumps(obj, separators=(",", ":")), qos=qos, retain=retain)

    t0 = time.time()
    now = t0
    pub(f"{site}/ran/G1/ue_map", {"v": 1, "t": iso(now), "sim": True, "cell": "G1",
                                  "map": [{"rnti": a.rnti, "imsi": a.imsi, "since": iso(now)} for a in agvs]}, qos=1, retain=True)
    for a in agvs:
        pub(f"{site}/agv/{a.id}/state", {"v": 1, "t": iso(now), "sim": True, "agv": a.id, "state": "MOVING",
                                         "task": f"T-{a.task_n}"}, qos=1, retain=True)
    sent: dict[str, int] = {a.id: 0 for a in agvs}
    period = 1.0 / args.rate
    k = 0
    miss_total = {n: 0 for n in NODES}
    last_link: dict[str, tuple] = {}
    next_t = t0
    while True:
        next_t += period
        now = time.time()
        if args.duration and now - t0 >= args.duration:
            break
        if stop_flag is not None and stop_flag.is_set():
            break
        el = now - t0
        if args.scenario == "alarms":
            sc = el
        elif args.scenario == "loop":
            sc = el % 120
        else:
            sc = -1

        def on(kind, tid):
            return any(kd == kind and t == tid and s <= sc < e for kd, t, s, e in SCEN)

        full = k % int(round(args.rate)) == 0  # 1 Hz
        for a in agvs:
            a.step(period)
            if on("AGV_LOST", a.id):
                continue
            a.seq += 1
            m = {"v": 1, "t": iso(now), "sim": True, "agv": a.id, "seq": a.seq,
                 "pos": {"x": round(a.x, 2), "y": round(a.y, 2), "hd": round(a.hd, 1) % 360, "v": round(a.speed, 2)}}
            if full:
                n, beam, sinr = a.link()
                if on("LOW_SINR", a.id):
                    sinr = 1.0
                last_link[a.id] = (n, beam, sinr)
                batt = 15.0 if on("LOW_BATT", a.id) else (max(a.batt, 30.0) if a.id == "AGV-13" else a.batt)
                p99 = 80.0 if on("HIGH_RTT", a.id) else round(12 + rng.uniform(0, 10), 1)
                m.update({
                    "imsi": a.imsi, "task": f"T-{a.task_n}",
                    "batt": {"pct": round(batt, 1), "volt": round(44 + batt * 0.05, 1), "eta_min": round(batt * 3)},
                    "radio": {"rsrp": round(-60 - (24 - sinr) * 1.5, 1), "rsrq": round(-9 - max(0, 10 - sinr) * 0.4, 1),
                              "sinr": round(sinr, 1), "pci": 1, "ssb_idx": beam},
                    "rtt_ms": {"p50": round(p99 * 0.45, 1), "p99": p99, "loss": 0.0, "n": 5},
                })
            pub(f"{site}/agv/{a.id}/telemetry", m)
            sent[a.id] += 1
        if full:
            per_node: dict[str, list] = {n: [] for n in NODES}
            for a in agvs:
                if a.id in last_link and not on("AGV_LOST", a.id):
                    per_node[last_link[a.id][0]].append(a)
            ues = []
            for n, lst in per_node.items():
                for a in lst:
                    _, beam, sinr = last_link[a.id]
                    share = 1.0 / max(1, len(lst))
                    dl = 2.0 if on("KPI_DL", a.id) else dl_from_sinr(sinr, share)
                    cqi = max(1, min(15, int(sinr / 2) + 4))
                    ues.append({"rnti": a.rnti, "node": n, "beam_idx": beam, "slot_share": round(share, 3), "cqi": cqi,
                                "mcs_dl": min(27, cqi * 2), "mcs_ul": min(27, cqi * 2 - 2 if cqi > 1 else 0),
                                "bler_dl": 0.08 if sinr < 5 else 0.02, "bler_ul": 0.03, "dl_mbps": round(dl, 2),
                                "ul_mbps": round(dl * 0.35, 2), "pusch_snr": round(sinr - 2, 1)})
            pub(f"{site}/ran/G1/ue", {"v": 1, "t": iso(now), "sim": True, "cell": "G1", "win_s": 1.0, "ues": ues})
            for n, lst in per_node.items():
                share = [0.0] * 8
                for a in lst:
                    share[last_link[a.id][1]] += 1.0 / len(lst)
                miss = 3 if on("SYNC_MISS", n) else 0
                miss_total[n] += miss
                pub(f"{site}/node/{n}/status", {
                    "v": 1, "t": iso(now), "sim": True, "node": n, "fw": "fake-0.1", "uptime_s": int(el),
                    "mode": "SCHEDULE", "sync": "LOCKED", "last_sfn": int(el * 100) % 1024,
                    "beam_cur": max(range(8), key=lambda b: share[b]), "beam_share": [round(s, 3) for s in share],
                    "switches_1s": 40 * len(lst), "sched_rx_1s": 2000 if lst else 0, "sched_late_1s": 0,
                    "sched_miss_1s": miss, "sched_miss_total": miss_total[n], "temp_c": 41.5})
        k += 1
        sl = next_t - time.time()
        if sl > 0:
            time.sleep(sl)
        else:
            next_t = time.time()
    time.sleep(0.5)  # cho paho đẩy nốt hàng đợi
    c.disconnect()
    c.loop_stop()
    summary = {"t0": t0, "t1": time.time(), "site": site, "sent": sent, "total": sum(sent.values())}
    if getattr(args, "summary", None):
        with open(args.summary, "w") as fh:
            json.dump(summary, fh)
    return summary


if __name__ == "__main__":
    main()
