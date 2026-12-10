"""Lõi ingest MEC (W5): ghép dữ liệu, fuse, KPI, cảnh báo.

Không có I/O ở đây: mọi hàm nhận `now` (giây epoch) để test được bằng đồng hồ giả.
Định dạng vào/ra theo hợp đồng v1 ở system/contracts/.
"""
from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone

LOST_S = 3.0          # mất telemetry/heartbeat ≥ 3 s → OFFLINE (khớp luật AGV_LOST)
RADIO_STALE_S = 3.0   # số đo modem/rtt/pin cũ hơn thế thì không dùng cho cảnh báo
RAN_DROP_S = 10.0     # số liệu RAN cũ hơn thế thì fused để null
NODE_STALE_S = 3.0
FORGET_S = 600.0      # xe im lặng quá 10 phút thì thôi phát fused (vẫn còn trong DB)
SAMPLE_KEEP_S = 60.0  # giữ mẫu 1 s tối đa 60 s cho cửa sổ KPI


# ---------------------------------------------------------------- tiện ích
def iso(ts: float) -> str:
    """epoch → '2026-12-10T08:15:02.120Z' (đúng mẫu common.t)."""
    d = datetime.fromtimestamp(ts, tz=timezone.utc)
    return d.strftime("%Y-%m-%dT%H:%M:%S.") + f"{d.microsecond // 1000:03d}Z"


def parse_t(s: str | None) -> float | None:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def percentile(vals, p: float) -> float | None:
    """Phân vị kiểu nội suy tuyến tính (giống numpy mặc định). p trong 0..100."""
    xs = sorted(v for v in vals if v is not None)
    if not xs:
        return None
    k = (len(xs) - 1) * p / 100.0
    lo = math.floor(k)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def r1(v):
    return None if v is None else round(float(v), 1)


def r2(v):
    return None if v is None else round(float(v), 2)


# ---------------------------------------------------------------- registry
class Registry:
    """Danh mục kho: imsi ↔ agv_id, nút, bảng beam. Đọc từ registry.json (schema registry)."""

    def __init__(self, reg: dict):
        self.raw = reg
        self.site = reg["site"]
        self.agvs = [a["agv"] for a in reg["agvs"]]
        self.imsi_to_agv = {a["imsi"]: a["agv"] for a in reg["agvs"]}
        self.agv_to_imsi = {a["agv"]: a["imsi"] for a in reg["agvs"]}
        self.beam_deg = {b["idx"]: b["deg"] for b in reg["beams"]}
        self.nodes = {n["id"]: n for n in reg["nodes"]}

    def beam_from_ssb(self, node: str | None, ssb_idx: int | None) -> int | None:
        if node is None or ssb_idx is None or node not in self.nodes:
            return None
        tbl = self.nodes[node].get("ssb_to_beam") or []
        return tbl[ssb_idx] if 0 <= ssb_idx < len(tbl) else None


# ---------------------------------------------------------------- trạng thái
@dataclass
class AgvRec:
    agv: str
    site: str
    # agent
    pos: dict | None = None
    t_meas: float | None = None        # t của telemetry mới nhất (thời điểm đo)
    rx_last: float | None = None       # lúc nhận telemetry mới nhất (đồng hồ MEC)
    first_seen: float | None = None
    seq: int | None = None
    imsi_seen: str | None = None
    task: str | None = None
    batt: dict | None = None
    batt_t: float | None = None
    radio: dict | None = None
    radio_t: float | None = None
    rtt: dict | None = None
    rtt_t: float | None = None
    sim: bool = False
    # state
    state: str | None = None
    lwt: bool = False
    lwt_rx: float | None = None
    # RAN (đã ghép qua rnti → imsi → agv)
    ran: dict | None = None
    ran_t: float | None = None
    ran_cell: str | None = None
    ran_sim: bool = False
    # cửa sổ mẫu cho KPI: (t, giá trị)
    dl_samples: deque = field(default_factory=lambda: deque(maxlen=200))
    sinr_samples: deque = field(default_factory=lambda: deque(maxlen=200))
    rtt_samples: deque = field(default_factory=lambda: deque(maxlen=200))

    def heartbeat_age(self, now: float) -> float:
        if self.rx_last is None:
            return math.inf
        return max(0.0, now - self.rx_last)

    def online(self, now: float) -> bool:
        return not self.lwt and self.heartbeat_age(now) < LOST_S


