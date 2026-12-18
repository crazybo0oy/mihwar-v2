# توثيق واجهات API

التوثيق التفاعلي الكامل (OpenAPI/Swagger) متاح في بيئة التطوير على: `http://localhost:8080/api/docs`، ويعطل تلقائيا عند `MIHWAR_ENVIRONMENT=production`.

## قواعد عامة
- المسار الأساسي `/api`. التنسيق JSON بترميز UTF-8.
- المصادقة بملف Cookie للجلسة. طلبات POST/PUT/PATCH/DELETE تتطلب الترويسة `X-CSRF-Token`.
- شكل الخطأ الموحد: `{"error": {"code": "...", "message": "رسالة عربية", "details": [...]}}`.
- رموز الحالة: 401 غير مسجل، 403 لا صلاحية أو CSRF، 404 غير موجود، 409 تعارض إصدار أو تكرار، 422 بيانات غير صحيحة، 429 محاولات كثيرة.
- القوائم تعيد `{items, total, page, page_size}` مع `page_size` حتى 100.

## نقاط المرحلة الأولى
| الطريقة | المسار | الصلاحية | الوصف |
|---|---|---|---|
| GET | `/health` | عامة | فحص الجاهزية |
| GET | `/public-settings` | عامة | اسم النظام والنصوص التعريفية |
| POST | `/auth/login` | عامة | تسجيل الدخول `{username, password}` |
| POST | `/auth/logout` | مستخدم مسجل | تسجيل الخروج |
| GET | `/auth/me` | مستخدم مسجل | بيانات المستخدم وصلاحياته ورمز CSRF |
| POST | `/auth/change-password` | مستخدم مسجل | `{current_password, new_password}` |
| PUT | `/auth/language` | مستخدم مسجل | لغة واجهته `{language: "ar" \| "en"}`، تعيد بيانات `/auth/me` |
| GET | `/system/status` | `dashboard.view` | مؤشرات تشغيل النظام الفعلية |
| GET | `/departments` | مستخدم مسجل | الهيكل التنظيمي |
| GET | `/users` | `users.view` أو `users.manage` | بحث `search`، `role`، `status`، `sort`، `page`، `page_size` |
| GET | `/users/{id}` | `users.view` أو `users.manage` | بيانات مستخدم |
| POST | `/users` | `users.manage` | إضافة مستخدم |
| PUT | `/users/{id}` | `users.manage` | تعديل (يتطلب `version`) |
| POST | `/users/{id}/archive` | `users.manage` | أرشفة `{version}` |
| POST | `/users/{id}/restore` | `users.manage` | استعادة `{version}` |
| POST | `/users/{id}/reset-password` | `users.manage` | كلمة مرور مؤقتة وإنهاء الجلسات |
| POST | `/users/{id}/unlock` | `users.manage` | إلغاء القفل المؤقت |
| GET | `/permissions` | `users.view`/`users.manage`/`roles.manage` | كتالوج الصلاحيات |
| GET | `/roles` | `users.view`/`users.manage`/`roles.manage` | الأدوار وصلاحياتها وعدد مستخدميها |
| PUT | `/roles/{code}/permissions` | `roles.manage` | `{permissions: [...], version}` |
| GET | `/notifications` | مستخدم مسجل | إشعاراتي وعدد غير المقروء |
| POST | `/notifications/{id}/read` | مستخدم مسجل | تحديد كمقروء (لإشعارات المستخدم فقط) |
| POST | `/notifications/read-all` | مستخدم مسجل | تحديد الكل كمقروء |
| GET | `/audit-logs` | `audit.view` | تصفية `action`، `username`، `entity_type`، `succeeded`، `date_from`، `date_to` (بتوقيت الإمارات) |
| GET | `/audit-logs/actions` | `audit.view` | أنواع العمليات المسجلة |

