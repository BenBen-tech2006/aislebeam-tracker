"""Clip cứu sóng AisleBeam5G (robot mất sóng -> tracker -> MCU -> beam). 1280x720, 30 fps, piper, phụ đề in sẵn.
Dựa trên make_clip.py (SP8T->beamforming). Cách dùng (trong thư mục có vo/, numbers.json):  python3 make_rescue_clip.py narr | still DIR t1 t2 .. | audio | video out.mp4
Số liệu là mô phỏng (phương án B: 7 beam, β = 0, ±45, ±90, ±135; d = λ/2; gain từ thiết kế chốt)."""
import math, subprocess, sys, json, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 30
FD = '/usr/share/fonts/opentype/inter/'
def F(sz, w='SemiBold'): return ImageFont.truetype(FD + f'Inter-{w}.otf', sz)
fT, fH, fB, fS, fX, fC, fBig = F(54, 'Bold'), F(38, 'Bold'), F(26), F(21, 'Medium'), F(16, 'Medium'), F(27, 'Medium'), F(72, 'Bold')

# màu theo design-system (brand-800 rêu, lime, beam diverging đỏ->xanh, trung tính ngả rêu)
GREEN, LIME, BG, INK = (0, 70, 60), (230, 245, 200), (247, 250, 242), (30, 41, 38)
BLUE, ORANGE, RED, GREY, LGREY = (37, 125, 224), (244, 114, 48), (204, 46, 46), (120, 130, 126), (214, 220, 212)
WHITE, OK, DARK = (255, 255, 255), (0, 140, 90), (20, 28, 26)
# 7 beam theo β = -135..+135 (góc âm đỏ, dương xanh, giữa trung tính)
BC = [(144, 42, 22), (181, 69, 47), (231, 144, 125), (96, 106, 102), (122, 174, 239), (38, 110, 195), (7, 81, 157)]
BETA7 = [-135, -90, -45, 0, 45, 90, 135]
ANG7 = [math.degrees(math.asin(b / 180)) for b in BETA7]          # d = λ/2: sin θ = β/180°
GAIN7 = [14.1, 16.9, 17.7, 17.9, 17.7, 16.9, 14.1]                 # dBi đỉnh, chưa trừ ~3,5 dB suy hao mạch
BETA8 = [-180, -135, -90, -45, 0, 45, 90, 135]                     # P1..P8 (P1 = tải 50 Ω)
NAT8 = [-157.5, -112.5, -67.5, -22.5, 22.5, 67.5, 112.5, 157.5]   # dốc gốc của Butler 8×8

def ease(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def ramp(t, a, d=0.5): return ease((t - a) / d)
def mix(c1, c2, k): return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))
def fade(c, k): return mix(BG, c, max(0.0, min(1.0, k)))
def text(d, xy, s, f, fill=INK, anchor='mm', k=1.0):
    if k <= 0.01: return
    d.text(xy, s, font=f, fill=fade(fill, k), anchor=anchor)
def box(d, x0, y0, x1, y1, fill=WHITE, line=LGREY, k=1.0, r=12, w=2):
    if k <= 0.01: return
    d.rounded_rectangle([x0, y0, x1, y1], r, fill=fade(fill, k), outline=fade(line, k), width=w)
def chip(d, cx, cy, s, f=fS, bg=GREEN, fg=WHITE, k=1.0, pad=14):
    if k <= 0.01: return
    b = d.textbbox((0, 0), s, font=f); w = b[2] - b[0]
    d.rounded_rectangle([cx - w/2 - pad, cy - 18, cx + w/2 + pad, cy + 18], 18, fill=fade(bg, k))
    d.text((cx, cy), s, font=f, fill=mix(fade(bg, k), fg, k), anchor='mm')
def arrow(d, x1, y1, x2, y2, k=1.0, col=INK, w=3):
    c = fade(col, k); d.line([x1, y1, x2, y2], fill=c, width=w)
    a = math.atan2(y2 - y1, x2 - x1)
    d.polygon([(x2, y2), (x2 - 13*math.cos(a - .45), y2 - 13*math.sin(a - .45)), (x2 - 13*math.cos(a + .45), y2 - 13*math.sin(a + .45))], fill=c)
def dash(d, x1, y1, x2, y2, col, k=1.0, w=2, seg=8):
    L = math.hypot(x2 - x1, y2 - y1); n = int(L / seg)
    for i in range(0, n, 2):
        a, b = i / n, min(1, (i + 1) / n)
        d.line([x1 + (x2 - x1) * a, y1 + (y2 - y1) * a, x1 + (x2 - x1) * b, y1 + (y2 - y1) * b], fill=fade(col, k), width=w)
def agv(d, cx, cy, s=1.0, k=1.0, col=ORANGE):
    w, h = 54*s, 34*s
    d.rounded_rectangle([cx - w/2, cy - h/2, cx + w/2, cy + h/2], 7*s, fill=fade(col, k))
    for dx in (-w/2 + 10*s, w/2 - 10*s):
        d.ellipse([cx + dx - 7*s, cy + h/2 - 6*s, cx + dx + 7*s, cy + h/2 + 8*s], fill=fade(INK, k))
    d.rectangle([cx - 10*s, cy - h/2 - 10*s, cx + 10*s, cy - h/2], fill=fade(GREEN, k))
LBL7 = [-49, -30, -15, 0, 15, 30, 49]
def lab(j): v = LBL7[j]; return ('+' if v > 0 else '−' if v < 0 else '') + str(abs(v)) + '°'
def adeg(b): v = math.degrees(math.asin(b / 180)); return int(math.copysign(math.floor(abs(v) + 0.52), v))
def wrap180(a): return (a + 180) % 360 - 180
def fmt(x, nd=1): return f'{x:.{nd}f}'.replace('.', ',')
def sgn(x): return ('+' if x > 0 else '−' if x < 0 else '') + fmt(abs(x), 0)

