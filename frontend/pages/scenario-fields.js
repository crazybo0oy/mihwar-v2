import { t } from "../assets/js/i18n.js";
// Field definitions for the scenario card tabs (names match the API schemas).
export const DATA_STATUS = {
  not_started: [t("لم يبدأ"), "off"], in_progress: [t("قيد الإدخال"), "warn"], pending_review: [t("بانتظار المراجعة"), "role"],
  returned: [t("معاد للتعديل"), "danger"], approved: [t("معتمد"), "ok"],
};

// 2.0.0: lifecycle stage of the scenario (separate from the card documentation status above).
export const STAGES = {
  new_request: [t("طلب جديد"), "warn"], under_study: [t("قيد الدراسة"), "role"],
  approved_for_execution: [t("معتمد للتنفيذ"), "ok"], in_development: [t("قيد التطوير"), "role"],
  acceptance: [t("اختبار القبول"), "role"], in_service: [t("في الخدمة"), "ok"],
  rejected: [t("مرفوض"), "danger"], deferred: [t("مؤجل"), "warn"], cancelled: [t("ملغى"), "off"],
};
// Main path shown in the stepper; rejected/deferred/cancelled are shown as a side badge.
export const STAGE_PATH = ["new_request", "under_study", "approved_for_execution", "in_development", "acceptance", "in_service"];
export const ORIGINS = { request: t("طلب تصميم"), inventory: t("سيناريو قائم (حصر)") };
export const FEASIBILITY = { feasible: t("نقدر"), conditional: t("نقدر بشروط"), not_feasible: t("لا نقدر") };
export const STAGE_ACTIONS = {
  start_study: t("بدء الدراسة"), approve: t("اعتماد الطلب"), reject: t("رفض الطلب"), defer: t("تأجيل الطلب"),
  resume: t("استئناف الدراسة"), cancel: t("إلغاء الطلب"), create: t("تسجيل البطاقة"), override: t("تعديل يدوي للمرحلة"),
  migrate: t("ترحيل 2.0.0"), status_sync: t("مزامنة مع الحالة التشغيلية"),
  dev_start: t("بدء التطوير"), acceptance: t("اختبار القبول"), accept_fail: t("لم يعتمد القبول"), handover: t("التسليم"),
  back: t("رجوع خطوة"), advance: t("الانتقال للمرحلة التالية"),
};

export const REQUEST = [
  { title: t("بيانات الطلب"), fields: [
    { name: "request_date", label: t("تاريخ الطلب"), type: "date" },
    { name: "request_ref_no", label: t("رقم الكتاب أو المرجع"), max: 100 },
    { name: "desired_date", label: t("التاريخ المرغوب للتسليم"), type: "date" },
    { name: "requester_name", label: t("اسم ممثل الجهة الطالبة"), max: 150 },
    { name: "requester_contact", label: t("وسيلة التواصل"), max: 200 },
    { name: "idea_summary", label: t("ملخص الفكرة أو المشكلة"), type: "textarea" },
  ] },
  // 2.1.0: study and the programmers' technical opinion in one section (filled in a session with them)
  { title: t("الجدوى والرأي الفني"), fields: [
    { name: "study_date", label: t("تاريخ الدراسة"), type: "date" },
    { name: "tech_attendees", label: t("الحاضرون من المبرمجين"), max: 500 },
    { name: "tech_requirements", label: t("المتطلبات الفنية (الجهاز، فردي أو جماعي، المشاهد الرئيسية)"), type: "textarea", rows: 3, max: 10000 },
    { name: "tech_tools", label: t("البرامج والأدوات"), type: "textarea", rows: 2, max: 10000 },
    { name: "tech_approach", label: t("طريقة البناء"), type: "textarea", rows: 3, max: 10000 },
    { name: "est_duration_days", label: t("المدة التقديرية (يوم)"), type: "int" },
    { name: "est_effort_days", label: t("الجهد التقديري (يوم عمل)"), type: "dec", step: "0.5" },
    { name: "resources", label: t("الموارد المطلوبة"), type: "textarea", rows: 2 },
    { name: "risks", label: t("الصعوبات والمخاطر"), type: "textarea", rows: 2 },
    { name: "feasibility", label: t("الخلاصة: هل نقدر؟"), type: "enum", options: Object.entries(FEASIBILITY) },
    { name: "initial_study", label: t("ملاحظات الدراسة"), type: "textarea", rows: 3, max: 20000 },
  ] },
];

