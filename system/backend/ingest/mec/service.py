"""Dịch vụ ingest MEC (W5): MQTT → ghép/fuse/cảnh báo → MQTT + TimescaleDB.

Luồng:
  paho (luồng mạng)  --queue-->  vòng xử lý (1 luồng: nạp bản tin, nhịp fuse 2 Hz)  --buffer-->  DbWriter (luồng ghi, COPY mỗi 0.25 s)
Chạy: python -m mec.service   (cấu hình qua biến môi trường, xem README)
"""
from __future__ import annotations

import json
import logging
import os
import queue
import signal
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt

from .core import Fleet, Registry, percentile

log = logging.getLogger("mec.ingest")

ENV = os.environ.get
MQTT_HOST = ENV("MQTT_HOST", "localhost")
MQTT_PORT = int(ENV("MQTT_PORT", "1883"))
PG_DSN = ENV("PG_DSN", "postgresql://mec:mec@localhost:5432/mec")
# trong repo: system/backend/ingest/mec/service.py → system/contracts; trong image: CONTRACTS_DIR=/app/contracts
CONTRACTS = Path(ENV("CONTRACTS_DIR") or Path(__file__).resolve().parents[3] / "contracts")
REGISTRY = ENV("REGISTRY", "")
RULES = ENV("ALARM_RULES", "")
VALIDATE = ENV("VALIDATE", "1") == "1"
FUSE_HZ = float(ENV("FUSE_HZ", "2"))
SITES = ENV("SITES", "+")  # '+' = mọi site; hoặc 'wh1,wh1-bare'

SUBS = ["{s}/agv/+/telemetry", "{s}/agv/+/state", "{s}/ran/+/ue", "{s}/ran/+/ue_map", "{s}/node/+/status"]


def _ts(s: str | None, fallback: float) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else datetime.fromtimestamp(fallback, tz=timezone.utc)


def _dt(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, tz=timezone.utc)


# ---------------------------------------------------------------- DB
COLS = {
    "telemetry_raw": "t,rx,site,agv,seq,x,y,hd,v,batt_pct,task,rsrp,rsrq,sinr,pci,ssb_idx,rtt_p50,rtt_p99,rtt_loss,sim",
    "ran_ue_raw": "t,site,cell,rnti,imsi,agv,node,beam_idx,slot_share,cqi,mcs_dl,mcs_ul,bler_dl,bler_ul,dl_mbps,ul_mbps,pusch_snr,sim",
    "node_status_raw": "t,site,node,mode,sync,beam_cur,beam_share,switches_1s,sched_rx_1s,sched_late_1s,sched_miss_1s,sched_miss_total,temp_c,sim",
    "agv_state_log": "t,site,agv,state,task,err_code,err_msg,lwt,sim",
    "fused_1s": "t,site,agv,state,x,y,hd,v,batt_pct,task,imsi,rnti,node,beam_idx,beam_deg,rsrp,rsrq,sinr,cqi,mcs,bler,dl_mbps,ul_mbps,rtt_p50,rtt_p99,alarms,age_agent_ms,age_ran_ms,age_node_ms,sim",
    "kpi_1s": "t,site,win_s,agv_total,agv_online,agv_pass,dl_p5_mbps,sinr_p5_db,rtt_p99_ms,alarms_active,sim",
    "ingest_stats": "t,rx_total,rx_telemetry,rx_invalid,seq_gaps,seq_lost,rows_written,queue_max,fused_pub,fuse_lag_p99_ms",
}
MAX_BUFFER_ROWS = 2_000_000  # DB chết lâu thì bỏ dòng cũ nhất thay vì ăn hết RAM


