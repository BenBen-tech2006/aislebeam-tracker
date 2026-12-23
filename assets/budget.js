/* AisleBeam5G: tab Ngân sách (gói B). Dữ liệu: data/budget/budget.json (sinh bằng tools/budget/make_web_data.py từ file xlsx).
   Không có số nào viết cứng ở đây. Tỷ giá, thuế, dự phòng chỉnh được trên trang (chỉ tính lại ở máy, không lưu). Màu lấy từ token --ab-*. */
(() => {
  "use strict";
  const $ = (q, el = document) => el.querySelector(q);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const VER = "20261223a";
  const nf = new Intl.NumberFormat("vi-VN");
  const vnd = (x) => nf.format(Math.round(x)) + " đ";
  const usd = (x) => "$" + nf.format(Math.round(x));
  let D = null, P = null;

  function calc() {
    const r = P.rate; let sub = 0, taxBase = 0;
    const groups = D.groups.map((g) => {
      const items = g.items.map((it) => {
        const unit = it.cur === "USD" ? it.price * r : it.price, amt = unit * it.qty;
        sub += amt; if (it.cur === "USD" && it.tax) taxBase += amt;
        return { ...it, unitVnd: unit, amt };
      });
      return { ...g, items, sum: items.reduce((a, b) => a + b.amt, 0) };
    });
    const tax = taxBase * P.tax, reserve = (sub + tax) * P.reserve, total = sub + tax + reserve;
    return { groups, sub, tax, reserve, total, left: P.budget - total };
  }

  const confCls = (c) => (/^(Báo giá|Có nguồn)/.test(c || "") ? "ok" : "est");

  function render() {
    const root = $("#view-budget"); if (!root) return;
    if (!D) { root.innerHTML = '<div class="card bg-empty"><b>Chưa có dữ liệu ngân sách</b><span>Chạy <code>python tools/budget/make_web_data.py</code> để sinh <code>data/budget/budget.json</code> từ file xlsx.</span></div>'; return; }
    const c = calc(), over = c.left < 0, pct = c.total / P.budget;
    const parts = [...c.groups.map((g) => [g.title.replace(/\s*\(.*$/, ""), g.sum]), ["Thuế NK + VAT", c.tax], ["Dự phòng", c.reserve]];
    const max = Math.max(...parts.map((p) => p[1]), 1);
    root.innerHTML = `
    <section class="bg-hero">
      <div><h2>Dự toán <em>chế tạo</em> gói B</h2>
      <p>Butler 8×8 FR4 đặt JLCPCB + SP8T + mảng 2×8 FR4, MCU dùng ESP có sẵn. Tính chế tạo 1 bộ; 5 tấm mỗi đơn đủ cho 3 nút anten. Không tính đi lại, VNA và thiết bị mượn của lab.</p>
      <p class="bg-sub">Cập nhật ${esc(D.updated)} · <a href="${esc("data/budget/du-toan-ngan-sach.xlsx")}" download>Tải file Excel</a></p></div>
      <div class="bg-meter ${over ? "over" : ""}" role="img" aria-label="Đã dùng ${Math.round(pct * 100)}% ngân sách">
        <b>${vnd(c.total)}</b><span>${usd(c.total / P.rate)} · ${Math.round(pct * 100)}% ngân sách ${vnd(P.budget)}</span>
        <i class="bg-track"><u style="width:${Math.min(100, pct * 100).toFixed(1)}%"></u></i>
        <small>${over ? "Vượt " + vnd(-c.left) : "Còn dư " + vnd(c.left) + "." + (c.left < 1000000 ? " Chưa chừa chỗ đặt lại PCB." : "")}</small>
      </div>
    </section>
    <section class="bg-cols">
      <div class="card"><div class="card-h"><h2>Cơ cấu chi phí</h2><span class="bg-lab">VND</span></div>
        <ul class="bg-bars">${parts.map(([n, v]) => `<li><span class="bn">${esc(n)}</span><i class="bt"><u style="width:${(v / max * 100).toFixed(1)}%"></u></i><b>${nf.format(Math.round(v))}</b><em>${(v / c.total * 100).toFixed(1).replace(".", ",")}%</em></li>`).join("")}</ul>
      </div>
      <div class="card"><div class="card-h"><h2>Tham số</h2><span class="bg-lab">chỉnh để thử, không lưu</span></div>
        <div class="bg-params">
          <label>Tỷ giá VND/USD<input type="number" id="bgRate" min="20000" step="100" value="${P.rate}"></label>
          <label>Thuế NK + VAT (%)<input type="number" id="bgTax" min="0" max="50" step="1" value="${Math.round(P.tax * 100)}"></label>
          <label>Dự phòng (%)<input type="number" id="bgRes" min="0" max="50" step="1" value="${Math.round(P.reserve * 100)}"></label>
          <label>Ngân sách (VND)<input type="number" id="bgBud" min="0" step="500000" value="${P.budget}"></label>
        </div>
        <p class="bg-note">Thuế áp cho IC SP8T, vận chuyển đơn IC và hàng JLCPCB (giao kiểu rẻ nhất, trả thuế khi nhận hàng). Nếu chọn UPS DDP thì thuế đã nằm trong phí giao.</p>
      </div>
    </section>
    <section class="card bg-table"><div class="card-h"><h2>Chi tiết hạng mục</h2>
      <span class="bg-leg"><i class="ok">Báo giá thật / có nguồn</i><i class="est">Ước tính, cần báo giá</i></span></div>
      <div class="bg-scroll"><table><thead><tr><th>Hạng mục</th><th>Đơn giá</th><th class="n">SL</th><th class="n">Thành tiền (VND)</th><th>Độ tin cậy</th></tr></thead><tbody>
      ${c.groups.map((g) => `<tr class="grp"><td colspan="3">${esc(g.title)}</td><td class="n">${nf.format(Math.round(g.sum))}</td><td></td></tr>` +
        g.items.map((it) => `<tr><td><b>${esc(it.name)}</b>${it.spec ? `<small>${esc(it.spec)}</small>` : ""}${it.note ? `<small class="nt">${esc(it.note)}</small>` : ""}</td>
          <td class="u">${it.cur === "USD" ? "$" + String(it.price).replace(".", ",") + `<small>${nf.format(Math.round(it.unitVnd))} đ</small>` : nf.format(it.price) + " đ"}</td>
          <td class="n">${it.qty}</td><td class="n">${nf.format(Math.round(it.amt))}</td><td><span class="bg-pill ${confCls(it.conf)}">${esc(it.conf)}</span></td></tr>`).join("")).join("")}
      <tr class="sum"><td colspan="3">Thuế NK + VAT</td><td class="n">${nf.format(Math.round(c.tax))}</td><td></td></tr>
      <tr class="sum"><td colspan="3">Dự phòng</td><td class="n">${nf.format(Math.round(c.reserve))}</td><td></td></tr>
      <tr class="tot"><td colspan="3">Tổng dự toán</td><td class="n">${nf.format(Math.round(c.total))}</td><td></td></tr>
      </tbody></table></div>
    </section>
    <section class="bg-cols">
      <div class="card"><div class="card-h"><h2>Giả định</h2></div><ul class="bg-list">${D.assumptions.map((a) => `<li>${esc(a)}</li>`).join("")}</ul></div>
      <div class="card"><div class="card-h"><h2>Việc cần làm trước khi đặt</h2></div><ul class="bg-todo">${D.todo.map((t) => `<li><b>${esc(t.item)}</b><span>${esc(t.do)}</span><small>${esc(t.who)} · ${esc(t.impact)}</small></li>`).join("")}</ul></div>
    </section>`;
    const bind = (id, k, f = (v) => v) => { const el = $(id); if (el) el.addEventListener("change", () => { const v = parseFloat(el.value); if (Number.isFinite(v) && v >= 0) { P[k] = f(v); render(); const n = $(id); if (n) n.focus(); } }); };
    bind("#bgRate", "rate"); bind("#bgTax", "tax", (v) => v / 100); bind("#bgRes", "reserve", (v) => v / 100); bind("#bgBud", "budget");
  }

  fetch("data/budget/budget.json?v=" + VER).then((r) => (r.ok ? r.json() : null)).catch(() => null)
    .then((j) => { D = j; P = j ? { ...j.params } : null; render(); window.dispatchEvent(new Event("abbudget")); });
  // Tóm tắt một dòng cho Tổng quan (assets/app.js). Dùng tham số mặc định trong file, không dùng ô đã chỉnh thử.
  window.ABBudget = { summary() {
    if (!D) return null;
    const keep = P; P = { ...D.params }; const c = calc(), r = P.rate, b = P.budget; P = keep;
    return { total: vnd(c.total), usd: usd(c.total / r), pct: Math.round((c.total / b) * 100), budget: vnd(b), over: c.left < 0 };
  } };
})();
