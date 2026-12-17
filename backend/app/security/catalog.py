"""Permission catalog and default role definitions.

Permission codes are stable identifiers used by the backend (require_permission)
and by the frontend menu. Role defaults are synced by `bootstrap.sync_rbac`;
the administrator may later adjust non-admin role permissions from the UI.
"""

# (code, module, Arabic name)
PERMISSIONS: list[tuple[str, str, str]] = [
    ("dashboard.view", "dashboard", "عرض لوحة المعلومات"),
    ("scenarios.view_all", "scenarios", "الاطلاع على جميع السيناريوهات"),
    ("scenarios.view_assigned", "scenarios", "الاطلاع على السيناريوهات المكلف بها"),
    ("scenarios.create", "scenarios", "إضافة سيناريو"),
    ("scenarios.edit", "scenarios", "تعديل جميع بيانات السيناريو"),
    ("scenarios.edit_technical", "scenarios", "إدخال البيانات الفنية ومعلومات التطوير"),
    ("scenarios.edit_admin_training", "scenarios", "إدخال البيانات الإدارية والتدريبية"),
    ("scenarios.archive", "scenarios", "أرشفة السيناريوهات واستعادتها"),
    ("assignments.manage", "assignments", "توزيع التكليفات ومتابعة الإنجاز"),
    ("assignments.view_own", "assignments", "الاطلاع على المهام المكلف بها"),
    ("workflow.submit", "workflow", "إرسال البيانات للمراجعة"),
    ("workflow.review", "workflow", "مراجعة البيانات وتسجيل الملاحظات"),
    ("workflow.return", "workflow", "إعادة البيانات للتعديل"),
    ("workflow.approve", "workflow", "اعتماد البيانات"),
    ("workflow.reopen", "workflow", "إعادة فتح البطاقة المعتمدة"),
    ("evaluations.manage", "evaluations", "تقييم الوضع الراهن"),
    ("evaluations.criteria", "evaluations", "إدارة معايير التقييم وأوزانها"),
    ("improvements.manage", "improvements", "إدارة الفجوات وفرص التحسين"),
    ("kpis.view", "kpis", "الاطلاع على مؤشرات الأداء"),
    ("kpis.manage", "kpis", "إدارة مؤشرات الأداء"),
    ("reports.view", "reports", "الاطلاع على التقارير"),
    ("reports.export", "reports", "تصدير التقارير"),
    ("documents.view", "documents", "الاطلاع على الوثائق"),
    ("documents.upload", "documents", "إرفاق الوثائق"),
    ("users.view", "users", "الاطلاع على المستخدمين"),
    ("users.manage", "users", "إدارة المستخدمين"),
    ("roles.manage", "users", "إدارة الأدوار والصلاحيات"),
    ("reference.manage", "reference", "إدارة البيانات المرجعية"),
    ("settings.manage", "settings", "إدارة إعدادات النظام وتخصيص الواجهة"),
    ("backups.manage", "settings", "إدارة النسخ الاحتياطية"),
    ("data.import", "data", "استيراد البيانات"),
    ("data.export", "data", "تصدير جميع البيانات"),
    ("demo.manage", "settings", "إدارة وضع العرض التجريبي"),
    ("audit.view", "audit", "الاطلاع على سجل التدقيق"),
    # 2.0.0: design requests (process 1)
    ("requests.study", "requests", "تسجيل الطلب ودراسته وتسجيل الجدوى"),
    ("requests.approve", "requests", "اعتماد طلب التصميم أو رفضه أو تأجيله وتحديد الأولوية"),
    # 2.0.0-b2: development (process 2)
    ("development.manage", "development", "إدارة التطوير: الاجتماعات وخطة المشروع والتسليم"),
    ("phases.test", "development", "تسجيل نتيجة اختبار مراحل الخطة"),
    ("acceptance.record", "development", "تسجيل اجتماع اختبار القبول ونتيجته"),
    # 2.0.0-b3: requirements document (SRS) and storyboard
    ("srs.edit", "development", "تحرير مسودة وثيقة المتطلبات (SRS) والمخطط القصصي"),
    ("srs.approve", "development", "اعتماد إصدار وثيقة المتطلبات (SRS) بعد اجتماع اعتماد المتطلبات"),
    # 2.0.0-b4: change & improvement requests (process 3)
    ("changes.manage", "changes", "تسجيل طلبات التعديل والتحسين ودراسة أثرها وتنفيذها وإغلاقها"),
    ("changes.approve", "changes", "اعتماد طلب التعديل أو رفضه أو تأجيله أو إلغاؤه وتحديد الأولوية"),
]

