import { t as tr } from "../assets/js/i18n.js";
// 2.1.0: print view of one training needs analysis (TNA) version, in the approved document layout (cover without
// logos, sections, revision history, approval with the three signature boxes). Every value is escaped; printing
// is logged on the server.
import { api } from "../assets/js/api.js";
import { esc, fmtDate, icons } from "../assets/js/ui.js";

const STATUS = { draft: tr("مسودة – غير معتمدة"), approved: tr("معتمدة"), superseded: tr("معتمدة سابقا – استبدلت بإصدار أحدث") };
const MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"];
const month = (iso) => { const d = iso ? new Date(iso) : null; return d && !Number.isNaN(d.getTime()) ? `${MONTHS[d.getMonth()]} ${d.getFullYear()}` : ""; };

export function sectionsHtml(d) {
  return d.sections.map((s, i) => `<div class="mh-srs-sec" dir="rtl"><h3>${i + 1}. ${esc(s.title)}</h3>
    ${(s.body || "").trim() && !s.is_default ? `<div class="mh-pre" dir="auto">${esc(s.body)}</div>` : `<div class="text-muted">—</div>`}</div>`).join("");
}

export async function render(el, { params }) {
  const sid = params.get("id");
  const vid = params.get("tna");
  if (!sid || !vid) { location.replace("#/scenarios"); return; }
  const d = await api(`/scenarios/${encodeURIComponent(sid)}/tna/${encodeURIComponent(vid)}`);
  const tpl = d.template || {};
  const card = d.card || {};
  const draft = d.status === "draft";
  const pr = tpl.print || {};
  const pos = pr.org_position || "below";
  const orgSub = [pr.show_center === false ? "" : tpl.center_name, tpl.dept_name].filter(Boolean).join(" · ");
  const orgBlock = `<strong>${esc(tpl.org_name || "")}</strong><span>${esc(orgSub)}</span>`;
  const info = [[tr("رقم السيناريو"), d.scenario.reference_no], [tr("الإصدار"), `${d.version_no}.0`], [tr("حالة الوثيقة"), STATUS[d.status]],
    [tr("الجهة الطالبة"), card.requesting_entity || "—"]];
  el.innerHTML = `
    <div class="d-flex justify-content-between align-items-center mb-3 mh-no-print">
      <a href="#/scenario?id=${encodeURIComponent(sid)}&tab=request" class="small"><i data-lucide="arrow-right"></i> ${tr("العودة إلى البطاقة")}</a>
      <button type="button" class="btn btn-primary" id="tna-print"><i data-lucide="printer"></i> ${tr("طباعة / PDF")}</button>
    </div>
    <article class="mh-srs-doc">
      <section class="mh-srs-cover" dir="rtl">
        <div class="mh-srs-cover-band" aria-hidden="true"></div>
        <div class="mh-srs-cover-main">
          ${pos === "above" ? `<div class="mh-srs-org-top">${orgBlock}</div>` : ""}
          <span class="mh-srs-tag">${tr("وثيقة تحليل الاحتياج التدريبي · TNA")}</span>
          <h1>${esc(d.scenario.name_ar)}</h1>
          <div class="mh-srs-en" dir="ltr"><div>TRAINING NEEDS ANALYSIS</div>${d.scenario.name_en ? `<strong>${esc(d.scenario.name_en)}</strong>` : ""}</div>
          <div class="mh-srs-rule"></div>
          <table class="mh-srs-info"><tbody>${info.map(([k, v]) => `<tr><th>${esc(k)}</th><td>${k === tr("حالة الوثيقة") && draft ? `<span class="mh-srs-badge">${esc(v)}</span>` : esc(v)}</td></tr>`).join("")}</tbody></table>
          <footer>${pos === "below" ? orgBlock : ""}<em>${esc(month(d.approved_at || d.updated_at || d.created_at))}</em></footer>
        </div>
      </section>
      <section class="mh-srs-page" dir="rtl">
        <div class="mh-srs-mark ${draft ? "is-draft" : ""}">${tr("تحليل الاحتياج التدريبي")} | ${esc(d.scenario.reference_no)} – ${esc(STATUS[d.status])} – ${tr("الإصدار")} ${d.version_no}</div>
        ${draft ? `<div class="mh-srs-warn">${tr("هذه مسودة غير معتمدة ولا يعتد بها قبل اعتمادها.")}</div>` : ""}
        <h2>${tr("تحليل الاحتياج التدريبي")}</h2>
        ${sectionsHtml(d)}
      </section>
      <section class="mh-srs-page mh-srs-approval" dir="rtl">
        <h2>${tr("الإصدارات والاعتماد")}</h2>
        <table class="table table-sm small mh-srs-hist"><thead><tr><th>${tr("الإصدار")}</th><th>${tr("التاريخ")}</th><th>${tr("الحالة")}</th><th>${tr("ملخص التغيير")}</th></tr></thead>
          <tbody>${(d.history || []).map((v) => `<tr><td>${v.version_no}.0</td><td><bdi>${fmtDate(v.approved_at || v.created_at)}</bdi></td><td>${esc(STATUS[v.status] || v.status)}</td>
            <td dir="auto">${esc(v.change_summary || (v.version_no === 1 ? tr("الإصدار الأول") : "—"))}</td></tr>`).join("")}</tbody></table>
        ${!draft ? `<table class="table table-bordered table-sm small"><tbody>
          <tr><th class="w-25">${tr("تاريخ الاعتماد")}</th><td>${fmtDate(d.approved_at)}</td></tr>
          <tr><th>${tr("سجل الاعتماد")}</th><td>${esc(d.approved_by_name || "—")}</td></tr>
          <tr><th>${tr("ممثل الجهة الطالبة")}</th><td>${esc(d.entity_approver || "—")}</td></tr>
          <tr><th>${tr("بصمة محتوى الوثيقة (SHA-256)")}</th><td class="text-break">${esc(d.content_sha256 || "—")}</td></tr></tbody></table>` : ""}
        <div class="mh-srs-sigs">${[tr("ممثل الجهة الطالبة"), tr("معدّ الدراسة"), tr("رئيس القسم")].map((n) => `<div><strong>${esc(n)}</strong><span></span><small>${tr("التاريخ:")} ____ / ____ / ________</small></div>`).join("")}</div>
        ${draft ? `<div class="mh-srs-warn text-center">${tr("مسودة – لا توقع قبل اعتماد المحتوى النهائي.")}</div>` : ""}
      </section>
    </article>`;
  icons(el);
  el.querySelector("#tna-print").addEventListener("click", async () => {
    await api(`/scenarios/${encodeURIComponent(sid)}/tna/${encodeURIComponent(vid)}/print-log`, { method: "POST" }).catch(() => {});
    document.body.classList.add("mh-printing-report");
    window.print();
    document.body.classList.remove("mh-printing-report");
  });
}