export const REF_CATEGORIES = ["priority", "scenario_category", "scenario_subcategory", "training_type", "simulation_type",
  "operational_status", "entity", "target_group", "skill", "course", "technology", "dev_engine", "device", "document_type",
  "scenario_file_type"];

export const BASIC = [
  { title: t("التعريف"), fields: [
    { name: "name_ar", label: t("اسم السيناريو بالعربية"), req: true, wide: true },
    { name: "name_en", label: t("اسم السيناريو بالإنجليزية"), ltr: true, wide: true },
    { name: "description", label: t("وصف مختصر"), type: "textarea" },
  ] },
  { title: t("التصنيف والحالة"), fields: [
    { name: "main_category_id", label: t("التصنيف الرئيسي"), type: "ref", ref: "scenario_category" },
    { name: "sub_category_id", label: t("التصنيف الفرعي"), type: "ref", ref: "scenario_subcategory" },
    { name: "training_type_id", label: t("نوع التدريب"), type: "ref", ref: "training_type" },
    { name: "virtual_type_id", label: t("نوع التقنية الافتراضية"), type: "ref", ref: "virtual_type" },
    { name: "simulation_type_id", label: t("نوع المحاكاة"), type: "ref", ref: "simulation_type" },
    { name: "operational_status_id", label: t("الحالة التشغيلية"), type: "ref", ref: "operational_status" },
    { name: "priority_id", label: t("أولوية الطلب"), type: "ref", ref: "priority" },
  ] },
  { title: t("التواريخ"), fields: [
    { name: "created_on", label: t("تاريخ الإنشاء"), type: "date" },
    { name: "dev_start_date", label: t("تاريخ بدء التطوير"), type: "date" },
    { name: "dev_end_date", label: t("تاريخ الانتهاء من التطوير"), type: "date" },
    { name: "first_run_date", label: t("تاريخ أول تشغيل"), type: "date" },
  ] },
  { title: t("أخرى"), fields: [
    { name: "keywords", label: t("كلمات مفتاحية"), hint: t("افصل بينها بفاصلة"), max: 500, wide: true },
    { name: "general_notes", label: t("ملاحظات عامة"), type: "textarea" },
  ] },
];

export const ADMIN = [
  { title: t("الجهات"), fields: [
    { name: "requesting_entity_id", label: t("الجهة الطالبة"), type: "ref", ref: "entity" },
    { name: "sector_id", label: t("القطاع"), type: "dept", level: "sector" },
    { name: "department_id", label: t("الإدارة"), type: "dept", level: "department" },
    { name: "section_id", label: t("القسم"), type: "dept", level: "section" },
  ] },
  { title: t("المسؤولون وفريق العمل"), fields: [
    { name: "owner_name", label: t("مالك السيناريو"), max: 150 },
    { name: "responsible_name", label: t("المسؤول عن السيناريو"), max: 150 },
    { name: "project_manager", label: t("مدير المشروع"), max: 150 },
    { name: "developer_entity", label: t("الجهة المطورة"), max: 200 },
    { name: "responsible_programmer", label: t("المبرمج المسؤول"), max: 150 },
    { name: "subject_expert", label: t("خبير المادة العلمية"), max: 150 },
    { name: "team_members", label: t("أعضاء فريق العمل"), type: "textarea", rows: 2, max: 5000 },
  ] },
  { title: t("التطوير والتعاقد والتكلفة"), fields: [
    { name: "development_type", label: t("نوع التطوير"), type: "enum", options: [["internal", t("داخلي")], ["external", t("خارجي")], ["joint", t("مشترك")]] },
    { name: "developer_company", label: t("اسم الشركة المطورة"), max: 200 },
    { name: "contract_no", label: t("رقم العقد أو أمر الشراء"), max: 100, ltr: true },
    { name: "estimated_cost", label: t("التكلفة التقديرية (درهم)"), type: "dec" },
    { name: "actual_cost", label: t("التكلفة الفعلية (درهم)"), type: "dec" },
    { name: "funding_source", label: t("مصدر التمويل"), max: 200 },
    { name: "ip_status", label: t("حالة الملكية الفكرية"), max: 200 },
    { name: "admin_notes", label: t("ملاحظات إدارية"), type: "textarea" },
  ] },
];

