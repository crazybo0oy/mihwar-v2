import { t as tr, tn } from "../assets/js/i18n.js";
// Tab 9 of the scenario card: gaps, improvement opportunities and the final recommendation.
import { api, validationMessage } from "../assets/js/api.js";
import {
  closeModal, confirmDialog, emptyState, esc, fmtDate, fmtDateTime, fmtNumber, guardModalForm, icons, openModal, setBusy, toast,
} from "../assets/js/ui.js";
import { OPP_STATUS, RECOMMENDATION, SEVERITY, mapBadge, priorityBadge } from "./eval-common.js";

let I = null;

export async function renderImprovements(pane, { scenarioId, canViewDocuments }) {
  I = { pane, scenarioId, canViewDocuments };
  pane.innerHTML = `<div class="mh-loading">${tr("جار التحميل...")}</div>`;
  const [data, opts] = await Promise.all([
    api(`/scenarios/${encodeURIComponent(scenarioId)}/improvements`),
    api("/reference/options", { query: { category: ["gap_type", "priority"] } }),
  ]);
  if (!pane.isConnected) return;
  I.data = data;
  I.opts = opts;
  draw();
}

function draw() {
  const { pane, data } = I;
  const m = data.can_manage;
  const r = data.recommendation;
  pane.innerHTML = `
    ${m ? "" : `<div class="alert alert-light border small mb-3"><i data-lucide="lock"></i> ${tr("عرض فقط: إدارة الفجوات وفرص التحسين تتطلب الصلاحية المخصصة.")}</div>`}
    <div class="mh-card p-3 mb-3">
      <div class="d-flex justify-content-between align-items-start gap-2 flex-wrap">
        <h2 class="h6 mb-2">${tr("التوصية النهائية للسيناريو")}</h2>
        ${m ? `<button type="button" class="btn btn-sm btn-gold" id="im-rec">${r ? tr("تحديث التوصية") : tr("تسجيل التوصية")}</button>` : ""}
      </div>
      ${r ? `<div class="d-flex flex-wrap gap-3 align-items-center"><span class="fs-6 fw-semibold">${esc(tr(r.label))}</span>
          <span>${tr("أولوية التطوير:")} ${priorityBadge(r.priority, r.priority_code)}</span>
          ${r.merge_with ? `<span class="small">${tr("الدمج مع:")} ${esc(r.merge_with)}</span>` : ""}</div>
        <p class="mt-2 mb-1">${esc(r.justification)}</p>
        <div class="small text-muted">${tr("سجلها")} ${esc(r.created_by_name || "—")} ${tr("في")} ${fmtDateTime(r.created_at)}</div>`
        : `<p class="text-muted mb-0">${tr("لم تسجل توصية نهائية بعد.")}</p>`}
      ${data.recommendation_history.length ? `<details class="mt-2"><summary class="small">${tr("التوصيات السابقة (")}${data.recommendation_history.length})</summary>
        <ul class="small mb-0 mt-2">${data.recommendation_history.map((h) => `<li>${esc(tr(h.label))} – ${esc(h.priority)} – ${esc(h.created_by_name || "")} ${fmtDate(h.created_at)}: ${esc(h.justification)}</li>`).join("")}</ul></details>` : ""}
    </div>
    <div class="mh-card p-3 mb-3">
      <div class="d-flex justify-content-between align-items-center mb-2"><h2 class="h6 mb-0">${tr("الفجوات (")}${data.gaps.length})</h2>
        ${m ? `<button type="button" class="btn btn-sm btn-primary" id="im-gap-add"><i data-lucide="plus"></i> ${tr("إضافة فجوة")}</button>` : ""}</div>
      ${data.gaps.length ? `<div class="table-responsive"><table class="table mh-table mb-0" aria-label="${tr("الفجوات")}">
        <thead><tr><th>${tr("نوع الفجوة")}</th><th>${tr("الوصف")}</th><th>${tr("السبب")}</th><th>${tr("التأثير")}</th><th>${tr("الخطورة")}</th><th>${tr("المعيار المرتبط")}</th><th>${tr("فرص التحسين")}</th>${m ? "<th></th>" : ""}</tr></thead>
        <tbody>${data.gaps.map((g, i) => `<tr><td class="small">${esc(g.gap_type)}</td><td>${esc(tr(g.description))}</td>
          <td class="small">${esc(g.cause || "—")}</td><td class="small">${esc(g.impact || "—")}</td><td>${mapBadge(SEVERITY, g.severity)}</td>
          <td class="small">${esc(g.criterion || "—")}</td><td>${data.opportunities.filter((o) => o.gap_id === g.id).length}</td>
          ${m ? `<td class="text-nowrap"><button type="button" class="btn btn-sm btn-link" data-gap="${i}">${tr("تعديل")}</button><button type="button" class="btn btn-sm btn-link text-danger" data-gap-del="${i}">${tr("حذف")}</button></td>` : ""}</tr>`).join("")}</tbody></table></div>`
        : emptyState(tr("لم تسجل فجوات لهذا السيناريو."), "search-x")}
    </div>
    <div class="mh-card p-3">
      <div class="d-flex justify-content-between align-items-center mb-2"><h2 class="h6 mb-0">${tr("فرص التحسين (")}${data.opportunities.length})</h2>
        ${m ? `<button type="button" class="btn btn-sm btn-primary" id="im-opp-add"><i data-lucide="plus"></i> ${tr("إضافة فرصة تحسين")}</button>` : ""}</div>
      ${data.opportunities.length ? `<div class="table-responsive"><table class="table mh-table mb-0" aria-label="${tr("فرص التحسين")}">
        <thead><tr><th>${tr("فرصة التحسين")}</th><th>${tr("الفجوة")}</th><th>${tr("الأولوية")}</th><th>${tr("المسؤول")}</th><th>${tr("التاريخ المستهدف")}</th><th>${tr("التكلفة التقديرية")}</th><th>${tr("الحالة")}</th>${m ? "<th></th>" : ""}</tr></thead>
        <tbody>${data.opportunities.map((o, i) => `<tr class="${o.overdue ? "mh-row-overdue" : ""}">
          <td><div>${esc(o.opportunity)}</div>${o.proposed_action ? `<div class="small text-muted">${tr("الإجراء:")} ${esc(o.proposed_action)}</div>` : ""}
            ${o.outcome ? `<div class="small text-success">${tr("النتائج:")} ${esc(o.outcome)}</div>` : ""}</td>
          <td class="small">${esc(o.gap || "—")}</td><td>${priorityBadge(o.priority, o.priority_code)}</td>
          <td class="small">${esc(o.responsible || "—")}</td>
          <td class="small">${o.target_date ? `${fmtDate(o.target_date)}${o.overdue ? ` <span class="text-danger fw-semibold">${tr("متأخرة")}</span>` : ""}` : "—"}</td>
          <td class="small">${o.estimated_cost === null ? tr("غير متوفر") : fmtNumber(o.estimated_cost)}</td>
          <td>${mapBadge(OPP_STATUS, o.status)}</td>
          ${m ? `<td class="text-nowrap"><button type="button" class="btn btn-sm btn-link" data-opp="${i}">${tr("تعديل")}</button><button type="button" class="btn btn-sm btn-link text-danger" data-opp-del="${i}">${tr("حذف")}</button></td>` : ""}</tr>`).join("")}</tbody></table></div>`
        : emptyState(tr("لم تسجل فرص تحسين لهذا السيناريو."), "trending-up")}
    </div>`;
  icons(pane);
  const on = (sel, fn) => { const b = pane.querySelector(sel); if (b) b.addEventListener("click", fn); };
  on("#im-rec", recModal);
  on("#im-gap-add", () => gapModal(null));
  on("#im-opp-add", () => oppModal(null));
  pane.querySelectorAll("[data-gap]").forEach((b) => b.addEventListener("click", () => gapModal(data.gaps[+b.dataset.gap])));
  pane.querySelectorAll("[data-opp]").forEach((b) => b.addEventListener("click", () => oppModal(data.opportunities[+b.dataset.opp])));
  pane.querySelectorAll("[data-gap-del]").forEach((b) => b.addEventListener("click", () => remove("gaps", data.gaps[+b.dataset.gapDel], tr("الفجوة"))));
  pane.querySelectorAll("[data-opp-del]").forEach((b) => b.addEventListener("click", () => remove("opportunities", data.opportunities[+b.dataset.oppDel], tr("فرصة التحسين"))));
}

