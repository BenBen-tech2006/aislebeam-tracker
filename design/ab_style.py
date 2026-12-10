"""AisleBeam5G: style matplotlib dùng chung cho mọi hình (report, slide, video, ref/sim).

    import sys; sys.path.insert(0, "design")      # hoặc copy file này cạnh script
    import ab_style as ab
    ab.apply()                                     # rcParams + colormap 'ab_seq', 'ab_div'
    ax.plot(x, y, color=ab.SCHEME["aislebeam"])    # màu theo thực thể, không theo thứ tự vẽ
    im = ax.imshow(sinr, cmap="ab_seq")            # bản đồ SINR/RSRP/thông lượng
    ab.threshold(ax, sinr, 10)                     # đường mức 10 dB thay cho cmap đỏ-xanh
    ab.save(fig, "fig_maps")                       # PNG 220 dpi + SVG

Mọi mã màu đọc từ design/tokens.json, không viết hex trong script vẽ.
"""
import json
from pathlib import Path

_T = json.loads((Path(__file__).resolve().parent / "tokens.json").read_text(encoding="utf-8"))
C = _T["color"]
BRAND = C["brand"]
INK, MUTE, LINE = C["neutral"]["ink"], C["neutral"]["mute"], C["neutral"]["line"]
CAT = C["viz"]["categorical"]            # slot 1..8, dùng theo thứ tự cố định
SEQ = C["viz"]["sequential"]             # 13 bước xanh dương, nhạt -> đậm
STATUS = C["viz"]["status"]              # good / warning / serious / critical (luôn kèm chữ hoặc icon)
SCHEME = C["viz"]["scheme"]              # aislebeam / smallcell3 / smallcell4
BEAM = C["viz"]["beam"]                  # beam_idx 0..7, góc tăng dần -67.1 -> +67.1 độ
SCENE = C["scene"]                       # vật thể: kệ, nút, AGV, sàn...
MEMBER = C["member"]


def apply():
    import matplotlib as mpl
    from matplotlib.colors import LinearSegmentedColormap
    for name, cols in (("ab_seq", SEQ),
                       ("ab_div", [C["viz"]["beam"][0], C["viz"]["beam"][2], C["viz"]["diverging-mid"], C["viz"]["beam"][5], C["viz"]["beam"][7]])):
        if name not in mpl.colormaps:
            mpl.colormaps.register(LinearSegmentedColormap.from_list(name, cols))
    mpl.style.use(str(Path(__file__).resolve().parent / "aislebeam.mplstyle"))


def threshold(ax, z, level, extent=None, label=None):
    """Vẽ đường mức (vd. SINR = 10 dB) màu mực đậm, nét đứt, có nhãn."""
    cs = ax.contour(z, levels=[level], colors=[INK], linewidths=0.9, linestyles="--", extent=extent, origin="lower")
    ax.clabel(cs, fmt=label or (lambda v: f"{v:g} dB"), fontsize=7)
    return cs


def save(fig, stem, outdir="."):
    out = Path(outdir)
    fig.savefig(out / f"{stem}.png")
    fig.savefig(out / f"{stem}.svg")
