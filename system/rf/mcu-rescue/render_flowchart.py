#!/usr/bin/env python3
"""Render a crisp, publication-grade SVG (and PNG via Edge/Chrome headless or Pillow fallback)
of the MCU + SP8T rescue flowchart using AisleBeam5G design/tokens.json colors."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
SVG_PATH = OUT_DIR / "mcu_rescue_flowchart.svg"
PNG_PATH = OUT_DIR / "mcu_rescue_flowchart.png"

# Colors strictly from design/tokens.json
C_BG = "#ffffff"
C_BRAND = "#00463c"
C_BRAND_DARK = "#00362e"
C_BRAND_700 = "#0b5c4f"
C_TINT = "#f3f7f5"
C_INK = "#10201c"
C_MUTE = "#5a6a66"
C_LINE = "#2d3d39"
C_WARN_BG = "#fdf0d5"
C_WARN_BD = "#e6a100"
C_WARN_INK = "#6b3d00"
C_OK_BG = "#dcf3e4"
C_OK_BD = "#15803d"
C_OK_INK = "#14532d"
C_ERR_BG = "#fde7e3"
C_ERR_BD = "#c8331f"
C_ERR_INK = "#9b2414"

W, H = 1480, 1180


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def box(x: int, y: int, w: int, h: int, title: str, lines: list[str], fill: str, stroke: str, ink: str, rx: int = 10, title_color: str | None = None) -> str:
    tc = title_color or ink
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
    ]
    total_lines = 1 + len(lines)
    lh = 19
    start_y = y + (h - total_lines * lh) / 2 + 14
    out.append(f'<text x="{x + w/2}" y="{start_y:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="{tc}">{esc(title)}</text>')
    for i, ln in enumerate(lines, 1):
        out.append(f'<text x="{x + w/2}" y="{start_y + i*lh:.1f}" text-anchor="middle" font-size="12.5" fill="{ink}">{esc(ln)}</text>')
    return "\n".join(out)


def diamond(cx: int, cy: int, rx: int, ry: int, lines: list[str]) -> str:
    pts = f"{cx},{cy-ry} {cx+rx},{cy} {cx},{cy+ry} {cx-rx},{cy}"
    out = [f'<polygon points="{pts}" fill="{C_WARN_BG}" stroke="{C_WARN_BD}" stroke-width="2"/>']
    lh = 17
    start_y = cy - (len(lines) - 1) * lh / 2 + 5
    for i, ln in enumerate(lines):
        w_ = "700" if i == 0 else "500"
        out.append(f'<text x="{cx}" y="{start_y + i*lh:.1f}" text-anchor="middle" font-size="12.5" font-weight="{w_}" fill="{C_WARN_INK}">{esc(ln)}</text>')
    return "\n".join(out)


def arrow(pts: list[tuple[int, int]], label: str = "", lx: int = 0, ly: int = 0, color: str = C_LINE, dashed: bool = False) -> str:
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    dash = ' stroke-dasharray="6,4"' if dashed else ""
    marker = "url(#arr-err)" if color == C_ERR_BD else ("url(#arr-ok)" if color == C_OK_BD else "url(#arr)")
    out = [f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2"{dash} marker-end="{marker}"/>']
    if label:
        out.append(
            f'<rect x="{lx - len(label)*3.7 - 5:.1f}" y="{ly - 13}" width="{len(label)*7.4 + 10:.1f}" height="18" rx="4" fill="#ffffff" fill-opacity="0.92"/>'
        )
        out.append(f'<text x="{lx}" y="{ly}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{color}">{esc(label)}</text>')
    return "\n".join(out)


def build_svg() -> str:
    els: list[str] = []

    # Header
    els.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="{C_BG}"/>')
    els.append(f'<rect x="24" y="18" width="{W-48}" height="68" rx="12" fill="{C_BRAND}"/>')
    els.append(f'<text x="48" y="48" font-size="20" font-weight="700" fill="#ffffff">AisleBeam5G · Lưu đồ giải thuật MCU + SP8T cứu sóng (T-016)</text>')
    els.append(f'<text x="48" y="71" font-size="13" fill="#cfe3dc">Mặc định KHÔNG phát beam · Lưới tra 1 m (60×40) · 7 beam Butler B2/B6/B4/B8/B1/B5/B3 (B7 nối tải 50 Ω) · Dual-pol K = 2, ≤ 4 robot/beam</text>')

    # Main vertical spine (cx = 520)
    # 0. IDLE
    els.append(box(310, 108, 420, 62, "NGHỈ · Mặc định KHÔNG phát beam", ["SP8T tắt (cổng tải B7) · Chờ bản tin tracker → MCU"], C_BRAND, C_BRAND_DARK, "#cfe3dc", rx=28, title_color="#ffffff"))

    # 8. Watchdog tracker (left branch from IDLE)
    els.append(diamond(155, 225, 115, 44, ["(8) Watchdog tracker:", "Mất tin > 5 s?"]))
    els.append(box(30, 310, 250, 74, "Mất tracker (> 5 s)", ["Nhả toàn bộ beam · Tắt SP8T", "Xoá hàng đợi · Ghi TRACKER_LOST"], C_ERR_BG, C_ERR_BD, C_ERR_INK))

    # 1. Nhận cảnh báo
    els.append(box(330, 195, 380, 62, "(1) Nhận bản tin tracker → MCU", ["agv, (x, y), t, LOST / RECOVERED, pos_age_ms, eta_exit_s"], C_TINT, C_BRAND_700, C_INK))

    # Decision: LOST vs RECOVERED
    els.append(diamond(520, 315, 115, 38, ["Loại sự kiện?", "LOST hay RECOVERED"]))

    # 2. Lọc đầu vào
    els.append(diamond(520, 425, 165, 46, ["(2) Lọc bỏ qua:", "eta_exit_s < 3 s HOẶC", "pos_age > 3 s (chờ Ben chốt)?"]))
    els.append(box(760, 392, 265, 66, "Bỏ qua yêu cầu", ["Robot sắp tự ra khỏi vùng mất sóng", "hoặc vị trí quá cũ → về NGHỈ"], C_ERR_BG, C_ERR_BD, C_ERR_INK))

    # 3. Tra bảng
    els.append(box(320, 505, 400, 66, "(3) Tra bảng rescue_table.h (lưới 1 m)", ["(x, y) → (nút 0..2, beam 0..6 tốt nhất)", "Ánh xạ beam → cổng Butler B2/B6/B4/B8/B1/B5/B3"], C_TINT, C_BRAND_700, C_INK))
    els.append(diamond(520, 625, 145, 40, ["Ô (x, y) hợp lệ?", "(không nằm trong kệ / null)"]))
    els.append(box(760, 594, 265, 62, "Lỗi INVALID_CELL", ["Toạ độ rơi vào ô kệ (null)", "Ghi log lỗi · Không phát beam"], C_ERR_BG, C_ERR_BD, C_ERR_INK))

    # 4. Hàng đợi & lập lịch
    els.append(diamond(520, 735, 165, 44, ["(4) Beam đích đang bật", "và số robot < 4 (≤ 4/beam)?"]))
    els.append(box(760, 702, 275, 66, "Gộp vào beam đang bật", ["Tăng đếm robot trên beam (≤ 4)", "Không cần chuyển SP8T"], C_OK_BG, C_OK_BD, C_OK_INK))

    els.append(diamond(520, 848, 165, 44, ["Nút đích còn khe beam?", "(active < K = 2 dual-pol)"]))
    els.append(diamond(195, 848, 110, 44, ["Nút / beam dự phòng", "còn khe rảnh?"]))
    els.append(box(30, 940, 260, 64, "Xếp hàng đợi FIFO", ["Hết khe ở mọi nút khả dụng", "Chờ đến khi có beam được nhả"], C_TINT, C_BRAND_700, C_INK))

    # 5. Bật SP8T
    els.append(box(335, 940, 370, 64, "(5) Bật SP8T chọn cổng Butler", ["HAL: sp8t_set(node, pol, code_3bit)", "Mã 3-bit để bảng hằng (chờ Ben đo VNA)"], C_TINT, C_BRAND_700, C_INK))
    els.append(diamond(520, 1068, 125, 40, ["SP8T phản hồi OK?"]))
    els.append(box(30, 1038, 260, 62, "Lỗi SP8T_FAULT", ["Ghi lỗi phần cứng SP8T", "Thử nút dự phòng / báo cảnh báo"], C_ERR_BG, C_ERR_BD, C_ERR_INK))

    # Right column: (6) Kiểm tra SINR sau beam & (7) Nhả beam (cx = 1235)
    els.append(box(1080, 940, 365, 64, "(6) Kiểm tra SINR sau khi bật beam", ["Mục tiêu cứu: ≥ 3 dB (tốt ≥ 6 dB)", "Đọc từ bản tin tracker / phản hồi"], C_TINT, C_BRAND_700, C_INK))
    els.append(diamond(1262, 825, 145, 42, ["SINR cải thiện đạt?"]))
    els.append(diamond(1262, 705, 130, 38, ["Đã thử beam hạng 2?"]))
    els.append(box(1080, 588, 365, 58, "Thử beam hạng 2 (dự phòng)", ["Chọn beam liền kề / nút dự phòng", "Quay lại (5) bật SP8T"], C_WARN_BG, C_WARN_BD, C_WARN_INK))

    # (7) Giữ & Nhả beam
    els.append(diamond(1262, 468, 175, 56, ["(7) Điều kiện nhả beam?", "• SINR ≥ 6 dB giữ liên tục 1 s", "• Nhận RECOVERED · Hết 60 s"]))
    els.append(box(1080, 300, 365, 68, "(7) Nhả beam & cập nhật đếm", ["Giảm số robot trên beam; nếu = 0:", "Tắt SP8T (về không phát · cổng tải B7)"], C_OK_BG, C_OK_BD, C_OK_INK))
    els.append(diamond(1262, 185, 145, 40, ["Hàng đợi FIFO còn robot?"]))
    els.append(box(780, 152, 260, 64, "Rút robot đầu FIFO", ["Cấp phát lại beam cho robot", "đang chờ lâu nhất → về (3)"], C_TINT, C_BRAND_700, C_INK))

    # Arrows
    # IDLE -> RX and Watchdog
    els.append(arrow([(520, 170), (520, 195)]))
    els.append(arrow([(310, 139), (155, 139), (155, 181)], "Định kỳ", 225, 133))
    els.append(arrow([(155, 269), (155, 310)], "Có (>5 s)", 192, 294, C_ERR_BD))
    els.append(arrow([(30, 347), (14, 347), (14, 125), (310, 125)], "Về NGHỈ", 70, 118, C_ERR_BD, dashed=True))

    # RX -> EV -> FILT / RECOVERED
    els.append(arrow([(520, 257), (520, 277)]))
    els.append(arrow([(520, 353), (520, 379)], "LOST", 545, 369))
    els.append(arrow([(635, 315), (1080, 315)], "RECOVERED", 845, 309, C_OK_BD))

    # FILT -> SKIP / LUT
    els.append(arrow([(685, 425), (760, 425)], "Có", 718, 418, C_ERR_BD))
    els.append(arrow([(520, 471), (520, 505)], "Không", 548, 492))

    # LUT -> IN_RACK -> ERR_RACK / Q_SHARE
    els.append(arrow([(520, 571), (520, 585)]))
    els.append(arrow([(665, 625), (760, 625)], "Không", 708, 618, C_ERR_BD))
    els.append(arrow([(520, 665), (520, 691)], "Có", 540, 682, C_OK_BD))

    # Q_SHARE -> JOIN / Q_SLOT
    els.append(arrow([(685, 735), (760, 735)], "Có", 718, 728, C_OK_BD))
    els.append(arrow([(1035, 735), (1058, 735), (1058, 468), (1087, 468)], "Giữ beam", 1040, 540, C_OK_BD))
    els.append(arrow([(520, 779), (520, 804)], "Không", 548, 795))

    # Q_SLOT -> SP8T / Q_ALT
    els.append(arrow([(520, 892), (520, 940)], "Có (còn khe)", 568, 920, C_OK_BD))
    els.append(arrow([(355, 848), (305, 848)], "Hết", 332, 840))
    els.append(arrow([(195, 892), (195, 916), (400, 916), (400, 940)], "Có", 298, 910, C_OK_BD))
    els.append(arrow([(85, 848), (65, 848), (65, 940)], "Không", 42, 896))

    # SP8T -> SP8T_OK -> ERR / MON
    els.append(arrow([(520, 1004), (520, 1028)]))
    els.append(arrow([(395, 1068), (290, 1068)], "Lỗi", 342, 1061, C_ERR_BD))
    els.append(arrow([(645, 1068), (1262, 1068), (1262, 1004)], "OK", 930, 1061, C_OK_BD))

    # MON -> IMPROVE -> BEAM2 / HOLD
    els.append(arrow([(1262, 940), (1262, 867)]))
    els.append(arrow([(1262, 783), (1262, 743)], "Không", 1295, 766, C_ERR_BD))
    els.append(arrow([(1407, 825), (1458, 825), (1458, 468), (1437, 468)], "Có", 1456, 650, C_OK_BD))

    # BEAM2 -> TRY2 / HOLD
    els.append(arrow([(1262, 667), (1262, 646)], "Chưa", 1290, 658))
    els.append(arrow([(1132, 705), (1070, 705), (1070, 488), (1087, 488)], "Rồi", 1072, 608))
    els.append(arrow([(1080, 617), (1048, 617), (1048, 972), (705, 972)], "Bật lại", 885, 965, C_WARN_BD, dashed=True))

    # HOLD -> REL / Loop
    els.append(arrow([(1262, 412), (1262, 368)], "Đạt / 60 s", 1304, 392, C_OK_BD))

    # REL -> POP -> POP_NEXT / IDLE
    els.append(arrow([(1262, 300), (1262, 225)]))
    els.append(arrow([(1117, 185), (1040, 185)], "Có", 1078, 178, C_OK_BD))
    els.append(arrow([(780, 185), (736, 185), (736, 538), (720, 538)], "Tra bảng", 755, 360, C_BRAND_700, dashed=True))
    els.append(arrow([(1262, 145), (1262, 118), (730, 118)], "Không → về NGHỈ", 1010, 111, C_BRAND_700))

    # Footer note
    els.append(f'<text x="32" y="{H - 18}" font-size="11.5" fill="{C_MUTE}">Nguồn ngưỡng: data/rescue/rescue.json &amp; T-016 (mất sóng &lt;3 dB, cứu được ≥6 dB giữ 1 s, bỏ qua &lt;3 s, timeout 60 s, mất tracker &gt;5 s; MAX_POS_AGE_S = 3 s chờ Ben xác nhận).</text>')

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'style="font-family: \'Segoe UI\', Inter, Arial, sans-serif;">\n'
        f'<defs>\n'
        f'  <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M 0 1 L 10 5 L 0 9 z" fill="{C_LINE}"/></marker>\n'
        f'  <marker id="arr-ok" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M 0 1 L 10 5 L 0 9 z" fill="{C_OK_BD}"/></marker>\n'
        f'  <marker id="arr-err" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M 0 1 L 10 5 L 0 9 z" fill="{C_ERR_BD}"/></marker>\n'
        f'</defs>\n'
        + "\n".join(els)
        + "\n</svg>\n"
    )


def render_png() -> None:
    edge = shutil.which("msedge") or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if not Path(edge).exists():
        edge = r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"
    if Path(edge).exists():
        html = OUT_DIR / "_tmp_render.html"
        html.write_text(
            f'<!doctype html><html><body style="margin:0;background:#fff">{SVG_PATH.read_text(encoding="utf-8")}</body></html>',
            encoding="utf-8",
        )
        try:
            subprocess.run(
                [
                    str(edge),
                    "--headless",
                    "--disable-gpu",
                    f"--window-size={W},{H + 120}",
                    f"--screenshot={PNG_PATH}",
                    html.resolve().as_uri(),
                ],
                check=True,
                timeout=25,
            )
        finally:
            html.unlink(missing_ok=True)
        print(f"OK PNG -> {PNG_PATH} ({PNG_PATH.stat().st_size // 1024} KB)")
    else:
        print("WARN: Edge not found; SVG created only.")


if __name__ == "__main__":
    SVG_PATH.write_text(build_svg(), encoding="utf-8")
    print(f"OK SVG -> {SVG_PATH} ({SVG_PATH.stat().st_size // 1024} KB)")
    render_png()
