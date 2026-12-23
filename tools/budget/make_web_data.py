#!/usr/bin/env python3
"""Sinh data/budget/budget.json cho tab Ngân sách từ file dự toán .xlsx (tab 'Chi tiết' và 'Giả định & việc cần làm').
Cần giá trị đã tính sẵn trong .xlsx (mở và lưu bằng Excel/LibreOffice, hoặc recalc).
Chạy: python tools/budget/make_web_data.py [data/budget/du-toan-ngan-sach.xlsx]
Không sửa tay budget.json: sửa xlsx rồi chạy lại."""
import json, sys
from pathlib import Path
import openpyxl

ROOT = Path(__file__).resolve().parent.parent.parent
src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data/budget/du-toan-ngan-sach.xlsx"
wb = openpyxl.load_workbook(src, data_only=True)
dt, gd = wb["Chi tiết"], wb["Giả định & việc cần làm"]

params = {"rate": gd["B4"].value, "tax": gd["B5"].value, "reserve": gd["B6"].value, "budget": gd["B7"].value}
assert all(isinstance(v, (int, float)) for v in params.values()), "tham số Giả định thiếu"

groups, cur = [], None
for r in range(5, dt.max_row + 1):
    a, b = dt.cell(r, 1).value, dt.cell(r, 2).value
    if isinstance(a, str) and b is None and a.strip()[:1].isdigit():
        cur = {"title": a.split(". ", 1)[1] if ". " in a else a, "items": []}; groups.append(cur)
    elif isinstance(a, (int, float)) and cur is not None:
        v = lambda c: dt.cell(r, c).value
        cur["items"].append({"stt": int(a), "name": v(2), "spec": v(3) or "", "unit": v(4), "cur": v(5), "price": v(6),
                             "qty": v(8), "conf": v(10), "note": v(11) or "", "tax": int(v(12) or 0)})

# phần giả định và việc cần làm
assume, todo, mode = [], [], None
for r in range(9, gd.max_row + 1):
    a = gd.cell(r, 1).value
    if a == "GIẢ ĐỊNH": mode = "a"; continue
    if a == "VIỆC CẦN LÀM TRƯỚC KHI ĐẶT": mode = "t"; continue
    if mode == "a" and isinstance(a, str) and a.startswith("•"): assume.append(a.lstrip("• ").strip())
    elif mode == "t" and a and a != "Mục":
        todo.append({"item": a, "do": gd.cell(r, 2).value, "who": gd.cell(r, 3).value, "impact": gd.cell(r, 4).value})

out = {"schema": "aislebeam-budget/1", "package": "B", "updated": "2026-12-22", "currency": "VND", "params": params,
       "groups": groups, "assumptions": assume, "todo": todo,
       "source": "data/budget/du-toan-ngan-sach.xlsx; giá PCB: JLCPCB Instant Quote 21/12/2026; vận chuyển rẻ nhất là ước tính"}
(ROOT / "data/budget/budget.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
n = sum(len(g["items"]) for g in groups)
print(f"OK: {len(groups)} nhóm, {n} hạng mục -> data/budget/budget.json")
