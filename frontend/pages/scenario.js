import { t as tr, tn } from "../assets/js/i18n.js";
// Scenario card: tabs (+ 2.0.0 request and development process tabs), each saved independently with optimistic locking and unsaved-change warnings.
import { api, upload, validationMessage } from "../assets/js/api.js";
import {
  clearErrors, collect, collectList, groupsHtml, linkParent, listHtml, listRow, showErrors,
} from "../assets/js/forms.js";
import {
  closeModal, confirmDialog, emptyState, esc, fmtDate, fmtDateTime, fmtNumber, guardModalForm, icons, openModal,
  setBusy, toast,
} from "../assets/js/ui.js";
import {
  FEASIBILITY, IMPACT, IMPACT_AREA, IMPACT_KIND, ORIGINS, REF_CATEGORIES, REQUEST, STAGE_ACTIONS, STAGES, TABS,
  USAGE_RECORD,
} from "./scenario-fields.js";
import { fetchOptions, statusBadge } from "./scenarios.js";
import { renderEvaluation } from "./scenario-evaluation.js";
import { renderImprovements } from "./scenario-improvements.js";
import { renderDevelopment } from "./scenario-development.js";
import { renderTna } from "./scenario-tna.js";
import { GROUPS, groupOf, journeyHtml, nextHtml, nextStep, nowTabs, reviewerFirst } from "./card-guide.js";
import { ASSIGN_STATUS, PRIORITY, SECTION_LABELS, WF_ACTIONS, assignmentModal, badge, dueText, progressBar } from "./workflow-common.js";

let S = null; // page state

export const isDirty = () => !!(S && S.dirty.size);
export function destroy() { S = null; }

const MAX_MB = 20;

export async function render(el, { ctx, params }) {
  const id = params.get("id");
  if (!id) { location.replace("#/scenarios"); return; }
  const [card, options, departments] = await Promise.all([
    api(`/scenarios/${encodeURIComponent(id)}`),
    fetchOptions(REF_CATEGORIES),
    api("/departments"),
  ]);
  S = { el, ctx, id, card, dirty: new Set(), tab: params.get("tab") || nowTabs(card)[0], attachmentsLoaded: false, lazyLoaded: new Set() };
  S.lookups = () => ({ options, departments, refs: S.card.refs, deptLabels: S.card.departments });

  el.innerHTML = `
    <div id="c-head"></div>
    <div class="mh-card mh-tabs-card">
      <div class="mh-tabs-scroll"><ul class="nav nav-tabs mh-tabs" role="tablist" id="c-tabs"></ul></div>
      <div class="p-3">${TABS.map((t) => `<div class="mh-pane mh-hidden" role="tabpanel" id="pane-${t.id}" aria-labelledby="tab-${t.id}"></div>`).join("")}</div>
    </div>`;
  await loadExtra();
  renderHead();
  TABS.forEach((t) => renderPane(t.id));
  showTab(TABS.some((t) => t.id === S.tab) && (S.tab !== "development" || card.lifecycle.dev_tab) ? S.tab : "basic");
}

// 2.1.0 guided card: TNA / SRS status for the next-step checklist (best effort: the card works without them).
async function loadExtra() {
  const lc = S.card.lifecycle;
  const sid = encodeURIComponent(S.id);
  const dev = ["approved_for_execution", "in_development", "acceptance"].includes(lc.stage);
  const [tna, srs] = await Promise.all([
    lc.origin === "request" ? api(`/scenarios/${sid}/tna`).then((x) => x.status).catch(() => null) : null,
    lc.origin === "request" && dev ? api(`/scenarios/${sid}/srs`).then((x) => ({ exists: x.versions.length > 0, approved: x.versions.some((v) => v.status === "approved") })).catch(() => null) : null,
  ]);
  S.extra = { tna, srs };
}

// Tabs in three groups (current step first); a tab not needed now carries a small "later" mark, never dimmed.
function renderTabs() {
  const ul = S.el.querySelector("#c-tabs");
  const now = nowTabs(S.card);
  // 2.1.0: an imported (existing) scenario has no design request, so its "request & study" tab is hidden
  const shown = TABS.filter((t) => (t.id !== "development" || S.card.lifecycle.dev_tab)
    && (t.id !== "request" || S.card.lifecycle.origin === "request"));
  const ordered = GROUPS.map(([g, label]) => {
    const items = shown.filter((t) => groupOf(S.card, t.id) === g);
    if (g === "now") items.sort((a, b) => now.indexOf(a.id) - now.indexOf(b.id));
    return items.length ? { g, label, items } : null;
  }).filter(Boolean);
  const mine = new Set(S.card.workflow.my_sections);
  ul.innerHTML = ordered.map(({ g, label, items }) => `<li class="mh-tab-group" role="presentation"><span>${esc(label)}</span></li>${items.map((t) => `<li class="nav-item" role="presentation">
    <button class="nav-link ${g === "now" ? "mh-tab-now" : ""}" type="button" role="tab" id="tab-${t.id}" data-tab="${t.id}" aria-controls="pane-${t.id}">
      <i data-lucide="${t.icon}"></i> ${esc(tr(t.label))}${g !== "now" && t.id !== "review" && t.id !== "attachments" ? `<span class="mh-later" title="${tr("ليست مطلوبة في الخطوة الحالية، ويمكنك فتحها وتعديلها")}">${tr("لاحقا")}</span>` : ""}<span class="mh-mine-dot ${mine.has(t.id) ? "" : "mh-hidden"}" title="${tr("مكلف به")}">●</span><span class="mh-dirty-dot ${S.dirty.has(t.id) ? "" : "mh-hidden"}" title="${tr("تعديلات غير محفوظة")}" aria-label="${tr("تعديلات غير محفوظة")}"></span></button></li>`).join("")}`).join("");
  ul.querySelectorAll("[data-tab]").forEach((b) => {
    b.addEventListener("click", () => showTab(b.dataset.tab));
    const on = b.dataset.tab === S.tab;
    b.classList.toggle("active", on);
    b.setAttribute("aria-selected", on ? "true" : "false");
  });
  icons(ul);
}

function goAction(code) {
  const [kind, action] = code.split(":");
  if (kind === "stage") stageAction(action); else wfAction(action);
}

function canEdit(section) {
  if (section === "request") return !!S.card.lifecycle.actions.edit_request;
  return !!S.card.permissions[section];
}

export function stageBadge(code) {
  const [label, kind] = STAGES[code] || [code, "off"];
  return `<span class="mh-badge ${kind}">${esc(label)}</span>`;
}

