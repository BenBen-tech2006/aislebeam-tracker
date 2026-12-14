#!/usr/bin/env python3
"""Layout Butler 8x8 microstrip FR4 (PCB 1 lớp, mặt dưới là ground).

Sinh hình học từ cùng bộ kích thước với butler_fr4.py, rồi suy ngược netlist từ chính hình học
(chiều dài đường tâm của từng đoạn) để mô phỏng lại bằng scikit-rf. Ra thư mục layout/:
  butler_layout.dxf        đồng mặt trên + viền board + nhãn cổng (đơn vị mm)
  butler_layout_top.gbr    Gerber RS-274X, đồng mặt trên (mm)
  butler_layout_bottom.gbr Gerber đồng mặt dưới (ground phủ kín)
  butler_layout_outline.gbr
  butler_layout.svg / .png bản xem nhanh
  butler_layout_netlist.json  netlist rút từ hình học (L theo AEDT, đã nhân kL)
  layout_metrics.json      kích thước board, mô phỏng lại, đường đi dài nhất

Bố cục: lưới 8 hàng (rank), bước hàng P = λg/4 của đường 50 Ω (đã nhân kL). Mọi hybrid, crossover,
cổng nằm trên lưới nên các đường nối đều thẳng; chiều dài bù pha nằm trong đoạn uốn (serpentine)
trong vùng của mỗi cột crossover.

KHÔNG có mô hình ký sinh của góc uốn (bend), chữ T, ghép giữa các đường: phải hiệu chỉnh bằng full-wave.
"""
import json, os, sys, math
import numpy as np
from shapely.geometry import LineString, Polygon, box, MultiPolygon
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import butler_fr4 as B

KL = B.AEDT_LEN_SCALE
OUT = os.path.join(HERE, "layout")

w50, w35, w25 = (x * 1e3 for x in (B.W50, B.W35, B.W25))


def L(W, deg):
    """chiều dài vật lý (mm) của đoạn deg độ điện tại 3.8 GHz theo AEDT (đã nhân kL)"""
    return B.length_for(W, deg) * KL * 1e3


P = L(B.W50, 90)       # bước hàng = nhánh 50 Ω của hybrid
H35 = L(B.W35, 90)     # nhánh 35.36 Ω
PC = L(B.W25, 90)      # nhánh giữa của crossover (25 Ω)
IO_LEAD = float(os.environ.get("BUTLER_IO_LEAD", L(B.W50, 90)))   # đoạn dẫn tới đầu nối (mm); bản v1: 90° = 10.98
A45 = float(os.environ.get("BUTLER_A_LEAD", L(B.W50, 45)))        # đoạn dẫn quanh crossover khe A (mm); bản v1: 45° = 5.49
G = float(os.environ.get("BUTLER_GAP", L(B.W50, 45)))             # khe giữa các cột crossover (mm), tối thiểu ~4.7 (đều cho mọi đường)
WLEG = 4.6             # khoảng cách tâm hai chân của một nửa sóng uốn (>= W50 + 1.6 mm)
AMAX = 2.8             # biên độ uốn tối đa (đường kề nhau cách mép >= 2.3 mm)
EDGE = 8.0             # lề board theo y
rank_y = lambda r: (3.5 - r) * P

DL = {}  # dl[(X,m)] độ, như butler_fr4 (khe B)
for m in range(4):
    DL[("E", m)] = 67.5 - 22.5 * m
    DL[("O", m)] = 22.5 * m


class Layout:
    def __init__(self):
        self.el = []        # netlist: name, a, b, W(mm), pts
        self.nodes = {}     # node -> (x,y)
        self.cnt = 0

    def node(self, x, y, name=None):
        name = name or f"n{self.cnt}"
        self.cnt += 1
        self.nodes[name] = (x, y)
        return name

    def strip(self, name, a, b, w, pts, note=""):
        self.el.append(dict(name=name, a=a, b=b, w=w, pts=[tuple(map(float, p)) for p in pts], note=note))

    def length(self, e):
        p = np.array(e["pts"])
        return float(np.sum(np.hypot(*np.diff(p, axis=0).T)))


