#!/usr/bin/env python3
"""Đưa kết quả mảng 2×8 dual-pol (32 cổng, bộ A9 trở đi) từ thư mục HFSS lên mục "Anten thiết kế thực tế".

Khác upload_aedt.py: mảng được giải thẳng 32 cổng (16 phần tử × 2 phân cực, 2 hàng × 8 cột) ở từng tần số,
file có sẵn trong thư mục kết quả của thread tối ưu mảng (E:\\Antenna Papers\\_array_opt\\results\\array\\test_a9_2x8):
    S_3p6.s32p … S_4p0.s32p          Touchstone 32 cổng (cổng 2k+1, 2k+2 = hai phân cực của phần tử k, k = hàng·8 + cột)
    ff_3p8_Port1_1.csv … Port32      far field (rETheta, rEPhi, cắt φ = 0°, θ = −90…90°) khi kích 1 cổng
Script tự tổ hợp far field theo dốc pha β giữa 2 cột kề (Butler trực giao: biên độ đều, cột c có pha −c·β),
tính metric, chấm theo spec (spec-b7.json) và ghi result.json. Cần numpy.

Dùng:
  python tools/hfss/import_dualpol_array.py --dir "E:/Antenna Papers/_array_opt/results/array/test_a9_2x8" \\
      --id mang-20261218-a9-2x8-7beam --title "Mảng 2×8 A9, 7 beam B" --betas 0,45,90,135 \\
      --image "<...>/pattern_2x8_A9_3p8GHz.png=Pattern 2 phân cực tại 3,8 GHz (HFSS, biên độ đều)"
Mọi số lấy từ file HFSS; chỗ không có dữ liệu (HPBW đứng vì chỉ có cắt φ = 0°) để null.
"""
import argparse
import csv
import json
import math
import os
import re
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import ab_antenna as ab  # noqa: E402

ETA = 376.7303  # Ω
K = 4 * np.pi / (2 * ETA)
FREQS = (("3p6", 3.6), ("3p7", 3.7), ("3p8", 3.8), ("3p9", 3.9), ("4p0", 4.0))
NP = 16  # phần tử
COL = np.tile(np.arange(8), 2)  # cột của phần tử k


def read_snp(path, n):
    """Touchstone n cổng, trả S[2, 16, 2, 16] = [pol_ra, phần tử_ra, pol_vào, phần tử_vào] ở 1 tần số."""
    names, rows, fmt = {}, [], "MA"
    for line in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r"!\s*Port\[(\d+)\]\s*=\s*(\S+)", line)
        if m:
            names[m.group(2)] = int(m.group(1)) - 1
        line = line.split("!")[0].strip()
        if not line:
            continue
        if line[0] == "#":
            fmt = [k for k in ("MA", "DB", "RI") if k in line.upper().split()][0]
            continue
        rows += [float(x) for x in line.split()]
    v = np.array(rows).reshape(-1, 1 + 2 * n * n)[:, 1:].reshape(-1, n, n, 2)[0]
    if fmt == "RI":
        s = v[..., 0] + 1j * v[..., 1]
    else:
        s = (v[..., 0] if fmt == "MA" else 10 ** (v[..., 0] / 20)) * np.exp(1j * np.deg2rad(v[..., 1]))
    order = sorted(names, key=lambda q: (int(re.match(r"Port(\d+)", q).group(1)) - 1) % 2 * 100 + int(re.match(r"Port(\d+)", q).group(1)))
    idx = [names[q] for q in order]
    return s[np.ix_(idx, idx)].reshape(2, NP, 2, NP)


def read_ff(path):
    r = list(csv.reader(open(path, encoding="utf-8", errors="replace")))
    h = r[0]
    d = np.array([[float(x) for x in q] for q in r[1:] if q])
    e = np.zeros((len(d), 2), complex)
    for i, c in enumerate(h):
        m = re.match(r"(re|im)\(rE(Theta|Phi)\)\s*\[(\w+)\]", c)
        if m:
            e[:, 0 if m.group(2) == "Theta" else 1] += d[:, i] * {"V": 1.0, "mV": 1e-3, "uV": 1e-6, "kV": 1e3}[m.group(3)] * (1 if m.group(1) == "re" else 1j)
    return d[:, 0], e


