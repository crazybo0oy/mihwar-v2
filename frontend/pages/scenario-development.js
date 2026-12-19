import { t as tr } from "../assets/js/i18n.js";
// 2.0.0-b2: "Development" card tab - meetings, project plan (phases + tests), handover, version history.
// The server enforces every rule (permissions, stage, mandatory minutes, no self-testing, locks); the buttons
// shown here only follow the "can" flags it returns.
import { api, upload, validationMessage } from "../assets/js/api.js";
import { closeModal, emptyState, esc, fmtDate, fmtDateTime, guardModalForm, icons, openModal, setBusy, toast } from "../assets/js/ui.js";
import { mapBadge } from "./eval-common.js";
import { renderSrs } from "./scenario-srs.js";

export const MEETING_TYPES = {
  request: [tr("اجتماع الطلب"), "role"], developers: [tr("اجتماع المطورين"), "role"],
  requirements_approval: [tr("اعتماد المتطلبات"), "demo"], acceptance_test: [tr("اختبار القبول"), "demo"],
  other: [tr("أخرى"), "off"],
};
const RESULTS = { accepted: [tr("معتمد"), "ok"], accepted_with_notes: [tr("معتمد بملاحظات"), "warn"], rejected: [tr("غير معتمد"), "danger"] };
const TEST_RESULTS = { pass: [tr("ناجح"), "ok"], pass_with_notes: [tr("ناجح بملاحظات"), "warn"], fail: [tr("غير ناجح"), "danger"] };
const METHODS = { agile: tr("رشيقة (Agile)"), waterfall: tr("تتابعية (Waterfall)"), other: tr("أخرى") };
const SOURCES = { handover: tr("تسليم"), change: tr("طلب تغيير"), migration: tr("ترحيل")};
const MEETING_STATUS = { open: [tr("مفتوح"), "warn"], closed: [tr("مغلق"), "ok"] };

let D = null;

// 2.0.0-b4: changeId = records linked to a change request (meetings, plan, SRS); the scenario stage never changes.
export async function renderDevelopment(pane, { scenarioId, onStageChange, changeId = null, onChange = null }) {
  D = { pane, scenarioId, onStageChange, changeId, onChange };
  pane.innerHTML = `<div class="mh-loading">${tr("جار التحميل...")}</div>`;
  const [data, departments] = await Promise.all([api(`/scenarios/${encodeURIComponent(scenarioId)}/development`, { query: { change_req_id: changeId } }), api("/departments")]);
  if (!pane.isConnected) return;
  D.data = data;
  D.departments = departments;
  draw();
}

const url = (p = "") => `/scenarios/${encodeURIComponent(D.scenarioId)}${p}${D.changeId && !p.startsWith("/attachments") ? `?change_req_id=${encodeURIComponent(D.changeId)}` : ""}`;

async function run(btn, call, okMsg) {
  if (btn) setBusy(btn, true);
  const before = D.data.stage;
  try {
    D.data = await call();
    closeModal();
    toast(okMsg);
    draw();
    if (D.data.stage !== before && D.onStageChange) D.onStageChange();
    if (D.onChange) D.onChange();
    return true;
  } catch (err) {
    if (btn && btn.isConnected) setBusy(btn, false);
    toast(validationMessage(err), "error");
    return false;
  }
}

function yesNo(v) { return v === true ? tr("نعم") : v === false ? tr("لا") : "—"; }

function attLink(id, name) {
  if (!id) return "—";
  return `<a href="/api/attachments/${esc(id)}/download" target="_blank" rel="noopener"><i data-lucide="paperclip"></i> ${esc(name || tr("مرفق"))}</a>`;
}

function versionsCard(d) {
  return `<div class="mh-card p-3 mb-3">
    <h2 class="h6 mb-2">${tr("سجل إصدارات السيناريو (")}${d.versions.length})</h2>
    ${d.versions.length ? `<div class="table-responsive"><table class="table mh-table mb-0" aria-label="${tr("سجل الإصدارات")}">
      <thead><tr><th>${tr("الإصدار")}</th><th>${tr("التاريخ")}</th><th>${tr("المصدر")}</th><th>${tr("الملخص")}</th></tr></thead>
      <tbody>${d.versions.map((v) => `<tr><td class="fw-semibold" dir="ltr">${esc(v.version_label)}</td><td class="small">${fmtDate(v.released_on)}</td>
        <td>${esc(SOURCES[v.source] || v.source)}</td><td class="small">${esc(tr(v.summary || ""))}</td></tr>`).join("")}</tbody></table></div>`
      : emptyState(d.mode === "versions" ? tr("لا توجد إصدارات مسجلة لهذا السيناريو.") : tr("لا توجد إصدارات مسجلة بعد. يسجل الإصدار الأول تلقائيا عند التسليم."), "git-branch")}
  </div>`;
}

