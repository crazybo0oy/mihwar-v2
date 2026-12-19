import { IS_EN, LOCALE, t, tn } from "../assets/js/i18n.js";
// Executive dashboard (section 6): 12 cards, 10 charts, 7 filters, and (2.0.0) the request pipeline section. Every figure comes from /api/dashboard,
// which computes it from the database on each request; the page refreshes itself every minute and when
// the tab becomes visible again. In demo display mode the server returns the manual demo values instead,
// and a clear warning banner is shown.
import { api } from "../assets/js/api.js";
import { esc, fmtNumber, icons } from "../assets/js/ui.js";

const charts = [];
let timer = null;
let onVisible = null;
let state = {};
const KEY = "mh-dash-filters";

function clearCharts() { charts.splice(0).forEach((c) => c.destroy()); }

export function destroy() {
  clearCharts();
  if (timer) { clearInterval(timer); timer = null; }
  if (onVisible) { document.removeEventListener("visibilitychange", onVisible); onVisible = null; }
}

function palette() {
  const css = getComputedStyle(document.documentElement);
  const v = (n, d) => css.getPropertyValue(n).trim() || d;
  return [v("--mh-blue", "#153550"), v("--mh-gold", "#BFA16A"), v("--mh-red", "#802D40"), "#3E7CB1", "#6C8EAD",
    "#8FA998", "#C9B37E", "#5B5F97", "#A3485A", "#2E5E4E", "#9AA5B1", "#D8C9A3"];
}

const FONT = () => ({ family: getComputedStyle(document.documentElement).getPropertyValue("--mh-font").trim() || "IBM Plex Sans Arabic" });

function cardValue(key, c) {
  if (!c || c.value === null || c.value === undefined) return t("غير متوفر");
  return c.unit === "percent" || key === "inventory_pct" ? `${fmtNumber(c.value)}${t("٪")}` : fmtNumber(c.value);
}

function filterBar(o) {
  const sel = (name, label, items) => `
    <div class="col-sm-6 col-lg-3 col-xxl">
      <label class="form-label small mb-1" for="df-${name}">${label}</label>
      <select class="form-select form-select-sm" id="df-${name}" name="${name}">
        <option value="">${t("الكل")}</option>
        ${items.map((i) => `<option value="${esc(i.id)}" ${String(state[name] || "") === String(i.id) ? "selected" : ""}>${esc(t(i.name))}${i.active === false ? t(" (معطل)") : ""}</option>`).join("")}
      </select>
    </div>`;
  return `
    <form class="mh-card mb-3" id="dash-filters" aria-label="${t("فلاتر لوحة المعلومات")}">
      <div class="mh-card-body">
        <div class="row g-2 align-items-end">
          <div class="col-sm-6 col-lg-3 col-xxl">
            <label class="form-label small mb-1" for="df-date_from">${t("الفترة: من")}</label>
            <input type="date" class="form-control form-control-sm" id="df-date_from" name="date_from" value="${esc(state.date_from || "")}">
          </div>
          <div class="col-sm-6 col-lg-3 col-xxl">
            <label class="form-label small mb-1" for="df-date_to">${t("إلى")}</label>
            <input type="date" class="form-control form-control-sm" id="df-date_to" name="date_to" value="${esc(state.date_to || "")}">
          </div>
          ${sel("beneficiary_id", t("الجهة المستفيدة"), o.beneficiaries)}
          ${sel("category_id", t("نوع السيناريو"), o.categories)}
          ${sel("status_id", t("حالة السيناريو"), o.statuses)}
          ${o.assignees.length ? sel("assignee_id", t("الموظف المسؤول"), o.assignees) : ""}
          ${sel("technology_id", t("تقنية التطوير"), o.technologies)}
          ${sel("priority_id", t("أولوية التطوير"), o.priorities)}
          <div class="col-auto">
            <button type="button" class="btn btn-sm btn-outline-secondary" id="df-clear"><i data-lucide="x"></i> ${t("مسح الفلاتر")}</button>
          </div>
        </div>
      </div>
    </form>`;
}

