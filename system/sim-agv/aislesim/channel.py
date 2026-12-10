"""Mô hình kênh: bản đồ công suất thu theo lưới 0.5 m, lấy từ ray tracing v7 (ref/sim/rt.py).

Hai kịch bản dùng chung một bộ dò tia:
  * AisleBeam (gốc wh1): 3 nút trên tường y = 0.3 m, z = 9.5 m, x = 11.35 / 29.35 / 47.35 m,
    mảng 8×2 sau Butler 8×8, chúc 25°, 8 beam cố định. Mỗi (nút, beam) một bản đồ.
  * Cell trần (gốc wh1-bare): 3 small cell omni gắn trần (x như trên, y = 19 m, z = 9.5 m).

Hàm gain, suy hao phản xạ/xuyên kệ, nhiễu nền giống ref/sim/ana.py + sim7.py, khác ở hai chỗ
cấu hình được: suy hao mạch (mặc định 6 dB, board FR4) và taper biên độ (mặc định phương án B).
Bản đồ lưu ở mW tuyến tính, shape (node, beam, ny*nx) hoặc (cell, ny*nx).
"""
from __future__ import annotations

import hashlib
import json
import sys
import warnings
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
REF_SIM = REPO / "ref" / "sim"

C0 = 3e8
F0 = 3.8e9
LAM = C0 / F0
K = 2 * np.pi / LAM
DH, DV, NC = 37.5e-3, 45e-3, 8
L_RACKREF, L_FLOOR = 6.0, 8.0          # dB mỗi lần phản xạ trên mặt kệ / sàn (rt.py)
BW_MHZ = 100.0
NOISE_DL_DBM = -174 + 10 * np.log10(BW_MHZ * 1e6) + 9      # NF UE 9 dB (sim7.py)
NOISE_UL_DBM = {"wh1": -174 + 73 + 9.5, "wh1-bare": -174 + 73 + 5}   # sim7.py: nút có SP8T/Butler trước LNA
N_SC = 273 * 12                                             # 100 MHz, SCS 30 kHz → RSRP = P/3276
GRID = 0.5
W, D = 60.0, 40.0
NX, NY = int(W / GRID), int(D / GRID)

TAPERS = {
    "uniform": [1.0] * 8,                                   # v7 (report7)
    "B": [0.8, 0.8, 1, 1, 1, 1, 0.8, 0.8],                  # π-pad −1.9 dB cột 1, 2, 7, 8 (Ben chọn 10/12)
}


@dataclass
class ChannelConfig:
    node_x: tuple = (11.35, 29.35, 47.35)
    node_y: float = 0.3
    node_z: float = 9.5
    tilt_deg: float = 25.0
    ceil_y: float = 19.0
    pt_dbm: float = 20.0          # công suất phát DL mỗi nút/cell (sim7.py)
    pt_ul_dbm: float = 23.0       # UE
    loss_db: float = 6.0          # suy hao mạch Butler + SP8T + π-pad + feed. FR4: ~6 dB (v7 Rogers: 4.5 dB, đều)
    taper: str = "B"
    lp_db: float = 12.0           # suy hao xuyên một dãy kệ (v7 dùng 12 dB làm số chính)
    cache_dir: str = str(HERE.parent / ".cache")

    def key(self) -> str:
        d = asdict(self); d.pop("cache_dir")
        rt_src = (REF_SIM / "rt.py").read_bytes()
        return hashlib.sha1((json.dumps(d, sort_keys=True) + hashlib.sha1(rt_src).hexdigest()).encode()).hexdigest()[:12]


# ---------- hình học anten (giống ana.py) ----------
def fspl(L):
    return 20 * np.log10(4 * np.pi * L / LAM)


def frame(az, tilt):
    a, t = np.radians(az), np.radians(tilt)
    n = np.array([np.cos(a) * np.cos(t), np.sin(a) * np.cos(t), -np.sin(t)])
    h = np.array([-np.sin(a), np.cos(a), 0.0])
    v = np.cross(n, h)
    return n, h, v


def local(d, fr):
    n, h, v = fr
    xl, yl, zl = d @ n, d @ h, d @ v
    return np.degrees(np.arctan2(yl, xl)), np.degrees(np.arcsin(np.clip(zl, -1, 1))), yl, zl


def g_ceil(d):
    el = np.degrees(np.arcsin(np.clip(-d[:, 2], -1, 1)))
    return 5 - np.minimum(12 * ((el - 45) / 60) ** 2, 20)


