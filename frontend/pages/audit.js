import { t } from "../assets/js/i18n.js";
import { api } from "../assets/js/api.js";
import { emptyState, esc, fmtDateTime, icons, openModal, pager } from "../assets/js/ui.js";

export const ACTION_LABELS = {
  handover_cancel: t("إلغاء التسليم"), meeting_reopen: t("إعادة فتح اجتماع"), srs_unapprove: t("إلغاء اعتماد وثيقة المتطلبات"), phase_test_clear: t("مسح نتيجة اختبار مرحلة"),
  login: t("تسجيل الدخول"), login_failed: t("محاولة دخول فاشلة"), login_blocked: t("دخول محظور مؤقتا"), logout: t("تسجيل الخروج"),
  create: t("إضافة سجل"), update: t("تعديل سجل"), archive: t("أرشفة سجل"), restore: t("استعادة سجل"),
  role_change: t("تغيير أدوار مستخدم"), permission_change: t("تغيير صلاحيات دور"), password_change: t("تغيير كلمة المرور"), password_recovery: t("استعادة كلمة المرور"),
  password_reset: t("تعيين كلمة مرور مؤقتة"), unlock: t("إلغاء قفل حساب"), demo_seed: t("إنشاء بيانات تجريبية"), demo_remove: t("إزالة بيانات تجريبية"),
  assignment: t("توزيع تكليف"), submit: t("إرسال للمراجعة"), return: t("إعادة للتعديل"), approve: t("اعتماد البيانات"),
  forward: t("رفع للاعتماد"), reopen: t("إعادة فتح البطاقة"), upload: t("رفع مرفق"), export: t("تصدير تقرير"), settings_change: t("تعديل إعدادات النظام"), criteria_change: t("تعديل معايير التقييم"),
};
const ENTITY_LABELS = {
  user: t("مستخدم"), role: t("دور"), scenario: t("سيناريو"), assignment: t("تكليف"), attachment: t("مرفق"), reference: t("عنصر مرجعي"),
  department: t("جهة تنظيمية"), usage_record: t("سجل استخدام"), impact_record: t("سجل أثر"), review_comment: t("ملاحظة مراجعة"),
  evaluation: t("تقييم الوضع الراهن"), evaluation_criteria: t("معايير التقييم"), gap: t("فجوة"), improvement: t("فرصة تحسين"), recommendation: t("توصية نهائية"),
};
const NOTE_LABELS = {
  bad_password: t("كلمة مرور غير صحيحة"), bad_password_locked: t("كلمة مرور غير صحيحة وتم قفل الحساب مؤقتا"), unknown_user: t("اسم مستخدم غير معروف"),
  inactive_user: t("حساب معطل أو مؤرشف"), account_locked: t("الحساب مقفل مؤقتا"), ip_throttle: t("تجاوز حد المحاولات من العنوان نفسه"), wrong_current: t("كلمة المرور الحالية غير صحيحة"),
};

const state = { page: 1, pageSize: 25, action: "", username: "", succeeded: "", date_from: "", date_to: "" };