def flow(d, pts, t, k=1.0, col=BLUE, n=4, spd=0.5):
    """chấm chạy dọc đường gấp khúc pts"""
    seg = [math.hypot(b[0]-a[0], b[1]-a[1]) for a, b in zip(pts, pts[1:])]; L = sum(seg)
    for i in range(n):
        s = ((t * spd + i / n) % 1.0) * L
        for (a, b), l in zip(zip(pts, pts[1:]), seg):
            if s <= l:
                x, y = a[0] + (b[0]-a[0]) * s / l, a[1] + (b[1]-a[1]) * s / l
                d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=fade(col, k)); break
            s -= l

# ---------- giản đồ bức xạ (AF 8 cột d=λ/2 × cosθ) ----------
TH = np.radians(np.arange(-90, 90.01, 0.5)); NN = np.arange(8)
def pattern(beta_deg):
    b = math.radians(beta_deg)
    af = np.abs(np.exp(1j * np.outer(math.pi * np.sin(TH) - b, NN)).sum(1)) / 8
    return af * np.cos(TH)
PAT = [pattern(b) for b in BETA7]
def polar_pts(p, cx, cy, R, floor=-30.0):
    db = 20 * np.log10(np.maximum(p, 1e-4)); r = np.clip((db - floor) / (-floor), 0, 1) * R
    return [(cx + ri * math.sin(th), cy - ri * math.cos(th)) for ri, th in zip(r, TH)]
def polar_grid(d, cx, cy, R, k=1.0, ticks=True):
    for db in (0, -10, -20, -30):
        r = R * (db + 30) / 30
        d.arc([cx - r, cy - r, cx + r, cy + r], 180, 360, fill=fade(LGREY, k), width=2)
        if db < 0: text(d, (cx + 8, cy - r + 10), f'{db}', fX, GREY, 'lm', k)
    text(d, (cx + 8, cy - R + 10), '0 dB', fX, GREY, 'lm', k)
    for a in (-60, -30, 0, 30, 60):
        x, y = cx + R * math.sin(math.radians(a)), cy - R * math.cos(math.radians(a))
        d.line([cx, cy, x, y], fill=fade(LGREY, k), width=1)
        if ticks: text(d, (cx + (R + 20) * math.sin(math.radians(a)), cy - (R + 20) * math.cos(math.radians(a))), f'{a}°', fX, GREY, k=k)
    d.line([cx - R, cy, cx + R, cy], fill=fade(GREY, k), width=2)
def dial(d, cx, cy, r, ang, k=1.0, col=BLUE, lab=None):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fade(WHITE, k), outline=fade(LGREY, k), width=2)
    a = math.radians(ang); x, y = cx + (r - 3) * math.cos(a), cy - (r - 3) * math.sin(a)
    d.line([cx, cy, x, y], fill=fade(col, k), width=3); d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=fade(col, k))
    d.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=fade(INK, k))

CUR = None
BETA7_=None

def K(si, ci): return CS[si][ci] + LEAD
def KE(si, ci): return K(si, ci) + DUR[f'{si}_{ci}']

def clip_seg(x0, y0, x1, y1, r):
    """cắt đoạn thẳng theo hình chữ nhật r=(xa,ya,xb,yb) (Liang–Barsky)"""
    dx, dy = x1 - x0, y1 - y0; u0, u1 = 0.0, 1.0
    for p, q in ((-dx, x0 - r[0]), (dx, r[2] - x0), (-dy, y0 - r[1]), (dy, r[3] - y0)):
        if p == 0:
            if q < 0: return None
        else:
            u = q / p
            if p < 0: u0 = max(u0, u)
            else: u1 = min(u1, u)
    return None if u0 > u1 else (x0 + dx * u0, y0 + dy * u0, x0 + dx * u1, y0 + dy * u1)

# ================= clip cứu sóng: cảnh mới =================
BETA8_ = [-157.5, -112.5, -67.5, -22.5, 22.5, 67.5, 112.5, 157.5]
BEAMS8 = [-47.5, -30.0, -14.6, 0.0, 14.6, 30.0, 47.5]   # 7 beam phương án B (đỉnh thực trên pattern, mô phỏng cứu sóng)
NOMLAB = [-49, -30, -15, 0, 15, 30, 49]
BPORT = ['B2', 'B6', 'B4', 'B8', 'B1', 'B5', 'B3']      # cổng Butler v4e, B7 nối tải                # nhãn danh định Ben chốt
PAT8 = [pattern(b) for b in BETA7]
NUMS = json.load(open('numbers.json', encoding='utf-8')) if os.path.exists('numbers.json') else {}
def NV(k, d='[chờ số]'): return NUMS.get(k, d)
EX = NUMS.get('ex', {'x': 20.35, 'y': 24.0, 'node': 1, 'port': 'B5', 'angle': 15, 'before': None, 'after': None})
NODES = [11.35, 29.35, 47.35]
OXm, OYm, SCm = 36, 104, 11.0
def mq(x, y): return OXm + x * SCm, OYm + y * SCm
def _load_lost():
    f = 'rescue.json'
    if not os.path.exists(f): return []
    g = json.load(open(f, encoding='utf-8'))['grid']; out = []
    for j in range(g['ny']):
        for i in range(g['nx']):
            b = g['before'][j * g['nx'] + i]
            if b is not None and b < 3: out.append((g['x0'] + i * g['step'], g['y0'] + j * g['step']))
    return out
