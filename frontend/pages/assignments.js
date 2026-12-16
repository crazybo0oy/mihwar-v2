import { t as tr, tn } from "../assets/js/i18n.js";
// Assignments: "My tasks" for every assignee, all assignments and team progress for managers.
import { api, validationMessage } from "../assets/js/api.js";
import { closeModal, emptyState, esc, guardModalForm, icons, openModal, pager, setBusy, toast } from "../assets/js/ui.js";
import { statusBadge } from "./scenarios.js";
import { ASSIGN_STATUS, PRIORITY, SECTION_LABELS, assignmentModal, badge, dueText, progressBar } from "./workflow-common.js";

let C = null;
const all = { view: "open", q: "", page: 1, page_size: 20 };
const mineState = { view: "open" };

export async function render(el, { ctx, params }) {
  C = ctx;
  const manage = ctx.has("assignments.manage");
  const own = ctx.has("assignments.view_own") || manage;
  const tabs = [own && ["mine", tr("مهامي")], manage && ["all", tr("جميع التكليفات")], manage && ["team", tr("متابعة إنجاز الموظفين")]].filter(Boolean);
  const tab = tabs.some(([k]) => k === params.get("tab")) ? params.get("tab") : tabs[0][0];
  el.innerHTML = `
    <div class="mh-page-head"><div><h1>${tr("التكليفات والمهام")}</h1><p>${tr("توزيع مهام جمع البيانات على الموظفين ومتابعة إنجازها. نسبة الإنجاز تحسب آليا من اكتمال الأقسام المكلف بها.")}</p></div>
      ${manage ? `<button type="button" class="btn btn-gold" id="as-new"><i data-lucide="list-plus"></i> ${tr("توزيع تكليف")}</button>` : ""}</div>
    <ul class="nav nav-tabs mh-tabs mb-3" role="tablist">${tabs.map(([k, l]) => `<li class="nav-item"><a class="nav-link ${k === tab ? "active" : ""}" href="#/assignments?tab=${k}" role="tab" ${k === tab ? 'aria-current="page"' : ""}>${l}</a></li>`).join("")}</ul>
    <div id="as-body"></div>`;
  icons(el);
  const nb = el.querySelector("#as-new");
  if (nb) nb.addEventListener("click", () => assignmentModal({ onSaved: () => load(tab) }));
  await load(tab);
}

async function load(tab) {
  if (tab === "mine") return renderMine();
  if (tab === "all") return renderAll();
  return renderTeam();
}

function rowsHtml(items, { mine }) {
  return items.map((a, i) => `<tr class="${a.overdue ? "mh-row-overdue" : ""}">
    <td dir="ltr" class="text-end small text-nowrap">${esc(a.assignment_no)}</td>
    <td><a href="#/scenario?id=${esc(a.scenario_id)}">${esc(a.scenario_name)}</a><div class="small text-muted" dir="ltr">${esc(a.scenario_reference_no)}</div>
      ${a.is_demo ? `<span class="mh-badge demo">${tr("تجريبي")}</span>` : ""}</td>
    ${mine ? "" : `<td>${esc(a.assignee_name || "—")}</td>`}
    <td class="small">${a.sections.map((s) => `<span class="mh-badge role">${esc(SECTION_LABELS[s])}</span>`).join(" ")}</td>
    <td class="small">${dueText(a)}</td>
    <td>${badge(PRIORITY, a.priority)}</td>
    <td class="mh-col-progress">${progressBar(a.progress, tr("نسبة الإنجاز"))}</td>
    <td>${badge(ASSIGN_STATUS, a.status)}</td>
    <td class="text-nowrap">${mine
      ? `<a class="btn btn-sm btn-primary" href="#/scenario?id=${esc(a.scenario_id)}&tab=${esc(a.sections.find((s) => !["review", "attachments"].includes(s)) || "basic")}">${tr("فتح البطاقة")}</a>
         ${!["completed", "cancelled"].includes(a.status) ? `<button type="button" class="btn btn-sm btn-link" data-notes="${i}">${tr("ملاحظاتي")}</button>` : ""}`
      : `<button type="button" class="btn btn-sm btn-link" data-edit="${i}">${tr("تعديل")}</button>`}</td>
  </tr>${a.reviewer_notes && mine && a.status === "returned" ? `<tr class="mh-subrow"><td></td><td colspan="8" class="small"><i data-lucide="message-square-warning"></i> ${tr("ملاحظات المراجع:")} ${esc(a.reviewer_notes)}</td></tr>` : ""}`).join("");
}

