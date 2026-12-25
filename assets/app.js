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
  const LS_TOKEN = "abt_token", LS_ME = "abt_me", LS_BMODE = "abt_bmode", LS_TEAMKEY = "abt_team_key";

  const S = { team: null, tasks: [], raw: [], ticks: {}, stat: {}, edits: {}, webLogs: [], webQa: [], tickLog: [], ticksOk: null, log: [], logRaw: [], commits: [], filter: "", view: "overview" };
  const $ = (q, el = document) => el.querySelector(q);
  // Đọc design token (design/tokens.css). Không viết mã màu hex trong JS.
  const tok = (n) => getComputedStyle(document.documentElement).getPropertyValue("--ab-" + n).trim();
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
  // Khoá nhóm (TEAM_KEY trong Script Properties của trạm): rào chắn thấp để người ngoài có link web không ghi được.
  // Nhận một lần qua link ?k=<khoá> (Ben gửi riêng cho nhóm) hoặc ô "Khoá nhóm", lưu trong trình duyệt này.
  const teamKey = () => localStorage.getItem(LS_TEAMKEY) || "";
  (() => {
    const u = new URL(location.href), k = u.searchParams.get("k");
    if (k === null) return;
    if (k.trim()) localStorage.setItem(LS_TEAMKEY, k.trim());
    u.searchParams.delete("k"); history.replaceState(null, "", u.pathname + u.search + u.hash); // không để khoá nằm trên thanh địa chỉ
  })();

  const b64enc = (str) => btoa(String.fromCharCode(...new TextEncoder().encode(str)));
  const b64dec = (b64) => new TextDecoder().decode(Uint8Array.from(atob(b64.replace(/\n/g, "")), (c) => c.charCodeAt(0)));

  // Báo lỗi GitHub bằng tiếng Việt, nói rõ nguyên nhân và cách sửa (nhất là lỗi token khi ghi).
  function ghMessage(status, method, body) {
    const write = method && method !== "GET";
    const fix = ` Cách sửa: tạo lại token ở github.com/settings/personal-access-tokens/new, Resource owner = BenBen-tech2006, Repository access = chỉ repo ${repo()}, Permissions → Contents: Read and write, rồi dán lại ở nút góc dưới thanh bên. Lưu ý: tick, chuyển cột, sửa tiến độ/task và ghi nhật ký đều không cần token; chỉ "Lưu lên web" ở mục Anten thiết kế thực tế còn cần.`;
    if (status === 401) return "GitHub từ chối vì token sai hoặc đã hết hạn." + fix;
    if (status === 403 && /not accessible by personal access token|resource not accessible/i.test(body)) return "GitHub từ chối: token này chưa có quyền ghi vào repo." + fix;
    if (status === 403 && /rate limit/i.test(body)) return "GitHub đang giới hạn số lần gọi (rate limit), đợi vài phút rồi thử lại.";
    if (status === 404 && token() && write) return "GitHub không thấy repo hoặc token không được cấp repo này." + fix;
    if (status === 403 || status === 404) return `GitHub ${status}: không đủ quyền.` + (token() ? fix : " Chưa kết nối GitHub (nút ở góc dưới thanh bên).");
    return `GitHub ${status}: ${body.slice(0, 200)}`;
  }

  async function gh(path, opts = {}) {
    const headers = { Accept: "application/vnd.github+json" };
    if (token()) headers.Authorization = `Bearer ${token()}`;
    if (opts.body) headers["Content-Type"] = "application/json";
    const r = await fetch(`https://api.github.com/repos/${repo()}${path}`, { ...opts, headers });
    if (!r.ok) {
      const msg = await r.text().catch(() => "");
      const e = new Error(ghMessage(r.status, opts.method, msg));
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
    if (!token()) throw new Error("Chưa kết nối GitHub (bấm nút Chỉ xem ở thanh bên).");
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

  // Commit nhiều file trong 1 lần (Git Data API), dùng cho mục Anten thiết kế thực tế (JSON + ảnh).
  // files: [{ path, b64 }]. Thử lại khi main vừa có commit khác.
  async function putFiles(files, message) {
    if (!token()) throw new Error("Chưa kết nối GitHub (bấm nút Chỉ xem ở thanh bên).");
    const blobs = [];
    for (const f of files) {
      const b = await gh(`/git/blobs`, { method: "POST", body: JSON.stringify({ content: f.b64, encoding: "base64" }) });
      blobs.push({ path: f.path, mode: "100644", type: "blob", sha: b.sha });
    }
    for (let attempt = 0; attempt < 3; attempt++) {
      const ref = await gh(`/git/ref/heads/main?t=${Date.now()}`);
      const head = await gh(`/git/commits/${ref.object.sha}`);
      const tree = await gh(`/git/trees`, { method: "POST", body: JSON.stringify({ base_tree: head.tree.sha, tree: blobs }) });
      const c = await gh(`/git/commits`, { method: "POST", body: JSON.stringify({ message, tree: tree.sha, parents: [ref.object.sha] }) });
      try { await gh(`/git/refs/heads/main`, { method: "PATCH", body: JSON.stringify({ sha: c.sha }) }); return c.sha; }
      catch (e) { if (e.status !== 422 && e.status !== 409) throw e; }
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
    [S.team, S.raw, S.logRaw] = await Promise.all([loadJson(FILES.team), loadJson(FILES.tasks), loadJson(FILES.log)]);
    await Promise.all([
      loadTicks(),
      (async () => { try { S.commits = repo() ? await gh(`/commits?per_page=15`) : []; } catch (_) { S.commits = []; } })(),
    ]);
    S.tasks = overlay(S.raw); S.log = mergeLogs();
    renderAll();
    window.ABT_LOADED = true; window.dispatchEvent(new Event("abt:loaded"));
  }

  // ---------- tick hoàn thành (lớp phủ lưu ở trạm Apps Script, không sửa data/tasks.json) ----------
  // Khoá "T-001" = tick cả task, "T-015#3" = tick bước thứ 4 của checklist. Trạm giữ ai tick và lúc nào.
  const tickProxy = () => ((S.team && S.team.ticks) || {}).proxy || ((S.team && S.team.assistant) || {}).proxy || "";
  async function tickCall(payload) {
    const r = await fetch(tickProxy(), { method: "POST", body: JSON.stringify({ app: "aislebeam-tracker", team_key: teamKey(), ...payload }), redirect: "follow" });
    const j = await r.json();
    if (j && j.error && j.error.code === 401) setTimeout(() => teamKeyForm(j.error.message), 0); // trạm đang bật khoá nhóm
    return j;
  }
  function teamKeyForm(note) {
    openModal(`<h2>Khoá nhóm</h2>
      ${note ? `<p class="hint"><b>${esc(note)}</b></p>` : ""}
      <p class="hint">Trạm lưu của nhóm chỉ nhận thay đổi kèm khoá nhóm. Hỏi Ben khoá (hoặc mở link có <code>?k=…</code> Ben gửi), nhập một lần, trình duyệt này sẽ nhớ.</p>
      <form class="form" id="keyForm"><label class="full">Khoá nhóm<input name="k" type="password" autocomplete="off" value="${esc(teamKey())}"></label></form>
      <div class="row"><button data-close>Huỷ</button><button class="primary" id="btnKey">Lưu</button></div>`);
    $("#btnKey").onclick = () => {
      const k = String(new FormData($("#keyForm")).get("k") || "").trim();
      if (k) localStorage.setItem(LS_TEAMKEY, k); else localStorage.removeItem(LS_TEAMKEY);
      closeModal(); toast(k ? "Đã lưu khoá nhóm. Thử lại thao tác vừa rồi." : "Đã xoá khoá nhóm");
    };
  }
  async function loadTicks() {
    if (!tickProxy()) { S.ticksOk = false; return false; }
    try {
      const j = await tickCall({ op: "ticks_get" });
      if (!j.ok) throw new Error("bad");
      const changed = JSON.stringify([j.ticks, j.status, j.log, j.edits, j.logs, j.qa]) !== JSON.stringify([S.ticks, S.stat, S.tickLog, S.edits, S.webLogs, S.webQa]);
      S.ticks = j.ticks || {}; S.stat = j.status || {}; S.tickLog = j.log || []; S.ticksOk = true;
      S.edits = j.edits || {}; S.webLogs = j.logs || []; S.webQa = j.qa || []; // trạm bản cũ không có 3 mục này
      return changed;
    } catch (_) { if (S.ticksOk !== true) S.ticksOk = false; return false; } // lỗi mạng thoáng qua không làm mất kết nối đã có
  }
  // Sửa task trên web (tiến độ, hạn, tiêu đề, task mới, xoá) lưu ở trạm dạng {fields, base}.
  // Một trường chỉ được phủ khi tasks.json vẫn còn giá trị base (hoặc đã bằng giá trị mới); nếu AI/người khác đã
  // commit giá trị khác thì bản trong repo thắng. Cùng quy tắc với scripts/pull_web_state.py.
  const same = (a, b) => JSON.stringify(a === undefined ? null : a) === JSON.stringify(b === undefined ? null : b);
  const EDIT_FIELDS = ["title", "description", "owner", "priority", "due", "progress", "tags", "depends_on", "checklist"];
  function applyEdits(raw) {
    const out = [], seen = new Set();
    for (const t of raw) {
      seen.add(t.id);
      const ed = S.edits[t.id];
      if (!ed) { out.push(t); continue; }
      if (ed.deleted) continue;
      const n = { ...t }, used = {};
      for (const k of Object.keys(ed.fields || {})) {
        if (same(t[k], ed.fields[k])) continue;
        if (!ed.create && !(k in (ed.base || {}) && same(t[k], ed.base[k]))) continue;
        n[k] = ed.fields[k]; used[k] = 1;
      }
      out.push(Object.keys(used).length ? Object.assign(n, { _edit: { by: ed.by, at: ed.at, fields: used } }) : t);
    }
    for (const [id, ed] of Object.entries(S.edits)) {
      if (seen.has(id) || !ed.create || ed.deleted) continue;
      out.push({ id, title: "", description: "", owner: "", status: ed.status || "todo", priority: "medium", due: "", progress: 0, tags: [], depends_on: [], ...ed.fields, updated: (ed.at || "").slice(0, 10), _edit: { by: ed.by, at: ed.at, fields: ed.fields, create: true } });
    }
    return out;
  }
  // Nhật ký: bản trong repo + mục ghi trên web chưa được sync về repo.
  const logKey = (l) => [l.date, l.member, l.task || "", String(l.text || "").trim()].join("|");
  function mergeLogs() {
    const have = new Set(S.logRaw.map(logKey));
    const extra = S.webLogs.filter((l) => !have.has(logKey(l))).map(({ id, ...l }) => ({ ...l, _web: true }));
    return [...extra, ...S.logRaw];
  }
  // Áp lớp tick lên danh sách task gốc. Không sửa bản gốc; _tick = ai/lúc nào, dùng để hiển thị.
  function overlay(raw0) {
    const raw = applyEdits(raw0);
    return raw.map((t) => {
      const st = S.stat[t.id], cl = t.checklist || [];
      // Trạng thái web chỉ có hiệu lực khi tasks.json chưa bị ai đổi sang giá trị khác kể từ lúc đó
      // (raw = đích hoặc raw = trạng thái gốc lúc đổi); nếu AI đã commit trạng thái khác thì bản trong repo thắng.
      const se = st && (!st.base || t.status === st.status || t.status === st.base) ? st : null;
      const stale = !!st && !se;
      const e = st ? null : S.ticks[t.id];
      const items = {};
      cl.forEach((_, i) => { const x = S.ticks[`${t.id}#${i}`]; if (x) items[i] = x; });
      if (!se && !e && !stale && !Object.keys(items).length) return t;
      const n = { ...t };
      const pct = () => (n.checklist && n.checklist.length ? Math.round((100 * n.checklist.filter((c) => c.done).length) / n.checklist.length) : 0);
      if (Object.keys(items).length) {
        n.checklist = cl.map((c, i) => (items[i] ? { ...c, done: items[i].done } : c));
        // Tiến độ nhập tay trên web thắng phần trăm checklist, trừ khi có bước được tick sau lần nhập đó.
        const handAt = t._edit && t._edit.fields.progress ? t._edit.at : "";
        if (!se && !e && (!handAt || Object.values(items).some((x) => (x.at || "") > handAt))) {
          n.progress = pct();
          if (n.status === "todo" && n.checklist.some((c) => c.done)) n.status = "doing";
        }
      }
      if (se) {
        n.status = se.status;
        if (se.status === "done") n.progress = 100;
        else if (t.status === "done") n.progress = +t.progress < 100 ? +t.progress : pct();
      } else if (e) {
        if (e.done) { n.status = "done"; n.progress = 100; }
        else if (t.status === "done") { n.status = "doing"; n.progress = pct(); }
      }
      n._tick = { task: e || null, st: se, stale, items };
      return n;
    });
  }
  const unTick = ({ _tick, _edit, ...t }) => t;
  async function commitTasks(mutate, msg) {
    S.raw = await commitJson(FILES.tasks, mutate, msg);
    S.tasks = overlay(S.raw);
    return S.raw;
  }
  function refresh() { S.tasks = overlay(S.raw); S.log = mergeLogs(); renderAll(); if ($("#tickBox")) syncTickBox(); }
  const tickWhen = (at) => {
    const d = new Date(at);
    return isNaN(d) ? "" : `${pad(d.getDate())}/${pad(d.getMonth() + 1)} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  };
  const tickLabel = (e) => (e && e.done ? `${member(e.by).name} · ${tickWhen(e.at)}` : "");
  const tickBusy = new Set();
  function tickBtn(t) {
    const on = t.status === "done", e = t._tick && (t._tick.st || t._tick.task);
    const by = e && (e.status === "done" || e.done) ? ` (${tickLabel({ ...e, done: true })})` : "";
    return `<button type="button" class="tk${on ? " on" : ""}${(S.stat[t.id] || S.ticks[t.id] || {}).pending ? " wait" : ""}" data-tick="${esc(t.id)}" aria-pressed="${on}" aria-label="${on ? "Bỏ đánh dấu hoàn thành" : "Đánh dấu hoàn thành"} ${esc(t.id)}" title="${on ? "Đã hoàn thành" + esc(by) + ". Bấm để bỏ tick" : "Tick hoàn thành"}"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8.5l3 3 6-7"/></svg></button>`;
  }
  const tickBy = (t) => {
    const k = t._tick; if (!k) return "";
    if (k.st) return `<span class="tkby${k.st.status === "done" ? "" : " neutral"}" title="${esc(k.st.note || "Đổi trạng thái trên web")}">${k.st.status === "done" ? "✓ " : ""}${esc(member(k.st.by).name)} · ${esc(tickWhen(k.st.at))}${k.st.note ? " · " + esc(k.st.note) : ""}</span>`;
    return k.task && k.task.done ? `<span class="tkby" title="Tick hoàn thành">✓ ${esc(member(k.task.by).name)} · ${esc(tickWhen(k.task.at))}</span>` : "";
  };
  // Tick và chuyển cột chỉ đi qua trạm Apps Script, không bao giờ ghi lên GitHub bằng token.
  const canMove = () => !!tickProxy();
  const NO_STATION = "Chưa kết nối được trạm lưu trạng thái (lỗi mạng hoặc trạm đang bận). Thử lại sau vài giây; nếu vẫn lỗi thì báo Ben.";
  async function ensureTicks() { if (S.ticksOk !== true) await loadTicks(); return S.ticksOk === true; }
  function moveSel(t, cur) {
    if (!canMove()) return cur ? `<span class="status st-${esc(t.status)}"><span class="sdot"></span>${STATUS_LABEL[t.status]}</span>` : "";
    const opts = (cur ? STATUSES : STATUSES.filter(([s]) => s !== t.status)).map(([s, l]) => `<option value="${s}" ${cur && s === t.status ? "selected" : ""}>${l}</option>`).join("");
    return `<select class="mv${cur ? " cur st-" + esc(t.status) : ""}" data-mv="${esc(t.id)}" aria-label="Chuyển trạng thái ${esc(t.id)}">${cur ? "" : '<option value="" selected>Chuyển sang…</option>'}${opts}</select>`;
  }
  const tickWho = () => (me() ? member(me()).name : "");

  function tickIdentityForm(then) {
    openModal(`<h2>Bạn là ai?</h2>
      <p class="hint">Để ghi lại ai tick hoặc chuyển cột và lúc nào. Chỉ lưu trong trình duyệt này, không cần tài khoản hay token GitHub. Nếu trạm báo cần khoá nhóm, hỏi Ben.</p>
      <form class="form" id="whoForm">
        <label class="full">Tôi là<select name="me">${memberOptions(me())}</select></label>
      </form>
      <div class="row"><button data-close>Huỷ</button><button class="primary" id="btnWho">Lưu${then ? " và tiếp tục" : ""}</button></div>`);
    $("#btnWho").onclick = () => {
      const f = Object.fromEntries(new FormData($("#whoForm")));
      localStorage.setItem(LS_ME, f.me);
      closeModal(); renderChrome();
      if (then) then();
    };
  }

  function toggleTick(key, want) {
    if (!tickProxy()) return toast("Web chưa cấu hình trạm lưu tick (assistant.proxy trong data/team.json).", 5000);
    if (S.ticksOk !== true) return ensureTicks().then((ok) => (ok ? toggleTick(key, want) : toast(NO_STATION, 5000)));
    if (!me()) return tickIdentityForm(() => toggleTick(key, want));
    if (key.indexOf("#") < 0) { // tick cả task = chuyển trạng thái sang Xong; bỏ tick = về trạng thái trước đó
      const e = S.stat[key], raw = S.raw.find((x) => x.id === key);
      return setStatus(key, want ? "done" : e && e.base && e.base !== "done" ? e.base : raw && raw.status !== "done" ? raw.status : "doing");
    }
    if (tickBusy.has(key)) return;
    tickBusy.add(key);
    const prev = S.ticks[key], who = me();
    S.ticks[key] = { done: want, by: who, at: new Date().toISOString(), rev: prev ? prev.rev : 0, pending: true };
    refresh();
    (async () => {
      try {
        const j = await tickCall({ op: "ticks_set", key, done: want, by: who, rev: prev ? prev.rev : 0 });
        if (j.ok) { if (j.entry) S.ticks[key] = j.entry; else delete S.ticks[key]; toast(want ? `Đã tick hoàn thành ${key}` : `Đã bỏ tick ${key}`, 1800); }
        else if (j.conflict) {
          if (j.entry) S.ticks[key] = j.entry; else delete S.ticks[key];
          toast(`${j.entry ? member(j.entry.by).name : "Ai đó"} vừa đổi ${key}${j.entry ? " lúc " + tickWhen(j.entry.at) : ""}. Đã cập nhật lại, bấm lần nữa nếu vẫn muốn đổi.`, 6000);
        } else {
          if (prev) S.ticks[key] = prev; else delete S.ticks[key];
                    toast((j.error && j.error.message) || "Không lưu được tick.", 5000);
        }
      } catch (_) {
        if (prev) S.ticks[key] = prev; else delete S.ticks[key];
        toast("Không kết nối được trạm, tick chưa được lưu.", 5000);
      }
      tickBusy.delete(key);
      refresh();
    })();
  }

  // Chuyển task sang cột khác (Đang làm, Chờ duyệt, ...) ngay trên web; lưu ở trạm cùng chỗ với tick.
  function setStatus(id, status, note) {
    if (!tickProxy()) return toast("Web chưa cấu hình trạm lưu trạng thái (assistant.proxy trong data/team.json).", 5000);
    if (S.ticksOk !== true) return ensureTicks().then((ok) => (ok ? setStatus(id, status, note) : (toast(NO_STATION, 5000), refresh())));
    if (!me()) return tickIdentityForm(() => setStatus(id, status, note));
    const raw = S.raw.find((x) => x.id === id), shown = S.tasks.find((x) => x.id === id);
    if (!raw || !shown || shown.status === status) return refresh();
    if (status === "blocked" && !note) return blockedForm(id);
    const bk = "s:" + id;
    if (tickBusy.has(bk)) return;
    tickBusy.add(bk);
    const prev = S.stat[id], who = me();
    S.stat[id] = { status, base: raw.status, by: who, at: new Date().toISOString(), rev: prev ? prev.rev : 0, note: note || "", pending: true };
    refresh();
    (async () => {
      try {
        const j = await tickCall({ op: "status_set", key: id, status, base: raw.status, note: note || "", by: who, rev: prev ? prev.rev : 0 });
        if (j.ok) { if (j.entry) S.stat[id] = j.entry; toast(`${id} → ${STATUS_LABEL[status]}`, 1800); }
        else if (j.conflict) {
          if (j.entry) S.stat[id] = j.entry; else delete S.stat[id];
          toast(`${j.entry ? member(j.entry.by).name : "Ai đó"} vừa chuyển ${id}${j.entry ? " sang " + STATUS_LABEL[j.entry.status] + " lúc " + tickWhen(j.entry.at) : ""}. Đã cập nhật lại, kéo lần nữa nếu vẫn muốn đổi.`, 6500);
        } else {
          if (prev) S.stat[id] = prev; else delete S.stat[id];
                    toast((j.error && j.error.message) || "Không lưu được trạng thái.", 5000);
        }
      } catch (_) {
        if (prev) S.stat[id] = prev; else delete S.stat[id];
        toast("Không kết nối được trạm, trạng thái chưa được lưu.", 5000);
      }
      tickBusy.delete(bk);
      refresh();
    })();
  }
  // ---------- Ghi qua trạm (không cần token GitHub) ----------
  // Sửa task: gộp với lần sửa trước của cùng task, base = giá trị trong tasks.json. Throw khi lỗi để nơi gọi báo.
  async function stationTask(nt, summary, opts = {}) {
    const id = nt.id, rawT = S.raw.find((x) => x.id === id), prevEd = S.edits[id];
    const create = !rawT && (opts.create || (prevEd && prevEd.create));
    const shown = S.tasks.find((x) => x.id === id) || {}; // giá trị đang hiện (đã phủ tick), để chỉ gửi trường người dùng thật sự đổi
    const fields = opts.deleted ? {} : { ...((prevEd && !prevEd.deleted && prevEd.fields) || {}) };
    if (!opts.deleted) for (const k of EDIT_FIELDS) if (k in nt && (create || !same(nt[k], shown[k]))) fields[k] = nt[k];
    const base = {};
    if (rawT) for (const k of Object.keys(fields)) { if (same(rawT[k], fields[k])) delete fields[k]; else base[k] = rawT[k] === undefined ? null : rawT[k]; }
    if (!opts.deleted && !create && same(fields, (prevEd && prevEd.fields) || {})) return null; // không có gì đổi
    const j = await tickCall({ op: "task_set", key: id, fields, base, create: !!create, status: create ? nt.status || "todo" : "", deleted: !!opts.deleted, by: me(), rev: prevEd ? prevEd.rev : 0, summary });
    if (j.ok) { S.edits[id] = j.entry; refresh(); return j.entry; }
    if (j.conflict) {
      if (j.entry) S.edits[id] = j.entry; else delete S.edits[id];
      refresh();
      throw new Error(`${j.entry ? member(j.entry.by).name : "Ai đó"} vừa sửa ${id}. Đã tải lại, mở task và lưu lần nữa nếu vẫn muốn đổi.`);
    }
    if (j.error && /op không hợp lệ/.test(j.error.message || "")) throw new Error("Trạm lưu chưa được cập nhật bản mới (gemini-proxy.gs). Báo Ben deploy bản mới của trạm.");
    throw new Error((j.error && j.error.message) || "Không lưu được.");
  }
  async function stationStatus(id, status, note) {
    const raw = S.raw.find((x) => x.id === id), prev = S.stat[id];
    const j = await tickCall({ op: "status_set", key: id, status, base: raw ? raw.status : "", note: note || "", by: me(), rev: prev ? prev.rev : 0 });
    if (j.ok) { if (j.entry) S.stat[id] = j.entry; refresh(); return; }
    if (j.conflict && j.entry) { S.stat[id] = j.entry; refresh(); }
    throw new Error((j.error && j.error.message) || `Không đổi được trạng thái ${id}.`);
  }
  async function stationTick(key, done) {
    const prev = S.ticks[key];
    const j = await tickCall({ op: "ticks_set", key, done, by: me(), rev: prev ? prev.rev : 0 });
    if (j.ok) { if (j.entry) S.ticks[key] = j.entry; refresh(); return; }
    throw new Error((j.error && j.error.message) || `Không tick được ${key}.`);
  }
  async function stationLog(entry) {
    const j = await tickCall({ op: "log_add", by: entry.member, task: entry.task || "", text: entry.text, date: entry.date });
    if (!j.ok) throw new Error(j.error && /op không hợp lệ/.test(j.error.message || "") ? "Trạm lưu chưa được cập nhật bản mới (gemini-proxy.gs). Báo Ben deploy bản mới của trạm." : (j.error && j.error.message) || "Không ghi được nhật ký.");
    S.webLogs = [j.entry, ...S.webLogs]; refresh();
  }
  // Mọi thao tác ghi đều cần biết bạn là ai và trạm đã sẵn sàng.
  async function needStation(then) {
    if (!(await ensureTicks())) { toast(NO_STATION, 5000); return false; }
    if (!me()) { tickIdentityForm(then); return false; }
    return true;
  }
  const canEdit = () => !!tickProxy() || !!token();

  function blockedForm(id) {
    const t = S.tasks.find((x) => x.id === id);
    openModal(`<h2>Chuyển ${esc(id)} sang Bị chặn</h2><p class="hint">${esc(t ? t.title : "")}</p>
      <form class="form" id="blkForm"><label class="full">Lý do bị chặn (bắt buộc, hiện trên thẻ và trong Nhật ký)<textarea name="note" rows="3" maxlength="200" required></textarea></label></form>
      <div class="row"><button data-close>Huỷ</button><button class="primary" id="btnBlk">Chuyển</button></div>`);
    $("#btnBlk").onclick = () => {
      const note = new FormData($("#blkForm")).get("note").trim();
      if (!note) return toast("Ghi lý do đã");
      closeModal(); setStatus(id, "blocked", note);
    };
  }

  // ---------- helpers ----------
  const pad = (n) => String(n).padStart(2, "0");
  const ymd = (x) => `${x.getFullYear()}-${pad(x.getMonth() + 1)}-${pad(x.getDate())}`;
  const addDays = (d, n) => { const x = new Date(d + "T00:00:00"); x.setDate(x.getDate() + n); return ymd(x); };
  const WD = ["CN", "T2", "T3", "T4", "T5", "T6", "T7"];
  const wd = (d) => WD[new Date(d + "T00:00:00").getDay()];
  const rel = (d) => { const n = dayDiff(todayStr(), d); return n === 0 ? "hôm nay" : n === 1 ? "hôm qua" : n > 1 && n < 7 ? `${n} ngày trước` : fmtFull(d); };
  const shortMs = (s) => String(s || "").replace(/\s*\(.*?\)\s*/g, " ").replace(/\s+tại\s+.*$/i, "").trim();
  const lc1 = (s) => (s ? s.charAt(0).toLowerCase() + s.slice(1) : s);
  const member = (id) => (S.team.members.find((m) => m.id === id) || { id, name: id || "Chưa giao", color: tok("neutral-unassigned") });
  const avatar = (id) => { const m = member(id); return `<span class="avatar" style="--c:${esc(m.color)}" title="${esc(m.name)}">${esc((m.name || "?").trim().charAt(0).toUpperCase())}</span>`; };
  const visibleTasks = () => S.tasks.filter((t) => !S.filter || t.owner === S.filter);
  const visibleMembers = () => S.team.members.filter((m) => !S.filter || m.id === S.filter);
  const sortTasks = (a, b) => (a.due || "9999").localeCompare(b.due || "9999") || a.id.localeCompare(b.id);
  const nextId = () => "T-" + String(Math.max(0, ...S.tasks.map((t) => parseInt(t.id.slice(2)) || 0)) + 1).padStart(3, "0");
  const isLate = (t) => t.status !== "done" && t.due && t.due < todayStr();
  const prog = (t) => (t.status === "done" ? 100 : Math.max(0, Math.min(100, +t.progress || 0)));
  const ckCount = (t) => (t.checklist && t.checklist.length ? `<span class="ck" title="Các bước đã xong">☑ ${t.checklist.filter((c) => c.done).length}/${t.checklist.length}</span>` : "");
  // Progress ring (SVG, viewBox 36). label = centre text.
  function ring(p, color, label, opt = {}) {
    const r = 15.5, c = 2 * Math.PI * r, v = Math.max(0, Math.min(100, p));
    const arc = v > 0 ? `<circle cx="18" cy="18" r="${r}" fill="none" stroke="${color}" stroke-width="3.6" stroke-linecap="round" stroke-dasharray="${((c * v) / 100).toFixed(2)} ${c.toFixed(2)}" transform="rotate(-90 18 18)"/>` : "";
    const txt = label ? `<text x="18" y="18.5" text-anchor="middle" dominant-baseline="central" font-size="${opt.fs || 10}" font-weight="700" fill="${opt.ink || "currentColor"}" font-family="Inter Tight, Inter, sans-serif">${esc(label)}</text>` : "";
    return `<svg viewBox="0 0 36 36" aria-hidden="true"><circle cx="18" cy="18" r="${r}" fill="none" stroke="${opt.track || tok("neutral-tint-2")}" stroke-width="3.6"/>${arc}${txt}</svg>`;
  }

  function taskCard(t, opts = {}) {
    const m = member(t.owner), p = prog(t);
    return `<div class="task" data-task="${esc(t.id)}" ${opts.drag ? 'draggable="true"' : ""}>
      <div class="top">${tickBtn(t)}<div class="t">${esc(t.title)}</div></div>
      <div class="meta"><span class="id">${esc(t.id)}</span>${t.priority === "high" ? '<span class="prio" title="Ưu tiên cao">▲</span>' : ""}${opts.status ? `<span class="status st-${esc(t.status)}">${STATUS_LABEL[t.status] || ""}</span>` : ""}${dueBadge(t)}<span class="sp"></span>${ckCount(t)}${avatar(t.owner)}</div>
      ${tickBy(t)}${opts.drag ? moveSel(t) : ""}
      ${t.status !== "done" && p > 0 ? `<div class="bar-p" style="--c:${esc(m.color)}" title="${p}%"><i style="width:${p}%"></i></div>` : ""}
    </div>`;
  }
  const rowTask = (t) => `<div class="row-t" data-task="${esc(t.id)}">${tickBtn(t)}${dueBadge(t) || '<span class="pill">—</span>'}<span class="id">${esc(t.id)}</span><span class="tt">${esc(t.title)}</span>${avatar(t.owner)}</div>`;

  // ---------- overview ----------
  function metro(ms, today, nm, dl) {
    const startD = [...S.log.map((l) => l.date), today].sort()[0];
    const nodes = [{ date: startD, title: "Bắt đầu", start: true }, ...ms];
    const n = nodes.length;
    let f = n - 1;
    for (let k = 0; k < n - 1; k++) {
      if (today < nodes[k + 1].date) { const span = Math.max(1, dayDiff(nodes[k + 1].date, nodes[k].date)); f = k + Math.max(0, dayDiff(today, nodes[k].date)) / span; break; }
    }
    return `<div class="metro" style="--n:${n}">
      <div class="run" style="width:${((f / n) * 100).toFixed(2)}%"></div>
      <div class="today-tok" style="left:${(((f + 0.5) / n) * 100).toFixed(2)}%">Hôm nay</div>
      ${nodes.map((m) => {
        const cls = m.start ? "past" : m === nm ? "next" : m.date < today ? "past" : "";
        return `<div class="stn ${cls}"><div class="dot"></div><b>${esc(m.start ? m.title : shortMs(m.title))}</b><small>${fmtFull(m.date)}</small>${m === nm ? `<span class="left">${dl === 0 ? "hôm nay" : "còn " + dl + " ngày"}</span>` : ""}</div>`;
      }).join("")}
    </div>`;
  }

  function roadmap(ts, today, nm) {
    const open = ts.filter((t) => t.status !== "done");
    const start = addDays(today, -4);
    let end = nm ? addDays(nm.date, 2) : addDays([...open.map((t) => t.due).filter(Boolean), today].sort().pop(), 2);
    if (dayDiff(end, today) < 10) end = addDays(today, 10);
    const span = dayDiff(end, start), X = (d) => (dayDiff(d, start) / span) * 100;
    const at = (x) => `calc(var(--lw) + (100% - var(--lw) - var(--rw)) * ${(x / 100).toFixed(4)})`;
    const nmX = nm && nm.date <= end ? X(nm.date) : null, todayX = X(today);
    let ticks = "";
    for (let i = 0; i <= span; i++) {
      const d = addDays(start, i), x = (i / span) * 100;
      ticks += `<i style="left:${x.toFixed(2)}%"></i>`;
      if (wd(d) === "T2" && Math.abs(x - todayX) > 7 && (nmX === null || Math.abs(x - nmX) > 7)) ticks += `<span style="left:${x.toFixed(2)}%">T2 ${fmt(d)}</span>`;
    }
    const minGap = 7.5;
    const lanes = visibleMembers().map((m) => {
      const mine = ts.filter((t) => t.owner === m.id && t.due);
      const later = mine.filter((t) => t.status !== "done" && t.due > end).sort(sortTasks);
      const stops = mine.filter((t) => t.due <= end && (t.due >= start || t.status !== "done"))
        .map((t) => ({ t, x: Math.max(0, X(t.due)), late: isLate(t) })).sort((a, b) => a.x - b.x || a.t.id.localeCompare(b.t.id));
      const last = [];
      stops.forEach((s) => { let lv = last.findIndex((x) => s.x - x >= minGap); if (lv < 0) { lv = last.length; last.push(0); } last[lv] = s.x; s.lv = lv; });
      const h = Math.max(1, last.length) * 40 + 10;
      return `<div class="lane" style="height:${h}px"><div class="lane-h">${avatar(m.id)}<span>${esc(m.name)}</span></div>
        <div class="track">${stops.map((s) => `<div class="stop st-${esc(s.t.status)}${s.late ? " late" : ""}" style="left:${s.x.toFixed(2)}%;top:${6 + s.lv * 40}px;--p:${prog(s.t)}%" data-task="${esc(s.t.id)}"><span class="mk"></span><span class="lb">${esc(s.t.id)}</span></div>`).join("")}</div>
        <div class="lane-r">${later.map((t) => `<span class="lchip" data-task="${esc(t.id)}"><b>${esc(t.id)}</b> ${fmt(t.due)}</span>`).join("")}</div></div>`;
    }).join("");
    const lgd = STATUSES.map(([s, l]) => `<span class="st-${s}"><i class="mk" style="--p:${s === "doing" ? "45%" : s === "done" ? "100%" : "0%"}"></i>${l}</span>`).join("");
    return `<div class="card road">
      <div class="card-h"><h2>Lộ trình${nm ? " tới " + esc(lc1(shortMs(nm.title))) : ""}</h2><div class="lgd">${lgd}<span>phần tô = % đã làm</span></div></div>
      <div class="road-scroll"><div class="road-in" style="--lw:128px;--rw:104px">
        <div class="road-axis">${ticks}</div><div class="road-rh">Sau ${fmt(end)}</div>
        ${lanes}
        <div class="vline" style="left:${at(todayX)}"></div><div class="vlab" style="left:${at(todayX)}">Hôm nay</div>
        ${nmX !== null ? `<div class="vline ms" style="left:${at(nmX)}"></div><div class="vlab ms" style="left:${at(nmX)}">${esc(shortMs(nm.title))}</div>` : ""}
      </div></div>
    </div>`;
  }

  function renderOverview() {
    // Tổng quan luôn là toàn nhóm (ô lọc theo người chỉ có ở Việc và Nhật ký).
    const today = todayStr(), ts = S.tasks;
    const open = ts.filter((t) => t.status !== "done"), done = ts.length - open.length;
    const doing = ts.filter((t) => t.status === "doing").length, blocked = ts.filter((t) => t.status === "blocked").length;
    const late = open.filter(isLate);
    const pct = ts.length ? Math.round(ts.reduce((a, t) => a + prog(t), 0) / ts.length) : 0;
    const ms = S.team.milestones.slice().sort((a, b) => a.date.localeCompare(b.date));
    const nm = ms.find((m) => m.date >= today), dl = nm ? dayDiff(nm.date, today) : 0;
    const need = nm ? open.filter((t) => t.due && t.due <= nm.date).length : open.length;
    const title = !nm ? "Đã qua mọi mốc cuộc thi" : dl === 0 ? `Hôm nay: <em>${esc(lc1(shortMs(nm.title)))}</em>` : `Còn <em>${dl} ngày</em> tới ${esc(lc1(shortMs(nm.title)))}`;
    const sub = nm ? `${need} task cần xong trước ${fmtFull(nm.date)}${late.length ? `, ${late.length} đang trễ` : ""}.` : "";
    const attn = open.filter((t) => t.due && dayDiff(t.due, today) <= 3).sort(sortTasks).slice(0, 5);
    $("#view-overview").innerHTML = `
      <section class="rescue" id="rescue">
        <div class="rs-head">
          <div>
            <h2>AisleBeam là lớp <em>cứu sóng</em> khi robot mất tín hiệu</h2>
            <p>Robot đi vào dải mất sóng giữa hai cell. Tracker có sẵn báo vị trí liên tục, MCU đoán robot sắp vào dải đó và bật beam trước, rồi nhả khi robot ra khỏi vùng.</p>
          </div>
          <div class="rs-video"><video controls playsinline preload="metadata" poster="assets/video/aislebeam-thuyet-minh.jpg?v=20261225" aria-label="Clip thuyết minh AisleBeam 5G, có phụ đề"><source src="assets/video/aislebeam-thuyet-minh.mp4?v=20261225b" type="video/mp4"></video><small>Clip thuyết minh, gần 3 phút, có tiếng. Số liệu là mô phỏng.</small></div>
        </div>
        <div class="rs-body" id="rescueMount"></div>
      </section>
      <section class="hero hero-after">
        <div class="hero-top">
          <div><h2>${title}</h2>${sub ? `<p>${esc(sub)}</p>` : ""}</div>
          <div class="kpis">
            <div class="kpi ring">${ring(pct, tok("brand-lime"), "", { track: tok("on-brand-track-soft") })}<div><b>${pct}%</b><span>Tiến độ chung</span></div></div>
            <div class="kpi"><b>${done}/${ts.length}</b><span>Task xong</span></div>
            <div class="kpi"><b>${doing}</b><span>Đang làm</span></div>
            <div class="kpi ${late.length ? "warn" : ""}"><b>${late.length}</b><span>Trễ hạn</span></div>
            ${blocked ? `<div class="kpi warn"><b>${blocked}</b><span>Bị chặn</span></div>` : ""}
          </div>
        </div>
        ${ms.length ? metro(ms, today, nm, dl) : ""}
      </section>
      <div class="grid g2 ov-low">
        <div class="card"><div class="card-h"><h2>Cần chú ý</h2><a href="#work" data-goto="work" class="hint">Tất cả việc →</a></div><div class="rows">${attn.map(rowTask).join("") || '<div class="empty">Không có việc trễ hay sắp tới hạn.</div>'}</div></div>
        <a class="card ov-bud" id="ovBud" href="#budget" data-goto="budget" hidden></a>
      </div>`;
    if (window.ABRescue) window.ABRescue.mount($("#rescueMount"));
    fillBudget();
  }
  function fillBudget() {
    const el = $("#ovBud"), B = window.ABBudget && window.ABBudget.summary();
    if (!el || !B) return;
    el.hidden = false; el.classList.toggle("over", B.over);
    el.innerHTML = `<div class="card-h"><h2>Ngân sách</h2><span class="hint">Xem chi tiết →</span></div><b class="ov-bud-n">${esc(B.total)}</b><span class="hint">${esc(B.usd)} · ${B.pct}% của ${esc(B.budget)}</span><i class="ov-bud-bar"><u style="width:${Math.min(100, B.pct)}%"></u></i>`;
  }
  window.addEventListener("abbudget", fillBudget);

  // ---------- board ----------
  function renderBoardList(ts) {
    const order = { blocked: 0, doing: 1, review: 2, todo: 3, done: 4 };
    const rows = ts.slice().sort((a, b) => order[a.status] - order[b.status] || sortTasks(a, b));
    return `<div class="card tlist"><div class="tl-h"><span></span><span>Mã</span><span>Việc</span><span>Người làm</span><span>Trạng thái</span><span>Hạn</span></div>${rows.map((t) => `<div class="tl-r${t.status === "done" ? " done" : ""}" data-task="${esc(t.id)}">${tickBtn(t)}<span class="id">${esc(t.id)}</span><span class="tt">${esc(t.title)}${ckCount(t)}${tickBy(t)}</span><span class="own">${avatar(t.owner)}</span><span>${moveSel(t, true)}</span><span>${dueBadge(t) || "—"}</span></div>`).join("") || '<div class="empty">Không có task.</div>'}</div>`;
  }
  function boardBar() {
    return `<div class="board-bar">${tickProxy() ? `<span class="hint" title="Kéo thẻ sang cột khác hoặc chọn “Chuyển sang…” (dùng được trên điện thoại). Tick ô vuông để đánh dấu xong. Ai trong nhóm cũng làm được.">${me() ? `Tick với tên <b>${esc(tickWho())}</b> · <a href="#" data-who>đổi</a>` : `<a href="#" data-who>Chọn tên của bạn</a> để tick và chuyển cột`}</span>` : ""}</div>`;
  }
  const WORK = [["kanban", "Bảng"], ["list", "Danh sách"], ["road", "Lộ trình"], ["cal", "Lịch"], ["people", "Thành viên"]];
  const WORK_SUB = { kanban: "board", list: "board", road: "road", cal: "timeline", people: "people" };
  const LS_WORK = "abt_work";
  S.work = localStorage.getItem(LS_WORK) || localStorage.getItem(LS_BMODE) || "kanban";
  if (!WORK_SUB[S.work]) S.work = "kanban";
  function renderWorkBar() {
    $("#workBar").innerHTML = `<div class="seg work-seg" role="group" aria-label="Cách xem việc">${WORK.map(([v, l]) => `<button type="button" data-work="${v}" class="${v === S.work ? "on" : ""}">${l}</button>`).join("")}</div>`;
    document.querySelectorAll("#view-work > .sub").forEach((x) => x.classList.toggle("active", x.id === "view-" + WORK_SUB[S.work]));
  }
  function setWork(m, rerender = true) {
    if (!WORK_SUB[m]) return;
    S.work = m; localStorage.setItem(LS_WORK, m);
    if (m === "kanban" || m === "list") localStorage.setItem(LS_BMODE, m);
    renderWorkBar();
    if (rerender) { if (m === "kanban" || m === "list") renderBoard(); window.scrollTo({ top: 0 }); }
  }
  function renderRoad() {
    const today = todayStr(), nm = S.team.milestones.slice().sort((a, b) => a.date.localeCompare(b.date)).find((m) => m.date >= today);
    $("#view-road").innerHTML = roadmap(visibleTasks(), today, nm);
  }
  function renderBoard() {
    const ts = visibleTasks().sort(sortTasks);
    if (S.work === "list") { $("#view-board").innerHTML = boardBar() + renderBoardList(ts); return; }
    $("#view-board").innerHTML = boardBar() + `<div class="board">${STATUSES.map(([s, label]) => {
      const list = ts.filter((t) => t.status === s);
      return `<div class="col st-${s}" data-status="${s}"><h3><span class="sdot"></span>${label}<span class="n">${list.length}</span></h3>${list.map((t) => taskCard(t, { drag: true })).join("") || `<div class="ph">${token() || canMove() ? "Kéo thẻ vào đây" : "Trống"}</div>`}</div>`;
    }).join("")}</div>
    ${token() || canMove() ? "" : '<p class="hint">Muốn kéo thả để đổi trạng thái thì kết nối GitHub ở góc dưới thanh bên.</p>'}`;
    $("#view-board").querySelectorAll(".task").forEach((el) => el.addEventListener("dragstart", (e) => e.dataTransfer.setData("text/plain", el.dataset.task)));
    $("#view-board").querySelectorAll(".col").forEach((col) => {
      col.addEventListener("dragover", (e) => { e.preventDefault(); col.classList.add("drop"); });
      col.addEventListener("dragleave", () => col.classList.remove("drop"));
      col.addEventListener("drop", (e) => {
        e.preventDefault(); col.classList.remove("drop");
        const id = e.dataTransfer.getData("text/plain"), st = col.dataset.status;
        const t = S.tasks.find((x) => x.id === id);
        if (!t || t.status === st) return;
        if (canMove()) setStatus(id, st);
        else if (token()) saveTask({ ...t, status: st, progress: st === "done" ? 100 : t.progress }, `${id}: ${STATUS_LABEL[t.status]} → ${STATUS_LABEL[st]}`);
        else toast("Web chưa cấu hình trạm lưu trạng thái.", 4000);
      });
    });
  }

  // ---------- people ----------
  function renderPeople() {
    $("#view-people").innerHTML = `<div class="grid g3">${visibleMembers().map((m) => {
      const mine = S.tasks.filter((t) => t.owner === m.id).sort(sortTasks);
      const open = mine.filter((t) => t.status !== "done"), done = mine.length - open.length;
      const logs = S.log.filter((l) => l.member === m.id).sort((a, b) => b.date.localeCompare(a.date)).slice(0, 3);
      const n = (s) => mine.filter((t) => t.status === s).length;
      return `<div class="card person">
        <div class="mem-h">${ring(mine.length ? (done / mine.length) * 100 : 0, m.color, `${mine.length ? Math.round((done / mine.length) * 100) : 0}%`, { ink: tok("neutral-ink"), fs: 9 })}
          <div><div class="nm">${esc(m.name)}</div><div class="rl">${esc(m.role || "")}</div>${m.github ? `<a class="hint" href="https://github.com/${esc(m.github)}" target="_blank" rel="noopener">@${esc(m.github)}</a>` : ""}</div></div>
        <div class="pstats"><div><b>${done}</b><span>Xong</span></div><div><b>${n("doing") + n("review") + n("blocked")}</b><span>Đang làm</span></div><div><b>${n("todo")}</b><span>Cần làm</span></div></div>
        <div class="sub-h">Việc đang mở</div>
        <div>${open.map((t) => taskCard(t, { status: true })).join("") || '<div class="empty">Không còn task mở.</div>'}</div>
        <div class="sub-h">Cập nhật gần nhất</div>
        <div class="feed">${logs.map((l) => `<div class="item"><div><div class="when">${rel(l.date)}${l.task ? ` · <span class="id">${esc(l.task)}</span>` : ""}</div><div class="txt">${linkify(l.text)}</div></div></div>`).join("") || '<div class="empty">Chưa có.</div>'}</div>
      </div>`;
    }).join("")}</div>`;
  }

  // ---------- calendar ----------
  function renderTimeline() {
    const today = todayStr(), days = {};
    const add = (d, k, v) => ((days[d] = days[d] || { t: [], m: [] })[k].push(v));
    visibleTasks().filter((t) => t.due).forEach((t) => add(t.due, "t", t));
    S.team.milestones.forEach((m) => add(m.date, "m", m));
    const chip = (t) => `<div class="cchip${t.status === "done" ? " done" : ""}${isLate(t) ? " late" : ""}" data-task="${esc(t.id)}"><span class="sdot" style="--s:${esc(member(t.owner).color)}"></span><span class="tt"><b>${esc(t.id)}</b> ${esc(t.title)}</span></div>`;
    const msChip = (m) => `<div class="mschip">⚑ ${esc(shortMs(m.title))}</div>`;
    const keys = Object.keys(days).sort();
    const firstMonth = today.slice(0, 7), lastMonth = (keys[keys.length - 1] || today).slice(0, 7);
    let months = "", y = +firstMonth.slice(0, 4), mo = +firstMonth.slice(5, 7);
    while (`${y}-${pad(mo)}` <= lastMonth) {
      const key = `${y}-${pad(mo)}`, inMonth = keys.filter((k) => k.startsWith(key));
      if (inMonth.length || key === firstMonth) {
        const lead = (new Date(y, mo - 1, 1).getDay() + 6) % 7, dim = new Date(y, mo, 0).getDate();
        // Build week rows; only weeks with items, today's week and the next one are drawn, gaps fold into one thin row.
        const slots = [...Array(lead).fill(null), ...Array.from({ length: dim }, (_, i) => `${key}-${pad(i + 1)}`)];
        while (slots.length % 7) slots.push(null);
        const soon = addDays(today, 13);
        let cells = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"].map((w) => `<div class="wd">${w}</div>`).join(""), folded = false;
        for (let r = 0; r < slots.length; r += 7) {
          const wk = slots.slice(r, r + 7), real = wk.filter(Boolean);
          const keep = real.some((d) => days[d]) || real.some((d) => d >= today && d <= soon) && real[real.length - 1] >= today;
          if (!keep) { if (!folded) cells += `<div class="gap" title="Các tuần không có hạn">⋯</div>`; folded = true; continue; }
          folded = false;
          wk.forEach((d, i) => {
            if (!d) { cells += `<div class="d out"></div>`; return; }
            const it = days[d] || { t: [], m: [] }, ts = it.t.sort(sortTasks);
            cells += `<div class="d${d < today ? " past" : ""}${d === today ? " today" : ""}${i >= 5 ? " wk" : ""}"><span class="n">${+d.slice(8)}${d === today ? " · hôm nay" : ""}</span>${it.m.map(msChip).join("")}${ts.slice(0, 3).map(chip).join("")}${ts.length > 3 ? `<span class="hint">+${ts.length - 3} task</span>` : ""}</div>`;
          });
        }
        const cnt = inMonth.reduce((a, k) => a + days[k].t.length, 0), mss = inMonth.flatMap((k) => days[k].m.map((m) => shortMs(m.title)));
        months += `<div class="month"><h2>Tháng ${mo}/${y}<span class="hint">${[cnt ? `${cnt} hạn task` : "", mss.length ? `mốc: ${mss.join(", ")}` : ""].filter(Boolean).map(esc).join("; ")}</span></h2><div class="cal">${cells}</div></div>`;
      }
      if (++mo > 12) { mo = 1; y++; }
    }
    const agenda = keys.filter((d) => d >= addDays(today, -3)).map((d) => `<div class="ag-day${d === today ? " today" : ""}"><div class="dd">${+d.slice(8)}<small>${wd(d)}, th ${+d.slice(5, 7)}</small></div><div class="its">${days[d].m.map(msChip).join("")}${days[d].t.sort(sortTasks).map(chip).join("")}</div></div>`).join("");
    $("#view-timeline").innerHTML = `<div class="cal-wrap">${months}</div><div class="agenda card">${agenda || '<div class="empty">Chưa có hạn nào.</div>'}</div>`;
  }

  // ---------- log ----------
  function feedList(kind) {
    const logs = kind === "commit" ? [] : S.log.filter((l) => !S.filter || l.member === S.filter).map((l) => ({ day: l.date, t: l.date + "T99", html: `${avatar(l.member)}<div><b>${esc(member(l.member).name)}</b>${l.task ? ` <span class="id">${esc(l.task)}</span>` : ""}<div class="txt">${linkify(l.text)}</div><div class="when">${rel(l.date)}</div></div>` }));
    const commits = kind === "log" || S.filter ? [] : S.commits.map((c) => {
      const dt = new Date(c.commit.author.date);
      return { day: ymd(dt), t: ymd(dt) + "T" + pad(dt.getHours()) + pad(dt.getMinutes()), html: `<span class="avatar" style="--c:var(--ab-neutral-mute)" title="commit">⎇</span><div><div class="commit">${esc(c.commit.message.split("\n")[0])}</div><div class="when">${esc(c.commit.author.name)}, ${pad(dt.getHours())}:${pad(dt.getMinutes())} ${rel(ymd(dt))} · <a href="${esc(c.html_url)}" target="_blank" rel="noopener">${esc(c.sha.slice(0, 7))}</a></div></div>` };
    });
    const ticks = kind === "commit" ? [] : S.tickLog.filter((x) => !S.filter || x[2] === S.filter).map(([key, done, by, at, ...extra]) => {
      const dt = new Date(at), [tid, step] = key.split("#"), tk = S.tasks.find((x) => x.id === tid);
      const what = done === 3 ? `sửa <span class="id">${esc(tid)}</span>${extra[0] ? `: ${esc(extra[0])}` : ""}` : done === 2 ? `chuyển <span class="id">${esc(tid)}</span> sang <b>${esc(STATUS_LABEL[extra[0]] || extra[0])}</b>` : `${done ? "tick xong" : "bỏ tick"} ${step !== undefined ? `bước ${+step + 1} của ` : ""}<span class="id">${esc(tid)}</span>`;
      return { day: ymd(dt), t: ymd(dt) + "T" + pad(dt.getHours()) + pad(dt.getMinutes()), html: `${avatar(by)}<div><b>${esc(member(by).name)}</b> ${what}<div class="txt">${esc(tk ? tk.title : "")}${done === 2 && extra[1] ? ` · Lý do: ${esc(extra[1])}` : ""}</div><div class="when">${pad(dt.getHours())}:${pad(dt.getMinutes())} ${rel(ymd(dt))}</div></div>` };
    });
    return [...logs, ...commits, ...ticks].sort((a, b) => b.t.localeCompare(a.t));
  }
  const feedItems = (limit) => feedList("all").slice(0, limit).map((i) => `<div class="item">${i.html}</div>`);
  function renderLog() {
    const k = S.logKind || "all", list = feedList(k);
    let out = "", day = "";
    list.forEach((i) => { if (i.day !== day) { day = i.day; out += `<div class="daygrp">${wd(day)} ${fmtFull(day)}<span>${rel(day) !== fmtFull(day) ? rel(day) : ""}</span></div>`; } out += `<div class="item">${i.html}</div>`; });
    $("#view-log").innerHTML = `<div class="card">
      <div class="card-h"><h2>Nhật ký nhóm và commit</h2><div class="seg" role="group">${[["all", "Tất cả"], ["log", "Cập nhật"], ["commit", "Commit"]].map(([v, l]) => `<button data-kind="${v}" class="${v === k ? "on" : ""}">${l}</button>`).join("")}</div></div>
      <div class="feed">${out || '<div class="empty">Chưa có hoạt động.</div>'}</div></div>`;
  }

  function renderChrome() {
    const [name, ...rest] = String(S.team.project || "").split(/\s+[–-]\s+/);
    $("#projectName").textContent = name;
    $("#projectSub").textContent = rest.join(" – ");
    const today = todayStr(), nm = S.team.milestones.slice().sort((a, b) => a.date.localeCompare(b.date)).find((m) => m.date >= today);
    $("#nextMilestone").innerHTML = nm ? `<b>${dayDiff(nm.date, today)}</b><span>ngày tới ${esc(lc1(shortMs(nm.title)))}</span><small>${fmtFull(nm.date)}</small>` : "";
    $("#filterChips").innerHTML = `<button class="fchip ${S.filter ? "" : "on"}" data-filter="">Cả nhóm</button>` + S.team.members.map((m) => `<button class="fchip ${S.filter === m.id ? "on" : ""}" data-filter="${esc(m.id)}">${avatar(m.id)}${esc(m.name)}</button>`).join("");
    const ci = `<em class="ci" aria-hidden="true">${me() ? esc(member(me()).name.trim().charAt(0).toUpperCase()) : "?"}</em>`;
    $("#btnSettings").innerHTML = ci + (tickProxy() ? `<i class="on"></i><span>${me() ? esc(member(me()).name) : "Chưa chọn tên"}<small>${me() ? "Sửa trực tiếp, không cần token" : "Bấm để chọn bạn là ai"}</small></span>`
      : token() ? `<i class="on"></i><span>Đã kết nối GitHub<small>${me() ? esc(member(me()).name) : "chưa chọn tên"}</small></span>` : `<i></i><span>Chỉ xem<small>Bấm để kết nối GitHub</small></span>`);
    $("#btnSettings").setAttribute("aria-label", me() ? "Đang dùng với tên " + member(me()).name : "Chọn tên của bạn");
    $("#btnSettings").classList.toggle("on-ci", !!me());
    $("#repoLink").innerHTML = repo() ? `<a href="https://github.com/${esc(repo())}" target="_blank" rel="noopener">${esc(repo())}</a>` : "";
  }
  function renderAll() {
    renderChrome();
    renderOverview(); renderWorkBar(); renderBoard(); renderRoad(); renderPeople(); renderTimeline(); renderLog();
  }

  // ---------- modal / forms ----------
  const modal = $("#modal");
  const openModal = (html) => { $("#modalBox").innerHTML = html; modal.classList.remove("hidden"); };
  const closeModal = () => modal.classList.add("hidden");
  modal.addEventListener("click", (e) => { if (e.target === modal || e.target.dataset.close !== undefined) closeModal(); });
  document.addEventListener("keydown", (e) => e.key === "Escape" && closeModal());
  function toast(msg, ms = 2600) { const t = $("#toast"); t.textContent = msg; t.classList.remove("hidden"); clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.add("hidden"), ms); }
  const memberOptions = (sel) => S.team.members.map((m) => `<option value="${esc(m.id)}" ${m.id === sel ? "selected" : ""}>${esc(m.name)}</option>`).join("");

  // Ô "Đánh dấu hoàn thành" trong hộp task; vẽ lại sau mỗi lần tick, không đụng tới các ô đang gõ dở.
  function syncTickBox() {
    const box = $("#tickBox"); if (!box) return;
    const t = S.tasks.find((x) => x.id === box.dataset.tid); if (!t) return;
    const e = t._tick && (t._tick.st ? { done: t._tick.st.status === "done", by: t._tick.st.by, at: t._tick.st.at } : t._tick.task), done = t.status === "done";
    box.innerHTML = `${tickBtn(t)}<div><b>${done ? "Đã hoàn thành" : "Chưa hoàn thành"}</b><div class="hint">${done && e && e.done ? `Tick bởi ${esc(member(e.by).name)} lúc ${esc(tickWhen(e.at))}` : done ? "Đánh dấu trong dữ liệu task" : tickProxy() ? "Bấm ô vuông để tick xong, mọi người thấy ngay khi tải lại" : "Chưa cấu hình trạm lưu tick"}${tickProxy() ? ` · <a href="#" data-who>${me() ? "tick với tên " + esc(tickWho()) + " (đổi)" : "chọn tên"}</a>` : ""}</div></div>${canMove() ? `<label class="mvl">Chuyển cột${moveSel(t, true)}</label>` : ""}`;
    if (t.checklist && t.checklist.length) {
      t.checklist.forEach((c, i) => { const b = $(`#modalBox input[data-ci="${i}"]`); if (b) b.checked = !!c.done; });
      const h = $("#modalBox .checklist .hint b"); if (h) h.textContent = `Các bước (${t.checklist.filter((c) => c.done).length}/${t.checklist.length})`;
    }
  }

  function taskForm(t) {
    const isNew = !t;
    t = t || { id: nextId(), title: "", description: "", owner: me() || S.team.members[0].id, status: "todo", priority: "medium", due: "", progress: 0, tags: [], depends_on: [] };
    const logs = S.log.filter((l) => l.task === t.id).sort((a, b) => b.date.localeCompare(a.date));
    const cl = (t.checklist || []).map((c) => ({ ...c }));
    openModal(`<h2>${isNew ? "Task mới" : esc(t.id)}</h2>
      <form class="form" id="taskForm">
        <label class="full">Tiêu đề<input name="title" required value="${esc(t.title)}"></label>
        <label class="full">Mô tả / tiêu chí xong<textarea name="description" rows="4">${esc(t.description)}</textarea></label>
        ${isNew ? "" : `<div class="full tickbox" id="tickBox" data-tid="${esc(t.id)}"></div>`}
        ${cl.length ? `<div class="full checklist"><div class="hint"><b>Các bước (${cl.filter((c) => c.done).length}/${cl.length})</b>${tickProxy() || token() ? " · tick là lưu ngay" : " · kết nối GitHub (nút Chỉ xem ở thanh bên) để tick"}</div>${cl.map((c, i) => `<label class="ck"><input type="checkbox" data-ci="${i}" ${c.done ? "checked" : ""} ${tickProxy() || token() ? "" : "disabled"}><span>${i + 1}. ${linkify(c.text)}</span></label>`).join("")}</div>` : ""}
        <label>Người phụ trách<select name="owner">${memberOptions(t.owner)}</select></label>
        <label>Trạng thái<select name="status" ${canMove() ? 'disabled title="Đổi ở ô Chuyển cột phía trên"' : ""}>${STATUSES.map(([s, l]) => `<option value="${s}" ${s === t.status ? "selected" : ""}>${l}</option>`).join("")}</select></label>
        <label>Ưu tiên<select name="priority">${Object.entries(PRIO_LABEL).map(([k, l]) => `<option value="${k}" ${k === t.priority ? "selected" : ""}>${l}</option>`).join("")}</select></label>
        <label>Hạn<input type="date" name="due" value="${esc(t.due)}"></label>
        <label>Tiến độ (%)<input type="number" min="0" max="100" step="5" name="progress" value="${+t.progress || 0}"></label>
        <label>Phụ thuộc (ID, cách nhau dấu phẩy)<input name="depends_on" value="${esc((t.depends_on || []).join(", "))}"></label>
        <label class="full">Tags (cách nhau dấu phẩy)<input name="tags" value="${esc((t.tags || []).join(", "))}"></label>
      </form>
      ${logs.length ? `<h2 style="margin-top:14px">Cập nhật của task</h2><div class="feed">${logs.map((l) => `<div class="item">${avatar(l.member)}<div>${esc(l.text)}<div class="when">${fmtFull(l.date)}</div></div></div>`).join("")}</div>` : ""}
      ${canEdit() ? (tickProxy() ? `<p class="hint">Lưu là cả nhóm thấy ngay, không cần token GitHub${me() ? ` · lưu với tên <b>${esc(tickWho())}</b>` : ""}.</p>` : "") : `<p class="hint">Chế độ chỉ xem. Nhờ AI agent sửa <code>data/tasks.json</code>.</p>`}
      <div class="row">${!isNew && canEdit() ? `<button class="danger" id="btnDel">Xoá</button><span style="flex:1"></span>` : ""}<button data-close>Đóng</button>${canEdit() ? `<button class="primary" id="btnSave">Lưu</button>` : ""}</div>`);
    const save = $("#btnSave");
    if (save) save.onclick = () => {
      const f = Object.fromEntries(new FormData($("#taskForm")));
      if (!f.title.trim()) return toast("Thiếu tiêu đề");
      const list = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);
      const nt = { ...t, ...f, title: f.title.trim(), progress: Math.max(0, Math.min(100, +f.progress || 0)), tags: list(f.tags), depends_on: list(f.depends_on) };
      if (cl.length) nt.checklist = cl;
      if (nt.status === "done") nt.progress = 100;
      const msg = isNew ? `${nt.id}: tạo task "${nt.title}"` : `${nt.id}: cập nhật`;
      if (tickProxy()) {
        const go = async () => { if (await needStation(go)) { closeModal(); saveViaStation(nt, isNew, t); } };
        return go();
      }
      saveTask(nt, msg);
      closeModal();
    };
    if (!isNew) syncTickBox();
    $("#modalBox").querySelectorAll("input[data-ci]").forEach((box) => box.addEventListener("change", () => {
      if (tickProxy()) { box.checked = !box.checked; return toggleTick(`${t.id}#${box.dataset.ci}`, !box.checked); }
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
      if (tickProxy()) {
        const go = async () => {
          if (!(await needStation(go))) return;
          closeModal();
          try { await stationTask(t, "xoá task", { deleted: true }); toast(`Đã xoá ${t.id}`); } catch (e) { toast(e.message, 6000); }
        };
        return go();
      }
      closeModal();
      try {
        await commitTasks((arr) => arr.filter((x) => x.id !== t.id), `${t.id}: xoá task (web)`);
        renderAll(); toast("Đã xoá");
      } catch (e) { toast(e.message, 5000); }
    };
  }

  // Tóm tắt ngắn những gì đổi, hiện trong Nhật ký (vd "tiến độ 40% → 60%, hạn 22/12").
  const FIELD_LABEL = { title: "tiêu đề", description: "mô tả", owner: "người phụ trách", priority: "ưu tiên", due: "hạn", progress: "tiến độ", tags: "tags", depends_on: "phụ thuộc", checklist: "checklist" };
  function editSummary(nt, old) {
    if (!old) return `tạo task "${nt.title}"`;
    const parts = EDIT_FIELDS.filter((k) => k in nt && !same(nt[k], old[k])).map((k) =>
      k === "progress" ? `tiến độ ${+old.progress || 0}% → ${nt.progress}%` : k === "due" ? `hạn ${nt.due ? fmtFull(nt.due) : "bỏ"}` : k === "owner" ? `giao ${member(nt.owner).name}` : FIELD_LABEL[k]);
    return parts.join(", ");
  }
  async function saveViaStation(nt, isNew, old) {
    nt = unTick(nt);
    try {
      const r = await stationTask(nt, editSummary(nt, isNew ? null : old), { create: isNew });
      toast(r ? (isNew ? `Đã tạo ${nt.id}` : `Đã lưu ${nt.id}`) : "Không có gì thay đổi", 2200);
    } catch (e) { toast(e.message, 6000); }
  }

  async function saveTask(nt, msg, quiet) {
    nt = unTick(nt);
    nt.updated = todayStr();
    const idx = S.tasks.findIndex((x) => x.id === nt.id);
    const prev = S.tasks.slice();
    if (idx >= 0) S.tasks[idx] = nt; else S.tasks.push(nt);
    renderAll();
    try {
      await commitTasks((arr) => {
        const i = arr.findIndex((x) => x.id === nt.id);
        if (i >= 0) arr[i] = nt; else arr.push(nt);
        return arr;
      }, `${msg} (web${me() ? ", " + member(me()).name : ""})`);
      renderAll(); if (!quiet) toast("Đã lưu lên GitHub");
    } catch (e) { S.tasks = prev; renderAll(); toast(e.message, 5000); }
  }

  function logForm() {
    if (!canEdit()) return toast("Web chưa cấu hình trạm lưu (assistant.proxy trong data/team.json).", 5000);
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
      if (tickProxy()) {
        if (!me()) localStorage.setItem(LS_ME, f.member);
        try { await stationLog(entry); toast("Đã đăng cập nhật"); } catch (e) { toast(e.message, 6000); }
        return;
      }
      try {
        S.logRaw = await commitJson(FILES.log, (arr) => [entry, ...arr], `log: ${member(f.member).name}${f.task ? " · " + f.task : ""} (web)`);
        refresh(); toast("Đã đăng cập nhật");
      } catch (e) { toast(e.message, 5000); }
    };
  }

  function settingsForm(note) {
    openModal(`<h2>${tickProxy() ? "Bạn là ai?" : "Kết nối GitHub"}</h2>
      ${note ? `<p class="hint"><b>${esc(note)}</b></p>` : ""}
      ${tickProxy() ? `<p class="hint">Tick, chuyển cột, sửa tiến độ/task, tạo task và ghi nhật ký đều lưu qua trạm của nhóm, <b>không cần token GitHub</b>. Chọn tên bên dưới, và nhập khoá nhóm nếu Ben đã bật.
      Token GitHub (tuỳ chọn) chỉ dùng cho nút "Lưu lên web" ở mục Anten thiết kế thực tế.</p>` : ""}
      <p class="hint">Token chỉ lưu trong trình duyệt của bạn (localStorage), không gửi đi đâu ngoài api.github.com.
      Tạo <a href="https://github.com/settings/personal-access-tokens/new" target="_blank">fine-grained token</a>:
      Repository access → chỉ chọn <code>${esc(repo())}</code>; Permissions → <b>Contents: Read and write</b>. Đặt hạn ~4 tháng (hết chung kết).</p>
      <form class="form" id="setForm">
        <label class="full">Personal access token<input name="token" type="password" value="${esc(token())}" placeholder="github_pat_..."></label>
        <label class="full">Tôi là<select name="me"><option value="">—</option>${memberOptions(me())}</select></label>
        ${tickProxy() ? `<label class="full">Khoá nhóm (nếu trạm yêu cầu)<input name="teamkey" type="password" autocomplete="off" value="${esc(teamKey())}"></label>` : ""}
      </form>
      <div class="row">${token() ? `<button class="danger" id="btnLogout">Gỡ token</button><span style="flex:1"></span>` : ""}<button data-close>Huỷ</button><button class="primary" id="btnSet">Lưu</button></div>`);
    $("#btnSet").onclick = async () => {
      const f = Object.fromEntries(new FormData($("#setForm")));
      localStorage.setItem(LS_TOKEN, f.token.trim());
      localStorage.setItem(LS_ME, f.me);
      if ("teamkey" in f) { if (f.teamkey.trim()) localStorage.setItem(LS_TEAMKEY, f.teamkey.trim()); else localStorage.removeItem(LS_TEAMKEY); }
      if (f.token.trim()) { try { await gh(""); toast("Đã kết nối"); } catch (e) { toast("Token chưa dùng được: " + e.message, 6000); } }
      else toast(f.me ? `Đã lưu tên ${member(f.me).name}` : "Đã lưu");
      closeModal(); renderAll();
    };
    const lo = $("#btnLogout");
    if (lo) lo.onclick = () => { localStorage.removeItem(LS_TOKEN); closeModal(); renderAll(); toast("Đã gỡ token"); };
  }

  // ---------- events ----------
  const ALIAS = { board: ["work", "kanban"], list: ["work", "list"], roadmap: ["work", "road"], timeline: ["work", "cal"], people: ["work", "people"] };
  function go(view) {
    const b = document.querySelector(`.tabs button[data-view="${view}"]`);
    if (!b) return;
    document.querySelectorAll(".tabs button").forEach((x) => { x.classList.toggle("active", x === b); x.toggleAttribute("aria-current", x === b); });
    document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + view));
    $("#viewTitle").textContent = b.textContent.trim();
    document.title = `${b.textContent.trim()} · AisleBeam5G`;
    $("#filterChips").hidden = !(view === "work" || view === "log"); // lọc theo người chỉ có nghĩa ở Việc và Nhật ký
    S.view = view;
  }
  document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => {
    go(b.dataset.view);
    if (location.hash.slice(1).split("?")[0] !== b.dataset.view) location.hash = b.dataset.view; // giữ "#antenna?real"
    window.scrollTo({ top: 0 });
  }));
  document.addEventListener("click", (e) => {
    const tk = e.target.closest("[data-tick]");
    if (tk) { e.preventDefault(); e.stopPropagation(); toggleTick(tk.dataset.tick, tk.getAttribute("aria-pressed") !== "true"); return; }
    const wh = e.target.closest("[data-who]");
    if (wh) { e.preventDefault(); tickIdentityForm(null); return; }
    if (e.target.closest("[data-mv]")) return;
    const tx = e.target.closest(".feed .txt");
    if (tx && !e.target.closest("a")) { tx.classList.toggle("open"); return; } // nhật ký dài: chạm để mở/thu gọn
    const wk = e.target.closest("[data-work]");
    if (wk) { setWork(wk.dataset.work); return; }
    const g = e.target.closest("[data-goto]");
    if (g) { e.preventDefault(); const b = document.querySelector(`.tabs button[data-view="${g.dataset.goto}"]`); if (b) b.click(); return; }
    const f = e.target.closest("[data-filter]");
    if (f) { S.filter = f.dataset.filter; renderAll(); return; }
    const k = e.target.closest("#view-log [data-kind]");
    if (k) { S.logKind = k.dataset.kind; renderLog(); return; }
    const el = e.target.closest("[data-task]");
    if (el && !modal.contains(el)) { hideTip(); taskForm(S.tasks.find((t) => t.id === el.dataset.task)); }
  });
  document.addEventListener("change", (e) => {
    const sel = e.target.closest && e.target.closest("select[data-mv]");
    if (!sel || !sel.value) return;
    const v = sel.value, cur = sel.classList.contains("cur");
    setStatus(sel.dataset.mv, v);
    if (!cur) sel.value = "";
  });
  // Tooltip for roadmap stops and calendar chips
  const tip = $("#tip");
  const hideTip = () => tip.classList.add("hidden");
  document.addEventListener("mouseover", (e) => {
    const el = e.target.closest(".stop[data-task],.lchip[data-task],.cchip[data-task]");
    if (!el) return hideTip();
    const t = S.tasks.find((x) => x.id === el.dataset.task);
    if (!t) return hideTip();
    tip.innerHTML = `<b>${esc(t.id)} · ${esc(t.title)}</b>${esc(member(t.owner).name)}, <span class="status st-${esc(t.status)}">${STATUS_LABEL[t.status] || ""}</span>${t.due ? `, hạn ${fmtFull(t.due)}` : ""}${t.status !== "done" && +t.progress ? `, ${+t.progress}%` : ""}${isLate(t) ? ` <span class="pill overdue">trễ ${dayDiff(todayStr(), t.due)} ngày</span>` : ""}`;
    tip.classList.remove("hidden");
    const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    let x = r.left + r.width / 2 - w / 2, y = r.bottom + 8;
    if (y + h > innerHeight - 8) y = r.top - h - 8;
    tip.style.left = Math.max(8, Math.min(innerWidth - w - 8, x)) + "px"; tip.style.top = y + "px";
  });
  window.addEventListener("scroll", hideTip, { passive: true });
  // Nút "+" mở menu nhỏ: Cập nhật (nhật ký) / Task mới
  const plusMenu = $("#plusMenu"), plusBtn = $("#btnPlus");
  const plusOpen = (v) => { plusMenu.hidden = !v; plusBtn.setAttribute("aria-expanded", String(v)); };
  plusBtn.addEventListener("click", (e) => { e.stopPropagation(); plusOpen(plusMenu.hidden); });
  document.addEventListener("click", () => plusOpen(false));
  document.addEventListener("keydown", (e) => e.key === "Escape" && plusOpen(false));
  $("#btnNewTask").onclick = () => (canEdit() ? taskForm(null) : toast("Web chưa cấu hình trạm lưu (assistant.proxy trong data/team.json).", 5000));
  $("#btnNewLog").onclick = logForm;
  $("#btnSettings").onclick = () => settingsForm();
  if (location.hash) {
    const h = location.hash.slice(1).split("?")[0], al = ALIAS[h];
    if (al) setWork(al[1], false);
    const b = document.querySelector(`.tabs button[data-view="${al ? al[0] : h}"]`); if (b) b.click();
  }
  go(S.view);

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
    state: () => S, me, token, teamKey, teamKeyForm, member, toast, todayStr, renderAll, settingsForm,
    gh, repo, putFiles, b64enc, b64dec,
    statuses: STATUS_LABEL, prios: PRIO_LABEL,
    canWrite: canEdit, askWho: (then) => tickIdentityForm(then), viaStation: () => !!tickProxy(),
    webQa: () => S.webQa,
    async updateTask(a) {
      if (tickProxy()) {
        if (!me()) throw new Error("Chọn tên của bạn trước (nút góc dưới thanh bên).");
        const cur = S.tasks.find((x) => x.id === a.id);
        if (!cur) throw new Error(`Không thấy ${a.id}`);
        const set = a.set || {}, nt = unTick({ ...cur });
        for (const k of EDIT_FIELDS) if (k in set) nt[k] = set[k];
        if (Array.isArray(a.checklist_add)) nt.checklist = [...(cur.checklist || []).map((c) => ({ ...c })), ...a.checklist_add.map((x) => ({ text: String(x), done: false }))];
        await stationTask(nt, a.summary || "cập nhật (trợ lý)");
        for (const i of Array.isArray(a.checklist_done) ? a.checklist_done : []) if (cur.checklist && cur.checklist[i] && !cur.checklist[i].done) await stationTick(`${a.id}#${i}`, true);
        if (set.status && set.status !== (S.tasks.find((x) => x.id === a.id) || {}).status) await stationStatus(a.id, set.status, set.status === "blocked" ? a.summary || "trợ lý đề xuất" : "");
        return;
      }
      await commitTasks((arr) => {
        const t = arr.find((x) => x.id === a.id);
        if (!t) throw new Error(`Không thấy ${a.id}`);
        patchTask(t, a);
        return arr;
      }, `${a.id}: ${a.summary || "cập nhật"} (trợ lý${who()})`);
      renderAll();
    },
    async addLog(a) {
      const entry = { date: todayStr(), member: a.member, task: a.task || "", text: String(a.text).trim() };
      if (tickProxy()) return stationLog(entry);
      S.logRaw = await commitJson(FILES.log, (arr) => [entry, ...arr], `log: ${member(a.member).name}${entry.task ? " · " + entry.task : ""} (trợ lý)`);
      refresh();
    },
    async createTask(a) {
      let id = "";
      if (tickProxy()) {
        if (!me()) throw new Error("Chọn tên của bạn trước (nút góc dưới thanh bên).");
        const x = a.task || {};
        id = nextId();
        const nt = { id, title: x.title, description: x.description || "", owner: x.owner, status: x.status || "todo", priority: x.priority || "medium", due: x.due || "", progress: x.progress || 0, tags: x.tags || [], depends_on: x.depends_on || [],
          ...(Array.isArray(x.checklist) && x.checklist.length ? { checklist: x.checklist.map((c) => ({ text: String(c.text ?? c), done: !!c.done })) } : {}) };
        await stationTask(nt, `tạo task "${nt.title}" (trợ lý)`, { create: true });
        return id;
      }
      await commitTasks((arr) => {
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
      if (tickProxy()) {
        const j = await tickCall({ op: "qa_add", by: entry.member, date: entry.date, from: entry.from, q: entry.q, a: entry.a, model: entry.model || "" });
        if (!j.ok) throw new Error((j.error && j.error.message) || "Không lưu được hỏi–đáp.");
        S.webQa = [j.entry, ...S.webQa];
        return null; // trợ lý tự gộp với data/qa.json
      }
      return commitJson("data/qa.json", (arr) => [entry, ...(Array.isArray(arr) ? arr : [])].slice(0, 200), `hỏi–đáp: ${entry.q.slice(0, 50)} (trợ lý${who()})`);
    },
  };
  window.ABT_TASKS = () => S.tasks;
  // Mỗi 60 giây (khi tab đang mở) và khi quay lại tab: lấy tick mới của người khác.
  const pollTicks = async () => { if (document.hidden || !S.raw.length || tickBusy.size || !modal.classList.contains("hidden")) return; if (await loadTicks()) refresh(); };
  setInterval(pollTicks, 60000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) pollTicks(); });
  load().catch((e) => { $("#view-overview").innerHTML = `<div class="card">Không tải được dữ liệu: ${esc(e.message)}</div>`; });
})();
