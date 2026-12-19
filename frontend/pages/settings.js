import { IS_EN, t as tr, tn } from "../assets/js/i18n.js";
// System settings (section 24 + section 30): identity texts, colours/font/logo, dashboard layout, menu
// names, the isolated demo display mode, Excel/CSV import with preview, and the full export.
import { api, download, upload, validationMessage } from "../assets/js/api.js";
import { MENU } from "../assets/js/menu.js";
import { applyPrint, applyTheme, loadTheme } from "../assets/js/theme.js";
import { closeModal, confirmDialog, emptyState, esc, fmtDateTime, fmtNumber, icons, openModal, setBusy, toast } from "../assets/js/ui.js";

let dirty = false;
export const isDirty = () => dirty;
export function destroy() { dirty = false; }

const CHART_TYPES = { bar: tr("أعمدة"), line: tr("خطي"), pie: tr("دائري"), doughnut: tr("حلقي") };

const TABS = [
  ["identity", tr("الهوية والنصوص"), ["settings.manage"]],
  ["look", tr("الألوان والخط والشعار"), ["settings.manage"]],
  ["layout", tr("عناصر لوحة المعلومات"), ["settings.manage"]],
  ["menus", tr("أسماء القوائم"), ["settings.manage"]],
  ["requests", tr("الطلبات والتذكيرات"), ["settings.manage"]],
  ["srs", tr("وثيقة المتطلبات"), ["settings.manage"]],
  ["demo", tr("وضع العرض التجريبي"), ["demo.manage"]],
  ["import", tr("استيراد البيانات"), ["data.import"]],
  ["export", tr("تصدير جميع البيانات"), ["data.export"]],
  ["backup", tr("النسخ الاحتياطي والتحديث"), ["data.export"]],
];

