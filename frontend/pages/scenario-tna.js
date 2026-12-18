import { t as tr } from "../assets/js/i18n.js";
// 2.1.0: "Training needs analysis" section of the Request & Study tab - TNA versions (draft / approved / superseded),
// a first draft pre-filled from the card, approval with the requesting entity's representative, Word and print.
// The server enforces every rule (immutability, permissions, SoD); buttons only follow its flags.
import { api, download, validationMessage } from "../assets/js/api.js";
import { closeModal, emptyState, esc, fmtDate, fmtDateTime, guardModalForm, icons, openModal, setBusy, toast } from "../assets/js/ui.js";
import { mapBadge } from "./eval-common.js";

const STATUS = { draft: [tr("مسودة"), "warn"], approved: [tr("معتمدة"), "ok"], superseded: [tr("مستبدلة"), "off"] };
let R = null;
const url = (p = "") => `/scenarios/${encodeURIComponent(R.scenarioId)}/tna${p}`;

export async function renderTna(box, { scenarioId, onChange = null }) {
  R = { box, scenarioId, onChange };
  R.data = await api(url());
  if (!box.isConnected) return;
  draw();
}

async function run(btn, call, okMsg) {
  if (btn) setBusy(btn, true);
  try {
    const out = await call();
    R.data = out && out.versions ? out : await api(url());
    closeModal();
    toast(okMsg);
    draw();
    if (R.onChange) R.onChange();
  } catch (err) {
    if (btn && btn.isConnected) setBusy(btn, false);
    toast(validationMessage(err), "error");
  }
}

