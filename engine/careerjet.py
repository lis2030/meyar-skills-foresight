"""عميل Careerjet (الإصدار 4). يعمل فور وضع CAREERJET_API_KEY في الأسرار.

الخدمة تشترط عنوان IP ونوع متصفح الزائر الذي ضغط «ابحث»، فلا نرسل الطلب إلا بعد ضغطته، ولا نخترع عنوانًا بديلًا، ولا نحفظ شيئًا منه.
"""
import ipaddress
import re

import requests

import config
from engine.jooble import _clean
from engine.store import safe_link

SOURCE = "Careerjet"
URL = "https://search.api.careerjet.net/v4/query"


class CareerjetError(RuntimeError):
    """رسالة آمنة للعرض لا تحتوي على المفتاح."""


def visitor_ip(*candidates) -> str:
    """أول عنوان عام صالح. العناوين الداخلية لا تفيد الخدمة."""
    for value in candidates:
        for part in str(value or "").split(","):
            try:
                found = ipaddress.ip_address(part.strip())
            except ValueError:
                continue
            if found.is_global:
                return str(found)
    return ""


def search(keywords: str, country: str, key: str, ip: str, agent: str, page_url: str = "", session=requests, timeout=(3, 6)) -> dict:
    """{'total': int, 'ads': [{title, company, place, text, link, date, source}]} أو CareerjetError."""
    if country not in config.COUNTRIES or not keywords.strip():
        raise CareerjetError("اكتب كلمة بحث واختر دولة.")
    if not re.fullmatch(r"[\w-]{8,128}", key or "", re.ASCII):
        raise CareerjetError("مفتاح Careerjet غائب أو صيغته غير صحيحة.")
    if not ip or not agent:
        raise CareerjetError("تعذر البحث في Careerjet من هذا المتصفح.")
    ask = {"keywords": keywords.strip()[:200], "user_ip": ip, "user_agent": agent[:400], "page_size": 20, "sort": "relevance"}
    headers = {"Referer": page_url} if page_url.startswith("https://") else {}
    for lang in ("ar", "en"):  # الموقع العربي للدولة أولًا، ثم الإنجليزي إن لم يكن مدعومًا
        try:
            reply = session.get(URL, params={**ask, "locale_code": f"{lang}_{country}"}, auth=(key, ""), headers=headers, timeout=timeout, allow_redirects=False)
            status, data = reply.status_code, reply.json() if reply.status_code == 200 else {}
        except (requests.RequestException, ValueError):
            raise CareerjetError("تعذر الاتصال بخدمة Careerjet.") from None
        if status != 400:
            break
    if status == 400:
        raise CareerjetError("خدمة Careerjet لا تغطي هذه الدولة.")
    if status in (401, 403):
        raise CareerjetError("رفضت خدمة Careerjet الطلب. راجع المفتاح وإعدادات الموقع في حساب الناشر.")
    if status != 200:
        raise CareerjetError(f"خدمة Careerjet غير متاحة الآن (رمز {status}).")
    jobs = data.get("jobs") if isinstance(data, dict) else None
    ads = [{"title": _clean(j.get("title"))[:200], "company": _clean(j.get("company"))[:150], "place": _clean(j.get("locations"))[:100], "text": _clean(j.get("description"))[:400],
            "link": safe_link(j.get("url")), "salary": _clean(j.get("salary"))[:80], "source": SOURCE} for j in jobs or [] if isinstance(j, dict) and _clean(j.get("title"))]
    hits = data.get("hits") if isinstance(data, dict) else 0
    return {"total": hits if isinstance(hits, int) else len(ads), "ads": ads}
