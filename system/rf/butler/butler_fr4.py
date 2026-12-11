#!/usr/bin/env python3
"""Butler 8x8 microstrip trên FR4 – tổng hợp kích thước, netlist, mô phỏng mô hình TL (scikit-rf).

Chạy:  python butler_fr4.py            (cần numpy, scipy, matplotlib, scikit-rf >= 1.0)
Ra:    butler_netlist.json  (đọc bởi aedt_build_butler.py để dựng HFSS Circuit)
       out/butler_fr4.s16p, out/metrics.json, out/*.png

Quy ước:
  - Cổng beam B1..B8 (phía SP8T), cổng ra A1..A8 = cột anten 1..8 (nối qua cáp đồng pha,
    nên thứ tự vật lý trên board tự do).
  - Hybrid branch-line: p1 vào, p2 thẳng (-90°), p3 chéo (-180°), p4 cách ly.
  - "Dịch pha" = đoạn trễ thêm (độ điện tại f0) so với đường tham chiếu cùng tầng.
GIẢ ĐỊNH: h = 1.6 mm (chưa biết bề dày tấm lab), εr = 4.4, tanδ = 0.02, Cu 35 µm, nhám 1 µm.
"""
import json, os, sys
import numpy as np
import skrf as rf
from skrf.media import MLine
from scipy.optimize import brentq

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

# ---------------- tham số ----------------
SUB = dict(h=1.6e-3, ep_r=4.4, tand=0.02, t=35e-6, rho=1.72e-8, rough=1.0e-6)
F0 = 3.8e9
BAND = (3.7e9, 3.9e9)          # băng nghiệm thu
FSWEEP = (3.5e9, 4.1e9, 121)
DX = 37.5e-3                   # bước cột anten
Z0 = 50.0
# chiều dài nền (độ điện tại f0) – sẽ cập nhật theo layout thật
LEAD_IN_DEG = 90.0             # cổng beam -> hybrid tầng 1
LEAD_A_DEG = 45.0              # hai đoạn dẫn quanh crossover ở khe A (mỗi bên)
GAP_B_DEG = 450.0              # khe B: 4x4 -> hybrid tầng 3 (cung lồng nhau, ước ~1.25 λg)
LEAD_OUT_DEG = 90.0            # hybrid tầng 3 -> đầu nối SMA
AEDT_LEN_SCALE = 1.026         # hệ số kéo dài đoạn khi đưa sang AEDT (hiệu chỉnh theo kết quả AEDT 10/12)
PIPAD_DB = -1.9                # taper B: cột 1,2,7,8
PIPAD_COLS = [0, 1, 6, 7]


def media(freq, W, lossy=True):
    s = dict(SUB)
    if not lossy:
        s.update(tand=0.0, rho=1e-12, rough=0.0)
    return MLine(freq, w=W, h=s["h"], t=s["t"], ep_r=s["ep_r"], tand=s["tand"],
                 rho=s["rho"], rough=s["rough"], model="hammerstadjensen",
                 disp="kirschningjansen")


_f0 = rf.Frequency(F0, F0, 1, "Hz")


def width_for(Z):
    return brentq(lambda W: media(_f0, W, False).z0[0].real - Z, 0.1e-3, 20e-3)


def beta0(W):
    return media(_f0, W, False).gamma[0].imag  # rad/m


def length_for(W, deg):
    return np.deg2rad(deg) / beta0(W)


W50, W35, W25 = width_for(50), width_for(50 / np.sqrt(2)), width_for(25)


