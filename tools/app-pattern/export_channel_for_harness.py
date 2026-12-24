"""Xuất kênh (công suất 3 cell trần + 3 nút x 7 beam trên lưới 0,5 m) và quỹ đạo 30 AGV của mô phỏng Python
để chạy RescueEngine THẬT của app 3D (scripts/engine_harness.mjs ở repo aislebeam-3d-sim) và đối chiếu số.

Chạy (sau tools/rescue-spec/prepare.py, cần RESCUE_WORK có paths.pkl + traj*.npz):
  RESCUE_WORK=/tmp/rescue-spec RESCUE_RESULT=<result.json của mảng g2+Butler> \\
  python3 tools/app-pattern/export_channel_for_harness.py <pattern_zip> <thu_muc_ra> [hao_ngoai_db=2.7]
Tạo: O_<lp>.bin, B_<lp>.bin (float64 little-endian, mW; O (3,G), B (3,7,G), G=120*80), inrack.bin, traj<seed>.bin (float32 (7200,30,2)), meta.json.
"""
import os, sys, json, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [REPO + '/tools/rescue-spec', REPO + '/tools/rescue-spec/sim_core', REPO + '/system/sim-agv']
import numpy as np
import dyn_spec_check as d
from lib import beams_meas, INRACK, N
from dyn_spec_check import WORK

def load_cuts(zip_path):
    z = zipfile.ZipFile(zip_path); cuts = []
    for i in range(7):
        rows = [l.split(',') for l in z.read(f'beam_{i}.csv').decode().splitlines() if l and not l.startswith('#') and not l.startswith('angle')]
        a = np.array([[float(x) for x in r] for r in rows]); cuts.append((a[:, 0], a[:, 1]))
    return cuts

def main(zip_path, out, xo=2.7):
    os.makedirs(out, exist_ok=True); cuts = load_cuts(zip_path)
    for lp in (6, 12, 18):
        O = np.asarray(d.omni_lp(lp), float); B = np.asarray(beams_meas(cuts, lp) * 10 ** (-xo / 10) * 100, float)
        O.astype('<f8').tofile(f'{out}/O_{lp}.bin'); B.astype('<f8').tofile(f'{out}/B_{lp}.bin'); print(lp, O.shape, B.shape)
    np.asarray(INRACK, np.uint8).tofile(f'{out}/inrack.bin')
    json.dump(dict(N=float(N), G=int(O.shape[1])), open(f'{out}/meta.json', 'w'))
    for s in range(1, 13):
        np.load(f'{WORK}/traj{s}.npz')['xy'].astype('<f4').tofile(f'{out}/traj{s}.bin')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 2.7)