class DbWriter(threading.Thread):
    def __init__(self, dsn: str):
        super().__init__(daemon=True, name="db-writer")
        self.dsn = dsn
        self.lock = threading.Lock()
        self.buf: dict[str, list[tuple]] = {k: [] for k in COLS}
        self.alarm_buf: list[tuple] = []
        self.rows_written = 0
        self.dropped = 0
        self.stop_ev = threading.Event()
        self.conn = None

    def add(self, table: str, row: tuple) -> None:
        with self.lock:
            b = self.buf[table]
            b.append(row)
            if len(b) > MAX_BUFFER_ROWS:
                del b[: len(b) - MAX_BUFFER_ROWS]
                self.dropped += 1

    def add_alarm(self, row: tuple) -> None:
        with self.lock:
            self.alarm_buf.append(row)

    def _connect(self):
        import psycopg
        while not self.stop_ev.is_set():
            try:
                self.conn = psycopg.connect(self.dsn, autocommit=False)
                log.info("DB đã kết nối")
                return
            except Exception as e:  # noqa: BLE001
                log.warning("chưa kết nối được DB (%s), thử lại sau 2 s", e)
                time.sleep(2)

    def flush(self) -> None:
        with self.lock:
            bufs, self.buf = self.buf, {k: [] for k in COLS}
            alarms, self.alarm_buf = self.alarm_buf, []
        if not any(bufs.values()) and not alarms:
            return
        try:
            if self.conn is None or self.conn.closed:
                self._connect()
            with self.conn.cursor() as cur:
                n = 0
                for table, rows in bufs.items():
                    if not rows:
                        continue
                    with cur.copy(f"COPY {table} ({COLS[table]}) FROM STDIN") as cp:
                        for row in rows:
                            cp.write_row(row)
                    n += len(rows)
                for a in alarms:
                    cur.execute(
                        """INSERT INTO alarms (id,site,type,severity,target_kind,target_id,raised_t,cleared_t,value,clear_value,threshold,msg,x,y,sim)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                           ON CONFLICT (id) DO UPDATE SET cleared_t = EXCLUDED.cleared_t, clear_value = EXCLUDED.clear_value""",
                        a,
                    )
            self.conn.commit()
            self.rows_written += n + len(alarms)
        except Exception as e:  # noqa: BLE001
            log.error("ghi DB lỗi: %s; giữ lại %d dòng để ghi lại", e, sum(map(len, bufs.values())))
            try:
                self.conn.close()
            except Exception:  # noqa: BLE001
                pass
            self.conn = None
            with self.lock:  # trả buffer về đầu hàng
                for k, rows in bufs.items():
                    self.buf[k][:0] = rows
                self.alarm_buf[:0] = alarms
            time.sleep(1)

    def run(self) -> None:
        self._connect()
        while not self.stop_ev.is_set():
            t0 = time.monotonic()
            self.flush()
            time.sleep(max(0.0, 0.25 - (time.monotonic() - t0)))
        self.flush()


