import { t as tr, tn } from "../assets/js/i18n.js";
// 2.0.0-b4: change & improvement request detail (process 3) inside the card tab "Change & Improvement Requests":
// request data, impact study, decision (separation of duties), linked meetings / plan / SRS (the development
// components filtered by change_req_id), readiness and closing with a new scenario version and optional handover.
// The server enforces every rule; buttons only follow the "actions" flags it returns.
import { api, upload, validationMessage } from "../assets/js/api.js";
import { closeModal, emptyState, esc, fmtDate, fmtDateTime, fmtNumber, guardModalForm, icons, openModal, setBusy, toast } from "../assets/js/ui.js";
import { CHANGE_SIZE, CHANGE_SOURCE, CHANGE_TYPE, OPP_STATUS, mapBadge, priorityBadge } from "./eval-common.js";
import { renderDevelopment } from "./scenario-development.js";

const ACTIONS = {
  register: tr("تسجيل"), start_study: tr("بدء دراسة الأثر"), approve: tr("اعتماد"), reject: tr("رفض"), defer: tr("تأجيل"),
  resume: tr("استئناف الدراسة"), start: tr("بدء التنفيذ"), cancel: tr("إلغاء"), close: tr("إغلاق"), migrate: tr("ترحيل"),
};
const val = (c, id) => { const v = c.querySelector(id).value.trim(); return v === "" ? null : v; };
const options = (list, selected, placeholder = tr("— اختر —")) =>
  `<option value="">${placeholder}</option>${list.map((o) => `<option value="${esc(o.id)}" ${o.id === selected ? "selected" : ""}>${esc(tn(o))}</option>`).join("")}`;
const mapOptions = (map, selected) => Object.entries(map).map(([k, v]) =>
  `<option value="${k}" ${k === selected ? "selected" : ""}>${esc(Array.isArray(v) ? v[0] : v)}</option>`).join("");

let C = null;

const base = () => `/scenarios/${encodeURIComponent(C.scenarioId)}/changes/${encodeURIComponent(C.changeId)}`;

export async function renderChangeDetail(pane, { scenarioId, changeId, data, opts, canViewDocuments, onBack }) {
  C = { pane, scenarioId, changeId, list: data, opts, canViewDocuments, onBack };
  pane.innerHTML = `<div class="mh-loading">${tr("جار التحميل...")}</div>`;
  C.d = await api(base());
  if (!pane.isConnected) return;
  draw();
}

async function refresh() {
  C.d = await api(base());
  draw();
}

async function run(btn, call, okMsg) {
  if (btn) setBusy(btn, true);
  try {
    C.d = await call();
    closeModal();
    toast(okMsg);
    draw();
  } catch (err) {
    if (btn && btn.isConnected) setBusy(btn, false);
    toast(validationMessage(err), "error");
  }
}

function row(label, value) {
  return `<tr><th class="small text-muted fw-normal" style="width:28%">${label}</th><td>${value}</td></tr>`;
}

