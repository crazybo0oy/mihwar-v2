import { t as tr } from "../assets/js/i18n.js";
// 2.0.0-b3: "SRS & Storyboard" section of the Development tab - requirements document versions (draft / approved /
// superseded), approval against a closed requirements-approval meeting, Word export and print view, and the
// storyboard editor (scenes with image, interactions, decision points, feedback).
// The server enforces every rule (immutability, permissions, SoD, image types); buttons only follow its flags.
import { api, download, upload, validationMessage } from "../assets/js/api.js";
import { closeModal, confirmDialog, emptyState, esc, fmtDate, fmtDateTime, guardModalForm, icons, openModal, setBusy, toast } from "../assets/js/ui.js";
import { numbered, sectionLabel, SOURCE } from "./srs-common.js";
import { mapBadge } from "./eval-common.js";

const STATUS = { draft: [tr("مسودة"), "warn"], approved: [tr("معتمدة"), "ok"], superseded: [tr("مستبدلة"), "off"] };
const SCENE_TEXT = [["description", tr("وصف المشهد")], ["interactions", tr("التفاعلات")], ["decision_points", tr("نقاط القرار")],
  ["feedback", tr("التغذية الراجعة")], ["notes", tr("ملاحظات")]];
let R = null;

export async function renderSrs(box, { scenarioId, changeId = null }) {
  R = { box, scenarioId, changeId };
  R.data = await api(url("/srs"));
  if (!box.isConnected) return;
  draw();
}

// 2.0.0-b4: within a major change request every call carries its id (records linked by change_req_id)
const url = (p = "") => `/scenarios/${encodeURIComponent(R.scenarioId)}${p}${R.changeId && !p.startsWith("/attachments") && !p.endsWith("/export") ? `?change_req_id=${encodeURIComponent(R.changeId)}` : ""}`;

async function run(btn, call, okMsg) {
  if (btn) setBusy(btn, true);
  try {
    const out = await call();
    if (out && out.versions) R.data = out; else R.data = await api(url("/srs"));
    closeModal();
    toast(okMsg);
    draw();
    return true;
  } catch (err) {
    if (btn && btn.isConnected) setBusy(btn, false);
    toast(validationMessage(err), "error");
    return false;
  }
}

