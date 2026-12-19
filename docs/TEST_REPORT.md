# تقرير الاختبارات النهائي – الإصدار 2.0.0

> **2.1.0 – الدفعة الأولى (18 ديسمبر 2026):** اختبارات الخادم: **333 ناجحة من 333** على PostgreSQL 16 (`pytest -q -p no:cacheprovider`). الجديد في `test_srs.py`: هيكل القالب (19 قسما بالترتيب، مصدر كل قسم وفصله، النصوص الثابتة، التعبئة من البطاقة)، تصدير Word (الترقيم 1.1، القسم العربي 3.7 بـ bidi، صفحة الاعتماد وجهات التوقيع، سجل الإصدارات)، إعدادات الوثيقة (الحفظ، 422 لأكثر من 4 جهات أو لغة غير مدعومة، 403 دون صلاحية)، ألوان المطبوعات (القيم المعتمدة افتراضيا، العامة في `ui-config`، التحقق 422، أثرها في Word: اللون والتذييل واسم الجهة فوق العنوان)، والترحيل `0012` ذهابا وعودة. عُدل `test_changes.py` لرمز القسم الجديد. فحص بالمتصفح (Chromium عبر Playwright) على خادم محلي: طباعة المرحلة (قيد الدراسة، معتمد للتنفيذ، قيد التطوير)، بطاقة السيناريو بزري الطباعة، تبويب الألوان مع معاينة المطبوعات، تبويب وثيقة المتطلبات، عرض طباعة الوثيقة؛ دون أخطاء في وحدة التحكم. **لم تنفذ:** اختبارات Playwright في `tests/e2e` واختبارات التشغيل، والواجهة الإنجليزية لهذه الدفعة بالمتصفح.

> **2.0.0 – التذكيرات والتقويم (17 ديسمبر 2026):** اختبارات الخادم: **329 ناجحة من 329** على PostgreSQL 16 (`pytest -q -p no:cacheprovider`، 186 ثانية). الجديد: 13 اختبارا في `test_reminders.py`: إعدادات المدد (القيم الافتراضية، الحفظ، 422 للمفتاح المجهول والقيمة خارج النطاق، التدقيق)؛ ولكل قاعدة تذكير: الإطلاق، الحالة دون الحد، عدم التكرار في التشغيل الثاني، والمستلمون (المعنيون فقط؛ لا مستخدم الاطلاع ولا الموظف الذي لا يطلع على البطاقة ولا منفذ الإجراء): طلب لم تبدأ دراسته (وأثر تغيير المدة)، التاريخ المرغوب (وإعادة الإرسال لتاريخ جديد)، مراجعة الطلب المؤجل (رفض التاريخ غير الصحيح أو مع إجراء آخر، الإفراغ عند الاستئناف)، تذكير الاجتماع لكاتبه ومن ذكر اسمه في الحضور، الاجتماع غير المغلق، جاهزية الوثيقة للاعتماد عند إغلاق اجتماع اعتماد المتطلبات، اقتراب نهاية المرحلة، المرحلة بانتظار الاختبار (دون مسؤولها)، فشل الاختبار لمسؤولها، المسودة غير المحدثة، اعتماد الوثيقة للمبرمج المكلف ومسؤول المرحلة، القبول دون تسليم، التسليم لمسجل الطلب وصاحب القرار، طلب التعديل المنتظر (الدراسة ثم القرار كبندين)، شرط الإغلاق الناقص للتعديل الجوهري (إشعار واحد بما ينقص)، السيناريو في الخدمة دون استخدام؛ ونطاق `GET /api/calendar` (المدير، الموظف لبطاقته فقط، المكلف، المطلع دون تكليفات غيره، "ما يخصني"، 422 للنطاق، 403 دون صلاحية)؛ والترحيل `0011` ذهابا وعودة. مسار `/api/calendar` مشمول آليا في مصفوفة الأمان. **لم تنفذ:** اختبارات Playwright واختبارات التشغيل، ولا فحص بالمتصفح لصفحة "تقويمي" ونافذة التأجيل وتبويب الإعدادات (متصفحات Playwright غير مثبتة في البيئة)؛ فحصت ملفات الواجهة بـ `node --check` فقط.

