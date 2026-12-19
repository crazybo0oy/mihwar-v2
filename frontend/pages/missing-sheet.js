import { t as tr } from "../assets/js/i18n.js";
// 2.1.0: "ورقة النواقص" (owner's request 2026-12-19): choose scenarios (filter by entity / completeness), then print
// or export to Word one sheet listing, for each scenario, its missing data (blank lines, yes/no boxes) and missing
// documents. Each scenario prints on its own page. Every value is escaped.
import { api, download } from "../assets/js/api.js";
import { esc, fmtDate, icons, setBusy, toast } from "../assets/js/ui.js";

const LINE = "<span class=\"mh-ms-line\"></span>";
// The printed sheet is always bilingual (Arabic with English below), for staff who do not read Arabic.
const bi = (ar, en) => `${esc(ar)}${en ? `<small class="mh-ms-en">${esc(en)}</small>` : ""}`;
const BOX = `<span class="mh-ms-box">☐ نعم / Yes</span><span class="mh-ms-box">☐ لا / No</span>`;

// Two fields per row, so several scenarios fit on one printed page.
const pairs = (a) => a.reduce((o, x, i) => { if (i % 2) o[o.length - 1][1] = x; else o.push([x, null]); return o; }, []);

function sheetHtml(d) {
  return `<article class="mh-ms" dir="rtl">
    <header class="mh-ms-head"><div><h1>${bi("ورقة النواقص", "Missing Items Sheet")}</h1>
      <div class="small">تاريخ الإصدار: <b><bdi>${esc(fmtDate(d.as_of))}</bdi></b> · عدد السيناريوهات: <b>${d.sheets.length}</b></div>
      <div class="small mh-ms-en">Issue date: <bdi>${esc(fmtDate(d.as_of))}</bdi> · Scenarios: ${d.sheets.length}</div></div>
      <table class="mh-ms-who"><tr><th>${bi("اسم الموظف المكلف بالجمع", "Staff member collecting the data")}</th><td>${LINE}</td></tr>
        <tr><th>${bi("تاريخ التسليم المطلوب", "Due date")}</th><td>${LINE}</td></tr></table></header>
    ${d.sheets.map((s, i) => `<section class="mh-ms-sc">
      <div class="mh-ms-title"><span class="n">${i + 1}</span><div><b>${esc(s.ref)}</b> – ${esc(s.name)}
        <div class="small">الجهة الطالبة: ${esc(s.requesting || "غير محدد")} · اكتمال البيانات: <bdi>${s.pct === null ? "—" : `${s.pct}%`}</bdi></div>
        <div class="small mh-ms-en">Requesting entity · Completeness</div></div></div>
      ${s.sections.length ? s.sections.map((g) => `<table class="mh-ms-t"><thead><tr><th colspan="4">البيانات الناقصة – ${esc(g.label)} <span class="mh-ms-en-h">Missing data – ${esc(g.en || "")}</span></th></tr></thead>
        <tbody>${pairs(g.fields).map((r) => `<tr>${r.map((f) => f ? `<td>${bi(f.label, f.en)}</td><td>${f.bool ? BOX : LINE}</td>` : "<td></td><td></td>").join("")}</tr>`).join("")}</tbody></table>`).join("")
        : `<p class="small text-muted">لا توجد بيانات ناقصة. / No missing data.</p>`}
      <table class="mh-ms-t docs"><thead><tr><th colspan="4">الوثائق الناقصة <span class="mh-ms-en-h">Missing documents</span></th></tr></thead>
        <tbody>${s.docs.length ? pairs(s.docs.map((x, k) => [x, (s.docs_en || [])[k]])).map((r) => `<tr>${r.map((x) => x ? `<td>${bi(x[0], x[1])}</td><td><span class="mh-ms-box">☐ تم التسليم / Delivered</span></td>` : "<td></td><td></td>").join("")}</tr>`).join("")
          : `<tr><td colspan="4">لا توجد وثائق ناقصة. / No missing documents.</td></tr>`}</tbody></table>
      ${(s.files || []).length ? `<table class="mh-ms-t files"><thead><tr><th colspan="4">أماكن حفظ ملفات السيناريو <span class="mh-ms-en-h">Where the scenario files are kept</span></th></tr></thead>
        <tbody>${pairs(s.files).map((r) => `<tr>${r.map((f) => f ? `<td>${bi(f.label, f.en)}</td><td>${LINE}</td>` : "<td></td><td></td>").join("")}</tr>`).join("")}</tbody></table>` : ""}
      <div class="mh-ms-sign"><span>${bi("ملاحظات", "Notes")}: ${LINE}</span><span>${bi("التوقيع والتاريخ", "Signature and date")}: ${LINE}</span></div>
    </section>`).join("")}
  </article>`;
}