function renderHead() {
  const b = S.card.basic;
  const p = S.card.permissions;
  const lc = S.card.lifecycle;
  const head = S.el.querySelector("#c-head");
  const archived = !!b.archived_at;
  const sid = encodeURIComponent(S.id);
  // 2.1.0: one "print & export" menu instead of four buttons
  const printItems = [
    p.view_documents && [`#/dossier?id=${sid}&mode=review`, "eye", tr("مراجعة كاملة (قراءة فقط)")],
    p.view_documents && [`#/dossier?id=${sid}`, "book-open", tr("ملف السيناريو الكامل (طباعة وWord)")],
    lc.origin === "request" && p.view_documents && [`#/dossier?id=${sid}&mode=study`, "clipboard-list", tr("وثيقة الدراسة (طباعة وWord)")],
    lc.origin === "request" && [`#/stage-print?id=${sid}`, "file-text", tr("طباعة المرحلة الحالية")],
  ].filter(Boolean);
  head.innerHTML = `
    ${archived ? `<div class="alert alert-warning d-flex align-items-center gap-2"><i data-lucide="archive"></i>
      ${tr("هذا السيناريو مؤرشف منذ")} ${fmtDateTime(b.archived_at)}${tr("، ولا يمكن تعديله إلا بعد استعادته.")}</div>` : ""}
    <nav class="small text-muted mb-1" aria-label="${tr("موقعك")}"><a href="#/scenarios">${tr("السجل")}</a> › <strong class="text-body">${esc(tn(b))}</strong></nav>
    <div class="mh-page-head mh-card-hero">
      <div class="d-flex gap-3 align-items-center">
        ${S.card.cover_attachment_id ? `<img class="mh-cover" alt="${tr("الصورة التعريفية")}" src="/api/attachments/${esc(S.card.cover_attachment_id)}/download?inline=1">`
          : '<div class="mh-cover mh-cover-empty"><i data-lucide="box"></i></div>'}
        <div>
          <div class="small text-muted"><span dir="ltr">${esc(S.card.reference_no)}</span> · ${esc(ORIGINS[lc.origin] || "")}</div>
          <h1>${esc(tn(b))}</h1>
          <div class="d-flex flex-wrap gap-2 align-items-center mt-1 small">
            ${b.priority_id && S.card.refs[b.priority_id] ? `<span class="mh-badge demo">${tr("الأولوية:")} ${esc(tn(S.card.refs[b.priority_id]))}</span>` : ""}
            ${lc.request.self_approved ? `<span class="mh-badge warn" title="${esc(lc.request.self_approval_reason || "")}">${tr("اعتماد ذاتي")}</span>` : ""}
            ${b.is_demo ? `<span class="mh-badge demo">${tr("بيانات تجريبية")}</span>` : ""}
            <span class="text-muted">${tr("آخر تحديث")} ${fmtDateTime(b.updated_at)}${b.updated_by_name ? ` ${tr("بواسطة")} ${esc(b.updated_by_name)}` : ""}</span>
          </div>
        </div>
      </div>
      <div class="d-flex gap-2 flex-wrap">
        <div class="dropdown"><button class="btn btn-primary dropdown-toggle" type="button" data-bs-toggle="dropdown" aria-expanded="false"><i data-lucide="printer"></i> ${tr("طباعة وتصدير")}</button>
          <ul class="dropdown-menu dropdown-menu-start">${printItems.map(([href, icon, label]) => `<li><a class="dropdown-item" href="${href}"><i data-lucide="${icon}"></i> ${esc(label)}</a></li>`).join("")}
            <li><button class="dropdown-item" type="button" id="c-print"><i data-lucide="printer"></i> ${tr("طباعة البطاقة كما تظهر")}</button></li></ul></div>
        ${p.archive ? (archived
          ? `<button type="button" class="btn btn-outline-primary" id="c-restore"><i data-lucide="archive-restore"></i> ${tr("استعادة")}</button>`
          : `<button type="button" class="btn btn-outline-danger" id="c-archive"><i data-lucide="archive"></i> ${tr("أرشفة")}</button>`) : ""}
        ${p.delete ? `<button type="button" class="btn btn-danger" id="c-delete"><i data-lucide="trash-2"></i> ${tr("حذف نهائي")}</button>` : ""}
      </div>
    </div>`;
  const wf = S.card.workflow;
  const c = S.card.completeness;
  const acts = Object.entries(wf.actions).filter(([k, v]) => v && WF_ACTIONS[k]);
  const reviewer = reviewerFirst(S.card);
  const docBar = `<div class="mh-card mh-wf-bar mh-doc-line ${reviewer ? "is-top" : ""}">
    <div class="mh-wf-metrics">
      <div><div class="small text-muted">${tr("توثيق البطاقة")}${lc.origin === "request" ? ` <span class="text-muted">(${tr("مسار مراجعة مستقل")})</span>` : ""}</div>${statusBadge(b.data_status)}</div>
      <div class="mh-wf-metric"><div class="small text-muted">${tr("اكتمال البيانات")}</div>${progressBar(c.overall_pct, tr("اكتمال البيانات"))}</div>
      <div class="mh-wf-metric"><div class="small text-muted">${tr("التحقق من البيانات")}</div>${progressBar(c.verified_pct, tr("التحقق من البيانات"))}</div>
      <div><div class="small text-muted">${tr("حقول ناقصة")}</div><button type="button" class="btn btn-link p-0 fw-semibold" id="c-missing">${c.missing.length}</button></div>
    </div>
    ${reviewer || lc.origin !== "request" ? "" : `<div class="d-flex gap-2 flex-wrap">${acts.map(([k]) => `<button type="button" class="btn btn-sm btn-outline-primary" data-wf="${k}">${esc(WF_ACTIONS[k])}</button>`).join("")}</div>`}
  </div>`;
  head.insertAdjacentHTML("beforeend", `${reviewer ? docBar : ""}
    <div class="mh-card mh-journey-card">${journeyHtml(S.card)}
      ${lc.actions.override && lc.origin === "request" ? `<div class="text-end"><button type="button" class="btn btn-sm btn-link mh-override" data-stage-override>${tr("تعديل المرحلة يدويا")}</button></div>` : ""}</div>
    ${nextHtml(nextStep(S.card, S.extra || {}))}
    ${reviewer ? "" : docBar}`);
  head.querySelectorAll("[data-wf]").forEach((x) => x.addEventListener("click", () => wfAction(x.dataset.wf)));
  head.querySelectorAll("[data-go-act]").forEach((x) => x.addEventListener("click", () => goAction(x.dataset.goAct)));
  head.querySelectorAll("[data-go-tab]").forEach((x) => x.addEventListener("click", () => {
    showTab(x.dataset.goTab);
    const target = x.dataset.anchor ? S.el.querySelector(`#${x.dataset.anchor}`) : S.el.querySelector(".mh-tabs-card");
    if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
  }));
  const ovr = head.querySelector("[data-stage-override]");
  if (ovr) ovr.addEventListener("click", stageOverride);
  head.querySelector("#c-missing").addEventListener("click", () => showTab("review"));
  renderTabs();
  icons(head);
  head.querySelector("#c-print").addEventListener("click", () => window.print());
  const arch = head.querySelector("#c-archive");
  if (arch) arch.addEventListener("click", () => archiveAction("archive"));
  const rest = head.querySelector("#c-restore");
  if (rest) rest.addEventListener("click", () => archiveAction("restore"));
  const del = head.querySelector("#c-delete");
  if (del) del.addEventListener("click", deleteScenario);
}

