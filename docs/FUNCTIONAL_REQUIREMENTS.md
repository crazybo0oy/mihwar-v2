# وثيقة المتطلبات الوظيفية ومصفوفة التتبع – الإصدار 2.0.0

تربط هذه الوثيقة كل متطلب من وثيقة تعليمات التطوير (المرجع: رقم القسم) بمكان تنفيذه وبالاختبار الذي يثبته. أسماء الاختبارات هي أسماء الدوال الفعلية في `backend/tests` و`tests/e2e` و`tests/ops`، ونتائجها في `docs/TEST_REPORT.md`.

> **الإصدار 2.0.0: إدارة دورة حياة السيناريو.** يتحول النظام من "سجل سيناريوهات قائمة" إلى إدارة العمليات الثلاث: (1) طلب التصميم، (2) التطوير مع وثيقة المتطلبات والمخطط القصصي، (3) طلبات التعديل والتحسين، مع لوحة خط الطلبات ومؤشراتها وتقاريرها. المتطلبات FR-28 إلى FR-35 أدناه. المؤشرات الأربعة عشر ولوحة السجل وتقاريره الثلاثة والعشرون تبقى بمنطقها نفسه وتستبعد الطلبات غير المعتمدة للتنفيذ (المراحل new_request وunder_study وrejected وdeferred وcancelled)، وثبات قيمها بعد الترقية مختبر آليا على بيانات العرض (`test_upgrade_from_110_keeps_the_14_kpi_values`).

## 1. المتطلبات الوظيفية