def g_arr(d, fr, sin_s, w):
    """Gain mảng 8×2 (dBi). w = taper biên độ; chuẩn hoá theo Σw² để chỉ giữ dạng búp,
    suy hao điện trở của π-pad đã nằm trong loss_db."""
    ph, th, yl, zl = local(d, fr)
    ge = 6 - np.minimum(12 * (ph / 70) ** 2 + 12 * (th / 70) ** 2, 25)
    m = np.arange(NC)
    psi = -K * DH * m * sin_s
    AFh = np.abs((w * np.exp(1j * (K * DH * np.outer(yl, m) + psi))).sum(1)) ** 2 / np.sum(w ** 2)
    AFv = np.abs(1 + np.exp(1j * K * DV * zl)) ** 2 / 2
    return ge + 10 * np.log10(AFh + 1e-9) + 10 * np.log10(AFv + 1e-9)


# Butler 8×8: sin θ = ±(2i−1)π/(8 k d). Hệ toạ độ local h = −x khi az = 90°, nên sin_s > 0 lái về −x.
# beam_deg (W0) dương theo chiều kim đồng hồ nhìn từ trên = về +x ⇒ beam_deg = −asin(sin_s).
_BT = np.array([s * (2 * i - 1) * np.pi / 8 / (K * DH) for i in (1, 2, 3, 4) for s in (1, -1)])
BEAM_SIN = _BT[np.argsort(-np.degrees(np.arcsin(_BT)))]          # theo beam_idx 0..7 (góc tăng dần)
BEAM_DEG = [round(float(-np.degrees(np.arcsin(s))), 1) for s in BEAM_SIN]


@dataclass
class Channel:
    cfg: ChannelConfig
    beam: np.ndarray           # (3 nút, 8 beam, NY*NX) mW, DL, đã trừ loss_db
    omni: np.ndarray           # (3 cell, NY*NX) mW, DL
    inrack: np.ndarray         # (NY*NX,) bool
    noise_mw: float = field(default=10 ** (NOISE_DL_DBM / 10))

    @staticmethod
    def idx(x, y):
        ix = np.clip((np.asarray(x) / GRID).astype(int), 0, NX - 1)
        iy = np.clip((np.asarray(y) / GRID).astype(int), 0, NY - 1)
        return iy * NX + ix


def _pmap(paths, gainfn, pt, lp, npts):
    tot = np.zeros(npts)
    for p in paths:
        v = p["valid"]
        if not v.any():
            continue
        loss = fspl(p["L"][v]) + p["nrk"] * L_RACKREF + p["nfl"] * L_FLOOR + p["pen"][v] * lp
        tot[v] += 10 ** ((pt + gainfn(p["dir"][v]) - loss) / 10)
    return tot


def _import_rt():
    if str(REF_SIM) not in sys.path:
        sys.path.insert(0, str(REF_SIM))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        import rt  # noqa: E402  (ref/sim/rt.py: hình học kho v7 + dò tia ảnh gương)
    return rt


def build(cfg: ChannelConfig, verbose=True) -> Channel:
    rt = _import_rt()
    assert rt.P.shape[0] == NX * NY, "lưới rt.py khác 0.5 m × 60×40 m"
    w = np.array(TAPERS[cfg.taper], float)
    fr = frame(90, cfg.tilt_deg)
    beam, omni = [], []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for x in cfg.node_x:
            if verbose:
                print(f"[channel] dò tia nút x={x}", file=sys.stderr, flush=True)
            paths = rt.trace((x, cfg.node_y, cfg.node_z))
            beam.append(np.stack([_pmap(paths, lambda d, s=s: g_arr(d, fr, s, w), cfg.pt_dbm - cfg.loss_db,
                                        cfg.lp_db, len(rt.P)) for s in BEAM_SIN]))
            paths = rt.trace((x, cfg.ceil_y, cfg.node_z))
            omni.append(_pmap(paths, g_ceil, cfg.pt_dbm, cfg.lp_db, len(rt.P)))
    return Channel(cfg, np.stack(beam), np.stack(omni), rt.inrack.copy())


def load(cfg: ChannelConfig | None = None, verbose=True) -> Channel:
    """Nạp bản đồ từ cache (.cache/channel-<key>.npz), chưa có thì dò tia (~10 s) rồi lưu."""
    cfg = cfg or ChannelConfig()
    path = Path(cfg.cache_dir) / f"channel-{cfg.key()}.npz"
    if path.exists():
        z = np.load(path)
        return Channel(cfg, z["beam"], z["omni"], z["inrack"])
    ch = build(cfg, verbose)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, beam=ch.beam.astype(np.float64), omni=ch.omni, inrack=ch.inrack)
    if verbose:
        print(f"[channel] lưu {path}", file=sys.stderr, flush=True)
    return ch


def rate_mbps(sinr_db):
    """Thông lượng DL toàn băng (Mbps) theo SINR, công thức v7: 0.6·log2(1+SINR), trần 5.5 b/s/Hz, 100 MHz, 75 %."""
    return np.minimum(0.6 * np.log2(1 + 10 ** (np.asarray(sinr_db) / 10)), 5.5) * 100 * 0.75