// 2.1.0: every figure opens the register with exactly the scenarios behind it
const DRILL_CHARTS = ["by_category", "by_status", "by_beneficiary", "by_technology", "by_year", "by_priority",
  "completeness", "objectives_linked", "assessment_tools"];
function drillHref(kind, key, label) {
  const q = new URLSearchParams({ dash: `${kind}:${key}` });
  if (label !== undefined) q.set("dash_label", label);
  const f = new URLSearchParams(Object.entries(state).filter(([, v]) => v));
  if ([...f.keys()].length) q.set("dash_filters", f.toString());
  return `#/scenarios?${q.toString()}`;
}

function drawChart(canvas, def, items) {
  const colors = palette();
  const type = def.type || "bar";
  let data;
  if (def.key === "staff_progress") {
    data = { labels: items.map((i) => t(i.label)), datasets: [
      { label: t("مكتملة"), data: items.map((i) => i.completed), backgroundColor: colors[0], stack: "s" },
      { label: t("مفتوحة"), data: items.map((i) => i.open), backgroundColor: colors[1], stack: "s" }] };
  } else {
    const multi = type === "pie" || type === "doughnut";
    data = { labels: items.map((i) => t(i.label)), datasets: [{ label: t(def.title), data: items.map((i) => i.value),
      backgroundColor: multi ? items.map((_, i) => colors[i % colors.length]) : colors[0],
      borderColor: type === "line" ? colors[0] : undefined, tension: 0.25, fill: false, borderRadius: type === "bar" ? 6 : 0,
      maxBarThickness: 46 }] };
  }
  const font = FONT();
  const round = type === "pie" || type === "doughnut";
  const c = new window.Chart(canvas, {
    type,
    data,
    options: {
      responsive: true, maintainAspectRatio: false, animation: { duration: 250 },
      onClick: def.drill ? (_e, els) => { if (els.length) def.drill(items[els[0].index]); } : undefined,
      onHover: def.drill ? (e, els) => { e.native.target.style.cursor = els.length ? "pointer" : "default"; } : undefined,
      plugins: {
        legend: { display: round || def.key === "staff_progress", position: "bottom", rtl: !IS_EN, labels: { font } },
        tooltip: { rtl: !IS_EN, bodyFont: font, titleFont: font },
      },
      scales: round ? {} : {
        x: { stacked: def.key === "staff_progress", ticks: { font, precision: 0 } },
        y: { stacked: def.key === "staff_progress", beginAtZero: true, position: IS_EN ? "left" : "right", ticks: { font, precision: 0 } },
      },
    },
  });
  charts.push(c);
}

