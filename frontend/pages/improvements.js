import { t, tn } from "../assets/js/i18n.js";
// "فرص التحسين" module: improvement opportunities, gaps and final recommendations across visible scenarios.
import { api } from "../assets/js/api.js";
import { debounce, emptyState, esc, fmtDate, fmtNumber, icons, pager } from "../assets/js/ui.js";
import { CHANGE_SIZE, CHANGE_SOURCE, CHANGE_TYPE, OPP_STATUS, RECOMMENDATION, SEVERITY, mapBadge, priorityBadge } from "./eval-common.js";

const opp = { view: "open", q: "", priority_id: "", status: "", gap_type_id: "", source: "", change_size: "", change_type: "", sort: "priority", page: 1, page_size: 20 };
const gaps = { q: "", gap_type_id: "", severity: "", page: 1, page_size: 20 };
const recs = { q: "", recommendation: "", priority_id: "", page: 1, page_size: 20 };
let OPTS = null;

export async function render(el, { params }) {
  const tab = ["gaps", "recommendations"].includes(params.get("tab")) ? params.get("tab") : "opportunities";
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${t("طلبات التعديل والتحسين")}</h1>
      <p>${t("طلبات التعديل والتحسين والفجوات والتوصيات النهائية المسجلة في بطاقات السيناريوهات، مع الأولويات وحالة التنفيذ. يتم التسجيل والقرار والتنفيذ من تبويب \"طلبات التعديل والتحسين\" في البطاقة.")}</p></div></div>
    <ul class="nav nav-tabs mh-tabs mb-3" role="tablist">
      ${[["opportunities", t("طلبات التعديل والتحسين")], ["gaps", t("الفجوات")], ["recommendations", t("التوصيات وأولويات التطوير")]].map(([k, l]) =>
        `<li class="nav-item"><a class="nav-link ${k === tab ? "active" : ""}" href="#/improvements?tab=${k}" ${k === tab ? 'aria-current="page"' : ""}>${l}</a></li>`).join("")}</ul>
    <div id="im-body"></div>`;
  OPTS = await api("/reference/options", { query: { category: ["gap_type", "priority"] } });
  if (tab === "gaps") return renderGaps();
  if (tab === "recommendations") return renderRecs();
  return renderOpps();
}

const sel = (name, label, list, cur) => `<select class="form-select" name="${name}" aria-label="${label}"><option value="">${label}${t(": الكل")}</option>
  ${list.map(([v, l]) => `<option value="${esc(v)}" ${String(cur) === String(v) ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
const refList = (cat) => OPTS[cat].map((o) => [o.id, tn(o)]);
const mapList = (map) => Object.entries(map).map(([k, v]) => [k, Array.isArray(v) ? v[0] : v]);

function bindFilters(form, state, load) {
  const apply = () => { Object.assign(state, Object.fromEntries(new FormData(form)), { page: 1 }); load(); };
  form.addEventListener("change", apply);
  form.querySelector('[name="q"]').addEventListener("input", debounce(apply));
  form.addEventListener("submit", (e) => { e.preventDefault(); apply(); });
}

function drawPager(id, data, state, load) {
  const pg = document.getElementById(id);
  pg.innerHTML = "";
  pg.appendChild(pager({ total: data.total, page: data.page, pageSize: data.page_size, onPage: (p) => { state.page = p; load(); } }));
}

const scenCell = (r) => `<a href="#/scenario?id=${esc(r.scenario_id)}&tab=improvements">${esc(r.scenario_name)}</a><div class="small text-muted" dir="ltr">${esc(r.reference_no)}</div>${r.is_demo ? `<span class="mh-badge demo">${t("تجريبي")}</span>` : ""}`;

// ------------------------------------------------------------------ opportunities
async function renderOpps() {
  const body = document.getElementById("im-body");
  body.innerHTML = `<div class="row g-3 mb-3" id="op-stats"></div>
    <div class="mh-card"><div class="mh-card-head"><form class="mh-toolbar w-100" id="op-filters" role="search">
      <input class="form-control mh-search" type="search" name="q" value="${esc(opp.q)}" placeholder="${t("بحث بالسيناريو أو رقم الطلب أو نصه")}" aria-label="${t("بحث")}">
      ${sel("priority_id", t("الأولوية"), refList("priority"), opp.priority_id)}
      ${sel("status", t("الحالة"), mapList(OPP_STATUS), opp.status)}
      ${sel("source", t("المصدر"), mapList(CHANGE_SOURCE), opp.source)}
      ${sel("change_type", t("النوع"), mapList(CHANGE_TYPE), opp.change_type)}
      ${sel("change_size", t("الحجم"), mapList(CHANGE_SIZE), opp.change_size)}
      ${sel("gap_type_id", t("نوع الفجوة"), refList("gap_type"), opp.gap_type_id)}
      <select class="form-select" name="sort" aria-label="${t("الترتيب")}">${[["priority", t("الأولوية")], ["target", t("التاريخ المستهدف")], ["reference_no", t("الرقم المرجعي")], ["-updated", t("آخر تحديث")]]
        .map(([k, l]) => `<option value="${k}" ${opp.sort === k ? "selected" : ""}>${t("ترتيب:")} ${l}</option>`).join("")}</select>
    </form></div>
    <div class="table-responsive"><table class="table mh-table" aria-label="${t("طلبات التعديل والتحسين")}">
      <thead><tr><th>${t("الرقم")}</th><th>${t("السيناريو")}</th><th>${t("الوصف")}</th><th>${t("المصدر والنوع")}</th><th>${t("الحجم")}</th><th>${t("الأولوية")}</th><th>${t("المسؤول")}</th><th>${t("التاريخ المستهدف")}</th><th>${t("التكلفة")}</th><th>${t("الحالة")}</th></tr></thead>
      <tbody id="op-rows"></tbody></table></div><div id="op-pager"></div></div>`;
  bindFilters(body.querySelector("#op-filters"), opp, loadOpps);
  await loadOpps();
}

async function loadOpps() {
  const rows = document.getElementById("op-rows");
  if (!rows) return;
  const data = await api("/improvements/opportunities", { query: Object.fromEntries(Object.entries(opp).filter(([, v]) => v !== "")) });
  if (!rows.isConnected) return;
  const c = data.counts;
  const stats = document.getElementById("op-stats");
  stats.innerHTML = [["", "list", c.all, t("كل الطلبات")], ["open", "list-todo", c.open, t("قائمة")], ["urgent", "siren", c.urgent, t("عاجلة قائمة")],
    ["overdue", "alarm-clock", c.overdue, t("متأخرة")], ["done", "circle-check", c.completed, t("منفذة")]]
    .map(([v, i, n, l]) => `<div class="col-6 col-md"><button type="button" class="mh-stat w-100 text-start ${["urgent", "overdue"].includes(v) ? "is-alert" : ""} ${(opp.view === v && v !== "done") || (v === "done" && opp.status === "completed" && !opp.view) ? "is-active" : ""}" data-v="${v}">
      <div class="mh-stat-icon"><i data-lucide="${i}"></i></div><div><div class="mh-stat-value">${fmtNumber(n)}</div><div class="mh-stat-label">${l}</div></div></button></div>`).join("");
  stats.querySelectorAll("[data-v]").forEach((b) => b.addEventListener("click", () => {
    const v = b.dataset.v;
    Object.assign(opp, { view: v === "done" ? "" : v, status: v === "done" ? "completed" : "", page: 1 });
    const f = document.getElementById("op-filters");
    if (f) f.querySelector('[name="status"]').value = opp.status;
    loadOpps();
  }));
  rows.innerHTML = data.items.length ? data.items.map((o) => `<tr class="${o.overdue ? "mh-row-overdue" : ""}">
    <td class="fw-semibold text-nowrap" dir="ltr">${esc(o.request_no || "—")}</td>
    <td>${scenCell(o)}</td>
    <td>${esc(o.opportunity)}${o.gap ? `<div class="small text-muted">${t("الفجوة:")} ${esc(o.gap)}${o.gap_type ? ` (${esc(o.gap_type)})` : ""}</div>` : ""}</td>
    <td class="small">${esc(CHANGE_SOURCE[o.source] || "—")}<div class="text-muted">${esc(CHANGE_TYPE[o.change_type] || "")}</div></td>
    <td>${o.change_size ? mapBadge(CHANGE_SIZE, o.change_size) : "—"}</td><td>${priorityBadge(o.priority, o.priority_code)}</td>
    <td class="small">${esc(o.responsible || "—")}</td>
    <td class="small">${o.target_date ? `${fmtDate(o.target_date)}${o.overdue ? ` <span class="text-danger fw-semibold">${t("متأخرة")}</span>` : ""}` : "—"}</td>
    <td class="small">${o.estimated_cost === null ? t("غير متوفر") : fmtNumber(o.estimated_cost)}</td>
    <td>${mapBadge(OPP_STATUS, o.status)}</td></tr>`).join("")
    : `<tr><td colspan="10">${emptyState(t("لا توجد طلبات مطابقة."), "git-pull-request")}</td></tr>`;
  icons(document.getElementById("im-body"));
  drawPager("op-pager", data, opp, loadOpps);
}

// ------------------------------------------------------------------ gaps
async function renderGaps() {
  const body = document.getElementById("im-body");
  body.innerHTML = `<div class="mh-card"><div class="mh-card-head"><form class="mh-toolbar w-100" id="gp-filters" role="search">
      <input class="form-control mh-search" type="search" name="q" value="${esc(gaps.q)}" placeholder="${t("بحث بالسيناريو أو وصف الفجوة")}" aria-label="${t("بحث")}">
      ${sel("gap_type_id", t("نوع الفجوة"), refList("gap_type"), gaps.gap_type_id)}
      ${sel("severity", t("الخطورة"), mapList(SEVERITY), gaps.severity)}
    </form></div>
    <div class="table-responsive"><table class="table mh-table" aria-label="${t("الفجوات")}">
      <thead><tr><th>${t("السيناريو")}</th><th>${t("نوع الفجوة")}</th><th>${t("الوصف")}</th><th>${t("السبب")}</th><th>${t("التأثير")}</th><th>${t("الخطورة")}</th><th>${t("المعيار")}</th><th>${t("فرص التحسين")}</th></tr></thead>
      <tbody id="gp-rows"></tbody></table></div><div id="gp-pager"></div></div>`;
  bindFilters(body.querySelector("#gp-filters"), gaps, loadGaps);
  await loadGaps();
}

async function loadGaps() {
  const rows = document.getElementById("gp-rows");
  if (!rows) return;
  const data = await api("/improvements/gaps", { query: Object.fromEntries(Object.entries(gaps).filter(([, v]) => v !== "")) });
  if (!rows.isConnected) return;
  rows.innerHTML = data.items.length ? data.items.map((g) => `<tr><td>${scenCell(g)}</td><td class="small">${esc(g.gap_type)}</td>
    <td>${esc(t(g.description))}</td><td class="small">${esc(g.cause || "—")}</td><td class="small">${esc(g.impact || "—")}</td>
    <td>${mapBadge(SEVERITY, g.severity)}</td><td class="small">${esc(g.criterion || "—")}</td><td>${g.opportunities}</td></tr>`).join("")
    : `<tr><td colspan="8">${emptyState(t("لا توجد فجوات مطابقة."), "search-x")}</td></tr>`;
  icons(rows);
  drawPager("gp-pager", data, gaps, loadGaps);
}

// ------------------------------------------------------------------ recommendations
async function renderRecs() {
  const body = document.getElementById("im-body");
  body.innerHTML = `<div class="mh-card p-3 mb-3"><h2 class="h6">${t("توزيع التوصيات النهائية")}</h2><div id="rc-dist" class="d-flex flex-wrap gap-2"></div></div>
    <div class="mh-card"><div class="mh-card-head"><form class="mh-toolbar w-100" id="rc-filters" role="search">
      <input class="form-control mh-search" type="search" name="q" value="${esc(recs.q)}" placeholder="${t("بحث بالسيناريو")}" aria-label="${t("بحث")}">
      ${sel("recommendation", t("التوصية"), mapList(RECOMMENDATION), recs.recommendation)}
      ${sel("priority_id", t("أولوية التطوير"), refList("priority"), recs.priority_id)}
    </form></div>
    <div class="table-responsive"><table class="table mh-table" aria-label="${t("التوصيات")}">
      <thead><tr><th>${t("السيناريو")}</th><th>${t("التوصية")}</th><th>${t("أولوية التطوير")}</th><th>${t("المبررات")}</th><th>${t("سجلها")}</th></tr></thead>
      <tbody id="rc-rows"></tbody></table></div><div id="rc-pager"></div></div>`;
  bindFilters(body.querySelector("#rc-filters"), recs, loadRecs);
  await loadRecs();
}

async function loadRecs() {
  const rows = document.getElementById("rc-rows");
  if (!rows) return;
  const data = await api("/improvements/recommendations", { query: Object.fromEntries(Object.entries(recs).filter(([, v]) => v !== "")) });
  if (!rows.isConnected) return;
  const dist = Object.entries(data.distribution);
  document.getElementById("rc-dist").innerHTML = dist.length
    ? dist.sort((a, b) => b[1] - a[1]).map(([k, n]) => `<span class="mh-badge role">${esc(RECOMMENDATION[k])}: ${fmtNumber(n)}</span>`).join("")
    : `<span class="text-muted small">${t("لم تسجل توصيات بعد.")}</span>`;
  rows.innerHTML = data.items.length ? data.items.map((r) => `<tr><td>${scenCell(r)}</td><td>${esc(t(r.label))}${r.merge_with ? `<div class="small text-muted">${t("مع:")} ${esc(r.merge_with)}</div>` : ""}</td>
    <td>${priorityBadge(r.priority, r.priority_code)}</td><td class="small">${esc(r.justification)}</td>
    <td class="small">${esc(r.created_by_name || "—")}<div class="text-muted">${fmtDate(r.created_at)}</div></td></tr>`).join("")
    : `<tr><td colspan="5">${emptyState(t("لا توجد توصيات مطابقة."), "flag")}</td></tr>`;
  icons(rows);
  drawPager("rc-pager", data, recs, loadRecs);
}
