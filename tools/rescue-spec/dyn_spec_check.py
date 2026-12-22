import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..'))
WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
sys.path[:0]=[HERE,HERE+'/sim_core']
"""Kiểm đầu-cuối spec-rescue.json: chạy mô phỏng cứu sóng 30 AGV với A9 + C1 đúng số spec (hao ngoài Butler 2,7 dB, mép băng, ca xấu nhất hình dạng beam),
xuyên kệ 6/12/18 dB, nhiễu cell kề (rho), giảm nhiễu (icic), nhiều seed; so với mốc = mô hình gốc (AF lý tưởng, hao 6 dB) CÙNG điều kiện."""
import json, time, numpy as np, multiprocessing as mp
import rc, engine, exp2
from lib import *
from aislesim.channel import Channel, ChannelConfig
R = json.load(open(os.environ.get('RESCUE_RESULT', REPO + '/data/antenna/real/mang-20261221-a9-c1-2x8-7beam/result.json')))
th0 = np.array(R['curves']['beams_scan'][0]['theta_deg']); G0 = [np.array(c['gain_db']) for c in R['curves']['beams_scan']]
IL = np.array([b['loss_il_db'] for b in R['beams']]); PK = np.array([b['peak_deg'] for b in R['beams']])
SEEDS = range(1, 13); XO = 2.7; EDGE = 1.2     # EDGE: đường bao ±58° tụt 1,2 dB ở 3,6 GHz so với 3,8 GHz
ENV_F0, ENV_BAND, SPEC = 9.51, 8.31, 8.1
SPEC_SHIFT = ENV_F0 - SPEC                       # dịch toàn bộ pattern f0 xuống để đường bao CẢ BĂNG đúng bằng 8,1 dBi (mép băng của thiết kế sát spec)
_cache = {}
def omni_lp(lp):
    k = ('O', lp)
    if k not in _cache: _cache[k] = omni(lp)
    return _cache[k]
def flat_cuts():
    mid = (PK[1:] + PK[:-1]) / 2; lo = np.r_[PK[0] - 9, mid]; hi = np.r_[mid, PK[-1] + 9]
    return [np.where((th0 >= lo[i]) & (th0 <= hi[i]), SPEC + IL[i], -40.0) for i in range(7)]
def beams(case, lp):
    k = ('B', case, lp)
    if k in _cache: return _cache[k]
    if case == 'ideal': B = beams_ideal(S7, lp) * 10 ** ((20 - 6) / 10)
    else:
        cuts, extra = G0, 0.0
        if case == 'A9C1_f0': extra = 0.0
        elif case == 'A9C1_mep_bang': extra = EDGE
        elif case.startswith('sat_spec'): extra = SPEC_SHIFT + float(case.split('+')[1])
        elif case.startswith('beam_phang'): cuts, extra = flat_cuts(), float(case.split('+')[1])
        B = beams_meas([(th0, g) for g in cuts], lp) * 10 ** (-(IL[None, :, None] + XO + extra) / 10) * 100
    _cache[k] = B; return B
def job(a):
    case, lp, rho, icic, seed = a
    ch = Channel(ChannelConfig(lp_db=float(lp)), beams(case, lp), omni_lp(lp), INRACK)
    sim = engine.Sim(ch, exp2.load_tr(seed, 30), {**exp2.BASE, 'rho': rho, 'icic': icic}, seed, ch.omni); r = sim.run()
    s = r['sinr']; s0 = r['sinr0']; z = sim.SM['base'][sim.G] < 3; za = z & (sim.xy[:, :, 1] >= 5)
    tp = engine.sinr_to_rate(s) / 10; tp0 = engine.sinr_to_rate(s0) / 10      # Mbps/robot, ~10 robot/cell
    return (case, lp, rho, icic, seed), (int(za.sum()), int((s[za] < 3).sum()), int((s0[za] < 3).sum()), int((s[za] < 6).sum()),
                                          float(np.percentile(tp, 5)), float(np.percentile(tp0, 5)), float((tp < 5).mean()), float((tp0 < 5).mean()))
if __name__ == '__main__':
    cases = ['ideal', 'A9C1_f0', 'A9C1_mep_bang', 'sat_spec+0', 'beam_phang+0'] + ['sat_spec+%d' % x for x in (1, 2, 3, 4, 5)]
    conds = [(lp, 1.0, 0.0) for lp in (6, 12, 18)] + [(lp, 2.0, 0.0) for lp in (6, 12, 18)] + [(lp, 1.0, 10.0) for lp in (6, 12, 18)]
    jobs = [(c, lp, rho, ic, s) for (lp, rho, ic) in conds for c in cases for s in SEEDS]
    jobs.sort(key=lambda j: (j[1], j[0]))
    t = time.time()
    with mp.Pool(4) as p: rows = dict(p.map(job, jobs, chunksize=8))
    out = {}
    for (lp, rho, ic) in conds:
        key = f'xuyen_ke_{lp}dB_nhieu_x{rho:g}_giamnhieu_{ic:g}dB'; out[key] = {}
        for c in cases:
            v = [rows[(c, lp, rho, ic, s)] for s in SEEDS]; za = sum(x[0] for x in v)
            out[key][c] = dict(nen=round(100 * sum(x[2] for x in v) / za, 1), mat_song=round(100 * sum(x[1] for x in v) / za, 1), duoi6=round(100 * sum(x[3] for x in v) / za, 1),
                               ss=[round(100 * sum(x[1] for x in v[i::2]) / sum(x[0] for x in v[i::2]), 1) for i in (0, 1)],
                               tp_p5=round(float(np.mean([x[4] for x in v])), 2), tp_p5_nen=round(float(np.mean([x[5] for x in v])), 2),
                               duoi5mbps_pct=round(100 * float(np.mean([x[6] for x in v])), 1), duoi5mbps_nen_pct=round(100 * float(np.mean([x[7] for x in v])), 1))
    json.dump(out, open(WORK + '/dyn_spec_check.json', 'w'), ensure_ascii=False, indent=1)
    print('xong', round(time.time() - t))
