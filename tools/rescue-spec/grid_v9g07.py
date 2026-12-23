"""Lưới 1 m cho web theo anten chốt 23/12 (Butler v9-g07 + mảng g2): ghi $RESCUE_WORK/rescue_grid_v9g07.json (xem dyn_v9g07.py cho giả định)."""
import os, sys, json, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/sim_core']
import numpy as np
import dyn_v9g07 as m
from lib import *
from dyn_spec_check import WORK
NX, NY = C.NX, C.NY
fr = (~INRACK.reshape(NY // 2, 2, NX // 2, 2)).all(axis=(1, 3))
def g(v, dec=1):
    b = v.reshape(NY, NX).reshape(NY // 2, 2, NX // 2, 2).mean(axis=(1, 3)); return [[(round(float(b[j, i]), dec) if fr[j, i] else None) for i in range(NX // 2)] for j in range(NY // 2)]
def gi(v):
    b = v.reshape(NY, NX)[0::2, 0::2]; return [[(int(b[j, i]) if fr[j, i] else None) for i in range(NX // 2)] for j in range(NY // 2)]
def maps(lp):
    O = m.d.omni_lp(lp); B = m.beams(lp); S = O.max(0); I = O.sum(0) - S; base = db(S / (I + N))
    Sj = O[:, None, :] + B; Ij = O.sum(0)[None, None, :] - O[:, None, :]
    aft = db(Sj / (Ij + N)).reshape(21, -1); bi = aft.argmax(0)
    return base, aft.max(0), bi // 7, bi % 7, O.argmax(0)
man = json.load(zipfile.ZipFile(m.PAT).open('manifest.json'))
b12, a12, n12, k12, s12 = maps(12)
out = dict(note="Mô phỏng, KHÔNG phải đo. Anten chốt 23/12: Butler v9-g07 + mảng g2 (pattern sau Butler+SMA, 3,8 GHz, cắt φ=0°) trừ hao ngoài %.1f dB (SP8T+cáp+chia, GIẢ ĐỊNH). Lưới 1 m (hàng j=y, cột i=x, null=trong kệ). Mạng nền 3 cell trần omni, kệ xuyên 12 dB; nút j chuyển tiếp cell j; sinr_sau = beam tốt nhất (nút, beam) tại ô, chưa gồm chính sách MCU." % m.XO,
    status="v9g07 (tĩnh)", grid=dict(dx=1.0, dy=1.0, nx=NX // 2, ny=NY // 2, W=60.0, D=40.0), thresholds=dict(mat_song_db=3.0, cuu_duoc_db=6.0),
    beams=[dict(beam_idx=b['idx'], cong_butler=b['port'], beta_deg=b['beta_deg'], dinh_deg=b['peak_deg'], gain_dbi_sau_butler=b['peak_dbi'], gain_ca_bang_dbi=b['gain_band_dbi'], sll_xau_nhat_db=b['sll_worst_db']) for b in man['beams']],
    beam_note="beam_idx 0..6 theo góc tăng = cổng B2, B6, B4, B8, B1, B5, B3; B7 nối tải 50 Ω.",
    sinr_truoc=g(b12), sinr_sau=g(a12), tang_sinr_db=g(a12 - b12), srv_cell=gi(s12), best_node=gi(n12), best_beam=gi(k12), sensitivity={})
for lp in (6, 18):
    b, a, n, k, s = maps(lp); out['sensitivity'][f'xuyen_ke_{lp}dB'] = dict(sinr_truoc=g(b), sinr_sau=g(a), tang_sinr_db=g(a - b), best_node=gi(n), best_beam=gi(k))
json.dump(out, open(WORK + '/rescue_grid_v9g07.json', 'w'), separators=(',', ':'), ensure_ascii=False)
print('ok', [b['dinh_deg'] for b in out['beams']])