## نقاط المرحلة الثانية
| الطريقة | المسار | الصلاحية | الوصف |
|---|---|---|---|
| GET | `/scenarios` | `scenarios.view_all` أو `view_assigned` | السجل: `q`، `operational_status_id`، `main_category_id`، `technology_id`، `engine_id`، `beneficiary_entity_id`، `data_status`، `year`، `status` (current/archived/all لمن يملك الأرشفة)، `sort`، `page` |
| POST | `/scenarios` | `scenarios.create` | إنشاء بالبيانات الأساسية؛ يعيد `{id, reference_no}` |
| GET | `/scenarios/{id}` | عرض السيناريو | البطاقة كاملة: `basic`، `sections`، سجلات الاستخدام وملخصها، سجلات الأثر، تسميات المراجع، الصلاحيات الفعلية لكل تبويب |
| PUT | `/scenarios/{id}/basic` | `scenarios.edit` | حفظ التبويب 1 (يتطلب `version`) |
| PUT | `/scenarios/{id}/{administrative,training,design,usage,results}` | `scenarios.edit` أو `edit_admin_training` | حفظ تبويب مستقل (`version` = 0 لأول حفظ) |
| PUT | `/scenarios/{id}/technical` | `scenarios.edit` أو `edit_technical` | حفظ التبويب الفني |
| POST | `/scenarios/{id}/archive` و`/restore` | `scenarios.archive` | أرشفة واستعادة `{version}` |
| POST/PUT | `/scenarios/{id}/usage-records[/{rid}]` | كالتبويب 6 | إضافة وتعديل سجل استخدام؛ `.../{rid}/archive` للحذف المنطقي |
| POST/PUT | `/scenarios/{id}/impact-records[/{rid}]` | كالتبويب 7 | إضافة وتعديل سجل أثر (الدليل إلزامي)؛ `.../{rid}/archive` |
| GET | `/scenarios/{id}/attachments` | `documents.view` | مرفقات السيناريو |
| POST | `/scenarios/{id}/attachments` | `documents.upload` | multipart: `file`، `document_type_id`، `description`، `is_cover` |
| GET | `/attachments/{id}/download` | `documents.view` | تنزيل محمي (`inline=1` للصور فقط) |
| POST | `/attachments/{id}/archive` | الرافع أو `scenarios.edit` | حذف منطقي |
| GET | `/documents` | `documents.view` | مكتبة الوثائق: `q`، `document_type_id`، `extension` |
| GET | `/reference/categories` | مستخدم مسجل | القوائم المرجعية وعدد عناصرها |
| GET | `/reference/options?category=...` | مستخدم مسجل | الخيارات الفعالة لنماذج الإدخال |
| GET/POST/PUT | `/reference/items` | `reference.manage` | إدارة العناصر؛ التعطيل عبر `is_active=false` |
| GET | `/departments` | مستخدم مسجل | الهيكل التنظيمي (`include_inactive`) |
| POST/PUT | `/departments[/{id}]` | `reference.manage` | إضافة وتعديل جهة (قطاع > إدارة > قسم) |

## نقاط المرحلة الثالثة
| الطريقة | المسار | الصلاحية | الوصف |
|---|---|---|---|
| GET | `/assignments` | `assignments.manage` | كل التكليفات: `view` (open/overdue/done)، `q`، `status`، `assignee_id`، `scenario_id`، `sort`، `page` |
| GET | `/assignments/mine` | مستخدم مسجل | مهامي مع العدادات (مفتوحة، متأخرة، مكتملة) |
| GET | `/assignments/team` | `assignments.manage` | تقدم كل موظف: عدد المهام المفتوحة والمتأخرة والمكتملة ومتوسط التقدم |
| GET | `/assignments/assignees` | `assignments.manage` | الموظفون القابلون للتكليف والأقسام المسموحة لكل منهم |
| POST | `/assignments` | `assignments.manage` | توزيع تكليف `{scenario_id, assignee_id, sections[], due_date, priority, description}`؛ يرفض قسما لا تسمح به صلاحيات الموظف |
| PUT | `/assignments/{id}` | `assignments.manage` | تعديل الموعد والأولوية والأقسام والحالة وملاحظات المراجع (`version`) |
| PUT | `/assignments/{id}/mine` | المكلف نفسه | ملاحظات الموظف وبدء التنفيذ (`version`) |
| POST | `/scenarios/{id}/workflow` | حسب الإجراء | `{action: submit/return/forward/approve/reopen, comment, version}`؛ السبب إلزامي للإعادة وإعادة الفتح؛ يعيد البطاقة |
| GET | `/scenarios/{id}/completeness` | عرض السيناريو | نسب الاكتمال والتحقق لكل قسم وإجمالا والحقول الناقصة والمؤشرة |
| POST | `/scenarios/{id}/field-flags` | تعديل القسم | تأشير حقل `{section, field, flag: not_available/not_applicable/null, note}` |
| POST | `/scenarios/{id}/verifications` | `workflow.review` | تحقق المراجع من قسم أو إلغاؤه `{section, verified}` |
| POST | `/scenarios/{id}/comments` | `workflow.review` أو `workflow.return` | ملاحظة مراجعة على قسم أو حقل |
| POST | `/scenarios/{id}/comments/{cid}/resolve` | المكلف بالقسم أو المراجع | تأشير الملاحظة بأنها عولجت |
| GET | `/review-queue` | `workflow.review` أو `workflow.approve` | قائمة المراجعة: `status` (pending_review/returned/approved) مع نسب الاكتمال والتحقق |

