// Main menu (section 5 of the requirements). `perms`: user needs ANY of them to see the item.
// `phase`: development phase that delivered the module (all 14 modules are delivered in 1.0.0).

export const MENU = [
  { id: "dashboard", label: "لوحة المعلومات", icon: "layout-dashboard", perms: ["dashboard.view"], phase: 1 },
  { id: "scenarios", label: "سجل السيناريوهات", icon: "library", perms: ["scenarios.view_all", "scenarios.view_assigned"], phase: 2 },
  { id: "scenario-new", label: "إضافة سيناريو", icon: "file-plus-2", perms: ["scenarios.create"], phase: 2 },
  { id: "assignments", label: "التكليفات والمهام", icon: "list-checks", perms: ["assignments.manage", "assignments.view_own"], phase: 3 },
  { id: "review", label: "مراجعة واعتماد البيانات", icon: "badge-check", perms: ["workflow.review", "workflow.approve"], phase: 3 },
  { id: "evaluation", label: "تقييم الوضع الراهن", icon: "gauge", perms: ["evaluations.manage", "scenarios.view_all"], phase: 4 },
  { id: "improvements", label: "فرص التحسين", icon: "trending-up", perms: ["improvements.manage", "scenarios.view_all"], phase: 4 },
  { id: "kpis", label: "مؤشرات الأداء", icon: "target", perms: ["kpis.view"], phase: 5 },
  { id: "reports", label: "التقارير والإحصائيات", icon: "chart-column", perms: ["reports.view"], phase: 5 },
  { id: "documents", label: "مكتبة الوثائق", icon: "folder-open", perms: ["documents.view"], phase: 2 },
  { id: "users", label: "المستخدمون والصلاحيات", icon: "users", perms: ["users.view", "users.manage"], phase: 1 },
  { id: "reference", label: "إدارة البيانات المرجعية", icon: "database", perms: ["reference.manage"], phase: 2 },
  { id: "settings", label: "إعدادات النظام", icon: "settings", perms: ["settings.manage", "demo.manage", "data.import", "data.export"], phase: 5 },
  { id: "audit", label: "سجل التدقيق الإلكتروني", icon: "shield-check", perms: ["audit.view"], phase: 1 },
];

MENU.forEach((m) => { m.defaultLabel = m.label; });

// Administrator-defined menu names (Settings > menu names); empty means the default name.
export function applyMenuLabels(labels) {
  MENU.forEach((m) => { m.label = (labels && labels[m.id]) || m.defaultLabel; });
}
