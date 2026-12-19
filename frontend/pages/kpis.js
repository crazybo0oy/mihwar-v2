import { t, tn } from "../assets/js/i18n.js";
// Performance indicators (section 22). Results, numerators and denominators are computed by the server from
// the database and are read-only here; administrators edit only the descriptive card (target, owner...).
import { api, validationMessage } from "../assets/js/api.js";
import { closeModal, esc, fmtDate, fmtDateTime, fmtNumber, guardModalForm, icons, openModal, setBusy, toast } from "../assets/js/ui.js";

let data = null;

const unitSfx = (k) => (k.unit === "percent" ? t("٪") : k.unit === "days" ? t(" يوم") : "");
const val = (v, k) => (v === null || v === undefined ? `<span class="text-muted">${t("لم يتم القياس")}</span>` : `${fmtNumber(v)}${unitSfx(k)}`);

function achBadge(k) {
  if (k.achievement_pct === null || k.achievement_pct === undefined) return `<span class="mh-badge">${t("غير متوفر")}</span>`;
  const cls = k.achievement_pct >= 100 ? "ok" : k.achievement_pct >= 70 ? "warn" : "danger";
  return `<span class="mh-badge ${cls}">${fmtNumber(k.achievement_pct)}${t("٪")}</span>`;
}

function card(k, ctx) {
  const pct = k.achievement_pct === null ? 0 : Math.min(100, k.achievement_pct);
  return `
    <div class="col-md-6 col-xxl-4">
      <article class="mh-card h-100 mh-kpi" data-kpi="${esc(k.code)}">
        <div class="mh-card-head">
          <h2 class="h6 mb-0"><a class="mh-kpi-link" href="#/kpis?id=${esc(k.id)}">${esc(tn(k))}</a></h2>
          <span class="mh-badge">${esc(k.kpi_type_label)}</span>
        </div>
        <div class="mh-card-body">
          <div class="d-flex justify-content-between align-items-end mb-2">
            <div><div class="mh-kpi-value">${val(k.value, k)}</div>
              <div class="small text-muted">${t("البسط")} ${fmtNumber(k.numerator)} ${t("÷ المقام")} ${fmtNumber(k.denominator)}</div></div>
            <div class="text-start small">${t("المستهدف:")} <strong>${k.target === null ? t("غير محدد") : fmtNumber(k.target) + unitSfx(k)}</strong><br>
              ${t("نسبة التحقيق:")} ${achBadge(k)}</div>
          </div>
          <div class="progress mh-progress-thin mb-2" role="progressbar" aria-label="${t("نسبة تحقيق المستهدف")}" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100">
            <div class="progress-bar mh-w-${Math.round(pct / 5) * 5}"></div></div>
          <dl class="mh-kpi-dl small mb-0">
            <dt>${t("المعادلة")}</dt><dd>${esc(k.formula)}</dd>
            <dt>${t("وحدة القياس")}</dt><dd>${esc(t(k.unit_label))} ${k.direction === "lower" ? t("(الأقل أفضل)") : ""}</dd>
            <dt>${t("مصدر البيانات")}</dt><dd>${esc(k.data_source || t("غير محدد"))}</dd>
            <dt>${t("دورية القياس")}</dt><dd>${esc(t(k.frequency_label))}</dd>
            <dt>${t("خط الأساس")}</dt><dd>${k.baseline === null ? t("غير محدد") : fmtNumber(k.baseline) + unitSfx(k)}</dd>
            <dt>${t("المسؤول")}</dt><dd>${esc(k.owner || t("غير محدد"))}</dd>
            <dt>${t("فترة القياس")}</dt><dd>${t("حتى")} ${fmtDate(data.as_of)} ${t("(قيمة لحظية)")}${k.last_record ? `<br>${t("آخر قياس محفوظ:")} ${esc(k.last_record.period_start)} – ${esc(k.last_record.period_end)} = ${val(k.last_record.value, k)}` : ""}</dd>
            ${k.description ? `<dt>${t("الوصف")}</dt><dd>${esc(t(k.description))}</dd>` : ""}
            ${k.notes ? `<dt>${t("ملاحظات")}</dt><dd>${esc(k.notes)}</dd>` : ""}
          </dl>
        </div>
        <div class="mh-card-foot d-flex gap-2">
          <button type="button" class="btn btn-sm btn-outline-secondary" data-history="${esc(k.id)}"><i data-lucide="history"></i> ${t("سجل القياسات")}</button>
          ${ctx.has("kpis.manage") ? `<button type="button" class="btn btn-sm btn-outline-primary" data-edit="${esc(k.id)}"><i data-lucide="pencil"></i> ${t("تعديل البطاقة")}</button>` : ""}
        </div>
      </article>
    </div>`;
}

