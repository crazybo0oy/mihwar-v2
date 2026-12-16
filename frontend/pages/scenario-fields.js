// Field definitions for the scenario card tabs (names match the API schemas).
export const DATA_STATUS = {
  not_started: ["لم يبدأ", "off"], in_progress: ["قيد الإدخال", "warn"], pending_review: ["بانتظار المراجعة", "role"],
  returned: ["معاد للتعديل", "danger"], approved: ["معتمد", "ok"],
};

export const REF_CATEGORIES = ["scenario_category", "scenario_subcategory", "training_type", "simulation_type",
  "operational_status", "entity", "target_group", "skill", "course", "technology", "dev_engine", "device", "document_type"];

export const BASIC = [
  { title: "التعريف", fields: [
    { name: "name_ar", label: "اسم السيناريو بالعربية", req: true, wide: true },
    { name: "name_en", label: "اسم السيناريو بالإنجليزية", ltr: true, wide: true },
    { name: "description", label: "وصف مختصر", type: "textarea" },
  ] },
  { title: "التصنيف والحالة", fields: [
    { name: "main_category_id", label: "التصنيف الرئيسي", type: "ref", ref: "scenario_category" },
    { name: "sub_category_id", label: "التصنيف الفرعي", type: "ref", ref: "scenario_subcategory" },
    { name: "training_type_id", label: "نوع التدريب", type: "ref", ref: "training_type" },
    { name: "simulation_type_id", label: "نوع المحاكاة", type: "ref", ref: "simulation_type" },
    { name: "operational_status_id", label: "الحالة التشغيلية", type: "ref", ref: "operational_status" },
  ] },
  { title: "التواريخ", fields: [
    { name: "created_on", label: "تاريخ الإنشاء", type: "date" },
    { name: "dev_start_date", label: "تاريخ بدء التطوير", type: "date" },
    { name: "dev_end_date", label: "تاريخ الانتهاء من التطوير", type: "date" },
    { name: "first_run_date", label: "تاريخ أول تشغيل", type: "date" },
  ] },
  { title: "أخرى", fields: [
    { name: "keywords", label: "كلمات مفتاحية", hint: "افصل بينها بفاصلة", max: 500, wide: true },
    { name: "general_notes", label: "ملاحظات عامة", type: "textarea" },
  ] },
];

export const ADMIN = [
  { title: "الجهات", fields: [
    { name: "requesting_entity_id", label: "الجهة الطالبة", type: "ref", ref: "entity" },
    { name: "beneficiary_entity_id", label: "الجهة المستفيدة", type: "ref", ref: "entity" },
    { name: "sector_id", label: "القطاع", type: "dept", level: "sector" },
    { name: "department_id", label: "الإدارة", type: "dept", level: "department" },
    { name: "section_id", label: "القسم", type: "dept", level: "section" },
  ] },
  { title: "المسؤولون وفريق العمل", fields: [
    { name: "owner_name", label: "مالك السيناريو", max: 150 },
    { name: "responsible_name", label: "المسؤول عن السيناريو", max: 150 },
    { name: "project_manager", label: "مدير المشروع", max: 150 },
    { name: "developer_entity", label: "الجهة المطورة", max: 200 },
    { name: "responsible_programmer", label: "المبرمج المسؤول", max: 150 },
    { name: "subject_expert", label: "خبير المادة العلمية", max: 150 },
    { name: "team_members", label: "أعضاء فريق العمل", type: "textarea", rows: 2, max: 5000 },
  ] },
  { title: "التطوير والتعاقد والتكلفة", fields: [
    { name: "development_type", label: "نوع التطوير", type: "enum", options: [["internal", "داخلي"], ["external", "خارجي"], ["joint", "مشترك"]] },
    { name: "developer_company", label: "اسم الشركة المطورة", max: 200 },
    { name: "contract_no", label: "رقم العقد أو أمر الشراء", max: 100, ltr: true },
    { name: "estimated_cost", label: "التكلفة التقديرية (درهم)", type: "dec" },
    { name: "actual_cost", label: "التكلفة الفعلية (درهم)", type: "dec" },
    { name: "funding_source", label: "مصدر التمويل", max: 200 },
    { name: "ip_status", label: "حالة الملكية الفكرية", max: 200 },
    { name: "admin_notes", label: "ملاحظات إدارية", type: "textarea" },
  ] },
];