function draw() {
  const { pane, d } = C;
  const a = d.actions;
  const r = d.readiness;
  const showLinked = !["proposed"].includes(d.status) && (d.flags.meetings || d.flags.plan || ["completed", "cancelled", "rejected", "deferred"].includes(d.status));
  pane.innerHTML = `
    <div class="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
      <button type="button" class="btn btn-sm btn-outline-secondary" id="cr-back"><i data-lucide="arrow-right"></i> ${tr("العودة إلى القائمة")}</button>
      <div class="d-flex flex-wrap gap-2">
        ${a.edit ? `<button type="button" class="btn btn-sm btn-outline-primary" id="cr-edit">${tr("تعديل البيانات")}</button>` : ""}
        ${a.start_study ? `<button type="button" class="btn btn-sm btn-outline-primary" data-act="start_study">${ACTIONS.start_study}</button>` : ""}
        ${a.study ? `<button type="button" class="btn btn-sm btn-primary" id="cr-study">${tr("دراسة الأثر")}</button>` : ""}
        ${a.approve || a.reject || a.defer ? `<button type="button" class="btn btn-sm btn-gold" id="cr-decide">${tr("قرار الطلب")}</button>` : ""}
        ${a.resume ? `<button type="button" class="btn btn-sm btn-outline-primary" data-act="resume">${ACTIONS.resume}</button>` : ""}
        ${a.start ? `<button type="button" class="btn btn-sm btn-primary" data-act="start">${ACTIONS.start}</button>` : ""}
        ${a.close ? `<button type="button" class="btn btn-sm btn-gold" id="cr-close">${tr("إغلاق الطلب")}</button>` : ""}
        ${a.cancel ? `<button type="button" class="btn btn-sm btn-outline-danger" id="cr-cancel">${tr("إلغاء الطلب")}</button>` : ""}
      </div>
    </div>
    <div class="mh-card p-3 mb-3">
      <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
        <h2 class="h6 mb-0" dir="ltr">${esc(d.request_no || "—")}</h2>${mapBadge(OPP_STATUS, d.status)}
        ${d.change_size ? mapBadge(CHANGE_SIZE, d.change_size) : `<span class="small text-muted">${tr("الحجم لم يحدد")}</span>`}
        ${priorityBadge(d.priority, d.priority_code)}
        ${d.self_approved ? `<span class="mh-badge warn" title="${esc(d.self_approval_reason || "")}">${tr("اعتماد ذاتي")}</span>` : ""}
      </div>
      <table class="table table-sm mb-0"><tbody>
        ${row(tr("الوصف"), esc(d.opportunity))}
        ${row(tr("المصدر"), esc(CHANGE_SOURCE[d.source] || "—") + (d.requesting_entity ? ` – ${esc(d.requesting_entity)}` : ""))}
        ${row(tr("نوع التعديل"), esc(CHANGE_TYPE[d.change_type] || "—"))}
        ${row(tr("المبررات"), esc(d.justification || "—"))}
        ${d.proposed_action ? row(tr("الإجراء المقترح"), esc(d.proposed_action)) : ""}
        ${row(tr("المسؤول والتاريخ المستهدف"), `${esc(d.responsible || "—")} · ${fmtDate(d.target_date)}`)}
        ${d.attachment_id ? row(tr("مرفق"), `<a href="/api/attachments/${esc(d.attachment_id)}/download" target="_blank" rel="noopener">${esc(d.attachment_name || tr("مرفق"))}</a>`) : ""}
        ${row(tr("سجله"), `${esc(d.created_by_name || "—")} · ${fmtDateTime(d.created_at)}`)}
      </tbody></table>
    </div>
    <div class="mh-card p-3 mb-3">
      <h3 class="h6">${tr("دراسة الأثر")}</h3>
      ${d.study_by_name || d.impact_summary ? `<table class="table table-sm mb-0"><tbody>
        ${row(tr("ملخص الأثر"), esc(d.impact_summary || "—"))}
        ${row(tr("الأثر على الأهداف التعليمية"), esc(d.impact_objectives || "—"))}
        ${row(tr("الأثر على وثيقة المتطلبات"), esc(d.impact_srs || "—"))}
        ${row(tr("الأثر على المخطط القصصي"), esc(d.impact_storyboard || "—"))}
        ${row(tr("الأثر على الأجهزة"), esc(d.impact_devices || "—"))}
        ${row(tr("التكلفة والمدة"), `${d.estimated_cost === null ? tr("غير متوفر") : fmtNumber(d.estimated_cost)} · ${d.est_duration_days ?? "—"} ${tr("يوم")}`)}
        ${row(tr("الموارد"), esc(d.resources || "—"))}
        ${row(tr("أعدها"), `${esc(d.study_by_name || "—")} · ${fmtDate(d.study_date)}`)}</tbody></table>`
        : `<p class="text-muted small mb-0">${tr("لم تسجل دراسة الأثر بعد.")}</p>`}
    </div>
    ${d.decision ? `<div class="mh-card p-3 mb-3"><h3 class="h6">${tr("القرار")}</h3>
      <div>${mapBadge(OPP_STATUS, d.decision)} ${esc(d.decided_by_name || "")} · ${fmtDateTime(d.decided_at)}</div>
      ${d.decision_reason ? `<div class="small mt-1">${esc(d.decision_reason)}</div>` : ""}
      ${d.self_approved ? `<div class="small text-warning-emphasis mt-1">${tr("اعتماد ذاتي – السند:")} ${esc(d.self_approval_reason || "")}</div>` : ""}</div>` : ""}
    ${["approved", "in_progress", "completed"].includes(d.status) ? `<div class="mh-card p-3 mb-3"><h3 class="h6">${tr("متطلبات الإغلاق")}</h3>
      <ul class="small mb-0">
        <li>${tr("مراحل الخطة المختبرة بنجاح:")} ${r.phases - r.untested.length - r.failed.length} / ${r.phases}${r.untested.length ? ` – ${tr("لم تختبر:")} ${esc(r.untested.join("، "))}` : ""}${r.failed.length ? ` – ${tr("غير ناجحة:")} ${esc(r.failed.join("، "))}` : ""}</li>
        ${r.major ? `<li>${tr("إصدار معتمد من وثيقة المتطلبات للطلب:")} ${r.srs_approved ? `${tr("نعم")} (${r.srs_version})` : tr("لا")}</li>
        <li>${tr("اختبار قبول معتمد مع الجهة:")} ${r.acceptance_ok ? tr("نعم") : tr("لا")}</li>` : `<li>${tr("تعديل بسيط: لا يتطلب وثيقة متطلبات جديدة ولا اختبار قبول.")}</li>`}
      </ul></div>` : ""}
    ${d.versions.length ? `<div class="mh-card p-3 mb-3"><h3 class="h6">${tr("الإصدار الناتج")}</h3>
      ${d.versions.map((v) => `<div><span class="fw-semibold" dir="ltr">${esc(v.version_label)}</span> · ${fmtDate(v.released_on)}</div>`).join("")}
      ${d.handover ? `<div class="small mt-1">${tr("التسليم:")} ${esc(d.handover.receiving_dept)} – ${esc(d.handover.receiver_name)} · ${fmtDate(d.handover.handover_date)}</div>` : ""}
      ${d.outcome ? `<div class="small text-success mt-1">${tr("النتائج:")} ${esc(d.outcome)}</div>` : ""}</div>` : ""}
    ${showLinked ? `<h3 class="h6 mt-3">${tr("سجلات التنفيذ المرتبطة بالطلب")}</h3><div id="cr-dev"></div>` : ""}
    <div class="mh-card p-3 mb-3"><h3 class="h6">${tr("سجل الحالات")}</h3>
      ${d.history.length ? `<ul class="small mb-0">${d.history.map((h) => `<li>${fmtDateTime(h.occurred_at)} – ${esc(ACTIONS[h.action] || h.action)}: ${esc(tr(OPP_STATUS[h.to_status]?.[0] || h.to_status))} – ${esc(h.user_name || "—")}${h.reason ? ` – ${esc(tr(h.reason))}` : ""}</li>`).join("")}</ul>` : emptyState(tr("لا يوجد سجل."), "history")}
    </div>`;
  icons(pane);
  const on = (sel, fn) => { const b = pane.querySelector(sel); if (b) b.addEventListener("click", fn); };
  on("#cr-back", () => C.onBack());
  on("#cr-edit", () => changeModal({ scenarioId: C.scenarioId, cr: d, gaps: C.list.gaps, opts: C.opts, canViewDocuments: C.canViewDocuments,
    onSaved: (x) => { C.d = x; draw(); } }));
  on("#cr-study", studyModal);
  on("#cr-decide", decisionModal);
  on("#cr-close", closeModalForm);
  on("#cr-cancel", () => reasonModal("cancel", tr("إلغاء الطلب")));
  pane.querySelectorAll("[data-act]").forEach((b) => b.addEventListener("click", () =>
    run(b, () => api(`${base()}/action`, { method: "POST", body: { version: d.version, action: b.dataset.act } }), tr("تم تنفيذ الإجراء."))));
  const box = pane.querySelector("#cr-dev");
  if (box) renderDevelopment(box, { scenarioId: C.scenarioId, changeId: C.changeId, onChange: () => refresh().catch(() => {}) })
    .catch((err) => { box.innerHTML = emptyState(validationMessage(err), "triangle-alert"); icons(box); });
}

