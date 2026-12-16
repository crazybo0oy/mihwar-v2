import { t, tn } from "../assets/js/i18n.js";
// Tab 8 of the scenario card: current-state evaluation against the versioned criteria.
import { api, validationMessage } from "../assets/js/api.js";
import { closeModal, confirmDialog, esc, fmtDate, fmtDateTime, icons, openModal, setBusy, toast } from "../assets/js/ui.js";
import { LEVELS, computeLocal, coverageHtml, levelBadge, resultHtml, reviewHtml } from "./eval-common.js";

let E = null;

export async function renderEvaluation(pane, { scenarioId, setDirty }) {
  E = { pane, scenarioId, setDirty };
  pane.innerHTML = `<div class="mh-loading">${t("جار التحميل...")}</div>`;
  const data = await api(`/scenarios/${encodeURIComponent(scenarioId)}/evaluations`);
  if (!pane.isConnected) return;
  E.data = data;
  setDirty(false);
  draw();
}

function draw() {
  const { pane, data } = E;
  const l = data.latest;
  const d = data.draft;
  pane.innerHTML = `
    <div class="small text-muted mb-3">${t("يقيم السيناريو وفق محاور معتمدة بمقياس من 1 (ضعيف جدا) إلى 5 (ممتاز)، مع خياري \"لم يتم التقييم\" و\"لا ينطبق\".\n      تحسب النتيجة المرجحة من المعايير المقيمة فقط، وتعرض بجانبها نسبة التغطية، ولا تعد المعايير غير المقيمة مستوفاة.")}</div>
    <div class="row g-3 mb-3">
      <div class="col-lg-7"><div class="mh-card p-3 h-100">
        <h2 class="h6 mb-3">${t("آخر تقييم معتمد")}</h2>
        ${l ? `<div class="mh-eval-head">
            <div><div class="small text-muted">${t("النتيجة المرجحة")}</div>${resultHtml(l)}</div>
            <div class="mh-wf-metric"><div class="small text-muted">${t("تغطية التقييم")}</div>${coverageHtml(l.coverage_pct)}</div>
            <div><div class="small text-muted">${t("موعد المراجعة القادمة")}</div>${reviewHtml(l.next_review_date, l.review_state)}</div>
          </div>
          <div class="small text-muted mt-2"><span dir="ltr">${esc(l.evaluation_no)}</span> ${t("· اعتمده")} ${esc(l.approved_by_name || "—")} ${t("في")} ${fmtDateTime(l.approved_at)} ${t("· إصدار المعايير")} ${l.set_no}</div>
          ${l.summary ? `<p class="mt-2 mb-0">${esc(l.summary)}</p>` : ""}`
          : `<p class="text-muted mb-0">${t("لم يعتمد أي تقييم لهذا السيناريو بعد. لا تعرض نتيجة قبل الاعتماد.")}</p>`}
      </div></div>
      <div class="col-lg-5"><div class="mh-card p-3 h-100">
        <h2 class="h6 mb-3">${t("تقييم جديد")}</h2>
        ${d ? `<p class="mb-1">${t("توجد مسودة تقييم")} <span dir="ltr">${esc(d.evaluation_no)}</span> ${t("بدأها")} ${esc(d.created_by_name || "—")} ${t("في")} ${fmtDate(d.created_at)}.</p>
            ${data.can_manage ? "" : `<p class="text-muted small mb-0">${t("تظهر النتائج بعد اعتمادها.")}</p>`}`
          : data.can_manage ? `<p class="small text-muted">${t("يبدأ التقييم بإصدار المعايير الحالي (")}${data.current_set_no}).</p>
            ${l ? `<div class="form-check mb-2"><input class="form-check-input" type="checkbox" id="ev-copy" checked><label class="form-check-label" for="ev-copy">${t("نسخ درجات آخر تقييم معتمد كنقطة بداية")}</label></div>` : ""}
            <button type="button" class="btn btn-gold" id="ev-start"><i data-lucide="clipboard-plus"></i> ${t("بدء تقييم جديد")}</button>`
          : `<p class="text-muted mb-0">${t("ليست لديك صلاحية تقييم الوضع الراهن.")}</p>`}
      </div></div>
    </div>
    <div id="ev-draft"></div>
    ${l ? `<details class="mh-card p-3 mb-3"><summary class="fw-semibold">${t("تفاصيل آخر تقييم معتمد")}</summary>${scoresTable(l, false)}</details>` : ""}
    <div class="mh-card p-3"><h2 class="h6">${t("سجل التقييمات المعتمدة")}</h2>
      ${data.history.length ? `<div class="table-responsive"><table class="table mh-table mb-0" aria-label="${t("سجل التقييمات")}">
        <thead><tr><th>${t("رقم التقييم")}</th><th>${t("تاريخ الاعتماد")}</th><th>${t("المعتمد")}</th><th>${t("النتيجة")}</th><th>${t("التغطية")}</th><th>${t("إصدار المعايير")}</th><th></th></tr></thead>
        <tbody>${data.history.map((h, i) => `<tr><td dir="ltr" class="text-end small">${esc(h.evaluation_no)} ${h.is_current ? `<span class="mh-badge ok">${t("الحالي")}</span>` : ""}</td>
          <td class="small">${fmtDateTime(h.approved_at)}</td><td class="small">${esc(h.approved_by_name || "—")}</td>
          <td>${resultHtml(h, { compact: true })}</td><td class="mh-col-progress">${coverageHtml(h.coverage_pct)}</td><td>${h.set_no}</td>
          <td><button type="button" class="btn btn-sm btn-link" data-hist="${i}">${t("عرض")}</button></td></tr>`).join("")}</tbody></table></div>`
        : `<p class="text-muted mb-0">${t("لا توجد تقييمات معتمدة.")}</p>`}</div>`;
  icons(pane);
  const st = pane.querySelector("#ev-start");
  if (st) st.addEventListener("click", startEvaluation);
  pane.querySelectorAll("[data-hist]").forEach((b) => b.addEventListener("click", () => showHistory(data.history[+b.dataset.hist])));
  if (d && data.can_manage) drawDraft(d);
}