@dataclass
class Counters:
    rx_total: int = 0
    rx_telemetry: int = 0
    rx_invalid: int = 0
    seq_gaps: int = 0
    seq_lost: int = 0
    unknown_rnti: int = 0
    imsi_mismatch: int = 0
    fused_pub: int = 0


class Fleet:
    """Toàn bộ trạng thái sống của các site. Một luồng duy nhất gọi vào (không cần khoá)."""

    def __init__(self, registry: Registry, rules: list[dict]):
        self.reg = registry
        self.rules = rules
        self.agvs: dict[tuple[str, str], AgvRec] = {}
        self.ue_maps: dict[tuple[str, str], dict[int, str]] = {}   # (site, cell) → rnti → imsi
        self.nodes: dict[tuple[str, str], tuple[float, dict]] = {}  # (site, node) → (rx, status)
        self.sites: set[str] = {registry.site}
        self.c = Counters()
        self.alarms = AlarmEngine(rules)
        self._win = {r["metric"]: r.get("win_s") for r in rules}
        kpi_rule = next((r for r in rules if r["type"] == "KPI_DL"), None)
        self.kpi_dl_thr = kpi_rule["threshold"] if kpi_rule else 5.0
        self.kpi_win_s = (kpi_rule or {}).get("win_s", 10.0)

    # ---- tra cứu
    def rec(self, site: str, agv: str) -> AgvRec:
        k = (site, agv)
        r = self.agvs.get(k)
        if r is None:
            r = self.agvs[k] = AgvRec(agv=agv, site=site)
            self.sites.add(site)
        return r

    # ---- nạp bản tin nguồn
    def on_telemetry(self, site: str, m: dict, now: float) -> None:
        r = self.rec(site, m["agv"])
        self.c.rx_telemetry += 1
        seq = m["seq"]
        if r.seq is not None and seq > r.seq + 1:
            self.c.seq_gaps += 1
            self.c.seq_lost += seq - r.seq - 1
        r.seq = seq
        t = parse_t(m["t"]) or now
        r.pos, r.t_meas, r.rx_last = m["pos"], t, now
        if r.first_seen is None:
            r.first_seen = now
        r.sim = bool(m.get("sim", False))
        if r.lwt:  # agent sống lại sau LWT
            r.lwt = False
        if "task" in m:
            r.task = m["task"]
        if "imsi" in m:
            r.imsi_seen = m["imsi"]
            want = self.reg.agv_to_imsi.get(r.agv)
            if want and want != m["imsi"]:
                self.c.imsi_mismatch += 1
        if "batt" in m:
            r.batt, r.batt_t = m["batt"], now
        if "radio" in m:
            r.radio, r.radio_t = m["radio"], now
            if m["radio"].get("sinr") is not None:
                r.sinr_samples.append((now, m["radio"]["sinr"]))
        if "rtt_ms" in m:
            r.rtt, r.rtt_t = m["rtt_ms"], now
            r.rtt_samples.append((now, m["rtt_ms"]["p99"]))

    def on_state(self, site: str, m: dict, now: float) -> None:
        r = self.rec(site, m["agv"])
        if m.get("lwt"):
            r.lwt, r.lwt_rx = True, now
            return
        r.state = m["state"]
        if "task" in m:
            r.task = m["task"]

    def on_ue_map(self, site: str, m: dict, now: float) -> None:
        # bản đầy đủ thay bản cũ
        self.ue_maps[(site, m["cell"])] = {e["rnti"]: e["imsi"] for e in m["map"]}

    def resolve_rnti(self, site: str, cell: str, rnti: int) -> tuple[str | None, str | None]:
        imsi = self.ue_maps.get((site, cell), {}).get(rnti)
        return imsi, (self.reg.imsi_to_agv.get(imsi) if imsi else None)

    def on_ran_ue(self, site: str, m: dict, now: float) -> list[tuple]:
        """Ghép từng UE sang AGV. Trả về [(ue, imsi, agv)] để ghi bảng thô."""
        out = []
        for ue in m["ues"]:
            imsi, agv = self.resolve_rnti(site, m["cell"], ue["rnti"])
            out.append((ue, imsi, agv))
            if agv is None:
                self.c.unknown_rnti += 1
                continue
            r = self.rec(site, agv)
            r.ran, r.ran_t, r.ran_cell, r.ran_sim = ue, now, m["cell"], bool(m.get("sim", False))
            r.dl_samples.append((now, ue["dl_mbps"]))
        return out

    def on_node_status(self, site: str, m: dict, now: float) -> None:
        self.nodes[(site, m["node"])] = (now, m)
        self.sites.add(site)

    # ---- số đo cho cảnh báo
    @staticmethod
    def _win_vals(dq: deque, now: float, win: float) -> list[float]:
        while dq and now - dq[0][0] > SAMPLE_KEEP_S:
            dq.popleft()
        return [v for (ts, v) in dq if now - ts <= win]

    def agv_metrics(self, r: AgvRec, now: float) -> dict:
        hb = r.heartbeat_age(now)
        if r.lwt:
            lwt_age = now - (r.lwt_rx or now)
            hb = max(hb if math.isfinite(hb) else 0.0, LOST_S, lwt_age)
        fresh = lambda ts: ts is not None and now - ts < RADIO_STALE_S  # noqa: E731
        dl_win = self._win.get("dl_p5_mbps") or 10.0
        dl = self._win_vals(r.dl_samples, now, dl_win)
        return {
            "heartbeat_age_s": hb if math.isfinite(hb) else None,
            "sinr": r.radio.get("sinr") if (r.radio and fresh(r.radio_t)) else None,
            "rtt_p99_ms": r.rtt["p99"] if (r.rtt and fresh(r.rtt_t)) else None,
            "batt_pct": r.batt["pct"] if (r.batt and fresh(r.batt_t)) else None,
            # cần ≥ 3 mẫu 1 s mới tính phân vị, tránh báo động lúc xe vừa kết nối
            "dl_p5_mbps": percentile(dl, 5) if len(dl) >= 3 else None,
        }

    def node_metrics(self, site: str, node: str, now: float) -> dict:
        rx, st = self.nodes[(site, node)]
        return {"sched_miss_1s": st["sched_miss_1s"] if now - rx < NODE_STALE_S else None}

    # ---- fuse
    def fuse_one(self, r: AgvRec, now: float, active: list[str]) -> dict | None:
        if r.pos is None or r.heartbeat_age(now) > FORGET_S:
            return None
        online = r.online(now)
        state = r.state or "IDLE"
        if not online:
            state = "OFFLINE"
        radio = r.radio if r.radio else {}
        ran = r.ran if (r.ran and r.ran_t is not None and now - r.ran_t <= RAN_DROP_S) else None
        node = ran.get("node") if ran else None
        beam = ran.get("beam_idx") if ran else None
        if beam is None and node is not None:
            beam = self.reg.beam_from_ssb(node, radio.get("ssb_idx"))
        imsi = self.reg.agv_to_imsi.get(r.agv) or r.imsi_seen
        rnti = ran.get("rnti") if ran else None
        node_age = None
        if node is not None and (r.site, node) in self.nodes:
            node_age = int(max(0.0, now - self.nodes[(r.site, node)][0]) * 1000)
        batt = None
        if r.batt:
            batt = {k: r.batt[k] for k in ("pct", "volt", "eta_min") if k in r.batt}
        rtt = {"p50": r.rtt["p50"], "p99": r.rtt["p99"]} if r.rtt else None
        f = {
            "v": 1,
            "t": iso(now),
            "agv": r.agv,
            "state": state,
            "pos": r.pos,
            "batt": batt,
            "task": r.task,
            "imsi": imsi,
            "rnti": rnti,
            "node": node,
            "beam_idx": beam,
            "beam_deg": self.reg.beam_deg.get(beam) if beam is not None else None,
            "rsrp": radio.get("rsrp"),
            "rsrq": radio.get("rsrq"),
            "sinr": radio.get("sinr"),
            "cqi": ran.get("cqi") if ran else None,
            "mcs": ran.get("mcs_dl") if ran else None,
            "bler": ran.get("bler_dl") if ran else None,
            "dl_mbps": ran.get("dl_mbps") if ran else None,
            "ul_mbps": ran.get("ul_mbps") if ran else None,
            "rtt_ms": rtt,
            "alarms": active,
            "age_ms": {
                "agent": int(max(0.0, now - r.t_meas) * 1000) if r.t_meas else None,
                "ran": int(max(0.0, now - r.ran_t) * 1000) if ran else None,
                "node": node_age,
            },
        }
        if r.sim or (ran is not None and r.ran_sim):
            f["sim"] = True
        return f

    def kpi(self, site: str, now: float) -> dict:
        win = float(self.kpi_win_s)
        recs = [r for (s, _), r in self.agvs.items() if s == site]
        online = [r for r in recs if r.online(now)]
        dl_all, sinr_all, rtt_all, passed = [], [], [], 0
        for r in online:
            dl = self._win_vals(r.dl_samples, now, win)
            dl_all += dl
            sinr_all += self._win_vals(r.sinr_samples, now, win)
            rtt_all += self._win_vals(r.rtt_samples, now, win)
            p5 = percentile(dl, 5)
            if p5 is not None and p5 >= self.kpi_dl_thr:
                passed += 1
        total = len(self.reg.agvs) if site in (self.reg.site, self.reg.site + "-bare") else len(recs)
        k = {
            "v": 1,
            "t": iso(now),
            "win_s": win,
            "agv_total": max(total, len(recs)),
            "agv_online": len(online),
            "agv_pass": passed,
            "dl_p5_mbps": r2(percentile(dl_all, 5)),
            "sinr_p5_db": r1(percentile(sinr_all, 5)),
            "rtt_p99_ms": r1(percentile(rtt_all, 99)),
            "alarms_active": self.alarms.active_count(site),
        }
        if any(r.sim for r in recs):
            k["sim"] = True
        return k

    def tick(self, now: float) -> tuple[list[tuple[str, dict]], list[tuple[str, dict]], list[tuple[str, dict, dict]]]:
        """Một nhịp fuse (2 Hz). Trả (fused, kpi, alarm_events) dạng (topic, payload[, info])."""
        events = []
        for (site, _), r in list(self.agvs.items()):
            if r.pos is None:
                continue
            events += self.alarms.evaluate(site, "agv", r.agv, self.agv_metrics(r, now), now,
                                           pos=r.pos, sim=r.sim)
        for (site, node) in list(self.nodes):
            _, st = self.nodes[(site, node)]
            events += self.alarms.evaluate(site, "node", node, self.node_metrics(site, node, now), now,
                                           sim=bool(st.get("sim", False)))
        fused = []
        for (site, _), r in list(self.agvs.items()):
            f = self.fuse_one(r, now, self.alarms.active_types(site, "agv", r.agv))
            if f is not None:
                fused.append((f"{site}/agv/{r.agv}/fused", f))
        kpis = [(f"{s}/kpi", self.kpi(s, now)) for s in sorted(self.sites)]
        alarm_msgs = [(f"{site}/alarm", msg, info) for (site, msg, info) in events]
        self.c.fused_pub += len(fused)
        return fused, kpis, alarm_msgs