// ------------------------------------------------------------------ register / edit
export async function changeModal({ scenarioId, cr, gaps, opts, canViewDocuments, onSaved }) {
  const atts = canViewDocuments ? await api(`/scenarios/${encodeURIComponent(scenarioId)}/attachments`) : [];
  const content = openModal({
    title: cr ? `${tr("تعديل طلب التعديل")} ${cr.request_no || ""}` : tr("تسجيل طلب تعديل أو تحسين"), size: "lg",
    body: `<form id="cr-form" novalidate class="row g-3">
      <div class="col-md-4"><label class="form-label" for="cr-source">${tr("المصدر *")}</label><select class="form-select" id="cr-source">${mapOptions(CHANGE_SOURCE, cr?.source || "requesting_entity")}</select></div>
      <div class="col-md-4"><label class="form-label" for="cr-entity">${tr("الجهة الطالبة")}</label><select class="form-select" id="cr-entity">${options(opts.entity || [], cr?.requesting_entity_id, tr("— بدون —"))}</select></div>
      <div class="col-md-4"><label class="form-label" for="cr-type">${tr("نوع التعديل *")}</label><select class="form-select" id="cr-type" required><option value="">${tr("— اختر —")}</option>${mapOptions(CHANGE_TYPE, cr?.change_type)}</select></div>
      <div class="col-12"><label class="form-label" for="cr-desc">${tr("وصف التعديل المطلوب *")}</label><textarea class="form-control" id="cr-desc" rows="3" maxlength="5000" required>${esc(cr?.opportunity || "")}</textarea></div>
      <div class="col-12"><label class="form-label" for="cr-just">${tr("المبررات")}</label><textarea class="form-control" id="cr-just" rows="2" maxlength="5000">${esc(cr?.justification || "")}</textarea></div>
      <div class="col-md-6"><label class="form-label" for="cr-action">${tr("الإجراء المقترح")}</label><textarea class="form-control" id="cr-action" rows="2" maxlength="5000">${esc(cr?.proposed_action || "")}</textarea></div>
      <div class="col-md-6"><label class="form-label" for="cr-gap">${tr("الفجوة المرتبطة")}</label><select class="form-select" id="cr-gap">
        ${options(gaps.map((g) => ({ id: g.id, name_ar: g.description.slice(0, 80) })), cr?.gap_id, tr("— بدون —"))}</select></div>
      <div class="col-md-4"><label class="form-label" for="cr-pri">${tr("الأولوية *")}</label><select class="form-select" id="cr-pri" required>${options(opts.priority, cr?.priority_id)}</select></div>
      <div class="col-md-4"><label class="form-label" for="cr-resp">${tr("المسؤول عن التنفيذ")}</label><input class="form-control" id="cr-resp" maxlength="200" value="${esc(cr?.responsible || "")}"></div>
      <div class="col-md-4"><label class="form-label" for="cr-date">${tr("التاريخ المستهدف")}</label><input class="form-control" type="date" id="cr-date" value="${esc(cr?.target_date || "")}"></div>
      <div class="col-md-6"><label class="form-label" for="cr-att">${tr("مرفق (من مرفقات السيناريو)")}</label><select class="form-select" id="cr-att">
        ${options(atts.map((x) => ({ id: x.id, name_ar: x.original_name })), cr?.attachment_id, tr("— بدون —"))}</select></div>
      <div class="col-md-6"><label class="form-label" for="cr-file">${tr("أو إرفاق ملف جديد")}</label><input class="form-control" type="file" id="cr-file"></div>
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button><button type="submit" form="cr-form" class="btn btn-primary">${tr("حفظ")}</button>`,
  });
  const form = content.querySelector("#cr-form");
  guardModalForm(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = content.querySelector('button[form="cr-form"]');
    const body = { source: val(content, "#cr-source"), requesting_entity_id: val(content, "#cr-entity"), change_type: val(content, "#cr-type"),
      opportunity: val(content, "#cr-desc"), justification: val(content, "#cr-just"), proposed_action: val(content, "#cr-action"),
      gap_id: val(content, "#cr-gap"), priority_id: val(content, "#cr-pri"), responsible: val(content, "#cr-resp"),
      target_date: val(content, "#cr-date"), attachment_id: val(content, "#cr-att") };
    if (!body.change_type || !body.opportunity || !body.priority_id) { toast(tr("أكمل الحقول الإلزامية: النوع والوصف والأولوية."), "error"); return; }
    if (body.source === "requesting_entity" && !body.requesting_entity_id) { toast(tr("اختر الجهة الطالبة للتعديل."), "error"); return; }
    setBusy(btn, true);
    try {
      const file = content.querySelector("#cr-file").files[0];
      if (file) {
        const fd = new FormData();
        fd.append("file", file);
        fd.append("purpose", "development");
        body.attachment_id = (await upload(`/scenarios/${encodeURIComponent(scenarioId)}/attachments`, fd)).id;
      }
      const path = `/scenarios/${encodeURIComponent(scenarioId)}/changes${cr ? `/${cr.id}` : ""}`;
      if (cr) body.version = cr.version;
      const d = await api(path, { method: cr ? "PUT" : "POST", body });
      closeModal();
      toast(cr ? tr("تم الحفظ.") : `${tr("سجل طلب التعديل")} ${d.request_no}`);
      onSaved(d);
    } catch (err) { setBusy(btn, false); toast(validationMessage(err), "error"); }
  });
}

