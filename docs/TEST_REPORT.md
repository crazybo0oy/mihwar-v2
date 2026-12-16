# تقرير الاختبارات – المرحلة الثانية (الإصدار 0.2.0)

- تاريخ التنفيذ: 16 ديسمبر 2026.
- البيئة: حاوية Linux (Ubuntu 24.04)، Python 3.13 للاختبارات المحلية، PostgreSQL 16، Docker Engine 29، Chromium (Playwright 1.63).
- جميع النتائج أدناه من تنفيذ فعلي. لا يذكر هنا أي اختبار لم ينفذ.

## الملخص
| المجموعة | المنفذة | الناجحة | الفاشلة |
|---|---|---|---|
| اختبارات الخادم الخلفي (Pytest على PostgreSQL حقيقية) | 63 | 63 | 0 |
| اختبارات الواجهة ومسارات الاستخدام (Playwright على النظام كاملا داخل Docker) | 18 | 18 | 0 |
| فحوص يدوية بالأوامر | 4 | 4 | 0 |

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

## اختبارات الواجهة (Playwright)
تشغل عبر `database/scripts/run_e2e.sh test_ui.py test_ui_phase2.py` على بيئة Docker مؤقتة بقاعدة بيانات جديدة ومجلد مرفقات مؤقت.

| النتيجة | الملف | الاختبار |
|---|---|---|
| ✔ | `test_ui.py` | `test_01_login_page_is_arabic_rtl` |
| ✔ | `test_ui.py` | `test_02_wrong_password_shows_generic_error` |
| ✔ | `test_ui.py` | `test_03_first_login_forces_password_change` |
| ✔ | `test_ui.py` | `test_04_dashboard_shows_live_status_and_chart` |
| ✔ | `test_ui.py` | `test_05_admin_creates_user_through_ui` |
| ✔ | `test_ui.py` | `test_06_edit_user_and_concurrent_edit_conflict` |
| ✔ | `test_ui.py` | `test_07_viewer_sees_only_permitted_menu_and_is_blocked_server_side` |
| ✔ | `test_ui.py` | `test_08_notification_for_new_user` |
| ✔ | `test_ui.py` | `test_09_placeholder_modules_are_explicit` |
| ✔ | `test_ui.py` | `test_10_role_permissions_editor_and_audit_log` |
| ✔ | `test_ui.py` | `test_11_sidebar_collapse_and_mobile_menu` |
| ✔ | `test_ui.py` | `test_12_logout_ends_session` |
| ✔ | `test_ui_phase2.py` | `test_p2_01_create_scenario_and_save_tabs` |
| ✔ | `test_ui_phase2.py` | `test_p2_02_usage_record_and_validation` |
| ✔ | `test_ui_phase2.py` | `test_p2_03_attachment_upload_and_library` |
| ✔ | `test_ui_phase2.py` | `test_p2_04_search_and_reference_data` |
| ✔ | `test_ui_phase2.py` | `test_p2_05_viewer_card_is_read_only` |
| ✔ | `test_ui_phase2.py` | `test_p2_06_archive_and_restore` |

## فحوص التشغيل اليدوية (المرحلة الثانية)
| النتيجة | الفحص |
|---|---|
| ✔ | ترحيل Alembic `0002` صعودا ونزولا ثم صعودا، و`alembic check` لا يجد فروقات |
| ✔ | بناء صورة الخادم `mihwar-backend:0.2.0` وتشغيل الحاويات الثلاث حتى حالة healthy |
| ✔ | `python -m app.cli seed-demo` داخل الحاوية ينشئ 20 سيناريو تجريبيا، والشاشات تعرضها دون أخطاء في وحدة التحكم (لقطات الشاشة 08–16) |
| ✔ | أسماء الجداول والأعمدة الجديدة ≤ 30 حرفا |

## ما لم يختبر في هذه المرحلة
- تشغيل الإصدار 0.2.0 على Windows 11 فعليا: المرحلة الأولى تعمل على جهاز المستخدم، ويلزم التحقق من الترقية (انظر دليل التثبيت، قسم الترقية).
- رفع ملفات بالحجم الأقصى (20 ميجابايت) عبر Nginx: اختبر الحد في الخادم بحد 1 ميجابايت داخل الاختبارات، ولم يختبر ملف 20 ميجابايت فعلي.
- النشر على خادم Linux VPS مع HTTPS والنسخ الاحتياطي: المرحلة السادسة.

## المشكلات المتبقية
لا توجد أخطاء حرجة معروفة في مسارات المرحلتين الأولى والثانية. راجع `docs/KNOWN_ISSUES.md`.
