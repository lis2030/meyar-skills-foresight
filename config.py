"""الإعدادات المركزية. غيّر اسم البراند والشعار من هنا فقط."""
from pathlib import Path

BRAND_NAME = "مِعيار"
BRAND_TAGLINE = "استشراف مهارات المستقبل ومواءمة المناهج ومسارات التعلم"
INSTITUTION = "جامعة المنيا"

ESCO_VERSION = "1.2.1"
ESCO_ATTRIBUTION = "This service uses the ESCO classification of the European Commission."
ESCO_MODIFIED_NOTICE = f"هذه نسخة معدّلة وموطّنة من تصنيف ESCO v{ESCO_VERSION}."

COLORS = {"navy": "#0F2942", "teal": "#0D9488", "light": "#F8FAFC", "amber": "#D97706", "red": "#B91C1C"}

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
USER_DIR = ROOT / "data" / "user"

OPENALEX_URL = "https://api.openalex.org/works"
# 2026 لم تكتمل فهرستها، لذلك لا تدخل في حساب النمو
FORESIGHT_YEARS = list(range(2019, 2026))
GRADUATION_YEARS = list(range(2027, 2032))

ILLUSTRATIVE_NOTICE = "بيانات استرشادية للعرض التوضيحي فقط، وليست قياسات حقيقية."
FORECAST_NOTICE = (
    "الاستشراف مؤشر احتمالي مبني على اتجاهات النشر العلمي، وليس تنبؤًا مضمونًا، "
    "ويلزم التحقق من دقته بأثر رجعي ضمن المرحلة التجريبية."
)
