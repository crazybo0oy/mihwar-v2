// 2.1.0: one-page executive summary of the design section report, downloaded as a self-contained .html file
// (owner's request 2026-12-19) in the owner's approved identity: royal blue #08336D, mid blue #174A85, gold
// #C5A45D, matte gold #A39462, ivory #F5F3EC, grey #777B80, claret #A51C30 for alerts only; Islamic geometric
// ornament, white cards with a thin gold top line, no logos. Every value comes from GET /performance (already on
// the page) and is escaped; chart pictures are the page's own canvases. Texts are editable in the browser.
import { esc, fmtDate, fmtNumber } from "../assets/js/ui.js";

const FONTS = [["400", "ibm-plex-sans-arabic-arabic-400-normal.woff2"], ["700", "ibm-plex-sans-arabic-arabic-700-normal.woff2"],
  ["400", "ibm-plex-sans-arabic-latin-400-normal.woff2"], ["700", "ibm-plex-sans-arabic-latin-700-normal.woff2"]];

async function fontFaces() {
  const out = [];
  for (const [w, f] of FONTS) {
    try {
      const buf = await (await fetch(`assets/fonts/ibm-plex-sans-arabic/${f}`)).arrayBuffer();
      let bin = "";
      const bytes = new Uint8Array(buf);
      for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
      out.push(`@font-face{font-family:"IBM Plex Sans Arabic";font-weight:${w};src:url(data:font/woff2;base64,${btoa(bin)}) format("woff2");}`);
    } catch { /* the system font is used */ }
  }
  return out.join("");
}

// interlaced eight-point star band (gold), used at the top and the bottom
const ORNAMENT = `<svg xmlns='http://www.w3.org/2000/svg' width='56' height='56' viewBox='0 0 56 56'><g fill='none' stroke='%23C5A45D' stroke-width='1'><path d='M28 4l7 17 17 7-17 7-7 17-7-17-17-7 17-7z'/><rect x='14' y='14' width='28' height='28' transform='rotate(45 28 28)'/><circle cx='28' cy='28' r='6'/></g></svg>`;
const PATTERN = `<svg xmlns='http://www.w3.org/2000/svg' width='80' height='80' viewBox='0 0 80 80'><g fill='none' stroke='%23777B80' stroke-width='.8' opacity='.08'><path d='M40 6l10 24 24 10-24 10-10 24-10-24-24-10 24-10z'/><rect x='22' y='22' width='36' height='36' transform='rotate(45 40 40)'/></g></svg>`;

const ICON = {
  total: '<path d="M4 5h16v4H4zM4 11h16v8H4z"/>', active: '<path d="M5 12l4 4 10-10"/>', req: '<path d="M6 3h9l4 4v14H6zM14 3v5h5"/>',
  ok: '<circle cx="12" cy="12" r="8"/><path d="M8.5 12.5l2.5 2.5 4.5-5"/>', hand: '<path d="M4 12h12M12 6l6 6-6 6"/>',
  time: '<circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2"/>', ip: '<path d="M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z"/>',
  users: '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3 3-5 6-5s6 2 6 5M16 11a3 3 0 1 0 0-6M21 20c0-2-1-4-4-5"/>',
};
const icon = (k) => `<span class="ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICON[k]}</svg></span>`;

function top(items, n = 5) {
  const total = items.reduce((a, i) => a + i.value, 0) || 1;
  return items.slice(0, n).map((i) => `<li><span>${esc(i.label)}</span><b>${fmtNumber(i.value)}</b><i style="width:${Math.round((i.value * 100) / total)}%"></i></li>`).join("");
}

