"""Kho v7 và đội AGV: lối đi, trạm, định tuyến, nhiệm vụ, pin, lỗi.

Hình học (ref/sim/rt.py, registry W0): 12 dãy kệ x0 = 4 + 4.5i, rộng 1.2 m, y = 5…33 m.
  * 11 lối dọc giữa hai dãy kệ, tâm x = 6.85 + 4.5i (rộng 3.3 m), y = 5…33.
  * Lối ngang trước (y = 2.5) và sau (y = 36.5); lối biên x = 2.0 và x = 57.35.
  * Trạm xuất/nhập hàng (dock) sát tường trước y = 1.2 (tường có 3 nút).
  * Trạm sạc sát tường sau y = 38.8.
Xe chạy bên phải làn (lệch 0.45 m khỏi tâm lối), dừng khi có xe khác ngay phía trước cùng làn.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

AISLE_X = [round(6.85 + 4.5 * i, 2) for i in range(11)]
EDGE_X = [2.0, 57.35]
FRONT_Y, BACK_Y = 2.5, 36.5
DOCK_Y, CHG_Y = 1.2, 38.8
DOCK_X = [5.0 + 7.0 * i for i in range(8)]          # 8 dock: 5, 12, …, 54
CHG_X = [21.0 + 2.5 * i for i in range(8)]          # 8 trạm sạc: 21 … 38.5
PICK_Y = (6.5, 31.5)
LANE = 0.45
VMAX, ACC = 1.5, 0.8

ERRORS = [("E101", "Vật cản trên đường đi"), ("E203", "Mất định vị lidar"),
          ("E305", "Quá dòng động cơ bánh trái"), ("E412", "Cảm biến pallet không xác nhận")]


@dataclass
class Loc:
    kind: str           # aisle | dock | chg
    x: float
    y: float

    def exits(self):
        if self.kind == "dock":
            return [FRONT_Y]
        if self.kind == "chg":
            return [BACK_Y]
        return [FRONT_Y, BACK_Y]


def _plen(pts):
    return sum(math.dist(a, b) for a, b in zip(pts[:-1], pts[1:]))


def route(a: Loc, b: Loc):
    """Danh sách điểm (x, y) từ a tới b đi theo lối, ngắn nhất trong các phương án."""
    if a.kind == b.kind == "aisle" and abs(a.x - b.x) < 1e-6:
        return [(a.x, a.y), (b.x, b.y)]
    best = None
    for ya in a.exits():
        for yb in b.exits():
            if ya == yb:
                cand = [[(a.x, a.y), (a.x, ya), (b.x, yb), (b.x, b.y)]]
            else:   # đổi lối ngang qua một lối dọc
                cand = [[(a.x, a.y), (a.x, ya), (cx, ya), (cx, yb), (b.x, yb), (b.x, b.y)]
                        for cx in AISLE_X + EDGE_X]
            for c in cand:
                if best is None or _plen(c) < _plen(best):
                    best = c
    out = [best[0]]
    for p in best[1:]:
        if math.dist(p, out[-1]) > 1e-6:
            out.append(p)
    return out


@dataclass
class AGV:
    i: int
    name: str
    imsi: str
    loc: Loc
    batt: float
    state: str = "IDLE"
    task: str | None = None
    wp: list = field(default_factory=list)       # điểm còn phải đi qua
    x: float = 0.0
    y: float = 0.0
    hd: float = 90.0
    v: float = 0.0
    timer: float = 0.0                           # thời gian còn lại của LOADING/UNLOADING/IDLE/ERROR
    plan: list = field(default_factory=list)     # chuỗi bước còn lại của nhiệm vụ
    err: tuple | None = None
    resume: str | None = None
    online: bool = True
    offline_t: float = 0.0
    blocked_t: float = 0.0
    drain_hist: float = 0.02

    def __post_init__(self):
        self.x, self.y = self.loc.x, self.loc.y

    def pos(self):
        """Vị trí báo cáo: lệch sang phải làn theo hướng đi."""
        h = math.radians(self.hd)
        return self.x + LANE * math.sin(h), self.y - LANE * math.cos(h)


class Fleet:
    def __init__(self, n, imsis, rng: np.random.Generator, err_per_h=1.0, drain=1.0):
        self.rng = rng
        self.err_per_h = err_per_h
        self.drain = drain
        self.task_no = 3000 + int(rng.integers(0, 500))
        self.agvs: list[AGV] = []
        for i in range(n):
            r = rng.random()
            if r < 0.6:
                loc = Loc("aisle", AISLE_X[i % 11], float(rng.uniform(*PICK_Y)))
            else:
                loc = Loc("dock", DOCK_X[i % len(DOCK_X)], DOCK_Y)
            a = AGV(i, f"AGV-{i + 1:02d}", imsis[i], loc, batt=float(rng.uniform(28, 98)))
            a.timer = float(rng.uniform(0, 6))
            a.hd = 90.0 if loc.kind == "dock" else float(rng.choice([90.0, 270.0]))
            self.agvs.append(a)
        self.chg_busy: dict[int, int] = {}

    # ---------- nhiệm vụ ----------
    def _new_task(self, a: AGV):
        if a.batt < 22:
            free = [k for k in range(len(CHG_X)) if k not in self.chg_busy]
            if free:
                k = min(free, key=lambda k: abs(CHG_X[k] - a.x))
                self.chg_busy[k] = a.i
                a.task = f"CHG-{k + 1}"
                a.plan = [("go", Loc("chg", CHG_X[k], CHG_Y)), ("charge", k)]
                return
        self.task_no += 1
        a.task = f"T-{self.task_no}"
        pick = Loc("aisle", float(self.rng.choice(AISLE_X)), round(float(self.rng.uniform(*PICK_Y)), 1))
        dock = Loc("dock", float(self.rng.choice(DOCK_X)), DOCK_Y)
        if self.rng.random() < 0.5:       # xuất: kệ → dock
            a.plan = [("go", pick), ("LOADING", self.rng.uniform(8, 15)), ("go", dock), ("UNLOADING", self.rng.uniform(6, 10))]
        else:                             # nhập: dock → kệ
            a.plan = [("go", dock), ("LOADING", self.rng.uniform(6, 10)), ("go", pick), ("UNLOADING", self.rng.uniform(8, 15))]

    def _next_step(self, a: AGV):
        if not a.plan:
            a.state, a.task, a.timer = "IDLE", None, float(self.rng.uniform(2, 8))
            return
        kind, arg = a.plan.pop(0)
        if kind == "go":
            a.wp = route(a.loc, arg)[1:]
            a.loc = arg
            a.state = "MOVING"
        elif kind == "charge":
            a.state, a.timer = "CHARGING", 0.0
            a.charger = arg
        else:
            a.state, a.timer = kind, float(arg)

    # ---------- cập nhật một bước dt ----------
    def step(self, dt):
        moving_pos = None
        for a in self.agvs:
            if not a.online:
                continue
            self._battery(a, dt)
            if a.state == "ERROR":
                a.timer -= dt; a.v = 0.0
                if a.timer <= 0:
                    a.state, a.err = a.resume or "IDLE", None
                continue
            if a.state == "MOVING":
                if self.err_per_h > 0 and self.rng.random() < self.err_per_h * dt / 3600:
                    self.fault(a, float(self.rng.uniform(15, 45)))
                    continue
                self._move(a, dt, moving_pos)
                if not a.wp:
                    a.v = 0.0
                    self._next_step(a)
            elif a.state == "CHARGING":
                a.v = 0.0
                if a.batt >= 90:
                    self.chg_busy.pop(getattr(a, "charger", -1), None)
                    a.plan = []
                    self._next_step(a)
            else:
                a.v = 0.0
                a.timer -= dt
                if a.timer <= 0:
                    if a.state == "IDLE":
                        self._new_task(a)
                    self._next_step(a)

    def fault(self, a: AGV, dur_s, code=None):
        e = next((e for e in ERRORS if e[0] == code), None) or ERRORS[int(self.rng.integers(len(ERRORS)))]
        a.resume = a.state if a.state != "ERROR" else a.resume
        a.state, a.err, a.timer, a.v = "ERROR", e, dur_s, 0.0

    def _battery(self, a: AGV, dt):
        if a.state == "CHARGING":
            a.batt = min(100.0, a.batt + 0.25 * dt * self.drain)
            return
        rate = {"MOVING": 0.03, "LOADING": 0.02, "UNLOADING": 0.02}.get(a.state, 0.004) * self.drain  # %/s
        a.batt = max(0.0, a.batt - rate * dt)
        a.drain_hist = 0.98 * a.drain_hist + 0.02 * rate

    def _move(self, a: AGV, dt, others):
        tx, ty = a.wp[0]
        dx, dy = tx - a.x, ty - a.y
        d = math.hypot(dx, dy)
        if d < 1e-6:
            a.wp.pop(0); return
        a.hd = math.degrees(math.atan2(dy, dx)) % 360
        # chậm lại trước góc rẽ / điểm dừng
        vt = min(VMAX, math.sqrt(2 * ACC * d) + 0.3)
        if self._blocked(a, others):
            a.blocked_t += dt
            if a.blocked_t < 4.0:
                a.v = 0.0
                return
        else:
            a.blocked_t = 0.0
        a.v = min(vt, a.v + ACC * dt) if a.v < vt else vt
        s = a.v * dt
        if s >= d:
            a.x, a.y = tx, ty
            a.wp.pop(0)
        else:
            a.x += dx / d * s; a.y += dy / d * s

    def _blocked(self, a: AGV, others):
        h = math.radians(a.hd); ux, uy = math.cos(h), math.sin(h)
        ax, ay = a.pos()
        for b in self.agvs:
            if b is a or not b.online:
                continue
            bx, by = b.pos()
            rx, ry = bx - ax, by - ay
            ahead = rx * ux + ry * uy
            lat = abs(-rx * uy + ry * ux)
            same_lane = abs(((b.hd - a.hd + 180) % 360) - 180) < 30 or b.v == 0
            if 0 < ahead < 1.8 and lat < 0.5 and same_lane:
                return True
        return False
