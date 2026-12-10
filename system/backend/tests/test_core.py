"""Test lõi ingest (không cần broker/DB): ghép khoá, fuse đúng schema, KPI, 6 cảnh báo + hysteresis."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SYSTEM = HERE.parents[1]
sys.path.insert(0, str(SYSTEM / "contracts"))
sys.path.insert(0, str(HERE.parent / "ingest"))

from contract import validate_message  # noqa: E402
from mec.core import AlarmEngine, Fleet, Registry, iso, percentile  # noqa: E402
from mec.service import Ingest  # noqa: E402

CFG = SYSTEM / "contracts" / "config"
T0 = 1_797_000_000.0  # mốc giờ giả


def load(name):
    return json.loads((CFG / name).read_text(encoding="utf-8"))


@pytest.fixture
def fleet():
    return Fleet(Registry(load("registry.example.json")), load("alarm-rules.json")["rules"])


def tel(agv, seq, now, **kw):
    m = {"v": 1, "t": iso(now), "sim": True, "agv": agv, "seq": seq, "pos": {"x": 20.0, "y": 10.0, "hd": 90.0, "v": 1.2}}
    m.update(kw)
    return m


def full(agv, seq, now, sinr=14.0, p99=20.0, batt=60.0):
    n = int(agv.split("-")[1])
    return tel(agv, seq, now, imsi=f"00101{n:010d}", task="T-1",
               batt={"pct": batt, "volt": 48.0, "eta_min": 100},
               radio={"rsrp": -70.0, "rsrq": -10.0, "sinr": sinr, "pci": 1, "ssb_idx": 5},
               rtt_ms={"p50": 9.0, "p99": p99, "loss": 0.0, "n": 5})


def ue_map(now, agvs=("AGV-17",)):
    return {"v": 1, "t": iso(now), "cell": "G1",
            "map": [{"rnti": 0x4600 + int(a[4:]), "imsi": f"00101{int(a[4:]):010d}"} for a in agvs]}


def ran(now, dl=11.6, agvs=("AGV-17",)):
    return {"v": 1, "t": iso(now), "cell": "G1", "win_s": 1.0, "ues": [
        {"rnti": 0x4600 + int(a[4:]), "node": "N2", "beam_idx": 5, "cqi": 12, "mcs_dl": 20, "bler_dl": 0.03,
         "dl_mbps": dl, "ul_mbps": 4.3} for a in agvs]}


def node(now, n="N2", miss=0):
    return {"v": 1, "t": iso(now), "node": n, "mode": "SCHEDULE", "sync": "LOCKED", "beam_cur": 5,
            "beam_share": [0, 0, 0, 0, 0, 1, 0, 0], "sched_rx_1s": 2000, "sched_miss_1s": miss, "sched_miss_total": miss}


def test_percentile():
    assert percentile([1, 2, 3, 4, 5], 50) == 3
    assert percentile([], 5) is None
    assert percentile([10] * 9 + [2], 5) == pytest.approx(2 + 0.45 * 8)


def test_fuse_joins_keys_and_matches_schema(fleet):
    now = T0
    fleet.on_ue_map("wh1", ue_map(now), now)
    fleet.on_telemetry("wh1", full("AGV-17", 1, now), now)
    fleet.on_ran_ue("wh1", ran(now), now)
    fleet.on_node_status("wh1", node(now), now)
    fused, kpis, alarms = fleet.tick(now + 0.4)
    assert len(fused) == 1
    topic, f = fused[0]
    assert topic == "wh1/agv/AGV-17/fused"
    assert validate_message(topic, f) == []
    assert (f["rnti"], f["imsi"], f["node"], f["beam_idx"], f["beam_deg"]) == (0x4611, "001010000000017", "N2", 5, 23.2)
    assert f["dl_mbps"] == 11.6 and f["sinr"] == 14.0 and f["state"] == "IDLE" and f["sim"] is True
    assert f["age_ms"]["agent"] == 400 and f["age_ms"]["ran"] == 400
    for t, k in kpis:
        assert validate_message(t, k) == []


def test_fuse_without_ran_has_nulls(fleet):
    fleet.on_telemetry("wh1", tel("AGV-23", 1, T0), T0)
    (topic, f), = fleet.tick(T0 + 0.1)[0]
    assert validate_message(topic, f) == []
    assert f["rnti"] is None and f["dl_mbps"] is None and f["age_ms"]["ran"] is None


def test_rnti_change_replaces_map(fleet):
    fleet.on_ue_map("wh1", ue_map(T0), T0)
    m = ue_map(T0)
    m["map"][0]["rnti"] = 0x5000
    fleet.on_ue_map("wh1", m, T0 + 1)
    assert fleet.resolve_rnti("wh1", "G1", 0x4611) == (None, None)
    assert fleet.resolve_rnti("wh1", "G1", 0x5000)[1] == "AGV-17"


def test_seq_gap_counted(fleet):
    for s in (1, 2, 5, 6):
        fleet.on_telemetry("wh1", tel("AGV-01", s, T0 + s / 10), T0 + s / 10)
    assert fleet.c.seq_gaps == 1 and fleet.c.seq_lost == 2


def run_seq(fleet, agv="AGV-05", seconds=30, sinr=lambda t: 14.0, dl=lambda t: 12.0, p99=lambda t: 20.0,
            batt=lambda t: 60.0, alive=lambda t: True, miss=lambda t: 0):
    """Mô phỏng 2 Hz: telemetry đầy đủ + RAN + nút mỗi 0.5 s (thô hơn thực tế nhưng đủ cho logic)."""
    fleet.on_ue_map("wh1", ue_map(T0, (agv,)), T0)
    events = []
    seq = 0
    for k in range(int(seconds * 2)):
        t = k * 0.5
        now = T0 + t
        if alive(t):
            seq += 1
            fleet.on_telemetry("wh1", full(agv, seq, now, sinr=sinr(t), p99=p99(t), batt=batt(t)), now)
            if k % 2 == 0:
                fleet.on_ran_ue("wh1", ran(now, dl=dl(t), agvs=(agv,)), now)
        if k % 2 == 0:
            fleet.on_node_status("wh1", node(now, miss=miss(t)), now)
        fused, kpis, alarms = fleet.tick(now)
        for topic, msg in fused + kpis:
            assert validate_message(topic, msg) == [], msg
        for topic, msg, _ in alarms:
            assert validate_message(topic, msg) == [], msg
            events.append((t, msg["type"], msg["state"], msg["target"]["id"]))
    return events


def first(events, typ, state):
    return next((t for t, ty, st, _ in events if ty == typ and st == state), None)


def test_low_sinr_hold_and_hysteresis(fleet):
    # 3.5 dB nằm giữa ngưỡng bật (3) và tắt (4) → không được tắt
    ev = run_seq(fleet, sinr=lambda t: 1.0 if 5 <= t < 12 else (3.5 if 12 <= t < 16 else 10.0))
    assert first(ev, "LOW_SINR", "RAISED") == 7.0          # bật sau đúng 2 s
    assert first(ev, "LOW_SINR", "CLEARED") == 18.0        # vùng 3.5 dB giữ bật; ≥4 dB liên tục 2 s mới tắt
    assert sum(1 for e in ev if e[1] == "LOW_SINR") == 2   # không nhấp nháy


def test_short_dip_does_not_raise(fleet):
    ev = run_seq(fleet, sinr=lambda t: 1.0 if 5 <= t < 6 else 10.0)
    assert first(ev, "LOW_SINR", "RAISED") is None


def test_kpi_dl(fleet):
    ev = run_seq(fleet, seconds=40, dl=lambda t: 2.0 if 5 <= t < 12 else 12.0)
    assert first(ev, "KPI_DL", "RAISED") is not None and first(ev, "KPI_DL", "RAISED") < 8
    assert first(ev, "KPI_DL", "CLEARED") is not None and first(ev, "KPI_DL", "CLEARED") > 12


def test_high_rtt(fleet):
    ev = run_seq(fleet, p99=lambda t: 80.0 if 5 <= t < 8 else (45.0 if 8 <= t < 10 else 20.0))
    assert first(ev, "HIGH_RTT", "RAISED") == 5.0
    assert first(ev, "HIGH_RTT", "CLEARED") == 10.0   # 45 ms chưa ≤ 40 → còn bật


def test_agv_lost_and_back(fleet):
    ev = run_seq(fleet, alive=lambda t: not (5 <= t < 12))
    r, c = first(ev, "AGV_LOST", "RAISED"), first(ev, "AGV_LOST", "CLEARED")
    assert r == pytest.approx(7.5)  # lần nhận cuối 4.5 s + 3 s
    assert c == 12.0
    assert first(ev, "LOW_SINR", "RAISED") is None  # số liệu cũ không được bắn cảnh báo khác


def test_lwt_goes_offline(fleet):
    fleet.on_telemetry("wh1", tel("AGV-09", 1, T0), T0)
    fleet.on_state("wh1", {"v": 1, "agv": "AGV-09", "state": "OFFLINE", "lwt": True}, T0 + 0.2)
    fused, _, alarms = fleet.tick(T0 + 0.5)
    assert fused[0][1]["state"] == "OFFLINE"
    assert [m["type"] for _, m, _ in alarms] == ["AGV_LOST"]


def test_sync_miss_node(fleet):
    ev = run_seq(fleet, miss=lambda t: 3 if 5 <= t < 7 else 0)
    assert first(ev, "SYNC_MISS", "RAISED") == 5.0
    assert first(ev, "SYNC_MISS", "CLEARED") == 7.0
    assert any(e[3] == "N2" for e in ev)


def test_low_batt(fleet):
    ev = run_seq(fleet, batt=lambda t: 15.0 if 5 <= t < 10 else (22.0 if 10 <= t < 14 else 30.0))
    assert first(ev, "LOW_BATT", "RAISED") == 5.0
    assert first(ev, "LOW_BATT", "CLEARED") == 14.0


def test_alarm_ids_stable_between_raise_and_clear(fleet):
    eng = AlarmEngine(load("alarm-rules.json")["rules"])
    a = eng.evaluate("wh1", "agv", "AGV-01", {"batt_pct": 10.0}, T0)
    b = eng.evaluate("wh1", "agv", "AGV-01", {"batt_pct": 50.0}, T0 + 1)
    assert a[0][1]["id"] == b[0][1]["id"] and b[0][1]["state"] == "CLEARED"
    assert "AGV-01 pin 10 %" in a[0][1]["msg"]
    assert b[0][1]["msg"] == "Đã hết LOW_BATT: AGV-01 = 50 (tắt khi ≥ 25)"


def test_ingest_rejects_contract_violations(fleet):
    ing = Ingest(fleet, db=None, validate=validate_message)
    ing.handle("wh1/agv/AGV-17/telemetry", b'{"v":1,"t":"2026-12-10T08:15:01.900Z","agv":"AGV-17","seq":1}', T0)
    ing.handle("wh1/agv/AGV-17/telemetry", b"not json", T0)
    good = json.dumps(full("AGV-17", 2, T0)).encode()
    ing.handle("wh1/agv/AGV-17/telemetry", good, T0)
    assert fleet.c.rx_invalid == 2 and fleet.c.rx_telemetry == 1


def test_contract_examples_flow_through(fleet):
    """Mọi ví dụ hợp lệ của W0 đi qua ingest không lỗi."""
    ing = Ingest(fleet, db=None, validate=validate_message)
    for p in sorted((SYSTEM / "contracts" / "examples" / "valid").glob("wh1*~*.json")):
        topic = p.name.split("__")[0].replace("~", "/")
        ing.handle(topic, p.read_bytes(), T0)
    assert fleet.c.rx_invalid == 0
    fused, kpis, alarms = fleet.tick(T0 + 0.5)
    for topic, m in fused + kpis:
        assert validate_message(topic, m) == []
