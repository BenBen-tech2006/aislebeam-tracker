/* Sơ đồ khối hệ thống AisleBeam (tab Tổng quan): bấm một khối để xem nó làm gì và nối với khối nào.
   Không phụ thuộc dữ liệu ngoài; màu lấy từ token --ab-* qua assets/sysdiagram.css. */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";

  /* ---- các khối: toạ độ trong viewBox 960×516 ---- */
  const W = 136, H = 96;
  const B = {
    gnb:     { x: 30,  y: 270, name: "Cell 5G",      comp: "nhà mạng", have: true,
               does: "Phát sóng nền cho cả kho và cấp tín hiệu RF cho nút.", note: "Mạng nền: 3 cell trần omni." },
    sp8t:    { x: 222, y: 270, name: "SP8T",          comp: "EV1HMC321ALP4E",
               does: "Công tắc RF 8 cổng: đưa tín hiệu vào đúng cổng Butler.", note: "Nhận mã 3 bit từ MCU." },
    butler:  { x: 414, y: 270, name: "Butler 8×8",    comp: "FR4 · 7 beam",
               does: "Mỗi cổng vào cho một beam: 0°, ±15°, ±30°, ±49°.", note: "Cổng B7 nối tải 50 Ω. Bản chốt (vòng 8, mô phỏng, có SMA): suy hao 3,43 dB, lệch biên độ 0,93 dB, pha 5,6°." },
    array:   { x: 606, y: 270, name: "Mảng 2×8",      comp: "patch ±45° · FR4",
               does: "8 cột patch phát beam theo cổng Butler đã chọn.", note: "Hai phân cực: hai beam mỗi nút. Ghép Butler vòng 8 (mô phỏng): đỉnh búp 12,8–16,8 dBi trước và 9,6–13,6 sau suy hao Butler + SMA; thấp nhất ±40° là 11,8 trước, 8,4 sau." },
    robot:   { x: 798, y: 270, name: "Robot AGV",     comp: "anten omni · 5G", have: true,
               does: "Chạy bình thường. Không có beam thì rớt kết nối khi vào dải mất sóng.", note: "Beam bật trước thì vẫn đủ sóng." },
    tracker: { x: 798, y: 76,  h: 110, name: "Tracker", comp: "có sẵn của kho", have: true,
               does: "Biết vị trí robot, báo (x, y) liên tục cho MCU.", note: "Nhóm không làm. Tín hiệu là giả định." },
    mcu:     { x: 222, y: 76,  w: 328, h: 110, name: "MCU", comp: "ESP có sẵn",
               does: "Đoán robot sắp vào vùng mất sóng (~4 s), chỉ bật khi có lợi ròng: tra bảng (x, y) → nút + beam, đổi SP8T. Nhả beam khi robot ra khỏi vùng.", note: "Bảng tra sinh từ mô phỏng. Cần vị trí liên tục từ tracker." },
    load:    { x: 414, y: 396, h: 44, name: "Tải 50 Ω", comp: "cổng B7", mini: true,
               does: "Hấp thụ cổng Butler không dùng.", note: "Tránh phản xạ về mạch." },
  };
  Object.keys(B).forEach((k) => { const b = B[k]; b.id = k; b.w = b.w || W; b.h = b.h || H; b.cx = b.x + b.w / 2; b.cy = b.y + b.h / 2; });

  /* ---- các đường nối ---- */
  const E = [
    { id: "gnb-sp8t",     from: "gnb",     to: "sp8t",    k: "rf",   d: "M166,318 H222",         lab: "RF",          lx: 194, ly: 306 },
    { id: "sp8t-butler",  from: "sp8t",    to: "butler",  k: "rf",   d: "M358,318 H414",         lab: "RF",          lx: 386, ly: 306 },
    { id: "butler-array", from: "butler",  to: "array",   k: "rf",   d: "M550,318 H606",         lab: "8 cột",       lx: 578, ly: 306 },
    { id: "array-robot",  from: "array",   to: "robot",   k: "rf",   d: "M742,318 H798",         lab: "beam",        lx: 770, ly: 306, beam: true },
    { id: "butler-load",  from: "butler",  to: "load",    k: "rf",   d: "M482,366 V396",         lab: "B7",          lx: 494, ly: 386, quiet: true },
    { id: "mcu-sp8t",     from: "mcu",     to: "sp8t",    k: "ctl",  d: "M290,186 V270",         lab: "3 bit",       lx: 302, ly: 232, anchor: "start" },
    { id: "tracker-mcu",  from: "tracker", to: "mcu",     k: "ctl",  d: "M798,131 H550",         lab: "(x, y)",      lx: 674, ly: 119 },
    { id: "robot-tracker", from: "robot",  to: "tracker", k: "ctl",  d: "M866,270 V186",         lab: "vị trí cuối", lx: 878, ly: 232, anchor: "start" },
    { id: "base",         from: "gnb",     to: "robot",   k: "base", d: "M98,366 V484 H866 V366", lab: "sóng nền", lx: 482, ly: 476 },
  ];

  /* ---- kịch bản tự chạy ---- */
  const PHASES = [
    { cap: "Robot chạy, sắp vào dải mất sóng", blocks: ["robot"], edges: [], robot: "ok" },
    { cap: "Tracker báo vị trí robot liên tục", blocks: ["robot", "tracker"], edges: ["robot-tracker"], robot: "ok" },
    { cap: "Tracker gửi (x, y) cho MCU", blocks: ["tracker", "mcu"], edges: ["tracker-mcu"], robot: "ok" },
    { cap: "MCU đoán trước ~4 s, tính lợi ròng, tra bảng", blocks: ["mcu"], edges: [], robot: "ok" },
    { cap: "MCU đổi SP8T sang cổng beam", blocks: ["mcu", "sp8t"], edges: ["mcu-sp8t"], robot: "ok" },
    { cap: "Tín hiệu đi qua SP8T, Butler, mảng", blocks: ["gnb", "sp8t", "butler", "array"], edges: ["gnb-sp8t", "sp8t-butler", "butler-array"], robot: "ok" },
    { cap: "Beam chiếu vào vùng, robot đi qua vẫn đủ sóng", blocks: ["array", "robot"], edges: ["array-robot"], robot: "ok", beam: true },
    { cap: "Robot ra khỏi vùng, MCU nhả beam", blocks: ["robot", "mcu"], edges: [], robot: "ok" },
  ];
  const STEP_MS = 2000, PAUSE_MS = 1400;

  /* ---- biểu tượng nhỏ trong mỗi khối (toạ độ quanh tâm biểu tượng) ---- */
  const ICON = {
    robot: '<rect x="-16" y="-4" width="32" height="14" rx="3" class="ic-fill"/><circle cx="-9" cy="12" r="3.2" class="ic-dot"/><circle cx="9" cy="12" r="3.2" class="ic-dot"/>' +
           '<path d="M0,-4 V-12" class="ic-line"/><circle cx="0" cy="-14" r="2" class="ic-dot"/>' +
           '<path class="arc a1" d="M-7,-21 Q0,-27 7,-21"/><path class="arc a2" d="M-12,-26 Q0,-35 12,-26"/><path class="xmark" d="M-8,-30 L8,-18 M8,-30 L-8,-18"/>',
    gnb: '<path d="M0,-14 L-8,14 M0,-14 L8,14 M-5,4 H5" class="ic-line"/><circle cx="0" cy="-15" r="2.2" class="ic-dot"/>' +
         '<path class="arc a1" d="M-8,-20 Q-13,-15 -8,-10"/><path class="arc a1" d="M8,-20 Q13,-15 8,-10"/><path class="arc a2" d="M-13,-24 Q-21,-15 -13,-6"/><path class="arc a2" d="M13,-24 Q21,-15 13,-6"/>',
    tracker: '<circle class="ping" cx="0" cy="-2" r="6"/><circle class="ping p2" cx="0" cy="-2" r="6"/><path d="M0,15 C-11,2 -11,-13 0,-13 C11,-13 11,2 0,15Z" class="ic-fill"/><circle cx="0" cy="-4" r="3.6" class="ic-hole"/>',
    mcu: '<rect x="-14" y="-12" width="28" height="24" rx="3" class="ic-fill"/>' +
         '<path d="M-14,-6 H-19 M-14,0 H-19 M-14,6 H-19 M14,-6 H19 M14,0 H19 M14,6 H19" class="ic-line"/>' +
         '<path d="M-8,-5 H8 M-8,0 H8 M-8,5 H8" class="ic-hole-line"/><rect class="scan" x="-9" y="-7.5" width="18" height="5" rx="1.5"/>',
    sp8t: '<circle cx="-18" cy="0" r="2.6" class="ic-dot"/>' + [0, 1, 2, 3, 4, 5, 6, 7].map((i) => `<circle cx="18" cy="${-14 + i * 4}" r="1.7" class="ic-dot"/>`).join("") +
          '<g transform="translate(-18,0)"><line class="lever" x1="0" y1="0" x2="36" y2="0"/></g>',
    butler: '<path d="M-15,-9 H-9 L9,9 H15 M-15,9 H-9 L9,-9 H15 M-15,-3 H-9 L9,3 H15 M-15,3 H-9 L9,-3 H15" class="ic-line weave"/>',
    array: [0, 1, 2, 3, 4, 5, 6, 7].map((i) => `<rect class="col" style="--i:${i}" x="${-17 + i * 4.6}" y="-8" width="3.4" height="16" rx="1"/>`).join("") + '<path d="M-18,12 H18" class="ic-line"/>',
    load: '<path d="M-16,0 H-9 L-7,-5 L-3,5 L1,-5 L5,5 L7,0 H12 M12,0 V8 M7,8 H17 M9,11.5 H15" class="ic-line"/>',
  };

  const KIND = { rf: "tín hiệu RF", ctl: "điều khiển", base: "sóng nền" };

  function el(name, attrs, html) {
    const n = document.createElementNS(NS, name);
    for (const k in attrs || {}) n.setAttribute(k, attrs[k]);
    if (html != null) n.innerHTML = html;
    return n;
  }

  function mount(host) {
    if (!host) return;
    const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    host.innerHTML = `
      <div class="sd">
        <div class="sd-top">
          <h3>Hệ thống gồm những gì</h3>
          <div class="sd-legend"><span><i class="lg-team"></i>Nhóm làm</span><span><i class="lg-have"></i>Có sẵn</span><span><i class="lg-rf"></i>RF</span><span><i class="lg-ctl"></i>Điều khiển</span></div>
          <button type="button" class="seg-btn" id="sdPlay"></button>
        </div>
        <div class="sd-wrap"><svg class="sd-svg" viewBox="0 0 960 516" role="group" aria-label="Sơ đồ khối hệ thống AisleBeam"></svg></div>
        <div class="sd-card" id="sdCard" aria-live="polite"></div>
      </div>`;
    const svg = host.querySelector(".sd-svg"), card = host.querySelector("#sdCard"), btn = host.querySelector("#sdPlay");

    /* nền, nhóm, mũi tên */
    svg.appendChild(el("defs", {}, ["rf", "ctl", "base"].map((k) => `<marker id="sd-mk-${k}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M1,1 L9,5 L1,9Z" class="mk mk-${k}"/></marker>`).join("")));
    const grp = el("g", { class: "node-group" });
    grp.appendChild(el("rect", { x: 204, y: 44, width: 560, height: 414, rx: 22 }));
    grp.appendChild(el("text", { x: 222, y: 64 }, "Nút AisleBeam · 3 nút trên tường kho"));
    svg.appendChild(grp);

    /* đường nối */
    const edgeEl = {};
    E.forEach((e) => {
      const g = el("g", { class: `edge ${e.k}${e.quiet ? " quiet" : ""}`, "data-id": e.id });
      if (e.beam) {
        g.appendChild(el("path", { class: "wedge", d: "M742,318 L798,284 V352 Z" }));
        g.appendChild(el("path", { class: "ring r1", d: "M756,300 Q764,318 756,336" }));
        g.appendChild(el("path", { class: "ring r2", d: "M768,294 Q778,318 768,342" }));
        g.appendChild(el("path", { class: "ring r3", d: "M780,288 Q792,318 780,348" }));
      }
      g.appendChild(el("path", { class: "line", d: e.d, "marker-end": `url(#sd-mk-${e.k})` }));
      g.appendChild(el("text", { class: "lab", x: e.lx, y: e.ly, "text-anchor": e.anchor || "middle" }, e.lab));
      svg.appendChild(g); edgeEl[e.id] = g;
    });

    /* khối */
    const blkEl = {};
    Object.keys(B).forEach((id) => {
      const b = B[id];
      const g = el("g", { class: `blk ${b.have ? "have" : "team"}${b.mini ? " mini" : ""}`, "data-id": id, tabindex: "0", role: "button", "aria-label": `${b.name}: ${b.does}` });
      g.appendChild(el("rect", { class: "box", x: b.x, y: b.y, width: b.w, height: b.h, rx: 14 }));
      const wide = b.w > W;
      const icx = b.mini ? b.x + 30 : wide ? b.x + 52 : b.cx, icy = b.mini ? b.cy : wide ? b.cy - 2 : b.y + (id === "robot" ? 42 : 32);
      g.appendChild(el("g", { class: `ic ic-${id}`, transform: `translate(${icx},${icy})` }, ICON[id]));
      if (b.mini) {
        g.appendChild(el("text", { class: "nm", x: b.x + 62, y: b.cy - 2 }, b.name));
        g.appendChild(el("text", { class: "cp", x: b.x + 62, y: b.cy + 14 }, b.comp));
      } else if (wide) {
        g.appendChild(el("text", { class: "nm", x: b.x + 100, y: b.cy - 8 }, b.name));
        g.appendChild(el("text", { class: "cp", x: b.x + 100, y: b.cy + 12 }, b.comp));
        const tb = el("g", { class: "tbl", transform: `translate(${b.x + 214},${b.y + 22})` });
        tb.appendChild(el("rect", { class: "tbl-bg", x: 0, y: 0, width: 98, height: 66, rx: 8 }));
        tb.appendChild(el("text", { class: "cp", x: 49, y: 17, "text-anchor": "middle" }, "bảng tra"));
        [0, 1, 2].forEach((i) => tb.appendChild(el("rect", { class: "tbl-row", x: 8, y: 26 + i * 12, width: 82, height: 8, rx: 3, style: `--i:${i}` })));
        g.appendChild(tb);
      } else {
        g.appendChild(el("text", { class: "nm", x: b.cx, y: b.y + 68, "text-anchor": "middle" }, b.name));
        g.appendChild(el("text", { class: "cp", x: b.cx, y: b.y + 85, "text-anchor": "middle" }, b.comp));
      }
      svg.appendChild(g); blkEl[id] = g;
    });

    /* ---- trạng thái hiển thị ---- */
    const st = { sel: null, phase: -1, play: !reduce, timer: null, seen: false };

    const nm = (id) => B[id].name;
    function related(id) {
      const eds = E.filter((e) => e.from === id || e.to === id);
      return { eds, blocks: new Set(eds.flatMap((e) => [e.from, e.to])) };
    }
    function chips(list) {
      return list.map((x) => `<button type="button" class="sd-chip" data-go="${x.id}">${nm(x.id)}${x.lab ? `<span>${x.lab}</span>` : ""}</button>`).join("");
    }
    function cardFor(id) {
      const b = B[id];
      const ins = E.filter((e) => e.to === id).map((e) => ({ id: e.from, lab: e.lab }));
      const outs = E.filter((e) => e.from === id).map((e) => ({ id: e.to, lab: e.lab }));
      card.innerHTML = `<div class="sd-c-h"><b>${b.name}</b><span class="sd-tag ${b.have ? "have" : "team"}">${b.comp}</span><button type="button" class="sd-x" data-clear aria-label="Bỏ chọn">×</button></div>
        <p>${b.does}</p>${b.note ? `<small>${b.note}</small>` : ""}
        <div class="sd-io">${ins.length ? `<div><em>Nhận từ</em>${chips(ins)}</div>` : ""}${outs.length ? `<div><em>Gửi tới</em>${chips(outs)}</div>` : ""}</div>`;
    }
    function cardPlay(i) {
      card.innerHTML = `<div class="sd-c-h play"><i>${i + 1}</i><b>${PHASES[i].cap}</b><span class="sd-dots">${PHASES.map((_, j) => `<u class="${j === i ? "on" : j < i ? "past" : ""}"></u>`).join("")}</span></div>
        <small>Bấm một khối để xem nó làm gì.</small>`;
    }
    function cardIdle() {
      card.innerHTML = `<div class="sd-c-h"><b>Bấm một khối để xem nó làm gì</b></div><small>Các khối nối với nó sẽ sáng lên.</small>`;
    }

    function paint() {
      const ph = st.sel ? null : PHASES[st.phase];
      const rel = st.sel ? related(st.sel) : null;
      svg.classList.toggle("has-sel", !!st.sel);
      svg.classList.toggle("playing", !!ph);
      Object.keys(blkEl).forEach((id) => {
        const g = blkEl[id];
        const active = ph ? ph.blocks.includes(id) : false;
        g.classList.toggle("sel", st.sel === id);
        g.classList.toggle("nb", !!rel && st.sel !== id && rel.blocks.has(id));
        g.classList.toggle("act", active || st.sel === id);
        g.classList.toggle("dim", st.sel ? !(st.sel === id || rel.blocks.has(id)) : false);
        if (id === "robot") {
          const lost = ph && ph.robot === "lost", ok = ph && ph.robot === "ok";
          g.classList.toggle("lost", !!lost); g.classList.toggle("ok", !!ok);
        }
      });
      E.forEach((e) => {
        const g = edgeEl[e.id];
        const on = ph ? ph.edges.includes(e.id) : rel ? rel.eds.includes(e) : false;
        g.classList.toggle("on", !!on);
        g.classList.toggle("dim", st.sel ? !rel.eds.includes(e) : false);
        g.classList.toggle("beaming", !!(ph && ph.beam && e.beam) || (!!st.sel && e.beam && rel.eds.includes(e)));
        if (e.id === "base") {
          const lost = ph && ph.robot === "lost";
          g.classList.toggle("bad", !!lost);
          g.querySelector(".lab").textContent = lost ? "sóng nền ✗ yếu" : "sóng nền";
        }
      });
      if (st.sel) cardFor(st.sel); else if (ph) cardPlay(st.phase); else cardIdle();
      btn.textContent = st.play && !st.sel ? "❚❚ Tạm dừng" : "▶ Xem lại kịch bản";
    }

    function tick() {
      clearTimeout(st.timer);
      if (!st.play || st.sel) return;
      st.phase = (st.phase + 1) % PHASES.length;
      paint();
      st.timer = setTimeout(tick, st.phase === PHASES.length - 1 ? STEP_MS + PAUSE_MS : STEP_MS);
    }
    function select(id) {
      clearTimeout(st.timer);
      st.sel = id; paint();
    }
    function clear() { st.sel = null; if (st.phase < 0) st.phase = 0; paint(); if (st.play) st.timer = setTimeout(tick, STEP_MS); }

    svg.addEventListener("click", (ev) => {
      const g = ev.target.closest(".blk");
      if (g) { const id = g.getAttribute("data-id"); st.sel === id ? clear() : select(id); } else if (st.sel) clear();
    });
    svg.addEventListener("keydown", (ev) => {
      const g = ev.target.closest && ev.target.closest(".blk");
      if (g && (ev.key === "Enter" || ev.key === " ")) { ev.preventDefault(); const id = g.getAttribute("data-id"); st.sel === id ? clear() : select(id); }
    });
    card.addEventListener("click", (ev) => {
      const c = ev.target.closest("[data-go]");
      if (c) { select(c.getAttribute("data-go")); return; }
      if (ev.target.closest("[data-clear]")) clear();
    });
    btn.addEventListener("click", () => {
      if (st.sel) { st.play = true; st.sel = null; st.phase = -1; tick(); return; }
      st.play = !st.play;
      if (st.play) tick(); else { clearTimeout(st.timer); paint(); }
    });

    /* chỉ tự chạy khi sơ đồ vào khung nhìn */
    st.phase = reduce ? 6 : -1;
    paint();
    if (!reduce && "IntersectionObserver" in window) {
      const io = new IntersectionObserver((en) => {
        en.forEach((x) => {
          if (x.isIntersecting && !st.sel && st.play && !st.timer) tick();
          if (!x.isIntersecting) { clearTimeout(st.timer); st.timer = null; }
          else if (x.isIntersecting && st.play && !st.sel && st.timer === null) tick();
        });
      }, { threshold: 0.35 });
      io.observe(svg);
    } else if (!reduce) tick();
  }

  window.ABDiagram = { mount };
})();
