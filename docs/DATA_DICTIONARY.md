# قاموس البيانات – Data Dictionary

> مولد آليا من نماذج SQLAlchemy عبر `database/scripts/gen_docs.py`. لا تعدله يدويا.

الأنواع المستخدمة قابلة للترحيل إلى Oracle: UUID ← RAW(16)/CHAR(36)، VARCHAR ← VARCHAR2، TEXT ← CLOB، BOOLEAN ← NUMBER(1)، TIMESTAMP WITH TIME ZONE ← TIMESTAMP WITH TIME ZONE.

## `approvals` – اعتمادات البطاقة وإلغاؤها عند إعادة الفتح

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `approved_by` | UUID | نعم |  | users.id |  |
| `approved_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |
| `comment` | TEXT | لا |  |  |  |
| `completeness_pct` | INTEGER | لا |  |  |  |
| `verification_pct` | INTEGER | لا |  |  |  |
| `revoked_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `revoked_by` | UUID | لا |  | users.id |  |
| `revoke_reason` | TEXT | لا |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

## `assignment_sections` – أقسام البطاقة المخصصة لكل تكليف

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `assignment_id` | UUID | نعم |  | assignments.id |  |
| `section_code` | VARCHAR(20) | نعم |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

قيود CHECK: section_code IN ('basic','administrative','training','design','technical','usage','results','attachments','review')

قيود التفرد المركبة: assignment_id, section_code

## `assignments` – التكليفات: رقم ASG-YYYY-NNNN، المكلف، الموعد، الأولوية، الحالة، الملاحظات

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `assignment_no` | VARCHAR(30) | نعم | UQ |  |  |
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `assignee_id` | UUID | نعم |  | users.id |  |
| `description` | TEXT | لا |  |  |  |
| `assigned_on` | DATE | نعم |  |  |  |
| `due_date` | DATE | لا |  |  |  |
| `priority` | VARCHAR(10) | نعم |  |  |  |
| `status` | VARCHAR(12) | نعم |  |  |  |
| `employee_notes` | TEXT | لا |  |  |  |
| `reviewer_notes` | TEXT | لا |  |  |  |
| `completed_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `due_soon_sent_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `overdue_sent_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `is_demo` | BOOLEAN | نعم |  |  | علامة البيانات التجريبية |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: status IN ('new','in_progress','submitted','returned','completed','cancelled'); priority IN ('urgent','high','medium','low')

## `attachments` – المرفقات (الملفات خارج مجلد الويب وتنزل عبر API فقط)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `document_type_id` | UUID | لا |  | reference_data.id |  |
| `original_name` | VARCHAR(255) | نعم |  |  |  |
| `stored_path` | VARCHAR(300) | نعم |  |  | مسار نسبي داخل مجلد التخزين المحمي |
| `content_type` | VARCHAR(120) | نعم |  |  |  |
| `extension` | VARCHAR(10) | نعم |  |  |  |
| `size_bytes` | BIGINT | نعم |  |  |  |
| `sha256` | VARCHAR(64) | نعم |  |  | بصمة الملف للتحقق من سلامته |
| `description` | VARCHAR(500) | لا |  |  |  |
| `is_cover` | BOOLEAN | نعم |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

## `audit_logs` – سجل التدقيق الإلكتروني (إلحاق فقط)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `occurred_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |
| `user_id` | UUID | لا |  | users.id |  |
| `username` | VARCHAR(60) | لا |  |  |  |
| `action` | VARCHAR(50) | نعم |  |  |  |
| `entity_type` | VARCHAR(50) | لا |  |  |  |
| `entity_id` | VARCHAR(64) | لا |  |  | معرف البند. يمنع التكرار: لا يرسل تذكير بالنوع نفسه للبند نفسه مرتين. في التذكيرات التي قد تتكرر بتاريخ جديد يكون `<uuid>:<YYYY-MM-DD>` (التاريخ المرغوب، تاريخ المراجعة، موعد الاجتماع، نهاية المرحلة، آخر تعديل للمسودة، آخر استخدام)، و`<uuid>:<status>` لطلب التعديل المنتظر |
| `entity_label` | VARCHAR(200) | لا |  |  |  |
| `succeeded` | BOOLEAN | نعم |  |  |  |
| `ip_address` | VARCHAR(45) | لا |  |  |  |
| `changes` | TEXT | لا |  |  | القيم المتغيرة بصيغة JSON نصية (دون أسرار) |
| `note` | VARCHAR(500) | لا |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

## `dashboard_settings` – تخصيص الواجهة ولوحة المعلومات (JSON في نص): الألوان والخط والعناوين وترتيب البطاقات والرسوم وأسماء القوائم

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `key` | VARCHAR(60) | نعم | PK |  |  |
| `value` | TEXT | نعم |  |  |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |

## `demo_dashboard_settings` – وضع العرض التجريبي: أرقام يدوية للوحة المعلومات فقط، معزولة عن البيانات الفعلية

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `key` | VARCHAR(60) | نعم | PK |  |  |
| `value` | TEXT | نعم |  |  |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |

## `departments` – الهيكل التنظيمي: قطاع > إدارة > قسم

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `code` | VARCHAR(40) | نعم | UQ |  |  |
| `name_ar` | VARCHAR(150) | نعم |  |  |  |
| `name_en` | VARCHAR(150) | لا |  |  |  |
| `level_code` | VARCHAR(20) | نعم |  |  | المستوى: sector / department / section |
| `parent_id` | UUID | لا |  | departments.id |  |
| `is_active` | BOOLEAN | نعم |  |  |  |
| `is_demo` | BOOLEAN | نعم |  |  | علامة البيانات التجريبية |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: level_code IN ('sector','department','section')

## `evaluation_criteria` – هوية ثابتة لمعيار التقييم (الاسم والوزن في جدول الإصدارات)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `code` | VARCHAR(40) | نعم | UQ |  |  |
| `is_active` | BOOLEAN | نعم |  |  |  |
| `is_system` | BOOLEAN | نعم |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

## `evaluation_criteria_sets` – إصدارات مجموعة المعايير: رقم الإصدار وسبب التعديل ومن أجراه

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `set_no` | INTEGER | نعم | PK |  |  |
| `note` | TEXT | لا |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |

## `evaluation_criteria_versions` – اسم المعيار ووصفه ووزنه في كل إصدار؛ لا تعدل بعد إنشائها

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `criterion_id` | UUID | نعم |  | evaluation_criteria.id |  |
| `set_no` | INTEGER | نعم |  | evaluation_criteria_sets.set_no |  |
| `name_ar` | VARCHAR(200) | نعم |  |  |  |
| `description` | TEXT | لا |  |  |  |
| `weight` | INTEGER | نعم |  |  |  |
| `sort_order` | INTEGER | نعم |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

قيود CHECK: weight BETWEEN 1 AND 100

قيود التفرد المركبة: criterion_id, set_no