# ---------------------------------------------------------------- ingest
class Ingest:
    def __init__(self, fleet: Fleet, db: DbWriter | None, publish=None, validate=None):
        self.fleet = fleet
        self.db = db
        self.q: queue.Queue = queue.Queue()
        self.publish = publish or (lambda topic, payload, qos=0, retain=False: None)
        self.validate = validate
        self.queue_max = 0
        self.lags: deque = deque(maxlen=5000)  # độ cũ agent trong fused (ms), để thống kê
        self.invalid_samples: deque = deque(maxlen=20)

    # gọi từ luồng paho
    def on_message(self, client, userdata, msg) -> None:
        self.q.put((msg.topic, msg.payload, time.time()))

    def handle(self, topic: str, payload: bytes, now: float) -> None:
        f = self.fleet
        f.c.rx_total += 1
        parts = topic.split("/")
        if len(parts) < 3:
            return
        site = parts[0]
        kind = "/".join(parts[1::2])  # agv/telemetry, ran/ue, node/status …
        if kind not in ("agv/telemetry", "agv/state", "ran/ue", "ran/ue_map", "node/status"):
            return
        try:
            m = json.loads(payload)
        except Exception:  # noqa: BLE001
            f.c.rx_invalid += 1
            self.invalid_samples.append((topic, "JSON hỏng"))
            return
        if self.validate is not None:
            errs = self.validate(topic, m)
            if errs:
                f.c.rx_invalid += 1
                self.invalid_samples.append((topic, errs[:2]))
                if f.c.rx_invalid <= 20 or f.c.rx_invalid % 1000 == 0:
                    log.warning("bỏ bản tin sai hợp đồng %s: %s", topic, errs[:2])
                return
        sim = bool(m.get("sim", False))
        db = self.db
        if kind == "agv/telemetry":
            f.on_telemetry(site, m, now)
            if db:
                p, b, rd, rt = m["pos"], m.get("batt") or {}, m.get("radio") or {}, m.get("rtt_ms") or {}
                db.add("telemetry_raw", (_ts(m["t"], now), _dt(now), site, m["agv"], m["seq"], p["x"], p["y"], p.get("hd"), p.get("v"),
                                         b.get("pct"), m.get("task"), rd.get("rsrp"), rd.get("rsrq"), rd.get("sinr"), rd.get("pci"),
                                         rd.get("ssb_idx"), rt.get("p50"), rt.get("p99"), rt.get("loss"), sim))
        elif kind == "agv/state":
            f.on_state(site, m, now)
            if db:
                db.add("agv_state_log", (_ts(m.get("t"), now), site, m["agv"], m["state"], m.get("task"), m.get("err_code"),
                                         m.get("err_msg"), bool(m.get("lwt", False)), sim))
        elif kind == "ran/ue_map":
            f.on_ue_map(site, m, now)
        elif kind == "ran/ue":
            rows = f.on_ran_ue(site, m, now)
            if db:
                t = _ts(m["t"], now)
                for ue, imsi, agv in rows:
                    db.add("ran_ue_raw", (t, site, m["cell"], ue["rnti"], imsi, agv, ue.get("node"), ue.get("beam_idx"),
                                          ue.get("slot_share"), ue.get("cqi"), ue.get("mcs_dl"), ue.get("mcs_ul"), ue.get("bler_dl"),
                                          ue.get("bler_ul"), ue["dl_mbps"], ue["ul_mbps"], ue.get("pusch_snr"), sim))
        elif kind == "node/status":
            f.on_node_status(site, m, now)
            if db:
                db.add("node_status_raw", (_ts(m["t"], now), site, m["node"], m["mode"], m["sync"], m["beam_cur"], m["beam_share"],
                                           m.get("switches_1s"), m["sched_rx_1s"], m.get("sched_late_1s"), m["sched_miss_1s"],
                                           m["sched_miss_total"], m.get("temp_c"), sim))

    def tick(self, now: float, store: bool) -> None:
        fused, kpis, alarms = self.fleet.tick(now)
        for topic, msg, info in alarms:
            self.publish(topic, json.dumps(msg, ensure_ascii=False, separators=(",", ":")), qos=1)
            log.info("cảnh báo %s %s %s", msg["state"], msg["type"], msg["target"]["id"])
            if self.db:
                site = topic.split("/")[0]
                pos = msg.get("pos") or {}
                raised = _dt(info["raised_t"])
                cleared = _dt(now) if msg["state"] == "CLEARED" else None
                val = msg["value"] if msg["state"] == "RAISED" else None
                clr = msg["value"] if msg["state"] == "CLEARED" else None
                self.db.add_alarm((msg["id"], site, msg["type"], msg["severity"], msg["target"]["kind"], msg["target"]["id"],
                                   raised, cleared, val, clr, msg["threshold"], msg["msg"], pos.get("x"), pos.get("y"),
                                   bool(msg.get("sim", False))))
        for topic, msg in fused:
            self.publish(topic, json.dumps(msg, ensure_ascii=False, separators=(",", ":")), qos=0)
            if msg["age_ms"]["agent"] is not None and msg["state"] != "OFFLINE":
                self.lags.append(msg["age_ms"]["agent"])
        for topic, msg in kpis:
            self.publish(topic, json.dumps(msg, ensure_ascii=False, separators=(",", ":")), qos=0, retain=True)
        if store and self.db:
            t = _dt(now)
            for topic, m in fused:
                site = topic.split("/")[0]
                p, b, r, a = m["pos"], m["batt"] or {}, m["rtt_ms"] or {}, m["age_ms"]
                self.db.add("fused_1s", (t, site, m["agv"], m["state"], p["x"], p["y"], p.get("hd"), p.get("v"), b.get("pct"),
                                         m["task"], m["imsi"], m["rnti"], m["node"], m["beam_idx"], m["beam_deg"], m["rsrp"],
                                         m["rsrq"], m["sinr"], m["cqi"], m["mcs"], m["bler"], m["dl_mbps"], m["ul_mbps"],
                                         r.get("p50"), r.get("p99"), m["alarms"], a["agent"], a["ran"], a.get("node"),
                                         bool(m.get("sim", False))))
            for topic, k in kpis:
                self.db.add("kpi_1s", (t, topic.split("/")[0], k["win_s"], k["agv_total"], k["agv_online"], k["agv_pass"],
                                       k["dl_p5_mbps"], k["sinr_p5_db"], k["rtt_p99_ms"], k["alarms_active"],
                                       bool(k.get("sim", False))))

    def stats_row(self, now: float) -> tuple:
        c = self.fleet.c
        lag = percentile(self.lags, 99)
        row = (_dt(now), c.rx_total, c.rx_telemetry, c.rx_invalid, c.seq_gaps, c.seq_lost,
               self.db.rows_written if self.db else 0, self.queue_max, c.fused_pub, lag)
        self.queue_max = 0
        return row

    def loop(self, stop: threading.Event) -> None:
        period = 1.0 / FUSE_HZ
        next_tick = (int(time.time() / period) + 1) * period  # khớp biên 0.5 s của đồng hồ thật
        n = 0
        next_stats = time.time() + 10
        while not stop.is_set():
            timeout = next_tick - time.time()
            if timeout > 0:
                try:
                    topic, payload, rx = self.q.get(timeout=timeout)
                    self.queue_max = max(self.queue_max, self.q.qsize())
                    self.handle(topic, payload, rx)
                    continue
                except queue.Empty:
                    pass
            now = time.time()
            n += 1
            store = abs((next_tick % 1.0)) < 1e-6 or FUSE_HZ <= 1  # ghi fused_1s ở biên giây tròn
            self.tick(next_tick if now - next_tick < period else now, store)
            next_tick += period
            if next_tick < now:  # tụt nhịp (máy quá tải): bỏ qua nhịp đã lỡ
                next_tick = (int(now / period) + 1) * period
            if now >= next_stats:
                next_stats += 10
                row = self.stats_row(now)
                if self.db:
                    self.db.add("ingest_stats", row)
                log.info("rx=%d telemetry=%d invalid=%d seq_lost=%d rows=%d qmax=%d lag_p99=%s ms",
                         row[1], row[2], row[3], row[5], row[6], row[7], None if row[9] is None else round(row[9]))


