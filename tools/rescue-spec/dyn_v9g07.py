"""Chạy lại sim cứu sóng với anten CHỐT 23/12: Butler v9-g07 (vòng 8) + mảng g2, pattern 7 búp SAU Butler + SMA (pattern_g2_butler-v9g07, 3,8 GHz, cắt φ=0°).
Pattern đã gồm IL Butler + SMA + mạch C1 + phản xạ; chỉ còn trừ hao ngoài (SP8T + cáp + bộ chia: GIẢ ĐỊNH, mặc định 2,7 dB như dyn_g2.py).
Cấu hình: nền = 3 cell trần omni; nút j chuyển tiếp cell j; K=2, gộp ≤4 robot/beam, dự phòng nút/beam; 12 seed × 30 AGV × 1 giờ; xuyên kệ 6/12/18 dB.
Chính sách: 'base' (bật beam khi mất sóng, như bản thuyết minh) và 'final' (chính sách MCU mục tiêu 4 Mbps ở 5% xấu nhất, dyn_mcu_policy.FINAL); 'nen' = không có mảng.
Chạy: RESCUE_WORK=/tmp/rescue-spec python3 tools/rescue-spec/dyn_v9g07.py  (sau prepare.py)  -> $RESCUE_WORK/dyn_v9g07.json
"""
import os, sys, csv, json, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, HERE + '/sim_core']
import numpy as np, multiprocessing as mp
import dyn_spec_check as d
from dyn_spec_check import WORK
from dyn_mcu_policy import FINAL
import engine, exp2
from lib import *
from aislesim.channel import Channel, ChannelConfig
PAT = os.environ.get('PATTERN_ZIP', '/mnt/project-files/pattern_g2_butler-v9g07.zip')
def load_cuts():
    z = zipfile.ZipFile(PAT); cuts = []
    for i in range(7):
        rows = [l.split(',') for l in z.read(f'beam_{i}.csv').decode().splitlines() if l and not l.startswith('#')][1:] if False else \
               [l.split(',') for l in z.read(f'beam_{i}.csv').decode().splitlines() if l and not l.startswith('#') and not l.startswith('angle')]
        a = np.array([[float(x) for x in r] for r in rows]); cuts.append((a[:, 0], a[:, 1]))
    return cuts
CUTS = load_cuts(); XO = float(os.environ.get('XO_DB', 2.7))
POL = {'nen': dict(rescue=False), 'base': dict(), 'final': FINAL}
_c = {}
def beams(lp, extra=0.0):
    k = (lp, extra)
    if k not in _c: _c[k] = beams_meas(CUTS, lp) * 10 ** (-(XO + extra) / 10) * 100
    return _c[k]
def job(a):
    pol, lp, extra, seed = a
    ch = Channel(ChannelConfig(lp_db=float(lp)), beams(lp, extra), d.omni_lp(lp), INRACK)
    sim = engine.Sim(ch, exp2.load_tr(seed, 30), {**exp2.BASE, **POL[pol]}, seed, ch.omni); r = sim.run()
    s = r['sinr']; za = (sim.SM['base'][sim.G] < 3) & (sim.xy[:, :, 1] >= 5); tp = engine.sinr_to_rate(s) / 10
    ev = r['ev']; w = [e['wait'] for e in ev if e['wait'] is not None]
    return (pol, lp, extra, seed), (int(za.sum()), int((s[za] < 3).sum()), int((s[za] < 6).sum()), float(np.percentile(tp, 5)), float(np.percentile(tp, 10)), float((tp < 5).mean()), float((tp < 4).mean()), len(w), float(np.mean(w)) if w else 0.0)
