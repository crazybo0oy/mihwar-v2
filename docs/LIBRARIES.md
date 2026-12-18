# المكتبات البرمجية وتراخيصها

جميع الإصدارات مثبتة في `backend/requirements*.txt` ووسوم صور Docker، والمكتبات الأمامية محفوظة محليا تحت `frontend/assets/vendor` مع ملفات تراخيصها.

## الخادم الخلفي (Python)
| المكتبة | الإصدار | الترخيص | الاستخدام |
|---|---|---|---|
| FastAPI | 0.168.1 | MIT | إطار REST API |
| Starlette (اعتمادية FastAPI) | 1.10.0 | BSD-3-Clause | طبقة ASGI |
| Uvicorn | 0.57.0 | BSD-3-Clause | خادم ASGI |
| SQLAlchemy | 2.0.59 | MIT | ORM |
| Alembic | 1.20.1 | MIT | إدارة إصدارات قاعدة البيانات |
| Pydantic | 2.14.4 | MIT | التحقق من البيانات |
| pydantic-settings | 2.16.4 | MIT | قراءة متغيرات البيئة |
| psycopg (binary) | 3.3.10 | LGPL-3.0 | مشغل PostgreSQL (استخدام كمكتبة دون تعديل) |
| argon2-cffi | 25.1.0 | MIT | تجزئة كلمات المرور Argon2id |
| python-multipart | 0.0.34 | Apache-2.0 | رفع الملفات (المرحلة الثانية) |
| openpyxl | 3.1.5 | MIT | تصدير Excel (المرحلة الخامسة) |
| tzdata | 2026.6 | Apache-2.0 | بيانات المناطق الزمنية |
| python-docx | 1.2.0 | MIT | تصدير وثيقة المتطلبات (SRS) إلى Word (2.0.0-b3) |
| lxml (اعتمادية python-docx) | 6.2.1 (في بيئة الاختبار؛ تحدد pip الإصدار عند بناء الصورة) | BSD-3-Clause | قراءة وكتابة XML لملف Word |
| typing_extensions (اعتمادية python-docx) | — | PSF-2.0 | — |

## أدوات الاختبار
| المكتبة | الإصدار | الترخيص |
|---|---|---|
| pytest | 9.2.0 | MIT |
| httpx | 0.29.0 | BSD-3-Clause |
| Playwright (Python) | 1.63.0 | Apache-2.0 |

## الواجهة
| المكتبة | الإصدار | الترخيص | الموقع |
|---|---|---|---|
| Bootstrap (RTL، وLTR للواجهة الإنجليزية) | 5.3.9 | MIT | `frontend/assets/vendor/bootstrap` (`bootstrap.rtl.min.css` و`bootstrap.min.css`) |
| Lucide Icons | 1.92.0 | ISC | `frontend/assets/vendor/lucide` |
| Chart.js | 4.6.3 | MIT | `frontend/assets/vendor/chartjs` |
| IBM Plex Sans Arabic (Fontsource 5.3.1) | — | SIL Open Font License 1.1 | `frontend/assets/fonts/ibm-plex-sans-arabic` |

## مكونات التشغيل
| المكون | الإصدار | الترخيص |
|---|---|---|
| PostgreSQL | 16 (صورة `postgres:16-alpine`) | PostgreSQL License |
| Nginx | 1.28 (صورة `nginx:1.28-alpine`) | BSD-2-Clause |
| Python | 3.12 (صورة `python:3.12-slim`) | PSF License |

## أدوات النشر الخارجي (على الخادم فقط، لا تضمن في المشروع)
| الأداة | الترخيص | الاستخدام |
|---|---|---|
| Docker Engine + Compose | Apache-2.0 | تشغيل الحاويات |
| Certbot (Let's Encrypt) | Apache-2.0 | إصدار شهادة HTTPS وتجديدها (يثبت عند النشر بعد الموافقة) |

خدمة النسخ الاحتياطي اليومية تستخدم صورة `postgres:16-alpine` نفسها (أدوات `pg_dump` و`pg_restore`)، فلا مكتبات إضافية.
