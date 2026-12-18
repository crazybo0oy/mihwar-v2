import { t as tr, tn } from "../assets/js/i18n.js";
// 2.1.0: the complete scenario file ("ملف السيناريو الكامل", owner's request 2026-12-18): one document with the
// approved cover and look, a table of contents, the card data (every data tab), the form of every stage the request
// reached, the requirements document (SRS) with its own approved cover, and the list of attachments.
// Print/PDF = the browser; Word = the same blocks sent to POST /scenarios/{id}/dossier/export (the SRS part is
// written by the server). Every value is escaped (doc-blocks.js); printing and exporting are logged on the server.
import { api, download } from "../assets/js/api.js";
import { printConfig } from "../assets/js/theme.js";
import { esc, fmtDate, fmtNumber, icons, setBusy, toast } from "../assets/js/ui.js";
import { applyGantt, B, renderBlocks } from "./doc-blocks.js";
import { DATA_STATUS, IMPACT, ORIGINS, REQUEST, STAGE_PATH, STAGES, TABS, USAGE_RECORD } from "./scenario-fields.js";
import { reachedStages, stageContent } from "./stage-print.js";
import { MEETING_TYPES } from "./scenario-development.js";
import * as srsPrint from "./srs-print.js";

const DEV = ["in_development", "acceptance", "in_service"];

function value(card, f, v) {
  if (v === null || v === undefined || v === "") return "";
  if (f.type === "ref") return card.refs[v] ? tn(card.refs[v]) : "";
  if (f.type === "dept") return card.departments[v] ? card.departments[v].name_ar : "";
  if (f.type === "bool") return v ? tr("نعم") : tr("لا");
  if (f.type === "date") return fmtDate(v);
  if (f.type === "enum") return (f.options.find(([k]) => k === v) || [, v])[1];
  if (f.type === "int" || f.type === "dec") return fmtNumber(v);
  return String(v);
}

/** One part per data tab of the card: groups as label/value tables, lists as grids. */
function cardParts(card) {
  const out = [];
  for (const tab of TABS) {
    if (!tab.groups || tab.id === "request") continue;
    const data = tab.id === "basic" ? card.basic : (card.sections[tab.id] || {});
    const blocks = [];
    for (const g of tab.groups) {
      const pairs = g.fields.map((f) => [f.label, value(card, f, data[f.name])]);
      if (g.title) blocks.push(B.sec(g.title));
      blocks.push(B.kv(pairs));
    }
    for (const l of tab.lists || []) {
      blocks.push(B.sec(l.title), B.grid(l.fields.map((f) => f.label), (data[l.name] || []).map((r) => l.fields.map((f) => value(card, f, r[f.name]))), tr("لا توجد عناصر.")));
    }
    if (tab.id === "usage") {
      const fs = USAGE_RECORD[0].fields.filter((f) => f.type !== "textarea");
      blocks.push(B.sec(tr("سجلات الاستخدام")), B.grid(fs.map((f) => f.label), (card.usage_records || []).map((r) => fs.map((f) => value(card, f, r[f.name]))), tr("لا توجد سجلات استخدام.")));
    }
    if (tab.id === "results") {
      const fs = IMPACT[0].fields.filter((f) => ["record_kind", "impact_area", "value_amount", "value_unit", "description", "evidence"].includes(f.name));
      blocks.push(B.sec(tr("المخرجات والنتائج والأثر")), B.grid(fs.map((f) => f.label), (card.impact_records || []).map((r) => fs.map((f) => value(card, f, r[f.name]))), tr("لا توجد سجلات أثر.")));
    }
    out.push({ kicker: tr("بيانات السيناريو"), title: tab.label, blocks, tab: tab.id });
  }
  return out;
}

const STATE = { done: tr("منجزة"), late: tr("متأخرة"), active: tr("جارية"), planned: tr("مخططة") };

