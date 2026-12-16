// Scenario card: ten tabs, each saved independently with optimistic locking and unsaved-change warnings.
import { api, upload, validationMessage } from "../assets/js/api.js";
import {
  clearErrors, collect, collectList, groupsHtml, linkParent, listHtml, listRow, showErrors,
} from "../assets/js/forms.js";
import {
  closeModal, confirmDialog, emptyState, esc, fmtDate, fmtDateTime, fmtNumber, guardModalForm, icons, openModal,
  setBusy, toast,
} from "../assets/js/ui.js";
import {
  IMPACT, IMPACT_AREA, IMPACT_KIND, REF_CATEGORIES, TABS, USAGE_RECORD,
} from "./scenario-fields.js";
import { fetchOptions, statusBadge } from "./scenarios.js";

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
  S = { el, ctx, id, card, dirty: new Set(), tab: params.get("tab") || "basic", attachmentsLoaded: false };
  S.lookups = () => ({ options, departments, refs: S.card.refs, deptLabels: S.card.departments });

  el.innerHTML = `
    <div id="c-head"></div>
    <div class="mh-card mh-tabs-card">
      <div class="mh-tabs-scroll"><ul class="nav nav-tabs mh-tabs" role="tablist">
        ${TABS.map((t, i) => `<li class="nav-item" role="presentation">
          <button class="nav-link" type="button" role="tab" id="tab-${t.id}" data-tab="${t.id}" aria-controls="pane-${t.id}">
            <span class="mh-tab-no">${i + 1}</span> ${esc(t.label)}<span class="mh-dirty-dot mh-hidden" title="تعديلات غير محفوظة" aria-label="تعديلات غير محفوظة"></span></button></li>`).join("")}
      </ul></div>
      <div class="p-3">${TABS.map((t) => `<div class="mh-pane mh-hidden" role="tabpanel" id="pane-${t.id}" aria-labelledby="tab-${t.id}"></div>`).join("")}</div>
    </div>`;
  renderHead();
  TABS.forEach((t) => renderPane(t.id));
  el.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));
  showTab(TABS.some((t) => t.id === S.tab) ? S.tab : "basic");
}

function canEdit(section) { return !!S.card.permissions[section]; }

function renderHead() {
  const b = S.card.basic;
  const p = S.card.permissions;
  const head = S.el.querySelector("#c-head");
  const archived = !!b.archived_at;
  head.innerHTML = `
    ${archived ? `<div class="alert alert-warning d-flex align-items-center gap-2"><i data-lucide="archive"></i>
      هذا السيناريو مؤرشف منذ ${fmtDateTime(b.archived_at)}، ولا يمكن تعديله إلا بعد استعادته.</div>` : ""}
    <div class="mh-page-head mh-card-hero">
      <div class="d-flex gap-3 align-items-center">
        ${S.card.cover_attachment_id ? `<img class="mh-cover" alt="الصورة التعريفية" src="/api/attachments/${esc(S.card.cover_attachment_id)}/download?inline=1">`
          : '<div class="mh-cover mh-cover-empty"><i data-lucide="box"></i></div>'}
        <div>
          <div class="small text-muted" dir="ltr">${esc(S.card.reference_no)}</div>
          <h1>${esc(b.name_ar)}</h1>
          <div class="d-flex flex-wrap gap-2 align-items-center mt-1 small">
            ${statusBadge(b.data_status)}
            ${b.is_demo ? '<span class="mh-badge demo">بيانات تجريبية</span>' : ""}
            <span class="text-muted">أنشئ ${fmtDateTime(b.created_at)}${b.created_by_name ? ` بواسطة ${esc(b.created_by_name)}` : ""}</span>
            <span class="text-muted">· آخر تحديث ${fmtDateTime(b.updated_at)}${b.updated_by_name ? ` بواسطة ${esc(b.updated_by_name)}` : ""}</span>
          </div>
        </div>
      </div>
      <div class="d-flex gap-2">
        <a class="btn btn-outline-secondary" href="#/scenarios"><i data-lucide="arrow-right"></i> السجل</a>
        <button type="button" class="btn btn-outline-primary" id="c-print"><i data-lucide="printer"></i> طباعة</button>
        ${p.archive ? (archived
          ? '<button type="button" class="btn btn-outline-primary" id="c-restore"><i data-lucide="archive-restore"></i> استعادة</button>'
          : '<button type="button" class="btn btn-danger-mh" id="c-archive"><i data-lucide="archive"></i> أرشفة</button>') : ""}
      </div>
    </div>`;
  icons(head);
  head.querySelector("#c-print").addEventListener("click", () => window.print());
  const arch = head.querySelector("#c-archive");
  if (arch) arch.addEventListener("click", () => archiveAction("archive"));
  const rest = head.querySelector("#c-restore");
  if (rest) rest.addEventListener("click", () => archiveAction("restore"));
}

