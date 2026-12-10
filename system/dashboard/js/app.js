/* AisleBeam Monitor – ghép nguồn dữ liệu (demo hoặc MQTT-over-WebSocket), kho trạng thái,
 * bản đồ và các panel. Tham số URL:
 *   ?src=mqtt&broker=ws://localhost:9001&site=wh1   nối broker (W5/W4)
 *   ?src=demo                                        giả lập trong trình duyệt (mặc định)
 *   &mode=bare  mở ở chế độ cell trần · &agv=AGV-17  chọn sẵn xe · &app3d=<url> hiện nút 3D
 *   &registry=<url>  danh mục kho khác (mặc định ../contracts/config/registry.example.json)
 *   &api=http://host:8080  REST của W5 để nạp sẵn 10 phút lịch sử + cảnh báo đang bật
 *                          (mặc định: cùng máy với broker, cổng 8080; &api=off để tắt)
 */
(function () {
  'use strict';
  const $ = s => document.querySelector(s);
  const qs = new URLSearchParams(location.search);
  const saved = JSON.parse(localStorage.getItem('abm.src') || '{}');
  const cfg = {
    src: qs.get('src') || saved.src || 'demo',
    broker: qs.get('broker') || saved.broker || 'ws://localhost:9001',
    site: qs.get('site') || saved.site || 'wh1',
  };
  const { Store, LABEL } = window.DashStore;
  const store = new Store(cfg.site);
  let reg, map, sim = null, client = null, simTimer = null;
  let mode = qs.get('mode') === 'bare' ? 'bare' : 'ab';
  let selected = qs.get('agv') || null;
  let replay = null; // {idx, playing}
  let sortKey = 'agv', sortAsc = true;

  // ---------- registry ----------
  async function loadRegistry() {
    const url = qs.get('registry') || '../contracts/config/registry.example.json';
    try { const r = await fetch(url, { cache: 'no-cache' }); if (r.ok) return await r.json(); } catch (e) { /* file:// hoặc thiếu */ }
    return FALLBACK_REG();
  }
  function FALLBACK_REG() {
    const racks = []; for (let i = 0; i < 12; i++) racks.push([4 + 4.5 * i, 5, 5.2 + 4.5 * i, 33]);
    const beams = [-67.1, -41.1, -23.2, -7.6, 7.6, 23.2, 41.1, 67.1].map((deg, idx) => ({ idx, deg }));
    const nodes = [11.35, 29.35, 47.35].map((x, i) => ({ id: 'N' + (i + 1), cell: 'G1', x, y: 0.3, z: 9.5, az_deg: 90, tilt_deg: 25, ssb_to_beam: [0, 1, 2, 3, 4, 5, 6, 7] }));
    const agvs = Array.from({ length: 30 }, (_, i) => ({ agv: 'AGV-' + String(i + 1).padStart(2, '0'), imsi: '0010100000000' + String(i + 1).padStart(2, '0') }));
    return { v: 1, site: 'wh1', name: 'Kho A', map: { w: 60, d: 40, h: 10, racks }, beams, cells: ['G1'], nodes, agvs };
  }

  // ---------- nguồn dữ liệu ----------
  function setSrc(state, text) {
    const b = $('#srcBtn'); b.classList.remove('live', 'err');
    if (state) b.classList.add(state);
    $('#srcText').textContent = text;
  }
  function stopSources() {
    if (simTimer) { clearInterval(simTimer); simTimer = null; }
    sim = null;
    if (client) { try { client.end(true); } catch (e) { /* */ } client = null; }
  }
  function startDemo() {
    stopSources();
    store.setSite(reg.site || 'wh1');
    sim = new AisleSim.Sim(reg, { seed: 7, t0: Date.now() - 20000 });
    sim.on((t, p) => store.ingest(t, p));
    for (let i = 0; i < 40; i++) sim.step(); // khởi động 20 s để KPI 10 s có số ngay
    simTimer = setInterval(() => sim.step(), 500);
    setSrc('live', 'DEMO · sim');
    $('#demoBar').hidden = false;
  }
  function startMqtt() {
    stopSources();
    store.setSite(cfg.site);
    $('#demoBar').hidden = true;
    setSrc(null, 'ĐANG NỐI…');
    if (!window.mqtt) { setSrc('err', 'THIẾU mqtt.js'); return; }
    client = mqtt.connect(cfg.broker, { clientId: 'abm-dash-' + Math.random().toString(16).slice(2, 8), reconnectPeriod: 2000, connectTimeout: 5000, clean: true });
    client.on('connect', () => {
      const topics = [];
      for (const r of [cfg.site, cfg.site + '-bare']) topics.push(`${r}/agv/+/fused`, `${r}/kpi`, `${r}/alarm`, `${r}/node/+/status`);
      client.subscribe(topics, { qos: 0 });
      setSrc('live', 'LIVE · ' + cfg.site);
    });
    client.on('message', (t, buf) => store.ingest(t, buf));
    client.once('connect', () => seedFromApi());
    client.on('reconnect', () => setSrc(null, 'NỐI LẠI…'));
    client.on('offline', () => setSrc('err', 'MẤT BROKER'));
    client.on('error', () => setSrc('err', 'LỖI BROKER'));
  }
  // REST W5: nạp lịch sử phát lại + cảnh báo đang bật. Lỗi thì bỏ qua (dashboard vẫn chạy bằng MQTT).
  function apiBase() {
    const a = qs.get('api');
    if (a === 'off') return null;
    if (a) return a.replace(/\/$/, '');
    try { const u = new URL(cfg.broker); return `${u.protocol === 'wss:' ? 'https' : 'http'}://${u.hostname}:8080`; } catch (e) { return null; }
  }
  async function seedFromApi() {
    const base = apiBase(); if (!base) return;
    const get = async path => { const ctl = new AbortController(); const tm = setTimeout(() => ctl.abort(), 6000); try { const r = await fetch(base + path, { signal: ctl.signal }); return r.ok ? await r.json() : null; } catch (e) { return null; } finally { clearTimeout(tm); } };
    const al = await get('/api/alarms?active=1&limit=500');
    if (Array.isArray(al)) store.seedAlarms(al);
    for (const [key, site] of [['ab', cfg.site], ['bare', cfg.site + '-bare']]) {
      const r = await get(`/api/replay?site=${encodeURIComponent(site)}&minutes=10`);
      if (r && Array.isArray(r.frames)) store.seedHistory(key, r.frames);
    }
    lastUi = 0;
  }

  function startSource() { (cfg.src === 'mqtt' ? startMqtt : startDemo)(); }

  // ---------- trạng thái hiển thị ----------
  function view() {
    const S = store.sites[mode];
    if (replay && S.frames.length) {
      const f = S.frames[Math.min(replay.idx, S.frames.length - 1)];
      return { agvs: f.agvs, nodes: f.nodes, kpi: f.kpi, alarms: f.alarms.filter(a => a.state === 'RAISED'), t: f.t, frozen: !replay.playing, live: false };
    }
    return { agvs: [...S.agvs.values()], nodes: Object.fromEntries(S.nodes), kpi: S.kpi, alarms: store.activeAlarms(mode), t: null, frozen: false, live: true };
  }

  const fmt = (v, d = 1) => v == null || Number.isNaN(v) ? '–' : Number(v).toFixed(d);
  const pct = (arr, p) => { const a = arr.filter(v => v != null).sort((x, y) => x - y); return a.length ? a[Math.min(a.length - 1, Math.floor(p / 100 * a.length))] : null; };

  // KPI: lấy từ topic kpi; nếu nguồn chưa có (W5 chưa chạy) thì tự tính gần đúng từ fused.
  function kpiOf(key, v) {
    const S = store.sites[key];
    const k = v ? v.kpi : S.kpi;
    if (k) return k;
    const agvs = v ? v.agvs : [...S.agvs.values()];
    if (!agvs.length) return null;
    const on = agvs.filter(a => a.state !== 'OFFLINE');
    return {
      agv_total: agvs.length, agv_online: on.length, agv_pass: on.filter(a => a.dl_mbps != null && a.dl_mbps >= 5).length,
      dl_p5_mbps: pct(on.map(a => a.dl_mbps), 5), sinr_p5_db: pct(on.map(a => a.sinr), 5),
      rtt_p99_ms: pct(on.map(a => a.rtt_ms && a.rtt_ms.p99), 99), alarms_active: store.activeAlarms(key).length, _derived: true,
    };
  }

  function renderKpis(v) {
    const k = kpiOf(mode, v), o = kpiOf(mode === 'ab' ? 'bare' : 'ab');
    const other = mode === 'ab' ? 'cell trần' : 'AisleBeam';
    const tiles = {
      online: k && { val: `${k.agv_online}<em>/ ${k.agv_total}</em>`, cls: k.agv_online === k.agv_total ? 'good' : 'warn', sub: '' },
      pass: k && { val: `${k.agv_pass}<em>/ ${k.agv_online}</em>`, cls: k.agv_pass >= k.agv_online * 0.97 ? 'good' : k.agv_pass >= k.agv_online * 0.8 ? 'warn' : 'bad', sub: o ? `${other}: <i>${o.agv_pass}</i>` : '' },
      dl: k && { val: `${fmt(k.dl_p5_mbps)}<em>Mbps</em>`, cls: k.dl_p5_mbps == null ? '' : k.dl_p5_mbps >= 5 ? 'good' : 'bad', sub: o ? `${other}: <i>${fmt(o.dl_p5_mbps)}</i>` : '' },
      sinr: k && { val: `${fmt(k.sinr_p5_db)}<em>dB</em>`, cls: k.sinr_p5_db == null ? '' : k.sinr_p5_db >= 3 ? 'good' : k.sinr_p5_db >= 0 ? 'warn' : 'bad', sub: o ? `${other}: <i>${fmt(o.sinr_p5_db)}</i>` : '' },
      rtt: k && { val: `${fmt(k.rtt_p99_ms, 0)}<em>ms</em>`, cls: k.rtt_p99_ms == null ? '' : k.rtt_p99_ms <= 50 ? 'good' : 'bad', sub: o ? `${other}: <i>${fmt(o.rtt_p99_ms, 0)}</i>` : '' },
      alarm: k && (() => { const al = v.alarms; const crit = al.some(a => a.severity === 'crit'); return { val: `${al.length}`, cls: !al.length ? 'good' : crit ? 'bad' : 'warn', sub: o ? `${other}: <i>${o.alarms_active}</i>` : '' }; })(),
    };
    for (const el of document.querySelectorAll('.kpi')) {
      const t = tiles[el.dataset.k];
      el.className = 'kpi' + (t && t.cls ? ' ' + t.cls : '');
      el.querySelector('b').innerHTML = t ? t.val : '–';
      el.querySelector('small').innerHTML = t ? t.sub : '';
    }
  }

  // ---------- bảng 30 AGV ----------
  const rows = new Map();
  const SORT = {
    agv: a => a.agv, state: a => a.state, node: a => (a.node || '') + (a.beam_idx ?? ''),
    sinr: a => a.sinr ?? -99, dl: a => a.dl_mbps ?? -1, rtt: a => (a.rtt_ms && a.rtt_ms.p99) ?? 1e9, batt: a => (a.batt && a.batt.pct) ?? -1,
  };
  function renderFleet(v) {
    const tb = $('#fleet tbody');
    const list = v.agvs.slice().sort((a, b) => { const x = SORT[sortKey](a), y = SORT[sortKey](b); return (x < y ? -1 : x > y ? 1 : 0) * (sortAsc ? 1 : -1); });
    list.forEach((a, i) => {
      let tr = rows.get(a.agv);
      if (!tr) { tr = document.createElement('tr'); tr.dataset.agv = a.agv; tr.innerHTML = '<td></td><td></td><td></td><td class="num"></td><td class="num"></td><td class="num"></td><td class="num"></td>'; rows.set(a.agv, tr); }
      if (tb.children[i] !== tr) tb.insertBefore(tr, tb.children[i] || null);
      const off = a.state === 'OFFLINE', stale = v.live && a.age_ms && a.age_ms.ran > 3000;
      const c = tr.children, col = sinrColor(a.sinr, off || stale);
      c[0].innerHTML = `<span class="d" style="background:${col}"></span>${a.agv}${a.alarms && a.alarms.length ? '<span class="al">!</span>' : ''}`;
      c[1].textContent = a.state;
      c[2].textContent = a.node ? `${a.node} · ${a.beam_deg > 0 ? '+' : ''}${fmt(a.beam_deg)}°` : (mode === 'bare' && !off ? 'trần' : '–');
      c[3].innerHTML = `${fmt(a.sinr)}<span class="mini"><i style="width:${Math.max(0, Math.min(100, ((a.sinr ?? -5) + 5) / 30 * 100))}%;background:${col}"></i></span>`;
      const dl = a.dl_mbps; const dcol = dl == null ? MAP_COL.off : dl >= 5 ? MAP_COL.good : MAP_COL.bad;
      c[4].innerHTML = `${fmt(dl)}<span class="mini"><i style="width:${Math.min(100, (dl || 0) / 40 * 100)}%;background:${dcol}"></i></span>`;
      c[5].textContent = a.rtt_ms ? fmt(a.rtt_ms.p99, 0) : '–';
      const b = a.batt ? a.batt.pct : null; const bcol = b == null ? MAP_COL.off : b < 20 ? MAP_COL.bad : b < 40 ? MAP_COL.warn : MAP_COL.good;
      c[6].innerHTML = `${b == null ? '–' : Math.round(b) + '%'}<span class="mini"><i style="width:${b || 0}%;background:${bcol}"></i></span>`;
      for (const td of [c[3], c[4], c[5]]) td.classList.toggle('stale', !!stale);
      tr.classList.toggle('sel', a.agv === selected);
    });
    for (const [id, tr] of rows) if (!v.agvs.some(a => a.agv === id)) { tr.remove(); rows.delete(id); }
  }

  // ---------- chi tiết 1 xe + sparkline ----------
  function renderDetail(v) {
    if (!selected || !v.agvs.some(a => a.agv === selected)) {
      const al = v.agvs.find(a => a.alarms && a.alarms.length);
      selected = (v.agvs.find(a => a.agv === 'AGV-17') || al || v.agvs[0] || {}).agv || null;
      map.selected = selected;
    }
    const a = v.agvs.find(x => x.agv === selected);
    if (!a) return;
    $('#dName').textContent = a.agv;
    const st = $('#dState'); st.textContent = a.state; st.className = 'tag ' + a.state;
    $('#dTask').textContent = a.task ? 'nhiệm vụ ' + a.task : '';
    const ran = !(v.live && a.age_ms && a.age_ms.ran > 3000);
    const b = a.batt ? a.batt.pct : null;
    const rowsHtml = [
      ['Vị trí', `(${fmt(a.pos.x)}, ${fmt(a.pos.y)}) m${a.pos.v ? ` · ${fmt(a.pos.v)} m/s` : ''}`, true],
      ['Nút / beam', a.node ? `${a.node} · ${a.beam_deg > 0 ? '+' : ''}${fmt(a.beam_deg)}°` : (mode === 'bare' ? 'cell trần' : '–'), ran],
      ['RSRP / SINR', `${fmt(a.rsrp)} dBm / <b style="color:${sinrColor(a.sinr, a.state === 'OFFLINE')}">${fmt(a.sinr)}</b> dB`, ran],
      ['CQI / MCS / BLER', `${a.cqi ?? '–'} / ${a.mcs ?? '–'} / ${a.bler == null ? '–' : Math.round(a.bler * 100) + ' %'}`, ran],
      ['DL / UL', `${fmt(a.dl_mbps)} / ${fmt(a.ul_mbps)} Mbps`, ran],
      ['RTT p50 / p99', a.rtt_ms ? `${fmt(a.rtt_ms.p50)} / ${fmt(a.rtt_ms.p99, 0)} ms` : '–', true],
      ['Pin', b == null ? '–' : `${Math.round(b)} %${a.batt.eta_min ? ` (≈ ${fmt(a.batt.eta_min / 60)} h)` : ''}<span class="bar"><i style="width:${b}%;background:${b < 20 ? 'var(--bad)' : b < 40 ? 'var(--warn)' : 'var(--good)'}"></i></span>`, true],
    ];
    $('#dGrid').innerHTML = rowsHtml.map(([k, val, fresh]) => `<dt>${k}</dt><dd class="${fresh ? '' : 'stale'}">${val}</dd>`).join('');
    drawSpark(a, v);
  }

  function drawSpark(a, v) {
    const cv = $('#spark'), r = cv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    if (cv.width !== Math.round(r.width * dpr)) { cv.width = Math.round(r.width * dpr); cv.height = Math.round(r.height * dpr); }
    const c = cv.getContext('2d'); c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, r.width, r.height);
    let pts = store.sites[mode].spark.get(a.agv) || [];
    if (!v.live) { const t1 = v.t; pts = store.sites[mode].frames.filter(f => f.t <= t1 && f.t > t1 - 60000).map(f => { const x = f.agvs.find(z => z.agv === a.agv); return x ? [f.t, x.sinr, x.dl_mbps] : null; }).filter(Boolean); }
    if (pts.length < 2) return;
    const t1 = pts[pts.length - 1][0], t0 = t1 - 60000, W = r.width, H = r.height - 4;
    const dmax = Math.max(20, ...pts.map(p => p[2] || 0)) * 1.1;
    // ngưỡng 3 dB SINR
    const yS = s => H - (Math.max(-5, Math.min(30, s)) + 5) / 35 * H + 2, yD = d => H - d / dmax * H + 2;
    c.strokeStyle = 'rgba(255,111,89,.35)'; c.setLineDash([3, 3]); c.beginPath(); c.moveTo(0, yS(3)); c.lineTo(W, yS(3)); c.stroke(); c.setLineDash([]);
    const line = (idx, y, col) => { c.strokeStyle = col; c.lineWidth = 1.6; c.beginPath(); let m = false; for (const p of pts) { if (p[idx] == null) { m = false; continue; } const x = (p[0] - t0) / 60000 * W; m ? c.lineTo(x, y(p[idx])) : c.moveTo(x, y(p[idx])); m = true; } c.stroke(); };
    line(2, yD, '#f5b94a'); line(1, yS, '#9fe6ff');
  }

  // ---------- cảnh báo ----------
  function renderAlarms(v) {
    const S = store.sites[mode];
    const all = v.live ? [...S.alarms.values()] : v.alarms;
    const sevRank = { crit: 0, warn: 1, info: 2 };
    const list = all.slice().sort((a, b) => (a.state === 'RAISED' ? 0 : 1) - (b.state === 'RAISED' ? 0 : 1) || sevRank[a.severity] - sevRank[b.severity] || (b.t > a.t ? 1 : -1)).slice(0, 40);
    const act = v.alarms.length;
    const cnt = $('#alarmCount'); cnt.textContent = act; cnt.classList.toggle('hot', v.alarms.some(a => a.severity === 'crit'));
    const ul = $('#alarmList');
    const html = list.length ? list.map(a => {
      const tm = new Date(a.t).toLocaleTimeString('vi-VN', { hour12: false });
      return `<li class="${a.state === 'CLEARED' ? 'cleared' : ''}" data-agv="${a.target.kind === 'agv' ? a.target.id : ''}" title="${a.type}"><span class="sev ${a.severity}"></span><time>${tm}</time><span>${esc(a.msg || LABEL[a.type])}</span></li>`;
    }).join('') : '<li class="empty">Không có cảnh báo</li>';
    if (ul._html !== html) { ul.innerHTML = html; ul._html = html; }
  }
  const esc = s => String(s).replace(/[&<>"]/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));

  // ---------- phát lại ----------
  function updateReplayUi(v) {
    const S = store.sites[mode], sl = $('#replaySlider');
    sl.max = Math.max(0, S.frames.length - 1);
    if (replay) {
      if (replay.playing) { replay.idx = Math.min(replay.idx + 1, S.frames.length - 1); if (replay.idx >= S.frames.length - 1) return exitReplay(); }
      sl.value = replay.idx;
      $('#replayTime').textContent = new Date(v.t).toLocaleTimeString('vi-VN', { hour12: false }) + (replay.playing ? ' ▶' : ' ❚❚');
    }
  }
  function enterReplay() {
    const S = store.sites[mode]; if (S.frames.length < 4) return;
    replay = { idx: 0, playing: true };
    $('#replaySlider').hidden = false; $('#liveBtn').hidden = false; $('#replayBtn').textContent = '❚❚';
    document.body.classList.add('replaying');
  }
  function exitReplay() {
    replay = null;
    $('#replaySlider').hidden = true; $('#liveBtn').hidden = true; $('#replayBtn').textContent = '⟲ 10 phút'; $('#replayTime').textContent = '';
    document.body.classList.remove('replaying');
  }

  // ---------- vòng cập nhật ----------
  let lastUi = 0;
  function frame(now) {
    const v = view();
    if (now - lastUi > 500) {
      lastUi = now;
      updateReplayUi(v);
      const vv = view();
      for (const a of vv.agvs) map.target(a, now);
      renderKpis(vv); renderFleet(vv); renderDetail(vv); renderAlarms(vv);
      const t = vv.t || (vv.kpi && Date.parse(vv.kpi.t)) || (vv.agvs[0] && Date.parse(vv.agvs[0].t));
      $('#clock').textContent = t ? new Date(t).toLocaleTimeString('vi-VN', { hour12: false }) : '--:--:--';
      if (cfg.src === 'mqtt' && client && client.connected) setSrc(now && Date.now() - store.lastRx < 5000 ? 'live' : 'err', Date.now() - store.lastRx < 5000 ? 'LIVE · ' + cfg.site : 'CHỜ DỮ LIỆU');
    }
    map.mode = mode;
    map.draw(now, v);
    requestAnimationFrame(frame);
  }

  function setMode(m) {
    mode = m;
    document.querySelectorAll('.mode button').forEach(b => b.classList.toggle('on', b.dataset.mode === m));
    document.body.dataset.mode = m;
    $('#fanLegend').innerHTML = m === 'ab' ? '<i class="fan"></i>beam đang bật' : '<i class="dia"></i>small cell trần';
    map.pos.clear();
    if (replay) exitReplay();
    lastUi = 0;
  }

  // ---------- sự kiện ----------
  function bind() {
    document.querySelectorAll('.mode button').forEach(b => b.onclick = () => setMode(b.dataset.mode));
    addEventListener('keydown', e => { if (e.target.tagName === 'INPUT') return; if (e.key === 'b' || e.key === 'B') setMode(mode === 'ab' ? 'bare' : 'ab'); if (e.key === 'Escape' && replay) exitReplay(); });
    $('#fleet tbody').onclick = e => { const tr = e.target.closest('tr'); if (tr) { selected = map.selected = tr.dataset.agv; lastUi = 0; } };
    $('#fleet thead').onclick = e => {
      const th = e.target.closest('th'); if (!th) return;
      const k = th.dataset.s; if (sortKey === k) sortAsc = !sortAsc; else { sortKey = k; sortAsc = k === 'agv' || k === 'state' || k === 'node' || k === 'rtt'; }
      document.querySelectorAll('#fleet th').forEach(x => { x.classList.toggle('sorted', x.dataset.s === sortKey); x.classList.toggle('asc', x.dataset.s === sortKey && sortAsc); });
      lastUi = 0;
    };
    $('#alarmList').onclick = e => { const li = e.target.closest('li'); if (li && li.dataset.agv) { selected = map.selected = li.dataset.agv; lastUi = 0; } };
    $('#replayBtn').onclick = () => { if (!replay) enterReplay(); else { replay.playing = !replay.playing; $('#replayBtn').textContent = replay.playing ? '❚❚' : '▶'; } };
    $('#liveBtn').onclick = exitReplay;
    $('#replaySlider').oninput = e => { if (!replay) return; replay.idx = +e.target.value; replay.playing = false; $('#replayBtn').textContent = '▶'; lastUi = 0; };
    $('#evLose').onclick = () => { if (!sim) return; const on = sim.agvs.filter(a => a.lost <= 0); const a = on.find(x => x.agv === selected) || on[Math.floor(Math.random() * on.length)]; sim.loseAgv(a.agv, 8); selected = map.selected = a.agv; };
    $('#evBlock').onclick = () => { if (sim && selected) sim.blockAgv(selected, 10, 15); };
    $('#evSync').onclick = () => sim && sim.syncGlitch('N1', 3, 2);

    // chọn / kéo xe trên bản đồ (kéo chỉ có trong demo)
    const cv = $('#map'); let drag = null, parkTimer = {};
    const xy = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    cv.addEventListener('pointerdown', e => {
      const [px, py] = xy(e); const id = map.hit(px, py, view().agvs);
      if (id) { selected = map.selected = id; lastUi = 0; if (sim && !replay) { drag = id; cv.setPointerCapture(e.pointerId); } }
    });
    cv.addEventListener('pointermove', e => {
      const [px, py] = xy(e);
      cv.style.cursor = drag ? 'grabbing' : map.hit(px, py, view().agvs) ? (sim ? 'grab' : 'pointer') : 'default';
      if (!drag || !sim) return;
      const [x, y] = map.toWorld(px, py);
      sim.dragAgv(drag, Math.max(0.5, Math.min(reg.map.w - 0.5, x)), Math.max(0.5, Math.min(reg.map.d - 0.5, y)));
      const q = map.pos.get(drag); if (q) { q.fx = q.tx = q.x = x; q.fy = q.ty = q.y = y; }
    });
    cv.addEventListener('pointerup', () => {
      if (!drag) return; const id = drag; drag = null;
      clearTimeout(parkTimer[id]); parkTimer[id] = setTimeout(() => sim && sim.dropAgv(id), 25000); // đỗ 25 s rồi chạy tiếp
    });
    addEventListener('resize', () => map.resize());

    // hộp chọn nguồn
    const dlg = $('#srcDlg');
    $('#srcBtn').onclick = () => {
      dlg.querySelector(`input[value=${cfg.src}]`).checked = true;
      $('#brokerUrl').value = cfg.broker; $('#siteRoot').value = cfg.site;
      dlg.showModal();
    };
    dlg.addEventListener('close', () => {
      if (dlg.returnValue !== 'ok') return;
      cfg.src = dlg.querySelector('input[name=src]:checked').value;
      cfg.broker = $('#brokerUrl').value.trim() || cfg.broker; cfg.site = $('#siteRoot').value.trim() || 'wh1';
      localStorage.setItem('abm.src', JSON.stringify(cfg));
      rows.forEach(tr => tr.remove()); rows.clear(); map.pos.clear(); exitReplay();
      startSource();
    });
    const a3 = qs.get('app3d'); const l3 = $('#link3d'); if (a3) l3.href = a3; else l3.hidden = true;
  }

  (async function main() {
    reg = await loadRegistry();
    $('#siteName').textContent = (reg.name || 'Kho A').split(' (')[0];
    map = new MapView($('#map'), reg);
    map.selected = selected;
    bind(); setMode(mode);
    startSource();
    requestAnimationFrame(frame);
    window.__abm = { store, get sim() { return sim; }, setMode, map }; // để kiểm thử / quay video
  })();
})();
