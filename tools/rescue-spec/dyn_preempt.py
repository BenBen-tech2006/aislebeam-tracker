"""Thử 'bật sớm': tracker báo vị trí LIÊN TỤC (giả định Ben chấp nhận 23/12), MCU biết sẵn vùng yếu cố định trên bản đồ và bật beam TRƯỚC khi robot vào vùng.
Cùng anten chốt v9-g07 + g2, cùng 12 seed × 30 AGV × 1 h với dyn_v9g07.py. So với: nen (không mảng), base (bật khi mất sóng), final (chờ 5 s + lợi ròng).
Biến thể bật sớm: lead = bật trước khi vào vùng ~lead giây (dự đoán đi thẳng theo hướng 2 mẫu gần nhất từ vị trí cũ pre_lag s); 'pb' = không điều kiện lợi ròng (như base), 'pn' = có (chính sách FINAL).
Nhiễu loạn: pos_err (m, lệch vị trí cố định theo 5 s), hdg_err (độ, sai số hướng ngẫu nhiên mỗi lần dự đoán), 'oracle' = biết trước đường đi.
Chạy: RESCUE_WORK=/tmp/rescue-spec python3 tools/rescue-spec/dyn_preempt.py [quick] -> $RESCUE_WORK/dyn_preempt.json
"""
import os, sys, json, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/sim_core']
import numpy as np, multiprocessing as mp
import dyn_spec_check as d
from dyn_spec_check import WORK
from dyn_mcu_policy import FINAL
import engine, exp2
from lib import *
from aislesim.channel import Channel, ChannelConfig
import dyn_v9g07 as v
PB = dict(pre=True, mcu='base')                       # bật sớm, không điều kiện lợi ròng
PN = {**FINAL, 'pre': True}                           # bật sớm + lợi ròng + giảm công suất + review
def P(kind, **kw): return {**(PB if kind == 'pb' else PN), **kw}
CFG = {'nen': dict(rescue=False), 'base': {}, 'final': FINAL}
for L in (2, 4, 8):
    CFG[f'pb_L{L}'] = P('pb', lead=float(L)); CFG[f'pn_L{L}'] = P('pn', lead=float(L))
for L in (4,):
    for dw in (10,): CFG[f'pb_L{L}_dw{dw}'] = P('pb', lead=float(L), pre_dwell_min=float(dw)); CFG[f'pn_L{L}_dw{dw}'] = P('pn', lead=float(L), pre_dwell_min=float(dw))
CFG['pb_L4_orc'] = P('pb', lead=4.0, pre_pred='oracle', pre_dwell_min=10.0); CFG['pn_L4_orc'] = P('pn', lead=4.0, pre_pred='oracle', pre_dwell_min=10.0)
for k in ('pb', 'pn'):
    CFG[f'{k}_L4_pos3'] = P(k, lead=4.0, pos_err=3.0, pre_dwell_min=10.0)
    CFG[f'{k}_L4_hdg30'] = P(k, lead=4.0, hdg_err=30.0, pre_dwell_min=10.0)
    CFG[f'{k}_L4_hdg60'] = P(k, lead=4.0, hdg_err=60.0, pre_dwell_min=10.0)
    CFG[f'{k}_L4_pos3_hdg30'] = P(k, lead=4.0, pos_err=3.0, hdg_err=30.0, pre_lag=1.0, pre_dwell_min=10.0)
def job(a):
    name, lp, seed = a
    ch = Channel(ChannelConfig(lp_db=float(lp)), v.beams(lp, 0.0), d.omni_lp(lp), INRACK)
    sim = engine.Sim(ch, exp2.load_tr(seed, 30), {**exp2.BASE, **CFG[name]}, seed, ch.omni); r = sim.run()
    s = r['sinr']; za = (sim.SM['base'][sim.G] < 3) & (sim.xy[:, :, 1] >= 5); tp = engine.sinr_to_rate(s) / 10
    zin = sim.SM['base'][sim.G] < 3; nz = ~zin
    on = r.get('nbeams'); ev = r['ev']; w = [e['wait'] for e in ev if e['wait'] is not None]
    st = r['status'] if 'status' in r else None
    return (name, lp, seed), dict(za=int(za.sum()), lost=int((s[za] < 3).sum()), lt6=int((s[za] < 6).sum()), p5=float(np.percentile(tp, 5)), p10=float(np.percentile(tp, 10)),
        lt4=float((tp < 4).mean()), lt5=float((tp < 5).mean()), p5_out=float(np.percentile(tp[nz], 5)), lt4_out=float((tp[nz] < 4).mean()), lt4_in=float((tp[zin] < 4).mean()),
        tp_mean=float(tp.mean()), rec_n=sum(1 for e in ev if e['t_rec'] is not None), rec_s=float(np.sum([e['t_rec']-e['t0'] for e in ev if e['t_rec'] is not None])), lost_s=float((s[za] < 3).sum()*sim.dt)/30/12*0+float((s[za] < 3).sum()*sim.dt), pre=dict(sim.pre_stats), n_review=int(sim.n_review), nbeam_mean=float(np.mean(on)) if on is not None else None, nev=len(ev))