function draw() {
  const { box, data: d } = R;
  if (!d.available) {
    box.innerHTML = "";
    return;
  }
  const c = d.can;
  const approvedExists = d.versions.some((v) => v.status === "approved");
  box.innerHTML = `
    <div class="mh-card p-3 mb-3">
      <div class="d-flex justify-content-between align-items-center mb-2 flex-wrap gap-2">
        <h2 class="h6 mb-0">${tr("وثيقة المتطلبات (SRS) – الإصدارات (")}${d.versions.length})</h2>
        ${c.create ? `<button type="button" class="btn btn-sm btn-primary" id="srs-new"><i data-lucide="file-plus"></i> ${approvedExists ? tr("تعديل الوثيقة (إصدار جديد)") : tr("إنشاء مسودة الوثيقة")}</button>` : ""}
      </div>
      <div class="small text-muted mb-2">${tr("الإصدار المعتمد مقفل ولا يعدل حتى من مدير النظام، وأي تعديل بعده ينشئ مسودة جديدة. يمكن ربط الاعتماد باجتماع اعتماد المتطلبات (اختياري). قفل الوثيقة مستقل عن حالة توثيق البطاقة.")}</div>
      ${d.versions.length ? `<div class="table-responsive"><table class="table mh-table mb-0" aria-label="${tr("إصدارات وثيقة المتطلبات")}">
        <thead><tr><th>${tr("الإصدار")}</th><th>${tr("الحالة")}</th><th>${tr("ملخص التغيير")}</th><th>${tr("أنشأه / آخر تعديل")}</th><th>${tr("الاعتماد")}</th><th></th></tr></thead>
        <tbody>${d.versions.map((v, i) => `<tr>
          <td class="fw-semibold">${v.version_no} <span class="mh-badge role">${v.language === "en" ? "EN" : tr("عربي")}</span></td>
          <td>${mapBadge(STATUS, v.status)}${v.self_approved ? ` <span class="mh-badge warn" title="${esc(v.self_approval_reason || "")}">${tr("اعتماد ذاتي")}</span>` : ""}</td>
          <td class="small">${esc(v.change_summary || "—")}</td>
          <td class="small">${esc(v.created_by_name || "—")}<div class="text-muted">${esc(v.last_edit_by_name || "")} · ${fmtDateTime(v.updated_at)}</div></td>
          <td class="small">${v.approved_at ? `${esc(v.approved_by_name || "")} · ${fmtDate(v.approved_at)}<div class="text-muted">${tr("ممثل الجهة:")} ${esc(v.entity_approver || "—")}</div>` : "—"}</td>
          <td class="text-nowrap">
            ${v.status === "draft" && c.edit ? `<button type="button" class="btn btn-sm btn-link" data-edit="${i}">${tr("تحرير")}</button>` : `<button type="button" class="btn btn-sm btn-link" data-view="${i}">${tr("عرض")}</button>`}
            ${v.status === "draft" && c.approve ? `<button type="button" class="btn btn-sm btn-gold" data-approve="${i}">${tr("اعتماد")}</button>` : ""}
            ${v.status === "approved" && c.approve ? `<button type="button" class="btn btn-sm btn-link text-danger" data-unapprove="${i}">${tr("إلغاء الاعتماد")}</button>` : ""}
            ${c.export ? `<button type="button" class="btn btn-sm btn-outline-primary" data-docx="${i}" title="${tr("تصدير Word")}"><i data-lucide="file-text"></i> Word</button>
            <a class="btn btn-sm btn-outline-primary" href="#/srs-print?id=${encodeURIComponent(R.scenarioId)}&srs=${encodeURIComponent(v.id)}" title="${tr("طباعة / PDF")}"><i data-lucide="printer"></i> PDF</a>` : ""}
          </td></tr>`).join("")}</tbody></table></div>` : emptyState(tr("لم تنشأ وثيقة المتطلبات بعد."), "file-text")}
    </div>
    ${storyboardHtml(d)}`;
  icons(box);
  const on = (sel, fn) => { const b = box.querySelector(sel); if (b) b.addEventListener("click", fn); };
  on("#srs-new", () => newModal(d));
  box.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => editModal(d.versions[+b.dataset.edit])));
  box.querySelectorAll("[data-view]").forEach((b) => b.addEventListener("click", () => viewModal(d.versions[+b.dataset.view])));
  box.querySelectorAll("[data-approve]").forEach((b) => b.addEventListener("click", () => approveModal(d.versions[+b.dataset.approve])));
  box.querySelectorAll("[data-unapprove]").forEach((b) => b.addEventListener("click", async () => {
    const v = d.versions[+b.dataset.unapprove];
    if (!(await confirmDialog({ title: tr("إلغاء الاعتماد"), message: tr("يعود هذا الإصدار مسودة قابلة للتعديل، ويسجل ذلك في سجل التدقيق."), danger: true }))) return;
    run(b, () => api(url(`/srs/${v.id}/unapprove`), { method: "POST", body: { version: v.version } }), tr("تم إلغاء الاعتماد."));
  }));
  box.querySelectorAll("[data-docx]").forEach((b) => b.addEventListener("click", async () => {
    const v = d.versions[+b.dataset.docx];
    setBusy(b, true);
    try { await download(url(`/srs/${v.id}/export`), { format: "docx" }); } catch (err) { toast(validationMessage(err), "error"); }
    setBusy(b, false);
  }));
  bindStoryboard();
}

