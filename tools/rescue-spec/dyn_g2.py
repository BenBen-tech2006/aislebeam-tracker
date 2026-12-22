"""Mức M11 thấp nhất vẫn giải được bài toán cứu sóng, với pattern A9 + C1 FR4 (g2) (22/12).
Cho đường bao ±40° sau IL Butler + SMA ở MÉP BĂNG (xấu nhất) = X dBi: dịch toàn bộ pattern f0 sao cho đường bao f0 = X (chênh f0 so với mép băng đã nằm trong X vì ta đặt X ở mép băng),
hao ngoài Butler 2,7 dB (xấu nhất), 12 seed × 30 AGV, xuyên kệ 6/12/18 dB. Hai chính sách: base (so với mốc mô hình gốc: mất sóng trong vùng) và final (thông lượng 5% xấu nhất cả đội xe so với 4 Mbps).
Chạy: RESCUE_RESULT=<result.json của g2> python3 dyn_g2.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, HERE + '/sim_core']
import json, time, numpy as np, multiprocessing as mp
import dyn_spec_check as d
from dyn_spec_check import WORK
import engine, exp2
from dyn_mcu_policy import FINAL
from aislesim.channel import Channel, ChannelConfig
ENV_F0 = d.R['metrics']['gain_min_40_il_f0_dbi']
POL = {'base': dict(), 'final': FINAL}
def job(a):
    X, pol, lp, seed = a
    k = ('G2', X, lp)
    if k not in d._cache: d._cache[k] = d.beams_meas([(d.th0, g) for g in d.G0], lp) * 10 ** (-(d.IL[None, :, None] + d.XO + (ENV_F0 - X)) / 10) * 100
    ch = Channel(ChannelConfig(lp_db=float(lp)), d._cache[k], d.omni_lp(lp), d.INRACK)
    sim = engine.Sim(ch, exp2.load_tr(seed, 30), {**exp2.BASE, **POL[pol]}, seed, ch.omni); r = sim.run()
    s = r['sinr']; za = (sim.SM['base'][sim.G] < 3) & (sim.xy[:, :, 1] >= 5); tp = engine.sinr_to_rate(s) / 10
    return (X, pol, lp, seed), (int(za.sum()), int((s[za] < 3).sum()), float(np.percentile(tp, 5)), float((tp < 4).mean()))
if __name__ == '__main__':
    M = d.R['metrics']; edge = M['gain_min_40_il_dbi']
    Xs = [round(edge, 2), 6.6, 5.6, 4.6, 3.6]                          # đường bao ở mép băng; Xs[0] = g2 thật
    jobs = [(X, p, lp, s) for lp in (6, 12, 18) for X in Xs for p in POL for s in d.SEEDS]
    t = time.time()
    with mp.Pool(4) as pool: rows = dict(pool.map(job, jobs, chunksize=4))
    out = {}
    for lp in (6, 12, 18):
        for X in Xs:
            for p in POL:
                v = [rows[(X, p, lp, s)] for s in d.SEEDS]; za = sum(x[0] for x in v)
                out[f'xuyen_ke_{lp}dB/mep_bang_{X}dBi/{p}'] = dict(mat_song=round(100 * sum(x[1] for x in v) / za, 1), tp_p5=round(float(np.mean([x[2] for x in v])), 2), duoi4mbps_pct=round(100 * float(np.mean([x[3] for x in v])), 1))
    json.dump(out, open(WORK + '/dyn_g2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('xong', round(time.time() - t))