export async function render(el, { ctx, params }) {
  dirty = false;
  const isAdmin = (ctx.me?.roles || []).some((r) => r.code === "admin");
  const tabs = TABS.filter(([k, , p]) => ctx.has(...p) && (k !== "backup" || isAdmin));
  const tab = tabs.find(([k]) => k === params.get("tab")) ? params.get("tab") : tabs[0][0];
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${tr("إعدادات النظام")}</h1>
      <p>${tr("تخصيص الواجهة دون تعديل الشفرة البرمجية، ووضع العرض التجريبي المعزول، واستيراد البيانات وتصديرها. جميع التغييرات تسجل في سجل التدقيق.")}</p></div></div>
    <ul class="nav nav-tabs mh-tabs mb-3" role="tablist">
      ${tabs.map(([k, l]) => `<li class="nav-item"><a class="nav-link ${k === tab ? "active" : ""}" href="#/settings?tab=${k}" ${k === tab ? 'aria-current="page"' : ""}>${l}</a></li>`).join("")}
    </ul>
    <div id="st-body"><div class="mh-loading" role="status">${tr("جار التحميل...")}</div></div>`;
  const body = el.querySelector("#st-body");
  const fn = { identity, look, layout, menus, requests: sodTab, srs: srsTab, demo, import: importTab, export: exportTab, backup: backupTab }[tab];
  await fn(body, ctx, params);
  icons(body);
}

// ------------------------------------------------------------------ 2.0.0: separation of duties (request approval)
async function sodTab(body) {
  const wf = await api("/settings/workflow");
  const cur = wf.sod_request_approval;
  const MODES = [
    ["off", tr("معطل"), tr("لا فحص. يسجل الاعتماد الذاتي كعلامة فقط (غير مستحسن).")],
    ["warn", tr("تنبيه (الافتراضي)"), tr("يسمح لمن سجل الطلب أو أعد دراسته باعتماده بشرط كتابة سند الاعتماد الذاتي، ويظهر بعلامة \"اعتماد ذاتي\" في البطاقة والسجل وسجل التدقيق.")],
    ["enforce", tr("منع"), tr("يمنع من سجل الطلب أو أعد دراسته من اعتماده. يستخدم عند وجود معتمد ثان في الفريق.")],
  ];
  body.innerHTML = `<form class="mh-card" id="sod-form" novalidate><div class="mh-card-body">
      <input type="hidden" name="mode" value="${esc(cur || "off")}"><!-- 2.1.0: separation of duties not shown in personal use -->
      <label class="form-label" for="sod-alert">${tr("تنبيه الطلبات بانتظار القرار بعد (يوم)")}</label>
      <input type="number" class="form-control" style="max-width:10rem" id="sod-alert" name="decision_alert_days" min="1" max="365" value="${esc(String(wf.decision_alert_days ?? 7))}">
      <div class="form-text">${tr("يرسل إشعار مرة واحدة لمن يعتمد الطلبات عن كل طلب تجاوز هذه المدة منذ تاريخه دون قرار. الافتراضي 7 أيام.")}</div>
      <hr>
      <h2 class="h6">${tr("التذكيرات")}</h2>
      <p class="small text-muted">${tr("إشعارات داخل النظام فقط، مرة واحدة لكل بند، لمن يعنيهم البند ويطلعون على السيناريو. القائمة الكاملة ومن يستلم كل تذكير في دليل المستخدم.")}</p>
      <div class="row g-3">${(wf.reminders || []).map((r) => `<div class="col-md-6"><label class="form-label small" for="rem-${esc(r.key)}">${esc(IS_EN ? r.label_en : r.label_ar)}</label>
        <input type="number" class="form-control" style="max-width:10rem" id="rem-${esc(r.key)}" data-rem="${esc(r.key)}" min="${r.min}" max="${r.max}" value="${esc(String(r.value))}">
        <div class="form-text">${tr("الافتراضي")} ${r.default}</div></div>`).join("")}</div>
    </div>
    <div class="mh-card-foot"><button type="submit" class="btn btn-primary" id="sod-save"><i data-lucide="save"></i> ${tr("حفظ")}</button></div></form>`;
  const form = body.querySelector("#sod-form");
  markDirty(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = body.querySelector("#sod-save");
    setBusy(btn, true);
    try {
      const reminders = {};
      form.querySelectorAll("[data-rem]").forEach((i) => { reminders[i.dataset.rem] = Number(i.value); });
      await api("/settings/workflow", { method: "PUT", body: { mode: form.querySelector('[name="mode"]').value, decision_alert_days: Number(form.querySelector("#sod-alert").value) || 7, reminders } });
      dirty = false;
      toast(tr("تم حفظ الإعداد."));
    } catch (err) { toast(validationMessage(err), "error"); } finally { setBusy(btn, false); }
  });
}

// ------------------------------------------------------------------ 2.1.0: SRS document texts (cover + approval page)
async function srsTab(body) {
  const d = await api("/settings/srs-document");
  const L = { srs_org_name: tr("اسم الجهة"), srs_center_name: tr("اسم المركز"), srs_dept_name: tr("اسم القسم"),
    srs_doc_title: tr("عنوان الوثيقة"), srs_language: tr("اللغة الافتراضية للوثائق الجديدة"), srs_approval_text: tr("نص صفحة الاعتماد"),
    srs_signatories: tr("جهات التوقيع") };
  const text = (k, help = "") => `<div class="col-md-6"><label class="form-label" for="srs-${k}">${L[k]}</label>
      <input type="text" class="form-control" id="srs-${k}" data-k="${k}" maxlength="200" value="${esc(d[k] || "")}">${help ? `<div class="form-text">${help}</div>` : ""}</div>`;
  body.innerHTML = `<form class="mh-card" id="srs-form" novalidate><div class="mh-card-body">
      <p class="small text-muted">${tr("تظهر هذه النصوص في غلاف كل وثيقة متطلبات وصفحة الاعتماد عند التصدير والطباعة. الغلاف بدون شعارات.")}</p>
      <div class="row g-3">
        ${text("srs_org_name")}${text("srs_center_name")}${text("srs_dept_name")}
        ${text("srs_doc_title", tr("يضاف اسم السيناريو بعده تلقائيا."))}
        <div class="col-md-6"><label class="form-label" for="srs-srs_language">${L.srs_language}</label>
          <select class="form-select" id="srs-srs_language" data-k="srs_language">
            <option value="ar" ${d.srs_language !== "en" ? "selected" : ""}>العربية</option>
            <option value="en" ${d.srs_language === "en" ? "selected" : ""}>English</option></select>
          <div class="form-text">${tr("تختار اللغة عند إنشاء كل وثيقة، وهذه هي المختارة مسبقًا. قسم الخطوات وصفحة الاعتماد بالعربية دائما.")}</div></div>
        <div class="col-12"><label class="form-label" for="srs-srs_approval_text">${L.srs_approval_text}</label>
          <textarea class="form-control" id="srs-srs_approval_text" data-k="srs_approval_text" rows="4" dir="auto" maxlength="2000">${esc(d.srs_approval_text || "")}</textarea>
          <div class="form-text">${tr("يمكن استخدام: {scenario} اسم السيناريو، {entity} الجهة الطالبة، {dept} القسم، {center} المركز، {org} الجهة.")}</div></div>
        <div class="col-md-6"><label class="form-label" for="srs-srs_signatories">${L.srs_signatories}</label>
          <textarea class="form-control" id="srs-srs_signatories" data-k="srs_signatories" rows="4" dir="auto" maxlength="600">${esc(d.srs_signatories || "")}</textarea>
          <div class="form-text">${tr("جهة في كل سطر، أربع جهات كحد أقصى.")}</div></div>
      </div></div>
    <div class="mh-card-foot"><button type="submit" class="btn btn-primary" id="srs-save"><i data-lucide="save"></i> ${tr("حفظ")}</button></div></form>`;
  const form = body.querySelector("#srs-form");
  markDirty(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = body.querySelector("#srs-save");
    setBusy(btn, true);
    try {
      const data = {};
      form.querySelectorAll("[data-k]").forEach((i) => { data[i.dataset.k] = i.value; });
      await api("/settings/srs-document", { method: "PUT", body: data });
      dirty = false;
      toast(tr("تم حفظ الإعداد."));
    } catch (err) { toast(validationMessage(err), "error"); } finally { setBusy(btn, false); }
  });
}

function markDirty(form) { form.addEventListener("input", () => { dirty = true; }); form.addEventListener("change", () => { dirty = true; }); }

// ------------------------------------------------------------------ identity
async function identity(body) {
  const g = await api("/settings/ui");
  const id = g.public.identity;
  const h = g.config.headings;
  const field = (name, label, val, max, area = false) => `<div class="col-md-6"><label class="form-label" for="si-${name}">${label}</label>
    ${area ? `<textarea class="form-control" id="si-${name}" name="${name}" rows="3" maxlength="${max}">${esc(val || "")}</textarea>`
      : `<input class="form-control" id="si-${name}" name="${name}" maxlength="${max}" value="${esc(val || "")}">`}</div>`;
  body.innerHTML = `<form class="mh-card" id="si-form" novalidate><div class="mh-card-body"><div class="row g-3">
      ${field("system_name_ar", tr("اسم النظام بالعربية *"), id.system_name_ar, 100)}
      ${field("system_name_en", tr("اسم النظام بالإنجليزية"), id.system_name_en, 100)}
      ${field("system_subtitle", tr("الاسم التفصيلي"), id.system_subtitle, 200)}
      ${field("organization_name", tr("الجهة المستفيدة"), id.organization_name, 200)}
      ${field("login_notice", tr("النص التعريفي في صفحة الدخول"), id.login_notice, 1000, true)}
      ${field("dashboard_intro", tr("النص التعريفي للوحة المعلومات"), h.dashboard_intro, 300, true)}
      ${field("dashboard_title", tr("العنوان الرئيسي للوحة المعلومات"), h.dashboard_title, 300)}
    </div></div>
    <div class="mh-card-foot"><button type="submit" class="btn btn-primary" id="si-save"><i data-lucide="save"></i> ${tr("حفظ")}</button></div></form>`;
  const form = body.querySelector("#si-form");
  markDirty(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = form.elements;
    if (!f.system_name_ar.value.trim()) { toast(tr("اسم النظام بالعربية إلزامي."), "error"); return; }
    const btn = body.querySelector("#si-save");
    setBusy(btn, true);
    try {
      await api("/settings/identity", { method: "PUT", body: Object.fromEntries(
        ["system_name_ar", "system_name_en", "system_subtitle", "organization_name", "login_notice"].map((k) => [k, f[k].value.trim()])) });
      const cur = await api("/settings/ui");
      const cfg = cur.config;
      cfg.headings = { dashboard_title: f.dashboard_title.value.trim(), dashboard_intro: f.dashboard_intro.value.trim() };
      await api("/settings/ui", { method: "PUT", body: { config: cfg, version: cur.version } });
      dirty = false;
      toast(tr("تم حفظ الهوية والنصوص. يتم تحديث الواجهة الآن."));
      setTimeout(() => location.reload(), 600);
    } catch (err) { toast(validationMessage(err), "error"); }
    setBusy(btn, false);
  });
}

// ------------------------------------------------------------------ colours, font, logo
async function look(body) {
  const g = await api("/settings/ui");
  const c = g.config.colors;
  const pc = g.config.print;
  const pub = g.public.print || {};
  const PLABELS = { navy: tr("اللون الأساسي (الترويسة والغلاف)"), gold: tr("لون الإبراز (الخطوط والمرحلة الحالية)"), red: tr("لون التنبيه (المسودة والحالة)"), sky: tr("اللون الفاتح (الجداول)") };
  const POSITIONS = { above: tr("فوق العنوان"), below: tr("تحت العنوان"), none: tr("بدون") };
  const labels = { navy: tr("الكحلي الداكن (الأساسي)"), blue: tr("الأزرق الرسمي"), gold: tr("الذهبي"), red: tr("الأحمر الداكن"), bg: tr("لون الخلفية"), sidebar: tr("لون القائمة الجانبية") };
  body.innerHTML = `
    <form class="mh-card mb-3" id="sl-form" novalidate><div class="mh-card-head"><h2>${tr("الألوان والخط")}</h2></div><div class="mh-card-body"><div class="row g-3">
      ${Object.entries(labels).map(([k, l]) => `<div class="col-sm-6 col-lg-4"><label class="form-label" for="sl-${k}">${l}</label>
        <div class="input-group"><input type="color" class="form-control form-control-color" id="sl-${k}" name="${k}" value="${esc(c[k])}" aria-label="${l}">
        <input class="form-control" dir="ltr" data-mirror="${k}" value="${esc(c[k])}" pattern="#[0-9A-Fa-f]{6}" maxlength="7" aria-label="${l} ${tr("– رمز اللون")}"></div></div>`).join("")}
      <div class="col-sm-6 col-lg-4"><label class="form-label" for="sl-font">${tr("الخط")}</label>
        <select class="form-select" id="sl-font" name="font">${Object.entries(g.fonts).map(([k, v]) => `<option value="${esc(k)}" ${k === g.config.font.family ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></div>
      <div class="col-sm-6 col-lg-4"><label class="form-label" for="sl-size">${tr("حجم الخط (بكسل)")}</label>
        <input type="number" class="form-control" id="sl-size" name="size" min="13" max="18" value="${g.config.font.size}"></div>
    </div><p class="small text-muted mt-3 mb-0">${tr("تتم معاينة الألوان مباشرة، ولا تحفظ إلا بعد الضغط على «حفظ».")}</p></div>
    <div class="mh-card-foot d-flex gap-2"><button type="submit" class="btn btn-primary" id="sl-save"><i data-lucide="save"></i> ${tr("حفظ")}</button>
      <button type="button" class="btn btn-outline-danger" id="sl-reset"><i data-lucide="rotate-ccw"></i> ${tr("استعادة التصميم الافتراضي")}</button></div></form>
    <form class="mh-card mb-3" id="sp-form" novalidate><div class="mh-card-head"><h2>${tr("ألوان المطبوعات والترويسة")}</h2></div><div class="mh-card-body">
      <p class="small text-muted">${tr("تطبق على غلاف وثيقة المتطلبات وصفحاتها وطباعة مراحل الطلب والتقارير وملف Word. مستقلة عن ألوان الواجهة.")}</p>
      <div class="row g-3">
        ${Object.entries(PLABELS).map(([k, l]) => `<div class="col-sm-6 col-lg-3"><label class="form-label" for="sp-${k}">${l}</label>
          <div class="input-group"><input type="color" class="form-control form-control-color" id="sp-${k}" name="${k}" value="${esc(pc.colors[k])}" aria-label="${l}">
          <input class="form-control" dir="ltr" data-pmirror="${k}" value="${esc(pc.colors[k])}" pattern="#[0-9A-Fa-f]{6}" maxlength="7" aria-label="${l} ${tr("– رمز اللون")}"></div></div>`).join("")}
        <div class="col-sm-6 col-lg-4"><label class="form-label" for="sp-pos">${tr("اسم الجهة في الترويسة")}</label>
          <select class="form-select" id="sp-pos" name="org_position">${Object.entries(POSITIONS).map(([k, l]) => `<option value="${k}" ${pc.org_position === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
        <div class="col-sm-6 col-lg-4 d-flex align-items-end"><div class="form-check mb-2"><input class="form-check-input" type="checkbox" id="sp-center" name="show_center" ${pc.show_center ? "checked" : ""}>
          <label class="form-check-label" for="sp-center">${tr("إظهار اسم المركز مع اسم الجهة")}</label></div></div>
        <div class="col-lg-4"><label class="form-label" for="sp-foot">${tr("نص التذييل")}</label>
          <input class="form-control" id="sp-foot" name="footer_text" maxlength="200" dir="auto" value="${esc(pc.footer_text || "")}" placeholder="${tr("فارغ = اسم الجهة · اسم المركز")}"></div>
      </div>
      <div class="small text-muted mt-3 mb-1">${tr("معاينة")}</div>
      <div class="mh-sp-preview" id="sp-prev" aria-hidden="true"></div>
      <div class="small text-muted mt-2">${tr("أسماء الجهة والمركز تعدل من تبويب «وثيقة المتطلبات».")}</div></div>
    <div class="mh-card-foot d-flex gap-2"><button type="submit" class="btn btn-primary" id="sp-save"><i data-lucide="save"></i> ${tr("حفظ")}</button>
      <button type="button" class="btn btn-outline-secondary" id="sp-default"><i data-lucide="rotate-ccw"></i> ${tr("الألوان المعتمدة")}</button></div></form>
    <div class="mh-card"><div class="mh-card-head"><h2>${tr("الشعار المعتمد")}</h2></div><div class="mh-card-body">
      <p class="small text-muted">${tr("يقبل ملف PNG أو JPG حتى 1 ميجابايت. لا ترفع شعار أي جهة رسمية إلا بعد اعتماده.")}</p>
      <div class="d-flex gap-3 align-items-center flex-wrap">
        <div class="mh-logo-preview" id="sl-logo-prev">${g.public.has_logo ? `<img src="/api/branding/logo?v=${Date.now()}" alt="${tr("الشعار الحالي")}">` : `<span class="text-muted small">${tr("لا يوجد شعار")}</span>`}</div>
        <input type="file" class="form-control mh-w-auto" id="sl-logo" accept=".png,.jpg,.jpeg,image/png,image/jpeg" aria-label="${tr("ملف الشعار")}">
        <button type="button" class="btn btn-outline-primary" id="sl-logo-up"><i data-lucide="upload"></i> ${tr("رفع")}</button>
        ${g.public.has_logo ? `<button type="button" class="btn btn-outline-danger" id="sl-logo-del"><i data-lucide="trash-2"></i> ${tr("إزالة الشعار")}</button>` : ""}
      </div></div></div>`;
  const form = body.querySelector("#sl-form");
  markDirty(form);
  const read = () => {
    const f = form.elements;
    const colors = {};
    Object.keys(labels).forEach((k) => { colors[k] = f[k].value.toUpperCase(); });
    return { colors, font: { family: f.font.value, size: Number(f.size.value) } };
  };
  form.addEventListener("input", (e) => {
    const m = e.target.dataset.mirror;
    if (m && /^#[0-9A-Fa-f]{6}$/.test(e.target.value)) form.elements[m].value = e.target.value;
    else if (e.target.type === "color") form.querySelector(`[data-mirror="${e.target.name}"]`).value = e.target.value.toUpperCase();
    applyTheme({ ...read(), has_logo: g.public.has_logo });
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = body.querySelector("#sl-save");
    setBusy(btn, true);
    try {
      const cur = await api("/settings/ui");
      await api("/settings/ui", { method: "PUT", body: { config: { ...cur.config, ...read() }, version: cur.version } });
      dirty = false;
      toast(tr("تم حفظ الألوان والخط."));
    } catch (err) { toast(validationMessage(err), "error"); }
    setBusy(btn, false);
  });
  // 2.1.0: print palette + header layout, previewed live
  const pf = body.querySelector("#sp-form");
  markDirty(pf);
  const readPrint = () => {
    const f = pf.elements;
    const colors = {};
    Object.keys(PLABELS).forEach((k) => { colors[k] = f[k].value.toUpperCase(); });
    return { colors, org_position: f.org_position.value, show_center: f.show_center.checked, footer_text: f.footer_text.value.trim() };
  };
  const preview = () => {
    const p = readPrint();
    applyPrint({ ...pub, ...p });
    const org = esc(pub.org_name || tr("اسم الجهة"));
    const center = p.show_center ? esc(pub.center_name || "") : "";
    const orgLine = `<div class="mh-sp-org">${org}${center ? ` · ${center}` : ""}</div>`;
    const foot = esc(p.footer_text || [pub.org_name, p.show_center ? pub.center_name : ""].filter(Boolean).join(" · "));
    body.querySelector("#sp-prev").innerHTML = `<div class="mh-doc-head">${p.org_position === "above" ? orgLine : ""}
        <div class="mh-doc-title">${tr("دراسة طلب التصميم")}</div>${p.org_position === "below" ? orgLine : ""}</div>
      <div class="mh-doc-steps"><span class="done">${tr("طلب جديد")}</span><span class="current">${tr("قيد الدراسة")}</span><span>${tr("معتمد للتنفيذ")}</span></div>
      <div class="d-flex justify-content-between align-items-center px-3"><strong class="mh-doc-h">${tr("اسم السيناريو")}</strong><span class="mh-doc-badge">${tr("مسودة")}</span></div>
      <table class="mh-doc-table mx-3"><tbody><tr><th>${tr("الجهة الطالبة")}</th><td>—</td></tr></tbody></table>
      <div class="mh-doc-foot"><span>${foot}</span><span>1</span></div>`;
  };
  pf.addEventListener("input", (e) => {
    const m = e.target.dataset.pmirror;
    if (m && /^#[0-9A-Fa-f]{6}$/.test(e.target.value)) pf.elements[m].value = e.target.value;
    else if (e.target.type === "color") pf.querySelector(`[data-pmirror="${e.target.name}"]`).value = e.target.value.toUpperCase();
    preview();
  });
  pf.addEventListener("change", preview);
  preview();
  body.querySelector("#sp-default").addEventListener("click", () => {
    Object.entries({ navy: "#083858", gold: "#C69B24", red: "#981B32", sky: "#D4E4F4" }).forEach(([k, v]) => {
      pf.elements[k].value = v; pf.querySelector(`[data-pmirror="${k}"]`).value = v; });
    dirty = true;
    preview();
  });
  pf.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = body.querySelector("#sp-save");
    setBusy(btn, true);
    try {
      const cur = await api("/settings/ui");
      await api("/settings/ui", { method: "PUT", body: { config: { ...cur.config, print: readPrint() }, version: cur.version } });
      dirty = false;
      await loadTheme();
      toast(tr("تم حفظ ألوان المطبوعات."));
    } catch (err) { toast(validationMessage(err), "error"); }
    setBusy(btn, false);
  });
  body.querySelector("#sl-reset").addEventListener("click", async () => {
    if (!(await confirmDialog({ title: tr("استعادة التصميم الافتراضي"), message: tr("ستعود الألوان والخط وعناوين البطاقات وترتيبها وأسماء القوائم إلى القيم الافتراضية، ويزال الشعار. هل تريد المتابعة؟"), confirmText: tr("استعادة"), danger: true }))) return;
    await api("/settings/ui/reset", { method: "POST" });
    dirty = false;
    toast(tr("تمت استعادة التصميم الافتراضي."));
    setTimeout(() => location.reload(), 600);
  });
  body.querySelector("#sl-logo-up").addEventListener("click", async (e) => {
    const file = body.querySelector("#sl-logo").files[0];
    if (!file) { toast(tr("اختر ملف الشعار أولا."), "error"); return; }
    const fd = new FormData();
    fd.append("file", file);
    setBusy(e.currentTarget, true, tr("جار الرفع..."));
    try {
      await upload("/settings/logo", fd);
      toast(tr("تم رفع الشعار."));
      await loadTheme();
      look(body).then(() => icons(body));
    } catch (err) { toast(err.message, "error"); setBusy(e.currentTarget, false); }
  });
  const del = body.querySelector("#sl-logo-del");
  if (del) del.addEventListener("click", async () => {
    await api("/settings/logo", { method: "DELETE" });
    toast(tr("تمت إزالة الشعار."));
    await loadTheme();
    look(body).then(() => icons(body));
  });
}

// ------------------------------------------------------------------ dashboard layout
async function layout(body) {
  const g = await api("/settings/ui");
  let cfg = g.config;
  let version = g.version;
  const rowsHtml = (list, kind) => list.map((it, i) => `
    <tr data-key="${esc(it.key)}">
      <td class="text-muted">${i + 1}</td>
      <td><input class="form-control form-control-sm" data-f="title" maxlength="120" value="${esc(it.title)}" aria-label="${tr("عنوان العنصر")} ${i + 1}"></td>
      ${kind === "charts" ? `<td><select class="form-select form-select-sm" data-f="type" aria-label="${tr("نوع الرسم")} ${i + 1}">${g.chart_types[it.key].map((t) =>
        `<option value="${t}" ${t === it.type ? "selected" : ""}>${CHART_TYPES[t] || t}</option>`).join("")}</select></td>` : ""}
      <td class="text-center"><input type="checkbox" class="form-check-input" data-f="visible" ${it.visible ? "checked" : ""} aria-label="${tr("إظهار العنصر")} ${i + 1}"></td>
      <td class="text-nowrap"><button type="button" class="btn btn-sm btn-outline-secondary" data-move="-1" ${i === 0 ? "disabled" : ""} aria-label="${tr("تحريك للأعلى")}"><i data-lucide="arrow-up"></i></button>
        <button type="button" class="btn btn-sm btn-outline-secondary" data-move="1" ${i === list.length - 1 ? "disabled" : ""} aria-label="${tr("تحريك للأسفل")}"><i data-lucide="arrow-down"></i></button></td>
    </tr>`).join("");
  const draw = () => {
    body.innerHTML = `
      <form id="sly-form" novalidate>
        <div class="mh-card mb-3"><div class="mh-card-head"><h2>${tr("البطاقات الإحصائية")}</h2></div><div class="mh-card-body table-responsive">
          <table class="table table-sm align-middle mb-0" id="sly-cards"><thead><tr><th>#</th><th>${tr("العنوان المعروض")}</th><th class="text-center">${tr("ظاهرة")}</th><th>${tr("الترتيب")}</th></tr></thead>
          <tbody>${rowsHtml(cfg.cards, "cards")}</tbody></table></div></div>
        <div class="mh-card mb-3"><div class="mh-card-head"><h2>${tr("الرسوم البيانية")}</h2></div><div class="mh-card-body table-responsive">
          <table class="table table-sm align-middle mb-0" id="sly-charts"><thead><tr><th>#</th><th>${tr("العنوان المعروض")}</th><th>${tr("نوع الرسم")}</th><th class="text-center">${tr("ظاهر")}</th><th>${tr("الترتيب")}</th></tr></thead>
          <tbody>${rowsHtml(cfg.charts, "charts")}</tbody></table></div></div>
        <div class="d-flex gap-2"><button type="submit" class="btn btn-primary" id="sly-save"><i data-lucide="save"></i> ${tr("حفظ ترتيب اللوحة")}</button>
          <button type="button" class="btn btn-outline-secondary" id="sly-defaults">${tr("إعادة العناصر للوضع الافتراضي")}</button></div>
      </form>`;
    icons(body);
    const form = body.querySelector("#sly-form");
    markDirty(form);
    const sync = () => {
      ["cards", "charts"].forEach((kind) => {
        body.querySelectorAll(`#sly-${kind} tbody tr`).forEach((tr, i) => {
          const it = cfg[kind][i];
          it.title = tr.querySelector('[data-f="title"]').value;
          it.visible = tr.querySelector('[data-f="visible"]').checked;
          const t = tr.querySelector('[data-f="type"]');
          if (t) it.type = t.value;
        });
      });
    };
    body.querySelectorAll("[data-move]").forEach((b) => b.addEventListener("click", () => {
      sync();
      const tr = b.closest("tr");
      const kind = tr.closest("table").id.replace("sly-", "");
      const list = cfg[kind];
      const i = list.findIndex((x) => x.key === tr.dataset.key);
      const j = i + Number(b.dataset.move);
      [list[i], list[j]] = [list[j], list[i]];
      dirty = true;
      draw();
      const again = body.querySelector(`#sly-${kind} tr[data-key="${tr.dataset.key}"] [data-move="${b.dataset.move}"]`);
      if (again && !again.disabled) again.focus();
    }));
    body.querySelector("#sly-defaults").addEventListener("click", () => {
      cfg = { ...cfg, cards: g.defaults.cards.map((x) => ({ ...x })), charts: g.defaults.charts.map((x) => ({ ...x })) };
      dirty = true;
      draw();
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      sync();
      if ([...cfg.cards, ...cfg.charts].some((x) => !x.title.trim())) { toast(tr("لكل بطاقة أو رسم عنوان."), "error"); return; }
      const btn = body.querySelector("#sly-save");
      setBusy(btn, true);
      try {
        const r = await api("/settings/ui", { method: "PUT", body: { config: cfg, version } });
        cfg = r.config;
        version = r.version;
        dirty = false;
        toast(tr("تم حفظ عناصر لوحة المعلومات."));
      } catch (err) { toast(validationMessage(err), "error"); }
      setBusy(btn, false);
    });
  };
  draw();
}

