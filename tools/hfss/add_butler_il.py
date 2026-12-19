#!/usr/bin/env python3
"""Ghép số SAU IL (Butler v4e + 16 SMA ghép full-wave với mảng A9) vào result.json của mảng 7 beam B.

Đầu vào: a9_v4e_beams.csv (cạnh result.json) với cột src = ideal | bare | sma (không IL | Butler trần | có SMA),
pol, f (GHz), beam (cổng Butler B1..B8), theta, G, XPD, SLL, HPBW, S11, iso.
Chạy:  python tools/hfss/add_butler_il.py [thư_mục_kết_quả]   (mặc định data/antenna/real/mang-20261218-a9-2x8-7beam)
Sau đó chấm lại theo spec-b7.json, ghi score vào result.json và cập nhật index.json.

Số KHÔNG suy ra được từ CSV (đường bao ±58° cần cả pattern, CSV chỉ có đỉnh từng beam) lấy từ bảng
"Gain nhỏ nhất của đường bao 7 beam trong ±58°" của KET_QUA_A9_V4E.md (ENV_58 bên dưới, nhập tay, pol xấu hơn).
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import ab_antenna as ab  # noqa: E402

REAL = os.path.join(ROOT, "data", "antenna", "real")
DEFAULT_DIR = os.path.join(REAL, "mang-20261218-a9-2x8-7beam")
PORT_BY_BETA = {-135: "B2", -90: "B6", -45: "B4", 0: "B8", 45: "B1", 90: "B5", 135: "B3"}
FREQS = ["3.6", "3.7", "3.8", "3.9", "4.0"]
# KET_QUA_A9_V4E.md, "Gain nhỏ nhất của đường bao 7 beam trong ±58° (dBi)", theo 3,6 / 3,7 / 3,8 / 3,9 / 4,0 GHz
ENV_58 = [
    {"label": "Lý tưởng, không IL", "pol": 1, "values": [10.9, 11.4, 11.8, 11.2, 9.8]},
    {"label": "Lý tưởng, không IL", "pol": 2, "values": [10.9, 11.4, 11.6, 11.2, 9.9]},
    {"label": "Butler trần", "pol": 1, "values": [7.4, 7.9, 8.3, 7.9, 6.4]},
    {"label": "Butler trần", "pol": 2, "values": [7.4, 8.0, 8.3, 7.9, 6.5]},
    {"label": "Butler + SMA", "pol": 1, "values": [7.0, 7.7, 8.2, 7.8, 6.4]},
    {"label": "Butler + SMA", "pol": 2, "values": [7.2, 7.8, 8.2, 7.8, 6.5]},
]


def fl(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def build(d):
    rp = os.path.join(d, "result.json")
    res = json.load(open(rp, encoding="utf-8"))
    rows = list(csv.DictReader(open(os.path.join(d, "a9_v4e_beams.csv"), encoding="utf-8")))

    def sel(src, beam, f=None, pol=None):
        return [r for r in rows if r["src"] == src and r["beam"] == beam and (f is None or r["f"] == f) and (pol is None or r["pol"] == pol)]

    worst_s11, worst_iso, g_min_all = -999.0, -999.0, 999.0
    for i, b in enumerate(res["beams"]):
        port = PORT_BY_BETA[int(round(b["beta_deg"]))]
        sma, ideal = sel("sma", port), sel("ideal", port, "3.8", "1")[0]
        s38 = sel("sma", port, "3.8", "1")[0]
        gs = [fl(r["G"]) for r in sma]
        s11 = max(fl(r["S11"]) for r in sma)
        iso = max(fl(r["iso"]) for r in sma)
        b.update({
            "port": port,
            "peak_il_deg": fl(s38["theta"]),
            "gain_noil_dbi": fl(ideal["G"]),
            "gain_il_dbi": fl(s38["G"]),
            "loss_il_db": round(fl(ideal["G"]) - fl(s38["G"]), 2),
            "gain_il_band_dbi": [min(gs), max(gs)],
            "sll_il_db": fl(s38["SLL"]),
            "s11_port_il_db": s11,
            "iso_port_il_db": iso,
        })
        worst_s11, worst_iso, g_min_all = max(worst_s11, s11), max(worst_iso, iso), min(g_min_all, min(gs))

    # gain đỉnh từng beam theo f sau IL (trung bình 2 pol, cùng quy ước với curves.gain_vs_f trước IL)
    beams_f = []
    for b in res["beams"]:
        beams_f.append([round(sum(fl(r["G"]) for r in sel("sma", b["port"], f)) / 2, 2) for f in FREQS])
    sma_env = [min(e["values"][k] for e in ENV_58 if e["label"] == "Butler + SMA") for k in range(5)]
    res["curves"]["gain_vs_f_il"] = {"f_ghz": [float(f) for f in FREQS], "beams": beams_f, "min_58": sma_env}
    res["il"] = {
        "note": "Butler v4e (full-wave, 16 SMA) ghép với mảng A9; cáp TTD cột n dài thêm n·3,405 mm (vf 0,69), chia 1→2 lý tưởng, B7 tải 50 Ω. Gain tính cho 1 W vào cổng beam, đã gồm IL Butler + SMA; chưa gồm suy hao cáp/chia/đầu nối ngoài Butler. Nguồn: KET_QUA_A9_V4E.md, a9_v4e_beams.csv. FR4 tanδ 0,02: IL chủ yếu là tổn hao điện môi.",
        "envelope_58": {"f_ghz": [float(f) for f in FREQS], "rows": ENV_58},
        "mean_loss_range_db": [min(b["loss_il_db"] for b in res["beams"]), max(b["loss_il_db"] for b in res["beams"])],
    }
    m = res["metrics"]
    m["gain_min_58_il_dbi"] = min(min(e["values"]) for e in ENV_58 if e["label"] == "Butler + SMA")
    m["gain_peak_min_il_dbi"] = g_min_all
    m["s11_port_il_max_db"] = worst_s11
    m["iso_port_il_max_db"] = worst_iso

    res["caveats"] = [
        "Số liệu là MÔ PHỎNG HFSS 2018.2 (mảng 2×8 giải thẳng 32 cổng, 5 tần số 3,6–4,0 GHz), biên độ đều. Số gain, M2, M3 và M11 trong bảng chấm là TRƯỚC IL Butler/SMA; số SAU IL lấy từ ghép full-wave Butler v4e + 16 SMA (mục \"Sau IL\" bên dưới) và chấm riêng ở M13–M15.",
        "SAU IL: đường bao 7 beam trong ±58° chỉ còn 6,4–8,2 dBi tùy tần số (nhỏ nhất 6,4 dBi ở 4,0 GHz), CHƯA ĐẠT mục tiêu 10 dBi; gain đỉnh 7 beam ở 3,8 GHz là 14,7 / 14,3 / 14,2 / 13,8 / 13,7 / 10,7 / 11,1 dBi (hai beam ngoài ±49° tụt xuống 9,2–9,9 dBi ở mép băng). Mất 3,1–3,5 dB so với lý tưởng, chủ yếu do tổn hao điện môi của chính Butler trên FR4; SMA chỉ thêm 0,0–0,4 dB. Ben đã chốt giữ Butler v4e trên FR4, nên đây là số thật của phương án đang chọn. Muốn kéo lên cần giảm IL Butler (đế ít suy hao hơn hoặc đường ngắn hơn), không phải chỉnh cáp.",
        "Hai bộ số trước IL lệch nhau 0,3 dB ở đường bao 4,0 GHz: bộ A9 gốc (trung bình 2 pol, M11) cho 10,1 dBi, còn bảng ghép Butler (cùng quy trình với bản sau IL, pol xấu hơn) cho 9,8 dBi. Chưa kiểm nguyên nhân; khi so trước/sau IL, dùng bảng ghép Butler trong mục \"Sau IL\" cho cùng cơ sở.",
        "Cách ly 2 phân cực của beam ±49° (β ±135°) là −6,8 / −7,8 / −9,1 dB ở 3,6 / 3,7 / 3,8 GHz, chưa đạt ≤ −10 dB (đạt ở 3,9–4,0 GHz); các beam khác ≤ −14,9 dB. Chờ Ben xác nhận −10 dB có phải spec hay không. Đây là cách ly giữa hai phân cực, khác với cách ly giữa các cổng beam (−13,9 dB xấu nhất).",
        "Chưa có π-pad taper nên sidelobe 5 beam trong là −11,0 dB (spec −13 dB). Far field chỉ có cắt φ = 0° nên chưa có HPBW đứng; chưa có mô hình 3D của mảng A9. Chưa gồm suy hao cáp, bộ chia và đầu nối ngoài Butler, chưa chạy dung sai εr/h của FR4.",
    ]
    res["files"] = [
        {"path": "data/antenna/real/mang-20261218-a9-2x8-7beam/01-pattern-7beam.png", "kind": "image", "caption": res["files"][0]["caption"]},
        {"path": "data/antenna/real/mang-20261218-a9-2x8-7beam/02-pattern-sau-il.png", "kind": "image", "caption": "Pattern 7 beam ở 3,8 GHz, pol 1: lý tưởng (không IL) so với Butler v4e + SMA. Đường đỏ nét đứt là 10 dBi, vùng nền vàng là ±58° (sim)."},
        {"path": "data/antenna/real/mang-20261218-a9-2x8-7beam/a9_v4e_beams.csv", "kind": "data", "caption": "a9_v4e_beams.csv: gain, SLL, XPD, S11, cách ly từng beam × tần số × pol (không IL / Butler trần / có SMA)"},
    ]
    res["notes"] = res["notes"].split(" Nhãn góc đo thật")[0].rstrip() + " Nhãn góc đo thật của cổng Butler: B8 0°, B1 +15°, B4 −15°, B5 +30°, B6 −31°, B3 +49°, B2 −48° (B2 và B6 trong nhãn cũ bị đổi chỗ); B7 nối tải 50 Ω."
    return rp, res


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DIR
    rp, res = build(d)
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
            e["total_pct"], e["verdict"] = sc["total_pct"], sc["verdict"]
    with open(ip, "w", encoding="utf-8") as fh:
        json.dump(idx, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("score:", sc["total_pct"], sc["verdict"], "| cover", sc["coverage_pct"])
    for r in sc["reasons"]:
        print(" -", r)


if __name__ == "__main__":
    main()
