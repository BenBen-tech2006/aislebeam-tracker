#!/usr/bin/env python3
"""Dựng Butler 8x8 microstrip FR4 trong HFSS Circuit (AEDT Nexxim) bằng PyAEDT.

Đọc butler_netlist.json (do butler_fr4.py sinh), tạo project gồm 3 design:
  Hybrid_test     : 1 hybrid branch-line, 4 cổng   -> kiểm từng khối
  Crossover_test  : 1 crossover 3 nhánh, 4 cổng
  Butler8x8       : toàn mạch, cổng B1..B8 (beam) và A1..A8 (cột anten)
Mỗi design có setup LNA quét 3.5–4.1 GHz, xuất Touchstone vào out_aedt/.
Sau đó chạy:  python analyze_touchstone.py out_aedt/Butler8x8.s16p
để có bảng nghiệm thu + AF tổng hợp, so với mô hình Python (out/metrics.json).

Cách chạy (máy có AEDT 2023R2 trở lên):
  pip install ansys-aedt-core scikit-rf matplotlib
  python aedt_build_butler.py --probe            # 1) in tên/ tham số linh kiện microstrip trong thư viện
  python aedt_build_butler.py --version 2025.1   # 2) dựng + mô phỏng + xuất s-param
Tuỳ chọn: --non-graphical, --designs Hybrid_test,Butler8x8, --no-solve, --line-comp "MS_TRL"

Thông số chất nền là biến project ($H_sub, $Er_sub, $TanD_sub, $T_cu) nên đổi một chỗ là đủ
(h = 1.6 mm hiện là GIẢ ĐỊNH, đo tấm FR4 của lab rồi sửa).

LƯU Ý: tên linh kiện/ tham số microstrip khác nhau giữa các bản AEDT. Script tự tìm trong
catalog (mặc định "MS_TRL" ở Nexxim Circuit Elements\\Distributed\\Microstrip) và khớp tham số
theo bảng PARAM_ALIASES; chạy --probe trước để xem tên thật, sửa bảng nếu cần.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# tên tham số có thể gặp -> khoá chuẩn của script
PARAM_ALIASES = {
    "W": ["W", "Width", "w"],
    "P": ["P", "L", "Length", "len"],
    "H": ["H", "h", "Height"],
    "ER": ["ER", "Er", "EPSR", "er"],
    "TAND": ["TAND", "TanD", "tand", "LossTangent"],
    "T": ["T", "t", "Thickness", "TMET"],
    "RGH": ["RGH", "Rough", "rough"],
    "SIGMA": ["SIGMA", "Sigma", "COND", "Cond", "RHO"],
}


def load_netlist():
    p = os.path.join(HERE, "butler_netlist.json")
    if not os.path.exists(p):
        sys.exit("Chưa có butler_netlist.json – chạy python butler_fr4.py trước.")
    return json.load(open(p, encoding="utf-8"))


def import_circuit():
    try:
        from ansys.aedt.core import Circuit  # PyAEDT >= 0.11
    except ImportError:
        from pyaedt import Circuit  # bản cũ
    return Circuit


def find_line_component(circ, name):
    cat = circ.modeler.schematic.components_catalog
    hits = cat.find_components("*:" + name)
    if not hits:
        hits = cat.find_components("*" + name + "*")
    return cat, hits


def probe(args):
    Circuit = import_circuit()
    circ = Circuit(project=os.path.join(HERE, "probe_butler.aedt"), design="probe",
                   version=args.version, non_graphical=args.non_graphical, new_desktop=True)
    cat = circ.modeler.schematic.components_catalog
    for pat in ("*MS_TRL*", "*Microstrip*TRL*", "*MS_TEE*", "*MS_CROS*", "*TRL*", "*Substrate*", "*SUB*"):
        print(f"\n== {pat}")
        for k in cat.find_components(pat)[:40]:
            print("  ", k)
    _, hits = find_line_component(circ, args.line_comp)
    if hits:
        info = cat.components[hits[0]]
        print("\n== Tham số mặc định của", hits[0])
        try:
            print(json.dumps(info.props, indent=1, default=str)[:4000])
        except Exception as e:
            print("  không đọc được props:", e)
        c = info.place("probe1", location=[0, 0])
        print("== parameters sau khi đặt:", dict(c.parameters))
        print("== pins:", [p.name for p in c.pins])
    circ.save_project()
    circ.release_desktop(close_projects=True, close_desktop=True)


def map_params(comp):
    keys = list(comp.parameters.keys())
    out = {}
    for std, al in PARAM_ALIASES.items():
        for a in al:
            if a in keys:
                out[std] = a
                break
    return out, keys


def set_vars(circ, sub):
    circ["H_sub"] = f"{sub['h']*1e3:.4f}mm"
    circ["Er_sub"] = str(sub["ep_r"])
    circ["TanD_sub"] = str(sub["tand"])
    circ["T_cu"] = f"{sub['t']*1e6:.1f}um"
    circ["Rgh_cu"] = f"{sub['rough']*1e6:.2f}um"


def build_design(circ, info, elements, ports, line_name):
    sch = circ.modeler.schematic
    pitch_x, pitch_y, ncol = 3.0, 1.5, 12  # inch trên sơ đồ, chỉ để dễ nhìn
    pmap, warned = None, False
    nodes_placed = {}
    for i, e in enumerate(elements):
        x, y = (i % ncol) * pitch_x, -(i // ncol) * pitch_y
        c = info.place(e["name"], location=[x * 0.0254, y * 0.0254])
        if pmap is None:
            pmap, keys = map_params(c)
            print("  tham số linh kiện:", keys, "-> khớp:", pmap)
            if "W" not in pmap or "P" not in pmap:
                raise RuntimeError(f"Không thấy tham số W/P trên {line_name}: {keys}. Sửa PARAM_ALIASES.")
        c.set_property(pmap["W"], f"{e['W_mm']:.4f}mm")
        c.set_property(pmap["P"], f"{e['L_mm']:.4f}mm")
        for std, var in (("H", "H_sub"), ("ER", "Er_sub"), ("TAND", "TanD_sub"), ("T", "T_cu"), ("RGH", "Rgh_cu")):
            if std in pmap:
                c.set_property(pmap[std], var)
            elif not warned:
                print(f"  ! linh kiện không có tham số {std}: chất nền có thể nằm trong định nghĩa substrate riêng – kiểm tra tay")
        warned = True
        for pin, node in zip(c.pins[:2], (e["a"], e["b"])):
            ang = 180 if pin.location[0] > c.location[0] else 0
            sch.create_page_port(node, location=pin.location, angle=ang)
            nodes_placed.setdefault(node, 0)
            nodes_placed[node] += 1
    # cổng giao tiếp 50 Ω
    for j, p in enumerate(ports):
        x, y = -4.0 * 0.0254, -j * 1.0 * 0.0254
        ip = sch.create_interface_port(p, location=[x, y])
        pin = ip.pins[0]
        sch.create_page_port(p, location=pin.location, angle=0)
    return nodes_placed


def sub_netlist(nl, prefix):
    els = [e for e in nl["elements"] if e["name"].startswith(prefix)]
    return els


def run(args):
    nl = load_netlist()
    Circuit = import_circuit()
    proj = os.path.join(HERE, "Butler8x8_FR4.aedt")
    out = os.path.join(HERE, "out_aedt")
    os.makedirs(out, exist_ok=True)
    designs = args.designs.split(",")
    circ = None
    f0, f1, n = nl["sweep"]
    for d in designs:
        print(f"\n### Design {d}")
        if circ is None:
            circ = Circuit(project=proj, design=d, version=args.version,
                           non_graphical=args.non_graphical, new_desktop=True)
        else:
            circ = Circuit(project=proj, design=d)
        set_vars(circ, nl["substrate"])
        cat, hits = find_line_component(circ, args.line_comp)
        if not hits:
            raise RuntimeError(f"Không tìm thấy linh kiện {args.line_comp}; chạy --probe")
        info = cat.components[hits[0]]
        print("  dùng linh kiện", hits[0])
        if d == "Butler8x8":
            els, ports = nl["elements"], nl["ports"]
        elif d == "Hybrid_test":
            els = [dict(e) for e in sub_netlist(nl, "H30_")]
            ports = ["H30_u", "H30_p", "H30_q", "H30_v"]
        elif d == "Crossover_test":
            els = [dict(e) for e in sub_netlist(nl, "XA_E_")]
            ports = ["Ee1_b", "Eo0_b", "Ee1_c", "Eo0_c"]
        else:
            raise ValueError(d)
        build_design(circ, info, els, ports, hits[0])
        circ.create_setup("LNA", Data=f"LINC {f0/1e9}GHz {f1/1e9}GHz {n}")
        circ.save_project()
        if not args.no_solve:
            circ.analyze("LNA")
            tf = os.path.join(out, f"{d}.s{len(ports)}p")
            circ.export_touchstone(setup="LNA", output_file=tf)
            print("  đã xuất", tf)
    circ.save_project()
    if args.keep_open is False:
        circ.release_desktop(close_projects=False, close_desktop=args.non_graphical)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--version", default=None, help="vd 2025.1; bỏ trống = bản mới nhất đã cài")
    ap.add_argument("--non-graphical", action="store_true")
    ap.add_argument("--designs", default="Hybrid_test,Crossover_test,Butler8x8")
    ap.add_argument("--line-comp", default="MS_TRL")
    ap.add_argument("--no-solve", action="store_true")
    ap.add_argument("--keep-open", action="store_true")
    a = ap.parse_args()
    probe(a) if a.probe else run(a)