const options = (list, selected, placeholder = tr("— اختر —")) =>
  `<option value="">${placeholder}</option>${list.map((o) => `<option value="${esc(o.id)}" ${o.id === selected ? "selected" : ""}>${esc(tn(o))}</option>`).join("")}`;
const mapOptions = (map, selected) => Object.entries(map).map(([k, v]) =>
  `<option value="${k}" ${k === selected ? "selected" : ""}>${esc(Array.isArray(v) ? v[0] : v)}</option>`).join("");
// Keep an option that was deactivated after it was chosen, so editing never silently changes it.
function withCurrent(list, id, label) {
  return id && !list.some((o) => o.id === id) ? [...list, { id, name_ar: `${label} ${tr("(معطل)")}` }] : list;
}

async function submitForm(content, formId, path, method, body) {
  const btn = content.querySelector(`button[form="${formId}"]`);
  setBusy(btn, true);
  try {
    I.data = await api(`/scenarios/${I.scenarioId}/${path}`, { method, body });
    closeModal();
    toast(tr("تم الحفظ."));
    draw();
  } catch (err) { toast(validationMessage(err), "error"); } finally { setBusy(btn, false); }
}

const val = (c, id) => { const v = c.querySelector(id).value.trim(); return v === "" ? null : v; };

async function gapModal(g) {
  const crit = await api("/evaluation-criteria");
  const content = openModal({
    title: g ? tr("تعديل فجوة") : tr("إضافة فجوة"), size: "lg",
    body: `<form id="gp-form" novalidate class="row g-3">
      <div class="col-md-6"><label class="form-label" for="gp-type">${tr("نوع الفجوة *")}</label><select class="form-select" id="gp-type" required>${options(withCurrent(I.opts.gap_type, g?.gap_type_id, g?.gap_type), g?.gap_type_id)}</select></div>
      <div class="col-md-6"><label class="form-label" for="gp-sev">${tr("مستوى الخطورة *")}</label><select class="form-select" id="gp-sev" required><option value="">${tr("— اختر —")}</option>${mapOptions(SEVERITY, g?.severity)}</select></div>
      <div class="col-12"><label class="form-label" for="gp-desc">${tr("وصف الفجوة *")}</label><textarea class="form-control" id="gp-desc" rows="2" maxlength="5000" required>${esc(g?.description || "")}</textarea></div>
      <div class="col-md-6"><label class="form-label" for="gp-cause">${tr("سبب الفجوة")}</label><textarea class="form-control" id="gp-cause" rows="2" maxlength="5000">${esc(g?.cause || "")}</textarea></div>
      <div class="col-md-6"><label class="form-label" for="gp-impact">${tr("تأثير الفجوة")}</label><textarea class="form-control" id="gp-impact" rows="2" maxlength="5000">${esc(g?.impact || "")}</textarea></div>
      <div class="col-12"><label class="form-label" for="gp-crit">${tr("معيار التقييم المرتبط (اختياري)")}</label><select class="form-select" id="gp-crit">
        ${options(withCurrent(crit.criteria.map((c) => ({ id: c.criterion_id, name_ar: c.name_ar })), g?.criterion_id, g?.criterion), g?.criterion_id, tr("— بدون —"))}</select></div></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button><button type="submit" form="gp-form" class="btn btn-primary">${tr("حفظ")}</button>`,
  });
  guardModalForm(content.querySelector("#gp-form"));
  content.querySelector("#gp-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const body = { gap_type_id: val(content, "#gp-type"), severity: val(content, "#gp-sev"), description: val(content, "#gp-desc"),
      cause: val(content, "#gp-cause"), impact: val(content, "#gp-impact"), criterion_id: val(content, "#gp-crit") };
    if (!body.gap_type_id || !body.severity || !body.description) { toast(tr("أكمل الحقول الإلزامية: النوع والخطورة والوصف."), "error"); return; }
    if (g) body.version = g.version;
    submitForm(content, "gp-form", g ? `gaps/${g.id}` : "gaps", g ? "PUT" : "POST", body);
  });
}