def load_field(d, tag):
    """Trường co-pol (±45°) của từng phần tử khi kích từng phân cực: C[pol][phần tử, θ]."""
    q = [[read_ff(os.path.join(d, "ff_%s_Port%d_1.csv" % (tag, 2 * k + p + 1))) for k in range(NP)] for p in (0, 1)]
    th = q[0][0][0]
    e = np.array([[x for _, x in row] for row in q])  # [pol, k, θ, 2]
    i0 = int(np.argmin(abs(th)))
    out = []
    for p in (0, 1):
        v = e[p, :, i0]
        sg = 1 if abs(v[:, 0] + v[:, 1]).sum() >= abs(v[:, 0] - v[:, 1]).sum() else -1
        out.append(math.sqrt(0.5) * (e[p, :, :, 0] + sg * e[p, :, :, 1]))
    return th, out


def fields(d, tag):
    """Far field nhúng [pol, phần tử, θ, (Eθ, Eφ)] ở mặt phẳng quét và dấu co-pol ±45° của từng pol."""
    q = [[read_ff(os.path.join(d, "ff_%s_Port%d_1.csv" % (tag, 2 * k + p + 1))) for k in range(NP)] for p in (0, 1)]
    th = q[0][0][0]
    e = np.array([[x for _, x in row] for row in q])
    i0 = int(np.argmin(abs(th)))
    sg = [1 if abs(e[p, :, i0, 0] + e[p, :, i0, 1]).sum() >= abs(e[p, :, i0, 0] - e[p, :, i0, 1]).sum() else -1 for p in (0, 1)]
    return th, e, sg


def xpd_db(F, beta):
    """XPD (dB) tại đỉnh búp co-pol ±45°, lấy pol xấu hơn, biên độ đều, dốc pha β. F = fields(...)."""
    _, e, sg = F
    a = 0.25 * np.exp(-1j * np.deg2rad(beta) * COL)
    out = []
    for p in (0, 1):
        v = np.einsum("k,ktc->tc", a, e[p])
        co, cx = abs(v[:, 0] + sg[p] * v[:, 1]), abs(v[:, 0] - sg[p] * v[:, 1])
        j = int(np.argmax(co))
        out.append(float(20 * np.log10(co[j] / cx[j])))
    return min(out)


def read_ff2d(path):
    """Far field 2D: θ (hàng), φ (cột), trả (θ, φ, E[θ, φ, (Eθ, Eφ)])."""
    r = list(csv.reader(open(path, encoding="utf-8", errors="replace")))
    cols = []
    for c in r[0][1:]:
        m = re.match(r"(re|im)\(rE(Theta|Phi)\)\s*\[(\w+)\].*Phi='(-?[\d.]+)deg'", c)
        cols.append((0 if m.group(2) == "Theta" else 1, float(m.group(4)), {"V": 1.0, "mV": 1e-3, "uV": 1e-6, "kV": 1e3}[m.group(3)] * (1 if m.group(1) == "re" else 1j)))
    d = np.array([[float(x) for x in q] for q in r[1:] if q])
    ph = np.array(sorted({c[1] for c in cols}))
    e = np.zeros((len(d), len(ph), 2), complex)
    for i, (comp, p, scale) in enumerate(cols):
        e[:, int(np.argmin(abs(ph - p))), comp] += d[:, i + 1] * scale
    return d[:, 0], ph, e


def load_2d(d, tag):
    """Far field 2D nhúng [pol, phần tử, θ, φ, 2], hoặc None nếu thư mục không có file ff2d_*."""
    if not os.path.exists(os.path.join(d, "ff2d_%s_Port1_1.csv" % tag)):
        return None
    q = [[read_ff2d(os.path.join(d, "ff2d_%s_Port%d_1.csv" % (tag, 2 * k + p + 1))) for k in range(NP)] for p in (0, 1)]
    return q[0][0][0], q[0][0][1], np.array([[x[2] for x in row] for row in q])


