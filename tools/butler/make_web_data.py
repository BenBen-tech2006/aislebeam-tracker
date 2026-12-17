#!/usr/bin/env python3
"""Sinh dữ liệu cho mục "Butler 8×8" của tab Anten (assets/antenna-butler.js) từ kết quả full-wave thật.

  python tools/butler/make_web_data.py \
      --s16p  <...>/results/Butler_FW_v2c_ordered.s16p \
      --metrics <...>/results/Butler_FW_v2c_metrics.json \
      --geom  <...>/layout_sim/geom_v2c.json

Với bản v4e (metrics gom "bare" và "withSMA") thêm --set withSMA|bare; layout lấy từ Gerber thay cho geom json:
  python tools/butler/make_web_data.py --s16p butler_v4e_withSMA.s16p --metrics metrics.json --set withSMA \
      --gerber butler_v4e_top.gbr --outline butler_v4e_outline.gbr --drill butler_v4e_PTH.drl --netlist butler_v4e_netlist.json \
      --sparams-name sparams.json --layout-name layout_v4e.json
  (chạy lại với butler_v4e_bare.s16p --set bare --sparams-name sparams_bare.json, không có --gerber, để sinh S-param board trần)

Ghi data/butler/sparams.json (biên độ, pha, sai pha, S11, cách ly theo tần số 3.5–4.1 GHz, bước 0.01 GHz)
và data/butler/layout_v2c.json (đa giác đồng + cổng để web vẽ SVG). Cần numpy.
Thứ tự cổng của file .s16p: B1..B8 rồi A1..A8 (A1..A8 theo thứ tự cột anten). Mọi số là MÔ PHỎNG (HFSS 2018.2).
Cách chấm giống butler_fr4.analyze: sai pha = pha cổng ra trừ dốc lý tưởng, bỏ trung bình vòng; cách ly = S giữa hai cổng beam khác nhau xấu nhất.
"""
import argparse, json, re
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent


