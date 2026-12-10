// Tab "Anten": 3D model (parametric or HFSS STL), spec table auto-checked from HFSS CSV, charts, theory (array factor).
import * as THREE from "three";
import { OrbitControls } from "./vendor/three/OrbitControls.js";
import { STLLoader } from "./vendor/three/STLLoader.js";

const SRC = "data/antenna/antenna.json";
// Màu lấy từ design token (design/tokens.css). Thứ tự slot cố định, không xoay vòng.
const tok = (n) => getComputedStyle(document.documentElement).getPropertyValue("--ab-" + n).trim();
const SERIES = [1, 2, 3].map((i) => tok("viz-categorical-" + i));
const [C1, C2, C3] = SERIES;
const root = document.getElementById("view-antenna");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmtD = (d) => (d ? d.split("-").reverse().join("/") : "");
let A = null, beamIdx = 4, three = null, csvCache = {};

// ---------------- data ----------------
function parseCsv(text) {
  const rows = text.trim().split(/\r?\n/).map((line) => {
    const out = []; let cur = "", q = false;
    for (const ch of line) {
      if (ch === '"') q = !q;
      else if (ch === "," && !q) { out.push(cur); cur = ""; }
      else cur += ch;
    }
    out.push(cur); return out.map((s) => s.trim());
  });
  const head = rows.shift();
  const data = rows.map((r) => r.map(Number)).filter((r) => r.every((v) => Number.isFinite(v)));
  return { head, cols: head.map((_, i) => data.map((r) => r[i])) };
}
async function csv(file) {
  if (!file) return null;
  if (!csvCache[file]) csvCache[file] = fetch(`${file}?t=${Date.now()}`).then((r) => (r.ok ? r.text() : Promise.reject(r.status))).then(parseCsv).catch(() => null);
  return csvCache[file];
}
const findCol = (t, name) => t.head.findIndex((h, i) => i > 0 && h.replace(/\s/g, "").toLowerCase().includes(String(name).replace(/\s/g, "").toLowerCase()));
// Frequency column → GHz (HFSS header "Freq [GHz]" or "[MHz]")
const toGHz = (t) => { const h = t.head[0].toLowerCase(); const k = h.includes("mhz") ? 1e-3 : h.includes("hz") && !h.includes("ghz") ? 1e-9 : 1; return t.cols[0].map((v) => v * k); };

async function evalSpec(s) {
  const c = s.check || {};
  if (s.measured && s.measured.value !== undefined && s.measured.value !== "") {
    const v = +s.measured.value;
    const ok = c.dir === "range" ? v >= c.limit[0] && v <= c.limit[1] : c.dir === "max" ? v <= c.limit : v >= c.limit;
    return { value: v, ok, src: s.measured.source || "nhập tay" };
  }
  if (c.rule === "max_in_band" || c.rule === "min_in_band") {
    const t = await csv(c.csv); if (!t || !c.cols || !c.cols.length) return null;
    const f = toGHz(t), lo = A.design.f_low_ghz, hi = A.design.f_high_ghz;
    let worst = null, worstCol = "";
    for (const name of c.cols) {
      const j = findCol(t, name); if (j < 0) continue;
      t.cols[j].forEach((y, i) => {
        if (f[i] < lo - 1e-9 || f[i] > hi + 1e-9) return;
        if (worst === null || (c.rule === "max_in_band" ? y > worst : y < worst)) { worst = y; worstCol = t.head[j]; }
      });
    }
    if (worst === null) return null;
    return { value: worst, ok: c.rule === "max_in_band" ? worst <= c.limit : worst >= c.limit, src: `${c.csv.split("/").pop()} · ${worstCol} · xấu nhất trong băng` };
  }
  return null;
}