## `evaluation_scores` – درجة كل معيار في التقييم (1–5 أو لم يتم التقييم أو لا ينطبق) مع المبررات والأدلة والمقيم

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `evaluation_id` | UUID | نعم |  | scenario_evaluations.id |  |
| `criterion_version_id` | UUID | نعم |  | evaluation_criteria_versions.id |  |
| `state` | VARCHAR(15) | نعم |  |  |  |
| `score` | SMALLINT | لا |  |  |  |
| `justification` | TEXT | لا |  |  |  |
| `evidence` | TEXT | لا |  |  | الدليل الداعم (إلزامي في سجلات الأثر) |
| `evaluated_by` | UUID | لا |  | users.id |  |
| `evaluated_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

قيود CHECK: state IN ('scored','not_evaluated','not_applicable'); (state = 'scored' AND score BETWEEN 1 AND 5) OR (state <> 'scored' AND score IS NULL)

قيود التفرد المركبة: evaluation_id, criterion_version_id

## `import_batches` – عمليات الاستيراد من Excel/CSV: المعاينة والصفوف والأخطاء والتكرار والنتيجة

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `file_name` | VARCHAR(255) | نعم |  |  |  |
| `status` | VARCHAR(10) | نعم |  |  |  |
| `total_rows` | INTEGER | نعم |  |  |  |
| `valid_rows` | INTEGER | نعم |  |  |  |
| `error_rows` | INTEGER | نعم |  |  |  |
| `duplicate_rows` | INTEGER | نعم |  |  |  |
| `imported_rows` | INTEGER | لا |  |  |  |
| `payload` | TEXT | نعم |  |  |  |
| `result_summary` | TEXT | لا |  |  |  |
| `committed_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: status IN ('preview','committed','cancelled')

## `improvement_opportunities` – طلبات التعديل والتحسين (2.0.0-b4؛ سابقا فرص التحسين، الاسم لم يتغير): الإجراء والأولوية والمسؤول والموعد والتكلفة والموارد والحالة والنتائج والأدلة

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `gap_id` | UUID | لا |  | scenario_gaps.id |  |
| `opportunity` | TEXT | نعم |  |  |  |
| `proposed_action` | TEXT | لا |  |  |  |
| `priority_id` | UUID | نعم |  | reference_data.id |  |
| `responsible` | VARCHAR(200) | لا |  |  |  |
| `target_date` | DATE | لا |  |  |  |
| `estimated_cost` | NUMERIC(14, 2) | لا |  |  |  |
| `resources` | TEXT | لا |  |  |  |
| `status` | VARCHAR(12) | نعم |  |  |  |
| `outcome` | TEXT | لا |  |  |  |
| `evidence` | TEXT | لا |  |  | الدليل الداعم (إلزامي في سجلات الأثر) |
| `attachment_id` | UUID | لا |  | attachments.id |  |
| `completed_on` | DATE | لا |  |  |  |
| `urgent_sent_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `is_demo` | BOOLEAN | نعم |  |  | علامة البيانات التجريبية |
| `request_no` | VARCHAR(20) | لا | UQ `uq_impr_opp_request_no` |  | (b4) رقم الطلب `CHG-YYYY-NNNN` (عداد `change:YYYY`؛ التجريبي `DEMO-CHG-…` بعداد `demo_change:YYYY`) |
| `source` | VARCHAR(20) | نعم |  |  | (b4) CHECK `ck_impr_opp_source`: evaluation, requesting_entity, internal |
| `requesting_entity_id` | UUID | لا |  | reference_data.id (`fk_impr_opp_entity`، فئة entity) | (b4) الجهة الطالبة (إلزامية إذا كان المصدر requesting_entity) |
| `change_type` | VARCHAR(25) | لا |  |  | (b4) CHECK `ck_impr_opp_type`: bug_fix, content_update, design_improvement, technical_update, requirements_change, other |
| `change_size` | VARCHAR(10) | لا |  |  | (b4) CHECK `ck_impr_opp_size`: minor, major. فارغ = لم يحدد (القديم يعامل كبسيط) |
| `justification` | TEXT | لا |  |  | (b4) المبررات |
| `recommendation_id` | UUID | لا |  | scenario_recommendations.id (`fk_impr_opp_rec`) | (b4) التوصية التي أنشئ منها الطلب |
| `impact_summary`, `impact_objectives`, `impact_srs`, `impact_storyboard`, `impact_devices` | TEXT | لا |  |  | (b4) دراسة الأثر |
| `est_duration_days` | INTEGER | لا |  |  | (b4) المدة التقديرية (التكلفة في `estimated_cost`) |
| `study_by` / `study_date` | UUID / DATE | لا |  | users.id (`fk_impr_opp_study_by`) | (b4) من أعد دراسة الأثر ومتى (لقاعدة فصل المهام) |
| `decision`, `decision_reason`, `decided_by`, `decided_at` | VARCHAR(10) / TEXT / UUID / TIMESTAMPTZ | لا |  | users.id (`fk_impr_opp_decided_by`) | (b4) CHECK `ck_impr_opp_decision`: approved, rejected, deferred |
| `self_approved`, `self_appr_reason`, `sod_mode` | BOOLEAN / TEXT / VARCHAR(10) | نعم/لا/لا |  |  | (b4) علامة الاعتماد الذاتي وسنده ومستوى فصل المهام وقتها |
| `closed_version`, `closed_by`, `closed_at` | VARCHAR(50) / UUID / TIMESTAMPTZ | لا |  | users.id (`fk_impr_opp_closed_by`) | (b4) الإصدار الناتج عن الإغلاق ومن أغلق ومتى |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK (2.0.0-b4، ترحيل `0010`): `ck_impr_opp_status`: status IN ('proposed','under_study','approved','in_progress','completed','deferred','rejected','cancelled') (حل محل `ck_improvement_opportunities_status`). الحالات القديمة الست بقيت كما هي؛ عند الرجوع (downgrade) under_study ← proposed و rejected ← cancelled. الصفوف القائمة أخذت source = evaluation ورقم CHG حسب سنة الإنشاء وصف `migrate` في سجل الحالات.

## `kpi_definitions` – بطاقات مؤشرات الأداء الأربعة عشر (الوصف والمعادلة والمستهدف)؛ النتيجة لا تخزن هنا بل تحتسب آليا

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `code` | VARCHAR(40) | نعم | UQ |  |  |
| `name_ar` | VARCHAR(250) | نعم |  |  |  |
| `description` | TEXT | لا |  |  |  |
| `kpi_type` | VARCHAR(10) | نعم |  |  |  |
| `formula` | TEXT | نعم |  |  |  |
| `unit` | VARCHAR(10) | نعم |  |  |  |
| `data_source` | VARCHAR(300) | لا |  |  |  |
| `frequency` | VARCHAR(12) | نعم |  |  |  |
| `direction` | VARCHAR(6) | نعم |  |  |  |
| `baseline` | NUMERIC(12, 2) | لا |  |  |  |
| `target` | NUMERIC(12, 2) | لا |  |  |  |
| `owner` | VARCHAR(200) | لا |  |  |  |
| `notes` | TEXT | لا |  |  |  |
| `sort_order` | INTEGER | نعم |  |  |  |
| `is_system` | BOOLEAN | نعم |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: kpi_type IN ('process','output','quality','outcome'); direction IN ('higher','lower'); frequency IN ('monthly','quarterly','semiannual','annual'); unit IN ('percent','days','count')

## `kpi_records` – قياسات المؤشرات المحفوظة لكل فترة: البسط والمقام والنتيجة والمستهدف ونسبة التحقيق

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `kpi_id` | UUID | نعم |  | kpi_definitions.id |  |
| `period_start` | DATE | نعم |  |  |  |
| `period_end` | DATE | نعم |  |  |  |
| `numerator` | NUMERIC(14, 2) | لا |  |  |  |
| `denominator` | NUMERIC(14, 2) | لا |  |  |  |
| `value` | NUMERIC(12, 2) | لا |  |  |  |
| `target` | NUMERIC(12, 2) | لا |  |  |  |
| `achievement_pct` | NUMERIC(7, 2) | لا |  |  |  |
| `notes` | TEXT | لا |  |  |  |
| `recorded_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |
| `recorded_by` | UUID | لا |  | users.id |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

قيود التفرد المركبة: kpi_id, period_start, period_end

