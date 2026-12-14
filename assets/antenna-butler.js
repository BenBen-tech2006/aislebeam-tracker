// Mục "Butler 8×8" trong tab Anten: kết quả mô phỏng mạch tạo beam Butler 8×8 trên FR4 (full-wave HFSS, mô hình đường truyền).
// Dữ liệu: data/butler/butler.json (bảng phiên bản, ngân sách, nguồn, viết tay từ file kết quả),
// data/butler/sparams.json + layout_v2c.json (sinh bằng tools/butler/make_web_data.py từ file .s16p và geom của v2c).
// Mọi số là MÔ PHỎNG (HFSS 2018.2, mô hình đường truyền), chưa có số đo. Không thêm số giả vào đây.
import { lineChart, tok, esc, SERIES } from "./chart.js";

const DIR = "data/butler";
const fmtD = (d) => (d ? d.split("-").reverse().join("/") : "");
const sgn = (v, n = 1) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(n);
const num = (v, n = 2) => (v === null || v === undefined ? "—" : (+v).toFixed(n).replace("-", "−"));
const get = (f) => fetch(`${f}?t=${Date.now()}`).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${f}: ${r.status}`))));
const S = { B: null, SP: null, LAY: null, ANT: null, beam: 0, afMode: "v2c", afF: 3.8, host: null };

// ---------- tính từ S-param ----------
const dB10 = (p) => 10 * Math.log10(p);
const ilOf = (b, k) => -dB10(b.amp_db.reduce((s, a) => s + 10 ** (a[k] / 10), 0));
const beamIdx = (port) => S.B.ports.order.indexOf(port);
const beamColor = (port) => tok("viz-beam-" + beamIdx(port));
const idealDeg = (slope, f, dx) => {
  const x = -slope / (360 * dx / (299.792458 / f));
  return Math.abs(x) <= 1 ? (Math.asin(x) * 180) / Math.PI : NaN;
};
// Mặt cắt ngang của mảng 8 phần tử (đều, chưa π-pad) × cos^q θ, chuẩn hoá theo đỉnh của chính nó.
function afCut(re, im, f) {
  const { dx_mm: dx, q } = S.ANT, k = (2 * Math.PI) / (299.792458 / f), xs = [], ys = [];
  for (let t = -90; t <= 90; t += 0.2) {
    const th = (t * Math.PI) / 180; let a = 0, b = 0;
    for (let n = 0; n < 8; n++) { const p = k * dx * n * Math.sin(th); a += re[n] * Math.cos(p) - im[n] * Math.sin(p); b += re[n] * Math.sin(p) + im[n] * Math.cos(p); }
    xs.push(t); ys.push(20 * Math.log10(Math.hypot(a, b) * Math.max(Math.cos(th), 0) ** q + 1e-9));
  }
  const pk = Math.max(...ys); return { xs, ys: ys.map((y) => Math.max(-40, y - pk)), pk: xs[ys.indexOf(pk)] };
}
function sll(c) {
  const ys = c.ys, i0 = c.xs.indexOf(c.pk); let l = i0, r = i0;
  while (l > 0 && ys[l - 1] < ys[l]) l--; while (r < ys.length - 1 && ys[r + 1] < ys[r]) r++;
  return Math.max(-40, ...ys.slice(0, l), ...ys.slice(r + 1));
}
function excitation(b, fi, ideal) {
  if (ideal) { const re = [], im = []; for (let n = 0; n < 8; n++) { re.push(Math.cos((n * b.slope_ideal * Math.PI) / 180)); im.push(Math.sin((n * b.slope_ideal * Math.PI) / 180)); } return { re, im }; }
  const re = [], im = []; for (let n = 0; n < 8; n++) { const A = 10 ** (b.amp_db[n][fi] / 20), p = (b.phase_deg[n][fi] * Math.PI) / 180; re.push(A * Math.cos(p)); im.push(A * Math.sin(p)); }
  return { re, im };
}

// ---------- các khối giao diện ----------
const ok = (v, lim, dir = "max") => (dir === "max" ? v <= lim : v >= lim);
const METRICS = [
  { key: "il", name: "Suy hao max", unit: "dB", dir: "max", dec: 2 }, { key: "amp", name: "Lệch biên độ", unit: "dB", dir: "max", dec: 1 },
  { key: "phase", name: "Sai pha", unit: "°", dir: "max", dec: 1 }, { key: "s11", name: "S11", unit: "dB", dir: "min", dec: 1 },
];
const passOf = (m, v) => v <= S.B.spec[m.key]; // mọi chỉ tiêu đều dạng "≤ ngưỡng" (S11 ngưỡng −10 dB)
function kpiCard(m, c) {
  const lim = S.B.spec[m.key], v = c[m.key], good = passOf(m, v), gap = Math.abs(v - lim);
  const pos = m.key === "s11" ? Math.min(-v / (2 * -lim), 1) : Math.min(v / (2 * lim), 1);
  const u = m.unit === "°" ? "°" : ` ${m.unit}`, tgt = `≤ ${num(lim, m.key === "il" ? 1 : 0)}${u}`, delta = good ? `Dư ${num(gap, m.dec)}${u}` : `Vượt ${num(gap, m.dec)}${u}`;
  return `<div class="bt-kpi ${good ? "ok" : "bad"}"><div class="bt-kh"><span>${m.name}</span><i class="bt-ic" aria-hidden="true">${good ? "✓" : "✗"}</i></div>
    <div class="bt-kv">${num(v, m.dec)}<small class="${m.unit === "°" ? "deg" : ""}">${m.unit}</small></div>
    <div class="bt-kt">Chỉ tiêu ${tgt}</div>
    <div class="bt-gauge"><i style="width:${Math.max(pos * 100, 3).toFixed(1)}%"></i><u></u></div>
    <div class="bt-kd"><b>${good ? "Đạt" : "Chưa đạt"}</b> · ${delta}</div></div>`;
}
function kpis() {
  const c = S.B.versions.find((v) => v.current), n = METRICS.filter((m) => passOf(m, c[m.key])).length;
  return { score: `<div class="bt-score ${n === METRICS.length ? "ok" : n ? "mid" : "bad"}"><b>${n}/${METRICS.length}</b><span>chỉ tiêu đạt</span></div>`,
    cards: `<div class="bt-kpis">${METRICS.map((m) => kpiCard(m, c)).join("")}<div class="bt-kpi neutral"><div class="bt-kh"><span>Cách ly</span></div><div class="bt-kv">${num(c.iso, 1)}<small>dB</small></div><div class="bt-kt">Chưa có chỉ tiêu</div><div class="bt-kd">Ghi lại để theo dõi</div></div></div>` };
}
function layoutSvg() {
  const L = S.LAY, [x0, y0, x1, y1] = L.board_mm, pad = 16, W = x1 - x0 + 2 * pad, H = y1 - y0 + 2 * pad;
  const P = (p) => `${(p[0] - x0 + pad).toFixed(2)},${(y1 - p[1] + pad).toFixed(2)}`;
  const ring = (pts) => `M${pts.map(P).join("L")}Z`;
  const lab = L.ports.map((p) => {
    const left = p.name[0] === "B" && p.x < (x0 + x1) / 2, right = p.name[0] === "B" && !left;
    const tx = p.x - x0 + pad + (left ? -3 : right ? 3 : 0), ty = y1 - p.y + pad + (p.name[0] === "A" ? -4.2 : 1.8);
    return `<circle cx="${(p.x - x0 + pad).toFixed(2)}" cy="${(y1 - p.y + pad).toFixed(2)}" r="1.5" class="bt-pt" style="fill:var(--ab-neutral-surface);stroke:var(--ab-neutral-ink);stroke-width:.5"/><text x="${tx.toFixed(2)}" y="${ty.toFixed(2)}" text-anchor="${left ? "end" : right ? "start" : "middle"}" class="bt-lab" font-size="5.4" style="font-weight:700;font-family:var(--ab-font-body);fill:var(--ab-neutral-ink)">${p.name}</text>`;
  }).join("");
  return `<svg class="bt-layout" viewBox="0 0 ${W.toFixed(1)} ${H.toFixed(1)}" role="img" aria-label="Layout Butler 8×8 v2c, board ${(x1 - x0).toFixed(1)} × ${(y1 - y0).toFixed(1)} mm">
    <rect x="${pad / 2}" y="${pad / 2}" width="${(x1 - x0 + pad).toFixed(1)}" height="${(y1 - y0 + pad).toFixed(1)}" rx="3" class="bt-board" style="fill:var(--ab-scene-ground-light);opacity:.22"/>
    <path d="${ring(L.outline)}${L.holes.map(ring).join("")}" fill-rule="evenodd" class="bt-cu" style="fill:var(--ab-scene-copper)"/>${lab}</svg>`;
}
const flow = () => `<div class="bt-flow" aria-label="Sơ đồ khối Butler 8×8">${[
  ["B1…B8", "8 cổng beam", "io"], ["Tầng 1", "4 hybrid"], ["Khe A", "2 crossover · trễ 45°"], ["Tầng 2", "4 hybrid"], ["Khe B", "0 crossover khi gập · trễ 0/22.5/45/67.5°"], ["Tầng 3", "4 hybrid"], ["A1…A8", "8 cổng ra → cáp đồng pha → 8 cột", "io"],
].map(([a, b, c]) => `<div class="bt-st ${c || ""}"><b>${a}</b><span>${b}</span></div>`).join('<i class="bt-ar" aria-hidden="true">→</i>')}</div>`;

function versionsTable() {
  const sp = S.B.spec, kindLbl = { plan: "Chỉ tiêu", tl: "Mô hình", circuit: "Mô hình", layout: "Mô hình", fullwave: "Full-wave" };
  const chip = (v, lim, dec, l) => (v === null ? "<td>—</td>" : `<td class="bt-n" data-l="${l}"><span class="bt-c ${v <= lim ? "ok" : "bad"}">${v <= lim ? "✓" : "✗"} ${num(v, dec)}</span></td>`);
  const rows = S.B.versions.map((v) => {
    if (v.kind === "plan") return `<tr class="plan"><td><b>${esc(v.label)}</b><div class="hint">${esc(v.note)}</div></td><td class="bt-n" data-l="Suy hao">${num(v.il, 1)}</td><td class="bt-n" data-l="Biên độ">${num(v.amp, 1)}</td><td class="bt-n" data-l="Sai pha">${num(v.phase, 0)}</td><td class="bt-n" data-l="S11">${num(v.s11, 0)}</td><td class="bt-n" data-l="Cách ly">—</td><td data-l="Kết luận"><span class="pill">Mục tiêu</span></td></tr>`;
    const pass = v.il <= sp.il && v.amp <= sp.amp && v.phase <= sp.phase && v.s11 <= sp.s11, n = [v.il <= sp.il, v.amp <= sp.amp, v.phase <= sp.phase, v.s11 <= sp.s11].filter(Boolean).length;
    return `<tr class="${v.current ? "cur" : ""}"><td><b>${esc(v.label)}</b> ${v.current ? '<span class="pill">tốt nhất full-wave</span>' : ""}<div class="hint">${esc(kindLbl[v.kind])}${v.board ? ` · ${esc(v.board)} mm` : ""} · ${esc(v.note)}</div></td>
      ${chip(v.il, sp.il, 2, "Suy hao")}${chip(v.amp, sp.amp, 2, "Biên độ")}${chip(v.phase, sp.phase, 1, "Sai pha")}${chip(v.s11, sp.s11, 1, "S11")}<td class="bt-n" data-l="Cách ly">${num(v.iso, 1)}</td>
      <td data-l="Kết luận">${pass ? '<span class="pill ok">✓ Đạt</span>' : `<span class="pill bad">✗ ${n}/4 đạt</span>`}</td></tr>`;
  }).join("");
  return `<div style="overflow-x:auto"><table class="spec bt-tab bt-ver"><thead><tr><th>Phiên bản</th><th>Suy hao max<div class="hint">≤ ${sp.il} dB</div></th><th>Lệch biên độ<div class="hint">≤ ${sp.amp} dB</div></th><th>Sai pha<div class="hint">≤ ${sp.phase}°</div></th><th>S11<div class="hint">≤ ${num(sp.s11, 0)} dB</div></th><th>Cách ly<div class="hint">dB</div></th><th>Kết luận</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="hint">Ô xanh đạt, ô đỏ chưa đạt chỉ tiêu ở đầu cột. Dải 3.7–3.9 GHz.</p>`;
}
function freqCharts() {
  const f = S.SP.freq_ghz, bs = S.SP.beams, common = { xLabel: "Tần số (GHz)", band: S.SP.band_ghz };
  const series = (fn) => bs.map((b) => ({ name: `${b.port} (${sgn(S.B.theta_v2c[b.port])}°)`, x: f, y: fn(b), color: beamColor(b.port) })).sort((p, q) => beamIdx(p.name.slice(0, 2)) - beamIdx(q.name.slice(0, 2)));
  lineChart(document.getElementById("btIl"), { ...common, series: series((b) => f.map((_, k) => ilOf(b, k))), yLabel: "Suy hao (dB)", limit: { y: S.B.spec.il, label: `ngưỡng ${S.B.spec.il} dB` } });
  lineChart(document.getElementById("btS11"), { ...common, series: series((b) => b.s11_db), yLabel: "S11 (dB)", limit: { y: S.B.spec.s11, label: "−10 dB" } });
  const b = bs[S.beam], outs = S.SP.outputs;
  document.getElementById("btSelT").textContent = `${b.port} (${sgn(S.B.theta_v2c[b.port])}°)`;
  lineChart(document.getElementById("btAmp"), { ...common, series: outs.map((o, n) => ({ name: o, x: f, y: b.amp_db[n], color: SERIES[n] })), yLabel: "|S| tới cổng ra (dB)", limit: { y: -9.03, label: "lý tưởng −9.03 dB" } });
  lineChart(document.getElementById("btPh"), { ...common, series: [...outs.map((o, n) => ({ name: o, x: f, y: b.phase_err_deg[n], color: SERIES[n] })), { name: "", x: f, y: f.map(() => -S.B.spec.phase), muted: true }], yLabel: "Sai pha (°)", limit: { y: S.B.spec.phase, label: `±${S.B.spec.phase}°` } });
}
function beamTable(fi) {
  const f = S.SP.freq_ghz[fi], dx = S.ANT.dx_mm;
  const rows = S.B.ports.order.map((port, idx) => {
    const b = S.SP.beams.find((x) => x.port === port), id = excitation(b, fi, true), rl = excitation(b, fi, false), ci = afCut(id.re, id.im, f), cr = afCut(rl.re, rl.im, f);
    const inb = S.SP.freq_ghz.map((g, k) => k).filter((k) => S.SP.freq_ghz[k] >= 3.7 - 1e-9 && S.SP.freq_ghz[k] <= 3.9 + 1e-9);
    const pe = Math.max(...inb.flatMap((k) => b.phase_err_deg.map((a) => Math.abs(a[k])))), im = Math.max(...inb.map((k) => Math.max(...b.amp_db.map((a) => a[k])) - Math.min(...b.amp_db.map((a) => a[k]))));
    return `<tr><td><span class="bdot" style="background:${tok("viz-beam-" + idx)}"></span><b>${port}</b> <span class="hint">beam ${idx}</span></td><td class="bt-n">${sgn(idealDeg(b.slope_ideal, f, dx))}°</td><td class="bt-n">${sgn(cr.pk - ci.pk)}°</td><td class="bt-n">${num(sll(ci), 1)}</td><td class="bt-n"><b>${num(sll(cr), 1)}</b></td><td class="bt-n">${num(ilOf(b, fi))}</td><td class="bt-n">${num(im)}</td><td class="bt-n">${num(pe, 1)}</td></tr>`;
  }).join("");
  return `<div style="overflow-x:auto"><table class="spec bt-tab"><thead><tr><th>Cổng beam</th><th>Góc lý tưởng</th><th>Lệch góc của v2c</th><th>SLL lý tưởng (dB)</th><th>SLL v2c (dB)</th><th>Suy hao (dB)</th><th>Lệch biên độ trong băng (dB)</th><th>Sai pha trong băng (°)</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}