// 2.1.0: permanent delete (admin only). The owner types the reference number to confirm.
function deleteScenario() {
  const ref = S.card.reference_no;
  const box = openModal({
    title: tr("حذف السيناريو نهائيا"),
    body: `<div class="alert alert-danger small"><strong>${tr("تحذير: لا يمكن التراجع عن هذا الحذف.")}</strong>
        ${tr("يحذف السيناريو بكل بياناته: الطلب والدراسة ووثيقة الاحتياج ووثائق SRS والاجتماعات والخطة والتقييم والمرفقات.")}
        ${tr("ننصح بتنزيل نسخة كاملة من الإعدادات قبل الحذف. وإن أردت إخفاءه فقط فاستخدم الأرشفة.")}</div>
      <div class="mb-1 fw-semibold">${esc(S.card.basic.name_ar || "")}</div>
      <label class="form-label" for="del-ref">${tr("للتأكيد اكتب الرقم المرجعي:")} <span dir="ltr" class="fw-semibold">${esc(ref)}</span></label>
      <input class="form-control" id="del-ref" dir="ltr" autocomplete="off">`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="button" class="btn btn-danger" id="del-go" disabled><i data-lucide="trash-2"></i> ${tr("حذف نهائي")}</button>`,
  });
  const input = box.querySelector("#del-ref");
  const go = box.querySelector("#del-go");
  input.addEventListener("input", () => { go.disabled = input.value.trim().toLowerCase() !== String(ref).toLowerCase(); });
  go.addEventListener("click", async () => {
    setBusy(go, true, tr("جار الحذف..."));
    try {
      await api(`/scenarios/${S.id}/delete`, { method: "POST", body: { confirm_reference_no: input.value.trim() } });
      closeModal();
      S.dirty.clear();
      toast(tr("تم حذف السيناريو نهائيا."));
      location.hash = "#/scenarios";
    } catch (err) { toast(validationMessage(err), "error"); setBusy(go, false); }
  });
}

async function archiveAction(action) {
  const ok = await confirmDialog(action === "archive"
    ? { title: tr("أرشفة السيناريو"), message: tr("سيخفى السيناريو من السجل الحالي ويمنع تعديله، ويمكن استعادته لاحقا. هل تريد المتابعة؟"), confirmText: tr("أرشفة"), danger: true }
    : { title: tr("استعادة السيناريو"), message: tr("سيعود السيناريو إلى السجل الحالي ويصبح قابلا للتعديل."), confirmText: tr("استعادة") });
  if (!ok) return;
  try {
    await api(`/scenarios/${S.id}/${action}`, { method: "POST", body: { version: S.card.basic.version } });
    toast(action === "archive" ? tr("تمت أرشفة السيناريو.") : tr("تمت استعادة السيناريو."));
    await reload();
  } catch (err) { toast(validationMessage(err), "error"); }
}

async function reload(keepDirty = true) {
  const card = await api(`/scenarios/${S.id}`);
  S.card = card;
  await loadExtra();
  renderHead();
  TABS.forEach((t) => { if (!keepDirty || !S.dirty.has(t.id)) renderPane(t.id); });
}

function showTab(id) {
  S.tab = id;
  S.el.querySelectorAll("[data-tab]").forEach((b) => {
    const on = b.dataset.tab === id;
    b.classList.toggle("active", on);
    b.setAttribute("aria-selected", on ? "true" : "false");
  });
  S.el.querySelectorAll(".mh-pane").forEach((p) => p.classList.toggle("mh-hidden", p.id !== `pane-${id}`));
  history.replaceState(null, "", `#/scenario?id=${S.id}&tab=${id}`);
  if (id === "attachments" && !S.attachmentsLoaded) loadAttachments();
  // 2.0.0-b4: the development and change-request views share module state (a change request embeds the
  // development components), so they are rendered again each time they are shown (no unsaved forms there).
  if (id === "development" || id === "improvements") S.lazyLoaded.delete(id);
  if (TABS.find((t) => t.id === id)?.lazy && !S.lazyLoaded.has(id)) loadLazy(id);
}

// Tabs 8 and 9 load their own data when first shown.
function loadLazy(id) {
  S.lazyLoaded.add(id);
  const pane = S.el.querySelector(`#pane-${id}`);
  const fail = (err) => { if (pane.isConnected) { pane.innerHTML = emptyState(err.message || tr("تعذر التحميل."), "triangle-alert"); icons(pane); } };
  if (id === "evaluation") {
    renderEvaluation(pane, { scenarioId: S.id, setDirty: (on) => setDirty("evaluation", on) }).catch(fail);
  } else if (id === "development") {
    renderDevelopment(pane, { scenarioId: S.id, onStageChange: () => reload() }).catch(fail);
  } else if (id === "improvements") {
    renderImprovements(pane, { scenarioId: S.id, canViewDocuments: !!S.card.permissions.view_documents }).catch(fail);
  }
}

function setDirty(tab, on) {
  if (!S) return;
  if (on) S.dirty.add(tab); else S.dirty.delete(tab);
  const dot = S.el.querySelector(`#tab-${tab} .mh-dirty-dot`);
  if (dot) dot.classList.toggle("mh-hidden", !on);
}

// ------------------------------------------------------------------ panes
function renderPane(id) {
  const tab = TABS.find((t) => t.id === id);
  const pane = S.el.querySelector(`#pane-${id}`);
  if (tab.lazy) {
    pane.innerHTML = `<div class="mh-loading">${tr("جار التحميل...")}</div>`;
    S.lazyLoaded.delete(id);
    if (S.tab === id) loadLazy(id);
    return;
  }
  if (id === "review") { renderReview(); return; }
  if (id === "request") { renderRequest(); return; }
  if (id === "attachments") { pane.innerHTML = `<div class="mh-loading">${tr("جار التحميل...")}</div>`; S.attachmentsLoaded = false; if (S.tab === id) loadAttachments(); return; }
  setDirty(id, false);
  const ro = !canEdit(id);
  const data = id === "basic" ? S.card.basic : S.card.sections[id];
  const lk = S.lookups();
  pane.innerHTML = `
    ${ro ? `<div class="alert alert-light border small mb-3"><i data-lucide="lock"></i> ${tr("عرض فقط:")} ${esc(S.card.edit_block_reasons[id] || tr("ليست لديك صلاحية تعديل هذا التبويب."))}</div>` : ""}
    ${sectionInfo(id)}
    ${id !== "basic" && !data.updated_at ? `<div class="small text-muted mb-2">${tr("لم يتم إدخال بيانات هذا التبويب بعد.")}</div>` : ""}
    ${id !== "basic" && data.updated_at ? `<div class="small text-muted mb-2">${tr("آخر حفظ لهذا التبويب:")} ${fmtDateTime(data.updated_at)}</div>` : ""}
    <form class="mh-tab-form" novalidate>
      <div class="mh-conflict"></div>
      ${groupsHtml(tab.groups, data, lk, { prefix: `${id}-`, readonly: ro })}
      ${(tab.lists || []).map((l) => listHtml(l, data[l.name], lk, ro)).join("")}
      ${ro ? "" : `<div class="mh-save-bar"><span class="small text-muted mh-save-state">${tr("لا توجد تعديلات غير محفوظة.")}</span>
        <button type="submit" class="btn btn-primary"><i data-lucide="save"></i> ${tr("حفظ")} ${esc(tr(tab.label))}</button></div>`}
    </form>
    ${id === "usage" ? '<div id="usage-records"></div>' : ""}
    ${id === "results" ? '<div id="impact-records"></div>' : ""}`;
  icons(pane);
  const form = pane.querySelector("form");
  if (id === "basic") linkParent(form, "main_category_id", "sub_category_id");
  const mark = () => {
    setDirty(id, true);
    const st = form.querySelector(".mh-save-state");
    if (st) { st.textContent = tr("توجد تعديلات غير محفوظة."); st.classList.add("text-warning-emphasis"); }
  };
  form.addEventListener("input", mark);
  form.addEventListener("change", mark);
  (tab.lists || []).forEach((l) => {
    const fs = form.querySelector(`[data-list="${l.name}"]`);
    fs.addEventListener("click", (e) => {
      const add = e.target.closest("[data-add]");
      const rm = e.target.closest("[data-remove]");
      if (add) {
        fs.querySelector(".mh-list-rows").insertAdjacentHTML("beforeend", listRow(l, null, S.lookups(), false));
        icons(fs);
        fs.querySelector(".mh-list-rows .mh-list-row:last-child input, .mh-list-rows .mh-list-row:last-child select").focus();
      } else if (rm) {
        rm.closest(".mh-list-row").remove();
      } else return;
      fs.querySelector(".mh-list-empty").classList.toggle("mh-hidden", !!fs.querySelector(".mh-list-row"));
      mark();
    });
  });
  form.addEventListener("submit", (e) => { e.preventDefault(); saveTab(id, form); });
  pane.querySelectorAll("[data-goto-review]").forEach((b) => b.addEventListener("click", () => showTab("review")));
  if (id === "usage") renderUsageRecords();
  if (id === "results") renderImpactRecords();
}

async function saveTab(id, form) {
  const tab = TABS.find((t) => t.id === id);
  const version = id === "basic" ? S.card.basic.version : S.card.sections[id].version;
  const body = { ...collect(form, tab.groups), version };
  (tab.lists || []).forEach((l) => { body[l.name] = collectList(form, l); });
  if (id === "basic" && !body.name_ar) {
    showErrors(form, { details: [{ field: "body.name_ar", message: tr("اسم السيناريو بالعربية مطلوب") }] });
    return;
  }
  const btn = form.querySelector('button[type="submit"]');
  setBusy(btn, true);
  clearErrors(form);
  form.querySelector(".mh-conflict").innerHTML = "";
  try {
    S.card = await api(`/scenarios/${S.id}/${id}`, { method: "PUT", body });
    setDirty(id, false);
    renderHead();
    renderPane(id);
    renderReview();
    toast(`${tr("تم حفظ")} ${tab.label}.`);
  } catch (err) {
    if (err.status === 409) {
      const box = form.querySelector(".mh-conflict");
      box.innerHTML = `<div class="alert alert-warning d-flex flex-wrap gap-2 align-items-center">
        <span>${esc(tr(err.message))} ${tr("لم تحفظ تعديلاتك.")}</span>
        <button type="button" class="btn btn-sm btn-outline-primary">${tr("تحميل أحدث نسخة (تلغى تعديلاتك في هذا التبويب)")}</button></div>`;
      box.querySelector("button").addEventListener("click", async () => {
        setDirty(id, false);
        S.card = await api(`/scenarios/${S.id}`);
        renderHead();
        renderPane(id);
      });
    } else {
      showErrors(form, err);
      toast(validationMessage(err), "error");
    }
  } finally {
    if (btn.isConnected) setBusy(btn, false);
  }
}

// ------------------------------------------------------------------ usage records
function renderUsageRecords() {
  const box = S.el.querySelector("#usage-records");
  const sm = S.card.usage_summary;
  const recs = S.card.usage_records;
  const edit = canEdit("usage");
  const stat = (label, v, suffix = "") => `<div class="mh-mini-stat"><div class="v">${v === null || v === undefined ? `<span class="text-muted small">${tr("لم يتم القياس")}</span>` : fmtNumber(v) + suffix}</div><div class="l">${label}</div></div>`;
  box.innerHTML = `
    <fieldset class="mh-fieldset"><legend>${tr("إحصائيات الاستخدام (محسوبة من السجلات)")}</legend>
      <div class="mh-mini-stats">
        ${stat(tr("عدد الجلسات"), sm.sessions_total)}${stat(tr("عدد المتدربين"), sm.trainees_total)}${stat(tr("الساعات التدريبية"), sm.hours_total)}
        ${stat(tr("مرات التشغيل"), sm.runs_total)}${stat(tr("عدد الدورات"), sm.courses_total)}${stat(tr("متوسط مدة الجلسة (ساعة)"), sm.avg_session_hours)}
        <div class="mh-mini-stat"><div class="v">${sm.last_used ? fmtDate(sm.last_used) : `<span class="text-muted small">${tr("غير متوفر")}</span>`}</div><div class="l">${tr("آخر استخدام")}</div></div>
      </div>
    </fieldset>
    <fieldset class="mh-fieldset"><legend>${tr("سجلات الاستخدام الشهرية والجلسات")}</legend>
      ${edit ? `<button type="button" class="btn btn-sm btn-outline-primary mb-2" id="u-add"><i data-lucide="plus"></i> ${tr("إضافة سجل استخدام")}</button>` : ""}
      <div class="table-responsive"><table class="table mh-table"><thead><tr><th>${tr("النوع")}</th><th>${tr("الفترة")}</th><th>${tr("الجلسات")}</th><th>${tr("المتدربون")}</th><th>${tr("المدربون")}</th><th>${tr("الساعات")}</th><th>${tr("التشغيل")}</th><th>${tr("المكان")}</th><th></th></tr></thead>
      <tbody>${recs.length ? recs.map((r, i) => `<tr>
        <td>${r.record_type === "monthly" ? tr("شهري") : tr("جلسة")}</td>
        <td class="small text-nowrap">${fmtDate(r.period_start)}${r.period_end && r.period_end !== r.period_start ? ` – ${fmtDate(r.period_end)}` : ""}</td>
        <td>${num(r.sessions_count)}</td><td>${num(r.trainees_count)}</td><td>${num(r.trainers_count)}</td><td>${num(r.training_hours)}</td><td>${num(r.runs_count)}</td>
        <td>${esc(r.location || "—")}</td>
        <td class="text-nowrap">${edit ? `<button type="button" class="btn btn-sm btn-link" data-edit="${i}">${tr("تعديل")}</button><button type="button" class="btn btn-sm btn-link text-danger" data-del="${i}">${tr("حذف")}</button>` : ""}</td>
      </tr>`).join("") : `<tr><td colspan="9">${emptyState(tr("لا توجد سجلات استخدام."), "activity")}</td></tr>`}</tbody></table></div>
    </fieldset>`;
  icons(box);
  const add = box.querySelector("#u-add");
  if (add) add.addEventListener("click", () => recordModal("usage", null));
  box.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => recordModal("usage", recs[Number(b.dataset.edit)])));
  box.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", () => deleteRecord("usage", recs[Number(b.dataset.del)])));
}

