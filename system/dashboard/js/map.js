/* Vẽ bản đồ kho 2D lên canvas: kệ, 3 nút + quạt beam (hoặc 3 cell trần), AGV tô màu SINR.
 * Hệ toạ độ W0: x dọc tường gắn nút, y vào trong kho. Vẽ nhìn từ trên xuống, tường gắn nút
 * ở cạnh dưới (x sang phải, y lên trên) nên chiều kim đồng hồ trên màn hình đúng như thực tế. */
(function (root) {
  'use strict';
  const COL = { good: '#4fd18b', warn: '#f5b94a', bad: '#ff6f59', off: '#6c837d', beam: '159,230,255', lime: '#e6f5c8', rack: '#0d4a40', rackEdge: '#16614f', floor: '#032822', grid: 'rgba(230,245,200,0.04)' };
  const sinrColor = (s, offline) => offline || s == null ? COL.off : s >= 10 ? COL.good : s >= 3 ? COL.warn : COL.bad;

  function MapView(canvas, registry) {
    this.cv = canvas; this.ctx = canvas.getContext('2d');
    this.reg = registry; this.W = registry.map.w; this.D = registry.map.d;
    this.pos = new Map();      // agv -> {x,y, fx,fy, tx,ty, t0} để nội suy mượt giữa 2 bản tin
    this.hop = new Map();      // node -> {beam, until}
    this.selected = null;
    this.mode = 'ab';
    this.resize();
  }

  MapView.prototype.resize = function () {
    const r = this.cv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    this.cv.width = Math.round(r.width * dpr); this.cv.height = Math.round(r.height * dpr);
    this.dpr = dpr; this.cw = r.width; this.ch = r.height;
    const pad = 26;
    const s = Math.min((r.width - 2 * pad) / this.W, (r.height - 2 * pad - 14) / this.D);
    this.s = s; this.ox = (r.width - this.W * s) / 2; this.oy = pad + 4 + this.D * s; // oy = y màn hình của y=0
  };
  MapView.prototype.sx = function (x) { return this.ox + x * this.s; };
  MapView.prototype.sy = function (y) { return this.oy - y * this.s; };
  MapView.prototype.toWorld = function (px, py) { return [(px - this.ox) / this.s, (this.oy - py) / this.s]; };

  // Cập nhật đích nội suy khi có fused mới.
  MapView.prototype.target = function (p, now) {
    let q = this.pos.get(p.agv);
    if (!q) { q = { x: p.pos.x, y: p.pos.y, fx: p.pos.x, fy: p.pos.y, tx: p.pos.x, ty: p.pos.y, t0: now }; this.pos.set(p.agv, q); return; }
    q.fx = q.x; q.fy = q.y; q.tx = p.pos.x; q.ty = p.pos.y; q.t0 = now;
    if (Math.hypot(q.tx - q.fx, q.ty - q.fy) > 6) { q.fx = q.tx; q.fy = q.ty; } // nhảy xa (phát lại, mất tín hiệu): không trượt
  };

  MapView.prototype.hit = function (px, py, agvs) {
    let best = null, bd = 14;
    for (const p of agvs) {
      const q = this.pos.get(p.agv) || p.pos;
      const d = Math.hypot(this.sx(q.x) - px, this.sy(q.y) - py);
      if (d < bd) { bd = d; best = p.agv; }
    }
    return best;
  };

  // Quạt beam: tâm ở nút, hướng = az_deg − beam_deg (beam_deg dương theo chiều kim đồng hồ).
  MapView.prototype.fan = function (n, deg, alpha, len) {
    const c = this.ctx, ax = (n.az_deg - deg) * Math.PI / 180;
    const half = Math.min(13.4 / Math.cos(deg * Math.PI / 180), 40) / 2 * Math.PI / 180;
    const x0 = this.sx(n.x), y0 = this.sy(n.y), L = len * this.s;
    const g = c.createRadialGradient(x0, y0, 0, x0, y0, L);
    g.addColorStop(0, `rgba(${COL.beam},${alpha})`); g.addColorStop(1, `rgba(${COL.beam},0)`);
    c.fillStyle = g; c.beginPath(); c.moveTo(x0, y0);
    // trục y màn hình ngược nên góc màn hình = −góc thế giới
    c.arc(x0, y0, L, -(ax + half), -(ax - half)); c.closePath(); c.fill();
  };

  MapView.prototype.draw = function (now, view) {
    const c = this.ctx, s = this.s;
    c.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    c.clearRect(0, 0, this.cw, this.ch);
    // sàn
    c.fillStyle = COL.floor; c.fillRect(this.sx(0), this.sy(this.D), this.W * s, this.D * s);
    c.strokeStyle = COL.grid; c.lineWidth = 1; c.beginPath();
    for (let x = 0; x <= this.W; x += 5) { c.moveTo(this.sx(x), this.sy(0)); c.lineTo(this.sx(x), this.sy(this.D)); }
    for (let y = 0; y <= this.D; y += 5) { c.moveTo(this.sx(0), this.sy(y)); c.lineTo(this.sx(this.W), this.sy(y)); }
    c.stroke();
    // kệ
    for (const [ax, ay, bx, by] of this.reg.map.racks) {
      c.fillStyle = COL.rack; c.strokeStyle = COL.rackEdge;
      roundRect(c, this.sx(ax), this.sy(by), (bx - ax) * s, (by - ay) * s, 2); c.fill(); c.stroke();
    }
    c.strokeStyle = '#1d6b5b'; c.lineWidth = 1.5; c.strokeRect(this.sx(0), this.sy(this.D), this.W * s, this.D * s);
    // thước
    c.fillStyle = 'rgba(143,179,168,.7)'; c.font = '10px Inter, sans-serif'; c.textAlign = 'center';
    c.fillText(`${this.W} m`, this.sx(this.W / 2), this.sy(this.D) - 8);
    c.save(); c.translate(this.sx(0) - 10, this.sy(this.D / 2)); c.rotate(-Math.PI / 2); c.fillText(`${this.D} m`, 0, 0); c.restore();

    // vùng phủ / beam (cắt trong tường kho)
    c.save(); c.beginPath(); c.rect(this.sx(0), this.sy(this.D), this.W * s, this.D * s); c.clip();
    const sel = view.agvs.find(a => a.agv === this.selected);
    if (this.mode === 'ab') {
      for (const n of this.reg.nodes) {
        const st = view.nodes[n.id];
        const share = st ? st.beam_share : null;
        if (share) share.forEach((v, b) => { if (v > 0.001) this.fan(n, this.reg.beams[b].deg, 0.06 + 0.22 * v, 42); });
        // quạt sáng nhảy theo tỉ lệ slot của từng beam (minh hoạ chia slot; beam_cur cập nhật 1 Hz)
        let h = this.hop.get(n.id);
        if (!h || now > h.until) {
          let beam = st ? st.beam_cur : null;
          if (share && !view.frozen) { let r = Math.random(), acc = 0; for (let b = 0; b < 8; b++) { acc += share[b]; if (r <= acc) { beam = b; break; } } }
          h = { beam, until: now + 180 + Math.random() * 140 }; this.hop.set(n.id, h);
        }
        if (h.beam != null) this.fan(n, this.reg.beams[h.beam].deg, 0.55, 44);
      }
      if (sel && sel.node && sel.pos) {
        const n = this.reg.nodes.find(n => n.id === sel.node); const q = this.pos.get(sel.agv) || sel.pos;
        if (n) { c.setLineDash([4, 4]); c.strokeStyle = 'rgba(230,245,200,.6)'; c.lineWidth = 1.2; c.beginPath(); c.moveTo(this.sx(n.x), this.sy(n.y)); c.lineTo(this.sx(q.x), this.sy(q.y)); c.stroke(); c.setLineDash([]); }
      }
    } else {
      // 3 small cell gắn trần (như sim7: x của 3 nút, y = 19 m)
      for (const n of this.reg.nodes) {
        const x0 = this.sx(n.x), y0 = this.sy(19), R = 16 * s;
        const g = c.createRadialGradient(x0, y0, 0, x0, y0, R);
        g.addColorStop(0, 'rgba(255,111,89,.30)'); g.addColorStop(1, 'rgba(255,111,89,0)');
        c.fillStyle = g; c.beginPath(); c.arc(x0, y0, R, 0, 7); c.fill();
      }
    }
    c.restore();

    // nút / cell
    if (this.mode === 'ab') {
      for (const n of this.reg.nodes) {
        const st = view.nodes[n.id]; const bad = st && (st.sync !== 'LOCKED' || st.sched_miss_1s > 0);
        const stale = !st || (view.live && now - st._rx > 3500);
        const x0 = this.sx(n.x), y0 = this.sy(n.y);
        c.fillStyle = stale ? '#3c524c' : bad ? COL.bad : COL.lime;
        roundRect(c, x0 - 13, y0 - 2, 26, 12, 3); c.fill();
        c.fillStyle = '#00463c'; c.font = '600 9px Inter, sans-serif'; c.textAlign = 'center'; c.fillText(n.id, x0, y0 + 7.5);
      }
    } else {
      for (const n of this.reg.nodes) {
        const x0 = this.sx(n.x), y0 = this.sy(19);
        // ký hiệu cell trần: hình thoi viền, khác hẳn chấm AGV
        c.save(); c.translate(x0, y0); c.rotate(Math.PI / 4);
        c.fillStyle = 'rgba(2,31,26,.85)'; c.strokeStyle = COL.bad; c.lineWidth = 1.8;
        c.fillRect(-6, -6, 12, 12); c.strokeRect(-6, -6, 12, 12); c.restore();
        c.fillStyle = COL.bad; c.font = '600 9px Inter, sans-serif'; c.textAlign = 'center'; c.fillText('C' + n.id.slice(1), x0, y0 + 20);
      }
      c.fillStyle = 'rgba(143,179,168,.8)'; c.font = '10px Inter, sans-serif'; c.textAlign = 'center';
      c.fillText('3 small cell gắn trần (z = 9.5 m)', this.sx(this.W / 2), this.sy(0) + 16);
    }

    // AGV
    const T = 500, labels = [];
    for (const p of view.agvs) {
      let q = this.pos.get(p.agv);
      if (!q) { this.target(p, now); q = this.pos.get(p.agv); }
      const k = view.frozen ? 1 : Math.min(1, (now - q.t0) / T);
      q.x = q.fx + (q.tx - q.fx) * k; q.y = q.fy + (q.ty - q.fy) * k;
      const offline = p.state === 'OFFLINE';
      const stale = view.live && p.age_ms && p.age_ms.ran != null && p.age_ms.ran > 3000;
      const x0 = this.sx(q.x), y0 = this.sy(q.y), r = Math.max(4, s * 0.55);
      const col = sinrColor(p.sinr, offline || stale);
      const isSel = p.agv === this.selected, alarm = p.alarms && p.alarms.length;
      if (alarm && !offline) { c.strokeStyle = 'rgba(255,111,89,.55)'; c.lineWidth = 2; c.beginPath(); c.arc(x0, y0, r + 4 + 2 * Math.sin(now / 180), 0, 7); c.stroke(); }
      c.fillStyle = col; c.globalAlpha = offline ? 0.55 : 1;
      c.beginPath(); c.arc(x0, y0, r, 0, 7); c.fill();
      if (p.pos.hd != null && p.state === 'MOVING') {
        const a = -p.pos.hd * Math.PI / 180;
        c.strokeStyle = 'rgba(2,31,26,.9)'; c.lineWidth = 1.6; c.beginPath(); c.moveTo(x0, y0); c.lineTo(x0 + Math.cos(a) * r, y0 + Math.sin(a) * r); c.stroke();
      }
      c.globalAlpha = 1;
      if (isSel) { c.strokeStyle = COL.lime; c.lineWidth = 2; c.beginPath(); c.arc(x0, y0, r + 3, 0, 7); c.stroke(); }
      if (isSel || alarm) labels.push({ isSel, x: x0 + r + 4, y: y0 - r - 1, t: p.agv });
    }
    // nhãn: xe đang chọn trước, bỏ nhãn đè lên nhãn đã vẽ
    labels.sort((a, b) => b.isSel - a.isSel);
    const placed = [];
    for (const L of labels) {
      c.font = `${L.isSel ? 600 : 500} 10.5px Inter, sans-serif`;
      const w = c.measureText(L.t).width, box = [L.x - 2, L.y - 10, L.x + w + 2, L.y + 2];
      if (placed.some(b => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1])) continue;
      placed.push(box); c.textAlign = 'left';
      c.fillStyle = L.isSel ? COL.lime : 'rgba(238,247,234,.85)'; c.fillText(L.t, L.x, L.y);
    }
  };

  function roundRect(c, x, y, w, h, r) { c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); }

  root.MapView = MapView; root.sinrColor = sinrColor; root.MAP_COL = COL;
})(typeof self !== 'undefined' ? self : this);