export const TRAINING = [
  { title: t("الحاجة التدريبية"), fields: [
    { name: "training_need", label: t("الحاجة التدريبية"), type: "textarea" },
    { name: "problem_addressed", label: t("المشكلة التي يعالجها السيناريو"), type: "textarea" },
    { name: "current_performance", label: t("الأداء الحالي"), type: "textarea", rows: 2 },
    { name: "required_performance", label: t("الأداء المطلوب"), type: "textarea", rows: 2 },
  ] },
  { title: t("الفئة المستهدفة والبرنامج"), fields: [
    { name: "target_group_id", label: t("الفئة المستهدفة"), type: "ref", ref: "target_group" },
    { name: "target_job_level", label: t("المستوى الوظيفي المستهدف"), max: 150 },
    { name: "training_program", label: t("البرنامج التدريبي"), max: 250 },
    { name: "course_type", label: t("نوع الدورة"), max: 150 },
    { name: "duration_hours", label: t("مدة التدريب (ساعة)"), type: "dec" },
    { name: "trainees_per_session", label: t("عدد المتدربين في الجلسة"), type: "int" },
    { name: "delivery_method", label: t("طريقة التنفيذ"), max: 200 },
    { name: "knowledge_targeted", label: t("المعارف المستهدفة"), type: "textarea", rows: 2 },
    { name: "behaviors_targeted", label: t("السلوكيات المستهدفة"), type: "textarea", rows: 2 },
    { name: "prerequisites", label: t("المتطلبات السابقة"), type: "textarea", rows: 2 },
    { name: "trainer_role", label: t("دور المدرب"), type: "textarea", rows: 2 },
    { name: "trainee_role", label: t("دور المتدرب"), type: "textarea", rows: 2 },
  ] },
  { title: t("الأدلة والمراجع"), fields: [
    { name: "has_trainer_guide", label: t("يوجد دليل للمدرب"), type: "bool" },
    { name: "has_trainee_guide", label: t("يوجد دليل للمتدرب"), type: "bool" },
    { name: "has_approved_reference", label: t("يوجد مرجع معتمد"), type: "bool" },
    { name: "has_sop", label: t("يوجد إجراء عمل قياسي"), type: "bool" },
    { name: "training_notes", label: t("ملاحظات تدريبية"), type: "textarea" },
  ] },
];
export const TRAINING_LISTS = [
  { name: "objectives", title: t("الأهداف التدريبية"), addLabel: t("إضافة هدف"), fields: [
    { name: "objective_text", label: t("الهدف"), max: 2000, cls: "col-md-8" },
    { name: "is_measurable", label: t("قابل للقياس"), type: "bool", cls: "col-md-3" }] },
  { name: "skills", title: t("المهارات المستهدفة"), addLabel: t("إضافة مهارة"), fields: [
    { name: "skill_id", label: t("من القائمة"), type: "ref", ref: "skill" },
    { name: "skill_text", label: t("أو نص حر") }] },
  { name: "courses", title: t("الدورات المرتبطة"), addLabel: t("إضافة دورة"), fields: [
    { name: "course_id", label: t("من القائمة"), type: "ref", ref: "course" },
    { name: "course_text", label: t("أو نص حر") }] },
];

export const DESIGN = [
  { title: t("وثائق التصميم"), fields: [
    { name: "has_id_document", label: t("توجد وثيقة تصميم تعليمي"), type: "bool" },
    { name: "has_tna_document", label: t("توجد وثيقة تحليل احتياج"), type: "bool" },
    { name: "has_measurable_objectives", label: t("الأهداف قابلة للقياس"), type: "bool" },
    { name: "has_storyboard", label: t("توجد لوحة قصصية (Storyboard) – نعم تلقائيا عند اعتماد وثيقة المتطلبات"), type: "bool" },
  ] },
  { title: t("المشاهد والتفاعل"), fields: [
    { name: "scenes_count", label: t("عدد المشاهد (يحسب تلقائيا من قائمة المشاهد)"), type: "int" },
    { name: "interactivity_level", label: t("مستوى التفاعل"), type: "enum", options: [["low", t("منخفض")], ["medium", t("متوسط")], ["high", t("مرتفع")]] },
    { name: "interaction_types", label: t("أنواع التفاعل"), max: 500 },
    { name: "scenes_description", label: t("وصف المشاهد"), type: "textarea" },
    { name: "has_decision_points", label: t("نقاط اتخاذ قرار"), type: "bool" },
    { name: "has_multiple_paths", label: t("مسارات متعددة"), type: "bool" },
    { name: "has_feedback", label: t("تغذية راجعة"), type: "bool" },
    { name: "has_scoring", label: t("نظام نقاط أو تقييم"), type: "bool" },
    { name: "has_difficulty_levels", label: t("مستويات صعوبة"), type: "bool" },
    { name: "allows_retry", label: t("إمكانية الإعادة"), type: "bool" },
    { name: "has_success_criteria", label: t("معايير نجاح واضحة"), type: "bool" },
  ] },
  { title: t("تجربة المستخدم"), fields: [
    { name: "users_participated", label: t("شارك المستخدمون في التصميم"), type: "bool" },
    { name: "ux_tests_done", label: t("أجريت اختبارات تجربة المستخدم"), type: "bool" },
    { name: "has_improvement_loop", label: t("توجد آلية تحسين مستمر"), type: "bool" },
    { name: "design_notes", label: t("ملاحظات التصميم"), type: "textarea" },
  ] },
];
export const DESIGN_LISTS = [
  { name: "scenes", keepId: true, title: t("قائمة المشاهد (المخطط القصصي: الصور والتفاعلات في تبويب التطوير)"), addLabel: t("إضافة مشهد"), fields: [
    { name: "title", label: t("عنوان المشهد"), cls: "col-md-4" }, { name: "description", label: t("الوصف"), max: 5000 }] },
];

