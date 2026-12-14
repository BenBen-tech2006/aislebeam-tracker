/* Tab "Trợ lý": chatbot riêng của dự án AisleBeam5G, chạy bằng Gemini (gói miễn phí của Google AI Studio).
 * Mặc định gọi qua "trạm" Google Apps Script của nhóm (URL ở data/team.json → assistant.proxy); khoá Gemini nằm trong
 * Script Properties của trạm, KHÔNG nằm trong repo, nên thành viên không phải nhập gì. Mã trạm: proxy/gemini-proxy.gs.
 * Tuỳ chọn: ai muốn dùng khoá riêng thì nhập ở ⚙︎ (lưu localStorage, gọi thẳng Gemini, có stream).
 * Ngữ cảnh = data/*.json + antenna.json + AGENTS.md + HUONG_DAN.md + ref/README.md + report v7 (đóng băng mỗi cuộc trò chuyện).
 * Bot có thể đề xuất thay đổi (khối ```action```); chỉ commit khi người dùng bấm "Áp dụng" (dùng token GitHub ở ⚙︎).
 * Cho AI agent (Antigravity): mở ?ask=<câu hỏi>&from=agent#assistant, bấm #ask-send, đợi .msg.bot[data-state="done"];
 * hoặc gọi window.ABT_ASK("câu hỏi") → Promise<{text, actions}>. */

const LS_CONV = "abt_ai_conv", LS_GKEY = "abt_ai_gkey", LS_GMODEL = "abt_ai_gmodel", LS_GMODELS = "abt_ai_gmodels";
const GEM = "https://generativelanguage.googleapis.com/v1beta";
const TASK_FIELDS = ["title", "description", "owner", "status", "priority", "due", "progress", "tags", "depends_on"];
const CONV_TTL_H = 12;

const $ = (q, el = document) => el.querySelector(q);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const gkey = () => localStorage.getItem(LS_GKEY) || "";
const gmodel = () => localStorage.getItem(LS_GMODEL) || "";
const proxyUrl = () => (((window.ABT && window.ABT.state().team) || {}).assistant || {}).proxy || "";
const mode = () => (gkey() ? "key" : proxyUrl() ? "team" : "none");
const modelShort = (m) => String(m || "chưa chọn model").replace(/^models\//, "");
const gmodels = () => { try { return JSON.parse(localStorage.getItem(LS_GMODELS) || "[]"); } catch (_) { return []; } };
const params = new URLSearchParams(location.search);
const FROM_AGENT = /^(agent|antigravity)$/i.test(params.get("from") || "");

let conv = null;        // { started, system:[blocks], info, turns:[], notes:[] }
let busy = false, stream = null, qaList = [], qaFile = [], lastError = null;
// Hỏi–đáp: data/qa.json + mục lưu trên web (ở trạm) chưa được sync về repo.
function mergeQa(file) {
  const web = (window.ABT && window.ABT.webQa ? window.ABT.webQa() : []) || [];
  const have = new Set((file || []).map((x) => x.date + "|" + x.q));
  return [...web.filter((x) => !have.has(x.date + "|" + x.q)).map(({ id, ...x }) => x), ...(file || [])];
}

// ---------- markdown (đủ dùng: tiêu đề, đậm/nghiêng, code, danh sách, bảng, link) ----------
function inline(t) {
  const keep = [];
  const hold = (h) => `\u0000${keep.push(h) - 1}\u0000`;
  t = t.replace(/`([^`]+)`/g, (_, c) => hold(`<code>${esc(c)}</code>`));
  t = t.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, (_, l, u) => hold(`<a href="${esc(u)}" target="_blank" rel="noopener">${esc(l)}</a>`));
  t = t.replace(/https?:\/\/[^\s<>"`]+[^\s<>"`.,;:)]/g, (u) => hold(`<a href="${esc(u)}" target="_blank" rel="noopener">${esc(u)}</a>`));
  t = esc(t)
    .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
    .replace(/(^|[^*\w])\*([^*\s][^*]*?)\*(?!\w)/g, "$1<i>$2</i>")
    .replace(/\b(T-\d{3})\b/g, '<span class="tref" data-task="$1">$1</span>');
  return t.replace(/\u0000(\d+)\u0000/g, (_, i) => keep[+i]);
}
function md(src) {
  const L = src.replace(/\r/g, "").split("\n");
  let h = "", para = [];
  const flush = () => { if (para.length) { h += `<p>${para.map(inline).join("<br>")}</p>`; para = []; } };
  for (let i = 0; i < L.length; i++) {
    const l = L[i];
    if (/^\s*```/.test(l)) {
      flush();
      const code = [];
      for (i++; i < L.length && !/^\s*```/.test(L[i]); i++) code.push(L[i]);
      h += `<pre><code>${esc(code.join("\n"))}</code></pre>`;
    } else if (/^#{1,6}\s/.test(l)) {
      flush();
      const n = l.match(/^#+/)[0].length;
      h += `<h${Math.min(6, n + 3)}>${inline(l.replace(/^#+\s*/, ""))}</h${Math.min(6, n + 3)}>`;
    } else if (/^\s*\|/.test(l) && /^\s*\|?\s*:?-{2,}/.test(L[i + 1] || "")) {
      flush();
      const cells = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
      h += `<div class="tblwrap"><table class="mdt"><thead><tr>${cells(l).map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead><tbody>`;
      for (i += 2; i < L.length && /^\s*\|/.test(L[i]); i++) h += `<tr>${cells(L[i]).map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`;
      h += "</tbody></table></div>"; i--;
    } else if (/^\s*([-*•]|\d+[.)])\s+/.test(l)) {
      flush();
      const ordered = /^\s*\d/.test(l);
      h += ordered ? "<ol>" : "<ul>";
      for (; i < L.length && /^\s*([-*•]|\d+[.)])\s+/.test(L[i]); i++) {
        const ind = L[i].match(/^\s*/)[0].length;
        h += `<li${ind >= 2 ? ' class="sub"' : ""}>${inline(L[i].replace(/^\s*([-*•]|\d+[.)])\s+/, ""))}</li>`;
      }
      h += ordered ? "</ol>" : "</ul>"; i--;
    } else if (/^\s*(---|\*\*\*)\s*$/.test(l)) { flush(); h += "<hr>"; }
    else if (!l.trim()) flush();
    else para.push(l);
  }
  flush();
  return h;
}