function scoresTable(ev, editable) {
  return `<div class="table-responsive"><table class="table mh-table mh-eval-table mb-0" aria-label="${t("درجات المعايير")}">
    <thead><tr><th class="mh-col-crit">${t("المعيار")}</th><th>${t("الوزن")}</th><th class="mh-col-rate">${t("التقييم")}</th><th>${t("مبررات التقييم")}</th><th>${t("الأدلة")}</th><th>${t("المقيم والتاريخ")}</th></tr></thead>
    <tbody>${ev.scores.map((s, i) => `<tr data-row="${i}">
      <td><div class="fw-semibold">${esc(tn(s))}</div><div class="small text-muted">${esc(s.description || "")}</div></td>
      <td class="text-nowrap">${s.weight}${t("٪")}</td>
      <td>${editable ? `<select class="form-select form-select-sm" id="ev-rate-${i}" aria-label="${t("تقييم")} ${esc(tn(s))}">
          <option value="not_evaluated" ${s.state === "not_evaluated" ? "selected" : ""}>${t("لم يتم التقييم")}</option>
          ${[5, 4, 3, 2, 1].map((n) => `<option value="${n}" ${s.state === "scored" && s.score === n ? "selected" : ""}>${n} – ${LEVELS[n]}</option>`).join("")}
          <option value="not_applicable" ${s.state === "not_applicable" ? "selected" : ""}>${t("لا ينطبق")}</option></select>`
        : s.state === "scored" ? levelBadge(s.score) : `<span class="mh-badge off">${s.state === "not_applicable" ? t("لا ينطبق") : t("لم يتم التقييم")}</span>`}</td>
      <td>${editable ? `<textarea class="form-control form-control-sm" id="ev-just-${i}" rows="2" maxlength="5000" aria-label="${t("مبررات")} ${esc(tn(s))}">${esc(s.justification || "")}</textarea>` : esc(s.justification || "—")}</td>
      <td>${editable ? `<textarea class="form-control form-control-sm" id="ev-evid-${i}" rows="2" maxlength="5000" aria-label="${t("أدلة")} ${esc(tn(s))}">${esc(s.evidence || "")}</textarea>` : esc(s.evidence || "—")}</td>
      <td class="small text-muted">${s.evaluated_by_name ? `${esc(s.evaluated_by_name)}<div>${fmtDate(s.evaluated_at)}</div>` : "—"}</td></tr>`).join("")}</tbody></table></div>`;
}