البطاقة (`GET /scenarios/{id}`) تحمل أيضا `completeness` و`workflow` (الإجراءات المسموحة، السجل، الملاحظات، أقسامي، التكليفات) و`edit_block_reasons`.

## نقاط المرحلة الرابعة
| الطريقة | المسار | الصلاحية | الوصف |
|---|---|---|---|
| GET | `/evaluation-criteria` | عرض السيناريوهات أو `evaluations.criteria` | المعايير الحالية وقائمة الإصدارات |
| GET | `/evaluation-criteria/sets/{n}` | كالسابق | معايير إصدار سابق |
| PUT | `/evaluation-criteria` | `evaluations.criteria` | حفظ إصدار جديد `{expected_set_no, note, criteria:[{criterion_id?, name_ar, description, weight}]}`؛ مجموع الأوزان 100 |
| GET | `/evaluations` | عرض السيناريوهات | نتائج التقييم لكل السيناريوهات: `q`، `state` (none/draft/approved)، `review` (due_soon/overdue)، `level`، `sort`، `page` |
| GET | `/scenarios/{id}/evaluations` | عرض السيناريو | المسودة وآخر تقييم معتمد والسجل وصلاحيات المستخدم |
| POST | `/scenarios/{id}/evaluations` | `evaluations.manage` | بدء تقييم `{from_previous}`؛ 409 إن وجدت مسودة |
| GET | `/evaluations/{eid}` | عرض السيناريو | التقييم بدرجاته |
| PUT | `/evaluations/{eid}` | `evaluations.manage` | حفظ المسودة `{version, summary, scores:[{id, state, score, justification, evidence}]}` |
| POST | `/evaluations/{eid}/approve` | `evaluations.manage` و`workflow.approve` | اعتماد `{version, next_review_date}` |
| POST | `/evaluations/{eid}/discard` | `evaluations.manage` | إلغاء المسودة `{version}` |
| GET | `/scenarios/{id}/improvements` | عرض السيناريو | الفجوات والفرص والتوصية الحالية وسجل التوصيات |
| POST/PUT | `/scenarios/{id}/gaps[/{gid}]` | `improvements.manage` | إضافة وتعديل فجوة؛ `.../{gid}/archive` للحذف المنطقي (يرفض إن ارتبطت بها فرص) |
| POST/PUT | `/scenarios/{id}/opportunities[/{oid}]` | `improvements.manage` | إضافة وتعديل فرصة تحسين؛ النتائج إلزامية للحالة "منفذة"؛ `.../{oid}/archive` |
| PUT | `/scenarios/{id}/recommendation` | `improvements.manage` | التوصية النهائية `{recommendation, priority_id, merge_with_id, justification, current_version}` |
| GET | `/improvements/opportunities` | عرض السيناريوهات | الفرص لكل السيناريوهات: `view` (open/overdue/urgent)، `priority_id`، `status`، `gap_type_id`، `q`، `sort` مع العدادات |
| GET | `/improvements/gaps` | عرض السيناريوهات | الفجوات: `gap_type_id`، `severity`، `q` |
| GET | `/improvements/recommendations` | عرض السيناريوهات | التوصيات الحالية وتوزيعها |

