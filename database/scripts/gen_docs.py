"""Generate docs/DATA_DICTIONARY.md, database/schema/ERD.md and docs/PERMISSIONS_MATRIX.md from the code.

Run from the repository root:  python database/scripts/gen_docs.py
(needs the backend requirements; no database connection is required)
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.setdefault("MIHWAR_DATABASE_URL", "postgresql+psycopg://doc:doc@localhost/doc")
os.environ.setdefault("MIHWAR_SECRET_KEY", "x" * 40)

from sqlalchemy.orm import configure_mappers  # noqa: E402

from app.models import Base  # noqa: E402
from app.security.catalog import PERMISSIONS, ROLES  # noqa: E402

DESCRIPTIONS = {
    "users": "حسابات المستخدمين", "roles": "الأدوار", "permissions": "الصلاحيات", "user_roles": "ربط المستخدمين بالأدوار",
    "role_permissions": "ربط الأدوار بالصلاحيات", "user_sessions": "جلسات الدخول (يخزن HMAC للرمز فقط)",
    "login_attempts": "محاولات الدخول لتحديد المحاولات المتكررة", "departments": "الهيكل التنظيمي: قطاع > إدارة > قسم",
    "reference_data": "القوائم المرجعية القابلة للإدارة", "system_settings": "إعدادات النظام والهوية",
    "notifications": "إشعارات المستخدمين", "audit_logs": "سجل التدقيق الإلكتروني (إلحاق فقط)",
    "reference_counters": "عدادات الأرقام المرجعية (قفل صف عند الإصدار)", "scenarios": "السيناريوهات: البيانات الأساسية (التبويب 1)",
    "scenario_admin_details": "البيانات الإدارية (التبويب 2)", "scenario_training_details": "البيانات التدريبية (التبويب 3)",
    "scenario_design_details": "التصميم والمحتوى (التبويب 4)", "scenario_technical_details": "البيانات الفنية (التبويب 5)",
    "scenario_usage_profiles": "ملف الاستخدام والتشغيل (التبويب 6)", "scenario_usage_records": "سجلات الاستخدام الشهرية والجلسات",
    "scenario_training_results": "النتائج التدريبية (التبويب 7)", "scenario_impact_records": "المخرجات والنتائج والأثر مع الأدلة",
    "scenario_objectives": "الأهداف التدريبية", "scenario_skills": "المهارات المستهدفة", "scenario_courses": "الدورات المرتبطة",
    "scenario_scenes": "مشاهد السيناريو", "scenario_devices": "الأجهزة المستخدمة",
    "attachments": "المرفقات (الملفات خارج مجلد الويب وتنزل عبر API فقط)",
    "assignments": "التكليفات: رقم ASG-YYYY-NNNN، المكلف، الموعد، الأولوية، الحالة، الملاحظات",
    "assignment_sections": "أقسام البطاقة المخصصة لكل تكليف",
    "workflow_history": "سجل مسار العمل: إرسال، إعادة، رفع للاعتماد، اعتماد، إعادة فتح مع الملاحظة ونسبة الاكتمال",
    "review_comments": "ملاحظات المراجعة على قسم أو حقل، مع حالة المعالجة",
    "approvals": "اعتمادات البطاقة وإلغاؤها عند إعادة الفتح",
    "scenario_field_flags": "حقول مؤشرة بأنها غير متوفرة أو لا تنطبق، مع السبب",
    "section_verifications": "تحقق المراجع من قسم؛ يزول تلقائيا عند تعديل القسم",
    "evaluation_criteria": "هوية ثابتة لمعيار التقييم (الاسم والوزن في جدول الإصدارات)",
    "evaluation_criteria_sets": "إصدارات مجموعة المعايير: رقم الإصدار وسبب التعديل ومن أجراه",
    "evaluation_criteria_versions": "اسم المعيار ووصفه ووزنه في كل إصدار؛ لا تعدل بعد إنشائها",
    "scenario_evaluations": "تقييمات الوضع الراهن: مسودة أو معتمد، والنتيجة والتغطية المجمدتان عند الاعتماد، وموعد المراجعة",
    "evaluation_scores": "درجة كل معيار في التقييم (1–5 أو لم يتم التقييم أو لا ينطبق) مع المبررات والأدلة والمقيم",
    "scenario_gaps": "الفجوات: النوع والوصف والسبب والتأثير والخطورة والمعيار المرتبط",
    "improvement_opportunities": "فرص التحسين: الإجراء والأولوية والمسؤول والموعد والتكلفة والموارد والحالة والنتائج والأدلة",
    "scenario_recommendations": "التوصية النهائية وأولوية التطوير؛ السابقة تبقى سجلا (archived_at)",
    "kpi_definitions": "بطاقات مؤشرات الأداء الأربعة عشر (الوصف والمعادلة والمستهدف)؛ النتيجة لا تخزن هنا بل تحتسب آليا",
    "kpi_records": "قياسات المؤشرات المحفوظة لكل فترة: البسط والمقام والنتيجة والمستهدف ونسبة التحقيق",
    "dashboard_settings": "تخصيص الواجهة ولوحة المعلومات (JSON في نص): الألوان والخط والعناوين وترتيب البطاقات والرسوم وأسماء القوائم",
    "demo_dashboard_settings": "وضع العرض التجريبي: أرقام يدوية للوحة المعلومات فقط، معزولة عن البيانات الفعلية",
    "import_batches": "عمليات الاستيراد من Excel/CSV: المعاينة والصفوف والأخطاء والتكرار والنتيجة",
}
COLUMN_NOTES = {
    "id": "المعرف الفريد UUID", "created_at": "تاريخ الإنشاء (UTC)", "created_by": "منشئ السجل",
    "updated_at": "تاريخ آخر تعديل (UTC)", "updated_by": "آخر من عدل السجل", "archived_at": "تاريخ الأرشفة (حذف منطقي)",
    "archived_by": "من قام بالأرشفة", "version": "رقم الإصدار للتحكم في التعديل المتزامن",
    "is_demo": "علامة البيانات التجريبية", "password_hash": "تجزئة Argon2id لكلمة المرور (لا تعرض أبدا)",
    "token_hash": "HMAC-SHA256 لرمز الجلسة", "csrf_token": "رمز الحماية من CSRF المرتبط بالجلسة",
    "must_change_password": "إلزام بتغيير كلمة المرور عند الدخول", "preferred_language": "لغة الواجهة المفضلة: ar أو en (الافتراضي ar)", "failed_login_count": "عدد المحاولات الفاشلة المتتالية",
    "locked_until": "نهاية القفل المؤقت", "changes": "القيم المتغيرة بصيغة JSON نصية (دون أسرار)",
    "level_code": "المستوى: sector / department / section", "category": "فئة القائمة المرجعية",
    "reference_no": "الرقم المرجعي الفريد PREFIX-YYYY-NNNN", "search_text": "نص بحث مطبع (عربي دون همزات وتشكيل)",
    "data_status": "حالة البيانات: not_started / in_progress / pending_review / returned / approved",
    "stored_path": "مسار نسبي داخل مجلد التخزين المحمي", "sha256": "بصمة الملف للتحقق من سلامته",
    "evidence": "الدليل الداعم (إلزامي في سجلات الأثر)",
}


def col_type(c) -> str:
    from sqlalchemy.dialects import postgresql
    t = c.type.compile(dialect=postgresql.dialect())
    return t


def main() -> None:
    configure_mappers()
    tables = sorted(Base.metadata.tables.values(), key=lambda t: t.name)

    dd = ["# قاموس البيانات – Data Dictionary", "",
          "> مولد آليا من نماذج SQLAlchemy عبر `database/scripts/gen_docs.py`. لا تعدله يدويا.", "",
          "الأنواع المستخدمة قابلة للترحيل إلى Oracle: UUID ← RAW(16)/CHAR(36)، VARCHAR ← VARCHAR2، TEXT ← CLOB، BOOLEAN ← NUMBER(1)، TIMESTAMP WITH TIME ZONE ← TIMESTAMP WITH TIME ZONE.", ""]
    for t in tables:
        dd += [f"## `{t.name}` – {DESCRIPTIONS.get(t.name, '')}", "",
               "| العمود | النوع | إلزامي | مفتاح | العلاقة | الوصف |", "|---|---|---|---|---|---|"]
        for c in t.columns:
            fk = ", ".join(f"{f.column.table.name}.{f.column.name}" for f in c.foreign_keys)
            key = "PK" if c.primary_key else ("UQ" if c.unique else "")
            dd.append(f"| `{c.name}` | {col_type(c)} | {'نعم' if not c.nullable else 'لا'} | {key} | {fk} | {COLUMN_NOTES.get(c.name, '')} |")
        checks = [str(ck.sqltext) for ck in t.constraints if ck.__class__.__name__ == "CheckConstraint"]
        uniques = [", ".join(col.name for col in u.columns) for u in t.constraints
                   if u.__class__.__name__ == "UniqueConstraint" and len(u.columns) > 1]
        if checks:
            dd.append(f"\nقيود CHECK: {'; '.join(checks)}")
        if uniques:
            dd.append(f"\nقيود التفرد المركبة: {'; '.join(uniques)}")
        dd.append("")
    with open(os.path.join(ROOT, "docs", "DATA_DICTIONARY.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(dd))

    erd = ["# مخطط قاعدة البيانات (ERD)", "", "> مولد آليا. يعرض في GitHub وأي محرر يدعم Mermaid.",
           "> أعمدة التتبع (created_by/updated_by/archived_by → users) محذوفة من الرسم للوضوح.", "", "```mermaid", "erDiagram"]
    audit_cols = {"created_by", "updated_by", "archived_by"}
    for t in tables:
        erd.append(f"    {t.name} {{")
        for c in t.columns:
            if c.name in audit_cols:
                continue
            tag = " PK" if c.primary_key else (" FK" if c.foreign_keys else "")
            typ = col_type(c).split("(")[0].replace(" ", "_")
            erd.append(f"        {typ} {c.name}{tag}")
        erd.append("    }")
    for t in tables:
        for c in t.columns:
            if c.name in audit_cols:
                continue
            for fk in c.foreign_keys:
                erd.append(f'    {fk.column.table.name} ||--o{{ {t.name} : "{c.name}"')
    erd += ["```", ""]
    with open(os.path.join(ROOT, "database", "schema", "ERD.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(erd))

    codes = list(ROLES)
    pm = ["# مصفوفة المستخدمين والصلاحيات", "", "> مولدة آليا من `backend/app/security/catalog.py` (الصلاحيات الافتراضية لكل دور).",
          "> يمكن لمدير النظام تعديل صلاحيات الأدوار غير الإدارية من شاشة المستخدمين والصلاحيات، وتطبق في الخادم الخلفي فورا.", "",
          "| الصلاحية | الرمز | " + " | ".join(ROLES[c][0] for c in codes) + " |",
          "|---|---|" + "---|" * len(codes)]
    for code, _module, name in PERMISSIONS:
        pm.append(f"| {name} | `{code}` | " + " | ".join("✔" if code in ROLES[r][3] else "" for r in codes) + " |")
    with open(os.path.join(ROOT, "docs", "PERMISSIONS_MATRIX.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(pm) + "\n")
    print("generated DATA_DICTIONARY.md, ERD.md, PERMISSIONS_MATRIX.md")


if __name__ == "__main__":
    main()
