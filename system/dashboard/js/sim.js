/* AisleBeam dashboard – bộ giả lập demo chạy ngay trong trình duyệt.
 *
 * Mục đích: dashboard có dữ liệu để xem/quay video khi chưa có broker (W4/W5).
 * Đây KHÔNG phải giả lập chính thức (W4); mô hình kênh rút gọn từ ref/sim/sim7.py:
 * chỉ tia trực tiếp, FSPL + suy hao xuyên kệ, pattern Butler 8 beam (frame 90°, chúc 25°),
 * small cell trần g_ceil ở (x, 19, 9.5). Mọi bản tin có "sim": true và đúng schema W0
 * (tools/check-sim.mjs kiểm bằng contracts/contract.py).
 *
 * Sinh song song hai gốc topic: {site} (AisleBeam, đồng bộ beam) và {site}-bare (3 cell trần),
 * cùng vị trí xe, khác vô tuyến.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.AisleSim = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const C = 3e8, F = 3.8e9, LAM = C / F, K = 2 * Math.PI / LAM;
  const DH = 37.5e-3, DV = 45e-3, NC = 8;
  const PT = 20, LOSS_AB = 6.0;            // dBm; suy hao mạch FR4 (chốt 10/12)
  const NOISE = Math.pow(10, (-174 + 80 + 9) / 10); // mW, 100 MHz, NF 9
  const L_RACK = 10;                        // dB mỗi dãy kệ tia đi xuyên (v7 dùng 12 kèm phản xạ)
  // Bù vì chỉ tính tia trực tiếp: chỉnh để 30 xe cho SINR 5% ≈ 7.6 dB, DL 5% ≈ 11.8 Mbps (AisleBeam)
  // và DL 5% ≈ 4.2 Mbps (3 cell trần) như báo cáo v7. W4 thay bằng ray tracing thật.
  const CAL = { ab: 3.0, bare: 1.0 };
  const BEAM_DEG = [-67.1, -41.1, -23.2, -7.6, 7.6, 23.2, 41.1, 67.1];
  // sin của 8 beam Butler theo góc tăng dần (beam_idx 0..7)
  const BT_SIN = BEAM_DEG.map(d => Math.sin(d * Math.PI / 180));

  const db = x => 10 * Math.log10(x);
  const lin = x => Math.pow(10, x / 10);
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const r1 = v => Math.round(v * 10) / 10;

  function mulberry32(a) {
    return function () {
      a |= 0; a = a + 0x6D2B79F5 | 0;
      let t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }

  // ---------- mô hình kênh ----------
  function frame(azDeg, tiltDeg) {
    const a = azDeg * Math.PI / 180, t = tiltDeg * Math.PI / 180;
    const n = [Math.cos(a) * Math.cos(t), Math.sin(a) * Math.cos(t), -Math.sin(t)];
    const h = [-Math.sin(a), Math.cos(a), 0];
    const v = [n[1] * h[2] - n[2] * h[1], n[2] * h[0] - n[0] * h[2], n[0] * h[1] - n[1] * h[0]];
    return { n, h, v };
  }
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

  // Gain mảng 2×8 (dBi) theo hướng đơn vị d trong hệ kho, beam có sin_s.
  function gArray(d, fr, sinS) {
    const xl = dot(d, fr.n), yl = dot(d, fr.h), zl = dot(d, fr.v);
    const ph = Math.atan2(yl, xl) * 180 / Math.PI;
    const th = Math.asin(clamp(zl, -1, 1)) * 180 / Math.PI;
    const ge = 6 - Math.min(12 * (ph / 70) ** 2 + 12 * (th / 70) ** 2, 25);
    let re = 0, im = 0;
    for (let m = 0; m < NC; m++) { const p = K * DH * m * (yl - sinS); re += Math.cos(p); im += Math.sin(p); }
    const afh = (re * re + im * im) / NC;
    const pv = K * DV * zl;
    const afv = ((1 + Math.cos(pv)) ** 2 + Math.sin(pv) ** 2) / 2;
    return ge + db(afh + 1e-9) + db(afv + 1e-9);
  }
  function gCeil(d) {
    const el = Math.asin(clamp(-d[2], -1, 1)) * 180 / Math.PI;
    return 5 - Math.min(12 * ((el - 45) / 60) ** 2, 20);
  }
  const fspl = L => 20 * Math.log10(4 * Math.PI * L / LAM);

  // Số dãy kệ đoạn thẳng 2D (x0,y0)→(x1,y1) cắt qua (kệ cao ~8 m, coi như chắn hết).
  function racksCrossed(racks, x0, y0, x1, y1) {
    let n = 0;
    for (const [ax, ay, bx, by] of racks) {
      // Liang–Barsky: đoạn có đi qua hình chữ nhật không
      let t0 = 0, t1 = 1; const dx = x1 - x0, dy = y1 - y0;
      const p = [-dx, dx, -dy, dy], q = [x0 - ax, bx - x0, y0 - ay, by - y0];
      let hit = true;
      for (let i = 0; i < 4; i++) {
        if (p[i] === 0) { if (q[i] < 0) { hit = false; break; } }
        else { const r = q[i] / p[i]; if (p[i] < 0) t0 = Math.max(t0, r); else t1 = Math.min(t1, r); if (t0 > t1) { hit = false; break; } }
      }
      if (hit) n++;
    }
    return n;
  }

  function pathLoss(tx, x, y, racks) {
    const dx = x - tx[0], dy = y - tx[1], dz = 1.0 - tx[2];
    const L = Math.hypot(dx, dy, dz);
    const d = [dx / L, dy / L, dz / L];
    return { d, loss: fspl(L) + Math.min(racksCrossed(racks, tx[0], tx[1], x, y), 2) * L_RACK };
  }

  // ---------- bản đồ đường đi ----------
  function buildLanes(map) {
    const racks = map.racks.slice().sort((a, b) => a[0] - b[0]);
    const xs = [];
    xs.push((0 + racks[0][0]) / 2);
    for (let i = 0; i + 1 < racks.length; i++) xs.push((racks[i][2] + racks[i + 1][0]) / 2);
    xs.push((racks[racks.length - 1][2] + map.w) / 2);
    const yLo = Math.min(...racks.map(r => r[1])), yHi = Math.max(...racks.map(r => r[3]));
    return { xs, yFront: yLo / 2, yBack: (yHi + map.d) / 2, yLo, yHi };
  }

  // ---------- giả lập ----------
  function Sim(registry, opts) {
    opts = opts || {};
    this.reg = registry;
    this.site = registry.site || 'wh1';
    this.rand = mulberry32(opts.seed || 2026);
    this.lanes = buildLanes(registry.map);
    this.racks = registry.map.racks;
    this.nodes = registry.nodes.map(n => ({ ...n, fr: frame(n.az_deg, n.tilt_deg), tx: [n.x, n.y, n.z], miss_total: 0, uptime: 0, cur: 0 }));
    this.ceil = registry.nodes.map(n => [n.x, 19, 9.5]);
    this.t = opts.t0 || Date.now();
    this.tick = 0;
    this.listeners = [];
    this.samples = { ab: [], bare: [] };     // [t, dl] để tính KPI 5% trong 10 s
    this.alarmState = {};                    // key -> {since, raised, id}
    this.events = [];                        // sự kiện kịch bản (mất xe, lệch sync)
    const R = this.rand;
    this.agvs = registry.agvs.map((a, i) => {
      const x = this.lanes.xs[i % this.lanes.xs.length];
      const y = this.lanes.yLo + R() * (this.lanes.yHi - this.lanes.yLo);
      return {
        agv: a.agv, imsi: a.imsi, rnti: 17920 + i * 7 + 1,
        x, y, hd: 90, v: 0, path: [], state: 'IDLE', wait: R() * 4,
        batt: 35 + R() * 60, task: null, taskN: 3000 + Math.floor(R() * 900),
        fade: { ab: 0, bare: 0 }, lost: 0, drag: null, block: 0, blockDb: 0,
        sp: 1.2 + R() * 0.6, lane: (R() - 0.5) * 1.6,  // tốc độ và làn lệch riêng để xe không chồng lên nhau
      };
    });
  }

  Sim.prototype.on = function (fn) { this.listeners.push(fn); };
  Sim.prototype.emit = function (topic, payload) { for (const fn of this.listeners) fn(topic, payload); };
  Sim.prototype.iso = function () { return new Date(this.t).toISOString().replace(/(\.\d{3})\d*Z$/, '$1Z'); };

  // Lập đường đi theo lối: ra lối ngang gần nhất → chạy dọc tường → vào lối đích.
  Sim.prototype.planTo = function (a, tx, ty) {
    const L = this.lanes;
    const inAisle = y => y > L.yLo && y < L.yHi;
    const cross = ((Math.abs(a.y - L.yFront) + Math.abs(ty - L.yFront)) <= (Math.abs(a.y - L.yBack) + Math.abs(ty - L.yBack)) ? L.yFront : L.yBack) + (a.lane || 0);
    const p = [];
    const sameLane = Math.abs(a.x - tx) < 0.2;
    if (!sameLane || !inAisle(ty)) {
      if (inAisle(a.y) || Math.abs(a.y - cross) > 0.1) p.push([a.x, cross]);
      p.push([tx, cross]);
    }
    p.push([tx, ty]);
    a.path = p;
  };

  Sim.prototype.newTask = function (a) {
    const R = this.rand, L = this.lanes;
    if (a.batt < 22) {                       // về sạc ở lối ngang phía sau
      a.task = null; a.goal = 'CHARGE';
      this.planTo(a, L.xs[Math.floor(R() * L.xs.length)], L.yBack + 1.5);
      return;
    }
    a.taskN++; a.task = 'T-' + a.taskN; a.goal = R() < 0.5 ? 'LOADING' : 'UNLOADING';
    const x = L.xs[Math.floor(R() * L.xs.length)];
    const y = L.yLo + 1 + R() * (L.yHi - L.yLo - 2);
    this.planTo(a, x, y);
  };

  Sim.prototype.moveAgv = function (a, dt) {
    if (a.lost > 0) { a.lost -= dt; return; }
    if (a.drag) { a.x = a.drag[0]; a.y = a.drag[1]; a.v = 0; a.state = 'IDLE'; return; }
    if (a.state === 'CHARGING') {
      a.batt = Math.min(100, a.batt + dt * 0.8);
      if (a.batt > 90) { a.state = 'IDLE'; a.wait = 1; }
      return;
    }
    if (a.path.length === 0) {
      if (a.wait > 0) { a.wait -= dt; a.v = 0; return; }
      if (a.state === 'MOVING') {
        if (a.goal === 'CHARGE') { a.state = 'CHARGING'; a.v = 0; return; }
        a.state = a.goal; a.wait = 3 + this.rand() * 5; a.v = 0; return;
      }
      this.newTask(a); a.state = 'MOVING';
    }
    const [tx, ty] = a.path[0];
    const dx = tx - a.x, dy = ty - a.y, d = Math.hypot(dx, dy);
    const sp = a.sp || 1.6;
    if (d <= sp * dt) { a.x = tx; a.y = ty; a.path.shift(); }
    else { a.x += dx / d * sp * dt; a.y += dy / d * sp * dt; a.hd = ((Math.atan2(dy, dx) * 180 / Math.PI) + 360) % 360; }
    a.v = sp; a.state = 'MOVING';
    a.batt = Math.max(3, a.batt - dt * 0.012);
  };

  const rate = s => Math.min(0.6 * Math.log2(1 + lin(s)), 5.5) * 100 * 0.75; // Mbps cả cell (sim7.rate)

  // Tính vô tuyến cả đội cho một gốc. Trả về mảng {sinr, rsrp, node, beam, dl}.
  Sim.prototype.radio = function (bare) {
    const R = this.rand, A = this.agvs, out = [];
    if (!bare) {
      // mỗi xe chọn (nút, beam) tốt nhất
      const P = A.map(a => this.nodes.map(n => {
        const { d, loss } = pathLoss(n.tx, a.x, a.y, this.racks);
        return BT_SIN.map(s => PT - LOSS_AB + gArray(d, n.fr, s) - loss);
      }));
      const srv = P.map(pn => { let bi = 0, bj = 0, bv = -1e9; pn.forEach((row, j) => row.forEach((v, b) => { if (v > bv) { bv = v; bj = j; bi = b; } })); return { j: bj, b: bi, p: bv }; });
      const load = this.nodes.map((_, j) => srv.filter(s => s.j === j).length || 1);
      A.forEach((a, i) => {
        // nhiễu: mỗi nút khác bật beam của một xe nó đang phục vụ (đồng bộ theo slot → ngẫu nhiên)
        let I = 0;
        this.nodes.forEach((n, j) => {
          if (j === srv[i].j) return;
          const mine = srv.map((s, k) => s.j === j ? k : -1).filter(k => k >= 0);
          if (!mine.length) return;
          let acc = 0;
          for (let r = 0; r < 4; r++) acc += lin(P[i][j][srv[mine[Math.floor(R() * mine.length)]].b]);
          I += acc / 4;
        });
        const s = lin(srv[i].p);
        const sinr = db(s / (I + NOISE));
        out.push({ sinr, rsrp: srv[i].p - db(273 * 12), node: this.nodes[srv[i].j].id, beam: srv[i].b, load: load[srv[i].j] });
      });
    } else {
      const M = A.map(a => this.ceil.map(c => { const { d, loss } = pathLoss(c, a.x, a.y, this.racks); return PT + gCeil(d) - loss; }));
      const srv = M.map(m => m.indexOf(Math.max(...m)));
      const load = this.ceil.map((_, j) => srv.filter(s => s === j).length || 1);
      A.forEach((a, i) => {
        const S = lin(M[i][srv[i]]);
        const I = M[i].reduce((acc, v, j) => j === srv[i] ? acc : acc + lin(v), 0);
        const sinr = db(S / (I + NOISE));
        out.push({ sinr, rsrp: M[i][srv[i]] - db(273 * 12), node: null, beam: null, load: load[srv[i]] });
      });
    }
    return out;
  };

  // CQI/MCS gần đúng theo SINR (bảng 38.214 rút gọn)
  const rttP99Of = s => (8 + 6 * Math.max(0, 8 - s) / 8) * (1.8 + Math.max(0, 6 - s) * 0.25);
  const cqiOf = s => clamp(Math.round((s + 6) / 2), 1, 15);
  const mcsOf = s => clamp(Math.round((s + 4) * 1.15), 0, 27);
  const pct = (arr, p) => { if (!arr.length) return null; const a = arr.slice().sort((x, y) => x - y); return a[Math.min(a.length - 1, Math.floor(p / 100 * a.length))]; };

  Sim.prototype.alarm = function (site, key, type, cond, clearCond, holdS, sev, target, value, thr, msg, pos) {
    const st = this.alarmState[site + key] || (this.alarmState[site + key] = { since: null, raised: false, id: null });
    if (!st.raised) {
      if (cond) {
        if (st.since == null) st.since = this.t;
        if ((this.t - st.since) / 1000 >= holdS) {
          st.raised = true;
          st.id = `${type}:${target.id}:${this.iso().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z')}`;
          this.emit(`${site}/alarm`, { v: 1, t: this.iso(), sim: true, id: st.id, type, state: 'RAISED', severity: sev, target, value: value == null ? null : r1(value), threshold: thr, ...(pos ? { pos } : {}), msg });
        }
      } else st.since = null;
    } else if (clearCond) {
      st.raised = false; st.since = null;
      this.emit(`${site}/alarm`, { v: 1, t: this.iso(), sim: true, id: st.id, type, state: 'CLEARED', severity: sev, target, value: value == null ? null : r1(value), threshold: thr, msg: msg + ' (đã hết)' });
    }
    return st.raised;
  };

  // Một bước 0.5 s: di chuyển, phát fused (2 Hz); mỗi 1 s phát node status + kpi.
  Sim.prototype.step = function () {
    const dt = 0.5;
    this.t += dt * 1000; this.tick++;
    for (const a of this.agvs) { this.moveAgv(a, dt); if (a.block > 0) a.block -= dt; }
    const sec = this.tick % 2 === 0;
    const sites = [[this.site, false, 'ab'], [this.site + '-bare', true, 'bare']];
    const shared = {};
    for (const [site, bare, k] of sites) {
      const rad = this.radio(bare);
      this.agvs.forEach((a, i) => {
        const r = rad[i];
        a.fade[k] = 0.7 * a.fade[k] + 0.3 * (this.rand() - 0.5) * 4; // fading chậm ±~2 dB
        const sinr = clamp(r.sinr + a.fade[k] + CAL[k] - (a.block > 0 ? a.blockDb : 0), -10, 40);
        const dl = rate(sinr) / r.load;
        const ul = Math.max(0, Math.min(dl * 0.4, 12) * (0.9 + 0.2 * this.rand()));
        const offline = a.lost > 0;
        a.rtt = a.rtt || { ab: null, bare: null };
        const p99raw = rttP99Of(sinr) + this.rand() * 4;
        const p99 = a.rtt[k] == null ? p99raw : 0.8 * a.rtt[k] + 0.2 * p99raw; a.rtt[k] = p99;
        const p50 = 7 + 6 * Math.max(0, 8 - sinr) / 8 + this.rand() * 2;
        if (!offline) this.samples[k].push([this.t, dl, a.agv]);
        const alarms = [];
        const tgt = { kind: 'agv', id: a.agv };
        const pos = { x: r1(a.x), y: r1(a.y) };
        if (this.alarm(site, 'S' + a.agv, 'LOW_SINR', !offline && sinr < 3, sinr >= 4, 2, 'warn', tgt, sinr, 3, `${a.agv} SINR ${r1(sinr)} dB < 3 dB quá 2 s`, pos)) alarms.push('LOW_SINR');
        const mine = this.samples[k].filter(s => s[2] === a.agv && s[0] > this.t - 10000).map(s => s[1]);
        const p5 = pct(mine, 5);
        if (this.alarm(site, 'D' + a.agv, 'KPI_DL', !offline && mine.length >= 10 && p5 < 5, p5 != null && p5 >= 5.5, 0, 'crit', tgt, p5, 5, `${a.agv} DL 5% trong 10 s = ${r1(p5 || 0)} Mbps, dưới 5 Mbps`, pos)) alarms.push('KPI_DL');
        if (this.alarm(site, 'R' + a.agv, 'HIGH_RTT', !offline && p99 > 50, p99 <= 40, 0, 'warn', tgt, p99, 50, `${a.agv} RTT p99 ${Math.round(p99)} ms > 50 ms`, pos)) alarms.push('HIGH_RTT');
        if (this.alarm(site, 'L' + a.agv, 'AGV_LOST', offline, !offline, 0, 'crit', tgt, 3, 3, `${a.agv} mất kết nối`, pos)) alarms.push('AGV_LOST');
        if (this.alarm(site, 'B' + a.agv, 'LOW_BATT', a.batt < 20, a.batt >= 25, 0, 'info', tgt, a.batt, 20, `${a.agv} pin ${Math.round(a.batt)}%, cần về sạc`, pos)) alarms.push('LOW_BATT');
        const ageAgent = offline ? 3000 + Math.round((3 - Math.max(0, a.lost)) * 1000) : 100;
        const msg = {
          v: 1, t: this.iso(), sim: true, agv: a.agv, state: offline ? 'OFFLINE' : a.state,
          pos: { x: r1(a.x), y: r1(a.y), hd: Math.round(a.hd) % 360, v: r1(a.v) },
          batt: { pct: Math.round(a.batt), eta_min: Math.round(a.batt * 2.9) },
          task: a.task, imsi: a.imsi, rnti: a.rnti,
          node: offline ? null : r.node, beam_idx: offline ? null : r.beam, beam_deg: offline || r.beam == null ? null : BEAM_DEG[r.beam],
          rsrp: offline ? null : r1(clamp(r.rsrp + a.fade[k] - (a.block > 0 ? a.blockDb : 0), -150, -30)), rsrq: offline ? null : r1(clamp(-10.5 - Math.max(0, 5 - sinr) * 0.6, -30, -3)),
          sinr: offline ? null : r1(sinr), cqi: offline ? null : cqiOf(sinr), mcs: offline ? null : mcsOf(sinr),
          bler: offline ? null : Math.round(clamp(0.1 / (1 + Math.exp(sinr - 3)) + 0.01, 0, 1) * 1000) / 1000,
          dl_mbps: offline ? null : r1(dl), ul_mbps: offline ? null : r1(ul),
          rtt_ms: offline ? null : { p50: r1(p50), p99: r1(p99) },
          alarms, age_ms: { agent: ageAgent, ran: offline ? ageAgent : 300 + Math.round(this.rand() * 400), node: bare || offline ? null : 200 + Math.round(this.rand() * 600) },
        };
        this.emit(`${site}/agv/${a.agv}/fused`, msg);
      });
      shared[k] = rad;
      this.samples[k] = this.samples[k].filter(s => s[0] > this.t - 10000);
    }
    if (sec) this.secondTick(shared);
  };

  Sim.prototype.secondTick = function (shared) {
    // nút AisleBeam (chỉ có ở gốc AisleBeam)
    const ab = shared.ab;
    this.nodes.forEach((n, j) => {
      n.uptime++;
      const served = ab.map((r, i) => r.node === n.id && this.agvs[i].lost <= 0 ? r.beam : null).filter(b => b != null);
      const share = new Array(8).fill(0);
      served.forEach(b => share[b] += 1 / served.length);
      const cur = served.length ? served[Math.floor(this.rand() * served.length)] : n.cur;
      n.cur = cur;
      let miss = 0;
      const ev = this.events.find(e => e.kind === 'sync' && e.node === n.id && this.t >= e.t0 && this.t < e.t0 + e.dur * 1000);
      if (ev) miss = ev.miss;
      n.miss_total += miss;
      this.emit(`${this.site}/node/${n.id}/status`, {
        v: 1, t: this.iso(), sim: true, node: n.id, fw: 'sim-0.1', uptime_s: n.uptime,
        mode: 'SCHEDULE', sync: ev ? 'HOLDOVER' : 'LOCKED', beam_cur: cur,
        beam_share: share.map(v => Math.round(v * 1000) / 1000), switches_1s: Math.min(2000, served.length > 1 ? 400 + Math.round(this.rand() * 600) : 0),
        sched_rx_1s: 2000 - miss, sched_late_1s: 0, sched_miss_1s: miss, sched_miss_total: n.miss_total,
        temp_c: r1(41 + this.rand() * 3),
      });
      this.alarm(this.site, 'Y' + n.id, 'SYNC_MISS', miss > 0, miss === 0, 0, 'warn', { kind: 'node', id: n.id }, miss, 0, `${n.id} lỡ lịch beam ${miss} slot trong 1 s`);
    });
    for (const [site, k] of [[this.site, 'ab'], [this.site + '-bare', 'bare']]) {
      const online = this.agvs.filter(a => a.lost <= 0);
      const all = this.samples[k].map(s => s[1]);
      const sinrs = shared[k].filter((_, i) => this.agvs[i].lost <= 0).map(r => r.sinr + CAL[k]);
      let pass = 0;
      for (const a of online) {
        const mine = this.samples[k].filter(s => s[2] === a.agv).map(s => s[1]);
        if (mine.length && pct(mine, 5) >= 5) pass++;
      }
      const active = Object.keys(this.alarmState).filter(key => key.startsWith(site) && !(site === this.site && key.startsWith(this.site + '-bare')) && this.alarmState[key].raised).length;
      this.emit(`${site}/kpi`, {
        v: 1, t: this.iso(), sim: true, win_s: 10, agv_total: this.agvs.length, agv_online: online.length,
        agv_pass: pass, dl_p5_mbps: all.length ? r1(pct(all, 5)) : null,
        sinr_p5_db: sinrs.length ? r1(pct(sinrs, 5)) : null,
        rtt_p99_ms: online.length ? r1(pct(online.map(a => (a.rtt && a.rtt[k]) || 0), 99)) : null, alarms_active: active,
      });
    }
  };

  // ---- điều khiển kịch bản (chỉ có trong demo) ----
  Sim.prototype.dragAgv = function (id, x, y) { const a = this.agvs.find(a => a.agv === id); if (a) { a.drag = x == null ? null : [x, y]; if (x == null) { a.path = []; a.wait = 0.5; a.state = 'IDLE'; } } };
  Sim.prototype.dropAgv = function (id) { this.dragAgv(id, null); };
  Sim.prototype.loseAgv = function (id, s) { const a = this.agvs.find(a => a.agv === id); if (a) a.lost = s || 6; };
  // Chèn lỗi: vật cản (pallet kim loại, xe nâng) che xe id thêm dB trong s giây.
  Sim.prototype.blockAgv = function (id, dB, s) { const a = this.agvs.find(a => a.agv === id); if (a) { a.block = s || 15; a.blockDb = dB || 15; } };
  Sim.prototype.syncGlitch = function (node, miss, dur) { this.events.push({ kind: 'sync', node, miss: miss || 3, dur: dur || 2, t0: this.t + 1 }); };

  return { Sim, BEAM_DEG, frame, gArray, gCeil, racksCrossed, buildLanes };
});
