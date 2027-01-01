"""وظائف عن بُعد من عدة مصادر عامة، متاحة لمن يعيش في الدولة المختارة. الصفحة لا تنتظر أي مصدر أكثر من ثوانٍ.

الترتيب لكل مصدر: ذاكرة التطبيق، ثم آخر نسخة في قاعدة البيانات، ثم انتظار قصير مشترك. التحديث في الخلفية، وعطل مصدر لا يمس غيره.
شروط المصادر: ذكر اسم المصدر برابط ظاهر، والتقديم عبر رابط المصدر كما هو، وعدم تمرير الوظائف لمواقع أخرى (Himalayas وRemotive وRemote OK وJobicy وWe Work Remotely).
Remotive يطلب ألا نزيد على 4 مرات يوميًا، وRemote OK يطلب رابطًا بلا nofollow.
"""
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait as wait_all
from datetime import datetime, timezone
from xml.etree import ElementTree

import requests

import config
from engine import adskills, store
from engine.jooble import _clean
from engine.market import ARAB, country_of
from engine.store import safe_link

FRESH = 12 * 3600
WAIT, REST, PAGES, MAX_AGE = 5, 300, 2, 45  # ثواني انتظار أول زائر، وراحة بعد العطل، وصفحات Himalayas، وأقصى عمر بالأيام بلا تاريخ إغلاق
TOPICS = {  # كلمة بحث Himalayas: (الاسم، نمط العنوان في المصادر الأخرى)
    "": ("كل المجالات", ""), "data": ("البيانات", r"data|analytics|analyst|scientist|machine learning|\bai\b|\bbi\b"), "software engineer": ("البرمجة", r"engineer|developer|devops|\bsre\b|programm|full.?stack|back.?end|front.?end"),
    "design": ("التصميم", r"design|\bux\b|\bui\b|creative|illustrat"), "marketing": ("التسويق", r"market|seo|growth|brand|social media|content"), "writer": ("الكتابة والمحتوى", r"writ|content|editor|copy|journalis"),
    "translator": ("الترجمة", r"translat|interpret|locali[sz]|linguist|arabic"), "teacher": ("التعليم", r"teach|tutor|instruct|curriculum|learning|trainer"), "customer support": ("خدمة العملاء", r"support|customer|success|help ?desk"),
    "accountant": ("المحاسبة والمالية", r"account(?:ant|ing)|financ|bookkeep|payroll|tax|audit|controller"), "recruiter": ("الموارد البشرية", r"recruit|talent|people|human resources|\bhr\b"),
    "project manager": ("إدارة المشروعات", r"project|program(?:me)? manager|scrum|product manager|operations")}
KINDS = {"full time": "دوام كامل", "fulltime": "دوام كامل", "part time": "دوام جزئي", "contractor": "تعاقد", "contract": "تعاقد", "temporary": "مؤقت", "intern": "تدريب", "internship": "تدريب", "volunteer": "تطوع", "freelance": "عمل حر"}
SENIORITY = {"Entry-level": "مبتدئ", "Mid-level": "متوسط الخبرة", "Senior": "خبير", "Manager": "مدير", "Director": "مدير", "Executive": "تنفيذي"}
AFRICA = {"eg", "ma", "tn", "dz", "ly", "sd"}
# شركات تعمل عن بُعد كليًا، وصفحات توظيفها على واجهات عامة
DIRECT = {"gitlab": "GitLab", "canonical": "Canonical", "wikimedia": "Wikimedia", "remotecom": "Remote"}
HOMES = {"Himalayas": "https://himalayas.app/jobs", "Jobicy": "https://jobicy.com", "Remotive": "https://remotive.com", "Remote OK": "https://remoteok.com", "We Work Remotely": "https://weworkremotely.com",
         "GitLab": "https://about.gitlab.com/jobs/", "Canonical": "https://canonical.com/careers", "Wikimedia": "https://wikimediafoundation.org/about/jobs/", "Remote": "https://remote.com/careers"}

_memory, _resting, _running = {}, {}, {}
_lock = threading.Lock()
_pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="remote")


# ---------- من يستطيع التقديم؟ ----------
def open_to(place, country: str) -> bool:
    """هل يذكر الإعلان أن من يعيش في هذه الدولة يمكنه التقديم؟ المكان غير المذكور لا نعدّه متاحًا."""
    low, code = f" {str(place or '').lower()} ", country.lower()
    if re.search(r"worldwide|anywhere|global(?:ly)?\b|\binternational\b", low) and not re.search(r"anywhere in (?:the )?(?:us|u\.s|united states|uk|europe|canada|latam)", low):
        return True
    if re.search(r"\bemea\b|\bmena\b|middle east", low) or (code in AFRICA and re.search(r"\bafrica\b", low) and "south africa" not in low):
        return True
    return country_of(low) == code or any(f" {name}" in low for name in ARAB.get(code, ())[:1])


