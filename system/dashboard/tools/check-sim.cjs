// Chạy bộ giả lập demo 5 phút (thời gian ảo), in mọi bản tin dạng JSONL rồi đưa cho
// contracts/contract.py kiểm schema:
//   node tools/check-sim.cjs | python ../contracts/contract.py --jsonl
const { Sim } = require('../js/sim.js');
const reg = require('../../contracts/config/registry.example.json');
const s = new Sim(reg, { seed: 7, t0: Date.parse('2026-12-10T08:00:00Z') });
s.on((topic, payload) => process.stdout.write(JSON.stringify({ topic, payload }) + '\n'));
for (let i = 0; i < 600; i++) {
  if (i === 100) s.loseAgv('AGV-05', 6);
  if (i === 120) s.blockAgv('AGV-09', 15, 15);
  if (i === 140) s.syncGlitch('N1', 3, 2);
  if (i === 200) s.dragAgv('AGV-17', 38.35, 20);
  if (i === 260) s.dropAgv('AGV-17');
  s.step();
}