> **الإصدار 2.0.0 (الدفعة b5، 17 ديسمبر 2026):** اختبارات الخادم: **311 ناجحة من 311** على PostgreSQL 16 (`pytest -p no:cacheprovider`، 130 ثانية). الجديد: 7 اختبارات في `test_pipeline.py` (المؤشرات الستة "لم يتم القياس" دون بيانات ثم قيمها من دورة فعلية: قرار بعد 10 أيام، مرحلة في موعدها وأخرى متأخرة = 50٪، قبول مرفوض ثم معتمد = 0٪ من المرة الأولى، تسليم بعد 20 يوما، إغلاق تعديل بسيط؛ ثبات المؤشرات الأربعة عشر وحفظ قياس الفترة للعشرين؛ لوحة خط الطلبات بأرقامها؛ النطاق والصلاحية؛ التقارير الستة فارغة ثم بمحتواها وفلاترها وتصدير Excel/CSV وتسجيل الطباعة؛ تقرير الجهة ينتظر الجهة عند مسودة SRS؛ الإشعارات مرة واحدة وإعداد مدة التنبيه)، واختبار الترقية `test_upgrade_200.py`، وحالة في مصفوفة الأمان للمسار الجديد. عُدلت أعداد المؤشرات والتقارير في `test_insights.py` و`test_lifecycle.py`.
>
> **تجربة الترقية (آلية، `test_upgrade_from_110_keeps_the_14_kpi_values`):** بشفرة 1.1.0 (commit `8876c3c` مستخرج من Git): `alembic upgrade head` (= `0006`)، bootstrap، بيانات العرض، ثم المؤشرات الأربعة عشر. بعد الترقية إلى head بشفرة 2.0.0 وbootstrap: القيم متطابقة تماما، ثم الرجوع إلى `0006` (تقرأ شفرة 1.1.0 القيم نفسها) والعودة إلى head (القيم نفسها). القيم المرجعية (البسط، المقام، القيمة): اكتمال الحصر 3/20 = 15٪، اكتمال البيانات 877/1476 = 59.42٪، المعتمدة 3/20 = 15٪، الفعالة 9/20 = 45٪، المرتبطة بدورات 0/20 = 0٪، الأهداف القابلة للقياس 16/20 = 80٪، الملفات المصدرية 12/16 = 75٪، الوثائق الفنية 6/16 = 37.5٪، أدوات التقييم 5/5 = 100٪، قياس النتائج 5/20 = 25٪، تحتاج تطويرا 9/20 = 45٪، المقيمة 12/20 = 60٪، إنجاز التكليفات 2/33 = 6.06٪، مدة استكمال البطاقة 0/1 = 0 يوم.
>
> **لم تنفذ:** اختبارات Playwright (`tests/e2e`، عُدلت إلى 20 مؤشرا و29 تقريرا) واختبارات التشغيل (`tests/ops`). نُفذ فحص دخان بالمتصفح (Chromium عبر Playwright) على خادم محلي بقاعدة الاختبار: لوحة المعلومات بقسم خط الطلبات (طلبان بانتظار القرار، أحدهما مظلل لتجاوزه 7 أيام، رسم المراحل، "غير متوفر" للمراحل المتأخرة)، قائمة التقارير (29)، تقرير حالة الجهة بفلتر الجهة، صفحة المؤشرات، وحقل مدة التنبيه في الإعدادات؛ دون أخطاء في وحدة التحكم. لم تختبر الواجهة الإنجليزية لهذه الدفعة بالمتصفح (النصوص مضافة إلى القاموس).

> **تحديث 2.0.0-b4 (17 ديسمبر 2026):** اختبارات الخادم: **302 ناجحة من 302** على PostgreSQL 16 (منها 10 اختبارات جديدة في `test_changes.py`: ترقيم CHG المتتالي وشروط التسجيل (الجهة الطالبة، المنع على طلب تصميم لم يسلم)، الانتقالات بالإجراءات فقط ورفض تغيير الحالة عبر المسار القديم، السبب الإلزامي، فصل المهام warn/enforce وإشعار القرار، دورة التعديل البسيط على بطاقة حصر (رفض الوثيقة واجتماع القبول، بدء التنفيذ تلقائيا، شرط اختبار المراحل، الإصدار الجديد وتحديث البيانات الفنية دون تغيير المرحلة)، دورة التعديل الجوهري (وثيقة واجتماع مرتبطان بالطلب، شرطا الوثيقة المعتمدة والقبول، التسليم المرتبط، حماية المحضر)، طلب على بطاقة طلب في الخدمة مع فصل خطته عن الخطة الأولى، الإنشاء من فجوة ومن التوصية، الصلاحيات، منح الصلاحيات عند الترقية (ومنها الدور المخصص الحامل لـ `improvements.manage`)، والترحيل `0010` ذهابا وعودة مع تحويل الحالات وملء الأرقام وفحص أطوال الأسماء؛ وحالات جديدة في مصفوفة الأمان للمسارات السبعة). عُدل `test_evaluation.py` لأن تغيير الحالة عبر المسار القديم أصبح مرفوضا والإغلاق بالإجراءات. اختبارات Playwright في `tests/e2e` واختبارات التشغيل **لم تنفذ** (عُدل `test_ui_phase4.py` لنافذة التسجيل الجديدة). نُفذ فحص دخان بالمتصفح (Chrome عبر Playwright) على خادم محلي بقاعدة الاختبار: تسجيل طلب، دراسة الأثر (بسيط)، القرار، إضافة مرحلة مرتبطة ← قيد التنفيذ، العودة للقائمة، الصفحة العامة؛ دون أخطاء في وحدة التحكم. لم تختبر الواجهة الإنجليزية لهذه الدفعة بالمتصفح (النصوص مضافة إلى القاموس).

