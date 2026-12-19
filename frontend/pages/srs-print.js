import { t as tr } from "../assets/js/i18n.js";
// Print view of one SRS version (PDF = the browser's "Save as PDF", like the reports). 2.1.0: the owner's template
// (approved 2026-12-18): cover without logos (navy band), document information and revision history, the three
// chapters numbered 1.1 ..., the storyboard annex, and the Arabic approval page with the signature boxes.
// Every value is escaped; printing is logged on the server.
import { api } from "../assets/js/api.js";
import { esc, fmtDate, icons } from "../assets/js/ui.js";
import { numbered } from "./srs-common.js";

const STATUS = { draft: tr("مسودة – غير معتمدة"), approved: tr("معتمدة"), superseded: tr("معتمدة سابقا – استبدلت بإصدار أحدث") };
const SCENE_TEXT = [["description", tr("الوصف")], ["interactions", tr("التفاعلات")], ["decision_points", tr("نقاط القرار")],
  ["feedback", tr("التغذية الراجعة")], ["notes", tr("ملاحظات")]];
const MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"];
const AR = /[\u0600-\u06FF]/;

const month = (iso) => { const d = iso ? new Date(iso) : null; return d && !Number.isNaN(d.getTime()) ? `${MONTHS[d.getMonth()]} ${d.getFullYear()}` : ""; };
const body = (text) => (text || "").trim() ? `<div class="mh-pre" dir="auto">${esc(text)}</div>` : `<div class="text-muted">—</div>`;