LOST = _load_lost()
RACKS = [(4 + 4.5 * i, 5, 4 + 4.5 * i + 1.2, 33) for i in range(12)]
PIN = (214, 220, 212)
def draw_map(d, k=1.0, nodes_on=True, cells=True, shadow=0.0, lab=True):
    x0, y0 = mq(0, 0); x1, y1 = mq(60, 40)
    d.rectangle([x0, y0, x1, y1], fill=fade(WHITE, k), outline=fade(GREY, k), width=3)
    for (ax, ay, bx, by) in RACKS:
        a, b = mq(ax, ay), mq(bx, by)
        d.rectangle([a[0], a[1], b[0], b[1]], fill=fade((184, 196, 208), k), outline=fade((127, 140, 153), k), width=1)
    if shadow > 0:      # vùng mất sóng thật (SINR < 3 dB) từ mô phỏng
        lay = Image.new('L', (W, H), 0); ld = ImageDraw.Draw(lay)
        for (cx_, cy_) in LOST:
            a, b = mq(cx_ - 0.5, cy_ - 0.5), mq(cx_ + 0.5, cy_ + 0.5)
            ld.rectangle([a[0], a[1], b[0], b[1]], fill=int(120 * shadow))
        CUR.paste(RED, mask=lay)
    if cells:
        for nx in NODES:
            px, py = mq(nx, 19)
            d.ellipse([px - 6, py - 6, px + 6, py + 6], fill=fade(RED, k))
            if lab: text(d, (px + 18, py - 12), 'SC', fX, GREY, k=k)
    if nodes_on:
        for n, nx in enumerate(NODES):
            px, py = mq(nx, 0)
            d.rectangle([px - 14, py - 6, px + 14, py + 8], fill=fade(GREEN, k)); text(d, (px, py - 18), f'Nút {n+1}', fX, GREEN, k=k)
def robot(d, x, y, col, k=1.0, s=0.55, ring=False):
    px, py = mq(x, y); agv(d, px, py, s, k, col)
    if ring: d.ellipse([px - 24, py - 22, px + 24, py + 22], outline=fade(col, k), width=3)
def beam_wedge(d, node, ang_deg, half, k, L=40, col=None):
    col = col or OK
    px, py = mq(NODES[node], 0)
    pts = [(px, py)]
    for a in np.linspace(ang_deg - half, ang_deg + half, 14):
        pts.append((px + L * SCm * math.sin(math.radians(a)), py + L * SCm * math.cos(math.radians(a))))
    lay = Image.new('L', (W, H), 0); ImageDraw.Draw(lay).polygon(pts, fill=int(105 * k)); 
    x0, y0 = mq(0, 0); x1, y1 = mq(60, 40)
    clip = Image.new('L', (W, H), 0); ImageDraw.Draw(clip).rectangle([x0, y0, x1, y1], fill=255)
    from PIL import ImageChops
    CUR.paste(col, mask=ImageChops.multiply(lay, clip))
def panel(d, k, title, x0=770, y0=100, x1=1250, y1=590):
    box(d, x0, y0, x1, y1, WHITE, LGREY, k); text(d, ((x0 + x1) / 2, y0 + 28), title, fB, GREEN, k=k)
def rowkv(d, y, a, b, k, col=INK, x0=790, x1=1232):
    text(d, (x0, y), a, fS, GREY, 'lm', k); text(d, (x1, y), b, fB, col, 'rm', k)
def sinr_bar(d, x, y, w, h, frac, k, col):
    d.rounded_rectangle([x, y, x + w, y + h], 8, fill=fade(LGREY, k))
    d.rounded_rectangle([x, y, x + max(8, w * frac), y + h], 8, fill=fade(col, k))
ROBOT_Y0, ROBOT_Y1 = 8.0, 34.0
if 'angle' not in EX and False:
    _g = math.degrees(math.atan2(EX['x'] - NODES[EX['node']], max(1.0, EX['y'] - 0.3)))
    EX['angle'] = min(BEAMS8, key=lambda a: abs(a - _g)) 


def s_title2(d, t):
    k = ramp(t, 0.2, 0.8)
    draw_map(d, 0.22 * k, lab=False, nodes_on=False, cells=False)
    text(d, (W/2 + 0, 250), 'AisleBeam: cứu sóng khi robot mất tín hiệu', fT, GREEN, k=ramp(t, 0.3))
    text(d, (W/2, 330), 'Beam chỉ bật đúng chỗ, đúng lúc cần', fH, BLUE, k=ramp(t, 0.9))
    chip(d, W/2, 400, 'Mô phỏng · AisleBeam5G · REV WIC 2026', fS, LIME, GREEN, k=ramp(t, 1.5))