def serp_pts(x0, x1, y, Lreq, sgn=1):
    """polyline từ (x0,y) tới (x1,y) dài Lreq (mm), uốn serpentine nếu dài hơn khoảng thẳng."""
    Lx = x1 - x0
    extra = Lreq - Lx
    if extra < -0.02:
        raise ValueError(f"đoạn cần {Lreq:.2f} mm nhưng khoảng thẳng đã {Lx:.2f} mm (thiếu {-extra:.2f})")
    if extra < 0.02:
        return [(x0, y), (x1, y)]
    n = max(1, math.ceil(extra / (2 * AMAX) - 1e-9))
    a = extra / (2 * n)
    if n * WLEG > Lx - 2.0:
        raise ValueError(f"không đủ chỗ uốn: cần {n} nửa sóng ({n*WLEG:.1f} mm) trong {Lx:.1f} mm")
    xs = x0 + (Lx - n * WLEG) / 2
    pts = [(x0, y), (xs, y)]
    for i in range(n):
        yy = y + sgn * a * (1 if i % 2 == 0 else -1)
        pts += [(xs + i * WLEG, yy), (xs + (i + 1) * WLEG, yy)]
    pts += [(xs + n * WLEG, y), (x1, y)]
    return pts


def build():
    lay = Layout()
    cur = [None] * 8   # node hiện tại ở đầu phải của mỗi hàng
    curx = [0.0] * 8
    ident = [None] * 8
    path_log = {}

    def line(r, x1, Lreq, name, w=w50, sgn=None):
        """nối cur[r] (tại curx[r]) tới nút mới tại x1 với chiều dài điện Lreq (mm)"""
        y = rank_y(r)
        if sgn is None:
            sgn = 1 if r % 2 == 0 else -1
        pts = serp_pts(curx[r], x1, y, Lreq, sgn)
        nb = lay.node(x1, y)
        lay.strip(name, cur[r], nb, w, pts)
        cur[r], curx[r] = nb, x1
        return nb

    def hybrid(name, x, rt, last=False):
        """hybrid tại hai hàng rt (trên) và rt+1; p1,p4 ở x, p2,p3 ở x+H35"""
        yt, yb = rank_y(rt), rank_y(rt + 1)
        p1 = line(rt, x, x - curx[rt], f"{name}_inT")
        p4 = line(rt + 1, x, x - curx[rt + 1], f"{name}_inB")
        p2 = lay.node(x + H35, yt)
        p3 = lay.node(x + H35, yb)
        lay.strip(f"{name}_s12", p1, p2, w35, [(x, yt), (x + H35, yt)], "35.36 Ω")
        lay.strip(f"{name}_s43", p4, p3, w35, [(x, yb), (x + H35, yb)], "35.36 Ω")
        lay.strip(f"{name}_b14", p1, p4, w50, [(x, yt), (x, yb)], "50 Ω")
        lay.strip(f"{name}_b23", p2, p3, w50, [(x + H35, yt), (x + H35, yb)], "50 Ω")
        cur[rt], curx[rt] = p2, x + H35
        cur[rt + 1], curx[rt + 1] = p3, x + H35

    def crossover(name, x, rt):
        """3 nhánh: T1=a_in (trên-trái), B1=b_in (dưới-trái), T3=b_out (trên-phải), B3=a_out (dưới-phải);
        a_in -> a_out truyền chéo, tức hai đường hoán đổi hàng."""
        yt, yb = rank_y(rt), rank_y(rt + 1)
        d = (P - PC) / 2
        T1 = line(rt, x, x - curx[rt], f"{name}_inT")
        B1 = line(rt + 1, x, x - curx[rt + 1], f"{name}_inB")
        T2 = lay.node(x + H35, yt - d)
        B2 = lay.node(x + H35, yb + d)
        T3 = lay.node(x + 2 * H35, yt)
        B3 = lay.node(x + 2 * H35, yb)
        lay.strip(f"{name}_s1", T1, T2, w35, [(x, yt), (x + H35, yt - d)], "35.36 Ω")
        lay.strip(f"{name}_s2", T2, T3, w35, [(x + H35, yt - d), (x + 2 * H35, yt)], "35.36 Ω")
        lay.strip(f"{name}_s3", B1, B2, w35, [(x, yb), (x + H35, yb + d)], "35.36 Ω")
        lay.strip(f"{name}_s4", B2, B3, w35, [(x + H35, yb + d), (x + 2 * H35, yb)], "35.36 Ω")
        lay.strip(f"{name}_b1", T1, B1, w50, [(x, yt), (x, yb)], "50 Ω")
        lay.strip(f"{name}_b2", T2, B2, w25, [(x + H35, yt - d), (x + H35, yb + d)], "25 Ω")
        lay.strip(f"{name}_b3", T3, B3, w50, [(x + 2 * H35, yt), (x + 2 * H35, yb)], "50 Ω")
        cur[rt], curx[rt] = T3, x + 2 * H35       # đường từ hàng dưới ra hàng trên
        cur[rt + 1], curx[rt + 1] = B3, x + 2 * H35
        ident[rt], ident[rt + 1] = ident[rt + 1], ident[rt]

    # --- cổng beam B1..B8 (x = 0, mép board) ---
    for r in range(8):
        cur[r] = lay.node(0.0, rank_y(r), f"B{r+1}")
    x = IO_LEAD                             # lead-in
    # --- tầng 1: 4 hybrid ---
    for j in range(4):
        hybrid(f"H1_{j}", x, 2 * j)
    names = ["e0", "e1", "o0", "o1"]
    for g in range(2):
        for i in range(4):
            ident[4 * g + i] = ("EO"[g], names[i])
    # --- khe A: crossover ở (1,2),(5,6); đường không qua crossover dài 405° ---
    xA0 = curx[0]
    xA1 = xA0 + 2 * A45 + 2 * H35
    swapA = {1, 5}
    xx = [curx[r] for r in range(8)]
    for rt in sorted(swapA):
        crossover(f"XA_{rt}", xA0 + A45, rt)
        # lead ra
    for r in range(8):
        if r in (1, 2, 5, 6):
            line(r, xA1, A45, f"A2_{r}")                      # lead 45° sau crossover
        else:
            line(r, xA1, 2 * A45 + L(B.W50, 315), f"Acomp_{r}")  # lead + 315° + lead
    # nhãn đường sau khe A: [e0,o0,e1,o1] mỗi nhóm
    # sau hoán đổi, hàng 4g..4g+3 = e0,o0,e1,o1
    # --- tầng 2: 4 hybrid ---
    x = xA1
    for j in range(4):
        hybrid(f"H2_{j}", x, 2 * j)
    # đường ra tầng 2: nhóm E: m0,m2,m1,m3; nhóm O như vậy
    ms = [0, 2, 1, 3]
    for g in range(2):
        for i in range(4):
            ident[4 * g + i] = ("EO"[g], ms[i])
    # --- 3 cột swap, mỗi cột cách nhau khe G ---
    # mạng sắp xếp: hàng nguồn -> đích
    dest = {}
    for g in range(2):
        for i in range(4):
            X, m = ("EO"[g], ms[i])
            pos = [0, 2, 1, 3].index(m)       # thứ tự H3: m0, m2, m1, m3
            dest[(X, m)] = 2 * pos + (0 if X == "E" else 1)
    cols = []
    arr = [dest[ident[r]] for r in range(8)]
    while arr != sorted(arr):
        sw, r = [], 0
        while r < 7:
            if arr[r] > arr[r + 1]:
                arr[r], arr[r + 1] = arr[r + 1], arr[r]
                sw.append(r)
                r += 2
            else:
                r += 1
        cols.append(sw)
    assert sum(len(c) for c in cols) == 6 and len(cols) == 3, cols
    dl_left = {k: v for k, v in DL.items()}
    ncross = {k: 0 for k in DL}
    x = curx[0]
    for ci, sw in enumerate(cols):
        for r in range(8):                                   # khe G trước cột
            line(r, x + G, G, f"G{ci}_{r}")
        x += G
        x1 = x + 2 * H35
        swapped = set()
        for rt in sw:
            swapped |= {rt, rt + 1}
        for rt in sw:
            ncross[ident[rt]] += 1
            ncross[ident[rt + 1]] += 1
        # đường thẳng: 270° + dl (nếu là cột tự do đầu tiên của đường đó)
        for r in range(8):
            if r in swapped:
                continue
            idt = ident[r]
            extra_deg = dl_left.pop(idt, 0.0)
            line(r, x1, L(B.W50, 270 + extra_deg), f"C{ci}_{r}")
        for rt in sw:
            crossover(f"XB{ci}_{rt}", x, rt)
        x = x1
    assert all(v == 0 or v is None for v in dl_left.values()), f"dl chưa đặt: {dl_left}"
    for r in range(8):
        line(r, x + G, G, f"G3_{r}")
    x += G
    # --- tầng 3 ---
    for j in range(4):
        hybrid(f"H3_{j}", x, 2 * j)
    x += H35
    # --- cổng ra: A{m+1} (hàng trên), A{m+5} (hàng dưới) ---
    mm = [0, 2, 1, 3]
    xend = x + IO_LEAD
    for j in range(4):
        m = mm[j]
        for k, r in enumerate((2 * j, 2 * j + 1)):
            nm = f"A{m + 1 + 4 * k}"
            nb = lay.node(xend, rank_y(r), nm)
            y = rank_y(r)
            lay.strip(f"Lout_{nm}", cur[r], nb, w50, [(curx[r], y), (xend, y)])
    return lay, xend, ncross


