#!/usr/bin/env python3
"""Sinh design/tokens.css và design/aislebeam.mplstyle từ design/tokens.json.

Chạy:  python3 design/build_tokens.py          (ghi file)
       python3 design/build_tokens.py --check  (CI: báo lỗi nếu file sinh ra đã cũ)
"""
import json, sys, pathlib

HERE = pathlib.Path(__file__).resolve().parent
T = json.loads((HERE / "tokens.json").read_text(encoding="utf-8"))


def css_vars():
    out = []
    def walk(prefix, node):
        for k, v in node.items():
            if k.startswith("$") or k in ("version", "themes"):
                continue
            name = f"{prefix}-{k}" if prefix else k
            if isinstance(v, dict):
                walk(name, v)
            elif isinstance(v, list):
                for i, x in enumerate(v):
                    out.append((f"{name}-{i + 1}" if "beam" not in name else f"{name}-{i}", x))
            else:
                out.append((name, v))
    walk("", T)
    return out


def build_css():
    lines = [
        "/* AisleBeam5G design tokens v%s. FILE SINH TỰ ĐỘNG từ design/tokens.json, đừng sửa tay." % T["version"],
        "   Sửa tokens.json rồi chạy: python3 design/build_tokens.py */",
        ":root{",
    ]
    for name, val in css_vars():
        name = name.replace("color-", "", 1) if name.startswith("color-") else name
        lines.append(f"  --ab-{name}:{val};")
    lines.append("}")
    # Theme tùy chọn: chỉ đè màu, kích hoạt bằng <html data-theme="tên">
    for theme, node in T.get("themes", {}).items():
        if theme.startswith("$"):
            continue
        lines.append(f':root[data-theme="{theme}"]{{')
        for group, vals in node.items():
            for k, v in vals.items():
                lines.append(f"  --ab-{group}-{k}:{v};")
        lines.append("}")
    return "\n".join(lines) + "\n"


def build_mpl():
    c, f = T["color"], T["font"]
    cyc = ", ".join("'" + h.lstrip("#") + "'" for h in c["viz"]["categorical"])
    n = {k: v.lstrip("#") for k, v in c["neutral"].items()}
    vz = {k: v.lstrip("#") for k, v in c["viz"].items() if isinstance(v, str)}
    return f"""# AisleBeam5G matplotlib style v{T['version']}. FILE SINH TỰ ĐỘNG từ design/tokens.json.
# Dùng: import ab_style; ab_style.apply()  (đăng ký thêm colormap ab_seq, ab_div)
# Mã màu viết không có dấu # vì # là comment trong mplstyle.
font.family         : DejaVu Sans
font.size           : 8.5
axes.titlesize      : 9.5
axes.titleweight    : bold
axes.titlelocation  : left
axes.labelsize      : 8.5
axes.labelcolor     : {n['ink-2']}
axes.edgecolor      : {n['line-strong']}
axes.linewidth      : 0.8
axes.spines.top     : False
axes.spines.right   : False
axes.grid           : True
axes.axisbelow      : True
axes.prop_cycle     : cycler('color', [{cyc}])
grid.color          : {vz['grid']}
grid.linewidth      : 0.6
xtick.color         : {vz['axis']}
ytick.color         : {vz['axis']}
xtick.labelsize     : 7.5
ytick.labelsize     : 7.5
text.color          : {n['ink']}
lines.linewidth     : 1.6
lines.markersize    : 5
legend.fontsize     : 7.5
legend.frameon      : False
figure.facecolor    : white
figure.dpi          : 110
savefig.dpi         : 220
savefig.bbox        : tight
"""


def main():
    targets = {HERE / "tokens.css": build_css(), HERE / "aislebeam.mplstyle": build_mpl()}
    stale = [p.name for p, s in targets.items() if not p.exists() or p.read_text(encoding="utf-8") != s]
    if "--check" in sys.argv:
        if stale:
            print("design tokens cũ, chạy: python3 design/build_tokens.py ->", ", ".join(stale))
            sys.exit(1)
        print("design tokens OK")
        return
    for p, s in targets.items():
        p.write_text(s, encoding="utf-8")
    print("đã ghi:", ", ".join(p.name for p in targets))


if __name__ == "__main__":
    main()
