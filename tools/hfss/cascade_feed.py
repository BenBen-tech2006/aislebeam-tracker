#!/usr/bin/env python3
"""Ghép mạch ở cổng phần tử (4 cổng) vào mảng 2×8 32 cổng, ghi "mảng hiệu dụng" cùng định dạng HFSS.

Mỗi phần tử một mạch: cổng 1 = Butler pol0, 2 = anten pol0, 3 = anten pol1, 4 = Butler pol1. 4 biến thể,
đối xứng theo cột (biến thể v0 cho cột 1 và 8, v1: 2 và 7, v2: 3 và 6, v3: 4 và 5).
Đầu vào: --array thư mục có S_*.s32p + ff_*_Port*_1.csv; --mod thư mục có C_<tag>v0..3.s4p (HFSS full-wave)
và geom_cpl_<tag>v0..3.json (lấy đoạn 50 Ω đặt cổng, được de-embed).
Đầu ra: --out thư mục S_*.s32p + ff_*, dùng tiếp với import_dualpol_array.py.

    b_ngoài = Cee·a + Cei·SA·x,   x = (I − Cii·SA)⁻¹·Cie·a     (x: sóng tới cổng anten)
    E_hiệu_dụng = E_anten · (I − Cii·SA)⁻¹·Cie
"""
import argparse
import csv
import json
import os
import re

import numpy as np

FREQS = (("3p6", 3.6), ("3p7", 3.7), ("3p8", 3.8), ("3p9", 3.9), ("4p0", 4.0))
C0 = 299792458.0


def read_snp(path, n):
    """Touchstone n cổng (thứ tự cổng như trong file), trả (f_GHz, S[nf, n, n])."""
    v, fmt, unit = [], "MA", 1.0
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.split("!")[0].strip()
        if not line:
            continue
        if line[0] == "#":
            w = line.upper().split()
            fmt = [k for k in ("MA", "DB", "RI") if k in w][0]
            unit = 1.0 if "GHZ" in w else 1e-3 if "MHZ" in w else 1e-9
            continue
        v += [float(x) for x in line.split()]
    d = np.array(v).reshape(-1, 1 + 2 * n * n)
    m = d[:, 1:].reshape(-1, n, n, 2)
    if fmt == "RI":
        s = m[..., 0] + 1j * m[..., 1]
    else:
        s = (m[..., 0] if fmt == "MA" else 10 ** (m[..., 0] / 20)) * np.exp(1j * np.deg2rad(m[..., 1]))
    if n == 2:
        s = s.transpose(0, 2, 1)
    return d[:, 0] * unit, s


