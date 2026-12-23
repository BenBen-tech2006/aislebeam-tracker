// Mục "Butler 8×8" trong tab Anten: kết quả mô phỏng mạch tạo beam Butler 8×8 trên FR4 (full-wave HFSS, mô hình đường truyền).
// Dữ liệu: data/butler/butler.json (bảng phiên bản, ngân sách, nguồn, viết tay từ file kết quả),
// data/butler/sparams.json (vòng 8 v9-g07 + SMA), sparams_bare.json (board trần), layout_v9g07.json (sinh bằng tools/butler/make_web_data.py
// từ .s16p và Gerber)).
// Mọi số là MÔ PHỎNG (HFSS 2018.2, mô hình đường truyền), chưa có số đo. Không thêm số giả vào đây.
import { lineChart, tok, esc, SERIES } from "./chart.js";

const DIR = "data/butler";
const fmtD = (d) => (d ? d.split("-").reverse().join("/") : "");
const portLbl = (p) => (S.B.theta[p] == null ? `${p} (tải 50 Ω)` : `${p} (${sgn(S.B.theta[p])}°)`);
const sgn = (v, n = 1) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(n);
const num = (v, n = 2) => (v === null || v === undefined ? "—" : (+v).toFixed(n).replace("-", "−"));
const get = (f) => fetch(`${f}?t=${Date.now()}`).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${f}: ${r.status}`))));
const S = { B: null, SP: null, SPS: {}, LAY: null, beam: 0, src: "sma", host: null };
const SRC = { sma: { id: "v9g07_sma", file: "sparams.json", lbl: "Có 16 SMA" }, bare: { id: "v9g07_bare", file: "sparams_bare.json", lbl: "Board trần" } };
const curVer = () => S.B.versions.find((v) => v.id === SRC[S.src].id);

// ---------- tính từ S-param ----------
const dB10 = (p) => 10 * Math.log10(p);
const ilOf = (b, k) => -dB10(b.amp_db.reduce((s, a) => s + 10 ** (a[k] / 10), 0));
const beamIdx = (port) => S.B.ports.order.indexOf(port);
const beamColor = (port) => tok("viz-beam-" + beamIdx(port));

// ---------- các khối giao diện ----------
const ok = (v, lim, dir = "max") => (dir === "max" ? v <= lim : v >= lim);
const METRICS = [
  { key: "il", name: "Suy hao max", unit: "dB", dir: "max", dec: 2 }, { key: "amp", name: "Lệch biên độ", unit: "dB", dir: "max", dec: 2 },
  { key: "phase", name: "Sai pha", unit: "°", dir: "max", dec: 1 }, { key: "s11", name: "S11", unit: "dB", dir: "min", dec: 1 },
  { key: "iso", name: "Cách ly", unit: "dB", dir: "min", dec: 1 },
];
const passOf = (m, v) => v <= S.B.spec[m.key]; // mọi chỉ tiêu đều dạng "≤ ngưỡng" (S11 và cách ly ≤ −15 dB)
function kpiCard(m, c) {
  const lim = S.B.spec[m.key], v = c[m.key], good = passOf(m, v), gap = Math.abs(v - lim);
  const pos = Math.min(v / (2 * lim), 1); // v và lim cùng dấu; vạch giữa là ngưỡng
  const u = m.unit === "°" ? "°" : ` ${m.unit}`, tgt = `≤ ${num(lim, m.key === "il" ? 1 : 0)}${u}`, delta = good ? `Dư ${num(gap, m.dec)}${u}` : `Vượt ${num(gap, m.dec)}${u}`;
  return `<div class="bt-kpi ${good ? "ok" : "bad"}"><div class="bt-kh"><span>${m.name}</span><i class="bt-ic" aria-hidden="true">${good ? "✓" : "✗"}</i></div>
    <div class="bt-kv">${num(v, m.dec)}<small class="${m.unit === "°" ? "deg" : ""}">${m.unit}</small></div>
    <div class="bt-kt">Chỉ tiêu ${tgt}</div>
    <div class="bt-gauge"><i style="width:${Math.max(pos * 100, 3).toFixed(1)}%"></i><u></u></div>
    <div class="bt-kd"><b>${good ? "Đạt" : "Chưa đạt"}</b> · ${delta}</div></div>`;
}
function kpis() {
  const c = curVer(), n = METRICS.filter((m) => passOf(m, c[m.key])).length;
  return { score: `<div class="bt-score ${n === METRICS.length ? "ok" : n ? "mid" : "bad"}"><b>${n}/${METRICS.length}</b><span>chỉ tiêu đạt</span></div>`,
    cards: `<div class="bt-kpis">${METRICS.map((m) => kpiCard(m, c)).join("")}</div>` };
}
function gaps() {
  return `<div class="bt-gaps"><h3>Chỗ chưa đạt hoặc chưa có</h3>${S.B.gaps.map((g) => `<div class="bt-gap"><b>${esc(g.t)}</b><span>${esc(g.x)}</span></div>`).join("")}</div>`;
}
function layoutSvg() {
  const L = S.LAY, [x0, y0, x1, y1] = L.board_mm, pad = 12, W = x1 - x0 + 2 * pad, H = y1 - y0 + 2 * pad;
  const P = (p) => `${(p[0] - x0 + pad).toFixed(2)},${(y1 - p[1] + pad).toFixed(2)}`;
  const ring = (pts) => `M${pts.map(P).join("L")}Z`;
  const cx = (x) => (x - x0 + pad).toFixed(2), cy = (y) => (y1 - y + pad).toFixed(2);
  const holes = (L.drills || []).map((d) => `<circle cx="${cx(d.x)}" cy="${cy(d.y)}" r="${(d.d / 2).toFixed(2)}" style="fill:var(--ab-neutral-surface)"/>`).join("");
  const lab = L.ports.map((p) => {
    const left = p.name[0] === "B" && p.x < (x0 + x1) / 2, right = p.name[0] === "B" && !left;
    const tx = p.x - x0 + pad + (left ? -3 : right ? 3 : 0), ty = y1 - p.y + pad - 5.5;
    return `<text x="${tx.toFixed(2)}" y="${ty.toFixed(2)}" text-anchor="${left ? "end" : right ? "start" : "middle"}" class="bt-lab" font-size="5.4" style="font-weight:700;font-family:var(--ab-font-body);fill:var(--ab-neutral-ink)">${p.name}</text>`;
  }).join("");
  return `<svg class="bt-layout" viewBox="0 0 ${W.toFixed(1)} ${H.toFixed(1)}" role="img" aria-label="Layout Butler 8×8 vòng 8 có SMA, board ${(x1 - x0).toFixed(1)} × ${(y1 - y0).toFixed(1)} mm">
    <rect x="${pad / 2}" y="${pad / 2}" width="${(x1 - x0 + pad).toFixed(1)}" height="${(y1 - y0 + pad).toFixed(1)}" rx="3" class="bt-board" style="fill:var(--ab-scene-ground-light);opacity:.22"/>
    <path d="${L.shells.map((sh) => ring(sh.pts) + sh.holes.map(ring).join("")).join("")}" fill-rule="evenodd" class="bt-cu" style="fill:var(--ab-scene-copper)"/>${holes}${lab}</svg>`;
}
const flow = () => `<div class="bt-flow" aria-label="Sơ đồ khối Butler 8×8">${[
  ["B1…B8", "8 cổng beam", "io"], ["Tầng 1", "4 hybrid"], ["Khe A", "2 crossover · trễ 45°"], ["Tầng 2", "4 hybrid"], ["Khe B", "0 crossover khi gập · trễ 0/22.5/45/67.5°"], ["Tầng 3", "4 hybrid"], ["A1…A8", "8 cổng ra → cáp đồng pha → 8 cột", "io"],
].map(([a, b, c]) => `<div class="bt-st ${c || ""}"><b>${a}</b><span>${b}</span></div>`).join('<i class="bt-ar" aria-hidden="true">→</i>')}</div>`;

function versionsTable() {
  const sp = S.B.spec, kindLbl = { plan: "Chỉ tiêu", tl: "Mô hình", circuit: "Mô hình", layout: "Mô hình", fullwave: "Full-wave" };
  const chip = (v, lim, dec, l) => (v === null ? "<td>—</td>" : `<td class="bt-n" data-l="${l}"><span class="bt-c ${v <= lim ? "ok" : "bad"}">${v <= lim ? "✓" : "✗"} ${num(v, dec)}</span></td>`);
  const rows = S.B.versions.map((v) => {
    if (v.kind === "plan") return `<tr class="plan"><td><b>${esc(v.label)}</b><div class="hint">${esc(v.note)}</div></td><td class="bt-n" data-l="Suy hao">${num(v.il, 1)}</td><td class="bt-n" data-l="Biên độ">${num(v.amp, 1)}</td><td class="bt-n" data-l="Sai pha">${num(v.phase, 0)}</td><td class="bt-n" data-l="S11">${num(v.s11, 0)}</td><td class="bt-n" data-l="Cách ly">—</td><td data-l="Kết luận"><span class="pill">Mục tiêu</span></td></tr>`;
    const n = [v.il <= sp.il, v.amp <= sp.amp, v.phase <= sp.phase, v.s11 <= sp.s11, v.iso <= sp.iso].filter(Boolean).length, pass = n === 5;
    return `<tr class="${v.current ? "cur" : ""}"><td><b>${esc(v.label)}</b> ${v.current ? '<span class="pill">mới nhất</span>' : ""}<div class="hint">${esc(kindLbl[v.kind])}${v.board ? ` · ${esc(v.board)} mm` : ""} · ${esc(v.note)}</div></td>
      ${chip(v.il, sp.il, 2, "Suy hao")}${chip(v.amp, sp.amp, 2, "Biên độ")}${chip(v.phase, sp.phase, 1, "Sai pha")}${chip(v.s11, sp.s11, 1, "S11")}${chip(v.iso, sp.iso, 1, "Cách ly")}
      <td data-l="Kết luận">${pass ? '<span class="pill ok">✓ Đạt</span>' : `<span class="pill bad">✗ ${n}/5 đạt</span>`}</td></tr>`;
  }).join("");
  return `<div style="overflow-x:auto"><table class="spec bt-tab bt-ver"><thead><tr><th>Phiên bản</th><th>Suy hao max<div class="hint">≤ ${sp.il} dB</div></th><th>Lệch biên độ<div class="hint">≤ ${sp.amp} dB</div></th><th>Sai pha<div class="hint">≤ ${sp.phase}°</div></th><th>S11<div class="hint">≤ ${num(sp.s11, 0)} dB</div></th><th>Cách ly<div class="hint">≤ ${num(sp.iso, 0)} dB</div></th><th>Kết luận</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="hint">Ô xanh đạt, ô đỏ chưa đạt chỉ tiêu ở đầu cột. Các dòng v4e trở về trước chấm trong 3.7–3.9 GHz, vòng 8 trong 3.6–4.0 GHz. S11 và cách ly chấm theo ngưỡng −15 dB, nên các dòng cũ có thể đổi kết luận so với trước.</p>`;
}
function freqCharts() {
  const f = S.SP.freq_ghz, bs = S.SP.beams, common = { xLabel: "Tần số (GHz)", band: S.SP.band_ghz };
  const series = (fn) => bs.map((b) => ({ name: portLbl(b.port), x: f, y: fn(b), color: beamColor(b.port) })).sort((p, q) => beamIdx(p.name.slice(0, 2)) - beamIdx(q.name.slice(0, 2)));
  lineChart(document.getElementById("btIl"), { ...common, series: series((b) => f.map((_, k) => ilOf(b, k))), yLabel: "Suy hao (dB)", limit: { y: S.B.spec.il, label: `ngưỡng ${S.B.spec.il} dB` } });
  lineChart(document.getElementById("btS11"), { ...common, series: series((b) => b.s11_db), yLabel: "S11 (dB)", limit: { y: S.B.spec.s11, label: `${num(S.B.spec.s11, 0)} dB` } });
  document.querySelectorAll(".bt-srcname").forEach((x) => (x.textContent = SRC[S.src].lbl.toLowerCase()));
  const b = bs[S.beam], outs = S.SP.outputs;
  document.getElementById("btSelT").textContent = portLbl(b.port);
  lineChart(document.getElementById("btAmp"), { ...common, series: outs.map((o, n) => ({ name: o, x: f, y: b.amp_db[n], color: SERIES[n] })), yLabel: "|S| tới cổng ra (dB)", limit: { y: -9.03, label: "lý tưởng −9.03 dB" } });
  lineChart(document.getElementById("btPh"), { ...common, series: [...outs.map((o, n) => ({ name: o, x: f, y: b.phase_err_deg[n], color: SERIES[n] })), { name: "", x: f, y: f.map(() => -S.B.spec.phase), muted: true }], yLabel: "Sai pha (°)", limit: { y: S.B.spec.phase, label: `±${S.B.spec.phase}°` } });
}

// ---------- khung trang ----------
function loadCss() {
  const href = new URL("./antenna-butler.css?v=20261223a", import.meta.url).href;
  if (document.querySelector(`link[href="${href}"]`)) return Promise.resolve();
  return new Promise((res) => { const l = document.createElement("link"); l.rel = "stylesheet"; l.href = href; l.onload = l.onerror = res; document.head.appendChild(l); });
}
function kpiBox() {
  const cur = curVer(), A = S.B.assumptions, K = kpis();
  return `<div class="bt-head"><div><div class="bt-stg">${esc(cur.label)} trên FR4</div><div class="hint">Mô phỏng · dải ${A.band_ghz[0]}–${A.band_ghz[1]} GHz, xấu nhất trong 8 cổng · cập nhật ${fmtD(S.B.updated)}</div></div>
    <div class="bt-headr"><div class="seg" id="btSrc" role="group" aria-label="Bản mạch">${Object.entries(SRC).map(([k, v]) => `<button data-src="${k}" class="${k === S.src ? "on" : ""}">${v.lbl}</button>`).join("")}</div>${K.score}</div></div>${K.cards}
    <p class="hint bt-note">Suy hao: ngưỡng nghiệm thu ${S.B.spec.il} dB (kế hoạch v7 dùng ${S.B.spec.il_plan} dB). ${esc(S.B.stage)}</p>`;
}
const f1 = (v) => (+v).toFixed(1).replace(".", ",").replace("-", "−"), f2 = (v) => (+v).toFixed(2).replace(".", ",").replace("-", "−");
const chotBox = () => {
  const c = S.B.chot; if (!c) return "";
  const rows = c.beams.map((b, i) => `<tr><td><span class="bdot" style="background:${tok("viz-beam-" + i)}"></span><b>${b.port}</b></td><td class="bt-n" data-l="Góc">${sgn(b.peak_deg, 0)}°</td><td class="bt-n" data-l="Gain 3,8 GHz">${f1(b.gain_dbi)}</td><td class="bt-n" data-l="Cả băng">${f1(b.gain_band[0])}–${f1(b.gain_band[1])}</td><td class="bt-n" data-l="SLL">${f1(b.sll)}</td><td class="bt-n" data-l="XPD">${f1(b.xpd)}</td><td class="bt-n" data-l="S11 cổng">${f1(b.s11)}</td></tr>`).join("");
  const T = c.il_table;
  return `<div class="card bt-chot"><h2>${esc(c.title)}</h2>
    <div class="rs-kpis"><div><b>${f2(c.il)} dB</b><span>suy hao (≤ 3,5)</span></div><div><b>${f2(c.amp)} dB</b><span>lệch biên độ (≤ 1)</span></div><div><b>${f1(c.phase)}°</b><span>sai pha (≤ 8°)</span></div><div><b>${f1(c.s11)} dB</b><span>S11 (≤ −15)</span></div><div><b>${f1(c.iso)} dB</b><span>cách ly (≤ −15)</span></div></div>
    <p class="hint">${esc(c.text)}</p>
    <h3 style="margin:14px 0 6px">Gain khi ghép mảng g2, trước và sau suy hao Butler + SMA</h3>
    <div style="overflow-x:auto"><table class="spec bt-tab"><thead><tr><th></th><th>Đỉnh 7 búp (dBi)</th><th>Thấp nhất trong ±40° (dBi)</th><th>Thấp nhất trong ±58° (dBi)</th></tr></thead><tbody>
      <tr><td>Trước (Butler lý tưởng, không hao)</td><td class="bt-n">${T.truoc.peak}</td><td class="bt-n">${T.truoc.env40}</td><td class="bt-n">${T.truoc.env58}</td></tr>
      <tr><td><b>Sau (Butler vòng 8 + 16 SMA)</b></td><td class="bt-n"><b>${T.sau.peak}</b></td><td class="bt-n"><b>${T.sau.env40}</b></td><td class="bt-n"><b>${T.sau.env58}</b></td></tr></tbody></table></div>
    <div style="overflow-x:auto;margin-top:12px"><table class="spec bt-tab"><thead><tr><th>Cổng</th><th>Góc đỉnh</th><th>Gain 3,8 GHz (dBi)</th><th>Gain cả băng (dBi)</th><th>SLL xấu nhất (dB)</th><th>XPD min (dB)</th><th>S11 cổng (dB)</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="hint">${esc(c.array_text)}</p><p class="hint"><b>${esc(c.limits)}</b></p></div>`;
};
const loadSp = async (k) => (S.SPS[k] ||= await get(`${DIR}/${SRC[k].file}`));
export async function renderButler(host) {
  S.host = host; await loadCss(); host.innerHTML = `<div class="card">Đang tải dữ liệu Butler…</div>`;
  try {
    const [B, SP, LAY] = await Promise.all([get(`${DIR}/butler.json`), get(`${DIR}/${SRC.sma.file}`), get(`${DIR}/layout_v9g07.json`)]);
    S.SPS.sma = SP;
    Object.assign(S, { B, SP, LAY });
  } catch (e) { host.innerHTML = `<div class="card">Không tải được dữ liệu Butler: ${esc(e.message)}</div>`; return; }
  const A = S.B.assumptions, cur = S.B.versions.find((v) => v.current);
  host.innerHTML = `
  <div class="bt-warn">Toàn bộ số trên mục này là <b>mô phỏng</b> (HFSS 2018.2 full-wave và mô hình đường truyền), chưa có số đo. Chất nền giả định: ${esc(A.substrate)}; εr và h của tấm lab chưa đo.</div>
  ${chotBox()}
  <div class="card" id="btKpiBox">${kpiBox()}</div>
  <div class="card" style="margin-top:16px">${gaps()}</div>
  <div class="card" style="margin-top:16px"><h2>Bố cục gập vòng 8 (v9-g07) có SMA (đã chạy full-wave)</h2>${flow()}${layoutSvg()}
    <p class="hint">Đồng mặt trên đúng như file gia công (Gerber), kèm pad và via của 16 đầu nối SMA. Board ${cur.board} mm, mặt dưới là ground. B1…B4 và B5…B8 ở hai bên, A1…A8 đứng giữa board. Nguồn: ${esc(S.LAY.source)}.</p>
    <details class="real-how"><summary><h2>Mặt trên và mặt dưới (ảnh file gia công)</h2></summary><figure class="fig bt-v1"><img src="${DIR}/img/v9g07_fab.png" alt="Butler vòng 8, mặt trên và mặt dưới" loading="lazy"><figcaption>butler_v9g07_fab.png: mặt trên (đồng) và mặt dưới (ground, nhìn xuyên từ trên), board 182.9 × 155.7 mm.</figcaption></figure></details>
    <details class="real-how"><summary><h2>So sánh: layout v1 (bố cục một chiều, 8 crossover)</h2></summary><figure class="fig bt-v1"><img src="${DIR}/img/layout_v1.png" alt="Layout Butler v1" loading="lazy"><figcaption>Layout v1 (system/rf/butler/layout/butler_layout.png), 151.6 × 92.8 mm. Full-wave v1 hỏng (suy hao 8.8 dB, lệch biên độ 30 dB).</figcaption></figure></details></div>
  <div class="card" style="margin-top:16px"><h2>Các phiên bản so với chỉ tiêu</h2>${versionsTable()}</div>
  <div class="grid g2" style="margin-top:16px"><div class="card"><h2>Suy hao theo tần số, 8 cổng (vòng 8, <span class="bt-srcname"></span>)</h2><div id="btIl" class="chart"></div></div><div class="card"><h2>S11 theo tần số, 8 cổng (vòng 8, <span class="bt-srcname"></span>)</h2><div id="btS11" class="chart"></div></div></div>
  <div class="card" style="margin-top:16px"><div class="card-h"><h2>Biên độ và sai pha 8 cổng ra khi kích <span id="btSelT"></span></h2><div class="seg" id="btSel" role="tablist" aria-label="Chọn cổng beam">${S.SP.beams.map((b, i) => `<button role="tab" data-bs="${i}">${b.port}</button>`).join("")}</div></div>
    <div class="grid g2"><div id="btAmp" class="chart"></div><div id="btPh" class="chart"></div></div>
    <p class="hint">Mỗi đường là một cổng ra A1…A8 (cột anten). Biên độ lý tưởng −9.03 dB (chia đều 1/8 công suất). Sai pha là pha cổng ra trừ dốc pha lý tưởng của beam, đã bỏ phần pha chung. Đồ thị theo bản đang chọn ở đầu trang (<span class="bt-srcname"></span>).</p></div>
  <div class="grid g2" style="margin-top:16px"><div class="card"><h2>Hướng đang cân nhắc</h2><div class="bt-opts">${S.B.options.map((o) => `<div class="bt-opt"><b>${esc(o.title)}</b> <span class="pill ${o.status === "Cần Ben quyết" ? "soon" : ""}">${esc(o.status)}</span><div class="hint">${esc(o.text)}</div></div>`).join("")}</div>
      <h2 style="margin-top:14px">Còn thiếu</h2><ul class="bt-todo">${S.B.todo.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></div>
    <div class="card"><h2>Nguồn và file</h2><table class="kv">${S.B.files.map((f) => `<tr><td><code>${esc(f.path)}</code></td><td>${esc(f.text)}</td></tr>`).join("")}</table>
      <p class="hint">Giả định: ${esc(A.note)}</p></div></div>`;
  const sel = () => host.querySelectorAll("[data-bs]").forEach((x) => x.classList.toggle("on", +x.dataset.bs === S.beam));
  const redraw = () => { freqCharts(); };
  host.querySelector("#btSel").addEventListener("click", (e) => { const b = e.target.closest("[data-bs]"); if (!b) return; S.beam = +b.dataset.bs; sel(); freqCharts(); });
  host.querySelector("#btKpiBox").addEventListener("click", async (e) => {
    const b = e.target.closest("[data-src]"); if (!b || b.dataset.src === S.src) return;
    S.src = b.dataset.src; S.SP = await loadSp(S.src); host.querySelector("#btKpiBox").innerHTML = kpiBox(); redraw();
  });
  sel(); redraw();
}
