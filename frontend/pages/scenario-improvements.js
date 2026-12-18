import { t as tr, tn } from "../assets/js/i18n.js";
// Tab 9 of the scenario card: final recommendation, gaps, and (2.0.0-b4) change & improvement requests.
import { api, validationMessage } from "../assets/js/api.js";
import {
  closeModal, confirmDialog, emptyState, esc, fmtDate, fmtDateTime, guardModalForm, icons, openModal, setBusy, toast,
} from "../assets/js/ui.js";
import { CHANGE_SIZE, CHANGE_SOURCE, CHANGE_TYPE, OPP_STATUS, RECOMMENDATION, SEVERITY, mapBadge, priorityBadge } from "./eval-common.js";
import { changeModal, renderChangeDetail } from "./scenario-changes.js";

let I = null;

export async function renderImprovements(pane, { scenarioId, canViewDocuments }) {
  I = { pane, scenarioId, canViewDocuments, detailId: null };
  pane.innerHTML = `<div class="mh-loading">${tr("جار التحميل...")}</div>`;
  const [data, opts] = await Promise.all([
    api(`/scenarios/${encodeURIComponent(scenarioId)}/improvements`),
    api("/reference/options", { query: { category: ["gap_type", "priority", "entity"] } }),
  ]);
  if (!pane.isConnected) return;
  I.data = data;
  I.opts = opts;
  draw();
}

async function reloadList() {
  I.data = await api(`/scenarios/${encodeURIComponent(I.scenarioId)}/improvements`);
  I.detailId = null;
  draw();
}

function openDetail(id) {
  I.detailId = id;
  renderChangeDetail(I.pane, { scenarioId: I.scenarioId, changeId: id, data: I.data, opts: I.opts,
    canViewDocuments: I.canViewDocuments, onBack: () => reloadList().catch((err) => toast(validationMessage(err), "error")) })
    .catch((err) => toast(validationMessage(err), "error"));
}

async function fromEvaluation(btn, body) {
  setBusy(btn, true);
  try {
    const d = await api(`/scenarios/${encodeURIComponent(I.scenarioId)}/changes/from-evaluation`, { method: "POST", body });
    toast(tr("أنشئ طلب التعديل") + " " + d.request_no);
    openDetail(d.id);
  } catch (err) { setBusy(btn, false); toast(validationMessage(err), "error"); }
}

function changesCard(data) {
  const ch = data.changes;
  return `<div class="mh-card p-3">
      <div class="d-flex justify-content-between align-items-center mb-2 flex-wrap gap-2"><h2 class="h6 mb-0">${tr("طلبات التعديل والتحسين (")}${data.opportunities.length})</h2>
        ${ch.can_register ? `<button type="button" class="btn btn-sm btn-primary" id="im-opp-add"><i data-lucide="plus"></i> ${tr("تسجيل طلب تعديل")}</button>` : ""}</div>
      <div class="small text-muted mb-2">${tr("طلب التعديل البسيط: دراسة الأثر ثم الاعتماد ثم التنفيذ واختبار المراحل ثم الإغلاق بإصدار جديد. الجوهري يضيف إصدارا جديدا لوثيقة المتطلبات معتمدا مع الجهة واختبار قبول. الطلب لا يغير مرحلة السيناريو.")}</div>
      ${ch.allowed ? "" : `<div class="alert alert-light border small">${tr("يسجل طلب التعديل على سيناريو في الخدمة أو سيناريو قائم (حصر).")}</div>`}
      ${ch.open_major ? `<div class="mb-2"><span class="mh-badge warn">${tr("قيد التعديل")} ${esc(ch.open_major)}</span></div>` : ""}
      ${data.opportunities.length ? `<div class="table-responsive"><table class="table mh-table mb-0" aria-label="${tr("طلبات التعديل والتحسين")}">
        <thead><tr><th>${tr("الرقم")}</th><th>${tr("الوصف")}</th><th>${tr("المصدر")}</th><th>${tr("النوع")}</th><th>${tr("الحجم")}</th><th>${tr("الأولوية")}</th><th>${tr("الحالة")}</th><th></th></tr></thead>
        <tbody>${data.opportunities.map((o, i) => `<tr class="${o.overdue ? "mh-row-overdue" : ""}">
          <td class="fw-semibold text-nowrap" dir="ltr">${esc(o.request_no || "—")}</td>
          <td><div>${esc(o.opportunity)}</div>${o.gap ? `<div class="small text-muted">${tr("الفجوة:")} ${esc(o.gap)}</div>` : ""}
            ${o.outcome ? `<div class="small text-success">${tr("النتائج:")} ${esc(o.outcome)}</div>` : ""}</td>
          <td class="small">${esc(CHANGE_SOURCE[o.source] || "—")}</td><td class="small">${esc(CHANGE_TYPE[o.change_type] || "—")}</td>
          <td>${o.change_size ? mapBadge(CHANGE_SIZE, o.change_size) : `<span class="small text-muted">${tr("لم يحدد")}</span>`}</td>
          <td>${priorityBadge(o.priority, o.priority_code)}</td>
          <td>${mapBadge(OPP_STATUS, o.status)}${o.self_approved ? ` <span class="mh-badge warn">${tr("اعتماد ذاتي")}</span>` : ""}${o.closed_version ? `<div class="small text-muted" dir="ltr">${esc(o.closed_version)}</div>` : ""}</td>
          <td class="text-nowrap"><button type="button" class="btn btn-sm btn-outline-primary" data-cr="${i}">${tr("التفاصيل")}</button>
            ${ch.can_register && ["proposed", "under_study", "deferred", "rejected", "cancelled"].includes(o.status) ? `<button type="button" class="btn btn-sm btn-link text-danger" data-opp-del="${i}">${tr("حذف")}</button>` : ""}</td></tr>`).join("")}</tbody></table></div>`
        : emptyState(tr("لم تسجل طلبات تعديل أو تحسين لهذا السيناريو."), "git-pull-request")}
    </div>`;
}