function editModal(k, el, ctx) {
  const opt = (map, cur) => Object.entries(map).map(([c, n]) => `<option value="${c}" ${c === cur ? "selected" : ""}>${esc(n)}</option>`).join("");
  const content = openModal({
    title: t("تعديل بطاقة المؤشر"), size: "lg",
    body: `<form id="kpi-form" novalidate>
      <div class="alert alert-light border small">${t("النتيجة الفعلية والبسط والمقام تحتسب آليا من قاعدة البيانات ولا يمكن تعديلها يدويا.")}</div>
      <div class="row g-3">
        <div class="col-12"><label class="form-label" for="kf-name">${t("اسم المؤشر")} <span class="text-danger">*</span></label>
          <input class="form-control" id="kf-name" name="name_ar" required maxlength="250" value="${esc(k.name_ar)}"></div>
        <div class="col-12"><label class="form-label" for="kf-desc">${t("الوصف")}</label>
          <textarea class="form-control" id="kf-desc" name="description" rows="2" maxlength="5000">${esc(k.description || "")}</textarea></div>
        <div class="col-md-4"><label class="form-label" for="kf-type">${t("نوع المؤشر")}</label>
          <select class="form-select" id="kf-type" name="kpi_type">${opt(data.types, k.kpi_type)}</select></div>
        <div class="col-md-4"><label class="form-label" for="kf-freq">${t("دورية القياس")}</label>
          <select class="form-select" id="kf-freq" name="frequency">${opt(data.frequencies, k.frequency)}</select></div>
        <div class="col-md-4"><label class="form-label" for="kf-owner">${t("المسؤول عن المؤشر")}</label>
          <input class="form-control" id="kf-owner" name="owner" maxlength="200" value="${esc(k.owner || "")}"></div>
        <div class="col-md-4"><label class="form-label" for="kf-base">${t("خط الأساس (")}${esc(t(k.unit_label))})</label>
          <input class="form-control" id="kf-base" name="baseline" type="number" min="0" step="0.01" value="${k.baseline ?? ""}"></div>
        <div class="col-md-4"><label class="form-label" for="kf-target">${t("المستهدف (")}${esc(t(k.unit_label))})</label>
          <input class="form-control" id="kf-target" name="target" type="number" min="0" step="0.01" value="${k.target ?? ""}"></div>
        <div class="col-md-4"><label class="form-label" for="kf-src">${t("مصدر البيانات")}</label>
          <input class="form-control" id="kf-src" name="data_source" maxlength="300" value="${esc(k.data_source || "")}"></div>
        <div class="col-12"><label class="form-label" for="kf-notes">${t("ملاحظات")}</label>
          <textarea class="form-control" id="kf-notes" name="notes" rows="2" maxlength="5000">${esc(k.notes || "")}</textarea></div>
      </div></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${t("إلغاء")}</button>
             <button type="button" class="btn btn-primary" id="kf-save">${t("حفظ")}</button>`,
  });
  const form = content.querySelector("#kpi-form");
  const guard = guardModalForm(form);
  content.querySelector("#kf-save").addEventListener("click", async (ev) => {
    const f = form.elements;
    const num = (x) => (x.value === "" ? null : Number(x.value));
    if (f.name_ar.value.trim().length < 3) { toast(t("اسم المؤشر إلزامي."), "error"); return; }
    setBusy(ev.currentTarget, true);
    try {
      await api(`/kpis/${k.id}`, { method: "PUT", body: {
        name_ar: f.name_ar.value.trim(), description: f.description.value.trim() || null, kpi_type: f.kpi_type.value,
        frequency: f.frequency.value, owner: f.owner.value.trim() || null, baseline: num(f.baseline), target: num(f.target),
        data_source: f.data_source.value.trim() || null, notes: f.notes.value.trim() || null, version: k.version } });
      guard.reset();
      closeModal();
      toast(t("تم حفظ بطاقة المؤشر."));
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
    title: t("سجل قياسات: ") + tn(k), size: "lg",
    body: h.items.length ? `<div class="table-responsive"><table class="table table-sm align-middle">
      <thead><tr><th>${t("الفترة")}</th><th>${t("البسط")}</th><th>${t("المقام")}</th><th>${t("النتيجة")}</th><th>${t("المستهدف")}</th><th>${t("التحقيق")}</th><th>${t("سُجل بواسطة")}</th><th>${t("ملاحظات")}</th></tr></thead>
      <tbody>${h.items.map((r) => `<tr><td>${esc(r.period_start)} – ${esc(r.period_end)}</td><td>${fmtNumber(r.numerator)}</td><td>${fmtNumber(r.denominator)}</td>
        <td>${val(r.value, k)}</td><td>${r.target === null ? "—" : fmtNumber(r.target)}</td><td>${r.achievement_pct === null ? "—" : fmtNumber(r.achievement_pct) + t("٪")}</td>
        <td>${esc(r.recorded_by_name || "")}<br><small class="text-muted">${fmtDateTime(r.recorded_at)}</small></td><td>${esc(r.notes || "")}</td></tr>`).join("")}</tbody></table></div>`
      : `<p class="text-muted mb-0">${t("لا توجد قياسات محفوظة لهذا المؤشر بعد. استخدم «حفظ قياس فترة» لتثبيت القيم المحسوبة لفترة منتهية.")}</p>`,
  });
}

function recordModal(el, ctx) {
  const today = data.as_of;
  const q = new Date(today);
  const qStart = new Date(q.getFullYear(), Math.floor(q.getMonth() / 3) * 3, 1);
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const content = openModal({
    title: t("حفظ قياس فترة"),
    body: `<form id="rec-form" novalidate>
      <p class="small text-muted">${t("يحفظ النظام القيم المحسوبة الآن لجميع المؤشرات (البسط والمقام والنتيجة والمستهدف) كقياس للفترة المحددة. لا يمكن إدخال قيم يدويا.")}</p>
      <div class="row g-3">
        <div class="col-6"><label class="form-label" for="rf-start">${t("بداية الفترة")}</label><input type="date" class="form-control" id="rf-start" name="period_start" value="${iso(qStart)}" required></div>
        <div class="col-6"><label class="form-label" for="rf-end">${t("نهاية الفترة")}</label><input type="date" class="form-control" id="rf-end" name="period_end" value="${esc(today)}" max="${esc(today)}" required></div>
        <div class="col-12"><label class="form-label" for="rf-notes">${t("ملاحظات")}</label><textarea class="form-control" id="rf-notes" name="notes" rows="2" maxlength="2000"></textarea></div>
      </div></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${t("إلغاء")}</button>
             <button type="button" class="btn btn-primary" id="rf-save">${t("حفظ القياس")}</button>`,
  });
  content.querySelector("#rf-save").addEventListener("click", async (ev) => {
    const f = content.querySelector("#rec-form").elements;
    setBusy(ev.currentTarget, true);
    try {
      const r = await api("/kpis/records", { method: "POST", body: { period_start: f.period_start.value, period_end: f.period_end.value, notes: f.notes.value.trim() || null } });
      closeModal();
      toast(`${t("تم حفظ قياس")} ${r.saved} ${t("مؤشر للفترة.")}`);
      render(el, { ctx });
    } catch (e) {
      toast(validationMessage(e), "error");
      setBusy(ev.currentTarget, false);
    }
  });
}

export async function render(el, { ctx, params }) {
  data = await api("/kpis");
  const one = params && params.get("id");
  if (one) return renderOne(el, ctx, one);
  const measured = data.items.filter((k) => k.value !== null).length;
  el.innerHTML = `
    <div class="mh-page-head">
      <div><h1>${t("مؤشرات الأداء")}</h1><p>${data.items.length} ${t("مؤشرا تحتسب آليا من قاعدة البيانات حتى")} ${fmtDate(data.as_of)}${t(". تم قياس")} ${measured} ${t("منها، والمؤشرات التي لا تتوفر بياناتها تظهر «لم يتم القياس» وليس صفرا.")}</p></div>
      <div class="d-flex gap-2">
        ${ctx.has("kpis.manage") && data.scope === "all" ? `<button type="button" class="btn btn-primary btn-sm" id="kpi-record"><i data-lucide="save"></i> ${t("حفظ قياس فترة")}</button>` : ""}
        ${ctx.has("reports.view") ? `<a class="btn btn-outline-primary btn-sm" href="#/reports?code=kpis"><i data-lucide="file-spreadsheet"></i> ${t("تقرير المؤشرات")}</a>` : ""}
      </div>
    </div>
    ${data.scope === "assigned" ? `<div class="alert alert-light border small">${t("تحتسب المؤشرات على السيناريوهات المكلف بها فقط وفق صلاحياتك.")}</div>` : ""}
    <div class="row g-3" id="kpi-grid">${data.items.map((k) => card(k, ctx)).join("")}</div>`;
  icons(el);
  // 2.1.0: a click anywhere on a KPI card (except its buttons) opens the KPI's own page
  el.querySelectorAll("article.mh-kpi").forEach((a) => {
    a.classList.add("mh-clickable");
    a.addEventListener("click", (e) => {
      if (e.target.closest("button, a")) return;
      const k = data.items.find((x) => x.code === a.dataset.kpi);
      if (k) location.hash = `#/kpis?id=${k.id}`;
    });
  });
  el.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => editModal(data.items.find((k) => k.id === b.dataset.edit), el, ctx)));
  el.querySelectorAll("[data-history]").forEach((b) => b.addEventListener("click", () => historyModal(data.items.find((k) => k.id === b.dataset.history))));
  const rec = el.querySelector("#kpi-record");
  if (rec) rec.addEventListener("click", () => recordModal(el, ctx));
}