/** "Work plan and timeline" page (owner's request 2026-12-18): key dates, task table and a Gantt chart. */
function planPart(card, dev) {
  const r = card.lifecycle.request || {};
  const b = card.basic;
  const fd = (v) => (v ? fmtDate(v) : "");
  const blocks = [B.sec(tr("التواريخ الرئيسية")), B.kv([
    [REQUEST[0].fields.find((f) => f.name === "request_date").label, fd(r.request_date)],
    [tr("التاريخ المرغوب للتسليم"), fd(r.desired_date)],
    [tr("تاريخ قرار الاعتماد"), fd(r.decided_at)],
    [tr("تاريخ بدء التطوير"), fd(b.dev_start_date)],
    [tr("تاريخ الانتهاء من التطوير"), fd(b.dev_end_date)],
    [tr("تاريخ التسليم"), fd(dev && dev.handover && dev.handover.handover_date)],
  ])];
  const phases = (dev && dev.phases) || [];
  const state = (p) => (p.actual_end ? "done" : p.late ? "late" : p.actual_start ? "active" : "planned");
  if (!phases.length) {
    blocks.push(B.note(dev ? tr("لم تسجل مراحل في خطة المشروع بعد.") : tr("لا توجد خطة مشروع لهذا السيناريو (تبدأ الخطة بعد اعتماد الطلب للتنفيذ).")));
  } else {
    blocks.push(B.sec(tr("جدول المهام ومواعيد التسليم")), B.grid(
      ["#", tr("المهمة"), tr("المخرج"), tr("المسؤول"), tr("البداية"), tr("التسليم المخطط"), tr("التسليم الفعلي"), tr("الحالة")],
      phases.map((p, i) => [String(i + 1), p.name, p.deliverable, p.responsible_name, fd(p.actual_start || p.planned_start), fd(p.planned_end), fd(p.actual_end), STATE[state(p)]]), ""));
    blocks.push(B.sec(tr("المخطط الزمني")), B.gantt(phases.map((p) => [p.name, p.actual_start || p.planned_start || "", p.actual_end || p.planned_end || "", state(p)])),
      B.note(tr("الألوان: كحلي = منجزة · ذهبي = جارية · أزرق فاتح = مخططة · أحمر = متأخرة")));
  }
  return { kicker: tr("خطة العمل"), title: tr("خطة العمل والجدول الزمني"), blocks, tab: "development" };
}

const MRESULT = { accepted: tr("معتمد"), accepted_with_notes: tr("معتمد بملاحظات"), rejected: tr("غير معتمد") };
const VSOURCE = { handover: tr("تسليم"), change: tr("طلب تغيير"), migration: tr("ترحيل") };

/** Review mode: summary page with the stage bar, data status and the fields still missing (links to the card). */
function summaryPage(card, lc, srsDoc, sid) {
  const comp = card.completeness || {};
  const missing = comp.missing || [];
  const idx = STAGE_PATH.indexOf(lc.stage);
  const bar = STAGE_PATH.map((st, i) => `<span class="${idx < 0 ? "" : i < idx ? "done" : i === idx ? "current" : ""}">${esc(STAGES[st][0])}</span>`).join("")
    + (idx < 0 && STAGES[lc.stage] ? `<span class="side">${esc(STAGES[lc.stage][0])}</span>` : "");
  const ds = DATA_STATUS[card.basic.data_status];
  const kv = renderBlocks([B.kv([
    [tr("حالة توثيق البطاقة"), ds ? ds[0] : card.basic.data_status],
    [tr("اكتمال البيانات"), comp.overall_pct === null || comp.overall_pct === undefined ? "" : `${comp.overall_pct}%`],
    [tr("وثيقة المتطلبات (SRS)"), srsDoc ? `${tr("الإصدار")} ${srsDoc.version_no} – ${srsDoc.status === "approved" ? tr("معتمدة") : tr("مسودة")}` : tr("لا توجد")],
    [tr("آخر تحديث"), `${fmtDate(card.basic.updated_at)} – ${card.basic.updated_by_name || ""}`],
  ])]);
  const miss = missing.length
    ? `<div class="mh-review-missing"><strong>${tr("حقول ناقصة")} (${missing.length})</strong><ul>${missing.map((m) => `<li><a href="#/scenario?id=${sid}&tab=${esc(m.section)}">${esc(tr(m.label))}</a></li>`).join("")}</ul></div>`
    : `<div class="mh-review-ok">${tr("لا توجد حقول إلزامية ناقصة.")}</div>`;
  return `<section class="mh-srs-page mh-dossier-part mh-no-print" dir="rtl"><div class="mh-dossier-kicker">${tr("مراجعة")}</div>
    <h2>${tr("ملخص المراجعة")}</h2><div class="mh-doc-steps">${bar}</div>${kv}${miss}</section>`;
}

/** Review mode: attachment thumbnails that open the file in a new tab (images inline). */
function attGallery(atts) {
  const IMG = ["png", "jpg", "jpeg", "webp"];
  return `<div class="mh-review-atts mh-no-print">${atts.map((a) => {
    const url = `/api/attachments/${encodeURIComponent(a.id)}/download?inline=1`;
    const ext = (a.extension || "").toLowerCase();
    return `<a class="mh-review-att" href="${url}" target="_blank" rel="noopener">${IMG.includes(ext) ? `<img alt="${esc(a.original_name)}" src="${url}">` : `<span>${esc(ext.toUpperCase() || "FILE")}</span>`}<small dir="auto">${esc(a.original_name)}</small></a>`;
  }).join("")}</div>`;
}