def read_s16p(path):
    toks, unit = [], 1e-9                                   # đổi về GHz theo dòng "# Hz S RI …"
    for line in open(path, errors="ignore"):
        if line.startswith("#"):
            u = line.split()[1].lower(); unit = {"hz": 1e-9, "khz": 1e-6, "mhz": 1e-3, "ghz": 1.0}.get(u, unit)
        if line.startswith(("!", "#")) or not line.strip():
            continue
        toks += line.split()
    a = np.array(toks, float)
    per = 1 + 2 * 16 * 16
    a = a[: len(a) // per * per].reshape(-1, per)
    return a[:, 0] * unit, (a[:, 1::2] + 1j * a[:, 2::2]).reshape(-1, 16, 16)


def gerber_regions(path):
    """Đọc các vùng G36…G37 của Gerber (đơn vị mm, FSLAX46) kèm cực tính: [(dark?, [(x, y), …]), …]."""
    out, dark, cur = [], True, None
    for line in open(path, errors="ignore"):
        line = line.strip()
        if line.startswith("%LPD"): dark = True
        elif line.startswith("%LPC"): dark = False
        elif line.startswith("G36"): cur = []
        elif line.startswith("G37"):
            if cur and len(cur) > 2: out.append((dark, cur))
            cur = None
        elif cur is not None:
            m = re.match(r"X(-?\d+)Y(-?\d+)D0[12]", line)
            if m: cur.append((int(m.group(1)) / 1e6, int(m.group(2)) / 1e6))
    return out


def _inside(pt, poly):
    x, y, c = pt[0], pt[1], False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c


def layout_from_gerber(a):
    """Đồng mặt trên → các "shell" (đa giác đồng + lỗ). Vùng clear nằm trong vùng dark gần nhất phía trước nó thành lỗ."""
    shells = []
    for dark, pts in gerber_regions(a.gerber):
        if dark: shells.append({"pts": pts, "holes": []})
        else:
            host = next((s for s in reversed(shells) if _inside(pts[0], s["pts"])), None)
            if host is None: raise SystemExit("vùng clear không nằm trong vùng đồng nào: cần xử lý hình học tổng quát (shapely)")
            host["holes"].append(pts)
    p2 = lambda pts: [[round(x, 2), round(y, 2)] for x, y in pts]
    xs = [v for l in open(a.outline) for v in re.findall(r"X(\d+)Y", l)]
    ys = [v for l in open(a.outline) for v in re.findall(r"Y(\d+)", l)]
    board = [0, 0, round(max(map(int, xs)) / 1e6, 2), round(max(map(int, ys)) / 1e6, 2)]
    drills, tools, d = [], {}, 0.0
    for l in (open(a.drill) if a.drill else []):
        m = re.match(r"T(\d+)C([\d.]+)", l)       # khai báo mũi khoan: T1C1.500
        if m: tools[m.group(1)] = float(m.group(2)); continue
        m = re.match(r"T(\d+)\s*$", l)            # chọn mũi khoan
        if m: d = tools.get(m.group(1), 0.0); continue
        m = re.match(r"X([\d.]+)Y([\d.]+)", l)
        if m: drills.append({"x": float(m.group(1)), "y": float(m.group(2)), "d": d})
    nl = json.loads(Path(a.netlist).read_text(encoding="utf-8")) if a.netlist else {}
    ports = [{"name": p["name"], "x": round(p["x_mm"], 2), "y": round(p["y_mm"], 2), "w": 0} for p in nl.get("ports", [])]
    return {"source": Path(a.gerber).name, "board_mm": board, "shells": [{"pts": p2(s["pts"]), "holes": [p2(h) for h in s["holes"]]} for s in shells],
            "drills": drills, "ports": ports}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--s16p", required=True)
    ap.add_argument("--metrics", required=True)
    ap.add_argument("--geom", help="geom json (v2c). Bỏ qua nếu dùng --gerber")
    ap.add_argument("--set", help='khoá trong metrics.json chứa "beams" (v4e: withSMA hoặc bare)')
    ap.add_argument("--gerber", help="Gerber lớp đồng trên (RS-274X, dùng vùng G36/G37)")
    ap.add_argument("--outline", help="Gerber viền board")
    ap.add_argument("--drill", help="file khoan .drl (Excellon)")
    ap.add_argument("--netlist", help="netlist json có mục ports (x_mm, y_mm)")
    ap.add_argument("--sparams-name", default="sparams.json")
    ap.add_argument("--layout-name", default="layout_v2c.json")
    ap.add_argument("--out", default=str(ROOT / "data" / "butler"))
    ap.add_argument("--step", type=int, default=2, help="lấy mỗi n điểm tần số (mặc định 2: 0.005 → 0.01 GHz)")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    f, S = read_s16p(a.s16p)
    keep = np.arange(0, len(f), a.step)
    met = json.loads(Path(a.metrics).read_text(encoding="utf-8"))
    if a.set:
        met = met[a.set]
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
    (out / a.sparams_name).write_text(json.dumps(sp, separators=(",", ":")), encoding="utf-8")
    print("ghi", out / a.sparams_name, (out / a.sparams_name).stat().st_size, "B")
    if a.gerber:
        lay = layout_from_gerber(a)
        (out / a.layout_name).write_text(json.dumps(lay, separators=(",", ":")), encoding="utf-8")
        print("ghi", out / a.layout_name, (out / a.layout_name).stat().st_size, "B")
        return
    g = json.loads(Path(a.geom).read_text(encoding="utf-8"))
    sh = g["shells"][0]
    p2 = lambda pts: [[round(x, 2), round(y, 2)] for x, y in pts]
    lay = {"source": Path(a.geom).name, "board_mm": [round(v, 2) for v in g["board"]], "outline": p2(sh["pts"]),
           "holes": [p2(h) for h in sh["holes"]], "ports": [{"name": p["name"], "x": round(p["x"], 2), "y": round(p["y"], 2), "w": round(p["w"], 2)} for p in g["ports"]]}
    (out / a.layout_name).write_text(json.dumps(lay, separators=(",", ":")), encoding="utf-8")
    print("ghi", out / a.layout_name, (out / a.layout_name).stat().st_size, "B")


if __name__ == "__main__":
    main()