# ---------- قراءة المصادر ----------
def _get(url: str, session, **params):
    reply = session.get(url, params=params, timeout=(3, 10), headers={"User-Agent": f"Nawa/{config.VERSION}"}, allow_redirects=False)
    if reply.status_code != 200:
        raise ValueError(f"status {reply.status_code}")
    return reply


def _when(value) -> int:
    try:
        if isinstance(value, (int, float)):
            return int(value)
        text = str(value or "")
        moment = datetime.strptime(text[:25].strip(), "%a, %d %b %Y %H:%M:%S") if "," in text[:5] else datetime.fromisoformat(text.replace("Z", "+00:00"))
        return int((moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).timestamp())
    except (ValueError, OverflowError, OSError):
        return 0


def _pay(low, high, currency="", period="") -> str:
    low, high = (v if isinstance(v, (int, float)) and v > 0 else None for v in (low, high))
    if not high:
        return ""
    word = {"hourly": "في الساعة", "weekly": "في الأسبوع", "monthly": "في الشهر"}.get(str(period or "").lower(), "في السنة")
    return f"{f'{low:,.0f}–' if low and low != high else ''}{high:,.0f} {str(currency or '')[:3]} {word}"


def _row(source: str, title, company, link, place, text="", kind="", level="", salary="", posted=0, expires=0) -> dict | None:
    link, title = safe_link(link), _clean(title)[:200]
    if not link or not title:
        return None
    kind = kind[0] if isinstance(kind, list) and kind else kind
    return {"source": source, "title": title, "company": _clean(company)[:120], "link": link, "where": str(place or "")[:300], "text": _clean(text)[:260], "kind": KINDS.get(str(kind or "").lower().replace("-", " ").replace("_", " ").strip(), ""),
            "level": level or {"entry": "مبتدئ", "senior": "خبير"}.get(adskills.level(title), ""), "salary": salary, "posted": _when(posted), "expires": _when(expires)}


def _himalayas(session, country: str, topic: str) -> list:
    found = []
    for page in range(1, PAGES + 1):
        body = _get("https://himalayas.app/jobs/api/search", session, **{"country": country, "sort": "recent", "page": page, **({"q": topic} if topic else {})}).json()["jobs"]
        if not isinstance(body, list):
            raise ValueError("jobs")
        for j in (x for x in body if isinstance(x, dict)):
            level = j.get("seniority") if isinstance(j.get("seniority"), list) else [j.get("seniority")]
            # طلب الدولة عندهم يعيد ما يصلح لها وحدها أو للعالم كله، فالمكان محسوم
            found.append(_row("Himalayas", j.get("title"), j.get("companyName"), j.get("applicationLink"), "worldwide", j.get("excerpt"), j.get("employmentType"), next((SENIORITY[v] for v in level if v in SENIORITY), ""),
                              _pay(j.get("minSalary"), j.get("maxSalary"), j.get("currency"), j.get("salaryPeriod")), j.get("pubDate"), j.get("expiryDate")))
        if len(body) < 20:
            break
    return found


def _jobicy(session) -> list:
    return [_row("Jobicy", j.get("jobTitle"), j.get("companyName"), j.get("url"), j.get("jobGeo"), j.get("jobExcerpt"), j.get("jobType"), "", _pay(j.get("salaryMin"), j.get("salaryMax"), j.get("salaryCurrency"), j.get("salaryPeriod")),
                 j.get("pubDate"), j.get("expiryDate")) for j in _get("https://jobicy.com/api/v2/remote-jobs", session, count=100).json()["jobs"]]


def _remotive(session) -> list:
    return [_row("Remotive", j.get("title"), j.get("company_name"), j.get("url"), j.get("candidate_required_location"), adskills.focus(j.get("description")), j.get("job_type"), "", str(j.get("salary") or "")[:40], j.get("publication_date"))
            for j in _get("https://remotive.com/api/remote-jobs", session).json()["jobs"]]


def _remoteok(session) -> list:
    return [_row("Remote OK", j.get("position"), j.get("company"), j.get("url"), j.get("location"), adskills.focus(j.get("description")), "", "", _pay(j.get("salary_min"), j.get("salary_max"), "USD"), j.get("epoch"))
            for j in _get("https://remoteok.com/api", session).json() if isinstance(j, dict) and j.get("position")]