export async function render(el) {
  const actions = await api("/audit-logs/actions");
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${t("سجل التدقيق الإلكتروني")}</h1><p>${t("سجل غير قابل للتعديل لجميع العمليات المهمة. الأوقات بتوقيت الإمارات.")}</p></div>
      <button type="button" class="btn btn-outline-primary" id="a-print"><i data-lucide="printer"></i> ${t("طباعة")}</button></div>
    <div class="mh-card">
      <div class="mh-card-head"><form class="mh-toolbar w-100" id="a-filters">
        <select class="form-select" name="action" aria-label="${t("نوع العملية")}"><option value="">${t("جميع العمليات")}</option>
          ${actions.map((a) => `<option value="${esc(a)}" ${state.action === a ? "selected" : ""}>${esc(ACTION_LABELS[a] || a)}</option>`).join("")}</select>
        <input class="form-control" name="username" placeholder="${t("اسم المستخدم")}" aria-label="${t("اسم المستخدم")}" dir="ltr" value="${esc(state.username)}">
        <select class="form-select" name="succeeded" aria-label="${t("النتيجة")}">
          <option value="">${t("كل النتائج")}</option><option value="true" ${state.succeeded === "true" ? "selected" : ""}>${t("ناجحة")}</option><option value="false" ${state.succeeded === "false" ? "selected" : ""}>${t("فاشلة")}</option></select>
        <label class="small text-muted" for="a-from">${t("من")}</label><input class="form-control" type="date" id="a-from" name="date_from" value="${esc(state.date_from)}">
        <label class="small text-muted" for="a-to">${t("إلى")}</label><input class="form-control" type="date" id="a-to" name="date_to" value="${esc(state.date_to)}">
        <button class="btn btn-primary" type="submit"><i data-lucide="filter"></i> ${t("تطبيق")}</button>
        <button class="btn btn-outline-secondary" type="reset">${t("مسح")}</button>
      </form></div>
      <div class="table-responsive"><table class="table mh-table" aria-label="${t("سجل التدقيق")}">
        <thead><tr><th>${t("الوقت")}</th><th>${t("المستخدم")}</th><th>${t("العملية")}</th><th>${t("السجل المتأثر")}</th><th>${t("النتيجة")}</th><th>${t("عنوان IP")}</th><th></th></tr></thead>
        <tbody id="a-rows"></tbody></table></div>
      <div id="a-pager"></div>
    </div>`;
  const form = el.querySelector("#a-filters");
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    Object.assign(state, Object.fromEntries(new FormData(form)), { page: 1 });
    load();
  });
  form.addEventListener("reset", () => {
    Object.assign(state, { action: "", username: "", succeeded: "", date_from: "", date_to: "", page: 1 });
    setTimeout(load, 0);
  });
  el.querySelector("#a-print").addEventListener("click", () => window.print());
  await load();
}

async function load() {
  const rows = document.getElementById("a-rows");
  if (!rows) return;
  const { page, pageSize, ...filters } = state;
  const data = await api("/audit-logs", { query: { ...filters, page, page_size: pageSize } });
  rows.innerHTML = data.items.length ? data.items.map((a, i) => `
    <tr>
      <td class="small text-nowrap">${fmtDateTime(a.occurred_at)}</td>
      <td dir="ltr" class="text-end">${esc(a.username || "—")}</td>
      <td>${esc(ACTION_LABELS[a.action] || a.action)}</td>
      <td>${a.entity_type ? `${esc(ENTITY_LABELS[a.entity_type] || a.entity_type)}: ${esc(a.entity_label || a.entity_id || "")}` : "—"}</td>
      <td>${a.succeeded ? `<span class="mh-badge ok">${t("ناجحة")}</span>` : `<span class="mh-badge danger">${t("فاشلة")}</span>`}</td>
      <td dir="ltr" class="small text-end">${esc(a.ip_address || "—")}</td>
      <td>${a.changes || a.note ? `<button type="button" class="btn btn-sm btn-link" data-i="${i}">${t("التفاصيل")}</button>` : ""}</td>
    </tr>`).join("") : `<tr><td colspan="7">${emptyState(t("لا توجد سجلات مطابقة."), "shield-check")}</td></tr>`;
  icons(rows);
  rows.querySelectorAll("[data-i]").forEach((b) => b.addEventListener("click", () => details(data.items[Number(b.dataset.i)])));
  const pg = document.getElementById("a-pager");
  pg.innerHTML = "";
  pg.appendChild(pager({ total: data.total, page: data.page, pageSize: data.page_size, onPage: (p) => { state.page = p; load(); } }));
}

function details(a) {
  let changes = "";
  if (a.changes) {
    try { changes = JSON.stringify(JSON.parse(a.changes), null, 2); } catch { changes = a.changes; }
  }
  openModal({
    title: t("تفاصيل العملية"),
    size: "lg",
    body: `<dl class="row small">
      <dt class="col-sm-3 fw-normal text-muted">${t("العملية")}</dt><dd class="col-sm-9">${esc(ACTION_LABELS[a.action] || a.action)}</dd>
      <dt class="col-sm-3 fw-normal text-muted">${t("الوقت")}</dt><dd class="col-sm-9">${fmtDateTime(a.occurred_at)}</dd>
      <dt class="col-sm-3 fw-normal text-muted">${t("المستخدم")}</dt><dd class="col-sm-9" dir="ltr">${esc(a.username || "—")}</dd>
      ${a.note ? `<dt class="col-sm-3 fw-normal text-muted">${t("ملاحظة")}</dt><dd class="col-sm-9">${esc(NOTE_LABELS[a.note] || a.note)}</dd>` : ""}
      <dt class="col-sm-3 fw-normal text-muted">${t("معرف السجل")}</dt><dd class="col-sm-9" dir="ltr">${esc(a.entity_id || "—")}</dd></dl>
      ${changes ? `<div class="small text-muted mb-1">${t("القيم التي تغيرت")}</div><pre class="mh-pre">${esc(changes)}</pre>` : ""}`,
    footer: `<button type="button" class="btn btn-primary" data-bs-dismiss="modal">${t("إغلاق")}</button>`,
  });
}
