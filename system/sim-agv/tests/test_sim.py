"""pytest cho bộ giả lập W4. Chạy: cd system/sim-agv && python -m pytest -q"""
import io
import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "contracts"))

from aislesim import channel as chm  # noqa: E402
from aislesim.fleet import AISLE_X, Loc, route  # noqa: E402
from aislesim.sim import SimConfig, Simulator  # noqa: E402
from aislesim.sinks import JsonlSink, replay  # noqa: E402
from aislesim.validate import V7, coverage_p5, monte_carlo  # noqa: E402
from contract import validate_message  # noqa: E402


class Mem:
    def __init__(self):
        self.msgs = []

    def publish(self, topic, payload, qos=0, retain=False, t_sim=None):
        self.msgs.append((topic, json.loads(json.dumps(payload)), qos, retain, t_sim))

    def close(self):
        pass


@pytest.fixture(scope="module")
def run60():
    scen = [{"at": 5, "do": "agv_error", "target": "AGV-09", "dur": 10, "code": "E101"},
            {"at": 10, "do": "node_sched_loss", "target": "N2", "dur": 5},
            {"at": 20, "do": "agv_offline", "target": "AGV-23", "dur": 5}]
    sink = Mem()
    sim = Simulator(SimConfig(seed=2, emit_fused=True, scenario=scen), sink)
    for _ in range(600):
        sim.step()
    return sim, sink.msgs


def test_beam_angles_match_w0():
    assert chm.BEAM_DEG == [-67.1, -41.1, -23.2, -7.6, 7.6, 23.2, 41.1, 67.1]


def test_v7_reproduced():
    ch = chm.load(chm.ChannelConfig(taper="uniform", loss_db=4.5), verbose=False)
    assert abs(coverage_p5(ch) - V7["sinr_p5_map"]) <= 0.1 * V7["sinr_p5_map"]
    mc = monte_carlo(ch, draws=100)
    assert abs(mc["ab"]["tput_p5"] - V7["tput_p5_ab"]) <= 0.1 * V7["tput_p5_ab"]
    assert abs(mc["bare"]["tput_p5"] - V7["tput_p5_bare"]) <= 0.1 * V7["tput_p5_bare"]


def test_route_stays_in_aisles():
    r = route(Loc("aisle", AISLE_X[1], 20), Loc("aisle", AISLE_X[7], 10))
    for (x0, y0), (x1, y1) in zip(r[:-1], r[1:]):
        assert x0 == x1 or y0 == y1                     # chỉ đi dọc/ngang
        if y0 != y1:
            assert x0 in AISLE_X + [2.0, 57.35]          # đoạn dọc nằm trong lối đi


def test_all_messages_valid(run60):
    _, msgs = run60
    bad = [(t, validate_message(t, p)) for t, p, *_ in msgs if validate_message(t, p)]
    assert not bad, bad[:3]


def test_topics_and_rates(run60):
    _, msgs = run60
    topics = {t for t, *_ in msgs}
    for s in ("wh1", "wh1-bare"):
        assert sum(t == f"{s}/agv/AGV-01/telemetry" for t, *_ in msgs) >= 590      # 10 Hz
        assert f"{s}/agv/AGV-01/state" in topics and f"{s}/agv/AGV-01/fused" in topics and f"{s}/kpi" in topics
    assert {"wh1/node/N1/status", "wh1/node/N2/status", "wh1/node/N3/status", "wh1/ran/G1/ue", "wh1/ran/G1/ue_map"} <= topics
    assert {"wh1-bare/ran/C1/ue", "wh1-bare/ran/C2/ue", "wh1-bare/ran/C3/ue"} <= topics
    assert not any(t.startswith("wh1-bare/node/") for t in topics)
    for t, p, q, r, _ in msgs:
        if t.endswith("/state") or t.endswith("/ue_map"):
            assert q == 1 and r


def test_positions_never_inside_racks(run60):
    _, msgs = run60
    for t, p, *_ in msgs:
        if t.endswith("/telemetry"):
            x, y = p["pos"]["x"], p["pos"]["y"]
            assert 0 <= x <= 60 and 0 <= y <= 40
            assert not any(4 + 4.5 * i <= x <= 5.2 + 4.5 * i and 5 <= y <= 33 for i in range(12)), p


def test_scenario_events(run60):
    _, msgs = run60
    err = [p for t, p, *_ in msgs if t == "wh1/agv/AGV-09/state" and p["state"] == "ERROR"]
    assert err and err[0]["err_code"] == "E101"
    st = [p for t, p, *_ in msgs if t == "wh1/node/N2/status"]
    assert any(p["mode"] == "FALLBACK_RR" and p["sched_miss_1s"] > 0 for p in st)
    assert st[-1]["mode"] == "SCHEDULE"
    lwt = [p for t, p, *_ in msgs if t == "wh1/agv/AGV-23/state" and p.get("lwt")]
    assert lwt
    tel = [ts for t, p, q, r, ts in msgs if t == "wh1/agv/AGV-23/telemetry"]
    assert not any(20.05 < ts < 24.95 for ts in tel)     # im lặng khi offline
    maps = [p for t, p, *_ in msgs if t == "wh1/ran/G1/ue_map"]
    assert any(len(m["map"]) == 29 for m in maps) and len(maps[-1]["map"]) == 30


def test_aislebeam_beats_bare(run60):
    _, msgs = run60
    def p5(site, key):
        v = [p[key] for t, p, q, r, ts in msgs if t.startswith(site + "/agv/") and t.endswith("/fused")
             and p[key] is not None and ts > 20]
        return np.percentile(v, 5)
    assert p5("wh1", "sinr") > p5("wh1-bare", "sinr") + 2
    assert p5("wh1", "dl_mbps") > p5("wh1-bare", "dl_mbps")


def test_record_replay_roundtrip(tmp_path):
    f = tmp_path / "r.jsonl"
    sim = Simulator(SimConfig(seed=4), JsonlSink(open(f, "w")))
    for _ in range(30):
        sim.step()
    sim.sink.close()
    out = Mem()
    replay(f, out, speed=1000)
    assert len(out.msgs) == len(f.read_text().splitlines())
    assert all(not validate_message(t, p) for t, p, *_ in out.msgs)