> **تحديث 2.0.0-b3 (17 ديسمبر 2026):** اختبارات الخادم: **285 ناجحة من 285** على PostgreSQL 16 (منها 10 اختبارات جديدة في `test_srs.py`: الإصدارات والتعبئة التلقائية والقفل بعد الاعتماد حتى للمدير ومستقلا عن حالة التوثيق، شروط الاعتماد (اجتماع اعتماد متطلبات مغلق بمحضر موقع، غير مستخدم لإصدار آخر)، فصل المهام warn/enforce، المخطط القصصي (معرفات ثابتة عند حفظ تبويب التصميم، رفض SVG وPDF والملف المزيف، حذف EXIF من JPEG وtEXt من PNG وEXIF/XMP من WEBP، منع حذف صورة مستخدمة، اللقطة المجمدة، المسودة التلقائية بعد الاعتماد)، تصدير Word صالح يفتح بـ python-docx (RTL، علامة مسودة/معتمدة، صورة مضمنة، تنظيف رموز التحكم)، تنبيه التسليم دون منع، الصلاحيات والترقية، الترحيل `0009` ذهابا وعودة مع فحص أطوال الأسماء؛ و8 حالات جديدة في مصفوفة الأمان). اختبارات Playwright في `tests/e2e` واختبارات التشغيل **لم تنفذ**. نُفذ فحص دخان بالمتصفح (Chromium عبر Playwright) على خادم محلي بقاعدة الاختبار: إنشاء مسودة، تحرير قسم، إضافة مشهد برفع صورة PNG وحفظه، اجتماع اعتماد متطلبات برفع محضر وإغلاقه، اعتماد ذاتي بسند، تنزيل Word (رأس "معتمدة – الإصدار 1" وصورة مضمنة)، عرض الطباعة، حفظ تبويب التصميم مع بقاء ربط الصورة وإنشاء مسودة الإصدار 2 تلقائيا، والواجهة الإنجليزية؛ دون أخطاء في وحدة التحكم.

> **تحديث 2.0.0-b2 (17 ديسمبر 2026):** اختبارات الخادم: **267 ناجحة من 267** على PostgreSQL 16 (منها 11 اختبارا جديدا في `test_development.py`: الدورة الكاملة حتى التسليم، الانتقالات التلقائية، قفل الاجتماع المغلق والسجل البديل، المحضر الإلزامي، رفض القبول والعودة للتطوير، التسليم وتجاوزه المسبب، منع المسؤول من اختبار مرحلته، الصلاحيات والترقية، قفل البطاقة المعتمدة وحماية المرفقات، بطاقات الحصر، الترحيل `0008` ذهابا وعودة مع فحص أطوال أسماء القيود؛ و12 حالة جديدة في مصفوفة الأمان). اختبارات Playwright واختبارات التشغيل **لم تنفذ** (عُدل عدد التبويبات في `test_ui_phase2.py` إلى 13). نُفذ فحص دخان بالمتصفح (Chromium عبر Playwright) على خادم محلي بقاعدة مؤقتة: حفظ الخطة ← قيد التطوير، إضافة مرحلة، تسجيل اختبارها، اجتماع قبول وإغلاقه برفع محضر PDF ← اختبار القبول، التسليم ← في الخدمة و"فعال" وإصدار 1.0؛ وعرض التبويب بالإنجليزية وبطاقة حصر؛ دون أخطاء في وحدة التحكم.

