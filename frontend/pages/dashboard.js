import { api } from "../assets/js/api.js";
import { esc, fmtDateTime, icons } from "../assets/js/ui.js";
import { statCard } from "../components/stat-card.js";

let chart = null;

export function destroy() {
  if (chart) { chart.destroy(); chart = null; }
}

export async function render(el, { ctx }) {
  const status = await api("/system/status");
  const roles = ctx.has("users.view", "users.manage") ? await api("/roles") : null;
  const hour = Number(new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Dubai", hour: "numeric", hour12: false }).format(new Date()));
  const greet = hour < 12 ? "صباح الخير" : "مساء الخير";

  el.innerHTML = `
    <div class="mh-page-head">
      <div><h1>لوحة المعلومات</h1><p>${greet}، ${esc(ctx.me.full_name)}. آخر تحديث: ${fmtDateTime(status.server_time)} (توقيت الإمارات)</p></div>
    </div>

    <div class="alert alert-light border d-flex gap-2 align-items-start" role="note">
      <i data-lucide="info" class="text-primary flex-shrink-0"></i>
      <div class="small">تعرض هذه اللوحة في المرحلة الأولى مؤشرات تشغيل النظام الفعلية. بطاقات السيناريوهات ورسومها البيانية تضاف بعد تطوير سجل السيناريوهات، وتحتسب من قاعدة البيانات مباشرة دون أي قيم ثابتة.</div>
    </div>

    <h2 class="h6 text-muted mb-2">حالة النظام</h2>
    <div class="row g-3 mb-4">
      <div class="col-sm-6 col-xl-3">${statCard({ label: "المستخدمون الفعالون", value: status.users_active, icon: "users", hint: `من أصل ${status.users_total} مستخدم` })}</div>
      <div class="col-sm-6 col-xl-3">${statCard({ label: "الجلسات النشطة الآن", value: status.active_sessions, icon: "monitor-check" })}</div>
      <div class="col-sm-6 col-xl-3">${statCard({ label: "عمليات الدخول خلال 7 أيام", value: status.logins_last_7_days, icon: "log-in" })}</div>
      <div class="col-sm-6 col-xl-3">${statCard({ label: "محاولات دخول فاشلة خلال 7 أيام", value: status.failed_logins_last_7_days, icon: "shield-alert", alert: status.failed_logins_last_7_days > 0 })}</div>
    </div>

    <div class="row g-3">
      <div class="col-lg-7">
        <div class="mh-card h-100">
          <div class="mh-card-head"><h2>توزيع المستخدمين حسب الدور</h2></div>
          <div class="mh-card-body">${roles ? '<div class="mh-chart-box"><canvas id="mh-roles-chart" aria-label="رسم بياني لتوزيع المستخدمين حسب الدور" role="img"></canvas></div>' : '<p class="text-muted mb-0">يتطلب عرض هذا الرسم صلاحية الاطلاع على المستخدمين.</p>'}</div>
        </div>
      </div>
      <div class="col-lg-5">
        <div class="mh-card h-100">
          <div class="mh-card-head"><h2>معلومات التشغيل</h2></div>
          <div class="mh-card-body">
            <table class="table table-sm mb-0 small"><tbody>
              <tr><th class="fw-normal text-muted w-50">إصدار النظام</th><td>${esc(status.version)}</td></tr>
              <tr><th class="fw-normal text-muted w-50">بيئة التشغيل</th><td>${esc({ development: "تطوير", production: "إنتاج", test: "اختبار" }[status.environment] || status.environment)}</td></tr>
              <tr><th class="fw-normal text-muted w-50">قاعدة البيانات</th><td>${(status.database_ok ? '<span class="mh-badge ok">متصلة</span>' : '<span class="mh-badge danger">غير متصلة</span>') + " PostgreSQL " + esc(status.database_version || "")}</td></tr>
              <tr><th class="fw-normal text-muted w-50">إصدار مخطط البيانات</th><td>${esc(status.migration_revision || "غير متوفر")}</td></tr>
              <tr><th class="fw-normal text-muted w-50">عدد الأدوار</th><td>${status.roles_total}</td></tr>
              <tr><th class="fw-normal text-muted w-50">سجلات التدقيق</th><td>${status.audit_entries_total}</td></tr>
              <tr><th class="fw-normal text-muted w-50">المنطقة الزمنية للعرض</th><td>${esc(status.display_timezone)}</td></tr>
            </tbody></table>
          </div>
        </div>
      </div>
    </div>`;
  icons(el);

  if (roles && window.Chart) {
    const css = getComputedStyle(document.documentElement);
    chart = new window.Chart(el.querySelector("#mh-roles-chart"), {
      type: "bar",
      data: {
        labels: roles.map((r) => r.name_ar),
        datasets: [{ label: "عدد المستخدمين", data: roles.map((r) => r.user_count),
          backgroundColor: css.getPropertyValue("--mh-blue").trim() || "#153550", borderRadius: 6, maxBarThickness: 42 }],
      },
      options: {
        indexAxis: "y", responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { rtl: true, bodyFont: { family: "IBM Plex Sans Arabic" }, titleFont: { family: "IBM Plex Sans Arabic" } } },
        scales: {
          x: { beginAtZero: true, ticks: { precision: 0, font: { family: "IBM Plex Sans Arabic" } } },
          y: { position: "right", ticks: { font: { family: "IBM Plex Sans Arabic" } } },
        },
      },
    });
  }
}