// ------------------------------------------------------------------ impact study
function studyModal() {
  const d = C.d;
  const ta = (id, label, v) => `<div class="col-md-6"><label class="form-label" for="${id}">${label}</label><textarea class="form-control" id="${id}" rows="2" maxlength="5000">${esc(v || "")}</textarea></div>`;
  const content = openModal({
    title: `${tr("دراسة الأثر")} ${d.request_no || ""}`, size: "lg",
    body: `<form id="st-form" novalidate class="row g-3">
      <div class="col-12"><label class="form-label" for="st-sum">${tr("ملخص الأثر")}</label><textarea class="form-control" id="st-sum" rows="3" maxlength="10000">${esc(d.impact_summary || "")}</textarea></div>
      ${ta("st-obj", tr("الأثر على الأهداف التعليمية"), d.impact_objectives)}${ta("st-srs", tr("الأثر على وثيقة المتطلبات"), d.impact_srs)}
      ${ta("st-sb", tr("الأثر على المخطط القصصي"), d.impact_storyboard)}${ta("st-dev", tr("الأثر على الأجهزة"), d.impact_devices)}
      <div class="col-md-4"><label class="form-label" for="st-cost">${tr("التكلفة التقديرية")}</label><input class="form-control" type="number" min="0" step="0.01" id="st-cost" value="${d.estimated_cost ?? ""}"></div>
      <div class="col-md-4"><label class="form-label" for="st-days">${tr("المدة التقديرية (يوم)")}</label><input class="form-control" type="number" min="0" id="st-days" value="${d.est_duration_days ?? ""}"></div>
      <div class="col-md-4"><label class="form-label" for="st-size">${tr("حجم التعديل")}</label><select class="form-select" id="st-size"><option value="">${tr("— لم يحدد —")}</option>${mapOptions(CHANGE_SIZE, d.change_size)}</select></div>
      <div class="col-12"><label class="form-label" for="st-res">${tr("الموارد المطلوبة")}</label><textarea class="form-control" id="st-res" rows="2" maxlength="5000">${esc(d.resources || "")}</textarea></div>
      <p class="small text-muted mb-0">${tr("الجوهري: يتطلب إصدارا جديدا لوثيقة المتطلبات معتمدا مع الجهة واختبار قبول قبل الإغلاق. البسيط: يتخطاهما.")}</p></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button><button type="submit" form="st-form" class="btn btn-primary">${tr("حفظ الدراسة")}</button>`,
  });
  const form = content.querySelector("#st-form");
  guardModalForm(form);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const days = val(content, "#st-days");
    run(content.querySelector('button[form="st-form"]'), () => api(`${base()}/study`, { method: "PUT", body: {
      version: d.version, change_size: val(content, "#st-size"), impact_summary: val(content, "#st-sum"),
      impact_objectives: val(content, "#st-obj"), impact_srs: val(content, "#st-srs"), impact_storyboard: val(content, "#st-sb"),
      impact_devices: val(content, "#st-dev"), estimated_cost: val(content, "#st-cost"), est_duration_days: days === null ? null : +days,
      resources: val(content, "#st-res") } }), tr("تم حفظ دراسة الأثر."));
  });
}

