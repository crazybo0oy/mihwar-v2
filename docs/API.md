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
