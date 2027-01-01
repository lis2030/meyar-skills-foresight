"""وظائف عن بُعد من Himalayas. الصفحة لا تنتظر الخدمة أبدًا أكثر من ثوانٍ، وتعرض آخر نسخة سليمة إن تعطلت.

الترتيب: ذاكرة التطبيق، ثم آخر نسخة في قاعدة البيانات، ثم انتظار قصير للخدمة. التحديث يجري في الخلفية.
شروط الخدمة (himalayas.app/terms، البند 113): ذكر المصدر برابط ظاهر، واستخدام رابط التقديم كما هو، وحذف المنتهي، وعدم تمرير الوظائف لمواقع أخرى.
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as Late

import requests

import config
from engine import store
from engine.jooble import _clean
from engine.store import safe_link

SOURCE, HOME = "Himalayas", "https://himalayas.app/jobs"
URL = "https://himalayas.app/jobs/api/search"
FRESH = 12 * 3600  # الخدمة نفسها تحدّث بياناتها مرة كل 24 ساعة
WAIT, REST, PAGES = 5, 300, 2  # ثواني انتظار أول زائر، وراحة بعد العطل، وصفحات كل طلب (20 وظيفة للصفحة)
TOPICS = {"": "كل المجالات", "data": "البيانات", "software engineer": "البرمجة", "design": "التصميم", "marketing": "التسويق", "writer": "الكتابة والمحتوى", "translator": "الترجمة",
          "teacher": "التعليم", "customer support": "خدمة العملاء", "accountant": "المحاسبة والمالية", "recruiter": "الموارد البشرية", "project manager": "إدارة المشروعات"}
KINDS = {"Full Time": "دوام كامل", "Part Time": "دوام جزئي", "Contractor": "تعاقد", "Temporary": "مؤقت", "Intern": "تدريب", "Volunteer": "تطوع"}
SENIORITY = {"Entry-level": "مبتدئ", "Mid-level": "متوسط الخبرة", "Senior": "خبير", "Manager": "مدير", "Director": "مدير", "Executive": "تنفيذي"}

_memory, _resting, _running = {}, {}, {}
_lock = threading.Lock()
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="himalayas")


def _row(job: dict) -> dict | None:
    link, title = safe_link(job.get("applicationLink")), _clean(job.get("title"))
    if not link or not title:
        return None
    level = job.get("seniority")
    level = level if isinstance(level, list) else [level]
    places = [p.get("name") for p in job.get("locationRestrictions") or [] if isinstance(p, dict) and isinstance(p.get("name"), str)]
    low, high = (job.get(k) if isinstance(job.get(k), (int, float)) else None for k in ("minSalary", "maxSalary"))
    period = {"hourly": "في الساعة", "weekly": "في الأسبوع", "monthly": "في الشهر"}.get(job.get("salaryPeriod"), "في السنة")
    currency = job.get("currency") if isinstance(job.get("currency"), str) else ""
    return {"title": title[:200], "company": _clean(job.get("companyName"))[:120], "link": link, "text": _clean(job.get("excerpt"))[:260],
            "kind": KINDS.get(job.get("employmentType"), ""), "level": next((SENIORITY[v] for v in level if v in SENIORITY), ""), "places": len(places),
            "salary": f"{low:,.0f}–{high:,.0f} {currency[:3]} {period}" if low and high else "",
            "posted": int(job["pubDate"]) if isinstance(job.get("pubDate"), (int, float)) else 0, "expires": int(job["expiryDate"]) if isinstance(job.get("expiryDate"), (int, float)) else 0}


def fetch(country: str, topic: str, session=requests) -> list:
    """طلب مباشر. يرفع خطأ عند أي خلل، فلا تحل نسخة ناقصة محل نسخة سليمة."""
    found = {}
    for page in range(1, PAGES + 1):
        ask = {"country": country, "sort": "recent", "page": page, **({"q": topic} if topic else {})}  # طلب الدولة يشمل الوظائف المفتوحة للعالم كله
        reply = session.get(URL, params=ask, timeout=(3, 8), headers={"User-Agent": f"Nawa/{config.VERSION}"}, allow_redirects=False)
        if reply.status_code != 200:
            raise ValueError(f"status {reply.status_code}")
        jobs = reply.json()["jobs"]
        if not isinstance(jobs, list):
            raise ValueError("jobs")
        for job in jobs:
            row = _row(job) if isinstance(job, dict) else None
            if row:
                found.setdefault(row["link"], row)
        if len(jobs) < 20:
            break
    return list(found.values())


def _refresh(key: tuple) -> None:
    try:
        rows = fetch(*key)
        _memory[key] = (time.time(), rows)
        _resting.pop(key, None)
        try:
            store.keep_feed("|".join((SOURCE, *key)), json.dumps(rows, ensure_ascii=False))
        except store.Error:
            pass  # النسخة في الذاكرة تكفي
    except Exception:  # خيط في الخلفية: أي خلل يعني «الخدمة لا ترد الآن» ولا يصل إلى الصفحة
        _resting[key] = time.time() + REST


def _saved(key: tuple) -> None:
    try:
        when, body = store.feed("|".join((SOURCE, *key)))
        if body:
            _memory[key] = (when, json.loads(body))
    except (*store.Error, ValueError):
        pass


def jobs(country: str = "EG", topic: str = "", wait: float = WAIT) -> dict:
    """{'rows': [...], 'when': وقت النسخة أو 0, 'live': هل هي حديثة}. لا ترفع خطأ أبدًا."""
    key = (country if country in config.COUNTRIES else "EG", topic if topic in TOPICS else "")
    if key not in _memory:
        _saved(key)
    when, rows = _memory.get(key, (0, []))
    now = time.time()
    if now - when > FRESH and now > _resting.get(key, 0):
        with _lock:
            task = _running.get(key)
            if task is None or task.done():  # طلب واحد لكل مفتاح مهما كثر الزوار
                task = _running[key] = _pool.submit(_refresh, key)
        if not when:  # لا نسخة سابقة: ننتظر قليلًا فقط
            try:
                task.result(timeout=wait)
            except Late:
                pass
        when, rows = _memory.get(key, (when, rows))
    return {"rows": [r for r in rows if not r["expires"] or r["expires"] > now], "when": when, "live": now - when <= FRESH}
