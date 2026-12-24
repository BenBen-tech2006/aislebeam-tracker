/* AisleBeam5G: tab Ngân sách (gói B), 4 mục con như tab Anten: Tổng hợp · Butler + anten · MCU và linh kiện · Còn lại.
   Dữ liệu: data/budget/budget.json (schema aislebeam-budget/2). Sửa dòng linh kiện ngay trên web:
   - có trạm lưu (assistant.proxy trong data/team.json) + đã chọn tên: lưu cho cả nhóm qua op budget_set (như tick, task);
   - chưa có trạm hoặc trạm chưa cập nhật: lưu tạm trên máy này (localStorage).
   Không có số nào viết cứng ở đây. Màu lấy từ design token (--ab-*). */
(() => {
  "use strict";
  const $ = (q, el = document) => el.querySelector(q);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const VER = "20261224f";
  const LS_ME = "abt_me", LS_KEY = "abt_team_key", LS_LOCAL = "abt_budget_local";
  const SUBS = [["tong", "Tổng hợp"], ["butler", "Butler + anten"], ["mcu", "MCU và linh kiện"], ["conlai", "Còn lại"]];
  const EF = ["block", "ref", "part", "store", "url", "pkg", "qty", "qty3", "scale", "cur", "price", "tax", "conf", "note"];
  const NOPRICE = /^Chưa có giá/;
  const nf = new Intl.NumberFormat("vi-VN");
  const vnd = (x) => nf.format(Math.round(x)) + " đ";
  const usd = (x) => "$" + nf.format(Math.round(x));
  const toast = (m, ms) => { const t = $("#toast"); if (!t) return; t.textContent = m; t.classList.remove("hidden"); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.add("hidden"), ms || 3500); };
  const me = () => localStorage.getItem(LS_ME) || "";

  let D = null, P = null, W = {}, S = [], proxy = "", mode = "local", sub = "tong", stationOld = false;
  const status = {}, chain = {}, timers = {};

  // ---------- so khớp dòng (giống scripts/pull_web_state.py) ----------
  const canon = (r) => (r ? JSON.stringify(EF.map((k) => (k === "qty" || k === "price" ? +r[k] || 0 : k === "qty3" ? (r[k] === "" || r[k] == null ? "" : +r[k]) : k === "tax" ? (r[k] ? 1 : 0) : String(r[k] ?? "")))) : null);
  const pick = (r) => { const o = {}; EF.forEach((k) => (o[k] = r[k] ?? (k === "qty" || k === "price" || k === "tax" ? 0 : ""))); return o; };

  // Dòng hiệu lực = dòng trong repo + phần sửa từ web (nếu còn áp dụng được)
  function rebuild() {
    S = D.sections.map((sec) => ({ id: sec.id, title: sec.title, rows: [] }));
    const byId = {}; S.forEach((s) => (byId[s.id] = s));
    const seen = new Set();
    D.sections.forEach((sec, i) => sec.rows.forEach((r) => {
      seen.add(r.id);
      const e = W[r.id]; let row = { ...r }, hide = false;
      if (e) {
        const cr = canon(r), cb = canon(e.base);
        if (e.deleted) hide = e.base == null || cr === cb;
        else if (cr !== canon(e.fields) && (e.base == null || cr === cb)) row = { ...r, ...e.fields };
      }
      if (!hide) S[i].rows.push({ ...row, id: r.id, _base: r });
    }));
    Object.keys(W).forEach((id) => {
      const e = W[id];
      if (seen.has(id) || !e.create || e.deleted || !byId[e.section]) return;
      byId[e.section].rows.push({ ...e.fields, id, _base: null, _at: e.at });
    });
    S.forEach((s) => { const old = s.rows.filter((r) => r._at).sort((a, b) => (a._at < b._at ? -1 : 1)); s.rows = s.rows.filter((r) => !r._at).concat(old); });
  }

  // ---------- tính ----------
  function calc() {
    const nodes = P.nodes || 3; let taxBase1 = 0, taxBase3 = 0;
    const secs = S.map((s) => {
      const rows = s.rows.map((r) => {
        const unit = (r.cur === "USD" ? 1 * r.price * P.rate : +r.price || 0), q1 = +r.qty || 0, auto3 = r.scale === "fixed" ? q1 : q1 * nodes, q3 = r.qty3 === "" || r.qty3 == null ? auto3 : +r.qty3 || 0;
        const c1 = unit * q1, c3 = unit * q3;
        if (r.tax) { taxBase1 += c1; taxBase3 += c3; }
        return { r, unit, q1, q3, auto3, c1, c3 };
      });
      return { id: s.id, title: s.title, rows, s1: rows.reduce((a, x) => a + x.c1, 0), s3: rows.reduce((a, x) => a + x.c3, 0) };
    });
    const sub1 = secs.reduce((a, s) => a + s.s1, 0), sub3 = secs.reduce((a, s) => a + s.s3, 0);
    const tax1 = taxBase1 * P.tax, tax3 = taxBase3 * P.tax, res1 = (sub1 + tax1) * P.reserve, res3 = (sub3 + tax3) * P.reserve;
    const missing = secs.reduce((a, s) => a + s.rows.filter((x) => NOPRICE.test(x.r.conf || "")).length, 0);
    return { missing, secs, tax1, tax3, res1, res3, t1: sub1 + tax1 + res1, t3: sub3 + tax3 + res3 };
  }

  // ---------- trạm lưu ----------
  async function station(payload) {
    const r = await fetch(proxy, { method: "POST", body: JSON.stringify({ app: "aislebeam-tracker", team_key: localStorage.getItem(LS_KEY) || "", ...payload }), redirect: "follow" });
    return r.json();
  }
  async function loadState() {
    try {
      const t = await (await fetch("data/team.json?v=" + VER)).json();
      proxy = ((t.ticks || {}).proxy) || ((t.assistant || {}).proxy) || "";
    } catch (_) { proxy = ""; }
    if (proxy) {
      try {
        const j = await station({ op: "ticks_get" });
        if (j && j.ok && "budget" in j) { W = j.budget || {}; mode = "station"; stationOld = false; return; }
        if (j && j.ok) stationOld = true;
      } catch (_) { /* rơi xuống chế độ máy này */ }
    }
    mode = "local";
    try { W = JSON.parse(localStorage.getItem(LS_LOCAL) || "{}"); } catch (_) { W = {}; }
  }
  const saveLocal = (id, e) => { W[id] = e; localStorage.setItem(LS_LOCAL, JSON.stringify(W)); };

  function setStatus(id, s, txt) {
    status[id] = [s, txt];
    const el = document.querySelector(`[data-st="${id}"]`);
    if (el) { el.className = "bg-st " + s; el.title = txt; el.textContent = s === "ok" ? "✓" : s === "busy" ? "…" : s === "warn" ? "!" : ""; }
  }

  function findRow(id) { for (const s of S) { const r = s.rows.find((x) => x.id === id); if (r) return [s, r]; } return [null, null]; }

  async function doSave(id, del) {
    const [sec, row] = findRow(id);
    const secId = sec ? sec.id : (W[id] || {}).section;
    if (!del && (!row || !String(row.part || "").trim())) { setStatus(id, "warn", "Nhập tên linh kiện thì mới lưu."); return; }
    const base = row ? row._base : ((W[id] || {}).base || null);
    const body = { op: "budget_set", key: id, section: secId, fields: del ? {} : pick(row), base: base ? pick(base) : null, create: !base, deleted: !!del, by: me(), rev: (W[id] || {}).rev || 0 };
    const entry = { section: secId, fields: del ? {} : pick(row), base: body.base, create: !base, deleted: !!del, at: new Date().toISOString(), rev: body.rev + 1 };
    if (mode === "local") { saveLocal(id, entry); setStatus(id, "ok", "Đã lưu trên máy này."); return; }
    setStatus(id, "busy", "Đang lưu…");
    try {
      const j = await station(body);
      if (j && j.ok) { W[id] = j.entry; setStatus(id, "ok", "Đã lưu cho cả nhóm (" + j.entry.by + ")."); return; }
      if (j && j.conflict) { W[id] = j.entry || W[id]; toast("Có người vừa sửa dòng này, đã tải lại bản mới.", 5000); rebuild(); render(); return; }
      const msg = (j && j.error && j.error.message) || "Trạm không lưu được.";
      if (/op không hợp lệ/.test(msg)) { stationOld = true; mode = "local"; saveLocal(id, entry); setStatus(id, "warn", "Trạm chưa cập nhật, lưu trên máy này."); toast("Trạm lưu chưa có bản mới (cần Ben Deploy → New version). Tạm lưu trên máy này.", 6000); render(); return; }
      setStatus(id, "warn", msg); toast(msg, 6000);
    } catch (e) { setStatus(id, "warn", "Không kết nối được trạm."); toast("Không kết nối được trạm lưu.", 5000); }
  }
  const queue = (id, del) => { chain[id] = (chain[id] || Promise.resolve()).then(() => doSave(id, del)).catch(() => {}); return chain[id]; };
  function schedule(id) { clearTimeout(timers[id]); setStatus(id, "busy", "Đang chờ lưu…"); timers[id] = setTimeout(() => queue(id, false), 700); }

  function needName() {
    if (mode !== "station" || me()) return false;
    toast("Chọn tên của bạn ở nút góc dưới thanh bên trước khi sửa.", 5000);
    const b = $("#btnSettings"); if (b) b.click();
    return true;
  }

  // ---------- hiển thị ----------
  const hue = (s) => { let h = 0; for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h % 6; };
  const num = (x) => nf.format(Math.round(x));
  const cell = (id, k, v, extra = "") => `<input data-id="${id}" data-f="${k}" value="${esc(v)}" ${extra}>`;

  function rowHtml(x, i) {
    const r = x.r, id = r.id, st = status[id] || ["", ""];
    const link = r.url ? `<a class="bg-open" href="${esc(r.url)}" target="_blank" rel="noopener" title="${esc(r.url)}">Mở link ${esc(r.store || "")}</a>` : "";
    return `<tr data-row="${id}"${NOPRICE.test(r.conf || "") ? ' class="nop"' : ""}>
      <td class="c"><span class="bg-st ${st[0]}" data-st="${id}" title="${esc(st[1])}">${st[0] === "ok" ? "✓" : st[0] === "busy" ? "…" : st[0] === "warn" ? "!" : ""}</span>${i + 1}</td>
      <td>${cell(id, "block", r.block, 'placeholder="Khối"')}</td>
      <td>${cell(id, "ref", r.ref, 'class="mono" placeholder="Ký hiệu"')}</td>
      <td><textarea rows="3" data-id="${id}" data-f="part" class="wide" placeholder="Linh kiện / mã tham chiếu">${esc(r.part)}</textarea></td>
      <td><input data-id="${id}" data-f="store" list="bgStores" value="${esc(r.store)}" class="store s${hue(r.store)}" placeholder="Nơi mua"></td>
      <td class="lk">${cell(id, "url", r.url, 'placeholder="Dán link mua hàng"')}${link}</td>
      <td>${cell(id, "pkg", r.pkg, 'placeholder="Gói"')}</td>
      <td class="n"><input type="number" min="0" step="1" data-id="${id}" data-f="qty" value="${esc(r.qty)}"><select data-id="${id}" data-f="scale" title="Nhân theo số node hay cố định"><option value="node"${r.scale !== "fixed" ? " selected" : ""}>theo node</option><option value="fixed"${r.scale === "fixed" ? " selected" : ""}>cố định</option></select></td>
      <td class="n"><input type="number" min="0" step="1" data-id="${id}" data-f="qty3" value="${r.qty3 === "" || r.qty3 == null ? "" : esc(r.qty3)}" placeholder="${num(x.auto3)}" title="Để trống = tự tính (SL × số node, hoặc bằng SL/1 node nếu cố định). Nhập số để ghi đè, ví dụ 2 đơn PCB."></td>
      <td class="n"><input type="number" min="0" step="any" data-id="${id}" data-f="price" value="${esc(r.price)}"><select data-id="${id}" data-f="cur"><option${r.cur !== "USD" ? " selected" : ""}>VND</option><option${r.cur === "USD" ? " selected" : ""}>USD</option></select><small data-usd="${id}">${r.cur === "USD" ? "≈ " + vnd(x.unit) : ""}</small></td>
      <td class="n ro b" data-c1="${id}">${num(x.c1)}</td>
      <td class="n ro b" data-c3="${id}">${num(x.c3)}</td>
      <td><textarea rows="3" data-id="${id}" data-f="note" class="note" placeholder="Ghi chú">${esc(r.note)}</textarea><small class="cf">${esc(r.conf || "")}</small></td>
      <td class="act"><label title="Tính thuế nhập khẩu + VAT cho dòng này"><input type="checkbox" data-id="${id}" data-f="tax"${r.tax ? " checked" : ""}> Thuế</label><button type="button" class="bg-del" data-del="${id}" title="Xoá dòng">✕</button></td></tr>`;
  }

  function sectionHtml(secId) {
    const c = calc(), s = c.secs.find((x) => x.id === secId);
    const stores = [...new Set(c.secs.flatMap((z) => z.rows.map((x) => x.r.store)).filter(Boolean))];
    const nodes = P.nodes || 3;
    return `<section class="card bg-table"><div class="card-h"><h2>${esc(s.title)}</h2><span class="bg-lab">Sửa trực tiếp trong ô, tự lưu. SL ${nodes} node = SL × ${nodes} (dòng "theo node"), dòng "cố định" không nhân.</span></div>
      <div class="bg-scroll"><table class="bg-edit"><thead><tr><th>STT</th><th>Khối</th><th>Ký hiệu</th><th>Linh kiện / Mã tham chiếu</th><th>Nơi mua</th><th>Link mua hàng</th><th>Gói (Footprint)</th><th>SL / 1 node</th><th>SL / ${nodes} node</th><th>Đơn giá</th><th>Thành tiền 1 node (VND)</th><th>Thành tiền ${nodes} node (VND)</th><th>Ghi chú</th><th></th></tr></thead>
      <tbody>${s.rows.map(rowHtml).join("") || `<tr><td colspan="14" class="bg-none">Chưa có dòng nào. Bấm "Thêm linh kiện".</td></tr>`}
      ${secId === "conlai" ? `<tr class="sum"><td colspan="10">Thuế nhập khẩu + VAT (${Math.round(P.tax * 100)}% trên dòng đánh dấu Thuế, tính trên cả 3 mục)</td><td class="n" data-tax1>${num(c.tax1)}</td><td class="n" data-tax3>${num(c.tax3)}</td><td colspan="2"></td></tr>
      <tr class="sum"><td colspan="10">Dự phòng (${Math.round(P.reserve * 100)}%)</td><td class="n" data-res1>${num(c.res1)}</td><td class="n" data-res3>${num(c.res3)}</td><td colspan="2"></td></tr>` : ""}
      <tr class="tot"><td colspan="10">Cộng mục</td><td class="n" data-s1="${secId}">${num(s.s1)}</td><td class="n" data-s3="${secId}">${num(s.s3)}</td><td colspan="2"></td></tr></tbody></table></div>
      <datalist id="bgStores">${stores.map((x) => `<option value="${esc(x)}">`).join("")}</datalist>
      <div class="bg-bar"><button type="button" class="primary" data-add="${secId}">+ Thêm linh kiện</button><button type="button" data-csv>Tải CSV cả 3 mục</button></div></section>`;
  }

  function csv() {
    const c = calc(), nodes = P.nodes || 3, q = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const head = ["Mục", "STT", "Khối", "Ký hiệu", "Linh kiện / Mã tham chiếu", "Nơi mua", "Link mua hàng", "Gói (Footprint)", "SL / 1 node", `SL / ${nodes} node`, "Kiểu SL", "Tiền tệ", "Đơn giá", "Đơn giá (VND)", "Thành tiền 1 node (VND)", `Thành tiền ${nodes} node (VND)`, "Thuế", "Độ tin cậy giá", "Ghi chú"];
    const lines = [head.map(q).join(",")];
    c.secs.forEach((s) => s.rows.forEach((x, i) => lines.push([s.title, i + 1, x.r.block, x.r.ref, x.r.part, x.r.store, x.r.url, x.r.pkg, x.q1, x.q3, x.r.scale === "fixed" ? "cố định" : "theo node", x.r.cur, x.r.price, Math.round(x.unit), Math.round(x.c1), Math.round(x.c3), x.r.tax ? "có" : "", x.r.conf, x.r.note].map(q).join(","))));
    lines.push(["", "", "", "", "Thuế NK + VAT", "", "", "", "", "", "", "", "", "", Math.round(c.tax1), Math.round(c.tax3)].map(q).join(","));
    lines.push(["", "", "", "", "Dự phòng", "", "", "", "", "", "", "", "", "", Math.round(c.res1), Math.round(c.res3)].map(q).join(","));
    lines.push(["", "", "", "", "TỔNG", "", "", "", "", "", "", "", "", "", Math.round(c.t1), Math.round(c.t3)].map(q).join(","));
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" }));
    a.download = "ngan-sach-AisleBeam5G.csv"; document.body.appendChild(a); a.click(); a.remove();
  }

  function tongHtml() {
    const c = calc(), nodes = P.nodes || 3, over1 = c.t1 > P.budget, over3 = c.t3 > P.budget, pct = c.t1 / P.budget;
    const parts = [...c.secs.map((s) => [s.title, s.s1, s.s3]), ["Thuế NK + VAT", c.tax1, c.tax3], ["Dự phòng", c.res1, c.res3]];
    const max = Math.max(...parts.map((p) => Math.max(p[1], p[2])), 1);
    return `<section class="bg-hero"><div><h2>Dự toán <em>chế tạo</em> gói B</h2>
      <p>Butler 8×8 FR4 đặt JLCPCB + SP8T + mảng 2×8 FR4, MCU dùng ESP có sẵn. Ngân sách chế tạo trước mắt tính <b>1 node</b>; cột ${nodes} node là phương án mở rộng. Bảng chia 3 mục (Butler + anten, MCU và linh kiện, Còn lại). Không tính đi lại, VNA và thiết bị mượn của lab.</p>
      <p class="bg-sub">Cập nhật ${esc(D.updated)} · <a href="#budget?butler" data-go="butler">Sửa linh kiện</a> · <button type="button" class="bg-link" data-csv>Tải CSV</button></p></div>
      <div class="bg-meter ${over1 ? "over" : ""}" role="img" aria-label="Đã dùng ${Math.round(pct * 100)}% ngân sách">
        <span>1 node</span><b>${vnd(c.t1)}</b><span>${usd(c.t1 / P.rate)} · ${Math.round(pct * 100)}% ngân sách ${vnd(P.budget)}</span>
        <i class="bg-track"><u style="width:${Math.min(100, pct * 100).toFixed(1)}%"></u></i>
        ${c.missing ? `<small class="bad">Chưa gồm ${c.missing} dòng chưa có giá (đang tính 0 đ), tổng thật sẽ cao hơn.</small>` : ""}<small>${over1 ? "Vượt " + vnd(c.t1 - P.budget) : "Còn dư " + vnd(P.budget - c.t1)} · ${nodes} node: <b class="${over3 ? "bad" : ""}">${vnd(c.t3)}</b> (${over3 ? "vượt " + vnd(c.t3 - P.budget) : "dưới ngân sách"})</small>
      </div></section>
    <section class="bg-cols">
      <div class="card"><div class="card-h"><h2>Cơ cấu chi phí</h2><span class="bg-lab">VND · 1 node / ${nodes} node</span></div>
        <ul class="bg-bars">${parts.map(([n, v1, v3], i) => `<li><span class="bn">${esc(n)}</span><i class="bt"><u style="width:${(v1 / max * 100).toFixed(1)}%"></u><u class="b3" style="width:${(Math.max(v3 - v1, 0) / max * 100).toFixed(1)}%"></u></i><b>${num(v1)}</b><em>${num(v3)}</em></li>`).join("")}
        <li class="tot"><span class="bn">Tổng</span><i></i><b>${num(c.t1)}</b><em>${num(c.t3)}</em></li></ul>
        <p class="bg-note">Thanh đậm là 1 node, phần nhạt thêm vào cho ${nodes} node. PCB JLCPCB (5 tấm/đơn) và vận chuyển là chi phí cố định nên không nhân ${nodes}.</p>
      </div>
      <div class="card"><div class="card-h"><h2>Tham số</h2><span class="bg-lab">chỉnh để thử, không lưu</span></div>
        <div class="bg-params">
          <label>Tỷ giá VND/USD<input type="number" id="bgRate" min="20000" step="100" value="${P.rate}"></label>
          <label>Thuế NK + VAT (%)<input type="number" id="bgTax" min="0" max="50" step="1" value="${Math.round(P.tax * 100)}"></label>
          <label>Dự phòng (%)<input type="number" id="bgRes" min="0" max="50" step="1" value="${Math.round(P.reserve * 100)}"></label>
          <label>Ngân sách (VND)<input type="number" id="bgBud" min="0" step="500000" value="${P.budget}"></label>
        </div>
        <p class="bg-note">Số lượng, đơn giá, link sửa ở 3 mục con. Thuế chỉ áp cho dòng đánh dấu Thuế (IC, vận chuyển đơn IC, hàng JLCPCB trả thuế khi nhận).</p>
      </div></section>
    <section class="bg-cols">
      <div class="card"><div class="card-h"><h2>Giả định</h2></div><ul class="bg-list">${D.assumptions.map((a) => `<li>${esc(a)}</li>`).join("")}</ul></div>
      <div class="card"><div class="card-h"><h2>Việc cần làm trước khi đặt</h2></div><ul class="bg-todo">${D.todo.map((t) => `<li><b>${esc(t.item)}</b><span>${esc(t.do)}</span><small>${esc(t.who)} · ${esc(t.impact)}</small></li>`).join("")}</ul></div>
    </section>`;
  }

  function bannerHtml() {
    if (mode === "station" && !stationOld) return `<div class="bg-banner ok">Sửa trên web được lưu cho cả nhóm${me() ? " (bạn là " + esc(me()) + ")" : ". Chọn tên của bạn ở nút góc dưới thanh bên trước khi sửa"}.</div>`;
    return `<div class="bg-banner warn">${stationOld ? "Trạm lưu chưa có bản mới (Ben cần Deploy → New version cho proxy/gemini-proxy.gs). " : "Chưa kết nối trạm lưu. "}Phần sửa chỉ lưu trên máy này, chưa chia sẻ cho nhóm.</div>`;
  }

  function render() {
    const root = $("#view-budget"); if (!root) return;
    if (!D) { root.innerHTML = '<div class="card bg-empty"><b>Chưa có dữ liệu ngân sách</b><span>Thiếu <code>data/budget/budget.json</code>.</span></div>'; return; }
    const body = sub === "tong" ? tongHtml() : sectionHtml(sub);
    root.innerHTML = `<div class="bg-subnav seg" role="tablist" aria-label="Mục trong tab Ngân sách">${SUBS.map(([k, l]) => `<button role="tab" data-sub="${k}" class="${k === sub ? "on" : ""}" aria-selected="${k === sub}">${l}</button>`).join("")}</div>${bannerHtml()}${body}`;
    const bind = (id, k, f = (v) => v) => { const el = $(id); if (el) el.addEventListener("change", () => { const v = parseFloat(el.value); if (Number.isFinite(v) && v >= 0) { P[k] = f(v); render(); } }); };
    bind("#bgRate", "rate"); bind("#bgTax", "tax", (v) => v / 100); bind("#bgRes", "reserve", (v) => v / 100); bind("#bgBud", "budget");
  }

  function refreshTotals() {
    const c = calc(), set = (q, v) => { const e = document.querySelector(q); if (e) e.textContent = num(v); };
    c.secs.forEach((s) => {
      set(`[data-s1="${s.id}"]`, s.s1); set(`[data-s3="${s.id}"]`, s.s3);
      s.rows.forEach((x) => {
        const id = x.r.id; { const q = document.querySelector(`[data-id="${id}"][data-f="qty3"]`); if (q) q.placeholder = num(x.auto3); } set(`[data-c1="${id}"]`, x.c1); set(`[data-c3="${id}"]`, x.c3);
        const u = document.querySelector(`[data-usd="${id}"]`); if (u) u.textContent = x.r.cur === "USD" ? "≈ " + vnd(x.unit) : "";
      });
    });
    set("[data-tax1]", c.tax1); set("[data-tax3]", c.tax3); set("[data-res1]", c.res1); set("[data-res3]", c.res3);
  }

  function setSub(k) {
    sub = SUBS.some(([x]) => x === k) ? k : "tong";
    history.replaceState(null, "", sub === "tong" ? "#budget" : "#budget?" + sub);
    render(); window.scrollTo({ top: 0 });
  }

  // ---------- sự kiện ----------
  const root0 = () => $("#view-budget");
  function onEdit(e) {
    const t = e.target; if (!t.dataset || !t.dataset.f || !t.dataset.id) return;
    if (e.type === "input" && (t.tagName === "SELECT" || t.type === "checkbox")) return; // chọn/tick dùng change
    if (needName()) { return; }
    const [, row] = findRow(t.dataset.id); if (!row) return;
    const f = t.dataset.f;
    row[f] = t.type === "checkbox" ? (t.checked ? 1 : 0) : t.type === "number" ? (t.value === "" ? (f === "qty3" ? "" : 0) : +t.value) : t.value;
    if (f === "store") t.className = "store s" + hue(t.value);
    refreshTotals();
    schedule(row.id);
  }
  document.addEventListener("input", (e) => { if (root0() && root0().contains(e.target)) onEdit(e); });
  document.addEventListener("change", (e) => { if (root0() && root0().contains(e.target)) { const t = e.target; if (t.dataset && t.dataset.f && (t.tagName === "SELECT" || t.type === "checkbox")) onEdit(e); else if (t.dataset && t.dataset.f === "url") { const [, r] = findRow(t.dataset.id); if (r) render(); } } });
  document.addEventListener("focusin", (e) => { if (root0() && root0().contains(e.target) && e.target.dataset && e.target.dataset.f && needName()) e.target.blur(); });
  document.addEventListener("click", (e) => {
    const r0 = root0(); if (!r0) return;
    if (!r0.contains(e.target)) return;
    const s = e.target.closest("[data-sub]"); if (s) { setSub(s.dataset.sub); return; }
    const g = e.target.closest("[data-go]"); if (g) { e.preventDefault(); setSub(g.dataset.go); return; }
    if (e.target.closest("[data-csv]")) { csv(); return; }
    const add = e.target.closest("[data-add]");
    if (add) {
      if (needName()) return;
      const sec = S.find((x) => x.id === add.dataset.add), id = "n-" + Date.now().toString(36);
      sec.rows.push({ id, block: "", ref: "", part: "", store: "", url: "", pkg: "", qty: 1, qty3: "", scale: "node", cur: "VND", price: 0, tax: 0, conf: "", note: "", _base: null });
      render(); const el = document.querySelector(`[data-id="${id}"][data-f="part"]`); if (el) el.focus();
      setStatus(id, "warn", "Nhập tên linh kiện thì mới lưu."); return;
    }
    const del = e.target.closest("[data-del]");
    if (del) {
      if (!del.classList.contains("arm")) { del.classList.add("arm"); del.textContent = "Xoá?"; setTimeout(() => { del.classList.remove("arm"); del.textContent = "✕"; }, 3000); return; }
      if (needName()) return;
      const id = del.dataset.del, [sec, row] = findRow(id);
      if (!sec) return;
      sec.rows.splice(sec.rows.indexOf(row), 1);
      if (row._base || W[id]) queue(id, true);
      render(); refreshTotals();
    }
  });

  window.addEventListener("hashchange", () => { if (location.hash.startsWith("#budget") && D) { const h = location.hash.split("?")[1]; const k = SUBS.some(([x]) => x === h) ? h : "tong"; if (k !== sub) { sub = k; render(); } } });

  (async () => {
    const j = await fetch("data/budget/budget.json?v=" + VER).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (j) { D = j; P = { ...j.params }; const h = location.hash.split("?")[1]; if (location.hash.startsWith("#budget") && SUBS.some(([k]) => k === h)) sub = h; await loadState(); rebuild(); }
    render();
    window.dispatchEvent(new Event("abbudget"));
  })();
  // Tóm tắt một dòng cho Tổng quan (assets/app.js): tổng 1 node theo tham số mặc định trong file.
  window.ABBudget = { summary() {
    if (!D) return null;
    const keep = P; P = { ...D.params }; const c = calc(), r = P.rate, b = P.budget; P = keep;
    return { total: vnd(c.t1), usd: usd(c.t1 / r), pct: Math.round((c.t1 / b) * 100), budget: vnd(b), over: c.t1 > b };
  } };
})();
