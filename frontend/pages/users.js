import { t, tn } from "../assets/js/i18n.js";
import { api, validationMessage } from "../assets/js/api.js";
import {
  closeModal, confirmDialog, debounce, emptyState, esc, fmtDateTime, guardModalForm, icons, openModal, pager, setBusy, toast,
} from "../assets/js/ui.js";

const MODULE_NAMES = {
  dashboard: t("لوحة المعلومات"), scenarios: t("السيناريوهات"), assignments: t("التكليفات"), workflow: t("المراجعة والاعتماد"),
  evaluations: t("التقييم"), improvements: t("فرص التحسين"), requests: t("طلبات التصميم"), development: t("التطوير"), kpis: t("مؤشرات الأداء"), reports: t("التقارير"), documents: t("الوثائق"),
  users: t("المستخدمون والصلاحيات"), reference: t("البيانات المرجعية"), settings: t("الإعدادات"), data: t("الاستيراد والتصدير"), audit: t("التدقيق"),
};

const state = { page: 1, pageSize: 20, search: "", role: "", status: "current", tab: "users" };
let roles = [];
let permissions = [];
let departments = [];
let c;

export async function render(el, { ctx, params }) {
  c = ctx;
  state.tab = params.get("tab") === "roles" ? "roles" : "users";
  [roles, permissions, departments] = await Promise.all([api("/roles"), api("/permissions"), api("/departments")]);
  const canManage = ctx.has("users.manage");
  el.innerHTML = `
    <div class="mh-page-head">
      <div><h1>${t("المستخدمون والصلاحيات")}</h1><p>${t("إدارة حسابات المستخدمين وأدوارهم وصلاحيات كل دور.")}</p></div>
      ${canManage ? `<button class="btn btn-gold" id="u-add" type="button"><i data-lucide="user-plus"></i> ${t("إضافة مستخدم")}</button>` : ""}
    </div>
    <ul class="nav nav-tabs mb-3" role="tablist">
      <li class="nav-item"><a class="nav-link ${state.tab === "users" ? "active" : ""}" href="#/users" ${state.tab === "users" ? 'aria-current="page"' : ""}>${t("المستخدمون")}</a></li>
      <li class="nav-item"><a class="nav-link ${state.tab === "roles" ? "active" : ""}" href="#/users?tab=roles" ${state.tab === "roles" ? 'aria-current="page"' : ""}>${t("الأدوار والصلاحيات")}</a></li>
    </ul>
    <div id="u-body"></div>`;
  const add = el.querySelector("#u-add");
  if (add) add.addEventListener("click", () => userForm(null));
  if (state.tab === "roles") renderRoles(el.querySelector("#u-body"));
  else renderUsersTab(el.querySelector("#u-body"));
}

// ---------------- Users tab ----------------
function renderUsersTab(body) {
  body.innerHTML = `
    <div class="mh-card">
      <div class="mh-card-head">
        <div class="mh-toolbar w-100">
          <input type="search" class="form-control" id="u-search" placeholder="${t("بحث بالاسم أو اسم المستخدم أو البريد")}" aria-label="${t("بحث")}" value="${esc(state.search)}">
          <select class="form-select" id="u-role" aria-label="${t("تصفية حسب الدور")}">
            <option value="">${t("جميع الأدوار")}</option>
            ${roles.filter((r) => !isPersonal(r)).map((r) => `<option value="${esc(r.code)}" ${state.role === r.code ? "selected" : ""}>${esc(tn(r))}</option>`).join("")}
          </select>
          <select class="form-select" id="u-status" aria-label="${t("تصفية حسب الحالة")}">
            ${[["current", t("الحسابات الحالية")], ["active", t("الفعالة")], ["inactive", t("المعطلة")], ["archived", t("المؤرشفة")], ["all", t("الكل")]]
              .map(([v, l]) => `<option value="${v}" ${state.status === v ? "selected" : ""}>${l}</option>`).join("")}
          </select>
        </div>
      </div>
      <div class="table-responsive"><table class="table mh-table" aria-label="${t("قائمة المستخدمين")}">
        <thead><tr><th>${t("الاسم")}</th><th>${t("اسم المستخدم")}</th><th>${t("الأدوار")}</th><th>${t("الجهة")}</th><th>${t("الحالة")}</th><th>${t("آخر دخول")}</th><th class="text-end">${t("الإجراءات")}</th></tr></thead>
        <tbody id="u-rows"><tr><td colspan="7" class="mh-loading">${t("جار التحميل...")}</td></tr></tbody>
      </table></div>
      <div id="u-pager"></div>
    </div>`;
  const reload = () => { state.page = 1; loadUsers(); };
  body.querySelector("#u-search").addEventListener("input", debounce((e) => { state.search = e.target.value.trim(); reload(); }));
  body.querySelector("#u-role").addEventListener("change", (e) => { state.role = e.target.value; reload(); });
  body.querySelector("#u-status").addEventListener("change", (e) => { state.status = e.target.value; reload(); });
  loadUsers();
}