# ---------------------------------------------------------------- cảnh báo
@dataclass
class _AState:
    active: bool = False
    since: float | None = None      # điều kiện (bật hoặc tắt) bắt đầu đúng từ lúc nào
    alarm_id: str | None = None
    raised_t: float | None = None


def _cmp(op: str, a: float, b: float) -> bool:
    return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]


def _clear_ok(op: str, value: float, clear: float) -> bool:
    # với '<'/'<=': tắt khi ≥ clear; với '>'/'>=': tắt khi ≤ clear
    return value >= clear if op in ("<", "<=") else value <= clear


def _fmt(v) -> str:
    if v is None:
        return "–"
    v = float(v)
    return f"{v:.0f}" if abs(v - round(v)) < 1e-9 else f"{v:.1f}"


class AlarmEngine:
    """Bật khi điều kiện đúng liên tục hold_s; tắt khi qua ngưỡng clear liên tục hold_s.
    Giá trị None (chưa có số liệu / số liệu cũ) giữ nguyên trạng thái và xoá bộ đếm thời gian."""

    def __init__(self, rules: list[dict]):
        self.rules = rules
        self.st: dict[tuple[str, str, str, str], _AState] = {}   # (site, type, kind, id)

    def evaluate(self, site: str, kind: str, tid: str, metrics: dict, now: float,
                 pos: dict | None = None, sim: bool = False) -> list[tuple[str, dict, dict]]:
        out = []
        for rule in self.rules:
            if rule["target"] != kind or rule["metric"] not in metrics:
                continue
            val = metrics[rule["metric"]]
            key = (site, rule["type"], kind, tid)
            s = self.st.setdefault(key, _AState())
            if val is None:
                s.since = None
                continue
            if not s.active:
                if _cmp(rule["op"], val, rule["threshold"]):
                    s.since = now if s.since is None else s.since
                    if now - s.since >= rule["hold_s"]:
                        s.active, s.since, s.raised_t = True, None, now
                        stamp = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y%m%dT%H%M%S") + f"{int(now * 1000) % 1000:03d}Z"
                        s.alarm_id = f"{rule['type']}:{tid}:{stamp}"
                        out.append(self._msg(site, rule, s, "RAISED", kind, tid, val, now, pos, sim))
                else:
                    s.since = None
            else:
                if _clear_ok(rule["op"], val, rule["clear"]):
                    s.since = now if s.since is None else s.since
                    if now - s.since >= rule["hold_s"]:
                        out.append(self._msg(site, rule, s, "CLEARED", kind, tid, val, now, pos, sim))
                        s.active, s.since, s.alarm_id = False, None, None
                else:
                    s.since = None
        return out

    def _msg(self, site, rule, s: _AState, state, kind, tid, val, now, pos, sim):
        text = rule["msg"].replace("{id}", tid).replace("{value}", _fmt(val)).replace("{threshold}", _fmt(rule["threshold"]))
        if state == "CLEARED":
            sign = "≥" if rule["op"] in ("<", "<=") else "≤"
            text = f"Đã hết {rule['type']}: {tid} = {_fmt(val)} (tắt khi {sign} {_fmt(rule['clear'])})"
        m = {
            "v": 1,
            "t": iso(now),
            "id": s.alarm_id,
            "type": rule["type"],
            "state": state,
            "severity": rule["severity"],
            "target": {"kind": kind, "id": tid},
            "value": None if val is None else round(float(val), 2),
            "threshold": rule["threshold"],
            "msg": text[:160],
        }
        if pos is not None:
            m["pos"] = pos
        if sim:
            m["sim"] = True
        return (site, m, {"raised_t": s.raised_t})

    def active_types(self, site: str, kind: str, tid: str) -> list[str]:
        return [k[1] for k, s in self.st.items() if s.active and k[0] == site and k[2] == kind and k[3] == tid]

    def active_count(self, site: str) -> int:
        return sum(1 for k, s in self.st.items() if s.active and k[0] == site)


def now_s() -> float:
    return time.time()