const num = (v) => (v === null || v === undefined ? '<span class="text-muted">—</span>' : fmtNumber(v));

// ------------------------------------------------------------------ impact records
function renderImpactRecords() {
  const box = S.el.querySelector("#impact-records");
  const recs = S.card.impact_records;
  const edit = canEdit("results");
  box.innerHTML = `
    <fieldset class="mh-fieldset"><legend>${tr("المخرجات والنتائج والأثر")}</legend>
      <p class="small text-muted">${tr("يميز السجل بين المخرج والنتيجة والأثر، ولا يقبل أي سجل دون دليل.")}</p>
      ${edit ? `<button type="button" class="btn btn-sm btn-outline-primary mb-2" id="i-add"><i data-lucide="plus"></i> ${tr("إضافة سجل")}</button>` : ""}
      <div class="table-responsive"><table class="table mh-table"><thead><tr><th>${tr("النوع")}</th><th>${tr("المجال")}</th><th>${tr("الوصف")}</th><th>${tr("القيمة")}</th><th>${tr("الدليل")}</th><th>${tr("مصدر البيانات")}</th><th></th></tr></thead>
      <tbody>${recs.length ? recs.map((r, i) => `<tr>
        <td><span class="mh-badge role">${esc(IMPACT_KIND[r.record_kind])}</span></td><td>${esc(IMPACT_AREA[r.impact_area])}</td>
        <td>${esc(tr(r.description))}</td><td>${r.value_amount !== null && r.value_amount !== undefined ? `${fmtNumber(r.value_amount)} ${esc(r.value_unit || "")}` : '<span class="text-muted">—</span>'}</td>
        <td class="small">${esc(r.evidence)}</td><td class="small">${esc(r.data_source || "—")}</td>
        <td class="text-nowrap">${edit ? `<button type="button" class="btn btn-sm btn-link" data-edit="${i}">${tr("تعديل")}</button><button type="button" class="btn btn-sm btn-link text-danger" data-del="${i}">${tr("حذف")}</button>` : ""}</td>
      </tr>`).join("") : `<tr><td colspan="7">${emptyState(tr("لم تسجل مخرجات أو نتائج أو أثر."), "award")}</td></tr>`}</tbody></table></div>
    </fieldset>`;
  icons(box);
  const add = box.querySelector("#i-add");
  if (add) add.addEventListener("click", () => recordModal("impact", null));
  box.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => recordModal("impact", recs[Number(b.dataset.edit)])));
  box.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", () => deleteRecord("impact", recs[Number(b.dataset.del)])));
}

function recordModal(kind, rec) {
  const groups = kind === "usage" ? USAGE_RECORD : IMPACT;
  const base = kind === "usage" ? "usage-records" : "impact-records";
  const title = kind === "usage" ? (rec ? tr("تعديل سجل استخدام") : tr("إضافة سجل استخدام")) : (rec ? tr("تعديل سجل") : tr("إضافة مخرج أو نتيجة أو أثر"));
  const content = openModal({
    title, size: "lg",
    body: `<form id="rec-form" novalidate>${groupsHtml(groups, rec || {}, S.lookups(), { prefix: "m-" })}</form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="rec-form" class="btn btn-primary" id="rec-save">${tr("حفظ")}</button>`,
  });
  const form = content.querySelector("#rec-form");
  const guard = guardModalForm(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const body = collect(form, groups);
    if (rec) body.version = rec.version;
    const btn = content.querySelector("#rec-save");
    setBusy(btn, true);
    try {
      await api(rec ? `/scenarios/${S.id}/${base}/${rec.id}` : `/scenarios/${S.id}/${base}`, { method: rec ? "PUT" : "POST", body });
      guard.reset();
      closeModal();
      toast(tr("تم الحفظ."));
      await refreshRecords(kind);
    } catch (err) {
      showErrors(form, err);
      toast(validationMessage(err), "error");
    } finally { setBusy(btn, false); }
  });
}

async function deleteRecord(kind, rec) {
  const ok = await confirmDialog({ title: tr("حذف السجل"), message: tr("سيحذف السجل من البطاقة ويبقى محفوظا في سجل التدقيق. هل تريد المتابعة؟"), confirmText: tr("حذف"), danger: true });
  if (!ok) return;
  const base = kind === "usage" ? "usage-records" : "impact-records";
  try {
    await api(`/scenarios/${S.id}/${base}/${rec.id}/archive`, { method: "POST", body: { version: rec.version } });
    toast(tr("تم حذف السجل."));
    await refreshRecords(kind);
  } catch (err) { toast(validationMessage(err), "error"); }
}

async function refreshRecords(kind) {
  S.card = await api(`/scenarios/${S.id}`);
  renderHead();
  if (kind === "usage") renderUsageRecords(); else renderImpactRecords();
  renderReview();
}

// ------------------------------------------------------------------ attachments (tab 10)
const fmtSize = (b) => (b >= 1048576 ? `${(b / 1048576).toFixed(1)} ${tr("م.ب")}` : `${Math.max(1, Math.round(b / 1024))} ${tr("ك.ب")}`);

