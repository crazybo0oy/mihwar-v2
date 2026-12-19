import { t as tr } from "../assets/js/i18n.js";
// 2.1.0 (owner request 2026-12-18, "easy user experience"): the guided card header.
// - ONE journey stepper: design requests follow the request path (6 steps); existing (inventory) scenarios follow
//   the documentation path (4 steps). The data-documentation status becomes a secondary line, or the top bar for
//   the user whose job is the review.
// - A "next step" panel worked out from what THIS user may do now (the server's action flags), with a short
//   checklist and one main button that runs the action or opens the right tab.
// - Tabs grouped: work of the current step / scenario data / documents and record; tabs not needed now carry a
//   small "later" mark (never dimmed: they stay usable).
// Purely presentational: every rule is still enforced by the server.
import { esc } from "../assets/js/ui.js";

// 2.1.0 (owner-approved flexible path): 5 steps; acceptance is part of development, closing = handover + evaluation
const REQ_STEPS = [tr("الطلب"), tr("الدراسة"), tr("القرار"), tr("التطوير"), tr("الإغلاق")];
// 2.1.0 (personal use): documentation → approval → evaluation; no separate review step
const INV_STEPS = [tr("التوثيق"), tr("الاعتماد"), tr("التقييم")];
const REQ_INDEX = { new_request: 0, under_study: 1, deferred: 2, rejected: 2, cancelled: 2, approved_for_execution: 3, in_development: 3, acceptance: 3, in_service: 4 };
const SIDE = { deferred: tr("مؤجل"), rejected: tr("مرفوض"), cancelled: tr("ملغى") };
const INV_INDEX = { not_started: 0, in_progress: 0, returned: 0, pending_review: 1, approved: 2 };

export const GROUPS = [
  ["now", tr("عمل المرحلة الحالية")],
  ["data", tr("بيانات السيناريو")],
  ["docs", tr("الوثائق والسجل")],
];
const DATA_TABS = ["basic", "administrative", "training", "design", "technical", "usage", "results"];
const DOC_TABS = ["attachments", "improvements", "review"];

/** Tabs that the current step needs, in order (they form the first group). */
export function nowTabs(card) {
  const lc = card.lifecycle;
  if (lc.origin === "request") {
    switch (lc.stage) {
      case "new_request": return ["request", "basic", "administrative"];
      case "under_study": case "deferred": return ["request", "training"];
      case "approved_for_execution": case "in_development": case "acceptance": return ["development", "design", "technical"];
      case "in_service": return ["usage", "results", "evaluation"];
      default: return ["request"];
    }
  }
  const ds = card.basic.data_status;
  if (ds === "approved") return ["evaluation", "usage", "results"];
  if (ds === "pending_review") return ["review"];
  return ["review", "basic", "training"];
}

export function groupOf(card, id) {
  if (nowTabs(card).includes(id)) return "now";
  if (DATA_TABS.includes(id)) return "data";
  if (DOC_TABS.includes(id) || id === "request" || id === "development" || id === "evaluation") return "docs";
  return "docs";
}

export function journeyHtml(card) {
  const lc = card.lifecycle;
  const req = lc.origin === "request";
  const steps = req ? REQ_STEPS : INV_STEPS;
  let cur = req ? (REQ_INDEX[lc.stage] ?? 0) : (INV_INDEX[card.basic.data_status] ?? 0);
  const allDone = (req && lc.stage === "in_service") || (!req && card.evaluation_done);
  const side = req ? SIDE[lc.stage] : null;
  return `<ol class="mh-journey" aria-label="${req ? tr("مسار طلب التصميم") : tr("مسار توثيق السيناريو القائم")}">
    ${steps.map((label, i) => {
      const cls = i < cur || (allDone && i === cur) ? "done" : i === cur ? (side ? "current side" : "current") : "";
      return `<li class="${cls}" ${cls.startsWith("current") ? 'aria-current="step"' : ""}><span class="mh-j-dot">${cls === "done" ? "✓" : i + 1}</span>
        <span class="mh-j-label">${esc(label)}${i === cur && side ? ` <em>(${esc(side)})</em>` : ""}</span></li>`;
    }).join("")}</ol>`;
}

const ok = (yes, label) => ({ ok: !!yes, label });

/**
 * The next step for THIS user. Returns { title, who, checks: [{ok,label}], main: {label, kind, act|tab}, extra: [...] }.
 * act = a lifecycle action ("stage:approve") or a workflow action ("wf:submit"); tab = a tab id to open.
 */
