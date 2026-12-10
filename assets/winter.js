/* Giao diện mùa đông (tùy chọn). Đặt <html data-theme="winter"> càng sớm càng tốt để không nháy màu,
   rồi vẽ tuyết rơi trên một canvas không bắt chuột. Màu lấy từ token --ab-winter-* (design/tokens.json).
   Mặc định bật từ tháng 12 tới hết tháng 2; nút bông tuyết trên thanh trên cùng bật/tắt và nhớ trong localStorage.
   Người dùng chọn "giảm chuyển động" trong hệ điều hành thì giữ trang trí tĩnh, không có tuyết rơi. */
(function () {
  const KEY = "ab-theme", root = document.documentElement;
  const month = new Date().getMonth();
  let saved = null;
  try { saved = localStorage.getItem(KEY); } catch (e) { /* chế độ riêng tư */ }
  const isOn = () => root.dataset.theme === "winter";
  if (saved ? saved === "winter" : month === 11 || month <= 1) root.dataset.theme = "winter";

  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  let cv = null, ctx = null, flakes = [], raf = 0, W = 0, H = 0, fill = "", halo = "", wind = 0, t0 = 0;

  const css = n => getComputedStyle(root).getPropertyValue(n).trim();
  const flake = top => {
    const r = 0.7 + Math.random() * 1.9;
    return { x: Math.random() * W, y: top ? -6 : Math.random() * H, r, vy: 0.25 + r * 0.28, ph: Math.random() * 6.28, sw: 0.2 + Math.random() * 0.5 };
  };
  function resize() {
    const dpr = Math.min(2, devicePixelRatio || 1);
    W = innerWidth; H = innerHeight;
    cv.width = W * dpr; cv.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const want = Math.round(Math.min(90, Math.max(24, W / 18)));
    while (flakes.length < want) flakes.push(flake(false));
    flakes.length = want;
  }
  function frame(t) {
    raf = requestAnimationFrame(frame);
    const dt = Math.min(3, (t - (t0 || t)) / 16.7); t0 = t;
    wind = Math.sin(t / 9000) * 0.35;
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
  function start() {
    if (cv || reduce.matches || !isOn() || !document.body) return;
    cv = document.createElement("canvas");
    cv.className = "snow"; cv.setAttribute("aria-hidden", "true");
    document.body.appendChild(cv);
    ctx = cv.getContext("2d");
    fill = css("--ab-winter-flake"); halo = css("--ab-winter-flake-halo");
    flakes = []; resize();
    addEventListener("resize", resize);
    t0 = 0; raf = requestAnimationFrame(frame);
  }
  function stop() {
    cancelAnimationFrame(raf); raf = 0;
    removeEventListener("resize", resize);
    if (cv) { cv.remove(); cv = null; }
  }
  function sync() {
    const b = document.getElementById("btnTheme");
    if (b) { b.setAttribute("aria-pressed", String(isOn())); b.title = isOn() ? "Tắt giao diện mùa đông" : "Bật giao diện mùa đông"; }
    isOn() ? start() : stop();
  }
  function toggle() {
    if (isOn()) delete root.dataset.theme; else root.dataset.theme = "winter";
    try { localStorage.setItem(KEY, isOn() ? "winter" : "default"); } catch (e) { /* bỏ qua */ }
    sync();
  }
  document.addEventListener("visibilitychange", () => (document.hidden ? stop() : sync()));
  reduce.addEventListener?.("change", sync);
  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("btnTheme")?.addEventListener("click", toggle);
    sync();
  });
  window.abWinter = { toggle, isOn };
})();