async function loadAttachments() {
  S.attachmentsLoaded = true;
  const pane = S.el.querySelector("#pane-attachments");
  const p = S.card.permissions;
  if (!p.view_documents) {
    pane.innerHTML = emptyState(tr("ليست لديك صلاحية الاطلاع على الوثائق."), "lock");
    icons(pane);
    return;
  }
  const items = await api(`/scenarios/${S.id}/attachments`);
  const docTypes = S.lookups().options.document_type || [];
  const me = S.ctx.me.id;
  const canDel = (a) => !S.card.basic.archived_at && (S.ctx.has("scenarios.edit") || (S.ctx.has("documents.upload") && a.created_by === me));
  pane.innerHTML = `
    ${p.upload ? `<form class="mh-fieldset" id="up-form"><legend>${tr("رفع مرفق جديد")}</legend>
      <div class="row g-3 align-items-end">
        <div class="col-md-4"><label class="form-label" for="up-file">${tr("الملف")}</label><input class="form-control" type="file" id="up-file" name="file" required
          accept=".pdf,.png,.jpg,.jpeg,.webp,.docx,.xlsx,.pptx,.doc,.xls,.ppt,.txt,.csv"></div>
        <div class="col-md-3"><label class="form-label" for="up-type">${tr("تصنيف الوثيقة")}</label><select class="form-select" id="up-type" name="document_type_id">
          <option value="">${tr("— اختر —")}</option>${docTypes.map((d) => `<option value="${esc(d.id)}">${esc(tn(d))}</option>`).join("")}</select></div>
        <div class="col-md-3"><label class="form-label" for="up-desc">${tr("وصف")}</label><input class="form-control" id="up-desc" name="description" maxlength="500"></div>
        <div class="col-md-2"><div class="form-check"><input class="form-check-input" type="checkbox" id="up-cover" name="is_cover" value="true">
          <label class="form-check-label" for="up-cover">${tr("صورة تعريفية")}</label></div></div>
      </div>
      <div class="d-flex justify-content-between align-items-center mt-2">
        <span class="small text-muted">${tr("الأنواع المسموحة: PDF، صور، Word، Excel، PowerPoint، نص، CSV. الحد الأقصى")} ${MAX_MB} ${tr("ميجابايت. لا ترفع الملفات المصدرية الكبيرة.")}</span>
        <button class="btn btn-primary" type="submit" id="up-btn"><i data-lucide="upload"></i> ${tr("رفع")}</button></div>
    </form>` : ""}
    <div class="table-responsive"><table class="table mh-table" aria-label="${tr("المرفقات")}"><thead><tr><th>${tr("الملف")}</th><th>${tr("التصنيف")}</th><th>${tr("الحجم")}</th><th>${tr("رفع بواسطة")}</th><th>${tr("التاريخ")}</th><th></th></tr></thead>
    <tbody>${items.length ? items.map((a) => `<tr>
      <td><a href="/api/attachments/${esc(a.id)}/download" download>${esc(a.original_name)}</a>
        ${a.is_cover ? ` <span class="mh-badge role">${tr("صورة تعريفية")}</span>` : ""}${a.description ? `<div class="small text-muted">${esc(tr(a.description))}</div>` : ""}</td>
      <td>${esc(a.document_type || "—")}</td><td class="small" dir="ltr">${esc(a.extension.toUpperCase())} · ${fmtSize(a.size_bytes)}</td>
      <td>${esc(a.uploaded_by || "—")}</td><td class="small text-nowrap">${fmtDateTime(a.created_at)}</td>
      <td>${canDel(a) ? `<button type="button" class="btn btn-sm btn-link text-danger" data-del="${esc(a.id)}">${tr("حذف")}</button>` : ""}</td>
    </tr>`).join("") : `<tr><td colspan="6">${emptyState(tr("لا توجد مرفقات."), "paperclip")}</td></tr>`}</tbody></table></div>`;
  icons(pane);
  const form = pane.querySelector("#up-form");
  if (form) form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const file = form.querySelector("#up-file").files[0];
    if (!file) { toast(tr("اختر ملفا أولا."), "error"); return; }
    if (file.size > MAX_MB * 1048576) { toast(`${tr("حجم الملف يتجاوز")} ${MAX_MB} ${tr("ميجابايت.")}`, "error"); return; }
    const fd = new FormData();
    fd.append("file", file);
    const t = form.querySelector("#up-type").value;
    if (t) fd.append("document_type_id", t);
    const d = form.querySelector("#up-desc").value.trim();
    if (d) fd.append("description", d);
    fd.append("is_cover", form.querySelector("#up-cover").checked ? "true" : "false");
    const btn = form.querySelector("#up-btn");
    setBusy(btn, true, tr("جار الرفع..."));
    try {
      await upload(`/scenarios/${S.id}/attachments`, fd);
      toast(tr("تم رفع المرفق."));
      await reload();
    } catch (err) {
      toast(validationMessage(err), "error");
      setBusy(btn, false);
    }
  });
  pane.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
    const ok = await confirmDialog({ title: tr("حذف المرفق"), message: tr("سيحذف المرفق من البطاقة ويبقى أثره في سجل التدقيق."), confirmText: tr("حذف"), danger: true });
    if (!ok) return;
    try {
      await api(`/attachments/${b.dataset.del}/archive`, { method: "POST" });
      toast(tr("تم حذف المرفق."));
      await reload();
    } catch (err) { toast(validationMessage(err), "error"); }
  }));
}

// ------------------------------------------------------------------ completeness & review (phase 3)
function sectionInfo(id) {
  const c = S.card.completeness.sections[id];
  if (!c) return "";
  const open = S.card.workflow.comments.filter((x) => x.section_code === id && !x.resolved_at);
  return `<div class="mh-section-info">
    <div class="mh-wf-metric"><span class="small text-muted">${tr("اكتمال القسم")}</span> ${progressBar(c.pct, tr("اكتمال القسم"))}</div>
    ${c.verified_at ? `<span class="mh-badge ok"><i data-lucide="shield-check"></i> ${tr("تم التحقق")} ${fmtDateTime(c.verified_at)}</span>` : `<span class="mh-badge off">${tr("لم يتحقق منه المراجع")}</span>`}
    ${open.length ? `<button type="button" class="btn btn-link btn-sm p-0 text-danger" data-goto-review>${open.length} ${tr("ملاحظة مراجعة مفتوحة")}</button>` : ""}
  </div>
  ${open.map((x) => `<div class="alert alert-warning py-2 small mb-2"><strong>${esc(x.author_name || "")}:</strong> ${esc(x.comment)}</div>`).join("")}`;
}

function jumpTo(section, field) {
  if (field === "cover") { showTab("attachments"); return; }
  showTab(section);
  const pane = S.el.querySelector(`#pane-${section}`);
  let target = pane.querySelector(`[name="${field}"]`) || pane.querySelector(`[data-list="${field}"] button, [data-list="${field}"]`);
  if (field === "usage_records") target = pane.querySelector("#u-add") || pane.querySelector("#usage-records");
  if (field === "impact_records") target = pane.querySelector("#i-add") || pane.querySelector("#impact-records");
  if (target) {
    target.scrollIntoView({ block: "center" });
    if (target.focus) target.focus({ preventScroll: true });
    const wrap = target.closest(".mh-field, fieldset");
    if (wrap) { wrap.classList.add("mh-flash"); setTimeout(() => wrap.classList.remove("mh-flash"), 2000); }
  }
}