// ------------------------------------------------------------------ menu names
async function menus(body) {
  const g = await api("/settings/ui");
  const ml = g.config.menu_labels || {};
  body.innerHTML = `<form class="mh-card" id="sm-form" novalidate><div class="mh-card-body">
      <p class="small text-muted">${tr("اترك الحقل فارغا لاستخدام الاسم الافتراضي.")}</p>
      <div class="row g-3">${MENU.map((m) => `<div class="col-md-6"><label class="form-label" for="sm-${m.id}">${esc(m.defaultLabel || m.label)}</label>
        <input class="form-control" id="sm-${m.id}" name="${m.id}" maxlength="60" value="${esc(ml[m.id] || "")}" placeholder="${esc(m.defaultLabel || m.label)}"></div>`).join("")}</div>
    </div><div class="mh-card-foot"><button type="submit" class="btn btn-primary" id="sm-save"><i data-lucide="save"></i> ${tr("حفظ أسماء القوائم")}</button></div></form>`;
  const form = body.querySelector("#sm-form");
  markDirty(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const labels = {};
    MENU.forEach((m) => { const v = form.elements[m.id].value.trim(); if (v) labels[m.id] = v; });
    const btn = body.querySelector("#sm-save");
    setBusy(btn, true);
    try {
      const cur = await api("/settings/ui");
      await api("/settings/ui", { method: "PUT", body: { config: { ...cur.config, menu_labels: labels }, version: cur.version } });
      dirty = false;
      toast(tr("تم حفظ أسماء القوائم."));
      setTimeout(() => location.reload(), 600);
    } catch (err) { toast(validationMessage(err), "error"); setBusy(btn, false); }
  });
}

