import { t as tr, tn } from "../assets/js/i18n.js";
// Shared labels and the assignment form used by the assignments page and the scenario card.
import { api, validationMessage } from "../assets/js/api.js";
import { closeModal, esc, guardModalForm, openModal, setBusy, toast } from "../assets/js/ui.js";

export const SECTION_LABELS = {
  basic: tr("البيانات الأساسية"), administrative: tr("البيانات الإدارية"), training: tr("البيانات التدريبية"),
  design: tr("التصميم والمحتوى"), technical: tr("البيانات الفنية"), usage: tr("الاستخدام والتشغيل"),
  results: tr("النتائج والأثر"), attachments: tr("المرفقات"), review: tr("مراجعة جودة البيانات"),
};
export const ASSIGN_STATUS = {
  new: [tr("جديد"), "role"], in_progress: [tr("قيد التنفيذ"), "warn"], submitted: [tr("مرسل للمراجعة"), "role"],
  returned: [tr("معاد للتعديل"), "danger"], completed: [tr("مكتمل"), "ok"], cancelled: [tr("ملغى"), "off"],
};
export const PRIORITY = { urgent: [tr("عاجلة"), "danger"], high: [tr("مرتفعة"), "warn"], medium: [tr("متوسطة"), "role"], low: [tr("منخفضة"), "off"] };
export const WF_ACTIONS = {
  submit: tr("إرسال للمراجعة"), withdraw: tr("تراجع عن الإرسال"), return: tr("إعادة للتعديل"), forward: tr("رفع للاعتماد"), approve: tr("اعتماد البيانات"), reopen: tr("إعادة فتح البطاقة"),
};

export const badge = (map, code) => {
  const [l, k] = map[code] || [code, "off"];
  return `<span class="mh-badge ${k}">${esc(l)}</span>`;
};

export function progressBar(pct, label = "") {
  if (pct === null || pct === undefined) return `<span class="text-muted small">${tr("غير محدد")}</span>`;
  const cls = pct >= 100 ? "is-done" : pct >= 60 ? "is-mid" : "is-low";
  return `<div class="mh-progress ${cls}" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100" aria-label="${esc(label)}">
    <div class="mh-progress-track"><div class="mh-progress-bar mh-w-${Math.max(0, Math.min(100, Math.round(pct / 5) * 5))}"></div></div><span>${pct}${tr("٪")}</span></div>`;
}

export function dueText(a) {
  if (!a.due_date) return '<span class="text-muted">—</span>';
  if (a.overdue) return `<span class="text-danger fw-semibold">${tr("متأخر")} ${Math.abs(a.days_left)} ${tr("يوم")}</span>`;
  if (a.status === "completed" || a.status === "cancelled") return esc(a.due_date);
  if (a.days_left === 0) return `<span class="text-warning-emphasis fw-semibold">${tr("اليوم")}</span>`;
  return `${esc(a.due_date)} <span class="small text-muted">${tr("(بعد")} ${a.days_left} ${tr("يوم)")}</span>`;
}

