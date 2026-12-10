#!/usr/bin/env python3
"""Kiểm tra design system: token sinh ra còn khớp tokens.json, không có mã màu viết cứng
trong assets/*.css|*.js, màu thành viên trong data/team.json trùng token.
Chạy: python scripts/check_design.py   (in OK hoặc danh sách lỗi, exit 1 khi lỗi)"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errs = []
r = subprocess.run([sys.executable, str(ROOT / "design" / "build_tokens.py"), "--check"], capture_output=True, text=True)
if r.returncode:
    errs.append(r.stdout.strip())

HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\(\s*\d")
for f in sorted((ROOT / "assets").glob("*.*")):
    if f.suffix not in (".css", ".js"):
        continue
    for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        code = re.sub(r"&#\d+;|&#x[0-9a-f]+;", "", line)   # bỏ HTML entity như &#39;
        if HEX.search(code) and "design-ok" not in line:
            errs.append(f"{f.relative_to(ROOT)}:{n}: màu viết cứng, dùng token --ab-* (design/tokens.json)")

tok = json.loads((ROOT / "design" / "tokens.json").read_text(encoding="utf-8"))["color"]["member"]
team = json.loads((ROOT / "data" / "team.json").read_text(encoding="utf-8"))
for m in team.get("members", []):
    want = tok.get(m["id"])
    if want and m.get("color", "").lower() != want.lower():
        errs.append(f"data/team.json: màu của {m['id']} là {m.get('color')}, token member.{m['id']} là {want}")
    if not want:
        errs.append(f"design/tokens.json: thiếu color.member.{m['id']} cho thành viên mới")

print("\n".join(errs) if errs else "design OK")
sys.exit(1 if errs else 0)
