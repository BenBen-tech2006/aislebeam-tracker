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
  const st = await p.evaluate(() => ({ src: document.querySelector('#srcText').textContent, kpi: [...document.querySelectorAll('.kpi b')].map(e => e.textContent), rows: document.querySelectorAll('#fleet tbody tr').length, alarms: document.querySelector('#alarmCount').textContent, demoHidden: document.querySelector('#demoBar').hidden }));
  await p.screenshot({ path: process.env.SHOT || '/tmp/abm-live.png' });
  clearInterval(iv);
  console.log(JSON.stringify({ subs, published: n, st, errs }, null, 1));
  await b.close();
  const ok = st.rows === 30 && st.src.startsWith('LIVE') && st.kpi[0].startsWith('29') && +st.alarms >= 1 && st.demoHidden && !errs.length;
  console.log(ok ? 'OK' : 'FAIL'); process.exit(ok ? 0 : 1);
})();
