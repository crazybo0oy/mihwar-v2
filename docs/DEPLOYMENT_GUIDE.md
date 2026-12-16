# دليل النشر على خادم خارجي (VPS) مع HTTPS

> **قبل البدء:** النشر الخارجي مخصص للبيانات التجريبية أو البيانات المصرح باستضافتها خارج البيئة المؤسسية فقط، إلى حين الحصول على الموافقات الأمنية اللازمة. لا تنفذ النشر ولا تشتر خادما أو نطاقا دون موافقة صاحب المشروع.

الملفات الجاهزة في المستودع:

| الملف | الغرض |
|---|---|
| `docker-compose.prod.yml` | إضافات الإنتاج: المنفذان 80 و443، شهادة HTTPS، ملفات تعريف الارتباط الآمنة، تدوير السجلات، خدمة النسخ الاحتياطي اليومي |
| `deployment/nginx/production.conf` | Nginx: تحويل HTTP إلى HTTPS، TLS 1.2/1.3، HTTP/2، مسار التحقق من شهادة Let's Encrypt |
| `deployment/linux/backup.sh` و`restore.sh` و`update.sh` | النسخ الاحتياطي والاستعادة والتحديث |
| `deployment/linux/backup-loop.sh` | خدمة النسخ التلقائي داخل Docker |

## 1. المتطلبات
- خادم Linux (Ubuntu 24.04 LTS أو ما يماثله)، 2 معالج و4 جيجابايت ذاكرة و40 جيجابايت تخزين كحد أدنى.
- نطاق (Domain) يشير سجله `A` إلى عنوان الخادم.
- Docker Engine مع إضافة Compose (من مستودعات Docker الرسمية).
- منفذا 80 و443 مفتوحان في جدار الحماية، ومنفذ SSH مقيد.

## 2. تجهيز الخادم
```bash
sudo ufw allow OpenSSH && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw enable
sudo mkdir -p /opt/mihwar && sudo chown $USER /opt/mihwar
# انسخ محتوى المشروع إلى /opt/mihwar (scp أو git clone من مستودع خاص)
cd /opt/mihwar
mkdir -p storage/uploads storage/reports storage/branding backups
```
قاعدة البيانات لا تنشر أي منفذ خارج Docker (يتحقق من ذلك اختبار `test_database_port_not_published`).

## 3. ملف البيئة `.env` للإنتاج
انسخ `.env.example` إلى `.env` ثم غير **كل** القيم. لتوليد قيم عشوائية: `openssl rand -base64 36`.

```ini
MIHWAR_ENVIRONMENT=production
MIHWAR_DOMAIN=mihwar.example.org
POSTGRES_PASSWORD=<قيمة عشوائية طويلة>
MIHWAR_SECRET_KEY=<قيمة عشوائية من 32 حرفا على الأقل>
MIHWAR_COOKIE_SECURE=true
MIHWAR_INITIAL_ADMIN_USERNAME=admin
MIHWAR_INITIAL_ADMIN_PASSWORD=<كلمة مؤقتة قوية تغير عند أول دخول>
MIHWAR_BACKUP_HOUR_UTC=22
MIHWAR_BACKUP_KEEP=14
```
احم الملف: `chmod 600 .env`.

يرفض الخادم البدء في وضع الإنتاج إذا وجد مفتاحا سريا تجريبيا، أو كلمة مرور قاعدة بيانات من الملف المثال، أو `MIHWAR_COOKIE_SECURE=false`، أو كلمة مرور المدير المثال (اختبار `test_production_refuses_example_secrets_and_insecure_cookies`).

## 4. شهادة HTTPS (Let's Encrypt)
الطريقة الأسهل للتشغيل الأول: إصدار الشهادة بوضع standalone قبل تشغيل Nginx.
```bash
sudo apt install certbot
sudo certbot certonly --standalone -d mihwar.example.org
sudo cp -L /etc/letsencrypt/live/mihwar.example.org/fullchain.pem deployment/certs/
sudo cp -L /etc/letsencrypt/live/mihwar.example.org/privkey.pem  deployment/certs/
sudo chmod 644 deployment/certs/fullchain.pem && sudo chmod 640 deployment/certs/privkey.pem
```
التجديد بعد التشغيل (Nginx يخدم مسار التحقق من `deployment/acme`):
```bash
sudo certbot certonly --webroot -w /opt/mihwar/deployment/acme -d mihwar.example.org \
  --deploy-hook "cp -L /etc/letsencrypt/live/mihwar.example.org/*.pem /opt/mihwar/deployment/certs/ && \
                 docker compose -f /opt/mihwar/docker-compose.yml -f /opt/mihwar/docker-compose.prod.yml exec web nginx -s reload"
```
ضعه في مهمة cron شهرية أو استخدم مؤقت certbot.

## 5. التشغيل
```bash
export COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"
$COMPOSE build
$COMPOSE up -d
# صلاحيات مجلدات الملفات لمستخدم الخادم داخل الحاوية (غير الجذر)
$COMPOSE run --rm --user root --entrypoint chown backend -R mihwar:mihwar /app/storage
$COMPOSE ps
```
ثم افتح `https://mihwar.example.org` وسجل الدخول بالمدير الأول وغير كلمة المرور فورا.

## 6. النسخ الاحتياطي والتحديث والسجلات
- **النسخ التلقائي:** خدمة `backup` تأخذ نسخة يومية في الساعة `MIHWAR_BACKUP_HOUR_UTC` إلى `./backups` وتحتفظ بآخر `MIHWAR_BACKUP_KEEP` نسخة. انسخ مجلد `backups` دوريا إلى مكان خارج الخادم. التفاصيل في [BACKUP_RESTORE.md](BACKUP_RESTORE.md).
- **التحديث:** `MIHWAR_COMPOSE="$COMPOSE" deployment/linux/update.sh` (يأخذ نسخة احتياطية أولا، ثم يبني ويشغل، ويطبق ترحيل قاعدة البيانات تلقائيا).
- **السجلات:** `$COMPOSE logs --tail 200 backend` و`web`. تدور السجلات تلقائيا (10 ميجابايت × 5 ملفات لكل خدمة). سجل التدقيق داخل النظام منفصل ومحفوظ في قاعدة البيانات.
- **المراقبة:** `curl -fsS https://mihwar.example.org/api/health` يعيد حالة الخادم وقاعدة البيانات.

## 7. قائمة تحقق قبل الإطلاق
- [ ] موافقة أمنية على الاستضافة الخارجية ونوع البيانات.
- [ ] `.env` بقيم عشوائية جديدة، `MIHWAR_ENVIRONMENT=production`، `chmod 600`.
- [ ] الشهادة صالحة و`http://` يحول إلى `https://`.
- [ ] تغيير كلمة مرور المدير الأول وحذف أي حسابات تجريبية (`python -m app.cli remove-demo`).
- [ ] تجربة استعادة نسخة احتياطية مرة واحدة على الأقل.
- [ ] نسخ مجلد `backups` خارج الخادم.