function drawAf() {
  const fi = S.SP.freq_ghz.findIndex((x) => Math.abs(x - S.afF) < 1e-6), f = S.afF, ideal = S.afMode === "ideal";
  const series = S.B.ports.order.map((port, idx) => { const b = S.SP.beams.find((x) => x.port === port), e = excitation(b, fi, ideal), c = afCut(e.re, e.im, f); return { name: `${port} (${sgn(idealDeg(b.slope_ideal, f, S.ANT.dx_mm))}°)`, x: c.xs, y: c.ys, color: tok("viz-beam-" + idx) }; });
  lineChart(document.getElementById("btAf"), { series, xLabel: "θ (độ)", yLabel: "dB (chuẩn hoá theo đỉnh từng beam)", yMin: -40, yMax: 2, limit: { y: -13, label: "SLL −13 dB" } });
  document.getElementById("btBeamTab").innerHTML = beamTable(fi);
  document.querySelectorAll("[data-afm]").forEach((x) => x.classList.toggle("on", x.dataset.afm === S.afMode));
  document.querySelectorAll("[data-aff]").forEach((x) => x.classList.toggle("on", +x.dataset.aff === S.afF));
}
function budget() {
  const g = S.B.budget, ant = g.gain_dbi, circ = (b) => g.cable_db + g.sp8t_db + b + g.feed_db, e = (b, gain) => g.p_radio_dbm - circ(b) + gain;
  const lo = (gain) => e(g.butler_v2c_max_db, gain), hi = (gain) => e(g.butler_v2c_avg_db, gain);
  const rng = (a, b) => `${num(a, 1)}–${num(b, 1)}`;
  const bars = [["Small cell trần ×3", g.small_cell_eirp_dbm, g.small_cell_eirp_dbm, "viz-scheme-smallcell3", 1], ["AisleBeam, kế hoạch v7 (Butler 2.0 dB)", e(g.butler_plan_db, ant.b7_6), e(g.butler_plan_db, ant.b7_6), "viz-scheme-aislebeam", 1], ["AisleBeam, Butler v2c (3.6–3.9 dB)", lo(ant.b7_6), hi(ant.b7_6), "viz-scheme-aislebeam", .6]];
  const scale = (v) => `${(Math.max(v, 0) / 36 * 100).toFixed(1)}%`;
  return `<div class="grid g2"><div class="card"><h2>Ngân sách suy hao và EIRP (beam ±7.6° / ±41.1°)</h2><div style="overflow-x:auto"><table class="spec bt-tab bt-nomin"><thead><tr><th></th><th>Kế hoạch v7</th><th>Butler v2c</th></tr></thead><tbody>
    <tr><td>Công suất cổng radio</td><td class="bt-n">${num(g.p_radio_dbm, 1)} dBm</td><td class="bt-n">${num(g.p_radio_dbm, 1)} dBm</td></tr>
    <tr><td>Cáp, đầu nối</td><td class="bt-n">−${num(g.cable_db, 1)}</td><td class="bt-n">−${num(g.cable_db, 1)}</td></tr>
    <tr><td>Switch SP8T</td><td class="bt-n">−${num(g.sp8t_db, 1)}</td><td class="bt-n">−${num(g.sp8t_db, 1)}</td></tr>
    <tr><td><b>Butler 8×8</b></td><td class="bt-n">−${num(g.butler_plan_db, 1)}</td><td class="bt-n"><b>−${rng(g.butler_v2c_avg_db, g.butler_v2c_max_db)}</b></td></tr>
    <tr><td>Chia dọc 1:2, feed</td><td class="bt-n">−${num(g.feed_db, 1)}</td><td class="bt-n">−${num(g.feed_db, 1)}</td></tr>
    <tr class="grp"><td>Tổng suy hao mạch (dB)</td><td class="bt-n">−${num(circ(g.butler_plan_db), 1)}</td><td class="bt-n">−${rng(circ(g.butler_v2c_avg_db), circ(g.butler_v2c_max_db))}</td></tr>
    <tr><td>Gain mảng, taper B (dBi)</td><td class="bt-n">${num(ant.b7_6, 1)} / ${num(ant.b41_1, 1)}</td><td class="bt-n">${num(ant.b7_6, 1)} / ${num(ant.b41_1, 1)}</td></tr>
    <tr class="grp"><td>EIRP (dBm)</td><td class="bt-n"><b>${num(e(g.butler_plan_db, ant.b7_6), 1)} / ${num(e(g.butler_plan_db, ant.b41_1), 1)}</b></td><td class="bt-n"><b>${rng(lo(ant.b7_6), hi(ant.b7_6))} / ${rng(lo(ant.b41_1), hi(ant.b41_1))}</b></td></tr></tbody></table></div>
    <p class="hint">${esc(g.note)} Cột v2c lấy suy hao trung bình tại 3.8 GHz và lớn nhất trong băng. Nguồn: ${esc(g.source)}.</p></div>
    <div class="card"><h2>EIRP beam ±7.6° so với small cell</h2><div class="bt-eirp">${bars.map(([n, a, b, c, op]) => `<div class="bt-er"><span>${esc(n)}</span><div class="bt-eb"><i style="width:${scale(a)};background:var(${"--ab-" + c});opacity:${op}"></i></div><b>${a === b ? num(a, 1) : rng(a, b)} dBm</b></div>`).join("")}</div>
    <h2 style="margin-top:16px">Ảnh hưởng tới hệ thống (sim8, mô phỏng)</h2><table class="kv bt-sys"><thead><tr><td></td><td class="hint">${esc(S.B.system.head_a)}</td><td class="hint">${esc(S.B.system.head_b)}</td></tr></thead><tbody>${S.B.system.rows.map((r) => `<tr><td>${esc(r.label)}</td><td><b>${esc(r.a)}</b></td><td><b>${esc(r.b)}</b></td></tr>`).join("")}</tbody></table>
    <p class="hint">${esc(S.B.system.note)} Nguồn: ${esc(S.B.system.source)}.</p></div></div>`;
}

