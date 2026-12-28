"""عميل Jooble REST API: إعلانات وظائف حقيقية لمرصد السوق (للمشرف فقط).

المفتاح مجاني، وخطته المجانية 100 طلب يوميًا لدولة واحدة، ولكل نطاق دولة مفتاحه الخاص.
المفتاح جزء من عنوان الطلب، لذلك لا تُعرض أي رسالة خطأ أصلية من مكتبة requests.
"""
import re
from html import unescape

import requests

import config

SOURCE = "Jooble"
_ERRORS = {403: "مفتاح Jooble غير صالح لهذه الدولة.", 404: "خدمة Jooble غير متاحة على نطاق هذه الدولة.",
           429: "تجاوزت حد الطلبات اليومي لمفتاح Jooble."}


class JoobleError(RuntimeError):
    """رسالة آمنة للعرض لا تحتوي على المفتاح."""


def key_name(country: str) -> str:
    return f"JOOBLE_API_KEY_{country}"


def resolve_key(country: str, read) -> tuple:
    """(المفتاح، عنوان الخدمة). مفتاح الدولة أولًا ثم المفتاح العام JOOBLE_API_KEY. read: دالة تقرأ الأسرار."""
    own = read(key_name(country))
    if own:
        return own, f"https://{country.lower()}.jooble.org/api/"
    shared = read("JOOBLE_API_KEY")
    return (shared, "https://jooble.org/api/") if shared else ("", "")


def _clean(value) -> str:
    text = re.sub(r"<[^>]*>", " ", unescape(value if isinstance(value, str) else ""))
    return " ".join(text.replace("…", " ").split())


def search(keywords: str, country: str, key: str, base_url: str, page: int = 1, session=requests, timeout=10) -> dict:
    """يعيد {'total': int, 'ads': [{source, country, text, link}]} أو يرفع JoobleError."""
    if country not in config.COUNTRIES:
        raise JoobleError("دولة غير مدعومة.")
    if not keywords.strip():
        raise JoobleError("اكتب كلمة بحث أولًا.")
    if not re.fullmatch(r"[\w-]{8,64}", key or "", re.ASCII):
        raise JoobleError("مفتاح Jooble غائب أو صيغته غير صحيحة.")
    body = {"keywords": keywords.strip()[:200], "location": config.COUNTRIES[country], "page": page}
    try:
        # بلا تتبع لإعادة التوجيه حتى لا ينتقل المفتاح إلى عنوان آخر
        response = session.post(base_url + key, json=body, timeout=timeout, allow_redirects=False)
        status = response.status_code
        data = response.json() if status == 200 else {}
    except (requests.RequestException, ValueError):
        raise JoobleError("تعذر الاتصال بخدمة Jooble.") from None
    if status != 200:
        raise JoobleError(_ERRORS.get(status, f"رفضت خدمة Jooble الطلب (رمز {status})."))
    jobs = data.get("jobs") if isinstance(data, dict) else None
    if not isinstance(jobs, list):
        raise JoobleError("استجابة غير متوقعة من Jooble.")
    ads = []
    for job in (j for j in jobs if isinstance(j, dict)):
        text = "، ".join(filter(None, (_clean(job.get(k)) for k in ("title", "type", "snippet"))))
        if text:
            ads.append({"source": SOURCE, "country": config.COUNTRIES[country], "text": text,
                        "link": job.get("link") if isinstance(job.get("link"), str) else ""})
    total = data.get("totalCount")
    return {"total": total if isinstance(total, int) else len(ads), "ads": ads}