export const TECHNICAL = [
  { title: t("التقنية والتطوير"), fields: [
    { name: "technology_id", label: t("التقنية"), type: "ref", ref: "technology" },
    { name: "engine_id", label: t("محرك أو أداة التطوير"), type: "ref", ref: "dev_engine" },
    { name: "engine_version", label: t("إصدار المحرك"), max: 50, ltr: true },
    { name: "programming_language", label: t("لغة البرمجة"), max: 100, ltr: true },
    { name: "scenario_version", label: t("إصدار السيناريو"), max: 50, ltr: true },
    { name: "supported_os", label: t("أنظمة التشغيل المدعومة"), max: 200 },
  ] },
  { title: t("الأجهزة والمواصفات"), fields: [
    { name: "headset_type", label: t("نوع النظارة"), max: 200 },
    { name: "required_devices", label: t("الأجهزة المطلوبة (وصف)"), max: 500 },
    { name: "devices_available", label: t("عدد الأجهزة المتاحة"), type: "int" },
    { name: "min_specs", label: t("الحد الأدنى للمواصفات"), type: "textarea", rows: 2, max: 5000 },
    { name: "recommended_specs", label: t("المواصفات الموصى بها"), type: "textarea", rows: 2, max: 5000 },
    { name: "works_offline", label: t("يعمل دون اتصال"), type: "bool" },
    { name: "needs_network", label: t("يحتاج إلى شبكة"), type: "bool" },
    { name: "multi_user", label: t("متعدد المستخدمين"), type: "bool" },
    { name: "supports_arabic", label: t("يدعم العربية"), type: "bool" },
    { name: "supports_english", label: t("يدعم الإنجليزية"), type: "bool" },
  ] },
  { title: t("الملفات والتوثيق"), fields: [
    { name: "has_source_files", label: t("تتوفر الملفات المصدرية"), type: "bool" },
    { name: "has_code_repository", label: t("يوجد مستودع للشفرة"), type: "bool" },
    { name: "has_technical_docs", label: t("يوجد توثيق فني"), type: "bool" },
    { name: "has_operation_manual", label: t("يوجد دليل تشغيل"), type: "bool" },
    { name: "has_maintenance_manual", label: t("يوجد دليل صيانة"), type: "bool" },
    { name: "source_location", label: t("مكان حفظ الملفات المصدرية المعتمد"), max: 500, wide: true,
      hint: t("لا ترفع الملفات المصدرية الكبيرة إلى النظام، سجل موقعها المعتمد فقط. تفاصيل كل نوع ملف في «سجل ملفات السيناريو» أسفل الصفحة.") },
  ] },
  { title: t("الدعم والصيانة"), fields: [
    { name: "last_update_date", label: t("تاريخ آخر تحديث"), type: "date" },
    { name: "last_test_date", label: t("تاريخ آخر اختبار"), type: "date" },
    { name: "license_status", label: t("حالة الترخيص"), max: 200 },
    { name: "support_status", label: t("حالة الدعم الفني"), max: 200 },
    { name: "backup_status", label: t("حالة النسخ الاحتياطي"), max: 200 },
    { name: "third_party_dependency", label: t("يعتمد على طرف خارجي"), type: "bool" },
    { name: "internally_modifiable", label: t("قابل للتعديل داخليا"), type: "bool" },
    { name: "technical_issues", label: t("المشكلات الفنية"), type: "textarea" },
    { name: "technical_notes", label: t("ملاحظات فنية"), type: "textarea" },
  ] },
];
export const TECHNICAL_LISTS = [
  { name: "devices", title: t("الأجهزة المستخدمة"), addLabel: t("إضافة جهاز"), fields: [
    { name: "device_id", label: t("من القائمة"), type: "ref", ref: "device" },
    { name: "device_text", label: t("أو نص حر") },
    { name: "quantity", label: t("العدد"), type: "int", cls: "col-md-2" }] },
  // 2.1.0: where each kind of scenario file is kept (written by the programmer; files are never uploaded)
  { name: "files", title: t("سجل ملفات السيناريو (أماكن الحفظ)"), addLabel: t("إضافة ملف"), fields: [
    { name: "file_type_id", label: t("نوع الملف"), type: "ref", ref: "scenario_file_type", cls: "col-md-3" },
    { name: "storage_type", label: t("مكان الحفظ"), type: "enum", cls: "col-md-2", options: [
      ["server", t("مجلد على السيرفر")], ["external_disk", t("قرص خارجي")], ["git", t("مستودع Git")],
      ["cloud", t("تخزين سحابي")], ["vendor", t("عند الشركة المطورة")], ["other", t("أخرى")]] },
    { name: "location", label: t("المسار أو الرابط"), cls: "col-md-4", max: 1000, ltr: true },
    { name: "file_version", label: t("الإصدار"), cls: "col-md-1", max: 50, ltr: true },
    { name: "holder", label: t("من يحتفظ بها"), cls: "col-md-2", max: 200 },
    { name: "last_backup_date", label: t("آخر نسخة احتياطية"), type: "date", cls: "col-md-2" },
    { name: "notes", label: t("ملاحظات"), cls: "col-md-4", max: 500 }] },
];

