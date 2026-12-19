import { t as tr } from "../assets/js/i18n.js";
// 2.1.0 "دليل النظام": every MIHWAR process explained, one section under another, with search, a contents list,
// print / PDF of the whole guide (cover + contents) or of one section. Content lives in guide-content.js.
import { esc, fmtDate, icons } from "../assets/js/ui.js";
import { CHANGES, GROUPS, GUIDE } from "./guide-content.js";

const norm = (s) => String(s || "").replace(/[ًٌٍَُِّْـ]/g, "").replace(/[أإآ]/g, "ا").replace(/ة/g, "ه").replace(/ى/g, "ي").toLowerCase();
const text = (g) => norm([g.title, g.where, g.purpose, ...g.steps, ...g.notes].join(" "));

function sectionHtml(g, n) {
  return `<section class="mh-guide-sec" id="g-${esc(g.id)}" data-id="${esc(g.id)}">
    <div class="mh-guide-sec-head"><h2><span class="n">${n}</span>${esc(g.title)}</h2>
      <button type="button" class="btn btn-sm btn-outline-secondary mh-no-print" data-print="${esc(g.id)}" title="${tr("طباعة هذا القسم")}"><i data-lucide="printer"></i></button></div>
    <p class="mh-guide-where"><i data-lucide="map-pin"></i> ${esc(g.where)}</p>
    <p class="mh-guide-purpose">${esc(g.purpose)}</p>
    <ol class="mh-guide-steps">${g.steps.map((s) => `<li>${esc(s)}</li>`).join("")}</ol>
    ${g.notes.length ? `<div class="mh-guide-notes">${g.notes.map((s) => `<p><i data-lucide="lightbulb"></i> ${esc(s)}</p>`).join("")}</div>` : ""}
  </section>`;
}

export async function render(el, { params }) {
  let n = 0;
  const numbered = GUIDE.map((g) => ({ ...g, n: ++n }));
  const today = fmtDate(new Date().toISOString().slice(0, 10));
  el.innerHTML = `<div class="mh-guide">
    <div class="mh-guide-cover mh-print-only"><div class="mh-guide-cover-band"><h1>${tr("دليل نظام محور")}</h1>
      <p>${tr("مرجع العمليات وخطوات العمل")}</p></div><p class="mh-guide-cover-date">${esc(today)}</p></div>
    <div class="mh-page-head mh-no-print"><div><h1>${tr("دليل النظام")}</h1>
      <p class="text-muted small mb-0">${tr("شرح كل عملية في محور: مكانها، وخطواتها، وملاحظاتها.")}</p></div>
      <button type="button" class="btn btn-primary" id="g-print"><i data-lucide="printer"></i> ${tr("طباعة / PDF")}</button></div>
    <div class="mh-card mb-3 mh-no-print"><div class="mh-card-body">
      <input type="search" class="form-control" id="g-q" placeholder="${tr("ابحث في الدليل، مثل: نسخة، SRS، النواقص")}" aria-label="${tr("بحث")}">
      <div class="small text-muted mt-1 mh-hidden" id="g-none">${tr("لا توجد نتائج.")}</div></div></div>
    <nav class="mh-card mb-3 mh-guide-toc" aria-label="${tr("الفهرس")}"><div class="mh-card-body"><h2 class="h6">${tr("الفهرس")}</h2>
      <div class="mh-guide-toc-cols">${GROUPS.map(([gid, gl]) => `<div><h3>${esc(gl)}</h3><ul>${numbered.filter((g) => g.group === gid)
        .map((g) => `<li data-id="${esc(g.id)}"><a href="#/guide?s=${esc(g.id)}" data-go="${esc(g.id)}">${g.n}. ${esc(g.title)}</a></li>`).join("")}</ul></div>`).join("")}
        <div><h3>${tr("الجديد في كل تحديث")}</h3><ul><li><a href="#/guide?s=changes" data-go="changes">${tr("سجل التحديثات")}</a></li></ul></div></div></div></nav>
    ${GROUPS.map(([gid, gl]) => `<div class="mh-guide-group" data-group="${esc(gid)}"><h2 class="mh-guide-group-title">${esc(gl)}</h2>
      ${numbered.filter((g) => g.group === gid).map((g) => sectionHtml(g, g.n)).join("")}</div>`).join("")}
    <section class="mh-guide-sec" id="g-changes" data-id="changes"><div class="mh-guide-sec-head"><h2>${tr("الجديد في كل تحديث")}</h2></div>
      ${CHANGES.map((c) => `<h3 class="h6 mt-2">${esc(fmtDate(c.date))}</h3><ul>${c.items.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`).join("")}</section>
  </div>`;
  icons(el);
  const go = (id) => {
    const sec = el.querySelector(`#g-${CSS.escape(id)}`);
    if (!sec) return;
    sec.scrollIntoView({ behavior: "smooth", block: "start" });
    sec.classList.add("mh-guide-hl");
    setTimeout(() => sec.classList.remove("mh-guide-hl"), 2000);
  };
  el.querySelectorAll("[data-go]").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); go(a.dataset.go); }));
  const q = el.querySelector("#g-q");
  q.addEventListener("input", () => {
    const words = norm(q.value).split(/\s+/).filter(Boolean);
    let shown = 0;
    numbered.forEach((g) => {
      const hit = !words.length || words.every((w) => text(g).includes(w));
      el.querySelector(`#g-${CSS.escape(g.id)}`).classList.toggle("mh-hidden", !hit);
      el.querySelector(`.mh-guide-toc li[data-id="${CSS.escape(g.id)}"]`).classList.toggle("mh-hidden", !hit);
      if (hit) shown += 1;
    });
    el.querySelectorAll(".mh-guide-group").forEach((d) => d.classList.toggle("mh-hidden", !d.querySelector(".mh-guide-sec:not(.mh-hidden)")));
    el.querySelector("#g-changes").classList.toggle("mh-hidden", !!words.length);
    el.querySelector("#g-none").classList.toggle("mh-hidden", shown > 0);
  });
  const printWith = (cls, id) => {
    document.body.classList.add(cls);
    if (id) el.querySelector(`#g-${CSS.escape(id)}`).classList.add("mh-guide-only");
    const done = () => {
      document.body.classList.remove(cls);
      el.querySelectorAll(".mh-guide-only").forEach((s) => s.classList.remove("mh-guide-only"));
      window.removeEventListener("afterprint", done);
    };
    window.addEventListener("afterprint", done);
    window.print();
  };
  el.querySelector("#g-print").addEventListener("click", () => {
    q.value = "";
    q.dispatchEvent(new Event("input"));
    printWith("mh-guide-print-all");
  });
  el.querySelectorAll("[data-print]").forEach((b) => b.addEventListener("click", () => printWith("mh-guide-print-one", b.dataset.print)));
  if (params.get("s")) setTimeout(() => go(params.get("s")), 150);
}
