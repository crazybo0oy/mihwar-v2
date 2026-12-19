import { t, tn } from "../assets/js/i18n.js";
// Scenario registry: search, filters, sort, pagination, archive view.
import { api } from "../assets/js/api.js";
import { debounce, emptyState, esc, fmtDateTime, icons, pager } from "../assets/js/ui.js";
import { DATA_STATUS, ORIGINS, STAGES } from "./scenario-fields.js";

const state = {
  q: "", operational_status_id: "", main_category_id: "", technology_id: "", engine_id: "",
  beneficiary_entity_id: "", data_status: "", year: "", stage_group: "", lifecycle_stage: "", origin: "",
  priority_id: "", requesting_entity_id: "", self_approved: "", status: "current", sort: "-updated_at", page: 1, page_size: 20,
};
const SORTS = [["-updated_at", t("الأحدث تحديثا")], ["updated_at", t("الأقدم تحديثا")], ["reference_no", t("الرقم المرجعي")],
  ["name_ar", t("الاسم (أ–ي)")], ["-created_at", t("الأحدث إضافة")]];

function stageBadge(code) {
  const [label, kind] = STAGES[code] || [code, "off"];
  return `<span class="mh-badge ${kind}">${esc(label)}</span>`;
}
const GROUPS = [["requests", t("الطلبات")], ["pipeline", t("قيد التنفيذ")], ["in_service", t("في الخدمة")]];

export function statusBadge(code) {
  const [label, kind] = DATA_STATUS[code] || [code, "off"];
  return `<span class="mh-badge ${kind}">${esc(label)}</span>`;
}

function select(name, label, items, value) {
  return `<select class="form-select" name="${name}" aria-label="${esc(label)}"><option value="">${esc(label)}${t(": الكل")}</option>
    ${items.map((o) => `<option value="${esc(o.id)}" ${o.id === value ? "selected" : ""}>${esc(tn(o))}</option>`).join("")}</select>`;
}