export function nextStep(card, extra = {}) {
  const lc = card.lifecycle;
  const a = lc.actions || {};
  const wf = (card.workflow && card.workflow.actions) || {};
  const r = lc.request || {};
  const missing = (card.completeness && card.completeness.missing) || [];
  const tna = extra.tna || null;
  const srs = extra.srs || null;
  if (card.basic.archived_at) return { title: tr("السيناريو مؤرشف"), who: tr("استعده أولا لتتمكن من التعديل."), checks: [], main: null };
  if (lc.origin === "request") {
    // 2.1.0 (personal use): checks are reminders only; every move stays possible (back / skip / quick decision)
    const moves = [a.back && { label: tr("رجوع خطوة"), act: "stage:back" }, a.advance && { label: tr("تخطٍّ للمرحلة التالية"), act: "stage:advance" }];
    const cancel = a.cancel && { label: tr("إلغاء الطلب"), act: "stage:cancel", kind: "danger" };
    const decide = [a.defer && { label: tr("تأجيل"), act: "stage:defer" }, a.reject && { label: tr("رفض"), act: "stage:reject", kind: "danger" }, cancel];
    const studied = !!r.feasibility;
    const tech = !!(r.tech_tools || r.tech_approach || r.tech_requirements);
    const tnaCheck = tna && tna.available ? [ok(tna.exists, tna.exists ? `${tr("وثيقة الاحتياج التدريبي:")} ${tna.filled} ${tr("من")} ${tna.total}${tna.approved ? ` ${tr("(معتمدة)")}` : ""}` : tr("وثيقة الاحتياج التدريبي"))] : [];
    switch (lc.stage) {
      case "new_request":
        return { title: tr("ابدأ دراسة الطلب، أو قرر مباشرة"), who: tr("طلب صغير؟ يمكنك تسجيل القرار مباشرة وكتابة الدراسة لاحقا."),
          checks: [ok(card.basic.name_ar, tr("اسم السيناريو مسجل")), ok(!missing.some((m) => m.section === "administrative"), tr("الجهة الطالبة"))],
          main: a.start_study ? { label: tr("ابدأ الدراسة"), act: "stage:start_study" } : { label: tr("افتح الطلب"), tab: "request" },
          extra: [a.approve && { label: tr("قرار مباشر: اعتماد"), act: "stage:approve" }, ...decide].filter(Boolean) };
      case "under_study": {
        const checks = [...tnaCheck, ok(studied && r.est_duration_days, tr("الجدوى والمدة")), ok(tech, tr("الرأي الفني مع المبرمجين"))];
        const ready = studied && tech;
        return { title: ready ? tr("الدراسة جاهزة: اطبعها واعرضها على المدير، ثم سجل قراره") : tr("أكمل الدراسة: وثيقة الاحتياج والجدوى والرأي الفني"),
          who: tr("الناقص تذكير فقط ولا يمنعك من المتابعة."), checks,
          main: ready && a.approve ? { label: tr("تسجيل قرار الاعتماد"), act: "stage:approve", kind: "gold" } : { label: tr("أكمل الدراسة"), tab: "request" },
          extra: [{ label: tr("وثيقة الدراسة (طباعة / Word)"), href: `#/dossier?id=${encodeURIComponent(card.id)}&mode=study` },
            ...(ready ? [] : [a.approve && { label: tr("تسجيل القرار الآن"), act: "stage:approve" }]), ...decide, ...moves].filter(Boolean) };
      }
      case "deferred":
        return { title: tr("الطلب مؤجل"), who: r.review_date ? `${tr("تاريخ المراجعة:")} ${r.review_date}` : "", checks: [],
          main: a.resume ? { label: tr("استئناف الدراسة"), act: "stage:resume" } : null, extra: [cancel].filter(Boolean) }; // 2.1.0: one way back to the study
      case "rejected": case "cancelled":
        return { title: lc.stage === "rejected" ? tr("الطلب مرفوض") : tr("الطلب ملغى"), who: r.decision_reason || "", checks: [],
          main: a.back ? { label: tr("إعادة فتح الدراسة"), act: "stage:back" } : null };
      case "approved_for_execution": case "in_development": case "acceptance": {
        const checks = [];
        if (srs) checks.push(ok(srs.approved, srs.exists ? (srs.approved ? tr("وثيقة المتطلبات معتمدة") : tr("وثيقة المتطلبات مسودة")) : tr("وثيقة المتطلبات (SRS)")));
        const t = lc.stage === "acceptance" ? tr("اختبار القبول مع الجهة (اختياري)، ثم التسليم") : lc.stage === "in_development" ? tr("تابع مراحل التطوير واختبر كل مرحلة") : tr("ابدأ التطوير: وثيقة المتطلبات وخطة العمل");
        return { title: t, who: tr("الناقص تذكير فقط ولا يمنعك من المتابعة."), checks, main: { label: tr("افتح التطوير"), tab: "development" },
          extra: [...moves, lc.stage === "approved_for_execution" && cancel].filter(Boolean) };
      }
      case "in_service":
        // 2.1.0: after the handover: evaluation, or step back (cancels the handover so it can be redone)
        return { title: card.evaluation_done ? tr("سُلّم السيناريو وقُيّم") : tr("سُلّم السيناريو: قيّم وضعه الراهن"), who: "",
          checks: [ok(true, tr("تم التسليم")), ok(card.evaluation_done, tr("تقييم الوضع الراهن معتمد"))],
          main: { label: tr("افتح التقييم"), tab: "evaluation" },
          extra: [card.basic.data_status !== "approved" && wf.approve && { label: tr("اعتماد البيانات"), act: "wf:approve" },
            a.back && { label: tr("رجوع خطوة (يلغي التسليم)"), act: "stage:back" }].filter(Boolean) };
      default: break;
    }
  }
  // existing scenario (or a request in service): documentation path. 2.1.0: one-step approval, withdraw, notes optional.
  const ds = card.basic.data_status;
  if (ds === "approved") {
    return { title: card.evaluation_done ? tr("البطاقة معتمدة ومقيّمة") : tr("البطاقة معتمدة: قيّم الوضع الراهن للسيناريو"),
      who: "", checks: [ok(true, tr("بيانات البطاقة معتمدة")), ok(card.evaluation_done, tr("تقييم الوضع الراهن معتمد"))],
      main: { label: tr("افتح التقييم"), tab: "evaluation" }, extra: wf.reopen ? [{ label: tr("إعادة فتح البطاقة"), act: "wf:reopen" }] : [] };
  }
  const back = [wf.withdraw && { label: tr("تراجع عن الإرسال"), act: "wf:withdraw" }].filter(Boolean);
  return { title: missing.length ? tr("أكمل الحقول الناقصة ثم اعتمد البيانات") : tr("البيانات مكتملة: اعتمدها"),
    who: "", checks: [ok(!missing.length, `${tr("حقول ناقصة:")} ${missing.length}`)],
    main: wf.approve ? { label: tr("اعتماد البيانات"), act: "wf:approve", kind: "gold" }
      : wf.submit ? { label: tr("إرسال للمراجعة"), act: "wf:submit" } : { label: tr("أكمل الناقص"), tab: "review" },
    extra: [...back, missing.length && { label: tr("أكمل الناقص"), tab: "review" }].filter(Boolean) };
}

