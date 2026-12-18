import { t as tr, tn } from "../assets/js/i18n.js";
// 2.1.0: unified printed form for every stage of a scenario request (layout approved by the owner on 2026-12-18):
// navy header with gold line (org name above/below the title per Settings), stage bar, title + status badge,
// data tables, decision boxes, signature boxes and footer. Colours come from Settings > print palette.
// PDF = the browser's "Save as PDF". Every value is escaped.
import { api } from "../assets/js/api.js";
import { printConfig } from "../assets/js/theme.js";
import { esc, fmtDate, fmtDateTime, fmtNumber, icons } from "../assets/js/ui.js";
import { FEASIBILITY, REQUEST, STAGE_PATH, STAGES } from "./scenario-fields.js";
import { MEETING_TYPES } from "./scenario-development.js";

const TITLES = {
  new_request: tr("نموذج طلب تصميم سيناريو"), under_study: tr("دراسة طلب التصميم"),
  approved_for_execution: tr("قرار اعتماد الطلب للتنفيذ"), in_development: tr("خطة التطوير ومتابعتها"),
  acceptance: tr("اختبار القبول"), in_service: tr("محضر التسليم"),
  rejected: tr("قرار رفض الطلب"), deferred: tr("قرار تأجيل الطلب"), cancelled: tr("قرار إلغاء الطلب"),
};
const SIGS = {
  new_request: [tr("ممثل الجهة الطالبة"), tr("مستلم الطلب"), tr("رئيس قسم التصميم")],
  under_study: [tr("معد الدراسة"), tr("رئيس قسم التصميم"), tr("مدير مركز التدريب الافتراضي")],
  approved_for_execution: [tr("رئيس قسم التصميم"), tr("مدير مركز التدريب الافتراضي")],
  in_development: [tr("مدير المشروع"), tr("رئيس قسم التصميم")],
  acceptance: [tr("ممثل الجهة الطالبة"), tr("مدير المشروع"), tr("رئيس قسم التصميم")],
  in_service: [tr("المستلم"), tr("مدير المشروع"), tr("مدير مركز التدريب الافتراضي")],
};
const DECISIONS = { approved_for_execution: tr("اعتماد للتنفيذ"), deferred: tr("تأجيل"), rejected: tr("رفض") };
const RESULTS = { accepted: tr("معتمد"), accepted_with_notes: tr("معتمد بملاحظات"), rejected: tr("غير معتمد") };
const TESTS = { pass: tr("ناجح"), pass_with_notes: tr("ناجح بملاحظات"), fail: tr("غير ناجح") };
const SIDE = ["rejected", "deferred", "cancelled"];
const DEV = ["in_development", "acceptance", "in_service"];

const dash = (v) => (v === null || v === undefined || v === "" ? "—" : v);
const rows = (pairs) => `<table class="mh-doc-table"><tbody>${pairs.map(([k, v]) => `<tr><th>${esc(k)}</th><td dir="auto">${esc(dash(v))}</td></tr>`).join("")}</tbody></table>`;
const box = (text) => `<div class="mh-doc-box" dir="auto">${esc(dash((text || "").trim()))}</div>`;
const sec = (title) => `<h3 class="mh-doc-sec">${esc(title)}</h3>`;
const grid = (heads, list, empty) => (list.length
  ? `<table class="mh-doc-table grid"><thead><tr>${heads.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${list.map((r) => `<tr>${r.map((c) => `<td dir="auto">${esc(dash(c))}</td>`).join("")}</tr>`).join("")}</tbody></table>`
  : `<p class="text-muted small">${esc(empty)}</p>`);

function fieldValue(f, v) {
  if (v === null || v === undefined || v === "") return "—";
  if (f.type === "date") return fmtDate(v);
  if (f.type === "enum") return (f.options.find(([k]) => k === v) || [, v])[1];
  if (f.type === "int" || f.type === "dec") return fmtNumber(v);
  return String(v);
}

/** Stages this request has reached (main path up to the current one, plus the current side state). */
export function reachedStages(stage) {
  const idx = STAGE_PATH.indexOf(stage);
  return idx < 0 ? [...STAGE_PATH.slice(0, 2), stage] : STAGE_PATH.slice(0, idx + 1);
}