def static():
    out = {}
    for lp in (6, 12, 18):
        O = d.omni_lp(lp); B = beams(lp) / 1.0; srv = O.argmax(0); S = O.max(0); I = O.sum(0) - S
        base = db(S / (I + N)); lost = AISLE & (base < 3)
        # nút j chuyển tiếp cell j (như sim động): S_j + B_jb trên (I_j + N)
        Sj = O[:, None, :] + B; Ij = O.sum(0)[None, None, :] - O[:, None, :]
        aft = db(Sj / (Ij + N)).reshape(21, -1); bi = aft.argmax(0); after = aft.max(0)
        Sb_best = B.reshape(21, -1)[bi, np.arange(B.shape[2])]; Sj_best = O[bi // 7, np.arange(B.shape[2])]
        gain_sinr = (after - base)[lost]; gain_pow = db((Sj_best + Sb_best) / Sj_best)[lost]
        pc = lambda v, q: round(float(np.percentile(v, q)), 1)
        out[f'xuyen_ke_{lp}dB'] = dict(o_mat_song_pct=round(100 * lost.sum() / AISLE.sum(), 1), n_o=int(lost.sum()),
            tang_sinr_db=dict(p5=pc(gain_sinr, 5), p10=pc(gain_sinr, 10), p25=pc(gain_sinr, 25), median=pc(gain_sinr, 50), p75=pc(gain_sinr, 75), mean=round(float(gain_sinr.mean()), 1)),
            tang_cong_suat_thu_db=dict(p5=pc(gain_pow, 5), p10=pc(gain_pow, 10), median=pc(gain_pow, 50), p75=pc(gain_pow, 75)),
            sinr_truoc=dict(median=pc(base[lost], 50), p5=pc(base[lost], 5)), sinr_sau=dict(median=pc(after[lost], 50), p5=pc(after[lost], 5)),
            cuu_ge3_pct=round(100 * float((after[lost] >= 3).mean()), 1), cuu_ge6_pct=round(100 * float((after[lost] >= 6).mean()), 1), cuu_ge10_pct=round(100 * float((after[lost] >= 10).mean()), 1),
            gain_beam_dbi_sau_hao_ngoai=[round(float(db(B[0, b, :].max()) - 20 + 0), 1) for b in range(0)] )
        out[f'xuyen_ke_{lp}dB'].pop('gain_beam_dbi_sau_hao_ngoai')
    return out
if __name__ == '__main__':
    st = static(); json.dump(st, open(WORK + '/dyn_v9g07_static.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(st, ensure_ascii=False)[:1500], flush=True)
    jobs = [(p, lp, 0.0, s) for lp in (6, 12, 18) for p in POL for s in d.SEEDS] + [('final', lp, ex, s) for lp in (6, 12, 18) for ex in (1.0, 2.0) for s in d.SEEDS] + [('base', lp, ex, s) for lp in (12,) for ex in (1.0, 2.0) for s in d.SEEDS]
    t = time.time()
    with mp.Pool(4) as pool: rows = dict(pool.map(job, jobs, chunksize=2))
    out = {}
    for (pol, lp, ex) in sorted({(k[0], k[1], k[2]) for k in rows}):
        v = [rows[(pol, lp, ex, s)] for s in d.SEEDS]; za = sum(x[0] for x in v)
        out[f'xuyen_ke_{lp}dB/{pol}/hao_them_{ex:g}dB'] = dict(mat_song_trong_day_pct=round(100 * sum(x[1] for x in v) / za, 1), duoi6_pct=round(100 * sum(x[2] for x in v) / za, 1),
            tp_p5_mbps=round(float(np.mean([x[3] for x in v])), 2), tp_p10_mbps=round(float(np.mean([x[4] for x in v])), 2), duoi5mbps_pct=round(100 * float(np.mean([x[5] for x in v])), 1),
            duoi4mbps_pct=round(100 * float(np.mean([x[6] for x in v])), 1), cho_tb_s=round(float(np.mean([x[8] for x in v])), 2), su_kien_duoc_beam=sum(x[7] for x in v),
            tp_p5_ss=[round(float(np.mean([rows[(pol, lp, ex, s)][3] for s in list(d.SEEDS)[i::2]])), 2) for i in (0, 1)])
    json.dump(out, open(WORK + '/dyn_v9g07.json', 'w'), ensure_ascii=False, indent=1); print('xong', round(time.time() - t))
