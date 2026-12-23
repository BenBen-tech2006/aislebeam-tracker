// Mục "Anten thiết kế thực tế" trong tab Anten: Côsin đưa kết quả HFSS thật (đơn phần tử, mảng 2×8) lên,
// web chấm từng tiêu chí theo data/antenna/real/spec.json → tổng % → kết luận khả thi cho hệ thống AisleBeam.
// Dữ liệu: data/antenna/real/index.json + <id>/result.json (schema aislebeam-antenna-result/1, xem tools/hfss/README.md).
// Thuật toán chấm giống hệt tools/hfss/ab_antenna.py → score(); sửa bên này thì sửa cả bên kia.
import { lineChart, tok, esc } from "./chart.js";

const BASE = "data/antenna/real";
const LS_DRAFT = "abt_real_drafts";
const KIND = { element: "Đơn phần tử", array: "Mảng 2×8" };
const VCLS = { kha_thi: "ok", can_chinh: "medium", chua_dat: "bad", thieu: "" };
const SYS = {
  kha_thi: "Khả thi đưa vào hệ thống AisleBeam",
  can_chinh: "Cần chỉnh thêm trước khi đưa vào hệ thống",
  chua_dat: "Chưa đạt, chưa đưa vào hệ thống được",
  thieu: "Chưa đủ dữ liệu để kết luận",
};
const R = { spec: null, specs: {}, index: [], cache: {}, drafts: [], kind: "element", sel: {}, host: null };
const fmtD = (d) => (d ? d.split("-").reverse().join("/") : "");
const num = (v) => typeof v === "number" && Number.isFinite(v);
const f2 = (v) => (Array.isArray(v) ? v.map(f2).join("–") : num(v) ? (+v).toFixed(2) : "—");
const limTxt = (c) => (c.dir === "range" ? `${c.limit[0]}–${c.limit[1]}` : `${c.dir === "max" ? "≤" : "≥"} ${c.limit}`);
const ABT = () => window.ABT || {};

// ---------------------------------------------------------------- chấm điểm (giống ab_antenna.py)
export function scoreCriterion(c, value) {
  const vals = Array.isArray(value) ? value : [value];
  if (value === null || value === undefined || !vals.length || !vals.every(num)) return { id: c.id, value: null, pct: null, pass: null, gap: null };
  const lim = c.limit;
  let gap;
  if (c.dir === "max") gap = Math.max(0, Math.max(...vals) - lim);
  else if (c.dir === "min") gap = Math.max(0, lim - Math.min(...vals));
  else gap = Math.max(Math.max(0, lim[0] - Math.min(...vals)), Math.max(0, Math.max(...vals) - lim[1]));
  const ok = gap <= 1e-9;
  const pct = ok ? 100 : c.tol ? Math.max(0, 100 * (1 - gap / c.tol)) : 0;
  return { id: c.id, value, pct: Math.round(pct * 10) / 10, pass: ok, gap: Math.round(gap * 1e4) / 1e4 };
}
export function score(result, spec) {
  const crit = spec.criteria.filter((c) => c.kind === result.kind);
  const rows = crit.map((c) => ({ ...scoreCriterion(c, (result.metrics || {})[c.key]), crit: c }));
  const wt = crit.reduce((a, c) => a + c.weight, 0);
  const have = rows.filter((r) => r.pct !== null);
  const wh = have.reduce((a, r) => a + r.crit.weight, 0);
  const total = wh ? have.reduce((a, r) => a + r.pct * r.crit.weight, 0) / wh : null;
  const coverage = wt ? (100 * wh) / wt : 0;
  const hard = rows.filter((r) => r.crit.hard), hardMissing = hard.filter((r) => r.pct === null), hardFail = hard.filter((r) => r.pass === false);
  const v = spec.scoring.verdicts;
  let verdict;
  if (total === null) verdict = "thieu";
  else if (total >= v.kha_thi.min_total && !hardFail.length) verdict = !hardMissing.length && coverage >= v.kha_thi.min_coverage ? "kha_thi" : "thieu";
  else if (total >= v.can_chinh.min_total && hard.every((r) => r.pct === null || r.pct >= v.can_chinh.min_hard_pct)) verdict = "can_chinh";
  else verdict = "chua_dat";
  const reasons = [];
  hardFail.forEach((r) => reasons.push(`Bắt buộc ${r.crit.id} chưa đạt: ${r.crit.name} = ${f2(r.value)} ${r.crit.unit} (spec ${limTxt(r.crit)}), đạt ${r.pct.toFixed(0)}%`));
  hardMissing.forEach((r) => reasons.push(`Thiếu dữ liệu cho tiêu chí bắt buộc ${r.crit.id} (${r.crit.name})`));
  rows.forEach((r) => { if (!r.crit.hard && r.pass === false && r.crit.weight > 0) reasons.push(`${r.crit.id} chưa đạt: ${f2(r.value)} ${r.crit.unit} (spec ${limTxt(r.crit)}), đạt ${r.pct.toFixed(0)}%`); });
  if (!reasons.length && total !== null) reasons.push("Mọi tiêu chí có dữ liệu đều đạt spec");
  return {
    total_pct: total === null ? null : Math.round(total * 10) / 10, coverage_pct: Math.round(coverage * 10) / 10,
    verdict, verdict_label: v[verdict].label, n_pass: rows.filter((r) => r.pass).length, n_fail: rows.filter((r) => r.pass === false).length,
    n_missing: rows.filter((r) => r.pct === null).length, reasons, rows,
  };
}