function statusBadge(u) {
  if (u.archived_at) return `<span class="mh-badge off">${t("مؤرشف")}</span>`;
  if (u.locked_until && new Date(u.locked_until) > new Date()) return `<span class="mh-badge danger">${t("مقفل مؤقتا")}</span>`;
  if (!u.is_active) return `<span class="mh-badge warn">${t("معطل")}</span>`;
  return `<span class="mh-badge ok">${t("فعال")}</span>`;
}

async function loadUsers() {
  const rows = document.getElementById("u-rows");
  if (!rows) return;
  const data = await api("/users", { query: { search: state.search, role: state.role, status: state.status, page: state.page, page_size: state.pageSize } });
  const canManage = c.has("users.manage");
  rows.innerHTML = data.items.length ? data.items.map((u) => `
    <tr data-id="${esc(u.id)}">
      <td><div class="fw-semibold">${esc(u.full_name)} ${u.is_demo ? `<span class="mh-badge demo">${t("تجريبي")}</span>` : ""}</div>
        <div class="small text-muted">${esc(u.job_title || "")}</div></td>
      <td dir="ltr" class="text-end">${esc(u.username)}</td>
      <td>${u.roles.map((r) => `<span class="mh-badge role">${esc(isPersonal(r) ? t("صلاحيات خاصة") : tn(r))}</span>`).join("") || `<span class="text-muted small">${t("بدون دور")}</span>`}</td>
      <td>${esc(u.department_name || "—")}</td>
      <td>${statusBadge(u)} ${u.must_change_password ? `<span class="mh-badge warn" title="${t("يجب تغيير كلمة المرور")}">${t("كلمة مرور مؤقتة")}</span>` : ""}</td>
      <td class="small">${fmtDateTime(u.last_login_at)}</td>
      <td class="text-end">${canManage ? actionsMenu(u) : ""}</td>
    </tr>`).join("") : `<tr><td colspan="7">${emptyState(t("لا يوجد مستخدمون مطابقون."), "users")}</td></tr>`;
  icons(rows);
  const pg = document.getElementById("u-pager");
  pg.innerHTML = "";
  pg.appendChild(pager({ total: data.total, page: data.page, pageSize: data.page_size, onPage: (p) => { state.page = p; loadUsers(); } }));
  const byId = Object.fromEntries(data.items.map((u) => [u.id, u]));
  rows.querySelectorAll("[data-act]").forEach((b) => b.addEventListener("click", () => onAction(b.dataset.act, byId[b.closest("tr").dataset.id])));
}

function actionsMenu(u) {
  const self = u.id === c.me.id;
  const locked = u.locked_until && new Date(u.locked_until) > new Date();
  const items = u.archived_at
    ? [["restore", "rotate-ccw", t("استعادة الحساب")]]
    : [["edit", "pencil", t("تعديل")],
       ...(c.has("roles.manage") && !self && !u.roles.some((r) => r.code === "admin") ? [["perms", "shield-check", t("الشاشات والصلاحيات")]] : []),
       ["reset", "key-round", t("تعيين كلمة مرور مؤقتة")],
       ...(locked ? [["unlock", "lock-open", t("إلغاء قفل الدخول")]] : []),
       ...(!self ? [["archive", "archive", t("أرشفة")]] : [])];
  return `<div class="dropdown"><button class="btn btn-sm btn-outline-primary" type="button" data-bs-toggle="dropdown" aria-expanded="false" aria-label="${t("إجراءات")} ${esc(u.full_name)}">
      <i data-lucide="ellipsis"></i></button>
    <ul class="dropdown-menu dropdown-menu-start">${items.map(([a, i, l]) =>
      `<li><button class="dropdown-item ${a === "archive" ? "text-danger" : ""}" type="button" data-act="${a}"><i data-lucide="${i}"></i> ${l}</button></li>`).join("")}</ul></div>`;
}

