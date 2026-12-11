"""Sinh DỮ LIỆU MẪU GIẢ đúng định dạng HFSS xuất ra (Touchstone + CSV far field) để thử toàn bộ đường ống
upload_aedt.py → web khi chưa có kết quả thật. KHÔNG phải kết quả mô phỏng: S-parameter là mô hình cộng hưởng
đơn giản, pattern là array factor × cos^qθ. Mọi kết quả sinh từ đây được đánh dấu "sample": true.

    python tools/hfss/make_sample.py element out_dir
    python tools/hfss/make_sample.py array out_dir
"""
import cmath
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ab_antenna as ab  # noqa: E402

FREQS = [3.3 + 0.005 * i for i in range(181)]  # 3.3–4.2 GHz


def gamma(f, f1=3.59, f2=4.01, q=6.0, depth=0.12):
    """Hai cộng hưởng (patch + khe khí) → S11 kiểu băng rộng. Mô hình tượng trưng."""
    def lor(fr):
        x = q * (f / fr - fr / f)
        return 1 / (1 + 1j * x)
    g = 1 - 0.94 * (lor(f1) + lor(f2)) / (1 + 0.5 * abs(lor(f1) * lor(f2)))
    return g * (1 - depth) + depth * 0.2


def write_touchstone(path, S, ports):
    n = len(ports)
    with open(path, "w") as f:
        f.write("! DỮ LIỆU MẪU GIẢ - make_sample.py (không phải HFSS)\n")
        for i, p in enumerate(ports):
            f.write("! Port[%d] = %s\n" % (i + 1, p))
        f.write("# GHZ S MA R 50\n")
        for k, fr in enumerate(FREQS):
            vals = []
            for r in range(n):
                for c in range(n):
                    rr, cc = (c, r) if n == 2 else (r, c)
                    z = S[k][rr][cc]
                    vals.append("%.6g %.4g" % (abs(z), math.degrees(cmath.phase(z))))
            f.write("%.6g " % fr + " ".join(vals) + "\n")


def elem_field(th):
    c = math.cos(math.radians(th))
    return max(c, 0.0) ** 1.2 + 0.03 * (1 - max(c, 0.0))  # thêm chút bức xạ ngược


def write_ff(path, rows, names, phis):
    head = ["Theta [deg]"]
    for nm in names:
        for ph in phis:
            head.append("%s [] - Freq='3.8GHz' Phi='%gdeg'" % (nm, ph))
    with open(path, "w") as f:
        f.write(",".join('"%s"' % h for h in head) + "\n")
        for r in rows:
            f.write(",".join("%.6g" % v for v in r) + "\n")


def element(out):
    os.makedirs(out, exist_ok=True)
    S = []
    for fr in FREQS:
        g = gamma(fr)
        s21 = 10 ** ((-23 + 3 * math.sin(fr * 7)) / 20) * cmath.exp(1j * fr)
        S.append([[g, s21], [s21, gamma(fr, 3.6, 4.0)]])
    write_touchstone(os.path.join(out, "Single_Element.s2p"), S, ["P1_p45", "P2_m45"])
    g0 = 6.4
    rows = []
    for th in range(-180, 181):
        r = [th]
        e_s = elem_field(th) if abs(th) <= 90 else 0.08 * abs(math.cos(math.radians(th)))
        e_e = (max(math.cos(math.radians(th)), 0) ** 0.9 if abs(th) <= 90 else 0.08 * abs(math.cos(math.radians(th))))
        for e in (e_s, e_e):  # RealizedGainTotal
            r.append(g0 - 0.15 + 20 * math.log10(max(e, 1e-4)))
        for e in (e_s, e_e):  # GainTotal
            r.append(g0 + 20 * math.log10(max(e, 1e-4)))
        # rE Ludwig-3: co-pol +45° (X≈Y), cross ≈ −19 dB
        for comp, sgn in (("X", 1), ("Y", 1)):
            for part in ("re", "im"):
                for e in (e_s, e_e):
                    co = e * math.sqrt(0.5)
                    cr = e * 0.112 * math.sqrt(0.5) * (1 if comp == "X" else -1)
                    v = (co + cr) * (1 if part == "re" else 0.05)
                    r.append(v)
        rows.append(r)
    names = ["dB(RealizedGainTotal)", "dB(GainTotal)", "re(rEL3X)", "im(rEL3X)", "re(rEL3Y)", "im(rEL3Y)"]
    write_ff(os.path.join(out, "ab_ff_3.8GHz.csv"), rows, names, [0, 90])
    with open(os.path.join(out, "ab_eff.csv"), "w") as f:
        f.write('"Freq [GHz]","RadiationEfficiency [] - Phi=\'0deg\' Theta=\'0deg\'","PeakRealizedGain [] - Phi=\'0deg\' Theta=\'0deg\'"\n')
        for fr in FREQS:
            f.write("%.4f,%.4f,%.4f\n" % (fr, 0.91 - 0.3 * (fr - 3.8) ** 2, 4.2))
    import json
    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump({"ok": True, "sample": True, "design": "Single_Element (MẪU GIẢ)", "solution": "Setup1 : Sweep",
                   "aedt_version": "make_sample.py", "ports": ["P1_p45", "P2_m45"]}, f, ensure_ascii=False, indent=1)
    return out