# When a permission first appears in an existing installation (upgrade), it is granted to every existing role
# whose defaults include it, together with these companion codes (if also in that role's defaults), so nobody
# loses what the new release gives their role. Fresh installs simply get the defaults below.
RELEASE_COMPANIONS: dict[str, tuple[str, ...]] = {
    "requests.study": ("scenarios.create",),
}

# 2.0.0-b4: on upgrade, every role (system or custom) holding the old code also receives the new one, because
# opportunities (improvements.manage) became change requests (changes.manage).
RELEASE_INHERITS: dict[str, str] = {
    "changes.manage": "improvements.manage",
}

ALL_CODES = [p[0] for p in PERMISSIONS]

ADMIN_ROLE = "admin"

# code -> (name_ar, name_en, description, default permissions)
ROLES: dict[str, tuple[str, str, str, list[str]]] = {
    "admin": (
        "مدير النظام",
        "System Administrator",
        "إدارة المستخدمين والصلاحيات والبيانات المرجعية والإعدادات والنسخ الاحتياطية وسجل التدقيق.",
        ALL_CODES,
    ),
    "section_head": (
        "رئيس القسم",
        "Section Head",
        "الاطلاع على جميع السيناريوهات وتوزيع التكليفات والمراجعة والاعتماد ومتابعة التقارير والمؤشرات.",
        [
            "dashboard.view", "scenarios.view_all", "scenarios.create", "scenarios.edit", "scenarios.archive",
            "assignments.manage", "assignments.view_own", "workflow.review", "workflow.return",
            "workflow.approve", "workflow.reopen", "evaluations.manage", "improvements.manage",
            "kpis.view", "kpis.manage", "reports.view", "reports.export", "documents.view",
            "documents.upload", "users.view", "requests.study", "requests.approve",
            "development.manage", "phases.test", "acceptance.record", "srs.edit", "srs.approve",
            "changes.manage", "changes.approve",
        ],
    ),
    "programmer": (
        "المبرمج",
        "Programmer",
        "إدخال البيانات الفنية ومعلومات التطوير للسيناريوهات المكلف بها وإرفاق الوثائق المصرح بها.",
        [
            "dashboard.view", "scenarios.view_assigned", "scenarios.edit_technical", "assignments.view_own",
            "workflow.submit", "documents.view", "documents.upload", "srs.edit",
        ],
    ),
    "employee": (
        "الموظف",
        "Employee",
        "إدخال البيانات الإدارية والتدريبية للسيناريوهات المكلف بها واستكمال المهام.",
        [
            "dashboard.view", "scenarios.view_assigned", "scenarios.edit_admin_training", "assignments.view_own",
            "workflow.submit", "documents.view", "documents.upload", "scenarios.create", "requests.study",
            "development.manage", "phases.test", "acceptance.record", "srs.edit", "srs.approve",
            "changes.manage", "changes.approve",
        ],
    ),
    "reviewer": (
        "المراجع",
        "Reviewer",
        "مراجعة البيانات وتسجيل الملاحظات وإعادتها للتعديل ورفعها للاعتماد.",
        [
            "dashboard.view", "scenarios.view_all", "assignments.view_own", "workflow.review",
            "workflow.return", "documents.view", "reports.view",
        ],
    ),
    "viewer": (
        "مستخدم الاطلاع",
        "Viewer",
        "الاطلاع على البيانات والتقارير المصرح بها دون تعديل.",
        ["dashboard.view", "scenarios.view_all", "reports.view", "kpis.view", "documents.view"],
    ),
}
