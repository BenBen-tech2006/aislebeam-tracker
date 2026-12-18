#!/usr/bin/env python3
"""Đổi đầu ra mô phỏng cứu sóng (rev-wic/sim/rescue/) sang data/rescue/rescue.json cho web (assets/rescue.js).
Chạy:  python tools/rescue/build_web_data.py --grid rescue_grid.json [--summary rescue_summary.json] [--out data/rescue/rescue.json]
Không tự bịa số: thứ gì không có trong file nguồn thì bỏ trống và web hiện "chờ số liệu"."""
import argparse, json, math
from pathlib import Path

# HPBW theo beam: bảng pattern taper B của T-014 (rev-wic/sim/T-014-ket-qua-raw.txt), 2×8 cột, cắt ngang
HPBW_BY_ABS = {7.6: 13.9, 23.2: 14.8, 41.1: 17.1, 67.1: 22.1}

def flat(rows, nd=1):
    out = []
    for r in rows:
        out += [None if v is None else round(float(v), nd) for v in r]
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grid", required=True); ap.add_argument("--summary")
    ap.add_argument("--out", default="data/rescue/rescue.json")
    a = ap.parse_args()
    g = json.load(open(a.grid, encoding="utf-8"))
    gi = g["grid"]; th = g["thresholds"]
    before = flat(g["sinr_truoc"]); after = flat(g["sinr_sau"])
    node = [(-1 if b is None else n) for row_b, row_n in zip(g["sinr_truoc"], g["best_node"]) for b, n in zip(row_b, row_n)]
    beam = [(-1 if b is None else n) for row_b, row_n in zip(g["sinr_truoc"], g["best_beam"]) for b, n in zip(row_b, row_n)]
    beams = [{"idx": i, "angle_deg": ang, "hpbw_deg": HPBW_BY_ABS.get(round(abs(ang), 1)), "port": i + 1} for i, ang in enumerate(g["beam_deg"])]
    out = {
        "status": g.get("status", ""), "source": "rev-wic/sim/rescue (" + Path(a.grid).name + ")",
        "note": g.get("note", ""), "threshold_db": th["mat_song_db"], "thresholds": th,
        "geometry": {"W": gi["W"], "D": gi["D"], "racks": [[r["x0"], r["y0"], r["x1"], r["y1"]] for r in g["racks"]],
                     "racks_y": [min(r["y0"] for r in g["racks"]), max(r["y1"] for r in g["racks"])],
                     "nodes": [{"id": n["id"], "name": n["id"], "x": n["x"], "y": n["y"], "z": n["z"]} for n in g["nodes"]],
                     "cells": [{"id": c["id"], "x": c["x"], "y": c["y"]} for c in g["cells_nen"]], "beams": beams},
        "grid": {"nx": gi["nx"], "ny": gi["ny"], "step": gi["dx"], "x0": 0.0, "y0": 0.0, "before": before, "after": after, "node": node, "beam": beam},
        "sensitivity": {k: {"before": flat(v["sinr_truoc"]), "after": flat(v["sinr_sau"])} for k, v in g.get("sensitivity", {}).items()},
    }
    if a.summary:
        s = json.load(open(a.summary, encoding="utf-8"))
        for k in ("assumptions", "timing", "zones", "queue", "policy", "stats"):
            if k in s: out[k] = s[k]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    n_lost = sum(1 for b in before if b is not None and b < th["mat_song_db"]); n_all = sum(1 for b in before if b is not None)
    print(f"ô lối đi {n_all}, ô mất sóng (<{th['mat_song_db']} dB) {n_lost} ({100*n_lost/n_all:.1f}%) -> {a.out}")

if __name__ == "__main__":
    main()
