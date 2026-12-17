# وثيقة التصميم الفني ومخطط البنية التقنية

## البنية العامة

```mermaid
flowchart LR
  U[المتصفح<br/>HTML/CSS/JS RTL] -- HTTP :8080 محليا / HTTPS :443 عند النشر --> N[Nginx<br/>ملفات الواجهة + وكيل عكسي<br/>ترويسات الأمان CSP]
  N -- /api/* --> B[FastAPI + Uvicorn<br/>المصادقة، الصلاحيات، منطق الأعمال]
  B -- SQLAlchemy / psycopg --> D[(PostgreSQL 16<br/>Docker volume دائم)]
  B -- ملفات محمية --> S[(storage/uploads)]
  subgraph شبكة Docker داخلية
    N
    B
    D
  end
```

- المنفذ الوحيد المكشوف هو منفذ Nginx، ومربوط بالعنوان `127.0.0.1` في التشغيل المحلي.
- قاعدة البيانات والخادم الخلفي لا ينشران أي منفذ خارج شبكة Docker الداخلية.
- عند بدء حاوية الخادم الخلفي تنفذ ترحيلات Alembic ثم `python -m app.cli bootstrap` (الصلاحيات، الأدوار، الإعدادات، المدير الأول عند خلو القاعدة).

## طبقات الخادم الخلفي
| الطبقة | المجلد | المسؤولية |
|---|---|---|
| المسارات | `app/api` | تعريف نقاط REST، التحقق من الصلاحية عبر `require_permission`، استدعاء الخدمات |
| المخططات | `app/schemas` | نماذج Pydantic للمدخلات والمخرجات (لا تعاد نماذج ORM مباشرة، ولا تعاد كلمات المرور) |
| الخدمات | `app/services` | قواعد الأعمال، التدقيق، الإشعارات، التهيئة، البيانات التجريبية |
| المستودعات | `app/repositories` | استعلامات القراءة والتصفح |
| الأمان | `app/security` | Argon2id، الجلسات، CSRF، كتالوج الصلاحيات |
| النماذج | `app/models` | جداول SQLAlchemy مع `AuditMixin` |
| النواة | `app/core` | الإعدادات، الاتصال، معالجة الأخطاء |

## المصادقة والجلسات
1. `POST /api/auth/login`: التحقق بـ Argon2id مع توحيد زمن الاستجابة للمستخدم غير الموجود.
2. ينشأ رمز جلسة عشوائي (256 بت) يرسل في Cookie `mihwar_session` من نوع `HttpOnly; SameSite=Strict` (و`Secure` عند HTTPS)، ويخزن في القاعدة HMAC-SHA256 له فقط.
3. يرسل رمز CSRF مرتبط بالجلسة في Cookie `mihwar_csrf` وفي استجابة `/auth/me`، ويجب إعادته في الترويسة `X-CSRF-Token` لكل طلب تعديل.
4. الجلسة تنتهي بعد 30 دقيقة من عدم النشاط (قابلة للضبط) أو 12 ساعة كحد أقصى، وتلغى عند تسجيل الخروج أو تغيير كلمة المرور أو تعطيل الحساب أو أرشفته.
5. تحديد المحاولات: قفل الحساب 15 دقيقة بعد 5 محاولات فاشلة متتالية، وحد لكل عنوان IP، وحد إضافي على مستوى Nginx.

## الصلاحيات
- 36 صلاحية في 15 وحدة (منذ 2.0.0-b1)، وستة أدوار نظامية (انظر `docs/PERMISSIONS_MATRIX.md`).
- تحسب صلاحيات المستخدم مع كل طلب من أدواره، فيسري تعديل صلاحيات الدور فورا.
- لا يمكن تعديل صلاحيات دور مدير النظام، ولا إزالة آخر مدير نظام فعال أو تعطيله أو أرشفته.

## التعديل المتزامن
كل جدول يرث `AuditMixin` يحمل عمود `version` مفعلا كـ `version_id_col`. يرسل العميل رقم الإصدار الذي عدله، فإذا اختلف عن الحالي أعيد الخطأ 409 `version_conflict`. عمليات تسجيل الدخول تحدث بيانات الدخول دون رفع رقم الإصدار حتى لا تبطل نماذج التعديل المفتوحة.

