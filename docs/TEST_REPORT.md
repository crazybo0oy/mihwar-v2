# تقرير الاختبارات – المرحلة الخامسة (الإصدار 0.5.0)

- تاريخ التنفيذ: 16 ديسمبر 2026.
- البيئة: حاوية Linux (Ubuntu 24.04)، Python 3.13 للاختبارات المحلية، PostgreSQL 16، Docker Engine 29، Chromium (Playwright 1.63).
- جميع النتائج أدناه من تنفيذ فعلي. لا يذكر هنا أي اختبار لم ينفذ.

## الملخص
| المجموعة | المنفذة | الناجحة | الفاشلة |
|---|---|---|---|
| اختبارات الخادم الخلفي (Pytest على PostgreSQL حقيقية) | 96 | 96 | 0 |
| اختبارات الواجهة ومسارات الاستخدام (Playwright على النظام كاملا داخل Docker) | 33 | 33 | 0 |
| فحوص يدوية بالأوامر | 5 | 5 | 0 |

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
| ✔ | `tests/test_rbac.py::test_unauthenticated_requests_are_rejected[/api/users]` |
| ✔ | `tests/test_rbac.py::test_unauthenticated_requests_are_rejected[/api/roles]` |
| ✔ | `tests/test_rbac.py::test_unauthenticated_requests_are_rejected[/api/permissions]` |
| ✔ | `tests/test_rbac.py::test_unauthenticated_requests_are_rejected[/api/audit-logs]` |
| ✔ | `tests/test_rbac.py::test_unauthenticated_requests_are_rejected[/api/system/status]` |
| ✔ | `tests/test_rbac.py::test_unauthenticated_requests_are_rejected[/api/notifications]` |
| ✔ | `tests/test_rbac.py::test_unauthenticated_requests_are_rejected[/api/departments]` |
| ✔ | `tests/test_rbac.py::test_unauthenticated_requests_are_rejected[/api/auth/me]` |
| ✔ | `tests/test_rbac.py::test_public_endpoints` |
| ✔ | `tests/test_rbac.py::test_viewer_is_read_only` |
| ✔ | `tests/test_rbac.py::test_section_head_can_view_but_not_manage_users` |
| ✔ | `tests/test_rbac.py::test_operational_roles_cannot_reach_admin_functions[programmer]` |
| ✔ | `tests/test_rbac.py::test_operational_roles_cannot_reach_admin_functions[employee]` |
| ✔ | `tests/test_rbac.py::test_operational_roles_cannot_reach_admin_functions[reviewer]` |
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
| ✔ | `test_ui.py::test_01_login_page_is_arabic_rtl` |
| ✔ | `test_ui.py::test_02_wrong_password_shows_generic_error` |
| ✔ | `test_ui.py::test_03_first_login_forces_password_change` |
| ✔ | `test_ui.py::test_04_dashboard_shows_live_figures_without_fake_values` |
| ✔ | `test_ui.py::test_05_admin_creates_user_through_ui` |
| ✔ | `test_ui.py::test_06_edit_user_and_concurrent_edit_conflict` |
| ✔ | `test_ui.py::test_07_viewer_sees_only_permitted_menu_and_is_blocked_server_side` |
| ✔ | `test_ui.py::test_08_notification_for_new_user` |
| ✔ | `test_ui.py::test_09_all_modules_delivered_no_placeholders` |
| ✔ | `test_ui.py::test_10_role_permissions_editor_and_audit_log` |
| ✔ | `test_ui.py::test_11_sidebar_collapse_and_mobile_menu` |
| ✔ | `test_ui.py::test_12_logout_ends_session` |
| ✔ | `test_ui_phase2.py::test_p2_01_create_scenario_and_save_tabs` |
| ✔ | `test_ui_phase2.py::test_p2_02_usage_record_and_validation` |
| ✔ | `test_ui_phase2.py::test_p2_03_attachment_upload_and_library` |
| ✔ | `test_ui_phase2.py::test_p2_04_search_and_reference_data` |
| ✔ | `test_ui_phase2.py::test_p2_05_viewer_card_is_read_only` |
| ✔ | `test_ui_phase2.py::test_p2_06_archive_and_restore` |
| ✔ | `test_ui_phase3.py::test_p3_01_manager_assigns_sections` |
| ✔ | `test_ui_phase3.py::test_p3_02_employee_fills_assigned_section_and_submits` |
| ✔ | `test_ui_phase3.py::test_p3_03_return_then_approve` |
| ✔ | `test_ui_phase4.py::test_p4_01_criteria_new_version` |
| ✔ | `test_ui_phase4.py::test_p4_02_evaluate_and_approve` |
| ✔ | `test_ui_phase4.py::test_p4_03_gaps_opportunities_recommendation` |
| ✔ | `test_ui_phase4.py::test_p4_04_viewer_read_only` |
| ✔ | `test_ui_phase5.py::test_p5_01_dashboard_live_cards_charts_filters` |
| ✔ | `test_ui_phase5.py::test_p5_02_kpis_card_edit_and_period_record` |
| ✔ | `test_ui_phase5.py::test_p5_03_reports_view_filter_export_print` |
| ✔ | `test_ui_phase5.py::test_p5_04_customise_dashboard_colours_and_menu` |
| ✔ | `test_ui_phase5.py::test_p5_05_demo_mode_is_flagged_and_isolated` |
| ✔ | `test_ui_phase5.py::test_p5_06_import_preview_fix_commit` |
| ✔ | `test_ui_phase5.py::test_p5_07_full_export_zip` |
| ✔ | `test_ui_phase5.py::test_p5_08_viewer_cannot_customise` |