async function onAction(act, u) {
  try {
    if (act === "edit") return userForm(u);
    if (act === "reset") return resetForm(u);
    if (act === "perms") return permsForm(u);
    if (act === "unlock") {
      await api(`/users/${u.id}/unlock`, { method: "POST" });
      toast(t("تم إلغاء قفل الحساب."));
    }
    if (act === "archive") {
      const ok = await confirmDialog({ title: t("أرشفة المستخدم"), message: `${t("سيتم إيقاف حساب «")}${u.full_name}${t("» وإنهاء جلساته مع الاحتفاظ بسجله التاريخي. هل تريد المتابعة؟")}`, confirmText: t("أرشفة"), danger: true });
      if (!ok) return;
      await api(`/users/${u.id}/archive`, { method: "POST", body: { version: u.version } });
      toast(t("تمت أرشفة المستخدم."));
    }
    if (act === "restore") {
      await api(`/users/${u.id}/restore`, { method: "POST", body: { version: u.version } });
      toast(t("تمت استعادة المستخدم."));
    }
    loadUsers();
  } catch (e) {
    toast(e.message, "error");
    if (e.status === 409) loadUsers();
  }
}

function deptOptions(selected) {
  const levels = { sector: t("قطاع"), department: t("إدارة"), section: t("قسم") };
  return `<option value="">${t("— غير محدد —")}</option>` + departments.map((d) =>
    `<option value="${esc(d.id)}" ${selected === d.id ? "selected" : ""}>${esc(tn(d))} (${levels[d.level_code] || ""})</option>`).join("");
}

