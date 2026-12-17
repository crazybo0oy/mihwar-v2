# محور – سجل السيناريوهات الافتراضية (MIHWAR)

> **محور 2.0 يعمل جنبا إلى جنب مع محور 1.x:** اسم مشروع Docker هنا `mihwar2` والعنوان `http://localhost:8081`، فلا يلمس قاعدة بيانات النسخة القديمة (`mihwar`، المنفذ 8080). يبدأ النظام الجديد بقاعدة فارغة. لنقل بياناتك القديمة: خذ نسخة احتياطية من النظام القديم بـ `backup_mihwar.bat` (في مجلده)، ثم استعدها هنا بـ `restore_mihwar.bat`، ثم شغل `start_mihwar.bat` فتتم الترقية إلى 2.0 تلقائيا عند التشغيل، ومؤشراتك الأربعة عشر تبقى كما هي (مختبر آليا).
>
> **بدون Docker:** شغل `install_mihwar_native.bat` مرة واحدة (يحتاج Python 3.12 وPostgreSQL 16 مثبتين على Windows)، ثم `start_mihwar_native.bat`. التفاصيل في `docs/NATIVE_WINDOWS.md`.

نظام ويب عربي متعدد المستخدمين لمركز التدريب الافتراضي، لحصر السيناريوهات الافتراضية القائمة وجمع بياناتها الفنية والإدارية والتدريبية وتقييم وضعها الراهن وتحديد فرص تحسينها، تمهيدا لمنظومة محور المؤسسية.

**الإصدار الحالي: 2.0.0 – إدارة دورة حياة السيناريو.** راجع `PROJECT_STATUS.md` لحالة العمل و`docs/USER_GUIDE.md` للبدء.

## ما الجديد في 2.0.0
- **العملية 1 – طلب التصميم:** كل سيناريو جديد يبدأ طلبا من جهة طالبة: دراسة، ثم اعتماد أو رفض أو تأجيل، مع فصل المهام وأولوية الطلب.
- **العملية 2 – التطوير:** اجتماعات تقفل بمحضر موقع، خطة بالمراحل واختبار كل مرحلة، اختبار القبول، التسليم وسجل الإصدارات.
- **وثيقة المتطلبات (SRS) والمخطط القصصي:** إصدارات تقفل عند الاعتماد، تصدير Word وطباعة PDF.
- **العملية 3 – طلبات التعديل والتحسين:** بسيط أو جوهري، دراسة الأثر، القرار، الإغلاق بإصدار جديد.
- **لوحة خط الطلبات، 6 مؤشرات عمليات (20 مؤشرا)، 6 تقارير جديدة (29 تقريرا)** منها تقرير حالة يطبع للجهة الطالبة، وإشعارات المراحل المتأخرة والطلبات بانتظار القرار ونتيجة القبول.
- الترقية من 1.1.0 آلية (`alembic upgrade head` عند التشغيل) وقيم المؤشرات الأربعة عشر لا تتغير (مختبر آليا). التفاصيل في [CHANGELOG.md](CHANGELOG.md).

## التشغيل السريع على Windows 11
1. ثبت Docker Desktop وشغله مرة واحدة.
2. انقر نقرا مزدوجا على `start_mihwar.bat`.
3. يفتح المتصفح على http://localhost:8081 . استخدم اسم المستخدم `admin` وكلمة المرور المؤقتة الظاهرة في النافذة (ومحفوظة في `initial-admin-password.txt`)، ثم غيرها.
4. للإيقاف دون فقد البيانات: `stop_mihwar.bat`.
5. نسخة احتياطية: `backup_mihwar.bat`، واستعادة: `restore_mihwar.bat`.

التفاصيل في [دليل التثبيت](docs/INSTALLATION_GUIDE.md).

**دون Docker:** يمكن التشغيل بتثبيت Python وPostgreSQL مباشرة على Windows. راجع [التشغيل دون Docker](docs/NATIVE_WINDOWS.md).