## `login_attempts` – محاولات الدخول لتحديد المحاولات المتكررة

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `username` | VARCHAR(60) | نعم |  |  |  |
| `ip_address` | VARCHAR(45) | لا |  |  |  |
| `succeeded` | BOOLEAN | نعم |  |  |  |
| `attempted_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

## `notifications` – إشعارات المستخدمين

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `user_id` | UUID | نعم |  | users.id |  |
| `type_code` | VARCHAR(40) | نعم |  |  |  |
| `title` | VARCHAR(200) | نعم |  |  |  |
| `body` | TEXT | لا |  |  |  |
| `link` | VARCHAR(300) | لا |  |  |  |
| `entity_type` | VARCHAR(50) | لا |  |  |  |
| `entity_id` | VARCHAR(64) | لا |  |  |  |
| `is_read` | BOOLEAN | نعم |  |  |  |
| `read_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

## `permissions` – الصلاحيات

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `code` | VARCHAR(60) | نعم | UQ |  |  |
| `module` | VARCHAR(40) | نعم |  |  |  |
| `name_ar` | VARCHAR(150) | نعم |  |  |  |
| `description` | TEXT | لا |  |  |  |
| `sort_order` | INTEGER | نعم |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

## `reference_counters` – عدادات الأرقام المرجعية (قفل صف عند الإصدار)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `counter_key` | VARCHAR(50) | نعم | PK |  |  |
| `last_value` | INTEGER | نعم |  |  |  |

## `reference_data` – القوائم المرجعية القابلة للإدارة

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `category` | VARCHAR(50) | نعم |  |  | فئة القائمة المرجعية |
| `code` | VARCHAR(60) | نعم |  |  |  |
| `name_ar` | VARCHAR(200) | نعم |  |  |  |
| `name_en` | VARCHAR(200) | لا |  |  |  |
| `description` | TEXT | لا |  |  |  |
| `parent_id` | UUID | لا |  | reference_data.id |  |
| `sort_order` | INTEGER | نعم |  |  |  |
| `is_active` | BOOLEAN | نعم |  |  |  |
| `is_system` | BOOLEAN | نعم |  |  |  |
| `is_demo` | BOOLEAN | نعم |  |  | علامة البيانات التجريبية |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود التفرد المركبة: category, code

## `review_comments` – ملاحظات المراجعة على قسم أو حقل، مع حالة المعالجة

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `section_code` | VARCHAR(20) | لا |  |  |  |
| `field_name` | VARCHAR(60) | لا |  |  |  |
| `comment` | TEXT | نعم |  |  |  |
| `resolved_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `resolved_by` | UUID | لا |  | users.id |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: section_code IS NULL OR section_code IN ('basic','administrative','training','design','technical','usage','results','attachments','review')

## `role_permissions` – ربط الأدوار بالصلاحيات

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `role_id` | UUID | نعم | PK | roles.id |  |
| `permission_id` | UUID | نعم | PK | permissions.id |  |
| `granted_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |
| `granted_by` | UUID | لا |  | users.id |  |

## `roles` – الأدوار

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `code` | VARCHAR(50) | نعم | UQ |  |  |
| `name_ar` | VARCHAR(100) | نعم |  |  |  |
| `name_en` | VARCHAR(100) | لا |  |  |  |
| `description` | TEXT | لا |  |  |  |
| `is_system` | BOOLEAN | نعم |  |  |  |
| `sort_order` | INTEGER | نعم |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

## `scenario_admin_details` – البيانات الإدارية (التبويب 2)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم | PK | scenarios.id |  |
| `requesting_entity_id` | UUID | لا |  | reference_data.id |  |
| `beneficiary_entity_id` | UUID | لا |  | reference_data.id |  |
| `sector_id` | UUID | لا |  | departments.id |  |
| `department_id` | UUID | لا |  | departments.id |  |
| `section_id` | UUID | لا |  | departments.id |  |
| `owner_name` | VARCHAR(150) | لا |  |  |  |
| `responsible_name` | VARCHAR(150) | لا |  |  |  |
| `project_manager` | VARCHAR(150) | لا |  |  |  |
| `team_members` | TEXT | لا |  |  |  |
| `developer_entity` | VARCHAR(200) | لا |  |  |  |
| `responsible_programmer` | VARCHAR(150) | لا |  |  |  |
| `subject_expert` | VARCHAR(150) | لا |  |  |  |
| `development_type` | VARCHAR(20) | لا |  |  |  |
| `developer_company` | VARCHAR(200) | لا |  |  |  |
| `contract_no` | VARCHAR(100) | لا |  |  |  |
| `estimated_cost` | NUMERIC(14, 2) | لا |  |  |  |
| `actual_cost` | NUMERIC(14, 2) | لا |  |  |  |
| `funding_source` | VARCHAR(200) | لا |  |  |  |
| `ip_status` | VARCHAR(200) | لا |  |  |  |
| `admin_notes` | TEXT | لا |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: development_type IN ('internal','external','joint')

## `scenario_courses` – الدورات المرتبطة

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `course_id` | UUID | لا |  | reference_data.id |  |
| `course_text` | VARCHAR(250) | لا |  |  |  |
| `sort_order` | INTEGER | نعم |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

## `scenario_design_details` – التصميم والمحتوى (التبويب 4)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم | PK | scenarios.id |  |
| `has_id_document` | BOOLEAN | لا |  |  |  |
| `has_tna_document` | BOOLEAN | لا |  |  |  |
| `has_measurable_objectives` | BOOLEAN | لا |  |  |  |
| `has_storyboard` | BOOLEAN | لا |  |  |  |
| `scenes_count` | INTEGER | لا |  |  |  |
| `scenes_description` | TEXT | لا |  |  |  |
| `interaction_types` | VARCHAR(500) | لا |  |  |  |
| `interactivity_level` | VARCHAR(10) | لا |  |  |  |
| `has_decision_points` | BOOLEAN | لا |  |  |  |
| `has_multiple_paths` | BOOLEAN | لا |  |  |  |
| `has_feedback` | BOOLEAN | لا |  |  |  |
| `has_scoring` | BOOLEAN | لا |  |  |  |
| `has_difficulty_levels` | BOOLEAN | لا |  |  |  |
| `allows_retry` | BOOLEAN | لا |  |  |  |
| `has_success_criteria` | BOOLEAN | لا |  |  |  |
| `users_participated` | BOOLEAN | لا |  |  |  |
| `ux_tests_done` | BOOLEAN | لا |  |  |  |
| `has_improvement_loop` | BOOLEAN | لا |  |  |  |
| `design_notes` | TEXT | لا |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: interactivity_level IN ('low','medium','high')

## `scenario_devices` – الأجهزة المستخدمة

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `device_id` | UUID | لا |  | reference_data.id |  |
| `device_text` | VARCHAR(250) | لا |  |  |  |
| `quantity` | INTEGER | لا |  |  |  |
| `sort_order` | INTEGER | نعم |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

## `scenario_files` – سجل ملفات السيناريو (2.1.0): مكان حفظ كل نوع ملف، بدون رفع الملفات

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `file_type_id` | UUID | لا |  | reference_data.id | نوع الملف (القائمة scenario_file_type) |
| `storage_type` | VARCHAR(30) | لا |  |  | server / external_disk / git / cloud / vendor / other |
| `location` | VARCHAR(1000) | لا |  |  | المسار أو الرابط |
| `file_version` | VARCHAR(50) | لا |  |  | الإصدار |
| `holder` | VARCHAR(200) | لا |  |  | من يحتفظ بالملف |
| `last_backup_date` | DATE | لا |  |  | تاريخ آخر نسخة احتياطية |
| `notes` | VARCHAR(500) | لا |  |  |  |
| `sort_order` | INTEGER | نعم |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