function userForm(u) {
  const isNew = !u;
  const userRoles = new Set((u ? u.roles : []).map((r) => r.code));
  const canGrantAdmin = c.has("roles.manage");
  const content = openModal({
    title: isNew ? t("إضافة مستخدم") : t("تعديل بيانات المستخدم"),
    size: "lg",
    body: `<form id="uf" novalidate><div class="row g-3">
      <div class="col-md-6"><label class="form-label mh-required" for="uf-name">${t("الاسم الكامل")}</label>
        <input class="form-control" id="uf-name" name="full_name" required maxlength="150" value="${esc(u?.full_name || "")}"></div>
      <div class="col-md-6"><label class="form-label ${isNew ? "mh-required" : ""}" for="uf-username">${t("اسم المستخدم")}</label>
        <input class="form-control" id="uf-username" name="username" dir="ltr" maxlength="60" ${isNew ? "required" : "disabled"} value="${esc(u?.username || "")}">
        ${isNew ? `<div class="form-text">${t("أحرف إنجليزية صغيرة وأرقام و . _ - (3 أحرف على الأقل).")}</div>` : ""}</div>
      <div class="col-md-6"><label class="form-label" for="uf-email">${t("البريد الإلكتروني")}</label>
        <input class="form-control" id="uf-email" name="email" type="email" dir="ltr" maxlength="150" value="${esc(u?.email || "")}"></div>
      <div class="col-md-6"><label class="form-label" for="uf-phone">${t("الهاتف")}</label>
        <input class="form-control" id="uf-phone" name="phone" dir="ltr" maxlength="30" value="${esc(u?.phone || "")}"></div>
      <div class="col-md-6"><label class="form-label" for="uf-title">${t("المسمى الوظيفي")}</label>
        <input class="form-control" id="uf-title" name="job_title" maxlength="150" value="${esc(u?.job_title || "")}"></div>
      <div class="col-md-6"><label class="form-label" for="uf-dept">${t("الجهة التنظيمية")}</label>
        <select class="form-select" id="uf-dept" name="department_id">${deptOptions(u?.department_id)}</select>
        ${departments.length ? "" : `<div class="form-text">${t("تضاف الجهات من وحدة البيانات المرجعية (المرحلة الثانية).")}</div>`}</div>
      ${isNew ? `<div class="col-md-6"><label class="form-label mh-required" for="uf-pw">${t("كلمة المرور المؤقتة")}</label>
        <input class="form-control" id="uf-pw" name="password" type="password" dir="ltr" autocomplete="new-password" required>
        <div class="form-text">${t("10 أحرف على الأقل وتتضمن حرفا ورقما.")}</div></div>
        <div class="col-md-6 d-flex align-items-end"><div class="form-check form-switch">
          <input class="form-check-input" type="checkbox" role="switch" id="uf-must" name="must_change_password" checked>
          <label class="form-check-label" for="uf-must">${t("إلزام المستخدم بتغيير كلمة المرور عند أول دخول")}</label></div></div>` : ""}
      <div class="col-12"><fieldset><legend class="form-label fs-6">${t("الأدوار")}</legend><div class="row g-2">
        ${roles.filter((r) => !isPersonal(r) || userRoles.has(r.code)).map((r) => `<div class="col-md-4"><div class="form-check">
          <input class="form-check-input" type="checkbox" name="roles" value="${esc(r.code)}" id="uf-r-${esc(r.code)}" ${userRoles.has(r.code) ? "checked" : ""}
            ${r.code === "admin" && !canGrantAdmin ? "disabled" : ""}>
          <label class="form-check-label" for="uf-r-${esc(r.code)}">${esc(tn(r))}</label></div></div>`).join("")}
      </div></fieldset></div>
      <div class="col-12"><div class="form-check form-switch">
        <input class="form-check-input" type="checkbox" role="switch" id="uf-active" name="is_active" ${!u || u.is_active ? "checked" : ""}>
        <label class="form-check-label" for="uf-active">${t("الحساب فعال")}</label></div></div>
      <div class="col-12"><div id="uf-error" class="alert alert-danger d-none mb-0" role="alert"></div></div>
    </div></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${t("إلغاء")}</button>
             <button type="submit" form="uf" class="btn btn-primary" id="uf-save"><i data-lucide="save"></i> ${t("حفظ")}</button>`,
  });
  const form = content.querySelector("#uf");
  const guard = guardModalForm(form);
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const err = content.querySelector("#uf-error");
    err.classList.add("d-none");
    const body = {
      full_name: form.full_name.value.trim(),
      email: form.email.value.trim() || null,
      phone: form.phone.value.trim() || null,
      job_title: form.job_title.value.trim() || null,
      department_id: form.department_id.value || null,
      is_active: form.is_active.checked,
      role_codes: [...form.querySelectorAll('input[name="roles"]:checked')].map((i) => i.value),
    };
    if (!body.full_name || (isNew && (!form.username.value.trim() || !form.password.value))) {
      err.textContent = t("يرجى تعبئة الحقول الإلزامية المعلمة بعلامة *.");
      err.classList.remove("d-none");
      return;
    }
    const btn = content.querySelector("#uf-save");
    setBusy(btn, true);
    try {
      if (isNew) {
        await api("/users", { method: "POST", body: { ...body, username: form.username.value.trim(), password: form.password.value, must_change_password: form.must_change_password.checked } });
        toast(t("تمت إضافة المستخدم."));
      } else {
        await api(`/users/${u.id}`, { method: "PUT", body: { ...body, version: u.version } });
        toast(t("تم حفظ التعديلات."));
      }
      guard.reset();
      closeModal();
      loadUsers();
    } catch (e) {
      err.textContent = validationMessage(e);
      err.classList.remove("d-none");
    } finally {
      setBusy(btn, false);
    }
  });
}

function resetForm(u) {
  const content = openModal({
    title: t("تعيين كلمة مرور مؤقتة"),
    body: `<form id="rf" novalidate>
      <p class="small text-muted">${t("سيتم إنهاء جميع جلسات «")}${esc(u.full_name)}${t("» الحالية وإلغاء قفل حسابه.")}</p>
      <div class="mb-3"><label class="form-label mh-required" for="rf-pw">${t("كلمة المرور المؤقتة")}</label>
        <input class="form-control" type="password" id="rf-pw" name="new_password" dir="ltr" autocomplete="new-password" required></div>
      <div class="form-check form-switch mb-2"><input class="form-check-input" type="checkbox" role="switch" id="rf-must" name="must" checked>
        <label class="form-check-label" for="rf-must">${t("إلزام المستخدم بتغييرها عند الدخول")}</label></div>
      <div id="rf-error" class="alert alert-danger d-none mb-0" role="alert"></div></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${t("إلغاء")}</button>
             <button type="submit" form="rf" class="btn btn-primary" id="rf-save">${t("تعيين")}</button>`,
  });
  const form = content.querySelector("#rf");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = content.querySelector("#rf-save");
    const err = content.querySelector("#rf-error");
    setBusy(btn, true);
    try {
      await api(`/users/${u.id}/reset-password`, { method: "POST", body: { new_password: form.new_password.value, must_change_password: form.must.checked } });
      toast(t("تم تعيين كلمة المرور المؤقتة."));
      closeModal();
      loadUsers();
    } catch (e) {
      err.textContent = validationMessage(e);
      err.classList.remove("d-none");
    } finally {
      setBusy(btn, false);
    }
  });
}

