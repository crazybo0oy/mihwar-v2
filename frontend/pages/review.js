import { t, tn } from "../assets/js/i18n.js";
// Review & approval queue.
import { api } from "../assets/js/api.js";
import { emptyState, esc, fmtDateTime, icons, pager } from "../assets/js/ui.js";
import { WF_ACTIONS, progressBar } from "./workflow-common.js";

const state = { status: "pending_review", page: 1, page_size: 20 };
const TABS = [["pending_review", t("بانتظار المراجعة")], ["returned", t("معادة للتعديل")], ["approved", t("معتمدة")]];

export async function render(el) {
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${t("مراجعة واعتماد البيانات")}</h1>
      <p>${t("البطاقات المرسلة للمراجعة مع نسب الاكتمال والتحقق. افتح البطاقة لتسجيل الملاحظات أو التحقق من الأقسام أو إعادتها أو اعتمادها.")}</p></div></div>
    <ul class="nav nav-tabs mh-tabs mb-3" role="tablist">${TABS.map(([k, l]) => `<li class="nav-item"><button type="button" class="nav-link ${state.status === k ? "active" : ""}" data-s="${k}">${l}</button></li>`).join("")}</ul>
    <div class="mh-card"><div class="table-responsive"><table class="table mh-table" aria-label="${t("قائمة المراجعة")}">
      <thead><tr><th>${t("الرقم المرجعي")}</th><th>${t("السيناريو")}</th><th>${t("الاكتمال")}</th><th>${t("التحقق")}</th><th>${t("حقول ناقصة")}</th><th>${t("ملاحظات مفتوحة")}</th><th>${t("آخر إجراء")}</th><th></th></tr></thead>
      <tbody id="rv-rows"></tbody></table></div><div id="rv-pager"></div></div>`;
  el.querySelectorAll("[data-s]").forEach((b) => b.addEventListener("click", () => {
    state.status = b.dataset.s; state.page = 1;
    el.querySelectorAll("[data-s]").forEach((x) => x.classList.toggle("active", x === b));
    load();
  }));
  await load();
}

async function load() {
  const rows = document.getElementById("rv-rows");
  if (!rows) return;
  const data = await api("/review-queue", { query: state });
  if (!rows.isConnected) return;
  rows.innerHTML = data.items.length ? data.items.map((s) => `<tr>
    <td dir="ltr" class="text-end text-nowrap fw-semibold">${esc(s.reference_no)}</td>
    <td>${esc(tn(s))} ${s.forwarded ? `<span class="mh-badge ok">${t("مرفوعة للاعتماد")}</span>` : ""}${s.is_demo ? ` <span class="mh-badge demo">${t("تجريبي")}</span>` : ""}</td>
    <td class="mh-col-progress">${progressBar(s.completeness_pct, t("الاكتمال"))}</td>
    <td class="mh-col-progress">${progressBar(s.verified_pct, t("التحقق"))}</td>
    <td>${s.missing_count}</td><td>${s.open_comments}</td>
    <td class="small">${s.last_action ? `${esc(WF_ACTIONS[s.last_action])} – ${esc(s.last_action_by)}<div class="text-muted">${fmtDateTime(s.last_action_at)}</div>` : "—"}</td>
    <td><a class="btn btn-sm btn-primary" href="#/scenario?id=${esc(s.id)}&tab=review">${t("فتح")}</a></td></tr>`).join("")
    : `<tr><td colspan="8">${emptyState(t("لا توجد بطاقات في هذه القائمة."), "badge-check")}</td></tr>`;
  icons(rows);
  const pg = document.getElementById("rv-pager");
  pg.innerHTML = "";
  pg.appendChild(pager({ total: data.total, page: data.page, pageSize: data.page_size, onPage: (p) => { state.page = p; load(); } }));
}