def hpbw_el(F2, beta, az_deg):
    """HPBW đứng (độ): cắt theo góc ngẩng tại góc phương vị az của búp (cột dọc trục x, hàng dọc trục y), công suất tổng."""
    th, ph, e = F2
    a = 0.25 * np.exp(-1j * np.deg2rad(beta) * COL)
    el = np.arange(-89.0, 90.0, 1.0)
    er, az = np.deg2rad(el), math.radians(az_deg)
    x, y, z = np.cos(er) * math.sin(az), np.sin(er), np.cos(er) * math.cos(az)
    t = np.rad2deg(np.arccos(np.clip(z, -1, 1)))
    f = np.rad2deg(np.arctan2(y, x)) % 360
    i = np.clip(np.searchsorted(th, t, "right") - 1, 0, len(th) - 2)
    j = np.clip(np.searchsorted(ph, f, "right") - 1, 0, len(ph) - 2)
    u, v = (t - th[i]) / (th[i + 1] - th[i]), (f - ph[j]) / (ph[j + 1] - ph[j])
    widths = []
    for p in (0, 1):
        fld = np.einsum("k,ktfc->tfc", a, e[p])
        val = sum(w[:, None] * fld[ii, jj] for w, ii, jj in (((1 - u) * (1 - v), i, j), (u * (1 - v), i + 1, j), ((1 - u) * v, i, j + 1), (u * v, i + 1, j + 1)))
        g = 10 * np.log10(np.maximum((abs(val) ** 2).sum(1), 1e-12))
        widths.append(hpbw_deg(el, g))
    return None if any(w is None for w in widths) else sum(widths) / 2


def gain_db(c, beta):
    """Realized gain (dBi) trung bình hai phân cực, biên độ đều, 1 W vào mảng (vector kích thích chuẩn hoá)."""
    a = 0.25 * np.exp(-1j * np.deg2rad(beta) * COL)
    g = [K * abs(a @ c[p]) ** 2 for p in (0, 1)]
    return 10 * np.log10(np.maximum((g[0] + g[1]) / 2, 1e-6))


def sll_db(g):
    i = int(np.argmax(g))
    lo = hi = i
    while lo > 0 and g[lo - 1] < g[lo]:
        lo -= 1
    while hi < len(g) - 1 and g[hi + 1] < g[hi]:
        hi += 1
    return float(np.r_[g[:lo], g[hi + 1:]].max() - g[i])


def peak_deg(th, g):
    i = int(np.argmax(g))
    if 0 < i < len(g) - 1:  # nội suy parabol
        a, b, c = g[i - 1], g[i], g[i + 1]
        den = a - 2 * b + c
        if abs(den) > 1e-9:
            return float(th[i] + 0.5 * (a - c) / den * (th[1] - th[0]))
    return float(th[i])


def hpbw_deg(th, g):
    i = int(np.argmax(g))
    t = g[i] - 3

    def edge(step):
        j = i
        while 0 <= j + step < len(g) and g[j + step] > t:
            j += step
        k = j + step
        if k < 0 or k >= len(g):
            return None
        return th[j] + (t - g[j]) / (g[k] - g[j]) * (th[k] - th[j])

    lo, hi = edge(-1), edge(1)
    return None if lo is None or hi is None else float(hi - lo)


def active_s11(s, beta, sign):
    """Active S11 (dB) xấu nhất trong mọi phần tử, 2 pol, với kích thích biên độ đều dốc pha β."""
    a = np.exp(-1j * np.deg2rad(sign * beta) * COL) / 4
    return max(float(20 * np.log10(abs((s[p, :, p] @ a) / a).max())) for p in (0, 1))


def iso_2pol(s, beta, sign):
    """Công suất sang phân cực còn lại (dB), cộng mọi phần tử, so với 1 W vào pol kích."""
    a = np.exp(-1j * np.deg2rad(sign * beta) * COL) / 4
    return max(float(10 * np.log10((abs(s[1 - p, :, p] @ a) ** 2).sum())) for p in (0, 1))