// ---------------- 2.1.0: screens and actions of one user ----------------
const isPersonal = (r) => r.code.startsWith("u-");
const COLS = [["view", t("عرض")], ["edit", t("إدخال وتعديل")], ["approve", t("اعتماد")], ["delete", t("حذف وأرشفة")], ["export", t("تصدير")]];
// screen -> column -> permission codes (a tick grants them all)
const SCREENS = [
  [t("لوحة المعلومات"), { view: ["dashboard.view"] }],
  [t("سجل السيناريوهات"), { view: ["scenarios.view_all", "documents.view"],
    edit: ["scenarios.create", "scenarios.edit", "scenarios.edit_technical", "scenarios.edit_admin_training", "documents.upload", "workflow.submit"],
    approve: ["workflow.review", "workflow.return", "workflow.approve", "workflow.reopen"], delete: ["scenarios.archive"] }],
  [t("السيناريوهات المكلف بها فقط"), { view: ["scenarios.view_assigned", "assignments.view_own"] }],
  [t("الطلبات والدراسة"), { edit: ["requests.study"], approve: ["requests.approve"] }],
  [t("التطوير ووثيقة SRS"), { edit: ["development.manage", "phases.test", "acceptance.record", "srs.edit"], approve: ["srs.approve"] }],
  [t("التقييم"), { edit: ["evaluations.manage", "evaluations.criteria"] }],
  [t("طلبات التعديل والتحسين"), { edit: ["changes.manage", "improvements.manage"], approve: ["changes.approve"] }],
  [t("التكليفات"), { edit: ["assignments.manage"] }],
  [t("مؤشرات الأداء"), { view: ["kpis.view"], edit: ["kpis.manage"] }],
  [t("التقارير"), { view: ["reports.view"], export: ["reports.export"] }],
  [t("المستخدمون والصلاحيات"), { view: ["users.view"], edit: ["users.manage", "roles.manage"] }],
  [t("البيانات المرجعية"), { edit: ["reference.manage"] }],
  [t("الإعدادات"), { edit: ["settings.manage", "demo.manage", "backups.manage"] }],
  [t("الاستيراد والتصدير"), { edit: ["data.import"], export: ["data.export"] }],
  [t("سجل التدقيق"), { view: ["audit.view"] }],
];

