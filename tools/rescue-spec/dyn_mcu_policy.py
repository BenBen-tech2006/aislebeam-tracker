"""Chính sách chọn beam của MCU: có đưa thông lượng 5% xấu nhất của CẢ đội xe lên ≥ 5 Mbps (sau đó ≥ 4 Mbps theo Ben 21/12) không? A9 + C1 ở mức spec 9,5 dBi (mép băng), hao ngoài Butler 2,7 dB.
Chính sách: base (như cũ), power (giảm công suất beam đủ cứu), netben (chỉ bật khi số robot được cứu qua 5 Mbps > số robot bị nhiễu tụt dưới 5 Mbps),
netben_power (cả hai), oracle (cận trên: beam không gây nhiễu robot khác), nen (không cứu)."""
import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path[:0]=[HERE,HERE+'/sim_core']
import json, time, numpy as np, multiprocessing as mp
import dyn_spec_check as d
from dyn_spec_check import WORK
import engine, exp2
from aislesim.channel import Channel, ChannelConfig
SPEC95_SHIFT = d.R['metrics'].get('gain_min_40_il_f0_dbi', d.ENV_F0) - 9.5          # thiết kế sát spec 9,5 dBi: đường bao cả băng đúng 9,5 ở mép băng
# 'final': chính sách MCU cho mục tiêu 4 Mbps ở 5% xấu nhất: chờ 5 s mới bật beam, bật khi lợi ròng > 0 (robot khác tụt dưới 4+1 Mbps phạt ×10, mất thông lượng dưới 8 Mbps phạt mềm ×30/Mbps), giảm công suất vừa đủ tới SINR 2 dB
FINAL = dict(mcu='netben_power', tp_thr=4.0, tp_guard=1.0, harm_w=10, soft_w=30, tp_hi=8.0, T_det=5.0, theta_succ=2.0, tgt_db=2.0, att_set=(0, 2, 4, 6, 8, 10, 13, 16, 20), att_w=0.05)
POL = {'final': FINAL, 'nen': dict(rescue=False), 'base': dict(), 'power': dict(mcu='power'), 'netben': dict(mcu='netben'), 'netben_power': dict(mcu='netben_power'), 'oracle': dict(collat='drop')}
def job(a):
    design, pol, lp, seed = a
    if design == 'ideal': B = d.beams('ideal', lp)
    else:
        extra = float(design.split('+')[1]) if '+' in design else 0.0     # thêm hao đều k dB lên mọi beam (đo biên)
        k = ('B95', lp, extra)
        if k not in d._cache: d._cache[k] = d.beams_meas([(d.th0, g) for g in d.G0], lp) * 10 ** (-(d.IL[None, :, None] + d.XO + SPEC95_SHIFT + extra) / 10) * 100
        B = d._cache[k]
    ch = Channel(ChannelConfig(lp_db=float(lp)), B, d.omni_lp(lp), d.INRACK)
    sim = engine.Sim(ch, exp2.load_tr(seed, 30), {**exp2.BASE, **POL[pol]}, seed, ch.omni); r = sim.run()
    s = r['sinr']; z = sim.SM['base'][sim.G] < 3; za = z & (sim.xy[:, :, 1] >= 5); tp = engine.sinr_to_rate(s) / 10
    ev = r['ev']; w = [e['wait'] for e in ev if e['wait'] is not None]
    return (design, pol, lp, seed), (int(za.sum()), int((s[za] < 3).sum()), float(np.percentile(tp, 5)), float((tp < 5).mean()), float(np.percentile(tp, 10)), len(ev), len(w), float(np.mean(w)) if w else 0.0, float((tp < 4).mean()))
if __name__ == '__main__':
    designs = ['ideal', 'A9C1_9.5', 'A9C1_9.5+1', 'A9C1_9.5+2', 'A9C1_9.5+3']; pols = list(POL)
    only_a9 = 'a9' in sys.argv[1:]      # chỉ chạy lại mảng A9 + C1 (ví dụ sau khi result.json đổi pattern); giữ nguyên kết quả 'ideal' trong file cũ
    if only_a9: designs = [x for x in designs if x != 'ideal']
    jobs = [(dn, p, lp, s) for lp in (6, 12, 18) for dn in designs for p in pols for s in d.SEEDS if not (p == 'nen' and (dn != 'ideal' or only_a9)) and not (dn.startswith('A9C1_9.5+') and p != 'final')]
    t = time.time()
    with mp.Pool(4) as pool: rows = dict(pool.map(job, jobs, chunksize=4))
    jp = WORK + '/dyn_mcu_policy.json'
    out = json.load(open(jp, encoding='utf-8')) if only_a9 and os.path.exists(jp) else {}
    for lp in (6, 12, 18):
        for dn in designs:
            for p in pols:
                if (dn, p, lp, 1) not in rows and not (p == 'nen'): continue
                if dn.startswith('A9C1_9.5+') and p != 'final': continue
                if p == 'nen' and only_a9: continue
                key = (('ideal' if p == 'nen' else dn), p, lp)
                v = [rows[key + (s,)] for s in d.SEEDS]; za = sum(x[0] for x in v)
                out[f'xuyen_ke_{lp}dB/{dn}/{p}'] = dict(mat_song=round(100 * sum(x[1] for x in v) / za, 1), tp_p5=round(float(np.mean([x[2] for x in v])), 2),
                    tp_p10=round(float(np.mean([x[4] for x in v])), 2), duoi5mbps_pct=round(100 * float(np.mean([x[3] for x in v])), 1), duoi4mbps_pct=round(100 * float(np.mean([x[8] for x in v])), 1),
                    su_kien=sum(x[5] for x in v), duoc_beam=sum(x[6] for x in v), cho_tb_s=round(float(np.mean([x[7] for x in v])), 1))
    json.dump(out, open(WORK + '/dyn_mcu_policy.json', 'w'), ensure_ascii=False, indent=1)
    print('xong', round(time.time() - t))