function draw() {
  const { box, data: d } = R;
  if (!d.available) { box.innerHTML = ""; return; }
  const c = d.can;
  const st = d.status;
  const approved = d.versions.some((v) => v.status === "approved");
  box.innerHTML = `<fieldset class="mh-fieldset" id="tna"><legend>${tr("وثيقة تحليل الاحتياج التدريبي")}</legend>
    <div class="d-flex justify-content-between align-items-center mb-2 flex-wrap gap-2">
      <div class="small">${st.exists ? `${tr("الأقسام المكتملة:")} <strong>${st.filled} / ${st.total}</strong>` : tr("لم تنشأ الوثيقة بعد.")}
        ${approved ? ` · <span class="mh-badge ok">${tr("توجد وثيقة معتمدة")}</span>` : ""}</div>
      ${c.create ? `<button type="button" class="btn btn-sm btn-primary" id="tna-new"><i data-lucide="file-plus"></i> ${approved ? tr("تعديل الوثيقة (إصدار جديد)") : tr("إنشاء الوثيقة (تعبأ من البطاقة)")}</button>` : ""}
    </div>
    <div class="small text-muted mb-2">${tr("تحدد الوثيقة الفجوة في الأداء ولماذا الحل تدريبي وبالواقع الافتراضي. تعتمد مع ممثل الجهة الطالبة قبل قرار الطلب، وأهدافها المعتمدة تعبأ تلقائيا في وثيقة المتطلبات.")}</div>
    ${d.versions.length ? `<div class="table-responsive"><table class="table mh-table mb-0" aria-label="${tr("إصدارات وثيقة الاحتياج التدريبي")}">
      <thead><tr><th>${tr("الإصدار")}</th><th>${tr("الحالة")}</th><th>${tr("ملخص التغيير")}</th><th>${tr("آخر تعديل")}</th><th>${tr("الاعتماد")}</th><th></th></tr></thead>
      <tbody>${d.versions.map((v, i) => `<tr><td class="fw-semibold">${v.version_no}</td>
        <td>${mapBadge(STATUS, v.status)}${v.self_approved ? ` <span class="mh-badge warn" title="${esc(v.self_approval_reason || "")}">${tr("اعتماد ذاتي")}</span>` : ""}</td>
        <td class="small">${esc(v.change_summary || "—")}</td>
        <td class="small">${esc(v.last_edit_by_name || v.created_by_name || "—")}<div class="text-muted">${fmtDateTime(v.updated_at)}</div></td>
        <td class="small">${v.approved_at ? `${esc(v.approved_by_name || "")} · ${fmtDate(v.approved_at)}<div class="text-muted">${tr("ممثل الجهة:")} ${esc(v.entity_approver || "—")}</div>` : "—"}</td>
        <td class="text-nowrap">
          ${v.status === "draft" && c.edit ? `<button type="button" class="btn btn-sm btn-link" data-edit="${i}">${tr("تحرير")}</button>` : `<button type="button" class="btn btn-sm btn-link" data-view="${i}">${tr("عرض")}</button>`}
          ${v.status === "draft" && c.approve ? `<button type="button" class="btn btn-sm btn-gold" data-approve="${i}">${tr("اعتماد")}</button>` : ""}
          ${c.export ? `<button type="button" class="btn btn-sm btn-outline-primary" data-docx="${i}"><i data-lucide="file-text"></i> Word</button>
          <a class="btn btn-sm btn-outline-primary" href="#/tna-print?id=${encodeURIComponent(R.scenarioId)}&tna=${encodeURIComponent(v.id)}" target="_blank" rel="noopener"><i data-lucide="printer"></i> PDF</a>` : ""}
        </td></tr>`).join("")}</tbody></table></div>` : emptyState(tr("لم تنشأ وثيقة الاحتياج التدريبي بعد."), "clipboard-list")}
  </fieldset>`;
  icons(box);
  const nb = box.querySelector("#tna-new");
  if (nb) nb.addEventListener("click", (e) => run(e.currentTarget, () => api(url(), { method: "POST", body: {} }), tr("أنشئت مسودة وثيقة الاحتياج التدريبي.")));
  box.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => editModal(d.versions[+b.dataset.edit])));
  box.querySelectorAll("[data-view]").forEach((b) => b.addEventListener("click", () => viewModal(d.versions[+b.dataset.view])));
  box.querySelectorAll("[data-approve]").forEach((b) => b.addEventListener("click", () => approveModal(d.versions[+b.dataset.approve])));
  box.querySelectorAll("[data-docx]").forEach((b) => b.addEventListener("click", async () => {
    setBusy(b, true);
    try { await download(url(`/${d.versions[+b.dataset.docx].id}/export`)); } catch (err) { toast(validationMessage(err), "error"); }
    setBusy(b, false);
  }));
}

async function editModal(v) {
  let doc;
  try { doc = await api(url(`/${v.id}`)); } catch (err) { toast(validationMessage(err), "error"); return; }
  const content = openModal({
    title: `${tr("تحرير وثيقة الاحتياج التدريبي – الإصدار")} ${doc.version_no}`, size: "xl",
    body: `<form id="tna-form" novalidate>
      <label class="form-label" for="tna-sum">${tr("ملخص التغيير في هذا الإصدار")}</label>
      <input class="form-control mb-3" id="tna-sum" maxlength="5000" value="${esc(doc.change_summary || "")}">
      ${doc.sections.map((s, i) => `<div class="mb-3"><label class="form-label fw-semibold" for="tna-${esc(s.section_code)}">${i + 1}. ${esc(s.title)}
        ${s.is_default ? ` <span class="mh-badge warn">${tr("لم يكتب بعد")}</span>` : ""}</label>
        <textarea class="form-control" id="tna-${esc(s.section_code)}" data-code="${esc(s.section_code)}" data-guide="${s.is_default ? esc(s.body || "") : ""}" dir="auto" rows="4" maxlength="100000"
          placeholder="${s.is_default ? esc(s.body || "") : ""}">${s.is_default ? "" : esc(s.body || "")}</textarea></div>`).join("")}
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="tna-form" class="btn btn-primary" id="tna-ok">${tr("حفظ المسودة")}</button>`,
  });
  const form = content.querySelector("#tna-form");
  guardModalForm(form);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const sections = [...form.querySelectorAll("textarea[data-code]")].map((x) => ({ section_code: x.dataset.code, body: x.value.trim() || x.dataset.guide || null }));
    run(content.querySelector("#tna-ok"), () => api(url(`/${v.id}`), { method: "PUT", body: {
      version: doc.version, change_summary: content.querySelector("#tna-sum").value.trim() || null, sections } }), tr("تم حفظ المسودة."));
  });
}