def array(out, spec):
    os.makedirs(out, exist_ok=True)
    random.seed(7)
    ad, band = spec["array_design"], spec["band"]
    nx, ny = ad["nx"], ad["ny"]
    n = nx * ny
    pos = [(c, r) for r in range(ny) for c in range(nx)]  # cổng 1–8 hàng 1, 9–16 hàng 2
    ph = [[random.uniform(-math.pi, math.pi) for _ in range(n)] for _ in range(n)]
    S = []
    for fr in FREQS:
        M = [[0j] * n for _ in range(n)]
        for p in range(n):
            for q in range(n):
                if p == q:
                    M[p][q] = gamma(fr, 3.575 + 0.002 * p, 4.025)
                elif q > p:
                    dc, dr = abs(pos[p][0] - pos[q][0]), abs(pos[p][1] - pos[q][1])
                    lvl = -22.0 - 7 * (dc - 1 if dc else 0) - (2 if dr and not dc else 6 * dr) - 0.8 * dc * dc
                    M[p][q] = M[q][p] = 10 ** (lvl / 20) * cmath.exp(1j * (ph[p][q] + 6 * fr))
        S.append(M)
    write_touchstone(os.path.join(out, "Array_2x8.s16p"), S, ["P%d" % (i + 1) for i in range(n)])
    beams = ab.beam_excitations(ad, band["f0_ghz"])
    lam = ab.C0 / band["f0_ghz"]
    k = 2 * math.pi / lam
    g_el, dy = 6.4, 42.0
    files = []
    for b in beams:
        rows = []
        for th in range(-180, 181):
            r = [th]
            vals = []
            for phi in (0, 90):
                t = math.radians(th)
                u = math.sin(t) * (1 if phi == 0 else 0)
                v = math.sin(t) * (1 if phi == 90 else 0)
                af = sum(b["col_amp"][c] * cmath.exp(1j * (k * ad["dx_mm"] * c * u + math.radians(b["col_phase_deg"][c]))) for c in range(nx))
                afy = sum(cmath.exp(1j * k * dy * m * v) for m in range(ny))
                norm = math.sqrt(sum(w * w for w in b["col_amp"]) * ny)
                e = elem_field(th) if abs(th) <= 90 else 0.05
                g = g_el + 20 * math.log10(max(abs(af) * abs(afy) / norm * e, 1e-5))
                vals.append(g)
            r += [vals[0] - 0.25, vals[1] - 0.25, vals[0], vals[1]]
            rows.append(r)
        p = os.path.join(out, "ab_ff_beam%d.csv" % b["idx"])
        write_ff(p, rows, ["dB(RealizedGainTotal)", "dB(GainTotal)"], [0, 90])
        files.append({"idx": b["idx"], "file": os.path.basename(p)})
    with open(os.path.join(out, "manifest.json"), "w") as f:
        import json
        json.dump({"ok": True, "sample": True, "design": "Array_2x8 (MẪU GIẢ)", "solution": "Setup1 : Sweep",
                   "aedt_version": "make_sample.py", "ports": ["P%d" % (i + 1) for i in range(n)],
                   "files": {"touchstone": "Array_2x8.s16p"}, "beams": files}, f, ensure_ascii=False, indent=1)
    return out


if __name__ == "__main__":
    import json
    kind, out = sys.argv[1], sys.argv[2]
    spec = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "antenna", "real", "spec.json"), encoding="utf-8"))
    (element(out) if kind == "element" else array(out, spec))
    print("Đã sinh dữ liệu MẪU GIẢ vào", out)