> **تحديث 2.0.0-b1 (17 ديسمبر 2026):** اختبارات الخادم: **244 ناجحة من 244** على PostgreSQL 16 (منها 13 اختبارا جديدا في `test_lifecycle.py`، والبقية تشمل مسارات API الجديدة ضمن مصفوفة الأمان). اختبارات Playwright في `tests/e2e` واختبارات التشغيل في `tests/ops` **لم تنفذ** في هذه الدفعة (عُدلت لتتوافق مع خيار نوع التسجيل)؛ نُفذ فحص دخان يدوي بالمتصفح للمسار: إنشاء طلب ← بدء الدراسة ← حفظ الدراسة ← اعتماد ذاتي بسند ← فلتر الاعتمادات الذاتية ← إعداد فصل المهام ← الواجهة الإنجليزية، دون أخطاء في وحدة التحكم.

- تاريخ التنفيذ: 16 ديسمبر 2026.
- البيئة: حاوية Linux (Ubuntu 24.04)، Python 3.13 للاختبارات المحلية و3.12 داخل صورة الخادم، PostgreSQL 16، Docker Engine 29.9، Chromium (Playwright 1.63).
- جميع النتائج أدناه من تنفيذ فعلي في التشغيل الأخير على الشفرة المسلمة. لا يذكر هنا أي اختبار لم ينفذ.

## الملخص
| المجموعة | المنفذة | الناجحة | الفاشلة |
|---|---|---|---|
| اختبارات الخادم الخلفي (Pytest على PostgreSQL حقيقية) | 224 | 224 | 0 |
| اختبارات الواجهة ومسارات الاستخدام (Playwright على النظام كاملا داخل Docker) | 37 | 37 | 0 |
| اختبارات التشغيل (نسخ واستعادة وإعادة تشغيل وإعدادات الإنتاج على بيئة Docker مستقلة) | 6 | 6 | 0 |
| فحوص يدوية بالأوامر | 5 | 5 | 0 |

الإصدار 1.1.0 أضاف اختبار خادم لحفظ لغة الواجهة لكل مستخدم (`test_interface_language_is_saved_per_user`) وحالة في مصفوفة الأمان (`PUT /api/auth/language`)، و4 اختبارات واجهة (`test_ui_i18n.py`): التبديل في صفحة الدخول إلى الإنجليزية LTR، حفظ اللغة في الحساب وظهورها في متصفح جديد دون التأثير على مستخدم آخر، صفحات وقوائم مرجعية مترجمة، والعودة إلى العربية. أعيد تشغيل كل المجموعات كاملة على شفرة 1.1.0.

من اختبارات الخادم 120 حالة في مصفوفة الأمان (حالة لكل مسار API).

## معايير قبول النظام (القسم 34 من المتطلبات)
| المعيار | النتيجة | الإثبات |
|---|---|---|
| إنشاء المستخدمين وتسجيل الدخول | ✔ | `test_create_and_get_user`, `test_05_admin_creates_user_through_ui` |
| تطبيق الصلاحيات بصورة صحيحة | ✔ | `test_security_matrix.py` (كل المسارات)، `test_operational_roles_cannot_reach_admin_functions` |
| إضافة سيناريو وحفظ جميع تبويباته | ✔ | `test_card_and_tab_saves_are_independent`, `test_p2_01_create_scenario_and_save_tabs` |
| تعديل البيانات واسترجاعها | ✔ | `test_card_and_tab_saves_are_independent`, `test_version_conflict` |
| استمرار البيانات بعد إعادة التشغيل | ✔ | `test_data_persists_across_engine_restart`, `test_data_survives_full_restart` |
| توزيع المهام على عدة مستخدمين | ✔ | `test_assignment_numbers_visibility_and_section_scope`, `test_p3_01_manager_assigns_sections` |
| الإرسال للمراجعة والاعتماد | ✔ | `test_full_workflow_submit_return_approve_reopen`, `test_p3_03_return_then_approve` |
| منع غير المصرح له من الوصول | ✔ | `test_every_private_route_needs_a_session`, `test_viewer_cannot_change_a_real_scenario`, `test_attachment_permissions` |
| احتساب نسب الاكتمال | ✔ | `test_completeness_formula_and_flags` |
| تحديث لوحة المعلومات تلقائيا | ✔ | `test_dashboard_real_counts_filters_and_no_fake_values`, `test_p5_01_dashboard_live_cards_charts_filters` |
| احتساب المؤشرات | ✔ | `test_kpis_computed_with_numerator_denominator_and_period_records`, `test_report_values_match_kpis` |
| استخراج التقارير | ✔ | `test_all_23_reports_build_and_export`, `test_p5_03_reports_view_filter_export_print` |
| استيراد وتصدير البيانات | ✔ | `test_import_template_preview_correct_commit`, `test_export_then_load_into_empty_database_round_trip` |
| تخصيص الواجهة | ✔ | `test_ui_customisation_validate_save_reset`, `test_p5_04_customise_dashboard_colours_and_menu` |
| عزل وضع العرض التجريبي | ✔ | `test_demo_mode_isolated_from_real_data`, `test_p5_05_demo_mode_is_flagged_and_isolated` |
| النسخ الاحتياطي واستعادة البيانات | ✔ | `test_backup_then_restore_recovers_database_and_files`, `test_corrupted_backup_is_refused` |
| عدم وجود أخطاء حرجة في المسارات الأساسية | ✔ | كل اختبارات الواجهة (33/33) |