export async function render(el, { ctx, params }) {
  // 2.1.0: every filter can come from the link (dashboard figures open the register already filtered)
  const DASH = ["dash", "dash_label", "dash_filters"];
  if ([...params.keys()].length) {
    Object.keys(state).forEach((k) => { if (!["sort", "page_size", "status"].includes(k)) state[k] = ""; });
    DASH.forEach((k) => delete state[k]);
    state.page = 1;
  }
  for (const [k, v] of params) if (k in state || DASH.includes(k)) state[k] = v;
  const opts = await fetchOptions(["operational_status", "scenario_category", "technology", "dev_engine", "entity", "priority"]);
  const canArchive = ctx.has("scenarios.archive");
  canReview = ctx.has("documents.view");
  const year = new Date().getFullYear();
  const years = Array.from({ length: 12 }, (_, i) => year - i);
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${t("سجل السيناريوهات")}</h1><p>${t("السجل المركزي لجميع السيناريوهات الافتراضية في المركز.")}</p></div>
      ${ctx.has("scenarios.create") ? `<a class="btn btn-gold" href="#/scenario-new"><i data-lucide="file-plus-2"></i> ${t("إضافة سيناريو")}</a>` : ""}</div>
    <div id="s-dash"></div>
    <div class="mh-card">
      <div class="mh-card-head"><form class="mh-toolbar w-100" id="s-filters" role="search">
        <input class="form-control mh-search" type="search" name="q" value="${esc(state.q)}" placeholder="${t("بحث بالاسم أو الرقم المرجعي أو الكلمات المفتاحية")}" aria-label="${t("بحث")}">
        ${select("operational_status_id", t("الحالة التشغيلية"), opts.operational_status, state.operational_status_id)}
        ${select("main_category_id", t("التصنيف"), opts.scenario_category, state.main_category_id)}
        ${select("technology_id", t("التقنية"), opts.technology, state.technology_id)}
        ${select("engine_id", t("المحرك"), opts.dev_engine, state.engine_id)}
        ${select("beneficiary_entity_id", t("الجهة المستفيدة"), opts.entity, state.beneficiary_entity_id)}
        ${select("requesting_entity_id", t("الجهة الطالبة"), opts.entity, state.requesting_entity_id)}
        <select class="form-select" name="stage_group" aria-label="${t("المجموعة")}"><option value="">${t("المجموعة: الكل")}</option>
          ${GROUPS.map(([k, l]) => `<option value="${k}" ${state.stage_group === k ? "selected" : ""}>${l}</option>`).join("")}</select>
        <select class="form-select" name="lifecycle_stage" aria-label="${t("مرحلة السيناريو")}"><option value="">${t("المرحلة: الكل")}</option>
          ${Object.entries(STAGES).map(([k, [l]]) => `<option value="${k}" ${state.lifecycle_stage === k ? "selected" : ""}>${l}</option>`).join("")}</select>
        <select class="form-select" name="origin" aria-label="${t("نوع التسجيل")}"><option value="">${t("نوع التسجيل: الكل")}</option>
          ${Object.entries(ORIGINS).map(([k, l]) => `<option value="${k}" ${state.origin === k ? "selected" : ""}>${l}</option>`).join("")}</select>
        ${select("priority_id", t("أولوية الطلب"), opts.priority, state.priority_id)}
        <select class="form-select" name="self_approved" aria-label="${t("الاعتماد الذاتي")}"><option value="">${t("الاعتماد الذاتي: الكل")}</option>
          <option value="true" ${state.self_approved === "true" ? "selected" : ""}>${t("الاعتمادات الذاتية فقط")}</option></select>
        <select class="form-select" name="data_status" aria-label="${t("حالة توثيق البطاقة")}"><option value="">${t("حالة توثيق البطاقة: الكل")}</option>
          ${Object.entries(DATA_STATUS).map(([k, [l]]) => `<option value="${k}" ${state.data_status === k ? "selected" : ""}>${l}</option>`).join("")}</select>
        <select class="form-select" name="year" aria-label="${t("سنة التطوير")}"><option value="">${t("السنة: الكل")}</option>
          ${years.map((y) => `<option ${String(y) === String(state.year) ? "selected" : ""}>${y}</option>`).join("")}</select>
        ${canArchive ? `<select class="form-select" name="status" aria-label="${t("الحالة في السجل")}">
          <option value="current" ${state.status === "current" ? "selected" : ""}>${t("السجلات الحالية")}</option>
          <option value="archived" ${state.status === "archived" ? "selected" : ""}>${t("المؤرشفة")}</option>
          <option value="all" ${state.status === "all" ? "selected" : ""}>${t("الكل")}</option></select>` : ""}
        <select class="form-select" name="sort" aria-label="${t("الترتيب")}">${SORTS.map(([k, l]) => `<option value="${k}" ${state.sort === k ? "selected" : ""}>${l}</option>`).join("")}</select>
        <button class="btn btn-outline-secondary" type="reset">${t("مسح")}</button>
      </form></div>
      <div class="table-responsive"><table class="table mh-table" aria-label="${t("سجل السيناريوهات")}">
        <thead><tr><th>${t("الرقم المرجعي")}</th><th>${t("اسم السيناريو")}</th><th>${t("التصنيف")}</th><th>${t("الحالة التشغيلية")}</th><th>${t("التقنية")}</th><th>${t("الجهة المستفيدة")}</th><th>${t("المرحلة")}</th><th>${t("الأولوية")}</th><th>${t("حالة توثيق البطاقة")}</th><th>${t("آخر تحديث")}</th></tr></thead>
        <tbody id="s-rows"></tbody></table></div>
      <div id="s-pager"></div>
    </div>`;
  const form = el.querySelector("#s-filters");
  const apply = () => {
    Object.assign(state, Object.fromEntries(new FormData(form)), { page: 1 });
    load();
  };
  form.addEventListener("change", apply);
  form.querySelector('[name="q"]').addEventListener("input", debounce(apply, 400));
  form.addEventListener("submit", (e) => { e.preventDefault(); apply(); });
  form.addEventListener("reset", () => setTimeout(apply, 0));
  el.querySelector("#s-dash").addEventListener("click", (e) => {
    if (!e.target.closest("[data-dash-clear]")) return;
    ["dash", "dash_label", "dash_filters"].forEach((k) => delete state[k]);
    state.page = 1;
    history.replaceState(null, "", "#/scenarios");
    load();
  });
  await load();
}

export function fetchOptions(categories) {
  return api("/reference/options", { query: { category: categories } });
}

let canReview = false; // 2.1.0: "complete review" link (documents.view)

async function load() {
  const rows = document.getElementById("s-rows");
  if (!rows) return;
  const data = await api("/scenarios", { query: state });
  if (!rows.isConnected) return; // user navigated away while loading
  const banner = document.getElementById("s-dash");
  if (banner) {
    banner.innerHTML = state.dash ? `<div class="alert alert-info d-flex flex-wrap gap-2 align-items-center justify-content-between py-2">
      <span><i data-lucide="layout-dashboard"></i> ${t("من لوحة المعلومات:")} <strong>${esc(t(data.dash_title || ""))}</strong> – ${data.total} ${t("سيناريو")}</span>
      <span class="d-flex gap-2"><a class="btn btn-sm btn-outline-secondary" href="#/dashboard"><i data-lucide="arrow-right"></i> ${t("العودة إلى لوحة المعلومات")}</a>
      <button type="button" class="btn btn-sm btn-outline-secondary" data-dash-clear>${t("عرض كل السجل")}</button></span></div>` : "";
    icons(banner);
  }
  rows.innerHTML = data.items.length ? data.items.map((s) => `
    <tr class="mh-row-link ${s.archived_at ? "mh-archived" : ""}" data-id="${esc(s.id)}" tabindex="0">
      <td dir="ltr" class="text-end text-nowrap fw-semibold"><a href="#/scenario?id=${esc(s.id)}">${esc(s.reference_no)}</a>${canReview ? `<a class="mh-review-link" href="#/dossier?id=${esc(s.id)}&mode=review" title="${t("مراجعة كاملة")}" aria-label="${t("مراجعة كاملة")} ${esc(s.reference_no)}"><i data-lucide="eye"></i></a>` : ""}</td>
      <td>${esc(tn(s))}${s.name_en ? `<div class="small text-muted" dir="ltr">${esc(s.name_en)}</div>` : ""}
        ${s.is_demo ? ` <span class="mh-badge demo">${t("تجريبي")}</span>` : ""}${s.archived_at ? ` <span class="mh-badge off">${t("مؤرشف")}</span>` : ""}</td>
      <td>${esc(s.main_category || "—")}</td>
      <td>${esc(s.operational_status || "—")}</td>
      <td>${esc(s.technology || "—")}</td>
      <td>${esc(s.beneficiary || "—")}</td>
      <td>${stageBadge(s.lifecycle_stage)}${s.self_approved ? ` <span class="mh-badge warn">${t("اعتماد ذاتي")}</span>` : ""}</td>
      <td>${esc(s.priority || "—")}</td>
      <td>${statusBadge(s.data_status)}</td>
      <td class="small text-nowrap">${fmtDateTime(s.updated_at)}</td>
    </tr>`).join("") : `<tr><td colspan="10">${emptyState(state.q ? t("لا توجد سيناريوهات مطابقة للبحث.") : t("لا توجد سيناريوهات مسجلة بعد."), "library")}</td></tr>`;
  icons(rows);
  rows.querySelectorAll("tr[data-id]").forEach((tr) => {
    const go = () => { location.hash = `#/scenario?id=${tr.dataset.id}`; };
    tr.addEventListener("click", (e) => { if (!e.target.closest("a")) go(); });
    tr.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
  });
  const pg = document.getElementById("s-pager");
  pg.innerHTML = "";
  pg.appendChild(pager({ total: data.total, page: data.page, pageSize: data.page_size, onPage: (p) => { state.page = p; load(); } }));
}
