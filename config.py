"""الإعدادات المركزية. غيّر اسم البراند والشعار من هنا فقط."""
from pathlib import Path

VERSION = "4.0.0"
BRAND_NAME = "نَواة"
BRAND_TAGLINE = "ماذا يحتاج السوق عندما تتخرج؟"
# اسم محايد افتراضي؛ يكتب كل مستخدم اسم مؤسسته من الشريط الجانبي فيظهر في تقاريره
INSTITUTION = "الجامعات في مصر والعالم العربي"
BRAND_OPTIONS = [BRAND_NAME, "مِعيار", "قَادِم", "طَليعة", "SkillScope AI", "PathIQ"]

ISCED_NOTICE = "المجالات وفق رموز ISCED-F 2013 (معهد اليونسكو للإحصاء)، والتسميات العربية ترجمة عمل."
ESCO_VERSION = "1.2.1"
ESCO_ATTRIBUTION = "This service uses the ESCO classification of the European Commission."
ESCO_MODIFIED_NOTICE = f"هذه نسخة معدّلة وموطّنة من تصنيف ESCO v{ESCO_VERSION}."

COLORS = {"navy": "#0B1F3A", "teal": "#0D9488", "sky": "#0284C7", "light": "#F4F7FA", "border": "#E2E8F0",
          "green": "#059669", "amber": "#D97706", "red": "#E11D48", "slate": "#64748B"}

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
USER_DIR = ROOT / "data" / "user"
APP_DB = ROOT / "data" / "app" / "nawa.db"  # الإعلانات والاشتراكات، لا تُرفع إلى Git
RESEARCH_DIR = ROOT / "data" / "research"  # بيانات الدراسة المنشورة، مسموح رفعها إلى Git

OPENALEX_URL = "https://api.openalex.org/works"
# 2026 لم تكتمل فهرستها، لذلك لا تدخل في حساب النمو
FORESIGHT_YEARS = list(range(2019, 2026))
# أقل عدد منشورات سنوي يُحسب منه نمو؛ دونه تكون النسب مضللة (مهم للنطاقات القُطرية)
MIN_YEARLY_WORKS = 30
GRADUATION_YEARS = list(range(2027, 2032))

# الدول الأعضاء في جامعة الدول العربية (ISO 3166-1)
COUNTRIES = {
    "EG": "مصر", "SA": "السعودية", "AE": "الإمارات", "DZ": "الجزائر", "BH": "البحرين", "KM": "جزر القمر",
    "DJ": "جيبوتي", "IQ": "العراق", "JO": "الأردن", "KW": "الكويت", "LB": "لبنان", "LY": "ليبيا",
    "MR": "موريتانيا", "MA": "المغرب", "OM": "عُمان", "PS": "فلسطين", "QA": "قطر", "SO": "الصومال",
    "SD": "السودان", "SY": "سوريا", "TN": "تونس", "YE": "اليمن"}
SCOPES = {"world": "العالم", "arab": "العالم العربي", **COUNTRIES}

ILLUSTRATIVE_CACHE_DATE = "2026-12-29"
MAX_UPLOAD_MB = 10
ESCO_DEMO_FOOTER = "مهيأة لاستخدام تصنيف ESCO؛ البيانات المعروضة حاليًا عينة تجريبية"

ILLUSTRATIVE_NOTICE = "بيانات استرشادية للعرض التوضيحي فقط، وليست قياسات حقيقية."
EVIDENCE_NOTICE = (
    "الأحكام على الوظائف منقولة عن مصادر منشورة مذكورة في صفحة «البحث والأدلة». معظمها عالمي أو أمريكي، "
    "والتوقعات احتمالات وليست ضمانًا."
)
FORECAST_NOTICE = (
    "الاستشراف مؤشر احتمالي مبني على اتجاهات النشر العلمي، وليس تنبؤًا مضمونًا، "
    "ويلزم التحقق من دقته بأثر رجعي ضمن المرحلة التجريبية."
)
