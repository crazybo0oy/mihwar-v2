import { t as tr, tn } from "../assets/js/i18n.js";
// Reports (section 23): 23 registry reports + 6 process reports (2.0.0) built by the server from live data, with filters, Excel/CSV export and
// print/PDF. Every report shows the extraction date, the period and the filters used.
import { api, download } from "../assets/js/api.js";
import { emptyState, esc, fmtNumber, icons, setBusy, toast } from "../assets/js/ui.js";

let catalog = null;
let options = null;

const FILTERS = ["date_from", "date_to", "category_id", "status_id", "data_status", "beneficiary_id", "technology_id", "priority_id", "assignee_id", "scenario_id",
  "stage", "requesting_id", "request_priority_id"];

function cell(v) {
  if (v === null || v === undefined || v === "") return `<span class="text-muted">${tr("غير متوفر")}</span>`;
  if (v === "غير متوفر") return `<span class="text-muted">${tr("غير متوفر")}</span>`;
  return typeof v === "number" ? fmtNumber(v) : esc(v);
}

function listView(el, ctx) {
  const groups = {};
  catalog.items.forEach((r, i) => { (groups[r.group] = groups[r.group] || []).push({ ...r, n: i + 1 }); });
  el.innerHTML = `
    <div class="mh-page-head">
      <div><h1>${tr("التقارير والإحصائيات")}</h1><p>${catalog.items.length} ${tr("تقريرا تستخرج من البيانات الفعلية مع التصفية والتصدير إلى Excel وCSV والطباعة بصيغة PDF.")}</p></div>
    </div>
    <div class="row g-3" id="rep-list">
      ${Object.entries(groups).map(([g, items]) => `
        <div class="col-md-6 col-xl-4">
          <div class="mh-card h-100"><div class="mh-card-head"><h2>${esc(g)}</h2></div>
            <ul class="list-unstyled mb-0 mh-rep-links">
              ${items.map((r) => `<li><a href="#/reports?code=${esc(r.code)}" data-code="${esc(r.code)}">
                <span class="mh-rep-no">${r.n}</span><span><strong>${esc(tr(r.title))}</strong><small>${esc(tr(r.description))}</small></span></a></li>`).join("")}
            </ul></div>
        </div>`).join("")}
    </div>`;
  icons(el);
}

function filterForm(code, params) {
  const v = (k) => params.get(k) || "";
  const sel = (name, label, items) => `
    <div class="col-sm-6 col-lg-3"><label class="form-label small mb-1" for="rf-${name}">${label}</label>
      <select class="form-select form-select-sm" id="rf-${name}" name="${name}"><option value="">${tr("الكل")}</option>
        ${items.map((i) => `<option value="${esc(i.id)}" ${v(name) === String(i.id) ? "selected" : ""}>${esc(tr(i.name))}</option>`).join("")}
      </select></div>`;
  const needsScenario = code === "scenario_card";
  const isProcess = !!(catalog.items.find((r) => r.code === code) || {}).process;
  return `
    <form class="mh-card mb-3 mh-no-print" id="rep-filters" novalidate aria-label="${tr("فلاتر التقرير")}"><div class="mh-card-body"><div class="row g-2 align-items-end">
      ${needsScenario ? `<div class="col-lg-6"><label class="form-label small mb-1" for="rf-scenario_q">${tr("السيناريو")} <span class="text-danger">*</span></label>
        <div class="input-group input-group-sm"><input class="form-control" id="rf-scenario_q" placeholder="${tr("ابحث بالاسم أو الرقم المرجعي")}">
        <select class="form-select" id="rf-scenario_id" name="scenario_id"><option value="">${tr("اختر السيناريو")}</option></select></div></div>` : ""}
      <div class="col-sm-6 col-lg-3"><label class="form-label small mb-1" for="rf-date_from">${tr("الفترة: من")}</label>
        <input type="date" class="form-control form-control-sm" id="rf-date_from" name="date_from" value="${esc(v("date_from"))}"></div>
      <div class="col-sm-6 col-lg-3"><label class="form-label small mb-1" for="rf-date_to">${tr("إلى")}</label>
        <input type="date" class="form-control form-control-sm" id="rf-date_to" name="date_to" value="${esc(v("date_to"))}"></div>
      ${isProcess ? `
      ${sel("requesting_id", tr("الجهة الطالبة"), options.beneficiaries)}
      ${sel("stage", tr("المرحلة"), options.stages || [])}
      ${sel("request_priority_id", tr("أولوية الطلب"), options.priorities)}` : needsScenario ? "" : `
      ${sel("beneficiary_id", tr("الجهة المستفيدة"), options.beneficiaries)}
      ${sel("category_id", tr("نوع السيناريو"), options.categories)}
      ${sel("status_id", tr("الحالة التشغيلية"), options.statuses)}
      ${sel("data_status", tr("حالة توثيق البطاقة"), options.data_statuses)}
      ${sel("technology_id", tr("تقنية التطوير"), options.technologies)}
      ${sel("priority_id", tr("أولوية التطوير"), options.priorities)}
      ${options.assignees.length ? sel("assignee_id", tr("الموظف المسؤول"), options.assignees) : ""}`}
      <div class="col-auto d-flex gap-2">
        <button type="submit" class="btn btn-sm btn-primary" id="rf-apply"><i data-lucide="filter"></i> ${tr("عرض التقرير")}</button>
        <button type="button" class="btn btn-sm btn-outline-secondary" id="rf-clear">${tr("مسح")}</button>
      </div>
    </div></div></form>`;
}

