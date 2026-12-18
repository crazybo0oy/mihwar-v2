"""Reference list categories and their initial (system) options.

Seeded options are generic and non-sensitive. Administrators add, rename and deactivate options
from the reference-data screen; options are never deleted, so historical records keep their labels.
Organisation units (sectors, departments, sections) live in the `departments` table.
"""

# code -> (Arabic name, parent category for two-level lists or None)
CATEGORIES: dict[str, tuple[str, str | None]] = {
    "entity": ("الجهات (الطالبة والمستفيدة)", None),
    "scenario_category": ("تصنيفات السيناريوهات الرئيسية", None),
    "scenario_subcategory": ("التصنيفات الفرعية", "scenario_category"),
    "training_type": ("أنواع التدريب", None),
    "simulation_type": ("أنواع المحاكاة", None),
    "target_group": ("الفئات المستهدفة", None),
    "course": ("الدورات التدريبية", None),
    "skill": ("المهارات", None),
    "technology": ("تقنيات التدريب الافتراضي", None),
    "dev_engine": ("محركات وأدوات التطوير", None),
    "device": ("الأجهزة", None),
    "operational_status": ("الحالات التشغيلية", None),
    "document_type": ("أنواع الوثائق", None),
    "gap_type": ("أنواع الفجوات", None),
    "priority": ("أولويات التطوير", None),
    "srs_section": ("أقسام وثيقة المتطلبات (SRS)", None),  # 2.0.0-b3
}

# category -> [(code, name_ar, name_en)]
SYSTEM_OPTIONS: dict[str, list[tuple[str, str, str | None]]] = {
    "operational_status": [
        ("active", "فعال", "Active"),
        ("inactive", "غير فعال", "Inactive"),
        ("in_development", "قيد التطوير", "In development"),
        ("in_testing", "قيد الاختبار", "In testing"),
        ("suspended", "متوقف مؤقتا", "Suspended"),
        ("needs_update", "يحتاج إلى تحديث", "Needs update"),
        ("out_of_service", "خارج الخدمة", "Out of service"),
        ("unverified", "لم يتم التحقق", "Unverified"),
    ],
    "technology": [
        ("vr", "الواقع الافتراضي", "Virtual Reality"),
        ("ar", "الواقع المعزز", "Augmented Reality"),
        ("mr", "الواقع المختلط", "Mixed Reality"),
        ("desktop_sim", "محاكاة سطح المكتب", "Desktop Simulation"),
        ("video_360", "فيديو 360 درجة", "360 Video"),
        ("interactive_video", "فيديو تفاعلي", "Interactive Video"),
        ("digital_twin", "التوأم الرقمي", "Digital Twin"),
        ("web_sim", "محاكاة عبر الويب", "Web Simulation"),
        ("motion_tracking", "تتبع الحركة", "Motion Tracking"),
        ("interactive_projection", "الإسقاط التفاعلي", "Interactive Projection"),
        ("other", "أخرى", "Other"),
    ],
    "dev_engine": [
        ("unity", "Unity", "Unity"),
        ("unreal", "Unreal Engine", "Unreal Engine"),
        ("webxr", "WebXR", "WebXR"),
        ("threejs", "Three.js", "Three.js"),
        ("storyline", "Articulate Storyline", "Articulate Storyline"),
        ("other", "أخرى", "Other"),
    ],
    "document_type": [
        ("project_doc", "وثيقة المشروع", "Project document"),
        ("tna", "تحليل الاحتياجات التدريبية", "Training needs analysis"),
        ("id_doc", "وثيقة التصميم التعليمي", "Instructional design document"),
        ("storyboard", "المخطط القصصي", "Storyboard"),
        ("technical_doc", "الوثائق الفنية", "Technical documentation"),
        ("operation_manual", "أدلة التشغيل", "Operation manuals"),
        ("maintenance_manual", "أدلة الصيانة", "Maintenance manuals"),
        ("test_report", "تقارير الاختبارات", "Test reports"),
        ("evaluation_report", "تقارير التقييم", "Evaluation reports"),
        ("image", "الصور", "Images"),
        ("impact_evidence", "أدلة النتائج والأثر", "Results and impact evidence"),
        ("approved_reference", "المراجع المعتمدة", "Approved references"),
        ("meeting_minutes", "محضر اجتماع", "Meeting minutes"),  # 2.0.0-b2
        ("handover_minutes", "محضر تسليم", "Handover minutes"),  # 2.0.0-b2
        ("srs", "وثيقة المتطلبات (SRS)", "Requirements document (SRS)"),  # 2.0.0-b3
        ("other", "وثائق أخرى", "Other documents"),
    ],
    "priority": [
        ("urgent", "عاجلة", "Urgent"),
        ("high", "مرتفعة", "High"),
        ("medium", "متوسطة", "Medium"),
        ("low", "منخفضة", "Low"),
    ],
    # 2.0.0-b3: default SRS structure until the owner's template arrives. The administrator renames, reorders,
    # deactivates or adds sections from the reference-data screen; a new SRS version copies the active ones.
    # Codes objectives / stakeholders / scenario_flow / technical are pre-filled from the card on the first draft.
    "srs_section": [
        ("introduction", "المقدمة والغرض من الوثيقة", "Introduction and purpose"),
        ("scope", "نطاق السيناريو", "Scope"),
        ("definitions", "التعريفات والمصطلحات", "Definitions and terms"),
        ("stakeholders", "أصحاب المصلحة والفئة المستهدفة", "Stakeholders and target group"),
        ("objectives", "الأهداف التعليمية", "Learning objectives"),
        ("functional", "المتطلبات الوظيفية", "Functional requirements"),
        ("non_functional", "المتطلبات غير الوظيفية", "Non-functional requirements"),
        ("scenario_flow", "سير السيناريو", "Scenario flow"),
        ("assessment", "التقييم واحتساب النتائج", "Assessment and scoring"),
        ("technical", "المتطلبات الفنية والأجهزة", "Technical requirements and devices"),
        ("constraints", "القيود والافتراضات", "Constraints and assumptions"),
        ("acceptance", "معايير القبول", "Acceptance criteria"),
    ],
    "gap_type": [
        ("data", "فجوة في البيانات والتوثيق", "Data and documentation"),
        ("instructional", "فجوة في التصميم التعليمي", "Instructional design"),
        ("interaction", "فجوة في التصميم التفاعلي", "Interaction design"),
        ("technical", "فجوة فنية", "Technical"),
        ("operational", "فجوة تشغيلية", "Operational"),
        ("assessment", "فجوة في أدوات التقييم", "Assessment"),
        ("other", "أخرى", "Other"),
    ],
    "simulation_type": [
        ("procedural", "محاكاة إجرائية", "Procedural simulation"),
        ("decision", "محاكاة اتخاذ القرار", "Decision-making simulation"),
        ("skill", "محاكاة مهارية", "Skill simulation"),
        ("role_play", "لعب أدوار افتراضي", "Virtual role-play"),
        ("other", "أخرى", "Other"),
    ],
    "training_type": [
        ("basic", "تدريب أساسي", "Basic training"),
        ("specialized", "تدريب تخصصي", "Specialized training"),
        ("refresher", "تدريب تنشيطي", "Refresher training"),
        ("leadership", "تدريب قيادي", "Leadership training"),
        ("other", "أخرى", "Other"),
    ],
}
