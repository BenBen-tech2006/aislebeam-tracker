#!/usr/bin/env python3
"""Sinh dữ liệu cho mục "Butler 8×8" của tab Anten (assets/antenna-butler.js) từ kết quả full-wave thật.

  python tools/butler/make_web_data.py \
      --s16p  <...>/results/Butler_FW_v2c_ordered.s16p \
      --metrics <...>/results/Butler_FW_v2c_metrics.json \
      --geom  <...>/layout_sim/geom_v2c.json

Ghi data/butler/sparams.json (biên độ, pha, sai pha, S11, cách ly theo tần số 3.5–4.1 GHz, bước 0.01 GHz)
và data/butler/layout_v2c.json (đa giác đồng + cổng để web vẽ SVG). Cần numpy.
Thứ tự cổng của file .s16p: B1..B8 rồi A1..A8 (A1..A8 theo thứ tự cột anten). Mọi số là MÔ PHỎNG (HFSS 2018.2).
Cách chấm giống butler_fr4.analyze: sai pha = pha cổng ra trừ dốc lý tưởng, bỏ trung bình vòng; cách ly = S giữa hai cổng beam khác nhau xấu nhất.
"""
import argparse, json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent


def read_s16p(path):
    toks = []
    for line in open(path, errors="ignore"):
        if line.startswith(("!", "#")) or not line.strip():
            continue
        toks += line.split()
    a = np.array(toks, float)
    per = 1 + 2 * 16 * 16
    a = a[: len(a) // per * per].reshape(-1, per)
    return a[:, 0], (a[:, 1::2] + 1j * a[:, 2::2]).reshape(-1, 16, 16)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--s16p", required=True)
    ap.add_argument("--metrics", required=True)
    ap.add_argument("--geom", required=True)
    ap.add_argument("--out", default=str(ROOT / "data" / "butler"))
    ap.add_argument("--step", type=int, default=2, help="lấy mỗi n điểm tần số (mặc định 2: 0.005 → 0.01 GHz)")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    f, S = read_s16p(a.s16p)
    keep = np.arange(0, len(f), a.step)
    met = json.loads(Path(a.metrics).read_text(encoding="utf-8"))
    db = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-9))
    r = lambda x, n: np.round(x, n).tolist()
    beams = []
    for i in range(8):
        T = S[:, 8:, i]                                   # S(A_j, B_i)
        sl = met["beams"][i]["slope_ideal"]
        d = np.rad2deg(np.angle(np.exp(1j * (np.angle(T) - np.deg2rad(sl) * np.arange(8)))))
        c = np.angle(np.exp(1j * np.deg2rad(d)).mean(1), deg=True)
        err = np.rad2deg(np.angle(np.exp(1j * np.deg2rad(d - c[:, None]))))
        iso = np.max(np.stack([db(S[:, j, i]) for j in range(8) if j != i]), axis=0)
        beams.append({
            "port": met["beams"][i]["port"], "slope_ideal": sl,
            "amp_db": r(db(T).T[:, keep], 2), "phase_deg": r(np.rad2deg(np.angle(T)).T[:, keep], 1),
            "phase_err_deg": r(err.T[:, keep], 1), "s11_db": r(db(S[:, i, i])[keep], 2), "iso_db": r(iso[keep], 2),
        })
    sp = {"source": Path(a.s16p).name, "kind": "HFSS 2018.2 full-wave (mô phỏng, chưa đo)", "freq_ghz": r(f[keep], 3),
          "band_ghz": [3.7, 3.9], "f0_ghz": 3.8, "outputs": [f"A{k}" for k in range(1, 9)], "beams": beams}
    (out / "sparams.json").write_text(json.dumps(sp, separators=(",", ":")), encoding="utf-8")

    g = json.loads(Path(a.geom).read_text(encoding="utf-8"))
    sh = g["shells"][0]
    p2 = lambda pts: [[round(x, 2), round(y, 2)] for x, y in pts]
    lay = {"source": Path(a.geom).name, "board_mm": [round(v, 2) for v in g["board"]], "outline": p2(sh["pts"]),
           "holes": [p2(h) for h in sh["holes"]], "ports": [{"name": p["name"], "x": round(p["x"], 2), "y": round(p["y"], 2), "w": round(p["w"], 2)} for p in g["ports"]]}
    (out / "layout_v2c.json").write_text(json.dumps(lay, separators=(",", ":")), encoding="utf-8")
    print("ghi", out / "sparams.json", (out / "sparams.json").stat().st_size, "B;", out / "layout_v2c.json", (out / "layout_v2c.json").stat().st_size, "B")


if __name__ == "__main__":
    main()