def load_json(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_fleet() -> Fleet:
    reg_path = REGISTRY or (CONTRACTS / "config" / ("registry.json" if (CONTRACTS / "config" / "registry.json").exists()
                                                    else "registry.example.json"))
    rules_path = RULES or (CONTRACTS / "config" / "alarm-rules.json")
    reg, rules = load_json(reg_path), load_json(rules_path)
    sys.path.insert(0, str(CONTRACTS))
    from contract import validate_file_kind  # noqa: E402
    for kind, obj, p in (("registry", reg, reg_path), ("alarm-rules", rules, rules_path)):
        errs = validate_file_kind(kind, obj)
        if errs:
            raise SystemExit(f"{p} sai schema {kind}: {errs[:3]}")
    log.info("registry %s (%d AGV), luật cảnh báo %s (%d luật)", reg_path, len(reg["agvs"]), rules_path, len(rules["rules"]))
    return Fleet(Registry(reg), rules["rules"])


def main() -> None:
    logging.basicConfig(level=ENV("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    fleet = build_fleet()
    validate = None
    if VALIDATE:
        from contract import validate_message
        validate = validate_message
    db = DbWriter(PG_DSN)
    db.start()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="mec-ingest", clean_session=True)
    client.max_queued_messages_set(0)

    def publish(topic, payload, qos=0, retain=False):
        client.publish(topic, payload, qos=qos, retain=retain)

    ing = Ingest(fleet, db, publish, validate)
    sites = [s.strip() for s in SITES.split(",") if s.strip()]

    def on_connect(c, u, flags, rc, props=None):
        log.info("MQTT đã kết nối %s:%d (rc=%s)", MQTT_HOST, MQTT_PORT, rc)
        c.subscribe([(pat.format(s=s), 1) for s in sites for pat in SUBS])

    client.on_connect = on_connect
    client.on_message = ing.on_message
    while True:
        try:
            client.connect(MQTT_HOST, MQTT_PORT, keepalive=30)
            break
        except OSError as e:
            log.warning("chưa kết nối được broker (%s), thử lại sau 2 s", e)
            time.sleep(2)
    client.loop_start()

    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    try:
        ing.loop(stop)
    finally:
        client.loop_stop()
        db.stop_ev.set()
        db.join(timeout=5)


if __name__ == "__main__":
    main()