## `scenario_evaluations` – تقييمات الوضع الراهن: مسودة أو معتمد، والنتيجة والتغطية المجمدتان عند الاعتماد، وموعد المراجعة

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `evaluation_no` | VARCHAR(30) | نعم | UQ |  |  |
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `set_no` | INTEGER | نعم |  | evaluation_criteria_sets.set_no |  |
| `status` | VARCHAR(10) | نعم |  |  |  |
| `summary` | TEXT | لا |  |  |  |
| `result_score` | NUMERIC(4, 2) | لا |  |  |  |
| `result_pct` | INTEGER | لا |  |  |  |
| `coverage_pct` | INTEGER | لا |  |  |  |
| `approved_by` | UUID | لا |  | users.id |  |
| `approved_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `is_current` | BOOLEAN | نعم |  |  |  |
| `next_review_date` | DATE | لا |  |  |  |
| `review_soon_sent_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `review_over_sent_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `is_demo` | BOOLEAN | نعم |  |  | علامة البيانات التجريبية |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: status IN ('draft','approved')

## `scenario_field_flags` – حقول مؤشرة بأنها غير متوفرة أو لا تنطبق، مع السبب

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `section_code` | VARCHAR(20) | نعم |  |  |  |
| `field_name` | VARCHAR(60) | نعم |  |  |  |
| `flag` | VARCHAR(15) | نعم |  |  |  |
| `note` | VARCHAR(500) | لا |  |  |  |
| `set_by` | UUID | نعم |  | users.id |  |
| `set_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

قيود CHECK: flag IN ('not_available','not_applicable')

قيود التفرد المركبة: scenario_id, section_code, field_name

## `scenario_gaps` – الفجوات: النوع والوصف والسبب والتأثير والخطورة والمعيار المرتبط

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `gap_type_id` | UUID | نعم |  | reference_data.id |  |
| `criterion_id` | UUID | لا |  | evaluation_criteria.id |  |
| `description` | TEXT | نعم |  |  |  |
| `cause` | TEXT | لا |  |  |  |
| `impact` | TEXT | لا |  |  |  |
| `severity` | VARCHAR(10) | نعم |  |  |  |
| `is_demo` | BOOLEAN | نعم |  |  | علامة البيانات التجريبية |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: severity IN ('critical','high','medium','low')

## `scenario_impact_records` – المخرجات والنتائج والأثر مع الأدلة

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `record_kind` | VARCHAR(10) | نعم |  |  |  |
| `impact_area` | VARCHAR(20) | نعم |  |  |  |
| `description` | TEXT | نعم |  |  |  |
| `value_amount` | NUMERIC(14, 2) | لا |  |  |  |
| `value_unit` | VARCHAR(50) | لا |  |  |  |
| `evidence` | TEXT | نعم |  |  | الدليل الداعم (إلزامي في سجلات الأثر) |
| `data_source` | VARCHAR(300) | لا |  |  |  |
| `measurement_period` | VARCHAR(100) | لا |  |  |  |
| `sample_size` | INTEGER | لا |  |  |  |
| `measurement_date` | DATE | لا |  |  |  |
| `notes` | TEXT | لا |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: impact_area IN ('operational','institutional','strategic','financial_saving','time_saving','other'); record_kind IN ('output','outcome','impact')

## `scenario_objectives` – الأهداف التدريبية

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `objective_text` | TEXT | نعم |  |  |  |
| `is_measurable` | BOOLEAN | لا |  |  |  |
| `sort_order` | INTEGER | نعم |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

## `scenario_recommendations` – التوصية النهائية وأولوية التطوير؛ السابقة تبقى سجلا (archived_at)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `recommendation` | VARCHAR(20) | نعم |  |  |  |
| `priority_id` | UUID | نعم |  | reference_data.id |  |
| `merge_with_id` | UUID | لا |  | scenarios.id |  |
| `justification` | TEXT | نعم |  |  |  |
| `is_demo` | BOOLEAN | نعم |  |  | علامة البيانات التجريبية |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: recommendation IN ('continue','update_content','improve_design','improve_technical','redevelop','merge','retire','further_study')

## `scenario_scenes` – مشاهد السيناريو

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `title` | VARCHAR(250) | نعم |  |  |  |
| `description` | TEXT | لا |  |  |  |
| `interactions` | TEXT | لا |  |  | (2.0.0-b3) التفاعلات في المشهد |
| `decision_points` | TEXT | لا |  |  | (2.0.0-b3) نقاط القرار |
| `feedback` | TEXT | لا |  |  | (2.0.0-b3) التغذية الراجعة |
| `notes` | TEXT | لا |  |  | (2.0.0-b3) ملاحظات |
| `image_att_id` | UUID | لا |  | attachments.id (`fk_scene_image`) | (2.0.0-b3) صورة المشهد (PNG/JPG/WEBP، دون بيانات EXIF) |
| `sort_order` | INTEGER | نعم |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID. منذ 2.0.0-b3 يبقى ثابتا عند حفظ القائمة (تحديث بالمعرف بدل الحذف والإدراج) فلا تضيع روابط الصور |

## `scenario_skills` – المهارات المستهدفة

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `skill_id` | UUID | لا |  | reference_data.id |  |
| `skill_text` | VARCHAR(250) | لا |  |  |  |
| `sort_order` | INTEGER | نعم |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

## `scenario_technical_details` – البيانات الفنية (التبويب 5)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم | PK | scenarios.id |  |
| `technology_id` | UUID | لا |  | reference_data.id |  |
| `engine_id` | UUID | لا |  | reference_data.id |  |
| `programming_language` | VARCHAR(100) | لا |  |  |  |
| `engine_version` | VARCHAR(50) | لا |  |  |  |
| `scenario_version` | VARCHAR(50) | لا |  |  |  |
| `supported_os` | VARCHAR(200) | لا |  |  |  |
| `required_devices` | VARCHAR(500) | لا |  |  |  |
| `headset_type` | VARCHAR(200) | لا |  |  |  |
| `min_specs` | TEXT | لا |  |  |  |
| `recommended_specs` | TEXT | لا |  |  |  |
| `devices_available` | INTEGER | لا |  |  |  |
| `works_offline` | BOOLEAN | لا |  |  |  |
| `needs_network` | BOOLEAN | لا |  |  |  |
| `multi_user` | BOOLEAN | لا |  |  |  |
| `supports_arabic` | BOOLEAN | لا |  |  |  |
| `supports_english` | BOOLEAN | لا |  |  |  |
| `has_source_files` | BOOLEAN | لا |  |  |  |
| `source_location` | VARCHAR(500) | لا |  |  |  |
| `has_code_repository` | BOOLEAN | لا |  |  |  |
| `has_technical_docs` | BOOLEAN | لا |  |  |  |
| `has_operation_manual` | BOOLEAN | لا |  |  |  |
| `has_maintenance_manual` | BOOLEAN | لا |  |  |  |
| `last_update_date` | DATE | لا |  |  |  |
| `last_test_date` | DATE | لا |  |  |  |
| `license_status` | VARCHAR(200) | لا |  |  |  |
| `third_party_dependency` | BOOLEAN | لا |  |  |  |
| `internally_modifiable` | BOOLEAN | لا |  |  |  |
| `support_status` | VARCHAR(200) | لا |  |  |  |
| `backup_status` | VARCHAR(200) | لا |  |  |  |
| `technical_issues` | TEXT | لا |  |  |  |
| `technical_notes` | TEXT | لا |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