function drawDraft(d) {
  const box = E.pane.querySelector("#ev-draft");
  box.innerHTML = `<form class="mh-card p-3 mb-3" id="ev-form" novalidate>
    <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
      <div><h2 class="h6 mb-1">${t("مسودة التقييم")} <span dir="ltr">${esc(d.evaluation_no)}</span></h2>
        <div class="small text-muted">${t("إصدار المعايير")} ${d.set_no} ${t("· آخر حفظ")} ${fmtDateTime(d.updated_at)}</div></div>
      <div class="mh-eval-head" id="ev-live"></div>
    </div>
    ${E.data.draft_outdated ? `<div class="alert alert-warning small">${t("عدلت معايير التقييم بعد بدء هذه المسودة، وهي تستخدم الإصدار")} ${d.set_no}${t(". لاستخدام الإصدار")} ${E.data.current_set_no} ${t("ألغ المسودة وابدأ تقييما جديدا.")}</div>` : ""}
    <div class="mh-conflict"></div>
    ${scoresTable(d, true)}
    <label class="form-label mt-3" for="ev-summary">${t("ملخص التقييم")}</label>
    <textarea class="form-control" id="ev-summary" rows="2" maxlength="5000">${esc(d.summary || "")}</textarea>
    <div class="mh-save-bar mt-3"><span class="small text-muted mh-save-state">${t("لا توجد تعديلات غير محفوظة.")}</span>
      <div class="d-flex gap-2 flex-wrap">
        <button type="button" class="btn btn-outline-secondary" id="ev-discard"><i data-lucide="trash-2"></i> ${t("إلغاء المسودة")}</button>
        <button type="submit" class="btn btn-primary" id="ev-save"><i data-lucide="save"></i> ${t("حفظ المسودة")}</button>
        ${E.data.can_approve ? `<button type="button" class="btn btn-gold" id="ev-approve"><i data-lucide="badge-check"></i> ${t("اعتماد التقييم")}</button>` : ""}
      </div></div></form>`;
  icons(box);
  const form = box.querySelector("#ev-form");
  const live = () => {
    const r = computeLocal(collectRows(d).map((x, i) => ({ ...x, weight: d.scores[i].weight })));
    box.querySelector("#ev-live").innerHTML = `<div><div class="small text-muted">${t("النتيجة (معاينة)")}</div>${resultHtml(r)}</div>
      <div class="mh-wf-metric"><div class="small text-muted">${t("تغطية التقييم")}</div>${coverageHtml(r.coverage_pct)}</div>`;
  };
  live();
  const mark = () => {
    E.setDirty(true);
    const s = form.querySelector(".mh-save-state");
    s.textContent = t("توجد تعديلات غير محفوظة."); s.classList.add("text-warning-emphasis");
    live();
  };
  form.addEventListener("input", mark);
  form.addEventListener("change", mark);
  form.addEventListener("submit", (e) => { e.preventDefault(); saveDraft(d, form); });
  box.querySelector("#ev-discard").addEventListener("click", () => discard(d));
  const ap = box.querySelector("#ev-approve");
  if (ap) ap.addEventListener("click", () => approve(d, form));
}

function collectRows(d) {
  return d.scores.map((s, i) => {
    const v = E.pane.querySelector(`#ev-rate-${i}`).value;
    const scored = /^[1-5]$/.test(v);
    return {
      id: s.id, state: scored ? "scored" : v, score: scored ? Number(v) : null,
      justification: E.pane.querySelector(`#ev-just-${i}`).value.trim() || null,
      evidence: E.pane.querySelector(`#ev-evid-${i}`).value.trim() || null,
    };
  });
}

