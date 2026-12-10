// Phát một bản ghi JSONL (ví dụ `python -m aislesim run --stdout --fast --emit-fused` của W4)
// vào dashboard qua broker giả trong Playwright, rồi chụp màn hình.
//   node tools/check-jsonl.cjs <file.jsonl> [ts_bắt_đầu=0] [số_giây=20] [ảnh=/tmp/abm-jsonl.png] [mode=ab|bare]
const { chromium } = require('playwright');
const mp = require(process.env.MQTT_PACKET || 'mqtt-packet');
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '../../..');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.woff2': 'font/woff2' };
const [file, t0s = '0', durS = '20', shot = '/tmp/abm-jsonl.png', mode = 'ab'] = process.argv.slice(2);
const T0 = +t0s, DUR = +durS;
const recs = fs.readFileSync(file, 'utf8').split('\n').filter(l => l.startsWith('{')).map(l => JSON.parse(l)).filter(r => r.ts <= T0 + DUR);
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
  await p.route('http://abm.test/**', r => { let f = path.join(ROOT, new URL(r.request().url()).pathname); if (f.endsWith('/')) f += 'index.html'; if (!fs.existsSync(f)) return r.fulfill({ status: 404, body: '' }); r.fulfill({ status: 200, body: fs.readFileSync(f), contentType: TYPES[path.extname(f)] }); });
  let ws = null;
  await p.routeWebSocket('ws://broker.test:9001/', s => {
    ws = s; const parser = mp.parser({ protocolVersion: 4 });
    parser.on('packet', pk => {
      if (pk.cmd === 'connect') s.send(mp.generate({ cmd: 'connack', returnCode: 0, sessionPresent: false }));
      if (pk.cmd === 'subscribe') s.send(mp.generate({ cmd: 'suback', messageId: pk.messageId, granted: pk.subscriptions.map(() => 0) }));
      if (pk.cmd === 'pingreq') s.send(mp.generate({ cmd: 'pingresp' }));
    });
    s.onMessage(m => parser.parse(Buffer.from(m)));
  });
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto(`http://abm.test/system/dashboard/?src=mqtt&broker=ws://broker.test:9001/&site=wh1&mode=${mode}`);
  await p.waitForTimeout(1200);
  const send = r => ws.send(mp.generate({ cmd: 'publish', topic: r.topic, payload: Buffer.from(JSON.stringify(r.payload)), qos: 0, retain: false }));
  // phần trước T0 gửi dồn (như retain + lịch sử), phần sau phát theo thời gian thực
  recs.filter(r => r.ts < T0 && (r.retain || /\/(fused|kpi|status)$/.test(r.topic))).forEach(send);
  const live = recs.filter(r => r.ts >= T0); const start = Date.now();
  for (const r of live) { const wait = (r.ts - T0) * 1000 - (Date.now() - start); if (wait > 0) await p.waitForTimeout(wait); send(r); }
  await p.waitForTimeout(800);
  await p.screenshot({ path: shot });
  const st = await p.evaluate(() => ({ src: document.querySelector('#srcText').textContent, kpi: [...document.querySelectorAll('.kpi b')].map(e => e.textContent), rows: document.querySelectorAll('#fleet tbody tr').length, alarms: [...document.querySelectorAll('#alarmList li')].map(l => l.innerText.replace(/\n/g, ' ')).slice(0, 5) }));
  console.log(JSON.stringify({ sent: recs.length, st, errs }, null, 1));
  await b.close();
})();