export const USAGE = [
  { title: t("ملف التشغيل"), fields: [
    { name: "run_locations", label: t("أماكن التشغيل"), max: 500, wide: true },
    { name: "has_run_schedule", label: t("يوجد جدول تشغيل"), type: "bool" },
    { name: "usage_rate_note", label: t("وصف معدل الاستخدام"), max: 300 },
    { name: "low_usage_reasons", label: t("أسباب ضعف الاستخدام"), type: "textarea", rows: 2 },
    { name: "stop_reasons", label: t("أسباب التوقف"), type: "textarea", rows: 2 },
    { name: "operational_notes", label: t("ملاحظات تشغيلية"), type: "textarea", rows: 2 },
  ] },
];
export const USAGE_RECORD = [
  { title: "", fields: [
    { name: "record_type", label: t("نوع السجل"), type: "enum", req: true, options: [["monthly", t("إحصائية شهرية")], ["session", t("جلسة تدريبية")]] },
    { name: "period_start", label: t("بداية الفترة أو تاريخ الجلسة"), type: "date", req: true },
    { name: "period_end", label: t("نهاية الفترة"), type: "date" },
    { name: "runs_count", label: t("عدد مرات التشغيل"), type: "int" },
    { name: "sessions_count", label: t("عدد الجلسات"), type: "int" },
    { name: "trainees_count", label: t("عدد المتدربين"), type: "int" },
    { name: "trainers_count", label: t("عدد المدربين"), type: "int" },
    { name: "training_hours", label: t("الساعات التدريبية"), type: "dec" },
    { name: "courses_count", label: t("عدد الدورات"), type: "int" },
    { name: "location", label: t("مكان التشغيل"), max: 200 },
    { name: "notes", label: t("ملاحظات"), type: "textarea", rows: 2, max: 5000 },
  ] },
];

