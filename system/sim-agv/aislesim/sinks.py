"""Đầu ra bản tin: MQTT (paho), stdout JSONL, file ghi kịch bản; và phát lại file đã ghi."""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone

T_RE = re.compile(r'"(t|since)":\s?"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3})Z"')


class MqttSink:
    def __init__(self, host="localhost", port=1883, client_id="aislesim", username=None, password=None):
        import paho.mqtt.client as mqtt
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        if username:
            self.c.username_pw_set(username, password)
        self.c.max_queued_messages_set(20000)
        for k in range(30):
            try:
                self.c.connect(host, port, keepalive=30)
                break
            except OSError as e:
                print(f"[mqtt] chưa kết nối được {host}:{port} ({e}), thử lại…", file=sys.stderr, flush=True)
                time.sleep(min(2 + k, 5))
        else:
            raise SystemExit(f"không kết nối được broker {host}:{port}")
        self.c.loop_start()
        self.n = 0

    def publish(self, topic, payload, qos=0, retain=False, t_sim=None):
        self.c.publish(topic, json.dumps(payload, ensure_ascii=False, separators=(",", ":")), qos, retain)
        self.n += 1

    def close(self):
        self.c.loop_stop(); self.c.disconnect()


class JsonlSink:
    """Mỗi dòng: {"ts": giây mô phỏng, "topic", "qos", "retain", "payload"}. Cùng dạng với
    `mosquitto_sub -F '{"topic":"%t","payload":%p}'` nên `contract.py --jsonl` đọc được."""

    def __init__(self, fp):
        self.fp = fp
        self.n = 0

    def publish(self, topic, payload, qos=0, retain=False, t_sim=None):
        self.fp.write(json.dumps({"ts": round(t_sim or 0, 3), "topic": topic, "qos": qos, "retain": retain,
                                  "payload": payload}, ensure_ascii=False, separators=(",", ":")) + "\n")
        self.n += 1

    def close(self):
        self.fp.flush()


class Tee:
    def __init__(self, *sinks):
        self.sinks = [s for s in sinks if s is not None]

    def publish(self, *a, **k):
        for s in self.sinks:
            s.publish(*a, **k)

    def close(self):
        for s in self.sinks:
            s.close()


class Filter:
    """Chỉ cho qua topic có gốc nằm trong sites."""

    def __init__(self, inner, topics_re=None):
        self.inner, self.re = inner, re.compile(topics_re) if topics_re else None

    def publish(self, topic, *a, **k):
        if self.re is None or self.re.search(topic):
            self.inner.publish(topic, *a, **k)

    def close(self):
        self.inner.close()


def replay(path, sink, speed=1.0, retime=True, loop=False):
    """Phát lại file JSONL đã ghi, giữ nhịp theo ts; retime = dời mọi t/since về thời điểm hiện tại."""
    lines = open(path, encoding="utf-8").read().splitlines()
    if not lines:
        return
    first_t = None
    m = T_RE.search(lines[0]) or next((T_RE.search(l) for l in lines if T_RE.search(l)), None)
    if m:
        first_t = datetime.strptime(m.group(2), "%Y-%m-%dT%H:%M:%S.%f").replace(tzinfo=timezone.utc)
    rnd = 0
    while True:
        t_start = time.monotonic()
        off = (datetime.now(timezone.utc) - first_t) if (retime and first_t) else timedelta(0)
        ts0 = None
        for line in lines:
            if retime and off:
                line = T_RE.sub(lambda mm: f'"{mm.group(1)}":"' + (datetime.strptime(mm.group(2), "%Y-%m-%dT%H:%M:%S.%f")
                                + off).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + 'Z"', line)
            r = json.loads(line)
            ts0 = r["ts"] if ts0 is None else ts0
            wait = (r["ts"] - ts0) / speed - (time.monotonic() - t_start)
            if wait > 0:
                time.sleep(wait)
            sink.publish(r["topic"], r["payload"], r.get("qos", 0), r.get("retain", False), r["ts"])
        rnd += 1
        if not loop:
            break
