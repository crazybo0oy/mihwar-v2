import { t } from "../assets/js/i18n.js";
// Shared labels and helpers for the evaluation and improvements screens (phase 4).
import { esc, fmtDate } from "../assets/js/ui.js";
import { progressBar } from "./workflow-common.js";

export const LEVELS = { 1: t("ضعيف جدا"), 2: t("ضعيف"), 3: t("مقبول"), 4: t("جيد"), 5: t("ممتاز") };
const LEVEL_CLS = { 1: "danger", 2: "danger", 3: "warn", 4: "role", 5: "ok" };
export const SEVERITY = { critical: [t("حرجة"), "danger"], high: [t("مرتفعة"), "warn"], medium: [t("متوسطة"), "role"], low: [t("منخفضة"), "off"] };
// 2.0.0-b4: opportunities are change & improvement requests (statuses change through actions only)
export const OPP_STATUS = {
  proposed: [t("مسجل"), "role"], under_study: [t("دراسة الأثر"), "role"], approved: [t("معتمد للتنفيذ"), "role"],
  in_progress: [t("قيد التنفيذ"), "warn"], completed: [t("مغلق (منفذ)"), "ok"], deferred: [t("مؤجل"), "off"],
  rejected: [t("مرفوض"), "danger"], cancelled: [t("ملغى"), "off"],
};
export const CHANGE_SOURCE = { evaluation: t("التقييم"), requesting_entity: t("الجهة الطالبة"), internal: t("داخلي") };
export const CHANGE_TYPE = {
  bug_fix: t("إصلاح خلل"), content_update: t("تحديث المحتوى"), design_improvement: t("تحسين التصميم"),
  technical_update: t("تحديث فني"), requirements_change: t("تغيير المتطلبات"), other: t("أخرى"),
};
export const CHANGE_SIZE = { minor: [t("بسيط"), "role"], major: [t("جوهري"), "warn"] };
export const PRIORITY_CLS = { urgent: "danger", high: "warn", medium: "role", low: "off" };
export const RECOMMENDATION = {
  continue: t("الاستمرار بالتشغيل"), update_content: t("تحديث المحتوى التدريبي"), improve_design: t("تطوير التصميم التعليمي"),
  improve_technical: t("تطوير الجوانب الفنية"), redevelop: t("إعادة تطوير السيناريو بالكامل"),
  merge: t("دمج السيناريو مع سيناريو آخر"), retire: t("إيقاف السيناريو"), further_study: t("إجراء دراسة إضافية"),
};
export const REVIEW_STATE = {
  overdue: [t("تجاوز موعد المراجعة"), "danger"], due_soon: [t("تقترب المراجعة"), "warn"], scheduled: [t("مجدولة"), "ok"],
};

export const lbadge = (label, cls) => `<span class="mh-badge ${cls}">${esc(label)}</span>`;
export const mapBadge = (map, code) => (map[code] ? lbadge(map[code][0], map[code][1]) : "—");
export const priorityBadge = (label, code) => (label ? lbadge(label, PRIORITY_CLS[code] || "role") : "—");

// Score 1–5 as a coloured badge; null means not rated (never shown as zero).
export function levelBadge(score) {
  if (!score) return `<span class="text-muted small">${t("لم يقيم")}</span>`;
  const r = Math.max(1, Math.min(5, Math.round(score)));
  return lbadge(`${score} – ${LEVELS[r]}`, LEVEL_CLS[r]);
}

export function resultHtml(r, { compact = false } = {}) {
  if (r.result_score === null || r.result_score === undefined) {
    return `<span class="text-muted">${t("لم يتم التقييم")}</span>`;
  }
  const lvl = Math.max(1, Math.min(5, Math.round(r.result_score)));
  return `<div class="mh-eval-result ${compact ? "is-compact" : ""}">
    <span class="mh-eval-score">${Number(r.result_score).toFixed(2)}</span><span class="text-muted small">${t("من 5")}</span>
    ${lbadge(LEVELS[lvl], LEVEL_CLS[lvl])}
    ${r.partial ? `<span class="mh-badge warn" title="${t("توجد معايير لم تقيم")}">${t("نتيجة جزئية")}</span>` : ""}</div>`;
}

export const coverageHtml = (pct) => progressBar(pct, t("تغطية التقييم"));

export function reviewHtml(date, state) {
  if (!date) return '<span class="text-muted">—</span>';
  return `${fmtDate(date)} ${state ? mapBadge(REVIEW_STATE, state) : ""}`;
}

// Client-side mirror of the server rule (services/evaluations.compute) for the live preview.
export function computeLocal(rows) {
  const rated = rows.filter((r) => r.state === "scored" && r.score);
  const applicableW = rows.filter((r) => r.state !== "not_applicable").reduce((a, r) => a + r.weight, 0);
  const ratedW = rated.reduce((a, r) => a + r.weight, 0);
  const out = { result_score: null, coverage_pct: applicableW ? Math.round((ratedW * 100) / applicableW) : null, partial: false };
  if (ratedW) {
    out.result_score = Math.round((rated.reduce((a, r) => a + r.score * r.weight, 0) / ratedW) * 100) / 100;
    out.partial = out.coverage_pct !== null && out.coverage_pct < 100;
  }
  return out;
}