export function nextHtml(n) {
  const btn = (b, main) => b.href ? `<a class="btn ${main ? "btn-gold mh-next-main" : "btn-sm btn-outline-primary"}" href="${esc(b.href)}">${esc(b.label)}</a>`
    : b.tab ? `<button type="button" class="btn ${main ? "btn-gold mh-next-main" : "btn-sm btn-outline-primary"}" data-go-tab="${esc(b.tab)}"${b.anchor ? ` data-anchor="${esc(b.anchor)}"` : ""}>${esc(b.label)}${main ? " ←" : ""}</button>`
    : `<button type="button" class="btn ${main ? `btn-${b.kind === "danger" ? "danger-mh" : "gold"} mh-next-main` : `btn-sm ${b.kind === "danger" ? "btn-outline-danger" : "btn-outline-primary"}`}" data-go-act="${esc(b.act)}">${esc(b.label)}${main ? " ←" : ""}</button>`;
  return `<section class="mh-card mh-next" aria-label="${tr("الخطوة التالية")}">
    <div class="mh-next-body"><h2>${tr("الخطوة التالية:")} ${esc(n.title)}</h2>
      ${n.who ? `<div class="mh-next-who">${esc(n.who)}</div>` : ""}
      ${n.checks.length ? `<ul class="mh-next-checks">${n.checks.map((c) => `<li class="${c.ok ? "ok" : "no"}">${c.ok ? "✓" : "✗"} ${esc(c.label)}</li>`).join("")}</ul>` : ""}</div>
    <div class="mh-next-go">${n.main ? btn(n.main, true) : `<span class="text-muted small">${tr("لا يوجد إجراء مطلوب منك الآن.")}</span>`}
      ${(n.extra || []).length ? `<div class="d-flex gap-2 flex-wrap justify-content-center">${n.extra.map((b) => btn(b, false)).join("")}</div>` : ""}</div>
  </section>`;
}

/** The reviewer works on the documentation: for them it goes to the top. */
export const reviewerFirst = (card) => {
  const wf = (card.workflow && card.workflow.actions) || {};
  return card.basic.data_status === "pending_review" && !!(wf.approve || wf.forward || wf.return);
};
