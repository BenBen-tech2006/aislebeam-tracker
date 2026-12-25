"""Giả định robot dùng anten monopole 5G (thay cho 'omni' lý tưởng 0 dBi của sim cứu sóng). So p5 thông lượng cả đội, nền (không mảng) và có AisleBeam.
Mô hình: monopole λ/4 trên mặt phẳng đất (thân robot): đồ thị đứng F(el)=cos(π/2·sin el)/cos el (el = góc ngẩng của tia tới, 0 = ngang; lý thuyết, vd Balanis),
gain = G_đỉnh + 20log10 F. Cộng theo TỪNG TIA của ray tracing (phản xạ gương trên mặt phẳng song song trục toạ độ giữ nguyên |el| nên |el| lúc tới = |el| lúc phát).
G_đỉnh là GIẢ ĐỊNH (chưa đọc được datasheet): mặc định 2 dBi (monopole ngoài 5G có hiệu suất 60–70% thường 2–4 dBi; nhạy 0/4). 'sàn' = đồ thị đứng không xuống dưới −10 dB so với đỉnh (đất hữu hạn lấp null thiên đỉnh).
'p3' = thêm 3 dB lệch phân cực cho beam mảng (mảng 2 phân cực ±45° so với monopole đứng; sim gốc bỏ qua phân cực).
Cấu hình: nen / base / final / pn_L4_dw10 (bật sớm 4 s, lợi ròng, chỉ khi dự đoán ở trong vùng ≥10 s = cấu hình thuyết minh). 12 seed × 30 AGV × 1 h.
Chạy: RESCUE_WORK=/tmp/rescue-spec python3 tools/rescue-spec/dyn_monopole.py [quick] -> $RESCUE_WORK/dyn_monopole.json
"""
import os, sys, json, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/sim_core']
import numpy as np, multiprocessing as mp
import dyn_spec_check as d
from dyn_spec_check import WORK
import lib, dyn_v9g07 as v, dyn_preempt as dp
C = lib.C
VAR = {'omni': None, 'm2': (2.0, None, 0.0), 'm0': (0.0, None, 0.0), 'm4': (4.0, None, 0.0), 'm2f': (2.0, 10.0, 0.0), 'm2p3': (2.0, None, 3.0)}
def gm(dirs, Gp, floor):
    el = np.arcsin(np.clip(np.abs(dirs[:, 2]), 0, 1)); f = np.cos(np.pi / 2 * np.sin(el)) / np.maximum(np.cos(el), 1e-6)
    g = 20 * np.log10(np.maximum(f, 1e-4))
    if floor is not None: g = np.maximum(g, -floor)
    return Gp + g
_cache = {}; CUR = ['omni']
def with_mono(fn, *a):
    p = VAR[CUR[0]]; old = lib.pmap
    if p is not None: lib.pmap = lambda paths, gfn, pt, lp: C._pmap(paths, lambda dd: gfn(dd) + gm(dd, p[0], p[1]), pt, lp, lib.NXY)
    try: return fn(*a)
    finally: lib.pmap = old
def omni_var(lp):
    k = ('O', CUR[0], lp)
    if k not in _cache: _cache[k] = with_mono(lib.omni, lp)
    return _cache[k]
def beams_var(lp, extra=0.0):
    k = ('B', CUR[0], lp, extra)
    if k not in _cache:
        p = VAR[CUR[0]]; pol = p[2] if p else 0.0
        _cache[k] = with_mono(lib.beams_meas, v.CUTS, lp) * 10 ** (-(v.XO + extra + pol) / 10) * 100
    return _cache[k]
d.omni_lp = omni_var; v.beams = beams_var
def job(a):
    cfg, var, lp, seed = a; CUR[0] = var
    (_, _, _), r = dp.job((cfg, lp, seed)); return (f'{cfg}|{var}', lp, seed), r
if __name__ == '__main__':
    seeds = list(d.SEEDS); quick = len(sys.argv) > 1 and sys.argv[1] == 'quick'
    if quick:
        jobs = [(c, vv, 12, 1) for c in ('nen', 'pn_L4_dw10') for vv in ('omni', 'm2')]; seeds = [1]
        for vv in ('m2',):
            O = omni_var(12) if (CUR.__setitem__(0, vv) or True) else 0
        CUR[0] = 'omni'; O0 = omni_var(12); CUR[0] = 'm2'; O2 = omni_var(12); dbr = 10 * np.log10(O2.sum(0) / O0.sum(0)); print('đổi công suất cell tại lưới (dB): p5/p50/p95', np.percentile(dbr, [5, 50, 95]).round(1))
    else:
        main = ('nen', 'base', 'final', 'pn_L4_dw10'); jobs = [(c, 'omni', 12, s) for c in ('nen', 'pn_L4_dw10') for s in seeds[:1]]
        jobs += [(c, 'm2', 12, s) for c in main for s in seeds]
        jobs += [(c, vv, 12, s) for c in ('nen', 'pn_L4_dw10') for vv in ('m0', 'm4', 'm2f') for s in seeds] + [('pn_L4_dw10', 'm2p3', 12, s) for s in seeds]
        jobs += [(c, 'm2', lp, s) for c in ('nen', 'final', 'pn_L4_dw10') for lp in (6, 18) for s in seeds]
        jobs.sort(key=lambda j: j[0] == 'nen')
    t = time.time()
    with mp.Pool(4) as pool: rows = dict(pool.map(job, jobs, chunksize=1))
    out = {f'xuyen_ke_{lp}dB/{n}': dp.summ(rows, n, lp, sorted({k[2] for k in rows if k[:2] == (n, lp)})) for (n, lp) in sorted({(k[0], k[1]) for k in rows})}
    json.dump(out, open(WORK + ('/dyn_monopole_quick.json' if quick else '/dyn_monopole.json'), 'w'), ensure_ascii=False, indent=1)
    for k, x in out.items(): print(k, x['mat_song_trong_day_pct'], x['tp_p5'], x['duoi4_pct'], x['duoi4_ngoai_vung_pct'], flush=True)
    print('xong', round(time.time() - t))