async function renderMine() {
  const body = document.getElementById("as-body");
  const data = await api("/assignments/mine", { query: { view: mineState.view } });
  if (!body.isConnected) return;
  const c = data.counts;
  body.innerHTML = `
    <div class="row g-3 mb-3">
      <div class="col-sm-4"><button type="button" class="mh-stat w-100 text-start ${mineState.view === "open" ? "is-active" : ""}" data-v="open"><div class="mh-stat-icon"><i data-lucide="list-todo"></i></div><div><div class="mh-stat-value">${c.open}</div><div class="mh-stat-label">${tr("مهام قائمة")}</div></div></button></div>
      <div class="col-sm-4"><button type="button" class="mh-stat w-100 text-start is-alert ${mineState.view === "overdue" ? "is-active" : ""}" data-v="overdue"><div class="mh-stat-icon"><i data-lucide="alarm-clock"></i></div><div><div class="mh-stat-value">${c.overdue}</div><div class="mh-stat-label">${tr("مهام متأخرة")}</div></div></button></div>
      <div class="col-sm-4"><button type="button" class="mh-stat w-100 text-start ${mineState.view === "done" ? "is-active" : ""}" data-v="done"><div class="mh-stat-icon"><i data-lucide="circle-check"></i></div><div><div class="mh-stat-value">${c.done}</div><div class="mh-stat-label">${tr("مهام مكتملة")}</div></div></button></div>
    </div>
    <div class="mh-card"><div class="table-responsive"><table class="table mh-table" aria-label="${tr("مهامي")}">
      <thead><tr><th>${tr("رقم التكليف")}</th><th>${tr("السيناريو")}</th><th>${tr("الأقسام")}</th><th>${tr("الموعد المستهدف")}</th><th>${tr("الأولوية")}</th><th>${tr("الإنجاز")}</th><th>${tr("الحالة")}</th><th></th></tr></thead>
      <tbody>${data.items.length ? rowsHtml(data.items, { mine: true }) : `<tr><td colspan="8">${emptyState(tr("لا توجد مهام في هذا العرض."), "list-checks")}</td></tr>`}</tbody></table></div></div>`;
  icons(body);
  body.querySelectorAll("[data-v]").forEach((b) => b.addEventListener("click", () => { mineState.view = b.dataset.v; renderMine(); }));
  body.querySelectorAll("[data-notes]").forEach((b) => b.addEventListener("click", () => notesModal(data.items[Number(b.dataset.notes)])));
}

function notesModal(a) {
  const content = openModal({
    title: `${tr("ملاحظاتي على التكليف")} ${a.assignment_no}`,
    body: `<form id="mn-form"><label class="form-label" for="mn-notes">${tr("ملاحظات الموظف")}</label>
      <textarea class="form-control" id="mn-notes" rows="4" maxlength="5000">${esc(a.employee_notes || "")}</textarea>
      ${a.description ? `<div class="small text-muted mt-2">${tr("وصف المهمة:")} ${esc(tr(a.description))}</div>` : ""}</form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="mn-form" class="btn btn-primary" id="mn-save">${tr("حفظ")}</button>`,
  });
  const form = content.querySelector("#mn-form");
  const guard = guardModalForm(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = content.querySelector("#mn-save");
    setBusy(btn, true);
    try {
      await api(`/assignments/${a.id}/mine`, { method: "PUT", body: { employee_notes: content.querySelector("#mn-notes").value, start: true, version: a.version } });
      guard.reset();
      closeModal();
      toast(tr("تم حفظ الملاحظات."));
      renderMine();
    } catch (err) { toast(validationMessage(err), "error"); } finally { setBusy(btn, false); }
  });
}

