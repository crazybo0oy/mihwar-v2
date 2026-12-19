import { IS_EN, LANG, nameOf, setLang, t, tn } from "./i18n.js";
// MIHWAR application shell: session, menu, router, notifications.
import { api, setCsrfToken } from "./api.js";
import { MENU, applyMenuLabels } from "./menu.js";
import { loadTheme } from "./theme.js";
import { esc, fmtDateTime, icons, toast } from "./ui.js";

import * as dashboard from "../../pages/dashboard.js";
import * as users from "../../pages/users.js";
import * as audit from "../../pages/audit.js";
import * as profile from "../../pages/profile.js";
import * as scenarios from "../../pages/scenarios.js";
import * as scenarioNew from "../../pages/scenario-new.js";
import * as scenario from "../../pages/scenario.js";
import * as documents from "../../pages/documents.js";
import * as reference from "../../pages/reference.js";
import * as assignments from "../../pages/assignments.js";
import * as review from "../../pages/review.js";
import * as evaluation from "../../pages/evaluation.js";
import * as improvements from "../../pages/improvements.js";
import * as kpis from "../../pages/kpis.js";
import * as reports from "../../pages/reports.js";
import * as performance from "../../pages/performance.js";
import * as settings from "../../pages/settings.js";
import * as srsPrint from "../../pages/srs-print.js";
import * as stagePrint from "../../pages/stage-print.js";
import * as dossierPrint from "../../pages/dossier-print.js";
import * as tnaPrint from "../../pages/tna-print.js";
import * as scenarioReport from "../../pages/scenario-report.js";
import * as missingSheet from "../../pages/missing-sheet.js";
import * as guide from "../../pages/guide.js";
import { HELP } from "../../pages/guide-content.js";
import * as calendar from "../../pages/calendar.js";

const PAGES = { dashboard, users, audit, profile, scenarios, "scenario-new": scenarioNew, scenario, documents, reference, assignments, review,
  evaluation, improvements, kpis, reports, performance, settings, "srs-print": srsPrint, "stage-print": stagePrint, dossier: dossierPrint, "tna-print": tnaPrint, "scenario-report": scenarioReport, "missing-sheet": missingSheet, guide, calendar };
// Routes reachable by link but not listed in the menu.
const HIDDEN_ROUTES = { scenario: { id: "scenario", perms: ["scenarios.view_all", "scenarios.view_assigned"], phase: 2, menu: "scenarios" },
  "srs-print": { id: "srs-print", perms: ["documents.view"], phase: 2, menu: "scenarios" },
  "stage-print": { id: "stage-print", perms: ["scenarios.view_all", "scenarios.view_assigned"], phase: 2, menu: "scenarios" },
  dossier: { id: "dossier", perms: ["documents.view"], phase: 2, menu: "scenarios" },
  "tna-print": { id: "tna-print", perms: ["documents.view"], phase: 2, menu: "scenarios" },
  "scenario-report": { id: "scenario-report", perms: ["scenarios.view_all", "scenarios.view_assigned"], phase: 2, menu: "scenarios" },
  "missing-sheet": { id: "missing-sheet", perms: ["scenarios.view_all", "scenarios.view_assigned"], phase: 2, menu: "scenarios" } };

export const ctx = {
  me: null,
  settings: {},
  has(...codes) { return codes.some((c) => this.me && this.me.permissions.includes(c)); },
};

const view = () => document.getElementById("mh-view");

function applyIdentity(s) {
  const name = (IS_EN ? s.system_name_en : s.system_name_ar) || s.system_name_ar || t("محور");
  const sub = t(s.system_subtitle || "");
  document.getElementById("mh-system-name").textContent = name;
  document.getElementById("mh-system-subtitle").textContent = sub;
  document.getElementById("mh-top-title").innerHTML = `${esc(name)} <small>– ${esc(sub)}</small>`;
  document.getElementById("mh-footer").textContent = `${name} – ${sub} | ${t(s.organization_name || "")}`;
  document.title = `${name} – ${sub}`;
}

function renderUser(me) {
  document.getElementById("mh-user-name").textContent = me.full_name;
  document.getElementById("mh-user-role").textContent = me.roles.map((r) => nameOf(r)).join(t("، ")) || t("بدون دور");
  document.getElementById("mh-avatar").textContent = (me.full_name || "?").trim().charAt(0);
  document.getElementById("mh-sidebar-foot").textContent = me.last_login_at ? t("آخر دخول: ") + fmtDateTime(me.last_login_at) : "";
}

