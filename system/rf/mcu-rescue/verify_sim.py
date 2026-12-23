#!/usr/bin/env python3
"""Kiểm tra bảng tra rescue_table.h và chạy test đối chiếu 3 sự kiện mẫu + 10 robot + mất tracker."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RESCUE_JSON = REPO / "data" / "rescue" / "rescue.json"


def verify_header_matches_json() -> None:
    d = json.loads(RESCUE_JSON.read_text(encoding="utf-8"))
    nodes = d["grid"]["node"]
    beams = d["grid"]["beam"]
    txt = (HERE / "rescue_table.h").read_text(encoding="utf-8")
    hex_vals = [int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{2})", txt)]
    # Bỏ hằng RESCUE_CELL_INVALID (0xFFU) và mask 0x0FU trong macro/hàm -> chỉ lấy đúng 2400 byte trong RESCUE_LUT
    arr_m = re.search(r"RESCUE_LUT\[.*?\]\s*=\s*\{(.*?)\};", txt, re.S)
    assert arr_m, "Không tìm thấy RESCUE_LUT trong rescue_table.h"
    lut = [int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{2})", arr_m.group(1))]
    assert len(lut) == 60 * 40 == len(nodes), f"Sai kích thước LUT: {len(lut)}"
    for i, v in enumerate(lut):
        if nodes[i] is None or nodes[i] < 0:
            assert v == 0xFF, f"Ô kệ {i} phải là 0xFF"
        else:
            assert (v >> 4) == nodes[i] and (v & 0x0F) == beams[i], f"Lệch ô {i}"
    print(f"[PASS] rescue_table.h khớp 100% với data/rescue/rescue.json ({len(lut)}/2400 ô)")


def verify_sample_events() -> None:
    d = json.loads(RESCUE_JSON.read_text(encoding="utf-8"))
    nx = d["grid"]["nx"]
    nodes = d["grid"]["node"]
    beams = d["grid"]["beam"]
    if not d.get("events"):   # bản anten chốt 23/12 không còn sự kiện mẫu của bản anten lý tưởng
        print("[INFO] rescue.json không có sự kiện mẫu; bỏ qua bước đối chiếu sự kiện mẫu")
        return
    for idx, ev in enumerate(d["events"]):
        x0, y0 = ev["x"][0], ev["y"][0]
        cell = int(y0) * nx + int(x0)
        assert nodes[cell] >= 0 and beams[cell] >= 0, f"Sự kiện {idx} rơi vào ô kệ!"
        print(f"[PASS] Sample event {idx+1} ({ev['loai']} · {ev['robot']}): ({x0:.1f},{y0:.1f}) -> node {nodes[cell]}, beam {beams[cell]}")


def try_compile_c() -> None:
    cc = shutil.which("gcc") or shutil.which("clang")
    if not cc:
        print("[INFO] Máy hiện không có gcc/clang trong PATH; bỏ qua bước biên dịch native (có thể chạy trên WSL/CI Linux với `make test`).")
        return
    out = HERE / "test_rescue.exe"
    subprocess.run(
        [cc, "-std=c99", "-Wall", "-Wextra", "-Werror", "-O2", "rescue_core.c", "test_rescue.c", "-lm", "-o", str(out)],
        cwd=HERE,
        check=True,
    )
    subprocess.run([str(out)], cwd=HERE, check=True)
    out.unlink(missing_ok=True)


if __name__ == "__main__":
    verify_header_matches_json()
    verify_sample_events()
    try_compile_c()
