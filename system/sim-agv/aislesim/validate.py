"""Nghiệm thu W4: Monte Carlo 30 AGV × 300 lần, so với v7 (sim6.py / report7).

v7 (LP 12 dB, biên độ đều, suy hao mạch 4.5 dB): SINR 5 % = 7.6 dB (bản đồ phủ),
throughput 5 %/AGV = 11.8 Mbps (AisleBeam đồng bộ), 4.2 Mbps (3 cell trần).

    python -m aislesim validate                 # v7 (đều, 4.5 dB) và cấu hình hiện tại (taper B, 6 dB)
    python -m aislesim validate --fleet 600     # thêm: chạy đội xe thật 600 s, lấy mẫu 1 Hz
"""
from __future__ import annotations

import numpy as np

from . import channel as chm
from .radio import aisle_beam, bare_cells

V7 = dict(sinr_p5_map=7.6, tput_p5_ab=11.8, tput_p5_bare=4.2)


def aisle_idx(ch):
    P_y = (np.arange(chm.NY) + 0.5) * chm.GRID
    yy = np.repeat(P_y, chm.NX)
    return np.where(~ch.inrack & (yy > 5) & (yy < 33))[0]


def coverage_p5(ch, seed=0):
    """SINR 5 % theo bản đồ (beam_cov trong sim7.py): mỗi điểm lối đi, nhiễu = nút khác phục vụ
    40 điểm ngẫu nhiên trong vùng của nó."""
    rng = np.random.default_rng(seed)
    A = aisle_idx(ch)
    BM = ch.beam
    best = BM.max(1); srv = best.argmax(0); s = best.max(0); bidx = BM.argmax(1)
    I = np.zeros(BM.shape[2])
    for j in range(BM.shape[0]):
        area = np.intersect1d(np.where(srv == j)[0], A)
        dr = rng.choice(area, 40)
        I += np.where(srv != j, np.mean([BM[j, bidx[j, d]] for d in dr], 0), 0)
    sinr = 10 * np.log10(s / (I + ch.noise_mw))
    return float(np.percentile(sinr[A], 5))


def monte_carlo(ch, n_agv=30, draws=300, seed=7):
    rng = np.random.default_rng(seed)
    A = aisle_idx(ch)
    acc = {"ab": ([], []), "bare": ([], [])}
    act = np.ones(n_agv, bool); ok = -np.ones(ch.beam.shape[0], int)
    for _ in range(draws):
        g = rng.choice(A, n_agv, replace=False)
        r = aisle_beam(ch, g, act, ok); acc["ab"][0].extend(r["sinr"]); acc["ab"][1].extend(r["rate"])
        r = bare_cells(ch, g, act); acc["bare"][0].extend(r["sinr"]); acc["bare"][1].extend(r["rate"])
    return {k: dict(sinr_p5=float(np.percentile(s, 5)), sinr_med=float(np.median(s)),
                    tput_p5=float(np.percentile(t, 5)), tput_med=float(np.median(t)),
                    pass5=float(np.mean(np.array(t) >= 5) * 100))
            for k, (s, t) in acc.items()}


def report(cfg, label):
    ch = chm.load(cfg, verbose=False)
    cov = coverage_p5(ch)
    mc = monte_carlo(ch)
    print(f"\n== {label}: taper {cfg.taper}, suy hao mạch {cfg.loss_db} dB, xuyên kệ {cfg.lp_db} dB")
    print(f"  SINR 5% bản đồ phủ AisleBeam : {cov:6.2f} dB")
    for k, nm in (("ab", "3 AisleBeam đồng bộ"), ("bare", "3 cell trần")):
        m = mc[k]
        print(f"  30 AGV × 300, {nm:20s}: SINR 5% {m['sinr_p5']:6.2f} dB, med {m['sinr_med']:5.1f} | "
              f"tput 5% {m['tput_p5']:5.2f} Mbps, med {m['tput_med']:5.1f} | ≥5 Mbps {m['pass5']:5.1f}%")
    return cov, mc


def within(x, ref, tol=0.10):
    return abs(x - ref) <= tol * abs(ref)


def main(args):
    base = dict(lp_db=args.lp) if args.lp else {}
    cov, mc = report(chm.ChannelConfig(taper="uniform", loss_db=4.5, **base), "Tái lập v7")
    checks = [("SINR 5% bản đồ", cov, V7["sinr_p5_map"]),
              ("tput 5% AisleBeam", mc["ab"]["tput_p5"], V7["tput_p5_ab"]),
              ("tput 5% cell trần", mc["bare"]["tput_p5"], V7["tput_p5_bare"])]
    ok = True
    for nm, x, ref in checks:
        good = within(x, ref)
        ok &= good
        print(f"  [{'ĐẠT' if good else 'TRƯỢT'}] {nm}: {x:.2f} so với v7 {ref} (±10 %)")
    cfg = chm.ChannelConfig(taper=args.taper, loss_db=args.loss, **base)
    report(cfg, "Cấu hình hiện tại")
    if args.fleet:
        fleet_check(cfg, args.fleet)
    return 0 if ok else 1


def fleet_check(cfg, dur_s):
    """Chạy đội xe theo nhiệm vụ (có lối ngang, trạm, sạc), lấy SINR/throughput mỗi giây."""
    from .sim import Simulator, SimConfig
    sim = Simulator(SimConfig(channel=cfg, fading_db=0.0, err_per_h=0.0, seed=3), sink=None)
    s_ab, t_ab, s_b, t_b = [], [], [], []
    for k in range(int(dur_s * 10)):
        sim.step()
        if k % 10 == 9 and k > 600:
            ra, rb = sim.last["wh1"], sim.last["wh1-bare"]
            m = ~np.isnan(ra["sinr"])
            s_ab += list(ra["sinr"][m]); t_ab += list(ra["rate"][m]); s_b += list(rb["sinr"][m]); t_b += list(rb["rate"][m])
    print(f"\n== Đội xe chạy {dur_s} s (bỏ 60 s đầu), mẫu 1 Hz, vị trí gồm cả lối ngang/trạm/sạc")
    for nm, s, t in (("AisleBeam", s_ab, t_ab), ("cell trần", s_b, t_b)):
        print(f"  {nm:10s}: SINR 5% {np.percentile(s, 5):6.2f} dB | tput 5% {np.percentile(t, 5):5.2f} Mbps, "
              f"med {np.median(t):5.1f} | ≥5 Mbps {np.mean(np.array(t) >= 5) * 100:5.1f}%")