async function oppModal(o) {
  const atts = I.canViewDocuments ? await api(`/scenarios/${I.scenarioId}/attachments`) : [];
  const content = openModal({
    title: o ? tr("تعديل فرصة تحسين") : tr("إضافة فرصة تحسين"), size: "lg",
    body: `<form id="op-form" novalidate class="row g-3">
      <div class="col-12"><label class="form-label" for="op-text">${tr("فرصة التحسين *")}</label><textarea class="form-control" id="op-text" rows="2" maxlength="5000" required>${esc(o?.opportunity || "")}</textarea></div>
      <div class="col-md-6"><label class="form-label" for="op-gap">${tr("الفجوة المرتبطة")}</label><select class="form-select" id="op-gap">
        ${options(I.data.gaps.map((g) => ({ id: g.id, name_ar: g.description.slice(0, 80) })), o?.gap_id, tr("— بدون —"))}</select></div>
      <div class="col-md-3"><label class="form-label" for="op-pri">${tr("الأولوية *")}</label><select class="form-select" id="op-pri" required>${options(withCurrent(I.opts.priority, o?.priority_id, o?.priority), o?.priority_id)}</select></div>
      <div class="col-md-3"><label class="form-label" for="op-status">${tr("حالة التنفيذ")}</label><select class="form-select" id="op-status">${mapOptions(OPP_STATUS, o?.status || "proposed")}</select></div>
      <div class="col-12"><label class="form-label" for="op-action">${tr("الإجراء المقترح")}</label><textarea class="form-control" id="op-action" rows="2" maxlength="5000">${esc(o?.proposed_action || "")}</textarea></div>
      <div class="col-md-4"><label class="form-label" for="op-resp">${tr("المسؤول عن التنفيذ")}</label><input class="form-control" id="op-resp" maxlength="200" value="${esc(o?.responsible || "")}"></div>
      <div class="col-md-4"><label class="form-label" for="op-date">${tr("تاريخ التنفيذ المستهدف")}</label><input class="form-control" type="date" id="op-date" value="${esc(o?.target_date || "")}"></div>
      <div class="col-md-4"><label class="form-label" for="op-cost">${tr("التكلفة التقديرية")}</label><input class="form-control" type="number" min="0" step="0.01" id="op-cost" value="${o?.estimated_cost ?? ""}"></div>
      <div class="col-12"><label class="form-label" for="op-res">${tr("الموارد المطلوبة")}</label><textarea class="form-control" id="op-res" rows="2" maxlength="5000">${esc(o?.resources || "")}</textarea></div>
      <div class="col-12"><label class="form-label" for="op-outcome">${tr("نتائج تنفيذ التحسين")} <span class="small text-muted">${tr("(إلزامية عند الحالة \"منفذة\")")}</span></label><textarea class="form-control" id="op-outcome" rows="2" maxlength="5000">${esc(o?.outcome || "")}</textarea></div>
      <div class="col-md-7"><label class="form-label" for="op-evid">${tr("الأدلة")}</label><textarea class="form-control" id="op-evid" rows="2" maxlength="5000">${esc(o?.evidence || "")}</textarea></div>
      <div class="col-md-5"><label class="form-label" for="op-att">${tr("مرفق داعم (من مرفقات السيناريو)")}</label><select class="form-select" id="op-att">
        ${options(atts.map((a) => ({ id: a.id, name_ar: a.original_name })), o?.attachment_id, tr("— بدون —"))}</select></div></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button><button type="submit" form="op-form" class="btn btn-primary">${tr("حفظ")}</button>`,
  });
  guardModalForm(content.querySelector("#op-form"));
  content.querySelector("#op-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const body = { opportunity: val(content, "#op-text"), gap_id: val(content, "#op-gap"), priority_id: val(content, "#op-pri"),
      status: val(content, "#op-status"), proposed_action: val(content, "#op-action"), responsible: val(content, "#op-resp"),
      target_date: val(content, "#op-date"), estimated_cost: val(content, "#op-cost"), resources: val(content, "#op-res"),
      outcome: val(content, "#op-outcome"), evidence: val(content, "#op-evid"), attachment_id: val(content, "#op-att") };
    if (!body.opportunity || !body.priority_id) { toast(tr("أكمل الحقول الإلزامية: فرصة التحسين والأولوية."), "error"); return; }
    if (body.status === "completed" && !body.outcome) { toast(tr("اكتب نتائج تنفيذ التحسين قبل تحديد الحالة \"منفذة\"."), "error"); return; }
    if (o) { body.version = o.version; body.completed_on = o.completed_on; }
    submitForm(content, "op-form", o ? `opportunities/${o.id}` : "opportunities", o ? "PUT" : "POST", body);
  });
}