async function viewModal(v) {
  let doc;
  try { doc = await api(url(`/${v.id}`)); } catch (err) { toast(validationMessage(err), "error"); return; }
  openModal({
    title: `${tr("وثيقة الاحتياج التدريبي – الإصدار")} ${doc.version_no}`, size: "xl",
    body: `<div class="alert alert-light border small"><i data-lucide="lock"></i> ${tr("إصدار معتمد مقفل. للتعديل أنشئ إصدارا جديدا.")}</div>
      ${doc.sections.map((s, i) => `<h4 class="h6 mt-3">${i + 1}. ${esc(s.title)}</h4><div class="mh-pre small" dir="auto">${esc(s.is_default ? "—" : (s.body || "—"))}</div>`).join("")}`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إغلاق")}</button>`,
  });
}

async function approveModal(v) {
  const d = R.data;
  // 2.1.0 (personal use): empty sections are a warning, never a blocker
  const doc = await api(url(`/${v.id}`)).catch(() => null);
  const empty = doc ? doc.sections.filter((s) => s.is_default || !(s.body || "").trim()).map((s) => s.title) : [];
  const self = [v.created_by, v.last_edit_by].includes(d.me);
  const mode = d.sod.mode;
  const content = openModal({
    title: `${tr("اعتماد وثيقة الاحتياج التدريبي – الإصدار")} ${v.version_no}`,
    body: `<form id="ta-form" novalidate>
      <div class="alert alert-warning small">${tr("بعد الاعتماد يقفل الإصدار ولا يعدل حتى من مدير النظام. اطبع الوثيقة ليوقعها ممثل الجهة الطالبة.")}</div>
      ${empty.length ? `<div class="alert alert-light border small">${tr("تنبيه: أقسام لم تكتب بعد:")} ${esc(empty.join("، "))}</div>` : ""}
      <label class="form-label" for="ta-rep">${tr("ممثل الجهة الطالبة الذي اعتمد الوثيقة (اختياري)")}</label>
      <input class="form-control mb-3" id="ta-rep" maxlength="300">
      ${self && mode === "enforce" ? `<div class="alert alert-danger small">${tr("فصل المهام مفعل: لا يجوز لمن أنشأ الوثيقة أو عدلها أن يعتمدها.")}</div>` : ""}
      ${self && mode === "warn" ? `<label class="form-label" for="ta-reason">${tr("أنت من أنشأ هذا الإصدار أو عدله آخر مرة. سند الاعتماد الذاتي (إلزامي)")}</label>
        <textarea class="form-control" id="ta-reason" rows="2" maxlength="2000"></textarea>` : ""}
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="ta-form" class="btn btn-gold" id="ta-ok" ${self && mode === "enforce" ? "disabled" : ""}>${tr("اعتماد الإصدار")}</button>`,
  });
  content.querySelector("#ta-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const rep = content.querySelector("#ta-rep").value.trim();
    const reason = content.querySelector("#ta-reason");
    if (reason && reason.value.trim().length < 5) { toast(tr("اكتب سند الاعتماد الذاتي."), "error"); return; }
    run(content.querySelector("#ta-ok"), () => api(url(`/${v.id}/approve`), { method: "POST", body: {
      version: v.version, entity_approver: rep || null, self_approval_reason: reason ? reason.value.trim() : null } }), tr("تم اعتماد وثيقة الاحتياج التدريبي وقفلها."));
  });
}