// ---------- ngữ cảnh dự án ----------
async function fetchText(path) {
  const r = await fetch(`${path}?t=${Date.now()}`);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.text();
}
function htmlToText(html) {
  const doc = new DOMParser().parseFromString(html, "text/html");
  doc.querySelectorAll("script,style,svg,noscript").forEach((e) => e.remove());
  const out = [], sp = (s) => s.replace(/\s+/g, " ").trim();
  const walk = (n) => {
    if (n.nodeType === 3) { out.push(n.textContent.replace(/\s+/g, " ")); return; }
    if (n.nodeType !== 1) return;
    const tag = n.tagName;
    if (tag === "TR") { out.push("\n| " + [...n.children].map((c) => sp(c.textContent)).join(" | ") + " |"); return; }
    if (/^H[1-6]$/.test(tag)) { out.push(`\n\n${"#".repeat(+tag[1])} ${sp(n.textContent)}\n`); return; }
    if (tag === "IMG") { out.push(`[hình ${n.getAttribute("alt") || n.getAttribute("src")}]`); return; }
    const block = /^(P|DIV|LI|SECTION|TABLE|UL|OL|BR|FIGCAPTION|FIGURE|BLOCKQUOTE|HEADER|FOOTER)$/.test(tag);
    if (block) out.push("\n");
    if (tag === "LI") out.push("- ");
    n.childNodes.forEach(walk);
    if (block) out.push("\n");
  };
  walk(doc.body);
  return out.join("").replace(/[ \t]+\n/g, "\n").replace(/\n[ \t]+/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
}
async function waitData() {
  for (let i = 0; i < 100 && !window.ABT_LOADED; i++) await new Promise((r) => setTimeout(r, 100));
  if (!(window.ABT && window.ABT.state().team)) throw new Error("Chưa tải được dữ liệu tiến độ.");
}

const INSTRUCTIONS = `Bạn là "Trợ lý AisleBeam" – trợ lý riêng của nhóm AisleBeam5G (cuộc thi REV WIC 2026, lab anten và vi ba HAMRT). Người hỏi là một trong ba thành viên, hoặc AI agent (Antigravity) do họ điều khiển. Tài liệu dự án nằm trong <tai_lieu> bên dưới, là bản chụp lúc bắt đầu cuộc trò chuyện.

Cách trả lời:
- Tiếng Việt, giữ thuật ngữ tiếng Anh (S11, beam, SINR, Butler, HPBW…). Đi thẳng vào ý, gọn; dùng bảng khi so sánh số liệu, gạch đầu dòng khi liệt kê bước.
- Dựa vào tài liệu dự án và kiến thức RF/anten/5G chung. Khi nêu số liệu của dự án, ghi nguồn ngắn trong ngoặc, ví dụ (report v7 §3.1), (T-005), (antenna.json B3). Tài liệu không có thì nói rõ là chưa có, không đoán số; gợi ý người nắm việc đó theo phân vai.
- Phân biệt rõ cái đã chốt với cái còn sơ bộ/đề xuất. Spec trong antenna.json do nhóm chốt: không tự đổi target.
- Khi hỏi về cách làm (HFSS, code, firmware), đưa các bước cụ thể dùng được ngay, gắn với thông số của dự án.
- Khi người hỏi là AI agent (dòng đầu tin nhắn ghi "agent"), trả lời dạng thực thi được: file nào, trường nào, giá trị nào, lệnh nào; theo đúng quy trình trong AGENTS.md (pull trước khi sửa, validate, commit, push). Agent có quyền sửa repo trực tiếp nên không cần khối action trừ khi họ nhờ.
- Không bao giờ hỏi, ghi lại hay nhắc tới token GitHub hoặc khoá API của ai.
- Không dùng LaTeX hay ký hiệu $…$ (web không hiển thị được): viết số và đơn vị dạng chữ thường, ví dụ x = 11.35 m, ≤ −13 dB, λ/2.

Đề xuất thay đổi bảng tiến độ:
Khi người hỏi nhờ cập nhật tiến độ (đổi trạng thái/% task, tick checklist, ghi nhật ký, tạo task), viết câu trả lời ngắn rồi đặt ở CUỐI một hoặc nhiều khối đúng định dạng sau, mỗi khối một JSON:
\`\`\`action
{"type":"update_task","id":"T-003","set":{"status":"doing","progress":40},"checklist_done":[0,1],"summary":"doing 40% – xong mô hình phần tử"}
\`\`\`
- update_task: "set" chỉ chứa trường cần đổi trong ${TASK_FIELDS.join(", ")}; "checklist_done" là chỉ số bước (đếm từ 0) vừa xong; "checklist_add" là mảng chuỗi bước mới; "summary" là mô tả ngắn cho commit.
- add_log: {"type":"add_log","member":"tv2","task":"T-003","text":"Đã làm gì · vướng gì · bước tiếp"} ("task" để "" nếu chung).
- create_task: {"type":"create_task","task":{"title":"…","description":"…","owner":"ben","priority":"high","due":"2026-12-20","tags":[],"depends_on":[],"checklist":[{"text":"…","done":false}]}} – không ghi id, web tự cấp.
Quy tắc: owner/member là id (ben, tv2, tv3); ngày YYYY-MM-DD; status ∈ todo|doing|review|blocked|done; priority ∈ high|medium|low. Chỉ đặt done khi người hỏi xác nhận đã xong. Đổi sang blocked thì kèm add_log nêu lý do. Hỏi thông tin thì KHÔNG tạo action. Thiếu thông tin (task nào, bao nhiêu %) thì hỏi lại trước.
Thay đổi chỉ xảy ra khi người dùng bấm "Áp dụng" trên web, nên viết "mình đề xuất…", không viết "đã cập nhật". Tin nhắn có dòng "[Hệ thống: …]" là ghi chú do web chèn vào, cho biết thay đổi nào đã thực sự được áp dụng.`;

async function buildContext() {
  await waitData();
  const S = window.ABT.state();
  const safe = (p) => fetchText(p).catch(() => "");
  const [agents, guide, refReadme, antenna, report, qa] = await Promise.all([
    safe("AGENTS.md"), safe("HUONG_DAN.md"), safe("ref/README.md"), safe("data/antenna/antenna.json"),
    safe("ref/report-v7/report7.html").then((h) => (h ? htmlToText(h) : "")), safe("data/qa.json"),
  ]);
  try { qaFile = JSON.parse(qa || "[]"); } catch (_) { qaFile = []; }
  qaList = mergeQa(qaFile);
  const qaTxt = qaList.slice(0, 20).map((x) => `- [${x.date}, ${x.member || "?"}] H: ${x.q}\n  Đ: ${String(x.a).slice(0, 1200)}`).join("\n");
  const file = (path, body) => (body ? `<file path="${path}">\n${body}\n</file>\n` : "");
  const docs = "<tai_lieu>\n"
    + file("data/team.json", JSON.stringify(S.team, null, 1))
    + file("data/tasks.json", JSON.stringify(S.tasks, null, 1))
    + file("data/log.json (40 dòng mới nhất)", JSON.stringify(S.log.slice(0, 40), null, 1))
    + file("data/antenna/antenna.json", antenna)
    + file("ref/report-v7/report7.html (đã chuyển sang text)", report)
    + file("ref/README.md", refReadme)
    + file("AGENTS.md", agents)
    + file("HUONG_DAN.md", guide)
    + file("data/qa.json (hỏi–đáp đã lưu, mới nhất trước)", qaTxt)
    + "</tai_lieu>";
  const parts = [`${S.tasks.length} task`, `${Math.min(40, S.log.length)} nhật ký`, antenna && "Anten", report && "report v7", agents && "AGENTS.md", guide && "HUONG_DAN.md", qaList.length && `${qaList.length} hỏi–đáp`].filter(Boolean);
  return {
    system: [{ type: "text", text: INSTRUCTIONS }, { type: "text", text: docs }],
    info: `Ngữ cảnh: ${parts.join(" · ")} (~${Math.round(docs.length / 1000)}k ký tự), chụp lúc ${new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}`,
  };
}

// ---------- lưu cuộc trò chuyện ----------
function saveConv() { try { localStorage.setItem(LS_CONV, JSON.stringify(conv)); } catch (_) { /* đầy bộ nhớ → bỏ qua */ } }
function loadConv() {
  try {
    const c = JSON.parse(localStorage.getItem(LS_CONV) || "null");
    if (c && c.system && Date.now() - c.started < CONV_TTL_H * 3600e3) return c;
  } catch (_) { /* hỏng → tạo mới */ }
  return null;
}

// ---------- action ----------
const ACTION_RE = /```action\s*\n([\s\S]*?)```/g;
function splitActions(text) {
  const actions = [];
  let shown = text.replace(ACTION_RE, (_, j) => {
    try { actions.push(JSON.parse(j)); } catch (e) { actions.push({ type: "invalid", raw: j }); }
    return "";
  });
  shown = shown.replace(/```action[\s\S]*$/, ""); // khối đang stream dở
  return { shown: shown.trim(), actions };
}
function checkAction(a) {
  const S = window.ABT.state();
  const ids = new Set(S.tasks.map((t) => t.id)), mem = new Set(S.team.members.map((m) => m.id));
  const st = window.ABT.statuses, pr = window.ABT.prios, DATE = /^\d{4}-\d{2}-\d{2}$/;
  const e = [];
  const checkFields = (s) => {
    if ("status" in s && !st[s.status]) e.push(`status '${s.status}' sai`);
    if ("priority" in s && !pr[s.priority]) e.push(`priority '${s.priority}' sai`);
    if ("owner" in s && !mem.has(s.owner)) e.push(`owner '${s.owner}' không có`);
    if ("progress" in s && !(Number.isFinite(s.progress) && s.progress >= 0 && s.progress <= 100)) e.push("progress phải 0–100");
    if (s.due && !DATE.test(s.due)) e.push("due phải YYYY-MM-DD");
    for (const k of ["tags", "depends_on"]) if (k in s && !Array.isArray(s[k])) e.push(`${k} phải là mảng`);
    (s.depends_on || []).forEach((d) => { if (!ids.has(d)) e.push(`depends_on '${d}' không có`); });
  };
  if (a.type === "update_task") {
    if (!ids.has(a.id)) e.push(`không có task ${a.id}`);
    const s = a.set || {};
    Object.keys(s).forEach((k) => { if (!TASK_FIELDS.includes(k)) e.push(`không sửa được trường '${k}'`); });
    checkFields(s);
    const t = S.tasks.find((x) => x.id === a.id);
    if (a.checklist_done && (!Array.isArray(a.checklist_done) || !t || a.checklist_done.some((i) => !(t.checklist || [])[i]))) e.push("checklist_done chỉ số sai");
    if (a.checklist_add && !Array.isArray(a.checklist_add)) e.push("checklist_add phải là mảng");
    if (!Object.keys(s).length && !a.checklist_done && !a.checklist_add) e.push("không có gì để đổi");
  } else if (a.type === "add_log") {
    if (!mem.has(a.member)) e.push(`member '${a.member}' không có`);
    if (a.task && !ids.has(a.task)) e.push(`không có task ${a.task}`);
    if (!String(a.text || "").trim()) e.push("text rỗng");
  } else if (a.type === "create_task") {
    const t = a.task || {};
    if (!String(t.title || "").trim()) e.push("thiếu title");
    if (!mem.has(t.owner)) e.push(`owner '${t.owner}' không có`);
    checkFields(t);
  } else e.push(a.type === "invalid" ? "JSON lỗi" : `loại '${a.type}' không hỗ trợ`);
  return e;
}
function describeAction(a) {
  const S = window.ABT.state(), A = window.ABT;
  const name = (id) => esc(A.member(id).name);
  if (a.type === "update_task") {
    const t = S.tasks.find((x) => x.id === a.id) || {};
    const s = a.set || {}, ch = [];
    const lab = { status: "Trạng thái", progress: "Tiến độ", priority: "Ưu tiên", due: "Hạn", owner: "Người làm", title: "Tên", description: "Mô tả", tags: "Tag", depends_on: "Phụ thuộc" };
    const val = (k, v) => k === "status" ? A.statuses[v] : k === "priority" ? A.prios[v] : k === "owner" ? A.member(v).name : k === "progress" ? v + "%" : Array.isArray(v) ? v.join(", ") || "—" : String(v || "—");
    for (const k of Object.keys(s)) ch.push(k === "description" ? `${lab[k]}: <i>${esc(String(s[k]).slice(0, 160))}</i>` : `${lab[k] || k}: ${esc(val(k, t[k]))} → <b>${esc(val(k, s[k]))}</b>`);
    if (a.checklist_done) ch.push(`Tick: ${a.checklist_done.map((i) => `<i>${esc(((t.checklist || [])[i] || {}).text || "#" + i)}</i>`).join("; ")}`);
    if (a.checklist_add) ch.push(`Thêm bước: ${a.checklist_add.map((x) => `<i>${esc(x)}</i>`).join("; ")}`);
    return `<b>${esc(a.id)}</b> · ${esc((t.title || "").slice(0, 60))}<br>${ch.join("<br>")}`;
  }
  if (a.type === "add_log") return `<b>Nhật ký</b> · ${name(a.member)}${a.task ? " · " + esc(a.task) : ""}<br>“${esc(a.text)}”`;
  if (a.type === "create_task") {
    const t = a.task || {};
    return `<b>Task mới</b> · ${name(t.owner)}${t.due ? " · hạn " + esc(t.due) : ""} · ${esc(A.prios[t.priority] || "Vừa")}<br>${esc(t.title)}${t.checklist ? `<br><span class="hint">${t.checklist.length} bước checklist</span>` : ""}`;
  }
  return `<code>${esc(a.raw || JSON.stringify(a))}</code>`;
}
function noteFor(a, extra) {
  if (a.type === "update_task") return `${a.id} đã cập nhật (${JSON.stringify({ ...(a.set || {}), ...(a.checklist_done ? { checklist_done: a.checklist_done } : {}) })})`;
  if (a.type === "add_log") return `đã ghi nhật ký cho ${a.member}${a.task ? " · " + a.task : ""}`;
  if (a.type === "create_task") return `đã tạo ${extra}: ${(a.task || {}).title}`;
  return "";
}
async function applyAction(turn, idx) {
  const a = turn.actions[idx];
  const A = window.ABT;
  if (A.viaStation && A.viaStation()) { if (!A.me()) { A.askWho(() => applyAction(turn, idx).then(renderLog)); return false; } }
  else if (!A.token()) { A.settingsForm("Cần token GitHub để áp dụng thay đổi từ trợ lý."); return false; }
  a._state = "busy"; renderLog();
  try {
    let extra = "";
    if (a.type === "update_task") await window.ABT.updateTask(a);
    else if (a.type === "add_log") await window.ABT.addLog(a);
    else if (a.type === "create_task") extra = await window.ABT.createTask(a);
    a._state = "ok"; a._id = extra;
    conv.notes.push(noteFor(a, extra));
    window.ABT.toast(extra ? `Đã tạo ${extra}` : "Đã áp dụng");
    return true;
  } catch (e) {
    a._state = "err"; a._err = e.message;
    return false;
  } finally { saveConv(); renderLog(); }
}

// ---------- gọi Gemini: qua trạm của nhóm hoặc khoá riêng ----------
function gErr(er, status, viaProxy) {
  er = er || {};
  const e = new Error(er.message || `HTTP ${status}`);
  e.status = er.code || status; e.gstatus = er.status || ""; e.proxy = !!viaProxy;
  e.reason = ((er.details || []).find((d) => d.reason) || {}).reason || "";
  return e;
}
async function gfetch(path, opts = {}, k = gkey()) {
  const r = await fetch(GEM + path, { ...opts, headers: { "x-goog-api-key": k, "Content-Type": "application/json" } });
  if (!r.ok) { let j = {}; try { j = await r.json(); } catch (_) { /* không phải JSON */ } throw gErr(j.error, r.status); }
  return r;
}
// Trạm Apps Script: body dạng text/plain (không preflight CORS), trả {status, data} hoặc {error}.
async function proxy(payload, signal) {
  let r;
  const team_key = (window.ABT && window.ABT.teamKey && window.ABT.teamKey()) || ""; // khoá nhóm nếu trạm bật TEAM_KEY
  try { r = await fetch(proxyUrl(), { method: "POST", body: JSON.stringify({ app: "aislebeam-tracker", team_key, ...payload }), redirect: "follow", signal }); }
  catch (e) { if (/abort/i.test(e.name)) throw e; throw gErr({ message: "Không kết nối được trạm trợ lý của nhóm." }, 0, true); }
  let j;
  try { j = await r.json(); } catch (_) { throw gErr({ message: "Trạm trợ lý trả về dữ liệu lạ (có thể chưa triển khai quyền 'Anyone')." }, r.status, true); }
  if (j.error && j.error.code === 401 && window.ABT && window.ABT.teamKeyForm) window.ABT.teamKeyForm(j.error.message);
  if (j.error) throw gErr(j.error, j.error.code || 500, true);
  if (j.status !== 200) throw gErr((j.data || {}).error, j.status, true);
  return j.data;
}
// Xếp hạng model: ưu tiên bản free (Flash, Hydrogen), bỏ model ảnh/âm thanh/embedding, đẩy bản chỉ-trả-phí xuống cuối.
function rankGemini(list) {
  const ver = (id) => parseFloat((id.match(/(\d+(?:\.\d+)?)/) || [0, 0])[1]);
  // Đo thực tế 10/12/2026: gemini-3.8-flash trả lời ~14 s với ngữ cảnh 23k token; gemini-4-hydrogen treo > 2 phút.
  const score = (m) => (m.paid ? -10 : 0) + (/flash/i.test(m.id) && !/lite/i.test(m.id) ? 3 : 0) + (/lite/i.test(m.id) ? 1.5 : 0)
    + (/hydrogen/i.test(m.id) ? 1 : 0) + (/gemma/i.test(m.id) ? -2 : 0) + (/preview|exp|latest/i.test(m.id) ? -0.5 : 0);
  return list.sort((a, b) => score(b) - score(a) || ver(b.id) - ver(a.id) || a.id.localeCompare(b.id));
}
async function listGeminiModels(k) {
  const j = k ? await (await gfetch("/models?pageSize=500", {}, k)).json() : await proxy({ op: "models" });
  const skip = /embed|imagen|image|tts|audio|live|veo|aqa|learnlm|robotics|computer-use|transcri|lyria|genie|banana|antigravity|deep-research|omni|customtools/i;
  const list = (j.models || [])
    .filter((m) => (m.supportedGenerationMethods || []).includes("generateContent") && !skip.test(m.name))
    .map((m) => ({ id: m.name.replace(/^models\//, ""), label: m.displayName || m.name, paid: /carbon|argon|neon|[-.]pro\b|pro-preview/i.test(m.name) }));
  return rankGemini(list);
}
async function ensureModel(force) {
  if (gmodel() && !force) return gmodel();
  const l = await listGeminiModels(mode() === "key" ? gkey() : "");
  localStorage.setItem(LS_GMODELS, JSON.stringify(l));
  if (!l.length) throw gErr({ message: "Không thấy model Gemini nào dùng được." }, 404);
  if (!gmodel() || !l.some((m) => m.id === gmodel())) localStorage.setItem(LS_GMODEL, l[0].id);
  renderModelPill();
  return gmodel();
}
function readChunk(j, acc) {
  if (j.error) throw gErr(j.error, j.error.code || 500);
  const c = (j.candidates || [])[0];
  if (c) {
    for (const p of (c.content && c.content.parts) || []) if (p.text && !p.thought) acc.text += p.text;
    if (c.finishReason) acc.finish = c.finishReason;
  }
  if (j.promptFeedback && j.promptFeedback.blockReason) acc.finish = "BLOCKED";
  if (j.usageMetadata) acc.usage = j.usageMetadata;
  return acc;
}
async function streamGemini(body, onText, signal) {
  const r = await gfetch(`/models/${encodeURIComponent(gmodel())}:streamGenerateContent?alt=sse`, { method: "POST", body: JSON.stringify(body), signal });
  const reader = r.body.getReader(), dec = new TextDecoder(), acc = { text: "", finish: "", usage: null };
  let buf = "";
  const line = (l) => { l = l.trim(); if (l.startsWith("data:")) { readChunk(JSON.parse(l.slice(5)), acc); onText(acc.text); } };
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n")) >= 0) { line(buf.slice(0, i)); buf = buf.slice(i + 1); }
  }
  if (buf) line(buf);
  return acc;
}
function errText(e) {
  const s = e && e.status, m = String((e && e.message) || e);
  if (e && e.proxy && !e.gstatus) return m; // thông báo tiếng Việt do trạm tự viết
  if (e && e.reason === "API_KEY_INVALID" || /API key not valid/i.test(m)) return e && e.proxy ? "Khoá Gemini trong trạm của nhóm không đúng. Báo Ben kiểm tra." : "Khoá Gemini riêng không đúng. Mở ⚙︎ để sửa hoặc gỡ khoá riêng.";
  if (s === 429 && /limit:\s*0\b|limit 0/i.test(m)) return "Model này không có hạn mức miễn phí. Mở ⚙︎ chọn model khác (bản Flash).";
  if (s === 429) return "Hết lượt miễn phí của Gemini (theo phút hoặc theo ngày). Đợi 1 phút rồi gửi lại; hết lượt ngày thì khoảng 15h giờ VN mới reset, hoặc mở ⚙︎ chọn model khác.";
  if (s === 403) return "Tài khoản Google giữ khoá chưa dùng được Gemini API miễn phí (có thể cần xác minh trong AI Studio).";
  if (s === 404) return "Không có model này. Mở ⚙︎ và chọn model khác.";
  if (s === 503 || s === 500) return "Máy chủ Gemini đang quá tải. Thử lại sau ít phút hoặc chọn model khác.";
  if (/Failed to fetch|NetworkError/i.test(m)) return "Không kết nối được máy chủ Gemini (mạng hoặc tường lửa).";
  return m.slice(0, 300);
}
function apiMessages() {
  return conv.turns.map((t) => ({ role: t.role, content: t.role === "user" ? t.sent : (t.raw || "(trống)") }));
}
const kTok = (n) => (n >= 1000 ? (n / 1000).toFixed(1) + "k" : String(n || 0));

async function askGemini(bot, paint) {
  const ctl = new AbortController();
  stream = { abort: () => ctl.abort() };
  setStatus("Đang suy nghĩ…");
  const body = {
    systemInstruction: { parts: conv.system.map((b) => ({ text: b.text })) },
    contents: apiMessages().slice(0, -1).map((m) => ({ role: m.role === "assistant" ? "model" : "user", parts: [{ text: m.content }] })),
    generationConfig: { maxOutputTokens: 16000 },
  };
  const r = bot.via === "key"
    ? await streamGemini(body, (t) => { setStatus("Đang trả lời…"); bot.raw = t; paint(); }, ctl.signal)
    : readChunk(await proxy({ op: "generate", model: bot.model, body }, ctl.signal), { text: "", finish: "", usage: null });
  const u = r.usage || {};
  return {
    raw: r.text,
    usage: { input: u.promptTokenCount || 0, output: (u.candidatesTokenCount || 0) + (u.thoughtsTokenCount || 0) },
    truncated: r.finish === "MAX_TOKENS",
    refused: r.text ? "" : /SAFETY|BLOCKED|RECITATION|PROHIBITED/.test(r.finish) ? "Gemini chặn câu trả lời (bộ lọc an toàn). Thử diễn đạt lại." : "Gemini không trả về nội dung. Thử lại hoặc chọn model khác.",
  };
}

async function send(text) {
  text = String(text || "").trim();
  if (!text || busy) return null;
  if (mode() === "none") { showSettings("Nhóm chưa cài trạm trợ lý (assistant.proxy trong data/team.json). Tạm thời có thể dùng khoá Gemini riêng."); return { error: "Chưa có trạm trợ lý hoặc khoá" }; }
  lastError = null;
  $("#ask-cfg").hidden = true;
  busy = true; setStatus("Đang chuẩn bị ngữ cảnh…");
  try {
    await ensureModel();
    if (!conv) { conv = { started: Date.now(), turns: [], notes: [], ...(await buildContext()) }; renderInfo(); }
  } catch (e) { busy = false; lastError = errText(e); renderLog(); setStatus("Lỗi"); return { error: lastError }; }
  const A = window.ABT, meId = A.me();
  const asker = meId ? `${A.member(meId).name} (${meId})` : "chưa chọn tên";
  const head = FROM_AGENT ? `[Người hỏi: AI agent Antigravity của ${asker} · agent · ${A.todayStr()}]` : `[Người hỏi: ${asker} · ${A.todayStr()}]`;
  const notes = conv.notes.length ? `[Hệ thống: ${conv.notes.join("; ")}]\n` : "";
  const user = { role: "user", text, sent: `${notes}${head}\n${text}` };
  const bot = { role: "assistant", text: "", raw: "", via: mode(), model: gmodel(), state: "streaming", actions: [] };
  conv.turns.push(user, bot);
  conv.notes = [];
  $("#ask-input").value = "";
  renderLog();
  setStatus("Đang gửi…");
  let raf = 0;
  const paint = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; updateBot(bot); }); };
  try {
    const r = await askGemini(bot, paint);
    bot.raw = r.raw; bot.usage = r.usage;
    if (r.refused) { bot.raw = ""; bot.state = "error"; bot.err = r.refused; }
    else {
      if (r.truncated) bot.raw += "\n\n*(Câu trả lời bị cắt vì quá dài. Hỏi tiếp \"viết tiếp\".)*";
      const sp = splitActions(bot.raw);
      bot.text = sp.shown; bot.actions = sp.actions; bot.state = "done";
    }
  } catch (e) {
    const aborted = e && /abort/i.test(e.name || e.message || "");
    if (aborted && bot.raw) { bot.text = splitActions(bot.raw).shown + "\n\n*(đã dừng)*"; bot.actions = []; bot.state = "done"; }
    else { bot.state = "error"; bot.err = aborted ? "Đã dừng." : errText(e); }
  } finally {
    stream = null; busy = false;
    if (raf) cancelAnimationFrame(raf);
    if (bot.state === "error") {
      // lượt lỗi không giữ trong lịch sử; trả câu hỏi về ô nhập để gửi lại
      conv.turns.splice(conv.turns.length - 2, 2);
      $("#ask-input").value = text;
      lastError = bot.err;
    }
    saveConv(); renderLog();
    setStatus(lastError ? "Lỗi" : "Sẵn sàng");
  }
  return lastError ? { error: lastError } : { text: bot.text, actions: bot.actions };
}

// ---------- giao diện ----------
function setStatus(s) {
  const el = $("#ask-status");
  if (el) { el.textContent = s; el.dataset.busy = busy ? "1" : "0"; }
  const b = $("#ask-send"), st = $("#ask-stop");
  if (b) b.disabled = busy;
  if (st) st.hidden = !busy;
}
function renderInfo() { const el = $("#ask-info"); if (el) el.textContent = conv ? conv.info : "Ngữ cảnh sẽ được nạp khi gửi câu hỏi đầu tiên."; }
function botFoot(t) {
  if (t.state !== "done") return "";
  const u = t.usage;
  const use = u ? `${esc(modelShort(t.model))} · vào ${kTok(u.input)} · ra ${kTok(u.output)} · ${t.via === "key" ? "khoá riêng" : "khoá chung"} · miễn phí` : "";
  return `<div class="foot2"><span class="hint">${use}</span><span style="flex:1"></span>
    <button class="sm" data-copy>📋 Chép</button><button class="sm" data-saveqa ${t.saved ? "disabled" : ""}>${t.saved ? "✓ Đã lưu" : "📌 Lưu vào hỏi–đáp"}</button></div>`;
}
function actsHtml(t) {
  if (!t.actions || !t.actions.length) return "";
  const pending = t.actions.filter((a) => !a._state || a._state === "err").filter((a) => !checkAction(a).length).length;
  return `<div class="acts"><div class="acts-h">Đề xuất cập nhật bảng tiến độ</div>${t.actions.map((a, i) => {
    const errs = checkAction(a);
    const st = a._state === "ok" ? `<span class="pill ok">✓ Đã áp dụng${a._id ? " · " + esc(a._id) : ""}</span>`
      : a._state === "busy" ? `<span class="pill">Đang lưu…</span>`
      : a._state === "skip" ? `<span class="pill">Đã bỏ qua</span>`
      : errs.length ? `<span class="pill bad" title="${esc(errs.join("; "))}">Không hợp lệ: ${esc(errs[0])}</span>`
      : `<button class="sm primary" data-apply="${i}">Áp dụng</button><button class="sm" data-skip="${i}">Bỏ qua</button>`;
    return `<div class="act"><div class="act-d">${describeAction(a)}${a._state === "err" ? `<div class="hint" style="color:var(--red)">Lỗi: ${esc(a._err)}</div>` : ""}</div><div class="act-b">${st}</div></div>`;
  }).join("")}${pending > 1 ? `<div class="row" style="margin-top:6px"><button class="sm primary" data-applyall>Áp dụng tất cả (${pending})</button></div>` : ""}</div>`;
}
function botHtml(t, i) {
  const body = t.state === "error" ? `<div class="err">${esc(t.err)}</div>`
    : t.state === "streaming" ? (t.raw ? md(splitActions(t.raw).shown) : `<div class="typing"><i></i><i></i><i></i></div>`)
    : md(t.text);
  return `<div class="msg bot" data-i="${i}" data-state="${t.state}"><div class="body">${body}</div>${t.state === "done" ? actsHtml(t) : ""}${botFoot(t)}</div>`;
}
function updateBot(t) {
  const i = conv.turns.indexOf(t), el = document.querySelector(`.msg.bot[data-i="${i}"]`);
  if (el) { el.outerHTML = botHtml(t, i); scrollEnd(); }
}
function scrollEnd() { const l = $("#ask-log"); if (l && l.scrollHeight - l.scrollTop - l.clientHeight < 240) l.scrollTop = l.scrollHeight; }
function renderLog() {
  const log = $("#ask-log");
  if (!log) return;
  const turns = conv ? conv.turns : [];
  let h = turns.map((t, i) => (t.role === "user" ? `<div class="msg me">${esc(t.text).replace(/\n/g, "<br>")}</div>` : botHtml(t, i))).join("");
  if (lastError) h += `<div class="msg bot" data-state="error"><div class="body"><div class="err">${esc(lastError)}</div></div></div>`;
  if (!turns.length && !lastError) h = `<div class="ask-empty"><div style="font-size:28px">💬</div><b>Hỏi bất cứ gì về dự án</b><div class="hint">Trợ lý đã đọc bảng task, nhật ký, tab Anten, report v7 và hướng dẫn trong repo. Nhờ cập nhật tiến độ thì nó sẽ đề xuất, bạn bấm <b>Áp dụng</b> mới lưu lên GitHub.</div></div>`;
  log.innerHTML = h;
  log.scrollTop = log.scrollHeight;
}
function renderQA() {
  const el = $("#ask-qa");
  if (!el) return;
  el.innerHTML = qaList.length ? qaList.slice(0, 15).map((x) => `<details class="qa"><summary><span class="hint">${esc(x.date.split("-").reverse().slice(0, 2).join("/"))} · ${esc(window.ABT.member(x.member).name)}</span><br>${esc(x.q)}</summary><div class="body">${md(String(x.a))}</div></details>`).join("")
    : `<div class="empty">Chưa có. Bấm 📌 dưới câu trả lời hay để cả nhóm cùng xem.</div>`;
}
const SUGGEST = [
  "Hôm nay ai đang làm gì, task nào sắp trễ hạn?",
  "Spec gain, SLL, HPBW của mảng hiện tại là bao nhiêu, cái nào lý thuyết chưa đạt?",
  "Tôi là Côsin. Bắt đầu T-003 trong HFSS từ đâu? Liệt kê bước và thông số cụ thể.",
  "Cho tôi toạ độ kho, kệ, 3 nút AisleBeam và 8 hướng beam để dựng app 3D (T-015).",
  "Đánh dấu task của tôi đang làm 30% và ghi nhật ký hôm nay.",
];
function renderModelPill() {
  const el = $("#ask-model");
  if (!el) return;
  const m = mode();
  el.textContent = m === "none" ? "chưa cài trạm" : `Gemini · ${modelShort(gmodel() || "tự chọn")}`;
  el.title = m === "key" ? "Đang dùng khoá Gemini riêng của bạn" : m === "team" ? "Đang dùng khoá chung của nhóm (miễn phí)" : "Chưa có trạm trợ lý";
}
function showSettings(note) {
  const box = $("#ask-cfg");
  box.hidden = false;
  const members = window.ABT.state().team.members.map((m) => `<option value="${esc(m.id)}" ${m.id === window.ABT.me() ? "selected" : ""}>${esc(m.name)}</option>`).join("");
  const gl = gmodels();
  const gOpts = gl.length
    ? gl.map((m, i) => `<option value="${esc(m.id)}" ${m.id === gmodel() ? "selected" : ""}>${esc(m.label)} (${esc(m.id)})${i === 0 ? " – gợi ý" : ""}${m.paid ? " – trả phí" : ""}</option>`).join("")
    : `<option value="">(tự chọn khi gửi câu đầu tiên)</option>`;
  const m = mode();
  const status = m === "team" ? "khoá chung của nhóm qua trạm trợ lý (miễn phí, không cần nhập gì)" : m === "key" ? "khoá Gemini riêng của bạn" : "chưa có (nhóm chưa cài trạm trợ lý)";
  box.innerHTML = `<h3>Cài đặt trợ lý</h3>
    ${note ? `<p class="hint"><b>${esc(note)}</b></p>` : ""}
    <p class="hint">Đang dùng: <b>${esc(status)}</b>. Gemini gói miễn phí có giới hạn số lượt mỗi phút và mỗi ngày; Google có thể dùng nội dung hỏi–đáp để cải thiện sản phẩm, nên đừng dán thông tin nhạy cảm (dữ liệu trong repo vốn đã public).</p>
    <form class="form" id="cfgForm" onsubmit="return false">
      <label>Model<select name="model">${gOpts}</select></label>
      <label>Tôi là<select name="me"><option value="">—</option>${members}</select></label>
      <details class="full" ${m === "key" || m === "none" ? "open" : ""}><summary class="hint">Khoá Gemini riêng (không bắt buộc, dùng khi khoá chung hết lượt)</summary>
        <p class="hint" style="margin:6px 0">Tạo miễn phí ở <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">Google AI Studio → Get API key</a>. Khoá chỉ lưu trong trình duyệt này, chỉ gửi tới Google; không dán vào repo, chat hay file. Để trống = dùng khoá chung.</p>
        <input name="key" type="password" autocomplete="off" value="${esc(gkey())}" placeholder="AIza... (để trống để dùng khoá chung)">
      </details>
    </form>
    <div class="row"><button class="sm" id="cfgReload">Tải lại danh sách model</button><span style="flex:1"></span><button class="sm" id="cfgClose">Đóng</button><button class="sm primary" id="cfgSave">Lưu</button></div>`;
  $("#cfgClose").onclick = () => { box.hidden = true; };
  $("#cfgReload").onclick = async () => {
    try { await ensureModel(true); showSettings(note); window.ABT.toast(`Đã tải ${gmodels().length} model`); }
    catch (e) { window.ABT.toast(errText(e), 7000); }
  };
  $("#cfgSave").onclick = async () => {
    const f = Object.fromEntries(new FormData($("#cfgForm")));
    const k = (f.key || "").trim(), keyChanged = k !== gkey();
    localStorage.setItem("abt_me", f.me);
    if (k) localStorage.setItem(LS_GKEY, k); else localStorage.removeItem(LS_GKEY);
    if (keyChanged) { localStorage.removeItem(LS_GMODELS); localStorage.removeItem(LS_GMODEL); }
    else if (f.model) localStorage.setItem(LS_GMODEL, f.model);
    renderModelPill();
    if (!keyChanged || mode() === "none") { box.hidden = true; return; }
    try { await ensureModel(true); window.ABT.toast(`${k ? "Khoá riêng" : "Khoá chung"} dùng được · model ${gmodel()}`); box.hidden = true; }
    catch (e) { window.ABT.toast("Chưa dùng được: " + errText(e), 7000); }
  };
}
function newConv() {
  if (busy) return;
  conv = null; lastError = null;
  localStorage.removeItem(LS_CONV);
  renderInfo(); renderLog(); setStatus("Sẵn sàng");
}

function mount() {
  const view = $("#view-assistant");
  const pageUrl = location.origin + location.pathname;
  view.innerHTML = `<div class="asst">
    <div class="card asst-chat">
      <div class="asst-head">
        <div><h2 style="margin:0">Trợ lý dự án</h2><div class="hint" id="ask-info"></div></div>
        <span style="flex:1"></span>
        <span class="pill" id="ask-model"></span>
        <button class="sm" id="ask-new" title="Bắt đầu lại, nạp ngữ cảnh mới nhất">Cuộc trò chuyện mới</button>
        <button class="sm" id="ask-cfg-btn">⚙︎ Cài đặt</button>
      </div>
      <div id="ask-cfg" class="asst-cfg" hidden></div>
      <div id="ask-log" class="asst-log" aria-live="polite"></div>
      <form id="ask-form" class="asst-form" onsubmit="return false">
        <textarea id="ask-input" rows="3" placeholder="Hỏi về dự án, hoặc nhờ cập nhật task… (Ctrl+Enter để gửi)"></textarea>
        <div class="asst-btns"><button id="ask-send" class="primary" type="button">Gửi</button><button id="ask-stop" type="button" hidden>Dừng</button></div>
      </form>
      <div class="hint" style="margin-top:4px">Trạng thái: <span id="ask-status" data-busy="0">Sẵn sàng</span></div>
    </div>
    <aside class="asst-side">
      <div class="card"><h3>Gợi ý câu hỏi</h3>${SUGGEST.map((s) => `<button class="chip" data-suggest>${esc(s)}</button>`).join("")}</div>
      <div class="card"><h3>Hỏi–đáp đã lưu</h3><div id="ask-qa"></div></div>
      <div class="card"><h3>Cho Antigravity</h3><p class="hint">Gõ <code>/hoi &lt;câu hỏi&gt;</code> trong Antigravity (workflow <code>.agent/workflows/hoi.md</code>). Agent mở:<br>
        <code class="wrap">${esc(pageUrl)}?ask=&lt;câu hỏi&gt;&amp;from=agent#assistant</code><br>
        bấm <b>Gửi</b> (<code>#ask-send</code>), đợi <code>.msg.bot[data-state="done"]</code> rồi đọc câu trả lời. Không cần nhập khoá.</p></div>
    </aside>
  </div>`;
  $("#ask-send").onclick = () => send($("#ask-input").value);
  $("#ask-stop").onclick = () => { if (stream) stream.abort(); };
  $("#ask-input").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send($("#ask-input").value); } });
  $("#ask-new").onclick = newConv;
  $("#ask-cfg-btn").onclick = () => { const b = $("#ask-cfg"); if (b.hidden) showSettings(); else b.hidden = true; };
  view.addEventListener("click", async (e) => {
    const sg = e.target.closest("[data-suggest]");
    if (sg) { $("#ask-input").value = sg.textContent; $("#ask-input").focus(); return; }
    const msgEl = e.target.closest(".msg.bot");
    const t = msgEl && conv ? conv.turns[+msgEl.dataset.i] : null;
    if (!t) return;
    if (e.target.closest("[data-copy]")) { navigator.clipboard.writeText(t.text).then(() => window.ABT.toast("Đã chép")); }
    else if (e.target.closest("[data-skip]")) { t.actions[+e.target.closest("[data-skip]").dataset.skip]._state = "skip"; saveConv(); renderLog(); }
    else if (e.target.closest("[data-apply]")) await applyAction(t, +e.target.closest("[data-apply]").dataset.apply);
    else if (e.target.closest("[data-applyall]")) {
      for (let i = 0; i < t.actions.length; i++) {
        const a = t.actions[i];
        if ((!a._state || a._state === "err") && !checkAction(a).length && !(await applyAction(t, i))) break;
      }
    } else if (e.target.closest("[data-saveqa]")) {
      const A = window.ABT, st = A.viaStation && A.viaStation();
      if (!st && !A.token()) return A.settingsForm("Cần token GitHub để lưu hỏi–đáp vào repo.");
      const q = conv.turns[conv.turns.indexOf(t) - 1];
      try {
        const r = await A.saveQA({ date: window.ABT.todayStr(), member: window.ABT.me() || "", from: FROM_AGENT ? "agent" : "web", q: q.text, a: t.text, model: t.model });
        qaList = r || mergeQa(qaFile);
        t.saved = true; saveConv(); renderLog(); renderQA(); A.toast(st ? "Đã lưu hỏi–đáp" : "Đã lưu vào data/qa.json");
      } catch (err) { window.ABT.toast(err.message, 5000); }
    }
  });

  conv = loadConv();
  renderInfo(); renderLog(); setStatus("Sẵn sàng");
  fetchText("data/qa.json").then((t) => { qaFile = JSON.parse(t); }).catch(() => { qaFile = []; }).finally(() => { qaList = mergeQa(qaFile); renderQA(); });
  window.addEventListener("abt:loaded", () => { qaList = mergeQa(qaFile); renderQA(); });
  const ask = params.get("ask");
  if (ask) $("#ask-input").value = ask;
  renderModelPill();
  if (mode() === "none") showSettings("Nhóm chưa cài trạm trợ lý nên chưa hỏi được bằng khoá chung.");
}

let mounted;
const ready = new Promise((r) => { mounted = r; });
window.ABT_ASK = async (q) => { await ready; return send(q); };

(async () => {
  try { await waitData(); } catch (_) { return; }
  mount();
  mounted();
})();