async function renderAll() {
  const body = document.getElementById("as-body");
  body.innerHTML = `<div class="mh-card">
    <div class="mh-card-head"><form class="mh-toolbar w-100" id="aa-filters" role="search">
      <input class="form-control mh-search" type="search" name="q" value="${esc(all.q)}" placeholder="${tr("بحث بالسيناريو أو رقم التكليف أو الموظف")}" aria-label="${tr("بحث")}">
      <select class="form-select" name="view" aria-label="${tr("العرض")}">
        ${[["open", tr("القائمة")], ["overdue", tr("المتأخرة")], ["done", tr("المكتملة")], ["", tr("الكل")]].map(([k, l]) => `<option value="${k}" ${all.view === k ? "selected" : ""}>${l}</option>`).join("")}</select>
    </form></div>
    <div class="table-responsive"><table class="table mh-table" aria-label="${tr("التكليفات")}"><thead><tr><th>${tr("رقم التكليف")}</th><th>${tr("السيناريو")}</th><th>${tr("الموظف")}</th><th>${tr("الأقسام")}</th><th>${tr("الموعد المستهدف")}</th><th>${tr("الأولوية")}</th><th>${tr("الإنجاز")}</th><th>${tr("الحالة")}</th><th></th></tr></thead>
    <tbody id="aa-rows"></tbody></table></div><div id="aa-pager"></div></div>`;
  const form = body.querySelector("#aa-filters");
  let t;
  const apply = () => { Object.assign(all, Object.fromEntries(new FormData(form)), { page: 1 }); loadAll(); };
  form.addEventListener("change", apply);
  form.querySelector('[name="q"]').addEventListener("input", () => { clearTimeout(t); t = setTimeout(apply, 400); });
  form.addEventListener("submit", (e) => { e.preventDefault(); apply(); });
  await loadAll();
}

async function loadAll() {
  const rows = document.getElementById("aa-rows");
  if (!rows) return;
  const data = await api("/assignments", { query: all });
  if (!rows.isConnected) return;
  rows.innerHTML = data.items.length ? rowsHtml(data.items, { mine: false }) : `<tr><td colspan="9">${emptyState(tr("لا توجد تكليفات مطابقة."), "list-checks")}</td></tr>`;
  icons(rows);
  rows.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () =>
    assignmentModal({ assignment: data.items[Number(b.dataset.edit)], onSaved: loadAll })));
  const pg = document.getElementById("aa-pager");
  pg.innerHTML = "";
  pg.appendChild(pager({ total: data.total, page: data.page, pageSize: data.page_size, onPage: (p) => { all.page = p; loadAll(); } }));
}

async function renderTeam() {
  const body = document.getElementById("as-body");
  const data = await api("/assignments/team");
  if (!body.isConnected) return;
  body.innerHTML = `<div class="mh-card"><div class="mh-card-head"><h2>${tr("متابعة إنجاز الموظفين")}</h2></div>
    <div class="table-responsive"><table class="table mh-table"><thead><tr><th>${tr("الموظف")}</th><th>${tr("إجمالي التكليفات")}</th><th>${tr("القائمة")}</th><th>${tr("مرسلة للمراجعة")}</th><th>${tr("المتأخرة")}</th><th>${tr("المكتملة")}</th><th>${tr("نسبة الإنجاز")}</th></tr></thead>
    <tbody>${data.length ? data.map((r) => `<tr><td>${esc(r.assignee_name)}</td><td>${r.total}</td><td>${r.open}</td><td>${r.submitted}</td>
      <td>${r.overdue ? `<span class="text-danger fw-semibold">${r.overdue}</span>` : 0}</td><td>${r.completed}</td>
      <td class="mh-col-progress">${progressBar(r.completion_pct, tr("نسبة الإنجاز"))}</td></tr>`).join("")
      : `<tr><td colspan="7">${emptyState(tr("لم توزع تكليفات بعد."), "users")}</td></tr>`}</tbody></table></div>
    <div class="small text-muted p-3">${tr("نسبة الإنجاز = التكليفات المكتملة ÷ إجمالي التكليفات غير الملغاة. يكتمل التكليف عند اعتماد بطاقة السيناريو أو بإغلاقه من رئيس القسم.")}</div></div>`;
  icons(body);
  void C;
}