// ---------------- theory: array factor ----------------
// Butler N×N: progressive phase β_m = −(2m−1)π/N, m = −N/2+1 … N/2 → N fixed beams.
const butlerBetas = () => { const N = A.design.array.butler_n || A.design.array.nx, out = []; for (let m = -N / 2 + 1; m <= N / 2; m++) out.push((-(2 * m - 1) * Math.PI) / N); return out; };
const beamAngle = (beta, fGHz) => { const k = (2 * Math.PI) / (299.792458 / fGHz), x = -beta / (k * A.design.array.dx_mm); return Math.abs(x) <= 1 ? (Math.asin(x) * 180) / Math.PI : NaN; };
function pattern(thetaDeg, phiDeg, beta, fGHz) {
  const d = A.design, ar = d.array, lam = 299.792458 / fGHz; // mm
  const k = (2 * Math.PI) / lam, th = (thetaDeg * Math.PI) / 180, ph = (phiDeg * Math.PI) / 180;
  if (Math.cos(th) <= 0) return 0;
  const u = Math.sin(th) * Math.cos(ph), v = Math.sin(th) * Math.sin(ph);
  let re = 0, im = 0;
  for (let n = 0; n < ar.nx; n++) { const w = ar.taper ? ar.taper[n] : 1, a = k * ar.dx_mm * n * u + n * beta; re += w * Math.cos(a); im += w * Math.sin(a); }
  let ry = 0, iy = 0;
  for (let m = 0; m < ar.ny; m++) { ry += Math.cos(k * ar.dy_mm * m * v); iy += Math.sin(k * ar.dy_mm * m * v); }
  const af = Math.hypot(re, im) * Math.hypot(ry, iy) / (ar.nx * ar.ny);
  return af * Math.cos(th) ** d.element_pattern_q;
}
function cut(beta, fGHz) { // x–z plane, normalised to the ideal broadside maximum
  const xs = [], ys = [];
  for (let t = -90; t <= 90; t += 0.25) { const e = pattern(Math.abs(t), t < 0 ? 180 : 0, beta, fGHz); xs.push(t); ys.push(Math.max(-40, 20 * Math.log10(e + 1e-9))); }
  return { xs, ys };
}
const at = (c, ang) => c.ys[Math.round((ang + 90) / 0.25)];
function theory() {
  const d = A.design, ar = d.array, f0 = d.f0_ghz, betas = butlerBetas();
  const beams = betas.map((b, idx) => { const c = cut(b, f0), pk = Math.max(...c.ys), i0 = c.ys.indexOf(pk); return { b, idx, c, pk, ang: beamAngle(b, f0), i0 }; }).sort((p, q) => p.ang - q.ang);
  const N = beams.length, inner = beams.slice(1, N - 1), elemG = 8, arr = 10 * Math.log10(ar.nx * ar.ny);
  const hpbw = inner.map((B) => { let l = B.i0, r = B.i0; while (l > 0 && B.c.ys[l] > B.pk - 3) l--; while (r < B.c.ys.length - 1 && B.c.ys[r] > B.pk - 3) r++; return (r - l) * 0.25; });
  // crossover: level where adjacent patterns intersect, relative to the higher of the two peaks
  const xo = []; for (let i = 1; i < N - 2; i++) { const a = beams[i], b = beams[i + 1]; let j0 = a.i0, best = Infinity; for (let j = a.i0; j <= b.i0; j++) { const d = Math.abs(a.c.ys[j] - b.c.ys[j]); if (d < best) { best = d; j0 = j; } } xo.push(a.c.ys[j0] - Math.max(a.pk, b.pk)); }
  const sl = inner.map((B) => { const ys = B.c.ys; let l = B.i0, r = B.i0; while (l > 0 && ys[l - 1] < ys[l]) l--; while (r < ys.length - 1 && ys[r + 1] < ys[r]) r++; return Math.max(...ys.slice(0, l), ...ys.slice(r + 1)) - B.pk; });
  const g = (ang) => { const B = beams.reduce((p, q) => (Math.abs(q.ang - ang) < Math.abs(p.ang - ang) ? q : p)); return elemG + arr + B.pk; };
  const dl = ar.dx_mm / (299.792458 / d.f_high_ghz);
  return {
    beams,
    gain_in: { txt: `≈ ${g(7.6).toFixed(1)} dBi (phần tử 8 dBi + 10·log₁₀16${ar.taper ? ", đã tính taper" : ""}, chưa trừ tổn hao feed)` },
    gain_41: { txt: `≈ ${g(41.1).toFixed(1)} dBi (cùng giả định)` },
    hpbw: { txt: `${Math.min(...hpbw).toFixed(1)}–${Math.max(...hpbw).toFixed(1)}° (AF × cos^${d.element_pattern_q}θ)` },
    xover: { txt: `${Math.min(...xo).toFixed(1)} dB (điểm cắt, so với đỉnh cao hơn; xấu nhất giữa các beam trong)` },
    sll: { txt: `${sl[Math.floor(sl.length / 2)].toFixed(1)} dB ở beam ±${beams[N / 2].ang.toFixed(1)}°, xấu nhất ${Math.max(...sl).toFixed(1)} dB (${ar.taper ? "taper B" : "biên độ đều"}, có búp phần tử)` },
    grating: { txt: `d = ${dl.toFixed(3)} λ tại ${d.f_high_ghz} GHz` },
  };
}