def s_problem(d, t):
    t0, t1 = K(1, 0), K(1, 1)
    k = ramp(t, 0.1, 0.6); draw_map(d, k, shadow=ramp(t, t0 + 2.5, 0.8))
    # tia small cell bị kệ chắn
    kr = ramp(t, t0 + 2.0, 0.8)
    if kr > 0.02:
        b = mq(EX['x'], EX['y']); a1 = mq(NODES[0], 19); a2 = mq(NODES[1], 19)
        dash(d, a1[0], a1[1], b[0], b[1], ORANGE, kr, 3); dash(d, a2[0], a2[1], b[0], b[1], RED, kr, 3)
        text(d, ((a1[0] + b[0]) / 2, (a1[1] + b[1]) / 2 - 14), 'cell 1', fX, ORANGE, k=kr)
        text(d, ((a2[0] + b[0]) / 2 + 8, (a2[1] + b[1]) / 2 - 14), 'cell 2 (nhiễu)', fX, RED, k=kr)
    # robot đi tới vùng mất sóng
    u = ramp(t, 0.8, t1 - 0.8 + 0.01)
    ry = ROBOT_Y0 + (EX['y'] - 3.0 - ROBOT_Y0) * min(1, u * 1.0)
    lost = t >= t1 + 0.6
    ry = ry if not lost else EX['y'] - 3.0 + min(1.0, (t - t1 - 0.6) / 0.5) * 3.0
    robot(d, EX['x'], ry, RED if lost else ORANGE, k, ring=lost)
    # panel trạng thái
    kp = ramp(t, 0.6, 0.6); panel(d, kp, 'Trạng thái robot')
    text(d, (1010, 165), 'SINR tại robot', fS, GREY, k=kp)
    frac = 0.8 if not lost else 0.12
    sinr_bar(d, 800, 190, 420, 26, frac, kp, OK if not lost else RED)
    text(d, (1010, 250), '✓ Đủ sóng, đang chạy' if not lost else '✗ Mất tín hiệu, robot dừng', fB, OK if not lost else RED, k=kp)
    text(d, (1010, 318), 'Hai dải hẹp giữa hai cell kề nhau:', fS, INK, k=ramp(t, t0 + 1.0, 0.6))
    text(d, (1010, 350), 'hai tín hiệu mạnh như nhau, lẫn vào nhau.', fS, INK, k=ramp(t, t0 + 1.0, 0.6))
    text(d, (1010, 390), '14,6% ô trong dãy kệ (mô phỏng)', fS, GREY, k=ramp(t, t0 + 1.0, 0.6))
    chip(d, 1010, 440, 'Không cần phủ lại toàn kho', fS, GREEN, WHITE, ramp(t, t1 + 1.5, 0.6))

def s_tracker(d, t):
    t0, t1 = K(2, 0), K(2, 1)
    draw_map(d, 1.0, shadow=1.0)
    robot(d, EX['x'], EX['y'] - 3.0, ORANGE, 1.0, ring=False)
    px, py = mq(EX['x'], EX['y'] - 3.0)
    k0 = ramp(t, t0, 0.6)
    d.ellipse([px - 11, py - 11, px + 11, py + 11], outline=fade(BLUE, k0), width=3)
    text(d, (px + 22, py - 20), 'vị trí robot', fX, BLUE, 'lm', k0)
    # chuỗi: Tracker -> MCU
    kp = ramp(t, t0 + 0.3, 0.6); panel(d, kp, 'Ai làm gì')
    bx = 800
    box(d, bx, 150, 1220, 245, (240, 244, 240), LGREY, kp)
    text(d, (1010, 182), 'Hệ thống tracker (có sẵn)', fB, INK, k=kp); text(d, (1010, 216), 'Nhóm không làm phần này', fX, GREY, k=kp)
    k1 = ramp(t, t1 - 0.2, 0.6)
    arrow(d, 1010, 252, 1010, 318, k1, BLUE, 4)
    text(d, (1130, 285), f'gửi vị trí liên tục (x, y)', fX, BLUE, k=k1)
    box(d, bx, 325, 1220, 420, WHITE, GREEN, k1, 12, 3)
    text(d, (1010, 357), 'MCU của AisleBeam', fB, GREEN, k=k1); text(d, (1010, 392), 'Nhóm thiết kế phần này', fX, GREY, k=k1)
    k2 = ramp(t, t1 + 1.2, 0.6)
    xs, ys = f"{EX['x']:.1f}".replace('.', ','), f"{EX['y'] - 3.0:.1f}".replace('.', ',')
    box(d, bx, 450, 1220, 540, (232, 242, 255), BLUE, k2, 10, 2)
    text(d, (1010, 483), f'x = {xs} m', fB, INK, k=k2); text(d, (1010, 516), f'y = {ys} m', fB, INK, k=k2)


def s_lookup(d, t):
    t0, t1, t2 = K(3, 0), K(3, 1), K(3, 2)
    k = ramp(t, 0.1, 0.5); draw_map(d, k * 0.55, shadow=0.6)
    # lưới tra bảng quanh vị trí robot
    kg = ramp(t, t0, 0.7)
    if kg > 0.02:
        for gx in range(-4, 5):
            for gy in range(-4, 5):
                a = mq(EX['x'] + gx - 0.5, EX['y'] + gy - 0.5); b = mq(EX['x'] + gx + 0.5, EX['y'] + gy + 0.5)
                d.rectangle([a[0], a[1], b[0], b[1]], outline=fade(BLUE, kg * 0.5), width=1)
    kc = ramp(t, t1 - 0.4, 0.6)
    a = mq(EX['x'] - 0.5, EX['y'] - 0.5); b = mq(EX['x'] + 0.5, EX['y'] + 0.5)
    d.rectangle([a[0] - 2, a[1] - 2, b[0] + 2, b[1] + 2], outline=fade(ORANGE, kc), width=4)
    robot(d, EX['x'], EX['y'], ORANGE, 1.0)
    # panel: tra bảng và SP8T
    kp = ramp(t, t0, 0.5); panel(d, kp, 'MCU tra bảng')
    text(d, (790, 160), 'Bảng tính sẵn từ mô phỏng kênh', fX, GREY, 'lm', kp)
    box(d, 790, 178, 1232, 262, (240, 244, 240), LGREY, kp, 8, 2)
    xs, ys = f"{EX['x']:.1f}".replace('.', ','), f"{EX['y']:.1f}".replace('.', ',')
    text(d, (810, 205), f'vùng sắp vào: ({xs}; {ys})', fS, INK, 'lm', kc)
    nodeS = EX['node'] + 1
    text(d, (810, 240), f"→ Nút {nodeS}, beam {sgn(NOMLAB[EX['idx']])}° (Butler {BPORT[EX['idx']]})", fB, GREEN, 'lm', ramp(t, t1, 0.5))
    # SP8T: 8 cổng
    ks = ramp(t, t2 - 0.3, 0.6)
    text(d, (790, 300), 'SP8T chuyển sang cổng của beam (góc, độ):', fS, GREEN, 'lm', ks)
    for p in range(8):
        xx = 796 + p * 54; on = (p == EX['idx']); load = (p == 7)
        d.rounded_rectangle([xx, 322, xx + 46, 372], 8, fill=fade(OK if on else (240, 240, 240) if load else WHITE, ks), outline=fade(GREY if on else LGREY, ks), width=2)
        text(d, (xx + 23, 347), 'tải' if load else f'{NOMLAB[p]}', fX, WHITE if on else GREY, k=ks)
    # giản đồ beam được chọn
    kb = ramp(t, t2 + 0.5, 0.8)
    if kb > 0.02:
        cx, cy, R = 1010, 540, 110
        polar_grid(d, cx, cy, R, kb * 0.6, ticks=False)
        j = EX['idx']
        pts = polar_pts(PAT8[j], cx, cy, R)
        d.polygon(pts + [(cx, cy)], fill=mix(BG, OK, 0.3 * kb)); d.line(pts, fill=fade(OK, kb), width=4)
        text(d, (1010, 410), f"beam {sgn(NOMLAB[EX['idx']])}° so với trục nút", fS, INK, k=kb)

