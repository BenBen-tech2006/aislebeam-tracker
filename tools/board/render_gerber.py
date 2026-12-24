#!/usr/bin/env python3
"""Dựng ảnh xem trước top/bottom của board MCU + SP8T từ Gerber (data/board/mcu-sp8t/Fabrication_Outputs.zip).

Cách chạy (cần gerbonara và Playwright/Chromium để đổi SVG sang PNG):
    python3 -m venv /tmp/gvenv && /tmp/gvenv/bin/pip install gerbonara
    /tmp/gvenv/bin/python tools/board/render_gerber.py   # ghi top.svg, bottom.svg vào data/board/mcu-sp8t/ (xoá sau khi đổi PNG, không commit SVG)
    node tools/board/svg2png.js                          # đổi sang top.png, bottom.png (1800 px)
Ảnh chỉ là bản dựng lại từ file Gerber để xem nhanh, KHÔNG thay cho bộ xem Gerber của nhà sản xuất.
"""
import io, sys, tempfile, zipfile
from pathlib import Path
from gerbonara import LayerStack

OUT = Path(__file__).resolve().parents[2] / "data/board/mcu-sp8t"

def main():
    outer = zipfile.ZipFile(OUT / "Fabrication_Outputs.zip")
    inner_name = next(n for n in outer.namelist() if n.endswith("Gerber_NCDrill.zip"))
    with tempfile.TemporaryDirectory() as td:
        zipfile.ZipFile(io.BytesIO(outer.read(inner_name))).extractall(td)
        stack = LayerStack.open(td)
        for side in ("top", "bottom"):
            svg = stack.to_pretty_svg(side=side, margin=1)
            (OUT / f"{side}.svg").write_text(str(svg))
            print("ghi", OUT / f"{side}.svg")

if __name__ == "__main__":
    sys.exit(main())