// ------------------------------------------------------------------ demo display mode
async function demo(body) {
  const d = await api("/settings/demo-mode");
  const chartText = (k) => (d.charts[k] || []).map((x) => `${x.label}=${x.value}`).join("\n");
  body.innerHTML = `
    <div class="alert mh-demo-banner small"><strong>${tr("وضع العرض التجريبي معزول تماما عن البيانات الفعلية.")}</strong>
      ${tr("يستخدم فقط لعرض لوحة المعلومات بأرقام يدوية في العروض التقديمية، ويظهر تنبيه واضح أعلى اللوحة طوال تشغيله.\n      لا يغير أي سجل فعلي، ولا تتأثر به مؤشرات الأداء أو التقارير أو أي حساب آخر.")}</div>
    <form class="mh-card" id="sd-form" novalidate><div class="mh-card-body">
      <div class="form-check form-switch mb-3"><input class="form-check-input" type="checkbox" role="switch" id="sd-enabled" ${d.enabled ? "checked" : ""}>
        <label class="form-check-label fw-semibold" for="sd-enabled">${tr("تشغيل وضع العرض التجريبي في لوحة المعلومات")}</label></div>
      <h2 class="h6">${tr("قيم البطاقات (اتركها فارغة لعرض «غير متوفر»)")}</h2>
      <div class="row g-2 mb-3">${d.cards_def.map((c) => `<div class="col-sm-6 col-lg-4"><label class="form-label small mb-1" for="sd-c-${c.key}">${esc(tr(c.title))}</label>
        <input type="number" min="0" step="any" ${c.key === "inventory_pct" ? 'max="100"' : ""} class="form-control form-control-sm" id="sd-c-${c.key}" data-card="${c.key}" value="${d.cards[c.key] ?? ""}"></div>`).join("")}</div>
      <h2 class="h6">${tr("قيم الرسوم البيانية (سطر لكل عنصر بصيغة: الاسم=القيمة)")}</h2>
      <div class="row g-2">${d.charts_def.map((c) => `<div class="col-md-6"><label class="form-label small mb-1" for="sd-g-${c.key}">${esc(tr(c.title))}</label>
        <textarea class="form-control form-control-sm" rows="3" id="sd-g-${c.key}" data-chart="${c.key}" placeholder="${tr("فعال=12&#10;غير فعال=4")}">${esc(chartText(c.key))}</textarea></div>`).join("")}</div>
    </div><div class="mh-card-foot"><button type="submit" class="btn btn-primary" id="sd-save"><i data-lucide="save"></i> ${tr("حفظ إعدادات العرض")}</button></div></form>`;
  const form = body.querySelector("#sd-form");
  markDirty(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const cards = {};
    form.querySelectorAll("[data-card]").forEach((i) => { if (i.value !== "") cards[i.dataset.card] = Number(i.value); });
    const charts = {};
    let bad = null;
    form.querySelectorAll("[data-chart]").forEach((t) => {
      const items = t.value.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => {
        const p = l.lastIndexOf("=");
        const label = p > 0 ? l.slice(0, p).trim() : "";
        const value = p > 0 ? Number(l.slice(p + 1)) : NaN;
        if (!label || Number.isNaN(value) || value < 0) bad = l;
        return { label, value };
      });
      if (items.length) charts[t.dataset.chart] = items;
    });
    if (bad) { toast(`${tr("سطر غير صحيح: «")}${bad}${tr("». الصيغة: الاسم=القيمة")}`, "error"); return; }
    const btn = body.querySelector("#sd-save");
    setBusy(btn, true);
    try {
      const r = await api("/settings/demo-mode", { method: "PUT", body: { enabled: body.querySelector("#sd-enabled").checked, cards, charts, version: d.version } });
      d.version = r.version;
      dirty = false;
      toast(r.enabled ? tr("تم تشغيل وضع العرض التجريبي.") : tr("تم حفظ الإعدادات ووضع العرض التجريبي متوقف."));
    } catch (err) { toast(validationMessage(err), "error"); }
    setBusy(btn, false);
  });
}

// ------------------------------------------------------------------ import
const ST = { valid: ["ok", tr("صالح")], error: ["danger", tr("خطأ")], duplicate: ["warn", tr("مكرر")], update: ["info", tr("تحديث")] };

function batchView(box, b, reload) {
  const closed = b.status !== "preview";
  const keyCols = ["reference_no", "name_ar", "main_category_id", "operational_status_id", "requesting_entity_id", "technology_id"];
  const cols = b.columns.filter((c) => keyCols.includes(c.key));
  box.innerHTML = `
    <div class="mh-card mt-3" id="imp-batch"><div class="mh-card-head"><h2>${tr("معاينة:")} ${esc(b.file_name)}</h2>
      <span class="mh-badge ${b.status === "committed" ? "ok" : b.status === "cancelled" ? "" : "warn"}">${{ preview: tr("بانتظار التأكيد"), committed: tr("تم الاستيراد"), cancelled: tr("ملغاة") }[b.status]}</span></div>
      <div class="mh-card-body">
        <div class="mh-report-summary mb-3" id="imp-counts">
          <div class="mh-chip"><span>${tr("إجمالي الصفوف")}</span><strong>${fmtNumber(b.total_rows)}</strong></div>
          <div class="mh-chip"><span>${tr("صالحة للاستيراد")}</span><strong id="imp-valid">${fmtNumber(b.valid_rows)}</strong></div>
          <div class="mh-chip"><span>${tr("بها أخطاء")}</span><strong id="imp-errors">${fmtNumber(b.error_rows)}</strong></div>
          <div class="mh-chip"><span>${tr("مكررة")}</span><strong id="imp-dups">${fmtNumber(b.duplicate_rows)}</strong></div>
          ${b.update_rows ? `<div class="mh-chip"><span>${tr("تحديث سيناريو موجود")}</span><strong id="imp-upd">${fmtNumber(b.update_rows)}</strong></div>` : ""}
          ${closed && b.status === "committed" ? `<div class="mh-chip"><span>${tr("تم استيرادها")}</span><strong id="imp-done">${fmtNumber(b.imported_rows)}</strong></div>` : ""}
          ${closed && b.result && b.result.updated ? `<div class="mh-chip"><span>${tr("تم تحديثها")}</span><strong id="imp-updated">${fmtNumber(b.result.updated)}</strong></div>` : ""}
          ${closed && b.result && (b.result.new_entities || []).length ? `<div class="mh-chip"><span>${tr("جهات أضيفت")}</span><strong id="imp-newent">${fmtNumber(b.result.new_entities.length)}</strong></div>` : ""}
        </div>
        ${closed ? "" : `<p class="small text-muted">${tr("لن يتم استيراد أي سجل قبل الضغط على «تأكيد الاستيراد». الصفوف التي بها أخطاء أو المكررة لا تستورد؛ صححها من زر «تصحيح» أو نزّلها وعدّلها ثم ارفعها من جديد.")}</p>`}
        <div class="table-responsive"><table class="table table-sm align-middle" id="imp-rows">
          <thead><tr><th>${tr("الصف")}</th><th>${tr("الحالة")}</th>${cols.map((c) => `<th>${esc(tr(c.label))}</th>`).join("")}<th>${tr("الملاحظات")}</th>${closed ? "" : `<th>${tr("استبعاد")}</th><th></th>`}</tr></thead>
          <tbody>${b.rows.map((r) => `<tr data-row="${r.row_no}" class="${r.skip ? "text-muted" : ""}">
            <td>${r.row_no}</td><td><span class="mh-badge ${ST[r.status][0]}">${ST[r.status][1]}</span>${r.imported_as ? `<div class="small" dir="ltr">${esc(r.imported_as)}</div>` : ""}</td>
            ${cols.map((c) => `<td>${esc(r.values[c.key] || "")}</td>`).join("")}
            <td class="small">${[...r.errors.map((x) => `<div class="text-danger">${esc(x)}</div>`), r.duplicate ? `<div class="text-warning-emphasis">${esc(r.duplicate)}</div>` : "",
              ...r.warnings.map((x) => `<div class="text-muted">${esc(x)}</div>`)].join("")}</td>
            ${closed ? "" : `<td class="text-center">${r.status === "valid" || r.status === "update" ? `<input type="checkbox" class="form-check-input" data-skip="${r.row_no}" ${r.skip ? "checked" : ""} aria-label="${tr("استبعاد الصف")} ${r.row_no}">` : ""}</td>
              <td><button type="button" class="btn btn-sm btn-outline-primary" data-fix="${r.row_no}">${tr("تصحيح")}</button></td>`}
          </tr>`).join("")}</tbody></table></div>
      </div>
      <div class="mh-card-foot d-flex gap-2 flex-wrap">
        ${closed ? "" : `<button type="button" class="btn btn-primary" id="imp-commit" ${b.valid_rows ? "" : "disabled"}><i data-lucide="check"></i> ${tr("تأكيد الاستيراد (")}${fmtNumber(b.valid_rows)})</button>
          <button type="button" class="btn btn-outline-danger" id="imp-cancel">${tr("إلغاء العملية")}</button>`}
        ${b.error_rows || b.duplicate_rows ? `<button type="button" class="btn btn-outline-secondary" id="imp-errcsv"><i data-lucide="download"></i> ${tr("تنزيل الصفوف الخاطئة والمكررة")}</button>` : ""}
      </div></div>`;
  icons(box);
  if (closed) {
    const e = box.querySelector("#imp-errcsv");
    if (e) e.addEventListener("click", () => download(`/data/imports/${b.id}/errors.csv`).catch((x) => toast(x.message, "error")));
    return;
  }
  box.querySelectorAll("[data-skip]").forEach((c) => c.addEventListener("change", async () => {
    try {
      const nb = await api(`/data/imports/${b.id}/rows/${c.dataset.skip}`, { method: "PUT", body: { skip: c.checked, version: b.version } });
      batchView(box, nb, reload);
    } catch (err) { toast(err.message, "error"); }
  }));
  box.querySelectorAll("[data-fix]").forEach((btn) => btn.addEventListener("click", () => {
    const r = b.rows.find((x) => x.row_no === Number(btn.dataset.fix));
    const content = openModal({
      title: `${tr("تصحيح الصف")} ${r.row_no}`, size: "lg",
      body: `<form id="fix-form" novalidate><div class="row g-2">${b.columns.map((c) => `<div class="col-md-6">
        <label class="form-label small mb-1" for="fx-${c.key}">${esc(tr(c.label))}</label>
        ${c.kind === "lines" || (c.kind === "text" && String(r.values[c.key] || "").length > 120)
          ? `<textarea class="form-control form-control-sm" rows="3" id="fx-${c.key}" name="${c.key}">${esc(r.values[c.key] || "")}</textarea>`
          : `<input class="form-control form-control-sm" id="fx-${c.key}" name="${c.key}" value="${esc(r.values[c.key] || "")}">`}</div>`).join("")}</div>
        <p class="small text-muted mt-2 mb-0">${tr("الحقول المرجعية تقبل الأسماء الواردة في ورقة «القوائم المعتمدة» بالقالب.")}</p></form>`,
      footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
               <button type="button" class="btn btn-primary" id="fx-save">${tr("إعادة التحقق")}</button>`,
    });
    content.querySelector("#fx-save").addEventListener("click", async (ev) => {
      const values = {};
      b.columns.forEach((c) => { values[c.key] = content.querySelector(`#fx-${c.key}`).value.trim(); });
      setBusy(ev.currentTarget, true);
      try {
        const nb = await api(`/data/imports/${b.id}/rows/${r.row_no}`, { method: "PUT", body: { values, version: b.version } });
        closeModal();
        const nr = nb.rows.find((x) => x.row_no === r.row_no);
        const ok = nr.status === "valid" || nr.status === "update";
        toast(ok ? tr("أصبح الصف صالحا للاستيراد.") : tr("ما زال الصف يحتاج إلى تصحيح."), ok ? "success" : "error");
        batchView(box, nb, reload);
      } catch (err) { toast(err.message, "error"); setBusy(ev.currentTarget, false); }
    });
  }));
  box.querySelector("#imp-commit").addEventListener("click", async (ev) => {
    if (!(await confirmDialog({ title: tr("تأكيد الاستيراد"), message: `${tr("سيتم إنشاء")} ${b.valid_rows - (b.update_rows || 0)} ${tr("سيناريو جديد")}${b.update_rows ? `${tr("، وتحديث")} ${b.update_rows} ${tr("سيناريو موجود (تملأ الحقول الفارغة فقط)")}` : ""}. ${tr("الصفوف التي بها أخطاء أو المكررة أو المستبعدة لن تستورد. هل تريد المتابعة؟")}`, confirmText: tr("استيراد") }))) return;
    try {
      const nb = await api(`/data/imports/${b.id}/commit`, { method: "POST", body: { version: b.version } });
      toast(`${tr("تم استيراد")} ${nb.imported_rows} ${tr("سيناريو.")}${nb.result && nb.result.updated ? ` ${tr("وتم تحديث")} ${nb.result.updated}.` : ""}`);
      batchView(box, nb, reload);
      reload();
    } catch (err) { toast(err.message, "error"); }
  });
  box.querySelector("#imp-cancel").addEventListener("click", async () => {
    await api(`/data/imports/${b.id}/cancel`, { method: "POST", body: { version: b.version } });
    toast(tr("تم إلغاء العملية دون استيراد أي سجل."));
    box.innerHTML = "";
    reload();
  });
  const e = box.querySelector("#imp-errcsv");
  if (e) e.addEventListener("click", () => download(`/data/imports/${b.id}/errors.csv`).catch((x) => toast(x.message, "error")));
}