// ------------------------------------------------------------------ versions
// 2.1.0: each version has its own language; Arabic is the default, English stays available.
function newModal(d) {
  const last = d.versions[0];
  const lang = last ? last.language : "ar";
  const content = openModal({
    title: tr("إنشاء مسودة الوثيقة"),
    body: `<fieldset><legend class="form-label fs-6">${tr("لغة الوثيقة")}</legend>
        <div class="form-check"><input class="form-check-input" type="radio" name="srs-lang" id="srs-lang-ar" value="ar" ${lang !== "en" ? "checked" : ""}>
          <label class="form-check-label" for="srs-lang-ar">${tr("عربي (الصفحة من اليمين)")}</label></div>
        <div class="form-check"><input class="form-check-input" type="radio" name="srs-lang" id="srs-lang-en" value="en" ${lang === "en" ? "checked" : ""}>
          <label class="form-check-label" for="srs-lang-en">${tr("إنجليزي (للموردين والمبرمجين، مع الخطوات وصفحة الاعتماد بالعربية)")}</label></div></fieldset>
      <div class="small text-muted mt-2">${tr("تتغير عناوين الأقسام والنصوص الثابتة واتجاه الصفحة حسب اللغة. الإصدارات المعتمدة السابقة لا تتغير.")}</div>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="button" class="btn btn-primary" id="srs-new-go"><i data-lucide="file-plus"></i> ${tr("إنشاء")}</button>`,
  });
  content.querySelector("#srs-new-go").addEventListener("click", (e) => {
    const language = content.querySelector('input[name="srs-lang"]:checked').value;
    run(e.currentTarget, () => api(url("/srs"), { method: "POST", body: { language } }), tr("أنشئت مسودة جديدة لوثيقة المتطلبات."));
  });
}

async function editModal(v) {
  let doc;
  try { doc = await api(url(`/srs/${v.id}`)); } catch (err) { toast(validationMessage(err), "error"); return; }
  const content = openModal({
    title: `${tr("تحرير مسودة وثيقة المتطلبات – الإصدار")} ${doc.version_no}`, size: "xl",
    body: `<form id="srs-form" novalidate>
      <label class="form-label" for="srs-sum">${tr("ملخص التغيير في هذا الإصدار")}</label>
      <input class="form-control mb-3" id="srs-sum" maxlength="5000" value="${esc(doc.change_summary || "")}">
      ${numbered(doc.sections).map((c) => `<h3 class="h6 mt-4 mb-2 mh-srs-chapter">${c.chapter}. ${esc(c.title)}</h3>
        ${c.sections.map((s) => `<div class="mb-3"><label class="form-label fw-semibold d-flex flex-wrap gap-2 align-items-center" for="srs-${esc(s.section_code)}">
          <span>${s.no} ${esc(sectionLabel(s))}</span>${SOURCE[s.source] ? `<span class="mh-badge ${SOURCE[s.source][1]}">${SOURCE[s.source][0]}</span>` : ""}</label>
          <textarea class="form-control" id="srs-${esc(s.section_code)}" data-code="${esc(s.section_code)}" dir="auto" rows="${s.source === "fixed" ? 3 : 4}" maxlength="100000">${esc(s.body || "")}</textarea></div>`).join("")}`).join("")}
      <div class="small text-muted mb-1">${tr("الغلاف وسجل الإصدارات والفهرس وصفحة الاعتماد بالتوقيعات تولد تلقائيا عند التصدير.")}</div>
      <div class="small text-muted">${tr("ملحق المخطط القصصي يؤخذ من قائمة المشاهد ويجمد عند الاعتماد.")}</div>
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="srs-form" class="btn btn-primary" id="srs-ok">${tr("حفظ المسودة")}</button>`,
  });
  const form = content.querySelector("#srs-form");
  guardModalForm(form);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const sections = [...form.querySelectorAll("textarea[data-code]")].map((x) => ({ section_code: x.dataset.code, body: x.value.trim() || null }));
    run(content.querySelector("#srs-ok"), () => api(url(`/srs/${v.id}`), { method: "PUT", body: {
      version: doc.version, change_summary: content.querySelector("#srs-sum").value.trim() || null, sections } }), tr("تم حفظ المسودة."));
  });
}

