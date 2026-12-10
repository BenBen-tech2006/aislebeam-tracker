"""Vòng lặp giả lập: đội xe + kênh + RAN → bản tin MQTT đúng chuẩn W0.

Mỗi bước dt = 0.1 s:
  * Đội xe di chuyển, đổi trạng thái, hao pin (fleet.py).
  * Lớp vô tuyến tính cho hai kịch bản trên cùng quỹ đạo xe: AisleBeam (gốc wh1, cell G1 với 3 nút)
    và cell trần (gốc wh1-bare, 3 cell C1–C3 omni trên trần).
  * Publish: telemetry 10 Hz (pos; batt/radio/rtt 1 Hz, lệch pha theo xe), state khi đổi (retain),
    ran/{cell}/ue 1 Hz, ran/{cell}/ue_map khi bảng đổi (retain), node/{id}/status 1 Hz (chỉ wh1).
  * Tuỳ chọn --emit-fused: tự sinh {site}/agv/{id}/fused 2 Hz và {site}/kpi 1 Hz để dashboard (W6)
    chạy được khi backend (W5) chưa sẵn. Khi có W5 thì tắt, để ingest làm việc này.
"""
from __future__ import annotations

import json
import math
import sys
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from . import channel as chm
from .fleet import Fleet
from .radio import Fading, aisle_beam, bare_cells, beam_deg, derived

HERE = Path(__file__).resolve().parent
REGISTRY = HERE.parents[1] / "contracts" / "config" / "registry.example.json"
BARE_CELLS = ["C1", "C2", "C3"]
AB_CELL = "G1"


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


@dataclass
class SimConfig:
    n_agv: int = 30
    dt: float = 0.1
    seed: int = 1
    channel: chm.ChannelConfig = field(default_factory=chm.ChannelConfig)
    fading_db: float = 1.5            # σ fading chậm (dB); 0 = tắt (dùng khi nghiệm thu)
    fading_tau: float = 2.0
    err_per_h: float = 1.0            # lỗi ngẫu nhiên mỗi xe mỗi giờ chạy
    drain: float = 1.0                # hệ số hao pin (>1 để thấy xe đi sạc sớm hơn trong video)
    sites: tuple = ("wh1", "wh1-bare")
    emit_fused: bool = False
    registry: str = str(REGISTRY)
    scenario: list = field(default_factory=list)
    start: datetime | None = None
    ho_margin_db: float = 3.0         # cell trần: handover khi cell khác tốt hơn margin trong ho_ttt_s
    ho_ttt_s: float = 0.5