// ---------------- SVG line chart with hover ----------------
function lineChart(el, { series: allSeries, xLabel, yLabel, band, limit, yMin, yMax, xMin, xMax }) {
  const W = el.clientWidth || 520, H = 260, m = { l: 46, r: 14, t: 12, b: 36 };
  const muted = allSeries.filter((s) => s.muted), series = allSeries.filter((s) => !s.muted);
  const allX = allSeries.flatMap((s) => s.x), allY = allSeries.flatMap((s) => s.y);
  const x0 = xMin ?? Math.min(...allX), x1 = xMax ?? Math.max(...allX);
  let y0 = yMin ?? Math.min(...allY, limit ? limit.y : Infinity), y1 = yMax ?? Math.max(...allY, limit ? limit.y : -Infinity);
  const pad = (y1 - y0) * 0.08 || 1; if (yMin === undefined) y0 -= pad; if (yMax === undefined) y1 += pad;
  const X = (v) => m.l + ((v - x0) / (x1 - x0)) * (W - m.l - m.r), Y = (v) => m.t + (1 - (v - y0) / (y1 - y0)) * (H - m.t - m.b);
  const ticks = (a, b, n) => { const st = Math.pow(10, Math.floor(Math.log10((b - a) / n))); const s = [1, 2, 5, 10].map((k) => k * st).find((k) => (b - a) / k <= n); const out = []; for (let v = Math.ceil(a / s) * s; v <= b + 1e-9; v += s) out.push(+v.toFixed(6)); return out; };
  const xt = ticks(x0, x1, 6), yt = ticks(y0, y1, 5);
  let svg = `<svg width="${W}" height="${H}" role="img" aria-label="${esc(yLabel)} theo ${esc(xLabel)}">`;
  if (band) svg += `<rect x="${X(band[0])}" y="${m.t}" width="${X(band[1]) - X(band[0])}" height="${H - m.t - m.b}" fill="${tok("viz-band")}"/>`;
  yt.forEach((v) => (svg += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="${tok("viz-grid")}"/><text x="${m.l - 6}" y="${Y(v) + 4}" text-anchor="end" class="ax">${v}</text>`));
  xt.forEach((v) => (svg += `<text x="${X(v)}" y="${H - m.b + 16}" text-anchor="middle" class="ax">${v}</text>`));
  svg += `<text x="${(m.l + W - m.r) / 2}" y="${H - 4}" text-anchor="middle" class="ax">${esc(xLabel)}</text><text x="12" y="${m.t + 4}" class="ax" transform="rotate(-90 12 ${m.t + 4})" text-anchor="end">${esc(yLabel)}</text>`;
  if (limit) svg += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(limit.y)}" y2="${Y(limit.y)}" stroke="${tok("viz-limit")}" stroke-dasharray="5 4"/><text x="${W - m.r - 4}" y="${Y(limit.y) - 5}" text-anchor="end" class="ax">${esc(limit.label)}</text>`;
  muted.forEach((s) => { svg += `<path d="${s.x.map((x, j) => `${j ? "L" : "M"}${X(x).toFixed(1)},${Y(Math.max(y0, Math.min(y1, s.y[j]))).toFixed(1)}`).join("")}" fill="none" stroke="${tok("viz-muted-series")}" stroke-width="1"/>`; });
  series.forEach((s, i) => { svg += `<path d="${s.x.map((x, j) => `${j ? "L" : "M"}${X(x).toFixed(1)},${Y(Math.max(y0, Math.min(y1, s.y[j]))).toFixed(1)}`).join("")}" fill="none" stroke="${s.color || SERIES[i]}" stroke-width="2" stroke-linejoin="round" ${s.dash ? 'stroke-dasharray="6 4"' : ""}/>`; });
  svg += `<line class="xh" x1="0" x2="0" y1="${m.t}" y2="${H - m.b}" stroke="${tok("viz-crosshair")}" visibility="hidden"/>${series.map((s, i) => `<circle class="dot" r="4" fill="${s.color || SERIES[i]}" stroke="${tok("neutral-surface")}" stroke-width="2" visibility="hidden"/>`).join("")}<rect x="${m.l}" y="${m.t}" width="${W - m.l - m.r}" height="${H - m.t - m.b}" fill="transparent" class="hit"/></svg>`;
  const legend = series.length > 1 ? `<div class="lgd">${series.map((s, i) => `<span><i style="background:${s.color || SERIES[i]}"></i>${esc(s.name)}</span>`).join("")}</div>` : "";
  el.innerHTML = `${legend}<div class="plot">${svg}<div class="tip hidden"></div></div>`;
  const sv = el.querySelector("svg"), tip = el.querySelector(".tip"), xh = sv.querySelector(".xh"), dots = sv.querySelectorAll(".dot");
  sv.querySelector(".hit").addEventListener("mousemove", (e) => {
    const r = sv.getBoundingClientRect(), xv = x0 + ((e.clientX - r.left - m.l) / (W - m.l - m.r)) * (x1 - x0);
    const rows = series.map((s, i) => { let j = 0, best = Infinity; s.x.forEach((x, k) => { const d = Math.abs(x - xv); if (d < best) { best = d; j = k; } }); dots[i].setAttribute("cx", X(s.x[j])); dots[i].setAttribute("cy", Y(Math.max(y0, Math.min(y1, s.y[j])))); dots[i].setAttribute("visibility", "visible"); return { s, i, x: s.x[j], y: s.y[j] }; });
    xh.setAttribute("x1", X(rows[0].x)); xh.setAttribute("x2", X(rows[0].x)); xh.setAttribute("visibility", "visible");
    tip.innerHTML = `<b>${esc(xLabel)}: ${+rows[0].x.toFixed(3)}</b>${rows.map((q) => `<div><i style="background:${q.s.color || SERIES[q.i]}"></i>${esc(q.s.name)}: <b>${q.y.toFixed(2)}</b></div>`).join("")}`;
    tip.classList.remove("hidden"); const px = X(rows[0].x); tip.style.left = `${px > W / 2 ? px - tip.offsetWidth - 10 : px + 10}px`; tip.style.top = `${m.t}px`;
  });
  sv.querySelector(".hit").addEventListener("mouseleave", () => { tip.classList.add("hidden"); xh.setAttribute("visibility", "hidden"); dots.forEach((d) => d.setAttribute("visibility", "hidden")); });
}

// Thang tuần tự một màu (token viz-sequential-1..13, nhạt → đậm) cho giản đồ bức xạ và bản đồ nhiệt.
const SEQ = Array.from({ length: 13 }, (_, i) => tok("viz-sequential-" + (i + 1)));
function seqColor(t, out) {
  const x = Math.max(0, Math.min(1, t)) * (SEQ.length - 1), i = Math.min(SEQ.length - 2, Math.floor(x));
  return out.set(SEQ[i]).lerp(new THREE.Color(SEQ[i + 1]), x - i);
}
// ---------------- 3D ----------------
function init3D(host) {
  const W = host.clientWidth || 600, H = 380;
  const scene = new THREE.Scene(); scene.background = new THREE.Color(tok("scene-background"));
  const cam = new THREE.PerspectiveCamera(40, W / H, 1, 5000); cam.up.set(0, 0, 1); cam.position.set(260, -420, 300);
  const ren = new THREE.WebGLRenderer({ antialias: true }); ren.setPixelRatio(Math.min(devicePixelRatio, 2)); ren.setSize(W, H); host.appendChild(ren.domElement);
  const ctl = new OrbitControls(cam, ren.domElement); ctl.target.set(0, 0, 20); ctl.update();
  scene.add(new THREE.HemisphereLight(tok("scene-sky"), tok("scene-ground-light"), 1.6)); const dl = new THREE.DirectionalLight(tok("scene-sky"), 1.4); dl.position.set(200, -300, 500); scene.add(dl);
  const grp = new THREE.Group(), beam = new THREE.Group(); scene.add(grp, beam);
  const axes = new THREE.AxesHelper(60); axes.position.set(-200, -90, 0); scene.add(axes);
  (function loop() { requestAnimationFrame(loop); ctl.update(); ren.render(scene, cam); })();
  new ResizeObserver(() => { const w = host.clientWidth; if (!w) return; ren.setSize(w, H); cam.aspect = w / H; cam.updateProjectionMatrix(); }).observe(host);
  return { scene, grp, beam, cam, ctl };
}
function buildModel() {
  const { grp } = three; grp.clear();
  const d = A.design, e = d.element, ar = d.array;
  const copper = new THREE.MeshStandardMaterial({ color: tok("scene-copper"), metalness: 0.6, roughness: 0.35 });
  const gnd = new THREE.MeshStandardMaterial({ color: tok("scene-ground"), metalness: 0.5, roughness: 0.5 });
  if (A.model_stl) {
    new STLLoader().load(`${A.model_stl}?t=${Date.now()}`, (geo) => {
      geo.computeBoundingBox(); const bb = geo.boundingBox, c = new THREE.Vector3(); bb.getCenter(c); geo.translate(-c.x, -c.y, -bb.min.z);
      grp.add(new THREE.Mesh(geo, copper));
    });
    return;
  }
  const g = new THREE.Mesh(new THREE.BoxGeometry(ar.ground_x_mm, ar.ground_y_mm, 1.5), gnd); g.position.z = -0.75; grp.add(g);
  const probe = new THREE.MeshStandardMaterial({ color: tok("scene-probe") });
  const pin = new THREE.CylinderGeometry(e.probe_diameter_mm / 2, e.probe_diameter_mm / 2, e.air_gap_mm, 12); pin.rotateX(Math.PI / 2);
  for (let n = 0; n < ar.nx; n++) for (let m = 0; m < ar.ny; m++) {
    const x = (n - (ar.nx - 1) / 2) * ar.dx_mm, y = (m - (ar.ny - 1) / 2) * ar.dy_mm;
    const p = new THREE.Mesh(new THREE.BoxGeometry(e.patch_mm, e.patch_mm, 0.5), copper); p.position.set(x, y, e.air_gap_mm + 0.25); grp.add(p);
    const o = e.probe_offset_mm / Math.SQRT2; // feeds on the ±45° diagonals
    [[o, o], [-o, o]].forEach(([dx, dy]) => { const c = new THREE.Mesh(pin, probe); c.position.set(x + dx, y + dy, e.air_gap_mm / 2); grp.add(c); });
  }
}
function buildBeam() {
  const { beam } = three; beam.clear();
  const R = 170, nt = 60, np = 120, pos = [], col = [], idx = [], c = new THREE.Color();
  for (let i = 0; i <= nt; i++) for (let j = 0; j <= np; j++) {
    const th = (i / nt) * 90, ph = (j / np) * 360, e = pattern(th, ph, butlerBetas()[beamIdx], A.design.f0_ghz);
    const db = Math.max(-30, 20 * Math.log10(e + 1e-9)), r = ((db + 30) / 30) * R;
    const t = (th * Math.PI) / 180, p = (ph * Math.PI) / 180;
    pos.push(r * Math.sin(t) * Math.cos(p), r * Math.sin(t) * Math.sin(p), 12 + r * Math.cos(t));
    seqColor((db + 30) / 30, c); col.push(c.r, c.g, c.b);
  }
  for (let i = 0; i < nt; i++) for (let j = 0; j < np; j++) { const a = i * (np + 1) + j, b = a + np + 1; idx.push(a, b, a + 1, b, b + 1, a + 1); }
  const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute("color", new THREE.Float32BufferAttribute(col, 3)); geo.setIndex(idx); geo.computeVertexNormals();
  beam.add(new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, transparent: true, opacity: 0.55, side: THREE.DoubleSide, depthWrite: false })));
}

