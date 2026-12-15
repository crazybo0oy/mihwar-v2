# قاموس البيانات – Data Dictionary

> مولد آليا من نماذج SQLAlchemy عبر `database/scripts/gen_docs.py`. لا تعدله يدويا.

الأنواع المستخدمة قابلة للترحيل إلى Oracle: UUID ← RAW(16)/CHAR(36)، VARCHAR ← VARCHAR2، TEXT ← CLOB، BOOLEAN ← NUMBER(1)، TIMESTAMP WITH TIME ZONE ← TIMESTAMP WITH TIME ZONE.

## `audit_logs` – سجل التدقيق الإلكتروني (إلحاق فقط)

| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |
|---|---|---|---|---|---|
| `occurred_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  |  |
| `user_id` | UUID | لا |  | users.id |  |
| `username` | VARCHAR(60) | لا |  |  |  |
| `action` | VARCHAR(50) | نعم |  |  |  |
| `entity_type` | VARCHAR(50) | لا |  |  |  |
| `entity_id` | VARCHAR(64) | لا |  |  |  |
| `entity_label` | VARCHAR(200) | لا |  |  |  |
| `succeeded` | BOOLEAN | نعم |  |  |  |
| `ip_address` | VARCHAR(45) | لا |  |  |  |
| `changes` | TEXT | لا |  |  | القيم المتغيرة بصيغة JSON نصية (دون أسرار) |
| `note` | VARCHAR(500) | لا |  |  |  |
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |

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
| `id` | UUID | نعم | PK |  | المعرف الفريد UUID |
| `created_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ الإنشاء (UTC) |
| `updated_at` | TIMESTAMP WITH TIME ZONE | نعم |  |  | تاريخ آخر تعديل (UTC) |
| `archived_at` | TIMESTAMP WITH TIME ZONE | لا |  |  | تاريخ الأرشفة (حذف منطقي) |
| `version` | INTEGER | نعم |  |  | رقم الإصدار للتحكم في التعديل المتزامن |
| `created_by` | UUID | لا |  | users.id | منشئ السجل |
| `updated_by` | UUID | لا |  | users.id | آخر من عدل السجل |
| `archived_by` | UUID | لا |  | users.id | من قام بالأرشفة |

قيود التفرد المركبة: category, code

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
