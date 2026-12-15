# تقرير الاختبارات – المرحلة الأولى

- تاريخ التنفيذ: 15 ديسمبر 2026.
- البيئة: حاوية Linux (Ubuntu 24.04)، Python 3.13 للاختبارات المحلية، PostgreSQL 16، Docker Engine 29، Chromium 158 (Playwright 1.63).
- جميع النتائج أدناه من تنفيذ فعلي. لا يذكر هنا أي اختبار لم ينفذ.

## الملخص
| المجموعة | المنفذة | الناجحة | الفاشلة |
|---|---|---|---|
| اختبارات الخادم الخلفي (Pytest على PostgreSQL حقيقية) | 46 | 46 | 0 |
| اختبارات الواجهة ومسارات الاستخدام (Playwright على النظام كاملا داخل Docker) | 12 | 12 | 0 |
| فحوص يدوية بالأوامر (Docker Compose) | 6 | 6 | 0 |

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
تشغل عبر `database/scripts/run_e2e.sh` على بيئة Docker مؤقتة بقاعدة بيانات جديدة.

| النتيجة | الاختبار |
|---|---|
| ✔ | `test_01_login_page_is_arabic_rtl` |
| ✔ | `test_02_wrong_password_shows_generic_error` |
| ✔ | `test_03_first_login_forces_password_change` |
| ✔ | `test_04_dashboard_shows_live_status_and_chart` |
| ✔ | `test_05_admin_creates_user_through_ui` |
| ✔ | `test_06_edit_user_and_concurrent_edit_conflict` |
| ✔ | `test_07_viewer_sees_only_permitted_menu_and_is_blocked_server_side` |
| ✔ | `test_08_notification_for_new_user` |
| ✔ | `test_09_placeholder_modules_are_explicit` |
| ✔ | `test_10_role_permissions_editor_and_audit_log` |
| ✔ | `test_11_sidebar_collapse_and_mobile_menu` |
| ✔ | `test_12_logout_ends_session` |

## فحوص التشغيل اليدوية
| النتيجة | الفحص |
|---|---|
| ✔ | `docker compose up` يبني الصور ويشغل الخدمات الثلاث ويصل الخادم إلى حالة healthy |
| ✔ | الترحيل والتهيئة وإنشاء المدير الأول تنفذ تلقائيا عند بدء الحاوية |
| ✔ | استمرار البيانات: إنشاء مستخدم، ثم `docker compose down` و`up` (دون حذف وحدة التخزين)، ثم الدخول بالمستخدم نفسه بنجاح |
| ✔ | منفذ قاعدة البيانات 5432 غير منشور خارج شبكة Docker، والمنفذ 8080 مربوط بـ 127.0.0.1 فقط |
| ✔ | ترويسات الأمان (CSP، X-Frame-Options، nosniff، Referrer-Policy) تعاد من Nginx، والملفات المخفية مثل `.env` ترفض بـ 403 |
| ✔ | ترحيل Alembic `0001` صعودا ونزولا ثم صعودا، و`alembic check` لا يجد فروقات بين النماذج والقاعدة |

## ما لم يختبر في هذه المرحلة
- تشغيل `start_mihwar.bat` و`stop_mihwar.bat` فعليا على Windows 11: كتبت وراجعت يدويا لكن بيئة التطوير Linux، فلم تنفذ على Windows بعد. يلزم تجربتها على جهاز المستخدم.
- النشر على خادم Linux VPS مع HTTPS: مخطط للمرحلة السادسة.
- النسخ الاحتياطي والاستعادة: مخطط للمرحلة السادسة.

## المشكلات المتبقية
لا توجد أخطاء حرجة معروفة في مسارات المرحلة الأولى. راجع `docs/KNOWN_ISSUES.md` للقيود.
