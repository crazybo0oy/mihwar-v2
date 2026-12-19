import { t as tr } from "../assets/js/i18n.js";
// 2.1.0: printable performance report ("تقرير الأداء", owner's request 2026-12-19): the department's work in a
// period (all years, one year, or from-to). Figures come from GET /performance; nothing is estimated. Bars are plain
// HTML so they print exactly as they appear. Print/PDF = the browser.
import { api } from "../assets/js/api.js";
import { printConfig } from "../assets/js/theme.js";
import { esc, fmtDate, fmtNumber, icons } from "../assets/js/ui.js";

const NA = () => tr("غير متوفر");
const num = (v, suffix = "") => (v === null || v === undefined ? NA() : `${fmtNumber(v)}${suffix}`);

function bars(items, empty) {
  if (!items || !items.length) return `<p class="text-muted small">${esc(empty || tr("لا توجد بيانات في هذه الفترة."))}</p>`;
  const max = Math.max(...items.map((i) => i.value), 1);
  const total = items.reduce((a, i) => a + i.value, 0);
  return `<div class="mh-pf-bars">${items.map((i) => `<div class="mh-pf-bar">
    <span class="mh-pf-lbl">${esc(tr(i.label))}</span>
    <span class="mh-pf-track"><span class="mh-pf-fill" data-w="${Math.round((i.value * 100) / max)}"></span></span>
    <span class="mh-pf-val">${fmtNumber(i.value)} ${tr("سيناريو")} <small>· ${Math.round((i.value * 100) / total)}% ${tr("من الإجمالي")}</small></span></div>`).join("")}</div>`;
}

function cards(list) {
  return `<div class="mh-pf-cards">${list.map(([k, v, hint]) => `<div class="mh-pf-card"><b>${esc(v)}</b><span>${esc(k)}</span>${hint ? `<small>${esc(hint)}</small>` : ""}</div>`).join("")}</div>`;
}

