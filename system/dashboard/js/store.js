/* Kho trạng thái của dashboard: nhận bản tin theo chuẩn W0, giữ trạng thái cho cả hai gốc
 * ({site} và {site}-bare), lịch sử 60 s cho sparkline và 10 phút cho phát lại. */
(function (root) {
  'use strict';
  const HIST_S = 600;          // phát lại 10 phút
  const SPARK_S = 60;
  const FRAME_MS = 500;        // 2 Hz, khớp nhịp fused

  function SiteState() {
    this.agvs = new Map();     // agv -> fused mới nhất (+ _rx thời điểm nhận)
    this.nodes = new Map();    // node -> status mới nhất
    this.kpi = null;
    this.alarms = new Map();   // id -> alarm (RAISED còn bật, hoặc CLEARED gần đây)
    this.spark = new Map();    // agv -> [[t, sinr, dl]]
    this.frames = [];          // [{t, agvs: [fused...], nodes: {...}}]
    this.lastFrame = 0;
  }

  function Store(site) {
    this.setSite(site || 'wh1');
    this.listeners = [];
    this.msgCount = 0;
    this.lastRx = 0;
  }
  Store.prototype.setSite = function (site) {
    this.site = site;
    this.sites = { ab: new SiteState(), bare: new SiteState() };
  };
  Store.prototype.on = function (fn) { this.listeners.push(fn); };
  Store.prototype._emit = function (kind, key, data) { for (const fn of this.listeners) fn(kind, key, data); };

  Store.prototype.keyOf = function (topic) {
    const r = topic.split('/')[0];
    if (r === this.site) return 'ab';
    if (r === this.site + '-bare') return 'bare';
    return null;
  };

  // Nhận một bản tin MQTT (topic, payload là object hoặc chuỗi/bytes JSON).
  Store.prototype.ingest = function (topic, payload, now) {
    now = now || Date.now();
    const key = this.keyOf(topic);
    if (!key) return;
    let p = payload;
    if (typeof p !== 'object' || p instanceof Uint8Array) {
      try { p = JSON.parse(typeof p === 'string' ? p : new TextDecoder().decode(p)); } catch (e) { return; }
    }
    if (!p || p.v !== 1) return;
    this.msgCount++; this.lastRx = now;
    const S = this.sites[key];
    const parts = topic.split('/');
    if (parts[1] === 'agv' && parts[3] === 'fused') {
      p._rx = now;
      S.agvs.set(p.agv, p);
      let sp = S.spark.get(p.agv);
      if (!sp) S.spark.set(p.agv, sp = []);
      const tt = Date.parse(p.t) || now;
      sp.push([tt, p.sinr, p.dl_mbps]);
      while (sp.length && sp[0][0] < tt - SPARK_S * 1000) sp.shift();
      // đồng bộ cảnh báo từ trường alarms (bản tin alarm không retain, vào giữa chừng vẫn thấy)
      for (const type of p.alarms || []) {
        const has = [...S.alarms.values()].some(a => a.state === 'RAISED' && a.type === type && a.target.id === p.agv);
        if (!has) {
          const id = `${type}:${p.agv}:derived`;
          S.alarms.set(id, { id, t: p.t, type, state: 'RAISED', severity: type === 'KPI_DL' || type === 'AGV_LOST' ? 'crit' : type === 'LOW_BATT' ? 'info' : 'warn', target: { kind: 'agv', id: p.agv }, msg: `${p.agv} ${LABEL[type] || type}`, _derived: true, _rx: now });
        }
      }
      for (const [id, a] of S.alarms) if (a._derived && a.target.id === p.agv && !(p.alarms || []).includes(a.type)) S.alarms.delete(id);
      this._frame(key, tt);
      this._emit('agv', key, p);
    } else if (parts[1] === 'node' && parts[3] === 'status') {
      p._rx = now; S.nodes.set(p.node, p); this._emit('node', key, p);
    } else if (parts[1] === 'kpi') {
      p._rx = now; S.kpi = p; this._emit('kpi', key, p);
    } else if (parts[1] === 'alarm') {
      p._rx = now;
      // bản tin thật thay cho bản suy ra từ fused
      for (const [id, a] of S.alarms) if (a._derived && a.type === p.type && a.target.id === p.target.id) S.alarms.delete(id);
      S.alarms.set(p.id, p);
      // giữ tối đa 60 cảnh báo đã tắt, mỗi cái 2 phút
      const cl = [...S.alarms.values()].filter(a => a.state === 'CLEARED');
      for (const a of cl) if (now - a._rx > 120000) S.alarms.delete(a.id);
      cl.sort((a, b) => a._rx - b._rx).slice(0, Math.max(0, cl.length - 60)).forEach(a => S.alarms.delete(a.id));
      this._emit('alarm', key, p);
    }
  };

  // Chụp khung phát lại mỗi 500 ms (theo thời gian đo).
  Store.prototype._frame = function (key, tt) {
    const S = this.sites[key];
    if (tt - S.lastFrame < FRAME_MS) return;
    S.lastFrame = tt;
    S.frames.push({ t: tt, agvs: [...S.agvs.values()], nodes: Object.fromEntries(S.nodes), kpi: S.kpi, alarms: [...S.alarms.values()] });
    while (S.frames.length && S.frames[0].t < tt - HIST_S * 1000) S.frames.shift();
  };

  // Nạp lịch sử từ REST của W5 (/api/replay: {frames:[{t, agvs:[fused…]}]}) khi mới mở trang,
  // để phát lại 10 phút và sparkline có số ngay. Chỉ chèn những khung cũ hơn khung live đầu tiên.
  Store.prototype.seedHistory = function (key, frames) {
    const S = this.sites[key];
    const first = S.frames.length ? S.frames[0].t : Infinity;
    const old = frames.map(f => ({ t: Date.parse(f.t), agvs: f.agvs || [], nodes: {}, kpi: null, alarms: [] }))
      .filter(f => f.t && f.t < first && f.agvs.length);
    S.frames = old.concat(S.frames);
    for (const f of old) for (const a of f.agvs) {
      if (f.t < (old.length ? old[old.length - 1].t : 0) - SPARK_S * 1000) continue;
      let sp = S.spark.get(a.agv); if (!sp) S.spark.set(a.agv, sp = []);
      sp.push([f.t, a.sinr, a.dl_mbps]);
    }
    for (const sp of S.spark.values()) sp.sort((x, y) => x[0] - y[0]);
    return old.length;
  };

  // Nạp cảnh báo đang bật từ /api/alarms?active=1 (bản tin alarm không retain).
  Store.prototype.seedAlarms = function (list, now) {
    for (const r of list) {
      const key = this.keyOf((r.site || this.site) + '/alarm'); if (!key) continue;
      const S = this.sites[key]; if (S.alarms.has(r.id)) continue;
      S.alarms.set(r.id, { v: 1, t: r.raised_t, id: r.id, type: r.type, state: 'RAISED', severity: r.severity, target: r.target, value: r.value, threshold: r.threshold, msg: r.msg, _rx: now || Date.now() });
    }
  };

  Store.prototype.activeAlarms = function (key) {
    return [...this.sites[key].alarms.values()].filter(a => a.state === 'RAISED');
  };

  const LABEL = { LOW_SINR: 'SINR thấp', KPI_DL: 'DL dưới KPI', HIGH_RTT: 'RTT cao', AGV_LOST: 'mất kết nối', SYNC_MISS: 'lệch đồng bộ beam', LOW_BATT: 'pin yếu' };

  root.DashStore = { Store, LABEL, HIST_S, SPARK_S };
})(typeof self !== 'undefined' ? self : this);