## `scenario_training_details` – البيانات التدريبية (التبويب 3)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم | PK | scenarios.id |  |
| `training_need` | TEXT | لا |  |  |  |
| `problem_addressed` | TEXT | لا |  |  |  |
| `current_performance` | TEXT | لا |  |  |  |
| `required_performance` | TEXT | لا |  |  |  |
| `target_group_id` | UUID | لا |  | reference_data.id |  |
| `target_job_level` | VARCHAR(150) | لا |  |  |  |
| `training_program` | VARCHAR(250) | لا |  |  |  |
| `course_type` | VARCHAR(150) | لا |  |  |  |
| `knowledge_targeted` | TEXT | لا |  |  |  |
| `behaviors_targeted` | TEXT | لا |  |  |  |
| `duration_hours` | NUMERIC(7, 2) | لا |  |  |  |
| `trainees_per_session` | INTEGER | لا |  |  |  |
| `prerequisites` | TEXT | لا |  |  |  |
| `delivery_method` | VARCHAR(200) | لا |  |  |  |
| `trainer_role` | TEXT | لا |  |  |  |
| `trainee_role` | TEXT | لا |  |  |  |
| `has_trainer_guide` | BOOLEAN | لا |  |  |  |
| `has_trainee_guide` | BOOLEAN | لا |  |  |  |
| `has_approved_reference` | BOOLEAN | لا |  |  |  |
| `has_sop` | BOOLEAN | لا |  |  |  |
| `training_notes` | TEXT | لا |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

## `scenario_training_results` – النتائج التدريبية (التبويب 7)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم | PK | scenarios.id |  |
| `has_assessment` | BOOLEAN | لا |  |  |  |
| `assessment_tool_type` | VARCHAR(200) | لا |  |  |  |
| `has_pre_test` | BOOLEAN | لا |  |  |  |
| `has_post_test` | BOOLEAN | لا |  |  |  |
| `assessed_count` | INTEGER | لا |  |  |  |
| `pre_test_avg` | NUMERIC(5, 2) | لا |  |  |  |
| `post_test_avg` | NUMERIC(5, 2) | لا |  |  |  |
| `pass_rate` | NUMERIC(5, 2) | لا |  |  |  |
| `objectives_rate` | NUMERIC(5, 2) | لا |  |  |  |
| `trainee_satisfaction` | NUMERIC(5, 2) | لا |  |  |  |
| `trainer_satisfaction` | NUMERIC(5, 2) | لا |  |  |  |
| `beneficiary_satisfaction` | NUMERIC(5, 2) | لا |  |  |  |
| `has_transfer_measure` | BOOLEAN | لا |  |  |  |
| `field_results` | TEXT | لا |  |  |  |
| `evidence` | TEXT | لا |  |  | الدليل الداعم (إلزامي في سجلات الأثر) |
| `data_source` | VARCHAR(300) | لا |  |  |  |
| `measurement_period` | VARCHAR(100) | لا |  |  |  |
| `sample_size` | INTEGER | لا |  |  |  |
| `measurement_date` | DATE | لا |  |  |  |
| `results_notes` | TEXT | لا |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

## `scenario_usage_profiles` – ملف الاستخدام والتشغيل (التبويب 6)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم | PK | scenarios.id |  |
| `run_locations` | VARCHAR(500) | لا |  |  |  |
| `has_run_schedule` | BOOLEAN | لا |  |  |  |
| `usage_rate_note` | VARCHAR(300) | لا |  |  |  |
| `low_usage_reasons` | TEXT | لا |  |  |  |
| `stop_reasons` | TEXT | لا |  |  |  |
| `operational_notes` | TEXT | لا |  |  |  |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

## `scenario_usage_records` – سجلات الاستخدام الشهرية والجلسات

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `record_type` | VARCHAR(10) | نعم |  |  |  |
| `period_start` | DATE | نعم |  |  |  |
| `period_end` | DATE | نعم |  |  |  |
| `runs_count` | INTEGER | لا |  |  |  |
| `sessions_count` | INTEGER | لا |  |  |  |
| `trainees_count` | INTEGER | لا |  |  |  |
| `trainers_count` | INTEGER | لا |  |  |  |
| `training_hours` | NUMERIC(9, 2) | لا |  |  |  |
| `courses_count` | INTEGER | لا |  |  |  |
| `location` | VARCHAR(200) | لا |  |  |  |
| `notes` | TEXT | لا |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: record_type IN ('monthly','session'); period_end >= period_start

## `scenarios` – السيناريوهات: البيانات الأساسية (التبويب 1)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `reference_no` | VARCHAR(30) | نعم | UQ |  | الرقم المرجعي الفريد PREFIX-YYYY-NNNN |
| `name_ar` | VARCHAR(250) | نعم |  |  |  |
| `name_en` | VARCHAR(250) | لا |  |  |  |
| `description` | TEXT | لا |  |  |  |
| `main_category_id` | UUID | لا |  | reference_data.id |  |
| `sub_category_id` | UUID | لا |  | reference_data.id |  |
| `training_type_id` | UUID | لا |  | reference_data.id |  |
| `simulation_type_id` | UUID | لا |  | reference_data.id |  |
| `operational_status_id` | UUID | لا |  | reference_data.id |  |
| `created_on` | DATE | لا |  |  |  |
| `dev_start_date` | DATE | لا |  |  |  |
| `dev_end_date` | DATE | لا |  |  |  |
| `first_run_date` | DATE | لا |  |  |  |
| `keywords` | VARCHAR(500) | لا |  |  |  |
| `general_notes` | TEXT | لا |  |  |  |
| `data_status` | VARCHAR(20) | نعم |  |  | حالة البيانات: not_started / in_progress / pending_review / returned / approved |
| `search_text` | VARCHAR(2000) | لا |  |  | نص بحث مطبع (عربي دون همزات وتشكيل) |
| `is_demo` | BOOLEAN | نعم |  |  | علامة البيانات التجريبية |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: data_status IN ('not_started','in_progress','pending_review','returned','approved')
| `lifecycle_stage` | VARCHAR(25) | نعم |  |  | (2.0.0) مرحلة دورة الحياة، CHECK `ck_scenarios_stage`: new_request, under_study, approved_for_execution, in_development, acceptance, in_service, rejected, deferred, cancelled. فهرس `ix_scenarios_stage` |
| `origin` | VARCHAR(10) | نعم |  |  | (2.0.0) `request` طلب تصميم / `inventory` سيناريو قائم (حصر). CHECK `ck_scenarios_origin` |
| `priority_id` | UUID | لا |  | reference_data.id | (2.0.0) أولوية الطلب (فئة `priority`). فهرس `ix_scenarios_priority` |

## `section_verifications` – تحقق المراجع من قسم؛ يزول تلقائيا عند تعديل القسم

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم | PK | scenarios.id |  |
| `section_code` | VARCHAR(20) | نعم | PK |  |  |
| `verified_by` | UUID | نعم |  | users.id |  |
| `verified_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |

## `system_settings` – إعدادات النظام والهوية

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `key` | VARCHAR(80) | نعم | PK |  |  |
| `value` | TEXT | لا |  |  |  |
| `value_type` | VARCHAR(20) | نعم |  |  |  |
| `group_code` | VARCHAR(40) | نعم |  |  |  |
| `label_ar` | VARCHAR(150) | نعم |  |  |  |
| `is_public` | BOOLEAN | نعم |  |  |  |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |

مفاتيح التذكيرات (2.0.0، المجموعة `reminders`، `value_type=int`، تنشأ عند أول حفظ من الإعدادات، والقيمة الافتراضية تستخدم ما لم تحفظ): `reminder_study_start_days` (3)، `reminder_desired_date_days` (7)، `reminder_meeting_before_days` (1، من 1 إلى 30)، `reminder_meeting_open_days` (3)، `reminder_phase_ending_days` (3)، `reminder_srs_stale_days` (14)، `reminder_handover_days` (7)، `reminder_change_wait_days` (7)، `reminder_usage_gap_days` (90، من 1 إلى 730). البقية من 1 إلى 365. إلى جانب `request_decision_alert_days` (b5، المجموعة `workflow`).

## `user_roles` – ربط المستخدمين بالأدوار

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `user_id` | UUID | نعم | PK | users.id |  |
| `role_id` | UUID | نعم | PK | roles.id |  |
| `assigned_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |
| `assigned_by` | UUID | لا |  | users.id |  |

