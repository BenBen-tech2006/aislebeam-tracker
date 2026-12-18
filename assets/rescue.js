/* AisleBeam5G: mô phỏng tương tác "cứu sóng khi robot mất tín hiệu" (tab Tổng quan).
   Dữ liệu: data/rescue/rescue.json (sinh từ đầu ra mô phỏng bằng tools/rescue/build_web_data.py).
   Không có số nào viết cứng ở đây: thiếu dữ liệu thì hiện "chờ số liệu". Màu lấy từ design token (--ab-*). */
(() => {
  "use strict";
  const $ = (q, el = document) => el.querySelector(q);
  const tok = (n) => getComputedStyle(document.documentElement).getPropertyValue("--ab-" + n).trim();
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const f1 = (x, n = 1) => (x == null || Number.isNaN(x) ? "—" : Number(x).toFixed(n).replace(".", ",").replace("-", "−"));
  const VER = "20261218a";

  let D = null, loading = null;
  const load = () => (loading ||= fetch("data/rescue/rescue.json?v=" + VER).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((j) => (D = j)));

  // trạng thái giữ qua các lần vẽ lại tab Tổng quan
  const st = { cell: null, t: 0, playing: true, speed: 1, layer: "loss", ev: null, raf: 0 };
  let root = null, cv = null, ch = null;

  const G = () => D.grid;
  const idx = (i, j) => j * G().nx + i;
  const cellAt = (x, y) => { const g = G(), i = Math.floor((x - g.x0) / g.step), j = Math.floor((y - g.y0) / g.step); return i < 0 || j < 0 || i >= g.nx || j >= g.ny ? -1 : idx(i, j); };
  const cxy = (k) => { const g = G(), i = k % g.nx, j = (k / g.nx) | 0; return [g.x0 + (i + 0.5) * g.step, g.y0 + (j + 0.5) * g.step]; };
  const thr = () => D.threshold_db;
  const okDb = () => (D.thresholds && D.thresholds.cuu_duoc_db) ?? D.threshold_db; // ngưỡng "cứu được"
  const isLost = (k) => k >= 0 && G().before[k] != null && G().before[k] < thr();
  const sb = (k, n, b) => (G().sb && G().sb[k] ? G().sb[k][n * D.geometry.beams.length + b] : null);
  const nodeOf = (n) => D.geometry.nodes[n];
  const beamName = (n, b) => `N${n + 1} · beam ${b + 1}`;

  /* ---- dựng sự kiện cho một vị trí mất sóng ---- */
  function buildEvent(k) {
    const g = G(), T = D.timing || {}, v = D.assumptions && D.assumptions.v_agv_mps;
    const [x, y] = cxy(k);
    // hướng chạy: dọc lối đi (trục y) hoặc dọc lối ngang
    const horiz = y < D.geometry.racks_y[0] || y > D.geometry.racks_y[1];
    const dir = horiz ? [1, 0] : [0, 1];
    const pre = 4; // giây chạy bình thường trước khi vào vùng mất sóng (chỉ để minh họa)
    const sp = v || 1.5;
    const p0 = [x - dir[0] * sp * pre, y - dir[1] * sp * pre];
    const n = g.node[k], b = g.beam[k];
    const t1 = pre;                         // bắt đầu mất sóng, tracker có vị trí cuối
    const t2 = t1 + (T.detect_s ?? 0);      // hệ thống tracker phát hiện + gửi (x,y) cho MCU
    const t3 = t2 + (T.mcu_s ?? 0);         // MCU tra bảng + đổi SP8T
    const t4 = t3 + (T.reattach_s ?? 0);    // robot nối lại xong
    const pos = (t) => [p0[0] + dir[0] * sp * t, p0[1] + dir[1] * sp * t];
    // nhả beam: robot ra khỏi vùng mất sóng (SINR trước beam ≥ ngưỡng)
    let t5 = t4 + 0.5;
    for (let t = t1; t < t1 + 60; t += 0.1) { const q = pos(t), kk = cellAt(q[0], q[1]); if (t > t1 + 0.3 && kk >= 0 && !isLost(kk) && G().before[kk] != null) { t5 = Math.max(t, t4 + 0.2); break; } }
    const tEnd = t5 + 1.5;
    return { k, x, y, dir, p0, pos, n, b, t1, t2, t3, t4, t5, tEnd, sp, known: v != null && T.detect_s != null };
  }
  const sinrAt = (ev, t) => {
    const q = ev.pos(t), kk = cellAt(q[0], q[1]); if (kk < 0 || G().before[kk] == null) return null;
    const base = G().before[kk];
    if (t < ev.t3 || t > ev.t5) return base;
    const a = sb(kk, ev.n, ev.b);
    if (a != null) return a;
    const same = G().node[kk] === ev.n && G().beam[kk] === ev.b; // không có SINR theo từng beam: chỉ tính ô mà beam đã chọn cũng là beam tốt nhất
    return same && G().after[kk] != null ? G().after[kk] : base;
  };

  /* ---- vẽ bản đồ ---- */
  function fit(c) {
    const r = c.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
    if (c.width !== Math.round(r.width * dpr)) { c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr); }
    return dpr;
  }
  const alpha = (col, a) => { const c = document.createElement("canvas").getContext("2d"); c.fillStyle = col; const s = c.fillStyle; // #rrggbb
    const n = parseInt(s.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };

  function drawMap() {
    if (!cv || !D) return;
    const dpr = fit(cv), c = cv.getContext("2d"), W = cv.width, H = cv.height, geo = D.geometry, s = W / geo.W, g = G();
    const X = (x) => x * s, Y = (y) => H - y * s;
    c.clearRect(0, 0, W, H);
    c.fillStyle = tok("scene-floor"); c.fillRect(0, 0, W, H);
    // lớp màu theo ô
    const ev = st.ev, after = st.layer === "after";
    for (let k = 0; k < g.before.length; k++) {
      if (g.before[k] == null) continue;
      const lost = g.before[k] < thr();
      let col = null;
      if (st.layer === "loss") { if (lost) col = alpha(tok("viz-status-critical"), 0.32); }
      else { if (lost) col = alpha(g.after[k] != null && g.after[k] >= okDb() ? tok("scene-beam-active") : tok("viz-status-critical"), 0.38); }
      if (!col) continue;
      const [x, y] = cxy(k); c.fillStyle = col; c.fillRect(X(x - g.step / 2), Y(y + g.step / 2), g.step * s + 0.6, g.step * s + 0.6);
    }
    // kệ
    c.fillStyle = tok("scene-rack"); c.strokeStyle = tok("scene-rack-edge"); c.lineWidth = 1 * dpr;
    geo.racks.forEach(([x0, y0, x1, y1]) => { c.fillRect(X(x0), Y(y1), (x1 - x0) * s, (y1 - y0) * s); c.strokeRect(X(x0), Y(y1), (x1 - x0) * s, (y1 - y0) * s); });
    // vùng mất sóng thường xuyên
    if (st.layer === "loss" && D.zones) {
      c.setLineDash([5 * dpr, 4 * dpr]); c.strokeStyle = tok("viz-status-critical"); c.lineWidth = 1.6 * dpr; c.fillStyle = tok("viz-status-critical"); c.font = `600 ${11 * dpr}px ${tok("font-body")}`;
      D.zones.forEach((z) => { c.strokeRect(X(z.x0), Y(z.y1), (z.x1 - z.x0) * s, (z.y1 - z.y0) * s); if (z.label) c.fillText(z.label, X(z.x0) + 3 * dpr, Y(z.y1) - 4 * dpr); });
      c.setLineDash([]);
    }
    // tia beam
    if (ev) {
      const t = st.t, on = t >= ev.t3 && t <= ev.t5, nd = nodeOf(ev.n), bm = D.geometry.beams[ev.b];
      if (on) {
        const hp = (bm.hpbw_deg ?? 14) * Math.PI / 360, a0 = (bm.angle_deg * Math.PI) / 180, R = 80 * s;
        const dx = (a) => Math.sin(a), dy = (a) => Math.cos(a);
        c.save(); c.beginPath(); c.rect(0, 0, W, H); c.clip();
        c.fillStyle = alpha(tok("scene-beam-active"), 0.28); c.strokeStyle = tok("scene-beam-active"); c.lineWidth = 1.5 * dpr;
        c.beginPath(); c.moveTo(X(nd.x), Y(nd.y));
        c.lineTo(X(nd.x) + R * dx(a0 - hp), Y(nd.y) - R * dy(a0 - hp)); c.lineTo(X(nd.x) + R * dx(a0 + hp), Y(nd.y) - R * dy(a0 + hp)); c.closePath(); c.fill();
        c.beginPath(); c.moveTo(X(nd.x), Y(nd.y)); c.lineTo(X(nd.x) + R * dx(a0 - hp), Y(nd.y) - R * dy(a0 - hp)); c.moveTo(X(nd.x), Y(nd.y)); c.lineTo(X(nd.x) + R * dx(a0 + hp), Y(nd.y) - R * dy(a0 + hp)); c.stroke();
        c.restore();
      }
    }
    // small cell trần
    (geo.cells || []).forEach((q) => { c.fillStyle = tok("scene-smallcell"); c.beginPath(); c.arc(X(q.x), Y(q.y), 5 * dpr, 0, 7); c.fill(); c.fillStyle = tok("neutral-ink-2"); c.font = `600 ${10 * dpr}px ${tok("font-body")}`; c.fillText("SC", X(q.x) - 7 * dpr, Y(q.y) - 8 * dpr); });
    // nút AisleBeam
    geo.nodes.forEach((nd, i) => {
      const act = ev && ev.n === i && st.t >= ev.t3 && st.t <= ev.t5;
      c.fillStyle = tok("scene-node"); c.fillRect(X(nd.x) - 7 * dpr, Y(nd.y) - 9 * dpr, 14 * dpr, 14 * dpr);
      if (act) { c.strokeStyle = tok("scene-beam-active"); c.lineWidth = 3 * dpr; c.strokeRect(X(nd.x) - 9 * dpr, Y(nd.y) - 11 * dpr, 18 * dpr, 18 * dpr); }
      c.fillStyle = tok("neutral-ink"); c.font = `700 ${11 * dpr}px ${tok("font-body")}`; c.fillText("N" + (i + 1), X(nd.x) + 10 * dpr, Y(nd.y) - 2 * dpr);
    });
    // robot, vị trí cuối
    if (ev) {
      const t = st.t, q = ev.pos(Math.min(t, ev.tEnd)), lastSeen = t >= ev.t1;
      const down = t >= ev.t1 && t < ev.t4, ok = !down;
      if (lastSeen) { c.strokeStyle = tok("viz-status-critical"); c.lineWidth = 2 * dpr; c.setLineDash([3 * dpr, 3 * dpr]); const [lx, ly] = [ev.x, ev.y];
        c.beginPath(); c.arc(X(lx), Y(ly), 8 * dpr, 0, 7); c.stroke(); c.setLineDash([]);
        c.fillStyle = tok("neutral-ink"); c.font = `600 ${10.5 * dpr}px ${tok("font-body")}`; c.fillText("vị trí cuối", X(lx) + 11 * dpr, Y(ly) + 4 * dpr); }
      if (t >= ev.t3 && t <= ev.t5) { const nd = nodeOf(ev.n); c.strokeStyle = tok("scene-beam-active"); c.lineWidth = 1.4 * dpr; c.beginPath(); c.moveTo(X(nd.x), Y(nd.y)); c.lineTo(X(q[0]), Y(q[1])); c.stroke(); }
      c.fillStyle = down ? tok("viz-status-critical") : tok("scene-agv-served"); const w = 11 * dpr; c.fillRect(X(q[0]) - w / 2, Y(q[1]) - w / 2, w, w);
      c.strokeStyle = tok("neutral-ink"); c.lineWidth = 1.2 * dpr; c.strokeRect(X(q[0]) - w / 2, Y(q[1]) - w / 2, w, w);
    }
    // thang chỉ dẫn
    c.fillStyle = tok("neutral-mute"); c.font = `500 ${10 * dpr}px ${tok("font-body")}`;
    c.fillText(`${geo.W} × ${geo.D} m`, 6 * dpr, 14 * dpr);
  }

  /* ---- biểu đồ SINR theo thời gian ---- */
  function drawChart() {
    if (!ch || !D) return;
    const dpr = fit(ch), c = ch.getContext("2d"), W = ch.width, H = ch.height, ev = st.ev;
    c.clearRect(0, 0, W, H);
    const L = 38 * dpr, R = 8 * dpr, T = 8 * dpr, B = 22 * dpr;
    c.font = `500 ${10 * dpr}px ${tok("font-body")}`;
    if (!ev) { c.fillStyle = tok("neutral-mute"); c.fillText("Chọn một vị trí mất sóng trên bản đồ", L, H / 2); return; }
    const ys = []; for (let t = 0; t <= ev.tEnd; t += 0.1) { const v = sinrAt(ev, t); if (v != null) ys.push(v); }
    const lo = Math.floor(Math.min(...ys, thr() - 3) / 5) * 5, hi = Math.ceil(Math.max(...ys, thr() + 3) / 5) * 5;
    const X = (t) => L + (t / ev.tEnd) * (W - L - R), Y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
    c.strokeStyle = tok("viz-grid"); c.lineWidth = 1 * dpr; c.fillStyle = tok("neutral-mute");
    for (let v = lo; v <= hi; v += 5) { c.beginPath(); c.moveTo(L, Y(v)); c.lineTo(W - R, Y(v)); c.stroke(); c.fillText(v, 8 * dpr, Y(v) + 3 * dpr); }
    for (let t = 0; t <= ev.tEnd; t += 2) c.fillText(t + " s", X(t) - 6 * dpr, H - 6 * dpr);
    // dải mất liên lạc
    c.fillStyle = alpha(tok("viz-status-critical"), 0.14); c.fillRect(X(ev.t1), T, X(ev.t4) - X(ev.t1), H - T - B);
    c.fillStyle = alpha(tok("scene-beam-active"), 0.14); c.fillRect(X(ev.t3), T, X(ev.t5) - X(ev.t3), H - T - B);
    // ngưỡng
    c.strokeStyle = tok("viz-limit"); c.setLineDash([5 * dpr, 4 * dpr]); c.beginPath(); c.moveTo(L, Y(thr())); c.lineTo(W - R, Y(thr())); c.stroke(); c.setLineDash([]);
    c.fillStyle = tok("neutral-ink-2"); c.fillText("ngưỡng " + thr() + " dB", W - R - 70 * dpr, Y(thr()) - 4 * dpr);
    // đường SINR
    c.strokeStyle = tok("viz-scheme-aislebeam"); c.lineWidth = 2 * dpr; c.beginPath(); let st0 = true;
    for (let t = 0; t <= Math.min(st.t, ev.tEnd); t += 0.05) { const v = sinrAt(ev, t); if (v == null) continue; st0 ? c.moveTo(X(t), Y(v)) : c.lineTo(X(t), Y(v)); st0 = false; }
    c.stroke();
    const cur = sinrAt(ev, Math.min(st.t, ev.tEnd)); if (cur != null) { c.fillStyle = tok("viz-scheme-aislebeam"); c.beginPath(); c.arc(X(Math.min(st.t, ev.tEnd)), Y(cur), 4 * dpr, 0, 7); c.fill(); }
    c.fillStyle = tok("neutral-mute"); c.fillText("SINR (dB)", L, T + 8 * dpr);
  }

  /* ---- khung giao diện ---- */
  const STEPS = [
    ["Mất sóng", "Robot đi vào chỗ kệ chắn, SINR rơi dưới ngưỡng."],
    ["Tracker báo vị trí", "Hệ thống tracker có sẵn báo vị trí cuối (x, y) cho MCU."],
    ["MCU tra bảng", "MCU đọc (x, y), tra bảng ra nút và cổng beam, đổi SP8T."],
    ["Beam hồi phục", "Beam chiếu vào vị trí đó, robot nối lại; ra khỏi vùng thì nhả beam."],
  ];
  function stepIdx() { const ev = st.ev; if (!ev) return -1; const t = st.t; return t < ev.t1 ? -1 : t < ev.t2 ? 0 : t < ev.t3 ? (t < (ev.t2 + ev.t3) / 2 ? 1 : 2) : t < ev.t5 ? 3 : 4; }

  function info() {
    const ev = st.ev, el = $("#rsInfo", root); if (!el) return;
    if (!ev) { el.innerHTML = `<p class="rs-hint">Bấm vào một ô <b class="rs-lost">đỏ</b> trên bản đồ (vùng robot mất sóng) để xem hệ thống cứu như thế nào.</p>`; return; }
    const g = G(), k = ev.k, after = sb(k, ev.n, ev.b) ?? g.after[k], T = D.timing || {};
    const nd = nodeOf(ev.n), bm = D.geometry.beams[ev.b];
    const row = (a, b) => `<div class="rs-kv"><span>${a}</span><b>${b}</b></div>`;
    const ok = after != null && after >= okDb();
    el.innerHTML = `
      ${row("Vị trí cuối", `x ${f1(ev.x)} m, y ${f1(ev.y)} m`)}
      ${row("SINR trước khi beam", `${f1(g.before[k])} dB`)}
      ${row("MCU chọn", `${beamName(ev.n, ev.b)} (${bm.angle_deg > 0 ? "+" : ""}${f1(bm.angle_deg, 0)}° từ nút ${nd.name || "N" + (ev.n + 1)})`)}
      ${row("SINR sau khi beam", `<span class="${ok ? "rs-ok" : "rs-bad"}">${f1(after)} dB ${ok ? "✓ cứu được" : "✗ chưa đủ"}</span>`)}
      ${row("Ngưỡng mất sóng / cứu được", `${f1(thr(), 0)} dB / ${f1(okDb(), 0)} dB`)}
      ${row("Thời gian phục hồi", T.detect_s != null ? `≈ ${f1(ev.t4 - ev.t1)} s` : "chờ số liệu")}`;
  }

  function stepsHtml() {
    const i = stepIdx();
    $("#rsSteps", root).innerHTML = STEPS.map((s, n) => `<li class="${n === i ? "on" : n < i ? "done" : ""}"><i>${n + 1}</i><div><b>${s[0]}</b><span>${s[1]}</span></div></li>`).join("");
  }

  function frame(ts) {
    cancelAnimationFrame(st.raf);
    if (!root || !root.isConnected) return;
    if (st.ev && st.playing) {
      const dt = st.last ? Math.min(0.1, (ts - st.last) / 1000) : 0;
      st.t += dt * st.speed;
      if (st.t >= st.ev.tEnd) { st.t = st.ev.tEnd; st.playing = false; syncBtn(); }
    }
    st.last = ts;
    drawMap(); drawChart(); stepsHtml();
    const tl = $("#rsClock", root); if (tl && st.ev) tl.textContent = `t = ${f1(st.t)} s`;
    st.raf = requestAnimationFrame(frame);
  }
  function syncBtn() { const b = $("#rsPlay", root); if (b) b.textContent = st.playing ? "❚❚ Tạm dừng" : st.ev && st.t >= st.ev.tEnd ? "↻ Phát lại" : "▶ Phát"; }

  function pick(k) {
    if (k < 0 || G().before[k] == null) return;
    if (!isLost(k)) {
      // snap tới ô mất sóng gần nhất trong 6 m
      const [x, y] = cxy(k); let best = -1, bd = 36;
      for (let q = 0; q < G().before.length; q++) if (isLost(q)) { const [a, b] = cxy(q), d = (a - x) ** 2 + (b - y) ** 2; if (d < bd) { bd = d; best = q; } }
      if (best < 0) { const m = $("#rsMsg", root); if (m) { m.textContent = "Chỗ này vẫn đủ sóng (bình thường), hãy chọn ô đỏ."; setTimeout(() => (m.textContent = ""), 3000); } return; }
      k = best;
    }
    st.cell = k; st.ev = buildEvent(k); st.t = 0; st.playing = true; st.last = 0; info(); syncBtn();
  }

  function mount(el) {
    root = el;
    root.innerHTML = `<div class="rs-load">Đang tải mô phỏng cứu sóng…</div>`;
    load().then((d) => {
      if (!root || !root.isConnected) return;
      if (!d || !d.grid) { root.innerHTML = `<div class="rs-empty"><b>Mô phỏng cứu sóng: chờ số liệu.</b><span>Dữ liệu từ luồng mô phỏng chưa được nạp vào <code>data/rescue/rescue.json</code>. Khi có, bản đồ tương tác sẽ hiện ở đây.</span></div>`; return; }
      const a = d.assumptions || {};
      root.innerHTML = `
        <div class="rs-grid">
          <div class="rs-left">
            <div class="rs-bar">
              <div class="seg" role="group" aria-label="Lớp bản đồ"><button data-layer="loss" class="${st.layer === "loss" ? "on" : ""}">Vùng mất sóng</button><button data-layer="after" class="${st.layer === "after" ? "on" : ""}">Sau khi beam</button></div>
              <button id="rsPlay" class="primary sm">▶ Phát</button>
              <div class="seg" role="group" aria-label="Tốc độ">${[0.5, 1, 2].map((s) => `<button data-sp="${s}" class="${st.speed === s ? "on" : ""}">${s}×</button>`).join("")}</div>
              <span id="rsClock" class="rs-clock"></span><span id="rsMsg" class="rs-msg"></span>
            </div>
            <canvas id="rsMap" class="rs-map" style="aspect-ratio:${d.geometry.W}/${d.geometry.D}" aria-label="Bản đồ nhà kho: robot mất sóng và beam cứu sóng"></canvas>
            <div class="rs-legend"><span><i class="lg-lost"></i>mất sóng</span><span><i class="lg-ok"></i>cứu được</span><span><i class="lg-node"></i>nút AisleBeam</span><span><i class="lg-sc"></i>small cell trần</span></div>
            <canvas id="rsChart" class="rs-chart" aria-label="SINR của robot theo thời gian"></canvas>
          </div>
          <div class="rs-right">
            <ol id="rsSteps" class="rs-steps"></ol>
            <div id="rsInfo" class="rs-info"></div>
            <p class="rs-note">${esc(a.note || "Kết quả là mô phỏng (ray tracing), chưa đo thực tế.")}</p>
          </div>
        </div>`;
      cv = $("#rsMap", root); ch = $("#rsChart", root);
      cv.addEventListener("click", (e) => { const r = cv.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * d.geometry.W, y = d.geometry.D - ((e.clientY - r.top) / r.height) * d.geometry.D; pick(cellAt(x, y)); });
      root.addEventListener("click", (e) => {
        const l = e.target.closest("[data-layer]"); if (l) { st.layer = l.dataset.layer; root.querySelectorAll("[data-layer]").forEach((b) => b.classList.toggle("on", b === l)); }
        const s = e.target.closest("[data-sp]"); if (s) { st.speed = +s.dataset.sp; root.querySelectorAll("[data-sp]").forEach((b) => b.classList.toggle("on", b === s)); }
        if (e.target.closest("#rsPlay")) { if (!st.ev) return; if (st.t >= st.ev.tEnd) st.t = 0; st.playing = !st.playing; st.last = 0; syncBtn(); }
      });
      if (st.cell == null) { const def = d.default_cell ?? d.grid.before.findIndex((v, k) => v != null && v < d.threshold_db); if (def >= 0) pick(def); } else { st.ev = buildEvent(st.cell); info(); }
      syncBtn(); st.raf = requestAnimationFrame(frame);
    });
  }
  window.ABRescue = { mount };
})();
