import { t as tr } from "../assets/js/i18n.js";
// 2.1.0: performance report of ONE scenario (owner's request 2026-12-19, team recommendations approved): decision
// summary first, then timeline and cost, results and impact, evaluation, change requests, documents and handover,
// and a completeness annex. The parts come ready from the server (the same blocks the Word export writes), so the
// screen, the print and Word always match. Every value is escaped by doc-blocks.js.
import { api, download } from "../assets/js/api.js";
import { printConfig } from "../assets/js/theme.js";
import { esc, fmtDate, icons, setBusy, toast } from "../assets/js/ui.js";
import { applyGantt, renderBlocks } from "./doc-blocks.js";
import { scenarioExecutiveHtml } from "./scenario-report-html.js";

export async function render(el, { params }) {
  const sid = params.get("id");
  if (!sid) { location.replace("#/scenarios"); return; }
  const [d, pc] = await Promise.all([api(`/scenarios/${encodeURIComponent(sid)}/performance`), printConfig()]);
  const sc = d.scenario, sm = d.summary;
  const org = `<strong>${esc(pc.org_name || "")}</strong><span>${esc([pc.center_name, pc.dept_name].filter(Boolean).join(" · "))}</span>`;
  const pos = pc.org_position || "below";
  const kicker = `${tr("تقرير أداء السيناريو")} · ${esc(sc.ref)}`;
  const facts = [[tr("التصنيف"), sc.category], [tr("نوع التدريب"), sc.training_type], [tr("نوع التقنية الافتراضية"), sc.virtual_type],
    [tr("التقنية"), sc.technology], [tr("المرحلة"), sc.stage], [tr("الحالة التشغيلية"), sc.status]]
    .map(([k, v]) => `<span><b>${esc(k)}:</b> ${esc(v || tr("غير محدد"))}</span>`).join("");
  el.innerHTML = `
    <div class="d-flex flex-wrap gap-2 justify-content-between align-items-center mb-3 mh-no-print">
      <a href="#/scenario?id=${encodeURIComponent(sid)}" class="btn btn-sm btn-outline-secondary"><i data-lucide="arrow-right"></i> ${tr("العودة إلى البطاقة")}</a>
      <div class="d-flex gap-2">
        <button class="btn btn-outline-primary" type="button" id="sr-html"><i data-lucide="presentation"></i> ${tr("صفحة تنفيذية HTML")}</button>
        <button class="btn btn-outline-primary" type="button" id="sr-word"><i data-lucide="file-down"></i> ${tr("تصدير Word")}</button>
        <button class="btn btn-primary" type="button" id="sr-print"><i data-lucide="printer"></i> ${tr("طباعة / PDF")}</button></div>
    </div>
    <article class="mh-srs-doc mh-dossier">
      <section class="mh-srs-cover" dir="rtl">
        <div class="mh-srs-cover-band" aria-hidden="true"></div>
        <div class="mh-srs-cover-main">
          ${pos === "above" ? `<div class="mh-srs-org-top">${org}</div>` : ""}
          <span class="mh-srs-tag">${tr("تقرير أداء السيناريو")}</span>
          <h1>${esc(sc.name)}</h1>
          <div class="mh-srs-en" dir="ltr"><div>SCENARIO PERFORMANCE REPORT</div>${sc.name_en ? `<strong>${esc(sc.name_en)}</strong>` : ""}</div>
          <div class="mh-srs-rule"></div>
          <table class="mh-srs-info"><tbody>
            <tr><th>${tr("رقم السيناريو")}</th><td>${esc(sc.ref)}</td></tr>
            <tr><th>${tr("الجهة الطالبة")}</th><td>${esc(sc.requesting || "—")}</td></tr>
            <tr><th>${tr("حالة السيناريو")}</th><td><span class="mh-sr-health ${esc(sm.health)}">${esc(sm.health_label)}</span></td></tr>
            <tr><th>${tr("تاريخ إعداد التقرير")}</th><td>${esc(fmtDate(d.as_of))}</td></tr></tbody></table>
          <footer>${pos === "below" ? org : ""}<em>${esc(fmtDate(d.as_of))}</em></footer>
        </div>
      </section>
      ${d.parts.map((p, i) => `<section class="mh-srs-page mh-dossier-part" dir="rtl">
        <div class="mh-dossier-kicker">${kicker}</div>
        <h2>${i + 1}. ${esc(p.title)}</h2>
        ${i === 0 ? `<div class="mh-sr-facts">${facts}</div>${sc.inventory ? `<div class="mh-sr-inv">${tr("سيناريو محصور: أُدخل بعد تنفيذه، فلا يوجد له سجل مراحل.")}</div>` : ""}` : ""}
        <div class="mh-dossier-body">${renderBlocks(p.blocks)}</div></section>`).join("")}
      <footer class="mh-doc-foot mh-dossier-foot"><span>${esc(pc.footer_text || "")}</span><span>${kicker}</span></footer>
    </article>`;
  icons(el);
  applyGantt(el);
  el.querySelector("#sr-print").addEventListener("click", () => {
    document.body.classList.add("mh-printing-report");
    window.print();
    document.body.classList.remove("mh-printing-report");
  });
  el.querySelector("#sr-word").addEventListener("click", async (ev) => {
    setBusy(ev.currentTarget, true);
    try { await download(`/scenarios/${encodeURIComponent(sid)}/performance/export`); } catch (e) { toast(e.message || tr("تعذر التصدير."), "danger"); } finally { setBusy(ev.currentTarget, false); }
  });
  el.querySelector("#sr-html").addEventListener("click", async (ev) => {
    setBusy(ev.currentTarget, true);
    try {
      const html = await scenarioExecutiveHtml(d);
      const url = URL.createObjectURL(new Blob([html], { type: "text/html;charset=utf-8" }));
      const a = document.createElement("a");
      a.href = url; a.download = `${(sc.ref || "scenario").replace(/[^A-Za-z0-9-]+/g, "-")}-Executive-${d.as_of}.html`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    } catch (e) { toast(e.message || tr("تعذر التصدير."), "danger"); } finally { setBusy(ev.currentTarget, false); }
  });
}