// ------------------------------------------------------------------ 2.1.0: the KPI's own page
async function renderOne(el, ctx, id) {
  const k = data.items.find((x) => x.id === id);
  if (!k) { location.hash = "#/kpis"; return; }
  const [h, b] = await Promise.all([api(`/kpis/${k.id}/history`), api(`/kpis/${k.id}/scenarios`)]);
  const inBase = b.rows.filter((r) => r.in_base);
  const counted = inBase.filter((r) => r.counted);
  const head = { share: [t("محتسب في البسط")], completeness: [t("الحقول المستوفاة")], days: [t("عدد الأيام")] }[b.kind];
  const rowHtml = (r) => `<tr class="${r.in_base ? "" : "text-muted"}">
      <td dir="ltr" class="text-end small">${esc(r.reference_no || "")}</td>
      <td><a href="#/scenario?id=${esc(r.id)}">${esc(r.name_ar || "")}</a></td>
      <td>${b.kind === "share" ? (r.in_base ? (r.counted ? `<span class="mh-badge ok">${t("نعم")}</span>` : `<span class="mh-badge danger">${t("لا")}</span>`)
          : `<span class="small">${t("خارج المقام (لم يجب عن السؤال)")}</span>`)
        : b.kind === "completeness" ? `${esc(r.detail)}${r.pct === null ? "" : ` (${fmtNumber(r.pct)}${t("٪")})`}` : esc(r.detail)}</td></tr>`;
  el.innerHTML = `
    <nav class="small text-muted mb-1"><a href="#/kpis">${t("مؤشرات الأداء")}</a> › <strong class="text-body">${esc(tn(k))}</strong></nav>
    <div class="mh-page-head"><div><h1>${esc(tn(k))}</h1><p>${esc(k.formula)}</p></div>
      <a class="btn btn-outline-secondary btn-sm" href="#/kpis"><i data-lucide="arrow-right"></i> ${t("كل المؤشرات")}</a></div>
    <div class="row g-3">${card(k, ctx).replace('class="col-md-6 col-xxl-4"', 'class="col-12"')}</div>
    ${head ? `<div class="mh-card mt-3"><div class="mh-card-head"><h2>${t("السيناريوهات المحتسبة")}</h2>
        <span class="small text-muted">${b.kind === "share" ? `${counted.length} ${t("من")} ${inBase.length}` : `${inBase.length} ${t("سيناريو")}`}</span></div>
      <div class="mh-card-body">${b.rows.length ? `<div class="table-responsive"><table class="table mh-table table-sm mb-0">
        <thead><tr><th>${t("الرقم المرجعي")}</th><th>${t("السيناريو")}</th><th>${esc(head[0])}</th></tr></thead>
        <tbody>${b.rows.map(rowHtml).join("")}</tbody></table></div>` : `<p class="text-muted mb-0">${t("لا توجد سيناريوهات محتسبة.")}</p>`}</div></div>`
      : `<div class="alert alert-light border small mt-3">${t("هذا المؤشر يحتسب من الطلبات أو المراحل أو التكليفات، لا من قائمة سيناريوهات.")}</div>`}
    <div class="mh-card mt-3"><div class="mh-card-head"><h2>${t("سجل القياسات")}</h2></div><div class="mh-card-body">
      ${h.items.length ? `<div class="table-responsive"><table class="table table-sm align-middle mb-0">
        <thead><tr><th>${t("الفترة")}</th><th>${t("البسط")}</th><th>${t("المقام")}</th><th>${t("النتيجة")}</th><th>${t("المستهدف")}</th><th>${t("التحقيق")}</th></tr></thead>
        <tbody>${h.items.map((r) => `<tr><td>${esc(r.period_start)} – ${esc(r.period_end)}</td><td>${fmtNumber(r.numerator)}</td><td>${fmtNumber(r.denominator)}</td>
          <td>${val(r.value, k)}</td><td>${r.target === null ? "—" : fmtNumber(r.target)}</td><td>${r.achievement_pct === null ? "—" : fmtNumber(r.achievement_pct) + t("٪")}</td></tr>`).join("")}</tbody></table></div>`
        : `<p class="text-muted mb-0">${t("لا توجد قياسات محفوظة لهذا المؤشر بعد.")}</p>`}</div></div>`;
  icons(el);
  el.querySelectorAll("[data-edit]").forEach((x) => x.addEventListener("click", () => editModal(k, el, ctx)));
  el.querySelectorAll("[data-history]").forEach((x) => x.remove());
}
