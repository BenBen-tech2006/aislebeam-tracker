/**
 * Trạm trợ lý AisleBeam – Google Apps Script giữ khoá Gemini chung của nhóm.
 * Web tracker (tab 🤖 Trợ lý) gửi câu hỏi tới đây; trạm thêm khoá rồi gọi Gemini API.
 * Khoá KHÔNG nằm trong repo public: chỉ nằm trong Script Properties của project Apps Script này.
 *
 * Cài một lần (Ben):
 *  1. https://script.google.com → New project → dán toàn bộ file này vào Code.gs → Save.
 *  2. Project Settings (bánh răng) → Script Properties → Add: GEMINI_API_KEY = <khoá AIza... từ aistudio.google.com/apikey>.
 *  3. Deploy → New deployment → Web app: Execute as "Me", Who has access "Anyone" → Deploy → cho phép quyền.
 *  4. Chép Web app URL (…/exec) vào data/team.json → "assistant": { "proxy": "<URL>" }.
 * Sửa code sau này: Deploy → Manage deployments → Edit → Version: New version (giữ nguyên URL).
 *
 * Tick hoàn thành task trên web (op ticks_get / ticks_set): trạng thái tick lưu trong Script Properties
 * (khoá "tick:T-001" hoặc "tick:T-015#3" cho bước checklist), không đụng tới data/tasks.json.
 * Khoá nhóm (tuỳ chọn, từ 14/12): nếu Script Properties có TEAM_KEY thì mọi thao tác GHI (tick, đổi cột, sửa task,
 * nhật ký, hỏi–đáp) và mọi câu hỏi Gemini phải gửi kèm team_key đúng; chỉ ticks_get (đọc) vẫn mở cho scripts/pull_web_state.py.
 * Chưa đặt TEAM_KEY thì trạm chạy như cũ (không cần khoá). Tạo khoá: chạy hàm taoKhoaNhom() một lần trong trình sửa.
 * Đây chỉ là rào chắn thấp: khoá nằm trong trình duyệt của thành viên và trong link ?k=, ai có link đó đều ghi được.
 * Bảo vệ khác: chỉ nhận tên thành viên trong MEMBERS, khoá task hợp lệ, trạng thái hợp lệ, độ dài ghi chú,
 * khoá rev chống ghi đè và trần lượt ghi mỗi ngày.
 * Đổi cột Kanban từ web (op status_set): lưu "st:T-001" = {s: trạng thái mới, b: trạng thái trong data/tasks.json lúc đổi,
 * by, at, r, n: lý do nếu chuyển sang Bị chặn}. Web phủ lên tasks.json; scripts/pull_web_state.py ghi vào repo.
 * Sửa task từ web (op task_set): lưu "ed:T-004" = {f: các trường đã sửa (tiến độ, hạn, tiêu đề...), b: giá trị trong
 * data/tasks.json lúc sửa, c: 1 nếu là task mới, x: 1 nếu xoá, by, at, r}. Web phủ lên tasks.json giống trạng thái.
 * Ghi nhật ký (op log_add) và lưu hỏi–đáp (op qa_add): mỗi mục một khoá "lg:..." / "qa:...", tự dọn mục cũ khi quá trần.
 * Sửa dòng linh kiện ở tab Ngân sách (op budget_set): lưu "bg:<id dòng>" = {s: mục, f: dòng, b: dòng trong budget.json lúc sửa, c: mới, x: xoá, by, at, r}.
 * Không ai phải tạo token GitHub. Khoá Gemini vẫn chỉ nằm trong Script Properties.
 */