// ------------------------------------------------------------------ decision (approve / reject / defer)
function decisionModal() {
  const d = C.d;
  const a = d.actions;
  const selfNote = d.sod.is_self && d.sod.mode !== "off";
  const content = openModal({
    title: `${tr("قرار طلب التعديل")} ${d.request_no || ""}`, size: "lg",
    body: `<form id="dc-form" novalidate class="row g-3">
      <div class="col-12 d-flex gap-3 flex-wrap">
        ${a.approve ? `<label><input type="radio" name="dc-act" value="approve" checked> ${tr("اعتماد")}</label>` : ""}
        ${a.reject ? `<label><input type="radio" name="dc-act" value="reject"> ${tr("رفض")}</label>` : ""}
        ${a.defer ? `<label><input type="radio" name="dc-act" value="defer"> ${tr("تأجيل")}</label>` : ""}</div>
      <div class="col-md-6"><label class="form-label" for="dc-size">${tr("حجم التعديل (إلزامي للاعتماد)")}</label><select class="form-select" id="dc-size"><option value="">${tr("— اختر —")}</option>${mapOptions(CHANGE_SIZE, d.change_size)}</select></div>
      <div class="col-md-6"><label class="form-label" for="dc-pri">${tr("الأولوية")}</label><select class="form-select" id="dc-pri">${options(C.opts.priority, d.priority_id)}</select></div>
      <div class="col-12"><label class="form-label" for="dc-reason">${tr("السبب (إلزامي للرفض والتأجيل)")}</label><textarea class="form-control" id="dc-reason" rows="2" maxlength="5000"></textarea></div>
      ${selfNote ? `<div class="col-12"><div class="alert alert-warning small mb-2">${d.sod.mode === "enforce" ? tr("فصل المهام مفعل: لا يجوز لمن سجل طلب التعديل أو درس أثره أن يعتمده.") : tr("أنت من سجل طلب التعديل أو درس أثره. اكتب سند الاعتماد الذاتي للمتابعة.")}</div>
        <label class="form-label" for="dc-self">${tr("سند الاعتماد الذاتي")}</label><textarea class="form-control" id="dc-self" rows="2" maxlength="2000"></textarea></div>` : ""}
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button><button type="submit" form="dc-form" class="btn btn-gold">${tr("تسجيل القرار")}</button>`,
  });
  const form = content.querySelector("#dc-form");
  guardModalForm(form);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const act = (form.querySelector('input[name="dc-act"]:checked') || {}).value;
    if (!act) return;
    const self = form.querySelector("#dc-self");
    run(content.querySelector('button[form="dc-form"]'), () => api(`${base()}/action`, { method: "POST", body: {
      version: d.version, action: act, change_size: val(content, "#dc-size"), priority_id: act === "approve" ? val(content, "#dc-pri") : null,
      reason: val(content, "#dc-reason"), self_approval_reason: self ? (self.value.trim() || null) : null } }), tr("تم تسجيل القرار."));
  });
}