async function saveDraft(d, form, { quiet = false } = {}) {
  const btn = form.querySelector("#ev-save");
  setBusy(btn, true);
  try {
    const ev = await api(`/evaluations/${d.id}`, { method: "PUT", body: {
      version: d.version, summary: form.querySelector("#ev-summary").value.trim() || null, scores: collectRows(d) } });
    E.data.draft = ev;
    E.setDirty(false);
    if (!quiet) toast(t("تم حفظ مسودة التقييم."));
    draw();
    return ev;
  } catch (err) {
    if (err.status === 409) form.querySelector(".mh-conflict").innerHTML = `<div class="alert alert-danger small">${esc(t(err.message))}</div>`;
    toast(validationMessage(err), "error");
    return null;
  } finally { setBusy(btn, false); }
}

async function startEvaluation() {
  const copy = E.pane.querySelector("#ev-copy");
  try {
    await api(`/scenarios/${E.scenarioId}/evaluations`, { method: "POST", body: { from_previous: copy ? copy.checked : false } });
    toast(t("بدأ تقييم جديد."));
    await renderEvaluation(E.pane, E);
  } catch (err) { toast(validationMessage(err), "error"); }
}

async function discard(d) {
  const ok = await confirmDialog({ title: t("إلغاء مسودة التقييم"), message: t("ستلغى المسودة وجميع الدرجات غير المعتمدة فيها. يبقى الإلغاء مسجلا في سجل التدقيق."), confirmText: t("إلغاء المسودة"), danger: true });
  if (!ok) return;
  try {
    await api(`/evaluations/${d.id}/discard`, { method: "POST", body: { version: d.version } });
    toast(t("ألغيت مسودة التقييم."));
    await renderEvaluation(E.pane, E);
  } catch (err) { toast(validationMessage(err), "error"); }
}

async function approve(d0, form) {
  let d = d0;
  if (form.querySelector(".mh-save-state").classList.contains("text-warning-emphasis")) {
    d = await saveDraft(d0, form, { quiet: true });
    if (!d) return;
  }
  const r = computeLocal(d.scores.map((s) => ({ state: s.state, score: s.score, weight: s.weight })));
  const content = openModal({
    title: `${t("اعتماد التقييم")} ${d.evaluation_no}`,
    body: `<form id="ea-form" novalidate>
      <div class="mb-2">${resultHtml(r)}</div><div class="mb-3">${coverageHtml(r.coverage_pct)}</div>
      ${r.partial ? `<div class="alert alert-warning small">${t("توجد معايير لم تقيم، وستعتمد النتيجة كنتيجة جزئية مع نسبة التغطية.")}</div>` : ""}
      <p class="small text-muted">${t("بعد الاعتماد يصبح التقييم للقراءة فقط، ويمكن بدء تقييم جديد لاحقا.")}</p>
      <label class="form-label" for="ea-review">${t("موعد المراجعة القادمة *")}</label>
      <input class="form-control" type="date" id="ea-review" value="${esc(E.data.default_review_date)}" required></form>`,
    footer: `<button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${t("إلغاء")}</button>
      <button type="submit" form="ea-form" class="btn btn-gold" id="ea-ok">${t("اعتماد")}</button>`,
  });
  content.querySelector("#ea-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = content.querySelector("#ea-ok");
    setBusy(btn, true);
    try {
      await api(`/evaluations/${d.id}/approve`, { method: "POST", body: { version: d.version, next_review_date: content.querySelector("#ea-review").value || null } });
      closeModal();
      toast(t("تم اعتماد التقييم."));
      await renderEvaluation(E.pane, E);
    } catch (err) {
      toast(validationMessage(err), "error");
      if (err.status === 422) closeModal(); // let the user fix the listed criteria
    } finally { setBusy(btn, false); }
  });
}

async function showHistory(h) {
  const ev = await api(`/evaluations/${h.id}`);
  openModal({
    title: `${t("التقييم")} ${ev.evaluation_no}`, size: "xl",
    body: `<div class="mh-eval-head mb-3"><div>${resultHtml(ev)}</div><div class="mh-wf-metric">${coverageHtml(ev.coverage_pct)}</div>
      <div class="small text-muted">${t("اعتمد في")} ${fmtDateTime(ev.approved_at)} ${t("· إصدار المعايير")} ${ev.set_no}</div></div>
      ${ev.summary ? `<p>${esc(ev.summary)}</p>` : ""}${scoresTable(ev, false)}`,
  });
}