def load_circuit(mod, tag, i):
    f, s = read_snp(os.path.join(mod, "C_%sv%d.s4p" % (tag, i)), 4)
    s = s[[int(np.argmin(abs(f - g))) for _, g in FREQS]]
    fd = json.load(open(os.path.join(mod, "geom_cpl_%sv%d.json" % (tag, i)), encoding="utf-8"))["feed"]
    fg = np.array([g for _, g in FREQS])
    th = 2 * np.pi * fg * 1e9 * fd["Lf"] * 1e-3 * np.sqrt(fd["ee50"]) / C0  # pha đoạn 50 Ω ở mỗi cổng
    return s * np.exp(2j * th)[:, None, None]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--array", required=True)
    ap.add_argument("--mod", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    col = np.arange(16) % 8
    s4 = np.stack([load_circuit(args.mod, args.tag, i) for i in range(4)])[np.minimum(col, 7 - col)]  # [phần tử, f, 4, 4]
    num = np.array([2 * k + p + 1 for p in (0, 1) for k in range(16)])  # thứ tự pol-major -> số cổng HFSS

    for fi, (t, fg) in enumerate(FREQS):
        src = os.path.join(args.array, "S_%s.s32p" % t)
        names = [l for l in open(src, encoding="utf-8", errors="replace") if re.match(r"!\s*Port\[\d+\]\s*=", l)]
        assert all(re.match(r"!\s*Port\[%d\]\s*=\s*Port%d:" % (i + 1, i + 1), l) for i, l in enumerate(names)) and len(names) == 32
        f, sa = read_snp(src, 32)
        a = sa[0][np.ix_(num - 1, num - 1)]

        def blk(rows, cols):
            m = np.zeros((32, 32), complex)
            e = np.arange(16)
            for i, p in enumerate(rows):
                for j, q in enumerate(cols):
                    m[16 * i + e, 16 * j + e] = s4[:, fi, p, q]
            return m

        ext, ant = [0, 3], [1, 2]
        cee, cei, cie, cii = blk(ext, ext), blk(ext, ant), blk(ant, ext), blk(ant, ant)
        x = np.linalg.solve(np.eye(32) - cii @ a, cie)
        se = cee + cei @ a @ x
        out = np.empty_like(se)
        out[np.ix_(num - 1, num - 1)] = se
        with open(os.path.join(args.out, "S_%s.s32p" % t), "w", encoding="utf-8") as fo:
            fo.write("! Mang 2x8 + mach cong phan tu (ghep S-parameter, sim). Cong = dau vao mach, phia Butler.\n# GHZ S MA R 50.000000\n")
            fo.writelines(names)
            for r in range(32):
                fo.write(("%.10g " % f[0] if r == 0 else "  ") + " ".join("%.12g %.12g" % (abs(z), np.degrees(np.angle(z))) for z in out[r]) + "\n")

        fields, hdr, th = [], None, None
        for p in range(1, 33):
            r = list(csv.reader(open(os.path.join(args.array, "ff_%s_Port%d_1.csv" % (t, p)), encoding="utf-8")))
            hdr = r[0]
            assert all("[V]" in h for h in hdr[1:])
            d = np.array([[float(q) for q in row] for row in r[1:] if row])
            th = d[:, 0]
            fields.append(d[:, 1:])
        e = np.array(fields)
        ec = e[num - 1][..., 0::2] + 1j * e[num - 1][..., 1::2]  # [pol-major, θ, 2]
        ee = np.einsum("ji,jtc->itc", x, ec)
        for i, p in enumerate(num):
            with open(os.path.join(args.out, "ff_%s_Port%d_1.csv" % (t, p)), "w", newline="", encoding="utf-8") as fo:
                w = csv.writer(fo, quoting=csv.QUOTE_NONNUMERIC)
                w.writerow(hdr)
                for k in range(len(th)):
                    w.writerow([float(th[k]), float(ee[i, k, 0].real), float(ee[i, k, 0].imag), float(ee[i, k, 1].real), float(ee[i, k, 1].imag)])
        if os.path.exists(os.path.join(args.array, "ff2d_%s_Port1_1.csv" % t)):  # far field 2D (cho HPBW đứng)
            raw, head = [], None
            for p in range(1, 33):
                r = list(csv.reader(open(os.path.join(args.array, "ff2d_%s_Port%d_1.csv" % (t, p)), encoding="utf-8")))
                scale = np.array([{"V": 1.0, "mV": 1e-3, "uV": 1e-6, "kV": 1e3}[re.search(r"\[(\w+)\]", h).group(1)] for h in r[0][1:]])
                head = head or [re.sub(r"\[\w+\]", "[V]", h) for h in r[0]]
                raw.append(np.array([[float(q) for q in row] for row in r[1:] if row]))
                raw[-1][:, 1:] *= scale
            raw = np.array(raw)
            cplx = [i for i, h in enumerate(head) if h.startswith("re(")]
            imag = [head.index("im(" + head[i][3:]) for i in cplx]
            e2 = raw[num - 1][..., cplx] + 1j * raw[num - 1][..., imag]
            ee2 = np.einsum("ji,jtc->itc", x, e2)
            for i, p in enumerate(num):
                d = raw[num[i] - 1].copy()
                d[:, cplx], d[:, imag] = ee2[i].real, ee2[i].imag
                with open(os.path.join(args.out, "ff2d_%s_Port%d_1.csv" % (t, p)), "w", newline="", encoding="utf-8") as fo:
                    w = csv.writer(fo, quoting=csv.QUOTE_NONNUMERIC)
                    w.writerow(head)
                    w.writerows([[float(v) for v in row] for row in d])
        print(t, "xong")


if __name__ == "__main__":
    main()
