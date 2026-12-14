"""AisleBeam5G: phân tích kết quả anten (Touchstone + CSV far field của HFSS) → metric → chấm điểm theo spec.

Chỉ dùng thư viện chuẩn Python 3.8+ (không cần numpy) để chạy được ngay trên máy Windows của nhóm.
Thuật toán chấm điểm giống hệt assets/antenna-real.js (web). Sửa một bên thì sửa cả bên kia,
tools/hfss/test_ab_antenna.py kiểm tra hai bên ra cùng kết quả trên dữ liệu mẫu.

Quy ước:
  * Mặt phẳng quét (ngang) = cut Phi = scan_phi (mặc định 0°, trục x dọc 8 cột); mặt phẳng đứng = Phi = elev_phi (90°).
  * Gain mảng là realized gain HFSS (đã tính mất phối hợp) TRỪ tổn hao taper 10·log10(N / Σw²):
    π-pad nằm trước cổng anten nên HFSS không thấy, spec M2/M3 thì đã trừ phần này.
  * Excitation beam k của Butler N×N: cột c nhận biên độ taper[c], pha c·β_k, β_k = −(2m−1)·180°/N, m = −N/2+1 … N/2.
"""
import cmath
import csv
import io
import math
import re

C0 = 299.792458  # mm·GHz

SCHEMA = "aislebeam-antenna-result/1"


