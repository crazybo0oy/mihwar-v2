// 2.1.0: one-page executive summary of ONE scenario's performance report, downloaded as a self-contained .html file,
// in the owner's identity (royal blue, gold, ivory; claret for alerts only; Islamic geometric ornament; no logos).
// Every value comes from GET /scenarios/{id}/performance and is escaped. Texts are editable with the edit button.
import { esc, fmtDate, fmtNumber } from "../assets/js/ui.js";
import { fontFaces, ICON, icon, ORNAMENT, PATTERN } from "./performance-html.js";

ICON.eval = '<path d="M12 3l2.6 5.6 6.1.7-4.5 4.2 1.2 6L12 16.6 6.6 19.5l1.2-6L3.3 9.3l6.1-.7z"/>';
ICON.data = '<path d="M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>';
ICON.change = '<path d="M4 12a8 8 0 0 1 14-5l2 2M20 12a8 8 0 0 1-14 5l-2-2M20 4v5h-5M4 20v-5h5"/>';

const HEALTH = { good: ["#08336D", "#fff"], watch: ["#C5A45D", "#08336D"], risk: ["#A51C30", "#fff"] };

export async function scenarioExecutiveHtml(d) {
  const sc = d.scenario, sm = d.summary, tl = d.timeline, u = d.usage;
  const nm = d.not_measured;
  const na = (v, suf = "", empty = "—") => (v === null || v === undefined ? empty : `${fmtNumber(v)}${suf}`);
  const due = tl.phases.filter((p) => p.on_time || p.overdue);
  const onTime = due.length ? `${Math.round((tl.phases.filter((p) => p.on_time).length * 100) / due.length)}%` : "—";
  const openCr = d.changes.filter((c) => !["مغلق (منفذ)", "مرفوض", "ملغى"].includes(c.status)).length;
  const kpi = [["eval", "نتيجة التقييم", na(sm.eval_pct, "%", "لم يُقيَّم")], ["data", "اكتمال البيانات", na(sm.completeness, "%")],
    ["users", "المتدربون", na(u.trainees, "", nm)], ["time", "المراحل في موعدها", onTime],
    ["change", "طلبات تعديل مفتوحة", fmtNumber(openCr)], ["ip", "الملكية الفكرية", sm.ip ? "مرفقة" : "غير مرفقة"]];
  const [hb, hf] = HEALTH[sm.health] || HEALTH.watch;
  const li = (rows) => rows.map(([k, v]) => `<li><span>${esc(k)}</span><b>${esc(v)}</b></li>`).join("") || `<li><span>لا توجد بيانات.</span></li>`;
  const dt = (v) => (v ? fmtDate(v) : "—");
  const docState = (lst) => (lst.length ? `${lst[0].status} – الإصدار ${lst[0].version}` : "غير موجودة");
  const phases = tl.phases.slice(0, 8).map((p) => [p.name, p.overdue ? `متأخرة ${p.days_late} يومًا` : (p.on_time ? "في موعدها" : (p.test || "قيد التنفيذ"))]);
  const dates = tl.key_dates.map((k) => [k.label, dt(k.date)]);
  const fonts = await fontFaces();
  return `<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>تقرير أداء السيناريو – ${esc(sc.name)}</title>
<style>${fonts}
:root{--navy:#08336D;--mid:#174A85;--gold:#C5A45D;--mgold:#A39462;--ivory:#F5F3EC;--grey:#777B80;--claret:#A51C30}
*{box-sizing:border-box}body{margin:0;background:var(--ivory) url("data:image/svg+xml;utf8,${PATTERN}");font-family:"DIN Next Arabic","IBM Plex Sans Arabic",Cairo,Tahoma,sans-serif;color:#33383d}
.page{max-width:1280px;margin:0 auto;padding:0 0 18px}
header{position:relative;color:#fff;background:linear-gradient(135deg,var(--navy) 0%,var(--mid) 100%);padding:30px 44px 30px;border-bottom:3px solid var(--gold);display:flex;justify-content:space-between;align-items:flex-end;gap:20px;flex-wrap:wrap}
header:before,footer:before{content:"";position:absolute;inset-inline:0;height:22px;background:url("data:image/svg+xml;utf8,${ORNAMENT}") repeat-x center/22px;opacity:.55}
header:before{top:0}
.tag{display:inline-block;color:var(--gold);font-weight:700;font-size:13px;margin-top:8px}
h1{margin:6px 0 4px;font-size:30px;font-weight:700}.sub{color:#d8e0ec;font-size:14px}.sub b{color:var(--gold)}
.health{border-radius:14px;padding:12px 22px;text-align:center;font-weight:700;font-size:20px;background:${hb};color:${hf};border:2px solid var(--gold)}.health small{display:block;font-size:12px;font-weight:400;opacity:.85}
main{padding:0 36px;margin-top:20px}
.facts{display:flex;flex-wrap:wrap;gap:8px 18px;font-size:13px;color:var(--grey);margin-bottom:14px}.facts b{color:var(--navy)}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:12px}
.card{background:#fff;border-radius:14px;box-shadow:0 2px 10px rgba(8,51,109,.08);border-top:3px solid var(--gold);padding:14px}
.k{display:flex;flex-direction:column;gap:6px;align-items:flex-start}.k b{font-size:24px;color:var(--navy);line-height:1.1}.k span{font-size:12.5px;color:var(--grey)}
.ic{width:34px;height:34px;border-radius:50%;background:var(--navy);color:var(--gold);display:grid;place-items:center}.ic svg{width:18px;height:18px}
h2{color:var(--navy);font-size:18px;margin:18px 0 8px;display:flex;align-items:center;gap:8px}h2:before{content:"";width:5px;height:18px;background:var(--gold);border-radius:2px}
h3{margin:0 0 8px;font-size:14px;color:var(--navy)}
.grid{display:grid;grid-template-columns:1.3fr 1fr 1fr;gap:12px}
.notes{margin:0;padding:0;list-style:none}.notes li{padding:8px 12px;margin-bottom:6px;border-radius:8px;background:#faf9f4;border-inline-start:4px solid var(--gold);font-size:13.5px}
.notes.risk li{border-color:var(--claret)}
.rec{margin-top:10px;font-size:13.5px}.rec b{color:var(--gold)}
ul.l{list-style:none;margin:0;padding:0}ul.l li{display:flex;justify-content:space-between;gap:10px;padding:6px 0;font-size:13px;border-bottom:1px solid #eee}ul.l li b{color:var(--navy);font-weight:700;text-align:end}
footer{position:relative;margin-top:22px;background:var(--navy);color:#cfd8e6;font-size:12px;padding:26px 36px 12px;display:flex;justify-content:space-between}
footer:before{top:4px}
.note{color:var(--grey);font-size:11.5px;margin-top:10px}
.tools{position:fixed;inset-inline-start:16px;bottom:16px;display:flex;gap:8px}.tools button{font:inherit;font-size:12.5px;border:1px solid var(--mgold);background:#fff;color:var(--navy);border-radius:20px;padding:6px 14px;cursor:pointer}.tools button.on{background:var(--navy);color:var(--gold)}
@media(max-width:1000px){.kpis{grid-template-columns:repeat(3,1fr)}.grid{grid-template-columns:1fr 1fr}}
@media(max-width:640px){header{padding:24px 20px}h1{font-size:22px}main{padding:0 14px}.kpis{grid-template-columns:1fr 1fr}.grid{grid-template-columns:1fr}footer{flex-direction:column;gap:6px}}
@media print{@page{size:A4 landscape;margin:8mm}body{-webkit-print-color-adjust:exact;print-color-adjust:exact}.tools{display:none}}
</style></head><body><div class="page" spellcheck="false">
<header><div><div class="tag">تقرير أداء السيناريو · ${esc(sc.ref)}</div><h1>${esc(sc.name)}</h1>
<div class="sub">الجهة الطالبة: <b>${esc(sc.requesting || "غير محدد")}</b> · تاريخ الإعداد: <b>${esc(fmtDate(d.as_of))}</b></div></div>
<div class="health">${esc(sm.health_label)}<small>حالة السيناريو</small></div></header>
<main>
<div class="facts">${[["التصنيف", sc.category], ["نوع التدريب", sc.training_type], ["نوع التقنية", sc.virtual_type], ["التقنية", sc.technology], ["المرحلة", sc.stage]]
    .map(([k, v]) => `<span><b>${esc(k)}:</b> ${esc(v || "غير محدد")}</span>`).join("")}</div>
<section class="kpis">${kpi.map(([k, l, v]) => `<div class="card k">${icon(k)}<b>${esc(v)}</b><span>${esc(l)}</span></div>`).join("")}</section>
<h2>الخلاصة والقرار</h2>
<section class="grid">
<div class="card"><h3>أهم الملاحظات</h3><ul class="notes ${sm.health === "risk" ? "risk" : ""}">${sm.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>
<div class="rec">التوصية المسجلة: <b>${esc(sm.recommendation || "لا توجد توصية مسجلة")}</b></div></div>
<div class="card"><h3>${tl.phases.length ? "مراحل التطوير" : "التواريخ الأساسية"}</h3><ul class="l">${li(tl.phases.length ? phases : dates)}</ul></div>
<div class="card"><h3>الوثائق والتسليم</h3><ul class="l">${li([["وثيقة المتطلبات SRS", docState(d.documents.srs)], ["الاحتياج التدريبي", docState(d.documents.tna)],
    ["الملكية الفكرية", d.documents.ip_files.length ? "مرفقة" : "غير مرفقة"], ["التسليم", d.handovers.length ? dt(d.handovers[0].date) : "لم يُسلَّم"],
    ["المدة: مقدّرة / فعلية", `${na(tl.est_days)} / ${na(tl.actual_days)} يوم`], ["التكلفة: تقديرية / فعلية", `${na(tl.est_cost)} / ${na(tl.actual_cost)}`]])}</ul></div>
</section>
<p class="note">${sc.inventory ? "سيناريو محصور: أُدخل بعد تنفيذه، فلا يوجد له سجل مراحل. " : ""}جميع الأرقام من سجل السيناريو. «${esc(nm)}» تعني أن القيمة لم تُدخل.</p>
</main>
<footer><span>تقرير أداء السيناريو</span><span>${esc(sc.ref)}</span></footer>
</div>
<div class="tools"><button type="button" id="edit">✎ تعديل النصوص</button><button type="button" id="prn">طباعة</button></div>
<script>document.getElementById("prn").addEventListener("click",function(){window.print();});
document.getElementById("edit").addEventListener("click",function(){var pg=document.querySelector(".page");var on=pg.contentEditable!=="true";pg.contentEditable=on?"true":"false";this.classList.toggle("on",on);this.textContent=on?"✓ إنهاء التعديل":"✎ تعديل النصوص";});</script>
</body></html>`;
}