## ما تغطيه اختبارات المرحلة الخامسة
- الخادم: أرقام لوحة المعلومات من البيانات الفعلية وتأثير الفلاتر، وعرض "غير متوفر" بدل الصفر عند غياب البيانات، ونطاق المستخدم المكلف؛ المؤشرات الأربعة عشر بالبسط والمقام (ومقام "من أجاب عن السؤال" للمؤشرات المنطقية)، ورفض تعديل النتيجة أو البسط يدويا، وحفظ قياس فترة ورفض فترة مستقبلية، وصلاحيات المؤشرات؛ بناء التقارير الثلاثة والعشرين جميعها، وتصدير Excel من اليمين لليسار مع تاريخ الاستخراج والفلاتر، وCSV بترميز UTF-8 مع BOM، وتسجيل التصدير، وصلاحيات التقارير، وتطابق التقرير مع المؤشر؛ الاستيراد (القالب، المعاينة دون كتابة، الأخطاء، التكرار في القاعدة وداخل الملف، التصحيح، الاستبعاد، تنزيل الأخطاء، التأكيد، إغلاق العملية، CSV، رفض الملفات غير الصالحة، الصلاحيات، والمحافظة على الرقم المرجعي السابق مع تخطي العداد له)؛ التصدير الكامل بالمعرفات والعلاقات ودون أسرار؛ تخصيص الواجهة (الحفظ، التعارض، رفض الألوان والخطوط غير الصالحة ومحاولات حقن CSS، الاستعادة)، والشعار (رفض SVG)؛ عزل وضع العرض التجريبي عن المؤشرات والتقارير والسجل وتسجيله في التدقيق.
- الواجهة: البطاقات والرسوم والفلاتر في اللوحة، تعديل بطاقة المؤشر وحفظ القياس وسجله، عرض التقارير وتصفيتها وتنزيل Excel وCSV والطباعة وتقرير البطاقة، إخفاء البطاقات وإعادة تسميتها وترتيبها ونوع الرسم وأسماء القوائم ولون القائمة الجانبية ثم الاستعادة، وضع العرض التجريبي وتنبيهاته وعدم تأثيره على المؤشرات، الاستيراد بالمعاينة والتصحيح والتأكيد، التصدير الكامل، ومنع مستخدم الاطلاع من الإعدادات في الخادم.

## فحوص التشغيل اليدوية (المرحلة الخامسة)
| النتيجة | الفحص |
|---|---|
| ✔ | ترحيل Alembic `0005` صعودا ونزولا ثم صعودا، و`alembic check` لا يجد فروقات |
| ✔ | بناء صورة الخادم `mihwar-backend:0.5.0` وتشغيل الحاويات الثلاث حتى حالة healthy |
| ✔ | البيانات التجريبية تظهر في اللوحة والمؤشرات والتقارير والإعدادات دون أخطاء في وحدة التحكم (لقطات الشاشة 31–37) |
| ✔ | أسماء الجداول والأعمدة الجديدة ≤ 30 حرفا |
| ✔ | إعادة التوجيه من `/` تبقى على المنفذ نفسه (`absolute_redirect off`) بعد اكتشاف توجيه خاطئ إلى المنفذ 8080 عند التشغيل على منفذ آخر |

## أخطاء اكتشفت وعولجت في هذه المرحلة
- صفحة بطيئة كانت قد تكتب فوق صفحة أخرى إذا تنقل المستخدم قبل اكتمال تحميلها: أصبح كل تنقل يرسم في حاوية جديدة.
- إعادة توجيه `/` كانت تستخدم المنفذ الداخلي 8080 عند تشغيل النظام على منفذ آخر.
- مؤشر "متوسط مدة استكمال البطاقة" كان يحتسب من تاريخ إنشاء السيناريو التاريخي؛ أصبح من تاريخ إنشاء البطاقة في النظام.

## ما لم يختبر في هذه المرحلة
- ترقية الإصدار 0.5.0 على Windows 11 فعليا.
- الطباعة إلى PDF فعليا (اختبر استدعاء الطباعة وتنسيق الطباعة، ولم يفحص ملف PDF الناتج).
- النشر على خادم Linux VPS مع HTTPS والنسخ الاحتياطي: المرحلة السادسة.

## المشكلات المتبقية
لا توجد أخطاء حرجة معروفة. راجع `docs/KNOWN_ISSUES.md`.