def beta_of_angle(theta, dx, f):
    return 360.0 * dx * math.sin(math.radians(theta)) / (ab.C0 / f)


def plot_figure(path, th, betas, G, beams, m58):
    sys.path.insert(0, os.path.join(ROOT, "design"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import ab_style as st
    st.apply()
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for i, b in enumerate(betas):
        ax[0].plot(th, G["3p8"][b], color=st.BEAM[i], lw=1.6, label="%s (β %+d°)" % (("%+d°" % round(beams[i]["peak_deg"])).replace("+0°", "0°"), b))
    ax[0].set(xlim=(-90, 90), ylim=(-10, 20), xlabel="θ (độ), φ = 0°", ylabel="Realized gain (dBi)", title="7 beam ở 3,8 GHz")
    ax[0].legend(ncol=2, fontsize=7, title="Đỉnh thật", title_fontsize=7)
    for tag, f, ls in (("3p6", 3.6, ":"), ("3p8", 3.8, "-"), ("4p0", 4.0, "--")):
        env = np.max([G[tag][b] for b in betas], axis=0)
        ax[1].plot(th, env, color=st.SCHEME["aislebeam"], ls=ls, lw=1.8, label="%.1f GHz" % f)
    ax[1].axhline(10, color=st.INK, lw=0.9, ls="--")
    ax[1].text(-88, 10.4, "10 dBi", fontsize=8)
    ax[1].axvspan(-90, -58, color=st.C["viz"]["band"]); ax[1].axvspan(58, 90, color=st.C["viz"]["band"])
    ax[1].set(xlim=(-90, 90), xlabel="θ (độ), φ = 0°", title="Đường bao 7 beam, vùng xám ngoài ±58°")
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, help="thư mục có S_*.s32p và ff_*_Port*_1.csv")
    ap.add_argument("--id", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--member", default="tv2")
    ap.add_argument("--date", default="2026-12-18")
    ap.add_argument("--betas", default="0,45,90,135", help="β ≥ 0 của bộ beam; tự lấy đối xứng (độ)")
    ap.add_argument("--dx", type=float, default=37.5)
    ap.add_argument("--spec", default="spec-b7.json", help="tên file spec trong data/antenna/real/")
    ap.add_argument("--aedt", default="array_1x8_a9_2x8.aedt")
    ap.add_argument("--design", default="array_1x8_a9_2x8")
    ap.add_argument("--figure", help="tên file png sinh thêm (cần matplotlib): 7 beam ở f₀ + đường bao 3 tần số")
    ap.add_argument("--image", action="append", default=[], help='"đường dẫn=chú thích" (png < 1 MB)')
    ap.add_argument("--notes", default="")
    ap.add_argument("--caveat", action="append", default=[])
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "antenna", "real"))
    args = ap.parse_args()

    spec = json.load(open(os.path.join(ROOT, "data", "antenna", "real", args.spec), encoding="utf-8"))
    band = spec["band"]
    f0 = band["f0_ghz"]
    bp = sorted({abs(float(x)) for x in args.betas.split(",")})
    betas = sorted({s * b for b in bp for s in (1, -1)})  # tăng dần: −135 … +135
    S = {t: read_snp(os.path.join(args.dir, "S_%s.s32p" % t), 32) for t, _ in FREQS}
    F = {t: load_field(args.dir, t) for t, _ in FREQS}
    th = F["3p8"][0]
    E3 = {t: fields(args.dir, t) for t, _ in FREQS}
    F2 = load_2d(args.dir, "3p8")
    m58 = abs(th) <= 58

    # --- far field theo từng beam, từng tần số
    G = {t: {b: gain_db(F[t][1], b) for b in betas} for t, _ in FREQS}
    t0 = "3p8"
    beams = []
    for i, b in enumerate(betas):
        g = G[t0][b]
        sin_d = (abs(b) / 360.0) * (ab.C0 / f0) / args.dx
        design = math.copysign(math.degrees(math.asin(min(1.0, sin_d))), b)
        pk = peak_deg(th, g)
        s11 = max(active_s11(S[t], b, 1) for t, _ in FREQS)
        iso = max(iso_2pol(S[t], b, 1) for t, _ in FREQS)
        beams.append({
            "idx": i, "beta_deg": b, "design_deg": round(design, 2), "peak_deg": round(pk, 2),
            "gain_dbi": round(float(g.max()), 2), "hpbw_az_deg": None if hpbw_deg(th, g) is None else round(hpbw_deg(th, g), 2),
            "sll_db": round(sll_db(g), 2), "active_s11_max_db": round(s11, 2), "pointing_err_deg": round(pk - design, 2),
            "hpbw_el_deg": None if F2 is None or hpbw_el(F2, b, pk) is None else round(hpbw_el(F2, b, pk), 2), "iso_2pol_db": round(iso, 2),
            "xpd_db": round(min(xpd_db(E3[t], b) for t, _ in FREQS), 2),
        })

    inner = [x for x in beams if abs(x["beta_deg"]) <= bp[-2]]  # bỏ cặp beam ngoài cùng
    outer = [x for x in beams if abs(x["beta_deg"]) == bp[-1]]
    near = [x for x in beams if abs(x["beta_deg"]) <= bp[1]]  # beam 0 và cặp kề

    # --- điểm giao hai beam kề (so với đỉnh cao hơn), tại f0
    xo = []
    for a, b2 in zip(beams[:-1], beams[1:]):
        lo, hi = sorted((a["peak_deg"], b2["peak_deg"]))
        mm = (th >= lo) & (th <= hi)
        env = np.maximum(G[t0][a["beta_deg"]], G[t0][b2["beta_deg"]])
        j = int(np.argmin(np.where(mm, env, 99)))
        top = max(a["gain_dbi"], b2["gain_dbi"])
        xo.append({"between": [a["beta_deg"], b2["beta_deg"]], "theta_deg": float(th[j]), "gain_dbi": round(float(env[j]), 2), "drop_db": round(float(env[j]) - top, 2)})
    inner_ids = {x["beta_deg"] for x in inner}
    xo_in = [x["drop_db"] for x in xo if set(x["between"]) <= inner_ids]

    # --- theo tần số
    f_list = [f for _, f in FREQS]
    peak_vs_f = [[round(float(G[t][b].max()), 2) for t, _ in FREQS] for b in betas]
    env_min = []
    for t, _ in FREQS:
        env = np.max([G[t][b] for b in betas], axis=0)
        env_min.append(round(float(env[m58].min()), 2))
    s11_vs_f = [[round(max(active_s11(S[t], b, 1), active_s11(S[t], b, -1)), 2) for t, _ in FREQS] for b in betas]
    # S11 theo góc cố định (không dùng bộ β của Butler): tính ở từng tần số
    fixed = max(max(active_s11(S[t], beta_of_angle(a, args.dx, f), sg) for sg in (1, -1)) for t, f in FREQS for a in (0, 15, 30, 45, 58))
    butler = max(x["active_s11_max_db"] for x in beams)

    # --- ghép cổng: |S_pq| lớn nhất giữa hai cổng khác nhau
    cpl = -99.0
    for t, _ in FREQS:
        m = np.abs(S[t].reshape(32, 32))
        np.fill_diagonal(m, 0)
        cpl = max(cpl, float(20 * np.log10(m.max())))

    lam_hi = ab.C0 / band["f_high_ghz"]
    metrics = {
        "active_s11_max_db": round(max(fixed, butler), 2),
        "active_s11_butler_db": round(butler, 2),
        "active_s11_fixed_angle_db": round(fixed, 2),
        "gain_inner_dbi": min(x["gain_dbi"] for x in near),
        "gain_outer_dbi": min(x["gain_dbi"] for x in outer),
        "gain_min_58_dbi": min(env_min),
        "hpbw_inner_deg": [min(x["hpbw_az_deg"] for x in inner), max(x["hpbw_az_deg"] for x in inner)],
        "crossover_min_db": min(xo_in),
        "crossover_outer_db": min(x["drop_db"] for x in xo),
        "sll_inner_max_db": max(x["sll_db"] for x in inner),
        "sll_outer_db": max(x["sll_db"] for x in outer),
        "dx_lambda_fhigh": round(args.dx / lam_hi, 3),
        "pointing_err_max_deg": max(abs(x["pointing_err_deg"]) for x in inner),
        "hpbw_el_deg": None if any(x["hpbw_el_deg"] is None for x in inner) else [min(x["hpbw_el_deg"] for x in inner), max(x["hpbw_el_deg"] for x in inner)],
        "xpd_min_db": min(x["xpd_db"] for x in beams),
        "iso_2pol_max_db": max(x["iso_2pol_db"] for x in beams),
        "coupling_max_db": round(cpl, 2),
        "taper_loss_db": 0.0,
    }
    curves = {
        "beams_scan": [{"idx": i, "theta_deg": [float(x) for x in th], "gain_db": [round(float(v), 2) for v in G[t0][b]]} for i, b in enumerate(betas)],
        "active_s11": {"f_ghz": f_list, "beams": s11_vs_f},
        "gain_vs_f": {"f_ghz": f_list, "beams": peak_vs_f, "min_58": env_min},
    }
    files = []
    outdir = os.path.join(args.out, args.id)
    os.makedirs(outdir, exist_ok=True)
    if args.figure:
        plot_figure(os.path.join(outdir, args.figure), th, betas, G, beams, m58)
        files.append({"path": "data/antenna/real/%s/%s" % (args.id, args.figure), "kind": "image",
                      "caption": "Pattern mặt phẳng quét (φ = 0°) của 7 beam ở 3,8 GHz và đường bao ở 3,6 / 3,8 / 4,0 GHz, so với ngưỡng 10 dBi trong ±58° (HFSS, biên độ đều, trước IL)"})
    for n, im in enumerate(args.image, 1):
        p, cap = im.split("=", 1)
        dst = "%02d-%s" % (n, re.sub(r"[^A-Za-z0-9._-]+", "-", os.path.basename(p)))
        shutil.copyfile(p, os.path.join(outdir, dst))
        files.append({"path": "data/antenna/real/%s/%s" % (args.id, dst), "kind": "image", "caption": cap})
    res = {
        "schema": "aislebeam-antenna-result/1", "id": args.id, "kind": "array", "title": args.title, "member": args.member, "date": args.date,
        "sample": False, "spec": args.spec, "geometry": None,
        "source": {"tool": "HFSS 2018.2.0", "aedt": args.aedt, "design": args.design, "solution": "adaptive 3,8 GHz + 5 điểm 3,6–4,0 GHz, 32 cổng", "script": "import_dualpol_array.py 1.0"},
        "band": band, "metrics": metrics, "curves": curves, "beams": beams, "crossovers": xo, "files": files,
        "caveats": args.caveat, "notes": args.notes,
    }
    sc = ab.score(res, spec)
    res["score"] = {k: v for k, v in sc.items() if k != "rows"}
    json.dump(res, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(outdir, "result.json"), "a").write("\n")
    ip = os.path.join(args.out, "index.json")
    idx = json.load(open(ip, encoding="utf-8")) if os.path.exists(ip) else {"results": []}
    entry = {"id": args.id, "kind": "array", "title": args.title, "member": args.member, "date": args.date, "sample": False,
             "path": "data/antenna/real/%s/result.json" % args.id, "geometry": None, "total_pct": sc["total_pct"], "verdict": sc["verdict"]}
    idx["results"] = [entry] + [e for e in idx["results"] if e["id"] != args.id]
    json.dump(idx, open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(ip, "a").write("\n")
    print(json.dumps(metrics, ensure_ascii=False, indent=1))
    print("tổng %s%% · phủ %s%% · %s" % (sc["total_pct"], sc["coverage_pct"], sc["verdict_label"]))
    for r in sc["rows"]:
        print(r["id"], r["value"], r["pct"], r["pass"])


if __name__ == "__main__":
    main()
