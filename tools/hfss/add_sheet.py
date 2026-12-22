#!/usr/bin/env python3
"""Bảng thông số đầy đủ cho kết quả mảng 2×8 32 cổng: XPD, HPBW đứng, gain / active S11 / HPBW theo tần số, kích thước anten.

    python tools/hfss/add_sheet.py --dir data/antenna/real/<id> --array <thư mục S_*.s32p + ff_* + ff2d_*> --geom <thư mục HFSS gốc của anten>
Ghi result.json (metrics.xpd_min_db, metrics.hpbw_el_deg, beams[].xpd_db/hpbw_el_deg, sheet), chấm lại và cập nhật index.json.
Chạy sau import_dualpol_array.py (và add_feed_circuit.py nếu có mạch). Cần numpy.
"""
import argparse
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import ab_antenna as ab  # noqa: E402
import import_dualpol_array as imp  # noqa: E402

REAL = os.path.join(ROOT, "data", "antenna", "real")
DIMS = (("dx", "Khoảng cách cột"), ("dy", "Khoảng cách hàng"), ("sub_w", "Ô phần tử, rộng"), ("sub_l", "Ô phần tử, cao"),
        ("L_patch", "Patch: L"), ("Lx_patch", "Patch: Lx"), ("Ly_patch", "Patch: Ly"), ("c_patch", "Patch: c"), ("a_patch", "Patch: a"),
        ("L_dir", "Director: L"), ("Lx_dir", "Director: Lx"), ("Ly_dir", "Director: Ly"), ("c_dir", "Director: c"), ("a_dir", "Director: a"),
        ("h_air1", "Khe không khí 1"), ("h_air2", "Khe không khí 2"), ("h_sub_bot", "Lớp điện môi dưới"), ("h_sub_mid", "Lớp điện môi giữa"), ("h_sub_top", "Lớp điện môi trên"),
        ("h_bot", "Khoảng dưới (feed)"), ("rim_z", "Vành: cao"), ("t_rim", "Vành: dày"),
        ("w_ms", "Feed: w_ms"), ("w_xfm", "Feed: w_xfm"), ("w_gam1", "Feed: w_gam1"), ("w_gam2", "Feed: w_gam2"), ("l_gam", "Feed: l_gam"), ("g_out", "Feed: g_out"),
        ("w_br", "Feed: w_br"), ("y_dly", "Feed: y_dly"), ("r_f", "Feed: r_f"), ("r_tee", "Feed: r_tee"), ("r_port", "Feed: r_port"), ("r_pin", "Chân: r_pin"), ("r_anti", "Chân: r_anti"), ("r_short", "Chân: r_short"))


def vn(v, d=1):
    return "—" if v is None else ("%.*f" % (d, v)).replace(".", ",").replace("-", "−")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("dir", "array", "geom"):
        ap.add_argument("--" + k, required=True)
    args = ap.parse_args()
    rp = os.path.join(args.dir, "result.json")
    res = json.load(open(rp, encoding="utf-8"))
    betas = [b["beta_deg"] for b in res["beams"]]
    S = {t: imp.read_snp(os.path.join(args.array, "S_%s.s32p" % t), 32) for t, _ in imp.FREQS}
    E = {t: imp.fields(args.array, t) for t, _ in imp.FREQS}
    F = {t: imp.load_field(args.array, t) for t, _ in imp.FREQS}
    F2 = {t: imp.load_2d(args.array, t) for t, _ in imp.FREQS}
    f2 = [(t, f) for t, f in imp.FREQS if F2[t] is not None]

    gain, s11, xpd, el = [], [], [], []
    for b in betas:
        g = [imp.gain_db(F[t][1], b) for t, _ in imp.FREQS]
        gain.append([float(x.max()) for x in g])
        s11.append([max(imp.active_s11(S[t], b, 1), imp.active_s11(S[t], b, -1)) if b == 0 else imp.active_s11(S[t], b, 1) for t, _ in imp.FREQS])
        xpd.append([imp.xpd_db(E[t], b) for t, _ in imp.FREQS])
        el.append([imp.hpbw_el(F2[t], b, imp.peak_deg(F[t][0], imp.gain_db(F[t][1], b))) for t, _ in f2])

    for i, b in enumerate(res["beams"]):
        b["xpd_db"] = round(min(xpd[i]), 2)
        if f2:
            v = el[i][[t for t, _ in f2].index("3p8")]
            b["hpbw_el_deg"] = None if v is None else round(v, 2)
    m = res["metrics"]
    m["xpd_min_db"] = round(min(min(r) for r in xpd), 2)
    inner = [b for b in res["beams"] if abs(b["beta_deg"]) <= 90]
    if f2 and all(b["hpbw_el_deg"] is not None for b in inner):
        m["hpbw_el_deg"] = [min(b["hpbw_el_deg"] for b in inner), max(b["hpbw_el_deg"] for b in inner)]

    names = ["β %+g°" % b if b else "β 0°" for b in betas]
    heads = [""] + ["%s GHz" % vn(f) for _, f in imp.FREQS]
    table = lambda title, data, hint, h=heads, d=1: {"title": title, "head": h, "rows": [[n] + [vn(v, d) for v in r] for n, r in zip(names, data)], "hint": hint}
    sheet = [table("Gain đỉnh từng beam (dBi)", gain, "Realized gain, trung bình hai phân cực, biên độ đều, trước IL Butler."),
             table("Active S11 từng beam (dB), xấu nhất hai phân cực", s11, "Ngưỡng ≤ −10 dB."),
             table("XPD từng beam (dB), phân cực xấu hơn", xpd, "Tại đỉnh búp co-pol ±45°. Ngưỡng > 10 dB.")]
    if f2:
        sheet.append(table("HPBW đứng từng beam (độ)", el, "Cắt theo góc ngẩng tại góc phương vị của búp, công suất tổng, trung bình hai phân cực.", [""] + ["%s GHz" % vn(f) for _, f in f2]))
    var = {}
    for line in open(os.path.join(args.geom, "S_3p8.s32p"), encoding="utf-8", errors="replace"):
        q = re.match(r"!\s+(\w+)\s*=\s*(-?[\d.]+)mm", line)
        if q:
            var[q.group(1)] = float(q.group(2))
    sheet.append({"title": "Kích thước anten A9 (mm)", "head": ["Thông số", "Biến HFSS", "mm"],
                  "rows": [[label, k, ("%g" % var[k]).replace(".", ",").replace("-", "−")] for k, label in DIMS if k in var],
                  "hint": "Lấy từ biến thiết kế trong file HFSS (array_1x8_a9_2x8.aedt). Mảng 2 hàng × 8 cột, phân cực ±45°."})
    res["sheet"] = sheet

    spec = json.load(open(os.path.join(REAL, res["spec"]), encoding="utf-8"))
    sc = ab.score(res, spec)
    res["score"] = {k: v for k, v in sc.items() if k != "rows"}
    with open(rp, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    ip = os.path.join(REAL, "index.json")
    idx = json.load(open(ip, encoding="utf-8"))
    for e in idx["results"]:
        if e["id"] == res["id"]:
            e["total_pct"], e["verdict"], e["member"] = sc["total_pct"], sc["verdict"], res["member"]
    with open(ip, "w", encoding="utf-8") as fh:
        json.dump(idx, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(res["id"], "score:", sc["total_pct"], sc["verdict"], "| cover", sc["coverage_pct"], "| XPD", m["xpd_min_db"], "| HPBW dung", m.get("hpbw_el_deg"))


if __name__ == "__main__":
    main()