def s_beam(d, t):
    t0, t1, t2 = K(4, 0), K(4, 1), K(4, 2)
    draw_map(d, 1.0, shadow=ramp(t, 0, 0.3) * (1 - 0.7 * ramp(t, t0 + 1.0, 0.8)))
    kb = ramp(t, t0 + 0.8, 0.8)
    beam_wedge(d, EX['node'], EX['angle'], 7.5, kb)
    px, py = mq(EX['x'], EX['y']); nx, ny = mq(NODES[EX['node']], 0)
    if kb > 0.02: d.line([nx, ny + 6, px, py], fill=fade(OK, kb), width=3)
    ok = t > t0 + 2.4
    robot(d, EX['x'], EX['y'], OK if ok else ORANGE, 1.0, ring=ok)
    kp = ramp(t, 0.3, 0.5); panel(d, kp, 'SINR tại robot')
    bef, aft = EX.get('before'), EX.get('after')
    rowkv(d, 160, 'Không có beam', f'{fmt(bef)} dB'.replace('.', ',') if bef is not None else '[chờ số]', kp, RED)
    rowkv(d, 196, 'Có beam', (f'{fmt(aft)} dB' if aft is not None else '[chờ số]') if ok else '…', ramp(t, t0 + 2.4, 0.5), OK)
    rowkv(d, 232, 'Ngưỡng mất sóng', f"{NV('thr', '[chờ số]')} dB", kp, GREY)
    # biểu đồ SINR theo thời gian (minh họa dạng sơ đồ: rơi - giữ - hồi phục)
    cx0, cy0, cx1, cy1 = 800, 290, 1220, 520
    box(d, cx0 - 8, cy0 - 16, cx1 + 8, cy1 + 28, (250, 252, 250), LGREY, kp, 8, 1)
    lo, hi = (aft - 14 if aft is not None else -20), (max(aft, 20) if aft is not None else 30)
    def Yv(v): return cy1 - (v - lo) / (hi - lo) * (cy1 - cy0)
    thr = float(NV('thr', 0)) if isinstance(NV('thr', 0), (int, float)) else 0
    d.line([cx0, Yv(thr), cx1, Yv(thr)], fill=fade(GREY, kp), width=2)
    T1, T2, T3 = 0.25, 0.45, 0.75   # rơi / hết hạn tracker / hồi phục (tỉ lệ)
    vb = bef if bef is not None else -8; va = aft if aft is not None else 14; vn = max(va, 18)
    xs = np.linspace(0, 1, 120); upto = min(1.0, max(0.0, (t - 0.5) / max(1, t2 + 5 - 0.5)))
    prev = None; prev2 = None
    for u in xs:
        if u > upto: break
        v = vn if u < 0.1 else va     # có beam: bật trước khi robot vào vùng, SINR không rơi
        p = (cx0 + u * (cx1 - cx0), Yv(v))
        if prev: d.line([prev, (p[0], prev[1]), p], fill=fade(BLUE, kp), width=4)
        prev = p
        v2 = vn if u < T1 else vb if u < T3 else vn   # không có beam: rơi khi vào vùng
        p2 = (cx0 + u * (cx1 - cx0), Yv(v2))
        if prev2: d.line([prev2, (p2[0], prev2[1]), p2], fill=fade(GREY, kp), width=2)
        prev2 = p2
    text(d, (cx0 + 6, cy1 + 14), 'beam bật', fX, OK, 'lm', kp)
    text(d, (cx0 + 0.25 * (cx1 - cx0) + 6, cy1 + 14), 'vào vùng', fX, RED, 'lm', kp)
    text(d, (cx0 + 0.55 * (cx1 - cx0), cy1 + 14), 'xám: không beam', fX, GREY, 'lm', kp)
    text(d, (1010, 560), f"Beam bật trước khi vào vùng {NV('recover_txt')}", fS, INK, k=ramp(t, t1, 0.6))

