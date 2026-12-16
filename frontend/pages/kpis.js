// Performance indicators (section 22). Results, numerators and denominators are computed by the server from
// the database and are read-only here; administrators edit only the descriptive card (target, owner...).
import { api, validationMessage } from "../assets/js/api.js";
import { closeModal, esc, fmtDate, fmtDateTime, fmtNumber, guardModalForm, icons, openModal, setBusy, toast } from "../assets/js/ui.js";

let data = null;

const unitSfx = (k) => (k.unit === "percent" ? "٪" : k.unit === "days" ? " يوم" : "");
const val = (v, k) => (v === null || v === undefined ? '<span class="text-muted">لم يتم القياس</span>' : `${fmtNumber(v)}${unitSfx(k)}`);

function achBadge(k) {
  if (k.achievement_pct === null || k.achievement_pct === undefined) return '<span class="mh-badge">غير متوفر</span>';
  const cls = k.achievement_pct >= 100 ? "ok" : k.achievement_pct >= 70 ? "warn" : "danger";
  return `<span class="mh-badge ${cls}">${fmtNumber(k.achievement_pct)}٪</span>`;
}

function card(k, ctx) {
  const pct = k.achievement_pct === null ? 0 : Math.min(100, k.achievement_pct);
  return `
    <div class="col-md-6 col-xxl-4">
      <article class="mh-card h-100 mh-kpi" data-kpi="${esc(k.code)}">
        <div class="mh-card-head">
          <h2 class="h6 mb-0">${esc(k.name_ar)}</h2>
          <span class="mh-badge">${esc(k.kpi_type_label)}</span>
        </div>
        <div class="mh-card-body">
          <div class="d-flex justify-content-between align-items-end mb-2">
            <div><div class="mh-kpi-value">${val(k.value, k)}</div>
              <div class="small text-muted">البسط ${fmtNumber(k.numerator)} ÷ المقام ${fmtNumber(k.denominator)}</div></div>
            <div class="text-start small">المستهدف: <strong>${k.target === null ? "غير محدد" : fmtNumber(k.target) + unitSfx(k)}</strong><br>
              نسبة التحقيق: ${achBadge(k)}</div>
          </div>
          <div class="progress mh-progress-thin mb-2" role="progressbar" aria-label="نسبة تحقيق المستهدف" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100">
            <div class="progress-bar mh-w-${Math.round(pct / 5) * 5}"></div></div>
          <dl class="mh-kpi-dl small mb-0">
            <dt>المعادلة</dt><dd>${esc(k.formula)}</dd>
            <dt>وحدة القياس</dt><dd>${esc(k.unit_label)} ${k.direction === "lower" ? "(الأقل أفضل)" : ""}</dd>
            <dt>مصدر البيانات</dt><dd>${esc(k.data_source || "غير محدد")}</dd>
            <dt>دورية القياس</dt><dd>${esc(k.frequency_label)}</dd>
            <dt>خط الأساس</dt><dd>${k.baseline === null ? "غير محدد" : fmtNumber(k.baseline) + unitSfx(k)}</dd>
            <dt>المسؤول</dt><dd>${esc(k.owner || "غير محدد")}</dd>
            <dt>فترة القياس</dt><dd>حتى ${fmtDate(data.as_of)} (قيمة لحظية)${k.last_record ? `<br>آخر قياس محفوظ: ${esc(k.last_record.period_start)} – ${esc(k.last_record.period_end)} = ${val(k.last_record.value, k)}` : ""}</dd>
            ${k.description ? `<dt>الوصف</dt><dd>${esc(k.description)}</dd>` : ""}
            ${k.notes ? `<dt>ملاحظات</dt><dd>${esc(k.notes)}</dd>` : ""}
          </dl>
        </div>
        <div class="mh-card-foot d-flex gap-2">
          <button type="button" class="btn btn-sm btn-outline-secondary" data-history="${esc(k.id)}"><i data-lucide="history"></i> سجل القياسات</button>
          ${ctx.has("kpis.manage") ? `<button type="button" class="btn btn-sm btn-outline-primary" data-edit="${esc(k.id)}"><i data-lucide="pencil"></i> تعديل البطاقة</button>` : ""}
        </div>
      </article>
    </div>`;
}