function draw() {
  const { pane, data: d } = D;
  const isChange = d.mode === "change";
  if (d.mode !== "full" && !isChange) {
    pane.innerHTML = `${d.mode === "versions" ? `<div class="alert alert-light border small">${tr("هذه البطاقة لسيناريو قائم (حصر): تعرض وثيقة المتطلبات (SRS) وسجل الإصدارات. سجل التطوير متاح لطلبات التصميم المعتمدة للتنفيذ.")}</div>` : ""}${d.mode === "versions" ? `<div id="dv-srs"></div>` : ""}${versionsCard(d)}`;
    icons(pane);
    const box = pane.querySelector("#dv-srs");
    if (box) renderSrs(box, { scenarioId: D.scenarioId }).catch((err) => toast(validationMessage(err), "error"));
    return;
  }
  const c = d.can;
  const canAddMeeting = c.meetings || c.acceptance;
  pane.innerHTML = `
    ${isChange ? "" : `<div class="mh-section-info small text-muted mb-2">${tr("سجلات العملية (الاجتماعات ووثيقة المتطلبات والخطة والتسليم) مستقلة عن حالة توثيق البطاقة ولا يمنعها اعتماد البطاقة. الاجتماع المغلق يقفل، والتصحيح بسجل بديل يشير إلى الأصل.")}</div>`}
    <div class="mh-card p-3 mb-3">
      <div class="d-flex justify-content-between align-items-center mb-2"><h2 class="h6 mb-0">${tr("الاجتماعات (")}${d.meetings.length})</h2>
        ${canAddMeeting ? `<button type="button" class="btn btn-sm btn-primary" id="dv-mtg-add"><i data-lucide="plus"></i> ${tr("تسجيل اجتماع")}</button>` : ""}</div>
      ${d.meetings.length ? `<div class="table-responsive"><table class="table mh-table mb-0" aria-label="${tr("الاجتماعات")}">
        <thead><tr><th>${tr("التاريخ")}</th><th>${tr("النوع")}</th><th>${tr("الموضوع والقرارات")}</th><th>${tr("ممثل الجهة")}</th><th>${tr("النتيجة")}</th><th>${tr("الحالة")}</th><th>${tr("المحضر")}</th><th></th></tr></thead>
        <tbody>${d.meetings.map((m, i) => {
          const mine = m.meeting_type === "acceptance_test" ? c.acceptance : c.meetings;
          return `<tr>
          <td class="small text-nowrap">${fmtDate(m.meeting_date)}</td><td>${mapBadge(MEETING_TYPES, m.meeting_type)}</td>
          <td>${m.subject ? `<div class="fw-semibold">${esc(m.subject)}</div>` : ""}${m.decisions ? `<div class="small">${esc(m.decisions)}</div>` : ""}
            ${m.attendees ? `<div class="small text-muted">${tr("الحضور:")} ${esc(m.attendees)}</div>` : ""}
            ${m.replaces_id ? `<div class="small text-muted">${tr("سجل بديل لاجتماع سابق")}</div>` : ""}
            ${m.replaced_by ? `<div class="small text-warning-emphasis">${tr("صحح بسجل بديل")}</div>` : ""}</td>
          <td class="small">${esc(m.entity_rep_name || "—")}${m.entity_rep_role ? ` · ${esc(m.entity_rep_role)}` : ""}</td>
          <td>${m.result ? mapBadge(RESULTS, m.result) : "—"}</td>
          <td>${mapBadge(MEETING_STATUS, m.status)}${m.closed_by_name ? `<div class="small text-muted">${esc(m.closed_by_name)} · ${fmtDateTime(m.closed_at)}</div>` : ""}</td>
          <td class="small">${attLink(m.minutes_att_id, m.minutes_name)}</td>
          <td class="text-nowrap">${mine && m.status === "open" ? `<button type="button" class="btn btn-sm btn-link" data-mtg-edit="${i}">${tr("تعديل")}</button>
            <button type="button" class="btn btn-sm btn-gold" data-mtg-close="${i}">${tr("إغلاق")}</button>
            <button type="button" class="btn btn-sm btn-link text-danger" data-mtg-del="${i}">${tr("حذف")}</button>` : ""}
            ${mine && m.status === "closed" && !m.replaced_by ? `<button type="button" class="btn btn-sm btn-link" data-mtg-reopen="${i}">${tr("إعادة فتح الاجتماع")}</button>` : ""}</td></tr>`;
        }).join("")}</tbody></table></div>` : emptyState(tr("لم تسجل اجتماعات."), "users")}
    </div>
    <div id="dv-srs"></div>
    <div class="mh-card p-3 mb-3">
      <h2 class="h6 mb-2">${tr("خطة المشروع")}</h2>
      <form id="dv-plan" class="row g-2 align-items-end mb-3" novalidate>
        <div class="col-md-3"><label class="form-label" for="dv-method">${tr("منهجية التطوير")}</label>
          <select class="form-select" id="dv-method" ${c.manage ? "" : "disabled"}><option value="">${tr("— اختر —")}</option>
          ${Object.entries(METHODS).map(([k, l]) => `<option value="${k}" ${d.plan.methodology === k ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></div>
        <div class="col-md-7"><label class="form-label" for="dv-plan-notes">${tr("ملاحظات الخطة")}</label>
          <input class="form-control" id="dv-plan-notes" maxlength="10000" value="${esc(d.plan.notes || "")}" ${c.manage ? "" : "disabled"}></div>
        ${c.manage ? `<div class="col-md-2"><button type="submit" class="btn btn-primary w-100"><i data-lucide="save"></i> ${tr("حفظ الخطة")}</button></div>` : ""}
      </form>
      <div class="d-flex justify-content-between align-items-center mb-2"><h3 class="h6 mb-0">${tr("مراحل الخطة (")}${d.phases.length})</h3>
        ${c.manage ? `<button type="button" class="btn btn-sm btn-primary" id="dv-ph-add"><i data-lucide="plus"></i> ${tr("إضافة مرحلة")}</button>` : ""}</div>
      ${d.phases.length ? `<div class="table-responsive"><table class="table mh-table mb-0" aria-label="${tr("مراحل الخطة")}">
        <thead><tr><th>#</th><th>${tr("المرحلة والمخرج الرئيسي")}</th><th>${tr("المخطط")}</th><th>${tr("الفعلي")}</th><th>${tr("المسؤول")}</th><th>${tr("نتيجة الاختبار")}</th><th>${tr("مشاركة الجهة")}</th><th>${tr("مرفق")}</th><th></th></tr></thead>
        <tbody>${d.phases.map((p, i) => `<tr class="${p.late ? "mh-row-overdue" : ""}">
          <td>${i + 1}</td>
          <td><div class="fw-semibold">${esc(p.name)}</div>${p.deliverable ? `<div class="small">${esc(p.deliverable)}</div>` : ""}${p.notes ? `<div class="small text-muted">${esc(p.notes)}</div>` : ""}</td>
          <td class="small text-nowrap">${fmtDate(p.planned_start)} – ${fmtDate(p.planned_end)}${p.late ? ` <span class="text-danger fw-semibold">${tr("متأخرة")}</span>` : ""}</td>
          <td class="small text-nowrap">${fmtDate(p.actual_start)} – ${fmtDate(p.actual_end)}</td>
          <td class="small">${esc(p.responsible_name || "—")}</td>
          <td>${p.test_result ? `${mapBadge(TEST_RESULTS, p.test_result)}<div class="small text-muted">${esc(p.tested_by_name || "")} · ${fmtDate(p.test_date)}</div>${p.test_notes ? `<div class="small">${esc(p.test_notes)}</div>` : ""}` : `<span class="text-muted small">${tr("لم تختبر")}</span>`}</td>
          <td class="small">${yesNo(p.entity_joined)}</td>
          <td class="small">${attLink(p.attachment_id, p.attachment_name)}</td>
          <td class="text-nowrap">${p.can_test ? `<button type="button" class="btn btn-sm btn-gold" data-ph-test="${i}">${tr("تسجيل الاختبار")}</button>` : ""}
            ${c.manage ? `<button type="button" class="btn btn-sm btn-link" data-ph-edit="${i}">${tr("تعديل")}</button>
            ${p.test_result ? "" : `<button type="button" class="btn btn-sm btn-link text-danger" data-ph-del="${i}">${tr("حذف")}</button>`}` : ""}
            ${p.test_result && p.can_test ? `<button type="button" class="btn btn-sm btn-link text-danger" data-ph-clear="${i}">${tr("مسح النتيجة")}</button>` : ""}</td></tr>`).join("")}</tbody></table></div>`
        : emptyState(tr("لم تضف مراحل. الخطة مراحل فقط دون مهام تفصيلية."), "list-checks")}
    </div>
    ${isChange ? "" : `<div class="mh-card p-3 mb-3">
      <h2 class="h6 mb-2">${tr("تسليم السيناريو للقسم المعني")}</h2>
      ${handoverHtml(d)}
    </div>
    ${versionsCard(d)}`}`;
  icons(pane);
  renderSrs(pane.querySelector("#dv-srs"), { scenarioId: D.scenarioId, changeId: D.changeId }).catch((err) => toast(validationMessage(err), "error"));
  const on = (sel, fn) => { const b = pane.querySelector(sel); if (b) b.addEventListener("click", fn); };
  on("#dv-mtg-add", () => meetingModal(null));
  on("#dv-ph-add", () => phaseModal(null));
  pane.querySelectorAll("[data-mtg-edit]").forEach((b) => b.addEventListener("click", () => meetingModal(d.meetings[+b.dataset.mtgEdit])));
  pane.querySelectorAll("[data-mtg-fix]").forEach((b) => b.addEventListener("click", () => meetingModal(null, d.meetings[+b.dataset.mtgFix])));
  pane.querySelectorAll("[data-mtg-reopen]").forEach((b) => b.addEventListener("click", () => {
    const m = d.meetings[+b.dataset.mtgReopen];
    run(b, () => api(url(`/meetings/${m.id}/reopen`), { method: "POST", body: { version: m.version } }), tr("أعيد فتح الاجتماع."));
  }));
  pane.querySelectorAll("[data-ph-clear]").forEach((b) => b.addEventListener("click", () => {
    const p = d.phases[+b.dataset.phClear];
    run(b, () => api(url(`/plan/phases/${p.id}/test/clear`), { method: "POST", body: { version: p.version } }), tr("تم مسح نتيجة الاختبار."));
  }));
  pane.querySelectorAll("[data-mtg-close]").forEach((b) => b.addEventListener("click", () => closeMeetingModal(d.meetings[+b.dataset.mtgClose])));
  pane.querySelectorAll("[data-mtg-del]").forEach((b) => b.addEventListener("click", () => {
    const m = d.meetings[+b.dataset.mtgDel];
    run(b, () => api(url(`/meetings/${m.id}/archive`), { method: "POST", body: { version: m.version } }), tr("تم حذف الاجتماع."));
  }));
  pane.querySelectorAll("[data-ph-edit]").forEach((b) => b.addEventListener("click", () => phaseModal(d.phases[+b.dataset.phEdit])));
  pane.querySelectorAll("[data-ph-test]").forEach((b) => b.addEventListener("click", () => testModal(d.phases[+b.dataset.phTest])));
  pane.querySelectorAll("[data-ph-del]").forEach((b) => b.addEventListener("click", () => {
    const p = d.phases[+b.dataset.phDel];
    run(b, () => api(url(`/plan/phases/${p.id}/archive`), { method: "POST", body: { version: p.version } }), tr("تم حذف المرحلة."));
  }));
  const plan = pane.querySelector("#dv-plan");
  plan.addEventListener("submit", (e) => {
    e.preventDefault();
    run(plan.querySelector('button[type="submit"]'), () => api(url("/plan"), { method: "PUT", body: {
      version: d.plan.version, methodology: plan.querySelector("#dv-method").value || null,
      notes: plan.querySelector("#dv-plan-notes").value.trim() || null } }), tr("تم حفظ الخطة."));
  });
  const hf = pane.querySelector("#dv-hand");
  if (hf) hf.addEventListener("submit", (e) => { e.preventDefault(); submitHandover(hf); });
}

// ------------------------------------------------------------------ minutes / evidence picker
function attPicker(id, current, label, required) {
  const list = D.data.attachments;
  return `<label class="form-label" for="${id}">${esc(label)}${required ? ` <span class="text-danger">*</span>` : ""}</label>
    <select class="form-select mb-1" id="${id}"><option value="">${tr("— بدون —")}</option>
      ${list.map((a) => `<option value="${esc(a.id)}" ${a.id === current ? "selected" : ""}>${esc(a.name)}</option>`).join("")}</select>
    ${D.data.can.upload ? `<input type="file" class="form-control form-control-sm" id="${id}-file" accept=".pdf,.png,.jpg,.jpeg,.webp,.docx,.doc">
    <div class="form-text">${tr("اختر مرفقا من مرفقات البطاقة أو ارفع ملفا جديدا (يفضل PDF للمحضر الموقع).")}</div>` : ""}`;
}

async function pickedAttachment(root, id) {
  const file = root.querySelector(`#${id}-file`);
  if (file && file.files.length) {
    const fd = new FormData();
    fd.append("file", file.files[0]);
    fd.append("purpose", "development");
    const a = await upload(url("/attachments"), fd);
    return a.id;
  }
  return root.querySelector(`#${id}`).value || null;
}