async function viewModal(v) {
  let doc;
  try { doc = await api(url(`/srs/${v.id}`)); } catch (err) { toast(validationMessage(err), "error"); return; }
  openModal({
    title: `${tr("وثيقة المتطلبات – الإصدار")} ${doc.version_no}`, size: "xl",
    body: `<div class="alert alert-light border small"><i data-lucide="lock"></i> ${tr("إصدار معتمد مقفل. للتعديل أنشئ إصدارا جديدا.")}
        ${doc.content_sha256 ? `<div class="mt-1">${tr("بصمة المحتوى:")} <code dir="ltr">${esc(doc.content_sha256)}</code></div>` : ""}
        ${doc.minutes_sha256 ? `<div>${tr("بصمة المحضر الموقع:")} <code dir="ltr">${esc(doc.minutes_sha256)}</code> ${doc.minutes_att_id ? `<a href="/api/attachments/${esc(doc.minutes_att_id)}/download">${esc(doc.minutes_name || tr("المحضر"))}</a>` : ""}</div>` : ""}</div>
      ${numbered(doc.sections).map((c) => `<h3 class="h6 mt-3 mh-srs-chapter">${c.chapter}. ${esc(c.title)}</h3>
        ${c.sections.map((s) => `<h4 class="h6 mt-2">${s.no} ${esc(sectionLabel(s))}</h4><div class="mh-pre small" dir="auto">${esc(s.body || "—")}</div>`).join("")}`).join("")}
      <h3 class="h6 mt-3">${tr("ملحق: المخطط القصصي (")}${doc.scenes.length})</h3>
      ${doc.scenes.map((s, i) => `<div class="small"><strong>${i + 1}. ${esc(s.title)}</strong>${s.image_name ? ` · ${esc(s.image_name)}` : ""}</div>`).join("") || `<div class="text-muted small">${tr("لا توجد مشاهد.")}</div>`}`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إغلاق")}</button>`,
  });
}

function approveModal(v) {
  const d = R.data;
  const self = [v.created_by, v.last_edit_by].includes(d.me);
  const mode = d.sod.mode;
  const content = openModal({
    title: `${tr("اعتماد وثيقة المتطلبات – الإصدار")} ${v.version_no}`,
    body: `<form id="sa-form" novalidate>
      <div class="alert alert-warning small">${tr("بعد الاعتماد يقفل الإصدار ويجمد المخطط القصصي، ولا يعدل حتى من مدير النظام.")}</div>
      ${d.meetings.length ? `<label class="form-label" for="sa-mtg">${tr("اجتماع اعتماد المتطلبات (اختياري)")}</label>
        <select class="form-select mb-3" id="sa-mtg"><option value="">${tr("— بدون اجتماع —")}</option>${d.meetings.map((m) => `<option value="${esc(m.id)}">${fmtDate(m.meeting_date)} – ${esc(m.subject || tr("اعتماد المتطلبات"))}${m.entity_rep_name ? ` – ${esc(m.entity_rep_name)}` : ""}</option>`).join("")}</select>`
        : ""}
      <label class="form-label" for="sa-rep">${tr("ممثل الجهة الطالبة الذي اعتمد الوثيقة (اختياري)")}</label>
      <input class="form-control mb-3" id="sa-rep" maxlength="300">
      ${self && mode === "enforce" ? `<div class="alert alert-danger small">${tr("فصل المهام مفعل: لا يجوز لمن أنشأ إصدار الوثيقة أو عدله أن يعتمده.")}</div>` : ""}
      ${self && mode === "warn" ? `<label class="form-label" for="sa-reason">${tr("أنت من أنشأ هذا الإصدار أو عدله آخر مرة. سند الاعتماد الذاتي (إلزامي)")}</label>
        <textarea class="form-control" id="sa-reason" rows="2" maxlength="2000"></textarea>` : ""}
    </form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${tr("إلغاء")}</button>
      <button type="submit" form="sa-form" class="btn btn-gold" id="sa-ok" ${!(self && mode === "enforce") ? "" : "disabled"}>${tr("اعتماد الإصدار")}</button>`,
  });
  content.querySelector("#sa-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const reason = content.querySelector("#sa-reason");
    if (reason && reason.value.trim().length < 5) { toast(tr("اكتب سند الاعتماد الذاتي."), "error"); return; }
    run(content.querySelector("#sa-ok"), () => api(url(`/srs/${v.id}/approve`), { method: "POST", body: {
      version: v.version, meeting_id: content.querySelector("#sa-mtg")?.value || null,
      entity_approver: content.querySelector("#sa-rep").value.trim() || null, self_approval_reason: reason ? reason.value.trim() : null } }),
    tr("تم اعتماد وثيقة المتطلبات وقفلها."));
  });
}