/** Meetings and decisions (development records) – one part, also printed. */
function meetingsPart(dev) {
  const ms = (dev && dev.meetings) || [];
  return { kicker: tr("الاجتماعات والقرارات"), title: tr("الاجتماعات والقرارات"), tab: "development",
    blocks: [B.grid([tr("التاريخ"), tr("النوع"), tr("الموضوع"), tr("القرارات"), tr("النتيجة"), tr("الحالة"), tr("المحضر")],
      ms.map((m) => [fmtDate(m.meeting_date), (MEETING_TYPES[m.meeting_type] || [m.meeting_type])[0], m.subject, m.decisions,
        MRESULT[m.result] || m.result || "", m.status === "closed" ? tr("مغلق") : tr("مفتوح"), m.minutes_name || ""]), tr("لا توجد اجتماعات مسجلة."))] };
}

/** Change history: stage moves and released versions. */
function historyPart(card, dev) {
  const h = (card.lifecycle.history || []).slice().reverse();
  const vs = (dev && dev.versions) || [];
  return { kicker: tr("سجل التغييرات"), title: tr("سجل التغييرات"), tab: "request", blocks: [
    B.sec(tr("انتقالات المراحل")), B.grid([tr("التاريخ"), tr("إلى المرحلة"), tr("بواسطة"), tr("السبب")],
      h.map((x) => [fmtDate(x.occurred_at), STAGES[x.to_stage] ? STAGES[x.to_stage][0] : x.to_stage, x.user_name, x.reason]), tr("لا توجد انتقالات مسجلة.")),
    B.sec(tr("إصدارات السيناريو")), B.grid([tr("الإصدار"), tr("التاريخ"), tr("المصدر"), tr("الملخص")],
      vs.map((v) => [v.version_label, fmtDate(v.released_on), VSOURCE[v.source] || v.source, v.summary]), tr("لا توجد إصدارات مسجلة.")),
  ] };
}

/** The training needs analysis (approved version, else the latest). */
async function tnaPart(sid) {
  const tl = await api(`/scenarios/${sid}/tna`).catch(() => null);
  const tv = tl && tl.versions ? (tl.versions.find((v) => v.status === "approved") || tl.versions[0]) : null;
  const td = tv ? await api(`/scenarios/${sid}/tna/${tv.id}`).catch(() => null) : null;
  const TST = { draft: tr("مسودة"), approved: tr("معتمدة"), superseded: tr("مستبدلة") };
  return { kicker: tr("تحليل الاحتياج التدريبي"), title: tr("وثيقة تحليل الاحتياج التدريبي"), tab: "request",
    blocks: td ? [B.kv([[tr("الإصدار"), `${td.version_no} – ${TST[td.status] || td.status}`],
      [tr("ممثل الجهة الطالبة"), td.entity_approver || "—"], [tr("تاريخ الاعتماد"), td.approved_at ? fmtDate(td.approved_at) : "—"]]),
    ...td.sections.flatMap((x, i) => [B.sec(`${i + 1}. ${x.title}`), B.box(x.is_default ? "" : (x.body || ""))])]
      : [B.note(tr("لم تنشأ وثيقة الاحتياج التدريبي بعد."))] };
}

/** 2.1.0: the request study document (owner 2026-12-18): request, TNA, feasibility & technical opinion, decision. */
async function studyParts(card, sid) {
  const r = card.lifecycle.request || {};
  const D = { approved: tr("اعتماد للتنفيذ"), deferred: tr("تأجيل"), rejected: tr("رفض") };
  return [
    { kicker: tr("الطلب"), title: tr("بيانات الطلب"), tab: "request", blocks: stageContent(card, null, "new_request").blocks },
    await tnaPart(sid),
    { kicker: tr("الدراسة"), title: tr("الجدوى والرأي الفني"), tab: "request",
      blocks: [B.kv([[tr("معد الدراسة"), r.study_by_name], ...REQUEST[1].fields.map((f) => [f.label, value(card, f, r[f.name]) || "—"])])] },
    { kicker: tr("القرار"), title: tr("قرار المدير"), tab: "request",
      blocks: [B.dec(Object.entries(D).map(([k, l]) => [l, r.decision === k])),
        B.kv([[tr("الأولوية"), card.basic.priority_id && card.refs[card.basic.priority_id] ? tn(card.refs[card.basic.priority_id]) : ""],
          [tr("سبب القرار أو ملاحظاته"), r.decision_reason], [tr("تاريخ القرار"), r.decided_at ? fmtDate(r.decided_at) : ""]]),
        B.sigs([tr("معد الدراسة"), tr("رئيس قسم التصميم"), tr("مدير مركز التدريب الافتراضي")])] },
  ];
}

