"""Lớp vô tuyến: chọn nút + beam theo slot, nhiễu liên nút, SINR → CQI/MCS → throughput, RTT.

Mô hình giống `mc_sync` (AisleBeam đồng bộ) và `mc_omni` (cell trần) trong ref/sim/sim5.py:
  * Mỗi nút phục vụ round-robin các AGV có (nút, beam) tốt nhất thuộc về nó; mỗi slot đúng một xe,
    beam = beam tốt nhất của xe đó. Tỉ lệ slot của beam b ở nút j = số xe của j dùng beam b / n_j.
  * Nhiễu lên xe i từ nút j ≠ nút phục vụ = Σ_b share_jb · P_jb(i), tức trung bình theo slot (giống v7).
  * Throughput = rate(SINR) / n_j (chia đều slot).
Thêm so với v7: fading chậm AR(1), nút mất lịch (FALLBACK_RR quay vòng 8 beam), attach + RNTI + handover
có trễ cho cell trần, CQI/MCS/BLER/RTT để có đủ trường cho bản tin W0.
"""
from __future__ import annotations

import numpy as np

from .channel import BEAM_DEG, N_SC, NOISE_UL_DBM, Channel, rate_mbps

# Ngưỡng SINR (dB) cho CQI 1..15, bảng CQI 64QAM (BLER 10 %), xấp xỉ
CQI_TH = np.array([-6.7, -4.7, -2.3, 0.2, 2.4, 4.3, 5.9, 8.1, 10.3, 11.7, 14.1, 16.3, 18.7, 21.0, 22.7])
CQI_TO_MCS = np.array([0, 0, 2, 4, 6, 8, 11, 13, 15, 18, 20, 22, 24, 26, 27, 28])


def cqi_of(sinr_db):
    return np.searchsorted(CQI_TH, np.asarray(sinr_db), side="right")


def _db(x):
    return 10 * np.log10(np.maximum(x, 1e-30))


def aisle_beam(ch: Channel, g, active, fb_beam, fade_db=None):
    """AisleBeam đồng bộ (gốc wh1). g: chỉ số lưới mỗi xe; active: xe đang gắn mạng;
    fb_beam: (J,) int, -1 = nút theo lịch gNB; ≥ 0 = nút mất lịch, đang ở FALLBACK_RR và khoá
    beam này trong giây hiện tại (quay vòng theo PPS), mọi xe của nút đó nhận beam này.
    Trả dict mảng theo xe (xe không active có NaN / -1)."""
    n = len(g)
    B = ch.beam[:, :, g]                                    # (J, 8, n)
    J = B.shape[0]
    out = dict(node=np.full(n, -1), beam=np.full(n, -1), sinr=np.full(n, np.nan), rate=np.zeros(n),
               s_mw=np.full(n, np.nan), nsrv=np.zeros(n, int), share=np.zeros((J, 8)), load=np.zeros(J, int))
    a = np.where(active)[0]
    if len(a) == 0:
        return out
    Ba = B[:, :, a]
    best = Ba.max(1)                                        # (J, na) SSB tốt nhất mỗi nút
    srv = best.argmax(0)
    bidx = Ba[srv, :, np.arange(len(a))].argmax(1)
    nj = np.bincount(srv, minlength=J)
    share = np.zeros((J, 8))
    for j in range(J):
        if nj[j] == 0:
            continue
        if fb_beam[j] >= 0:
            share[j, fb_beam[j]] = 1.0
        else:
            share[j] = np.bincount(bidx[srv == j], minlength=8) / nj[j]
    fb = np.asarray(fb_beam)[srv]
    bidx = np.where(fb >= 0, fb, bidx)
    S = Ba[srv, bidx, np.arange(len(a))]
    if fade_db is not None:
        S = S * 10 ** (fade_db[a] / 10)
    I = np.zeros(len(a))
    for j in range(J):
        if nj[j] == 0:
            continue
        Ij = (share[j][:, None] * Ba[j]).sum(0)
        I += np.where(srv != j, Ij, 0)
    sinr = _db(S / (I + ch.noise_mw))
    out["node"][a] = srv
    out["beam"][a] = bidx
    out["sinr"][a] = sinr
    out["rate"][a] = rate_mbps(sinr) / nj[srv]
    out["s_mw"][a] = S
    out["nsrv"][a] = nj[srv]
    out["share"] = share
    out["load"] = nj
    return out


