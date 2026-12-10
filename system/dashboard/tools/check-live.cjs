// Kiểm thử đường MQTT-over-WebSocket mà không cần broker: Playwright giả broker (routeWebSocket),
// bộ giả lập phía node phát bản tin W0 như W4/W5 sẽ phát. Cho AGV-05 mất kết nối rồi kiểm
// dashboard hiện LIVE, 30 dòng, 29/30 online, có cảnh báo.
//   npm i --no-save mqtt-packet && node tools/check-live.cjs   (cần playwright)
const { chromium } = require('playwright');
const mp = require(process.env.MQTT_PACKET || 'mqtt-packet');
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '../../..');
const { Sim } = require(ROOT + '/system/dashboard/js/sim.js');
const reg = require(ROOT + '/system/contracts/config/registry.example.json');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.woff2': 'font/woff2' };
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
  await p.route('http://abm.test/**', r => {
    let f = path.join(ROOT, decodeURIComponent(new URL(r.request().url()).pathname)); if (f.endsWith('/')) f += 'index.html';
    if (!fs.existsSync(f)) return r.fulfill({ status: 404, body: '' });
    r.fulfill({ status: 200, body: fs.readFileSync(f), contentType: TYPES[path.extname(f)] });
  });
  // REST W5 giả: 1 cảnh báo đang bật + 120 khung lịch sử (2 phút trước khi mở trang)
  const hist = new Sim(reg, { seed: 9, t0: Date.now() - 140000 }); const frames = []; const cur = new Map();
  hist.on((t, p) => { if (t.startsWith('wh1/') && t.endsWith('/fused')) cur.set(p.agv, p); });
  for (let i = 0; i < 240; i++) { hist.step(); if (i % 2) frames.push({ t: hist.iso(), agvs: [...cur.values()] }); }
  const apiHits = [];
  await p.route('http://broker.test:8080/**', r => {
    const u = new URL(r.request().url()); apiHits.push(u.pathname + u.search);
    const body = u.pathname === '/api/alarms' ? [{ id: 'SYNC_MISS:N2:20261210T080000Z', site: 'wh1', type: 'SYNC_MISS', severity: 'warn', target: { kind: 'node', id: 'N2' }, raised_t: new Date(Date.now() - 60000).toISOString(), cleared_t: null, value: 4, threshold: 0, msg: 'N2 lỡ lịch beam 4 slot trong 1 s', pos: null, sim: true }]
      : u.pathname === '/api/replay' && u.searchParams.get('site') === 'wh1' ? { site: 'wh1', frames } : { frames: [] };
    r.fulfill({ status: 200, contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: JSON.stringify(body) });
  });
  const subs = []; let wsRef = null;
  await p.routeWebSocket('ws://broker.test:9001/', ws => {
    wsRef = ws;
    const parser = mp.parser({ protocolVersion: 4 });
    parser.on('packet', pk => {
      if (pk.cmd === 'connect') ws.send(mp.generate({ cmd: 'connack', returnCode: 0, sessionPresent: false }));
      if (pk.cmd === 'subscribe') { pk.subscriptions.forEach(s => subs.push(s.topic)); ws.send(mp.generate({ cmd: 'suback', messageId: pk.messageId, granted: pk.subscriptions.map(() => 0) })); }
      if (pk.cmd === 'pingreq') ws.send(mp.generate({ cmd: 'pingresp' }));
    });
    ws.onMessage(m => parser.parse(Buffer.from(m)));
  });
  const errs = []; p.on('pageerror', e => errs.push('PAGEERR ' + e.message)); p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await p.goto('http://abm.test/system/dashboard/?src=mqtt&broker=ws://broker.test:9001/&site=wh1');
  await p.waitForTimeout(1500);
  const sim = new Sim(reg, { seed: 3, t0: Date.now() - 20000 });
  let n = 0;
  sim.on((topic, payload) => { if (wsRef) { wsRef.send(mp.generate({ cmd: 'publish', topic, payload: Buffer.from(JSON.stringify(payload)), qos: 0, retain: false })); n++; } });
  for (let i = 0; i < 40; i++) sim.step();
  const iv = setInterval(() => sim.step(), 500);
  await p.waitForTimeout(3000);
  sim.loseAgv('AGV-05', 8);
  await p.waitForTimeout(3000);
  const st = await p.evaluate(() => ({ src: document.querySelector('#srcText').textContent, kpi: [...document.querySelectorAll('.kpi b')].map(e => e.textContent), rows: document.querySelectorAll('#fleet tbody tr').length, alarms: document.querySelector('#alarmCount').textContent, demoHidden: document.querySelector('#demoBar').hidden, frames: __abm.store.sites.ab.frames.length, alarmText: document.querySelector('#alarmList').innerText }));
  await p.screenshot({ path: process.env.SHOT || '/tmp/abm-live.png' });
  clearInterval(iv);
  console.log(JSON.stringify({ subs, published: n, apiHits, st, errs }, null, 1));
  await b.close();
  const ok = st.rows === 30 && st.src.startsWith('LIVE') && st.kpi[0].startsWith('29') && +st.alarms >= 1 && st.demoHidden && st.frames > 120 && st.alarmText.includes('N2 lỡ lịch') && !errs.length;
  console.log(ok ? 'OK' : 'FAIL'); process.exit(ok ? 0 : 1);
})();