def s_release(d, t):
    t0, t1 = K(5, 0), K(5, 1)
    draw_map(d, 1.0, shadow=0.45)
    u = ramp(t, 0.3, max(1, t0 + 3.5))
    ry = EX['y'] + 0.5 + u * 8.0
    on = ry < EX['y'] + 4.5
    if on: beam_wedge(d, EX['node'], math.degrees(math.atan2(EX['x'] - NODES[EX['node']], max(1, ry))), 7.5, 1.0)
    robot(d, EX['x'], ry, OK, 1.0, ring=False)
    kp = ramp(t, 0.3, 0.5); panel(d, kp, 'Nhả beam')
    text(d, (1010, 170), 'Robot ra khỏi vùng mất sóng' if not on else 'Robot đang đi qua vùng mất sóng', fB, OK if not on else INK, k=kp)
    text(d, (1010, 215), '→ beam được nhả' if not on else 'beam vẫn giữ', fS, GREEN if not on else GREY, k=kp)
    kd = ramp(t, t1 - 0.2, 0.6)
    box(d, 790, 270, 1232, 400, (240, 244, 240), LGREY, kd, 10, 2)
    text(d, (1010, 305), 'Nhả beam khi:', fS, GREY, k=kd)
    text(d, (1010, 338), 'robot ra khỏi vùng mất sóng', fB, INK, k=kd)
    text(d, (1010, 372), f"hoặc hết {NV('timeout_txt')}", fB, INK, k=kd)
    kz = ramp(t, t1 + 2.0, 0.6)
    text(d, (1010, 450), f"Robot ở lại dải mất sóng trung vị {NV('dwell_txt')} (p95 53 s)", fS, INK, k=kz)
    text(d, (1010, 490), "Lối ngang chỉ ~2 s: không cứu", fS, INK, k=kz)
    text(d, (1010, 530), "Chưa ai sắp mất sóng: không bật beam", fS, GREEN, k=kz)

def s_multi(d, t):
    t0, t1 = K(6, 0), K(6, 1)
    draw_map(d, 1.0, shadow=0.0)
    spots = [(8.5, 20.0, 0), (26.5, 24.0, 1), (44.5, 18.0, 2)]
    for i, (x, y, nd) in enumerate(spots):
        kk = ramp(t, 0.5 + i * 0.5, 0.5); on = ramp(t, t0 + 2.0 + i * 1.8, 0.5)
        robot(d, x, y, RED if on < 0.6 else OK, kk, ring=True)
        text(d, (mq(x, y)[0] + 24, mq(x, y)[1] - 22), f'#{i+1}', fB, INK, 'lm', kk)
    cur = int(max(0, (t - (t0 + 2.0)) / 1.8)); cur = min(cur, 2)
    if t > t0 + 2.0:
        x, y, nd = spots[cur]
        ang = math.degrees(math.atan2(x - NODES[nd], y)); beam_wedge(d, nd, ang, 7.5, 1.0)
    kp = ramp(t, 0.4, 0.5); panel(d, kp, 'Nhiều robot mất sóng')
    text(d, (1010, 165), 'Mỗi phân cực chỉ chiếu 1 beam một lúc', fS, INK, k=kp)
    text(d, (1010, 200), '→ xếp hàng đợi', fB, GREEN, k=kp)
    for i in range(3):
        kk = ramp(t, t0 + 1.0 + i * 0.4, 0.4)
        box(d, 800 + i * 144, 235, 930 + i * 144, 290, (255, 232, 230) if i > cur else (226, 244, 232), RED if i > cur else OK, kk, 10, 2)
        text(d, (865 + i * 144, 262), f'Robot #{i+1}', fS, INK, k=kk)
    km = ramp(t, t1, 0.6)
    text(d, (790, 330), 'Cách giảm hạn chế:', fS, GREEN, 'lm', km)
    for i, s_ in enumerate(NV('queue_points', ['[chờ số]'])[:4]):
        text(d, (790, 368 + i * 44), '• ' + s_, fS, INK, 'lm', ramp(t, t1 + 0.4 + i * 0.5, 0.5))

def s_result(d, t):
    t0, t1 = K(7, 0), K(7, 1)
    text(d, (W/2, 60), 'Kết quả mô phỏng', fH, GREEN, k=ramp(t, 0))
    cards = [(NV('rescued_txt'), 'ô mất sóng lên ≥3 dB | ≥6 dB', OK), (NV('sinr_txt'), 'thời gian SINR<3 dB, 30 robot', BLUE), (NV('p5_txt'), 'thông lượng 5% xấu nhất', ORANGE)]
    for i, (a, b, c) in enumerate(cards):
        k = ramp(t, t0 + i * 0.25 * DUR['7_0'], 0.5); x = 215 + i * 425
        box(d, x - 190, 150, x + 190, 330, WHITE, c, k, 16, 3)
        text(d, (x, 220), str(a), fH, c, k=k); text(d, (x, 285), b, fS, INK, k=k)
    kl = ramp(t, t1, 0.6)
    chip(d, 330, 420, 'Mô phỏng, mạng nền là giả định', fS, ORANGE, WHITE, kl); chip(d, 330, 470, 'Chưa đo trên hệ thống thật', fS, ORANGE, WHITE, kl)
    chip(d, 930, 420, 'MCU bật trước 4 s, chỉ khi lợi ròng dương', fS, GREEN, WHITE, kl); chip(d, 930, 470, 'Mục tiêu 4 Mbps: đạt (mô phỏng)', fS, GREEN, WHITE, kl)