# ---------------- netlist ----------------
class Net:
    def __init__(s):
        s.el = []  # (name, nodeA, nodeB, W[m], L[m], note)

    def line(s, name, a, b, W, deg, note=""):
        s.el.append(dict(name=name, a=a, b=b, W=W, L=length_for(W, deg), deg=deg, note=note))

    def hybrid(s, n, p1, p2, p3, p4):
        # p1-p2 & p4-p3: 35.36 Ω λ/4 ; p1-p4 & p2-p3: 50 Ω λ/4
        s.line(f"{n}_s12", p1, p2, W35, 90, "hybrid series 35.36Ω")
        s.line(f"{n}_s43", p4, p3, W35, 90, "hybrid series 35.36Ω")
        s.line(f"{n}_b14", p1, p4, W50, 90, "hybrid shunt 50Ω")
        s.line(f"{n}_b23", p2, p3, W50, 90, "hybrid shunt 50Ω")

    def crossover(s, n, a_in, b_in, a_out, b_out):
        # 3 nhánh = 2 hybrid ghép liền: a_in->a_out thẳng hàng (T1->T3), b_in->b_out (B1->B3)
        # ra chéo: a_in đi tới b_out? -> với 3 nhánh, T1 truyền sang B3 (chéo). Xem kiểm tra bên dưới.
        T2, B2 = f"{n}_T2", f"{n}_B2"
        s.line(f"{n}_s1", a_in, T2, W35, 90, "xover series 35.36Ω")
        s.line(f"{n}_s2", T2, b_out, W35, 90, "xover series 35.36Ω")
        s.line(f"{n}_s3", b_in, B2, W35, 90, "xover series 35.36Ω")
        s.line(f"{n}_s4", B2, a_out, W35, 90, "xover series 35.36Ω")
        s.line(f"{n}_b1", a_in, b_in, W50, 90, "xover shunt 50Ω")
        s.line(f"{n}_b2", T2, B2, W25, 90, "xover shunt 25Ω")
        s.line(f"{n}_b3", b_out, a_out, W50, 90, "xover shunt 50Ω")


def xover_phase():
    """Pha truyền qua crossover tại f0 (không tổn hao) để đặt đường bù."""
    n = Net(); n.crossover("X", "a", "b", "ao", "bo")
    nw = simulate(n, ["a", "b", "ao", "bo"], _f0, lossy=False)
    s = nw.s[0]
    assert abs(s[2, 0]) > 0.99, f"crossover không truyền a->ao: {abs(s[2,0])}"
    return np.angle(s[2, 0], deg=True)


def build_butler(xph):
    """Trả về Net + tên node cổng (B1..B8, A1..A8) + bảng dịch pha."""
    n = Net()
    comp = (-xph) % 360  # đường bù = pha của crossover
    shifts = {}
    # cổng beam -> 2 nhóm (E: k chẵn, O: k lẻ), mỗi nhóm 2 hybrid tầng 1 (e, o)
    # ánh xạ cổng beam sẽ tính lại sau mô phỏng lý tưởng (beam nào ra góc nào)
    bp = iter(range(8))
    for X in "EO":
        for y in "eo":
            u, v = f"B{next(bp)+1}", f"B{next(bp)+1}"
            hu, hv = f"H1{X}{y}_u", f"H1{X}{y}_v"
            n.line(f"Lin_{u}", u, hu, W50, LEAD_IN_DEG, "lead in")
            n.line(f"Lin_{v}", v, hv, W50, LEAD_IN_DEG, "lead in")
            n.hybrid(f"H1{X}{y}", hu, f"{X}{y}0_a", f"{X}{y}1_a", hv)
        # khe A: e1 chéo o0 qua crossover; e0, o1 đi đường bù; trễ 45° ở e0 và o1
        d = {"e0": 45.0, "e1": 0.0, "o0": 0.0, "o1": 45.0}
        for ln in ("e0", "o1"):
            n.line(f"A1_{X}{ln}", f"{X}{ln}_a", f"{X}{ln}_b", W50, LEAD_A_DEG)
            n.line(f"Acomp_{X}{ln}", f"{X}{ln}_b", f"{X}{ln}_c", W50, comp + d[ln],
                   f"bù crossover {comp:.1f}° + dịch {d[ln]:.1f}°")
            n.line(f"A2_{X}{ln}", f"{X}{ln}_c", f"{X}{ln}_d", W50, LEAD_A_DEG)
            shifts[f"A_{X}{ln}"] = d[ln]
        for ln in ("e1", "o0"):
            n.line(f"A1_{X}{ln}", f"{X}{ln}_a", f"{X}{ln}_b", W50, LEAD_A_DEG)
            n.line(f"A2_{X}{ln}", f"{X}{ln}_c", f"{X}{ln}_d", W50, LEAD_A_DEG)
            shifts[f"A_{X}{ln}"] = d[ln]
        n.crossover(f"XA_{X}", f"{X}e1_b", f"{X}o0_b", f"{X}e1_c", f"{X}o0_c")
        # tầng 2: H2[X,m0]: u = e_m0, v = o_m0 ; ra p -> m=m0, q -> m=m0+2
        for m0 in (0, 1):
            n.hybrid(f"H2{X}{m0}", f"{X}e{m0}_d", f"{X}m{m0}_a", f"{X}m{m0+2}_a", f"{X}o{m0}_d")
    # khe B: E trễ 67.5-22.5m ; O trễ 22.5m
    for m in range(4):
        for X, dl in (("E", 67.5 - 22.5 * m), ("O", 22.5 * m)):
            n.line(f"B_{X}{m}", f"{X}m{m}_a", f"H3{m}_{'u' if X=='E' else 'v'}", W50,
                   GAP_B_DEG + dl, f"khe B nền {GAP_B_DEG}° + dịch {dl}°")
            shifts[f"B_{X}{m}"] = dl
        # tầng 3: p -> cột m, q -> cột m+4
        n.hybrid(f"H3{m}", f"H3{m}_u", f"H3{m}_p", f"H3{m}_q", f"H3{m}_v")
        n.line(f"Lout_A{m+1}", f"H3{m}_p", f"A{m+1}", W50, LEAD_OUT_DEG, "lead out")
        n.line(f"Lout_A{m+5}", f"H3{m}_q", f"A{m+5}", W50, LEAD_OUT_DEG, "lead out")
    ports = [f"B{i}" for i in range(1, 9)] + [f"A{i}" for i in range(1, 9)]
    return n, ports, shifts