def to_netlist(lay):
    elems = []
    for e in lay.el:
        Lm = lay.length(e)
        elems.append(dict(name=e["name"], a=e["a"], b=e["b"], W=e["w"] * 1e-3, L=Lm * 1e-3 / KL,  # L theo mô hình skrf (điện tương đương)
                          W_mm=e["w"], L_mm=Lm, note=e["note"]))
    return elems


def polygons(lay):
    geoms = []
    for e in lay.el:
        ls = LineString(e["pts"])
        geoms.append(ls.buffer(e["w"] / 2, cap_style=2, join_style=2, mitre_limit=3.0))
    return unary_union(geoms)


def write_dxf(poly, xend, path):
    import ezdxf
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.layers.add("COPPER_TOP", color=1)
    doc.layers.add("OUTLINE", color=7)
    doc.layers.add("LABELS", color=3)
    msp = doc.modelspace()
    polys = list(poly.geoms) if isinstance(poly, MultiPolygon) else [poly]
    for pg in polys:
        msp.add_lwpolyline(list(pg.exterior.coords), dxfattribs={"layer": "COPPER_TOP"}, close=True)
        for h in pg.interiors:
            msp.add_lwpolyline(list(h.coords), dxfattribs={"layer": "COPPER_TOP"}, close=True)
    ymin, ymax = rank_y(7) - EDGE, rank_y(0) + EDGE
    msp.add_lwpolyline([(0, ymin), (xend, ymin), (xend, ymax), (0, ymax)], dxfattribs={"layer": "OUTLINE"}, close=True)
    for r in range(8):
        msp.add_text(f"B{r+1}", dxfattribs={"layer": "LABELS", "height": 2.0, "insert": (1.0, rank_y(r) + 2.5)})
    doc.saveas(path)