export async function render(el, { params }) {
  const id = params.get("id");
  if (!id) { location.replace("#/scenarios"); return; }
  const sid = encodeURIComponent(id);
  const [card, pc] = await Promise.all([api(`/scenarios/${sid}`), printConfig()]);
  const lc = card.lifecycle;
  const isRequest = lc.origin === "request";
  const [dev, srs, atts] = await Promise.all([
    api(`/scenarios/${sid}/development`).catch(() => null),
    api(`/scenarios/${sid}/srs`).catch(() => null),
    card.permissions.view_documents ? api(`/scenarios/${sid}/attachments`).catch(() => []) : Promise.resolve(null),
  ]);
  const versions = (srs && srs.versions) || [];
  const srsDoc = versions.filter((v) => v.status === "approved").sort((a, b) => b.version_no - a.version_no)[0]
    || [...versions].sort((a, b) => b.version_no - a.version_no)[0] || null;

  const review = params.get("mode") === "review";
  const study = params.get("mode") === "study";
  const devPlan = dev && dev.phases ? dev : null;
  const parts = study ? await studyParts(card, sid) : [planPart(card, devPlan), ...cardParts(card)];
  // 2.1.0: the training needs analysis (approved version, else the latest) between the card and the stage forms
  if (isRequest && !study) parts.push(await tnaPart(sid));
  if (isRequest && !study) {
    for (const st of reachedStages(lc.stage)) {
      const c = stageContent(card, DEV.includes(st) ? devPlan : null, st);
      parts.push({ kicker: tr("نماذج مراحل الطلب"), title: c.title, blocks: [...c.blocks, B.sigs(c.sigs)], tab: DEV.includes(st) ? "development" : "request" });
    }
  }
  const attBlocks = atts === null ? [B.note(tr("ليست لديك صلاحية الاطلاع على الوثائق."))]
    : [B.grid([tr("الملف"), tr("التصنيف"), tr("الوصف"), tr("تاريخ الرفع"), tr("رفعه")],
      atts.map((a) => [a.original_name, a.document_type, a.description, fmtDate(a.created_at), a.uploaded_by]), tr("لا توجد مرفقات."))];
  if (!study) {
    if (devPlan) parts.push(meetingsPart(devPlan));
    parts.push(historyPart(card, dev));
    parts.push({ kicker: tr("المرفقات"), title: tr("قائمة المرفقات"), blocks: attBlocks, tab: "attachments", atts });
  }

  const name = tn(card.basic);
  const adm = card.sections.administrative || {};
  const tech = card.sections.technical || {};
  const ref = (rid) => (rid && card.refs[rid] ? tn(card.refs[rid]) : "");
  const stageLabel = STAGES[lc.stage] ? STAGES[lc.stage][0] : lc.stage;
  const info = [[tr("رقم السيناريو"), card.reference_no], [tr("نوع السجل"), ORIGINS[lc.origin] || lc.origin], [tr("المرحلة الحالية"), stageLabel],
    [tr("الجهة الطالبة"), ref(adm.requesting_entity_id) || "—"], [tr("التقنية والجهاز"), [ref(tech.technology_id), tech.headset_type].filter(Boolean).join(" · ") || "—"]];
  const org = `<strong>${esc(pc.org_name || "")}</strong><span>${esc([pc.center_name, pc.dept_name].filter(Boolean).join(" · "))}</span>`;
  const pos = pc.org_position || "below";
  const toc = [...parts.map((p) => p.title), ...(srsDoc && !study ? [tr("وثيقة المتطلبات (SRS)")] : [])];

  el.innerHTML = `
    <div class="d-flex justify-content-between align-items-center gap-2 flex-wrap mb-3 mh-no-print">
      <a href="${review ? "#/scenarios" : `#/scenario?id=${sid}`}" class="small"><i data-lucide="arrow-right"></i> ${review ? tr("العودة إلى السجل") : tr("العودة إلى البطاقة")}</a>
      <div class="d-flex gap-2">
        ${review ? `<a class="btn btn-outline-primary" href="#/scenario?id=${sid}"><i data-lucide="pencil"></i> ${tr("فتح البطاقة للتعديل")}</a>` : ""}
        <button type="button" class="btn btn-outline-primary" id="ds-word"><i data-lucide="file-down"></i> ${tr("تصدير Word")}</button>
        <button type="button" class="btn btn-primary" id="ds-print"><i data-lucide="printer"></i> ${tr("طباعة / PDF")}</button></div>
    </div>
    <article class="mh-srs-doc mh-dossier">
      ${review ? "" : `<section class="mh-srs-cover" dir="rtl">
        <div class="mh-srs-cover-band" aria-hidden="true"></div>
        <div class="mh-srs-cover-main">
          ${pos === "above" ? `<div class="mh-srs-org-top">${org}</div>` : ""}
          <span class="mh-srs-tag">${study ? tr("وثيقة دراسة طلب السيناريو") : tr("ملف السيناريو الكامل")}</span>
          <h1>${esc(card.basic.name_ar)}</h1>
          <div class="mh-srs-en" dir="ltr"><div>${study ? "SCENARIO REQUEST STUDY" : "SCENARIO COMPLETE FILE"}</div>${card.basic.name_en ? `<strong>${esc(card.basic.name_en)}</strong>` : ""}</div>
          <div class="mh-srs-rule"></div>
          <table class="mh-srs-info"><tbody>${info.map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join("")}</tbody></table>
          <footer>${pos === "below" ? org : ""}<em>${esc(fmtDate(new Date().toISOString()))}</em></footer>
        </div>
      </section>`}
      ${review ? summaryPage(card, lc, srsDoc, sid) : ""}
      <section class="mh-srs-page ${study ? "mh-hidden" : ""}" dir="rtl">
        <h2>${tr("الفهرس")}</h2>
        <ol class="mh-srs-toc">${toc.map((tt, i) => (review && i < parts.length ? `<li><a href="#part-${i + 1}" data-jump="part-${i + 1}">${i + 1}. ${esc(tt)}</a></li>` : `<li>${i + 1}. ${esc(tt)}</li>`)).join("")}</ol>
      </section>
      ${parts.map((p, i) => `<section class="mh-srs-page mh-dossier-part" dir="rtl" id="part-${i + 1}">
        <div class="d-flex justify-content-between align-items-start"><div class="mh-dossier-kicker">${esc(p.kicker)}</div>
          ${review && p.tab ? `<a class="small mh-no-print" href="#/scenario?id=${sid}&tab=${esc(p.tab)}">${tr("فتح في البطاقة")} <i data-lucide="external-link"></i></a>` : ""}</div>
        <h2>${i + 1}. ${esc(p.title)}</h2>
        <div class="mh-dossier-body">${renderBlocks(p.blocks, { sigTitle: tr("التوقيعات"), dateLabel: tr("التاريخ:") })}
          ${review && p.atts && p.atts.length ? attGallery(p.atts) : ""}</div>
      </section>`).join("")}
      <div id="ds-srs"></div>
      <footer class="mh-doc-foot mh-dossier-foot"><span>${esc(pc.footer_text || "")}</span><span dir="ltr">${esc(card.reference_no)} · ${esc(name)}</span></footer>
    </article>`;
  icons(el);
  applyGantt(el);
  el.querySelectorAll("[data-jump]").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault();
    const t = el.querySelector(`#${a.dataset.jump}`);
    if (t) t.scrollIntoView({ behavior: "smooth", block: "start" });
  }));
  if (srsDoc && !study) {
    const box = el.querySelector("#ds-srs");
    await srsPrint.render(box, { params: new URLSearchParams({ id, srs: srsDoc.id }) });
    box.querySelectorAll(".mh-no-print").forEach((n) => n.remove());
  }
  el.querySelector("#ds-print").addEventListener("click", async () => {
    await api(`/scenarios/${sid}/dossier/print-log`, { method: "POST" }).catch(() => {});
    document.body.classList.add("mh-printing-report");
    window.print();
    document.body.classList.remove("mh-printing-report");
  });
  el.querySelector("#ds-word").addEventListener("click", async (ev) => {
    setBusy(ev.currentTarget, true);
    try {
      await download(`/scenarios/${sid}/dossier/export`, null, { parts: parts.map((p) => ({ kicker: p.kicker, title: p.title, blocks: p.blocks })),
        srs_id: srsDoc && !study ? srsDoc.id : null, kind: study ? "study" : "complete" });
    } catch (err) { toast(err.message, "error"); }
    setBusy(ev.currentTarget, false);
  });
}
