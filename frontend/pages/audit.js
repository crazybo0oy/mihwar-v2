import { api } from "../assets/js/api.js";
import { emptyState, esc, fmtDateTime, icons, openModal, pager } from "../assets/js/ui.js";

export const ACTION_LABELS = {
  login: "تسجيل الدخول", login_failed: "محاولة دخول فاشلة", login_blocked: "دخول محظور مؤقتا", logout: "تسجيل الخروج",
  create: "إضافة سجل", update: "تعديل سجل", archive: "أرشفة سجل", restore: "استعادة سجل",
  role_change: "تغيير أدوار مستخدم", permission_change: "تغيير صلاحيات دور", password_change: "تغيير كلمة المرور",
  password_reset: "تعيين كلمة مرور مؤقتة", unlock: "إلغاء قفل حساب", demo_seed: "إنشاء بيانات تجريبية", demo_remove: "إزالة بيانات تجريبية",
  assignment: "توزيع تكليف", submit: "إرسال للمراجعة", return: "إعادة للتعديل", approve: "اعتماد البيانات",
  forward: "رفع للاعتماد", reopen: "إعادة فتح البطاقة", upload: "رفع مرفق", export: "تصدير تقرير", settings_change: "تعديل إعدادات النظام", criteria_change: "تعديل معايير التقييم",
};
const ENTITY_LABELS = {
  user: "مستخدم", role: "دور", scenario: "سيناريو", assignment: "تكليف", attachment: "مرفق", reference: "عنصر مرجعي",
  department: "جهة تنظيمية", usage_record: "سجل استخدام", impact_record: "سجل أثر", review_comment: "ملاحظة مراجعة",
  evaluation: "تقييم الوضع الراهن", evaluation_criteria: "معايير التقييم", gap: "فجوة", improvement: "فرصة تحسين", recommendation: "توصية نهائية",
};
const NOTE_LABELS = {
  bad_password: "كلمة مرور غير صحيحة", bad_password_locked: "كلمة مرور غير صحيحة وتم قفل الحساب مؤقتا", unknown_user: "اسم مستخدم غير معروف",
  inactive_user: "حساب معطل أو مؤرشف", account_locked: "الحساب مقفل مؤقتا", ip_throttle: "تجاوز حد المحاولات من العنوان نفسه", wrong_current: "كلمة المرور الحالية غير صحيحة",
};

const state = { page: 1, pageSize: 25, action: "", username: "", succeeded: "", date_from: "", date_to: "" };

export async function render(el) {
  const actions = await api("/audit-logs/actions");
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>سجل التدقيق الإلكتروني</h1><p>سجل غير قابل للتعديل لجميع العمليات المهمة. الأوقات بتوقيت الإمارات.</p></div>
      <button type="button" class="btn btn-outline-primary" id="a-print"><i data-lucide="printer"></i> طباعة</button></div>
    <div class="mh-card">
      <div class="mh-card-head"><form class="mh-toolbar w-100" id="a-filters">
        <select class="form-select" name="action" aria-label="نوع العملية"><option value="">جميع العمليات</option>
          ${actions.map((a) => `<option value="${esc(a)}" ${state.action === a ? "selected" : ""}>${esc(ACTION_LABELS[a] || a)}</option>`).join("")}</select>
        <input class="form-control" name="username" placeholder="اسم المستخدم" aria-label="اسم المستخدم" dir="ltr" value="${esc(state.username)}">
        <select class="form-select" name="succeeded" aria-label="النتيجة">
          <option value="">كل النتائج</option><option value="true" ${state.succeeded === "true" ? "selected" : ""}>ناجحة</option><option value="false" ${state.succeeded === "false" ? "selected" : ""}>فاشلة</option></select>
        <label class="small text-muted" for="a-from">من</label><input class="form-control" type="date" id="a-from" name="date_from" value="${esc(state.date_from)}">
        <label class="small text-muted" for="a-to">إلى</label><input class="form-control" type="date" id="a-to" name="date_to" value="${esc(state.date_to)}">
        <button class="btn btn-primary" type="submit"><i data-lucide="filter"></i> تطبيق</button>
        <button class="btn btn-outline-secondary" type="reset">مسح</button>
      </form></div>
      <div class="table-responsive"><table class="table mh-table" aria-label="سجل التدقيق">
        <thead><tr><th>الوقت</th><th>المستخدم</th><th>العملية</th><th>السجل المتأثر</th><th>النتيجة</th><th>عنوان IP</th><th></th></tr></thead>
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
      <td>${a.succeeded ? '<span class="mh-badge ok">ناجحة</span>' : '<span class="mh-badge danger">فاشلة</span>'}</td>
      <td dir="ltr" class="small text-end">${esc(a.ip_address || "—")}</td>
      <td>${a.changes || a.note ? `<button type="button" class="btn btn-sm btn-link" data-i="${i}">التفاصيل</button>` : ""}</td>
    </tr>`).join("") : `<tr><td colspan="7">${emptyState("لا توجد سجلات مطابقة.", "shield-check")}</td></tr>`;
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
    title: "تفاصيل العملية",
    size: "lg",
    body: `<dl class="row small">
      <dt class="col-sm-3 fw-normal text-muted">العملية</dt><dd class="col-sm-9">${esc(ACTION_LABELS[a.action] || a.action)}</dd>
      <dt class="col-sm-3 fw-normal text-muted">الوقت</dt><dd class="col-sm-9">${fmtDateTime(a.occurred_at)}</dd>
      <dt class="col-sm-3 fw-normal text-muted">المستخدم</dt><dd class="col-sm-9" dir="ltr">${esc(a.username || "—")}</dd>
      ${a.note ? `<dt class="col-sm-3 fw-normal text-muted">ملاحظة</dt><dd class="col-sm-9">${esc(NOTE_LABELS[a.note] || a.note)}</dd>` : ""}
      <dt class="col-sm-3 fw-normal text-muted">معرف السجل</dt><dd class="col-sm-9" dir="ltr">${esc(a.entity_id || "—")}</dd></dl>
      ${changes ? `<div class="small text-muted mb-1">القيم التي تغيرت</div><pre class="mh-pre">${esc(changes)}</pre>` : ""}`,
    footer: '<button type="button" class="btn btn-primary" data-bs-dismiss="modal">إغلاق</button>',
  });
}