| رقم | المتطلب (القسم) | التنفيذ | الاختبار |
|---|---|---|---|
| FR-01 | القائمة الرئيسية بالوحدات الأربع عشرة (5) | `frontend/assets/js/menu.js` | `test_09_all_modules_delivered_no_placeholders`, `test_11_sidebar_collapse_and_mobile_menu` |
| FR-02 | لوحة المعلومات: 12 بطاقة و10 رسوم و7 فلاتر من بيانات فعلية، تحديث تلقائي (6) | `services/dashboard.py`, `pages/dashboard.js` | `test_dashboard_real_counts_filters_and_no_fake_values`, `test_dashboard_scope_for_assigned_user`, `test_p5_01_dashboard_live_cards_charts_filters` |
| FR-03 | سجل مركزي مع بحث وتصفية وترتيب وأرشفة؛ رقم مرجعي `MIH-SC-YYYY-NNNN` (7) | `api/scenarios.py`, `services/scenarios.py` | `test_reference_numbers_are_sequential`, `test_search_and_filters`, `test_archive_and_restore`, `test_parallel_creation_gives_unique_reference_numbers` |
| FR-04 | بطاقة بعشرة تبويبات في 1.x، وثلاثة عشر في 2.0.0؛ حفظ مستقل لكل تبويب (8–17) | `models/scenario.py`, `pages/scenario.js` | `test_card_and_tab_saves_are_independent`, `test_p2_01_create_scenario_and_save_tabs` |
| FR-05 | قوائم متعددة: أهداف، مهارات، دورات، مشاهد، أجهزة (10–12) | جداول `scenario_objectives` وما يماثلها | `test_p2_01_create_scenario_and_save_tabs` |
| FR-06 | سجلات استخدام شهرية أو لكل جلسة مع إجماليات آلية (13) | `scenario_usage_records`, `usage_summary` | `test_usage_records_and_summary`, `test_p2_02_usage_record_and_validation` |
| FR-07 | الفصل بين المخرجات والنتائج والأثر؛ "غير متوفر" بدل الصفر (14) | `scenario_impact_records` | `test_impact_records`, `test_04_dashboard_shows_live_figures_without_fake_values` |
| FR-08 | تقييم الوضع الراهن: 10 محاور، مقياس خماسي + "لم يتم التقييم" و"لا ينطبق"، أوزان، تغطية، إصدارات تاريخية (15) | `services/evaluations.py`, `docs/EVALUATION_METHOD.md` | `test_weighted_result_and_coverage`, `test_criteria_changes_create_versions_and_keep_old_results`, `test_p4_02_evaluate_and_approve` |
| FR-09 | الفجوات وفرص التحسين والتوصيات النهائية (16) | `services/improvements.py` | `test_gaps_opportunities_and_recommendation`, `test_p4_03_gaps_opportunities_recommendation` |
| FR-10 | المرفقات في مساحة محمية مع التحقق من النوع والحجم والصلاحية (17) | `services/attachments.py` | `test_attachment_upload_and_download`, `test_attachment_rejections`, `test_attachment_permissions` |
| FR-11 | التكليفات مع تخصيص أقسام لكل موظف وصفحة "مهامي" (18) | `services/workflow.py` | `test_assignment_numbers_visibility_and_section_scope`, `test_assignee_must_hold_section_permission`, `test_p3_01_manager_assigns_sections` |
| FR-12 | مسار العمل: إرسال، مراجعة، إعادة، اعتماد، إعادة فتح، مع السجل (19) | `services/workflow.py` | `test_full_workflow_submit_return_approve_reopen`, `test_p3_03_return_then_approve` |
| FR-13 | الأدوار الستة والصلاحيات في الخادم (20) | `security/catalog.py`, `require_permission` | `test_every_private_route_needs_a_session`, `test_viewer_cannot_change_anything`, `test_viewer_cannot_change_a_real_scenario`, `test_operational_roles_cannot_reach_admin_functions` |
| FR-14 | نسب الاكتمال لكل قسم والإجمالية ونسبة التحقق والحقول الناقصة (21) | `services/completeness.py` | `test_completeness_formula_and_flags`, `test_verification_cleared_by_edit` |
| FR-15 | 14 مؤشر أداء محسوبة آليا مع البسط والمقام والفترة (22)؛ 20 مع مؤشرات العمليات في 2.0.0 | `services/kpis.py` | `test_kpis_computed_with_numerator_denominator_and_period_records`, `test_report_values_match_kpis` |
| FR-16 | 23 تقريرا مع تصفية وExcel وCSV وطباعة PDF، تاريخ الاستخراج والفلاتر (23)؛ 29 في 2.0.0 | `services/reports.py` | `test_all_23_reports_build_and_export`, `test_report_catalog_complete`, `test_p5_03_reports_view_filter_export_print` |
| FR-17 | تخصيص الواجهة دون تعديل الشفرة، واستعادة الافتراضي (24) | `services/customization.py` | `test_ui_customisation_validate_save_reset`, `test_logo_upload_type_check`, `test_p5_04_customise_dashboard_colours_and_menu` |
| FR-18 | وضع العرض التجريبي معزول مع تنبيه ظاهر (24) | جدول مستقل `demo_dashboard_settings` | `test_demo_mode_isolated_from_real_data`, `test_p5_05_demo_mode_is_flagged_and_isolated` |
| FR-19 | إدارة البيانات المرجعية؛ التعطيل لا يغير السجلات التاريخية (25) | `api/reference.py` | `test_reference_deactivation_keeps_history`, `test_departments_hierarchy`, `test_p2_04_search_and_reference_data` |
| FR-20 | سجل التدقيق دون أسرار (28) | `services/audit.py` | `test_core_actions_are_audited_without_secrets`, `test_audit_api_filters_and_pagination` |
| FR-21 | الإشعارات الداخلية وتحديدها كمقروءة (29) | `services/notifications.py` | `test_due_and_overdue_notifications`, `test_notifications_are_private`, `test_08_notification_for_new_user` |
| FR-22 | الاستيراد من Excel/CSV مع معاينة وتصحيح وكشف التكرار (30) | `services/importer.py` | `test_import_template_preview_correct_commit`, `test_import_csv_bad_files_and_permission`, `test_p5_06_import_preview_fix_commit` |
| FR-23 | تصدير كامل يحافظ على المعرفات والعلاقات وقابل للترحيل (30) | `services/data_export.py`, `services/data_load.py` | `test_full_export_keeps_ids_and_relations_without_secrets`, `test_export_then_load_into_empty_database_round_trip` |
| FR-24 | بيانات تجريبية مميزة مع أمر إنشاء وأمر إزالة (35) | `services/demo.py` | `test_demo_seed_and_remove_never_touch_real_users`, `test_demo_scenarios_seed_and_remove` |
| FR-25 | تشغيل محلي على Windows 11 بملفي start/stop (36) | `start_mihwar.bat`, `stop_mihwar.bat` | مجرب على جهاز المستخدم (Surface) منذ المرحلة الأولى |
| FR-26 | النسخ الاحتياطي والاستعادة (27، 37) | `deployment/linux/*`, `deployment/windows/*` | `test_backup_then_restore_recovers_database_and_files`, `test_corrupted_backup_is_refused`, `test_automatic_backup_service_script` |
| FR-27 | النشر الخارجي: HTTPS، منفذ القاعدة غير مكشوف، متغيرات البيئة، السجلات، التحديث (37) | `docker-compose.prod.yml`, `deployment/nginx/production.conf` | `test_production_configuration_is_valid`, `test_database_port_not_published`, `test_production_refuses_example_secrets_and_insecure_cookies` |
| FR-28 | العملية 1 – طلب التصميم: الجهة الطالبة إلزامية، تبويب الطلب والدراسة، المراحل والقرار والأولوية، فصل المهام off/warn/enforce (b1) | `services/lifecycle.py`، ترحيل `0007` | `test_full_request_flow_with_study_tab_and_audit`, `test_defer_resume_reject_and_list_filters`, `test_separation_of_duties_warn_is_default_and_needs_written_reason`, `test_separation_of_duties_enforce_blocks_registrar_and_study_author`, `test_migration_0007_backfills_existing_scenarios_and_downgrades` |
| FR-29 | العملية 2 – الاجتماعات المقفلة بمحضر موقع، الخطة بالمراحل واختبارها، القبول والتسليم وسجل الإصدارات (b2) | `services/development.py`، ترحيل `0008` | `test_full_development_flow_to_in_service`, `test_meetings_lock_when_closed_and_corrections_reference_original`, `test_rejected_acceptance_returns_to_development_and_handover_needs_acceptance`, `test_responsible_programmer_cannot_test_own_phase` |
| FR-30 | وثيقة المتطلبات بإصدارات واعتماد يقفلها، المخطط القصصي، تصدير Word وطباعة PDF (b3) | `services/srs.py`, `services/srs_export.py`، ترحيل `0009` | `test_versions_prefill_approval_and_immutability`, `test_storyboard_images_stable_ids_snapshot_and_auto_draft`, `test_word_export_is_valid_rtl_docx_with_status_and_images` |
| FR-31 | العملية 3 – طلبات التعديل بسيط/جوهري، دراسة الأثر، القرار، الإغلاق بإصدار جديد (b4) | `services/changes.py`، ترحيل `0010` | `test_minor_change_flow_on_inventory_card`, `test_major_change_requires_srs_and_acceptance`, `test_transitions_only_through_actions`, `test_migration_0010_status_mapping_up_and_down` |
| FR-32 | لوحة خط الطلبات: العدد في كل مرحلة، الطلبات بانتظار القرار، المراحل المتأخرة، طلبات التعديل المفتوحة حسب الحالة والحجم، الطلبات حسب الجهة (b5، IMP-15) | `services/pipeline.py` (`dashboard`)، `pages/dashboard.js` | `test_pipeline_dashboard_counts_real_data`, `test_pipeline_respects_visibility_and_permissions` |
| FR-33 | ستة مؤشرات عمليات بالبسط والمقام (b5، IMP-16): `request_decision_days`، `approval_handover_days`، `phases_on_time`، `acceptance_first_pass`، `change_close_minor`، `change_close_major`. التعريفات: المرحلة "منجزة في موعدها" إذا اختبرت بنجاح وتاريخ إنجازها (الفعلي وإلا تاريخ الاختبار) لا يتجاوز نهايتها المخططة، ومقامها المراحل المنجزة أو التي حل موعدها؛ "من المرة الأولى" = أول اجتماع قبول مغلق في السياق (تطوير أول أو طلب تعديل) غير مصحح بسجل بديل | `services/pipeline.py` (`kpi_values`)، `services/kpis.py` | `test_process_kpis_added_to_catalog_and_not_measured_without_data`, `test_process_kpis_computed_from_lifecycle_data`, `test_upgrade_from_110_keeps_the_14_kpi_values` |
| FR-34 | ستة تقارير عمليات بالمحرك نفسه (Excel/CSV/طباعة PDF): سجل طلبات التصميم، تقدم التطوير، القبول والتسليم، سجل طلبات التعديل، الاعتمادات الذاتية، تقرير حالة للجهة الطالبة (b5، IMP-17، IMP-18) | `services/reports_process.py`, `pages/reports.js` | `test_process_reports_catalog_view_and_export`, `test_entity_status_waits_for_entity_on_srs_and_acceptance` |
| FR-35 | إشعارات العمليات مرة واحدة لكل بند: مرحلة متأخرة، طلب ينتظر القرار أكثر من N يوم (إعداد `request_decision_alert_days`، الافتراضي 7)، نتيجة اختبار القبول (b5، جزء من IMP-19) | `services/pipeline.py` (`run_notifications`, `notify_acceptance_result`) | `test_process_notifications_once_and_decision_alert_setting` |

