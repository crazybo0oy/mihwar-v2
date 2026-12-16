// Scenario registry: search, filters, sort, pagination, archive view.
import { api } from "../assets/js/api.js";
import { debounce, emptyState, esc, fmtDateTime, icons, pager } from "../assets/js/ui.js";
import { DATA_STATUS } from "./scenario-fields.js";

const state = {
  q: "", operational_status_id: "", main_category_id: "", technology_id: "", engine_id: "",
  beneficiary_entity_id: "", data_status: "", year: "", status: "current", sort: "-updated_at", page: 1, page_size: 20,
};
const SORTS = [["-updated_at", "الأحدث تحديثا"], ["updated_at", "الأقدم تحديثا"], ["reference_no", "الرقم المرجعي"],
  ["name_ar", "الاسم (أ–ي)"], ["-created_at", "الأحدث إضافة"]];

export function statusBadge(code) {
  const [label, kind] = DATA_STATUS[code] || [code, "off"];
  return `<span class="mh-badge ${kind}">${esc(label)}</span>`;
}

function select(name, label, items, value) {
  return `<select class="form-select" name="${name}" aria-label="${esc(label)}"><option value="">${esc(label)}: الكل</option>
    ${items.map((o) => `<option value="${esc(o.id)}" ${o.id === value ? "selected" : ""}>${esc(o.name_ar)}</option>`).join("")}</select>`;
}

export async function render(el, { ctx, params }) {
  if (params.get("q") !== null) state.q = params.get("q");
  const opts = await fetchOptions(["operational_status", "scenario_category", "technology", "dev_engine", "entity"]);
  const canArchive = ctx.has("scenarios.archive");
  const year = new Date().getFullYear();
  const years = Array.from({ length: 12 }, (_, i) => year - i);
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>سجل السيناريوهات</h1><p>السجل المركزي لجميع السيناريوهات الافتراضية في المركز.</p></div>
      ${ctx.has("scenarios.create") ? '<a class="btn btn-gold" href="#/scenario-new"><i data-lucide="file-plus-2"></i> إضافة سيناريو</a>' : ""}</div>
    <div class="mh-card">
      <div class="mh-card-head"><form class="mh-toolbar w-100" id="s-filters" role="search">
        <input class="form-control mh-search" type="search" name="q" value="${esc(state.q)}" placeholder="بحث بالاسم أو الرقم المرجعي أو الكلمات المفتاحية" aria-label="بحث">
        ${select("operational_status_id", "الحالة التشغيلية", opts.operational_status, state.operational_status_id)}
        ${select("main_category_id", "التصنيف", opts.scenario_category, state.main_category_id)}
        ${select("technology_id", "التقنية", opts.technology, state.technology_id)}
        ${select("engine_id", "المحرك", opts.dev_engine, state.engine_id)}
        ${select("beneficiary_entity_id", "الجهة المستفيدة", opts.entity, state.beneficiary_entity_id)}
        <select class="form-select" name="data_status" aria-label="حالة البيانات"><option value="">حالة البيانات: الكل</option>
          ${Object.entries(DATA_STATUS).map(([k, [l]]) => `<option value="${k}" ${state.data_status === k ? "selected" : ""}>${l}</option>`).join("")}</select>
        <select class="form-select" name="year" aria-label="سنة التطوير"><option value="">السنة: الكل</option>
          ${years.map((y) => `<option ${String(y) === String(state.year) ? "selected" : ""}>${y}</option>`).join("")}</select>
        ${canArchive ? `<select class="form-select" name="status" aria-label="الحالة في السجل">
          <option value="current" ${state.status === "current" ? "selected" : ""}>السجلات الحالية</option>
          <option value="archived" ${state.status === "archived" ? "selected" : ""}>المؤرشفة</option>
          <option value="all" ${state.status === "all" ? "selected" : ""}>الكل</option></select>` : ""}
        <select class="form-select" name="sort" aria-label="الترتيب">${SORTS.map(([k, l]) => `<option value="${k}" ${state.sort === k ? "selected" : ""}>${l}</option>`).join("")}</select>
        <button class="btn btn-outline-secondary" type="reset">مسح</button>
      </form></div>
      <div class="table-responsive"><table class="table mh-table" aria-label="سجل السيناريوهات">
        <thead><tr><th>الرقم المرجعي</th><th>اسم السيناريو</th><th>التصنيف</th><th>الحالة التشغيلية</th><th>التقنية</th><th>الجهة المستفيدة</th><th>حالة البيانات</th><th>آخر تحديث</th></tr></thead>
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
  await load();
}

export function fetchOptions(categories) {
  return api("/reference/options", { query: { category: categories } });
}

async function load() {
  const rows = document.getElementById("s-rows");
  if (!rows) return;
  const data = await api("/scenarios", { query: state });
  if (!rows.isConnected) return; // user navigated away while loading
  rows.innerHTML = data.items.length ? data.items.map((s) => `
    <tr class="mh-row-link ${s.archived_at ? "mh-archived" : ""}" data-id="${esc(s.id)}" tabindex="0">
      <td dir="ltr" class="text-end text-nowrap fw-semibold"><a href="#/scenario?id=${esc(s.id)}">${esc(s.reference_no)}</a></td>
      <td>${esc(s.name_ar)}${s.name_en ? `<div class="small text-muted" dir="ltr">${esc(s.name_en)}</div>` : ""}
        ${s.is_demo ? ' <span class="mh-badge demo">تجريبي</span>' : ""}${s.archived_at ? ' <span class="mh-badge off">مؤرشف</span>' : ""}</td>
      <td>${esc(s.main_category || "—")}</td>
      <td>${esc(s.operational_status || "—")}</td>
      <td>${esc(s.technology || "—")}</td>
      <td>${esc(s.beneficiary || "—")}</td>
      <td>${statusBadge(s.data_status)}</td>
      <td class="small text-nowrap">${fmtDateTime(s.updated_at)}</td>
    </tr>`).join("") : `<tr><td colspan="8">${emptyState(state.q ? "لا توجد سيناريوهات مطابقة للبحث." : "لا توجد سيناريوهات مسجلة بعد.", "library")}</td></tr>`;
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
