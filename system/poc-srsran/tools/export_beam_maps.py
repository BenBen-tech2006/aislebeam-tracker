#!/usr/bin/env python3
"""Xuất bản đồ công suất 8 beam Butler cho PoC srsRAN (W3).

Dùng lại bộ dò tia của báo cáo v7 (ref/sim/rt.py) và mô hình mảng 2x8 của sim7.py,
tính cho 3 nút AisleBeam trên tường (x = 11.35 / 29.35 / 47.35 m, cao 9.5 m, chúc 25°).

Đầu ra: data/beam_maps_v7.npz
  xs, ys        : lưới 0.5 m (m)
  aisle         : mask điểm nằm trong lối đi (y 5..33 m, ngoài kệ), dạng (Ny, Nx)
  pw_dbm        : công suất thu (dBm) shape (3 nút, 8 beam, Ny, Nx), float16
  intf_dbm      : nhiễu đồng kênh trung bình từ 2 nút còn lại khi chúng phục vụ AGV của mình (dBm)
  noise_dbm     : nền nhiễu 100 MHz, NF 9 dB
  beam_sin      : sin góc lái của 8 beam (thứ tự như BT_SIN trong sim7.py)
  meta          : chuỗi JSON (tham số)

Chạy (vài phút, 1 lần):  python3 tools/export_beam_maps.py --loss 6.0 --lp 12
"""
import argparse, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'ref', 'sim'))
sys.path.insert(0, SIM)
import rt  # noqa: E402  (ref/sim/rt.py, không cần rt.pkl)

c = 3e8; f = 3.8e9; lam = c / f; k = 2 * np.pi / lam
DH = 37.5e-3; DV = 45e-3; NC = 8
L_RACKREF = rt.L_RACKREF; L_FLOOR = rt.L_FLOOR
X3 = (11.35, 29.35, 47.35)
P = rt.P


def fspl(L):
    return 20 * np.log10(4 * np.pi * L / lam)


def frame(az, tilt):
    a, t = np.radians(az), np.radians(tilt)
    n = np.array([np.cos(a) * np.cos(t), np.sin(a) * np.cos(t), -np.sin(t)])
    h = np.array([-np.sin(a), np.cos(a), 0.0]); v = np.cross(n, h)
    return n, h, v


def local(d, fr):
    n, h, v = fr; xl, yl, zl = d @ n, d @ h, d @ v
    return np.degrees(np.arctan2(yl, xl)), np.degrees(np.arcsin(np.clip(zl, -1, 1))), yl, zl


def g_arr(d, fr, sin_s):
    ph, th, yl, zl = local(d, fr)
    ge = 6 - np.minimum(12 * (ph / 70) ** 2 + 12 * (th / 70) ** 2, 25)
    m = np.arange(NC); psi = -k * DH * m * sin_s
    AFh = np.abs(np.exp(1j * (k * DH * np.outer(yl, m) + psi)).sum(1)) ** 2 / NC
    AFv = np.abs(1 + np.exp(1j * k * DV * zl)) ** 2 / 2
    return ge + 10 * np.log10(AFh + 1e-9) + 10 * np.log10(AFv + 1e-9)


BT_SIN = np.array([s * (2 * i - 1) * np.pi / 8 / (k * DH) for i in (1, 2, 3, 4) for s in (1, -1)])


def pmap(paths, gainfn, PT, LP):
    tot = np.zeros(len(P))
    for p in paths:
        v = p['valid']
        if not v.any():
            continue
        loss = fspl(p['L'][v]) + p['nrk'] * L_RACKREF + p['nfl'] * L_FLOOR + p['pen'][v] * LP
        tot[v] += 10 ** ((PT + gainfn(p['dir'][v]) - loss) / 10)
    return tot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--loss', type=float, default=6.0, help='suy hao mạch Butler+SP8T+pad (dB); FR4 ~6 dB')
    ap.add_argument('--lp', type=float, default=12.0, help='suy hao xuyên kệ (dB)')
    ap.add_argument('--pt', type=float, default=20.0, help='công suất phát mỗi nút (dBm)')
    ap.add_argument('--out', default=os.path.join(HERE, '..', 'data', 'beam_maps_v7.npz'))
    a = ap.parse_args()
    t0 = time.time()
    FRW = frame(90, 25)
    W = []
    for x in X3:
        paths = rt.trace((x, 0.3, 9.5))
        W.append(np.stack([pmap(paths, lambda d, s=s: g_arr(d, FRW, s), a.pt - a.loss, a.lp) for s in BT_SIN]))
        print(f'node x={x}: traced+beams {time.time() - t0:.0f}s', flush=True)
    W = np.stack(W)  # (3, 8, N)
    aisle = (~rt.inrack) & (P[:, 1] > 5) & (P[:, 1] < 33)
    # Nhiễu đồng kênh: mỗi nút phục vụ một AGV ngẫu nhiên trong vùng của nó (như sim7.beam_cov, 40 lần rút)
    rng = np.random.default_rng(0)
    best = W.max(1); srv = best.argmax(0); bidx = W.argmax(1)
    intf = np.zeros(len(P))
    for j in range(3):
        area = np.where((srv == j) & aisle)[0]
        dr = rng.choice(area, 40)
        intf += np.where(srv != j, np.mean([W[j, bidx[j, d]] for d in dr], 0), 0)
    noise_dbm = -174 + 80 + 9
    ny, nx = len(rt.ys), len(rt.xs)
    with np.errstate(divide='ignore'):
        pw_dbm = 10 * np.log10(W + 1e-30).reshape(3, 8, ny, nx)
        intf_dbm = 10 * np.log10(intf + 1e-30).reshape(ny, nx)
    meta = dict(src='ref/sim rt.py + sim7.py g_arr', loss_db=a.loss, lp_db=a.lp, pt_dbm=a.pt, nodes_x=X3,
                node_y=0.3, node_h=9.5, tilt_deg=25, f_hz=f, grid_m=0.5, rx_h=rt.RX_H)
    np.savez_compressed(os.path.abspath(a.out), xs=rt.xs, ys=rt.ys, aisle=aisle.reshape(ny, nx),
                        pw_dbm=np.clip(pw_dbm, -200, 100).astype(np.float16),
                        intf_dbm=np.clip(intf_dbm, -200, 100).astype(np.float16),
                        noise_dbm=noise_dbm, beam_sin=BT_SIN, meta=json.dumps(meta))
    # Kiểm tra nhanh: SINR 5% lối đi (beam tốt nhất, nút phục vụ) phải gần v7 (7.6 dB với loss 4.5)
    s = best.max(0); sinr = 10 * np.log10(s / (intf + 10 ** (noise_dbm / 10)))
    print(f'SINR lối đi: p5={np.percentile(sinr[aisle], 5):.1f} dB, median={np.median(sinr[aisle]):.1f} dB')
    print('saved', os.path.abspath(a.out), f'{time.time() - t0:.0f}s')


if __name__ == '__main__':
    main()