export async function render(el) {
  const { items } = await api("/missing-sheet/candidates");
  const entities = [...new Set(items.map((x) => x.requesting).filter(Boolean))].sort();
  el.innerHTML = `
    <div class="mh-page-head mh-no-print"><div><h1>${tr("ورقة النواقص")}</h1>
      <p>${tr("اختر السيناريوهات، ثم اطبع ورقة بنواقص كل سيناريو من البيانات والوثائق لتسلّمها للموظف.")}</p></div>
      <a class="btn btn-outline-secondary" href="#/scenarios"><i data-lucide="arrow-right"></i> ${tr("رجوع للسجل")}</a></div>
    <div class="mh-card mh-no-print mb-3"><div class="mh-card-body">
      <form class="d-flex flex-wrap gap-2 align-items-end mb-2" id="ms-f">
        <div><label class="form-label small">${tr("الجهة الطالبة")}</label><select class="form-select" name="ent"><option value="">${tr("الكل")}</option>
          ${entities.map((e) => `<option>${esc(e)}</option>`).join("")}</select></div>
        <div><label class="form-label small">${tr("اكتمال أقل من")}</label><select class="form-select" name="pct">
          <option value="101">${tr("الكل")}</option>${[100, 90, 70, 50, 30].map((p) => `<option value="${p}">${p}%</option>`).join("")}</select></div>
        <div class="flex-grow-1"><label class="form-label small">${tr("بحث")}</label><input class="form-control" name="q" placeholder="${tr("الاسم أو الرقم")}"></div>
      </form>
      <div class="d-flex flex-wrap gap-2 align-items-center mb-2">
        <button type="button" class="btn btn-sm btn-outline-primary" id="ms-all">${tr("تحديد الظاهر")}</button>
        <button type="button" class="btn btn-sm btn-outline-secondary" id="ms-none">${tr("إلغاء التحديد")}</button>
        <span class="small text-muted" id="ms-count"></span>
        <span class="ms-auto d-flex gap-2">
          <button type="button" class="btn btn-gold" id="ms-show"><i data-lucide="list-checks"></i> ${tr("عرض الورقة")}</button>
          <button type="button" class="btn btn-outline-primary" id="ms-word" disabled><i data-lucide="file-down"></i> ${tr("تصدير Word")}</button>
          <button type="button" class="btn btn-primary" id="ms-print" disabled><i data-lucide="printer"></i> ${tr("طباعة / PDF")}</button></span>
      </div>
      <div class="table-responsive mh-ms-pick"><table class="table table-sm align-middle mb-0"><thead><tr><th></th><th>${tr("الرقم")}</th><th>${tr("السيناريو")}</th>
        <th>${tr("الجهة الطالبة")}</th><th>${tr("الاكتمال")}</th><th>${tr("بيانات ناقصة")}</th><th>${tr("وثائق ناقصة")}</th></tr></thead><tbody id="ms-rows"></tbody></table></div>
    </div></div>
    <div id="ms-sheet"></div>`;
  icons(el);
  const sel = new Set();
  const f = el.querySelector("#ms-f");
  const shown = () => {
    const q = f.q.value.trim(), ent = f.ent.value, pct = Number(f.pct.value);
    return items.filter((x) => (!ent || x.requesting === ent) && (x.pct === null || x.pct < pct)
      && (!q || `${x.ref} ${x.name}`.includes(q)));
  };
  const draw = () => {
    el.querySelector("#ms-rows").innerHTML = shown().map((x) => `<tr><td><input type="checkbox" class="form-check-input" data-id="${esc(x.id)}" ${sel.has(x.id) ? "checked" : ""} aria-label="${esc(x.name)}"></td>
      <td>${esc(x.ref)}</td><td>${esc(x.name)}</td><td>${esc(x.requesting || "—")}</td><td>${x.pct === null ? "—" : `${x.pct}%`}</td><td>${x.missing}</td><td>${x.docs_missing}</td></tr>`).join("")
      || `<tr><td colspan="7" class="text-muted">${tr("لا توجد سيناريوهات مطابقة.")}</td></tr>`;
    el.querySelector("#ms-count").textContent = `${tr("المحدد")}: ${sel.size}`;
  };
  f.addEventListener("input", draw);
  f.addEventListener("submit", (e) => e.preventDefault());
  el.querySelector("#ms-rows").addEventListener("change", (e) => {
    const id = e.target.dataset.id; if (!id) return;
    if (e.target.checked) sel.add(id); else sel.delete(id);
    el.querySelector("#ms-count").textContent = `${tr("المحدد")}: ${sel.size}`;
  });
  el.querySelector("#ms-all").addEventListener("click", () => { shown().forEach((x) => sel.add(x.id)); draw(); });
  el.querySelector("#ms-none").addEventListener("click", () => { sel.clear(); draw(); });
  draw();
  const need = () => { if (!sel.size) { toast(tr("اختر سيناريو واحدًا على الأقل."), "warning"); return false; } return true; };
  el.querySelector("#ms-show").addEventListener("click", async (ev) => {
    if (!need()) return;
    setBusy(ev.currentTarget, true);
    try {
      const d = await api("/missing-sheet", { method: "POST", body: { ids: [...sel] } });
      el.querySelector("#ms-sheet").innerHTML = sheetHtml(d);
      el.querySelector("#ms-print").disabled = false; el.querySelector("#ms-word").disabled = false;
      el.querySelector("#ms-sheet").scrollIntoView({ behavior: "smooth" });
    } catch (e) { toast(e.message, "danger"); } finally { setBusy(ev.currentTarget, false); }
  });
  el.querySelector("#ms-print").addEventListener("click", () => {
    document.body.classList.add("mh-printing-report"); window.print(); document.body.classList.remove("mh-printing-report");
  });
  el.querySelector("#ms-word").addEventListener("click", async (ev) => {
    if (!need()) return;
    setBusy(ev.currentTarget, true);
    try { await download("/missing-sheet/export", null, { ids: [...sel] }); } catch (e) { toast(e.message || tr("تعذر التصدير."), "danger"); } finally { setBusy(ev.currentTarget, false); }
  });
}