function recModal() {
  const r = I.data.recommendation;
  const content = openModal({
    title: tr("التوصية النهائية للسيناريو"), size: "lg",
    body: `<form id="rc-form" novalidate class="row g-3">
      <div class="col-md-7"><label class="form-label" for="rc-rec">${tr("التوصية *")}</label><select class="form-select" id="rc-rec" required><option value="">${tr("— اختر —")}</option>${mapOptions(RECOMMENDATION, r?.recommendation)}</select></div>
      <div class="col-md-5"><label class="form-label" for="rc-pri">${tr("أولوية التطوير *")}</label><select class="form-select" id="rc-pri" required>${options(withCurrent(I.opts.priority, r?.priority_id, r?.priority), r?.priority_id)}</select></div>
      <div class="col-12 ${r?.recommendation === "merge" ? "" : "mh-hidden"}" id="rc-merge-box"><label class="form-label" for="rc-merge-q">${tr("السيناريو الذي سيدمج معه *")}</label>
        <input class="form-control" id="rc-merge-q" placeholder="${tr("ابحث بالاسم أو الرقم المرجعي")}" autocomplete="off">
        <select class="form-select mt-2" id="rc-merge" size="4" aria-label="${tr("نتائج البحث")}">${r?.merge_with_id ? `<option value="${esc(r.merge_with_id)}" selected>${esc(r.merge_with)}</option>` : ""}</select></div>
      <div class="col-12"><label class="form-label" for="rc-just">${tr("المبررات *")}</label><textarea class="form-control" id="rc-just" rows="3" maxlength="5000" required>${esc(r?.justification || "")}</textarea></div>
      ${r ? `<p class="small text-muted mb-0">${tr("تحفظ التوصية الحالية في سجل التوصيات السابقة.")}</p>` : ""}</form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button><button type="submit" form="rc-form" class="btn btn-gold">${tr("حفظ التوصية")}</button>`,
  });
  guardModalForm(content.querySelector("#rc-form"));
  const recSel = content.querySelector("#rc-rec");
  const box = content.querySelector("#rc-merge-box");
  recSel.addEventListener("change", () => box.classList.toggle("mh-hidden", recSel.value !== "merge"));
  const q = content.querySelector("#rc-merge-q");
  const list = content.querySelector("#rc-merge");
  let t;
  let seq = 0;
  q.addEventListener("input", () => {
    clearTimeout(t);
    t = setTimeout(async () => {
      const mine = ++seq;
      const res = await api("/scenarios", { query: { q: q.value, page_size: 10 } });
      if (mine !== seq) return;
      const items = res.items.filter((s) => s.id !== I.scenarioId);
      list.innerHTML = items.map((s) => `<option value="${esc(s.id)}">${esc(s.reference_no)} – ${esc(tn(s))}</option>`).join("");
      if (items.length === 1) list.value = items[0].id;
    }, 300);
  });
  content.querySelector("#rc-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const body = { recommendation: recSel.value || null, priority_id: val(content, "#rc-pri"), justification: val(content, "#rc-just"),
      merge_with_id: recSel.value === "merge" ? (list.value || null) : null, current_version: r ? r.version : null };
    if (!body.recommendation || !body.priority_id || !body.justification) { toast(tr("أكمل الحقول الإلزامية: التوصية والأولوية والمبررات."), "error"); return; }
    if (body.recommendation === "merge" && !body.merge_with_id) { toast(tr("اختر السيناريو الذي سيدمج معه."), "error"); return; }
    submitForm(content, "rc-form", "recommendation", "PUT", body);
  });
}

async function remove(kind, obj, label) {
  const ok = await confirmDialog({ title: `${tr("حذف")} ${label}`, message: `${tr("سيحذف السجل حذفا منطقيا ويبقى في سجل التدقيق. هل تريد المتابعة؟")}`, confirmText: tr("حذف"), danger: true });
  if (!ok) return;
  try {
    I.data = await api(`/scenarios/${I.scenarioId}/${kind}/${obj.id}/archive`, { method: "POST", body: { version: obj.version } });
    toast(tr("تم الحذف."));
    draw();
  } catch (err) { toast(validationMessage(err), "error"); }
}