def gerber_poly(pgs, path, comment):
    s = ["G04 %s*" % comment, "%FSLAX46Y46*%", "%MOMM*%", "%LPD*%"]
    f = lambda v: int(round(v * 1e6))
    def region(coords, pol):
        s.append("%%LP%s*%%" % pol)
        s.append("G36*")
        c = list(coords)
        s.append("X%dY%dD02*" % (f(c[0][0]), f(c[0][1])))
        s.append("G01*")
        for x, y in c[1:]:
            s.append("X%dY%dD01*" % (f(x), f(y)))
        s.append("G37*")
    for pg in pgs:
        region(pg.exterior.coords, "D")
        for h in pg.interiors:
            region(h.coords, "C")
    s.append("M02*")
    open(path, "w").write("\n".join(s) + "\n")


def gerber_outline(xend, path):
    ymin, ymax = rank_y(7) - EDGE, rank_y(0) + EDGE
    f = lambda v: int(round(v * 1e6))
    s = ["G04 outline*", "%FSLAX46Y46*%", "%MOMM*%", "%ADD10C,0.100*%", "D10*", "G01*"]
    pts = [(0, ymin), (xend, ymin), (xend, ymax), (0, ymax), (0, ymin)]
    s.append("X%dY%dD02*" % (f(pts[0][0]), f(pts[0][1])))
    for x, y in pts[1:]:
        s.append("X%dY%dD01*" % (f(x), f(y)))
    s.append("M02*")
    open(path, "w").write("\n".join(s) + "\n")