async function importTab(body, ctx, params) {
  const isAdmin = (ctx?.me?.roles || []).some((r) => r.code === "admin");
  body.innerHTML = `
    <div class="mh-card"><div class="mh-card-head"><h2>${tr("استيراد السيناريوهات من Excel أو CSV")}</h2></div><div class="mh-card-body">
      <ol class="small mb-3"><li>${tr("نزّل القالب الموحد واملأه (سيناريو في كل صف).")}</li><li>${tr("ارفع الملف لعرض المعاينة: يتحقق النظام من كل صف ويكتشف المكرر.")}</li>
        <li>${tr("صحح الأخطاء أو استبعد ما لا تريده.")}</li><li>${tr("اضغط «تأكيد الاستيراد». تسجل النتيجة في سجل الاستيراد وسجل التدقيق.")}</li></ol>
      <div class="d-flex flex-wrap gap-2 align-items-center">
        <button type="button" class="btn btn-outline-success" id="imp-template"><i data-lucide="file-spreadsheet"></i> ${tr("تنزيل القالب")}</button>
        <input type="file" class="form-control mh-w-auto" id="imp-file" accept=".xlsx,.csv" aria-label="${tr("ملف الاستيراد")}">
        <button type="button" class="btn btn-primary" id="imp-upload"><i data-lucide="upload"></i> ${tr("رفع ومعاينة")}</button>
      </div></div></div>
    <div id="imp-preview"></div>
    <div class="mh-card mt-3"><div class="mh-card-head"><h2>${tr("سجل عمليات الاستيراد")}</h2></div><div class="mh-card-body" id="imp-history"></div></div>`;
  const prev = body.querySelector("#imp-preview");
  const hist = body.querySelector("#imp-history");
  const loadHist = async () => {
    const h = await api("/data/imports");
    hist.innerHTML = h.items.length ? `<div class="table-responsive"><table class="table table-sm align-middle mb-0" id="imp-hist-table">
      <thead><tr><th>${tr("الملف")}</th><th>${tr("التاريخ")}</th><th>${tr("المستخدم")}</th><th>${tr("الحالة")}</th><th>${tr("الصفوف")}</th><th>${tr("صالحة")}</th><th>${tr("أخطاء")}</th><th>${tr("مكررة")}</th><th>${tr("مستوردة")}</th><th></th></tr></thead>
      <tbody>${h.items.map((b) => `<tr><td>${esc(b.file_name)}</td><td>${fmtDateTime(b.created_at)}</td><td>${esc(b.created_by_name || "")}</td>
        <td>${{ preview: tr("بانتظار التأكيد"), committed: tr("تم الاستيراد"), cancelled: tr("ملغاة") }[b.status]}</td><td>${b.total_rows}</td><td>${b.valid_rows}</td><td>${b.error_rows}</td><td>${b.duplicate_rows}</td><td>${b.imported_rows}</td>
        <td class="text-nowrap"><button type="button" class="btn btn-sm btn-outline-secondary" data-open="${esc(b.id)}">${tr("عرض")}</button>
          ${isAdmin && b.status === "committed" ? `<button type="button" class="btn btn-sm btn-outline-warning" data-undo="${esc(b.id)}" data-name="${esc(b.file_name)}"><i data-lucide="undo-2"></i> ${tr("تراجع")}</button>` : ""}
          <button type="button" class="btn btn-sm btn-outline-danger" data-del="${esc(b.id)}" data-name="${esc(b.file_name)}" aria-label="${esc(tr("حذف"))} ${esc(b.file_name)}"><i data-lucide="trash-2"></i></button></td></tr>`).join("")}</tbody></table></div>`
      : emptyState(tr("لا توجد عمليات استيراد سابقة."));
    icons(hist);
    hist.querySelectorAll("[data-open]").forEach((x) => x.addEventListener("click", async () => {
      batchView(prev, await api(`/data/imports/${x.dataset.open}`), loadHist);
      prev.scrollIntoView({ behavior: "smooth" });
    }));
    hist.querySelectorAll("[data-undo]").forEach((x) => x.addEventListener("click", async () => {
      const ok = await confirmDialog({ title: tr("التراجع عن الاستيراد"), danger: true, confirmText: tr("تراجع وحذف"),
        message: `${x.dataset.name}: ` + tr("تحذف نهائيا السيناريوهات الجديدة التي أنشأتها هذه العملية بكل بياناتها، ولا يمكن التراجع عن ذلك. السيناريوهات التي حدّثتها فقط لا تحذف. ننصح بتنزيل نسخة كاملة أولا.") });
      if (!ok) return;
      try {
        const r = await api(`/data/imports/${x.dataset.undo}/undo`, { method: "POST" });
        prev.innerHTML = ""; toast(tr("تم التراجع. عدد السيناريوهات المحذوفة: ") + r.deleted); loadHist();
      } catch (err) { toast(err.message, "error"); }
    }));
    hist.querySelectorAll("[data-del]").forEach((x) => x.addEventListener("click", async () => {
      const ok = await confirmDialog({ title: tr("حذف من السجل"), danger: true, confirmText: tr("حذف"),
        message: `${x.dataset.name}: ` + tr("تحذف العملية من سجل الاستيراد فقط، ولا تتأثر السيناريوهات التي استوردتها.") });
      if (!ok) return;
      try { await api(`/data/imports/${x.dataset.del}`, { method: "DELETE" }); prev.innerHTML = ""; toast(tr("تم الحذف من السجل")); loadHist(); }
      catch (err) { toast(err.message, "error"); }
    }));
  };
  body.querySelector("#imp-template").addEventListener("click", () => download("/data/import/template").catch((e) => toast(e.message, "error")));
  body.querySelector("#imp-upload").addEventListener("click", async (ev) => {
    const file = body.querySelector("#imp-file").files[0];
    if (!file) { toast(tr("اختر ملف Excel أو CSV أولا."), "error"); return; }
    const fd = new FormData();
    fd.append("file", file);
    setBusy(ev.currentTarget, true, tr("جار التحقق..."));
    try {
      const b = await upload("/data/imports", fd);
      batchView(prev, b, loadHist);
      loadHist();
    } catch (err) { toast(err.message, "error"); }
    setBusy(ev.currentTarget, false);
  });
  await loadHist();
}

