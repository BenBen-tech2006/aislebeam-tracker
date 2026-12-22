#!/usr/bin/env python3
"""Thêm số theo spec-rescue.json vào result.json của mảng 7 beam và chấm lại.

Số mới: gain_min_40_il_dbi = gain nhỏ nhất của đường bao 7 beam trong |θ| ≤ 40°, sau IL Butler v4e + SMA.
  - Tại f0 (chính xác): cắt φ = 0° của curves.beams_scan (trước IL) trừ loss_il_db từng beam.
  - Cả băng 3,6–4,0 GHz (ƯỚC TÍNH): số f0 cộng chênh của đường bao ±58° sau IL theo tần số
    (curves.gain_vs_f_il.min_58), vì result.json chỉ lưu pattern ở f0. Lấy giá trị thấp nhất trong băng.
Chạy:  python tools/hfss/add_rescue_metrics.py [thư_mục_kết_quả]   (mặc định mang-20261221-a9-c1-2x8-7beam)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import ab_antenna as ab  # noqa: E402

REAL = os.path.join(ROOT, "data", "antenna", "real")
DEFAULT_DIR = os.path.join(REAL, "mang-20261221-a9-c1-2x8-7beam")
SPEC = "spec-rescue.json"
SCOPE = 40.0


def envelope_f0(res, scope=SCOPE):
    """Đường bao nhỏ nhất trong |θ| ≤ scope: theo từng góc lấy beam lớn nhất (sau IL từng beam), rồi nhỏ nhất theo góc."""
    il = {b["idx"]: b["loss_il_db"] for b in res["beams"]}
    cuts = res["curves"]["beams_scan"]
    th = cuts[0]["theta_deg"]
    best = None
    for k, t in enumerate(th):
        if abs(t) > scope:
            continue
        g = max(c["gain_db"][k] - il[c["idx"]] for c in cuts)
        best = g if best is None else min(best, g)
    return best


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DIR
    rp = os.path.join(d, "result.json")
    res = json.load(open(rp, encoding="utf-8"))
    env_f0 = envelope_f0(res)
    mf = res["curves"]["gain_vs_f_il"]["min_58"]
    f_list = res["curves"]["gain_vs_f_il"]["f_ghz"]
    i0 = min(range(len(f_list)), key=lambda i: abs(f_list[i] - res["band"]["f0_ghz"]))
    env_band = min(env_f0 + (v - mf[i0]) for v in mf)
    m = res["metrics"]
    basis = json.load(open(os.path.join(REAL, "spec-rescue-basis.json"), encoding="utf-8"))
    bas = basis["chinh_sach_mcu_chon_beam_12seed_A9C1_9.5dBi"]
    p6, p12, p18 = (bas["xuyen_ke_%ddB/A9C1_9.5/final" % x]["tp_p5"] for x in (6, 12, 18))
    loss12 = bas["xuyen_ke_12dB/A9C1_9.5/final"]["mat_song"]
    g2 = basis.get("mang_FR4_g2_muc_M11_thap_nhat_12seed")          # dyn_g2.py: chính pattern g2, đường bao mép băng đúng số đo
    if g2 and "xuyen_ke_12dB/mep_bang_%sdBi/final" % round(env_band, 2) in g2:
        gk = lambda x: g2["xuyen_ke_%ddB/mep_bang_%sdBi/final" % (x, round(env_band, 2))]
        p6, p12, p18, loss12 = gk(6)["tp_p5"], gk(12)["tp_p5"], gk(18)["tp_p5"], gk(12)["mat_song"]
    m["fleet_tp_p5_mbps"] = p12; m["fleet_tp_p5_6db_mbps"] = p6; m["fleet_tp_p5_18db_mbps"] = p18
    m["gain_peak_inner_il_dbi"] = min(b["gain_il_band_dbi"][0] for b in res["beams"] if 1 <= b["idx"] <= 5)   # 5 beam trong, xấu nhất cả băng (min hai pol)
    m["gain_min_40_il_f0_dbi"] = round(env_f0, 2)
    m["gain_min_40_il_dbi"] = round(env_band, 2)
    res["spec"] = SPEC
    res["il"]["rescue_note"] = (
        "Đường bao nhỏ nhất ±40° sau IL Butler + SMA: %.2f dBi tại %.1f GHz (tính từ pattern, chính xác); cả băng 3,6–4,0 GHz ước tính %.1f dBi "
        "(= số f0 trừ chênh đường bao ±58° theo tần số, vì result.json chỉ lưu pattern ở f0). Giữ %s." % (env_f0, res["band"]["f0_ghz"], env_band, SPEC)
    )
    new_cav = ("Theo spec-rescue.json (spec giảm cho bài toán cứu sóng): M11 đo đường bao ±40° SAU IL Butler + SMA = %.1f dBi cả băng (ước tính), %.1f dBi tại f0, spec ≥ 6,5 dBi. "
               "Trong ±58° đường bao còn %.1f dBi (mục tiêu 10 dBi của spec cũ chưa đạt), nhưng mô phỏng cứu sóng cho thấy góc 40–58° và hai beam ±49° không đổi kết quả. M2 (đỉnh 5 beam trong sau IL) = %.1f dBi, spec ≥ 12,6; M3 chỉ còn tham khảo." % (env_band, env_f0, m["gain_min_58_il_dbi"], m["gain_peak_inner_il_dbi"]))
    e2e = ("Kiểm đầu-cuối spec (30 AGV, 12 seed, hao ngoài Butler 2,7 dB, spec-rescue-basis.json): A9 + C1 sát spec ở mép băng đạt mốc cứu sóng với biên ~2–3 dB ở xuyên kệ 6 và 12 dB, gần như không biên ở 18 dB, và trượt 2,1 điểm khi xuyên kệ 18 dB kèm giảm nhiễu 10 dB. "
           "Thông lượng 5%% xấu nhất của CẢ đội xe: mục tiêu 5 Mbps không đạt kể cả mô hình gốc (4,0 Mbps ở 12 dB), nên Ben đổi sang 4 Mbps (21/12). Với chính sách cứu mặc định A9 + C1 chỉ 1,6 Mbps ở 12 dB vì beam nhiễu robot không được cứu; với chính sách MCU 'final' (chờ 5 s, chỉ bật khi lợi ròng > 0, giảm công suất vừa đủ) đạt %.2f / %.2f / %.2f Mbps ở xuyên kệ 6 / 12 / 18 dB (đạt ≥4 ở 6 và 12 dB, trượt 18 dB). Đổi lại thời gian mất sóng trong vùng giảm ít hơn (còn %.0f%% so với 96%% khi không cứu, mốc cũ 49%%)." % (p6, p12, p18, loss12))
    rog = ("Mạch C1 trong kết quả này đã thiết kế lại trên FR4 1,6 mm (Ben chốt 22/12 mảng và Butler chỉ dùng FR4), tổn hao mạch 1,3–1,5 dB (cột 4–5: 3,1 dB) đã nằm trong gain. Kiểm đầu-cuối ở trên dùng spec gain 9,5 dBi sau IL, không chạy lại với số FR4.")
    res["caveats"] = [c for c in res["caveats"] if not c.startswith("Kiểm đầu-cuối spec") and not c.startswith("Mạch C1 trong kết quả này")] + [e2e, rog]
    res["caveats"] = [new_cav if c.startswith("M2, M3, M11 là số TRƯỚC IL") or c.startswith("Theo spec-rescue.json") else c for c in res["caveats"]]
    spec = json.load(open(os.path.join(REAL, SPEC), encoding="utf-8"))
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
    print("f0 %.2f | cả băng (ước tính) %.2f" % (env_f0, env_band))
    print("score:", sc["total_pct"], sc["verdict"], "| cover", sc["coverage_pct"])
    for r in sc["reasons"]:
        print(" -", r)
    for r in sc["rows"]:
        print("  %-4s %-8s %s" % (r.get("id") or r["crit"]["id"], r["pct"], r["value"]))


if __name__ == "__main__":
    main()
