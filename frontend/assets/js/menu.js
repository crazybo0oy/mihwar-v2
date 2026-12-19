import { IS_EN, t } from "./i18n.js";
// Main menu (section 5 of the requirements). `perms`: user needs ANY of them to see the item.
// `phase`: development phase that delivered the module (all 14 modules are delivered in 1.0.0).

export const MENU = [
  { id: "dashboard", label: t("لوحة المعلومات"), icon: "layout-dashboard", perms: ["dashboard.view"], phase: 1 },
  { id: "calendar", label: t("تقويمي"), icon: "calendar-days", perms: ["dashboard.view"], phase: 5 },
  { id: "scenarios", label: t("سجل السيناريوهات"), icon: "library", perms: ["scenarios.view_all", "scenarios.view_assigned"], phase: 2 },
  { id: "scenario-new", label: t("إضافة سيناريو"), icon: "file-plus-2", perms: ["scenarios.create"], phase: 2 },
  { id: "assignments", label: t("التكليفات والمهام"), icon: "list-checks", perms: ["assignments.manage", "assignments.view_own"], phase: 3, team: true },
  { id: "review", label: t("مراجعة واعتماد البيانات"), icon: "badge-check", perms: ["workflow.review", "workflow.approve"], phase: 3, team: true },
  { id: "evaluation", label: t("تقييم الوضع الراهن"), icon: "gauge", perms: ["evaluations.manage", "scenarios.view_all"], phase: 4 },
  { id: "improvements", label: t("طلبات التعديل والتحسين"), icon: "git-pull-request", perms: ["improvements.manage", "changes.manage", "scenarios.view_all"], phase: 4 },
  { id: "kpis", label: t("مؤشرات الأداء"), icon: "target", perms: ["kpis.view"], phase: 5 },
  { id: "reports", label: t("التقارير والإحصائيات"), icon: "chart-column", perms: ["reports.view"], phase: 5 },
  { id: "performance", label: t("تقرير قسم التصميم"), icon: "file-bar-chart", perms: ["reports.view"], phase: 5 },
  { id: "documents", label: t("مكتبة الوثائق"), icon: "folder-open", perms: ["documents.view"], phase: 2 },
  { id: "users", label: t("المستخدمون والصلاحيات"), icon: "users", perms: ["users.view", "users.manage"], phase: 1 },
  { id: "reference", label: t("إدارة البيانات المرجعية"), icon: "database", perms: ["reference.manage"], phase: 2 },
  { id: "settings", label: t("إعدادات النظام"), icon: "settings", perms: ["settings.manage", "demo.manage", "data.import", "data.export"], phase: 5 },
  { id: "audit", label: t("سجل التدقيق الإلكتروني"), icon: "shield-check", perms: ["audit.view"], phase: 1 },
  // 2.1.0: system guide (every process explained; updated with every system update)
  { id: "guide", label: t("دليل النظام"), icon: "book-open", perms: ["dashboard.view", "scenarios.view_all", "scenarios.view_assigned"], phase: 5 },
];

// 2.1.0 (personal use): team-only screens stay reachable by link but are not listed in the side menu.
MENU.forEach((m) => { m.defaultLabel = m.label; });

// Administrator-defined menu names (Settings > menu names); empty means the default name.
export function applyMenuLabels(labels) {
  // Custom menu names are written in Arabic by the administrator; the English interface keeps its own names.
  MENU.forEach((m) => { m.label = (!IS_EN && labels && labels[m.id]) || m.defaultLabel; });
}