SCENES = [
    (5, s_title2, [(0.1, 'AisleBeam là lớp cứu sóng: chỉ bật beam khi một robot trong kho mất tín hiệu.',
                    'AisleBeam là lớp cứu sóng: chỉ bật búp sóng khi một robot trong kho mất tín hiệu.')]),
    (14, s_problem, [(0.3, 'Mạng 5G có sẵn phủ phần lớn kho. Nhưng giữa hai cell kề nhau có những dải hẹp, nơi hai tín hiệu lẫn vào nhau.',
                      'Mạng năm-gờ có sẵn phủ phần lớn kho. Nhưng giữa hai cell kề nhau có những dải hẹp, nơi hai tín hiệu lẫn vào nhau.'),
                     (6.5, 'Robot đi vào dải đó thì tỉ số tín hiệu trên nhiễu rơi dưới ngưỡng, robot mất kết nối và dừng lại.',
                      'Robot đi vào dải đó thì tỉ số tín hiệu trên nhiễu rơi dưới ngưỡng, robot mất kết nối và dừng lại.')]),
    (12, s_tracker, [(0.3, 'Hệ thống theo dõi robot có sẵn của kho, nhóm không làm, báo vị trí robot liên tục.',
                      'Hệ thống theo dõi robot có sẵn của kho, nhóm không làm, báo vị trí robot liên tục.'),
                     (6, 'Nó gửi tọa độ (x, y) cho vi điều khiển MCU của AisleBeam.',
                      'Nó gửi tọa độ ích, ngờ cho vi điều khiển của AisleBeam, để đoán robot sắp vào vùng mất sóng.')]),
    (18, s_lookup, [(0.3, 'MCU nhận vị trí liên tục, khi đoán robot sắp vào vùng mất sóng thì tra một bảng đã tính sẵn từ mô phỏng kênh truyền.',
                     'Vi điều khiển nhận vị trí liên tục, khi đoán robot sắp vào vùng mất sóng thì tra một bảng đã tính sẵn từ mô phỏng kênh truyền.'),
                    (5, 'Ô này ứng với một nút và một cổng beam cụ thể.',
                     'Ô này ứng với một nút và một cổng búp sóng cụ thể.'),
                    (9, 'MCU đổi công tắc SP8T sang cổng đó, và beam chĩa vào đúng chỗ robot.',
                     'Vi điều khiển đổi công tắc ét-pê-tám-tê sang cổng đó, và búp sóng chĩa vào đúng chỗ robot.')]),
    (18, s_beam, [(0.3, 'Beam sáng lên ngay trước khi robot vào vùng mất sóng.',
                   'Búp sóng sáng lên ngay trước khi robot vào vùng mất sóng.'),
                  (4, 'Robot đi qua vùng, tỉ số tín hiệu trên nhiễu vẫn ở mức dùng được.',
                   'Robot đi qua vùng, tỉ số tín hiệu trên nhiễu vẫn ở mức dùng được.'),
                  (9, 'MCU bật beam trước khoảng bốn giây, chỉ khi bật có lợi ròng và robot ở trong vùng ít nhất mười giây.',
                   'Vi điều khiển bật búp sóng trước khoảng bốn giây, chỉ khi bật có lợi ròng và robot ở trong vùng ít nhất mười giây.')]),
    (14, s_release, [(0.3, 'Khi robot ra khỏi vùng mất sóng, MCU nhả beam, để không giữ beam mãi.',
                      'Khi robot ra khỏi vùng mất sóng, vi điều khiển nhả búp sóng, để không giữ búp sóng mãi.'),
                     (6.5, 'Robot ở lại dải mất sóng trung vị ba mươi ba giây, nên đáng cứu. MCU chỉ bật khi lợi ròng dương và robot ở lại ít nhất mười giây; lúc chưa ai sắp mất sóng thì không bật beam mặc định.',
                      'Robot ở lại dải mất sóng trung vị ba mươi ba giây, nên đáng cứu. Vi điều khiển chỉ bật khi lợi ròng dương và robot ở lại ít nhất mười giây; lúc chưa ai sắp mất sóng thì không bật búp sóng mặc định.')]),
    (16, s_multi, [(0.3, 'Nếu nhiều robot mất sóng cùng lúc, mỗi phân cực chỉ chiếu một beam, nên phải xếp hàng. Với ba mươi robot, trung bình khoảng bốn robot mất sóng cùng lúc.',
                    'Nếu nhiều robot mất sóng cùng lúc, mỗi phân cực chỉ chiếu một búp sóng, nên phải xếp hàng. Với ba mươi robot, trung bình khoảng bốn robot mất sóng cùng lúc.'),
                   (8, 'Ba cách giảm hạn chế: hai beam mỗi nút, gộp tới bốn robot một beam, và dự phòng sang nút khác.',
                    'Ba cách giảm hạn chế: hai búp sóng mỗi nút, gộp tới bốn robot một búp sóng, và dự phòng sang nút khác.')]),
    (14, s_result, [(0.3, 'Kết quả mô phỏng: beam đưa mọi vị trí mất sóng lên trên ba đê-xi-ben, sáu mươi ba phần trăm lên trên sáu đê-xi-ben. Thời gian mất sóng trong dãy kệ giảm từ chín mươi sáu xuống bảy mươi mốt phần trăm.',
                     'Kết quả mô phỏng: búp sóng đưa mọi vị trí mất sóng lên trên ba đê-xi-ben, sáu mươi ba phần trăm lên trên sáu đê-xi-ben. Thời gian mất sóng trong dãy kệ giảm từ chín mươi sáu xuống bảy mươi mốt phần trăm.'),
                    (7, 'Thông lượng của năm phần trăm robot xấu nhất cả đội là bốn phẩy không hai mê-ga-bít trên giây, đạt mục tiêu bốn mê-ga-bít trên giây.',
                     'Thông lượng của năm phần trăm robot xấu nhất cả đội là bốn phẩy không hai mê-ga-bít trên giây, đạt mục tiêu bốn mê-ga-bít trên giây.'),
                    (7, 'Lưu ý: đây là mô phỏng với mạng nền giả định, chưa đo trên hệ thống thật.',
                     'Lưu ý: đây là mô phỏng với mạng nền giả định, chưa đo trên hệ thống thật.')]),
]

