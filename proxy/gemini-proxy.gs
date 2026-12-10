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
 */
const GEM = 'https://generativelanguage.googleapis.com/v1beta';
const MAX_PER_DAY = 500;            // trần lượt hỏi/ngày cho cả nhóm, chặn người lạ xài hết hạn mức free
const MAX_BODY = 600000;            // ký tự, đủ cho ngữ cảnh dự án + hội thoại dài
const MODEL_RE = /^(gemini|gemma)-[a-z0-9.\-]+$/;

function doPost(e) {
  try {
    const req = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (req.app !== 'aislebeam-tracker') return out_({ error: { code: 403, message: 'Không đúng ứng dụng.' } });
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