def _weworkremotely(session) -> list:
    out = []
    text = _get("https://weworkremotely.com/remote-jobs.rss", session).text
    if "<!ENTITY" in text:  # لا نفتح كيانات XML من مصدر خارجي
        raise ValueError("xml")
    for item in ElementTree.fromstring(text).iter("item"):
        read = lambda tag, item=item: (item.findtext(tag) or "").strip()
        company, _, title = read("title").partition(": ")  # العنوان عندهم «الشركة: الوظيفة»
        out.append(_row("We Work Remotely", title or company, company if title else "", read("link"), read("region") or read("country"), adskills.focus(read("description")), read("type"), posted=read("pubDate"), expires=read("expires_at")))
    return out


def _company(session, code: str) -> list:
    name = DIRECT[code]  # كلها على Greenhouse
    return [_row(name, j.get("title"), name, j.get("absolute_url"), (j.get("location") or {}).get("name"), posted=j.get("first_published") or j.get("updated_at"))
            for j in _get(f"https://boards-api.greenhouse.io/v1/boards/{code}/jobs", session).json()["jobs"]]


GENERAL = {"Jobicy": _jobicy, "Remotive": _remotive, "Remote OK": _remoteok, "We Work Remotely": _weworkremotely}


def fetch(key: tuple, session=requests) -> list:
    """key: ("Himalayas", الدولة، المجال) أو (المصدر,) أو ("@رمز الشركة",). يرفع خطأ عند أي خلل، فلا تحل نسخة ناقصة محل سليمة."""
    name = key[0]
    rows = _himalayas(session, *key[1:]) if name == "Himalayas" else _company(session, name[1:]) if name.startswith("@") else GENERAL[name](session)
    return list({r["link"]: r for r in rows if r}.values())


# ---------- النسخ المحفوظة ----------
def _refresh(key: tuple) -> None:
    try:
        rows = fetch(key)
        if key[0] != "Himalayas":  # لا نحفظ ما لا يصلح لأي دولة عربية
            rows = [r for r in rows if any(open_to(r["where"], c) for c in ARAB)]
        _memory[key] = (time.time(), rows)
        _resting.pop(key, None)
        try:
            store.keep_feed("remote2|" + "|".join(key), json.dumps(rows, ensure_ascii=False))
        except store.Error:
            pass  # النسخة في الذاكرة تكفي
    except Exception:  # خيط في الخلفية: أي خلل يعني «المصدر لا يرد الآن» ولا يصل إلى الصفحة
        _resting[key] = time.time() + REST


def _saved(key: tuple) -> None:
    try:
        when, body = store.feed("remote2|" + "|".join(key))
        if body:
            _memory[key] = (when, json.loads(body))
    except (*store.Error, ValueError):
        pass


def jobs(country: str = "EG", topic: str = "", wait: float = WAIT) -> dict:
    """{'rows': [...], 'sources': {المصدر: العدد}, 'when': أقدم نسخة معروضة أو 0, 'live': هل رد مصدر واحد على الأقل}. لا ترفع خطأ أبدًا."""
    country, topic = country if country in config.COUNTRIES else "EG", topic if topic in TOPICS else ""
    keys, now, waiting = [("Himalayas", country, topic), *((n,) for n in GENERAL), *((f"@{c}",) for c in DIRECT)], time.time(), []
    for key in keys:
        if key not in _memory:
            _saved(key)
        when = _memory.get(key, (0,))[0]
        if now - when > FRESH and now > _resting.get(key, 0):
            with _lock:
                task = _running.get(key)
                if task is None or task.done():  # طلب واحد لكل مفتاح مهما كثر الزوار
                    task = _running[key] = _pool.submit(_refresh, key)
            if not when:
                waiting.append(task)
    if waiting:
        wait_all(waiting, timeout=wait)
    pattern, seen, counts, times = re.compile(TOPICS[topic][1] or ".", re.I), {}, {}, []
    for key in sorted(keys, key=lambda k: not k[0].startswith("@")):  # إعلان الشركة نفسها يسبق نسخته في المواقع
        when, rows = _memory.get(key, (0, []))
        if when:
            times.append(when)
        for r in rows:
            fresh = r["expires"] > now if r["expires"] else r["posted"] > now - MAX_AGE * 86400
            if fresh and (key[0] == "Himalayas" or (open_to(r["where"], country) and pattern.search(r["title"]))):
                seen.setdefault((r["title"].lower(), r["company"].lower()), r)
    found = sorted(seen.values(), key=lambda r: -r["posted"])
    for r in found:
        counts[r["source"]] = counts.get(r["source"], 0) + 1
    return {"rows": found, "sources": counts, "when": min(times, default=0), "live": any(time.time() - t <= FRESH for t in times)}
