"""CLI bộ giả lập 30 AGV (W4).

    python -m aislesim run --broker localhost:1883              # chạy thời gian thực, publish MQTT
    python -m aislesim run --stdout --duration 30 --fast        # in JSONL ra màn hình, chạy nhanh nhất có thể
    python -m aislesim run --broker … --record demo.jsonl --scenario scenarios/demo.json
    python -m aislesim replay demo.jsonl --broker … [--speed 2] [--loop]
    python -m aislesim validate [--fleet 600]                   # nghiệm thu so với v7
    python -m aislesim build-channel                            # dò tia trước, lưu cache

Biến môi trường (Docker): MQTT_HOST, MQTT_PORT, MQTT_USER, MQTT_PASS, SIM_ARGS.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from . import channel as chm


def _broker(s):
    if not s:
        return None
    h, _, p = s.partition(":")
    return h, int(p or 1883)


def _sink(args, mode="w"):
    from .sinks import JsonlSink, MqttSink, Tee
    out = []
    if args.broker:
        h, p = _broker(args.broker)
        out.append(MqttSink(h, p, client_id=f"aislesim-{os.getpid()}", username=os.environ.get("MQTT_USER"),
                            password=os.environ.get("MQTT_PASS")))
        print(f"[mqtt] đã kết nối {h}:{p}", file=sys.stderr, flush=True)
    if getattr(args, "stdout", False):
        out.append(JsonlSink(sys.stdout))
    if getattr(args, "record", None):
        out.append(JsonlSink(open(args.record, mode, encoding="utf-8")))
    if getattr(args, "check", False):
        out.append(ContractCheck())
    return Tee(*out)


class ContractCheck:
    """Kiểm từng bản tin bằng system/contracts/contract.py; in lỗi đầu tiên mỗi topic."""

    def __init__(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "contracts"))
        from contract import validate_message
        self.v = validate_message
        self.n = self.bad = 0
        self.seen = set()

    def publish(self, topic, payload, qos=0, retain=False, t_sim=None):
        self.n += 1
        e = self.v(topic, payload)
        if e:
            self.bad += 1
            key = topic.split("/")[-1]
            if key not in self.seen:
                self.seen.add(key)
                print(f"[contract] SAI {topic}: {e[:3]}", file=sys.stderr, flush=True)

    def close(self):
        print(f"[contract] {self.n} bản tin, {self.bad} sai", file=sys.stderr, flush=True)


def cmd_run(args):
    from .sim import SimConfig, Simulator
    ccfg = chm.ChannelConfig(loss_db=args.loss, taper=args.taper, lp_db=args.lp)
    scen = json.loads(Path(args.scenario).read_text(encoding="utf-8"))["events"] if args.scenario else []
    cfg = SimConfig(n_agv=args.agvs, seed=args.seed, channel=ccfg, fading_db=args.fading, err_per_h=args.err_per_h,
                    drain=args.drain, sites=tuple(args.sites.split(",")), emit_fused=args.emit_fused,
                    registry=args.registry or SimConfig.registry, scenario=scen)
    sink = _sink(args)
    sim = Simulator(cfg, sink)
    print(f"[sim] {sim.n} AGV, gốc {','.join(cfg.sites)}, suy hao mạch {ccfg.loss_db} dB, taper {ccfg.taper}, "
          f"{'nhanh hết cỡ' if args.fast else f'x{args.speed}'}", file=sys.stderr, flush=True)
    t_wall = time.monotonic()
    steps = int(args.duration / cfg.dt) if args.duration else None
    k = 0
    try:
        while steps is None or k < steps:
            sim.step()
            k += 1
            if not args.fast:
                lag = (sim.t / args.speed) - (time.monotonic() - t_wall)
                if lag > 0:
                    time.sleep(lag)
            if k % 600 == 0:
                r = sim.last.get("wh1")
                if r is not None:
                    import numpy as np
                    m = ~np.isnan(r["sinr"])
                    print(f"[sim] t={sim.t:6.0f}s AisleBeam SINR min {np.nanmin(r['sinr']):5.1f} dB, "
                          f"tput min {r['rate'][m].min():5.1f} Mbps", file=sys.stderr, flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        sink.close()


def cmd_replay(args):
    from .sinks import replay
    sink = _sink(args, "a")
    try:
        replay(args.file, sink, args.speed, not args.keep_time, args.loop)
    except KeyboardInterrupt:
        pass
    finally:
        sink.close()


def main(argv=None):
    env = os.environ
    default_broker = f"{env['MQTT_HOST']}:{env.get('MQTT_PORT', '1883')}" if env.get("MQTT_HOST") else None
    ap = argparse.ArgumentParser(prog="aislesim", description="Giả lập 30 AGV + kênh AisleBeam (W4)")
    sp = ap.add_subparsers(dest="cmd", required=True)

    r = sp.add_parser("run", help="chạy giả lập")
    r.add_argument("--broker", default=default_broker, help="host:port MQTT (mặc định $MQTT_HOST)")
    r.add_argument("--stdout", action="store_true", help="in JSONL ra stdout")
    r.add_argument("--record", help="ghi JSONL để phát lại")
    r.add_argument("--check", action="store_true", help="kiểm mọi bản tin theo schema W0")
    r.add_argument("--duration", type=float, default=0, help="giây mô phỏng (0 = chạy mãi)")
    r.add_argument("--speed", type=float, default=1.0, help="hệ số thời gian (2 = nhanh gấp đôi)")
    r.add_argument("--fast", action="store_true", help="không chờ đồng hồ thật")
    r.add_argument("--agvs", type=int, default=30)
    r.add_argument("--seed", type=int, default=1)
    r.add_argument("--sites", default="wh1,wh1-bare")
    r.add_argument("--emit-fused", action="store_true", help="tự phát fused + kpi (khi chưa có backend W5)")
    r.add_argument("--scenario", help="file JSON sự kiện (scenarios/demo.json)")
    r.add_argument("--registry")
    r.add_argument("--loss", type=float, default=6.0, help="suy hao mạch (dB), FR4 ≈ 6")
    r.add_argument("--taper", default="B", choices=list(chm.TAPERS))
    r.add_argument("--lp", type=float, default=12.0, help="suy hao xuyên 1 dãy kệ (dB)")
    r.add_argument("--fading", type=float, default=1.5, help="σ fading chậm (dB)")
    r.add_argument("--err-per-h", type=float, default=1.0, help="lỗi ngẫu nhiên / xe / giờ")
    r.add_argument("--drain", type=float, default=1.0, help="hệ số hao pin")
    r.set_defaults(fn=cmd_run)

    p = sp.add_parser("replay", help="phát lại file JSONL")
    p.add_argument("file")
    p.add_argument("--broker", default=default_broker)
    p.add_argument("--stdout", action="store_true")
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--loop", action="store_true")
    p.add_argument("--keep-time", action="store_true", help="giữ nguyên t gốc (mặc định dời về hiện tại)")
    p.set_defaults(fn=cmd_replay)

    v = sp.add_parser("validate", help="nghiệm thu so với v7")
    v.add_argument("--loss", type=float, default=6.0)
    v.add_argument("--taper", default="B", choices=list(chm.TAPERS))
    v.add_argument("--lp", type=float, default=None)
    v.add_argument("--fleet", type=float, default=0, help="thêm: chạy đội xe N giây")
    v.set_defaults(fn=lambda a: sys.exit(__import__("aislesim.validate", fromlist=["main"]).main(a)))

    b = sp.add_parser("build-channel", help="dò tia và lưu cache")
    b.add_argument("--loss", type=float, default=6.0)
    b.add_argument("--taper", default="B", choices=list(chm.TAPERS))
    b.set_defaults(fn=lambda a: [chm.load(chm.ChannelConfig(loss_db=a.loss, taper=a.taper)),
                                 chm.load(chm.ChannelConfig(loss_db=4.5, taper="uniform"))])

    args = ap.parse_args((env.get("SIM_ARGS", "").split() if argv is None and len(sys.argv) <= 1 else None) if argv is None else argv)
    args.fn(args)


if __name__ == "__main__":
    main()