// ------------------------------------------------------------------ full export
async function exportTab(body) {
  body.innerHTML = `<div class="mh-card"><div class="mh-card-head"><h2>${tr("تصدير جميع البيانات")}</h2></div><div class="mh-card-body">
      <p>${tr("ينشئ النظام ملف ZIP يحتوي على ملف CSV لكل جدول بترميز UTF-8، مع ملف manifest.json يوضح ترتيب التحميل والأعمدة وأنواعها والمفاتيح الأساسية والخارجية.")}</p>
      <ul class="small"><li>${tr("تحفظ المعرفات (UUID) والأرقام المرجعية والعلاقات كما هي لتسهيل الترحيل إلى Oracle Database.")}</li>
        <li>${tr("لا يتضمن الملف كلمات المرور أو رموز الجلسات أو سجل محاولات الدخول.")}</li>
        <li>${tr("يحتوي الملف على جميع بيانات النظام: احفظه في مكان آمن ولا ترسله خارج الجهة.")}</li>
        <li>${tr("تسجل العملية في سجل التدقيق. راجع docs/ORACLE_MIGRATION.md وdocs/DATA_DICTIONARY.md.")}</li></ul>
      <button type="button" class="btn btn-primary" id="exp-all"><i data-lucide="download"></i> ${tr("تصدير جميع البيانات (ZIP)")}</button>
    </div></div>`;
  body.querySelector("#exp-all").addEventListener("click", async (e) => {
    setBusy(e.currentTarget, true, tr("جار التصدير..."));
    try { toast(tr("تم تنزيل ") + (await download("/data/export"))); } catch (err) { toast(err.message, "error"); }
    setBusy(e.currentTarget, false);
  });
}