## اختبارات الخادم الخلفي
| النتيجة | الاختبار |
|---|---|
| ✔ | `tests/test_audit.py::test_core_actions_are_audited_without_secrets` |
| ✔ | `tests/test_audit.py::test_audit_api_filters_and_pagination` |
| ✔ | `tests/test_auth.py::test_login_sets_secure_cookies_and_returns_profile` |
| ✔ | `tests/test_auth.py::test_password_hash_is_argon2id` |
| ✔ | `tests/test_auth.py::test_session_token_not_stored_in_clear` |
| ✔ | `tests/test_auth.py::test_wrong_password_and_unknown_user_get_same_generic_message` |
| ✔ | `tests/test_auth.py::test_must_change_password_blocks_other_endpoints` |
| ✔ | `tests/test_auth.py::test_change_password_policy_and_wrong_current` |
| ✔ | `tests/test_auth.py::test_lockout_after_repeated_failures_then_admin_unlock` |
| ✔ | `tests/test_auth.py::test_unknown_username_is_also_throttled` |
| ✔ | `tests/test_auth.py::test_csrf_required_for_state_changing_requests` |
| ✔ | `tests/test_auth.py::test_logout_revokes_session` |
| ✔ | `tests/test_auth.py::test_idle_session_expires` |
| ✔ | `tests/test_auth.py::test_absolute_session_expiry` |
| ✔ | `tests/test_auth.py::test_password_change_revokes_other_sessions` |
| ✔ | `tests/test_auth.py::test_deactivated_user_cannot_login_and_loses_session` |
| ✔ | `tests/test_bootstrap.py::test_bootstrap_is_idempotent` |
| ✔ | `tests/test_bootstrap.py::test_demo_seed_and_remove_never_touch_real_users` |
| ✔ | `tests/test_concurrency.py::test_parallel_creation_gives_unique_reference_numbers` |
| ✔ | `tests/test_concurrency.py::test_simultaneous_edits_of_the_same_section_one_wins_the_other_gets_a_conflict` |
| ✔ | `tests/test_concurrency.py::test_parallel_assignment_numbers_are_unique` |
| ✔ | `tests/test_database_integrity.py::test_every_constraint_declared_in_the_models_exists_in_the_database` |
| ✔ | `tests/test_database_integrity.py::test_direct_sql_violations_are_refused` |
| ✔ | `tests/test_database_integrity.py::test_production_refuses_example_secrets_and_insecure_cookies` |
| ✔ | `tests/test_evaluation.py::test_default_criteria_seeded_with_equal_weights` |
| ✔ | `tests/test_evaluation.py::test_weighted_result_and_coverage` |
| ✔ | `tests/test_evaluation.py::test_evaluation_draft_approve_and_read_only` |
| ✔ | `tests/test_evaluation.py::test_criteria_changes_create_versions_and_keep_old_results` |
| ✔ | `tests/test_evaluation.py::test_evaluation_permissions` |
| ✔ | `tests/test_evaluation.py::test_review_date_notifications_and_list` |
| ✔ | `tests/test_evaluation.py::test_gaps_opportunities_and_recommendation` |
| ✔ | `tests/test_insights.py::test_dashboard_real_counts_filters_and_no_fake_values` |
| ✔ | `tests/test_insights.py::test_dashboard_scope_for_assigned_user` |
| ✔ | `tests/test_insights.py::test_kpis_computed_with_numerator_denominator_and_period_records` |
| ✔ | `tests/test_insights.py::test_kpi_permissions` |
| ✔ | `tests/test_insights.py::test_all_23_reports_build_and_export` |
| ✔ | `tests/test_insights.py::test_scenario_card_report_requires_scenario_and_visibility` |
| ✔ | `tests/test_insights.py::test_report_permissions` |
| ✔ | `tests/test_insights.py::test_report_values_match_kpis` |
| ✔ | `tests/test_insights.py::test_import_template_preview_correct_commit` |
| ✔ | `tests/test_insights.py::test_import_keeps_old_reference_and_counter_skips_it` |
| ✔ | `tests/test_insights.py::test_import_csv_bad_files_and_permission` |
| ✔ | `tests/test_insights.py::test_full_export_keeps_ids_and_relations_without_secrets` |
| ✔ | `tests/test_insights.py::test_ui_customisation_validate_save_reset` |
| ✔ | `tests/test_insights.py::test_logo_upload_type_check` |
| ✔ | `tests/test_insights.py::test_demo_mode_isolated_from_real_data` |
| ✔ | `tests/test_insights.py::test_report_catalog_complete` |
| ✔ | `tests/test_migration.py::test_export_then_load_into_empty_database_round_trip` |
| ✔ | `tests/test_rbac.py::test_unauthenticated_requests_are_rejected` (8 حالة، مسار لكل حالة) |
| ✔ | `tests/test_rbac.py::test_public_endpoints` |
| ✔ | `tests/test_rbac.py::test_viewer_is_read_only` |
| ✔ | `tests/test_rbac.py::test_section_head_can_view_but_not_manage_users` |
| ✔ | `tests/test_rbac.py::test_operational_roles_cannot_reach_admin_functions` (3 حالة، مسار لكل حالة) |
| ✔ | `tests/test_rbac.py::test_role_permission_changes_apply_server_side` |
| ✔ | `tests/test_rbac.py::test_admin_role_permissions_are_locked` |
| ✔ | `tests/test_rbac.py::test_unknown_permission_rejected` |
| ✔ | `tests/test_rbac.py::test_notifications_are_private` |
| ✔ | `tests/test_scenarios.py::test_reference_numbers_are_sequential` |
| ✔ | `tests/test_scenarios.py::test_system_reference_options_seeded` |
| ✔ | `tests/test_scenarios.py::test_card_and_tab_saves_are_independent` |
| ✔ | `tests/test_scenarios.py::test_version_conflict` |
| ✔ | `tests/test_scenarios.py::test_validation_rules` |
| ✔ | `tests/test_scenarios.py::test_section_permissions` |
| ✔ | `tests/test_scenarios.py::test_archive_and_restore` |
| ✔ | `tests/test_scenarios.py::test_search_and_filters` |
| ✔ | `tests/test_scenarios.py::test_reference_deactivation_keeps_history` |
| ✔ | `tests/test_scenarios.py::test_reference_management_requires_permission` |
| ✔ | `tests/test_scenarios.py::test_departments_hierarchy` |
| ✔ | `tests/test_scenarios.py::test_usage_records_and_summary` |
| ✔ | `tests/test_scenarios.py::test_impact_records` |
| ✔ | `tests/test_scenarios.py::test_attachment_upload_and_download` |
| ✔ | `tests/test_scenarios.py::test_attachment_rejections` |
| ✔ | `tests/test_scenarios.py::test_attachment_permissions` |
| ✔ | `tests/test_scenarios.py::test_demo_scenarios_seed_and_remove` |
| ✔ | `tests/test_security_matrix.py::test_route_inventory_is_large` |
| ✔ | `tests/test_security_matrix.py::test_every_private_route_needs_a_session` (113 حالة، مسار لكل حالة) |
| ✔ | `tests/test_security_matrix.py::test_public_routes_answer_without_session` |
| ✔ | `tests/test_security_matrix.py::test_writes_need_the_csrf_token` |
| ✔ | `tests/test_security_matrix.py::test_viewer_cannot_change_anything` |
| ✔ | `tests/test_security_matrix.py::test_viewer_cannot_read_administration` |
| ✔ | `tests/test_security_matrix.py::test_viewer_cannot_change_a_real_scenario` |
| ✔ | `tests/test_users.py::test_create_and_get_user` |
| ✔ | `tests/test_users.py::test_username_is_normalised_and_unique` |
| ✔ | `tests/test_users.py::test_validation_errors` |
| ✔ | `tests/test_users.py::test_search_filter_and_pagination` |
| ✔ | `tests/test_users.py::test_update_with_optimistic_locking` |
| ✔ | `tests/test_users.py::test_role_only_change_bumps_version` |
| ✔ | `tests/test_users.py::test_archive_and_restore` |
| ✔ | `tests/test_users.py::test_cannot_archive_or_disable_self_or_last_admin` |
| ✔ | `tests/test_users.py::test_admin_reset_password_forces_change_and_ends_sessions` |
| ✔ | `tests/test_users.py::test_data_persists_across_engine_restart` |
| ✔ | `tests/test_workflow.py::test_assignment_numbers_visibility_and_section_scope` |
| ✔ | `tests/test_workflow.py::test_assignee_must_hold_section_permission` |
| ✔ | `tests/test_workflow.py::test_full_workflow_submit_return_approve_reopen` |
| ✔ | `tests/test_workflow.py::test_stale_version_rejected_for_transition` |
| ✔ | `tests/test_workflow.py::test_completeness_formula_and_flags` |
| ✔ | `tests/test_workflow.py::test_verification_cleared_by_edit` |
| ✔ | `tests/test_workflow.py::test_review_comments` |
| ✔ | `tests/test_workflow.py::test_assignment_update_cancel_and_team` |
| ✔ | `tests/test_workflow.py::test_due_and_overdue_notifications` |
| ✔ | `tests/test_workflow.py::test_review_queue` |

