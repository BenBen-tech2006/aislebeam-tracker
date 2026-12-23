/* Tùy chỉnh giao diện (ô "Giao diện" góc dưới bên trái): chủ đề Mặc định / Mùa đông, bật/tắt tuyết rơi, lượng tuyết.
   File này nạp đồng bộ trong <head> để đặt <html data-theme> trước khi vẽ, tránh nháy màu.
   Màu lấy từ token --ab-* (design/tokens.json, phần themes.winter + color.winter). Lựa chọn nhớ trong localStorage.
   Chưa chọn gì thì Mùa đông tự bật từ tháng 12 tới hết tháng 2.
   Hệ điều hành chọn "giảm chuyển động" thì không có tuyết rơi, chỉ còn trang trí tĩnh. */
(function () {
  const root = document.documentElement;
  const K = { theme: "ab-theme", snow: "ab-snow", amt: "ab-snow-amt" };
  const AMT = { it: 30, vua: 18, nhieu: 10 };          // số px chiều ngang cho mỗi bông tuyết
  const get = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const set = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* chế độ riêng tư */ } };

  const month = new Date().getMonth();
  const seasonal = month === 11 || month <= 1;
  const pref = {
    theme: get(K.theme) || (seasonal ? "winter" : "default"),
    snow: get(K.snow) === "on",   // mặc định TẮT: tuyết và hình rừng thông làm khó đọc bảng
    amt: AMT[get(K.amt)] ? get(K.amt) : "vua",
  };
  const applyTheme = () => {
    if (pref.theme === "default") delete root.dataset.theme; else root.dataset.theme = pref.theme;
    if (pref.theme === "winter" && pref.snow) root.dataset.snow = ""; else delete root.dataset.snow; // trang trí tuyết/thông chỉ khi bật tuyết
  };
  applyTheme();

  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const wantSnow = () => pref.theme === "winter" && pref.snow && !reduce.matches && !document.hidden;

  /* ---------- tuyết rơi ---------- */
  let cv = null, ctx = null, flakes = [], raf = 0, W = 0, H = 0, fill = "", halo = "", t0 = 0;
  const css = n => getComputedStyle(root).getPropertyValue(n).trim();
  const flake = top => {
    const r = 0.7 + Math.random() * 1.9;
    return { x: Math.random() * W, y: top ? -6 : Math.random() * H, r, vy: 0.25 + r * 0.28, ph: Math.random() * 6.28, sw: 0.2 + Math.random() * 0.5 };
  };
  function resize() {
    if (!cv) return;
    const dpr = Math.min(2, devicePixelRatio || 1);
    W = innerWidth; H = innerHeight;
    cv.width = W * dpr; cv.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const n = Math.round(Math.min(160, Math.max(16, W / AMT[pref.amt])));
    while (flakes.length < n) flakes.push(flake(false));
    flakes.length = n;
  }
  function frame(t) {
    raf = requestAnimationFrame(frame);
    const dt = Math.min(3, (t - (t0 || t)) / 16.7); t0 = t;
    const wind = Math.sin(t / 9000) * 0.35;
    ctx.clearRect(0, 0, W, H);
    for (const f of flakes) {
      f.ph += 0.012 * dt;
      f.y += f.vy * dt;
      f.x += (Math.sin(f.ph) * f.sw + wind) * dt;
      if (f.y > H + 6) Object.assign(f, flake(true));
      if (f.x < -6) f.x = W + 5; else if (f.x > W + 6) f.x = -5;
      ctx.beginPath(); ctx.fillStyle = halo; ctx.arc(f.x, f.y, f.r + 0.9, 0, 6.283); ctx.fill();
      ctx.beginPath(); ctx.fillStyle = fill; ctx.arc(f.x, f.y, f.r, 0, 6.283); ctx.fill();
    }
  }
  function startSnow() {
    if (cv || !document.body) return;
    cv = document.createElement("canvas");
    cv.className = "snow"; cv.setAttribute("aria-hidden", "true");
    document.body.appendChild(cv);
    ctx = cv.getContext("2d");
    fill = css("--ab-winter-flake"); halo = css("--ab-winter-flake-halo");
    flakes = []; resize();
    addEventListener("resize", resize);
    t0 = 0; raf = requestAnimationFrame(frame);
  }
  function stopSnow() {
    cancelAnimationFrame(raf); raf = 0;
    removeEventListener("resize", resize);
    if (cv) { cv.remove(); cv = null; }
  }

  /* ---------- ô tùy chỉnh ---------- */
  const $ = q => document.querySelector(q);
  function render() {
    applyTheme();
    wantSnow() ? (startSnow(), resize()) : stopSnow();
    const p = $("#lookPanel");
    if (!p) return;
    p.querySelectorAll("[data-theme-opt]").forEach(b => b.setAttribute("aria-checked", String(b.dataset.themeOpt === pref.theme)));
    p.querySelectorAll("[data-amt]").forEach(b => { b.setAttribute("aria-checked", String(b.dataset.amt === pref.amt)); b.disabled = !snowable(); });
    const sw = $("#lpSnow");
    sw.checked = pref.snow && snowable(); sw.disabled = !snowable();
    $("#lpNote").textContent = pref.theme !== "winter" ? "Tuyết chỉ có ở chủ đề Mùa đông."
      : reduce.matches ? "Máy đang bật giảm chuyển động nên tuyết đứng yên."
      : "Lựa chọn được nhớ trên trình duyệt này.";
    $("#btnLook")?.classList.toggle("on", pref.theme !== "default");
  }
  const snowable = () => pref.theme === "winter" && !reduce.matches;
  function open(v) {
    const p = $("#lookPanel"), b = $("#btnLook");
    p.hidden = !v; b.setAttribute("aria-expanded", String(v));
    if (v) p.querySelector('[aria-checked="true"]')?.focus();
  }

  document.addEventListener("DOMContentLoaded", () => {
    const p = $("#lookPanel"), b = $("#btnLook");
    if (p && b) {
      b.addEventListener("click", e => { e.stopPropagation(); open(p.hidden); });
      p.querySelector(".lp-x").addEventListener("click", () => { open(false); b.focus(); });
      p.addEventListener("click", e => {
        e.stopPropagation();
        const th = e.target.closest("[data-theme-opt]"), am = e.target.closest("[data-amt]");
        if (th) { pref.theme = th.dataset.themeOpt; set(K.theme, pref.theme); render(); }
        if (am) { pref.amt = am.dataset.amt; set(K.amt, pref.amt); render(); }
      });
      $("#lpSnow").addEventListener("change", e => { pref.snow = e.target.checked; set(K.snow, pref.snow ? "on" : "off"); render(); });
      document.addEventListener("click", () => !p.hidden && open(false));
      document.addEventListener("keydown", e => { if (e.key === "Escape" && !p.hidden) { open(false); b.focus(); } });
    }
    render();
  });
  document.addEventListener("visibilitychange", render);
  reduce.addEventListener?.("change", render);
  window.abTheme = { pref, render };
})();