// ------------------------------------------------------------------ 2.1.0: full backup / restore (administrator)
// 2.1.0 "حالة البيانات": readings that tell which PC holds the newer data before a backup is moved.
const fmtBytes = (n) => (n === null || n === undefined ? "—" : n >= 1073741824 ? `${(n / 1073741824).toFixed(2)} GB`
  : n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);
const entryText = (e) => (e ? `${fmtDateTime(e.at)}${e.user ? ` · ${e.user}` : ""}${e.what ? ` · ${e.what}` : ""}` : tr("غير متوفر"));

function statusRows(cols) {
  const row = (label, f, strong) => `<tr><th>${esc(label)}</th>${cols.map((c) => `<td${strong ? ' class="fw-bold"' : ""}>${esc(f(c) ?? "—")}</td>`).join("")}</tr>`;
  const first = cols[0];
  return [
    row(tr("آخر إدخال"), (c) => entryText(c.last_entry), true),
    row(tr("اسم الجهاز"), (c) => c.device || tr("غير متوفر")),
    row(tr("آخر نسخة احتياطية"), (c) => (c.last_backup_at ? fmtDateTime(c.last_backup_at) : tr("لم تُؤخذ نسخة"))),
    ...first.counts.map((x, i) => row(tr(x.label), (c) => (c.counts[i].count === null || c.counts[i].count === undefined ? "—" : fmtNumber(c.counts[i].count)))),
    row(tr("حجم قاعدة البيانات"), (c) => fmtBytes(c.db_bytes)),
    row(tr("حجم الملفات المرفقة"), (c) => fmtBytes(c.files_bytes)),
    row(tr("إصدار قاعدة البيانات"), (c) => c.schema_revision || "—"),
  ].join("");
}