## اختبارات الواجهة
| النتيجة | الاختبار |
|---|---|
| ✔ | `tests/e2e/test_ui.py::test_01_login_page_is_arabic_rtl` |
| ✔ | `tests/e2e/test_ui.py::test_02_wrong_password_shows_generic_error` |
| ✔ | `tests/e2e/test_ui.py::test_03_first_login_forces_password_change` |
| ✔ | `tests/e2e/test_ui.py::test_04_dashboard_shows_live_figures_without_fake_values` |
| ✔ | `tests/e2e/test_ui.py::test_05_admin_creates_user_through_ui` |
| ✔ | `tests/e2e/test_ui.py::test_06_edit_user_and_concurrent_edit_conflict` |
| ✔ | `tests/e2e/test_ui.py::test_07_viewer_sees_only_permitted_menu_and_is_blocked_server_side` |
| ✔ | `tests/e2e/test_ui.py::test_08_notification_for_new_user` |
| ✔ | `tests/e2e/test_ui.py::test_09_all_modules_delivered_no_placeholders` |
| ✔ | `tests/e2e/test_ui.py::test_10_role_permissions_editor_and_audit_log` |
| ✔ | `tests/e2e/test_ui.py::test_11_sidebar_collapse_and_mobile_menu` |
| ✔ | `tests/e2e/test_ui.py::test_12_logout_ends_session` |
| ✔ | `tests/e2e/test_ui_phase2.py::test_p2_01_create_scenario_and_save_tabs` |
| ✔ | `tests/e2e/test_ui_phase2.py::test_p2_02_usage_record_and_validation` |
| ✔ | `tests/e2e/test_ui_phase2.py::test_p2_03_attachment_upload_and_library` |
| ✔ | `tests/e2e/test_ui_phase2.py::test_p2_04_search_and_reference_data` |
| ✔ | `tests/e2e/test_ui_phase2.py::test_p2_05_viewer_card_is_read_only` |
| ✔ | `tests/e2e/test_ui_phase2.py::test_p2_06_archive_and_restore` |
| ✔ | `tests/e2e/test_ui_phase3.py::test_p3_01_manager_assigns_sections` |
| ✔ | `tests/e2e/test_ui_phase3.py::test_p3_02_employee_fills_assigned_section_and_submits` |
| ✔ | `tests/e2e/test_ui_phase3.py::test_p3_03_return_then_approve` |
| ✔ | `tests/e2e/test_ui_phase4.py::test_p4_01_criteria_new_version` |
| ✔ | `tests/e2e/test_ui_phase4.py::test_p4_02_evaluate_and_approve` |
| ✔ | `tests/e2e/test_ui_phase4.py::test_p4_03_gaps_opportunities_recommendation` |
| ✔ | `tests/e2e/test_ui_phase4.py::test_p4_04_viewer_read_only` |
| ✔ | `tests/e2e/test_ui_phase5.py::test_p5_01_dashboard_live_cards_charts_filters` |
| ✔ | `tests/e2e/test_ui_phase5.py::test_p5_02_kpis_card_edit_and_period_record` |
| ✔ | `tests/e2e/test_ui_phase5.py::test_p5_03_reports_view_filter_export_print` |
| ✔ | `tests/e2e/test_ui_phase5.py::test_p5_04_customise_dashboard_colours_and_menu` |
| ✔ | `tests/e2e/test_ui_phase5.py::test_p5_05_demo_mode_is_flagged_and_isolated` |
| ✔ | `tests/e2e/test_ui_phase5.py::test_p5_06_import_preview_fix_commit` |
| ✔ | `tests/e2e/test_ui_phase5.py::test_p5_07_full_export_zip` |
| ✔ | `tests/e2e/test_ui_phase5.py::test_p5_08_viewer_cannot_customise` |

