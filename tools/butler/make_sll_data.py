#!/usr/bin/env python3
"""Rút gọn sll_v4e.json (SLL 8 beam, Butler v4e × far-field HFSS nhúng của mảng 2×8 A4) cho tab Butler.

  python tools/butler/make_sll_data.py --src <...>/sll_v4e.json

Ghi data/butler/sll_v4e.json: theo nguồn (withSMA, bare, ideal) × taper (deu, taperB) × beam, mỗi giá trị theo tần số 3.6–3.9 GHz.
SLL là giá trị xấu nhất của 2 phân cực, gain là nhỏ nhất của 2 phân cực. Mọi số là MÔ PHỎNG. 4.0 GHz chưa có far-field.
"""
import argparse, json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True)
ap.add_argument("--out", default=str(ROOT / "data" / "butler" / "sll_v4e.json"))
a = ap.parse_args()
rows = json.loads(Path(a.src).read_text(encoding="utf-8"))
freqs = sorted({r["f"] for r in rows})
acc = defaultdict(list)
for r in rows:
    acc[(r["src"], r["taper"], r["beam"], r["f"])].append(r)
out = {"source": "sll_v4e.json", "freq_ghz": freqs, "pol": "xấu nhất của 2 phân cực", "data": {}}
for (src, tp, beam, f), rs in acc.items():
    d = out["data"].setdefault(src, {}).setdefault(tp, {}).setdefault(beam, {"sll": [None] * len(freqs), "gain": [None] * len(freqs), "theta": [None] * len(freqs)})
    i = freqs.index(f)
    d["sll"][i] = round(max(r["SLL"] for r in rs), 1)
    d["gain"][i] = round(min(r["G"] for r in rs), 1)
    d["theta"][i] = round(sum(r["theta"] for r in rs) / len(rs), 1)
Path(a.out).write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("ghi", a.out, Path(a.out).stat().st_size, "B")