if len(sys.argv) > 1 and sys.argv[1] == 'narr':
    os.makedirs('vo', exist_ok=True)
    json.dump({f'{si}_{ci}': c[2] for si, sc in enumerate(SCENES) for ci, c in enumerate(sc[2])}, open('vo/narr.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sys.exit(0)

def caption(d, s, k):
    if not s or k <= 0: return
    words, lines, cur = s.split(), [], ''
    for w_ in words:
        c = (cur + ' ' + w_).strip()
        if d.textlength(c, font=fC) > 1120 and cur: lines.append(cur); cur = w_
        else: cur = c
    lines.append(cur)
    lh = 38; top = H - 20 - lh * len(lines) - 16
    d.rounded_rectangle([60, top, W - 60, H - 14], 14, fill=mix(BG, DARK, 0.88 * k))
    for i, ln in enumerate(lines):
        d.text((W/2, top + 12 + lh * i + lh/2), ln, font=fC, fill=mix(DARK, WHITE, k), anchor='mm')

DUR = json.load(open('vo/dur.json')) if os.path.exists('vo/dur.json') else {f'{si}_{ci}': 5.0 for si, sc in enumerate(SCENES) for ci in range(len(sc[2]))}
LEAD = 0.3
CS = []; SC_ = []
for si, (dur, fn, caps) in enumerate(SCENES):
    st, prev_end = [], 0.0
    for ci, (c0, s_, _) in enumerate(caps):
        c = prev_end + 0.2 if ci else c0
        st.append(c); prev_end = c + LEAD + DUR[f'{si}_{ci}']
    CS.append(st)
    SC_.append((max(dur if False else 0, prev_end + 0.5), fn, [(c, s_) for c, (_, s_, _) in zip(st, caps)]))
SCENES_T = SC_
STARTS = []; acc = 0
for sc in SCENES_T: STARTS.append(acc); acc += sc[0]
TOTAL = acc

def frame(T):
    global CUR
    im = Image.new('RGB', (W, H), BG); CUR = im; d = ImageDraw.Draw(im)
    for (dur, fn, caps), st in zip(SCENES_T, STARTS):
        if st <= T < st + dur:
            t = T - st; fn(d, t)
            cur = None; ct0 = 0; ct1 = dur
            for j, (c0, s) in enumerate(caps):
                if t >= c0: cur, ct0 = s, c0; ct1 = caps[j + 1][0] if j + 1 < len(caps) else dur
            kc = min(ramp(t, ct0, 0.25), 1 - ramp(t, ct1 - 0.25, 0.25))
            caption(d, cur, kc)
            kf = min(ramp(t, 0, 0.35), 1 - ramp(t, dur - 0.35, 0.35))
            if kf < 1: im = Image.blend(Image.new('RGB', (W, H), BG), im, kf)
            break
    ImageDraw.Draw(im).rectangle([0, 0, int(W * T / TOTAL), 5], fill=GREEN)
    return im

def make_audio():
    import wave
    sr = 22050; mix_ = np.zeros(int((TOTAL + 1) * sr), np.float32)
    for si, ((dur, fn, caps), st) in enumerate(zip(SCENES_T, STARTS)):
        for ci, (c, _) in enumerate(caps):
            w = wave.open(f'vo/{si}_{ci}.wav'); a = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768
            i0 = int((st + c + LEAD) * sr); mix_[i0:i0 + len(a)] += a.astype(np.float32) * 0.85
    tt = np.arange(len(mix_)) / sr; roots = [220.0, 196.0, 174.6, 196.0]; pad = np.zeros_like(mix_)
    for si, st in enumerate(STARTS):
        f0 = roots[si % 4]; i0 = int(st * sr); i1 = int((st + SCENES_T[si][0]) * sr); seg = tt[i0:i1] - st
        env = np.clip(np.minimum(seg / 1.2, (SCENES_T[si][0] - seg) / 1.2), 0, 1)
        for r, g in ((1, 1), (1.25, .6), (1.5, .7), (2, .3)):
            pad[i0:i1] += g * np.sin(2 * np.pi * f0 * r * seg) * env * (0.8 + 0.2 * np.sin(2 * np.pi * 0.2 * seg))
    mix_ += pad / np.abs(pad).max() * 0.045
    mix_ /= max(1.0, np.abs(mix_).max() / 0.95)
    with wave.open('vo/mix.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((mix_ * 32767).astype(np.int16).tobytes())

if __name__ == '__main__':
    cmd = sys.argv[1]
    print('TOTAL', round(TOTAL, 1), [round(s, 1) for s in STARTS])
    if cmd == 'still':
        for T in map(float, sys.argv[3:]):
            frame(T).save(f'{sys.argv[2]}/still_{T:06.1f}.png')
    elif cmd == 'audio': make_audio()
    elif cmd == 'video':
        out = sys.argv[2]; make_audio()
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                              '-i', 'vo/mix.wav', '-c:v', 'libx264', '-preset', 'medium', '-crf', '22', '-pix_fmt', 'yuv420p',
                              '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
        n = int(TOTAL * FPS)
        for i in range(n): p.stdin.write(frame(i / FPS).tobytes())
        p.stdin.close(); p.wait(); print('frames', n, 'seconds', round(TOTAL, 1))