export async function render(el, { params }) {
  const id = params.get("id");
  if (!id) { location.replace("#/scenarios"); return; }
  const [card, pc] = await Promise.all([api(`/scenarios/${encodeURIComponent(id)}`), printConfig()]);
  const lc = card.lifecycle;
  const reached = reachedStages(lc.stage);
  const stage = reached.includes(params.get("stage")) ? params.get("stage") : lc.stage;
  const dev = DEV.includes(stage) ? await api(`/scenarios/${encodeURIComponent(id)}/development`).catch(() => null) : null;
  const b = card.basic;
  const adm = (card.sections && card.sections.administrative) || {};
  const ref = (rid) => (rid && card.refs[rid] ? tn(card.refs[rid]) : "");
  const r = lc.request || {};
  const name = tn(b);

  // ---- body per stage
  const requestRows = rows([[tr("الجهة الطالبة"), ref(adm.requesting_entity_id)], ...REQUEST[0].fields.filter((f) => f.type !== "textarea").map((f) => [f.label, fieldValue(f, r[f.name])])]);
  const studyFields = REQUEST[1].fields;
  const parts = [];
  if (stage === "new_request") {
    parts.push(sec(tr("بيانات الطلب")), requestRows, sec(tr("ملخص الفكرة أو المشكلة")), box(r.idea_summary || b.description));
  } else if (stage === "under_study") {
    parts.push(sec(tr("بيانات الطلب")), requestRows, sec(tr("الدراسة الأولية للاحتياج التدريبي")), box(r.initial_study),
      sec(tr("نتيجة الدراسة")), rows([[tr("معد الدراسة"), r.study_by_name], ...studyFields.filter((f) => f.name !== "initial_study").map((f) => [f.label, fieldValue(f, r[f.name])])]));
  } else if (stage === "approved_for_execution" || SIDE.includes(stage)) {
    parts.push(sec(tr("ملخص الدراسة")), rows([[tr("الجهة الطالبة"), ref(adm.requesting_entity_id)], [tr("قرار الجدوى"), FEASIBILITY[r.feasibility] || r.feasibility],
      [tr("المدة التقديرية (يوم)"), r.est_duration_days], [tr("الجهد التقديري (يوم عمل)"), r.est_effort_days]]));
    parts.push(sec(tr("القرار")), `<div class="mh-doc-dec">${Object.entries(DECISIONS).map(([k, l]) => `<div class="${k === stage || (k === "approved_for_execution" && !SIDE.includes(stage)) ? "on" : ""}">${esc(l)}</div>`).join("")}${stage === "cancelled" ? `<div class="on">${tr("إلغاء")}</div>` : ""}</div>`,
      rows([[tr("سبب القرار"), r.decision_reason], [tr("صاحب القرار"), r.decided_by_name], [tr("تاريخ القرار"), r.decided_at ? fmtDateTime(r.decided_at) : ""],
        ...(r.self_approved ? [[tr("اعتماد ذاتي"), r.self_approval_reason]] : []), ...(stage === "deferred" ? [[tr("تاريخ المراجعة"), r.review_date ? fmtDate(r.review_date) : ""]] : [])]));
  } else if (!dev) {
    parts.push(`<p class="text-muted">${tr("لا تملك صلاحية عرض بيانات التطوير لهذا السيناريو.")}</p>`);
  } else if (stage === "in_development") {
    parts.push(sec(tr("خطة المشروع")), rows([[tr("المنهجية"), dev.plan.methodology], [tr("ملاحظات"), dev.plan.notes]]),
      sec(tr("مراحل الخطة")), grid([tr("المرحلة"), tr("المسؤول"), tr("البداية المخططة"), tr("النهاية المخططة"), tr("النهاية الفعلية")],
        dev.phases.map((p) => [p.name, p.responsible_name, p.planned_start && fmtDate(p.planned_start), p.planned_end && fmtDate(p.planned_end), p.actual_end && fmtDate(p.actual_end)]), tr("لا توجد مراحل مسجلة.")),
      sec(tr("الاجتماعات")), grid([tr("التاريخ"), tr("النوع"), tr("الموضوع"), tr("النتيجة")],
        dev.meetings.filter((m) => m.meeting_type !== "acceptance_test").map((m) => [fmtDate(m.meeting_date), (MEETING_TYPES[m.meeting_type] || [m.meeting_type])[0], m.subject, RESULTS[m.result] || m.result]), tr("لا توجد اجتماعات مسجلة.")));
  } else if (stage === "acceptance") {
    const acc = dev.meetings.filter((m) => m.meeting_type === "acceptance_test");
    parts.push(sec(tr("نتائج اختبار المراحل")), grid([tr("المرحلة"), tr("تاريخ الاختبار"), tr("النتيجة"), tr("ملاحظات")],
      dev.phases.map((p) => [p.name, p.test_date && fmtDate(p.test_date), TESTS[p.test_result] || p.test_result, p.test_notes]), tr("لا توجد مراحل مسجلة.")),
    sec(tr("اجتماع اختبار القبول")), acc.length ? acc.map((m) => rows([[tr("التاريخ"), fmtDate(m.meeting_date)], [tr("ممثل الجهة"), [m.entity_rep_name, m.entity_rep_role].filter(Boolean).join(" – ")],
      [tr("الحضور"), m.attendees], [tr("القرارات"), m.decisions], [tr("النتيجة"), RESULTS[m.result] || m.result]])).join("") : `<p class="text-muted small">${tr("لم يسجل اجتماع قبول بعد.")}</p>`);
  } else if (stage === "in_service") {
    const h = dev.handover;
    const items = h ? [["item_package", tr("حزمة التشغيل")], ["item_op_guide", tr("دليل التشغيل")], ["item_trainer_guide", tr("دليل المدرب")], ["item_source_files", tr("الملفات المصدرية")]]
      .filter(([k]) => h[k]).map(([, l]) => l).concat(h.item_other ? [h.item_other] : []).join("، ") : "";
    parts.push(sec(tr("بيانات التسليم")), h ? rows([[tr("تاريخ التسليم"), fmtDate(h.handover_date)], [tr("الجهة المستلمة"), h.receiving_dept], [tr("اسم المستلم"), h.receiver_name],
      [tr("الإصدار"), h.version_label], [tr("ما سلم"), items], [tr("ملاحظات"), h.notes]]) : `<p class="text-muted small">${tr("لم يسجل التسليم بعد.")}</p>`);
  }
  const hist = (lc.history || []).filter((x) => x.to_stage === stage);
  if (hist.length) parts.push(sec(tr("سجل المرحلة")), grid([tr("التاريخ"), tr("الإجراء"), tr("بواسطة"), tr("السبب")], hist.map((x) => [fmtDateTime(x.occurred_at), STAGES[x.to_stage] ? STAGES[x.to_stage][0] : x.action, x.user_name, x.reason]), ""));
  const sigs = SIGS[stage] || [tr("رئيس قسم التصميم"), tr("مدير مركز التدريب الافتراضي")];

  // ---- header + stage bar
  const orgLine = pc.org_position !== "none" && (pc.org_name || pc.center_name)
    ? `<div class="mh-sp-org">${esc([pc.org_name, pc.center_name].filter(Boolean).join(" · "))}</div>` : "";
  const idx = STAGE_PATH.indexOf(stage);
  const steps = STAGE_PATH.map((st, i) => `<span class="${idx < 0 ? (reached.includes(st) ? "done" : "") : i < idx ? "done" : i === idx ? "current" : ""}">${esc(STAGES[st][0])}</span>`).join("")
    + (idx < 0 ? `<span class="side">${esc(STAGES[stage][0])}</span>` : "");
  const status = STAGES[lc.stage] || [lc.stage];
  el.innerHTML = `
    <div class="d-flex justify-content-between align-items-center gap-2 flex-wrap mb-3 mh-no-print">
      <a href="#/scenario?id=${encodeURIComponent(id)}" class="small"><i data-lucide="arrow-right"></i> ${tr("العودة إلى البطاقة")}</a>
      <div class="d-flex gap-2 align-items-center"><label class="small text-muted" for="sp-stage">${tr("المرحلة")}</label>
        <select class="form-select form-select-sm mh-w-auto" id="sp-stage">${reached.map((st) => `<option value="${st}" ${st === stage ? "selected" : ""}>${esc(STAGES[st][0])}</option>`).join("")}</select>
        <button type="button" class="btn btn-primary" id="sp-print"><i data-lucide="printer"></i> ${tr("طباعة / PDF")}</button></div>
    </div>
    <article class="mh-doc">
      <header class="mh-doc-head">
        ${pc.org_position === "above" ? orgLine : ""}
        <div class="mh-doc-kicker">${tr("محور · نموذج مرحلة طلب السيناريو")}</div>
        <div class="mh-doc-title">${esc(TITLES[stage] || STAGES[stage][0])}</div>
        ${pc.org_position === "below" ? orgLine : ""}
        <div class="mh-doc-meta">${tr("رقم الطلب")} <b dir="ltr">${esc(card.reference_no)}</b><br>${tr("تاريخ الطباعة")} <b>${esc(fmtDate(new Date().toISOString()))}</b></div>
      </header>
      <div class="mh-doc-body">
        <div class="mh-doc-steps">${steps}</div>
        <div class="mh-doc-titlebar"><strong class="mh-doc-h">${esc(name)}</strong><span class="mh-doc-badge ${status[1] === "ok" ? "ok" : ""}">${esc(status[0])}</span></div>
        ${parts.join("")}
        ${sec(tr("التوقيعات"))}
        <div class="mh-doc-sigs">${sigs.map((n) => `<div><span></span>${esc(n)}<br><small>${tr("التاريخ:")} ___ / ___ / ______</small></div>`).join("")}</div>
      </div>
      <footer class="mh-doc-foot"><span>${esc(pc.footer_text || "")}</span><span dir="ltr">${esc(card.reference_no)}</span></footer>
    </article>`;
  icons(el);
  el.querySelector("#sp-stage").addEventListener("change", (e) => { location.hash = `#/stage-print?id=${encodeURIComponent(id)}&stage=${encodeURIComponent(e.target.value)}`; });
  el.querySelector("#sp-print").addEventListener("click", () => {
    document.body.classList.add("mh-printing-report");
    window.print();
    document.body.classList.remove("mh-printing-report");
  });
}