def simulate(net, ports, freq, lossy=True):
    nodes = {p: [] for p in ports}  # cổng đặt trước để thứ tự cổng S đúng
    cache = {}
    for e in net.el:
        key = (round(e["W"], 9), round(e["L"], 9))
        if key not in cache:
            cache[key] = media(freq, e["W"], lossy).line(e["L"], "m")
        nw = cache[key].copy(); nw.name = e["name"]
        nodes.setdefault(e["a"], []).append((nw, 0))
        nodes.setdefault(e["b"], []).append((nw, 1))
    for i, p in enumerate(ports):
        nodes[p].append((rf.circuit.Circuit.Port(freq, f"P{i+1}_{p}", z0=Z0), 0))
    return rf.circuit.Circuit(list(nodes.values())).network


def analyze(nw, label):
    f = nw.f
    T = nw.s[:, 8:, :8]            # [f, cột, beam]
    i0 = np.argmin(abs(f - F0))
    lam0 = 3e8 / F0
    res = {"label": label, "beams": []}
    colidx = np.arange(8)
    band = (f >= BAND[0] - 1) & (f <= BAND[1] + 1)
    for k in range(8):
        t0 = T[i0, :, k]
        ph = np.unwrap(np.angle(t0))
        slope = np.polyfit(colidx, ph, 1)[0]  # rad/cột
        slope = (slope + np.pi) % (2 * np.pi) - np.pi
        theta = np.degrees(np.arcsin(-slope / (2 * np.pi * DX / lam0)))
        # sai số pha so với dốc lý tưởng (bội lẻ của 22.5°), trên cả băng
        sl_ideal = np.deg2rad(22.5 * (2 * np.round((np.degrees(slope) / 22.5 - 1) / 2) + 1))
        perr, aimb, il, s11 = [], [], [], []
        for j in np.where(band)[0]:
            t = T[j, :, k]
            d = np.angle(t * np.exp(-1j * sl_ideal * colidx))
            d = np.angle(np.exp(1j * (d - np.angle(np.mean(np.exp(1j * d))))))
            perr.append(np.degrees(np.max(abs(d))))
            a = 20 * np.log10(abs(t)); aimb.append(a.max() - a.min())
            il.append(-10 * np.log10(np.sum(abs(t) ** 2)))
            s11.append(20 * np.log10(abs(nw.s[j, k, k])))
        iso = max(20 * np.log10(abs(nw.s[j, kk, k])) for j in np.where(band)[0] for kk in range(8) if kk != k)
        res["beams"].append(dict(port=f"B{k+1}", slope_deg=round(np.degrees(slope), 2),
                                 slope_ideal=round(np.degrees(sl_ideal), 1),
                                 theta_deg=round(float(theta), 2),
                                 il_f0_dB=round(float(-10*np.log10(np.sum(abs(t0)**2))), 2),
                                 il_band_max_dB=round(max(il), 2),
                                 amp_imb_max_dB=round(max(aimb), 2),
                                 phase_err_max_deg=round(max(perr), 2),
                                 s11_band_max_dB=round(max(s11), 1),
                                 iso_band_worst_dB=round(iso, 1)))
    return res


