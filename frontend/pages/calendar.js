import { LOCALE, t as tr } from "../assets/js/i18n.js";
// My calendar (2.0.0): dated items of the scenarios the user may see (meetings, phase planned ends, desired dates,
// deferred-request review dates, assignment due dates, evaluation review dates). Read-only, from GET /api/calendar.
import { api, validationMessage } from "../assets/js/api.js";
import { emptyState, esc, fmtDate, icons, toast } from "../assets/js/ui.js";

const KINDS = {
  meeting: [tr("اجتماع"), "users", "info"],
  phase_end: [tr("نهاية مرحلة مخططة"), "flag", "warn"],
  desired_date: [tr("التاريخ المرغوب للجهة الطالبة"), "calendar-heart", "gold"],
  deferral_review: [tr("مراجعة طلب مؤجل"), "calendar-clock", "off"],
  assignment_due: [tr("موعد تكليف"), "list-checks", "role"],
  evaluation_review: [tr("مراجعة التقييم"), "gauge", "ok"],
};
const STATUS = {
  open: tr("مفتوح"), closed: tr("مغلق"), untested: tr("لم تختبر"), pass: tr("ناجح"), pass_with_notes: tr("ناجح بملاحظات"),
  fail: tr("غير ناجح"), new: tr("جديد"), in_progress: tr("جاري التنفيذ"), returned: tr("معاد للتعديل"), submitted: tr("بانتظار المراجعة"),
};
const S = { year: 0, month: 0, mine: false, view: "month" };

const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