function renderReview() {
  if (!S) return;
  const pane = S.el.querySelector("#pane-review");
  const c = S.card.completeness;
  const wf = S.card.workflow;
  const ctx = S.ctx;
  const canVerify = wf.actions.verify;
  const editable = (sec) => !!S.card.permissions[sec];
  pane.innerHTML = `
    <div class="row g-3">
      <div class="col-xl-7">
        <fieldset class="mh-fieldset"><legend>${tr("اكتمال البيانات والتحقق منها")}</legend>
          <p class="small text-muted">${tr("نسبة الاكتمال = الحقول المطلوبة المستوفاة ÷ الحقول المطلوبة المنطبقة × 100. الحقل المحدد \"غير متوفر\" يعد مستوفى في الاكتمال لكنه لا يحتسب في نسبة التحقق، والحقل \"لا ينطبق\" يستبعد من الحساب.")}</p>
          <div class="table-responsive"><table class="table mh-table"><thead><tr><th>${tr("القسم")}</th><th>${tr("المستوفى")}</th><th>${tr("الاكتمال")}</th><th>${tr("التحقق")}</th><th></th></tr></thead><tbody>
          ${Object.entries(c.sections).map(([k, x]) => `<tr><td><button type="button" class="btn btn-link p-0" data-goto="${k}">${esc(tr(x.label))}</button></td>
            <td class="small">${x.answered} ${tr("من")} ${x.applicable}</td><td class="mh-col-progress">${progressBar(x.pct, tr("الاكتمال"))}</td>
            <td class="mh-col-progress">${progressBar(x.verified_pct, tr("التحقق"))}</td>
            <td class="text-nowrap">${canVerify ? (x.verified_at
              ? `<button type="button" class="btn btn-sm btn-outline-secondary" data-verify="${k}" data-on="0">${tr("إلغاء التحقق")}</button>`
              : `<button type="button" class="btn btn-sm btn-outline-primary" data-verify="${k}" data-on="1"><i data-lucide="shield-check"></i> ${tr("تم التحقق")}</button>`)
              : (x.verified_at ? `<span class="mh-badge ok">${tr("متحقق")}</span>` : "")}</td></tr>`).join("")}
          <tr class="fw-semibold"><td>${tr("الإجمالي")}</td><td class="small">${c.answered} ${tr("من")} ${c.applicable}</td><td class="mh-col-progress">${progressBar(c.overall_pct, tr("الإجمالي"))}</td><td class="mh-col-progress">${progressBar(c.verified_pct, tr("التحقق"))}</td><td></td></tr>
          </tbody></table></div>
        </fieldset>
        <fieldset class="mh-fieldset"><legend>${tr("الحقول الناقصة (")}${c.missing.length})</legend>
          ${c.missing.length ? Object.keys(SECTION_LABELS).filter((sec) => c.missing.some((m) => m.section === sec)).map((sec) => {
            const items = c.missing.map((m, i) => [m, i]).filter(([m]) => m.section === sec);
            return `<details class="mh-missing-group" ${S.tab === sec ? "open" : ""}><summary>${esc(SECTION_LABELS[sec])} <span class="mh-badge danger">${items.length}</span></summary>
            <ul class="list-unstyled mh-missing">${items.map(([m, i]) => `<li>
            <button type="button" class="btn btn-link p-0" data-jump="${i}">${esc(tr(m.label))}</button>
            ${editable(m.section) ? `<span class="ms-auto d-flex gap-1"><button type="button" class="btn btn-sm btn-outline-secondary" data-flag="${i}" data-kind="not_available">${tr("غير متوفر")}</button>
              <button type="button" class="btn btn-sm btn-outline-secondary" data-flag="${i}" data-kind="not_applicable">${tr("لا ينطبق")}</button></span>` : ""}</li>`).join("")}</ul></details>`;
          }).join("")
            : `<div class="text-success small">${tr("لا توجد حقول ناقصة.")}</div>`}
          ${c.flagged.length ? `<div class="small fw-semibold mt-3 mb-1">${tr("حقول محددة كغير متوفرة أو لا تنطبق")}</div><ul class="list-unstyled mh-missing">${c.flagged.map((f, i) => `<li>
            <span>${esc(SECTION_LABELS[f.section])}: ${esc(tr(f.label))} – <span class="mh-badge ${f.flag === "not_available" ? "warn" : "off"}">${f.flag === "not_available" ? tr("غير متوفر") : tr("لا ينطبق")}${f.auto ? tr(" (تلقائي)") : ""}</span>
              ${f.note ? `<span class="text-muted small">${esc(tr(f.note))}</span>` : ""}</span>
            ${!f.auto && editable(f.section) ? `<button type="button" class="btn btn-sm btn-link ms-auto" data-unflag="${i}">${tr("إلغاء")}</button>` : ""}</li>`).join("")}</ul>` : ""}
        </fieldset>
      </div>
      <div class="col-xl-5">
        <fieldset class="mh-fieldset"><legend>${tr("ملاحظات المراجعة")}</legend>
          ${wf.actions.comment ? `<form id="cm-form" class="mb-3"><div class="row g-2">
            <div class="col-sm-5"><select class="form-select form-select-sm" id="cm-sec" aria-label="${tr("القسم")}"><option value="">${tr("عام")}</option>
              ${Object.entries(SECTION_LABELS).filter(([k]) => k !== "review").map(([k, l]) => `<option value="${k}">${l}</option>`).join("")}</select></div>
            <div class="col-12"><textarea class="form-control form-control-sm" id="cm-text" rows="2" maxlength="5000" placeholder="${tr("اكتب الملاحظة")}" aria-label="${tr("الملاحظة")}"></textarea></div>
            <div class="col-12 text-end"><button class="btn btn-sm btn-primary" type="submit" id="cm-save">${tr("إضافة ملاحظة")}</button></div></div></form>` : ""}
          ${wf.comments.length ? wf.comments.map((x) => `<div class="mh-comment ${x.resolved_at ? "is-resolved" : ""}">
            <div class="d-flex justify-content-between small"><strong>${esc(x.author_name || "")}</strong><span class="text-muted">${fmtDateTime(x.created_at)}</span></div>
            <div class="small text-muted">${esc(x.section_code ? SECTION_LABELS[x.section_code] : tr("عام"))}</div>
            <div>${esc(x.comment)}</div>
            <div class="d-flex justify-content-between align-items-center small mt-1">
              ${x.resolved_at ? `<span class="text-success">${tr("عولجت –")} ${esc(x.resolved_by_name || "")}</span>` : `<span class="text-danger">${tr("مفتوحة")}</span>`}
              ${wf.actions.comment ? `<button type="button" class="btn btn-link btn-sm p-0" data-resolve="${esc(x.id)}" data-on="${x.resolved_at ? 0 : 1}">${x.resolved_at ? tr("إعادة فتح") : tr("تمت المعالجة")}</button>` : ""}</div>
          </div>`).join("") : `<div class="small text-muted">${tr("لا توجد ملاحظات.")}</div>`}
        </fieldset>
        <fieldset class="mh-fieldset"><legend>${tr("التكليفات على هذا السيناريو")}</legend>
          ${ctx.has("assignments.manage") && !S.card.basic.archived_at && S.card.basic.data_status !== "approved" ? `<button type="button" class="btn btn-sm btn-outline-primary mb-2" id="c-assign"><i data-lucide="list-plus"></i> ${tr("توزيع تكليف")}</button>` : ""}
          ${wf.assignments.length ? `<ul class="list-unstyled mh-assign-list">${wf.assignments.map((a) => `<li>
            <div class="d-flex justify-content-between"><strong>${esc(a.assignee_name)}</strong>${badge(ASSIGN_STATUS, a.status)}</div>
            <div class="small">${a.sections.map((x) => esc(SECTION_LABELS[x])).join(tr("، "))}</div>
            <div class="small text-muted"><span dir="ltr">${esc(a.assignment_no)}</span> · ${badge(PRIORITY, a.priority)} ${tr("· الموعد:")} ${dueText(a)}</div>
            ${progressBar(a.progress, tr("الإنجاز"))}</li>`).join("")}</ul>` : `<div class="small text-muted">${tr("لا توجد تكليفات.")}</div>`}
        </fieldset>
        <fieldset class="mh-fieldset"><legend>${tr("سجل مسار العمل")}</legend>
          ${wf.history.length ? `<ol class="mh-timeline">${wf.history.map((h) => `<li>
            <div class="fw-semibold">${esc(WF_ACTIONS[h.action])}</div>
            <div class="small text-muted">${esc(h.user_name)} · ${fmtDateTime(h.occurred_at)}${h.completeness_pct !== null ? ` ${tr("· الاكتمال")} ${h.completeness_pct}${tr("٪")}` : ""}</div>
            ${h.comment ? `<div class="small">${esc(h.comment)}</div>` : ""}</li>`).join("")}</ol>` : `<div class="small text-muted">${tr("لم تسجل إجراءات بعد.")}</div>`}
        </fieldset>
      </div>
    </div>`;
  icons(pane);
  pane.querySelectorAll("[data-goto]").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.goto)));
  pane.querySelectorAll("[data-jump]").forEach((b) => b.addEventListener("click", () => {
    const m = c.missing[Number(b.dataset.jump)];
    jumpTo(m.section, m.field);
  }));
  pane.querySelectorAll("[data-flag]").forEach((b) => b.addEventListener("click", () => {
    const m = c.missing[Number(b.dataset.flag)];
    flagField(m.section, m.key, b.dataset.kind);
  }));
  pane.querySelectorAll("[data-unflag]").forEach((b) => b.addEventListener("click", () => {
    const f = c.flagged[Number(b.dataset.unflag)];
    flagField(f.section, f.field, null);
  }));
  pane.querySelectorAll("[data-verify]").forEach((b) => b.addEventListener("click", async () => {
    try {
      await api(`/scenarios/${S.id}/verifications`, { method: "POST", body: { section_code: b.dataset.verify, verified: b.dataset.on === "1" } });
      await refreshCard();
      toast(b.dataset.on === "1" ? tr("سجل التحقق من القسم.") : tr("ألغي التحقق."));
    } catch (err) { toast(validationMessage(err), "error"); }
  }));
  pane.querySelectorAll("[data-resolve]").forEach((b) => b.addEventListener("click", async () => {
    try {
      await api(`/scenarios/${S.id}/comments/${b.dataset.resolve}/resolve`, { method: "POST", body: { resolved: b.dataset.on === "1" } });
      await refreshCard();
    } catch (err) { toast(validationMessage(err), "error"); }
  }));
  const cm = pane.querySelector("#cm-form");
  if (cm) cm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = cm.querySelector("#cm-text").value.trim();
    if (text.length < 2) { toast(tr("اكتب نص الملاحظة."), "error"); return; }
    const btn = cm.querySelector("#cm-save");
    setBusy(btn, true);
    try {
      await api(`/scenarios/${S.id}/comments`, { method: "POST", body: { section_code: cm.querySelector("#cm-sec").value || null, comment: text } });
      toast(tr("أضيفت الملاحظة."));
      await refreshCard();
    } catch (err) { toast(validationMessage(err), "error"); setBusy(btn, false); }
  });
  const asg = pane.querySelector("#c-assign");
  if (asg) asg.addEventListener("click", () => assignmentModal({ scenario: { id: S.id, reference_no: S.card.reference_no, name_ar: S.card.basic.name_ar }, onSaved: refreshCard }));
}