function table(head, rows) {
  if (!rows.length) return `<p class="text-muted small">${tr("لا توجد بيانات في هذه الفترة.")}</p>`;
  return `<table class="mh-doc-table grid"><thead><tr>${head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}

function periodText(p) {
  if (!p.from && !p.to) return tr("كل السنوات");
  if (p.from && p.to && p.from.slice(0, 4) === p.to.slice(0, 4) && p.from.endsWith("-01-01") && p.to.endsWith("-12-31")) return `${tr("سنة")} ${p.from.slice(0, 4)}`;
  return `${p.from ? fmtDate(p.from) : "…"} — ${p.to ? fmtDate(p.to) : "…"}`;
}

function sections(d) {
  const s = d.summary, dv = d.dev, r = d.results;
  const sec = (title, body) => [title, body];
  return [
    sec(tr("الملخص التنفيذي"), cards([
      [tr("إجمالي السيناريوهات في الفترة"), num(s.total)], [tr("السيناريوهات الفعالة"), num(s.active)],
      [tr("طلبات التصميم الواردة"), num(s.requests)], [tr("الطلبات المعتمدة"), num(s.approved)],
      [tr("التسليمات"), num(s.handovers)], [tr("متوسط أيام القرار"), num(s.decision_days)],
      [tr("المراحل المنجزة في موعدها"), num(s.on_time_pct, "%")], [tr("البطاقات المعتمدة البيانات"), num(s.approved_data)],
    ]) + `<p class="small text-muted mt-2">${tr("إجمالي السجل كاملًا:")} ${fmtNumber(s.registry_total)}</p>`),
    sec(tr("إجمالي السيناريوهات"), `<h4 class="mh-pf-h">${tr("حسب نوع السجل")}</h4>${bars(d.origin)}<h4 class="mh-pf-h">${tr("حسب المرحلة الحالية")}</h4>${bars(d.stages)}`),
    sec(tr("التصنيف"), `<h4 class="mh-pf-h">${tr("نوع التدريب (تدريبي / تعليمي)")}</h4>${bars(d.training_type)}
      <h4 class="mh-pf-h">${tr("نوع التقنية الافتراضية")}</h4>${bars(d.virtual_type)}
      <h4 class="mh-pf-h">${tr("التصنيف الرئيسي")}</h4>${bars(d.category)}<h4 class="mh-pf-h">${tr("التصنيف الفرعي")}</h4>${bars(d.sub_category)}
      <h4 class="mh-pf-h">${tr("نوع المحاكاة")}</h4>${bars(d.simulation)}<h4 class="mh-pf-h">${tr("الفئة المستهدفة")}</h4>${bars(d.target_group)}`),
    sec(tr("الجهات"), `<h4 class="mh-pf-h">${tr("الجهة الطالبة")}</h4>${bars(d.requesting)}      <h4 class="mh-pf-h">${tr("نوع التطوير")}</h4>${bars(d.development_type)}`),
    sec(tr("التقنيات المستخدمة"), `<h4 class="mh-pf-h">${tr("التقنية")}</h4>${bars(d.technology)}<h4 class="mh-pf-h">${tr("محرك التطوير")}</h4>${bars(d.engine)}
      <h4 class="mh-pf-h">${tr("النظارة / الجهاز")}</h4>${bars(d.headset)}`),
    sec(tr("أداء الإدارة في التطوير"), cards([
      [tr("الطلبات الواردة"), num(s.requests)], [tr("معتمد"), num(s.approved)], [tr("مرفوض"), num(s.rejected)], [tr("مؤجل"), num(s.deferred)],
      [tr("مراحل التطوير المستحقة"), num(dv.phases_due)], [tr("منجزة في موعدها"), num(dv.phases_on_time)],
      [tr("متأخرة حاليًا"), num(dv.phases_late)], [tr("اختبارات القبول"), num(dv.acceptance)],
      [tr("قبول من أول مرة"), dv.acceptance ? `${Math.round((dv.acceptance_first_pass * 100) / dv.acceptance)}%` : NA()],
    ]) + `<h4 class="mh-pf-h">${tr("قرارات الطلبات")}</h4>${bars(d.decisions)}
      <h4 class="mh-pf-h">${tr("أكثر المراحل تأخرًا")}</h4>${table([tr("المرحلة"), tr("التسليم المخطط"), tr("أيام التأخير")],
        dv.late_items.map((x) => [x.name, fmtDate(x.planned_end), fmtNumber(x.days_late)]))}`),
    sec(tr("الاتجاه السنوي"), table([tr("السنة"), tr("سيناريوهات مسجلة"), tr("طلبات واردة"), tr("تسليمات")],
      d.trend.map((x) => [String(x.year), fmtNumber(x.registered), fmtNumber(x.requests), fmtNumber(x.handovers)]))),
    sec(tr("الحالة التشغيلية (اليوم)"), bars(d.status)),
    sec(tr("طلبات التعديل والتحسين"), cards([[tr("طلبات في الفترة"), num(d.changes.total)], [tr("منجزة أو مغلقة"), num(d.changes.closed)]]) + bars(d.changes.status)),
    sec(tr("الاستخدام والنتائج"), cards([
      [tr("الجلسات"), num(s.sessions)], [tr("المتدربون"), num(s.trainees)], [tr("ساعات التدريب"), num(s.hours)],
      [tr("سيناريوهات لها سجل استخدام"), num(r.with_usage)], [tr("متوسط نسبة الاجتياز"), num(r.pass_rate, "%")],
      [tr("متوسط رضا المتدربين"), num(r.satisfaction)]])),
    sec(tr("التقييم"), cards([[tr("سيناريوهات مقيّمة"), num(r.evaluated)], [tr("متوسط درجة التقييم"), num(r.eval_score)]])),
    sec(tr("اكتمال البيانات (اليوم)"), cards([[tr("متوسط اكتمال البطاقات"), num(d.completeness, "%")]])),
    sec(tr("مؤشرات الأداء"), table([tr("المؤشر"), tr("البسط / المقام"), tr("القيمة"), tr("المستهدف")],
      d.kpis.map((k) => [k.name_ar, k.numerator === null || k.numerator === undefined ? "—" : `${fmtNumber(k.numerator)} / ${fmtNumber(k.denominator)}`,
        k.value === null || k.value === undefined ? NA() : `${fmtNumber(k.value)}${k.unit === "percent" ? "%" : ""}`,
        k.target === null || k.target === undefined ? "—" : fmtNumber(k.target)]))),
    sec(tr("ملاحظات على البيانات"), `<ul class="small">
      <li>${tr("الجهد الفعلي بالساعات غير متوفر: النظام لا يسجّل ساعات العمل.")}</li>
      <li>${tr("التكلفة الفعلية تظهر فقط إذا أُدخلت في البطاقات.")}</li>
      <li>${tr("الحالة التشغيلية واكتمال البيانات كما هي اليوم، لا في الفترة المختارة.")}</li>
      <li>${tr("السيناريو يُحتسب في سنة انتهاء تطويره، وإن لم توجد ففي سنة تسجيله.")}</li>
      <li>${tr("القيم «غير محدد» تعني أن الحقل فارغ في البطاقة.")}</li></ul>`),
  ];
}

export async function render(el, { params }) {
  const mode = params.get("mode") || "all";
  const year = params.get("year") || String(new Date().getFullYear());
  const from = params.get("from") || "", to = params.get("to") || "";
  const q = new URLSearchParams();
  if (mode === "year") { q.set("date_from", `${year}-01-01`); q.set("date_to", `${year}-12-31`); }
  if (mode === "range") { if (from) q.set("date_from", from); if (to) q.set("date_to", to); }
  const [d, pc] = await Promise.all([api(`/performance?${q}`), printConfig()]);
  const years = []; for (let y = new Date().getFullYear(); y >= 2015; y--) years.push(y);
  const org = `<strong>${esc(pc.org_name || "")}</strong><span>${esc([pc.center_name, pc.dept_name].filter(Boolean).join(" · "))}</span>`;
  const pos = pc.org_position || "below";
  const parts = sections(d);
  el.innerHTML = `
    <form class="card card-body mb-3 mh-no-print" id="pf-form">
      <div class="d-flex flex-wrap gap-3 align-items-end">
        <div><label class="form-label small">${tr("الفترة")}</label>
          <select class="form-select" name="mode">
            <option value="all" ${mode === "all" ? "selected" : ""}>${tr("كل السنوات")}</option>
            <option value="year" ${mode === "year" ? "selected" : ""}>${tr("سنة محددة")}</option>
            <option value="range" ${mode === "range" ? "selected" : ""}>${tr("من تاريخ إلى تاريخ")}</option></select></div>
        <div data-show="year" class="${mode === "year" ? "" : "d-none"}"><label class="form-label small">${tr("السنة")}</label>
          <select class="form-select" name="year">${years.map((y) => `<option ${String(y) === year ? "selected" : ""}>${y}</option>`).join("")}</select></div>
        <div data-show="range" class="${mode === "range" ? "" : "d-none"}"><label class="form-label small">${tr("من")}</label><input type="date" class="form-control" name="from" value="${esc(from)}"></div>
        <div data-show="range" class="${mode === "range" ? "" : "d-none"}"><label class="form-label small">${tr("إلى")}</label><input type="date" class="form-control" name="to" value="${esc(to)}"></div>
        <button class="btn btn-outline-primary" type="submit"><i data-lucide="refresh-cw"></i> ${tr("عرض")}</button>
        <button class="btn btn-primary ms-auto" type="button" id="pf-print"><i data-lucide="printer"></i> ${tr("طباعة / PDF")}</button>
      </div></form>
    <article class="mh-srs-doc mh-dossier mh-pf">
      <section class="mh-srs-cover" dir="rtl">
        <div class="mh-srs-cover-band" aria-hidden="true"></div>
        <div class="mh-srs-cover-main">
          ${pos === "above" ? `<div class="mh-srs-org-top">${org}</div>` : ""}
          <span class="mh-srs-tag">${tr("تقرير الأداء")}</span>
          <h1>${tr("أداء الإدارة في تطوير السيناريوهات")}</h1>
          <div class="mh-srs-en" dir="ltr"><div>PERFORMANCE REPORT</div></div>
          <div class="mh-srs-rule"></div>
          <table class="mh-srs-info"><tbody>
            <tr><th>${tr("الفترة")}</th><td>${esc(periodText(d.period))}</td></tr>
            <tr><th>${tr("إجمالي السيناريوهات")}</th><td>${fmtNumber(d.summary.total)}</td></tr>
            <tr><th>${tr("تاريخ إعداد التقرير")}</th><td>${esc(fmtDate(d.as_of))}</td></tr></tbody></table>
          <footer>${pos === "below" ? org : ""}<em>${esc(fmtDate(d.as_of))}</em></footer>
        </div>
      </section>
      <section class="mh-srs-page" dir="rtl"><h2>${tr("الفهرس")}</h2>
        <ol class="mh-srs-toc">${parts.map(([tt], i) => `<li>${i + 1}. ${esc(tt)}</li>`).join("")}</ol></section>
      ${parts.map(([tt, body], i) => `<section class="mh-srs-page mh-dossier-part ${i === 0 ? "mh-pf-break" : ""}" dir="rtl">
        <div class="mh-dossier-kicker">${tr("تقرير الأداء")} · ${esc(periodText(d.period))}</div>
        <h2>${i + 1}. ${esc(tt)}</h2>${body.includes("mh-pf-bars") ? `<p class="mh-pf-note">${tr("الرقم = عدد السيناريوهات في البند، والنسبة = حصته من الإجمالي، وليست نسبة إنجاز.")}</p>` : ""}
        <div class="mh-dossier-body">${body}</div></section>`).join("")}
      <footer class="mh-doc-foot mh-dossier-foot"><span>${esc(pc.footer_text || "")}</span><span>${tr("تقرير الأداء")} · ${esc(periodText(d.period))}</span></footer>
    </article>`;
  icons(el);
  el.querySelectorAll(".mh-pf-fill[data-w]").forEach((n) => { n.style.width = `${Number(n.dataset.w) || 0}%`; });
  const form = el.querySelector("#pf-form");
  form.mode.addEventListener("change", () => form.querySelectorAll("[data-show]").forEach((n) => n.classList.toggle("d-none", n.dataset.show !== form.mode.value)));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const p = new URLSearchParams({ mode: form.mode.value });
    if (form.mode.value === "year") p.set("year", form.year.value);
    if (form.mode.value === "range") { if (form.from.value) p.set("from", form.from.value); if (form.to.value) p.set("to", form.to.value); }
    location.hash = `#/performance?${p}`;
  });
  el.querySelector("#pf-print").addEventListener("click", () => {
    document.body.classList.add("mh-printing-report");
    window.print();
    document.body.classList.remove("mh-printing-report");
  });
}