async function load(el) {
  const d = await api("/dashboard", { query: state });
  clearCharts();
  el.querySelector("#dash-title").textContent = d.layout.headings.dashboard_title;
  el.querySelector("#dash-intro").textContent = d.layout.headings.dashboard_intro;
  const visibleCards = d.layout.cards.filter((c) => c.visible);
  const visibleCharts = d.layout.charts.filter((c) => c.visible);
  const body = el.querySelector("#dash-body");
  body.innerHTML = `
    ${d.demo_mode ? `<div class="alert mh-demo-banner d-flex gap-2 align-items-start" role="alert" id="dash-demo-banner">
      <i data-lucide="triangle-alert" class="flex-shrink-0"></i>
      <div><strong>${t("وضع العرض التجريبي مفعل.")}</strong> ${t("الأرقام المعروضة في هذه اللوحة أرقام يدوية لأغراض العرض فقط، وليست بيانات فعلية.\n      مؤشرات الأداء والتقارير تبقى محسوبة من البيانات الفعلية.")}</div></div>` : ""}
    <div class="d-flex flex-wrap justify-content-between align-items-center mb-2 small text-muted">
      <span>${d.demo_mode ? t("بيانات عرض يدوية") : `${t("النطاق:")} ${d.scope === "all" ? t("جميع السيناريوهات") : t("السيناريوهات المكلف بها")} – ${fmtNumber(d.count)} ${t("سيناريو بعد الفلاتر")}`}</span>
      <span id="dash-updated">${t("آخر تحديث:")} ${new Intl.DateTimeFormat(LOCALE, { timeZone: "Asia/Dubai", hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(new Date())}</span>
    </div>
    <div class="row g-3 mb-4" id="dash-cards">
      ${visibleCards.map((c) => `
        <div class="col-sm-6 col-xl-3" data-card="${esc(c.key)}">
          <div class="mh-stat ${c.key === "needs_update" && d.cards[c.key] && d.cards[c.key].value ? "is-alert" : ""}">
            <div class="mh-stat-icon"><i data-lucide="${esc(d.icons[c.key] || "square")}"></i></div>
            <div><div class="mh-stat-value">${cardValue(c.key, d.cards[c.key])}</div>
            <div class="mh-stat-label">${esc(t(c.title))}</div>
            ${d.cards[c.key] && d.cards[c.key].hint ? `<div class="small text-muted">${esc(d.cards[c.key].hint)}</div>` : ""}</div>
          </div>
        </div>`).join("") || `<div class="col-12 text-muted">${t("جميع البطاقات مخفية من إعدادات الواجهة.")}</div>`}
    </div>
    <div class="row g-3" id="dash-charts">
      ${visibleCharts.map((c) => {
        const items = d.charts[c.key] || [];
        return `<div class="col-lg-6" data-chart="${esc(c.key)}">
          <div class="mh-card h-100">
            <div class="mh-card-head"><h2>${esc(t(c.title))}</h2></div>
            <div class="mh-card-body">${items.length
              ? `<div class="mh-chart-box"><canvas aria-label="${esc(t(c.title))}" role="img"></canvas></div>`
              : `<p class="text-muted mb-0 py-4 text-center">${t("غير متوفر – لا توجد بيانات مسجلة لهذا الرسم.")}</p>`}</div>
          </div></div>`;
      }).join("")}
    </div>`;
  if (d.pipeline) body.insertAdjacentHTML("beforeend", pipelineHtml(d.pipeline));
  icons(body);
  if (!d.demo_mode) {
    body.querySelectorAll("[data-card]").forEach((c) => {
      const go = () => { location.hash = drillHref("card", c.dataset.card); };
      const stat = c.querySelector(".mh-stat");
      stat.classList.add("mh-clickable"); stat.setAttribute("role", "link"); stat.tabIndex = 0;
      stat.title = t("افتح السيناريوهات في السجل");
      stat.addEventListener("click", go);
      stat.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
    });
    const PC = { awaiting: "#/scenarios?stage_group=requests", overdue: "#/scenarios?lifecycle_stage=in_development", changes: "#/improvements" };
    body.querySelectorAll("[data-pcard]").forEach((c) => {
      const stat = c.querySelector(".mh-stat");
      stat.classList.add("mh-clickable"); stat.setAttribute("role", "link"); stat.tabIndex = 0;
      const go = () => { location.hash = PC[c.dataset.pcard]; };
      stat.addEventListener("click", go);
      stat.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
    });
  }
  if (window.Chart) {
    visibleCharts.forEach((c) => {
      const canvas = body.querySelector(`[data-chart="${c.key}"] canvas`);
      const drill = !d.demo_mode && DRILL_CHARTS.includes(c.key) ? (it) => { location.hash = drillHref("chart", c.key, it.label); } : null;
      if (canvas) drawChart(canvas, { ...c, drill }, d.charts[c.key]);
    });
    const pc = body.querySelector("#dash-pipeline-chart canvas");
    if (pc) drawChart(pc, { key: "pipeline_stages", type: "bar", title: "عدد السيناريوهات في كل مرحلة",
      drill: (it) => { location.hash = `#/scenarios?lifecycle_stage=${encodeURIComponent(it.key)}`; } }, d.pipeline.stages);
  }
  return d;
}