async function loadScenarioOptions(form, q, selected) {
  const res = await api("/scenarios", { query: { q, page_size: 50, sort: "reference_no" } });
  const s = form.querySelector("#rf-scenario_id");
  s.innerHTML = `<option value="">${tr("اختر السيناريو")}</option>` + res.items.map((x) =>
    `<option value="${esc(x.id)}" ${x.id === selected ? "selected" : ""}>${esc(x.reference_no)} – ${esc(tn(x))}</option>`).join("");
}

function reportHtml(rep) {
  return `
    <div class="mh-card mh-report" id="rep-output">
      <div class="mh-card-body">
        <div class="mh-report-head">
          <h2 class="h5 mb-1" id="rep-title">${esc(tr(rep.title))}</h2>
          <dl class="mh-report-meta small mb-0">
            <div><dt>${tr("تاريخ الاستخراج")}</dt><dd id="rep-date">${esc(rep.generated_at)} ${tr("(توقيت الإمارات)")}</dd></div>
            <div><dt>${tr("المستخرج")}</dt><dd>${esc(rep.generated_by)}</dd></div>
            <div><dt>${tr("الفترة")}</dt><dd id="rep-period">${esc(rep.period)}</dd></div>
            <div><dt>${tr("الفلاتر")}</dt><dd id="rep-filters-used">${rep.filters.length ? rep.filters.map((f) => `${esc(tr(f.label))}: ${esc(f.value)}`).join(tr("، ")) : tr("بدون فلاتر")}</dd></div>
            <div><dt>${tr("نطاق البيانات")}</dt><dd>${rep.scope === "all" ? tr("جميع السيناريوهات") : tr("السيناريوهات المكلف بها")}</dd></div>
          </dl>
        </div>
        ${rep.summary.length ? `<div class="mh-report-summary" id="rep-summary">${rep.summary.map((s) =>
          `<div class="mh-chip"><span>${esc(tr(s.label))}</span><strong>${cell(s.value)}</strong></div>`).join("")}</div>` : ""}
        ${rep.rows.length ? `<div class="table-responsive"><table class="table table-sm table-striped align-middle mh-report-table" id="rep-table">
          <thead><tr>${rep.columns.map((c) => `<th scope="col">${esc(tr(c.label))}</th>`).join("")}</tr></thead>
          <tbody>${rep.rows.map((r) => `<tr>${rep.columns.map((c) => `<td>${cell(r[c.key])}</td>`).join("")}</tr>`).join("")}</tbody>
        </table></div><div class="small text-muted">${tr("عدد الصفوف:")} ${fmtNumber(rep.count)}</div>` : emptyState(tr("لا توجد بيانات مطابقة لهذا التقرير والفلاتر المحددة."), "file-search")}
      </div>
    </div>`;
}

