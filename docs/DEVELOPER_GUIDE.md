# دليل المطور

## تشغيل الخادم الخلفي دون Docker
```bash
cd backend
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
# أنشئ backend/.env يحتوي MIHWAR_DATABASE_URL وMIHWAR_SECRET_KEY وMIHWAR_INITIAL_ADMIN_PASSWORD
alembic upgrade head
python -m app.cli bootstrap
uvicorn app.main:app --reload
```

## الاختبارات
```bash
# اختبارات الخادم الخلفي (قاعدة اختبار منفصلة يجب أن يحتوي اسمها على test)
export MIHWAR_TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/mihwar_test
cd backend && pytest

# اختبارات الواجهة: تنشئ بيئة Docker مؤقتة على المنفذ 8090 ثم تحذفها
playwright install chromium
database/scripts/run_e2e.sh
```

## تغيير قاعدة البيانات
1. عدل النماذج في `backend/app/models`.
2. `alembic revision --autogenerate -m "وصف"` ثم راجع الملف الناتج يدويا.
3. `alembic upgrade head` و`alembic downgrade -1` للتحقق من الاتجاهين.
4. `python database/scripts/gen_docs.py` لتحديث قاموس البيانات وERD ومصفوفة الصلاحيات.

## إضافة صلاحية
أضفها إلى `PERMISSIONS` في `backend/app/security/catalog.py`. تضاف تلقائيا عند التشغيل التالي، ويحصل عليها دور مدير النظام تلقائيا، وتمنح لبقية الأدوار من شاشة الصلاحيات.

## شبكات تفحص TLS
إن كانت الشبكة المؤسسية تعترض اتصالات HTTPS، مرر شهادة الجهة عند البناء دون تخزينها في الصورة:
`docker build --secret id=extra_ca,src=corp-ca.pem -t mihwar-backend:0.2.0 backend`