export const TRAINING = [
  { title: "الحاجة التدريبية", fields: [
    { name: "training_need", label: "الحاجة التدريبية", type: "textarea" },
    { name: "problem_addressed", label: "المشكلة التي يعالجها السيناريو", type: "textarea" },
    { name: "current_performance", label: "الأداء الحالي", type: "textarea", rows: 2 },
    { name: "required_performance", label: "الأداء المطلوب", type: "textarea", rows: 2 },
  ] },
  { title: "الفئة المستهدفة والبرنامج", fields: [
    { name: "target_group_id", label: "الفئة المستهدفة", type: "ref", ref: "target_group" },
    { name: "target_job_level", label: "المستوى الوظيفي المستهدف", max: 150 },
    { name: "training_program", label: "البرنامج التدريبي", max: 250 },
    { name: "course_type", label: "نوع الدورة", max: 150 },
    { name: "duration_hours", label: "مدة التدريب (ساعة)", type: "dec" },
    { name: "trainees_per_session", label: "عدد المتدربين في الجلسة", type: "int" },
    { name: "delivery_method", label: "طريقة التنفيذ", max: 200 },
    { name: "knowledge_targeted", label: "المعارف المستهدفة", type: "textarea", rows: 2 },
    { name: "behaviors_targeted", label: "السلوكيات المستهدفة", type: "textarea", rows: 2 },
    { name: "prerequisites", label: "المتطلبات السابقة", type: "textarea", rows: 2 },
    { name: "trainer_role", label: "دور المدرب", type: "textarea", rows: 2 },
    { name: "trainee_role", label: "دور المتدرب", type: "textarea", rows: 2 },
  ] },
  { title: "الأدلة والمراجع", fields: [
    { name: "has_trainer_guide", label: "يوجد دليل للمدرب", type: "bool" },
    { name: "has_trainee_guide", label: "يوجد دليل للمتدرب", type: "bool" },
    { name: "has_approved_reference", label: "يوجد مرجع معتمد", type: "bool" },
    { name: "has_sop", label: "يوجد إجراء عمل قياسي", type: "bool" },
    { name: "training_notes", label: "ملاحظات تدريبية", type: "textarea" },
  ] },
];
export const TRAINING_LISTS = [
  { name: "objectives", title: "الأهداف التدريبية", addLabel: "إضافة هدف", fields: [
    { name: "objective_text", label: "الهدف", max: 2000, cls: "col-md-8" },
    { name: "is_measurable", label: "قابل للقياس", type: "bool", cls: "col-md-3" }] },
  { name: "skills", title: "المهارات المستهدفة", addLabel: "إضافة مهارة", fields: [
    { name: "skill_id", label: "من القائمة", type: "ref", ref: "skill" },
    { name: "skill_text", label: "أو نص حر" }] },
  { name: "courses", title: "الدورات المرتبطة", addLabel: "إضافة دورة", fields: [
    { name: "course_id", label: "من القائمة", type: "ref", ref: "course" },
    { name: "course_text", label: "أو نص حر" }] },
];