async function refreshCard() {
  S.card = await api(`/scenarios/${S.id}`);
  renderHead();
  TABS.forEach((t) => { if (!S.dirty.has(t.id) && t.id !== "attachments") renderPane(t.id); });
  if (S.tab === "attachments") loadAttachments();
}

async function sendFlag(section, field, flag, note) {
  try {
    await api(`/scenarios/${S.id}/field-flags`, { method: "POST", body: { section_code: section, field_name: field, flag, note: note || null } });
    await refreshCard();
    return true;
  } catch (err) { toast(validationMessage(err), "error"); return false; }
}

function flagField(section, field, flag) {
  if (!flag) { sendFlag(section, field, null); return; }
  const label = flag === "not_available" ? tr("غير متوفر") : tr("لا ينطبق");
  const content = openModal({
    title: `${tr("تحديد الحقل:")} ${label}`,
    body: `<form id="fl-form"><p class="small text-muted">${flag === "not_available"
      ? tr("يعد الحقل مستوفى في نسبة الاكتمال، لكنه لا يحتسب بيانات متحققة.")
      : tr("يستبعد الحقل من حساب نسبة الاكتمال لهذا السيناريو.")}</p>
      <label class="form-label" for="fl-note">${tr("السبب أو الملاحظة")}</label><input class="form-control" id="fl-note" maxlength="500"></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="fl-form" class="btn btn-primary" id="fl-ok">${tr("تأكيد")}</button>`,
  });
  content.querySelector("#fl-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = content.querySelector("#fl-ok");
    setBusy(btn, true);
    if (await sendFlag(section, field, flag, content.querySelector("#fl-note").value.trim())) closeModal();
    else setBusy(btn, false);
  });
}

function wfAction(action) {
  const needComment = action === "return" || action === "reopen";
  const c = S.card.completeness;
  const warn = action === "submit" && c.missing.length
    ? `<div class="alert alert-warning small">${tr("توجد")} ${c.missing.length} ${tr("حقول ناقصة ونسبة الاكتمال")} ${c.overall_pct ?? "—"}${tr("٪. يمكنك الإرسال، وسيطلع المراجع على النواقص.")}</div>` : "";
  const content = openModal({
    title: WF_ACTIONS[action],
    body: `<form id="wf-form" novalidate>${warn}
      ${S.dirty.size ? `<div class="alert alert-danger small">${tr("لديك تعديلات غير محفوظة في بعض التبويبات. احفظها أولا وإلا لن تكون ضمن البطاقة المرسلة.")}</div>` : ""}
      <label class="form-label" for="wf-comment">${needComment ? tr("السبب (إلزامي)") : tr("ملاحظة (اختيارية)")}</label>
      <textarea class="form-control" id="wf-comment" rows="3" maxlength="5000" ${needComment ? "required" : ""}></textarea></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="wf-form" class="btn ${action === "return" ? "btn-danger-mh" : "btn-primary"}" id="wf-ok">${esc(WF_ACTIONS[action])}</button>`,
  });
  const form = content.querySelector("#wf-form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const comment = content.querySelector("#wf-comment").value.trim();
    if (needComment && !comment) { toast(tr("يجب كتابة السبب."), "error"); return; }
    const btn = content.querySelector("#wf-ok");
    setBusy(btn, true);
    try {
      S.card = await api(`/scenarios/${S.id}/workflow`, { method: "POST", body: { action, comment: comment || null, version: S.card.basic.version } });
      closeModal();
      toast(`${tr("تم:")} ${WF_ACTIONS[action]}.`);
      renderHead();
      TABS.forEach((t) => { if (!S.dirty.has(t.id)) renderPane(t.id); });
    } catch (err) {
      toast(err.status === 409 ? tr("تغيرت البطاقة منذ فتحها. حدّث الصفحة ثم أعد المحاولة.") : validationMessage(err), "error");
      setBusy(btn, false);
    }
  });
}

// ------------------------------------------------------------------ 2.0.0: request & study tab, stage actions
function renderRequest() {
  const pane = S.el.querySelector("#pane-request");
  const lc = S.card.lifecycle;
  const data = lc.request;
  const ro = !canEdit("request");
  setDirty("request", false);
  const reason = lc.origin === "inventory" && !data.updated_at
    ? tr("هذه البطاقة لسيناريو قائم سُجل للحصر، ولا يوجد طلب تصميم مرتبط بها.") : "";
  const decided = data.decision ? `<div class="alert ${data.decision === "approved" ? "alert-success" : data.decision === "rejected" ? "alert-danger" : "alert-warning"} small">
      <strong>${tr("قرار الطلب:")}</strong> ${esc(STAGES[{ approved: "approved_for_execution", rejected: "rejected", deferred: "deferred" }[data.decision]][0])}
      ${data.decided_by_name ? ` · ${esc(data.decided_by_name)}` : ""} · ${fmtDateTime(data.decided_at)}
      ${data.decision_reason ? `<div>${tr("السبب:")} ${esc(data.decision_reason)}</div>` : ""}
      ${data.review_date ? `<div>${tr("تاريخ مراجعة الطلب المؤجل:")} ${fmtDate(data.review_date)}</div>` : ""}
      ${data.self_approved ? `<div><span class="mh-badge warn">${tr("اعتماد ذاتي")}</span> ${esc(data.self_approval_reason || "")}</div>` : ""}</div>` : "";
  pane.innerHTML = `
    ${reason ? `<div class="alert alert-light border small">${esc(reason)}</div>` : ""}
    ${ro && !reason ? `<div class="alert alert-light border small mb-3"><i data-lucide="lock"></i> ${tr("عرض فقط:")} ${lc.is_request && !S.ctx.has("requests.study") ? tr("ليست لديك صلاحية دراسة الطلبات.") : tr("السيناريو مؤرشف أو ليست لديك صلاحية التعديل.")}</div>` : ""}
    <div class="mh-section-info small text-muted mb-2">${tr("الجهة الطالبة تحدد في البيانات الإدارية، ومسجل الطلب هو منشئ البطاقة. حالة توثيق البطاقة منفصلة عن قرار الطلب.")}</div>
    ${decided}
    ${data.study_by_name ? `<div class="small text-muted mb-2">${tr("أعد الدراسة:")} ${esc(data.study_by_name)}${data.study_date ? ` · ${fmtDate(data.study_date)}` : ""}</div>` : ""}
    <form class="mh-tab-form" novalidate>
      <div class="mh-conflict"></div>
      ${groupsHtml(REQUEST, data, S.lookups(), { prefix: "request-", readonly: ro })}
      ${ro ? "" : `<div class="mh-save-bar"><span class="small text-muted mh-save-state">${tr("لا توجد تعديلات غير محفوظة.")}</span>
        <button type="submit" class="btn btn-primary"><i data-lucide="save"></i> ${tr("حفظ")} ${tr("الطلب والدراسة")}</button></div>`}
    </form>
    ${lc.origin === "request" ? `<div id="tna-box"></div>` : ""}
    <fieldset class="mh-fieldset"><legend>${tr("سجل مراحل السيناريو")}</legend>
      <div class="table-responsive"><table class="table mh-table"><thead><tr><th>${tr("التاريخ")}</th><th>${tr("الإجراء")}</th><th>${tr("من")}</th><th>${tr("إلى")}</th><th>${tr("المستخدم")}</th><th>${tr("السبب")}</th></tr></thead>
      <tbody>${lc.history.length ? lc.history.map((h) => `<tr><td class="small text-nowrap">${fmtDateTime(h.occurred_at)}</td>
        <td>${esc(STAGE_ACTIONS[h.action] || h.action)}</td><td>${h.from_stage ? stageBadge(h.from_stage) : "—"}</td><td>${stageBadge(h.to_stage)}</td>
        <td>${esc(h.user_name || "—")}</td><td class="small">${esc(h.reason || "")}</td></tr>`).join("")
        : `<tr><td colspan="6">${emptyState(tr("لا توجد حركات."), "history")}</td></tr>`}</tbody></table></div>
    </fieldset>`;
  icons(pane);
  const tnaBox = pane.querySelector("#tna-box");
  if (tnaBox) renderTna(tnaBox, { scenarioId: S.id, onChange: async () => { await loadExtra(); renderHead(); } }).catch((err) => { tnaBox.textContent = validationMessage(err); });
  const form = pane.querySelector("form");
  const mark = () => {
    setDirty("request", true);
    const st = form.querySelector(".mh-save-state");
    if (st) { st.textContent = tr("توجد تعديلات غير محفوظة."); st.classList.add("text-warning-emphasis"); }
  };
  form.addEventListener("input", mark);
  form.addEventListener("change", mark);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    setBusy(btn, true);
    clearErrors(form);
    try {
      S.card = await api(`/scenarios/${S.id}/request`, { method: "PUT", body: { ...collect(form, REQUEST), version: data.version } });
      setDirty("request", false);
      renderHead();
      renderRequest();
      toast(`${tr("تم حفظ")} ${tr("الطلب والدراسة")}.`);
    } catch (err) {
      if (err.status === 409) toast(tr(err.message), "error");
      else { showErrors(form, err); toast(validationMessage(err), "error"); }
    } finally {
      if (btn.isConnected) setBusy(btn, false);
    }
  });
}