function editModal(k, el, ctx) {
  const opt = (map, cur) => Object.entries(map).map(([c, n]) => `<option value="${c}" ${c === cur ? "selected" : ""}>${esc(n)}</option>`).join("");
  const content = openModal({
    title: "تعديل بطاقة المؤشر", size: "lg",
    body: `<form id="kpi-form" novalidate>
      <div class="alert alert-light border small">النتيجة الفعلية والبسط والمقام تحتسب آليا من قاعدة البيانات ولا يمكن تعديلها يدويا.</div>
      <div class="row g-3">
        <div class="col-12"><label class="form-label" for="kf-name">اسم المؤشر <span class="text-danger">*</span></label>
          <input class="form-control" id="kf-name" name="name_ar" required maxlength="250" value="${esc(k.name_ar)}"></div>
        <div class="col-12"><label class="form-label" for="kf-desc">الوصف</label>
          <textarea class="form-control" id="kf-desc" name="description" rows="2" maxlength="5000">${esc(k.description || "")}</textarea></div>
        <div class="col-md-4"><label class="form-label" for="kf-type">نوع المؤشر</label>
          <select class="form-select" id="kf-type" name="kpi_type">${opt(data.types, k.kpi_type)}</select></div>
        <div class="col-md-4"><label class="form-label" for="kf-freq">دورية القياس</label>
          <select class="form-select" id="kf-freq" name="frequency">${opt(data.frequencies, k.frequency)}</select></div>
        <div class="col-md-4"><label class="form-label" for="kf-owner">المسؤول عن المؤشر</label>
          <input class="form-control" id="kf-owner" name="owner" maxlength="200" value="${esc(k.owner || "")}"></div>
        <div class="col-md-4"><label class="form-label" for="kf-base">خط الأساس (${esc(k.unit_label)})</label>
          <input class="form-control" id="kf-base" name="baseline" type="number" min="0" step="0.01" value="${k.baseline ?? ""}"></div>
        <div class="col-md-4"><label class="form-label" for="kf-target">المستهدف (${esc(k.unit_label)})</label>
          <input class="form-control" id="kf-target" name="target" type="number" min="0" step="0.01" value="${k.target ?? ""}"></div>
        <div class="col-md-4"><label class="form-label" for="kf-src">مصدر البيانات</label>
          <input class="form-control" id="kf-src" name="data_source" maxlength="300" value="${esc(k.data_source || "")}"></div>
        <div class="col-12"><label class="form-label" for="kf-notes">ملاحظات</label>
          <textarea class="form-control" id="kf-notes" name="notes" rows="2" maxlength="5000">${esc(k.notes || "")}</textarea></div>
      </div></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">إلغاء</button>
             <button type="button" class="btn btn-primary" id="kf-save">حفظ</button>`,
  });
  const form = content.querySelector("#kpi-form");
  const guard = guardModalForm(form);
  content.querySelector("#kf-save").addEventListener("click", async (ev) => {
    const f = form.elements;
    const num = (x) => (x.value === "" ? null : Number(x.value));
    if (f.name_ar.value.trim().length < 3) { toast("اسم المؤشر إلزامي.", "error"); return; }
    setBusy(ev.currentTarget, true);
    try {
      await api(`/kpis/${k.id}`, { method: "PUT", body: {
        name_ar: f.name_ar.value.trim(), description: f.description.value.trim() || null, kpi_type: f.kpi_type.value,
        frequency: f.frequency.value, owner: f.owner.value.trim() || null, baseline: num(f.baseline), target: num(f.target),
        data_source: f.data_source.value.trim() || null, notes: f.notes.value.trim() || null, version: k.version } });
      guard.reset();
      closeModal();
      toast("تم حفظ بطاقة المؤشر.");
      render(el, { ctx });
    } catch (e) {
      toast(validationMessage(e), "error");
      setBusy(ev.currentTarget, false);
    }
  });
}