export async function render(el, { params }) {
  const now = new Date();
  const m = /^(\d{4})-(\d{2})$/.exec(params.get("month") || "");
  S.year = m ? Number(m[1]) : now.getFullYear();
  S.month = m ? Number(m[2]) - 1 : now.getMonth();
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${tr("تقويمي")}</h1>
      <p>${tr("المواعيد المرتبطة بالسيناريوهات التي تطلع عليها: الاجتماعات، نهايات مراحل الخطة، التواريخ المرغوبة، مراجعة الطلبات المؤجلة، مواعيد التكليفات، ومراجعة التقييم. للعرض فقط؛ انقر على أي بند لفتح البطاقة.")}</p></div></div>
    <div class="mh-card mb-3"><div class="mh-card-body d-flex flex-wrap align-items-center gap-2">
      <button type="button" class="btn btn-sm btn-outline-secondary" id="cal-prev" aria-label="${tr("الشهر السابق")}"><i data-lucide="chevron-right"></i></button>
      <strong id="cal-title" class="mx-2"></strong>
      <button type="button" class="btn btn-sm btn-outline-secondary" id="cal-next" aria-label="${tr("الشهر التالي")}"><i data-lucide="chevron-left"></i></button>
      <button type="button" class="btn btn-sm btn-link" id="cal-today">${tr("اليوم")}</button>
      <div class="btn-group btn-group-sm ms-auto" role="group">
        <button type="button" class="btn btn-outline-primary" data-view="month">${tr("الشهر")}</button>
        <button type="button" class="btn btn-outline-primary" data-view="list">${tr("قائمة")}</button>
      </div>
      <div class="form-check form-switch mb-0"><input class="form-check-input" type="checkbox" id="cal-mine" ${S.mine ? "checked" : ""}>
        <label class="form-check-label small" for="cal-mine">${tr("ما يخصني فقط")}</label></div>
    </div></div>
    <div class="small mb-2">${Object.values(KINDS).map(([l, i, c]) => `<span class="mh-badge ${c} me-1"><i data-lucide="${i}"></i> ${esc(l)}</span>`).join("")}</div>
    <div id="cal-body"><div class="mh-loading" role="status">${tr("جار التحميل...")}</div></div>`;
  const shift = (n) => { const d = new Date(S.year, S.month + n, 1); S.year = d.getFullYear(); S.month = d.getMonth(); load(el); };
  el.querySelector("#cal-prev").addEventListener("click", () => shift(-1));
  el.querySelector("#cal-next").addEventListener("click", () => shift(1));
  el.querySelector("#cal-today").addEventListener("click", () => { const d = new Date(); S.year = d.getFullYear(); S.month = d.getMonth(); load(el); });
  el.querySelector("#cal-mine").addEventListener("change", (e) => { S.mine = e.target.checked; load(el); });
  el.querySelectorAll("[data-view]").forEach((b) => b.addEventListener("click", () => { S.view = b.dataset.view; load(el); }));
  icons(el);
  await load(el);
}

async function load(el) {
  const body = el.querySelector("#cal-body");
  const first = new Date(S.year, S.month, 1);
  const last = new Date(S.year, S.month + 1, 0);
  el.querySelector("#cal-title").textContent = new Intl.DateTimeFormat(LOCALE, { month: "long", year: "numeric" }).format(first);
  el.querySelectorAll("[data-view]").forEach((b) => b.classList.toggle("active", b.dataset.view === S.view));
  let data;
  try {
    data = await api("/calendar", { query: { date_from: iso(first), date_to: iso(last), mine: S.mine ? "true" : "false" } });
  } catch (err) { toast(validationMessage(err), "error"); return; }
  if (!body.isConnected) return;
  body.innerHTML = S.view === "list" ? listHtml(data.items) : monthHtml(first, last, data.items);
  icons(body);
}

function chip(x) {
  const [label, icon, cls] = KINDS[x.kind] || [x.kind, "calendar", "off"];
  return `<a class="mh-cal-item mh-badge ${cls}" href="${esc(x.link)}" title="${esc(`${tr(x.title)}${x.detail ? ": " + x.detail : ""} – ${x.reference_no || ""} ${x.scenario_name}`)}">
    <i data-lucide="${icon}"></i> ${esc(x.reference_no || "")} ${esc(x.detail || tr(x.title))}</a>`;
}

function monthHtml(first, last, items) {
  const byDay = {};
  items.forEach((x) => { (byDay[x.date] = byDay[x.date] || []).push(x); });
  const fmt = new Intl.DateTimeFormat(LOCALE, { weekday: "short" });
  // Week starts on Sunday (UAE working week); 2023-01-01 was a Sunday.
  const heads = [...Array(7)].map((_, i) => `<th scope="col">${esc(fmt.format(new Date(2023, 0, 1 + i)))}</th>`).join("");
  const today = iso(new Date());
  const cells = [];
  for (let i = 0; i < first.getDay(); i += 1) cells.push("<td class=\"mh-cal-empty\"></td>");
  for (let d = 1; d <= last.getDate(); d += 1) {
    const key = iso(new Date(first.getFullYear(), first.getMonth(), d));
    const list = byDay[key] || [];
    cells.push(`<td class="${key === today ? "mh-cal-today" : ""}"><div class="mh-cal-day">${d}</div>${list.map(chip).join("")}</td>`);
  }
  while (cells.length % 7) cells.push("<td class=\"mh-cal-empty\"></td>");
  const rows = [];
  for (let i = 0; i < cells.length; i += 7) rows.push(`<tr>${cells.slice(i, i + 7).join("")}</tr>`);
  return `<div class="mh-card"><div class="table-responsive"><table class="table mh-cal mb-0"><thead><tr>${heads}</tr></thead><tbody>${rows.join("")}</tbody></table></div></div>
    ${items.length ? "" : `<div class="mt-3">${emptyState(tr("لا توجد مواعيد في هذا الشهر."), "calendar")}</div>`}`;
}

function listHtml(items) {
  if (!items.length) return emptyState(tr("لا توجد مواعيد في هذا الشهر."), "calendar");
  return `<div class="mh-card"><div class="table-responsive"><table class="table mh-table mb-0"><thead><tr>
      <th>${tr("التاريخ")}</th><th>${tr("النوع")}</th><th>${tr("البند")}</th><th>${tr("السيناريو")}</th><th>${tr("الحالة")}</th></tr></thead><tbody>
    ${items.map((x) => {
    const [label, icon, cls] = KINDS[x.kind] || [x.kind, "calendar", "off"];
    return `<tr><td class="text-nowrap">${fmtDate(x.date)}</td><td><span class="mh-badge ${cls}"><i data-lucide="${icon}"></i> ${esc(label)}</span></td>
      <td><a href="${esc(x.link)}">${esc(tr(x.title))}</a>${x.detail ? `<div class="small text-muted">${esc(x.detail)}</div>` : ""}</td>
      <td><a href="${esc(x.link)}">${esc(x.scenario_name)}</a><div class="small text-muted" dir="ltr">${esc(x.reference_no || "")}</div></td>
      <td class="small">${esc(STATUS[x.status] || "")}</td></tr>`;
  }).join("")}</tbody></table></div></div>`;
}