// ---------- khung trang ----------
function loadCss() {
  const href = new URL("./antenna-butler.css?v=20261214b3", import.meta.url).href;
  if (document.querySelector(`link[href="${href}"]`)) return Promise.resolve();
  return new Promise((res) => { const l = document.createElement("link"); l.rel = "stylesheet"; l.href = href; l.onload = l.onerror = res; document.head.appendChild(l); });
}
export async function renderButler(host) {
  S.host = host; await loadCss(); host.innerHTML = `<div class="card">Đang tải dữ liệu Butler…</div>`;
  try {
    const [B, SP, LAY, ANT] = await Promise.all([get(`${DIR}/butler.json`), get(`${DIR}/sparams.json`), get(`${DIR}/layout_v2c.json`), get("data/antenna/antenna.json")]);
    Object.assign(S, { B, SP, LAY, ANT: { dx_mm: ANT.design.array.dx_mm, q: ANT.design.element_pattern_q } });
  } catch (e) { host.innerHTML = `<div class="card">Không tải được dữ liệu Butler: ${esc(e.message)}</div>`; return; }
  const cur = S.B.versions.find((v) => v.current), A = S.B.assumptions, K = kpis();
  host.innerHTML = `
  <div class="bt-warn">Toàn bộ số trên mục này là <b>mô phỏng</b> (HFSS 2018.2 full-wave và mô hình đường truyền), chưa có số đo. Chất nền giả định: ${esc(A.substrate)}; εr và h của tấm lab chưa đo.</div>
  <div class="card"><div class="bt-head"><div><div class="bt-stg">${esc(cur.label)} trên FR4</div><div class="hint">Mô phỏng · dải ${A.band_ghz[0]}–${A.band_ghz[1]} GHz, xấu nhất trong 8 cổng beam · cập nhật ${fmtD(S.B.updated)}</div></div>${K.score}</div>${K.cards}
    <p class="hint bt-note">Suy hao: ngưỡng nghiệm thu ${S.B.spec.il} dB (kế hoạch v7 dùng ${S.B.spec.il_plan} dB). ${esc(S.B.stage)}</p></div>
  <div class="card" style="margin-top:16px"><h2>Bố cục gập v2c (đã chạy full-wave)</h2>${flow()}${layoutSvg()}
    <p class="hint">Hình học đúng như đã chạy HFSS (cổng lumped ở đầu đường, chưa có pad SMA). Board ${S.B.versions.find((v) => v.current).board} mm, đồng mặt trên, mặt dưới ground. B1…B4 ở mép trái, B5…B8 ở mép phải, A1…A8 đứng giữa board. Nguồn: ${esc(S.LAY.source)}.</p>
    <details class="real-how"><summary><h2>So sánh: layout v1 (bố cục một chiều, 8 crossover)</h2></summary><figure class="fig bt-v1"><img src="${DIR}/img/layout_v1.png" alt="Layout Butler v1" loading="lazy"><figcaption>Layout v1 (system/rf/butler/layout/butler_layout.png), 151.6 × 92.8 mm. Full-wave v1 hỏng (suy hao 8.8 dB, lệch biên độ 30 dB).</figcaption></figure></details></div>
  <div class="card" style="margin-top:16px"><h2>Các phiên bản so với chỉ tiêu</h2>${versionsTable()}</div>
  <div class="grid g2" style="margin-top:16px"><div class="card"><h2>Suy hao theo tần số, 8 beam (v2c)</h2><div id="btIl" class="chart"></div></div><div class="card"><h2>S11 theo tần số, 8 beam (v2c)</h2><div id="btS11" class="chart"></div></div></div>
  <div class="card" style="margin-top:16px"><div class="card-h"><h2>Biên độ và sai pha 8 cổng ra khi kích <span id="btSelT"></span></h2><div class="seg" id="btSel" role="tablist" aria-label="Chọn cổng beam">${S.SP.beams.map((b, i) => `<button role="tab" data-bs="${i}">${b.port}</button>`).join("")}</div></div>
    <div class="grid g2"><div id="btAmp" class="chart"></div><div id="btPh" class="chart"></div></div>
    <p class="hint">Mỗi đường là một cổng ra A1…A8 (cột anten). Biên độ lý tưởng −9.03 dB (chia đều 1/8 công suất). Sai pha là pha cổng ra trừ dốc pha lý tưởng của beam, đã bỏ phần pha chung.</p></div>
  <div class="card" style="margin-top:16px"><div class="card-h"><h2>8 beam từ S-param thật</h2><div class="bt-ctl"><div class="seg" role="group" aria-label="Nguồn kích thích"><button data-afm="ideal">Lý tưởng</button><button data-afm="v2c">v2c full-wave</button></div><div class="seg" role="group" aria-label="Tần số">${[3.7, 3.8, 3.9].map((x) => `<button data-aff="${x}">${x} GHz</button>`).join("")}</div></div></div>
    <div id="btAf" class="chart"></div><div id="btBeamTab" style="margin-top:12px"></div>
    <p class="hint">Mặt cắt ngang AF của 8 cột (bước ${S.ANT.dx_mm} mm) × cos<sup>${S.ANT.q}</sup>θ, biên độ đều, chưa có π-pad taper và SP8T. "v2c" dùng biên độ và pha thật của 8 cổng ra; "lý tưởng" dùng dốc pha lý tưởng, biên độ bằng nhau. SLL tính trên cùng mặt cắt này nên có thể lệch khoảng 1 dB so với sim8. Đây là cách xem lệch biên độ và sai pha làm beam và SLL xấu đi bao nhiêu, chưa phải đồ thị bức xạ HFSS của mảng. Màu beam theo quy ước beam_idx.</p></div>
  <div style="margin-top:16px">${budget()}</div>
  <div class="grid g2" style="margin-top:16px"><div class="card"><h2>Hướng đang cân nhắc</h2><div class="bt-opts">${S.B.options.map((o) => `<div class="bt-opt"><b>${esc(o.title)}</b> <span class="pill ${o.status === "Cần Ben quyết" ? "soon" : ""}">${esc(o.status)}</span><div class="hint">${esc(o.text)}</div></div>`).join("")}</div>
      <h2 style="margin-top:14px">Còn thiếu</h2><ul class="bt-todo">${S.B.todo.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></div>
    <div class="card"><h2>Nguồn và file</h2><table class="kv">${S.B.files.map((f) => `<tr><td><code>${esc(f.path)}</code></td><td>${esc(f.text)}</td></tr>`).join("")}</table>
      <p class="hint">Giả định: ${esc(A.note)}</p></div></div>`;
  const sel = () => host.querySelectorAll("[data-bs]").forEach((x) => x.classList.toggle("on", +x.dataset.bs === S.beam));
  host.querySelector("#btSel").addEventListener("click", (e) => { const b = e.target.closest("[data-bs]"); if (!b) return; S.beam = +b.dataset.bs; sel(); freqCharts(); });
  host.querySelector(".bt-ctl").addEventListener("click", (e) => { const m = e.target.closest("[data-afm]"), f = e.target.closest("[data-aff]"); if (m) S.afMode = m.dataset.afm; if (f) S.afF = +f.dataset.aff; if (m || f) drawAf(); });
  sel(); freqCharts(); drawAf();
}