// 2.0.0-b5: request pipeline (processes 1-3). Live data from the server; "غير متوفر" when there is nothing.
function pipelineHtml(p) {
  const na = `<p class="text-muted mb-0 py-3 text-center">${t("غير متوفر – لا توجد بيانات مسجلة.")}</p>`;
  const link = (id, text) => `<a href="#/scenario?id=${esc(id)}">${esc(text)}</a>`;
  const total = p.stages.reduce((a, s) => a + s.value, 0);
  const aw = p.awaiting_decision;
  const ov = p.overdue_phases;
  const oc = p.open_changes;
  const chips = (items) => `<div class="d-flex flex-wrap gap-2">${items.map((i) => `<span class="mh-chip"><span>${esc(t(i.label))}</span><strong>${fmtNumber(i.value)}</strong></span>`).join("")}</div>`;
  return `
    <h2 class="h5 mt-4 mb-3" id="dash-pipeline">${t("خط الطلبات")}</h2>
    <div class="row g-3 mb-3" id="dash-pipeline-cards">
      ${[["awaiting", t("طلبات بانتظار القرار"), aw.count, "hourglass", aw.over_alert ? `${fmtNumber(aw.over_alert)} ${t("تجاوزت")} ${fmtNumber(aw.alert_days)} ${t("أيام")}` : ""],
         ["overdue", t("مراحل متأخرة عن موعدها"), ov.count, "calendar-x", ""],
         ["changes", t("طلبات تعديل مفتوحة"), oc.count, "git-pull-request", oc.by_size.map((x) => `${t(x.label)}: ${fmtNumber(x.value)}`).join(t("، "))]]
        .map(([k, label, v, icon, hint]) => `<div class="col-sm-6 col-xl-4" data-pcard="${k}"><div class="mh-stat ${k !== "changes" && v ? "is-alert" : ""}">
          <div class="mh-stat-icon"><i data-lucide="${icon}"></i></div>
          <div><div class="mh-stat-value">${fmtNumber(v)}</div><div class="mh-stat-label">${label}</div>
          ${hint ? `<div class="small text-muted">${esc(hint)}</div>` : ""}</div></div></div>`).join("")}
    </div>
    <div class="row g-3">
      <div class="col-lg-6"><div class="mh-card h-100"><div class="mh-card-head"><h2>${t("عدد السيناريوهات في كل مرحلة")}</h2></div>
        <div class="mh-card-body" id="dash-pipeline-chart">${total ? `<div class="mh-chart-box"><canvas aria-label="${t("عدد السيناريوهات في كل مرحلة")}" role="img"></canvas></div>` : na}</div></div></div>
      <div class="col-lg-6"><div class="mh-card h-100"><div class="mh-card-head"><h2>${t("طلبات بانتظار القرار")}</h2></div>
        <div class="mh-card-body" id="dash-awaiting">${aw.items.length ? `<div class="table-responsive"><table class="table table-sm align-middle mb-0">
          <thead><tr><th>${t("الطلب")}</th><th>${t("الجهة الطالبة")}</th><th>${t("المرحلة")}</th><th>${t("أيام الانتظار")}</th></tr></thead>
          <tbody>${aw.items.map((r) => `<tr class="${r.waiting_days > aw.alert_days ? "table-warning" : ""}"><td>${link(r.id, `${r.reference_no} – ${r.name_ar}`)}</td>
            <td>${esc(r.requesting || t("غير محدد"))}</td><td>${esc(t(r.stage_label))}</td><td>${r.waiting_days === null ? t("غير متوفر") : fmtNumber(r.waiting_days)}</td></tr>`).join("")}</tbody></table></div>` : na}</div></div></div>
      <div class="col-lg-6"><div class="mh-card h-100"><div class="mh-card-head"><h2>${t("مراحل متأخرة عن موعدها")}</h2></div>
        <div class="mh-card-body" id="dash-overdue">${ov.items.length ? `<div class="table-responsive"><table class="table table-sm align-middle mb-0">
          <thead><tr><th>${t("السيناريو")}</th><th>${t("المرحلة")}</th><th>${t("السياق")}</th><th>${t("النهاية المخططة")}</th><th>${t("أيام التأخير")}</th></tr></thead>
          <tbody>${ov.items.map((r) => `<tr><td>${link(r.scenario_id, `${r.reference_no} – ${r.name_ar}`)}</td><td>${esc(r.phase)}</td>
            <td>${esc(t(r.context))}</td><td>${esc(r.planned_end)}</td><td>${fmtNumber(r.days_late)}</td></tr>`).join("")}</tbody></table></div>` : na}</div></div></div>
      <div class="col-lg-6"><div class="mh-card h-100"><div class="mh-card-head"><h2>${t("طلبات التعديل المفتوحة والطلبات حسب الجهة الطالبة")}</h2></div>
        <div class="mh-card-body" id="dash-changes">
          <div class="small text-muted mb-1">${t("طلبات التعديل حسب الحالة")}</div><div class="mb-2">${oc.by_status.length ? chips(oc.by_status) : t("غير متوفر")}</div>
          <div class="small text-muted mb-1">${t("حسب الحجم")}</div><div class="mb-2">${oc.by_size.length ? chips(oc.by_size) : t("غير متوفر")}</div>
          <div class="small text-muted mb-1">${t("طلبات التصميم الجارية حسب الجهة الطالبة")}</div><div>${p.by_entity.length ? chips(p.by_entity) : t("غير متوفر")}</div>
        </div></div></div>
    </div>`;
}