## 2. المتطلبات غير الوظيفية

| رقم | المتطلب | التنفيذ | الاختبار |
|---|---|---|---|
| NFR-01 | Argon2id، جلسات آمنة، CSRF، تحديد المحاولات، إنهاء الجلسات غير النشطة (27) | `security/*` | `test_password_hash_is_argon2id`, `test_csrf_required_for_state_changing_requests`, `test_writes_need_the_csrf_token`, `test_lockout_after_repeated_failures_then_admin_unlock`, `test_idle_session_expires` |
| NFR-02 | حماية من SQL Injection (استعلامات ORM مقيدة) و XSS (`esc()` و CSP) (27) | ORM، `esc()`، `security-headers.conf` | `test_validation_rules`, `test_search_and_filters` |
| NFR-03 | التعديل المتزامن (26) | `version_id_col` → 409 | `test_version_conflict`, `test_simultaneous_edits_of_the_same_section_one_wins_the_other_gets_a_conflict`, `test_06_edit_user_and_concurrent_edit_conflict` |
| NFR-04 | سلامة قاعدة البيانات: مفاتيح وقيود في القاعدة نفسها، حذف منطقي (26) | ترحيلات Alembic | `test_every_constraint_declared_in_the_models_exists_in_the_database`, `test_direct_sql_violations_are_refused` |
| NFR-05 | استمرار البيانات بعد إعادة التشغيل (34) | Docker volume | `test_data_persists_across_engine_restart`, `test_data_survives_full_restart` |
| NFR-06 | Pagination وبحث عربي وإنجليزي وبالرقم المرجعي (31) | `api/scenarios.py`, `repositories/users.py` | `test_search_filter_and_pagination`, `test_search_and_filters` |
| NFR-07 | التوقيت المحلي للإمارات في العرض وUTC في التخزين (31) | `DateTime(timezone=True)` | `test_reference_numbers_are_sequential` |
| NFR-08 | قابلية الترحيل إلى Oracle (3، 26) | انظر `ORACLE_MIGRATION.md` | `test_export_then_load_into_empty_database_round_trip` |

## 3. خارج نطاق الإصدار الحالي (القسم 38)
وكيل الذكاء الاصطناعي، إدارة طلبات التطوير، إدارة المعرفة، التكامل مع الأنظمة المؤسسية، الربط بالبريد الإلكتروني. التصميم يسمح بإضافتها لاحقا (وحدات مستقلة في `app/services` و`app/api`، وصلاحيات تضاف في `security/catalog.py`).
