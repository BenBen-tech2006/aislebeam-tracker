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
 * Tuỳ chọn nhưng nên bật: thêm Script Property TEAM_CODE = <mã nhóm> → chỉ ai nhập đúng mã (web hỏi 1 lần) mới tick được.
 * Đổi cột Kanban từ web (op status_set): lưu "st:T-001" = {s: trạng thái mới, b: trạng thái trong data/tasks.json lúc đổi,
 * by, at, r, n: lý do nếu chuyển sang Bị chặn}. Web phủ lên tasks.json; scripts/pull_web_state.py ghi vào repo.
 * Đọc trạng thái thì không cần mã. Không cần khoá gì khác, không tốn token Claude/Gemini.
 */
const GEM = 'https://generativelanguage.googleapis.com/v1beta';
const MAX_PER_DAY = 500;            // trần lượt hỏi/ngày cho cả nhóm, chặn người lạ xài hết hạn mức free
const MAX_BODY = 600000;            // ký tự, đủ cho ngữ cảnh dự án + hội thoại dài
const MODEL_RE = /^(gemini|gemma)-[a-z0-9.\-]+$/;
const MAX_TICKS_PER_DAY = 3000;     // trần lượt ghi tick/ngày (chống người lạ spam)
const TICK_KEY_RE = /^T-\d{3,5}(#\d{1,3})?$/;
const TICK_BY_RE = /^[a-z0-9_]{1,24}$/;
const TICK_LOG_MAX = 40;
const STATUS_SET = { todo: 1, doing: 1, review: 1, blocked: 1, done: 1 };
const TASK_KEY_RE = /^T-\d{3,5}$/;
const NOTE_MAX = 200;            // số sự kiện tick giữ lại để hiện ở Nhật ký

function doPost(e) {
  try {
    const req = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (req.app !== 'aislebeam-tracker') return out_({ error: { code: 403, message: 'Không đúng ứng dụng.' } });
    if (req.op === 'ticks_get') return ticksGet_();
    if (req.op === 'ticks_set') return ticksSet_(req);
    if (req.op === 'status_set') return statusSet_(req);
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
  const all = PropertiesService.getScriptProperties().getProperties(), ticks = {}, status = {};
  Object.keys(all).forEach(function (k) {
    if (k.indexOf('tick:') === 0) { const e = parseTick_(all[k]); if (e) ticks[k.slice(5)] = e; }
    else if (k.indexOf('st:') === 0) { const s = parseStatus_(all[k]); if (s) status[k.slice(3)] = s; }
  });
  let log = [];
  try { log = JSON.parse(all.tick_log || '[]'); } catch (_) {}
  return out_({ ok: true, ticks: ticks, status: status, log: log, locked: !!all.TEAM_CODE });
}

function ticksSet_(req) {
  const p = PropertiesService.getScriptProperties();
  const key = String(req.key || ''), by = String(req.by || '');
  if (!TICK_KEY_RE.test(key)) return out_({ error: { code: 400, message: 'Khoá task không hợp lệ.' } });
  if (!TICK_BY_RE.test(by)) return out_({ error: { code: 400, message: 'Chưa chọn bạn là ai.' } });
  if (typeof req.done !== 'boolean') return out_({ error: { code: 400, message: 'Thiếu trạng thái tick.' } });
  const team = p.getProperty('TEAM_CODE');
  if (team && String(req.code || '') !== team) return out_({ error: { code: 401, message: 'Sai hoặc thiếu mã nhóm.', needCode: true } });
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

// Đổi trạng thái (cột Kanban) của một task. Cùng cơ chế rev/mã nhóm/khoá như tick.
function statusSet_(req) {
  const p = PropertiesService.getScriptProperties();
  const key = String(req.key || ''), by = String(req.by || ''), st = String(req.status || ''), base = String(req.base || '');
  const note = String(req.note || '').replace(/[\r\n]+/g, ' ').slice(0, NOTE_MAX);
  if (!TASK_KEY_RE.test(key)) return out_({ error: { code: 400, message: 'Khoá task không hợp lệ.' } });
  if (!TICK_BY_RE.test(by)) return out_({ error: { code: 400, message: 'Chưa chọn bạn là ai.' } });
  if (!STATUS_SET[st] || (base && !STATUS_SET[base])) return out_({ error: { code: 400, message: 'Trạng thái không hợp lệ.' } });
  if (st === 'blocked' && !note) return out_({ error: { code: 400, message: 'Chuyển sang Bị chặn cần ghi lý do.' } });
  const team = p.getProperty('TEAM_CODE');
  if (team && String(req.code || '') !== team) return out_({ error: { code: 401, message: 'Sai hoặc thiếu mã nhóm.', needCode: true } });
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
