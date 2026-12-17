import { t as tr } from "../assets/js/i18n.js";
// 2.0.0-b3: print view of one SRS version (PDF = the browser's "Save as PDF", like the reports).
// The page shows the draft/approved marking and the version label on top; printing is logged on the server.
import { api } from "../assets/js/api.js";
import { esc, fmtDate, icons } from "../assets/js/ui.js";

const STATUS = { draft: tr("مسودة – غير معتمدة"), approved: tr("معتمدة"), superseded: tr("معتمدة سابقا – استبدلت بإصدار أحدث") };
const SCENE_TEXT = [["description", tr("الوصف")], ["interactions", tr("التفاعلات")], ["decision_points", tr("نقاط القرار")],
  ["feedback", tr("التغذية الراجعة")], ["notes", tr("ملاحظات")]];

export async function render(el, { params }) {
  const sid = params.get("id");
  const vid = params.get("srs");
  if (!sid || !vid) { location.replace("#/scenarios"); return; }
  const d = await api(`/scenarios/${encodeURIComponent(sid)}/srs/${encodeURIComponent(vid)}`);
  const mark = `${STATUS[d.status] || d.status} – ${tr("الإصدار")} ${d.version_no}`;
  const meta = [[tr("الرقم المرجعي"), d.scenario.reference_no], [tr("الإصدار"), String(d.version_no)], [tr("حالة الوثيقة"), STATUS[d.status]]];
  if (d.change_summary) meta.push([tr("ملخص التغيير"), d.change_summary]);
  if (d.status !== "draft") {
    meta.push([tr("تاريخ الاعتماد"), fmtDate(d.approved_at)], [tr("سجل الاعتماد"), d.approved_by_name || "—"],
      [tr("ممثل الجهة المعتمد"), d.entity_approver || "—"], [tr("اجتماع اعتماد المتطلبات"), d.meeting ? fmtDate(d.meeting.meeting_date) : "—"],
      [tr("بصمة المحضر الموقع (SHA-256)"), d.minutes_sha256 || "—"], [tr("بصمة محتوى الوثيقة (SHA-256)"), d.content_sha256 || "—"]);
  }
  el.innerHTML = `
    <div class="d-flex justify-content-between align-items-center mb-3 mh-no-print">
      <a href="#/scenario?id=${encodeURIComponent(sid)}&tab=development" class="small"><i data-lucide="arrow-right"></i> ${tr("العودة إلى البطاقة")}</a>
      <button type="button" class="btn btn-primary" id="srs-print"><i data-lucide="printer"></i> ${tr("طباعة / PDF")}</button>
    </div>
    <article class="mh-card p-4 mh-srs-print">
      <div class="mh-srs-mark ${d.status === "draft" ? "is-draft" : ""}">${esc(tr("وثيقة المتطلبات (SRS)"))} – ${esc(d.scenario.reference_no)} – ${esc(mark)}</div>
      <h1 class="h4 text-center mt-3">${tr("وثيقة متطلبات السيناريو (SRS)")}</h1>
      <h2 class="h5 text-center">${esc(d.scenario.name_ar)}</h2>
      ${d.scenario.name_en ? `<div class="text-center" dir="ltr">${esc(d.scenario.name_en)}</div>` : ""}
      <table class="table table-bordered small mt-3"><tbody>${meta.map(([k, v]) => `<tr><th class="w-25">${esc(k)}</th><td class="text-break">${esc(v)}</td></tr>`).join("")}</tbody></table>
      ${d.status === "draft" ? `<div class="alert alert-warning small">${tr("هذه مسودة غير معتمدة ولا يعتد بها قبل اعتمادها في اجتماع اعتماد المتطلبات.")}</div>` : ""}
      ${d.sections.map((s, i) => `<section class="mh-srs-sec"><h3 class="h6 mt-3">${i + 1}. ${esc(tr(s.title))}</h3>
        <div class="mh-pre">${esc((s.body || "").trim() ? s.body : tr("لم يكتب محتوى لهذا القسم."))}</div></section>`).join("")}
      <h3 class="h5 mt-4">${tr("ملحق: المخطط القصصي (Storyboard)")}</h3>
      ${d.scenes.length ? d.scenes.map((s, i) => `<section class="mh-srs-scene">
        <h4 class="h6">${tr("المشهد")} ${i + 1}: ${esc(s.title)}</h4>
        ${s.image_att_id ? `<img class="mh-srs-img" alt="${esc(s.title)}" src="/api/attachments/${esc(s.image_att_id)}/download?inline=1">` : ""}
        ${SCENE_TEXT.filter(([k]) => (s[k] || "").trim()).map(([k, l]) => `<div class="mh-pre small"><strong>${esc(l)}:</strong> ${esc(s[k])}</div>`).join("")}
      </section>`).join("") : `<p class="text-muted">${tr("لا توجد مشاهد مسجلة.")}</p>`}
    </article>`;
  icons(el);
  el.querySelector("#srs-print").addEventListener("click", async () => {
    await api(`/scenarios/${encodeURIComponent(sid)}/srs/${encodeURIComponent(vid)}/print-log`, { method: "POST" }).catch(() => {});
    document.body.classList.add("mh-printing-report");
    window.print();
    document.body.classList.remove("mh-printing-report");
  });
}