async function historyModal(k) {
  const h = await api(`/kpis/${k.id}/history`);
  openModal({
    title: "سجل قياسات: " + k.name_ar, size: "lg",
    body: h.items.length ? `<div class="table-responsive"><table class="table table-sm align-middle">
      <thead><tr><th>الفترة</th><th>البسط</th><th>المقام</th><th>النتيجة</th><th>المستهدف</th><th>التحقيق</th><th>سُجل بواسطة</th><th>ملاحظات</th></tr></thead>
      <tbody>${h.items.map((r) => `<tr><td>${esc(r.period_start)} – ${esc(r.period_end)}</td><td>${fmtNumber(r.numerator)}</td><td>${fmtNumber(r.denominator)}</td>
        <td>${val(r.value, k)}</td><td>${r.target === null ? "—" : fmtNumber(r.target)}</td><td>${r.achievement_pct === null ? "—" : fmtNumber(r.achievement_pct) + "٪"}</td>
        <td>${esc(r.recorded_by_name || "")}<br><small class="text-muted">${fmtDateTime(r.recorded_at)}</small></td><td>${esc(r.notes || "")}</td></tr>`).join("")}</tbody></table></div>`
      : '<p class="text-muted mb-0">لا توجد قياسات محفوظة لهذا المؤشر بعد. استخدم «حفظ قياس فترة» لتثبيت القيم المحسوبة لفترة منتهية.</p>',
  });
}

function recordModal(el, ctx) {
  const today = data.as_of;
  const q = new Date(today);
  const qStart = new Date(q.getFullYear(), Math.floor(q.getMonth() / 3) * 3, 1);
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const content = openModal({
    title: "حفظ قياس فترة",
    body: `<form id="rec-form" novalidate>
      <p class="small text-muted">يحفظ النظام القيم المحسوبة الآن لجميع المؤشرات (البسط والمقام والنتيجة والمستهدف) كقياس للفترة المحددة. لا يمكن إدخال قيم يدويا.</p>
      <div class="row g-3">
        <div class="col-6"><label class="form-label" for="rf-start">بداية الفترة</label><input type="date" class="form-control" id="rf-start" name="period_start" value="${iso(qStart)}" required></div>
        <div class="col-6"><label class="form-label" for="rf-end">نهاية الفترة</label><input type="date" class="form-control" id="rf-end" name="period_end" value="${esc(today)}" max="${esc(today)}" required></div>
        <div class="col-12"><label class="form-label" for="rf-notes">ملاحظات</label><textarea class="form-control" id="rf-notes" name="notes" rows="2" maxlength="2000"></textarea></div>
      </div></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">إلغاء</button>
             <button type="button" class="btn btn-primary" id="rf-save">حفظ القياس</button>`,
  });
  content.querySelector("#rf-save").addEventListener("click", async (ev) => {
    const f = content.querySelector("#rec-form").elements;
    setBusy(ev.currentTarget, true);
    try {
      const r = await api("/kpis/records", { method: "POST", body: { period_start: f.period_start.value, period_end: f.period_end.value, notes: f.notes.value.trim() || null } });
      closeModal();
      toast(`تم حفظ قياس ${r.saved} مؤشر للفترة.`);
      render(el, { ctx });
    } catch (e) {
      toast(validationMessage(e), "error");
      setBusy(ev.currentTarget, false);
    }
  });
}

export async function render(el, { ctx }) {
  data = await api("/kpis");
  const measured = data.items.filter((k) => k.value !== null).length;
  el.innerHTML = `
    <div class="mh-page-head">
      <div><h1>مؤشرات الأداء</h1><p>${data.items.length} مؤشرا تحتسب آليا من قاعدة البيانات حتى ${fmtDate(data.as_of)}. تم قياس ${measured} منها، والمؤشرات التي لا تتوفر بياناتها تظهر «لم يتم القياس» وليس صفرا.</p></div>
      <div class="d-flex gap-2">
        ${ctx.has("kpis.manage") && data.scope === "all" ? '<button type="button" class="btn btn-primary btn-sm" id="kpi-record"><i data-lucide="save"></i> حفظ قياس فترة</button>' : ""}
        ${ctx.has("reports.view") ? '<a class="btn btn-outline-primary btn-sm" href="#/reports?code=kpis"><i data-lucide="file-spreadsheet"></i> تقرير المؤشرات</a>' : ""}
      </div>
    </div>
    ${data.scope === "assigned" ? '<div class="alert alert-light border small">تحتسب المؤشرات على السيناريوهات المكلف بها فقط وفق صلاحياتك.</div>' : ""}
    <div class="row g-3" id="kpi-grid">${data.items.map((k) => card(k, ctx)).join("")}</div>`;
  icons(el);
  el.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => editModal(data.items.find((k) => k.id === b.dataset.edit), el, ctx)));
  el.querySelectorAll("[data-history]").forEach((b) => b.addEventListener("click", () => historyModal(data.items.find((k) => k.id === b.dataset.history))));
  const rec = el.querySelector("#kpi-record");
  if (rec) rec.addEventListener("click", () => recordModal(el, ctx));
}