## `user_sessions` – جلسات الدخول (يخزن HMAC للرمز فقط)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `user_id` | UUID | نعم |  | users.id |  |
| `token_hash` | VARCHAR(64) | نعم | UQ |  | HMAC-SHA256 لرمز الجلسة |
| `csrf_token` | VARCHAR(64) | نعم |  |  | رمز الحماية من CSRF المرتبط بالجلسة |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `last_seen_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |
| `expires_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |
| `revoked_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `revoke_reason` | VARCHAR(30) | لا |  |  |  |
| `ip_address` | VARCHAR(45) | لا |  |  |  |
| `user_agent` | VARCHAR(300) | لا |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

## `users` – حسابات المستخدمين

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `username` | VARCHAR(60) | نعم | UQ |  |  |
| `full_name` | VARCHAR(150) | نعم |  |  |  |
| `email` | VARCHAR(150) | لا |  |  |  |
| `job_title` | VARCHAR(150) | لا |  |  |  |
| `phone` | VARCHAR(30) | لا |  |  |  |
| `department_id` | UUID | لا |  | departments.id |  |
| `password_hash` | VARCHAR(255) | نعم |  |  | تجزئة Argon2id لكلمة المرور (لا تعرض أبدا) |
| `password_changed_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `must_change_password` | BOOLEAN | نعم |  |  | إلزام بتغيير كلمة المرور عند الدخول |
| `preferred_language` | VARCHAR(2) | نعم |  |  | لغة الواجهة المفضلة: ar أو en (الافتراضي ar) |
| `is_active` | BOOLEAN | نعم |  |  |  |
| `is_demo` | BOOLEAN | نعم |  |  | علامة البيانات التجريبية |
| `last_login_at` | TIMESTAMP WITH TIME ZONE | لا |  |  |  |
| `failed_login_count` | INTEGER | نعم |  |  | عدد المحاولات الفاشلة المتتالية |
| `locked_until` | TIMESTAMP WITH TIME ZONE | لا |  |  | نهاية القفل المؤقت |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود CHECK: preferred_language IN ('ar','en')

