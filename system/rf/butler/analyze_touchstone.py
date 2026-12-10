#!/usr/bin/env python3
"""Chấm nghiệm thu từ Touchstone (AEDT hoặc VNA).
  python analyze_touchstone.py out_aedt/Butler8x8.s16p    -> bảng beam + AF + đồ thị băng
  python analyze_touchstone.py out_aedt/Hybrid_test.s4p    -> |S|, pha tại 3.7/3.8/3.9 GHz
Thứ tự cổng 16p phải là B1..B8 rồi A1..A8; nếu header AEDT có tên cổng ("! Port[n] = X")
script tự sắp lại.
"""
import json, os, re, sys
import numpy as np
import skrf as rf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import butler_fr4 as B


def port_names(path):
    names = {}
    for line in open(path, errors="ignore"):
        m = re.match(r"!\s*Port\[(\d+)\]\s*=\s*(\S+)", line)
        if m:
            names[int(m.group(1)) - 1] = m.group(2)
    return [names[i] for i in sorted(names)] if names else None


def main(path):
    nw = rf.Network(path)
    base = os.path.splitext(path)[0]
    names = port_names(path)
    if nw.nports == 16:
        want = [f"B{i}" for i in range(1, 9)] + [f"A{i}" for i in range(1, 9)]
        if names and set(want) <= set(names):
            idx = [names.index(w) for w in want]
            nw = rf.Network(frequency=nw.frequency, s=nw.s[:, idx][:, :, idx], z0=nw.z0[:, idx])
        r = B.analyze(nw, os.path.basename(path))
        print(json.dumps(B.summary(r), default=float))
        for b in r["beams"]:
            print(b)
        B.af_plot(nw, base + "_af.png"); B.band_plot(nw, base + "_band.png")
        json.dump(r, open(base + "_metrics.json", "w"), indent=1, ensure_ascii=False, default=float)
        ok = B.summary(r)
        print("ĐẠT" if ok["il_max"] <= 3.5 and ok["amp_imb"] <= 1 and ok["phase_err"] <= 8 else "CHƯA ĐẠT",
              "(suy hao ≤ 3.5 dB, lệch biên độ ≤ 1 dB, sai pha ≤ 8°, trong 3.7–3.9 GHz)")
    else:
        print("cổng:", names)
        for fg in (3.7e9, 3.8e9, 3.9e9):
            i = np.argmin(abs(nw.f - fg))
            print(f"{fg/1e9:.2f} GHz |S| dB (cột = cổng vào):\n", np.round(nw.s_db[i], 2))
            print(" pha (°):\n", np.round(nw.s_deg[i], 1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "out", "butler_fr4.s16p"))