// ------------------------------------------------------------------ storyboard
function imageOptions(current) {
  return `<option value="">${tr("— بدون صورة —")}</option>${R.data.images.map((a) => `<option value="${esc(a.id)}" ${a.id === current ? "selected" : ""}>${esc(a.name)}</option>`).join("")}`;
}

function sceneHtml(s, i, ro) {
  const dis = ro ? "disabled" : "";
  return `<div class="mh-scene border rounded p-2 mb-2" data-scene="${esc(s.id || "")}">
    <div class="row g-2">
      <div class="col-md-3 text-center">
        ${s.image_att_id ? `<img class="mh-scene-img" alt="${esc(s.title || "")}" src="/api/attachments/${esc(s.image_att_id)}/download?inline=1">` : `<div class="mh-scene-noimg small text-muted">${tr("لا توجد صورة")}</div>`}
        <select class="form-select form-select-sm mt-1" data-f="image_att_id" aria-label="${tr("صورة المشهد")}" ${dis}>${imageOptions(s.image_att_id)}</select>
        ${!ro && R.data.can.upload ? `<input type="file" class="form-control form-control-sm mt-1" data-upload accept=".png,.jpg,.jpeg,.webp" aria-label="${tr("رفع صورة")}">` : ""}
      </div>
      <div class="col-md-9">
        <div class="d-flex gap-2 align-items-center mb-1"><span class="fw-semibold">${i + 1}.</span>
          <input class="form-control form-control-sm" data-f="title" maxlength="250" value="${esc(s.title || "")}" placeholder="${tr("عنوان المشهد")}" aria-label="${tr("عنوان المشهد")}" ${dis}>
          ${ro ? "" : `<button type="button" class="btn btn-sm btn-outline-secondary" data-up title="${tr("أعلى")}"><i data-lucide="arrow-up"></i></button>
          <button type="button" class="btn btn-sm btn-outline-danger" data-del title="${tr("حذف المشهد")}"><i data-lucide="trash-2"></i></button>`}</div>
        <div class="row g-1">${SCENE_TEXT.map(([k, l]) => `<div class="col-md-6"><label class="form-label small mb-0">${esc(l)}</label>
          <textarea class="form-control form-control-sm" data-f="${k}" rows="2" maxlength="5000" ${dis}>${esc(s[k] || "")}</textarea></div>`).join("")}</div>
      </div></div></div>`;
}