export async function executiveHtml(d, period, charts) {
  const s = d.summary, dv = d.dev;
  const na = (v, suf = "") => (v === null || v === undefined ? "—" : `${fmtNumber(v)}${suf}`);
  const kpi = [["total", "إجمالي السيناريوهات", na(s.total)], ["active", "السيناريوهات الفعالة", na(s.active)],
    ["req", "طلبات التصميم الواردة", na(s.requests)], ["ok", "الطلبات المعتمدة", na(s.approved)],
    ["hand", "التسليمات", na(s.handovers)], ["time", "المراحل في موعدها", na(s.on_time_pct, "%")],
    ["ip", "لها ملكية فكرية", `${na(d.ip.with)} <small>/ ${na(d.ip.with + d.ip.without)}</small>`],
    ["users", "المتدربون", na(s.trainees)]];
  const chartCard = (key, title) => (charts[key]
    ? `<div class="card ch"><h3>${esc(title)}</h3><img alt="${esc(title)}" src="${charts[key]}"></div>` : "");
  const late = dv.phases_late ? `<div class="alert">⚠ ${fmtNumber(dv.phases_late)} مرحلة تطوير متأخرة حاليًا عن موعدها المخطط.</div>` : "";
  const fonts = await fontFaces();
  return `<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>تقرير قسم التصميم في التطوير – ${esc(period)}</title>
<style>${fonts}
:root{--navy:#08336D;--mid:#174A85;--gold:#C5A45D;--mgold:#A39462;--ivory:#F5F3EC;--grey:#777B80;--claret:#A51C30}
*{box-sizing:border-box}body{margin:0;background:var(--ivory) url("data:image/svg+xml;utf8,${PATTERN}");font-family:"DIN Next Arabic","IBM Plex Sans Arabic",Cairo,Tahoma,sans-serif;color:#33383d}
.page{max-width:1280px;margin:0 auto;padding:0 0 18px}
header{position:relative;color:#fff;background:linear-gradient(135deg,var(--navy) 0%,var(--mid) 100%);padding:30px 44px 46px;clip-path:polygon(0 0,100% 0,100% 100%,0 86%)}
header:before,footer:before{content:"";position:absolute;inset-inline:0;height:22px;background:url("data:image/svg+xml;utf8,${ORNAMENT}") repeat-x center/22px;opacity:.55}
header:before{top:0}
.tag{display:inline-block;color:var(--gold);font-weight:700;font-size:13px;letter-spacing:.5px;margin-top:8px}
h1{margin:6px 0 4px;font-size:34px;font-weight:700}h1 span{color:var(--gold)}
.sub{color:#d8e0ec;font-size:14px}.sub b{color:var(--gold)}
.rule{height:2px;width:120px;background:var(--gold);margin:12px 0 0}
main{padding:0 36px;margin-top:20px;position:relative}
.kpis{display:grid;grid-template-columns:repeat(8,1fr);gap:12px}
.card{background:#fff;border-radius:14px;box-shadow:0 2px 10px rgba(8,51,109,.08);border-top:3px solid var(--gold);padding:14px 14px 12px}
.k{display:flex;flex-direction:column;gap:6px;align-items:flex-start}.k b{font-size:28px;color:var(--navy);line-height:1}.k b small{font-size:14px;color:var(--grey)}
.k span{font-size:12.5px;color:var(--grey)}
.ic{width:34px;height:34px;border-radius:50%;background:var(--navy);color:var(--gold);display:grid;place-items:center}.ic svg{width:18px;height:18px}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:14px}
h2{color:var(--navy);font-size:18px;margin:18px 0 8px;display:flex;align-items:center;gap:8px}h2:before{content:"";width:5px;height:18px;background:var(--gold);border-radius:2px}
h3{margin:0 0 6px;font-size:14px;color:var(--navy)}
.ch img{width:100%;height:150px;object-fit:contain}
.lists{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
ul{list-style:none;margin:0;padding:0}li{position:relative;display:flex;justify-content:space-between;padding:6px 0 8px;font-size:13px;border-bottom:1px solid #eee}
li b{color:var(--navy)}li i{position:absolute;bottom:2px;inset-inline-start:0;height:3px;background:linear-gradient(90deg,var(--gold),var(--mgold));border-radius:2px}
.perf{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;font-size:13px}.perf div{background:#f8f7f2;border-radius:10px;padding:10px;border-inline-start:3px solid var(--mgold)}
.perf b{display:block;font-size:20px;color:var(--gold)}
.alert{margin-top:12px;background:#fff;border-inline-start:4px solid var(--claret);color:var(--claret);padding:10px 14px;border-radius:8px;font-weight:700;font-size:13.5px}
footer{position:relative;margin-top:22px;background:var(--navy);color:#cfd8e6;font-size:12px;padding:26px 36px 12px;display:flex;justify-content:space-between}
footer:before{top:4px}
.note{color:var(--grey);font-size:11.5px;margin-top:10px}
@media(max-width:1000px){.kpis{grid-template-columns:repeat(4,1fr)}.grid,.lists{grid-template-columns:1fr 1fr}.perf{grid-template-columns:1fr 1fr}}
@media(max-width:640px){header{padding:24px 20px 36px}h1{font-size:24px}main{padding:0 14px}.kpis{grid-template-columns:1fr 1fr}.grid,.lists,.perf{grid-template-columns:1fr!important}footer{flex-direction:column;gap:6px}}
@media print{@page{size:A4 landscape;margin:8mm}body{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
</style></head><body><div class="page" contenteditable="true" spellcheck="false">
<header><div class="tag">الملخص التنفيذي</div><h1>تقرير قسم التصميم <span>في التطوير</span></h1>
<div class="sub">الفترة: <b>${esc(period)}</b> · تاريخ الإعداد: <b>${esc(fmtDate(d.as_of))}</b></div><div class="rule"></div></header>
<main>
<section class="kpis">${kpi.map(([k, l, v]) => `<div class="card k">${icon(k)}<b>${v}</b><span>${esc(l)}</span></div>`).join("")}</section>
${late}
<h2>التصنيف والتقنيات</h2>
<section class="grid">${chartCard("training_type", "نوع التدريب")}${chartCard("virtual_type", "نوع التقنية الافتراضية")}${chartCard("technology", "التقنية")}${chartCard("ip", "الملكية الفكرية")}</section>
<h2>أداء القسم والاتجاه</h2>
<section class="grid" style="grid-template-columns:2fr 1fr 1fr">${chartCard("trend", "الاتجاه السنوي")}
<div class="card"><h3>أداء التطوير</h3><div class="perf" style="grid-template-columns:1fr 1fr">
<div><b>${na(dv.phases_due)}</b>مراحل مستحقة</div><div><b>${na(dv.phases_on_time)}</b>منجزة في موعدها</div>
<div><b>${na(s.decision_days)}</b>متوسط أيام القرار</div><div><b>${dv.acceptance ? `${Math.round((dv.acceptance_first_pass * 100) / dv.acceptance)}%` : "—"}</b>قبول من أول مرة</div></div></div>
<div class="card"><h3>الجهات الطالبة الأكثر</h3><ul>${top(d.requesting)}</ul></div></section>
<h2>نظرة سريعة</h2>
<section class="lists"><div class="card"><h3>التصنيف الرئيسي</h3><ul>${top(d.category)}</ul></div>
<div class="card"><h3>الحالة التشغيلية</h3><ul>${top(d.status)}</ul></div>
<div class="card"><h3>محرك التطوير</h3><ul>${top(d.engine)}</ul></div></section>
<p class="note">جميع الأرقام من سجل السيناريوهات للفترة المحددة. الحالة التشغيلية كما هي اليوم. «غير محدد» = حقل فارغ في البطاقة.</p>
</main>
<footer><span>تقرير قسم التصميم في التطوير</span><span>${esc(period)}</span></footer>
</div></body></html>`;
}