## نقاط المرحلة الخامسة
فلاتر اللوحة والتقارير (معاملات استعلام اختيارية): `date_from`، `date_to`، `category_id`، `status_id`، `data_status`، `beneficiary_id`، `technology_id`، `priority_id`، `assignee_id`، `scenario_id`.

| الطريقة | المسار | الصلاحية | الوصف |
|---|---|---|---|
| GET | `/dashboard` | `dashboard.view` | البطاقات الاثنتا عشرة والرسوم العشرة بعد الفلاتر، وترتيب العناصر وعناوينها. في وضع العرض التجريبي تعاد القيم اليدوية مع `demo_mode: true` |
| GET | `/dashboard/filter-options` | `dashboard.view` أو `reports.view` | خيارات الفلاتر (الموظفون لمن يرى جميع السيناريوهات فقط) |
| GET | `/kpis` | `kpis.view` | المؤشرات (14، و20 من 2.0.0) بالبسط والمقام والنتيجة والمستهدف ونسبة التحقيق وآخر قياس محفوظ |
| PUT | `/kpis/{id}` | `kpis.manage` | تعديل بيانات البطاقة الوصفية فقط؛ إرسال `value` أو `numerator` يرفض بـ 422 |
| POST | `/kpis/records` | `kpis.manage` ورؤية جميع السيناريوهات | حفظ القيم المحسوبة لفترة منتهية `{period_start, period_end, kpi_id?, notes}` |
| GET | `/kpis/{id}/history` | `kpis.view` | قياسات المؤشر المحفوظة |
| GET | `/reports` | `reports.view` | قائمة التقارير (23 في 1.x، و29 من 2.0.0) |
| GET | `/reports/{code}` | `reports.view` | التقرير: `title`، `generated_at`، `period`، `filters`، `columns`، `rows`، `summary` |
| GET | `/reports/{code}/export?fmt=xlsx\|csv` | `reports.export` | ملف Excel أو CSV؛ يسجل في سجل التدقيق |
| POST | `/reports/{code}/print-log` | `reports.export` | تسجيل الطباعة/PDF في سجل التدقيق |
| GET | `/ui-config` | عامة (صفحة الدخول) | الألوان والخط والعناوين وأسماء القوائم والهوية ووجود الشعار وحالة وضع العرض |
| GET | `/branding/logo` | عامة | الشعار المعتمد إن وجد |
| GET/PUT | `/settings/ui` | `settings.manage` | تخصيص الواجهة `{config, version}`؛ تحقق صارم من الألوان (#RRGGBB) والخطوط ونوع كل رسم |
| POST | `/settings/ui/reset` | `settings.manage` | استعادة التصميم الافتراضي وإزالة الشعار |
| PUT | `/settings/identity` | `settings.manage` | اسم النظام والنصوص التعريفية |
| POST/DELETE | `/settings/logo` | `settings.manage` | رفع شعار PNG/JPG حتى 1 ميجابايت أو إزالته |
| GET/PUT | `/settings/demo-mode` | `demo.manage` | وضع العرض التجريبي `{enabled, cards:{key: number}, charts:{key:[{label, value}]}, version}` |
| GET | `/data/import/template` | `data.import` | قالب Excel الموحد |
| POST | `/data/imports` | `data.import` | رفع xlsx/csv (حتى 5 ميجابايت و2000 صف) وإنشاء معاينة دون استيراد |
| GET | `/data/imports[/{id}]` | `data.import` | سجل العمليات أو معاينة عملية |
| PUT | `/data/imports/{id}/rows/{row}` | `data.import` | تصحيح صف `{values}` أو استبعاده `{skip}` مع `version` |
| POST | `/data/imports/{id}/commit` | `data.import` | تأكيد الاستيراد (الصفوف الصالحة غير المستبعدة فقط) |
| POST | `/data/imports/{id}/cancel` | `data.import` | إلغاء دون استيراد |
| GET | `/data/imports/{id}/errors.csv` | `data.import` | الصفوف الخاطئة والمكررة لتصحيحها |
| GET | `/data/export` | `data.export` | تصدير كامل ZIP (CSV لكل جدول + manifest.json) |

## نقاط الإصدار 2.0.0 (دورة حياة السيناريو، الدفعات b1 إلى b5)
كل مسار يتحقق من الصلاحية أولا، ثم من حق المستخدم في رؤية السيناريو نفسه، ثم من مرحلة السيناريو أو حالة طلب التعديل. "عرض" = صلاحية عرض السيناريوهات (`scenarios.view_all` أو `scenarios.view_assigned`). المسارات التي تقبل `?change_req_id=` تعمل في سياق طلب التعديل (b4)، ودونه في سياق التطوير الأول.

| الطريقة | المسار | الصلاحية | الوصف |
|---|---|---|---|
| POST | `/scenarios` | `scenarios.create` | (تغير في b1) `origin`: `request` (الافتراضي، يتطلب `requesting_entity_id`، ويبدأ "طلب جديد") أو `inventory` (المرحلة من الحالة التشغيلية) |
| GET | `/scenarios` | عرض | (تغير في b1) فلاتر جديدة: `lifecycle_stage`، `stage_group` (requests\|pipeline\|in_service)، `origin`، `priority_id`، `requesting_entity_id`، `self_approved` |
| GET/PUT | `/scenarios/{id}/request` | عرض / `requests.study` | تبويب الطلب والدراسة (بيانات الطلب، الدراسة الأولية، الجدوى) مع `version` |
| POST | `/scenarios/{id}/stage` | `requests.study` أو `requests.approve` | إجراء `{action, version, reason?, priority_id?, self_approval_reason?, review_date?}`: `start_study`، `approve`، `reject`، `defer`، `resume`، `cancel`؛ فصل المهام حسب الإعداد. `review_date` (التذكيرات) مع `defer` فقط وبعد اليوم، وإلا 422 (`review_date_defer_only` / `invalid_review_date`)؛ يظهر في `lifecycle.request.review_date` ويفرغ عند الاستئناف |
| POST | `/scenarios/{id}/stage/override` | `settings.manage` | تعديل يدوي للمرحلة بسبب إلزامي |
| GET | `/scenarios/{id}/stage-history` | عرض | سجل المراحل (إضافة فقط) |
| GET/PUT | `/settings/workflow` | `settings.manage` | `{mode: off\|warn\|enforce, decision_alert_days?: 1..365}`: فصل المهام (b1) ومدة تنبيه الطلب بانتظار القرار (b5، الافتراضي 7) |
| GET/PUT | `/settings/workflow` (التذكيرات) | `settings.manage` | يضيف `reminders`: في GET قائمة `{key, value, default, min, max, label_ar, label_en}` للمدد التسع؛ في PUT كائن اختياري `{key: days}`. مفتاح غير معروف أو قيمة خارج النطاق ← 422 دون حفظ أي شيء. يسجل في التدقيق `settings_change` |
| GET | `/calendar` | `dashboard.view` | "تقويمي": `date_from`، `date_to` (الافتراضي الشهر الحالي، حتى 400 يوم وإلا 422)، `mine` (ما يخص المستخدم فقط). يرجع `{from, to, kinds, count, items: [{date, kind, title, detail, scenario_id, reference_no, scenario_name, link, mine, status}]}` والأنواع: `meeting`، `phase_end`، `desired_date`، `deferral_review`، `assignment_due` (تكليفات المستخدم، أو كل التكليفات الظاهرة لمن يملك `assignments.manage`)، `evaluation_review`. النطاق = السيناريوهات التي يطلع عليها المستخدم، دون المؤرشف والتجريبي |
| GET | `/scenarios/{id}/development` | عرض | تبويب التطوير: الاجتماعات والخطة ومراحلها والتسليم والإصدارات وما يسمح به |
| GET | `/scenarios/{id}/versions` | عرض | سجل إصدارات السيناريو (تسليم / تعديل / ترحيل) |
| POST/PUT | `/scenarios/{id}/meetings[/{mid}]` | `development.manage` (اجتماع القبول: `acceptance.record`) | تسجيل اجتماع أو تعديله وهو مفتوح |
| POST | `/scenarios/{id}/meetings/{mid}/close` | كالسابق | إغلاق وقفل؛ المحضر الموقع إلزامي لاعتماد المتطلبات واختبار القبول، و`result` لاختبار القبول |
| POST | `/scenarios/{id}/meetings/{mid}/archive` | كالسابق | حذف (أرشفة) اجتماع مفتوح فقط |
| PUT | `/scenarios/{id}/plan` | `development.manage` | المنهجية والملاحظات؛ أول حفظ يبدأ التطوير |
| POST/PUT | `/scenarios/{id}/plan/phases[/{pid}]` | `development.manage` | إضافة مرحلة أو تعديلها (التواريخ المخططة والفعلية والمسؤول) |
| POST | `/scenarios/{id}/plan/phases/{pid}/archive` | `development.manage` | حذف مرحلة لم تختبر |
| POST | `/scenarios/{id}/plan/phases/{pid}/test` | `phases.test` | نتيجة اختبار المرحلة `pass\|pass_with_notes\|fail`؛ لا يختبر المسؤول مرحلته |
| POST | `/scenarios/{id}/handover` | `development.manage` | التسليم (يتطلب قبولا معتمدا أو سبب تجاوز)، ينقل إلى "في الخدمة" وينشئ إصدارا |
| GET/POST | `/scenarios/{id}/srs` | عرض / `srs.edit` | إصدارات وثيقة المتطلبات والمخطط القصصي؛ إنشاء مسودة جديدة |
| GET/PUT | `/scenarios/{id}/srs/{sid}` | عرض / `srs.edit` | محتوى إصدار؛ حفظ المسودة (يرفض للمعتمد) |
| POST | `/scenarios/{id}/srs/{sid}/approve` | `srs.approve` | الاعتماد باجتماع "اعتماد المتطلبات" مغلق، يقفل الإصدار ويجمد المشاهد |
| GET | `/scenarios/{id}/srs/{sid}/export` | `documents.view` | ملف Word (قالب `storage/templates` إن وجد) |
| POST | `/scenarios/{id}/srs/{sid}/print-log` | `documents.view` | تسجيل الطباعة/PDF |
| PUT | `/scenarios/{id}/storyboard` | `srs.edit` | حفظ المشاهد (الصور والتفاعلات ونقاط القرار) |
| POST | `/scenarios/{id}/changes` | `changes.manage` | تسجيل طلب تعديل (رقم `CHG-YYYY-NNNN`) |
| POST | `/scenarios/{id}/changes/from-evaluation` | `changes.manage` | طلب تعديل من فجوة أو من التوصية النهائية |
| GET/PUT | `/scenarios/{id}/changes/{cid}` | عرض / `changes.manage` | التفاصيل والسجل والجاهزية للإغلاق؛ تعديل البيانات (لا يغير الحالة) |
| PUT | `/scenarios/{id}/changes/{cid}/study` | `changes.manage` | دراسة الأثر والحجم (بسيط / جوهري) |
| POST | `/scenarios/{id}/changes/{cid}/action` | `changes.manage` أو `changes.approve` | `start_study`، `approve`، `reject`، `defer`، `resume`، `start`، `cancel` |
| POST | `/scenarios/{id}/changes/{cid}/close` | `changes.manage` | الإغلاق: إصدار جديد وتسليم اختياري |
| GET | `/improvements/opportunities` | عرض | (تغير في b4) فلاتر `source`، `change_size`، `change_type`، `entity_id` |
| GET | `/dashboard` | `dashboard.view` | (b5) يضيف `pipeline`: `stages` (عدد في كل مرحلة)، `awaiting_decision` (`count`، `alert_days`، `over_alert`، أعلى 10)، `overdue_phases`، `open_changes` (`by_status`، `by_size`)، `by_entity`. لا يضاف في وضع العرض التجريبي |
| GET | `/dashboard/pipeline` | `dashboard.view` | (b5) خط الطلبات نفسه بقوائم حتى 100 بند |
| GET | `/kpis` | `kpis.view` | (b5) 20 مؤشرا: الأربعة عشر السابقة كما هي + 6 مؤشرات عمليات (انظر FUNCTIONAL_REQUIREMENTS.md) |
| GET | `/reports[/{code}]` | `reports.view` | (b5) 29 تقريرا؛ `process: true` للتقارير الستة الجديدة: `request_register`، `development_progress`، `acceptance_handover`، `change_register`، `self_approvals`، `entity_status`. فلاترها: `date_from`، `date_to`، `stage`، `requesting_id`، `request_priority_id` |