export async function render(el, { ctx }) {
  try { state = JSON.parse(sessionStorage.getItem(KEY) || "{}"); } catch { state = {}; }
  const opts = await api("/dashboard/filter-options");
  if (!opts.assignees.length) delete state.assignee_id;
  el.innerHTML = `
    <div class="mh-page-head">
      <div><h1 id="dash-title">${t("لوحة المعلومات")}</h1><p id="dash-intro"></p></div>
      <div class="d-flex gap-2">
        <button type="button" class="btn btn-outline-secondary btn-sm" id="dash-refresh"><i data-lucide="refresh-cw"></i> ${t("تحديث")}</button>
        ${ctx.has("reports.view") ? `<a class="btn btn-outline-primary btn-sm" href="#/reports"><i data-lucide="chart-column"></i> ${t("التقارير")}</a>` : ""}
      </div>
    </div>
    ${filterBar(opts)}
    <div id="dash-body"><div class="mh-loading" role="status">${t("جار التحميل...")}</div></div>`;
  icons(el);
  const form = el.querySelector("#dash-filters");
  const apply = () => {
    state = {};
    new FormData(form).forEach((v, k) => { if (v) state[k] = v; });
    if (state.date_from && state.date_to && state.date_to < state.date_from) return;
    sessionStorage.setItem(KEY, JSON.stringify(state));
    load(el);
  };
  form.addEventListener("change", apply);
  form.addEventListener("submit", (e) => { e.preventDefault(); apply(); });
  el.querySelector("#df-clear").addEventListener("click", () => { form.reset(); form.querySelectorAll("input,select").forEach((i) => { i.value = ""; }); apply(); });
  el.querySelector("#dash-refresh").addEventListener("click", () => load(el));
  await load(el);
  if (!el.isConnected) return; // the user already navigated away
  // Automatic refresh: every minute and whenever the user comes back to the tab.
  timer = setInterval(() => { if (!document.hidden) load(el).catch(() => {}); }, 60000);
  onVisible = () => { if (!document.hidden) load(el).catch(() => {}); };
  document.addEventListener("visibilitychange", onVisible);
}