function storyboardHtml(d) {
  const ro = !d.can.edit;
  const sb = d.storyboard;
  return `<div class="mh-card p-3 mb-3" id="sb-card">
    <div class="d-flex justify-content-between align-items-center mb-2"><h2 class="h6 mb-0">${tr("المخطط القصصي (Storyboard) – المشاهد (")}${sb.scenes.length})</h2>
      ${ro ? "" : `<button type="button" class="btn btn-sm btn-outline-primary" id="sb-add"><i data-lucide="plus"></i> ${tr("إضافة مشهد")}</button>`}</div>
    <div class="small text-muted mb-2">${tr("الصور PNG أو JPG أو WEBP فقط (5 ميجابايت كحد أقصى)، وتحذف بيانات الموقع والجهاز (EXIF) عند الرفع. يفضل PNG أو JPG لتظهر داخل ملف Word.")}</div>
    ${sb.approved_exists && !ro ? `<div class="alert alert-warning small py-2">${tr("توجد وثيقة متطلبات معتمدة: حفظ أي تعديل على المشاهد ينشئ مسودة جديدة من الوثيقة، ويبقى المخطط المعتمد مجمدا في إصداره.")}</div>` : ""}
    <div id="sb-list">${sb.scenes.map((s, i) => sceneHtml(s, i, ro)).join("") || `<div class="text-muted small" id="sb-empty">${tr("لم تضف مشاهد.")}</div>`}</div>
    ${ro ? "" : `<div class="text-end mt-2"><button type="button" class="btn btn-primary" id="sb-save"><i data-lucide="save"></i> ${tr("حفظ المخطط القصصي")}</button></div>`}
  </div>`;
}

function collectScenes() {
  return [...R.box.querySelectorAll("[data-scene]")].map((el) => {
    const o = { title: el.querySelector('[data-f="title"]').value.trim() };
    if (el.dataset.scene) o.id = el.dataset.scene;
    SCENE_TEXT.forEach(([k]) => { o[k] = el.querySelector(`[data-f="${k}"]`).value.trim() || null; });
    o.image_att_id = el.querySelector('[data-f="image_att_id"]').value || null;
    return o;
  });
}

function renumber() {
  R.box.querySelectorAll("[data-scene]").forEach((el, i) => { el.querySelector(".fw-semibold").textContent = `${i + 1}.`; });
}

function bindStoryboard() {
  const list = R.box.querySelector("#sb-list");
  if (!list || !R.data.can.edit) return;
  R.box.querySelector("#sb-add").addEventListener("click", () => {
    const empty = list.querySelector("#sb-empty");
    if (empty) empty.remove();
    list.insertAdjacentHTML("beforeend", sceneHtml({}, list.querySelectorAll("[data-scene]").length, false));
    icons(list);
    list.lastElementChild.querySelector('[data-f="title"]').focus();
  });
  list.addEventListener("click", (e) => {
    const sc = e.target.closest("[data-scene]");
    if (!sc) return;
    if (e.target.closest("[data-del]")) { sc.remove(); renumber(); }
    if (e.target.closest("[data-up]") && sc.previousElementSibling) { sc.parentNode.insertBefore(sc, sc.previousElementSibling); renumber(); }
  });
  list.addEventListener("change", async (e) => {
    const inp = e.target.closest("[data-upload]");
    if (!inp || !inp.files.length) return;
    const fd = new FormData();
    fd.append("file", inp.files[0]);
    fd.append("purpose", "storyboard");
    inp.disabled = true;
    try {
      const a = await upload(url("/attachments"), fd);
      R.data.images.unshift({ id: a.id, name: a.original_name });
      list.querySelectorAll('[data-f="image_att_id"]').forEach((sel) => {
        const cur = sel.value;
        sel.innerHTML = imageOptions(cur);
      });
      inp.closest("[data-scene]").querySelector('[data-f="image_att_id"]').value = a.id;
      toast(tr("رفعت الصورة. احفظ المخطط القصصي لربطها بالمشهد."));
    } catch (err) { toast(validationMessage(err), "error"); }
    inp.disabled = false;
    inp.value = "";
  });
  R.box.querySelector("#sb-save").addEventListener("click", (e) => {
    const scenes = collectScenes();
    if (scenes.some((s) => !s.title)) { toast(tr("اكتب عنوان كل مشهد."), "error"); return; }
    run(e.currentTarget, () => api(url("/storyboard"), { method: "PUT", body: { version: R.data.storyboard.version, scenes } }), tr("تم حفظ المخطط القصصي."));
  });
}
