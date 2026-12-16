// "تقييم الوضع الراهن" module: evaluation status of every visible scenario, and criteria/weights with versions.
import { api, validationMessage } from "../assets/js/api.js";
import { debounce, emptyState, esc, fmtDate, fmtDateTime, fmtNumber, icons, openModal, pager, setBusy, toast } from "../assets/js/ui.js";
import { LEVELS, coverageHtml, resultHtml, reviewHtml } from "./eval-common.js";

let C = null;
const st = { q: "", state: "", review: "", level: "", sort: "reference_no", page: 1, page_size: 20 };

export const isDirty = () => !!(C && C.criteriaDirty);
export function destroy() { C = null; }

export async function render(el, { ctx, params }) {
  C = { ctx, criteriaDirty: false };
  const tab = params.get("tab") === "criteria" ? "criteria" : "list";
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>تقييم الوضع الراهن</h1>
      <p>نتائج تقييم السيناريوهات وفق المعايير المعتمدة وأوزانها، مع نسبة تغطية التقييم ومواعيد المراجعة الدورية. يتم التقييم من تبويب "تقييم الوضع الراهن" في بطاقة السيناريو.</p></div></div>
    <ul class="nav nav-tabs mh-tabs mb-3" role="tablist">
      <li class="nav-item"><a class="nav-link ${tab === "list" ? "active" : ""}" href="#/evaluation" ${tab === "list" ? 'aria-current="page"' : ""}>تقييم السيناريوهات</a></li>
      <li class="nav-item"><a class="nav-link ${tab === "criteria" ? "active" : ""}" href="#/evaluation?tab=criteria" ${tab === "criteria" ? 'aria-current="page"' : ""}>المعايير والأوزان</a></li></ul>
    <div id="ev-body"></div>`;
  if (tab === "criteria") await renderCriteria(); else await renderList();
}

// ------------------------------------------------------------------ list
async function renderList() {
  const body = document.getElementById("ev-body");
  body.innerHTML = `<div class="row g-3 mb-3" id="ev-stats"></div>
    <div class="mh-card"><div class="mh-card-head"><form class="mh-toolbar w-100" id="ev-filters" role="search">
      <input class="form-control mh-search" type="search" name="q" value="${esc(st.q)}" placeholder="بحث بالاسم أو الرقم المرجعي" aria-label="بحث">
      <select class="form-select" name="state" aria-label="حالة التقييم"><option value="">كل الحالات</option>
        <option value="approved" ${st.state === "approved" ? "selected" : ""}>مقيم (معتمد)</option><option value="draft" ${st.state === "draft" ? "selected" : ""}>توجد مسودة</option>
        <option value="none" ${st.state === "none" ? "selected" : ""}>لم يقيم</option></select>
      <select class="form-select" name="level" aria-label="المستوى"><option value="">كل المستويات</option>
        ${[5, 4, 3, 2, 1].map((n) => `<option value="${n}" ${String(st.level) === String(n) ? "selected" : ""}>${LEVELS[n]}</option>`).join("")}</select>
      <select class="form-select" name="review" aria-label="المراجعة الدورية"><option value="">كل مواعيد المراجعة</option>
        <option value="due_soon" ${st.review === "due_soon" ? "selected" : ""}>تقترب المراجعة (14 يوما)</option><option value="overdue" ${st.review === "overdue" ? "selected" : ""}>تجاوزت موعد المراجعة</option></select>
      <select class="form-select" name="sort" aria-label="الترتيب">
        ${[["reference_no", "الرقم المرجعي"], ["-score", "الأعلى نتيجة"], ["score", "الأدنى نتيجة"], ["review", "أقرب مراجعة"], ["-approved", "أحدث اعتماد"]]
          .map(([k, l]) => `<option value="${k}" ${st.sort === k ? "selected" : ""}>${l}</option>`).join("")}</select>
    </form></div>
    <div class="table-responsive"><table class="table mh-table" aria-label="تقييم السيناريوهات">
      <thead><tr><th>الرقم المرجعي</th><th>السيناريو</th><th>النتيجة المرجحة</th><th>تغطية التقييم</th><th>تاريخ الاعتماد</th><th>المراجعة القادمة</th><th>مسودة</th><th></th></tr></thead>
      <tbody id="ev-rows"></tbody></table></div><div id="ev-pager"></div></div>`;
  const form = body.querySelector("#ev-filters");
  const apply = () => { Object.assign(st, Object.fromEntries(new FormData(form)), { page: 1 }); loadList(); };
  form.addEventListener("change", apply);
  form.querySelector('[name="q"]').addEventListener("input", debounce(apply));
  form.addEventListener("submit", (e) => { e.preventDefault(); apply(); });
  await loadList();
}

async function loadList() {
  const rows = document.getElementById("ev-rows");
  if (!rows) return;
  const query = Object.fromEntries(Object.entries(st).filter(([, v]) => v !== ""));
  const data = await api("/evaluations", { query });
  if (!rows.isConnected) return;
  const sm = data.summary;
  document.getElementById("ev-stats").innerHTML = [
    ["library", fmtNumber(sm.scenarios), "السيناريوهات"],
    ["badge-check", fmtNumber(sm.evaluated), "سيناريوهات لها تقييم معتمد"],
    ["gauge", sm.scenarios ? `${Math.round((sm.evaluated * 100) / sm.scenarios)}٪` : "غير متوفر", "نسبة السيناريوهات المقيمة"],
  ].map(([i, v, l]) => `<div class="col-sm-4"><div class="mh-stat"><div class="mh-stat-icon"><i data-lucide="${i}"></i></div><div><div class="mh-stat-value">${v}</div><div class="mh-stat-label">${l}</div></div></div></div>`).join("");
  rows.innerHTML = data.items.length ? data.items.map((r) => `<tr class="${r.review_state === "overdue" ? "mh-row-overdue" : ""}">
    <td dir="ltr" class="text-end text-nowrap fw-semibold">${esc(r.reference_no)}</td>
    <td>${esc(r.name_ar)}${r.is_demo ? ' <span class="mh-badge demo">تجريبي</span>' : ""}</td>
    <td>${resultHtml({ result_score: r.result_score, partial: r.coverage_pct !== null && r.coverage_pct < 100 }, { compact: true })}</td>
    <td class="mh-col-progress">${r.evaluation_no ? coverageHtml(r.coverage_pct) : '<span class="text-muted small">—</span>'}</td>
    <td class="small">${r.approved_at ? fmtDate(r.approved_at) : "—"}</td>
    <td class="small">${reviewHtml(r.next_review_date, r.review_state)}</td>
    <td class="small">${r.draft_no ? `<span dir="ltr">${esc(r.draft_no)}</span>` : "—"}</td>
    <td><a class="btn btn-sm btn-primary" href="#/scenario?id=${esc(r.scenario_id)}&tab=evaluation">فتح</a></td></tr>`).join("")
    : `<tr><td colspan="8">${emptyState("لا توجد سيناريوهات مطابقة.", "gauge")}</td></tr>`;
  icons(document.getElementById("ev-body"));
  const pg = document.getElementById("ev-pager");
  pg.innerHTML = "";
  pg.appendChild(pager({ total: data.total, page: data.page, pageSize: data.page_size, onPage: (p) => { st.page = p; loadList(); } }));
}

// ------------------------------------------------------------------ criteria
async function renderCriteria() {
  const body = document.getElementById("ev-body");
  const data = await api("/evaluation-criteria");
  if (!body.isConnected) return;
  const edit = C.ctx.has("evaluations.criteria");
  C.criteriaDirty = false;
  body.innerHTML = `
    <div class="mh-card p-3 mb-3">
      <div class="d-flex justify-content-between flex-wrap gap-2 mb-2"><div><h2 class="h6 mb-1">المعايير الحالية – الإصدار ${data.current_set_no}</h2>
        <p class="small text-muted mb-0">مجموع الأوزان يجب أن يساوي 100. أي حفظ ينشئ إصدارا جديدا، ولا يغير التقييمات السابقة (المعتمدة أو المسودات)، فكل تقييم يحتفظ بإصدار المعايير الذي بدأ به.</p></div>
        ${edit ? "" : '<span class="small text-muted"><i data-lucide="lock"></i> عرض فقط</span>'}</div>
      <form id="cr-form" novalidate>
        <div class="table-responsive"><table class="table mh-table mb-2" aria-label="معايير التقييم">
          <thead><tr><th>#</th><th class="mh-col-crit">اسم المعيار *</th><th>الوصف</th><th class="mh-col-weight">الوزن ٪ *</th>${edit ? "<th></th>" : ""}</tr></thead>
          <tbody id="cr-rows"></tbody></table></div>
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
          <div>مجموع الأوزان: <strong id="cr-total"></strong></div>
          ${edit ? '<button type="button" class="btn btn-sm btn-outline-primary" id="cr-add"><i data-lucide="plus"></i> إضافة معيار</button>' : ""}</div>
        ${edit ? `<label class="form-label mt-3" for="cr-note">سبب التعديل *</label><input class="form-control" id="cr-note" maxlength="1000" required>
          <div class="mh-save-bar mt-3"><span class="small text-muted mh-save-state">لا توجد تعديلات غير محفوظة.</span>
            <button type="submit" class="btn btn-primary" id="cr-save"><i data-lucide="save"></i> حفظ كإصدار جديد</button></div>` : ""}
      </form></div>
    <div class="mh-card p-3"><h2 class="h6">إصدارات المعايير</h2>
      <div class="table-responsive"><table class="table mh-table mb-0" aria-label="إصدارات المعايير">
        <thead><tr><th>الإصدار</th><th>التاريخ</th><th>بواسطة</th><th>سبب التعديل</th><th>تقييمات تستخدمه</th><th></th></tr></thead>
        <tbody>${data.sets.map((s) => `<tr><td>${s.set_no} ${s.set_no === data.current_set_no ? '<span class="mh-badge ok">الحالي</span>' : ""}</td>
          <td class="small">${fmtDateTime(s.created_at)}</td><td class="small">${esc(s.created_by_name)}</td><td class="small">${esc(s.note || "—")}</td>
          <td>${s.evaluations}</td><td><button type="button" class="btn btn-sm btn-link" data-set="${s.set_no}">عرض</button></td></tr>`).join("")}</tbody></table></div></div>`;
  const rows = body.querySelector("#cr-rows");
  const rowHtml = (c) => `<tr data-cid="${esc(c.criterion_id || "")}">
    <td class="mh-row-no"></td>
    <td>${edit ? `<input class="form-control form-control-sm" data-f="name_ar" maxlength="200" required value="${esc(c.name_ar || "")}" aria-label="اسم المعيار">` : esc(c.name_ar)}</td>
    <td>${edit ? `<textarea class="form-control form-control-sm" data-f="description" rows="2" maxlength="2000" aria-label="وصف المعيار">${esc(c.description || "")}</textarea>` : esc(c.description || "")}</td>
    <td>${edit ? `<input class="form-control form-control-sm" type="number" min="1" max="100" step="1" data-f="weight" required value="${c.weight ?? ""}" aria-label="الوزن">` : `${c.weight}٪`}</td>
    ${edit ? '<td><button type="button" class="btn btn-sm btn-link text-danger" data-del aria-label="حذف المعيار"><i data-lucide="x"></i></button></td>' : ""}</tr>`;
  rows.innerHTML = data.criteria.map(rowHtml).join("");
  const form = body.querySelector("#cr-form");
  const total = () => {
    rows.querySelectorAll(".mh-row-no").forEach((td, i) => { td.textContent = i + 1; });
    const sum = edit ? [...rows.querySelectorAll('[data-f="weight"]')].reduce((a, i) => a + (Number(i.value) || 0), 0)
      : data.criteria.reduce((a, c) => a + c.weight, 0);
    const t = body.querySelector("#cr-total");
    t.textContent = `${sum}`;
    t.className = sum === 100 ? "text-success" : "text-danger";
  };
  total();
  icons(body);
  body.querySelectorAll("[data-set]").forEach((b) => b.addEventListener("click", () => showSet(+b.dataset.set)));
  if (!edit) return;
  const mark = () => {
    C.criteriaDirty = true;
    const s = form.querySelector(".mh-save-state");
    s.textContent = "توجد تعديلات غير محفوظة."; s.classList.add("text-warning-emphasis");
    total();
  };
  form.addEventListener("input", mark);
  rows.addEventListener("click", (e) => { const d = e.target.closest("[data-del]"); if (d) { d.closest("tr").remove(); mark(); } });
  body.querySelector("#cr-add").addEventListener("click", () => {
    rows.insertAdjacentHTML("beforeend", rowHtml({ weight: "" }));
    icons(rows); mark();
    rows.querySelector("tr:last-child input").focus();
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const criteria = [...rows.querySelectorAll("tr")].map((tr) => ({
      criterion_id: tr.dataset.cid || null,
      name_ar: tr.querySelector('[data-f="name_ar"]').value.trim(),
      description: tr.querySelector('[data-f="description"]').value.trim() || null,
      weight: Number(tr.querySelector('[data-f="weight"]').value),
    }));
    const note = form.querySelector("#cr-note").value.trim();
    if (criteria.some((c) => !c.name_ar || !Number.isInteger(c.weight) || c.weight < 1)) { toast("لكل معيار اسم ووزن صحيح من 1 إلى 100.", "error"); return; }
    const sum = criteria.reduce((a, c) => a + c.weight, 0);
    if (sum !== 100) { toast(`مجموع الأوزان يجب أن يساوي 100 (المجموع الحالي ${sum}).`, "error"); return; }
    if (note.length < 3) { toast("اكتب سبب التعديل.", "error"); form.querySelector("#cr-note").focus(); return; }
    const btn = form.querySelector("#cr-save");
    setBusy(btn, true);
    try {
      await api("/evaluation-criteria", { method: "PUT", body: { expected_set_no: data.current_set_no, note, criteria } });
      C.criteriaDirty = false;
      toast("تم حفظ إصدار جديد من المعايير.");
      await renderCriteria();
    } catch (err) { toast(validationMessage(err), "error"); } finally { setBusy(btn, false); }
  });
}

async function showSet(n) {
  const data = await api(`/evaluation-criteria/sets/${n}`);
  openModal({
    title: `معايير الإصدار ${n}`, size: "lg",
    body: `<table class="table mh-table mb-0"><thead><tr><th>المعيار</th><th>الوصف</th><th>الوزن</th></tr></thead>
      <tbody>${data.criteria.map((c) => `<tr><td>${esc(c.name_ar)}</td><td class="small">${esc(c.description || "")}</td><td>${c.weight}٪</td></tr>`).join("")}</tbody></table>`,
  });
}