// Create (scenario fixed or searchable) or edit an assignment. onSaved() is called after success.
export async function assignmentModal({ assignment = null, scenario = null, onSaved }) {
  const assignees = await api("/assignments/assignees");
  const sel = new Set(assignment ? assignment.sections : []);
  const content = openModal({
    title: assignment ? `${tr("تعديل التكليف")} ${assignment.assignment_no}` : tr("توزيع تكليف جديد"),
    size: "lg",
    body: `<form id="as-form" novalidate class="row g-3">
      <div class="col-12">${assignment || scenario
        ? `<div class="small text-muted">${tr("السيناريو")}</div><div class="fw-semibold">${esc((assignment || {}).scenario_reference_no || scenario.reference_no)} – ${esc((assignment || {}).scenario_name || scenario.name_ar)}</div>`
        : `<label class="form-label" for="as-scen-q">${tr("السيناريو *")}</label>
           <input class="form-control" id="as-scen-q" placeholder="${tr("ابحث بالاسم أو الرقم المرجعي")}" autocomplete="off">
           <select class="form-select mt-2" id="as-scen" size="5" aria-label="${tr("نتائج البحث عن السيناريو")}" required></select>`}</div>
      <div class="col-md-6"><label class="form-label" for="as-user">${tr("الموظف المكلف *")}</label>
        <select class="form-select" id="as-user" ${assignment ? "disabled" : ""} required><option value="">${tr("— اختر —")}</option>
        ${assignees.map((u) => `<option value="${esc(u.id)}" ${assignment && assignment.assignee_id === u.id ? "selected" : ""}>${esc(u.full_name)} (${esc(u.roles.join(tr("، ")))})${u.is_demo ? tr(" – تجريبي") : ""}</option>`).join("")}</select></div>
      <div class="col-md-3"><label class="form-label" for="as-due">${tr("الموعد المستهدف")}</label><input class="form-control" type="date" id="as-due" value="${esc(assignment?.due_date || "")}"></div>
      <div class="col-md-3"><label class="form-label" for="as-pri">${tr("الأولوية")}</label><select class="form-select" id="as-pri">
        ${Object.entries(PRIORITY).map(([k, [l]]) => `<option value="${k}" ${(assignment?.priority || "medium") === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
      <div class="col-12"><div class="form-label">${tr("الأقسام المطلوب استكمالها *")}</div><div class="mh-check-grid" id="as-sections">
        ${Object.entries(SECTION_LABELS).map(([k, l]) => `<div class="form-check"><input class="form-check-input" type="checkbox" id="as-s-${k}" value="${k}" ${sel.has(k) ? "checked" : ""}>
          <label class="form-check-label" for="as-s-${k}">${l}</label></div>`).join("")}</div>
        <div class="form-text" id="as-hint">${tr("تظهر الأقسام المسموحة حسب صلاحيات الموظف.")}</div></div>
      <div class="col-12"><label class="form-label" for="as-desc">${tr("وصف المهمة")}</label><textarea class="form-control" id="as-desc" rows="2" maxlength="5000">${esc(assignment?.description || "")}</textarea></div>
      ${assignment ? `<div class="col-md-6"><label class="form-label" for="as-status">${tr("حالة المهمة")}</label><select class="form-select" id="as-status">
        ${Object.entries(ASSIGN_STATUS).map(([k, [l]]) => `<option value="${k}" ${assignment.status === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
        <div class="col-12"><label class="form-label" for="as-rnotes">${tr("ملاحظات المراجع")}</label><textarea class="form-control" id="as-rnotes" rows="2" maxlength="5000">${esc(assignment.reviewer_notes || "")}</textarea></div>` : ""}
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="as-form" class="btn btn-primary" id="as-save">${tr("حفظ")}</button>`,
  });
  const form = content.querySelector("#as-form");
  const guard = guardModalForm(form);
  const userSel = content.querySelector("#as-user");
  const applyUser = () => {
    const u = assignees.find((x) => x.id === userSel.value);
    content.querySelectorAll("#as-sections input").forEach((cb) => {
      const ok = !u || u.sections.includes(cb.value);
      cb.disabled = !ok;
      if (!ok) cb.checked = false;
    });
  };
  userSel.addEventListener("change", applyUser);
  applyUser();
  const q = content.querySelector("#as-scen-q");
  if (q) {
    const list = content.querySelector("#as-scen");
    let t;
    let seq = 0;
    const search = async () => {
      const mine = ++seq;
      const data = await api("/scenarios", { query: { q: q.value, page_size: 20, sort: "reference_no" } });
      if (mine !== seq) return; // a newer search is in flight
      const keep = list.value;
      const items = data.items.filter((s) => s.data_status !== "approved");
      list.innerHTML = items.map((s) =>
        `<option value="${esc(s.id)}">${esc(s.reference_no)} – ${esc(tn(s))}</option>`).join("");
      if (items.some((s) => s.id === keep)) list.value = keep;
      else if (items.length === 1) list.value = items[0].id;
    };
    q.addEventListener("input", () => { clearTimeout(t); t = setTimeout(search, 300); });
    search();
  }
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const sections = [...content.querySelectorAll("#as-sections input:checked")].map((c) => c.value);
    const body = { sections, description: content.querySelector("#as-desc").value, priority: content.querySelector("#as-pri").value,
      due_date: content.querySelector("#as-due").value || null };
    if (!sections.length) { toast(tr("اختر قسما واحدا على الأقل."), "error"); return; }
    let path = "/assignments";
    let method = "POST";
    if (assignment) {
      path = `/assignments/${assignment.id}`;
      method = "PUT";
      Object.assign(body, { status: content.querySelector("#as-status").value, reviewer_notes: content.querySelector("#as-rnotes").value, version: assignment.version });
    } else {
      body.scenario_id = scenario ? scenario.id : content.querySelector("#as-scen").value;
      body.assignee_id = userSel.value;
      if (!body.scenario_id || !body.assignee_id) { toast(tr("اختر السيناريو والموظف."), "error"); return; }
    }
    const btn = content.querySelector("#as-save");
    setBusy(btn, true);
    try {
      const res = await api(path, { method, body });
      guard.reset();
      closeModal();
      toast(assignment ? tr("تم حفظ التكليف.") : `${tr("تم توزيع التكليف")} ${res.assignment_no}.`);
      if (onSaved) onSaved(res);
    } catch (err) { toast(validationMessage(err), "error"); } finally { setBusy(btn, false); }
  });
}
