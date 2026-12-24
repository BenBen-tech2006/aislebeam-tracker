// Mục "Board MCU" trong tab Anten: bộ file gia công board MCU + SP8T của Khang (T-016).
// Dữ liệu: data/board/mcu-sp8t/board.json (viết tay từ README_FAB_SPECS.txt và kiểm tra Gerber),
// ảnh top.png / bottom.png dựng từ Gerber bằng tools/board/render_gerber.py, zip gốc Fabrication_Outputs.zip.
import { esc } from "./chart.js";

const DIR = "data/board/mcu-sp8t";
const fmtD = (d) => (d ? d.split("-").reverse().join("/") : "");
function loadCss() {
  const href = new URL("./antenna-board.css?v=20261224b", import.meta.url).href;
  if (document.querySelector(`link[href="${href}"]`)) return Promise.resolve();
  return new Promise((res) => { const l = document.createElement("link"); l.rel = "stylesheet"; l.href = href; l.onload = l.onerror = res; document.head.appendChild(l); });
}

const chk = (c) => `<li class="${c.ok ? "ok" : "chk"}"><i aria-hidden="true">${c.ok ? "✓" : "?"}</i><span>${esc(c.text)}</span></li>`;
function viaCard(B) {
  const v = B.via_fix; if (!v) return "";
  return `<div class="card" style="margin-top:16px"><h2>${esc(v.title)}</h2><p>${esc(v.intro)}</p>
    <div class="tbl-wrap"><table class="kv bd-ring"><thead><tr>${v.ring_head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${v.ring.map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
    <ul class="bd-chk" style="margin-top:12px">${v.findings.map(chk).join("")}</ul><p class="hint">${esc(v.method)}</p></div>`;
}

export async function renderBoard(host) {
  host.innerHTML = `<div class="card">Đang tải dữ liệu board…</div>`;
  let B;
  try {
    await loadCss();
    const r = await fetch(`${DIR}/board.json?t=${Date.now()}`);
    if (!r.ok) throw new Error(`${r.status}`);
    B = await r.json();
  } catch (e) { host.innerHTML = `<div class="card">Không tải được ${DIR}/board.json: ${esc(e.message)}</div>`; return; }
  const spec = B.specs.map((g) => `<tr class="grp"><td colspan="2">${esc(g.group)}</td></tr>` + g.rows.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join("")).join("");
  const view = (side, label) => `<figure class="fig"><a class="bd-view" href="${DIR}/${side}.png" target="_blank" rel="noopener" title="Mở ảnh lớn"><img src="${DIR}/${side}.png" alt="${label} của board MCU + SP8T, dựng từ Gerber" loading="lazy"></a><figcaption>${label}</figcaption></figure>`;
  host.innerHTML = `
  <div class="card">
    <div class="bd-head"><div><h2>${esc(B.title)}</h2><div class="hint">${esc(B.status)} Cập nhật ${fmtD(B.updated)}, việc ${esc(B.task)}.</div></div>
      <div class="bd-dls">${B.download_fix ? `<a class="bd-dl" href="${B.download_fix.path}" download>${esc(B.download_fix.label)} · ${B.download_fix.size_kb} KB</a>` : ""}<a class="bd-dl ${B.download_fix ? "alt" : ""}" href="${B.download.path}" download>${esc(B.download.label)} · ${B.download.size_kb} KB</a></div></div>
    <p>${esc(B.summary)}</p>${B.download_fix ? `<p class="hint">${esc(B.download_fix.note)}</p>` : ""}
    <div class="bd-mcu"><b>MCU phụ: ${esc(B.mcu.chosen)}</b> (${esc(B.mcu.by)}). ${esc(B.mcu.note)}</div>
    <div class="bd-stat"><div><b>142 × 122</b><span>mm, 4 lớp FR-4 1,6 mm</span></div><div><b>1.081</b><span>lỗ khoan, nhỏ nhất 0,30 mm (bản via 0,30)</span></div><div><b>16</b><span>đầu nối SMA, 2 phân cực × 8 beam</span></div><div><b>188</b><span>linh kiện theo README</span></div></div>
    <div class="grid g2">${view("top", "Mặt trên (Top)")}${view("bottom", "Mặt dưới (Bottom)")}</div>
    <p class="hint">${esc(B.render_note)}</p>
  </div>
  ${viaCard(B)}
  <div class="grid g2" style="margin-top:16px">
    <div class="card"><h2>Thông số gia công</h2><table class="kv bd-spec">${spec}</table></div>
    <div><div class="card"><h2>Kiểm tra khi dựng ảnh</h2><ul class="bd-chk">${B.checks.map(chk).join("")}</ul></div>
      <div class="card" style="margin-top:16px"><h2>File trong gói</h2><table class="kv bd-files">${B.download.contains.map(([f, t]) => `<tr><td><code>${esc(f)}</code></td><td>${esc(t)}</td></tr>`).join("")}</table>
        <h2 style="margin-top:14px">Lớp trong Gerber</h2><table class="kv bd-files">${B.layers.map(([e, t]) => `<tr><td><code>${esc(e)}</code></td><td>${esc(t)}</td></tr>`).join("")}</table></div></div>
  </div>`;
}