def summ(rows, name, lp, seeds):
    v_ = [rows[(name, lp, s)] for s in seeds]; za = sum(x['za'] for x in v_); m = lambda k: round(float(np.mean([x[k] for x in v_])), 3)
    pre = {k: sum(x['pre'][k] for x in v_) for k in v_[0]['pre']}
    return dict(mat_song_trong_day_pct=round(100 * sum(x['lost'] for x in v_) / za, 1), duoi6_pct=round(100 * sum(x['lt6'] for x in v_) / za, 1), tp_p5=m('p5'), tp_p10=m('p10'),
        duoi4_pct=round(100 * m('lt4'), 2), duoi5_pct=round(100 * m('lt5'), 2), p5_ngoai_vung=m('p5_out'), duoi4_ngoai_vung_pct=round(100 * m('lt4_out'), 2), duoi4_trong_vung_pct=round(100 * m('lt4_in'), 2),
        tp_tb=m('tp_mean'), cuu_duoc_pct=round(100*sum(x['rec_n'] for x in v_)/max(1,sum(x['nev'] for x in v_)),1), cuu_sau_s=round(sum(x['rec_s'] for x in v_)/max(1,sum(x['rec_n'] for x in v_)),1), mat_song_s_moi_xe_gio=round(sum(x['lost_s'] for x in v_)/len(v_)/30,1), beam_bat_tb=m('nbeam_mean'), n_review=sum(x['n_review'] for x in v_), pre=pre, su_kien=sum(x['nev'] for x in v_),
        tp_p5_ss=[round(float(np.mean([rows[(name, lp, s)]['p5'] for s in list(seeds)[i::2]])), 2) for i in (0, 1)])
if __name__ == '__main__':
    quick = len(sys.argv) > 1 and sys.argv[1] == 'quick'
    if quick:
        jobs = [(n, 12, s) for n in ('final', 'pn_L4', 'pn_L4_dw10', 'pn_L4_dw20', 'pb_L4_dw10', 'pn_L2') for s in (1,2)]; seeds = [1,2]
    else:
        seeds = list(d.SEEDS); jobs = []; main = ['nen', 'base', 'final'] + [f'{k}_L{L}' for k in ('pb', 'pn') for L in (2, 4, 8)] + ['pb_L4_dw10', 'pn_L4_dw10']
        for n in main: jobs += [(n, 12, s) for s in seeds]
        for n in CFG:
            if n not in main: jobs += [(n, 12, s) for s in seeds[:6]]
        for lp in (6, 18):
            for n in ('nen', 'base', 'final', 'pb_L4', 'pb_L4_dw10', 'pn_L4_dw10'): jobs += [(n, lp, s) for s in seeds]
        jobs.sort(key=lambda j: -len(j[0]))
    t = time.time()
    with mp.Pool(4) as pool: rows = dict(pool.map(job, jobs, chunksize=1))
    out = {f'xuyen_ke_{lp}dB/{n}': summ(rows, n, lp, sorted({k[2] for k in rows if k[:2] == (n, lp)})) for (n, lp) in sorted({(k[0], k[1]) for k in rows})}
    json.dump(out, open(WORK + ('/dyn_preempt_quick.json' if quick else '/dyn_preempt.json'), 'w'), ensure_ascii=False, indent=1)
    for k, x in out.items(): print(k, x['mat_song_s_moi_xe_gio'], x['cuu_duoc_pct'], x['cuu_sau_s'], x['mat_song_trong_day_pct'], x['tp_p5'], x['duoi4_pct'], x['duoi4_ngoai_vung_pct'], x['pre'], flush=True)
    print('xong', round(time.time() - t))
