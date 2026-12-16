// Main menu (section 5 of the requirements). `perms`: user needs ANY of them to see the item.
// `phase`: development phase that delivers the module; items with phase > CURRENT_PHASE open
// an explicit "under development" page instead of fake screens.

export const CURRENT_PHASE = 5;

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

export const PHASE_NAMES = {
  2: "المرحلة الثانية: سجل السيناريوهات",
  3: "المرحلة الثالثة: التكليفات والمراجعة",
  4: "المرحلة الرابعة: التقييم والتحسين",
  5: "المرحلة الخامسة: المؤشرات والتقارير",
};

export const MODULE_SCOPE = {
  scenarios: "سجل مركزي لجميع السيناريوهات مع رقم مرجعي فريد، وبحث وتصفية وترتيب وأرشفة، وبطاقة من عشرة تبويبات.",
  "scenario-new": "إنشاء بطاقة سيناريو جديدة وحفظ كل تبويب بصورة مستقلة كمسودة.",
  assignments: "توزيع مهام جمع البيانات على الموظفين مع تخصيص أقسام البطاقة لكل موظف، وصفحة مهامي.",
  review: "إرسال البيانات للمراجعة وإعادتها للتعديل واعتمادها، مع سجل كامل لكل خطوة.",
  evaluation: "تقييم الوضع الراهن وفق عشرة محاور بمقياس خماسي وأوزان قابلة للتعديل مع حفظ الإصدارات.",
  improvements: "تسجيل الفجوات وفرص التحسين والأولويات والتوصيات النهائية لكل سيناريو.",
  kpis: "تعريف مؤشرات الأداء واحتسابها آليا مع عرض البسط والمقام وفترة القياس.",
  reports: "التقارير الثلاثة والعشرون مع التصفية والتصدير إلى Excel وCSV والطباعة بصيغة PDF.",
  documents: "إرفاق الوثائق وتصنيفها في مساحة محمية مع التحقق من الأنواع والأحجام والصلاحيات.",
  reference: "إدارة القوائم المرجعية (القطاعات، الإدارات، التصنيفات، التقنيات، المحركات، وغيرها) دون تعديل الشفرة.",
  settings: "تخصيص الهوية والألوان والخطوط وبطاقات اللوحة، ووضع العرض التجريبي المعزول، والنسخ الاحتياطي.",
};