// ---------------------------------------------------------------- phân tích file thả vào (đơn phần tử, không cần script)
const dbv = (re, im) => 20 * Math.log10(Math.max(Math.hypot(re, im), 1e-12));
function parseTouchstone(text, nHint) {
  let unit = 1e-9, fmt = "MA", first = 0; const names = {}, nums = [];
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim(); if (!line) continue;
    if (line.startsWith("!")) { const m = line.match(/^!\s*Port\[(\d+)\]\s*=\s*(.+)/); if (m) names[+m[1]] = m[2].trim(); continue; }
    if (line.startsWith("#")) { line.slice(1).toUpperCase().split(/\s+/).forEach((t) => { if (["HZ", "KHZ", "MHZ", "GHZ"].includes(t)) unit = { HZ: 1e-9, KHZ: 1e-6, MHZ: 1e-3, GHZ: 1 }[t]; if (["MA", "DB", "RI"].includes(t)) fmt = t; }); continue; }
    const vals = line.split("!")[0].trim().split(/\s+/).filter(Boolean).map(Number); if (!first) first = vals.length; nums.push(...vals);
  }
  const n = nHint || Math.max(0, ...Object.keys(names).map(Number)) || ({ 3: 1, 9: 2 }[first] || Math.max(1, (first - 1) >> 1));
  const per = 1 + 2 * n * n, f = [], S = [];
  for (let k = 0; k + per <= nums.length; k += per) {
    f.push(nums[k] * unit);
    const M = Array.from({ length: n }, () => Array(n).fill(0));
    for (let i = 0; i < n * n; i++) {
      const a = nums[k + 1 + 2 * i], b = nums[k + 2 + 2 * i];
      let r = Math.floor(i / n), c = i % n; if (n === 2) [r, c] = [c, r];
      M[r][c] = fmt === "RI" ? dbv(a, b) : fmt === "DB" ? a : 20 * Math.log10(Math.max(a, 1e-12));
    }
    S.push(M);
  }
  return { f, S, n };
}
function parseCsv(text) {
  const rows = text.trim().split(/\r?\n/).map((line) => { const out = []; let cur = "", q = false; for (const ch of line) { if (ch === '"') q = !q; else if (ch === "," && !q) { out.push(cur); cur = ""; } else cur += ch; } out.push(cur); return out.map((s) => s.trim()); });
  const head = rows.shift().map((h) => h.replace(/^\uFEFF/, ""));
  const data = rows.map((r) => r.map(Number)).filter((r) => r.length >= head.length && r.every(Number.isFinite));
  return { head, cols: head.map((_, i) => data.map((r) => r[i])) };
}
function sparamMetrics(f, sii, s21, band) {
  const worst = f.map((_, k) => Math.max(...sii.map((s) => s[k])));
  const inb = f.map((x, k) => k).filter((k) => f[k] >= band.f_low_ghz - 1e-9 && f[k] <= band.f_high_ghz + 1e-9);
  const m = { s11_max_db: inb.length ? Math.max(...inb.map((k) => worst[k])) : null };
  m.band_coverage_pct = inb.length ? (100 * inb.filter((k) => worst[k] <= -10).length) / inb.length : null;
  const k0 = f.reduce((b, x, k) => (Math.abs(x - band.f0_ghz) < Math.abs(f[b] - band.f0_ghz) ? k : b), 0);
  if (worst[k0] <= -10) { let a = k0, b = k0; while (a > 0 && worst[a - 1] <= -10) a--; while (b < f.length - 1 && worst[b + 1] <= -10) b++; m.bw10_ghz = [f[a], f[b]]; m.bw10_pct = (100 * (f[b] - f[a])) / band.f0_ghz; }
  if (s21 && inb.length) m.s21_max_db = Math.max(...inb.map((k) => s21[k]));
  return m;
}
function beamCut(theta, g) {
  const pts = theta.map((t, i) => [t, g[i]]).filter(([t]) => t >= -90 && t <= 90).sort((a, b) => a[0] - b[0]);
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]); const i0 = ys.indexOf(Math.max(...ys)), pk = ys[i0];
  const edge = (st) => { let i = i0; while (i + st >= 0 && i + st < ys.length && ys[i + st] > pk - 3) i += st; const j = i + st; if (j < 0 || j >= ys.length) return null; const t = ys[j] !== ys[i] ? (pk - 3 - ys[i]) / (ys[j] - ys[i]) : 0; return xs[i] + t * (xs[j] - xs[i]); };
  const lo = edge(-1), hi = edge(1);
  const at0 = (() => { for (let i = 0; i < xs.length - 1; i++) if (xs[i] <= 0 && xs[i + 1] >= 0) return ys[i] + ((0 - xs[i]) / (xs[i + 1] - xs[i] || 1)) * (ys[i + 1] - ys[i]); return null; })();
  return { xs, ys, hpbw: lo !== null && hi !== null ? hi - lo : null, at0, pk };
}
const PHI_RE = /Phi\s*=\s*'?\s*(-?[\d.]+)\s*deg/i;
function patternFromCsv(t, scanPhi = 0, elevPhi = 90) {
  const gcols = t.head.map((h, j) => ({ h, j })).filter(({ h, j }) => j > 0 && /gain/i.test(h) && /db\(/i.test(h));
  const pick = (phi) => { const c = gcols.filter(({ h }) => { const m = h.match(PHI_RE); return Math.abs((m ? +m[1] : 0) - phi) < 1; }); return c.find(({ h }) => /realized/i.test(h)) || c[0]; };
  const out = { metrics: {}, curves: {} };
  for (const [key, phi] of [["scan", scanPhi], ["elev", elevPhi]]) {
    const c = pick(phi); if (!c) continue;
    const b = beamCut(t.cols[0], t.cols[c.j]);
    out.curves[key] = { theta_deg: b.xs, gain_db: b.ys.map((v) => +v.toFixed(3)), quantity: c.h.split(" - ")[0], phi_deg: phi };
    out.metrics[`hpbw_${key}_deg`] = b.hpbw;
    if (key === "scan") { out.metrics.gain_dbi = b.at0; out.metrics.gain_peak_dbi = b.pk; }
  }
  return out;
}
async function analyzeFiles(files) {
  const spec = R.spec, band = spec.band;
  let res = null; const images = [], notes = [], metrics = {}, curves = {};
  for (const f of files) {
    const name = f.name, low = name.toLowerCase();
    if (low.endsWith(".json")) {
      const j = JSON.parse(await f.text());
      if (j.schema !== "aislebeam-antenna-result/1" || !["element", "array"].includes(j.kind)) throw new Error(`${name}: không đúng schema aislebeam-antenna-result/1 (xem tools/hfss/README.md)`);
      res = j;
    } else if (/\.(png|jpe?g|svg)$/.test(low)) {
      if (f.size > 1.5e6) throw new Error(`${name} lớn hơn 1.5 MB, hãy nén ảnh trước`);
      images.push({ name, file: f, url: URL.createObjectURL(f) });
    } else if (/\.s\dp$/.test(low)) {
      const t = parseTouchstone(await f.text(), +low.match(/\.s(\d)p$/)[1]);
      const sii = Array.from({ length: t.n }, (_, p) => t.S.map((M) => M[p][p]));
      const s21 = t.n >= 2 ? t.S.map((M) => M[1][0]) : null;
      Object.assign(metrics, sparamMetrics(t.f, sii, s21, band));
      curves.sparam = { f_ghz: t.f, ...Object.fromEntries(sii.map((s, p) => [`S${p + 1}${p + 1}`, s])), ...(s21 ? { S21: s21 } : {}) };
      notes.push(`S-parameter: ${name}`);
    } else if (low.endsWith(".csv")) {
      const t = parseCsv(await f.text()), x = t.head[0].toLowerCase();
      if (x.startsWith("freq") && t.head.some((h) => /radiationefficiency/i.test(h.replace(/\s/g, "")))) {
        const j = t.head.findIndex((h) => /radiationefficiency/i.test(h.replace(/\s/g, "")));
        const k = t.cols[0].reduce((b, v, i) => (Math.abs(v - band.f0_ghz) < Math.abs(t.cols[0][b] - band.f0_ghz) ? i : b), 0);
        const v = t.cols[j][k]; metrics.efficiency_pct = v <= 1.5 ? v * 100 : v; notes.push(`Hiệu suất: ${name}`);
      } else if (x.startsWith("freq")) {
        const k = /mhz/.test(x) ? 1e-3 : /\[hz\]/.test(x) ? 1e-9 : 1, fr = t.cols[0].map((v) => v * k);
        const col = (re) => t.head.findIndex((h, j) => j > 0 && re.test(h.replace(/\s/g, "")));
        const sii = [1, 2, 3, 4].map((p) => col(new RegExp(`S\\(\\w*?${p},\\w*?${p}\\)`, "i"))).filter((j) => j > 0).map((j) => t.cols[j]);
        const j21 = col(/S\(\w*?2,\w*?1\)/i);
        if (!sii.length) throw new Error(`${name}: không thấy cột dB(S(1,1)) trong CSV`);
        Object.assign(metrics, sparamMetrics(fr, sii, j21 > 0 ? t.cols[j21] : null, band));
        curves.sparam = { f_ghz: fr, ...Object.fromEntries(sii.map((s, p) => [`S${p + 1}${p + 1}`, s])), ...(j21 > 0 ? { S21: t.cols[j21] } : {}) };
        notes.push(`S-parameter: ${name}`);
      } else if (x.startsWith("theta")) {
        const p = patternFromCsv(t); Object.assign(metrics, p.metrics); curves.pattern = p.curves; notes.push(`Far field: ${name}`);
      } else throw new Error(`${name}: CSV phải có cột đầu Freq hoặc Theta (xuất từ HFSS)`);
    } else throw new Error(`${name}: chỉ nhận .json, .csv, .s1p/.s2p, .png/.jpg`);
  }
  if (!res) {
    if (!Object.keys(metrics).length) throw new Error("Chưa có file kết quả nào (JSON từ upload_aedt.py, hoặc CSV/Touchstone của HFSS).");
    const today = ABT().todayStr ? ABT().todayStr() : new Date().toISOString().slice(0, 10);
    res = { schema: "aislebeam-antenna-result/1", id: "", kind: "element", title: "", member: ABT().me ? ABT().me() || "tv2" : "tv2", date: today, sample: false,
      source: { tool: "HFSS (file thả lên web)", aedt: "", design: "", solution: "", script: "web" }, band, metrics, curves, notes: notes.join(" · "), files: [] };
    res.metrics = Object.fromEntries(Object.entries(res.metrics).map(([k, v]) => [k, num(v) ? +v.toFixed(3) : v]));
  }
  return { res, images };
}

// ---------------------------------------------------------------- dữ liệu
async function getJson(path) {
  if (R.cache[path]) return R.cache[path];
  const r = await fetch(`${path}?t=${Date.now()}`); if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return (R.cache[path] = await r.json());
}
// Kết quả có thể chỉ định spec riêng ("spec": "spec-b7.json" trong result.json), mặc định spec.json.
async function loadSpec(f) {
  if (!R.specs[f]) R.specs[f] = await getJson(`${BASE}/${f}`);
  return R.specs[f];
}
async function specOf(res) {
  const f = res && res.spec;
  return f ? loadSpec(f) : R.spec;
}
const specNow = (res) => (res && res.spec && R.specs[res.spec]) || R.spec;
const loadDrafts = () => { try { return JSON.parse(localStorage.getItem(LS_DRAFT) || "[]"); } catch (_) { return []; } };
const saveDrafts = () => { try { localStorage.setItem(LS_DRAFT, JSON.stringify(R.drafts.map((d) => ({ ...d, _images: undefined, _imageFiles: undefined })))); } catch (_) { /* đầy bộ nhớ: bỏ qua */ } };
async function entries(kind) {
  const list = [...R.drafts.filter((d) => d.kind === kind).map((d) => ({ ...d, _draft: true })), ...R.index.filter((e) => e.kind === kind)];
  return list;
}
async function resultOf(e) {
  if (!e) return null;
  if (e._draft) return e;
  const r = await getJson(e.path);
  return r;
}
// Kết quả "đại diện" cho từng loại: mới nhất không phải mẫu; nếu chỉ có mẫu thì mẫu mới nhất.
const pickLatest = (list) => list.filter((e) => !e._draft).find((e) => !e.sample) || list.filter((e) => !e._draft)[0] || null;

// ---------------------------------------------------------------- render
export async function renderReal(host, kind) {
  R.host = host; if (kind) R.kind = kind;
  host.innerHTML = `<div class="card">Đang tải kết quả anten thực tế…</div>`;
  try {
    R.spec = await getJson(`${BASE}/spec.json`);
    try { R.index = (await getJson(`${BASE}/index.json`)).results || []; } catch (_) { R.index = []; }
    R.drafts = loadDrafts();
    await draw();
  } catch (e) { host.innerHTML = `<div class="card">Không tải được dữ liệu anten thực tế: ${esc(e.message)}</div>`; }
}

// Kết quả mới nhất của đơn phần tử và mảng, kèm điểm: dùng cho tab Tóm tắt và để biết có phải dữ liệu mẫu không.
async function sysContext() {
  const latest = { element: pickLatest(await entries("element")), array: pickLatest(await entries("array")) };
  const repr = { element: await resultOf(latest.element), array: await resultOf(latest.array) };
  const aSpec = repr.array && (await specOf(repr.array));
  const sc = { element: repr.element && score(repr.element, await specOf(repr.element)), array: repr.array && score(repr.array, aSpec), aSpec };
  // spec rút gọn (có "parent"): nêu thêm điểm theo spec gốc để không ai đọc nhầm là đã đạt nhờ hạ spec
  if (aSpec && aSpec.parent && repr.array) { const ps = await loadSpec(aSpec.parent); sc.arrayParent = { ...score(repr.array, ps), file: aSpec.parent }; delete sc.arrayParent.rows; }
  return { repr, sc, aSpec };
}

// Tab "Tóm tắt": kết luận cho hệ thống + 3 số chính của mảng. Bấm một dòng để sang tab chi tiết.
export async function renderSummary(host) {
  host.innerHTML = `<div class="card">Đang tải kết quả anten…</div>`;
  try {
    R.spec = await getJson(`${BASE}/spec.json`);
    try { R.index = (await getJson(`${BASE}/index.json`)).results || []; } catch (_) { R.index = []; }
    R.drafts = loadDrafts();
    const { repr, sc } = await sysContext();
    const m = (repr.array && repr.array.metrics) || {};
    const gmin = num(m.gain_min_40_il_dbi) ? m.gain_min_40_il_dbi : m.gain_min_58_dbi;
    const big = (v, u, l) => `<div class="ant-k"><b>${num(v) ? v.toLocaleString("vi-VN", { maximumFractionDigits: 1 }) : "—"}<small> ${u}</small></b><span>${l}</span></div>`;
    host.innerHTML = `${systemCard(repr, sc)}
      ${repr.array ? `<div class="ant-kpis">${big(gmin, "dBi", "Gain nhỏ nhất trong ±40°, đã trừ hao Butler")}${big(m.active_s11_max_db, "dB", "Active S11 xấu nhất")}${big(m.fleet_tp_p5_mbps, "Mbps", "Thông lượng 5% xấu nhất, 30 AGV")}</div>` : ""}`;
    host.querySelectorAll(".real-line[data-kind]").forEach((b) => b.addEventListener("click", () => window.dispatchEvent(new CustomEvent("ant-goto", { detail: b.dataset.kind }))));
  } catch (e) { host.innerHTML = `<div class="card">Không tải được dữ liệu anten thực tế: ${esc(e.message)}</div>`; }
}

async function draw() {
  const host = R.host, spec = R.spec;
  const { repr, sc, aSpec } = await sysContext();
  const list = await entries(R.kind);
  if (!R.sel[R.kind] || !list.some((e) => key(e) === R.sel[R.kind])) R.sel[R.kind] = list.length ? key(list[0]) : null;
  const cur = list.find((e) => key(e) === R.sel[R.kind]) || null;
  const res = await resultOf(cur), sp = res ? await specOf(res) : spec, s = res && score(res, sp);
  const sampleOnly = (repr.array && repr.array.sample) || (!repr.array && repr.element && repr.element.sample);

  host.innerHTML = `
  ${sampleOnly ? `<div class="card real-sample"><b>Đang hiển thị DỮ LIỆU MẪU GIẢ.</b> Các số dưới đây sinh bằng <code>make_sample.py</code> để thử đường ống, không phải kết quả HFSS. Khi Côsin đưa kết quả thật lên, phần kết luận tự dùng kết quả thật.</div>` : ""}
  <div class="real-head">
    ${list.length ? `<label class="real-ver">Phiên bản <select id="realSel">${list.map((e) => `<option value="${esc(key(e))}" ${key(e) === R.sel[R.kind] ? "selected" : ""}>${e._draft ? "[Bản nháp, chưa lưu] " : ""}${e.sample ? "[MẪU GIẢ] " : ""}${esc(e.title || e.id)} · ${fmtD(e.date)}${e._draft ? "" : ` · ${num(e.total_pct) ? e.total_pct.toFixed(0) + "%" : "—"}`}</option>`).join("")}</select></label>` : ""}
  </div>
  ${res ? resultView(res, s, cur, sp) : `<div class="card"><div class="empty">Chưa có kết quả ${KIND[R.kind].toLowerCase()} nào. Thả file vào ô bên trên, hoặc chạy <code>py tools/hfss/upload_aedt.py --aedt … --kind ${R.kind}</code> (xem hướng dẫn bên dưới).</div></div>`}
  ${specCard(sp, res)}
  ${uploadCard()}
  ${howCard()}`;
  wire(res, s, cur);
  // nạp động: three.js chỉ tải khi mở mục này (và test node import file này không cần three)
  if (res) import("./antenna-3d.js?v=20261218a9").then((m) => m.mountAntenna3D(document.getElementById("real3d"), { kind: R.kind, element: R.kind === "element" ? res : repr.element, array: R.kind === "array" ? res : repr.array }))
    .catch((e) => { const c = document.getElementById("real3d"); if (c) c.innerHTML = `<h2>Mô hình 3D</h2><div class="empty">Không dựng được 3D: ${esc(e.message)}</div>`; });
}
const key = (e) => (e._draft ? "draft:" : "") + e.id;

function verdictPill(v, label) { return `<span class="pill ${VCLS[v] || ""} real-pill">${esc(label)}</span>`; }
function pctBar(p, v) { return `<div class="rbar ${VCLS[v] || ""}" role="img" aria-label="${num(p) ? p.toFixed(0) : 0}%"><i style="width:${num(p) ? Math.max(0, Math.min(100, p)) : 0}%"></i></div>`; }

// Khung lưu ý vàng: chỉ hiện câu đầu (in đậm), phần còn lại gập sau "xem thêm" cho đỡ rối.
const foldCaveat = (h) => h.replace(/<div class="real-caveat"><b>([^<]*)<\/b>([\s\S]*?)<\/div>/g, (m, head, rest) => (rest.trim() ? `<details class="real-caveat"><summary><b>${head}</b></summary>${rest}</details>` : m));
function systemCard(repr, sc) {
  const a = sc.array, e = sc.element;
  let head, body;
  if (a) {
    head = `<div class="real-sys ${VCLS[a.verdict]}"><div class="real-big">${num(a.total_pct) ? a.total_pct.toFixed(0) : "—"}<small>%</small></div><div><div class="real-v">${esc(SYS[a.verdict])}</div><div class="hint">Mảng 2×8 "${esc(repr.array.title)}" (${fmtD(repr.array.date)}) đạt ${num(a.total_pct) ? a.total_pct.toFixed(1) : "—"}% so với spec, độ phủ dữ liệu ${a.coverage_pct.toFixed(0)}%${repr.array.sample ? " · MẪU GIẢ" : ""}</div></div></div>`;
    body = `<ul class="real-why">${a.reasons.slice(0, 6).map((r) => `<li>${esc(r)}</li>`).join("")}${a.reasons.length > 6 ? `<li class="hint">… và ${a.reasons.length - 6} ý khác ở bảng bên dưới</li>` : ""}</ul>`
    const il = ilStrip(repr.array, sc.aSpec);
    if (sc.arrayParent) body += `<div class="real-caveat"><b>Chấm theo spec rút gọn cho bài toán cứu sóng (${esc(repr.array.spec)}).</b> Cùng kết quả này theo spec gốc ${esc(sc.arrayParent.file)}: ${num(sc.arrayParent.total_pct) ? sc.arrayParent.total_pct.toFixed(1) : "—"}%, ${esc(sc.arrayParent.verdict_label.toLowerCase())}. Điểm tăng vì spec đã giảm, không phải vì anten tốt hơn; từng thay đổi và lý do ở thẻ "Cách chấm điểm".</div>`;
    if (il) body += il;
    else if (repr.array.caveats && repr.array.caveats.length) body += `<p class="real-caveat">Số liệu mảng là mô phỏng, trước suy hao Butler/SMA, còn ${repr.array.caveats.length} lưu ý (cách ly 2 pol, sát ngưỡng, chưa taper). Xem thẻ kết quả bên dưới.</p>`;
  } else if (e) {
    head = `<div class="real-sys"><div class="real-big">—</div><div><div class="real-v">Chưa kết luận được cho hệ thống</div><div class="hint">Mới có đơn phần tử: ${num(e.total_pct) ? e.total_pct.toFixed(0) : "—"}%, ${esc(e.verdict_label.toLowerCase())}. Cần kết quả mảng 2×8 (active S11, gain 8 beam, SLL) để kết luận.</div></div></div>`;
    body = `<ul class="real-why">${e.reasons.slice(0, 3).map((r) => `<li>${esc(r)}</li>`).join("")}</ul>`;
  } else {
    head = `<div class="real-sys"><div class="real-big">—</div><div><div class="real-v">Chưa có kết quả HFSS nào</div><div class="hint">Côsin thả file hoặc chạy script để web chấm.</div></div></div>`;
    body = "";
  }
  const line = (k, r, s) => `<div class="real-line" data-kind="${k}"><span>${KIND[k]}</span>${s ? `${pctBar(s.total_pct, s.verdict)}<b>${num(s.total_pct) ? s.total_pct.toFixed(0) + "%" : "—"}</b>${verdictPill(s.verdict, s.verdict_label)}` : `<span class="hint">chưa có</span>`}</div>`;
  return `<div class="card"><h2>Kết luận cho hệ thống AisleBeam</h2>${head}${foldCaveat(body)}<div class="real-lines">${line("element", repr.element, e)}${line("array", repr.array, a)}</div>
    <p class="hint">Kết luận hệ thống dựa trên mảng 2×8 (thứ thật sự lắp lên tường). Khả thi khi tổng ≥ ${R.spec.scoring.verdicts.kha_thi.min_total}% và mọi tiêu chí bắt buộc đạt.</p></div>`;
}

function uploadCard() {
  const tokOk = ABT().token && ABT().token();
  return `<details class="card real-how" style="margin-top:16px"><summary><h2>Đưa kết quả lên</h2></summary>
    <label class="real-drop" id="realDrop" tabindex="0">
      <input type="file" id="realFile" multiple accept=".json,.csv,.s1p,.s2p,.png,.jpg,.jpeg,.svg" hidden>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 16V4M7 9l5-5 5 5"/><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg>
      <b>Kéo thả file vào đây</b><span>hoặc bấm để chọn</span>
      <small>result.json (từ upload_aedt.py, có cả mảng) · hoặc CSV/Touchstone HFSS của đơn phần tử · ảnh .png/.jpg kèm theo</small>
    </label>
    <div id="realMsg" class="hint" role="status"></div>
    <p class="hint">${tokOk ? "Đã kết nối GitHub: bấm <b>Lưu lên web</b> ở bản nháp để mọi người cùng thấy." : "Chưa kết nối GitHub: file thả vào chỉ xem trước trên máy này (bản nháp). Muốn lưu thì kết nối GitHub ở góc dưới thanh bên, hoặc dùng script <code>upload_aedt.py</code> (tự push)."}</p></details>`;
}

function resultView(res, s, entry, spec) {
  const crit = spec.criteria.filter((c) => c.kind === res.kind);
  const rows = s.rows.map((r) => {
    const c = r.crit;
    const st = r.pass === null ? `<span class="pill">Chưa có dữ liệu</span>` : r.pass ? `<span class="pill ok">✓ Đạt</span>` : `<span class="pill bad">✗ Chưa đạt</span>`;
    return `<tr${c.weight === 0 ? ' class="muted"' : ""}><td><span class="id">${esc(c.id)}</span> ${esc(c.name)}${c.hard ? ' <span class="tag-hard">bắt buộc</span>' : ""}${c.assumed ? ` <span class="tag-assumed" title="${esc(c.source)}">giả định</span>` : ""}<div class="hint">${esc(c.source)}</div></td>
      <td class="nw">${esc(limTxt(c))} ${esc(c.unit)}</td><td class="nw"><b>${f2(r.value)}</b> ${r.value !== null ? esc(c.unit) : ""}</td>
      <td class="real-pct">${r.pct === null ? "—" : `${pctBar(r.pct, r.pass ? "kha_thi" : r.pct >= 50 ? "can_chinh" : "chua_dat")}<span>${r.pct.toFixed(0)}%</span>`}</td><td>${c.weight}</td><td>${st}</td></tr>`;
  }).join("");
  const m = res.metrics || {};
  const extra = res.kind === "element"
    ? [["Băng thông −10 dB", m.bw10_ghz ? `${m.bw10_ghz[0].toFixed(3)}–${m.bw10_ghz[1].toFixed(3)} GHz (${f2(m.bw10_pct)}%)` : "—"], ["Phủ băng 3.6–4.0 GHz", num(m.band_coverage_pct) ? `${m.band_coverage_pct.toFixed(0)}%` : "—"], ["Cộng hưởng sâu nhất", num(m.f_res_ghz) ? `${m.f_res_ghz.toFixed(3)} GHz` : "—"], ["Gain đỉnh", num(m.gain_peak_dbi) ? `${m.gain_peak_dbi.toFixed(2)} dBi` : "—"], ["HPBW mặt phẳng đứng", num(m.hpbw_elev_deg) ? `${m.hpbw_elev_deg.toFixed(1)}°` : "—"], ["F/B", num(m.fbr_db) ? `${m.fbr_db.toFixed(1)} dB` : "—"]]
    : [["Tổn hao taper đã trừ", num(m.taper_loss_db) ? `${m.taper_loss_db.toFixed(2)} dB` : "—"]];
  return `
  <div class="card real-score">
    <div class="real-sc"><div class="real-big">${num(s.total_pct) ? s.total_pct.toFixed(0) : "—"}<small>%</small></div>
      <div class="real-sc-r"><div>${verdictPill(s.verdict, s.verdict_label)} ${res.sample ? '<span class="pill bad">MẪU GIẢ</span>' : ""} ${entry && entry._draft ? '<span class="pill medium">Bản nháp, chưa lưu</span>' : ""}</div>
        ${pctBar(s.total_pct, s.verdict)}
        <div class="hint">${s.n_pass} đạt · ${s.n_fail} chưa đạt · ${s.n_missing} chưa có dữ liệu · độ phủ ${s.coverage_pct.toFixed(0)}% trọng số</div></div>
      <div class="real-meta"><b>${esc(res.title || "(chưa đặt tên)")}</b><div class="hint">${fmtD(res.date)} · ${esc(memberName(res.member))} · ${esc(res.source.tool || "")}${res.source.aedt ? ` · ${esc(res.source.aedt)}` : ""}${res.source.design ? ` / ${esc(res.source.design)}` : ""}${res.source.solution ? ` · ${esc(res.source.solution)}` : ""}</div>
        ${entry && entry._draft ? draftForm(res) : ""}</div>
    </div>
    <ul class="real-why">${s.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
    ${res.caveats && res.caveats.length ? `<div class="real-caveat"><b>Lưu ý khi đọc kết quả này</b><ul>${res.caveats.map((c) => `<li>${esc(c)}</li>`).join("")}</ul></div>` : ""}
  </div>
  ${feedCard(res)}
  ${sheetCard(res)}
  ${ilCard(res, spec)}
  <div class="card a3-card" id="real3d" style="margin-top:16px"><h2>Mô hình 3D</h2><div class="empty">Đang dựng mô hình 3D…</div></div>
  <div class="card" style="margin-top:16px"><h2>So sánh với spec · ${KIND[res.kind]}</h2>
    <div style="overflow-x:auto"><table class="spec real-tab"><thead><tr><th>Tiêu chí</th><th>Spec</th><th>Kết quả</th><th>% đạt</th><th>Trọng số</th><th>Trạng thái</th></tr></thead><tbody>${rows}</tbody></table></div>
    <table class="kv real-kv" style="margin-top:10px">${extra.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join("")}</table>
    ${res.notes ? `<p class="hint">${esc(res.notes)}</p>` : ""}
  </div>
  <div class="grid g2" style="margin-top:16px">${res.kind === "element" ? elementCharts(res) : arrayCharts(res)}</div>
  ${res.kind === "array" && res.beams ? beamTable(res, spec) : ""}
  ${filesCard(res, entry)}`;
}
const memberName = (id) => (ABT().member ? ABT().member(id).name : id) || id;

function draftForm(res) {
  const tokOk = ABT().token && ABT().token();
  return `<div class="real-draft">
    <label>Tên ngắn<input id="dTitle" value="${esc(res.title)}" placeholder="vd Patch v2, khe khí 6 mm"></label>
    <label>Loại<select id="dKind" ${res.curves && res.curves.beams_scan ? "disabled" : ""}><option value="element" ${res.kind === "element" ? "selected" : ""}>Đơn phần tử</option><option value="array" ${res.kind === "array" ? "selected" : ""}>Mảng 2×8</option></select></label>
    <div class="row"><button id="dDel" class="danger">Bỏ bản nháp</button><button id="dDl">Tải result.json</button>${tokOk ? `<button id="dSave" class="primary">Lưu lên web</button>` : ""}</div></div>`;
}

function elementCharts(res) {
  const c = res.curves || {};
  return `<div class="card"><h2>S-parameter</h2><div id="rcS" class="chart">${c.sparam ? "" : '<div class="empty">Chưa có dữ liệu S-parameter</div>'}</div></div>
    <div class="card"><h2>Đồ thị bức xạ tại ${res.band.f0_ghz} GHz</h2><div id="rcP" class="chart">${c.pattern && (c.pattern.scan || c.pattern.elev) ? "" : '<div class="empty">Chưa có dữ liệu far field</div>'}</div></div>`;
}
const dbs = (v, d = 1) => (num(v) ? (+v).toFixed(d).replace(".", ",") : "—");
// Dải tóm tắt SAU IL trong thẻ kết luận hệ thống: nêu thẳng số sau IL cạnh mục tiêu 10 dBi, không để số trước IL đứng một mình.
function ilStrip(res, spec) {
  const m = res.metrics || {};
  const rc = spec && spec.criteria.find((c) => c.key === "gain_min_40_il_dbi");
  if (rc && res.il && num(m.gain_min_40_il_dbi)) {
    const ok = m.gain_min_40_il_dbi >= rc.limit;
    return `<div class="real-caveat"><b>Sau IL Butler + SMA: ${ok ? "đạt" : "chưa đạt"} ${dbs(rc.limit)} dBi trong ±40°.</b> Đường bao nhỏ nhất ${dbs(m.gain_min_40_il_dbi)} dBi cả băng 3,6–4,0 GHz (ước tính), ${dbs(m.gain_min_40_il_f0_dbi)} dBi tại ${res.band.f0_ghz} GHz (tính từ pattern). Ngưỡng ${dbs(rc.limit)} dBi lấy từ mô hình đã cho ra số cứu sóng trong thuyết minh; chưa gồm hao SP8T, cáp, bộ chia (ngân sách ≤ 2,7 dB). Trong ±58° đường bao còn ${dbs(m.gain_min_58_il_dbi)} dBi nhưng góc 40–58° không ảnh hưởng kết quả cứu sóng.</div>`;
  }
  if (!res.il || !num(m.gain_min_58_il_dbi)) return "";
  const bad = m.gain_min_58_il_dbi < 10;
  return `<div class="real-caveat"><b>Sau IL Butler + SMA: ${bad ? "chưa đạt 10 dBi trong ±58°" : "đạt 10 dBi trong ±58°"}.</b> Đường bao nhỏ nhất ${dbs(m.gain_min_58_il_dbi)} dBi (trước IL: ${dbs(m.gain_min_58_dbi)} dBi theo ${esc(res.il.base_label || "bộ A9 gốc")}, ${dbs(Math.min(...res.il.envelope_58.rows.filter((r) => /không IL/.test(r.label)).flatMap((r) => r.values)))} dBi theo bảng ghép Butler); gain đỉnh nhỏ nhất ${dbs(m.gain_peak_min_il_dbi)} dBi. Số trước IL ở các tiêu chí M2, M3, M11 không gồm tổn hao Butler; tiêu chí M13 chấm lại trên số sau IL. Chi tiết ở thẻ "Trước và sau IL" bên dưới.</div>`;
}
// Mạch ở cổng phần tử (res.feed): số chính, bảng theo beam / góc quét, kích thước và điều kiện dùng.
function feedCard(res) {
  const f = res.feed;
  if (!f) return "";
  const table = (t) => `<h3>${esc(t.title)}</h3><div style="overflow-x:auto"><table class="spec il-tab"><thead><tr>${t.head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${t.rows.map((r) => `<tr>${r.map((v) => `<td>${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>${t.hint ? `<p class="hint">${esc(t.hint)}</p>` : ""}`;
  return `<details class="card il-card real-how" style="margin-top:16px"><summary><h2>${esc(f.title)}</h2></summary>
    <div class="il-kpi">${f.kpi.map((k) => `<div><b>${esc(k.v)}</b><small>${esc(k.u)}</small><span>${esc(k.t)}</span></div>`).join("")}</div>
    <div class="real-caveat"><b>Điều kiện dùng</b><ul>${f.conditions.map((c) => `<li>${esc(c)}</li>`).join("")}</ul></div>
    ${f.tables.map(table).join("")}
  </details>`;
}
function sheetCard(res) {
  if (!res.sheet || !res.sheet.length) return "";
  const table = (t) => `<h3>${esc(t.title)}</h3><div style="overflow-x:auto"><table class="spec il-tab"><thead><tr>${t.head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${t.rows.map((r) => `<tr>${r.map((v) => `<td>${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>${t.hint ? `<p class="hint">${esc(t.hint)}</p>` : ""}`;
  return `<details class="card il-card real-how" style="margin-top:16px"><summary><h2>Thông số đầy đủ (sim)</h2></summary>${res.sheet.map(table).join("")}</details>`;
}
function ilCard(res, spec) {
  const il = res.il, m = res.metrics || {};
  if (!il || res.kind !== "array" || !(res.beams || []).some((b) => num(b.gain_il_dbi))) return "";
  const lim = Object.fromEntries(spec.criteria.map((c) => [c.key, c]));
  const rescue = !!lim.gain_min_40_il_dbi;   // spec rút gọn: mốc 10 dBi trong ±58° không còn là spec
  const cls = (v, c) => (num(v) && c && !scoreCriterion(c, v).pass ? "bad" : "");
  const signed = (v) => (num(v) ? (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(Math.round(v)) + "°" : "—");
  const body = res.beams.map((b) => `<tr><td><i class="bdot" style="background:${tok("viz-beam-" + (b.idx % 8))}"></i><b>${esc(b.port || "")}</b></td><td>${signed(b.peak_il_deg)}</td><td>${dbs(b.gain_noil_dbi)}</td><td><b>${dbs(b.gain_il_dbi)}</b></td><td>${dbs(b.loss_il_db)}</td><td class="${rescue ? "" : cls(b.gain_il_band_dbi[0], { dir: "min", limit: 10, tol: 3 })}">${dbs(b.gain_il_band_dbi[0])}–${dbs(b.gain_il_band_dbi[1])}</td><td class="${cls(b.s11_port_il_db, lim.s11_port_il_max_db)}">${dbs(b.s11_port_il_db)}</td><td>${dbs(b.iso_port_il_db)}</td></tr>`).join("");
  const env = il.envelope_58, fh = env.f_ghz.map((f) => `<th>${dbs(f)} GHz</th>`).join("");
  const erow = env.rows.map((r) => `<tr${/SMA/.test(r.label) ? ' class="il-key"' : ""}><td>${esc(r.label)}, pol ${r.pol}</td>${r.values.map((v) => `<td class="${!rescue && v < 10 ? "bad" : ""}">${dbs(v)}</td>`).join("")}</tr>`).join("");
  const [l0, l1] = il.mean_loss_range_db || [];
  return `<div class="card il-card" style="margin-top:16px"><h2>Trước và sau IL (Butler v4e + 16 SMA)</h2>
    <div class="il-kpi">
      ${rescue ? `<div><b>${dbs(m.gain_min_40_il_dbi)}</b><small>dBi</small><span>đường bao nhỏ nhất ±40° sau IL, cả băng (ước tính), spec ≥ ${dbs(lim.gain_min_40_il_dbi.limit)}</span></div>` : `<div><b>${dbs(m.gain_min_58_il_dbi)}</b><small>dBi</small><span>đường bao nhỏ nhất ±58° sau IL, mục tiêu ≥ 10</span></div>`}
      <div><b>${dbs(m.gain_peak_min_il_dbi)}–${dbs(Math.max(...res.beams.map((b) => b.gain_il_band_dbi[1])))}</b><small>dBi</small><span>gain đỉnh 7 beam sau IL trong băng 3,6–4,0 GHz</span></div>
      <div><b>${dbs(m.s11_port_il_max_db)}</b><small>dB</small><span>S11 cổng beam xấu nhất (ngưỡng −10)</span></div>
      <div><b>${dbs(m.iso_port_il_max_db)}</b><small>dB</small><span>cách ly giữa các cổng beam xấu nhất</span></div>
    </div>
    <p class="hint">${esc(il.note)}</p>${il.rescue_note ? `<p class="hint">${esc(il.rescue_note)}</p>` : ""}
    <div style="overflow-x:auto"><table class="spec il-tab"><thead><tr><th>Cổng</th><th>Đỉnh thật 3,8 GHz</th><th>Gain không IL (dBi)</th><th>Gain sau IL (dBi)</th><th>Mất (dB)</th><th>Sau IL, cả băng (dBi)</th><th>S11 cổng, xấu nhất (dB)</th><th>Cách ly cổng (dB)</th></tr></thead><tbody>${body}</tbody></table></div>
    <p class="hint">Gain 3,8 GHz ở pol 1; cột "cả băng" là min–max hai pol trong 3,6–4,0 GHz ${rescue ? "" : "(đỏ: dưới 10 dBi)"}. Mất ${dbs(l0)}–${dbs(l1)} dB so với lý tưởng, chủ yếu do tổn hao điện môi FR4 của Butler. B7 nối tải 50 Ω, không dùng làm beam.</p>
    <h3>Gain nhỏ nhất của đường bao 7 beam trong ±58° (dBi)</h3>
    <div style="overflow-x:auto"><table class="spec il-tab"><thead><tr><th></th>${fh}</tr></thead><tbody>${erow}</tbody></table></div>
    <p class="hint">${esc(il.env_hint || "Đỏ là dưới 10 dBi. Chỗ thấp nhất nằm ở giao điểm hai beam kề nhau quanh ±41–43° và ở mép ±58° khi tần số 3,9–4,0 GHz. Không chỉnh được bằng cáp: quét hệ số cáp chung chỉ đổi đường bao tệ nhất từ 4,5 đến 6,7 dBi, tối ưu 7 độ dài riêng chỉ thêm 0,2 dB. Muốn đạt 10 dBi phải giảm IL của Butler (đế ít suy hao hơn hoặc đường ngắn hơn).")}</p>
    ${res.curves && res.curves.gain_vs_f_il ? `<h3>Gain đỉnh từng beam sau IL theo tần số</h3><div id="rcGi" class="chart"></div><p class="hint">Trung bình hai phân cực; nét đứt là đường bao nhỏ nhất ±58° (pol xấu hơn).</p>` : ""}
  </div>`;
}
function arrayCharts(res) {
  const c = res.curves || {}, nb = c.beams_scan ? c.beams_scan.length : (res.beams || []).length || 8;
  const taper = res.metrics && res.metrics.taper_loss_db > 0 ? " (đã trừ taper)" : "";
  return `<div class="card"><h2>${nb} beam, mặt cắt ngang tại ${res.band.f0_ghz} GHz${taper}</h2><div id="rcB" class="chart">${c.beams_scan && c.beams_scan.length ? "" : '<div class="empty">Chưa có far field của beam nào</div>'}</div></div>
    <div class="card"><h2>Active S11 xấu nhất từng beam</h2><div id="rcA" class="chart">${c.active_s11 ? "" : '<div class="empty">Chưa có S-parameter của mảng</div>'}</div></div>${c.gain_vs_f ? `<div class="card"><h2>Gain đỉnh từng beam theo tần số</h2><div id="rcG" class="chart"></div><p class="hint">Đường nét đứt: gain nhỏ nhất của đường bao các beam trong |θ| ≤ 58°.</p></div>` : ""}`;
}
function beamTable(res, spec) {
  const ad = spec.array_design, k = ad.inner_beams, n = res.beams.length, s0 = (n - k) / 2;
  const lim = Object.fromEntries(spec.criteria.filter((c) => c.kind === "array").map((c) => [c.key, c]));
  const bad = (v, c) => num(v) && c && !scoreCriterion(c, c.key === "pointing_err_max_deg" ? Math.abs(v) : v).pass;
  const td = (v, c, unit = "") => `<td class="${bad(v, c) ? "bad" : ""}">${num(v) ? v.toFixed(2) + unit : "—"}</td>`;
  // gain của beam nào chấm theo tiêu chí nào: spec nêu gain_scope theo |β| (bộ 7 beam), không nêu thì theo góc thiết kế (bộ 8 beam Butler cũ)
  const gainLim = (b, inner) => {
    const gs = ad.gain_scope;
    if (gs && num(b.beta_deg)) { const a = Math.abs(b.beta_deg); for (const [key, r] of Object.entries(gs)) if ((r.max_abs_beta === undefined || a <= r.max_abs_beta) && (r.min_abs_beta === undefined || a >= r.min_abs_beta)) return lim[key]; return null; }
    return inner && Math.abs(b.design_deg) < 10 ? lim.gain_inner_dbi : inner && Math.abs(Math.abs(b.design_deg) - 41.1) < 3 ? lim.gain_41_dbi : null;
  };
  const hasIso = res.beams.some((b) => num(b.iso_2pol_db));
  const hasXpd = res.beams.some((b) => num(b.xpd_db));
  return `<div class="card" style="margin-top:16px"><h2>Bảng beam tại ${res.band.f0_ghz} GHz</h2><div style="overflow-x:auto"><table class="spec real-beams"><thead><tr><th>Beam</th><th>Hướng thiết kế</th><th>Đỉnh đo</th><th>Lệch</th><th>Gain (dBi)</th><th>HPBW ngang</th><th>SLL (dB)</th><th>Active S11 (dB)</th>${hasIso ? "<th>Cách ly 2 pol (dB)</th>" : ""}${hasXpd ? "<th>XPD (dB)</th>" : ""}<th>HPBW đứng</th></tr></thead><tbody>
    ${res.beams.map((b, i) => { const inner = i >= s0 && i < s0 + k; return `<tr${inner ? "" : ' class="muted"'}><td><i class="bdot" style="background:${tok("viz-beam-" + (b.idx % 8))}"></i>${b.idx + 1}${b.port ? ` · ${esc(b.port)}` : ""}${inner ? "" : " (ngoài)"}</td><td>${num(b.design_deg) ? (b.design_deg > 0 ? "+" : "") + b.design_deg.toFixed(1) + "°" : "—"}</td>${td(b.peak_deg, null, "°")}${td(b.pointing_err_deg, inner ? lim.pointing_err_max_deg : null, "°")}${td(b.gain_dbi, gainLim(b, inner))}${td(b.hpbw_az_deg, inner ? lim.hpbw_inner_deg : null, "°")}${td(b.sll_db, inner ? lim.sll_inner_max_db : null)}${td(b.active_s11_max_db, lim.active_s11_max_db)}${hasIso ? td(b.iso_2pol_db, lim.iso_2pol_max_db) : ""}${hasXpd ? td(b.xpd_db, lim.xpd_min_db) : ""}${td(b.hpbw_el_deg, null, "°")}</tr>`; }).join("")}
  </tbody></table></div><p class="hint">Ô tô đỏ là chưa đạt spec. Beam ngoài (mờ) không chấm HPBW, SLL, lệch hướng. Gain = realized gain HFSS${res.metrics && res.metrics.taper_loss_db > 0 ? " − tổn hao taper" : ", biên độ đều (không taper)"}. Hướng thiết kế tính theo asin(β·λ/(2π·dx)); đỉnh đo lệch vào trong vì búp phần tử.</p></div>`;
}
function filesCard(res, entry) {
  const imgs = (res.files || []).filter((f) => f.kind === "image"), data = (res.files || []).filter((f) => f.kind !== "image");
  const drafts = (entry && entry._images) || [];
  if (!imgs.length && !data.length && !drafts.length) return "";
  return `<div class="card" style="margin-top:16px"><h2>Hình và file kèm theo</h2><div class="grid g3">
    ${imgs.map((im) => `<figure class="fig"><a href="${esc(im.path)}" target="_blank"><img src="${esc(im.path)}" alt="${esc(im.caption)}" loading="lazy"></a><figcaption>${esc(im.caption)}</figcaption></figure>`).join("")}
    ${drafts.map((im) => `<figure class="fig"><img src="${esc(im.url)}" alt="${esc(im.name)}"><figcaption>${esc(im.name)} (chưa lưu)</figcaption></figure>`).join("")}
  </div>${data.length ? `<p>${data.map((f) => `<a href="${esc(f.path)}" target="_blank">${esc(f.caption || f.path)}</a>`).join(" · ")}</p>` : ""}</div>`;
}
function changesTable(spec) {
  if (!spec.changes || !spec.changes.length) return "";
  const rows = spec.changes.map((c) => `<tr><td><span class="id">${esc(c.id)}</span> ${esc(c.name)}</td><td>${esc(c.old)}</td><td><b>${esc(c.new)}</b></td><td>${esc(c.why)}${c.evidence ? `<div class="hint">${esc(c.evidence)}</div>` : ""}</td></tr>`).join("");
  return `<h3>Spec đã giảm so với ${esc(spec.parent || "spec cũ")} (căn cứ mô phỏng cứu sóng)</h3><p class="hint">${esc(spec.note)}</p><div style="overflow-x:auto"><table class="spec real-tab"><thead><tr><th>Tiêu chí</th><th>Cũ</th><th>Mới</th><th>Lý do và số mô phỏng</th></tr></thead><tbody>${rows}</tbody></table></div><p class="hint">Số mô phỏng đầy đủ: <a href="${BASE}/spec-rescue-basis.json" target="_blank"><code>${BASE}/spec-rescue-basis.json</code></a>; script: <code>tools/rescue-spec/</code>.</p>`;
}
function specCard(spec, res) {
  const v = spec.scoring.verdicts, file = res && res.spec ? res.spec : "spec.json";
  return `<details class="card real-how" style="margin-top:16px"><summary><h2>Cách chấm điểm</h2></summary>${changesTable(spec)}
    <p>Mỗi tiêu chí: đạt spec → 100%; chưa đạt → % giảm tuyến tính theo độ lệch, về 0% khi lệch bằng <code>tol</code> (vd S11 −7.5 dB với spec −10, tol 5 dB → 50%). Tổng % là trung bình có trọng số của các tiêu chí có dữ liệu.</p>
    <ul><li><b>${esc(v.kha_thi.label)}</b>: tổng ≥ ${v.kha_thi.min_total}%, mọi tiêu chí <span class="tag-hard">bắt buộc</span> đạt, độ phủ dữ liệu ≥ ${v.kha_thi.min_coverage}%.</li>
    <li><b>${esc(v.can_chinh.label)}</b>: tổng ≥ ${v.can_chinh.min_total}% và mọi tiêu chí bắt buộc ≥ ${v.can_chinh.min_hard_pct}%.</li>
    <li><b>${esc(v.chua_dat.label)}</b>: còn lại. <b>${esc(v.thieu.label)}</b>: điểm cao nhưng thiếu tiêu chí bắt buộc hoặc thiếu dữ liệu.</li></ul>
    <p class="hint">Spec, trọng số, tol và các ngưỡng của kết quả đang xem nằm ở <a href="${BASE}/${file}" target="_blank"><code>${BASE}/${file}</code></a>. Tiêu chí <span class="tag-assumed">giả định</span> là số chưa có trong spec nhóm đã chốt (Claude suy ra hoặc đề xuất); Ben/Côsin chốt thì sửa ở file đó, web và script tự chấm lại.</p></details>`;
}
function howCard() {
  return `<details class="card real-how" style="margin-top:16px"><summary><h2>Đưa kết quả từ file .aedt lên (Côsin / Antigravity)</h2></summary>
    <p>Trong thư mục repo, gõ <code>/upanten</code> cho Antigravity, hoặc chạy tay:</p>
    <pre>py tools/hfss/upload_aedt.py --aedt "D:/HFSS/Patch_v2.aedt" --design Single_Element --kind element --title "Patch v2"
py tools/hfss/upload_aedt.py --aedt "D:/HFSS/Array.aedt" --design Array_2x8 --kind array --title "Mảng 2×8 taper B"</pre>
    <p class="hint">Script mở HFSS ở chế độ nền (chạy được AEDT 2018.2), xuất Touchstone + far field (8 beam Butler cho mảng), tính metric, chấm theo spec rồi commit + push. Đóng project trong HFSS trước khi chạy. Chi tiết: <code>tools/hfss/README.md</code>.</p></details>`;
}

// ---------------------------------------------------------------- charts + sự kiện
function charts(res) {
  const c = res.curves || {}, band = res.band;
  const el = (id) => document.getElementById(id);
  if (res.kind === "element") {
    if (c.sparam && el("rcS")) {
      const names = Object.keys(c.sparam).filter((k) => k !== "f_ghz");
      lineChart(el("rcS"), { series: names.map((n, i) => ({ name: n.replace(/^S(\d)(\d)$/, "S$1$2"), x: c.sparam.f_ghz, y: c.sparam[n], color: tok("viz-categorical-" + (i + 1)) })), xLabel: "Tần số (GHz)", yLabel: "dB", band: [band.f_low_ghz, band.f_high_ghz], limit: { y: -10, label: "−10 dB" } });
    }
    if (c.pattern && el("rcP") && (c.pattern.scan || c.pattern.elev)) {
      const ser = [["scan", "Mặt phẳng quét (ngang)"], ["elev", "Mặt phẳng đứng"]].filter(([k]) => c.pattern[k]).map(([k, n], i) => ({ name: n, x: c.pattern[k].theta_deg, y: c.pattern[k].gain_db, color: tok("viz-categorical-" + (i + 1)) }));
      const top = Math.max(...ser.flatMap((s) => s.y));
      lineChart(el("rcP"), { series: ser, xLabel: "θ (độ)", yLabel: "Gain (dBi)", yMin: Math.floor(top - 30), yMax: Math.ceil(top + 2) });
    }
  } else {
    if (c.beams_scan && c.beams_scan.length && el("rcB")) {
      const top = Math.max(...c.beams_scan.flatMap((b) => b.gain_db));
      const bmap = Object.fromEntries((res.beams || []).map((b) => [b.idx, b]));
      lineChart(el("rcB"), { series: c.beams_scan.map((b) => ({ name: `${bmap[b.idx] && num(bmap[b.idx].peak_deg) && res.spec ? (Math.abs(bmap[b.idx].peak_deg) < 0.5 ? "0" : (bmap[b.idx].peak_deg > 0 ? "+" : "") + Math.round(bmap[b.idx].peak_deg)) + "°" : bmap[b.idx] && num(bmap[b.idx].design_deg) ? (bmap[b.idx].design_deg > 0 ? "+" : "") + bmap[b.idx].design_deg.toFixed(1) + "°" : "Beam " + (b.idx + 1)}`, x: b.theta_deg, y: b.gain_db, color: tok("viz-beam-" + (b.idx % 8)) })), xLabel: "θ (độ)", yLabel: "Gain (dBi)", yMin: Math.floor(top - 30), yMax: Math.ceil(top + 2) });
    }
    if (c.gain_vs_f && el("rcG")) {
      const g = c.gain_vs_f, bm = res.beams || [];
      const names = (i) => (bm[i] && num(bm[i].peak_deg) ? `${bm[i].peak_deg > 0.5 ? "+" : ""}${Math.abs(bm[i].peak_deg) < 0.5 ? 0 : Math.round(bm[i].peak_deg)}°` : `Beam ${i + 1}`);
      const ser = g.beams.map((y, i) => ({ name: names(i), x: g.f_ghz, y, color: tok("viz-beam-" + (i % 8)) }));
      if (g.min_58) ser.push({ name: "Min ±58°", x: g.f_ghz, y: g.min_58, color: tok("neutral-ink"), dash: true });
      lineChart(el("rcG"), { series: ser, xLabel: "Tần số (GHz)", yLabel: "dBi", limit: { y: 10, label: "10 dBi" } });
    }
    if (c.gain_vs_f_il && el("rcGi")) {
      const g = c.gain_vs_f_il, bm = res.beams || [];
      const ser = g.beams.map((y, i) => ({ name: `${bm[i] && bm[i].port ? bm[i].port + " " : ""}${bm[i] && num(bm[i].peak_il_deg) ? (bm[i].peak_il_deg > 0 ? "+" : "") + Math.round(bm[i].peak_il_deg) + "°" : ""}`.trim() || `Beam ${i + 1}`, x: g.f_ghz, y, color: tok("viz-beam-" + (i % 8)) }));
      if (g.min_58) ser.push({ name: "Min ±58° sau IL", x: g.f_ghz, y: g.min_58, color: tok("neutral-ink"), dash: true });
      lineChart(el("rcGi"), { series: ser, xLabel: "Tần số (GHz)", yLabel: "dBi", yMin: 4, yMax: 19, limit: { y: 10, label: "10 dBi" } });
    }
    if (c.active_s11 && el("rcA")) {
      lineChart(el("rcA"), { series: c.active_s11.beams.map((y, i) => ({ name: res.beams && res.beams[i] && num(res.beams[i].peak_deg) ? `${Math.abs(res.beams[i].peak_deg) < 0.5 ? 0 : (res.beams[i].peak_deg > 0 ? "+" : "") + Math.round(res.beams[i].peak_deg)}°` : `Beam ${i + 1}`, x: c.active_s11.f_ghz, y, color: tok("viz-beam-" + (i % 8)) })), xLabel: "Tần số (GHz)", yLabel: "dB", band: [band.f_low_ghz, band.f_high_ghz], limit: { y: -10, label: "−10 dB" } });
    }
  }
}

function msg(t, bad) { const m = document.getElementById("realMsg"); if (m) { m.textContent = t; m.classList.toggle("err", !!bad); } }

async function onFiles(fileList) {
  const files = [...fileList]; if (!files.length) return;
  try {
    msg("Đang đọc file…");
    const { res, images } = await analyzeFiles(files);
    res.id = res.id || "";
    const d = { ...res, _draftId: `d${Date.now()}`, total_pct: score(res, await specOf(res)).total_pct };
    d.id = d.id || d._draftId;
    if (images.length) { d._images = images; d._imageFiles = images.map((i) => i.file); }
    R.drafts = [d, ...R.drafts.filter((x) => x.id !== d.id)];
    saveDrafts();
    R.kind = d.kind; R.sel[d.kind] = "draft:" + d.id;
    await draw();
    msg(`Đã đọc ${files.length} file → bản nháp ${KIND[d.kind].toLowerCase()}. Kiểm tra bảng so sánh bên dưới.`);
  } catch (e) { msg(e.message, true); }
}

function slug(s) { return String(s || "").normalize("NFKD").replace(/đ/g, "d").replace(/Đ/g, "D").replace(/[\u0300-\u036f]/g, "").replace(/[^a-zA-Z0-9]+/g, "-").replace(/^-|-$/g, "").toLowerCase().slice(0, 40) || "kq"; }
const fileB64 = (f) => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1]); r.onerror = no; r.readAsDataURL(f); });

async function saveDraft(d) {
  const A = ABT();
  if (!A.putFiles) throw new Error("Web chưa tải xong, thử lại.");
  const title = (document.getElementById("dTitle") || {}).value || d.title;
  if (!title.trim()) throw new Error("Đặt tên ngắn cho kết quả trước khi lưu.");
  const res = Object.fromEntries(Object.entries(d).filter(([k]) => !k.startsWith("_") && k !== "total_pct"));
  res.title = title.trim(); res.kind = (document.getElementById("dKind") || {}).value || res.kind;
  res.member = A.me() || res.member; res.files = res.files || [];
  res.id = `${res.kind === "element" ? "dpt" : "mang"}-${res.date.replace(/-/g, "")}-${slug(res.title)}-${Date.now().toString(36).slice(-4)}`;
  const dir = `${BASE}/${res.id}`, files = [];
  (d._imageFiles || []).forEach((f, i) => { const ext = f.name.split(".").pop().toLowerCase(); res.files.push({ path: `${dir}/${String(i + 1).padStart(2, "0")}-${slug(f.name.replace(/\.[^.]+$/, ""))}.${ext}`, kind: "image", caption: f.name }); });
  for (let i = 0; i < (d._imageFiles || []).length; i++) files.push({ path: res.files[res.files.length - d._imageFiles.length + i].path, b64: await fileB64(d._imageFiles[i]) });
  res.score = score(res, specNow(res)); delete res.score.rows; // web luôn chấm lại theo spec hiện tại
  files.push({ path: `${dir}/result.json`, b64: A.b64enc(JSON.stringify(res, null, 1) + "\n") });
  let idx = { results: [] };
  try { const cur = await A.gh(`/contents/${BASE}/index.json?ref=main&t=${Date.now()}`); idx = JSON.parse(A.b64dec(cur.content)); } catch (_) { /* chưa có index */ }
  idx.results = [{ id: res.id, kind: res.kind, title: res.title, member: res.member, date: res.date, sample: !!res.sample, path: `${dir}/result.json`, total_pct: res.score.total_pct, verdict: res.score.verdict }, ...idx.results.filter((e) => e.id !== res.id)];
  files.push({ path: `${BASE}/index.json`, b64: A.b64enc(JSON.stringify(idx, null, 1) + "\n") });
  await A.putFiles(files, `anten thực tế: ${res.title} – ${res.score.verdict_label} ${res.score.total_pct}% (web)`);
  R.cache[`${dir}/result.json`] = res; R.cache[`${BASE}/index.json`] = idx; R.index = idx.results;
  R.drafts = R.drafts.filter((x) => x.id !== d.id); saveDrafts();
  R.kind = res.kind; R.sel[res.kind] = res.id;
  return res;
}

function wire(res, s, entry) {
  const host = R.host;
  host.querySelectorAll(".seg [data-kind]").forEach((b) => b.addEventListener("click", () => { R.kind = b.dataset.kind; draw(); }));
  host.querySelectorAll(".real-line[data-kind]").forEach((b) => b.addEventListener("click", () => { R.kind = b.dataset.kind; draw(); }));
  const sel = document.getElementById("realSel"); if (sel) sel.addEventListener("change", () => { R.sel[R.kind] = sel.value; draw(); });
  const drop = document.getElementById("realDrop"), inp = document.getElementById("realFile");
  inp.addEventListener("change", () => onFiles(inp.files));
  drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); inp.click(); } });
  ["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (e) => onFiles(e.dataTransfer.files));
  if (res) charts(res);
  if (entry && entry._draft) {
    const d = R.drafts.find((x) => x.id === entry.id) || entry;
    document.getElementById("dDel").addEventListener("click", () => { R.drafts = R.drafts.filter((x) => x.id !== d.id); saveDrafts(); R.sel[R.kind] = null; draw(); });
    document.getElementById("dDl").addEventListener("click", () => {
      const out = Object.fromEntries(Object.entries(d).filter(([k]) => !k.startsWith("_") && k !== "total_pct"));
      out.title = document.getElementById("dTitle").value || out.title; out.score = score(out, specNow(out)); delete out.score.rows;
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], { type: "application/json" })); a.download = `result-${slug(out.title)}.json`; a.click();
    });
    const sv = document.getElementById("dSave");
    if (sv) sv.addEventListener("click", async () => {
      sv.disabled = true; sv.textContent = "Đang lưu…";
      try { const r = await saveDraft(d); await draw(); (ABT().toast || (() => {}))(`Đã lưu "${r.title}" lên web`, 2500); }
      catch (e) { sv.disabled = false; sv.textContent = "Lưu lên web"; msg(e.message, true); }
    });
    const tk = document.getElementById("dKind"); if (tk) tk.addEventListener("change", () => { d.kind = tk.value; saveDrafts(); R.kind = d.kind; R.sel[d.kind] = "draft:" + d.id; draw(); });
    const tt = document.getElementById("dTitle"); if (tt) tt.addEventListener("change", () => { d.title = tt.value; saveDrafts(); });
  }
}