export const DESIGN = [
  { title: "وثائق التصميم", fields: [
    { name: "has_id_document", label: "توجد وثيقة تصميم تعليمي", type: "bool" },
    { name: "has_tna_document", label: "توجد وثيقة تحليل احتياج", type: "bool" },
    { name: "has_measurable_objectives", label: "الأهداف قابلة للقياس", type: "bool" },
    { name: "has_storyboard", label: "توجد لوحة قصصية (Storyboard)", type: "bool" },
  ] },
  { title: "المشاهد والتفاعل", fields: [
    { name: "scenes_count", label: "عدد المشاهد", type: "int" },
    { name: "interactivity_level", label: "مستوى التفاعل", type: "enum", options: [["low", "منخفض"], ["medium", "متوسط"], ["high", "مرتفع"]] },
    { name: "interaction_types", label: "أنواع التفاعل", max: 500 },
    { name: "scenes_description", label: "وصف المشاهد", type: "textarea" },
    { name: "has_decision_points", label: "نقاط اتخاذ قرار", type: "bool" },
    { name: "has_multiple_paths", label: "مسارات متعددة", type: "bool" },
    { name: "has_feedback", label: "تغذية راجعة", type: "bool" },
    { name: "has_scoring", label: "نظام نقاط أو تقييم", type: "bool" },
    { name: "has_difficulty_levels", label: "مستويات صعوبة", type: "bool" },
    { name: "allows_retry", label: "إمكانية الإعادة", type: "bool" },
    { name: "has_success_criteria", label: "معايير نجاح واضحة", type: "bool" },
  ] },
  { title: "تجربة المستخدم", fields: [
    { name: "users_participated", label: "شارك المستخدمون في التصميم", type: "bool" },
    { name: "ux_tests_done", label: "أجريت اختبارات تجربة المستخدم", type: "bool" },
    { name: "has_improvement_loop", label: "توجد آلية تحسين مستمر", type: "bool" },
    { name: "design_notes", label: "ملاحظات التصميم", type: "textarea" },
  ] },
];
export const DESIGN_LISTS = [
  { name: "scenes", title: "قائمة المشاهد", addLabel: "إضافة مشهد", fields: [
    { name: "title", label: "عنوان المشهد", cls: "col-md-4" }, { name: "description", label: "الوصف", max: 5000 }] },
];

export const TECHNICAL = [
  { title: "التقنية والتطوير", fields: [
    { name: "technology_id", label: "التقنية", type: "ref", ref: "technology" },
    { name: "engine_id", label: "محرك أو أداة التطوير", type: "ref", ref: "dev_engine" },
    { name: "engine_version", label: "إصدار المحرك", max: 50, ltr: true },
    { name: "programming_language", label: "لغة البرمجة", max: 100, ltr: true },
    { name: "scenario_version", label: "إصدار السيناريو", max: 50, ltr: true },
    { name: "supported_os", label: "أنظمة التشغيل المدعومة", max: 200 },
  ] },
  { title: "الأجهزة والمواصفات", fields: [
    { name: "headset_type", label: "نوع النظارة", max: 200 },
    { name: "required_devices", label: "الأجهزة المطلوبة (وصف)", max: 500 },
    { name: "devices_available", label: "عدد الأجهزة المتاحة", type: "int" },
    { name: "min_specs", label: "الحد الأدنى للمواصفات", type: "textarea", rows: 2, max: 5000 },
    { name: "recommended_specs", label: "المواصفات الموصى بها", type: "textarea", rows: 2, max: 5000 },
    { name: "works_offline", label: "يعمل دون اتصال", type: "bool" },
    { name: "needs_network", label: "يحتاج إلى شبكة", type: "bool" },
    { name: "multi_user", label: "متعدد المستخدمين", type: "bool" },
    { name: "supports_arabic", label: "يدعم العربية", type: "bool" },
    { name: "supports_english", label: "يدعم الإنجليزية", type: "bool" },
  ] },
  { title: "الملفات والتوثيق", fields: [
    { name: "has_source_files", label: "تتوفر الملفات المصدرية", type: "bool" },
    { name: "has_code_repository", label: "يوجد مستودع للشفرة", type: "bool" },
    { name: "has_technical_docs", label: "يوجد توثيق فني", type: "bool" },
    { name: "has_operation_manual", label: "يوجد دليل تشغيل", type: "bool" },
    { name: "has_maintenance_manual", label: "يوجد دليل صيانة", type: "bool" },
    { name: "source_location", label: "مكان حفظ الملفات المصدرية المعتمد", max: 500, wide: true,
      hint: "لا ترفع الملفات المصدرية الكبيرة إلى النظام، سجل موقعها المعتمد فقط." },
  ] },
  { title: "الدعم والصيانة", fields: [
    { name: "last_update_date", label: "تاريخ آخر تحديث", type: "date" },
    { name: "last_test_date", label: "تاريخ آخر اختبار", type: "date" },
    { name: "license_status", label: "حالة الترخيص", max: 200 },
    { name: "support_status", label: "حالة الدعم الفني", max: 200 },
    { name: "backup_status", label: "حالة النسخ الاحتياطي", max: 200 },
    { name: "third_party_dependency", label: "يعتمد على طرف خارجي", type: "bool" },
    { name: "internally_modifiable", label: "قابل للتعديل داخليا", type: "bool" },
    { name: "technical_issues", label: "المشكلات الفنية", type: "textarea" },
    { name: "technical_notes", label: "ملاحظات فنية", type: "textarea" },
  ] },
];
export const TECHNICAL_LISTS = [
  { name: "devices", title: "الأجهزة المستخدمة", addLabel: "إضافة جهاز", fields: [
    { name: "device_id", label: "من القائمة", type: "ref", ref: "device" },
    { name: "device_text", label: "أو نص حر" },
    { name: "quantity", label: "العدد", type: "int", cls: "col-md-2" }] },
];