async function archiveAction(action) {
  const ok = await confirmDialog(action === "archive"
    ? { title: "أرشفة السيناريو", message: "سيخفى السيناريو من السجل الحالي ويمنع تعديله، ويمكن استعادته لاحقا. هل تريد المتابعة؟", confirmText: "أرشفة", danger: true }
    : { title: "استعادة السيناريو", message: "سيعود السيناريو إلى السجل الحالي ويصبح قابلا للتعديل.", confirmText: "استعادة" });
  if (!ok) return;
  try {
    await api(`/scenarios/${S.id}/${action}`, { method: "POST", body: { version: S.card.basic.version } });
    toast(action === "archive" ? "تمت أرشفة السيناريو." : "تمت استعادة السيناريو.");
    await reload();
  } catch (err) { toast(validationMessage(err), "error"); }
}

async function reload(keepDirty = true) {
  const card = await api(`/scenarios/${S.id}`);
  S.card = card;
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
  if (tab.phase) {
    pane.innerHTML = `<div class="mh-placeholder py-4"><div class="mh-ph-icon"><i data-lucide="${tab.icon}"></i></div>
      <h2 class="h5">${esc(tab.label)}</h2>
      <p class="text-muted mb-0">يتاح هذا التبويب في المرحلة الرابعة من التطوير (التقييم والتحسين). لا تعرض بيانات افتراضية هنا.</p></div>`;
    icons(pane);
    return;
  }
  if (id === "attachments") { pane.innerHTML = '<div class="mh-loading">جار التحميل...</div>'; S.attachmentsLoaded = false; if (S.tab === id) loadAttachments(); return; }
  setDirty(id, false);
  const ro = !canEdit(id);
  const data = id === "basic" ? S.card.basic : S.card.sections[id];
  const lk = S.lookups();
  pane.innerHTML = `
    ${ro ? `<div class="alert alert-light border small mb-3"><i data-lucide="lock"></i> ${S.card.basic.archived_at ? "السيناريو مؤرشف." : "عرض فقط: ليست لديك صلاحية تعديل هذا التبويب."}</div>` : ""}
    ${id !== "basic" && !data.updated_at ? '<div class="small text-muted mb-2">لم يتم إدخال بيانات هذا التبويب بعد.</div>' : ""}
    ${id !== "basic" && data.updated_at ? `<div class="small text-muted mb-2">آخر حفظ لهذا التبويب: ${fmtDateTime(data.updated_at)}</div>` : ""}
    <form class="mh-tab-form" novalidate>
      <div class="mh-conflict"></div>
      ${groupsHtml(tab.groups, data, lk, { prefix: `${id}-`, readonly: ro })}
      ${(tab.lists || []).map((l) => listHtml(l, data[l.name], lk, ro)).join("")}
      ${ro ? "" : `<div class="mh-save-bar"><span class="small text-muted mh-save-state">لا توجد تعديلات غير محفوظة.</span>
        <button type="submit" class="btn btn-primary"><i data-lucide="save"></i> حفظ ${esc(tab.label)}</button></div>`}
    </form>
    ${id === "usage" ? '<div id="usage-records"></div>' : ""}
    ${id === "results" ? '<div id="impact-records"></div>' : ""}`;
  icons(pane);
  const form = pane.querySelector("form");
  if (id === "basic") linkParent(form, "main_category_id", "sub_category_id");
  const mark = () => {
    setDirty(id, true);
    const st = form.querySelector(".mh-save-state");
    if (st) { st.textContent = "توجد تعديلات غير محفوظة."; st.classList.add("text-warning-emphasis"); }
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
  if (id === "usage") renderUsageRecords();
  if (id === "results") renderImpactRecords();
}

async function saveTab(id, form) {
  const tab = TABS.find((t) => t.id === id);
  const version = id === "basic" ? S.card.basic.version : S.card.sections[id].version;
  const body = { ...collect(form, tab.groups), version };
  (tab.lists || []).forEach((l) => { body[l.name] = collectList(form, l); });
  if (id === "basic" && !body.name_ar) {
    showErrors(form, { details: [{ field: "body.name_ar", message: "اسم السيناريو بالعربية مطلوب" }] });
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
    toast(`تم حفظ ${tab.label}.`);
  } catch (err) {
    if (err.status === 409) {
      const box = form.querySelector(".mh-conflict");
      box.innerHTML = `<div class="alert alert-warning d-flex flex-wrap gap-2 align-items-center">
        <span>${esc(err.message)} لم تحفظ تعديلاتك.</span>
        <button type="button" class="btn btn-sm btn-outline-primary">تحميل أحدث نسخة (تلغى تعديلاتك في هذا التبويب)</button></div>`;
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
  const stat = (label, v, suffix = "") => `<div class="mh-mini-stat"><div class="v">${v === null || v === undefined ? '<span class="text-muted small">لم يتم القياس</span>' : fmtNumber(v) + suffix}</div><div class="l">${label}</div></div>`;
  box.innerHTML = `
    <fieldset class="mh-fieldset"><legend>إحصائيات الاستخدام (محسوبة من السجلات)</legend>
      <div class="mh-mini-stats">
        ${stat("عدد الجلسات", sm.sessions_total)}${stat("عدد المتدربين", sm.trainees_total)}${stat("الساعات التدريبية", sm.hours_total)}
        ${stat("مرات التشغيل", sm.runs_total)}${stat("عدد الدورات", sm.courses_total)}${stat("متوسط مدة الجلسة (ساعة)", sm.avg_session_hours)}
        <div class="mh-mini-stat"><div class="v">${sm.last_used ? fmtDate(sm.last_used) : '<span class="text-muted small">غير متوفر</span>'}</div><div class="l">آخر استخدام</div></div>
      </div>
    </fieldset>
    <fieldset class="mh-fieldset"><legend>سجلات الاستخدام الشهرية والجلسات</legend>
      ${edit ? '<button type="button" class="btn btn-sm btn-outline-primary mb-2" id="u-add"><i data-lucide="plus"></i> إضافة سجل استخدام</button>' : ""}
      <div class="table-responsive"><table class="table mh-table"><thead><tr><th>النوع</th><th>الفترة</th><th>الجلسات</th><th>المتدربون</th><th>المدربون</th><th>الساعات</th><th>التشغيل</th><th>المكان</th><th></th></tr></thead>
      <tbody>${recs.length ? recs.map((r, i) => `<tr>
        <td>${r.record_type === "monthly" ? "شهري" : "جلسة"}</td>
        <td class="small text-nowrap">${fmtDate(r.period_start)}${r.period_end && r.period_end !== r.period_start ? ` – ${fmtDate(r.period_end)}` : ""}</td>
        <td>${num(r.sessions_count)}</td><td>${num(r.trainees_count)}</td><td>${num(r.trainers_count)}</td><td>${num(r.training_hours)}</td><td>${num(r.runs_count)}</td>
        <td>${esc(r.location || "—")}</td>
        <td class="text-nowrap">${edit ? `<button type="button" class="btn btn-sm btn-link" data-edit="${i}">تعديل</button><button type="button" class="btn btn-sm btn-link text-danger" data-del="${i}">حذف</button>` : ""}</td>
      </tr>`).join("") : `<tr><td colspan="9">${emptyState("لا توجد سجلات استخدام.", "activity")}</td></tr>`}</tbody></table></div>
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
    <fieldset class="mh-fieldset"><legend>المخرجات والنتائج والأثر</legend>
      <p class="small text-muted">يميز السجل بين المخرج والنتيجة والأثر، ولا يقبل أي سجل دون دليل.</p>
      ${edit ? '<button type="button" class="btn btn-sm btn-outline-primary mb-2" id="i-add"><i data-lucide="plus"></i> إضافة سجل</button>' : ""}
      <div class="table-responsive"><table class="table mh-table"><thead><tr><th>النوع</th><th>المجال</th><th>الوصف</th><th>القيمة</th><th>الدليل</th><th>مصدر البيانات</th><th></th></tr></thead>
      <tbody>${recs.length ? recs.map((r, i) => `<tr>
        <td><span class="mh-badge role">${esc(IMPACT_KIND[r.record_kind])}</span></td><td>${esc(IMPACT_AREA[r.impact_area])}</td>
        <td>${esc(r.description)}</td><td>${r.value_amount !== null && r.value_amount !== undefined ? `${fmtNumber(r.value_amount)} ${esc(r.value_unit || "")}` : '<span class="text-muted">—</span>'}</td>
        <td class="small">${esc(r.evidence)}</td><td class="small">${esc(r.data_source || "—")}</td>
        <td class="text-nowrap">${edit ? `<button type="button" class="btn btn-sm btn-link" data-edit="${i}">تعديل</button><button type="button" class="btn btn-sm btn-link text-danger" data-del="${i}">حذف</button>` : ""}</td>
      </tr>`).join("") : `<tr><td colspan="7">${emptyState("لم تسجل مخرجات أو نتائج أو أثر.", "award")}</td></tr>`}</tbody></table></div>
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
  const title = kind === "usage" ? (rec ? "تعديل سجل استخدام" : "إضافة سجل استخدام") : (rec ? "تعديل سجل" : "إضافة مخرج أو نتيجة أو أثر");
  const content = openModal({
    title, size: "lg",
    body: `<form id="rec-form" novalidate>${groupsHtml(groups, rec || {}, S.lookups(), { prefix: "m-" })}</form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">إلغاء</button>
      <button type="submit" form="rec-form" class="btn btn-primary" id="rec-save">حفظ</button>`,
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
      toast("تم الحفظ.");
      await refreshRecords(kind);
    } catch (err) {
      showErrors(form, err);
      toast(validationMessage(err), "error");
    } finally { setBusy(btn, false); }
  });
}

async function deleteRecord(kind, rec) {
  const ok = await confirmDialog({ title: "حذف السجل", message: "سيحذف السجل من البطاقة ويبقى محفوظا في سجل التدقيق. هل تريد المتابعة؟", confirmText: "حذف", danger: true });
  if (!ok) return;
  const base = kind === "usage" ? "usage-records" : "impact-records";
  try {
    await api(`/scenarios/${S.id}/${base}/${rec.id}/archive`, { method: "POST", body: { version: rec.version } });
    toast("تم حذف السجل.");
    await refreshRecords(kind);
  } catch (err) { toast(validationMessage(err), "error"); }
}

async function refreshRecords(kind) {
  const card = await api(`/scenarios/${S.id}`);
  S.card.usage_records = card.usage_records;
  S.card.usage_summary = card.usage_summary;
  S.card.impact_records = card.impact_records;
  S.card.basic = card.basic;
  renderHead();
  if (kind === "usage") renderUsageRecords(); else renderImpactRecords();
}

// ------------------------------------------------------------------ attachments (tab 10)
const fmtSize = (b) => (b >= 1048576 ? `${(b / 1048576).toFixed(1)} م.ب` : `${Math.max(1, Math.round(b / 1024))} ك.ب`);

async function loadAttachments() {
  S.attachmentsLoaded = true;
  const pane = S.el.querySelector("#pane-attachments");
  const p = S.card.permissions;
  if (!p.view_documents) {
    pane.innerHTML = emptyState("ليست لديك صلاحية الاطلاع على الوثائق.", "lock");
    icons(pane);
    return;
  }
  const items = await api(`/scenarios/${S.id}/attachments`);
  const docTypes = S.lookups().options.document_type || [];
  const me = S.ctx.me.id;
  const canDel = (a) => !S.card.basic.archived_at && (S.ctx.has("scenarios.edit") || (S.ctx.has("documents.upload") && a.created_by === me));
  pane.innerHTML = `
    ${p.upload ? `<form class="mh-fieldset" id="up-form"><legend>رفع مرفق جديد</legend>
      <div class="row g-3 align-items-end">
        <div class="col-md-4"><label class="form-label" for="up-file">الملف</label><input class="form-control" type="file" id="up-file" name="file" required
          accept=".pdf,.png,.jpg,.jpeg,.webp,.docx,.xlsx,.pptx,.doc,.xls,.ppt,.txt,.csv"></div>
        <div class="col-md-3"><label class="form-label" for="up-type">تصنيف الوثيقة</label><select class="form-select" id="up-type" name="document_type_id">
          <option value="">— اختر —</option>${docTypes.map((d) => `<option value="${esc(d.id)}">${esc(d.name_ar)}</option>`).join("")}</select></div>
        <div class="col-md-3"><label class="form-label" for="up-desc">وصف</label><input class="form-control" id="up-desc" name="description" maxlength="500"></div>
        <div class="col-md-2"><div class="form-check"><input class="form-check-input" type="checkbox" id="up-cover" name="is_cover" value="true">
          <label class="form-check-label" for="up-cover">صورة تعريفية</label></div></div>
      </div>
      <div class="d-flex justify-content-between align-items-center mt-2">
        <span class="small text-muted">الأنواع المسموحة: PDF، صور، Word، Excel، PowerPoint، نص، CSV. الحد الأقصى ${MAX_MB} ميجابايت. لا ترفع الملفات المصدرية الكبيرة.</span>
        <button class="btn btn-primary" type="submit" id="up-btn"><i data-lucide="upload"></i> رفع</button></div>
    </form>` : ""}
    <div class="table-responsive"><table class="table mh-table" aria-label="المرفقات"><thead><tr><th>الملف</th><th>التصنيف</th><th>الحجم</th><th>رفع بواسطة</th><th>التاريخ</th><th></th></tr></thead>
    <tbody>${items.length ? items.map((a) => `<tr>
      <td><a href="/api/attachments/${esc(a.id)}/download" download>${esc(a.original_name)}</a>
        ${a.is_cover ? ' <span class="mh-badge role">صورة تعريفية</span>' : ""}${a.description ? `<div class="small text-muted">${esc(a.description)}</div>` : ""}</td>
      <td>${esc(a.document_type || "—")}</td><td class="small" dir="ltr">${esc(a.extension.toUpperCase())} · ${fmtSize(a.size_bytes)}</td>
      <td>${esc(a.uploaded_by || "—")}</td><td class="small text-nowrap">${fmtDateTime(a.created_at)}</td>
      <td>${canDel(a) ? `<button type="button" class="btn btn-sm btn-link text-danger" data-del="${esc(a.id)}">حذف</button>` : ""}</td>
    </tr>`).join("") : `<tr><td colspan="6">${emptyState("لا توجد مرفقات.", "paperclip")}</td></tr>`}</tbody></table></div>`;
  icons(pane);
  const form = pane.querySelector("#up-form");
  if (form) form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const file = form.querySelector("#up-file").files[0];
    if (!file) { toast("اختر ملفا أولا.", "error"); return; }
    if (file.size > MAX_MB * 1048576) { toast(`حجم الملف يتجاوز ${MAX_MB} ميجابايت.`, "error"); return; }
    const fd = new FormData();
    fd.append("file", file);
    const t = form.querySelector("#up-type").value;
    if (t) fd.append("document_type_id", t);
    const d = form.querySelector("#up-desc").value.trim();
    if (d) fd.append("description", d);
    fd.append("is_cover", form.querySelector("#up-cover").checked ? "true" : "false");
    const btn = form.querySelector("#up-btn");
    setBusy(btn, true, "جار الرفع...");
    try {
      await upload(`/scenarios/${S.id}/attachments`, fd);
      toast("تم رفع المرفق.");
      await reload();
    } catch (err) {
      toast(validationMessage(err), "error");
      setBusy(btn, false);
    }
  });
  pane.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
    const ok = await confirmDialog({ title: "حذف المرفق", message: "سيحذف المرفق من البطاقة ويبقى أثره في سجل التدقيق.", confirmText: "حذف", danger: true });
    if (!ok) return;
    try {
      await api(`/attachments/${b.dataset.del}/archive`, { method: "POST" });
      toast("تم حذف المرفق.");
      await reload();
    } catch (err) { toast(validationMessage(err), "error"); }
  }));
}
