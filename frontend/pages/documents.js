import { t as tr, tn } from "../assets/js/i18n.js";
// Document library: every attachment the user may see, across scenarios.
import { api } from "../assets/js/api.js";
import { debounce, emptyState, esc, fmtDateTime, icons, pager } from "../assets/js/ui.js";
import { fetchOptions } from "./scenarios.js";

const state = { q: "", document_type_id: "", extension: "", page: 1, page_size: 20 };
const EXT = ["pdf", "docx", "doc", "xlsx", "xls", "pptx", "ppt", "png", "jpg", "jpeg", "webp", "txt", "csv"];

export async function render(el) {
  const { document_type: types } = await fetchOptions(["document_type"]);
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${tr("مكتبة الوثائق")}</h1><p>${tr("جميع المرفقات المحفوظة في المساحة المحمية، مرتبطة بسيناريوهاتها. يتطلب التنزيل جلسة صالحة وصلاحية الاطلاع.")}</p></div></div>
    <div class="mh-card">
      <div class="mh-card-head"><form class="mh-toolbar w-100" id="d-filters" role="search">
        <input class="form-control mh-search" type="search" name="q" value="${esc(state.q)}" placeholder="${tr("بحث باسم الملف أو الوصف أو السيناريو")}" aria-label="${tr("بحث")}">
        <select class="form-select" name="document_type_id" aria-label="${tr("تصنيف الوثيقة")}"><option value="">${tr("التصنيف: الكل")}</option>
          ${types.map((t) => `<option value="${esc(t.id)}" ${state.document_type_id === t.id ? "selected" : ""}>${esc(tn(t))}</option>`).join("")}</select>
        <select class="form-select" name="extension" aria-label="${tr("نوع الملف")}"><option value="">${tr("النوع: الكل")}</option>
          ${EXT.map((x) => `<option value="${x}" ${state.extension === x ? "selected" : ""}>${x.toUpperCase()}</option>`).join("")}</select>
        <button class="btn btn-outline-secondary" type="reset">${tr("مسح")}</button>
      </form></div>
      <div class="table-responsive"><table class="table mh-table" aria-label="${tr("الوثائق")}">
        <thead><tr><th>${tr("الملف")}</th><th>${tr("السيناريو")}</th><th>${tr("التصنيف")}</th><th>${tr("النوع")}</th><th>${tr("رفع بواسطة")}</th><th>${tr("التاريخ")}</th></tr></thead>
        <tbody id="d-rows"></tbody></table></div>
      <div id="d-pager"></div>
    </div>`;
  const form = el.querySelector("#d-filters");
  const apply = () => { Object.assign(state, Object.fromEntries(new FormData(form)), { page: 1 }); load(); };
  form.addEventListener("change", apply);
  form.querySelector('[name="q"]').addEventListener("input", debounce(apply, 400));
  form.addEventListener("submit", (e) => { e.preventDefault(); apply(); });
  form.addEventListener("reset", () => setTimeout(apply, 0));
  await load();
}

async function load() {
  const rows = document.getElementById("d-rows");
  if (!rows) return;
  const data = await api("/documents", { query: state });
  if (!rows.isConnected) return; // user navigated away while loading
  rows.innerHTML = data.items.length ? data.items.map((a) => `<tr>
    <td><a href="/api/attachments/${esc(a.id)}/download" download>${esc(a.original_name)}</a>${a.description ? `<div class="small text-muted">${esc(tr(a.description))}</div>` : ""}</td>
    <td><a href="#/scenario?id=${esc(a.scenario_id)}&tab=attachments"><span dir="ltr">${esc(a.scenario_reference_no)}</span></a><div class="small">${esc(a.scenario_name)}</div></td>
    <td>${esc(a.document_type || "—")}</td><td dir="ltr" class="text-end small">${esc(a.extension.toUpperCase())}</td>
    <td>${esc(a.uploaded_by || "—")}</td><td class="small text-nowrap">${fmtDateTime(a.created_at)}</td></tr>`).join("")
    : `<tr><td colspan="6">${emptyState(tr("لا توجد وثائق مطابقة."), "folder-open")}</td></tr>`;
  icons(rows);
  const pg = document.getElementById("d-pager");
  pg.innerHTML = "";
  pg.appendChild(pager({ total: data.total, page: data.page, pageSize: data.page_size, onPage: (p) => { state.page = p; load(); } }));
}