export const USAGE = [
  { title: "ملف التشغيل", fields: [
    { name: "run_locations", label: "أماكن التشغيل", max: 500, wide: true },
    { name: "has_run_schedule", label: "يوجد جدول تشغيل", type: "bool" },
    { name: "usage_rate_note", label: "وصف معدل الاستخدام", max: 300 },
    { name: "low_usage_reasons", label: "أسباب ضعف الاستخدام", type: "textarea", rows: 2 },
    { name: "stop_reasons", label: "أسباب التوقف", type: "textarea", rows: 2 },
    { name: "operational_notes", label: "ملاحظات تشغيلية", type: "textarea", rows: 2 },
  ] },
];
export const USAGE_RECORD = [
  { title: "", fields: [
    { name: "record_type", label: "نوع السجل", type: "enum", req: true, options: [["monthly", "إحصائية شهرية"], ["session", "جلسة تدريبية"]] },
    { name: "period_start", label: "بداية الفترة أو تاريخ الجلسة", type: "date", req: true },
    { name: "period_end", label: "نهاية الفترة", type: "date" },
    { name: "runs_count", label: "عدد مرات التشغيل", type: "int" },
    { name: "sessions_count", label: "عدد الجلسات", type: "int" },
    { name: "trainees_count", label: "عدد المتدربين", type: "int" },
    { name: "trainers_count", label: "عدد المدربين", type: "int" },
    { name: "training_hours", label: "الساعات التدريبية", type: "dec" },
    { name: "courses_count", label: "عدد الدورات", type: "int" },
    { name: "location", label: "مكان التشغيل", max: 200 },
    { name: "notes", label: "ملاحظات", type: "textarea", rows: 2, max: 5000 },
  ] },
];