# ---------------------------------------------------------------- Touchstone
def read_touchstone(path_or_text):
    """Trả {freq_ghz:[...], S:[N×N complex mỗi tần số], ports:[tên], z0}."""
    text = path_or_text
    if "\n" not in path_or_text:
        with open(path_or_text, encoding="utf-8", errors="replace") as f:
            text = f.read()
        m = re.search(r"\.s(\d+)p$", path_or_text.lower())
        n_hint = int(m.group(1)) if m else None
    else:
        n_hint = None
    unit, fmt, z0 = 1e-9, "MA", 50.0
    names, nums, first_len = {}, [], None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("!"):
            pm = re.match(r"!\s*Port\[(\d+)\]\s*=\s*(.+)", line)
            if pm:
                names[int(pm.group(1))] = pm.group(2).strip()
            continue
        if line.startswith("#"):
            tok = line[1:].upper().split()
            for i, t in enumerate(tok):
                if t in ("HZ", "KHZ", "MHZ", "GHZ"):
                    unit = {"HZ": 1e-9, "KHZ": 1e-6, "MHZ": 1e-3, "GHZ": 1.0}[t]
                elif t in ("MA", "DB", "RI"):
                    fmt = t
                elif t == "R" and i + 1 < len(tok):
                    z0 = float(tok[i + 1])
            continue
        vals = [float(v) for v in line.split("!")[0].split()]
        if first_len is None:
            first_len = len(vals)
        nums.extend(vals)
    n = n_hint or (max(names) if names else None)
    if not n:  # đoán số cổng từ dòng dữ liệu đầu: 1 cổng 3 số, 2 cổng 9 số, ≥3 cổng mỗi dòng 1 hàng (1 + 2n số)
        n = {3: 1, 9: 2}.get(first_len) or max(1, (first_len - 1) // 2)
    per = 1 + 2 * n * n
    freq, S = [], []
    for k in range(0, len(nums) - per + 1, per):
        row = nums[k:k + per]
        freq.append(row[0] * unit)
        vals = []
        for i in range(n * n):
            a, b = row[1 + 2 * i], row[2 + 2 * i]
            if fmt == "RI":
                vals.append(complex(a, b))
            elif fmt == "DB":
                vals.append(cmath.rect(10 ** (a / 20), math.radians(b)))
            else:
                vals.append(cmath.rect(a, math.radians(b)))
        M = [[0j] * n for _ in range(n)]
        for i in range(n * n):
            r, c = divmod(i, n)
            if n == 2:  # Touchstone v1 2-port: S11 S21 S12 S22 (cột trước)
                r, c = c, r
            M[r][c] = vals[i]
        S.append(M)
    ports = [names.get(i + 1, str(i + 1)) for i in range(n)]
    return {"freq_ghz": freq, "S": S, "ports": ports, "z0": z0}


def db(x):
    return 20 * math.log10(max(abs(x), 1e-12))


# ---------------------------------------------------------------- HFSS CSV
def read_csv(path_or_text):
    if "\n" in path_or_text:
        f = io.StringIO(path_or_text)
    else:
        f = open(path_or_text, newline="", encoding="utf-8-sig", errors="replace")
    with f:
        rows = [r for r in csv.reader(f) if r]
    head = [h.strip().lstrip("﻿") for h in rows[0]]
    data = []
    for r in rows[1:]:
        try:
            data.append([float(v) for v in r[:len(head)]])
        except ValueError:
            continue
    cols = [[row[j] for row in data] for j in range(len(head))]
    return head, cols


_PHI = re.compile(r"Phi\s*=\s*'?\s*(-?[\d.]+)\s*deg", re.I)


def classify_csv(head):
    x = head[0].lower()
    if x.startswith("freq"):
        if any("radiationefficiency" in h.replace(" ", "").lower() for h in head):
            return "antparams"
        if any(re.search(r"S\(", h) for h in head):
            return "sparam"
        return "freq"
    if x.startswith("theta"):
        return "pattern"
    return "other"


def pattern_cuts(head, cols):
    """CSV far field (x = Theta) → {phi: {quantity: [values]}}, theta[]."""
    theta = cols[0]
    cuts = {}
    for j in range(1, len(head)):
        h = head[j]
        m = _PHI.search(h)
        phi = float(m.group(1)) if m else 0.0
        q = h.split(" - ")[0].split("[")[0].strip().replace(" ", "")
        cuts.setdefault(phi, {})[q] = cols[j]
    return theta, cuts


def _pick(cut, names):
    low = {k.lower(): k for k in cut}
    for n in names:
        if n.lower() in low:
            return cut[low[n.lower()]], low[n.lower()]
    for n in names:  # khớp chuỗi con
        for k in cut:
            if n.lower() in k.lower():
                return cut[k], k
    return None, None


GAIN_NAMES = ["dB(RealizedGainTotal)", "dB(GainTotal)", "dB(RealizedGain", "dB(Gain"]


# ---------------------------------------------------------------- pattern metrics
def front(theta, y):
    pts = sorted((t, v) for t, v in zip(theta, y) if -90 <= t <= 90)
    return [p[0] for p in pts], [p[1] for p in pts]


def interp(xs, ys, x):
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / (xs[i + 1] - xs[i]) if xs[i + 1] != xs[i] else 0
            return ys[i] + t * (ys[i + 1] - ys[i])
    return ys[0] if x < xs[0] else ys[-1]


def beam_metrics(theta, g):
    """theta[] (−90…90), g[] dB → đỉnh, góc đỉnh, HPBW (nội suy), SLL so với đỉnh."""
    xs, ys = front(theta, g)
    i0 = max(range(len(ys)), key=lambda i: ys[i])
    pk = ys[i0]

    def edge(step):
        i = i0
        while 0 <= i + step < len(ys) and ys[i + step] > pk - 3:
            i += step
        j = i + step
        if not 0 <= j < len(ys):
            return None
        t = (pk - 3 - ys[i]) / (ys[j] - ys[i]) if ys[j] != ys[i] else 0
        return xs[i] + t * (xs[j] - xs[i])

    lo, hi = edge(-1), edge(1)
    hpbw = (hi - lo) if lo is not None and hi is not None else None
    l = r = i0
    while l > 0 and ys[l - 1] < ys[l]:
        l -= 1
    while r < len(ys) - 1 and ys[r + 1] < ys[r]:
        r += 1
    side = ys[:l] + ys[r + 1:]
    sll = (max(side) - pk) if side else None
    pdeg = xs[i0]
    if 0 < i0 < len(ys) - 1:  # nội suy parabol quanh đỉnh (pattern thường lấy mẫu 1°)
        a, b, c = ys[i0 - 1], ys[i0], ys[i0 + 1]
        den = a - 2 * b + c
        if den < 0:
            d = 0.5 * (a - c) / den
            pdeg = xs[i0] + d * (xs[i0 + 1] - xs[i0 - 1]) / 2
            pk = b - 0.25 * (a - c) * d
    return {"peak_db": pk, "peak_deg": pdeg, "hpbw_deg": hpbw, "sll_db": sll, "x": xs, "y": ys}


def hpbw_full(theta, g):
    """HPBW quanh θ=0 cho búp rộng (phần tử): dùng cả −180…180 nếu cần."""
    m = beam_metrics(theta, g)
    return m["hpbw_deg"]


# ---------------------------------------------------------------- Butler beams
def butler_betas(n):
    return [-(2 * m - 1) * 180.0 / n for m in range(-n // 2 + 1, n // 2 + 1)]


def beam_angle(beta_deg, dx_mm, f_ghz):
    x = -math.radians(beta_deg) / (2 * math.pi / (C0 / f_ghz) * dx_mm)
    return math.degrees(math.asin(x)) if abs(x) <= 1 else None


def beam_excitations(spec_design, f0):
    """[{idx, beta_deg, design_deg, col_amp[], col_phase_deg[]}] sắp theo góc tăng dần."""
    n = spec_design.get("butler_n", spec_design["nx"])
    taper = spec_design.get("taper") or [1.0] * spec_design["nx"]
    out = []
    for beta in butler_betas(n):
        out.append({
            "beta_deg": beta,
            "design_deg": beam_angle(beta, spec_design["dx_mm"], f0),
            "col_amp": list(taper),
            "col_phase_deg": [((c * beta + 180) % 360) - 180 for c in range(spec_design["nx"])],
        })
    out.sort(key=lambda b: b["design_deg"])
    for i, b in enumerate(out):
        b["idx"] = i
    return out


def taper_loss_db(taper):
    return 10 * math.log10(len(taper) / sum(w * w for w in taper))


def default_columns(nports, nx):
    """Cổng → cột. 8 cổng: mỗi cổng 1 cột. 16 cổng: cổng 1–8 hàng 1, 9–16 hàng 2 (sửa bằng --columns nếu khác)."""
    if nports == nx:
        return [[c] for c in range(nx)]
    if nports % nx == 0:
        rows = nports // nx
        return [[c + r * nx for r in range(rows)] for c in range(nx)]
    raise ValueError("Không tự ghép được %d cổng vào %d cột, hãy truyền --columns" % (nports, nx))


# ---------------------------------------------------------------- metrics
def in_band(f, band):
    return band["f_low_ghz"] - 1e-9 <= f <= band["f_high_ghz"] + 1e-9


def element_sparams(ts, band, ports=None):
    n = len(ts["ports"])
    ports = ports if ports is not None else list(range(n))
    f = ts["freq_ghz"]
    sii = [[db(ts["S"][k][p][p]) for k in range(len(f))] for p in ports]
    worst = [max(s[k] for s in sii) for k in range(len(f))]
    inb = [k for k in range(len(f)) if in_band(f[k], band)]
    m = {"s11_max_db": max(worst[k] for k in inb) if inb else None}
    ok = [k for k in inb if worst[k] <= -10]
    m["band_coverage_pct"] = 100.0 * len(ok) / len(inb) if inb else None
    k0 = min(range(len(f)), key=lambda k: abs(f[k] - band["f0_ghz"]))
    lo = hi = None
    if worst[k0] <= -10:
        a = b = k0
        while a > 0 and worst[a - 1] <= -10:
            a -= 1
        while b < len(f) - 1 and worst[b + 1] <= -10:
            b += 1
        lo, hi = f[a], f[b]
    m["bw10_ghz"] = [lo, hi] if lo is not None else None
    m["bw10_pct"] = 100.0 * (hi - lo) / band["f0_ghz"] if lo is not None else None
    m["f_res_ghz"] = f[min(range(len(f)), key=lambda k: worst[k])]
    curves = {"f_ghz": f}
    for i, p in enumerate(ports):
        curves["S%d%d" % (p + 1, p + 1)] = [round(v, 3) for v in sii[i]]
    if len(ports) >= 2:
        s21 = [db(ts["S"][k][ports[1]][ports[0]]) for k in range(len(f))]
        m["s21_max_db"] = max(s21[k] for k in inb) if inb else None
        curves["S21"] = [round(v, 3) for v in s21]
    return m, curves


def element_pattern(theta, cuts, scan_phi=0.0, elev_phi=90.0, pol="auto"):
    m, curves = {}, {}
    for key, phi in (("scan", scan_phi), ("elev", elev_phi)):
        cut = _closest(cuts, phi)
        if cut is None:
            continue
        g, name = _pick(cut, GAIN_NAMES)
        if g is None:
            continue
        xs, ys = front(theta, g)
        curves[key] = {"theta_deg": xs, "gain_db": [round(v, 3) for v in ys], "quantity": name, "phi_deg": phi}
        m["hpbw_%s_deg" % key] = hpbw_full(theta, g)
        if key == "scan":
            m["gain_dbi"] = interp(xs, ys, 0.0)
            m["gain_peak_dbi"] = max(ys)
            back = [v for t, v in zip(theta, g) if abs(abs(t) - 180) < 1e-6]
            if back:
                m["fbr_db"] = m["gain_dbi"] - max(back)
            x = _xpd(theta, cut, pol)
            if x is not None:
                m["xpd_db"], m["pol_used"] = x
    return m, curves


def _closest(cuts, phi):
    if not cuts:
        return None
    k = min(cuts, key=lambda p: abs(((p - phi + 180) % 360) - 180))
    return cuts[k] if abs(((k - phi + 180) % 360) - 180) < 1 else None


def _xpd(theta, cut, pol):
    """XPD ở θ=0 từ phần thực/ảo rE Ludwig-3 (re(rEL3X) …). pol: x | y | slant45 | slant-45 | auto."""
    vals = {}
    for comp in ("X", "Y"):
        re_, _ = _pick(cut, ["re(rEL3%s)" % comp])
        im_, _ = _pick(cut, ["im(rEL3%s)" % comp])
        if re_ is None or im_ is None:
            return None
        k = min(range(len(theta)), key=lambda i: abs(theta[i]))
        vals[comp] = complex(re_[k], im_[k])
    X, Y = vals["X"], vals["Y"]
    r2 = math.sqrt(0.5)
    proj = {"x": (X, Y), "y": (Y, X), "slant45": ((X + Y) * r2, (X - Y) * r2), "slant-45": ((X - Y) * r2, (X + Y) * r2)}
    if pol == "auto":
        pol = max(proj, key=lambda p: abs(proj[p][0]))
    co, cr = proj[pol]
    return db(co) - db(cr), pol


def efficiency_at(head, cols, f0):
    f = cols[0]
    k = min(range(len(f)), key=lambda i: abs(f[i] * _funit(head[0]) - f0))
    for j in range(1, len(head)):
        if "radiationefficiency" in head[j].replace(" ", "").lower():
            v = cols[j][k]
            return v * 100 if v <= 1.5 else v
    return None


def _funit(h):
    h = h.lower()
    return 1e-9 if "[hz]" in h else 1e-6 if "[khz]" in h else 1e-3 if "[mhz]" in h else 1.0


def array_active_s11(ts, beams, columns, band):
    """Active reflection Γ_p = Σ_q S_pq a_q / a_p cho từng beam; trả metric + đường cong xấu nhất từng beam."""
    f = ts["freq_ghz"]
    n = len(ts["ports"])
    out, curves = [], []
    for b in beams:
        a = [0j] * n
        for c, ports in enumerate(columns):
            for p in ports:
                a[p] = b["col_amp"][c] * cmath.exp(1j * math.radians(b["col_phase_deg"][c]))
        worst = []
        for k in range(len(f)):
            S = ts["S"][k]
            w = -999.0
            for p in range(n):
                if abs(a[p]) < 1e-12:
                    continue
                g = sum(S[p][q] * a[q] for q in range(n)) / a[p]
                w = max(w, db(g))
            worst.append(w)
        inb = [worst[k] for k in range(len(f)) if in_band(f[k], band)]
        out.append(max(inb) if inb else None)
        curves.append([round(v, 3) for v in worst])
    coup = None
    for k in range(len(f)):
        if not in_band(f[k], band):
            continue
        for p in range(n):
            for q in range(n):
                if p != q:
                    v = db(ts["S"][k][p][q])
                    coup = v if coup is None else max(coup, v)
    return out, curves, coup


def array_metrics(beam_cuts, beams, spec, active=None, coupling=None, taper_db=0.0, scan_phi=0.0, elev_phi=90.0):
    """beam_cuts[i] = (theta, cuts) của beam i (cùng thứ tự với beams). Trả metric, bảng beam, đường cong."""
    band, ad = spec["band"], spec["array_design"]
    table, scan_curves = [], []
    for i, b in enumerate(beams):
        row = {"idx": b["idx"], "beta_deg": round(b["beta_deg"], 2), "design_deg": round(b["design_deg"], 2)}
        if active is not None:
            row["active_s11_max_db"] = None if active[i] is None else round(active[i], 2)
        bc = beam_cuts[i] if i < len(beam_cuts) else None
        if bc:
            theta, cuts = bc
            cut = _closest(cuts, scan_phi)
            g, name = _pick(cut, GAIN_NAMES) if cut else (None, None)
            if g is not None:
                bm = beam_metrics(theta, g)
                row.update({
                    "peak_deg": round(bm["peak_deg"], 2),
                    "gain_hfss_dbi": round(bm["peak_db"], 2),
                    "gain_dbi": round(bm["peak_db"] - taper_db, 2),
                    "hpbw_az_deg": None if bm["hpbw_deg"] is None else round(bm["hpbw_deg"], 2),
                    "sll_db": None if bm["sll_db"] is None else round(bm["sll_db"], 2),
                    "pointing_err_deg": round(bm["peak_deg"] - b["design_deg"], 2),
                })
                scan_curves.append({"idx": b["idx"], "theta_deg": bm["x"], "gain_db": [round(v - taper_db, 3) for v in bm["y"]], "quantity": name})
            ce = _closest(cuts, elev_phi)
            ge, _ = _pick(ce, GAIN_NAMES) if ce else (None, None)
            if ge is not None:
                row["hpbw_el_deg"] = hpbw_full(theta, ge)
                row["hpbw_el_deg"] = None if row["hpbw_el_deg"] is None else round(row["hpbw_el_deg"], 2)
        table.append(row)

    n = len(table)
    k_in = ad.get("inner_beams", n - 2)
    s = (n - k_in) // 2
    inner = table[s:s + k_in]
    have = [r for r in table if "gain_dbi" in r]
    m = {}

    def pick(rows, key, fn):
        v = [r[key] for r in rows if r.get(key) is not None]
        return fn(v) if v else None

    m["active_s11_max_db"] = pick(table, "active_s11_max_db", max)
    m["coupling_max_db"] = coupling
    near = sorted(have, key=lambda r: abs(r["design_deg"]))
    m["gain_inner_dbi"] = pick(near[:2], "gain_dbi", min)
    b41 = [r for r in have if r["design_deg"] is not None and abs(abs(r["design_deg"]) - 41.1) < 3]
    m["gain_41_dbi"] = pick(b41, "gain_dbi", min)
    hp = [r["hpbw_az_deg"] for r in inner if r.get("hpbw_az_deg") is not None]
    m["hpbw_inner_deg"] = [min(hp), max(hp)] if hp else None
    m["sll_inner_max_db"] = pick(inner, "sll_db", max)
    # beam ngoài (±67°) bị búp phần tử kéo vào trong vài độ là bình thường → chỉ chấm 6 beam trong
    pe = [abs(r["pointing_err_deg"]) for r in inner if r.get("pointing_err_deg") is not None]
    m["pointing_err_max_deg"] = max(pe) if pe else None
    el = [r["hpbw_el_deg"] for r in near[:2] if r.get("hpbw_el_deg") is not None]
    m["hpbw_el_deg"] = sum(el) / len(el) if el else None
    m["dx_lambda_fhigh"] = ad["dx_mm"] / (C0 / band["f_high_ghz"])
    # crossover giữa các beam trong kề nhau, so với đỉnh cao hơn
    byidx = {c["idx"]: c for c in scan_curves}
    xo = []
    for a, b in zip(inner, inner[1:]):
        ca, cb = byidx.get(a["idx"]), byidx.get(b["idx"])
        if not ca or not cb:
            continue
        lo, hi = sorted([a["peak_deg"], b["peak_deg"]])
        best, lvl = None, None
        for t, ya in zip(ca["theta_deg"], ca["gain_db"]):
            if lo <= t <= hi:
                yb = interp(cb["theta_deg"], cb["gain_db"], t)
                d = abs(ya - yb)
                if best is None or d < best:
                    best, lvl = d, min(ya, yb)
        if lvl is not None:
            xo.append(lvl - max(max(ca["gain_db"]), max(cb["gain_db"])))
    m["crossover_min_db"] = min(xo) if xo else None
    return m, table, scan_curves


# ---------------------------------------------------------------- scoring (giống assets/antenna-real.js)
def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def score_criterion(c, value):
    vals = value if isinstance(value, list) else [value]
    if value is None or not vals or not all(_num(v) for v in vals):
        return {"id": c["id"], "value": None, "pct": None, "pass": None, "gap": None}
    lim = c["limit"]
    if c["dir"] == "max":
        gap = max(0.0, max(vals) - lim)
    elif c["dir"] == "min":
        gap = max(0.0, lim - min(vals))
    else:
        gap = max(max(0.0, lim[0] - min(vals)), max(0.0, max(vals) - lim[1]))
    ok = gap <= 1e-9
    pct = 100.0 if ok else max(0.0, 100.0 * (1 - gap / c["tol"])) if c.get("tol") else 0.0
    return {"id": c["id"], "value": value, "pct": round(pct, 1), "pass": ok, "gap": round(gap, 4)}


def score(result, spec):
    kind = result["kind"]
    crit = [c for c in spec["criteria"] if c["kind"] == kind]
    rows = [dict(score_criterion(c, result.get("metrics", {}).get(c["key"])), crit=c) for c in crit]
    wt = sum(c["weight"] for c in crit)
    have = [r for r in rows if r["pct"] is not None]
    wh = sum(r["crit"]["weight"] for r in have)
    total = sum(r["pct"] * r["crit"]["weight"] for r in have) / wh if wh else None
    coverage = 100.0 * wh / wt if wt else 0.0
    hard = [r for r in rows if r["crit"]["hard"]]
    hard_missing = [r for r in hard if r["pct"] is None]
    hard_fail = [r for r in hard if r["pass"] is False]
    v = spec["scoring"]["verdicts"]
    if total is None:
        verdict = "thieu"
    elif total >= v["kha_thi"]["min_total"] and not hard_fail:
        verdict = "kha_thi" if not hard_missing and coverage >= v["kha_thi"]["min_coverage"] else "thieu"
    elif total >= v["can_chinh"]["min_total"] and all(r["pct"] >= v["can_chinh"]["min_hard_pct"] for r in hard if r["pct"] is not None):
        verdict = "can_chinh"
    else:
        verdict = "chua_dat"
    reasons = []
    for r in hard_fail:
        reasons.append("Bắt buộc %s chưa đạt: %s = %s %s (spec %s), đạt %.0f%%" % (r["crit"]["id"], r["crit"]["name"], fmt(r["value"]), r["crit"]["unit"], fmt_lim(r["crit"]), r["pct"]))
    for r in hard_missing:
        reasons.append("Thiếu dữ liệu cho tiêu chí bắt buộc %s (%s)" % (r["crit"]["id"], r["crit"]["name"]))
    for r in rows:
        if not r["crit"]["hard"] and r["pass"] is False and r["crit"]["weight"] > 0:
            reasons.append("%s chưa đạt: %s %s (spec %s), đạt %.0f%%" % (r["crit"]["id"], fmt(r["value"]), r["crit"]["unit"], fmt_lim(r["crit"]), r["pct"]))
    if not reasons and total is not None:
        reasons.append("Mọi tiêu chí có dữ liệu đều đạt spec")
    return {
        "total_pct": None if total is None else round(total, 1),
        "coverage_pct": round(coverage, 1),
        "verdict": verdict,
        "verdict_label": v[verdict]["label"],
        "n_pass": sum(1 for r in rows if r["pass"]),
        "n_fail": sum(1 for r in rows if r["pass"] is False),
        "n_missing": sum(1 for r in rows if r["pct"] is None),
        "reasons": reasons,
        "rows": [{k: r[k] for k in ("id", "value", "pct", "pass", "gap")} for r in rows],
    }


def fmt(v):
    if isinstance(v, list):
        return "–".join(fmt(x) for x in v)
    return "%.2f" % v if _num(v) else "—"


def fmt_lim(c):
    lim = c["limit"]
    if c["dir"] == "range":
        return "%g–%g" % (lim[0], lim[1])
    return ("≤ %g" if c["dir"] == "max" else "≥ %g") % lim