class Simulator:
    def __init__(self, cfg: SimConfig, sink):
        self.cfg, self.sink = cfg, sink
        reg = json.loads(Path(cfg.registry).read_text(encoding="utf-8"))
        self.reg = reg
        nodes = reg["nodes"]
        self.node_ids = [n["id"] for n in nodes]
        ccfg = cfg.channel
        ccfg.node_x = tuple(n["x"] for n in nodes)
        ccfg.node_y, ccfg.node_z, ccfg.tilt_deg = nodes[0]["y"], nodes[0]["z"], nodes[0]["tilt_deg"]
        self.ch = chm.load(ccfg)
        self.rng = np.random.default_rng(cfg.seed)
        agvs = reg["agvs"][: cfg.n_agv]
        self.fleet = Fleet(len(agvs), [a["imsi"] for a in agvs], self.rng, cfg.err_per_h, cfg.drain)
        for a, r in zip(self.fleet.agvs, agvs):
            a.name = r["agv"]
        n = len(agvs)
        self.n = n
        self.t = 0.0
        self.k = 0
        self.t0 = cfg.start or datetime.now(timezone.utc)
        self.fade = {s: Fading(n, cfg.fading_db, cfg.fading_tau, self.rng) for s in cfg.sites}
        self.seq = {s: [0] * n for s in cfg.sites}
        self.state_pub = {s: [None] * n for s in cfg.sites}
        self.ring = {s: dict(sinr=np.full((10, n), np.nan), rate=np.zeros((10, n)), s_mw=np.full((10, n), np.nan),
                             nsrv=np.zeros((10, n)), srv=np.full((10, n), -1), beam=np.full((10, n), -1))
                     for s in cfg.sites}
        self.share_ring = np.zeros((10, len(nodes), 8))
        self.beam_cur = [4] * len(nodes)
        self.node_fault = [0.0] * len(nodes)        # thời điểm hết lỗi mất lịch
        self.miss_total = [0] * len(nodes)
        # RAN: (cell, rnti, since) theo xe
        self.att = {s: [None] * n for s in cfg.sites}
        self.ho_timer = np.zeros(n)
        self.map_dirty = {s: set() for s in cfg.sites}
        self.radio_last = {s: [None] * n for s in cfg.sites}   # dict derived 1 Hz gần nhất
        self.t_ran = None
        self.kpi_hist = {s: deque(maxlen=10) for s in cfg.sites}
        self.events = sorted(cfg.scenario, key=lambda e: e["at"])
        self.last = {}

    # ---------- tiện ích ----------
    def now(self):
        return self.t0 + timedelta(seconds=self.t)

    def ts(self):
        return iso(self.now())

    def pub(self, topic, payload, qos=0, retain=False):
        if self.sink is not None:
            self.sink.publish(topic, payload, qos, retain, self.t)

    def _new_rnti(self, site):
        used = {x[1] for x in self.att[site] if x}
        while True:
            r = int(self.rng.integers(0x4601, 0xFFEF))
            if r not in used:
                return r

    def _attach(self, site, i, cell):
        old = self.att[site][i]
        self.att[site][i] = (cell, self._new_rnti(site), self.ts())
        if cell:
            self.map_dirty[site].add(cell)
        if old:
            self.map_dirty[site].add(old[0])

    def _detach(self, site, i):
        old = self.att[site][i]
        if old:
            self.map_dirty[site].add(old[0])
        self.att[site][i] = None

    # ---------- kịch bản ----------
    def _run_events(self):
        while self.events and self.events[0]["at"] <= self.t:
            e = self.events.pop(0)
            do, tg, dur = e["do"], e.get("target"), float(e.get("dur", 20))
            if do == "agv_error":
                a = self._agv(tg)
                if a and a.online:
                    self.fleet.fault(a, dur, e.get("code"))
            elif do == "agv_offline":
                a = self._agv(tg)
                if a and a.online:
                    a.online, a.offline_t = False, self.t + dur
                    a.v = 0.0
                    for s in self.cfg.sites:
                        self._detach(s, a.i)
                        self.pub(f"{s}/agv/{a.name}/state", {"v": 1, "agv": a.name, "state": "OFFLINE", "lwt": True}, 1, True)
                        self.state_pub[s][a.i] = "OFFLINE"
            elif do == "node_sched_loss":
                j = self.node_ids.index(tg)
                self.node_fault[j] = self.t + dur
            print(f"[scenario] t={self.t:.1f}s {do} {tg} {dur:.0f}s", file=sys.stderr, flush=True)
        for a in self.fleet.agvs:
            if not a.online and self.t >= a.offline_t:
                a.online = True

    def _agv(self, name):
        return next((a for a in self.fleet.agvs if a.name == name), None)

    # ---------- một bước ----------
    def step(self):
        cfg, dt = self.cfg, self.cfg.dt
        self.t = round(self.t + dt, 6)
        self.k += 1
        self._run_events()
        self.fleet.step(dt)
        A = self.fleet.agvs
        pos = np.array([a.pos() for a in A])
        g = self.ch.idx(pos[:, 0], pos[:, 1])
        active = np.array([a.online for a in A])
        sec = int(self.t)
        fb = np.array([(sec % 8) if self.t < f else -1 for f in self.node_fault])
        slot = self.k % 10
        for s in cfg.sites:
            fade = self.fade[s].step(dt)
            for i, a in enumerate(A):           # gắn mạng
                if a.online and self.att[s][i] is None:
                    self._attach(s, i, AB_CELL if s == "wh1" else None)
            if s == "wh1":
                r = aisle_beam(self.ch, g, active, fb, fade)
                self.share_ring[slot] = r["share"]
                for j in range(len(self.node_ids)):
                    if r["load"][j]:
                        mine = np.where(r["node"] == j)[0]
                        self.beam_cur[j] = int(r["beam"][self.rng.choice(mine)])
                srv = r["node"]
            else:
                att = np.array([BARE_CELLS.index(x[0]) if x and x[0] else -1 for x in self.att[s]])
                r0 = bare_cells(self.ch, g, active, None)
                # handover có trễ: cell tốt nhất hơn cell đang gắn ≥ margin liên tục TTT
                O = self.ch.omni[:, g]
                for i in range(self.n):
                    if not active[i]:
                        continue
                    if att[i] < 0:
                        att[i] = r0["best"][i]
                        self.att[s][i] = (BARE_CELLS[att[i]], self.att[s][i][1], self.att[s][i][2])
                        self.map_dirty[s].add(BARE_CELLS[att[i]])
                        continue
                    better = 10 * np.log10(O[r0["best"][i], i] / O[att[i], i]) > cfg.ho_margin_db
                    self.ho_timer[i] = self.ho_timer[i] + dt if better else 0.0
                    if self.ho_timer[i] >= cfg.ho_ttt_s:
                        att[i] = r0["best"][i]; self.ho_timer[i] = 0.0
                        self._attach(s, i, BARE_CELLS[att[i]])
                r = bare_cells(self.ch, g, active, att, fade)
                srv = r["cell"]
            R = self.ring[s]
            R["sinr"][slot], R["rate"][slot], R["s_mw"][slot] = r["sinr"], r["rate"], r["s_mw"]
            R["nsrv"][slot], R["srv"][slot] = r["nsrv"], srv
            R["beam"][slot] = r.get("beam", np.full(self.n, -1))
            self.last[s] = r
        self._publish(slot)

    # ---------- bản tin ----------
    def _publish(self, slot):
        cfg = self.cfg
        t = self.ts()
        A = self.fleet.agvs
        for s in cfg.sites:
            for i, a in enumerate(A):
                if not a.online:
                    continue
                st = a.state
                if self.state_pub[s][i] != st:
                    m = {"v": 1, "t": t, "sim": True, "agv": a.name, "state": st, "task": a.task}
                    if st == "ERROR":
                        m["err_code"], m["err_msg"] = a.err
                    self.pub(f"{s}/agv/{a.name}/state", m, 1, True)
                    self.state_pub[s][i] = st
                x, y = a.pos()
                m = {"v": 1, "t": t, "sim": True, "agv": a.name, "seq": self.seq[s][i],
                     "pos": {"x": round(x, 2), "y": round(y, 2), "hd": round(a.hd % 360, 1) % 360, "v": round(a.v, 2)}}
                self.seq[s][i] += 1
                if (self.k + i) % 10 == 0:
                    rd = self._radio_1s(s, i, a)
                    m["imsi"], m["task"] = a.imsi, a.task
                    eta = a.batt / (a.drain_hist * 60) if a.state != "CHARGING" else None
                    m["batt"] = {"pct": round(a.batt, 1), "volt": round(44.0 + 0.055 * a.batt, 2),
                                 "eta_min": None if eta is None else round(min(eta, 9999), 0)}
                    if rd:
                        m["radio"] = {"rsrp": rd["rsrp"], "rsrq": rd["rsrq"], "sinr": rd["sinr"],
                                      "pci": rd["pci"], "ssb_idx": rd["ssb"]}
                        m["rtt_ms"] = {"p50": rd["p50"], "p99": rd["p99"], "loss": rd["loss"], "n": 5}
                self.pub(f"{s}/agv/{a.name}/telemetry", m)
            for cell in sorted(self.map_dirty[s]):
                self.pub(f"{s}/ran/{cell}/ue_map", {"v": 1, "t": t, "sim": True, "cell": cell, "map": [
                    {"rnti": x[1], "imsi": A[i].imsi, "since": x[2]} for i, x in enumerate(self.att[s]) if x and x[0] == cell]}, 1, True)
            self.map_dirty[s].clear()
        if slot == 0:
            self._publish_1s(t)
        if cfg.emit_fused and slot % 5 == 0:
            self._publish_fused(t, slot == 0)

    def _window(self, s, i):
        R = self.ring[s]
        sv = R["sinr"][:, i]
        ok = ~np.isnan(sv)
        if not ok.any():
            return None
        def mode(v):
            v = v[v >= 0]
            return int(np.bincount(v).argmax()) if len(v) else -1
        return dict(sinr=float(np.mean(sv[ok])), rate=float(np.mean(R["rate"][ok, i])),
                    s_mw=float(np.mean(R["s_mw"][ok, i])), nsrv=float(np.mean(R["nsrv"][ok, i])),
                    srv=mode(R["srv"][:, i]), beam=mode(R["beam"][:, i]))

    def _radio_1s(self, s, i, a):
        w = self._window(s, i)
        if w is None:
            return None
        ul_extra = self.cfg.channel.pt_ul_dbm - (self.cfg.channel.pt_dbm - self.cfg.channel.loss_db) if s == "wh1" \
            else self.cfg.channel.pt_ul_dbm - self.cfg.channel.pt_dbm
        d = derived(s, w["s_mw"], w["sinr"], w["nsrv"], a.state == "MOVING", self.rng, ul_extra)
        d["sinr"] = round(float(np.clip(w["sinr"], -30, 60)), 1)
        d["dl"] = round(w["rate"] * (1 + 0.03 * self.rng.standard_normal()), 2)
        d["dl"] = max(d["dl"], 0.0)
        d["share"] = round(1 / max(w["nsrv"], 1), 4)
        d["node"] = self.node_ids[w["srv"]] if s == "wh1" and w["srv"] >= 0 else None
        d["beam"] = w["beam"] if s == "wh1" and w["beam"] >= 0 else None
        d["pci"] = 1 if s == "wh1" else (w["srv"] + 1 if w["srv"] >= 0 else None)
        d["ssb"] = d["beam"] if s == "wh1" else 0
        d["t"] = self.t
        self.radio_last[s][i] = d
        return d

    def _publish_1s(self, t):
        A = self.fleet.agvs
        for s in self.cfg.sites:
            cells = [AB_CELL] if s == "wh1" else BARE_CELLS
            ues = {c: [] for c in cells}
            for i, a in enumerate(A):
                x = self.att[s][i]
                if not a.online or not x:
                    continue
                d = self.radio_last[s][i] if self.radio_last[s][i] and self.t - self.radio_last[s][i]["t"] < 1.05 \
                    else self._radio_1s(s, i, a)
                if not d:
                    continue
                ue = {"rnti": x[1], "node": d["node"], "beam_idx": d["beam"], "slot_share": d["share"], "cqi": d["cqi"],
                      "mcs_dl": d["mcs"], "mcs_ul": max(0, d["mcs"] - 4), "bler_dl": d["bler"],
                      "bler_ul": round(min(1.0, d["bler"] * 0.8), 3), "dl_mbps": d["dl"], "ul_mbps": d["ul"],
                      "pusch_snr": d["pusch_snr"]}
                ues[x[0]].append(ue)
            for c in cells:
                self.pub(f"{s}/ran/{c}/ue", {"v": 1, "t": t, "sim": True, "cell": c, "win_s": 1.0, "ues": ues[c]})
        self.t_ran = self.t
        if "wh1" in self.cfg.sites:
            share = self.share_ring.mean(0)
            for j, nid in enumerate(self.node_ids):
                fault = self.t < self.node_fault[j]
                sh = share[j]
                tot = sh.sum()
                sh = sh / tot if tot > 0 else np.zeros(8)
                rx = 0 if fault else 2000
                miss = 2000 if fault else 0
                self.miss_total[j] += miss
                sw = 1 if fault else int(round(2000 * (1 - float((sh ** 2).sum())))) if tot > 0 else 0
                self.pub(f"wh1/node/{nid}/status", {
                    "v": 1, "t": t, "sim": True, "node": nid, "fw": "ab-sim-1.0", "uptime_s": int(self.t) + 86400,
                    "mode": "FALLBACK_RR" if fault else "SCHEDULE", "sync": "LOCKED",
                    "last_sfn": int(self.t * 100) % 1024, "beam_cur": int(int(self.t) % 8 if fault else self.beam_cur[j]),
                    "beam_share": [round(float(v), 4) for v in sh], "switches_1s": min(sw, 2000),
                    "sched_rx_1s": rx, "sched_late_1s": 0, "sched_miss_1s": miss,
                    "sched_miss_total": self.miss_total[j], "temp_c": round(41 + 2 * math.sin(self.t / 300) + 0.3 * self.rng.standard_normal(), 1)})

    def _publish_fused(self, t, kpi_tick):
        """Bản fused/kpi rút gọn (không thay ingest W5): cảnh báo tức thời, không có hold/hysteresis."""
        A = self.fleet.agvs
        for s in self.cfg.sites:
            samples = []
            for i, a in enumerate(A):
                if not a.online:
                    continue
                d = self.radio_last[s][i]
                x = self.att[s][i]
                x_, y_ = a.pos()
                al = []
                if d:
                    if d["sinr"] < 3: al.append("LOW_SINR")
                    if d["dl"] < 5: al.append("KPI_DL")
                    if d["p99"] > 50: al.append("HIGH_RTT")
                    samples.append((a.name, d["dl"], d["sinr"], d["p99"]))
                if a.batt < 20: al.append("LOW_BATT")
                m = {"v": 1, "t": t, "sim": True, "agv": a.name, "state": a.state,
                     "pos": {"x": round(x_, 2), "y": round(y_, 2), "hd": round(a.hd % 360, 1) % 360, "v": round(a.v, 2)},
                     "batt": {"pct": round(a.batt, 1)}, "task": a.task, "imsi": a.imsi,
                     "rnti": x[1] if x else None, "node": d["node"] if d else None,
                     "beam_idx": d["beam"] if d else None, "beam_deg": beam_deg(d["beam"]) if d and d["beam"] is not None else None,
                     "rsrp": d["rsrp"] if d else None, "rsrq": d["rsrq"] if d else None, "sinr": d["sinr"] if d else None,
                     "cqi": d["cqi"] if d else None, "mcs": d["mcs"] if d else None, "bler": d["bler"] if d else None,
                     "dl_mbps": d["dl"] if d else None, "ul_mbps": d["ul"] if d else None,
                     "rtt_ms": {"p50": d["p50"], "p99": d["p99"]} if d else None, "alarms": al,
                     "age_ms": {"agent": int((self.t - d["t"]) * 1000) if d else None,
                                "ran": int((self.t - self.t_ran) * 1000) if self.t_ran is not None else None,
                                "node": (int((self.t - self.t_ran) * 1000) if self.t_ran is not None else None) if s == "wh1" else None}}
                self.pub(f"{s}/agv/{a.name}/fused", m)
            if kpi_tick:
                self.kpi_hist[s].append(samples)
                allv = [x for sec in self.kpi_hist[s] for x in sec]
                per = {}
                for nm, dl, _, _ in allv:
                    per.setdefault(nm, []).append(dl)
                self.pub(f"{s}/kpi", {
                    "v": 1, "t": t, "sim": True, "win_s": float(len(self.kpi_hist[s])), "agv_total": self.n,
                    "agv_online": sum(a.online for a in A),
                    "agv_pass": sum(1 for v in per.values() if np.percentile(v, 5) >= 5),
                    "dl_p5_mbps": round(float(np.percentile([x[1] for x in allv], 5)), 2) if allv else None,
                    "sinr_p5_db": round(float(np.percentile([x[2] for x in allv], 5)), 2) if allv else None,
                    "rtt_p99_ms": round(float(np.percentile([x[3] for x in allv], 99)), 1) if allv else None,
                    "alarms_active": 0}, 0, True)