def bare_cells(ch: Channel, g, active, attached=None, fade_db=None):
    """3 cell trần omni, tái sử dụng tần số 1 (gốc wh1-bare). attached: cell đang gắn của mỗi xe
    (-1 = để argmax). Cell có ít nhất 1 xe thì phát full buffer và gây nhiễu."""
    n = len(g)
    O = ch.omni[:, g]                                        # (C, n)
    C = O.shape[0]
    out = dict(cell=np.full(n, -1), sinr=np.full(n, np.nan), rate=np.zeros(n), s_mw=np.full(n, np.nan),
               nsrv=np.zeros(n, int), best=O.argmax(0), best_mw=O.max(0), load=np.zeros(C, int))
    a = np.where(active)[0]
    if len(a) == 0:
        return out
    srv = O[:, a].argmax(0) if attached is None else np.where(attached[a] >= 0, attached[a], O[:, a].argmax(0))
    nj = np.bincount(srv, minlength=C)
    S = O[srv, a]
    if fade_db is not None:
        S = S * 10 ** (fade_db[a] / 10)
    I = (O[:, a] * (nj > 0)[:, None]).sum(0) - O[srv, a]
    sinr = _db(S / (I + ch.noise_mw))
    out["cell"][a] = srv
    out["sinr"][a] = sinr
    out["rate"][a] = rate_mbps(sinr) / nj[srv]
    out["s_mw"][a] = S
    out["nsrv"][a] = nj[srv]
    out["load"] = nj
    return out


def derived(site, s_mw, sinr, nsrv, moving, rng, pt_ul_minus_dl):
    """Từ S, SINR, số xe chia cell → rsrp, rsrq, cqi, mcs, bler, ul, rtt (một xe)."""
    s_dbm = float(_db(s_mw))
    rsrp = s_dbm - 10 * np.log10(N_SC)
    lin = 10 ** (sinr / 10)
    rsrq = float(np.clip(-10.8 + 10 * np.log10(lin / (1 + lin)), -30, -3))
    cqi = int(cqi_of(sinr))
    mcs = int(CQI_TO_MCS[cqi])
    bler = float(np.clip(0.08 + 0.02 * rng.standard_normal() + (0.25 if cqi <= 1 else 0.0), 0, 1))
    snr_ul = s_dbm + pt_ul_minus_dl - NOISE_UL_DBM[site]
    ul_cap = float(rate_mbps(snr_ul)) * 0.2 / max(nsrv, 1)     # ~20 MHz phần UL của khung TDD
    ul = min(1.6 if moving else 0.2, ul_cap) * (1 + 0.05 * rng.standard_normal())
    # RTT: chờ tới lượt RR (n_j × 0.5 ms), HARQ retx khi SINR thấp, đuôi dài khi gần mất kết nối
    p50 = 5.0 + 0.25 * nsrv + 8 * bler + 0.5 * abs(rng.standard_normal())
    p99 = p50 + 0.5 * nsrv + 8.0 + 12 * max(0.0, (2.0 - sinr) / 3) ** 2 + 2 * abs(rng.standard_normal())
    loss = float(np.clip(0.002 + 0.1 * max(0.0, -2.0 - sinr) / 3, 0, 1))
    return dict(rsrp=round(float(np.clip(rsrp, -160, -1)), 1), rsrq=round(rsrq, 1), cqi=cqi, mcs=mcs,
                bler=round(bler, 3), ul=round(max(ul, 0.0), 2), pusch_snr=round(float(np.clip(snr_ul, -30, 60)), 1),
                p50=round(p50, 1), p99=round(p99, 1), loss=round(loss, 3))


def beam_deg(b):
    return BEAM_DEG[b] if b >= 0 else None


class Fading:
    """Fading chậm/shadowing AR(1), σ dB, thời gian tương quan tau_s."""

    def __init__(self, n, sigma_db, tau_s, rng):
        self.sigma, self.tau, self.rng = sigma_db, tau_s, rng
        self.x = rng.standard_normal(n) * sigma_db

    def step(self, dt):
        if self.sigma <= 0:
            return np.zeros_like(self.x)
        r = np.exp(-dt / self.tau)
        self.x = r * self.x + np.sqrt(1 - r * r) * self.sigma * self.rng.standard_normal(len(self.x))
        return self.x