function permsForm(u) {
  const current = new Set(u.roles.flatMap((r) => (roles.find((x) => x.code === r.code) || { permissions: [] }).permissions));
  const ready = roles.filter((r) => !isPersonal(r) && r.code !== "admin");
  const cell = (i, k, codes, have) => codes
    ? `<td class="text-center"><input class="form-check-input" type="checkbox" data-cell="${i}:${k}" aria-label="${esc(SCREENS[i][0])} – ${esc(COLS.find((x) => x[0] === k)[1])}"
        ${codes.every((x) => have.has(x)) ? "checked" : ""}></td>`
    : `<td class="text-center text-muted">—</td>`;
  const table = (have) => `<table class="table mh-table table-sm align-middle mb-0"><thead><tr><th>${t("الشاشة")}</th>
      ${COLS.map(([, l]) => `<th class="text-center">${esc(l)}</th>`).join("")}</tr></thead>
      <tbody>${SCREENS.map(([name, cols], i) => `<tr><td>${esc(name)}</td>${COLS.map(([k]) => cell(i, k, cols[k], have)).join("")}</tr>`).join("")}</tbody></table>`;
  const content = openModal({
    title: `${t("الشاشات والصلاحيات")}: ${u.full_name}`, size: "lg",
    body: `<div class="row g-2 align-items-end mb-2"><div class="col-md-7"><label class="form-label" for="pf-base">${t("ابدأ من دور جاهز (اختياري)")}</label>
        <select class="form-select" id="pf-base"><option value="">${t("— الصلاحيات الحالية —")}</option>
        ${ready.map((r) => `<option value="${esc(r.code)}">${esc(tn(r))}</option>`).join("")}</select></div>
        <div class="col-md-5 small text-muted">${t("اختر دورًا لتعبئة الجدول، ثم أضف أو احذف ما تريد بعلامة صح.")}</div></div>
      <div class="table-responsive" id="pf-table">${table(current)}</div>
      <div class="small text-muted mt-2">${t("الشاشة التي لا تعليم عليها لا تظهر للمستخدم. الحفظ يجعل هذه صلاحياته وحده، ولا يغير صلاحيات الأدوار الجاهزة.")}</div>
      <div id="pf-error" class="alert alert-danger d-none mt-2 mb-0" role="alert"></div>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${t("إلغاء")}</button>
      <button type="button" class="btn btn-primary" id="pf-save"><i data-lucide="save"></i> ${t("حفظ")}</button>`,
  });
  content.querySelector("#pf-base").addEventListener("change", (e) => {
    const r = roles.find((x) => x.code === e.target.value);
    content.querySelector("#pf-table").innerHTML = table(new Set(r ? r.permissions : current));
  });
  content.querySelector("#pf-save").addEventListener("click", async (ev) => {
    const codes = new Set();
    content.querySelectorAll("[data-cell]:checked").forEach((x) => {
      const [i, k] = x.dataset.cell.split(":");
      SCREENS[Number(i)][1][k].forEach((p) => codes.add(p));
    });
    const btn = ev.currentTarget;
    setBusy(btn, true);
    try {
      await api(`/users/${u.id}/permissions`, { method: "PUT", body: { permissions: [...codes], version: u.version } });
      roles = await api("/roles");
      toast(t("تم حفظ صلاحيات المستخدم."));
      closeModal();
      loadUsers();
    } catch (e) {
      const err = content.querySelector("#pf-error");
      err.textContent = validationMessage(e);
      err.classList.remove("d-none");
    } finally { setBusy(btn, false); }
  });
}

// ---------------- Roles tab ----------------
function renderRoles(body) {
  const canEdit = c.has("roles.manage");
  const modules = [...new Set(permissions.map((p) => p.module))];
  body.innerHTML = `<div class="row g-3">${roles.filter((r) => !isPersonal(r)).map((r) => `
    <div class="col-xl-6"><div class="mh-card h-100" data-role="${esc(r.code)}">
      <div class="mh-card-head"><div><h2>${esc(tn(r))}</h2><div class="small text-muted">${esc(r.description || "")}</div></div>
        <span class="mh-badge role">${r.user_count} ${t("مستخدم")}</span></div>
      <div class="mh-card-body">
        ${!r.editable ? `<div class="alert alert-light border small py-2">${t("صلاحيات مدير النظام ثابتة وتشمل جميع الصلاحيات.")}</div>` : ""}
        <form class="role-form">
        ${modules.map((m) => {
          const perms = permissions.filter((p) => p.module === m);
          return `<div class="mh-perm-group"><h3>${esc(MODULE_NAMES[m] || m)}</h3>${perms.map((p) => `
            <div class="form-check"><input class="form-check-input" type="checkbox" value="${esc(p.code)}" id="p-${esc(r.code)}-${esc(p.code)}"
              ${r.permissions.includes(p.code) ? "checked" : ""} ${!canEdit || !r.editable ? "disabled" : ""}>
              <label class="form-check-label small" for="p-${esc(r.code)}-${esc(p.code)}">${esc(tn(p))}</label></div>`).join("")}</div>`;
        }).join("")}
        ${canEdit && r.editable ? `<button type="submit" class="btn btn-primary btn-sm mt-2"><i data-lucide="save"></i> ${t("حفظ صلاحيات الدور")}</button>` : ""}
        </form>
      </div></div></div>`).join("")}</div>`;
  icons(body);
  body.querySelectorAll(".role-form").forEach((form) => form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const code = form.closest("[data-role]").dataset.role;
    const role = roles.find((x) => x.code === code);
    const btn = form.querySelector('button[type="submit"]');
    setBusy(btn, true);
    try {
      const updated = await api(`/roles/${code}/permissions`, { method: "PUT", body: {
        permissions: [...form.querySelectorAll("input:checked")].map((i) => i.value), version: role.version } });
      Object.assign(role, updated);
      toast(`${t("تم حفظ صلاحيات دور «")}${tn(role)}».`);
    } catch (e) {
      toast(e.message, "error");
      if (e.status === 409) { roles = await api("/roles"); renderRoles(body); }
    } finally {
      setBusy(btn, false);
    }
  }));
}