function draw() {
  const { pane, data } = I;
  const m = data.can_manage;
  const r = data.recommendation;
  const reg = data.changes.can_register;
  pane.innerHTML = `
    ${m ? "" : `<div class="alert alert-light border small mb-3"><i data-lucide="lock"></i> ${tr("عرض فقط: إدارة الفجوات وفرص التحسين تتطلب الصلاحية المخصصة.")}</div>`}
    <div class="mh-card p-3 mb-3">
      <div class="d-flex justify-content-between align-items-start gap-2 flex-wrap">
        <h2 class="h6 mb-2">${tr("التوصية النهائية للسيناريو")}</h2>
        <div class="d-flex gap-2">${r && reg ? `<button type="button" class="btn btn-sm btn-outline-primary" id="im-rec-cr"><i data-lucide="git-pull-request"></i> ${tr("طلب تعديل من التوصية")}</button>` : ""}
        ${m ? `<button type="button" class="btn btn-sm btn-gold" id="im-rec">${r ? tr("تحديث التوصية") : tr("تسجيل التوصية")}</button>` : ""}</div>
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
        <thead><tr><th>${tr("نوع الفجوة")}</th><th>${tr("الوصف")}</th><th>${tr("السبب")}</th><th>${tr("التأثير")}</th><th>${tr("الخطورة")}</th><th>${tr("المعيار المرتبط")}</th><th>${tr("طلبات التعديل")}</th>${m || reg ? "<th></th>" : ""}</tr></thead>
        <tbody>${data.gaps.map((g, i) => `<tr><td class="small">${esc(g.gap_type)}</td><td>${esc(tr(g.description))}</td>
          <td class="small">${esc(g.cause || "—")}</td><td class="small">${esc(g.impact || "—")}</td><td>${mapBadge(SEVERITY, g.severity)}</td>
          <td class="small">${esc(g.criterion || "—")}</td><td>${data.opportunities.filter((o) => o.gap_id === g.id).length}</td>
          ${m || reg ? `<td class="text-nowrap">${reg ? `<button type="button" class="btn btn-sm btn-link" data-gap-cr="${i}">${tr("طلب تعديل")}</button>` : ""}${m ? `<button type="button" class="btn btn-sm btn-link" data-gap="${i}">${tr("تعديل")}</button><button type="button" class="btn btn-sm btn-link text-danger" data-gap-del="${i}">${tr("حذف")}</button>` : ""}</td>` : ""}</tr>`).join("")}</tbody></table></div>`
        : emptyState(tr("لم تسجل فجوات لهذا السيناريو."), "search-x")}
    </div>
    ${changesCard(data)}`;
  icons(pane);
  const on = (sel, fn) => { const b = pane.querySelector(sel); if (b) b.addEventListener("click", fn); };
  on("#im-rec", recModal);
  on("#im-gap-add", () => gapModal(null));
  on("#im-opp-add", () => oppModal(null));
  on("#im-rec-cr", (e) => fromEvaluation(e.currentTarget, { recommendation_id: r.id }));
  pane.querySelectorAll("[data-gap-cr]").forEach((b) => b.addEventListener("click", () => fromEvaluation(b, { gap_id: data.gaps[+b.dataset.gapCr].id })));
  pane.querySelectorAll("[data-cr]").forEach((b) => b.addEventListener("click", () => openDetail(data.opportunities[+b.dataset.cr].id)));
  pane.querySelectorAll("[data-gap]").forEach((b) => b.addEventListener("click", () => gapModal(data.gaps[+b.dataset.gap])));
  pane.querySelectorAll("[data-gap-del]").forEach((b) => b.addEventListener("click", () => remove("gaps", data.gaps[+b.dataset.gapDel], tr("الفجوة"))));
  pane.querySelectorAll("[data-opp-del]").forEach((b) => b.addEventListener("click", () => remove("opportunities", data.opportunities[+b.dataset.oppDel], tr("طلب التعديل"))));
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

async function oppModal() {
  changeModal({ scenarioId: I.scenarioId, cr: null, gaps: I.data.gaps, opts: I.opts, canViewDocuments: I.canViewDocuments,
    onSaved: (d) => openDetail(d.id) });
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
