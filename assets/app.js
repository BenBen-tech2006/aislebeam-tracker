/* AisleBeam5G tracker – static site, data in data/*.json, edits commit via GitHub API. */
(() => {
  "use strict";

  const STATUSES = [
    ["todo", "Cần làm"],
    ["doing", "Đang làm"],
    ["review", "Chờ duyệt"],
    ["blocked", "Bị chặn"],
    ["done", "Xong"],
  ];
  const STATUS_LABEL = Object.fromEntries(STATUSES);
  const PRIO_LABEL = { high: "Cao", medium: "Vừa", low: "Thấp" };
  const FILES = { team: "data/team.json", tasks: "data/tasks.json", log: "data/log.json" };
  const LS_TOKEN = "abt_token", LS_ME = "abt_me";

  const S = { team: null, tasks: [], log: [], commits: [], filter: "", view: "overview" };
  const $ = (q, el = document) => el.querySelector(q);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  const linkify = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/https?:\/\/[^\s<>"`]+[^\s<>"`.,;:)]/g, (u) => `<a href="${u}" target="_blank" rel="noopener">${u}</a>`);

  // ---------- dates ----------
  const todayStr = () => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  };
  const dayDiff = (a, b) => Math.round((new Date(a + "T00:00:00") - new Date(b + "T00:00:00")) / 86400000);
  const fmt = (d) => (d ? d.split("-").reverse().slice(0, 2).join("/") : "");
  const fmtFull = (d) => (d ? d.split("-").reverse().join("/") : "");
  function dueBadge(t) {
    if (!t.due || t.status === "done") return t.due ? `<span class="pill">${fmt(t.due)}</span>` : "";
    const n = dayDiff(t.due, todayStr());
    if (n < 0) return `<span class="pill overdue">Trễ ${-n} ngày</span>`;
    if (n <= 2) return `<span class="pill soon">${n === 0 ? "Hôm nay" : "Còn " + n + " ngày"}</span>`;
    return `<span class="pill">${fmt(t.due)}</span>`;
  }

  // ---------- repo / GitHub ----------
  function repo() {
    if (S.team && S.team.repo) return S.team.repo;
    const h = location.hostname.match(/^([^.]+)\.github\.io$/);
    const p = location.pathname.split("/").filter(Boolean)[0];
    return h && p ? `${h[1]}/${p}` : "";
  }
  const token = () => localStorage.getItem(LS_TOKEN) || "";
  const me = () => localStorage.getItem(LS_ME) || "";

  const b64enc = (str) => btoa(String.fromCharCode(...new TextEncoder().encode(str)));
  const b64dec = (b64) => new TextDecoder().decode(Uint8Array.from(atob(b64.replace(/\n/g, "")), (c) => c.charCodeAt(0)));

  async function gh(path, opts = {}) {
    const headers = { Accept: "application/vnd.github+json" };
    if (token()) headers.Authorization = `Bearer ${token()}`;
    if (opts.body) headers["Content-Type"] = "application/json";
    const r = await fetch(`https://api.github.com/repos/${repo()}${path}`, { ...opts, headers });
    if (!r.ok) {
      const msg = await r.text().catch(() => "");
      const e = new Error(`GitHub ${r.status}: ${msg.slice(0, 200)}`);
      e.status = r.status;
      throw e;
    }
    return r.json();
  }

  // Read-modify-write a JSON file on GitHub. mutate(data) returns new data. Retries on SHA conflict.
  let queue = Promise.resolve();
  function commitJson(file, mutate, message) {
    const run = queue.then(() => commitJsonNow(file, mutate, message));
    queue = run.catch(() => {});
    return run;
  }
  async function commitJsonNow(file, mutate, message) {
    if (!token()) throw new Error("Chưa kết nối GitHub (bấm ⚙︎).");
    for (let attempt = 0; attempt < 3; attempt++) {
      const cur = await gh(`/contents/${file}?ref=main&t=${Date.now()}`);
      const data = mutate(JSON.parse(b64dec(cur.content)));
      try {
        await gh(`/contents/${file}`, {
          method: "PUT",
          body: JSON.stringify({ message, content: b64enc(JSON.stringify(data, null, 2) + "\n"), sha: cur.sha, branch: "main" }),
        });
        return data;
      } catch (e) {
        if (e.status !== 409 && e.status !== 422) throw e;
      }
    }
    throw new Error("Xung đột khi lưu, thử lại sau vài giây.");
  }

  // ---------- load ----------
  async function loadJson(file) {
    // Prefer the live file from the GitHub API (fresher than Pages cache); fall back to the static copy.
    if (repo()) {
      try {
        const cur = await gh(`/contents/${file}?ref=main&t=${Date.now()}`);
        return JSON.parse(b64dec(cur.content));
      } catch (_) { /* rate limit / offline → static */ }
    }
    const r = await fetch(`${file}?t=${Date.now()}`);
    return r.json();
  }

  async function load() {
    S.team = await (await fetch(`${FILES.team}?t=${Date.now()}`)).json();
    [S.team, S.tasks, S.log] = await Promise.all([loadJson(FILES.team), loadJson(FILES.tasks), loadJson(FILES.log)]);
    try { S.commits = repo() ? await gh(`/commits?per_page=15`) : []; } catch (_) { S.commits = []; }
    renderAll();
    window.ABT_LOADED = true; window.dispatchEvent(new Event("abt:loaded"));
  }

  // ---------- helpers ----------
  const member = (id) => (S.team.members.find((m) => m.id === id) || { id, name: id || "Chưa giao", color: "#94a3b8" });
  const avatar = (id) => { const m = member(id); return `<span class="avatar" style="--c:${esc(m.color)}" title="${esc(m.name)}">${esc((m.name || "?").trim().charAt(0).toUpperCase())}</span>`; };
  const visibleTasks = () => S.tasks.filter((t) => !S.filter || t.owner === S.filter);
  const sortTasks = (a, b) => (a.due || "9999").localeCompare(b.due || "9999") || a.id.localeCompare(b.id);
  const nextId = () => "T-" + String(Math.max(0, ...S.tasks.map((t) => parseInt(t.id.slice(2)) || 0)) + 1).padStart(3, "0");

  function taskCard(t, opts = {}) {
    const m = member(t.owner);
    return `<div class="task" style="--c:${esc(m.color)}" data-task="${esc(t.id)}" ${opts.drag ? 'draggable="true"' : ""}>
      <div class="meta"><span class="id">${esc(t.id)}</span><span class="pill ${esc(t.priority)}">${PRIO_LABEL[t.priority] || ""}</span>${dueBadge(t)}</div>
      <div class="t">${esc(t.title)}</div>
      <div class="meta">${avatar(t.owner)} ${esc(m.name)}${t.progress ? ` · ${t.progress}%` : ""}${t.checklist && t.checklist.length ? ` · ☑ ${t.checklist.filter((c) => c.done).length}/${t.checklist.length}` : ""}</div>
      ${t.progress ? `<div class="bar" style="margin-top:6px"><i style="width:${+t.progress}%"></i></div>` : ""}
    </div>`;
  }

  // ---------- views ----------
  function renderOverview() {
    const ts = visibleTasks(), today = todayStr();
    const cnt = (s) => ts.filter((t) => t.status === s).length;
    const overdue = ts.filter((t) => t.status !== "done" && t.due && t.due < today);
    const pct = ts.length ? Math.round(ts.reduce((a, t) => a + (t.status === "done" ? 100 : +t.progress || 0), 0) / ts.length) : 0;
    const ms = S.team.milestones.map((m) => {
      const n = dayDiff(m.date, today);
      return `<div class="mile ${n < 0 ? "past" : ""}"><span>${esc(m.title)}</span><span class="d">${fmtFull(m.date)} · ${n < 0 ? "đã qua" : n === 0 ? "HÔM NAY" : "còn " + n + " ngày"}</span></div>`;
    }).join("");
    const week = ts.filter((t) => t.status !== "done" && t.due && dayDiff(t.due, today) <= 7).sort(sortTasks);
    $("#view-overview").innerHTML = `
      <div class="grid g4">
        <div class="card stat"><div class="n">${pct}%</div><div class="l">Tiến độ chung</div><div class="bar" style="margin-top:8px"><i style="width:${pct}%"></i></div></div>
        <div class="card stat"><div class="n">${cnt("doing")}</div><div class="l">Đang làm</div></div>
        <div class="card stat"><div class="n">${cnt("blocked") + cnt("review")}</div><div class="l">Bị chặn / chờ duyệt</div></div>
        <div class="card stat"><div class="n" style="color:${overdue.length ? "var(--red)" : "inherit"}">${overdue.length}</div><div class="l">Trễ hạn</div></div>
      </div>
      <div class="grid g2" style="margin-top:14px">
        <div class="card"><h2>Mốc cuộc thi</h2>${ms}</div>
        <div class="card"><h2>Hạn trong 7 ngày tới</h2>${week.map((t) => taskCard(t)).join("") || '<div class="empty">Không có task nào sắp đến hạn.</div>'}</div>
      </div>
      <div class="grid g2" style="margin-top:14px">
        <div class="card"><h2>Ai đang làm gì</h2>${peopleSummary()}</div>
        <div class="card feed"><h2>Hoạt động gần đây</h2>${feedHtml(8)}</div>
      </div>`;
  }

  function peopleSummary() {
    return S.team.members.filter((m) => !S.filter || m.id === S.filter).map((m) => {
      const doing = S.tasks.filter((t) => t.owner === m.id && (t.status === "doing" || t.status === "blocked"));
      const last = S.log.filter((l) => l.member === m.id).sort((a, b) => b.date.localeCompare(a.date))[0];
      return `<div class="feed"><div class="item">${avatar(m.id)}<div style="flex:1">
        <b>${esc(m.name)}</b> <span class="when">${last ? "· cập nhật " + fmtFull(last.date) : "· chưa có cập nhật"}</span>
        ${doing.map((t) => `<div class="mini" data-task="${esc(t.id)}"><span class="id">${esc(t.id)}</span> ${esc(t.title)} <span class="status st-${t.status}">${STATUS_LABEL[t.status]}</span></div>`).join("") || '<div class="empty">Không có task đang làm.</div>'}
      </div></div></div>`;
    }).join("");
  }

  function renderBoard() {
    const ts = visibleTasks().sort(sortTasks);
    $("#view-board").innerHTML = `<div class="board">${STATUSES.map(([s, label]) => {
      const list = ts.filter((t) => t.status === s);
      return `<div class="col" data-status="${s}"><h3><span class="status st-${s}">${label}</span><span>${list.length}</span></h3>${list.map((t) => taskCard(t, { drag: true })).join("")}</div>`;
    }).join("")}</div>
    <p class="hint">Kéo thả thẻ giữa các cột để đổi trạng thái (cần kết nối GitHub ở ⚙︎).</p>`;
    // drag & drop
    $("#view-board").querySelectorAll(".task").forEach((el) => el.addEventListener("dragstart", (e) => e.dataTransfer.setData("text/plain", el.dataset.task)));
    $("#view-board").querySelectorAll(".col").forEach((col) => {
      col.addEventListener("dragover", (e) => { e.preventDefault(); col.classList.add("drop"); });
      col.addEventListener("dragleave", () => col.classList.remove("drop"));
      col.addEventListener("drop", (e) => {
        e.preventDefault(); col.classList.remove("drop");
        const id = e.dataTransfer.getData("text/plain"), st = col.dataset.status;
        const t = S.tasks.find((x) => x.id === id);
        if (t && t.status !== st) saveTask({ ...t, status: st, progress: st === "done" ? 100 : t.progress }, `${id}: ${STATUS_LABEL[t.status]} → ${STATUS_LABEL[st]}`);
      });
    });
  }

  function renderPeople() {
    $("#view-people").innerHTML = `<div class="grid g3">${S.team.members.filter((m) => !S.filter || m.id === S.filter).map((m) => {
      const mine = S.tasks.filter((t) => t.owner === m.id).sort(sortTasks);
      const open = mine.filter((t) => t.status !== "done");
      const logs = S.log.filter((l) => l.member === m.id).sort((a, b) => b.date.localeCompare(a.date)).slice(0, 3);
      const done = mine.length - open.length;
      return `<div class="card person"><h3>${avatar(m.id)} ${esc(m.name)}</h3>
        <div class="role">${esc(m.role || "")}${m.github ? ` · <a href="https://github.com/${esc(m.github)}" target="_blank">@${esc(m.github)}</a>` : ""}</div>
        <div class="hint">${done}/${mine.length} task xong</div><div class="bar" style="margin:4px 0 12px"><i style="width:${mine.length ? (done / mine.length) * 100 : 0}%;background:${esc(m.color)}"></i></div>
        ${open.map((t) => taskCard(t)).join("") || '<div class="empty">Không còn task mở.</div>'}
        <h2 style="margin-top:14px">Cập nhật gần nhất</h2>
        ${logs.map((l) => `<div class="mini"><span class="when">${fmtFull(l.date)}${l.task ? " · " + esc(l.task) : ""}</span><br>${esc(l.text)}</div>`).join("") || '<div class="empty">Chưa có.</div>'}
      </div>`;
    }).join("")}</div>`;
  }

  function renderTimeline() {
    const today = todayStr();
    const days = {};
    visibleTasks().filter((t) => t.due).forEach((t) => (days[t.due] = days[t.due] || { t: [], m: [] }).t.push(t));
    S.team.milestones.forEach((m) => (days[m.date] = days[m.date] || { t: [], m: [] }).m.push(m));
    if (!days[today]) days[today] = { t: [], m: [] };
    $("#view-timeline").innerHTML = `<div class="card"><div class="tl">${Object.keys(days).sort().map((d) => `
      <div class="day ${d === today ? "today" : ""}">${fmtFull(d)}${d === today ? "<br><small>hôm nay</small>" : ""}</div>
      <div class="items">${days[d].m.map((m) => `<div class="ms">🏁 ${esc(m.title)}</div>`).join("")}${days[d].t.sort(sortTasks).map((t) => taskCard(t)).join("") || (days[d].m.length ? "" : '<div class="empty">—</div>')}</div>`).join("")}
    </div></div>`;
  }

  function feedHtml(limit) {
    const items = [
      ...S.log.filter((l) => !S.filter || l.member === S.filter).map((l) => ({ when: l.date, html: `${avatar(l.member)}<div><b>${esc(member(l.member).name)}</b>${l.task ? ` <span class="id">${esc(l.task)}</span>` : ""}<div>${esc(l.text)}</div><div class="when">${fmtFull(l.date)}</div></div>` })),
      ...(S.filter ? [] : S.commits.map((c) => ({ when: (c.commit.author.date || "").slice(0, 10), html: `<span class="avatar" style="--c:#475569">⎇</span><div><span class="commit">${esc(c.commit.message.split("\n")[0])}</span><div class="when">${esc(c.commit.author.name)} · ${new Date(c.commit.author.date).toLocaleString("vi-VN")} · <a href="${esc(c.html_url)}" target="_blank">${esc(c.sha.slice(0, 7))}</a></div></div>` }))),
    ].sort((a, b) => b.when.localeCompare(a.when));
    return items.slice(0, limit || 999).map((i) => `<div class="item">${i.html}</div>`).join("") || '<div class="empty">Chưa có hoạt động.</div>';
  }
  function renderLog() { $("#view-log").innerHTML = `<div class="card feed"><h2>Nhật ký nhóm + commit</h2>${feedHtml()}</div>`; }

  function renderAll() {
    $("#projectName").textContent = S.team.project;
    const nm = S.team.milestones.find((m) => m.date >= todayStr());
    $("#nextMilestone").textContent = nm ? `Mốc tới: ${nm.title} · còn ${dayDiff(nm.date, todayStr())} ngày` : "";
    const sel = $("#filterMember");
    sel.innerHTML = `<option value="">Cả nhóm</option>` + S.team.members.map((m) => `<option value="${esc(m.id)}">${esc(m.name)}</option>`).join("");
    sel.value = S.filter;
    $("#repoLink").innerHTML = repo() ? ` · <a href="https://github.com/${esc(repo())}" target="_blank">${esc(repo())}</a>` : "";
    renderOverview(); renderBoard(); renderPeople(); renderTimeline(); renderLog();
  }

  // ---------- modal / forms ----------
  const modal = $("#modal");
  const openModal = (html) => { $("#modalBox").innerHTML = html; modal.classList.remove("hidden"); };
  const closeModal = () => modal.classList.add("hidden");
  modal.addEventListener("click", (e) => { if (e.target === modal || e.target.dataset.close !== undefined) closeModal(); });
  document.addEventListener("keydown", (e) => e.key === "Escape" && closeModal());
  function toast(msg, ms = 2600) { const t = $("#toast"); t.textContent = msg; t.classList.remove("hidden"); clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.add("hidden"), ms); }
  const memberOptions = (sel) => S.team.members.map((m) => `<option value="${esc(m.id)}" ${m.id === sel ? "selected" : ""}>${esc(m.name)}</option>`).join("");

  function taskForm(t) {
    const isNew = !t;
    t = t || { id: nextId(), title: "", description: "", owner: me() || S.team.members[0].id, status: "todo", priority: "medium", due: "", progress: 0, tags: [], depends_on: [] };
    const logs = S.log.filter((l) => l.task === t.id).sort((a, b) => b.date.localeCompare(a.date));
    const cl = (t.checklist || []).map((c) => ({ ...c }));
    openModal(`<h2>${isNew ? "Task mới" : esc(t.id)}</h2>
      <form class="form" id="taskForm">
        <label class="full">Tiêu đề<input name="title" required value="${esc(t.title)}"></label>
        <label class="full">Mô tả / tiêu chí xong<textarea name="description" rows="4">${esc(t.description)}</textarea></label>
        ${cl.length ? `<div class="full checklist"><div class="hint"><b>Các bước (${cl.filter((c) => c.done).length}/${cl.length})</b>${token() ? " · tick là lưu ngay" : " · kết nối GitHub ở ⚙︎ để tick"}</div>${cl.map((c, i) => `<label class="ck"><input type="checkbox" data-ci="${i}" ${c.done ? "checked" : ""} ${token() ? "" : "disabled"}><span>${i + 1}. ${linkify(c.text)}</span></label>`).join("")}</div>` : ""}
        <label>Người phụ trách<select name="owner">${memberOptions(t.owner)}</select></label>
        <label>Trạng thái<select name="status">${STATUSES.map(([s, l]) => `<option value="${s}" ${s === t.status ? "selected" : ""}>${l}</option>`).join("")}</select></label>
        <label>Ưu tiên<select name="priority">${Object.entries(PRIO_LABEL).map(([k, l]) => `<option value="${k}" ${k === t.priority ? "selected" : ""}>${l}</option>`).join("")}</select></label>
        <label>Hạn<input type="date" name="due" value="${esc(t.due)}"></label>
        <label>Tiến độ (%)<input type="number" min="0" max="100" step="5" name="progress" value="${+t.progress || 0}"></label>
        <label>Phụ thuộc (ID, cách nhau dấu phẩy)<input name="depends_on" value="${esc((t.depends_on || []).join(", "))}"></label>
        <label class="full">Tags (cách nhau dấu phẩy)<input name="tags" value="${esc((t.tags || []).join(", "))}"></label>
      </form>
      ${logs.length ? `<h2 style="margin-top:14px">Cập nhật của task</h2><div class="feed">${logs.map((l) => `<div class="item">${avatar(l.member)}<div>${esc(l.text)}<div class="when">${fmtFull(l.date)}</div></div></div>`).join("")}</div>` : ""}
      ${token() ? "" : `<p class="hint">Chế độ chỉ xem. Bấm ⚙︎ để kết nối GitHub nếu muốn lưu trực tiếp, hoặc nhờ AI agent sửa <code>data/tasks.json</code>.</p>`}
      <div class="row">${!isNew && token() ? `<button class="danger" id="btnDel">Xoá</button><span style="flex:1"></span>` : ""}<button data-close>Đóng</button>${token() ? `<button class="primary" id="btnSave">Lưu</button>` : ""}</div>`);
    const save = $("#btnSave");
    if (save) save.onclick = () => {
      const f = Object.fromEntries(new FormData($("#taskForm")));
      if (!f.title.trim()) return toast("Thiếu tiêu đề");
      const list = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);
      const nt = { ...t, ...f, title: f.title.trim(), progress: Math.max(0, Math.min(100, +f.progress || 0)), tags: list(f.tags), depends_on: list(f.depends_on) };
      if (cl.length) nt.checklist = cl;
      if (nt.status === "done") nt.progress = 100;
      saveTask(nt, isNew ? `${nt.id}: tạo task "${nt.title}"` : `${nt.id}: cập nhật`);
      closeModal();
    };
    $("#modalBox").querySelectorAll("input[data-ci]").forEach((box) => box.addEventListener("change", () => {
      cl[+box.dataset.ci].done = box.checked;
      const n = cl.filter((c) => c.done).length;
      const pf = $("#taskForm [name=progress]");
      const st = $("#taskForm [name=status]").value;
      const prog = st === "done" ? 100 : Math.round((n / cl.length) * 100);
      if (pf) pf.value = prog;
      const hint = $("#modalBox .checklist .hint b");
      if (hint) hint.textContent = `Các bước (${n}/${cl.length})`;
      const status = st === "todo" && n > 0 ? "doing" : st;
      $("#taskForm [name=status]").value = status;
      saveTask({ ...t, checklist: cl.map((c) => ({ ...c })), progress: prog, status }, `${t.id}: ${box.checked ? "✓" : "✗"} bước ${+box.dataset.ci + 1}${n === cl.length ? " (đủ bước, nhớ chuyển Xong)" : ""}`, true);
      if (n === cl.length && st !== "done") toast("Đủ bước rồi! Đổi Trạng thái sang Xong rồi bấm Lưu để xác nhận.", 5000);
    }));
    const del = $("#btnDel");
    if (del) del.onclick = async () => {
      if (!confirm(`Xoá ${t.id}?`)) return;
      closeModal();
      try {
        S.tasks = await commitJson(FILES.tasks, (arr) => arr.filter((x) => x.id !== t.id), `${t.id}: xoá task (web)`);
        renderAll(); toast("Đã xoá");
      } catch (e) { toast(e.message, 5000); }
    };
  }

  async function saveTask(nt, msg, quiet) {
    nt.updated = todayStr();
    const idx = S.tasks.findIndex((x) => x.id === nt.id);
    const prev = S.tasks.slice();
    if (idx >= 0) S.tasks[idx] = nt; else S.tasks.push(nt);
    renderAll();
    try {
      S.tasks = await commitJson(FILES.tasks, (arr) => {
        const i = arr.findIndex((x) => x.id === nt.id);
        if (i >= 0) arr[i] = nt; else arr.push(nt);
        return arr;
      }, `${msg} (web${me() ? ", " + member(me()).name : ""})`);
      renderAll(); if (!quiet) toast("Đã lưu lên GitHub");
    } catch (e) { S.tasks = prev; renderAll(); toast(e.message, 5000); }
  }

  function logForm() {
    if (!token()) return settingsForm("Cần kết nối GitHub để ghi cập nhật từ web.");
    const open = S.tasks.filter((t) => t.status !== "done").sort(sortTasks);
    openModal(`<h2>Cập nhật hôm nay</h2>
      <form class="form" id="logForm">
        <label>Người viết<select name="member">${memberOptions(me())}</select></label>
        <label>Task liên quan<select name="task"><option value="">(chung)</option>${open.map((t) => `<option value="${esc(t.id)}">${esc(t.id)} · ${esc(t.title.slice(0, 50))}</option>`).join("")}</select></label>
        <label class="full">Nội dung (đã làm gì, vướng gì, bước tiếp)<textarea name="text" rows="4" required></textarea></label>
      </form>
      <div class="row"><button data-close>Huỷ</button><button class="primary" id="btnLog">Đăng</button></div>`);
    $("#btnLog").onclick = async () => {
      const f = Object.fromEntries(new FormData($("#logForm")));
      if (!f.text.trim()) return toast("Viết gì đó đã");
      const entry = { date: todayStr(), member: f.member, task: f.task, text: f.text.trim() };
      closeModal();
      try {
        S.log = await commitJson(FILES.log, (arr) => [entry, ...arr], `log: ${member(f.member).name}${f.task ? " · " + f.task : ""} (web)`);
        renderAll(); toast("Đã đăng cập nhật");
      } catch (e) { toast(e.message, 5000); }
    };
  }

  function settingsForm(note) {
    openModal(`<h2>Kết nối GitHub</h2>
      ${note ? `<p class="hint"><b>${esc(note)}</b></p>` : ""}
      <p class="hint">Token chỉ lưu trong trình duyệt của bạn (localStorage), không gửi đi đâu ngoài api.github.com.
      Tạo <a href="https://github.com/settings/personal-access-tokens/new" target="_blank">fine-grained token</a>:
      Repository access → chỉ chọn <code>${esc(repo())}</code>; Permissions → <b>Contents: Read and write</b>. Đặt hạn ~4 tháng (hết chung kết).</p>
      <form class="form" id="setForm">
        <label class="full">Personal access token<input name="token" type="password" value="${esc(token())}" placeholder="github_pat_..."></label>
        <label class="full">Tôi là<select name="me"><option value="">—</option>${memberOptions(me())}</select></label>
      </form>
      <div class="row">${token() ? `<button class="danger" id="btnLogout">Gỡ token</button><span style="flex:1"></span>` : ""}<button data-close>Huỷ</button><button class="primary" id="btnSet">Lưu</button></div>`);
    $("#btnSet").onclick = async () => {
      const f = Object.fromEntries(new FormData($("#setForm")));
      localStorage.setItem(LS_TOKEN, f.token.trim());
      localStorage.setItem(LS_ME, f.me);
      try { await gh(""); toast("Đã kết nối"); } catch (e) { toast("Token chưa dùng được: " + e.message, 6000); }
      closeModal(); renderAll();
    };
    const lo = $("#btnLogout");
    if (lo) lo.onclick = () => { localStorage.removeItem(LS_TOKEN); closeModal(); renderAll(); toast("Đã gỡ token"); };
  }

  // ---------- events ----------
  document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => {
    document.querySelectorAll(".tabs button").forEach((x) => x.classList.toggle("active", x === b));
    document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + b.dataset.view));
    S.view = b.dataset.view; location.hash = b.dataset.view;
  }));
  document.addEventListener("click", (e) => {
    const el = e.target.closest("[data-task]");
    if (el && !modal.contains(el)) taskForm(S.tasks.find((t) => t.id === el.dataset.task));
  });
  $("#filterMember").addEventListener("change", (e) => { S.filter = e.target.value; renderAll(); });
  $("#btnNewTask").onclick = () => (token() ? taskForm(null) : settingsForm("Cần kết nối GitHub để tạo task từ web."));
  $("#btnNewLog").onclick = logForm;
  $("#btnSettings").onclick = () => settingsForm();
  if (location.hash) { const b = document.querySelector(`.tabs button[data-view="${location.hash.slice(1).split("?")[0]}"]`); if (b) b.click(); }

  // ---------- API cho tab Trợ lý (assets/assistant.js) ----------
  // Mỗi hàm đọc bản mới nhất trên GitHub rồi sửa (commitJson), lỗi thì throw để trợ lý báo lại.
  const TASK_FIELDS = ["title", "description", "owner", "status", "priority", "due", "progress", "tags", "depends_on"];
  function patchTask(t, a) {
    const set = a.set || {};
    for (const k of TASK_FIELDS) if (k in set) t[k] = set[k];
    if (Array.isArray(a.checklist_done) && Array.isArray(t.checklist)) {
      a.checklist_done.forEach((i) => { if (t.checklist[i]) t.checklist[i].done = true; });
      if (!("progress" in set) && t.checklist.length) t.progress = Math.round((100 * t.checklist.filter((c) => c.done).length) / t.checklist.length);
      if (t.status === "todo" && t.checklist.some((c) => c.done)) t.status = "doing";
    }
    if (Array.isArray(a.checklist_add)) t.checklist = [...(t.checklist || []), ...a.checklist_add.map((x) => ({ text: String(x), done: false }))];
    if (t.status === "done") t.progress = 100;
    t.updated = todayStr();
    return t;
  }
  const who = () => (me() ? ", " + member(me()).name : "");
  window.ABT = {
    state: () => S, me, token, member, toast, todayStr, renderAll, settingsForm,
    statuses: STATUS_LABEL, prios: PRIO_LABEL,
    async updateTask(a) {
      S.tasks = await commitJson(FILES.tasks, (arr) => {
        const t = arr.find((x) => x.id === a.id);
        if (!t) throw new Error(`Không thấy ${a.id}`);
        patchTask(t, a);
        return arr;
      }, `${a.id}: ${a.summary || "cập nhật"} (trợ lý${who()})`);
      renderAll();
    },
    async addLog(a) {
      const entry = { date: todayStr(), member: a.member, task: a.task || "", text: String(a.text).trim() };
      S.log = await commitJson(FILES.log, (arr) => [entry, ...arr], `log: ${member(a.member).name}${entry.task ? " · " + entry.task : ""} (trợ lý)`);
      renderAll();
    },
    async createTask(a) {
      let id = "";
      S.tasks = await commitJson(FILES.tasks, (arr) => {
        id = "T-" + String(Math.max(0, ...arr.map((t) => parseInt(t.id.slice(2)) || 0)) + 1).padStart(3, "0");
        const x = a.task || {};
        arr.push({
          id, title: x.title, description: x.description || "", owner: x.owner, status: x.status || "todo",
          priority: x.priority || "medium", due: x.due || "", progress: x.progress || 0, tags: x.tags || [],
          depends_on: x.depends_on || [], updated: todayStr(),
          ...(Array.isArray(x.checklist) && x.checklist.length ? { checklist: x.checklist.map((c) => ({ text: String(c.text ?? c), done: !!c.done })) } : {}),
        });
        return arr;
      }, `tạo task: ${(a.task || {}).title} (trợ lý${who()})`);
      renderAll();
      return id;
    },
    async saveQA(entry) {
      return commitJson("data/qa.json", (arr) => [entry, ...(Array.isArray(arr) ? arr : [])].slice(0, 200), `hỏi–đáp: ${entry.q.slice(0, 50)} (trợ lý${who()})`);
    },
  };
  window.ABT_TASKS = () => S.tasks;
  load().catch((e) => { $("#view-overview").innerHTML = `<div class="card">Không tải được dữ liệu: ${esc(e.message)}</div>`; });
})();