export async function render(el, { params }) {
  const sid = params.get("id");
  const vid = params.get("srs");
  if (!sid || !vid) { location.replace("#/scenarios"); return; }
  const d = await api(`/scenarios/${encodeURIComponent(sid)}/srs/${encodeURIComponent(vid)}`);
  const tpl = d.template || {};
  const card = d.card || {};
  const en = tpl.language !== "ar";
  const dirDoc = en ? "ltr" : "rtl";
  const T = (e, a) => (en ? e : a);
  const draft = d.status === "draft";
  const pr = tpl.print || {};
  const pos = pr.org_position || "below";
  const orgSub = [pr.show_center === false ? "" : tpl.center_name, tpl.dept_name].filter(Boolean).join(" · ");
  const orgBlock = `<strong>${esc(tpl.org_name || "")}</strong><span>${esc(orgSub)}</span>`;
  const mark = `${STATUS[d.status] || d.status} – ${tr("الإصدار")} ${d.version_no}`;
  const info = [[tr("رقم السيناريو"), d.scenario.reference_no], [tr("الإصدار"), `${d.version_no}.0`], [tr("حالة الوثيقة"), STATUS[d.status]],
    [tr("الجهة الطالبة"), card.requesting_entity || "—"], [tr("التقنية والجهاز"), [card.technology, card.headset].filter(Boolean).join(" · ") || "—"]];
  const meta = d.status !== "draft" ? [[T("Approved on", "تاريخ الاعتماد"), fmtDate(d.approved_at)], [T("Recorded by", "سجل الاعتماد"), d.approved_by_name || "—"],
    [T("Client representative", "ممثل الجهة المعتمد"), d.entity_approver || "—"], [T("Signed minutes (SHA-256)", "بصمة المحضر الموقع (SHA-256)"), d.minutes_sha256 || "—"],
    [T("Content (SHA-256)", "بصمة محتوى الوثيقة (SHA-256)"), d.content_sha256 || "—"]] : [];
  el.innerHTML = `
    <div class="d-flex justify-content-between align-items-center mb-3 mh-no-print">
      <a href="#/scenario?id=${encodeURIComponent(sid)}&tab=development" class="small"><i data-lucide="arrow-right"></i> ${tr("العودة إلى البطاقة")}</a>
      <button type="button" class="btn btn-primary" id="srs-print"><i data-lucide="printer"></i> ${tr("طباعة / PDF")}</button>
    </div>
    <article class="mh-srs-doc">
      <section class="mh-srs-cover" dir="rtl">
        <div class="mh-srs-cover-band" aria-hidden="true"></div>
        <div class="mh-srs-cover-main">
          ${pos === "above" ? `<div class="mh-srs-org-top">${orgBlock}</div>` : ""}
          <span class="mh-srs-tag">${tr("وثيقة متطلبات البرمجيات · SRS")}</span>
          <h1>${esc(tpl.doc_title || d.scenario.name_ar)}</h1>
          <div class="mh-srs-en" dir="ltr"><div>SOFTWARE REQUIREMENTS SPECIFICATION</div>${d.scenario.name_en ? `<strong>${esc(d.scenario.name_en)}</strong>` : ""}</div>
          <div class="mh-srs-rule"></div>
          <table class="mh-srs-info"><tbody>${info.map(([k, v]) => `<tr><th>${esc(k)}</th><td>${k === tr("حالة الوثيقة") && draft ? `<span class="mh-srs-badge">${esc(v)}</span>` : esc(v)}</td></tr>`).join("")}</tbody></table>
          <footer>${pos === "below" ? orgBlock : ""}
            <em>${esc(month(d.approved_at || d.updated_at || d.created_at))}</em></footer>
        </div>
      </section>

      <section class="mh-srs-page" dir="${dirDoc}">
        <div class="mh-srs-mark ${draft ? "is-draft" : ""}" dir="rtl">${esc(tpl.doc_title || "")} | ${esc(d.scenario.reference_no)} – ${esc(mark)}</div>
        <h2>${T("Document Information", "معلومات الوثيقة")}</h2>
        ${meta.length ? `<table class="table table-bordered table-sm small"><tbody>${meta.map(([k, v]) => `<tr><th class="w-25">${esc(k)}</th><td class="text-break">${esc(v)}</td></tr>`).join("")}</tbody></table>` : ""}
        ${draft ? `<div class="mh-srs-warn">${T("This is an unapproved draft. It is not valid before its approval.", "هذه مسودة غير معتمدة ولا يعتد بها قبل اعتمادها.")}</div>` : ""}
        <h3>${T("Revision History", "سجل الإصدارات")}</h3>
        <table class="table table-sm small mh-srs-hist"><thead><tr><th>${T("Version", "الإصدار")}</th><th>${T("Date", "التاريخ")}</th><th>${T("Status", "الحالة")}</th><th>${T("Change summary", "ملخص التغيير")}</th></tr></thead>
          <tbody>${(d.history || []).map((v) => `<tr><td>${v.version_no}.0</td><td><bdi>${fmtDate(v.approved_at || v.created_at)}</bdi></td><td dir="auto">${esc(STATUS[v.status] || v.status)}</td>
            <td dir="auto">${esc(v.change_summary || (v.version_no === 1 ? T("First version", "الإصدار الأول") : "—"))}</td></tr>`).join("")}</tbody></table>
        <h3>${T("Table of Contents", "الفهرس")}</h3>
        <ol class="mh-srs-toc">${numbered(d.sections).map((c) => `<li>${c.chapter}. ${esc(en ? c.title_en : c.title)}
          <ol>${c.sections.map((s) => `<li>${s.no} ${esc(en && s.section_code !== "requirements_ar" ? (s.title_en || s.title) : s.title)}</li>`).join("")}</ol></li>`).join("")}</ol>
      </section>

      ${numbered(d.sections).map((c) => `<section class="mh-srs-page" dir="${dirDoc}">
        <h2>${c.chapter}. ${esc(en ? c.title_en : c.title)}</h2>
        ${c.sections.map((s) => {
          const ar = !en || s.section_code === "requirements_ar";
          return `<div class="mh-srs-sec" dir="${ar ? "rtl" : dirDoc}"><h3>${s.no} ${esc(ar ? s.title : (s.title_en || s.title))}</h3>${body(s.body)}</div>`;
        }).join("")}
      </section>`).join("")}

      <section class="mh-srs-page" dir="${dirDoc}">
        <h2>${T("Annex: Storyboard", "ملحق: المخطط القصصي (Storyboard)")}</h2>
        ${d.scenes.length ? d.scenes.map((s, i) => `<div class="mh-srs-scene" dir="${AR.test(s.title) ? "rtl" : dirDoc}">
          <h3>${AR.test(s.title) || !en ? tr("المشهد") : "Scene"} ${i + 1}: ${esc(s.title)}</h3>
          ${s.image_att_id ? `<img class="mh-srs-img" alt="${esc(s.title)}" src="/api/attachments/${esc(s.image_att_id)}/download?inline=1">` : ""}
          ${SCENE_TEXT.filter(([k]) => (s[k] || "").trim()).map(([k, l]) => `<div class="mh-pre small" dir="auto"><strong>${esc(l)}:</strong> ${esc(s[k])}</div>`).join("")}
        </div>`).join("") : `<p class="text-muted">${T("No scenes recorded.", "لا توجد مشاهد مسجلة.")}</p>`}
      </section>

      <section class="mh-srs-page mh-srs-approval" dir="rtl">
        <h2>${tr("صفحة الاعتماد")}</h2>
        <p>${esc(tpl.approval_text || "")}</p>
        <div class="mh-srs-sigs">${(tpl.signatories && tpl.signatories.length ? tpl.signatories : [tr("التوقيع")]).map((n) => `<div><strong>${esc(n)}</strong><span></span><small>${tr("التاريخ:")} ____ / ____ / ________</small></div>`).join("")}</div>
        ${draft ? `<div class="mh-srs-warn text-center">${tr("مسودة – لا توقع قبل اعتماد المحتوى النهائي.")}</div>` : ""}
      </section>
    </article>`;
  icons(el);
  el.querySelector("#srs-print").addEventListener("click", async () => {
    await api(`/scenarios/${encodeURIComponent(sid)}/srs/${encodeURIComponent(vid)}/print-log`, { method: "POST" }).catch(() => {});
    document.body.classList.add("mh-printing-report");
    window.print();
    document.body.classList.remove("mh-printing-report");
  });
}