export const RESULTS = [
  { title: t("أدوات التقييم"), fields: [
    { name: "has_assessment", label: t("يوجد تقييم للمتدربين"), type: "bool" },
    { name: "has_pre_test", label: t("يوجد اختبار قبلي"), type: "bool" },
    { name: "has_post_test", label: t("يوجد اختبار بعدي"), type: "bool" },
    { name: "has_transfer_measure", label: t("يقاس انتقال أثر التدريب"), type: "bool" },
    { name: "assessment_tool_type", label: t("نوع أداة التقييم"), max: 200 },
    { name: "assessed_count", label: t("عدد المتدربين الذين تم تقييمهم"), type: "int" },
  ] },
  { title: t("النتائج المقاسة (%)"), fields: [
    { name: "pre_test_avg", label: t("متوسط الاختبار القبلي"), type: "dec", maxv: 100 },
    { name: "post_test_avg", label: t("متوسط الاختبار البعدي"), type: "dec", maxv: 100 },
    { name: "pass_rate", label: t("نسبة النجاح"), type: "dec", maxv: 100 },
    { name: "objectives_rate", label: t("نسبة تحقق الأهداف"), type: "dec", maxv: 100 },
    { name: "trainee_satisfaction", label: t("رضا المتدربين"), type: "dec", maxv: 100 },
    { name: "trainer_satisfaction", label: t("رضا المدربين"), type: "dec", maxv: 100 },
    { name: "beneficiary_satisfaction", label: t("رضا الجهة المستفيدة"), type: "dec", maxv: 100 },
  ] },
  { title: t("مصدر البيانات والأدلة"), fields: [
    { name: "data_source", label: t("مصدر البيانات"), max: 300, hint: t("إلزامي عند إدخال أي نتيجة مقاسة") },
    { name: "measurement_period", label: t("فترة القياس"), max: 100 },
    { name: "sample_size", label: t("حجم العينة"), type: "int" },
    { name: "measurement_date", label: t("تاريخ القياس"), type: "date" },
    { name: "field_results", label: t("النتائج الميدانية"), type: "textarea", rows: 2 },
    { name: "evidence", label: t("الأدلة الداعمة"), type: "textarea", rows: 2 },
    { name: "results_notes", label: t("ملاحظات"), type: "textarea", rows: 2 },
  ] },
];
export const IMPACT_KIND = { output: t("مخرج"), outcome: t("نتيجة"), impact: t("أثر") };
export const IMPACT_AREA = {
  operational: t("تشغيلي"), institutional: t("مؤسسي"), strategic: t("استراتيجي"),
  financial_saving: t("وفر مالي"), time_saving: t("وفر في الوقت"), other: t("أخرى"),
};
export const IMPACT = [
  { title: "", fields: [
    { name: "record_kind", label: t("النوع"), type: "enum", req: true, options: Object.entries(IMPACT_KIND) },
    { name: "impact_area", label: t("المجال"), type: "enum", req: true, options: Object.entries(IMPACT_AREA) },
    { name: "value_amount", label: t("القيمة"), type: "dec", min: -1e12 },
    { name: "value_unit", label: t("وحدة القيمة"), max: 50 },
    { name: "description", label: t("الوصف"), type: "textarea", req: true, rows: 2, max: 5000 },
    { name: "evidence", label: t("الدليل"), type: "textarea", req: true, rows: 2, max: 5000, hint: t("لا يقبل تسجيل أي أثر دون دليل.") },
    { name: "data_source", label: t("مصدر البيانات"), max: 300 },
    { name: "measurement_period", label: t("فترة القياس"), max: 100 },
    { name: "sample_size", label: t("حجم العينة"), type: "int" },
    { name: "measurement_date", label: t("تاريخ القياس"), type: "date" },
    { name: "notes", label: t("ملاحظات"), type: "textarea", rows: 2, max: 5000 },
  ] },
];

export const TABS = [
  { id: "request", label: t("الطلب والدراسة"), icon: "clipboard-list", groups: REQUEST },
  { id: "development", label: t("التطوير"), icon: "hammer", lazy: true, process: true },
  { id: "basic", label: t("البيانات الأساسية"), icon: "file-text", groups: BASIC },
  { id: "administrative", label: t("البيانات الإدارية"), icon: "building-2", groups: ADMIN },
  { id: "training", label: t("البيانات التدريبية"), icon: "graduation-cap", groups: TRAINING, lists: TRAINING_LISTS },
  { id: "design", label: t("التصميم والمحتوى"), icon: "pen-tool", groups: DESIGN, lists: DESIGN_LISTS },
  { id: "technical", label: t("البيانات الفنية"), icon: "cpu", groups: TECHNICAL, lists: TECHNICAL_LISTS },
  { id: "usage", label: t("الاستخدام والتشغيل"), icon: "activity", groups: USAGE },
  { id: "results", label: t("النتائج والأثر"), icon: "award", groups: RESULTS },
  { id: "evaluation", label: t("تقييم الوضع الراهن"), icon: "gauge", lazy: true },
  { id: "improvements", label: t("طلبات التعديل والتحسين"), icon: "git-pull-request", lazy: true },
  { id: "attachments", label: t("المرفقات"), icon: "paperclip" },
  { id: "review", label: t("الاكتمال والمراجعة"), icon: "badge-check", special: true },
];