## اختبارات التشغيل
| النتيجة | الاختبار | ما يفعله |
|---|---|---|
| ✔ | `tests/ops/test_backup_restore.py::test_backup_then_restore_recovers_database_and_files` | ينشئ بيانات ومرفقا وشعارا، ينفذ `backup.sh`، ثم يحاكي فقدا (بيانات جديدة، أرشفة سيناريو، حذف الملفات والشعار)، ينفذ `restore.sh`، ويتحقق من رجوع البيانات والملفات كما كانت |
| ✔ | `tests/ops/test_backup_restore.py::test_corrupted_backup_is_refused` | يضيف بايتات إلى ملف في نسخة احتياطية فترفض الاستعادة (عدم تطابق البصمة) قبل لمس البيانات |
| ✔ | `tests/ops/test_backup_restore.py::test_data_survives_full_restart` | `docker compose down` ثم `up` والبيانات باقية |
| ✔ | `tests/ops/test_backup_restore.py::test_automatic_backup_service_script` | يشغل `backup-loop.sh --once` في حاوية postgres:16-alpine كما في ملف الإنتاج وينتج نسخة سليمة |
| ✔ | `tests/ops/test_backup_restore.py::test_production_configuration_is_valid` | `docker compose config` لملفي الإنتاج و`nginx -t` لإعداد HTTPS بشهادة ذاتية مؤقتة |
| ✔ | `tests/ops/test_backup_restore.py::test_database_port_not_published` | لا منفذ منشور لقاعدة البيانات، وNginx مربوط بـ 127.0.0.1 محليا |