def af_plot(nw, fname):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    i0 = np.argmin(abs(nw.f - F0)); lam0 = 3e8 / F0
    th = np.linspace(-90, 90, 721); k0 = 2 * np.pi / lam0
    taper = np.ones(8); taper[PIPAD_COLS] = 10 ** (PIPAD_DB / 20)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    rows = []
    for k in range(8):
        w = nw.s[i0, 8:, k] * taper
        af = np.abs(np.exp(1j * k0 * DX * np.outer(np.sin(np.radians(th)), np.arange(8))) @ w)
        g = 20 * np.log10(af * np.cos(np.radians(th)).clip(1e-6) + 1e-12)
        ax.plot(th, g - 20 * np.log10(np.sqrt(8)), lw=1.4, label=f"B{k+1}")
        pk = th[np.argmax(g)]
        rows.append((k + 1, pk))
    ax.set_ylim(-35, 2); ax.set_xlim(-90, 90); ax.grid(alpha=.3)
    ax.set_xlabel("θ (°)"); ax.set_ylabel("AF·cosθ (dB, chuẩn hoá theo 8 cột lý tưởng)")
    ax.set_title("AF tổng hợp từ S-param Butler FR4 + π-pad −1.9 dB (cột 1,2,7,8), 3.8 GHz")
    ax.legend(ncol=8, fontsize=8, loc="lower center")
    fig.tight_layout(); fig.savefig(fname, dpi=150); plt.close(fig)
    return rows


def band_plot(nw, fname):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    f = nw.f / 1e9
    fig, ax = plt.subplots(1, 3, figsize=(14, 4))
    for k in range(8):
        ax[0].plot(f, 20 * np.log10(abs(nw.s[:, 8:, k])).max(1), color=f"C{k}", lw=1)
        ax[0].plot(f, 20 * np.log10(abs(nw.s[:, 8:, k])).min(1), color=f"C{k}", lw=1, ls="--")
        ax[1].plot(f, 20 * np.log10(abs(nw.s[:, k, k])), label=f"B{k+1}", lw=1)
        ax[2].plot(f, -10 * np.log10((abs(nw.s[:, 8:, k]) ** 2).sum(1)), lw=1)
    ax[0].axhline(-9.03, color="k", lw=.6); ax[0].set_title("|S| max/min (dB) tới 8 cột")
    ax[1].set_title("S11 cổng beam (dB)"); ax[1].axhline(-10, color="k", lw=.6); ax[1].legend(fontsize=7)
    ax[2].set_title("Suy hao = −10log Σ|S_out|² (dB)"); ax[2].axhline(3.5, color="r", lw=.8)
    for a in ax:
        a.axvspan(BAND[0] / 1e9, BAND[1] / 1e9, color="g", alpha=.08); a.grid(alpha=.3); a.set_xlabel("GHz")
    fig.tight_layout(); fig.savefig(fname, dpi=150); plt.close(fig)


def summary(r):
    b = r["beams"]
    return dict(il_max=max(x["il_band_max_dB"] for x in b), amp_imb=max(x["amp_imb_max_dB"] for x in b),
                phase_err=max(x["phase_err_max_deg"] for x in b), s11=max(x["s11_band_max_dB"] for x in b),
                iso=max(x["iso_band_worst_dB"] for x in b))


def sensitivity():
    """(1) εr thực tế lệch so với 4.4 khi giữ nguyên kích thước; (2) chiều dài khe B; (3) bề dày h
    (thiết kế lại theo h). In bảng tóm tắt."""
    global GAP_B_DEG, W50, W35, W25
    freq = rf.Frequency(BAND[0] - 50e6, BAND[1] + 50e6, 25, "Hz")
    rows = []
    xph = xover_phase(); net, ports, _ = build_butler(xph)
    for er in (4.2, 4.4, 4.6):
        old = SUB["ep_r"]; SUB["ep_r"] = er
        rows.append((f"εr thật {er} (kích thước theo 4.4)", summary(analyze(simulate(net, ports, freq), ""))))
        SUB["ep_r"] = old
    for tdv in (0.015, 0.025):
        old = SUB["tand"]; SUB["tand"] = tdv
        rows.append((f"tanδ {tdv}", summary(analyze(simulate(net, ports, freq), ""))))
        SUB["tand"] = old
    g0 = GAP_B_DEG
    for g in (270.0, 630.0):
        GAP_B_DEG = g; n2, p2, _ = build_butler(xph)
        rows.append((f"khe B {g:.0f}°", summary(analyze(simulate(n2, p2, freq), ""))))
    GAP_B_DEG = g0
    h0 = SUB["h"]; w0 = (W50, W35, W25)
    for h in (0.8e-3, 1.0e-3, 1.2e-3):
        SUB["h"] = h; W50, W35, W25 = width_for(50), width_for(50 / np.sqrt(2)), width_for(25)
        x2 = xover_phase(); n2, p2, _ = build_butler(x2)
        rows.append((f"h {h*1e3:.1f} mm (thiết kế lại, W50 {W50*1e3:.2f} mm)", summary(analyze(simulate(n2, p2, freq), ""))))
    SUB["h"] = h0; W50, W35, W25 = w0
    for name, r in rows:
        print(f"{name:45s}", r)
    return rows