async function reportView(el, ctx, code, params) {
  const meta = catalog.items.find((r) => r.code === code);
  if (!meta) { listView(el, ctx); return; }
  const query = {};
  FILTERS.forEach((k) => { if (params.get(k)) query[k] = params.get(k); });
  el.innerHTML = `
    <div class="mh-page-head">
      <div><a href="#/reports" class="small mh-no-print"><i data-lucide="arrow-right"></i> ${tr("جميع التقارير")}</a>
        <h1>${esc(tr(meta.title))}</h1><p>${esc(tr(meta.description))}</p></div>
      ${catalog.can_export ? `<div class="d-flex gap-2 mh-no-print">
        <button type="button" class="btn btn-sm btn-outline-success" id="rep-xlsx"><i data-lucide="file-spreadsheet"></i> Excel</button>
        <button type="button" class="btn btn-sm btn-outline-secondary" id="rep-csv"><i data-lucide="file-text"></i> CSV</button>
        <button type="button" class="btn btn-sm btn-outline-primary" id="rep-print"><i data-lucide="printer"></i> ${tr("طباعة / PDF")}</button>
      </div>` : ""}
    </div>
    ${filterForm(code, params)}
    <div id="rep-body"><div class="mh-loading" role="status">${tr("جار التحميل...")}</div></div>`;
  icons(el);
  const form = el.querySelector("#rep-filters");
  if (code === "scenario_card") {
    await loadScenarioOptions(form, "", params.get("scenario_id") || "");
    let t = null;
    form.querySelector("#rf-scenario_q").addEventListener("input", (e) => {
      clearTimeout(t);
      t = setTimeout(() => loadScenarioOptions(form, e.target.value.trim(), form.querySelector("#rf-scenario_id").value), 300);
    });
  }
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const qs = new URLSearchParams({ code });
    new FormData(form).forEach((v, k) => { if (v && FILTERS.includes(k)) qs.set(k, v); });
    location.hash = "#/reports?" + qs.toString();
  });
  form.querySelector("#rf-clear").addEventListener("click", () => { location.hash = "#/reports?code=" + code; });

  const body = el.querySelector("#rep-body");
  let rep = null;
  if (code === "scenario_card" && !query.scenario_id) {
    body.innerHTML = emptyState(tr("اختر السيناريو ثم اضغط «عرض التقرير»."), "file-search");
  } else {
    try {
      rep = await api(`/reports/${code}`, { query });
      body.innerHTML = reportHtml(rep);
    } catch (e) {
      body.innerHTML = `<div class="alert alert-danger">${esc(tr(e.message))}</div>`;
    }
  }
  icons(body);
  const exp = async (btn, fmt) => {
    setBusy(btn, true);
    try {
      const name = await download(`/reports/${code}/export`, { ...query, fmt });
      toast(tr("تم تنزيل ") + name);
    } catch (e) { toast(e.message, "error"); }
    setBusy(btn, false);
  };
  const x = el.querySelector("#rep-xlsx");
  if (x) {
    x.disabled = !rep;
    el.querySelector("#rep-csv").disabled = !rep;
    el.querySelector("#rep-print").disabled = !rep;
    x.addEventListener("click", (e) => exp(e.currentTarget, "xlsx"));
    el.querySelector("#rep-csv").addEventListener("click", (e) => exp(e.currentTarget, "csv"));
    el.querySelector("#rep-print").addEventListener("click", async () => {
      await api(`/reports/${code}/print-log`, { method: "POST" }).catch(() => {});
      document.body.classList.add("mh-printing-report");
      window.print();
      document.body.classList.remove("mh-printing-report");
    });
  }
}

export async function render(el, { ctx, params }) {
  if (!catalog) catalog = await api("/reports");
  if (!options) options = await api("/dashboard/filter-options");
  const code = params.get("code");
  if (code) await reportView(el, ctx, code, params);
  else listView(el, ctx);
}

export function destroy() {
  catalog = null;
  options = null;
}