function reasonModal(action, title) {
  const d = C.d;
  const content = openModal({
    title: `${title} ${d.request_no || ""}`,
    body: `<form id="rs-form" novalidate><label class="form-label" for="rs-reason">${tr("السبب *")}</label><textarea class="form-control" id="rs-reason" rows="3" maxlength="5000" required></textarea></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("رجوع")}</button><button type="submit" form="rs-form" class="btn btn-danger">${title}</button>`,
  });
  content.querySelector("#rs-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const reason = val(content, "#rs-reason");
    if (!reason) { toast(tr("السبب مطلوب لهذا الإجراء."), "error"); return; }
    run(content.querySelector('button[form="rs-form"]'), () => api(`${base()}/action`, { method: "POST", body: { version: d.version, action, reason } }), tr("تم تنفيذ الإجراء."));
  });
}

// ------------------------------------------------------------------ close
async function closeModalForm() {
  const d = C.d;
  const [departments, atts] = await Promise.all([api("/departments"), C.canViewDocuments ? api(`/scenarios/${encodeURIComponent(C.scenarioId)}/attachments`) : []]);
  const attOpts = options(atts.map((x) => ({ id: x.id, name_ar: x.original_name })), null, tr("— بدون —"));
  const content = openModal({
    title: `${tr("إغلاق طلب التعديل")} ${d.request_no || ""}`, size: "lg",
    body: `<form id="cl-form" novalidate class="row g-3">
      <div class="col-md-6"><label class="form-label" for="cl-ver">${tr("رقم الإصدار الجديد للسيناريو *")}</label><input class="form-control" id="cl-ver" maxlength="50" required dir="ltr"></div>
      <div class="col-md-6"><label class="form-label" for="cl-date">${tr("تاريخ الإصدار")}</label><input class="form-control" type="date" id="cl-date"></div>
      <div class="col-12"><label class="form-label" for="cl-out">${tr("نتائج التنفيذ *")}</label><textarea class="form-control" id="cl-out" rows="2" maxlength="5000" required></textarea></div>
      <div class="col-md-6"><label class="form-label" for="cl-ev">${tr("الأدلة")}</label><textarea class="form-control" id="cl-ev" rows="2" maxlength="5000"></textarea></div>
      <div class="col-md-6"><label class="form-label" for="cl-att">${tr("مرفق داعم")}</label><select class="form-select" id="cl-att">${attOpts}</select></div>
      <div class="col-12"><label><input type="checkbox" id="cl-hand"> ${tr("تسجيل تسليم للقسم المعني مع الإغلاق")}</label></div>
      <div class="col-12 row g-3 mh-hidden" id="cl-hand-box">
        <div class="col-md-4"><label class="form-label" for="cl-hdate">${tr("تاريخ التسليم")}</label><input class="form-control" type="date" id="cl-hdate"></div>
        <div class="col-md-4"><label class="form-label" for="cl-dept">${tr("القسم المستلم")}</label><select class="form-select" id="cl-dept">${options(departments, null)}</select></div>
        <div class="col-md-4"><label class="form-label" for="cl-recv">${tr("اسم المستلم")}</label><input class="form-control" id="cl-recv" maxlength="150"></div>
        <div class="col-md-6"><label class="form-label" for="cl-min">${tr("محضر التسليم")}</label><select class="form-select" id="cl-min">${attOpts}</select></div>
        <div class="col-md-6 small pt-4"><label><input type="checkbox" id="cl-pkg"> ${tr("حزمة التشغيل")}</label> · <label><input type="checkbox" id="cl-guide"> ${tr("دليل التشغيل")}</label></div>
      </div>
      <p class="small text-muted mb-0">${tr("الإغلاق يضيف الإصدار إلى سجل إصدارات السيناريو ويحدث رقم الإصدار وتاريخ آخر تحديث في البيانات الفنية تلقائيا، دون تغيير مرحلة السيناريو.")}</p></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button><button type="submit" form="cl-form" class="btn btn-gold">${tr("إغلاق الطلب")}</button>`,
  });
  const form = content.querySelector("#cl-form");
  guardModalForm(form);
  const hand = form.querySelector("#cl-hand");
  hand.addEventListener("change", () => form.querySelector("#cl-hand-box").classList.toggle("mh-hidden", !hand.checked));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const body = { version: d.version, version_label: val(content, "#cl-ver"), released_on: val(content, "#cl-date"),
      outcome: val(content, "#cl-out"), evidence: val(content, "#cl-ev"), attachment_id: val(content, "#cl-att") };
    if (!body.version_label || !body.outcome) { toast(tr("أكمل الحقول الإلزامية: رقم الإصدار ونتائج التنفيذ."), "error"); return; }
    if (hand.checked) {
      body.handover = { handover_date: val(content, "#cl-hdate"), receiving_dept_id: val(content, "#cl-dept"), receiver_name: val(content, "#cl-recv"),
        minutes_att_id: val(content, "#cl-min"), item_package: form.querySelector("#cl-pkg").checked, item_op_guide: form.querySelector("#cl-guide").checked };
      if (!body.handover.handover_date || !body.handover.receiving_dept_id || !body.handover.receiver_name) {
        toast(tr("أكمل بيانات التسليم: التاريخ والقسم والمستلم."), "error"); return;
      }
    }
    run(content.querySelector('button[form="cl-form"]'), () => api(`${base()}/close`, { method: "POST", body }), tr("أغلق طلب التعديل وسجل الإصدار الجديد."));
  });
}
