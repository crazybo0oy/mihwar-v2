// MIHWAR application shell: session, menu, router, notifications.
import { api, setCsrfToken } from "./api.js";
import { CURRENT_PHASE, MENU, applyMenuLabels } from "./menu.js";
import { loadTheme } from "./theme.js";
import { esc, fmtDateTime, icons, toast } from "./ui.js";

import * as dashboard from "../../pages/dashboard.js";
import * as users from "../../pages/users.js";
import * as audit from "../../pages/audit.js";
import * as profile from "../../pages/profile.js";
import * as placeholder from "../../pages/placeholder.js";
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
import * as settings from "../../pages/settings.js";

const PAGES = { dashboard, users, audit, profile, scenarios, "scenario-new": scenarioNew, scenario, documents, reference, assignments, review,
  evaluation, improvements, kpis, reports, settings };
// Routes reachable by link but not listed in the menu.
const HIDDEN_ROUTES = { scenario: { id: "scenario", perms: ["scenarios.view_all", "scenarios.view_assigned"], phase: 2, menu: "scenarios" } };

export const ctx = {
  me: null,
  settings: {},
  has(...codes) { return codes.some((c) => this.me && this.me.permissions.includes(c)); },
};

const view = () => document.getElementById("mh-view");

function applyIdentity(s) {
  const name = s.system_name_ar || "محور";
  const sub = s.system_subtitle || "";
  document.getElementById("mh-system-name").textContent = name;
  document.getElementById("mh-system-subtitle").textContent = sub;
  document.getElementById("mh-top-title").innerHTML = `${esc(name)} <small>– ${esc(sub)}</small>`;
  document.getElementById("mh-footer").textContent = `${name} – ${sub} | ${s.organization_name || ""}`;
  document.title = `${name} – ${sub}`;
}

function renderUser(me) {
  document.getElementById("mh-user-name").textContent = me.full_name;
  document.getElementById("mh-user-role").textContent = me.roles.map((r) => r.name_ar).join("، ") || "بدون دور";
  document.getElementById("mh-avatar").textContent = (me.full_name || "?").trim().charAt(0);
  document.getElementById("mh-sidebar-foot").textContent = me.last_login_at ? "آخر دخول: " + fmtDateTime(me.last_login_at) : "";
}

function visibleMenu() {
  if (ctx.me.must_change_password) return [];
  return MENU.filter((m) => ctx.has(...m.perms));
}

function renderMenu(active) {
  const nav = document.getElementById("mh-nav");
  const items = visibleMenu();
  nav.innerHTML = items.map((m) => `
    <li><a href="#/${m.id}" data-id="${m.id}" class="${m.id === active ? "active" : ""}" ${m.id === active ? 'aria-current="page"' : ""} title="${esc(m.label)}">
      <i data-lucide="${m.icon}"></i><span>${esc(m.label)}</span>
      ${m.phase > CURRENT_PHASE ? `<em class="badge-phase" title="قيد التطوير – المرحلة ${m.phase}">قريبا</em>` : ""}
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
const LEAVE_MSG = "لديك تعديلات غير محفوظة. هل تريد مغادرة الصفحة دون حفظ؟";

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

async function route() {
  lastHash = location.hash;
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
  if (currentPage && currentPage.destroy) currentPage.destroy();
  // Each navigation renders into a fresh container, so a slow page that finishes after the user has
  // already moved on writes into a detached element instead of overwriting the new page.
  const el = document.createElement("div");
  el.className = "mh-page";
  el.innerHTML = '<div class="mh-loading" role="status">جار التحميل...</div>';
  view().replaceChildren(el);

  const item = MENU.find((m) => m.id === id) || hidden;
  let page;
  if (id === "profile") page = profile;
  else if (!item || !ctx.has(...item.perms)) {
    el.innerHTML = `<div class="mh-card mh-placeholder"><div class="mh-ph-icon"><i data-lucide="lock"></i></div>
      <h1 class="h4">لا تتوفر صلاحية الوصول</h1><p class="text-muted">ليست لديك صلاحية للاطلاع على هذه الصفحة.</p></div>`;
    icons(el);
    return;
  } else if (item.phase > CURRENT_PHASE) page = placeholder;
  else page = PAGES[id];

  currentPage = page;
  try {
    await page.render(el, { ctx, item, params });
  } catch (e) {
    if (e.status === 401) return;
    el.innerHTML = `<div class="alert alert-danger">${esc(e.message || "تعذر تحميل الصفحة.")}</div>`;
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
        <strong>الإشعارات</strong>
        ${data.unread_count ? '<button type="button" class="btn btn-link btn-sm p-0" id="mh-notif-all">تحديد الكل كمقروء</button>' : ""}
      </div>
      ${data.items.length ? data.items.map((n) => `
        <a href="${esc(n.link && n.link.startsWith("#/") ? n.link : "#")}" class="mh-notif-item ${n.is_read ? "" : "unread"}" data-id="${esc(n.id)}" data-read="${n.is_read}">
          <div class="fw-semibold small">${esc(n.title)}</div>
          ${n.body ? `<div class="small">${esc(n.body)}</div>` : ""}
          <small>${fmtDateTime(n.created_at)}</small>
        </a>`).join("") : '<div class="mh-empty py-4 small">لا توجد إشعارات.</div>'}`;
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

// ---------- Sidebar ----------
function setupSidebar() {
  if (localStorage.getItem("mh-sidebar") === "collapsed") document.body.classList.add("mh-collapsed");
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