## `workflow_history` – سجل مسار العمل: إرسال، إعادة، رفع للاعتماد، اعتماد، إعادة فتح مع الملاحظة ونسبة الاكتمال

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم |  | scenarios.id |  |
| `action` | VARCHAR(10) | نعم |  |  |  |
| `from_status` | VARCHAR(20) | نعم |  |  |  |
| `to_status` | VARCHAR(20) | نعم |  |  |  |
| `user_id` | UUID | نعم |  | users.id |  |
| `comment` | TEXT | لا |  |  |  |
| `completeness_pct` | INTEGER | لا |  |  |  |
| `occurred_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

قيود CHECK: action IN ('submit','return','forward','approve','reopen')


## `scenario_requests` – (2.0.0) تبويب "الطلب والدراسة" (1:1 مع scenarios، يرث أعمدة التتبع)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `scenario_id` | UUID | نعم | PK | scenarios.id (`fk_scen_req_scenario`) |  |
| `request_date` | DATE | لا |  |  | تاريخ الطلب (افتراضيا يوم التسجيل) |
| `request_ref_no` | VARCHAR(100) | لا |  |  | رقم الكتاب أو المرجع |
| `requester_name` | VARCHAR(150) | لا |  |  | اسم ممثل الجهة الطالبة (الجهة نفسها في `scenario_admin_details.requesting_entity_id`) |
| `requester_contact` | VARCHAR(200) | لا |  |  | وسيلة التواصل |
| `desired_date` | DATE | لا |  |  | التاريخ المرغوب للتسليم |
| `idea_summary` | TEXT | لا |  |  | ملخص الفكرة أو المشكلة |
| `initial_study` | TEXT | لا |  |  | الدراسة الأولية للاحتياج التدريبي |
| `study_by` | UUID | لا |  | users.id (`fk_scen_req_study_by`) | من أعد الدراسة (تلقائي عند كتابة الدراسة أو الجدوى) |
| `study_date` | DATE | لا |  |  | تاريخ الدراسة |
| `feasibility` | VARCHAR(15) | لا |  |  | CHECK `ck_scen_req_feasibility`: feasible / not_feasible / conditional |
| `est_duration_days` | INTEGER | لا |  |  | المدة التقديرية بالأيام |
| `est_effort_days` | NUMERIC(7,1) | لا |  |  | الجهد التقديري بأيام العمل |
| `resources` | TEXT | لا |  |  | الموارد المطلوبة |
| `risks` | TEXT | لا |  |  | المخاطر |
| `decision` | VARCHAR(10) | لا |  |  | CHECK `ck_scen_req_decision`: approved / rejected / deferred |
| `decision_reason` | TEXT | لا |  |  | سبب القرار (إلزامي للرفض والتأجيل) |
| `decided_by` | UUID | لا |  | users.id (`fk_scen_req_decided_by`) | صاحب القرار = المستخدم الذي ضغط الزر. فهرس `ix_scen_req_decided_by` |
| `decided_at` | TIMESTAMPTZ | لا |  |  | وقت القرار |
| `self_approved` | BOOLEAN | نعم |  |  | اعتماد ذاتي: المعتمِد هو من سجل البطاقة أو أعد الدراسة |
| `self_approval_reason` | TEXT | لا |  |  | سند الاعتماد الذاتي (إلزامي في مستوى `warn`) |
| `sod_mode` | VARCHAR(10) | لا |  |  | مستوى فصل المهام وقت الاعتماد. CHECK `ck_scen_req_sod_mode`: off / warn / enforce |
| `review_date` | DATE | لا |  |  | (ترحيل `0011`) تاريخ مراجعة الطلب المؤجل، يحدد اختياريا مع قرار التأجيل (بعد اليوم) ويفرغ عند الاستئناف أو أي قرار آخر. عند حلوله يرسل تذكير `request_deferral_review` |

## `scenario_stage_history` – (2.0.0) سجل مراحل السيناريو (إضافة فقط)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `id` | UUID | نعم | PK |  |  |
| `scenario_id` | UUID | نعم |  | scenarios.id (`fk_stage_hist_scenario`) | فهرس `ix_stage_hist_scenario` (scenario_id, occurred_at) |
| `from_stage` | VARCHAR(25) | لا |  |  | المرحلة السابقة (فارغة عند الإنشاء أو الترحيل) |
| `to_stage` | VARCHAR(25) | نعم |  |  | المرحلة الجديدة. CHECK `ck_stage_hist_to` |
| `action` | VARCHAR(12) | نعم |  |  | CHECK `ck_stage_hist_action`: create, start_study, approve, reject, defer, resume, cancel, override, migrate, status_sync، و(2.0.0-b2) dev_start, acceptance, accept_fail, handover |
| `reason` | TEXT | لا |  |  | السبب أو الملاحظة |
| `user_id` | UUID | لا |  | users.id (`fk_stage_hist_user`) | فارغ لصفوف الترحيل |
| `occurred_at` | TIMESTAMPTZ | نعم |  |  |  |


## `scenario_meetings` – (2.0.0-b2) سجل الاجتماعات الموحد (يرث أعمدة التتبع)
المفتوح يعدل ويحذف (أرشفة)؛ المغلق مقفل، والتصحيح بسجل جديد يشير إلى الأصل (`replaces_id`).

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `id` | UUID | نعم | PK |  |  |
| `scenario_id` | UUID | نعم |  | scenarios.id (`fk_scen_mtg_scenario`) | فهرس `ix_scen_mtg_scenario` (scenario_id, meeting_date) |
| `change_req_id` | UUID | لا |  | improvement_opportunities.id (`fk_scen_mtg_change_req`) | محجوز للدفعة b4 (طلبات التغيير). فهرس `ix_scen_mtg_change_req` |
| `meeting_type` | VARCHAR(25) | نعم |  |  | CHECK `ck_scen_mtg_type`: request, developers, requirements_approval, acceptance_test, other |
| `meeting_date` | DATE | نعم |  |  | تاريخ الاجتماع |
| `subject` | VARCHAR(200) | لا |  |  | الموضوع |
| `attendees` | TEXT | لا |  |  | الحضور |
| `entity_rep_name` | VARCHAR(150) | لا |  |  | اسم ممثل الجهة الطالبة |
| `entity_rep_role` | VARCHAR(150) | لا |  |  | صفته |
| `decisions` | TEXT | لا |  |  | القرارات |
| `result` | VARCHAR(20) | لا |  |  | لاجتماع اختبار القبول فقط (إلزامي عند الإغلاق). CHECK `ck_scen_mtg_result`: accepted, accepted_with_notes, rejected |
| `status` | VARCHAR(10) | نعم |  |  | CHECK `ck_scen_mtg_status`: open, closed |
| `closed_by` | UUID | لا |  | users.id (`fk_scen_mtg_closed_by`) | من أغلق الاجتماع |
| `closed_at` | TIMESTAMPTZ | لا |  |  | وقت الإغلاق |
| `minutes_att_id` | UUID | لا |  | attachments.id (`fk_scen_mtg_minutes`) | المحضر. **إلزامي لإغلاق** اعتماد المتطلبات واختبار القبول |
| `minutes_sha256` | VARCHAR(64) | لا |  |  | بصمة المحضر وقت الإغلاق |
| `replaces_id` | UUID | لا |  | scenario_meetings.id (`fk_scen_mtg_replaces`) | السجل الأصلي المغلق الذي يصححه هذا السجل |

## `scenario_plans` – (2.0.0-b2) خطة المشروع (مراحل فقط، يرث أعمدة التتبع)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `id` | UUID | نعم | PK |  |  |
| `scenario_id` | UUID | نعم |  | scenarios.id (`fk_scen_plan_scenario`) | فهرس `ix_scen_plan_scenario`. خطة واحدة للتطوير الأول (change_req_id فارغ) |
| `change_req_id` | UUID | لا |  | improvement_opportunities.id (`fk_scen_plan_change_req`) | محجوز للدفعة b4 |
| `methodology` | VARCHAR(10) | لا |  |  | CHECK `ck_scen_plan_method`: agile, waterfall, other |
| `notes` | TEXT | لا |  |  | ملاحظات الخطة |

## `scenario_plan_phases` – (2.0.0-b2) مراحل الخطة واختبارها (يرث أعمدة التتبع)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `id` | UUID | نعم | PK |  |  |
| `plan_id` | UUID | نعم |  | scenario_plans.id (`fk_plan_phase_plan`) | فهرس `ix_plan_phase_plan` (plan_id, sort_order) |
| `sort_order` | INTEGER | نعم |  |  | الترتيب |
| `name` | VARCHAR(200) | نعم |  |  | اسم المرحلة |
| `deliverable` | TEXT | لا |  |  | المخرج الرئيسي |
| `planned_start` / `planned_end` | DATE | لا |  |  | التواريخ المخططة (النهاية ≥ البداية) |
| `actual_start` / `actual_end` | DATE | لا |  |  | التواريخ الفعلية |
| `responsible_id` | UUID | لا |  | users.id (`fk_plan_phase_responsible`) | المسؤول عن التنفيذ؛ **لا يسجل نتيجة اختبار مرحلته** |
| `notes` | TEXT | لا |  |  | ملاحظات |
| `test_result` | VARCHAR(20) | لا |  |  | CHECK `ck_plan_phase_result`: pass, pass_with_notes, fail |
| `test_date` | DATE | لا |  |  | تاريخ الاختبار |
| `tested_by` | UUID | لا |  | users.id (`fk_plan_phase_tested_by`) | المختبر = المستخدم المسجل الدخول |
| `tested_at` | TIMESTAMPTZ | لا |  |  | وقت تسجيل النتيجة |
| `entity_joined` | BOOLEAN | لا |  |  | هل شاركت الجهة الطالبة |
| `test_notes` | TEXT | لا |  |  | ملاحظات الاختبار |
| `attachment_id` | UUID | لا |  | attachments.id (`fk_plan_phase_attachment`) | مرفق المرحلة أو تقرير الاختبار |

## `scenario_handovers` – (2.0.0-b2) تسليم السيناريو للقسم المعني (يرث أعمدة التتبع)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `id` | UUID | نعم | PK |  |  |
| `scenario_id` | UUID | نعم |  | scenarios.id (`fk_scen_hand_scenario`) | فهرس `ix_scen_hand_scenario` |
| `change_req_id` | UUID | لا |  | improvement_opportunities.id (`fk_scen_hand_change_req`) | محجوز للدفعة b4 |
| `handover_date` | DATE | نعم |  |  | تاريخ التسليم |
| `receiving_dept_id` | UUID | نعم |  | departments.id (`fk_scen_hand_dept`) | القسم المستلم |
| `receiver_name` | VARCHAR(150) | نعم |  |  | اسم المستلم |
| `item_package` / `item_op_guide` / `item_trainer_guide` / `item_source_files` | BOOLEAN | نعم |  |  | المسلمات: حزمة السيناريو، دليل التشغيل، دليل المدرب، الملفات المصدرية |
| `item_other` | VARCHAR(500) | لا |  |  | مسلمات أخرى |
| `notes` | TEXT | لا |  |  | ملاحظات |
| `version_label` | VARCHAR(50) | نعم |  |  | رقم الإصدار المسلم (افتراضيا 1.0) |
| `minutes_att_id` | UUID | لا |  | attachments.id (`fk_scen_hand_minutes`) | محضر التسليم |
| `acceptance_mtg_id` | UUID | لا |  | scenario_meetings.id (`fk_scen_hand_acc_mtg`) | اجتماع القبول المعتمد الذي استند إليه التسليم |
| `override_reason` | TEXT | لا |  |  | سبب تجاوز شرط القبول (لمن يملك `requests.approve`) |

## `scenario_versions` – (2.0.0-b2) سجل إصدارات السيناريو (يرث أعمدة التتبع)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `id` | UUID | نعم | PK |  |  |
| `scenario_id` | UUID | نعم |  | scenarios.id (`fk_scen_ver_scenario`) | UNIQUE `uq_scen_ver_label` (scenario_id, version_label) |
| `version_label` | VARCHAR(50) | نعم |  |  | رقم الإصدار |
| `released_on` | DATE | لا |  |  | تاريخ الإصدار |
| `summary` | TEXT | لا |  |  | الملخص |
| `source` | VARCHAR(10) | نعم |  |  | CHECK `ck_scen_ver_source`: handover, change, migration |
| `change_req_id` | UUID | لا |  | improvement_opportunities.id (`fk_scen_ver_change_req`) | محجوز للدفعة b4. فهرس `ix_scen_ver_change_req` |
| `handover_id` | UUID | لا |  | scenario_handovers.id (`fk_scen_ver_handover`) | التسليم الذي أنشأ الإصدار |

ترحيل `0008` ينشئ صف `migration` لكل سيناريو له `scenario_version` في البيانات الفنية (بتاريخ `last_update_date`). أسماء القيود والفهارس الجديدة كلها ≤ 30 حرفا.

## `srs_documents` – (2.0.0-b3) إصدارات وثيقة المتطلبات SRS (يرث أعمدة التتبع)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `id` | UUID | نعم | PK |  |  |
| `scenario_id` | UUID | نعم |  | scenarios.id (`fk_srs_doc_scenario`) | UNIQUE `uq_srs_doc_version` (scenario_id, version_no) |
| `change_req_id` | UUID | لا |  | improvement_opportunities.id (`fk_srs_doc_change_req`) | محجوز للدفعة b4. فهرس `ix_srs_doc_change_req` |
| `version_no` | INTEGER | نعم |  |  | رقم الإصدار 1، 2، ... |
| `status` | VARCHAR(12) | نعم |  |  | CHECK `ck_srs_doc_status`: draft, approved, superseded. المعتمد والمستبدل **لا يعدلان** (يرفض الخادم حتى للمدير) |
| `based_on_id` | UUID | لا |  | srs_documents.id (`fk_srs_doc_based_on`) | الإصدار الذي نسخت منه المسودة |
| `change_summary` | TEXT | لا |  |  | ملخص التغيير |
| `last_edit_by` | UUID | لا |  | users.id (`fk_srs_doc_last_edit`) | آخر من عدل المسودة (لقاعدة فصل المهام) |
| `approved_at` / `approved_by` | TIMESTAMPTZ / UUID | لا |  | users.id (`fk_srs_doc_approved_by`) | من سجل الاعتماد ومتى |
| `approval_mtg_id` | UUID | لا |  | scenario_meetings.id (`fk_srs_doc_mtg`) | اجتماع اعتماد المتطلبات المغلق (اجتماع واحد لإصدار واحد) |
| `minutes_att_id` | UUID | لا |  | attachments.id (`fk_srs_doc_minutes`) | المحضر الموقع |
| `minutes_sha256` | VARCHAR(64) | لا |  |  | بصمة المحضر وقت الاعتماد |
| `entity_approver` | VARCHAR(310) | لا |  |  | ممثل الجهة وصفته (من الاجتماع) |
| `content_sha256` | VARCHAR(64) | لا |  |  | بصمة المحتوى المجمد (الأقسام + المشاهد + بصمات الصور) |
| `self_approved` | BOOLEAN | نعم |  |  | اعتماد ذاتي (المعتمد أنشأ الإصدار أو عدله آخر مرة) |
| `self_appr_reason` | TEXT | لا |  |  | سند الاعتماد الذاتي |
| `sod_mode` | VARCHAR(10) | لا |  |  | وضع فصل المهام وقت الاعتماد |

## `srs_sections` – (2.0.0-b3) أقسام إصدار الوثيقة (يرث أعمدة التتبع)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `id` | UUID | نعم | PK |  |  |
| `srs_id` | UUID | نعم |  | srs_documents.id (`fk_srs_sec_doc`) | فهرس `ix_srs_sec_doc` (srs_id, sort_order) |
| `section_code` | VARCHAR(60) | نعم |  |  | رمز القسم من القائمة المرجعية `srs_section`. UNIQUE `uq_srs_sec_code` (srs_id, section_code) |
| `title` / `title_en` | VARCHAR(200) | نعم / لا |  |  | عنوان القسم منسوخا وقت إنشاء الإصدار |
| `body` | TEXT | لا |  |  | المحتوى |
| `sort_order` | INTEGER | نعم |  |  | الترتيب |

## `srs_scenes` – (2.0.0-b3) لقطة المخطط القصصي المجمدة عند الاعتماد (يرث أعمدة التتبع)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `id` | UUID | نعم | PK |  |  |
| `srs_id` | UUID | نعم |  | srs_documents.id (`fk_srs_scene_doc`) | فهرس `ix_srs_scene_doc` |
| `source_scene_id` | UUID | لا |  |  | معرف المشهد في `scenario_scenes` وقت الاعتماد (دون مفتاح أجنبي) |
| `sort_order`, `title`, `description`, `interactions`, `decision_points`, `feedback`, `notes` | | | | | نسخة من المشهد |
| `image_att_id` | UUID | لا |  | attachments.id (`fk_srs_scene_image`) | الصورة (لا تؤرشف بعد الاعتماد) |
| `image_sha256` | VARCHAR(64) | لا |  |  | بصمة الصورة وقت الاعتماد |

**2.1.0:** ترحيل `0012` (بيانات فقط) يستبدل قائمة `srs_section` بقالب المركز (19 قسما، النص الافتراضي للأقسام الثابتة في `description`)، ويعطل الأقسام القديمة غير المستخدمة دون حذف. إعدادات الوثيقة الجديدة صفوف في `system_settings` بالمجموعة `srs` (`srs_org_name`, `srs_center_name`, `srs_dept_name`, `srs_doc_title`, `srs_approval_text`, `srs_signatories`, `srs_language`)، وألوان المطبوعات داخل إعداد الواجهة `ui` (المفتاح `print`). لا تغيير في المخطط.

**2.1.0 (نسيت كلمة المرور):** صف `recovery_code_hash` في `system_settings` (المجموعة `security`، غير عام) يحمل بصمة Argon2id لرمز الاستعادة فقط، ومحاولات الاستعادة تسجل في `login_attempts` باسم مستخدم يبدأ بـ `recover:`. لا تغيير في المخطط.

ترحيل `0009` (مع downgrade) ينشئ الجداول الثلاثة ويضيف أعمدة المخطط القصصي إلى `scenario_scenes`. لا ملء بيانات. القائمة المرجعية الجديدة `srs_section` (12 قسما افتراضيا) ونوع الوثيقة `srs` تضاف عبر `bootstrap`. أسماء القيود والفهارس الجديدة كلها ≤ 30 حرفا.

## `change_req_history` – (2.0.0-b4) سجل حالات طلب التعديل (إضافة فقط)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `id` | UUID | نعم | PK (`pk_change_req_history`) |  |  |
| `change_req_id` | UUID | نعم |  | improvement_opportunities.id (`fk_chg_hist_req`) | فهرس `ix_chg_hist_req` (change_req_id, occurred_at) |
| `from_status` | VARCHAR(12) | لا |  |  | الحالة السابقة |
| `to_status` | VARCHAR(12) | نعم |  |  | الحالة الجديدة |
| `action` | VARCHAR(20) | نعم |  |  | register, start_study, approve, reject, defer, resume, start, cancel, close, migrate |
| `reason` | TEXT | لا |  |  | السبب أو المصدر |
| `user_id` | UUID | لا |  | users.id (`fk_chg_hist_user`) | المنفذ |
| `occurred_at` | TIMESTAMPTZ | نعم |  |  | وقت الإجراء |

**الربط بطلب التعديل (b4):** أعمدة `change_req_id` في `scenario_meetings` و`scenario_plans` و`srs_documents` و`scenario_handovers` و`scenario_versions` (من `0008`/`0009`) أصبحت مستخدمة: فارغة = التطوير الأول، ومعبأة = سجلات طلب التعديل. `scenario_versions.source = 'change'` لكل إصدار ناتج عن إغلاق طلب.