function visibleMenu() {
  if (ctx.me.must_change_password) return [];
  return MENU.filter((m) => ctx.has(...m.perms));
}

function renderMenu(active) {
  const nav = document.getElementById("mh-nav");
  const items = visibleMenu().filter((m) => !m.team);
  nav.innerHTML = items.map((m) => `
    <li><a href="#/${m.id}" data-id="${m.id}" class="${m.id === active ? "active" : ""}" ${m.id === active ? 'aria-current="page"' : ""} title="${esc(t(m.label))}">
      <i data-lucide="${m.icon}"></i><span>${esc(t(m.label))}</span>
    </a></li>`).join("");
  icons(nav);
}

function parseRoute() {
  const h = location.hash.replace(/^#\/?/, "");
  const [path, qs] = h.split("?");
  return { id: path || "", params: new URLSearchParams(qs || "") };
}

let currentPage = null;
let lastHash = location.hash;
const pageDirty = () => !!(currentPage && currentPage.isDirty && currentPage.isDirty());
const LEAVE_MSG = t("لديك تعديلات غير محفوظة. هل تريد مغادرة الصفحة دون حفظ؟");

// Unsaved-changes guard for in-app navigation and for closing/reloading the tab.
function onHashChange() {
  if (pageDirty() && !window.confirm(LEAVE_MSG)) {
    history.replaceState(null, "", lastHash);
    return;
  }
  route();
}
window.addEventListener("beforeunload", (e) => {
  if (pageDirty()) { e.preventDefault(); e.returnValue = ""; }
});

// 2.1.0: one "back" button on every screen: the previous screen, or the dashboard when there is none.
const NAV = [];
function trackNav() {
  const h = location.hash || "#/";
  if (NAV.length > 1 && NAV[NAV.length - 2] === h) NAV.pop();
  else if (NAV[NAV.length - 1] !== h) NAV.push(h);
  if (NAV.length > 50) NAV.shift();
}

async function route() {
  lastHash = location.hash;
  trackNav();
  const { id: rawId, params } = parseRoute();
  let id = rawId;
  if (ctx.me.must_change_password && id !== "profile") {
    location.replace("#/profile");
    return;
  }
  const items = visibleMenu();
  if (!id) id = items.length ? items[0].id : "profile";
  document.body.classList.remove("mh-nav-open");
  const hidden = HIDDEN_ROUTES[id];
  renderMenu(hidden ? hidden.menu : id);
  // 2.1.0: the "?" button opens this screen's section of the system guide
  const help = document.getElementById("mh-help");
  if (help) help.href = `#/guide${HELP[id] ? `?s=${HELP[id]}` : ""}`;
  if (currentPage && currentPage.destroy) currentPage.destroy();
  // Each navigation renders into a fresh container, so a slow page that finishes after the user has
  // already moved on writes into a detached element instead of overwriting the new page.
  const el = document.createElement("div");
  el.className = "mh-page";
  el.innerHTML = `<div class="mh-loading" role="status">${t("جار التحميل...")}</div>`;
  view().replaceChildren(el);

  const item = MENU.find((m) => m.id === id) || hidden;
  let page;
  if (id === "profile") page = profile;
  else if (!item || !ctx.has(...item.perms)) {
    el.innerHTML = `<div class="mh-card mh-placeholder"><div class="mh-ph-icon"><i data-lucide="lock"></i></div>
      <h1 class="h4">${t("لا تتوفر صلاحية الوصول")}</h1><p class="text-muted">${t("ليست لديك صلاحية للاطلاع على هذه الصفحة.")}</p></div>`;
    icons(el);
    return;
  } else page = PAGES[id];

  currentPage = page;
  try {
    await page.render(el, { ctx, item, params });
  } catch (e) {
    if (e.status === 401) return;
    el.innerHTML = `<div class="alert alert-danger">${esc(e.message || t("تعذر تحميل الصفحة."))}</div>`;
  }
  icons(el);
  view().focus({ preventScroll: true });
}

// ---------- Notifications ----------
async function loadNotifications() {
  try {
    const data = await api("/notifications", { query: { limit: 10 } });
    const badge = document.getElementById("mh-notif-count");
    badge.textContent = data.unread_count > 99 ? "99+" : String(data.unread_count);
    badge.classList.toggle("mh-hidden", data.unread_count === 0);
    const menu = document.getElementById("mh-notif-menu");
    menu.innerHTML = `
      <div class="d-flex justify-content-between align-items-center px-3 py-2 border-bottom">
        <strong>${t("الإشعارات")}</strong>
        ${data.unread_count ? `<button type="button" class="btn btn-link btn-sm p-0" id="mh-notif-all">${t("تحديد الكل كمقروء")}</button>` : ""}
      </div>
      ${data.items.length ? data.items.map((n) => `
        <a href="${esc(n.link && n.link.startsWith("#/") ? n.link : "#")}" class="mh-notif-item ${n.is_read ? "" : "unread"}" data-id="${esc(n.id)}" data-read="${n.is_read}">
          <div class="fw-semibold small">${esc(t(n.title))}</div>
          ${n.body ? `<div class="small">${esc(t(n.body))}</div>` : ""}
          <small>${fmtDateTime(n.created_at)}</small>
        </a>`).join("") : `<div class="mh-empty py-4 small">${t("لا توجد إشعارات.")}</div>`}`;
    menu.querySelectorAll(".mh-notif-item").forEach((a) => a.addEventListener("click", async () => {
      if (a.dataset.read === "false") {
        await api(`/notifications/${a.dataset.id}/read`, { method: "POST" }).catch(() => {});
        loadNotifications();
      }
    }));
    const all = menu.querySelector("#mh-notif-all");
    if (all) all.addEventListener("click", async () => {
      await api("/notifications/read-all", { method: "POST" });
      loadNotifications();
    });
  } catch { /* handled by api() */ }
}

// ---------- Language ----------
function setupLanguageSwitch() {
  const btn = document.getElementById("mh-lang");
  if (!btn) return;
  btn.textContent = IS_EN ? "عربي" : "English";
  btn.setAttribute("lang", IS_EN ? "ar" : "en");
  btn.title = IS_EN ? "التبديل إلى العربية" : "Switch to English";
  btn.addEventListener("click", async () => {
    const next = IS_EN ? "ar" : "en";
    btn.disabled = true;
    try {
      await api("/auth/language", { method: "PUT", body: { language: next } });
      setLang(next);
      location.reload();
    } catch (e) {
      btn.disabled = false;
      toast(e.message, "error");
    }
  });
}

// ---------- Sidebar ----------
function setupSidebar() {
  if (localStorage.getItem("mh-sidebar") === "collapsed") document.body.classList.add("mh-collapsed");
  document.getElementById("mh-back").addEventListener("click", () => {
    if (NAV.length > 1) history.back();
    else location.hash = location.hash.startsWith("#/dashboard") ? "#/scenarios" : "#/dashboard";
  });
  document.getElementById("mh-toggle").addEventListener("click", () => {
    if (window.matchMedia("(max-width: 991.98px)").matches) {
      document.body.classList.toggle("mh-nav-open");
    } else {
      document.body.classList.toggle("mh-collapsed");
      localStorage.setItem("mh-sidebar", document.body.classList.contains("mh-collapsed") ? "collapsed" : "open");
    }
  });
  document.getElementById("mh-backdrop").addEventListener("click", () => document.body.classList.remove("mh-nav-open"));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") document.body.classList.remove("mh-nav-open"); });
}

export async function refreshMe() {
  ctx.me = await api("/auth/me");
  setCsrfToken(ctx.me.csrf_token);
  renderUser(ctx.me);
  return ctx.me;
}

async function start() {
  try {
    await refreshMe();
  } catch {
    return; // api() already redirected to the login page
  }
  if ((ctx.me.preferred_language || "ar") !== LANG) { // the user's saved language wins (e.g. another browser)
    setLang(ctx.me.preferred_language);
    location.reload();
    return;
  }
  setupLanguageSwitch();
  ctx.settings = await api("/public-settings").catch(() => ({}));
  applyIdentity(ctx.settings);
  const theme = await loadTheme();
  if (theme) {
    applyMenuLabels(theme.menu_labels);
    document.getElementById("mh-demo-flag").classList.toggle("mh-hidden", !theme.demo_mode);
  }
  setupSidebar();
  document.getElementById("mh-logout").addEventListener("click", async () => {
    try { await api("/auth/logout", { method: "POST" }); } catch { /* ignore */ }
    location.replace("login.html?reason=logout");
  });
  icons();
  window.addEventListener("hashchange", onHashChange);
  await route();
  if (!ctx.me.must_change_password) {
    loadNotifications();
    setInterval(loadNotifications, 60000);
  }
}

window.addEventListener("unhandledrejection", (ev) => {
  if (ev.reason && ev.reason.status && ev.reason.status !== 401) toast(ev.reason.message, "error");
});

start();