export const RESULTS = [
  { title: "أدوات التقييم", fields: [
    { name: "has_assessment", label: "يوجد تقييم للمتدربين", type: "bool" },
    { name: "has_pre_test", label: "يوجد اختبار قبلي", type: "bool" },
    { name: "has_post_test", label: "يوجد اختبار بعدي", type: "bool" },
    { name: "has_transfer_measure", label: "يقاس انتقال أثر التدريب", type: "bool" },
    { name: "assessment_tool_type", label: "نوع أداة التقييم", max: 200 },
    { name: "assessed_count", label: "عدد المتدربين الذين تم تقييمهم", type: "int" },
  ] },
  { title: "النتائج المقاسة (%)", fields: [
    { name: "pre_test_avg", label: "متوسط الاختبار القبلي", type: "dec", maxv: 100 },
    { name: "post_test_avg", label: "متوسط الاختبار البعدي", type: "dec", maxv: 100 },
    { name: "pass_rate", label: "نسبة النجاح", type: "dec", maxv: 100 },
    { name: "objectives_rate", label: "نسبة تحقق الأهداف", type: "dec", maxv: 100 },
    { name: "trainee_satisfaction", label: "رضا المتدربين", type: "dec", maxv: 100 },
    { name: "trainer_satisfaction", label: "رضا المدربين", type: "dec", maxv: 100 },
    { name: "beneficiary_satisfaction", label: "رضا الجهة المستفيدة", type: "dec", maxv: 100 },
  ] },
  { title: "مصدر البيانات والأدلة", fields: [
    { name: "data_source", label: "مصدر البيانات", max: 300, hint: "إلزامي عند إدخال أي نتيجة مقاسة" },
    { name: "measurement_period", label: "فترة القياس", max: 100 },
    { name: "sample_size", label: "حجم العينة", type: "int" },
    { name: "measurement_date", label: "تاريخ القياس", type: "date" },
    { name: "field_results", label: "النتائج الميدانية", type: "textarea", rows: 2 },
    { name: "evidence", label: "الأدلة الداعمة", type: "textarea", rows: 2 },
    { name: "results_notes", label: "ملاحظات", type: "textarea", rows: 2 },
  ] },
];
export const IMPACT_KIND = { output: "مخرج", outcome: "نتيجة", impact: "أثر" };
export const IMPACT_AREA = {
  operational: "تشغيلي", institutional: "مؤسسي", strategic: "استراتيجي",
  financial_saving: "وفر مالي", time_saving: "وفر في الوقت", other: "أخرى",
};
export const IMPACT = [
  { title: "", fields: [
    { name: "record_kind", label: "النوع", type: "enum", req: true, options: Object.entries(IMPACT_KIND) },
    { name: "impact_area", label: "المجال", type: "enum", req: true, options: Object.entries(IMPACT_AREA) },
    { name: "value_amount", label: "القيمة", type: "dec", min: -1e12 },
    { name: "value_unit", label: "وحدة القيمة", max: 50 },
    { name: "description", label: "الوصف", type: "textarea", req: true, rows: 2, max: 5000 },
    { name: "evidence", label: "الدليل", type: "textarea", req: true, rows: 2, max: 5000, hint: "لا يقبل تسجيل أي أثر دون دليل." },
    { name: "data_source", label: "مصدر البيانات", max: 300 },
    { name: "measurement_period", label: "فترة القياس", max: 100 },
    { name: "sample_size", label: "حجم العينة", type: "int" },
    { name: "measurement_date", label: "تاريخ القياس", type: "date" },
    { name: "notes", label: "ملاحظات", type: "textarea", rows: 2, max: 5000 },
  ] },
];

export const TABS = [
  { id: "basic", label: "البيانات الأساسية", icon: "file-text", groups: BASIC },
  { id: "administrative", label: "البيانات الإدارية", icon: "building-2", groups: ADMIN },
  { id: "training", label: "البيانات التدريبية", icon: "graduation-cap", groups: TRAINING, lists: TRAINING_LISTS },
  { id: "design", label: "التصميم والمحتوى", icon: "pen-tool", groups: DESIGN, lists: DESIGN_LISTS },
  { id: "technical", label: "البيانات الفنية", icon: "cpu", groups: TECHNICAL, lists: TECHNICAL_LISTS },
  { id: "usage", label: "الاستخدام والتشغيل", icon: "activity", groups: USAGE },
  { id: "results", label: "النتائج والأثر", icon: "award", groups: RESULTS },
  { id: "evaluation", label: "تقييم الوضع الراهن", icon: "gauge", lazy: true },
  { id: "improvements", label: "الفجوات وفرص التحسين", icon: "trending-up", lazy: true },
  { id: "attachments", label: "المرفقات", icon: "paperclip" },
  { id: "review", label: "الاكتمال والمراجعة", icon: "badge-check", special: true },
];
