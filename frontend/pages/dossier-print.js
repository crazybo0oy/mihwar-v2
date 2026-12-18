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
import { IMPACT, ORIGINS, REQUEST, STAGES, TABS, USAGE_RECORD } from "./scenario-fields.js";
import { reachedStages, stageContent } from "./stage-print.js";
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
    out.push({ kicker: tr("بيانات السيناريو"), title: tab.label, blocks });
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
  return { kicker: tr("خطة العمل"), title: tr("خطة العمل والجدول الزمني"), blocks };
}

export async function render(el, { params }) {
  const id = params.get("id");
  if (!id) { location.replace("#/scenarios"); return; }
  const sid = encodeURIComponent(id);
  const [card, pc] = await Promise.all([api(`/scenarios/${sid}`), printConfig()]);
  const lc = card.lifecycle;
  const isRequest = lc.origin === "request";
  const [dev, srs, atts] = await Promise.all([
    isRequest && DEV.some((s) => reachedStages(lc.stage).includes(s)) ? api(`/scenarios/${sid}/development`).catch(() => null) : Promise.resolve(null),
    api(`/scenarios/${sid}/srs`).catch(() => null),
    card.permissions.view_documents ? api(`/scenarios/${sid}/attachments`).catch(() => []) : Promise.resolve(null),
  ]);
  const versions = (srs && srs.versions) || [];
  const srsDoc = versions.filter((v) => v.status === "approved").sort((a, b) => b.version_no - a.version_no)[0]
    || [...versions].sort((a, b) => b.version_no - a.version_no)[0] || null;

  const parts = [planPart(card, dev), ...cardParts(card)];
  if (isRequest) {
    for (const st of reachedStages(lc.stage)) {
      const c = stageContent(card, DEV.includes(st) ? dev : null, st);
      parts.push({ kicker: tr("نماذج مراحل الطلب"), title: c.title, blocks: [...c.blocks, B.sigs(c.sigs)] });
    }
  }
  const attBlocks = atts === null ? [B.note(tr("ليست لديك صلاحية الاطلاع على الوثائق."))]
    : [B.grid([tr("الملف"), tr("التصنيف"), tr("الوصف"), tr("تاريخ الرفع"), tr("رفعه")],
      atts.map((a) => [a.original_name, a.document_type, a.description, fmtDate(a.created_at), a.uploaded_by]), tr("لا توجد مرفقات."))];
  parts.push({ kicker: tr("المرفقات"), title: tr("قائمة المرفقات"), blocks: attBlocks });

  const name = tn(card.basic);
  const adm = card.sections.administrative || {};
  const tech = card.sections.technical || {};
  const ref = (rid) => (rid && card.refs[rid] ? tn(card.refs[rid]) : "");
  const stageLabel = STAGES[lc.stage] ? STAGES[lc.stage][0] : lc.stage;
  const info = [[tr("رقم السيناريو"), card.reference_no], [tr("نوع السجل"), ORIGINS[lc.origin] || lc.origin], [tr("المرحلة الحالية"), stageLabel],
    [tr("الجهة الطالبة"), ref(adm.requesting_entity_id) || "—"], [tr("التقنية والجهاز"), [ref(tech.technology_id), tech.headset_type].filter(Boolean).join(" · ") || "—"]];
  const org = `<strong>${esc(pc.org_name || "")}</strong><span>${esc([pc.center_name, pc.dept_name].filter(Boolean).join(" · "))}</span>`;
  const pos = pc.org_position || "below";
  const toc = [...parts.map((p) => p.title), ...(srsDoc ? [tr("وثيقة المتطلبات (SRS)")] : [])];

  el.innerHTML = `
    <div class="d-flex justify-content-between align-items-center gap-2 flex-wrap mb-3 mh-no-print">
      <a href="#/scenario?id=${sid}" class="small"><i data-lucide="arrow-right"></i> ${tr("العودة إلى البطاقة")}</a>
      <div class="d-flex gap-2">
        <button type="button" class="btn btn-outline-primary" id="ds-word"><i data-lucide="file-down"></i> ${tr("تصدير Word")}</button>
        <button type="button" class="btn btn-primary" id="ds-print"><i data-lucide="printer"></i> ${tr("طباعة / PDF")}</button></div>
    </div>
    <article class="mh-srs-doc mh-dossier">
      <section class="mh-srs-cover" dir="rtl">
        <div class="mh-srs-cover-band" aria-hidden="true"></div>
        <div class="mh-srs-cover-main">
          ${pos === "above" ? `<div class="mh-srs-org-top">${org}</div>` : ""}
          <span class="mh-srs-tag">${tr("ملف السيناريو الكامل")}</span>
          <h1>${esc(card.basic.name_ar)}</h1>
          <div class="mh-srs-en" dir="ltr"><div>SCENARIO COMPLETE FILE</div>${card.basic.name_en ? `<strong>${esc(card.basic.name_en)}</strong>` : ""}</div>
          <div class="mh-srs-rule"></div>
          <table class="mh-srs-info"><tbody>${info.map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join("")}</tbody></table>
          <footer>${pos === "below" ? org : ""}<em>${esc(fmtDate(new Date().toISOString()))}</em></footer>
        </div>
      </section>
      <section class="mh-srs-page" dir="rtl">
        <h2>${tr("الفهرس")}</h2>
        <ol class="mh-srs-toc">${toc.map((tt, i) => `<li>${i + 1}. ${esc(tt)}</li>`).join("")}</ol>
      </section>
      ${parts.map((p, i) => `<section class="mh-srs-page mh-dossier-part" dir="rtl">
        <div class="mh-dossier-kicker">${esc(p.kicker)}</div>
        <h2>${i + 1}. ${esc(p.title)}</h2>
        <div class="mh-dossier-body">${renderBlocks(p.blocks, { sigTitle: tr("التوقيعات"), dateLabel: tr("التاريخ:") })}</div>
      </section>`).join("")}
      <div id="ds-srs"></div>
      <footer class="mh-doc-foot mh-dossier-foot"><span>${esc(pc.footer_text || "")}</span><span dir="ltr">${esc(card.reference_no)} · ${esc(name)}</span></footer>
    </article>`;
  icons(el);
  applyGantt(el);
  if (srsDoc) {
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
      await download(`/scenarios/${sid}/dossier/export`, null, { parts, srs_id: srsDoc ? srsDoc.id : null });
    } catch (err) { toast(err.message, "error"); }
    setBusy(ev.currentTarget, false);
  });
}