const GEM = 'https://generativelanguage.googleapis.com/v1beta';
const MAX_PER_DAY = 500;            // trần lượt hỏi/ngày cho cả nhóm, chặn người lạ xài hết hạn mức free
const MAX_BODY = 600000;            // ký tự, đủ cho ngữ cảnh dự án + hội thoại dài
const MODEL_RE = /^(gemini|gemma)-[a-z0-9.\-]+$/;
const MAX_TICKS_PER_DAY = 1000;     // trần lượt ghi tick/đổi cột mỗi ngày (chống người lạ spam)
const MEMBERS = ['ben', 'tv2', 'tv3']; // id thành viên (data/team.json); thêm người mới thì thêm id vào đây rồi Deploy → New version
const TICK_KEY_RE = /^T-\d{3,5}(#\d{1,3})?$/;
const TICK_BY_RE = /^[a-z0-9_]{1,24}$/;
const TICK_LOG_MAX = 40;
const STATUS_SET = { todo: 1, doing: 1, review: 1, blocked: 1, done: 1 };
const TASK_KEY_RE = /^T-\d{3,5}$/;
const NOTE_MAX = 200;            // độ dài tối đa lý do Bị chặn
const PRIO_SET = { high: 1, medium: 1, low: 1 };
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const PROP_MAX = 8500;           // Script Property tối đa ~9 KB mỗi giá trị
const LOG_KEEP = 150;            // số mục nhật ký web giữ ở trạm (repo đã có bản sync 3 giờ/lần)
const QA_KEEP = 25;              // số hỏi–đáp web giữ ở trạm

function doPost(e) {
  try {
    const req = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (req.app !== 'aislebeam-tracker') return out_({ error: { code: 403, message: 'Không đúng ứng dụng.' } });
    if (req.op === 'ticks_get') return ticksGet_();
    const deny = checkTeamKey_(req); // mọi op còn lại (ghi + hỏi Gemini) cần khoá nhóm nếu đã bật TEAM_KEY
    if (deny) return deny;
    if (req.op === 'ticks_set') return ticksSet_(req);
    if (req.op === 'status_set') return statusSet_(req);
    if (req.op === 'task_set') return taskSet_(req);
    if (req.op === 'log_add') return logAdd_(req);
    if (req.op === 'qa_add') return qaAdd_(req);
    if (req.op === 'budget_set') return budgetSet_(req);
    const key = PropertiesService.getScriptProperties().getProperty('GEMINI_API_KEY');
    if (!key) return out_({ error: { code: 500, message: 'Trạm chưa có khoá: thêm GEMINI_API_KEY trong Project Settings → Script Properties.' } });

    if (req.op === 'models') return call_('get', '/models?pageSize=500', null, key);

    if (req.op === 'generate') {
      if (!MODEL_RE.test(String(req.model || ''))) return out_({ error: { code: 400, message: 'Tên model không hợp lệ.' } });
      const body = JSON.stringify(req.body || {});
      if (body.length > MAX_BODY) return out_({ error: { code: 413, message: 'Câu hỏi + hội thoại quá dài, bấm "Cuộc trò chuyện mới".' } });
      if (!count_()) return out_({ error: { code: 429, message: 'Nhóm đã dùng hết ' + MAX_PER_DAY + ' lượt hỏi hôm nay. Mai hỏi tiếp, hoặc nhập khoá Gemini riêng ở ⚙︎ Cài đặt.' } });
      return call_('post', '/models/' + req.model + ':generateContent', body, key);
    }
    return out_({ error: { code: 400, message: 'op không hợp lệ.' } });
  } catch (err) {
    return out_({ error: { code: 500, message: 'Lỗi trạm: ' + err } });
  }
}

// ---------- Tick hoàn thành task ----------
// Mỗi khoá một Script Property "tick:<key>" = {d:1|0, by, at, r}. r = số phiên bản, tăng mỗi lần ghi;
// web gửi rev nó đã thấy, lệch rev (người khác vừa đổi) thì trả conflict thay vì ghi đè.
function ticksGet_() {
  const all = PropertiesService.getScriptProperties().getProperties(), ticks = {}, status = {}, edits = {}, logs = [], qa = [], budget = {};
  Object.keys(all).forEach(function (k) {
    if (k.indexOf('tick:') === 0) { const e = parseTick_(all[k]); if (e) ticks[k.slice(5)] = e; }
    else if (k.indexOf('st:') === 0) { const s = parseStatus_(all[k]); if (s) status[k.slice(3)] = s; }
    else if (k.indexOf('ed:') === 0) { const d = parseEdit_(all[k]); if (d) edits[k.slice(3)] = d; }
    else if (k.indexOf('lg:') === 0) { try { const o = JSON.parse(all[k]); o.id = k.slice(3); logs.push(o); } catch (_) {} }
    else if (k.indexOf('qa:') === 0) { try { const o = JSON.parse(all[k]); o.id = k.slice(3); qa.push(o); } catch (_) {} }
    else if (k.indexOf('bg:') === 0) { const b = parseBudget_(all[k]); if (b) budget[k.slice(3)] = b; }
  });
  logs.sort(function (a, b) { return a.id < b.id ? 1 : -1; });
  qa.sort(function (a, b) { return a.id < b.id ? 1 : -1; });
  let log = [];
  try { log = JSON.parse(all.tick_log || '[]'); } catch (_) {}
  return out_({ ok: true, ticks: ticks, status: status, edits: edits, logs: logs, qa: qa, budget: budget, log: log });
}

function ticksSet_(req) {
  const p = PropertiesService.getScriptProperties();
  const key = String(req.key || ''), by = String(req.by || '');
  if (!TICK_KEY_RE.test(key)) return out_({ error: { code: 400, message: 'Khoá task không hợp lệ.' } });
  if (MEMBERS.indexOf(by) < 0 || !TICK_BY_RE.test(by)) return out_({ error: { code: 400, message: 'Chưa chọn bạn là ai.' } });
  if (typeof req.done !== 'boolean') return out_({ error: { code: 400, message: 'Thiếu trạng thái tick.' } });
  const lock = LockService.getScriptLock();
  lock.waitLock(8000);
  try {
    const cur = parseTick_(p.getProperty('tick:' + key));
    if (cur && cur.done === req.done) return out_({ ok: true, key: key, entry: cur, same: true });
    if ((cur ? cur.rev : 0) !== (Number(req.rev) || 0)) return out_({ ok: false, conflict: true, key: key, entry: cur });
    const day = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyyMMdd');
    const n = p.getProperty('tick_day') === day ? Number(p.getProperty('tick_n') || 0) : 0;
    if (n >= MAX_TICKS_PER_DAY) return out_({ error: { code: 429, message: 'Hôm nay đã ghi quá nhiều lượt tick, thử lại ngày mai.' } });
    const at = new Date().toISOString();
    const entry = { done: req.done, by: by, at: at, rev: (cur ? cur.rev : 0) + 1 };
    let log = [];
    try { log = JSON.parse(p.getProperty('tick_log') || '[]'); } catch (_) {}
    log.unshift([key, req.done ? 1 : 0, by, at]);
    p.setProperties({
      ['tick:' + key]: JSON.stringify({ d: req.done ? 1 : 0, by: by, at: at, r: entry.rev }),
      tick_log: JSON.stringify(log.slice(0, TICK_LOG_MAX)),
      tick_day: day, tick_n: String(n + 1)
    });
    return out_({ ok: true, key: key, entry: entry });
  } finally { lock.releaseLock(); }
}

// Đổi trạng thái (cột Kanban) của một task. Cùng cơ chế rev/khoá như tick.
function statusSet_(req) {
  const p = PropertiesService.getScriptProperties();
  const key = String(req.key || ''), by = String(req.by || ''), st = String(req.status || ''), base = String(req.base || '');
  const note = String(req.note || '').replace(/[\r\n]+/g, ' ').slice(0, NOTE_MAX);
  if (!TASK_KEY_RE.test(key)) return out_({ error: { code: 400, message: 'Khoá task không hợp lệ.' } });
  if (MEMBERS.indexOf(by) < 0 || !TICK_BY_RE.test(by)) return out_({ error: { code: 400, message: 'Chưa chọn bạn là ai.' } });
  if (!STATUS_SET[st] || (base && !STATUS_SET[base])) return out_({ error: { code: 400, message: 'Trạng thái không hợp lệ.' } });
  if (st === 'blocked' && !note) return out_({ error: { code: 400, message: 'Chuyển sang Bị chặn cần ghi lý do.' } });
  const lock = LockService.getScriptLock();
  lock.waitLock(8000);
  try {
    const cur = parseStatus_(p.getProperty('st:' + key));
    if (cur && cur.status === st) return out_({ ok: true, key: key, entry: cur, same: true });
    if ((cur ? cur.rev : 0) !== (Number(req.rev) || 0)) return out_({ ok: false, conflict: true, key: key, entry: cur });
    const day = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyyMMdd');
    const n = p.getProperty('tick_day') === day ? Number(p.getProperty('tick_n') || 0) : 0;
    if (n >= MAX_TICKS_PER_DAY) return out_({ error: { code: 429, message: 'Hôm nay đã ghi quá nhiều lượt, thử lại ngày mai.' } });
    const at = new Date().toISOString();
    const entry = { status: st, base: base, by: by, at: at, rev: (cur ? cur.rev : 0) + 1, note: note };
    let log = [];
    try { log = JSON.parse(p.getProperty('tick_log') || '[]'); } catch (_) {}
    log.unshift([key, 2, by, at, st, note.slice(0, 60)]);
    p.setProperties({
      ['st:' + key]: JSON.stringify({ s: st, b: base, by: by, at: at, r: entry.rev, n: note }),
      tick_log: JSON.stringify(log.slice(0, TICK_LOG_MAX)),
      tick_day: day, tick_n: String(n + 1)
    });
    return out_({ ok: true, key: key, entry: entry });
  } finally { lock.releaseLock(); }
}

// ---------- Sửa task từ web (tiến độ, hạn, tiêu đề, ...), tạo task mới, xoá task ----------
// fields = các trường muốn đặt; base = giá trị các trường đó trong data/tasks.json lúc sửa (để biết repo có bị đổi sau đó không).
// Web gửi gộp mọi trường đã sửa trước đó của cùng task, nên mỗi task chỉ có một khoá "ed:".
function taskSet_(req) {
  const p = PropertiesService.getScriptProperties();
  const key = String(req.key || ''), by = String(req.by || '');
  if (!TASK_KEY_RE.test(key)) return out_({ error: { code: 400, message: 'Khoá task không hợp lệ.' } });
  if (MEMBERS.indexOf(by) < 0 || !TICK_BY_RE.test(by)) return out_({ error: { code: 400, message: 'Chưa chọn bạn là ai.' } });
  const create = !!req.create, del = !!req.deleted;
  const f = cleanFields_(req.fields || {});
  if (f.error) return out_({ error: { code: 400, message: f.error } });
  if (create && (!f.v.title || !f.v.owner)) return out_({ error: { code: 400, message: 'Task mới cần tiêu đề và người phụ trách.' } });
  if (create && req.status && !STATUS_SET[req.status]) return out_({ error: { code: 400, message: 'Trạng thái không hợp lệ.' } });
  const b = {};
  const base = req.base || {};
  Object.keys(f.v).forEach(function (k) { if (k in base) b[k] = base[k]; });
  const lock = LockService.getScriptLock();
  lock.waitLock(8000);
  try {
    const cur = parseEdit_(p.getProperty('ed:' + key));
    if ((cur ? cur.rev : 0) !== (Number(req.rev) || 0)) return out_({ ok: false, conflict: true, key: key, entry: cur });
    const day = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyyMMdd');
    const n = p.getProperty('tick_day') === day ? Number(p.getProperty('tick_n') || 0) : 0;
    if (n >= MAX_TICKS_PER_DAY) return out_({ error: { code: 429, message: 'Hôm nay đã ghi quá nhiều lượt, thử lại ngày mai.' } });
    const at = new Date().toISOString();
    const entry = { fields: f.v, base: b, create: create, status: create ? String(req.status || 'todo') : '', deleted: del, by: by, at: at, rev: (cur ? cur.rev : 0) + 1 };
    const raw = JSON.stringify({ f: entry.fields, b: entry.base, c: create ? 1 : 0, s: entry.status, x: del ? 1 : 0, by: by, at: at, r: entry.rev });
    if (raw.length > PROP_MAX) return out_({ error: { code: 413, message: 'Nội dung task quá dài để lưu trên web (mô tả hoặc checklist). Rút gọn hoặc nhờ AI agent sửa data/tasks.json.' } });
    let log = [];
    try { log = JSON.parse(p.getProperty('tick_log') || '[]'); } catch (_) {}
    log.unshift([key, 3, by, at, String(req.summary || '').slice(0, 80)]);
    p.setProperties({ ['ed:' + key]: raw, tick_log: JSON.stringify(log.slice(0, TICK_LOG_MAX)), tick_day: day, tick_n: String(n + 1) });
    return out_({ ok: true, key: key, entry: entry });
  } finally { lock.releaseLock(); }
}

function strList_(a, max, len) {
  if (!Array.isArray(a) || a.length > max) return null;
  const o = a.map(function (x) { return String(x).trim().slice(0, len); }).filter(function (x) { return x; });
  return o;
}
function cleanFields_(f) {
  const v = {};
  for (const k in f) {
    const x = f[k];
    if (k === 'title') { const t = String(x).trim(); if (!t || t.length > 200) return { error: 'Tiêu đề trống hoặc quá dài.' }; v[k] = t; }
    else if (k === 'description') { const t = String(x); if (t.length > 4000) return { error: 'Mô tả quá dài (tối đa 4000 ký tự).' }; v[k] = t; }
    else if (k === 'owner') { if (MEMBERS.indexOf(String(x)) < 0) return { error: 'Người phụ trách không có trong nhóm.' }; v[k] = String(x); }
    else if (k === 'priority') { if (!PRIO_SET[x]) return { error: 'Ưu tiên không hợp lệ.' }; v[k] = String(x); }
    else if (k === 'due') { const t = String(x || ''); if (t && !DATE_RE.test(t)) return { error: 'Hạn phải dạng YYYY-MM-DD.' }; v[k] = t; }
    else if (k === 'progress') { const n = Number(x); if (!isFinite(n) || n < 0 || n > 100) return { error: 'Tiến độ phải từ 0 đến 100.' }; v[k] = Math.round(n); }
    else if (k === 'tags') { const l = strList_(x, 20, 40); if (!l) return { error: 'Tags không hợp lệ.' }; v[k] = l; }
    else if (k === 'depends_on') { const l = strList_(x, 20, 12); if (!l || l.some(function (d) { return !TASK_KEY_RE.test(d); })) return { error: 'Phụ thuộc phải là ID dạng T-001.' }; v[k] = l; }
    else if (k === 'checklist') {
      if (!Array.isArray(x) || x.length > 60) return { error: 'Checklist không hợp lệ.' };
      const l = x.map(function (c) { return { text: String((c && c.text) || '').trim().slice(0, 300), done: !!(c && c.done) }; });
      if (l.some(function (c) { return !c.text; })) return { error: 'Bước checklist không được trống.' };
      v[k] = l;
    } else return { error: 'Trường "' + k + '" không sửa được từ web.' };
  }
  return { v: v };
}

function parseEdit_(raw) {
  if (!raw) return null;
  try { const o = JSON.parse(raw); return { fields: o.f || {}, base: o.b || {}, create: !!o.c, status: String(o.s || ''), deleted: !!o.x, by: String(o.by || ''), at: String(o.at || ''), rev: Number(o.r) || 0 }; }
  catch (_) { return null; }
}

// ---------- Nhật ký và hỏi–đáp từ web ----------
// Mỗi mục một khoá có dấu thời gian để không ai ghi đè ai; quá trần thì xoá mục cũ nhất (repo đã có bản sync).
function addEntry_(prefix, keep, obj) {
  const p = PropertiesService.getScriptProperties();
  const lock = LockService.getScriptLock();
  lock.waitLock(8000);
  try {
    const day = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyyMMdd');
    const n = p.getProperty('tick_day') === day ? Number(p.getProperty('tick_n') || 0) : 0;
    if (n >= MAX_TICKS_PER_DAY) return out_({ error: { code: 429, message: 'Hôm nay đã ghi quá nhiều lượt, thử lại ngày mai.' } });
    const raw = JSON.stringify(obj);
    if (raw.length > PROP_MAX) return out_({ error: { code: 413, message: 'Nội dung quá dài để lưu trên web.' } });
    const id = new Date().toISOString().replace(/[-:.TZ]/g, '') + Utilities.getUuid().slice(0, 4);
    p.setProperties({ [prefix + id]: raw, tick_day: day, tick_n: String(n + 1) });
    const old = p.getKeys().filter(function (k) { return k.indexOf(prefix) === 0; }).sort();
    old.slice(0, Math.max(0, old.length - keep)).forEach(function (k) { p.deleteProperty(k); });
    obj.id = id;
    return out_({ ok: true, entry: obj });
  } finally { lock.releaseLock(); }
}

function logAdd_(req) {
  const by = String(req.by || ''), task = String(req.task || ''), text = String(req.text || '').trim();
  if (MEMBERS.indexOf(by) < 0) return out_({ error: { code: 400, message: 'Chưa chọn bạn là ai.' } });
  if (task && !TASK_KEY_RE.test(task)) return out_({ error: { code: 400, message: 'Task không hợp lệ.' } });
  if (!text || text.length > 2000) return out_({ error: { code: 400, message: 'Nội dung trống hoặc quá dài (tối đa 2000 ký tự).' } });
  const date = DATE_RE.test(String(req.date || '')) ? String(req.date) : Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyy-MM-dd');
  return addEntry_('lg:', LOG_KEEP, { date: date, member: by, task: task, text: text });
}

function qaAdd_(req) {
  const by = String(req.by || ''), q = String(req.q || '').trim(), a = String(req.a || '').trim();
  if (by && MEMBERS.indexOf(by) < 0) return out_({ error: { code: 400, message: 'Tên thành viên không hợp lệ.' } });
  if (!q || !a) return out_({ error: { code: 400, message: 'Thiếu câu hỏi hoặc câu trả lời.' } });
  const date = DATE_RE.test(String(req.date || '')) ? String(req.date) : Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyy-MM-dd');
  return addEntry_('qa:', QA_KEEP, { date: date, member: by, from: String(req.from || 'web').slice(0, 10), q: q.slice(0, 1500), a: a.slice(0, 6000), model: String(req.model || '').slice(0, 60) });
}

// ---------- Ngân sách (tab Ngân sách): sửa từng dòng linh kiện từ web ----------
// Khoá "bg:<id dòng>" = {s: mục, f: các trường của dòng, b: dòng trong data/budget/budget.json lúc sửa (null nếu dòng mới),
// c: 1 nếu dòng mới, x: 1 nếu xoá, by, at, r}. Web phủ lên budget.json (chỉ khi repo chưa đổi dòng đó sang giá trị khác b);
// scripts/pull_web_state.py ghi vào repo. ticks_get trả thêm "budget".
const BG_ID_RE = /^[a-z]{1,2}-[a-z0-9]{2,18}$/;
const BG_SECTIONS = { butler: 1, mcu: 1, conlai: 1 };
function budgetRow_(f) {
  const str = function (v, n) { return String(v == null ? '' : v).trim().slice(0, n); };
  const num = function (v, max) { const n = Number(v); return isFinite(n) && n >= 0 && n <= max ? n : null; };
  const o = { block: str(f.block, 60), ref: str(f.ref, 60), part: str(f.part, 220), store: str(f.store, 60), url: str(f.url, 400), pkg: str(f.pkg, 60), conf: str(f.conf, 80), note: str(f.note, 500) };
  if (!o.part) return { error: 'Tên linh kiện không được trống.' };
  if (o.url && !/^https?:\/\//i.test(o.url)) return { error: 'Link phải bắt đầu bằng http:// hoặc https://' };
  o.qty = num(f.qty, 100000); o.price = num(f.price, 1e10);
  if (o.qty === null) return { error: 'Số lượng không hợp lệ.' };
  if (o.price === null) return { error: 'Đơn giá không hợp lệ.' };
  if (f.qty3 === null || f.qty3 === undefined || f.qty3 === '') o.qty3 = ''; else { o.qty3 = num(f.qty3, 100000); if (o.qty3 === null) return { error: 'Số lượng 3 node không hợp lệ.' }; }
  o.cur = f.cur === 'USD' ? 'USD' : 'VND';
  o.scale = f.scale === 'fixed' ? 'fixed' : 'node';
  o.tax = f.tax ? 1 : 0;
  return { v: o };
}
function budgetSet_(req) {
  const p = PropertiesService.getScriptProperties();
  const key = String(req.key || ''), by = String(req.by || ''), sec = String(req.section || '');
  if (!BG_ID_RE.test(key)) return out_({ error: { code: 400, message: 'Mã dòng ngân sách không hợp lệ.' } });
  if (MEMBERS.indexOf(by) < 0 || !TICK_BY_RE.test(by)) return out_({ error: { code: 400, message: 'Chưa chọn bạn là ai.' } });
  if (!BG_SECTIONS[sec]) return out_({ error: { code: 400, message: 'Mục ngân sách không hợp lệ.' } });
  const del = !!req.deleted, create = !!req.create;
  const f = del ? { v: {} } : budgetRow_(req.fields || {});
  if (f.error) return out_({ error: { code: 400, message: f.error } });
  let base = null;
  if (!create && req.base) { const b = budgetRow_(req.base); base = b.v || null; }
  const lock = LockService.getScriptLock();
  lock.waitLock(8000);
  try {
    const cur = parseBudget_(p.getProperty('bg:' + key));
    if ((cur ? cur.rev : 0) !== (Number(req.rev) || 0)) return out_({ ok: false, conflict: true, key: key, entry: cur });
    const day = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyyMMdd');
    const n = p.getProperty('tick_day') === day ? Number(p.getProperty('tick_n') || 0) : 0;
    if (n >= MAX_TICKS_PER_DAY) return out_({ error: { code: 429, message: 'Hôm nay đã ghi quá nhiều lượt, thử lại ngày mai.' } });
    const at = new Date().toISOString();
    const entry = { section: sec, fields: f.v, base: base, create: create, deleted: del, by: by, at: at, rev: (cur ? cur.rev : 0) + 1 };
    const raw = JSON.stringify({ s: sec, f: f.v, b: base, c: create ? 1 : 0, x: del ? 1 : 0, by: by, at: at, r: entry.rev });
    if (raw.length > PROP_MAX) return out_({ error: { code: 413, message: 'Dòng quá dài để lưu trên web.' } });
    p.setProperties({ ['bg:' + key]: raw, tick_day: day, tick_n: String(n + 1) });
    return out_({ ok: true, key: key, entry: entry });
  } finally { lock.releaseLock(); }
}
function parseBudget_(raw) {
  if (!raw) return null;
  try { const o = JSON.parse(raw); return { section: String(o.s || ''), fields: o.f || {}, base: o.b || null, create: !!o.c, deleted: !!o.x, by: String(o.by || ''), at: String(o.at || ''), rev: Number(o.r) || 0 }; }
  catch (_) { return null; }
}

function parseStatus_(raw) {
  if (!raw) return null;
  try { const o = JSON.parse(raw); return STATUS_SET[o.s] ? { status: String(o.s), base: String(o.b || ''), by: String(o.by || ''), at: String(o.at || ''), rev: Number(o.r) || 0, note: String(o.n || '') } : null; }
  catch (_) { return null; }
}

function parseTick_(raw) {
  if (!raw) return null;
  try { const o = JSON.parse(raw); return { done: !!o.d, by: String(o.by || ''), at: String(o.at || ''), rev: Number(o.r) || 0 }; }
  catch (_) { return null; }
}

// ---------- Khoá nhóm ----------
// TEAM_KEY trong Script Properties; trống = tắt. So sánh chuỗi đơn giản (đây không phải cơ chế bảo mật mạnh).
function checkTeamKey_(req) {
  const want = PropertiesService.getScriptProperties().getProperty('TEAM_KEY');
  if (!want) return null;
  if (String(req.team_key || '') === want) return null;
  return out_({ error: { code: 401, message: 'Trạm của nhóm cần khoá nhóm. Hỏi Ben khoá rồi nhập ở ô Khoá nhóm (nút góc dưới thanh bên).' } });
}

// Chạy tay một lần trong trình sửa Apps Script (chọn hàm taoKhoaNhom → Run): tạo khoá ngẫu nhiên, lưu vào
// Script Properties TEAM_KEY và in ra log kèm link để gửi riêng cho nhóm. Chạy lại = đổi khoá (link cũ hết tác dụng).
function taoKhoaNhom() {
  const k = Utilities.getUuid().replace(/-/g, '').slice(0, 16);
  PropertiesService.getScriptProperties().setProperty('TEAM_KEY', k);
  Logger.log('TEAM_KEY = ' + k);
  Logger.log('Link gửi riêng cho nhóm: https://benben-tech2006.github.io/aislebeam-tracker/?k=' + k);
}

function doGet() {
  return out_({ ok: true, app: 'aislebeam-tracker', note: 'Trạm trợ lý đang chạy. Web gọi bằng POST.' });
}

function call_(method, path, payload, key) {
  const opt = { method: method, headers: { 'x-goog-api-key': key }, muteHttpExceptions: true };
  if (payload) { opt.contentType = 'application/json'; opt.payload = payload; }
  const r = UrlFetchApp.fetch(GEM + path, opt);
  let data;
  try { data = JSON.parse(r.getContentText()); } catch (_) { data = { error: { message: r.getContentText().slice(0, 300) } }; }
  return out_({ status: r.getResponseCode(), data: data });
}

// Đếm lượt theo ngày (giờ VN); trả false khi vượt trần.
function count_() {
  const lock = LockService.getScriptLock();
  lock.waitLock(5000);
  try {
    const p = PropertiesService.getScriptProperties();
    const day = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyyMMdd');
    const n = p.getProperty('day') === day ? Number(p.getProperty('count') || 0) : 0;
    if (n >= MAX_PER_DAY) return false;
    p.setProperties({ day: day, count: String(n + 1) });
    return true;
  } finally { lock.releaseLock(); }
}

function out_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}