// ------------------------------------------------------------------ meetings
function meetingModal(m, replaces = null) {
  const c = D.data.can;
  const src = m || replaces || {};
  const types = Object.entries(MEETING_TYPES).filter(([k]) => (k === "acceptance_test" ? c.acceptance && c.acceptance_meeting !== false
    : c.meetings && (k !== "requirements_approval" || c.req_approval !== false)));
  const fixedType = !!replaces;
  const content = openModal({
    title: m ? tr("تعديل اجتماع") : replaces ? tr("سجل بديل لاجتماع مغلق") : tr("تسجيل اجتماع"), size: "lg",
    body: `<form id="mtg-form" novalidate class="row g-2">
      ${replaces ? `<div class="col-12"><div class="alert alert-light border small mb-1">${tr("الاجتماع الأصلي مغلق ولا يعدل. هذا السجل يحل محله ويشير إليه.")}</div></div>` : ""}
      <div class="col-md-6"><label class="form-label" for="mtg-type">${tr("نوع الاجتماع")}</label>
        <select class="form-select" id="mtg-type" ${fixedType ? "disabled" : ""}>${types.map(([k, [l]]) => `<option value="${k}" ${src.meeting_type === k ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></div>
      <div class="col-md-6"><label class="form-label" for="mtg-date">${tr("تاريخ الاجتماع")}</label>
        <input type="date" class="form-control" id="mtg-date" required value="${esc(src.meeting_date || new Date().toISOString().slice(0, 10))}"></div>
      <div class="col-12"><label class="form-label" for="mtg-subject">${tr("الموضوع")}</label><input class="form-control" id="mtg-subject" maxlength="200" value="${esc(src.subject || "")}"></div>
      <div class="col-12"><label class="form-label" for="mtg-att">${tr("الحضور")}</label><textarea class="form-control" id="mtg-att" rows="2" maxlength="5000">${esc(src.attendees || "")}</textarea></div>
      <div class="col-md-6"><label class="form-label" for="mtg-rep">${tr("اسم ممثل الجهة الطالبة")}</label><input class="form-control" id="mtg-rep" maxlength="150" value="${esc(src.entity_rep_name || "")}"></div>
      <div class="col-md-6"><label class="form-label" for="mtg-role">${tr("صفة ممثل الجهة")}</label><input class="form-control" id="mtg-role" maxlength="150" value="${esc(src.entity_rep_role || "")}"></div>
      <div class="col-12"><label class="form-label" for="mtg-dec">${tr("القرارات")}</label><textarea class="form-control" id="mtg-dec" rows="3" maxlength="20000">${esc(src.decisions || "")}</textarea></div>
      <div class="col-12">${attPicker("mtg-min", m ? m.minutes_att_id : null, tr("المحضر"), false)}
        <div class="form-text">${tr("يفضل إرفاق المحضر الموقع لاجتماع اعتماد المتطلبات واجتماع اختبار القبول (اختياري).")}</div></div>
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="mtg-form" class="btn btn-primary" id="mtg-ok">${tr("حفظ")}</button>`,
  });
  const form = content.querySelector("#mtg-form");
  guardModalForm(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = content.querySelector("#mtg-ok");
    const v = (id) => content.querySelector(id).value.trim() || null;
    if (!v("#mtg-date")) { toast(tr("حدد تاريخ الاجتماع."), "error"); return; }
    setBusy(btn, true);
    let att;
    try { att = await pickedAttachment(content, "mtg-min"); } catch (err) { setBusy(btn, false); toast(validationMessage(err), "error"); return; }
    const body = {
      meeting_type: content.querySelector("#mtg-type").value, meeting_date: v("#mtg-date"), subject: v("#mtg-subject"),
      attendees: v("#mtg-att"), entity_rep_name: v("#mtg-rep"), entity_rep_role: v("#mtg-role"), decisions: v("#mtg-dec"),
      minutes_att_id: att,
    };
    setBusy(btn, false);
    if (m) run(btn, () => api(url(`/meetings/${m.id}`), { method: "PUT", body: { ...body, version: m.version } }), tr("تم حفظ الاجتماع."));
    else run(btn, () => api(url("/meetings"), { method: "POST", body: { ...body, replaces_id: replaces ? replaces.id : null } }), tr("تم تسجيل الاجتماع."));
  });
}

function closeMeetingModal(m) {
  const acc = m.meeting_type === "acceptance_test";
  const needMin = false; // 2.1.0 (personal use): signed minutes are recommended, not required
  const content = openModal({
    title: `${tr("إغلاق الاجتماع")}: ${MEETING_TYPES[m.meeting_type][0]}`,
    body: `<form id="mc-form" novalidate>
      <div class="alert alert-warning small">${tr("بعد الإغلاق يقفل الاجتماع ومحضره، ولا يعدل أو يحذف. التصحيح بسجل بديل.")}</div>
      ${acc ? `<label class="form-label" for="mc-result">${tr("نتيجة اختبار القبول")} <span class="text-danger">*</span></label>
        <select class="form-select mb-3" id="mc-result" required><option value="">${tr("— اختر —")}</option>
        ${Object.entries(RESULTS).map(([k, [l]]) => `<option value="${k}">${esc(l)}</option>`).join("")}</select>` : ""}
      ${attPicker("mc-min", m.minutes_att_id, needMin ? tr("المحضر الموقع") : tr("المحضر"), needMin)}
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="mc-form" class="btn btn-gold" id="mc-ok">${tr("إغلاق الاجتماع")}</button>`,
  });
  content.querySelector("#mc-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = content.querySelector("#mc-ok");
    const result = acc ? content.querySelector("#mc-result").value : null;
    if (acc && !result) { toast(tr("حدد نتيجة اختبار القبول."), "error"); return; }
    setBusy(btn, true);
    let att;
    try { att = await pickedAttachment(content, "mc-min"); } catch (err) { setBusy(btn, false); toast(validationMessage(err), "error"); return; }
    if (needMin && !att) { setBusy(btn, false); toast(tr("المحضر الموقع إلزامي لهذا النوع من الاجتماعات."), "error"); return; }
    setBusy(btn, false);
    run(btn, () => api(url(`/meetings/${m.id}/close`), { method: "POST", body: { version: m.version, result: result || null, minutes_att_id: att } }), tr("تم إغلاق الاجتماع."));
  });
}

// ------------------------------------------------------------------ phases
function phaseModal(p) {
  const s = p || {};
  const users = D.data.users;
  const date = (id, label, val) => `<div class="col-md-3"><label class="form-label" for="${id}">${label}</label><input type="date" class="form-control" id="${id}" value="${esc(val || "")}"></div>`;
  const content = openModal({
    title: p ? tr("تعديل مرحلة") : tr("إضافة مرحلة"), size: "lg",
    body: `<form id="ph-form" novalidate class="row g-2">
      <div class="col-md-8"><label class="form-label" for="ph-name">${tr("اسم المرحلة")} <span class="text-danger">*</span></label><input class="form-control" id="ph-name" maxlength="200" required value="${esc(s.name || "")}"></div>
      <div class="col-md-4"><label class="form-label" for="ph-resp">${tr("المسؤول عن التنفيذ")}</label>
        <select class="form-select" id="ph-resp"><option value="">${tr("— بدون —")}</option>${users.map((u) => `<option value="${esc(u.id)}" ${u.id === s.responsible_id ? "selected" : ""}>${esc(u.full_name)}</option>`).join("")}</select></div>
      <div class="col-12"><label class="form-label" for="ph-del">${tr("المخرج الرئيسي")}</label><textarea class="form-control" id="ph-del" rows="2" maxlength="5000">${esc(s.deliverable || "")}</textarea></div>
      ${date("ph-ps", tr("البداية المخططة"), s.planned_start)}${date("ph-pe", tr("النهاية المخططة"), s.planned_end)}
      ${date("ph-as", tr("البداية الفعلية"), s.actual_start)}${date("ph-ae", tr("النهاية الفعلية"), s.actual_end)}
      <div class="col-12"><label class="form-label" for="ph-notes">${tr("ملاحظات")}</label><textarea class="form-control" id="ph-notes" rows="2" maxlength="5000">${esc(s.notes || "")}</textarea></div>
      <div class="col-12">${attPicker("ph-att", s.attachment_id, tr("مرفق"), false)}</div>
      <div class="col-12 form-text">${tr("المسؤول عن تنفيذ المرحلة لا يسجل نتيجة اختبارها.")}</div>
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="ph-form" class="btn btn-primary" id="ph-ok">${tr("حفظ")}</button>`,
  });
  const form = content.querySelector("#ph-form");
  guardModalForm(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const v = (id) => content.querySelector(id).value.trim() || null;
    if (!v("#ph-name")) { toast(tr("اكتب اسم المرحلة."), "error"); return; }
    const btn = content.querySelector("#ph-ok");
    setBusy(btn, true);
    let att;
    try { att = await pickedAttachment(content, "ph-att"); } catch (err) { setBusy(btn, false); toast(validationMessage(err), "error"); return; }
    setBusy(btn, false);
    const body = { name: v("#ph-name"), deliverable: v("#ph-del"), planned_start: v("#ph-ps"), planned_end: v("#ph-pe"),
      actual_start: v("#ph-as"), actual_end: v("#ph-ae"), responsible_id: v("#ph-resp"), notes: v("#ph-notes"), attachment_id: att };
    if (p) run(btn, () => api(url(`/plan/phases/${p.id}`), { method: "PUT", body: { ...body, version: p.version } }), tr("تم حفظ المرحلة."));
    else run(btn, () => api(url("/plan/phases"), { method: "POST", body }), tr("تمت إضافة المرحلة."));
  });
}

function testModal(p) {
  const content = openModal({
    title: `${tr("نتيجة اختبار المرحلة")}: ${p.name}`,
    body: `<form id="pt-form" novalidate>
      <div class="small text-muted mb-2">${tr("تسجل النتيجة باسمك بصفتك المختبر.")}</div>
      <label class="form-label" for="pt-result">${tr("نتيجة الاختبار")} <span class="text-danger">*</span></label>
      <select class="form-select mb-2" id="pt-result">${Object.entries(TEST_RESULTS).map(([k, [l]]) => `<option value="${k}" ${p.test_result === k ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>
      <label class="form-label" for="pt-date">${tr("تاريخ الاختبار")}</label>
      <input type="date" class="form-control mb-2" id="pt-date" value="${esc(p.test_date || new Date().toISOString().slice(0, 10))}">
      <div class="form-check mb-2"><input class="form-check-input" type="checkbox" id="pt-entity" ${p.entity_joined ? "checked" : ""}>
        <label class="form-check-label" for="pt-entity">${tr("شاركت الجهة الطالبة في الاختبار")}</label></div>
      <label class="form-label" for="pt-notes">${tr("ملاحظات الاختبار")}</label>
      <textarea class="form-control mb-2" id="pt-notes" rows="3" maxlength="5000">${esc(p.test_notes || "")}</textarea>
      ${attPicker("pt-att", p.attachment_id, tr("مرفق (تقرير الاختبار)"), false)}
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="pt-form" class="btn btn-gold" id="pt-ok">${tr("حفظ النتيجة")}</button>`,
  });
  content.querySelector("#pt-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = content.querySelector("#pt-ok");
    setBusy(btn, true);
    let att;
    try { att = await pickedAttachment(content, "pt-att"); } catch (err) { setBusy(btn, false); toast(validationMessage(err), "error"); return; }
    setBusy(btn, false);
    run(btn, () => api(url(`/plan/phases/${p.id}/test`), { method: "POST", body: {
      version: p.version, test_result: content.querySelector("#pt-result").value, test_date: content.querySelector("#pt-date").value || null,
      entity_joined: content.querySelector("#pt-entity").checked, test_notes: content.querySelector("#pt-notes").value.trim() || null,
      attachment_id: att } }), tr("تم تسجيل نتيجة الاختبار."));
  });
}

// ------------------------------------------------------------------ handover
const ITEMS = [["item_package", tr("حزمة السيناريو")], ["item_op_guide", tr("دليل التشغيل")], ["item_trainer_guide", tr("دليل المدرب")], ["item_source_files", tr("الملفات المصدرية")]];

function handoverHtml(d) {
  const h = d.handover;
  if (h) {
    return `<dl class="row small mb-0">
      <dt class="col-sm-3">${tr("تاريخ التسليم")}</dt><dd class="col-sm-9">${fmtDate(h.handover_date)}</dd>
      <dt class="col-sm-3">${tr("القسم المستلم")}</dt><dd class="col-sm-9">${esc(h.receiving_dept)}</dd>
      <dt class="col-sm-3">${tr("اسم المستلم")}</dt><dd class="col-sm-9">${esc(h.receiver_name)}</dd>
      <dt class="col-sm-3">${tr("المسلمات")}</dt><dd class="col-sm-9">${ITEMS.filter(([k]) => h[k]).map(([, l]) => esc(l)).join("، ") || "—"}${h.item_other ? `، ${esc(h.item_other)}` : ""}</dd>
      <dt class="col-sm-3">${tr("الإصدار")}</dt><dd class="col-sm-9"><span dir="ltr">${esc(h.version_label)}</span></dd>
      <dt class="col-sm-3">${tr("المحضر")}</dt><dd class="col-sm-9">${attLink(h.minutes_att_id, h.minutes_name)}</dd>
      ${h.notes ? `<dt class="col-sm-3">${tr("ملاحظات")}</dt><dd class="col-sm-9">${esc(h.notes)}</dd>` : ""}
      ${h.override_reason ? `<dt class="col-sm-3">${tr("تجاوز شرط القبول")}</dt><dd class="col-sm-9"><span class="mh-badge warn">${tr("تجاوز مسبب")}</span> ${esc(h.override_reason)}</dd>` : ""}
      <dt class="col-sm-3">${tr("سجله")}</dt><dd class="col-sm-9">${esc(h.created_by_name || "—")} · ${fmtDateTime(h.created_at)}</dd></dl>`;
  }
  if (!d.can.handover) {
    return `<p class="text-muted small mb-0">${d.stage === "approved_for_execution" ? tr("يتاح التسليم بعد بدء التطوير.") : tr("لم يسجل التسليم بعد.")}</p>`;
  }
  const today = new Date().toISOString().slice(0, 10);
  return `${d.srs_approved ? "" : `<div class="alert alert-warning small">${tr("تنبيه: لا توجد وثيقة متطلبات (SRS) معتمدة لهذا الطلب. يمكن التسليم، لكن يفضل اعتماد الوثيقة أولا.")}</div>`}
    ${d.acceptance_ok ? `<div class="alert alert-success small">${tr("يوجد اجتماع اختبار قبول مغلق بنتيجة معتمدة.")}</div>`
    : `<div class="alert alert-warning small">${tr("لا يوجد اجتماع اختبار قبول مغلق بنتيجة \"معتمد\" أو \"معتمد بملاحظات\". يمكنك التسليم دونه، ويسجل ذلك في السجل.")}</div>`}
    <form id="dv-hand" class="row g-2" novalidate>
      <div class="col-md-3"><label class="form-label" for="hd-date">${tr("تاريخ التسليم")} <span class="text-danger">*</span></label><input type="date" class="form-control" id="hd-date" required value="${today}"></div>
      <div class="col-md-5"><label class="form-label" for="hd-dept">${tr("القسم المستلم")} <span class="text-danger">*</span></label>
        <select class="form-select" id="hd-dept" required><option value="">${tr("— اختر —")}</option>${D.departments.map((x) => `<option value="${esc(x.id)}">${esc(x.name_ar)}</option>`).join("")}</select></div>
      <div class="col-md-4"><label class="form-label" for="hd-recv">${tr("اسم المستلم")} <span class="text-danger">*</span></label><input class="form-control" id="hd-recv" maxlength="150" required></div>
      <div class="col-12"><span class="form-label d-block">${tr("المسلمات")}</span>${ITEMS.map(([k, l]) => `<div class="form-check form-check-inline"><input class="form-check-input" type="checkbox" id="hd-${k}"><label class="form-check-label" for="hd-${k}">${esc(l)}</label></div>`).join("")}</div>
      <div class="col-md-8"><label class="form-label" for="hd-other">${tr("مسلمات أخرى")}</label><input class="form-control" id="hd-other" maxlength="500"></div>
      <div class="col-md-4"><label class="form-label" for="hd-ver">${tr("رقم الإصدار")}</label><input class="form-control" id="hd-ver" maxlength="50" value="1.0" dir="ltr"></div>
      <div class="col-12"><label class="form-label" for="hd-notes">${tr("ملاحظات")}</label><textarea class="form-control" id="hd-notes" rows="2" maxlength="5000"></textarea></div>
      <div class="col-12">${attPicker("hd-min", null, tr("محضر التسليم"), false)}</div>
      ${d.acceptance_ok ? "" : d.can.override_handover ? `<div class="col-12"><label class="form-label" for="hd-ovr">${tr("ملاحظة على التسليم دون اختبار قبول (اختيارية)")}</label><textarea class="form-control" id="hd-ovr" rows="2" maxlength="5000"></textarea></div>` : ""}
      <div class="col-12"><div class="small text-muted mb-2">${tr("عند التسليم: تنتقل المرحلة إلى \"في الخدمة\"، والحالة التشغيلية إلى \"فعال\"، ويسجل الإصدار في سجل الإصدارات، وتملأ تواريخ التطوير وأول تشغيل إن كانت فارغة.")}</div>
        <button type="submit" class="btn btn-gold" ${d.acceptance_ok || d.can.override_handover ? "" : "disabled"}><i data-lucide="package-check"></i> ${tr("تسجيل التسليم")}</button></div>
    </form>`;
}

async function submitHandover(form) {
  const v = (id) => form.querySelector(id)?.value.trim() || null;
  if (!v("#hd-date") || !v("#hd-dept") || !v("#hd-recv")) { toast(tr("أكمل الحقول الإلزامية."), "error"); return; }
  const btn = form.querySelector('button[type="submit"]');
  setBusy(btn, true);
  let att;
  try { att = await pickedAttachment(form, "hd-min"); } catch (err) { setBusy(btn, false); toast(validationMessage(err), "error"); return; }
  setBusy(btn, false);
  const body = { handover_date: v("#hd-date"), receiving_dept_id: v("#hd-dept"), receiver_name: v("#hd-recv"),
    item_other: v("#hd-other"), notes: v("#hd-notes"), version_label: v("#hd-ver") || "1.0", minutes_att_id: att,
    override_reason: v("#hd-ovr") };
  ITEMS.forEach(([k]) => { body[k] = form.querySelector(`#hd-${k}`).checked; });
  run(btn, () => api(url("/handover"), { method: "POST", body }), tr("تم تسجيل التسليم. السيناريو الآن في الخدمة."));
}