## فحوص التشغيل اليدوية (المرحلة السادسة)
| النتيجة | الفحص |
|---|---|
| ✔ | `alembic check` لا يجد فروقات بين النماذج وقاعدة البيانات (لا ترحيل جديد في 1.0.0) |
| ✔ | بناء صورة الخادم `mihwar-backend:1.0.0` وتشغيل الحاويات حتى حالة healthy (ضمن اختبارات الواجهة والتشغيل) |
| ✔ | `load-export` داخل صورة الخادم على PostgreSQL جديدة: 838 صفا في 46 جدولا، 20 سيناريو و7 مستخدمين، 8 مراجع مؤجلة |
| ✔ | أمر ضبط صلاحيات `storage` في دليل النشر (`chown` داخل الصورة) |
| ✔ | ثبات اختبارات التزامن: ثلاث مرات متتالية ناجحة |

## أخطاء اكتشفت وعولجت في هذه المرحلة
- **إنشاء متزامن لأول رقم في السنة**: عند إنشاء 8 سيناريوهات في اللحظة نفسها بعداد سنة غير موجود فشل 6 منها بخطأ خادم (`UniqueViolation` على `reference_counters`). أصبح العداد ينشأ داخل نقطة حفظ ويعاد قراءة صف الفائز (`services/counters.py`)، ويشمل ذلك أرقام التكليفات والتقييمات. اكتشفه `test_parallel_creation_gives_unique_reference_numbers`.
- **الترحيل**: تحديث المراجع المؤجلة كان يغير `updated_at` فلا يتطابق التصدير الثاني مع الأول؛ أصلح.
- **صفحة "قيد التطوير"**: أزيلت آليتها بعد اكتمال الوحدات حتى لا يبقى في الواجهة مكون غير مرتبط بوظيفة.

## ما لم يختبر
- ملفا `backup_mihwar.bat` و`restore_mihwar.bat` على Windows فعلي (السكربتات المكافئة لـ Linux مختبرة آليا).
- النشر على خادم ونطاق حقيقيين وإصدار شهادة Let's Encrypt (لم ينفذ النشر الخارجي حسب التعليمات؛ اختبرت الإعدادات فقط).
- الترحيل إلى قاعدة Oracle فعلية.
- ملف PDF الناتج من نافذة الطباعة.

## المشكلات المتبقية
لا توجد أخطاء حرجة معروفة. راجع `docs/KNOWN_ISSUES.md`.
