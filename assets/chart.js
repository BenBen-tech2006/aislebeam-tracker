// Đồ thị đường SVG có hover, dùng chung cho tab Anten và mục Anten thiết kế thực tế.
// Màu lấy từ design token (design/tokens.css). Thứ tự slot cố định, không xoay vòng.
export const tok = (n) => getComputedStyle(document.documentElement).getPropertyValue("--ab-" + n).trim();
export const SERIES = [1, 2, 3, 4, 5, 6, 7, 8].map((i) => tok("viz-categorical-" + i));
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ---------------- SVG line chart with hover ----------------
export function lineChart(el, { series: allSeries, xLabel, yLabel, band, limit, yMin, yMax, xMin, xMax }) {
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

