#!/usr/bin/env python3
"""Xuất pattern 7 beam của mảng nhóm từ result.json (tab Anten) thành CSV cho app 3D của Khang (T-017).

Dùng: python3 tools/app-pattern/export_pattern_for_app.py <result.json> <thu_muc_ra> [--tag g2-butler-v9g07]
Ra hai bộ trong <thu_muc_ra>:
  sau-IL/    beam_0_<tag>.csv .. beam_6_<tag>.csv  gain SAU C1 + Butler + SMA (mỗi beam trừ loss_il_db của chính nó, f0 3,8 GHz),
                                                   tính cho 1 W vào cổng Butler
  truoc-IL/  cùng tên                              chỉ mảng + mạch C1, trước Butler
  manifest.json
Mỗi CSV: cắt azimuth φ = 0°, −90..90° bước 1°, cột angle_deg, gain_dbi (trung bình 2 pol, realized gain).
Giới hạn: dịch phẳng theo loss_il_db là gần đúng; pattern chính xác sau Butler phải lấy từ bước ghép S-parameter
(tools/hfss/cascade_feed.py, add_butler_il.py) khi chốt Butler cuối, rồi chạy lại script này."""
import json, os, sys
import numpy as np

def main(src, out, tag):
    r = json.load(open(src, encoding='utf-8'))
    man = {'tag': tag, 'source_result': os.path.relpath(src), 'result_id': r.get('id'), 'f_ghz': 3.8,
           'plane': 'azimuth phi=0, trung binh 2 pol, realized gain', 'azimuth_step_deg': 1,
           'sets': {'sau-IL': 'sau C1 + Butler + SMA, 1 W vao cong Butler (chua gom hao ngoai Butler 2,7 dB)',
                    'truoc-IL': 'mang + mach C1, truoc Butler'}, 'beams': []}
    for sub, il in (('sau-IL', True), ('truoc-IL', False)):
        os.makedirs(os.path.join(out, sub), exist_ok=True)
        for b, s in zip(r['beams'], r['curves']['beams_scan']):
            assert b['idx'] == s['idx']
            th = np.array(s['theta_deg'], float); g = np.array(s['gain_db'], float)
            loss = b['loss_il_db'] if il else 0.0
            ang = np.arange(-90, 91); gg = np.interp(ang, th, g) - loss
            fn = f"beam_{b['idx']}_{tag}.csv"
            with open(os.path.join(out, sub, fn), 'w') as f:
                f.write(f"# PATTERN {tag}: beam {b['idx']}, beta={b['beta_deg']} deg, cong Butler {b.get('port')}, f=3.8 GHz, "
                        f"{'sau' if il else 'truoc'} IL Butler+SMA (tru {loss:.2f} dB)\n# angle_deg, gain_dbi\n")
                for a, v in zip(ang, gg): f.write(f"{a},{v:.2f}\n")
            if il:
                man['beams'].append({'idx': b['idx'], 'file': fn, 'beta_deg': b['beta_deg'], 'butler_port': b.get('port'),
                                     'peak_deg_truoc_IL': float(ang[np.interp(ang, th, g).argmax()]),
                                     'peak_dbi_truoc_IL': round(float(np.interp(ang, th, g).max()), 2),
                                     'peak_dbi_sau_IL': round(float(gg.max()), 2), 'loss_il_db': loss})
    json.dump(man, open(os.path.join(out, 'manifest.json'), 'w'), indent=1, ensure_ascii=False)
    for m in man['beams']: print(m)

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('out'); ap.add_argument('--tag', default="pattern")
    a = ap.parse_args(); main(a.src, a.out, a.tag)