// ---------------- render ----------------
async function render() {
  const d = A.design, e = d.element, ar = d.array, th = theory();
  const results = await Promise.all(A.specs.map(evalSpec));
  const nOk = results.filter((r) => r && r.ok).length, nBad = results.filter((r) => r && !r.ok).length, nNone = results.filter((r) => !r).length;
  const tasks = (window.ABT_TASKS ? window.ABT_TASKS() : []).filter((t) => (A.related_tasks || []).includes(t.id));
  let group = "";
  const rows = A.specs.map((s, i) => {
    const r = results[i], t = s.theory_key ? th[s.theory_key] : null;
    const head = s.group !== group ? `<tr class="grp"><td colspan="5">${esc((group = s.group))}</td></tr>` : "";
    const st = !r ? `<span class="pill">Chưa có dữ liệu</span>` : r.ok ? `<span class="pill ok">✓ Đạt</span>` : `<span class="pill bad">✗ Chưa đạt</span>`;
    return `${head}<tr><td><span class="id">${esc(s.id)}</span> ${esc(s.name)}</td><td>${esc(s.target)}</td><td>${r ? `<b>${(+r.value).toFixed(2)} ${esc(s.check.unit || "")}</b><div class="hint">${esc(r.src)}</div>` : "—"}</td><td class="hint">${t ? esc(t.txt) : esc(s.theory || "")}</td><td>${st}</td></tr>`;
  }).join("");
  root.innerHTML = `
  <div class="card specbar">
    <div><div class="stg">${esc(A.stage)}</div><div class="hint">Cập nhật ${fmtD(A.updated)} · ${nOk} spec đạt, ${nBad} chưa đạt, ${nNone} chưa có dữ liệu HFSS/đo</div></div>
    <div class="cells" aria-label="Mức đạt từng spec">${A.specs.map((s, i) => { const r = results[i]; return `<i class="${!r ? "" : r.ok ? "ok" : "bad"}" title="${esc(s.id)} ${esc(s.name)}: ${!r ? "chưa có dữ liệu" : r.ok ? "đạt" : "chưa đạt"}"></i>`; }).join("")}</div>
  </div>
  <div class="grid g2" style="margin-top:16px">
    <div class="card"><h2>Cấu trúc 3D ${A.model_stl ? "(file STL từ HFSS)" : "(dựng từ thông số, chưa phải file HFSS)"}</h2>
      <div id="ant3d" class="ant3d"></div>
      <div class="scan"><label>Beam (cổng SP8T) <b id="scanV"></b></label><input id="scanR" type="range" min="0" max="${butlerBetas().length - 1}" step="1" value="${beamIdx}"></div>
      <p class="hint">Kéo để xoay, cuộn để zoom. Búp xanh là đồ thị bức xạ <b>lý thuyết</b> (array factor × cos^${d.element_pattern_q}θ, 8 beam cố định của Butler ${ar.butler_n}×${ar.butler_n}) tại ${d.f0_ghz} GHz, thang dB từ −30 dB.</p>
    </div>
    <div class="card"><h2>Thông số thiết kế</h2>
      <table class="kv">
        <tr><td>Băng tần</td><td>${d.f_low_ghz}–${d.f_high_ghz} GHz (f₀ = ${d.f0_ghz} GHz, λ₀ = ${(299.792458 / d.f0_ghz).toFixed(1)} mm)</td></tr>
        <tr><td>Phần tử</td><td>${esc(e.type)}</td></tr>
        <tr><td>Patch / khe khí</td><td>${e.patch_mm} mm × ${e.patch_mm} mm / h = ${e.air_gap_mm} mm (${(e.air_gap_mm / (299.792458 / d.f0_ghz)).toFixed(3)} λ₀)</td></tr>
        <tr><td>Probe</td><td>lệch tâm ${e.probe_offset_mm} mm trên đường chéo ±45°, Ø ${e.probe_diameter_mm} mm</td></tr>
        <tr><td>Mảng</td><td>${ar.ny} × ${ar.nx}, dx = ${ar.dx_mm} mm (${(ar.dx_mm / (299.792458 / d.f0_ghz)).toFixed(2)} λ₀), dy = ${ar.dy_mm} mm</td></tr>
        <tr><td>Mặt đất</td><td>${ar.ground_x_mm} × ${ar.ground_y_mm} mm</td></tr>
        ${ar.taper ? `<tr><td>Taper biên độ</td><td>${ar.taper.map((w) => w.toFixed(2)).join(" · ")} (π-pad ${(20 * Math.log10(Math.min(...ar.taper))).toFixed(1)} dB ở cột ${ar.taper.map((w, i) => (w < 1 ? i + 1 : null)).filter(Boolean).join(", ")}), suy hao taper ${(-10 * Math.log10(ar.taper.reduce((a, w) => a + w * w, 0) / ar.taper.length)).toFixed(2)} dB</td></tr>` : ""}
        <tr><td>Tạo beam</td><td>Butler ${ar.butler_n}×${ar.butler_n} + ${esc(ar.switch)}, ${th.beams.length} beam cố định theo ${esc(ar.scan_plane)}: ${th.beams.map((B) => `${B.ang > 0 ? "+" : ""}${B.ang.toFixed(1)}°`).join(", ")}</td></tr>
        <tr><td>Điều khiển</td><td>gNB chọn beam theo từng slot qua NCR (Rel-18), MCU đổi cổng SP8T bằng 3 bit</td></tr>
        <tr><td>Lắp đặt</td><td>${esc(ar.mount || "")}</td></tr>
      </table>
      <p class="hint">${esc(d.note || "")}</p>
      ${tasks.length ? `<h2 style="margin-top:12px">Task liên quan</h2>${tasks.map((t) => `<div class="mini" data-task="${esc(t.id)}"><span class="id">${esc(t.id)}</span> ${esc(t.title)} · <span class="status st-${esc(t.status)}">${t.progress || 0}%</span></div>`).join("")}` : ""}
    </div>
  </div>
  <div class="card" style="margin-top:16px"><h2>Spec và mức đạt</h2>
    <div style="overflow-x:auto"><table class="spec"><thead><tr><th>Tiêu chí</th><th>Mục tiêu</th><th>Kết quả HFSS / đo</th><th>Ước tính lý thuyết</th><th>Trạng thái</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="hint">"Đạt/Chưa đạt" chỉ tính từ kết quả HFSS hoặc đo thật. Cột lý thuyết để tham khảo, không dùng để chấm.</p>
  </div>
  <div class="grid g2" style="margin-top:16px">
    <div class="card"><h2>8 beam Butler, mặt cắt ngang (lý thuyết)</h2><div id="cutChart" class="chart"></div></div>
    ${A.charts.length ? "" : `<div class="card"><h2>Kết quả HFSS</h2><div class="empty">Chưa có file kết quả. Xuất CSV từ HFSS (Results → chuột phải report → Export → .csv), bỏ vào <code>data/antenna/</code> rồi nhờ agent: "thêm kết quả HFSS này vào trang Anten" (xem AGENTS.md).</div></div>`}
    ${A.charts.map((c, i) => `<div class="card"><h2>${esc(c.title)}</h2><div id="hchart${i}" class="chart"></div>${c.note ? `<p class="hint">${esc(c.note)}</p>` : ""}</div>`).join("")}
  </div>
  ${A.images.length ? `<div class="card" style="margin-top:16px"><h2>Hình từ HFSS</h2><div class="grid g3">${A.images.map((im) => `<figure class="fig"><a href="${esc(im.file)}" target="_blank"><img src="${esc(im.file)}" alt="${esc(im.caption)}" loading="lazy"></a><figcaption>${esc(im.caption)}</figcaption></figure>`).join("")}</div></div>` : ""}
  <div class="card feed" style="margin-top:16px"><h2>Nhật ký thiết kế</h2>${(A.log || []).slice().sort((a, b) => b.date.localeCompare(a.date)).map((l) => `<div class="item"><div><span class="when">${fmtD(l.date)} · ${esc(l.member)}</span><div>${esc(l.text)}</div></div></div>`).join("")}</div>`;

  // 3D
  const host = document.getElementById("ant3d");
  three = init3D(host); buildModel(); buildBeam();
  const label = () => { const ang = beamAngle(butlerBetas()[beamIdx], d.f0_ghz); document.getElementById("scanV").textContent = `${beamIdx + 1}/${butlerBetas().length} · ${ang > 0 ? "+" : ""}${ang.toFixed(1)}°`; return ang; };
  const drawCut = () => {
    const ang = label();
    const series = th.beams.filter((B) => B.idx !== beamIdx).map((B) => ({ name: "", x: B.c.xs, y: B.c.ys, muted: true }));
    const cur = th.beams.find((B) => B.idx === beamIdx);
    series.push({ name: `Beam ${ang > 0 ? "+" : ""}${ang.toFixed(1)}°`, x: cur.c.xs, y: cur.c.ys });
    lineChart(document.getElementById("cutChart"), { series, xLabel: "θ (độ)", yLabel: "dB (chuẩn hoá)", yMin: -40, yMax: 2, limit: { y: -13, label: "SLL −13 dB" } });
  };
  drawCut();
  document.getElementById("scanR").addEventListener("input", (ev) => { beamIdx = +ev.target.value; buildBeam(); drawCut(); });

  // HFSS charts
  A.charts.forEach(async (c, i) => {
    const t = await csv(c.csv), el = document.getElementById(`hchart${i}`);
    if (!t) { el.innerHTML = `<div class="empty">Không đọc được ${esc(c.csv)}</div>`; return; }
    const isFreq = /freq/i.test(t.head[0]); const xs = isFreq ? toGHz(t) : t.cols[0];
    const idx = (c.cols && c.cols.length ? c.cols.map((n) => findCol(t, n)) : t.head.map((_, j) => j).slice(1)).filter((j) => j > 0).slice(0, 3);
    lineChart(el, { series: idx.map((j, k) => ({ name: c.labels?.[k] || t.head[j].replace(/\s*\[\]\s*/g, ""), x: xs, y: t.cols[j] })), xLabel: c.x_label || (isFreq ? "Tần số (GHz)" : t.head[0]), yLabel: c.y_label || "dB", band: isFreq ? [d.f_low_ghz, d.f_high_ghz] : null, limit: c.limit !== undefined ? { y: c.limit, label: c.limit_label || `${c.limit}` } : null });
  });
}

let loaded = false;
async function show() {
  if (loaded) return; loaded = true;
  root.innerHTML = `<div class="card">Đang tải dữ liệu anten…</div>`;
  try {
    A = await (await fetch(`${SRC}?t=${Date.now()}`)).json();
    for (let i = 0; i < 30 && !(window.ABT_TASKS && window.ABT_TASKS().length); i++) await new Promise((r) => setTimeout(r, 100));
    await render();
  }
  catch (e) { root.innerHTML = `<div class="card">Không tải được ${SRC}: ${esc(e.message)}</div>`; loaded = false; }
}
const btn = document.querySelector('.tabs button[data-view="antenna"]');
btn.addEventListener("click", show);
if (location.hash === "#antenna") show();