def plot(poly, lay, xend, png, svg):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path
    fig, ax = plt.subplots(figsize=(15, 8.6))
    polys = list(poly.geoms) if isinstance(poly, MultiPolygon) else [poly]
    for pg in polys:
        verts, codes = [], []
        for ring in [pg.exterior] + list(pg.interiors):
            c = list(ring.coords)
            verts += c
            codes += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(verts, codes), fc="#b8860b", ec="#7a5a00", lw=0.3))
    ymin, ymax = rank_y(7) - EDGE, rank_y(0) + EDGE
    ax.add_patch(plt.Rectangle((0, ymin), xend, ymax - ymin, fill=False, ec="k", lw=1))
    for r in range(8):
        ax.text(-1.5, rank_y(r), f"B{r+1}", ha="right", va="center", fontsize=9)
    for nm, (x, y) in lay.nodes.items():
        if nm.startswith("A"):
            ax.text(xend + 1.5, y, nm, ha="left", va="center", fontsize=9)
    ax.set_xlim(-8, xend + 8); ax.set_ylim(ymin - 2, ymax + 2)
    ax.set_aspect("equal"); ax.set_xlabel("mm"); ax.set_ylabel("mm")
    ax.set_title("Butler 8×8 microstrip FR4, h 1.6 mm (giả định), đồng mặt trên; mặt dưới ground")
    fig.tight_layout(); fig.savefig(png, dpi=130); fig.savefig(svg); plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    lay, xend, ncross = build()
    elems = to_netlist(lay)
    ports = [f"B{i}" for i in range(1, 9)] + [f"A{i}" for i in range(1, 9)]

    class N: pass
    net = N(); net.el = elems
    import skrf as rf
    freq = rf.Frequency(*B.FSWEEP[:2], B.FSWEEP[2], "Hz")
    real = B.simulate(net, ports, freq, lossy=True)
    ideal = B.simulate(net, ports, freq, lossy=False)
    ri, rr = B.analyze(ideal, "layout, không tổn hao"), B.analyze(real, "layout, FR4 tanδ 0.02")
    poly = polygons(lay)
    pgs = list(poly.geoms) if isinstance(poly, MultiPolygon) else [poly]
    write_dxf(poly, xend, os.path.join(OUT, "butler_layout.dxf"))
    gerber_poly(pgs, os.path.join(OUT, "butler_layout_top.gbr"), "top copper")
    ymin, ymax = rank_y(7) - EDGE, rank_y(0) + EDGE
    gerber_poly([box(0, ymin, xend, ymax)], os.path.join(OUT, "butler_layout_bottom.gbr"), "bottom ground")
    gerber_outline(xend, os.path.join(OUT, "butler_layout_outline.gbr"))
    plot(poly, lay, xend, os.path.join(OUT, "butler_layout.png"), os.path.join(OUT, "butler_layout.svg"))
    B.band_plot(real, os.path.join(OUT, "layout_band.png"))
    B.af_plot(real, os.path.join(OUT, "layout_af.png"))
    real.write_touchstone(os.path.join(OUT, "butler_layout_tl"))
    # độ dài đường dẫn lớn nhất giữa B_k và cột
    S = real.s
    i0 = int(np.argmin(abs(real.f - B.F0)))
    total_len = sum(e["L_mm"] for e in elems)
    metrics = dict(board_mm=[round(xend, 2), round(ymax - ymin, 2)], rank_pitch_mm=round(P, 3),
                   n_elements=len(elems), copper_length_mm=round(total_len, 1),
                   crossings_per_line={f'{k[0]}{k[1]}': v for k, v in ncross.items()}, kL=KL,
                   ideal=B.summary(ri), fr4=B.summary(rr),
                   beams=rr["beams"],
                   note="mô hình TL, chưa có bend/T-junction; L đã chia kL khi mô phỏng bằng skrf")
    json.dump(dict(substrate=dict(B.SUB), f0=B.F0, sweep=B.FSWEEP, ports=ports, len_scale=KL,
                   elements=[dict(e, L=None) for e in elems]),
              open(os.path.join(OUT, "butler_layout_netlist.json"), "w"), indent=1, ensure_ascii=False)
    json.dump(metrics, open(os.path.join(OUT, "layout_metrics.json"), "w"), indent=1, ensure_ascii=False, default=float)
    print("board", metrics["board_mm"], "mm; P", metrics["rank_pitch_mm"])
    print("không tổn hao", metrics["ideal"])
    print("FR4          ", metrics["fr4"])
    for b in rr["beams"]:
        print(b["port"], b["theta_deg"], b["il_band_max_dB"], b["amp_imb_max_dB"], b["phase_err_max_deg"], b["s11_band_max_dB"])
    print("crossings", ncross)


if __name__ == "__main__":
    main()