async function backupTab(body) {
  body.innerHTML = `<div class="mh-card mb-3"><div class="mh-card-head"><h2>${tr("حالة البيانات في هذا الجهاز")}</h2></div><div class="mh-card-body">
      <p class="small text-muted">${tr("قارن «آخر إدخال» بين أجهزتك: الجهاز الذي آخر إدخال فيه أحدث هو الذي تأخذ منه النسخة وتستوردها في الجهاز الآخر.")}</p>
      <div id="ds-box" class="table-responsive"><div class="text-muted small">${tr("جار التحميل...")}</div></div>
    </div></div>
    <form class="mh-card mb-3" id="rc-form" novalidate><div class="mh-card-head"><h2>${tr("رمز استعادة كلمة المرور")}</h2></div><div class="mh-card-body">
      <p class="small">${tr("إذا نسيت كلمة المرور: في صفحة الدخول اضغط «نسيت كلمة المرور؟» واكتب اسم المستخدم وهذا الرمز ثم كلمة مرور جديدة.")}</p>
      <ul class="small text-muted"><li>${tr("يُحفظ الرمز مشفرًا ولا يظهر بعد الحفظ. احفظه في مكان آمن.")}</li>
        <li>${tr("بعد 5 محاولات خاطئة تتوقف الاستعادة مؤقتًا.")}</li></ul>
      <div class="mb-2" id="rc-state"></div>
      <div class="row g-2"><div class="col-sm-6"><label class="form-label" for="rc-code">${tr("الرمز الجديد")}</label>
        <input type="password" class="form-control" id="rc-code" autocomplete="new-password" dir="ltr" minlength="4" maxlength="64"></div>
        <div class="col-sm-6"><label class="form-label" for="rc-code2">${tr("تأكيد الرمز")}</label>
        <input type="password" class="form-control" id="rc-code2" autocomplete="new-password" dir="ltr" minlength="4" maxlength="64"></div></div>
    </div><div class="mh-card-foot d-flex gap-2"><button type="submit" class="btn btn-primary" id="rc-save"><i data-lucide="save"></i> ${tr("حفظ الرمز")}</button>
      <button type="button" class="btn btn-outline-danger mh-hidden" id="rc-clear"><i data-lucide="x"></i> ${tr("إلغاء الرمز")}</button></div></form>
    <div class="mh-card mb-3"><div class="mh-card-head"><h2>${tr("تحديث النظام")}</h2></div><div class="mh-card-body" id="up-box">
      <p>${tr("بعد نسخ تحسينات جديدة إلى مجلد محور، اضغط هنا: يعيد النظام تشغيل نفسه ويطبّق التحديثات، ثم تُفتح الصفحة من جديد خلال دقيقة تقريبًا.")}</p>
      <button type="button" class="btn btn-primary" id="up-go" disabled><i data-lucide="refresh-cw"></i> ${tr("تحديث النظام")}</button>
      <div class="small text-muted mt-2 mh-hidden" id="up-na">${tr("هذا الزر يعمل فقط عند تشغيل محور على Windows دون Docker.")}</div>
    </div></div>
    <div class="mh-card mb-3"><div class="mh-card-head"><h2>${tr("تنزيل نسخة كاملة")}</h2></div><div class="mh-card-body">
      <p>${tr("ملف واحد فيه كل بيانات النظام والمرفقات والشعار وقالب Word. استخدمه لحفظ نسخة عندك، أو لنقل محور إلى كمبيوتر آخر.")}</p>
      <ul class="small"><li>${tr("الملف يحتوي على كل البيانات وكلمات المرور المشفرة: احفظه في مكان آمن.")}</li>
        <li>${tr("أنصح بتنزيل نسخة كل أسبوع، وقبل أي تحديث للنظام.")}</li></ul>
      <button type="button" class="btn btn-primary" id="bk-down"><i data-lucide="download"></i> ${tr("تنزيل نسخة كاملة")}</button>
    </div></div>
    <div class="mh-card"><div class="mh-card-head"><h2>${tr("استيراد نسخة")}</h2></div><div class="mh-card-body">
      <div class="alert alert-warning small">${tr("الاستيراد يستبدل كل البيانات الحالية ببيانات النسخة. يحفظ النظام قبلها نسخة أمان تلقائية من بياناتك الحالية.")}</div>
      <ul class="small"><li>${tr("النسخة يجب أن تكون من نفس إصدار محور. حدّث الجهازين لنفس الإصدار أولًا.")}</li>
        <li>${tr("بعد الاستيراد تخرج من النظام، وتدخل باسم المستخدم وكلمة المرور الموجودين في النسخة.")}</li></ul>
      <input type="file" class="form-control mb-2" id="bk-file" accept=".zip,application/zip" aria-label="${esc(tr("ملف النسخة (ZIP)"))}">
      <button type="button" class="btn btn-danger" id="bk-up" disabled><i data-lucide="upload"></i> ${tr("استيراد النسخة")}</button>
    </div></div>`;
  const rcForm = body.querySelector("#rc-form");
  const rcState = async () => {
    const r = await api("/auth/recovery-code").catch(() => ({ is_set: false }));
    rcForm.querySelector("#rc-state").innerHTML = r.is_set
      ? `<span class="mh-badge ok">${tr("الرمز مضبوط")}</span>` : `<span class="mh-badge warn">${tr("لم يُضبط رمز بعد")}</span>`;
    rcForm.querySelector("#rc-clear").classList.toggle("mh-hidden", !r.is_set);
  };
  rcState();
  rcForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const code = rcForm.querySelector("#rc-code").value.trim();
    if (code.length < 4) { toast(tr("الرمز يجب أن يكون 4 خانات على الأقل."), "danger"); return; }
    if (code !== rcForm.querySelector("#rc-code2").value.trim()) { toast(tr("الرمزان غير متطابقين."), "danger"); return; }
    const btn = rcForm.querySelector("#rc-save");
    setBusy(btn, true);
    try { const r = await api("/auth/recovery-code", { method: "PUT", body: { code } }); rcForm.reset(); toast(r.message, "success"); rcState(); }
    catch (e) { toast(validationMessage(e), "danger"); }
    finally { setBusy(btn, false); }
  });
  rcForm.querySelector("#rc-clear").addEventListener("click", async () => {
    const ok = await confirmDialog({ title: tr("إلغاء الرمز"), confirmText: tr("إلغاء الرمز"),
      message: tr("بعد الإلغاء لن يعمل «نسيت كلمة المرور؟» حتى تضبط رمزًا جديدًا.") });
    if (!ok) return;
    try { const r = await api("/auth/recovery-code", { method: "DELETE" }); toast(r.message, "success"); rcState(); }
    catch (e) { toast(validationMessage(e), "danger"); }
  });
  const upGo = body.querySelector("#up-go");
  api("/system/restart").then((r) => {
    if (r.available) upGo.disabled = false; else body.querySelector("#up-na").classList.remove("mh-hidden");
  }).catch(() => body.querySelector("#up-na").classList.remove("mh-hidden"));
  upGo.addEventListener("click", async () => {
    const ok = await confirmDialog({ title: tr("تحديث النظام"), confirmText: tr("تحديث الآن"),
      message: tr("سيتوقف النظام لحظات ثم يعود بالتحديثات الجديدة. احفظ أي عمل مفتوح قبل المتابعة.") });
    if (!ok) return;
    setBusy(upGo, true, tr("جار التحديث..."));
    try { await api("/system/restart", { method: "POST" }); } catch (err) { toast(err.message, "error"); setBusy(upGo, false); return; }
    const box = body.querySelector("#up-box");
    box.insertAdjacentHTML("beforeend", `<div class="alert alert-info small mt-2" id="up-wait">${tr("جار إعادة التشغيل وتطبيق التحديثات... لا تغلق الصفحة.")}</div>`);
    const started = Date.now();
    let down = false;
    const poll = async () => {
      let up = false;
      try { up = (await fetch("/api/health", { cache: "no-store" })).ok; } catch { up = false; }
      if (!up) down = true;
      if (up && (down || Date.now() - started > 20000)) { location.reload(); return; }
      if (Date.now() - started > 180000) {
        body.querySelector("#up-wait").textContent = tr("استغرق التحديث وقتًا أطول من المعتاد. إن لم يعد النظام، شغّل start_mihwar_native.bat وراجع ملف restart.log في مجلد logs.");
        return;
      }
      setTimeout(poll, 2000);
    };
    setTimeout(poll, 3000);
  });
  body.querySelector("#bk-down").addEventListener("click", async (e) => {
    setBusy(e.currentTarget, true, tr("جار تجهيز النسخة..."));
    try { toast(tr("تم تنزيل ") + (await download("/data/backup"))); } catch (err) { toast(err.message, "error"); }
    setBusy(e.currentTarget, false);
  });
  const file = body.querySelector("#bk-file");
  const btn = body.querySelector("#bk-up");
  file.addEventListener("change", () => { btn.disabled = !file.files.length; });
  api("/data/status").then((st) => {
    body.querySelector("#ds-box").innerHTML = `<table class="table table-sm mh-ds-table mb-0"><tbody>${statusRows([st])}</tbody></table>`;
  }).catch((err) => { body.querySelector("#ds-box").innerHTML = `<div class="text-danger small">${esc(err.message)}</div>`; });
  // Before importing: compare the backup with this PC (last entry, counts, sizes) and warn when this PC is newer.
  const compare = (f) => new Promise((resolve) => {
    const fd = new FormData();
    fd.append("file", f);
    upload("/data/backup/inspect", fd).then((d) => {
      const msg = {
        current: ["danger", tr("بيانات هذا الجهاز أحدث من النسخة. الاستيراد سيحذف ما أُدخل هنا بعد تاريخ النسخة.")],
        backup: ["success", tr("النسخة أحدث من بيانات هذا الجهاز. الاستيراد مناسب.")],
        same: ["info", tr("آخر إدخال في النسخة وفي هذا الجهاز متطابق.")],
        unknown: ["secondary", tr("لا يمكن معرفة أيهما أحدث (النسخة من إصدار سابق لا يحفظ آخر إدخال). قارن الأعداد قبل الاستيراد.")],
      }[d.newer] || ["secondary", ""];
      const blocked = !d.compatible;
      const content = openModal({ title: tr("مقارنة النسخة بهذا الجهاز"), size: "lg",
        body: `<div class="alert alert-${blocked ? "danger" : msg[0]}">${esc(blocked ? tr("النسخة من إصدار مختلف لقاعدة البيانات. حدّث الجهازين لنفس الإصدار ثم أعد المحاولة.") : msg[1])}</div>
          <div class="table-responsive"><table class="table table-sm mh-ds-table"><thead><tr><th></th><th>${tr("هذا الجهاز")}</th><th>${tr("النسخة")} <span class="small text-muted">(${esc(fmtDateTime(d.backup.generated_at_utc))})</span></th></tr></thead>
          <tbody>${statusRows([d.current, d.backup])}</tbody></table></div>
          <p class="small text-muted mb-0">${tr("الاستيراد يستبدل كل البيانات في هذا الجهاز ببيانات النسخة، ويحفظ قبلها نسخة أمان تلقائية.")}</p>`,
        footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
          ${blocked ? "" : `<button type="button" class="btn btn-danger" id="ds-go"><i data-lucide="upload"></i> ${tr("استيراد واستبدال")}</button>`}` });
      let chosen = false;
      content.querySelector("#ds-go")?.addEventListener("click", () => { chosen = true; closeModal(); });
      document.getElementById("mh-modal").addEventListener("hidden.bs.modal", () => resolve(chosen), { once: true });
    }).catch((err) => { toast(err.message, "error"); resolve(false); });
  });
  btn.addEventListener("click", async () => {
    const f = file.files[0];
    if (!f) return;
    setBusy(btn, true, tr("جار فحص النسخة..."));
    const ok = await compare(f);
    setBusy(btn, false);
    if (!ok) return;
    setBusy(btn, true, tr("جار الاستيراد..."));
    const fd = new FormData();
    fd.append("file", f);
    try {
      const r = await upload("/data/backup/restore", fd);
      body.innerHTML = `<div class="alert alert-success">${esc(tr("تم استيراد النسخة"))}: ${esc(fmtNumber(r.rows))} ${esc(tr("سجل"))}، ${esc(fmtNumber(r.files))} ${esc(tr("ملف"))}.
        ${esc(tr("نسخة الأمان قبل الاستيراد"))}: ${esc(r.safety_copy)}<br>${esc(tr("سجّل الدخول من جديد."))}</div>
        <a class="btn btn-primary" href="login.html">${esc(tr("تسجيل الدخول"))}</a>`;
    } catch (err) { toast(err.message, "error"); setBusy(btn, false); }
  });
}