## التقنيات
FastAPI · SQLAlchemy · Alembic · Pydantic · PostgreSQL 16 · Nginx · Docker Compose · Bootstrap 5 RTL · Chart.js · Lucide · IBM Plex Sans Arabic

## هيكل المشروع
```
MIHWAR/
├── backend/            خادم FastAPI (app/api, models, schemas, services, repositories, security, core) + migrations + tests
├── frontend/           الواجهة: index.html, login.html, assets/{css,js,vendor,fonts}, pages/, components/
├── database/           schema/ (ERD) · scripts/ (توليد الوثائق، اختبارات الواجهة) · seeds/
├── deployment/         nginx/ · windows/ (PowerShell) · linux/ (نسخ، استعادة، تحديث) · certs/ · acme/
├── storage/            uploads/ · reports/ · branding/ (محتواها خارج Git)
├── backups/            النسخ الاحتياطية (خارج Git)
├── docs/               الوثائق
├── tests/e2e/          اختبارات Playwright
├── tests/ops/          اختبارات النسخ والاستعادة والنشر
├── docker-compose.yml · docker-compose.prod.yml · .env.example
├── start_mihwar.bat · stop_mihwar.bat · backup_mihwar.bat · restore_mihwar.bat
└── PROJECT_PLAN.md · PROJECT_STATUS.md · AGENTS.md · CHANGELOG.md
```

## الوثائق
| الوثيقة | الملف |
|---|---|
| خطة المشروع ومعايير القبول | [PROJECT_PLAN.md](PROJECT_PLAN.md) |
| حالة العمل | [PROJECT_STATUS.md](PROJECT_STATUS.md) |
| تعليمات المطورين | [AGENTS.md](AGENTS.md) · [docs/DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md) |
| دليل المستخدم | [docs/USER_GUIDE.md](docs/USER_GUIDE.md) |
| دليل مدير النظام | [docs/ADMIN_GUIDE.md](docs/ADMIN_GUIDE.md) |
| التثبيت والتشغيل المحلي | [docs/INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md) |
| التشغيل على Windows دون Docker | [docs/NATIVE_WINDOWS.md](docs/NATIVE_WINDOWS.md) |
| النشر الخارجي (VPS + HTTPS) | [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) |
| النسخ الاحتياطي والاستعادة | [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md) |
| الترحيل إلى Oracle | [docs/ORACLE_MIGRATION.md](docs/ORACLE_MIGRATION.md) |
| المتطلبات الوظيفية ومصفوفة التتبع | [docs/FUNCTIONAL_REQUIREMENTS.md](docs/FUNCTIONAL_REQUIREMENTS.md) |
| طريقة احتساب التقييم | [docs/EVALUATION_METHOD.md](docs/EVALUATION_METHOD.md) |
| التصميم الفني ومخطط البنية | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| مخطط قاعدة البيانات | [database/schema/ERD.md](database/schema/ERD.md) |
| قاموس البيانات | [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) |
| واجهات API | [docs/API.md](docs/API.md) |
| مصفوفة الصلاحيات | [docs/PERMISSIONS_MATRIX.md](docs/PERMISSIONS_MATRIX.md) |
| تقرير الاختبارات | [docs/TEST_REPORT.md](docs/TEST_REPORT.md) |
| المكتبات وتراخيصها | [docs/LIBRARIES.md](docs/LIBRARIES.md) |
| المشكلات والقيود | [docs/KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md) |
| سجل الإصدارات | [CHANGELOG.md](CHANGELOG.md) |

## الأمان باختصار
Argon2id لكلمات المرور · جلسات خادم بملفات Cookie HttpOnly/SameSite=Strict · حماية CSRF · قفل بعد المحاولات الفاشلة · إنهاء الجلسات غير النشطة · صلاحيات مطبقة في الخادم · سجل تدقيق دون أسرار · CSP صارمة · قاعدة البيانات غير مكشوفة · الأسرار في متغيرات البيئة فقط.