function stageAction(action) {
  const lc = S.card.lifecycle;
  const needReason = false; // 2.1.0 (personal use): reasons are optional for every stage action
  const selfWarn = action === "approve" && lc.sod.is_self && lc.sod.mode === "warn";
  const selfBlock = action === "approve" && lc.sod.is_self && lc.sod.mode === "enforce";
  const prio = (S.lookups().options.priority || []);
  const cur = S.card.basic.priority_id || "";
  const content = openModal({
    title: STAGE_ACTIONS[action],
    body: `<form id="st-form" novalidate>
      ${action === "approve" && S.card.lifecycle.request.feasibility ? `<div class="small mb-2">${tr("قرار الجدوى:")} <strong>${esc(FEASIBILITY[S.card.lifecycle.request.feasibility] || "")}</strong></div>` : ""}
      ${selfBlock ? `<div class="alert alert-danger small">${tr("فصل المهام مفعل: لا يجوز لمن سجل الطلب أو أعد دراسته أن يعتمده. يلزم اعتماده من مستخدم آخر.")}</div>` : ""}
      ${action === "approve" ? `<label class="form-label" for="st-priority">${tr("أولوية الطلب")}</label>
        <select class="form-select mb-3" id="st-priority"><option value="">${tr("— اختر —")}</option>
        ${prio.map((o) => `<option value="${esc(o.id)}" ${o.id === cur ? "selected" : ""}>${esc(tn(o))}</option>`).join("")}</select>` : ""}
      <label class="form-label" for="st-reason">${needReason ? tr("السبب (إلزامي)") : tr("ملاحظة (اختيارية)")}</label>
      <textarea class="form-control" id="st-reason" rows="3" maxlength="5000" ${needReason ? "required" : ""}></textarea>
      ${action === "defer" ? `<label class="form-label mt-3" for="st-review">${tr("تاريخ مراجعة الطلب (اختياري)")}</label>
        <input type="date" class="form-control" style="max-width:14rem" id="st-review">
        <div class="form-text">${tr("عند حلول هذا التاريخ يصل تذكير لمن يعتمد الطلبات ولمسجل الطلب.")}</div>` : ""}
      <div id="st-self" class="${selfWarn ? "" : "mh-hidden"} mt-3">
        <div class="alert alert-warning small mb-2">${tr("أنت من سجل هذا الطلب أو أعد دراسته. يسمح بالاعتماد الذاتي بسند مكتوب، ويظهر في البطاقة وقائمة الاعتمادات الذاتية وسجل التدقيق.")}</div>
        <label class="form-label" for="st-self-reason">${tr("سند الاعتماد الذاتي (إلزامي)")}</label>
        <textarea class="form-control" id="st-self-reason" rows="2" maxlength="5000"></textarea>
      </div></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="st-form" class="btn ${action === "approve" ? "btn-gold" : ["reject", "cancel"].includes(action) ? "btn-danger-mh" : "btn-primary"}" id="st-ok" ${selfBlock ? "disabled" : ""}>${esc(STAGE_ACTIONS[action])}</button>`,
  });
  const form = content.querySelector("#st-form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const reason = content.querySelector("#st-reason").value.trim();
    const selfBox = content.querySelector("#st-self");
    const selfReason = content.querySelector("#st-self-reason").value.trim();
    if (needReason && !reason) { toast(tr("يجب كتابة السبب."), "error"); return; }
    if (!selfBox.classList.contains("mh-hidden") && selfReason.length < 5) { toast(tr("اكتب سند الاعتماد الذاتي."), "error"); return; }
    const pr = content.querySelector("#st-priority");
    const btn = content.querySelector("#st-ok");
    setBusy(btn, true);
    try {
      S.card = await api(`/scenarios/${S.id}/stage`, { method: "POST", body: {
        action, version: S.card.lifecycle.request.version, reason: reason || null,
        priority_id: pr && pr.value ? pr.value : null, self_approval_reason: selfReason || null,
        ...(content.querySelector("#st-review") && content.querySelector("#st-review").value ? { review_date: content.querySelector("#st-review").value } : {}),
      } });
      closeModal();
      toast(`${tr("تم:")} ${STAGE_ACTIONS[action]}.`);
      renderHead();
      TABS.forEach((t) => { if (!S.dirty.has(t.id)) renderPane(t.id); });
    } catch (err) {
      setBusy(btn, false);
      if (err.code === "self_approval_reason_required") { selfBox.classList.remove("mh-hidden"); content.querySelector("#st-self-reason").focus(); }
      toast(validationMessage(err), "error");
    }
  });
}

function stageOverride() {
  const content = openModal({
    title: tr("تعديل يدوي لمرحلة السيناريو"),
    body: `<form id="ov-form" novalidate>
      <div class="alert alert-light border small">${tr("للتصحيح فقط. يسجل التعديل في سجل المراحل وسجل التدقيق مع السبب.")}</div>
      <label class="form-label" for="ov-stage">${tr("المرحلة الجديدة")}</label>
      <select class="form-select mb-3" id="ov-stage">${Object.entries(STAGES).map(([k, [l]]) => `<option value="${k}" ${k === S.card.lifecycle.stage ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>
      <label class="form-label" for="ov-reason">${tr("السبب (إلزامي)")}</label>
      <textarea class="form-control" id="ov-reason" rows="3" maxlength="5000" required></textarea></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="ov-form" class="btn btn-primary" id="ov-ok">${tr("حفظ")}</button>`,
  });
  content.querySelector("#ov-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const reason = content.querySelector("#ov-reason").value.trim();
    if (reason.length < 3) { toast(tr("يجب كتابة السبب."), "error"); return; }
    const btn = content.querySelector("#ov-ok");
    setBusy(btn, true);
    try {
      S.card = await api(`/scenarios/${S.id}/stage/override`, { method: "POST", body: { stage: content.querySelector("#ov-stage").value, reason } });
      closeModal();
      toast(tr("تم تعديل المرحلة."));
      renderHead();
      TABS.forEach((t) => { if (!S.dirty.has(t.id)) renderPane(t.id); });
    } catch (err) { setBusy(btn, false); toast(validationMessage(err), "error"); }
  });
}