## قابلية الترحيل إلى Oracle
راجع قسم "القرارات الفنية" في `PROJECT_PLAN.md` و`docs/DATA_DICTIONARY.md`. أسماء الجداول والأعمدة والفهارس والقيود الفحصية ≤ 30 حرفا؛ بعض أسماء المفاتيح الأجنبية والقيود الفريدة أطول، فيلزم Oracle 12.2+. التفاصيل وأداة النقل في `docs/ORACLE_MIGRATION.md`.

## الواجهة
- صفحتان: `login.html` و`index.html` (هيكل التطبيق) مع موجه يعتمد على `#/route`.
- `assets/js/api.js` عميل موحد يضيف رمز CSRF ويعيد التوجيه لصفحة الدخول عند انتهاء الجلسة.
- `pages/*.js` وحدة لكل شاشة، و`components/` للمكونات المشتركة.
- كل نص من المستخدم يمر عبر `esc()` قبل إدراجه في HTML، وسياسة CSP تمنع السكربتات المضمنة.

## الوحدات الوظيفية (الإصدار 1.0.0)
| الوحدة | الخدمات | الجداول الرئيسية |
|---|---|---|
| الهوية والصلاحيات والتدقيق | `auth`, `users`, `audit` | users, roles, permissions, user_sessions, audit_logs |
| سجل السيناريوهات وبطاقته (10 تبويبات) | `scenarios`, `attachments`, `reference` | scenarios + جدول لكل قسم، usage/impact records، attachments، reference_data |
| التكليفات ومسار المراجعة | `workflow`, `notifications` | assignments, assignment_sections, workflow_history, review_comments, approvals |
| التقييم وفرص التحسين | `evaluations`, `improvements` | evaluation_criteria(+versions/sets), scenario_evaluations, gaps, improvement_opportunities, recommendations |
| المؤشرات واللوحة والتقارير | `analytics`, `kpis`, `dashboard`, `reports` | kpi_definitions, kpi_period_records, dashboard/demo settings |
| الاستيراد والتصدير والتخصيص | `importer`, `data_export`, `data_load`, `customization` | import_batches, system_settings |

48 جدولا و118 نقطة API. القاموس الكامل في `docs/DATA_DICTIONARY.md` ومخطط العلاقات في `database/schema/ERD.md`.

## مصدر واحد للأرقام
`services/analytics.py` يبني مجموعة بيانات واحدة من قاعدة البيانات تغذي لوحة المعلومات والمؤشرات الأربعة عشر والتقارير الثلاثة والعشرين، فلا تختلف الأرقام بين الشاشات. القيم غير المتوفرة تعرض "غير متوفر" أو "لم يتم القياس" وليس صفرا. المؤشرات المحسوبة لا تعدل يدويا. وضع العرض التجريبي يقرأ من جدول منفصل ولا يمس البيانات الفعلية، وتظهر علامة "عرض تجريبي" طوال تفعيله.

## الترقيم المتزامن
`services/counters.lock_counter` يقفل صف العداد (`SELECT ... FOR UPDATE`) حتى نهاية المعاملة، وعند إنشاء عداد سنة جديدة في اللحظة نفسها من مستخدمين يتراجع الخاسر إلى نقطة حفظ وينتظر صف الفائز. مثبت باختبارات `test_concurrency.py`.

## التشغيل والنشر
```mermaid
flowchart LR
  I((الإنترنت)) -- 80/443 --> W[Nginx<br/>TLS، تحويل HTTP→HTTPS]
  W --> B[FastAPI]
  B --> D[(PostgreSQL)]
  K[خدمة backup<br/>يوميا] --> D
  K --> F[(backups/)]
  B --> S[(storage/)]
```
- محليا: `docker-compose.yml` (Nginx على `127.0.0.1:8080`).
- خارجيا: `docker-compose.yml` + `docker-compose.prod.yml` (انظر `DEPLOYMENT_GUIDE.md`): HTTPS، `COOKIE_SECURE`، رفض بدء التشغيل بأسرار تجريبية، تدوير السجلات، نسخ احتياطي يومي.
- النسخ والاستعادة: `BACKUP_RESTORE.md`.

## الاختبارات
- `backend/tests`: اختبارات الخادم على PostgreSQL حقيقي، منها مصفوفة أمان تمر على كل مسارات API تلقائيا، واختبارات التزامن، وقيود قاعدة البيانات، والنقل الكامل للبيانات.
- `tests/e2e`: اختبارات المتصفح (Playwright) على بيئة Docker مؤقتة.
- `tests/ops`: النسخ والاستعادة وإعادة التشغيل وإعدادات الإنتاج على بيئة Docker مؤقتة.