def main():
    os.makedirs(OUT, exist_ok=True)
    xph = xover_phase()
    net, ports, shifts = build_butler(xph)
    freq = rf.Frequency(*FSWEEP[:2], FSWEEP[2], "Hz")
    ideal = simulate(net, ports, freq, lossy=False)
    real = simulate(net, ports, freq, lossy=True)
    real.write_touchstone(os.path.join(OUT, "butler_fr4"))
    ri, rr = analyze(ideal, "không tổn hao"), analyze(real, "FR4 tanδ 0.02")
    lam_g = 2 * np.pi / beta0(W50)
    widths = {"W50_mm": W50 * 1e3, "W35_mm": W35 * 1e3, "W25_mm": W25 * 1e3,
              "lq50_mm": length_for(W50, 90) * 1e3, "lq35_mm": length_for(W35, 90) * 1e3,
              "lq25_mm": length_for(W25, 90) * 1e3, "lambda_g50_mm": lam_g * 1e3,
              "loss50_dB_per_cm": float(8.686 * media(_f0, W50).alpha[0] / 100)}
    tot_len = {}
    # chiều dài đường đi dài nhất (ước) – qua 3 hybrid + crossover + các đoạn dẫn
    path_deg = LEAD_IN_DEG + 180 + 2 * LEAD_A_DEG + (-xph % 360) + 45 + 180 + GAP_B_DEG + 67.5 + 180 + LEAD_OUT_DEG
    metrics = dict(assumptions=dict(SUB, f0=F0, band=BAND, gapB_deg=GAP_B_DEG,
                                    note="h=1.6 mm là GIẢ ĐỊNH, cần đo tấm FR4 của lab"),
                   dims=widths, xover_thru_phase_deg=xph, shifts_deg=shifts,
                   path_deg_approx=path_deg, path_lambda_g=path_deg / 360,
                   ideal=ri, fr4=rr)
    af = af_plot(real, os.path.join(OUT, "af_8beam.png"))
    band_plot(real, os.path.join(OUT, "band.png"))
    metrics["af_peaks"] = af
    json.dump(metrics, open(os.path.join(OUT, "metrics.json"), "w"), indent=1, ensure_ascii=False)
    json.dump(dict(substrate=dict(SUB), f0=F0, sweep=FSWEEP, ports=ports,
                   elements=[dict(e, W_mm=e["W"] * 1e3, L_mm=e["L"] * 1e3) for e in net.el]),
              open(os.path.join(HERE, "butler_netlist.json"), "w"), indent=1, ensure_ascii=False)
    # bản hiệu chỉnh cho AEDT: AEDT cho εeff thấp hơn skrf nên đoạn λ/4 ngắn, mạch dời lên ~2.6% (10/12, AEDT 2018.2)
    json.dump(dict(substrate=dict(SUB), f0=F0, sweep=FSWEEP, ports=ports, len_scale=AEDT_LEN_SCALE,
                   elements=[dict(e, W_mm=e["W"] * 1e3, L_mm=e["L"] * 1e3 * AEDT_LEN_SCALE) for e in net.el]),
              open(os.path.join(HERE, "butler_netlist_aedt.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(widths, indent=1))
    print("crossover thru phase", round(xph, 2), "path ≈", round(path_deg / 360, 2), "λg")
    for r in (ri, rr):
        print("==", r["label"])
        for b in r["beams"]:
            print(b)
    print("AF peaks", af)


if __name__ == "__main__":
    if "--sens" in sys.argv:
        rows = sensitivity()
        os.makedirs(OUT, exist_ok=True)
        json.dump(rows, open(os.path.join(OUT, "sensitivity.json"), "w"), indent=1, ensure_ascii=False)
    else:
        main()
