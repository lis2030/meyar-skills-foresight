"""مستودع الوظائف المفتوحة: يُجمع من صفحات التوظيف الرسمية للشركات عبر واجهاتها العامة، ويُقرأ كل إعلان مرة واحدة.

- المصادر واجهات عامة تنشرها أنظمة التوظيف نفسها بلا تسجيل دخول. لا نسحب من مواقع تمنع ذلك.
- لا نحفظ نص الإعلان كاملًا: المسمى والشركة والمكان والتواريخ ومقتطف قصير والمهارات المذكورة، والتقديم على موقع الشركة.
- الإعلان يختفي لحظة العرض إذا مر تاريخ إغلاقه، أو اختفى من صفحة الشركة، أو زاد عمره على MAX_AGE بلا تاريخ إغلاق. ويبقى سطره للإحصاء.
- الجمع في خيط واحد في الخلفية. الصفحة لا تنتظره، وعطل شركة لا يمس غيرها.
"""
import html
import json
import re
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone

import requests

import config
from engine import adskills, store
from engine.thesaurus_search import redact_contacts

VERSION = 2  # ارفعه عند تغيير طريقة القراءة، فتُقرأ الإعلانات المحفوظة من جديد
FRESH, REST, MAX_AGE, DETAILS = 12 * 3600, 600, 60, 3000  # ثواني التحديث، والراحة بعد فشل كامل، وأقصى عمر بالأيام، وأقصى صفحات تفاصيل في المرة
ARAB = {"eg": ("egypt", "cairo", "giza", "alexandria"), "sa": ("saudi arabia", "ksa", "riyadh", "jeddah", "dammam", "khobar", "neom"),
        "ae": ("united arab emirates", "uae", "dubai", "abu dhabi", "sharjah"), "qa": ("qatar", "doha"), "kw": ("kuwait",), "bh": ("bahrain", "manama"), "om": ("oman", "muscat"),
        "jo": ("jordan", "amman"), "ma": ("morocco", "casablanca", "rabat"), "tn": ("tunisia", "tunis"), "dz": ("algeria", "algiers"), "lb": ("lebanon", "beirut"), "iq": ("iraq", "baghdad", "erbil"),
        "ly": ("libya", "tripoli"), "ps": ("palestine", "palestinian territories", "gaza", "west bank", "ramallah"), "sy": ("syria", "syrian arab republic", "damascus"), "ye": ("yemen", "aden", "sanaa"), "sd": ("sudan", "khartoum")}
ISO3 = {"EGY": "eg", "SAU": "sa", "ARE": "ae", "QAT": "qa", "KWT": "kw", "BHR": "bh", "OMN": "om", "JOR": "jo", "MAR": "ma", "TUN": "tn", "DZA": "dz", "LBN": "lb", "IRQ": "iq", "LBY": "ly", "PSE": "ps", "SYR": "sy", "YEM": "ye", "SDN": "sd"}
# (النظام، رمز الشركة، اسمها). كل رمز هنا فُتح فعليًا يوم 1 يناير 2027. لإضافة شركة: سطر واحد
BOARDS = [
    ("smartrecruiters", "AccorHotel", "Accor"), ("smartrecruiters", "DeliveryHero", "Delivery Hero"), ("smartrecruiters", "AECOM2", "AECOM"), ("smartrecruiters", "SGS", "SGS"),
    ("smartrecruiters", "Devoteam", "Devoteam"), ("smartrecruiters", "BoschGroup", "Bosch"), ("smartrecruiters", "TurnerTownsend", "Turner & Townsend"), ("smartrecruiters", "AbbVie", "AbbVie"),
    ("smartrecruiters", "NielsenIQ", "NielsenIQ"), ("smartrecruiters", "Nagarro1", "Nagarro"),
    ("greenhouse", "careem", "Careem"), ("greenhouse", "tamara", "Tamara"), ("greenhouse", "canonical", "Canonical"), ("greenhouse", "databricks", "Databricks"),
    ("greenhouse", "cloudflare", "Cloudflare"), ("greenhouse", "okx", "OKX"), ("greenhouse", "binance", "Binance"), ("greenhouse", "scaleai", "Scale AI"),
    ("greenhouse", "jumia", "Jumia"), ("ashby", "thndr", "Thndr"), ("lever", "Bosta", "Bosta"),  # Lever يفرّق بين الحروف الكبيرة والصغيرة
    ("lever", "soum", "Soum"), ("lever", "infinitepl", "Infinite PL"), ("lever", "palantir", "Palantir"),
    ("workable", "foodics", "Foodics"), ("workable", "optasia", "Optasia"), ("workable", "paymob", "Paymob"), ("workable", "vezeeta", "Vezeeta"), ("workable", "instabug", "Instabug"),
    # حسابات قائمة، وبعضها بلا إعلانات معلنة الآن. تظهر وظائفها وحدها متى نُشرت
    *(("workable", code, name) for code, name in (("breadfast", "Breadfast"), ("maxab", "MaxAB"), ("tabby", "Tabby"), ("salla", "Salla"), ("zid", "Zid"), ("jahez", "Jahez"), ("edraak", "Edraak"),
                                                   ("fawry", "Fawry"), ("eva-pharma", "EVA Pharma"), ("hassan-allam", "Hassan Allam"), ("hungerstation", "HungerStation"))),
    ("recruitee", "astrolabs", "AstroLabs"),
]
RELIEF = ("reliefweb", "un", "ReliefWeb")  # يحتاج اسم تطبيق معتمدًا منهم: RELIEFWEB_APPNAME في الأسرار
_state = {"thread": None, "rest": 0.0, "ads": None, "read": 0.0, "relief": ""}
_lock = threading.Lock()


# ---------- القراءة من المصدر ----------
def use(relief: str) -> None:
    _state["relief"] = re.sub(r"[^\w.-]", "", relief or "")[:80]


def boards() -> list:
    return BOARDS + ([RELIEF] if _state["relief"] else [])


def _ask(url: str, session, **params):
    reply = session.get(url, params=params, timeout=(4, 20), headers={"User-Agent": f"Nawa/{config.VERSION}"}, allow_redirects=False)
    if reply.status_code != 200:
        raise ValueError(f"status {reply.status_code}")
    return reply.json()


def _plain(text) -> str:
    text = html.unescape(html.unescape(str(text or "")))  # Greenhouse يرمّز الوسوم مرتين
    return " ".join(re.sub(r"<[^>]+>", " ", text).split())


def _day(value) -> str:
    """أي صيغة تاريخ -> YYYY-MM-DD، أو نص فارغ. لا نخمّن تاريخًا."""
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000, timezone.utc).date().isoformat()
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date().isoformat()
    except (ValueError, OSError, OverflowError):
        return ""


def country_of(*places) -> str:
    """كود الدولة العربية من نص المكان، أو فارغ."""
    text = " " + re.sub(r"[^a-z ]", " ", " ".join(str(p or "") for p in places).lower()).replace("south sudan", " ") + " "
    return next((code for code, names in ARAB.items() if any(f" {n} " in " ".join(text.split()).join("  ") for n in names)), "")


def _ad(board: tuple, ident, title, country, city, link, posted, closes="", said="", text=None, company="") -> dict | None:
    title, link = _plain(title)[:200], store.safe_link(link)
    if not (title and link and country in ARAB):
        return None
    ad = {"id": f"{board[0]}:{board[1]}:{ident}:{country}"[:200], "board": f"{board[0]}:{board[1]}", "company": _plain(company or board[2])[:120], "title": title, "country": country,
          "city": _plain(city)[:80], "link": link, "posted": _day(posted), "closes": _day(closes), "said": str(said or "")[:40]}
    return read(ad, text)


def read(ad: dict, text) -> dict:
    """يضيف ما نفهمه من الإعلان. بلا نص نكتفي بالمسمى، ويبقى detailed=0."""
    body = adskills.focus(text)
    need, found = adskills.years(body), adskills.skills(f"{ad['title']}. {body}") if body else []
    return {**ad, "field": adskills.field(ad["title"], found), "level": adskills.level(ad["title"], ad["said"], need), "years": need,
            "skills": json.dumps(found, ensure_ascii=False), "text": redact_contacts(" ".join(body.split()))[:240], "detailed": VERSION if body else 0}


def _smartrecruiters(board: tuple, session) -> tuple:
    """طلب لكل دولة. إن فشلت دولة بقيت إعلاناتها السابقة كما هي."""
    rows, whole = [], True
    for code in ARAB:
        try:
            offset = 0
            while True:
                page = _ask(f"https://api.smartrecruiters.com/v1/companies/{board[1]}/postings", session, country=code, limit=100, offset=offset)
                for p in page["content"]:
                    fields = {f.get("fieldLabel"): f.get("valueLabel") for f in p.get("customField") or [] if isinstance(f, dict)}
                    hotel = next((v for k, v in fields.items() if str(k).startswith("Hotel Region") and v), "")
                    brand = fields.get("Brands") or ""
                    brand = brand if brand.lower() not in ("", board[1].lower(), (p.get("company") or {}).get("name", "").lower()) else ""
                    place = p.get("location") or {}
                    rows.append(_ad(board, p["id"], p["name"], str(place.get("country") or code).lower(), place.get("city"), f"https://jobs.smartrecruiters.com/{board[1]}/{p['id']}", p.get("releasedDate"),
                                    p.get("unpublishOn"), (p.get("experienceLevel") or {}).get("label"), company=hotel or brand))
                offset += 100
                if offset >= page["totalFound"] or not page["content"]:
                    break
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
            whole = False
    return rows, whole


def _greenhouse(board: tuple, session) -> tuple:
    jobs = _ask(f"https://boards-api.greenhouse.io/v1/boards/{board[1]}/jobs", session, content="true")["jobs"]
    return [_ad(board, j["id"], j["title"], country_of(place), str(place).split(",")[0], j.get("absolute_url"), j.get("first_published") or j.get("updated_at"), j.get("application_deadline") or "",
                text=j.get("content")) for j in jobs for place in [(j.get("location") or {}).get("name") or ""]], True


def _lever(board: tuple, session) -> tuple:
    out = []
    for j in _ask(f"https://api.lever.co/v0/postings/{board[1]}", session, mode="json"):
        place = (j.get("categories") or {}).get("location") or ""
        body = " ".join([j.get("descriptionPlain") or "", *(f"{x.get('text')}: {x.get('content')}" for x in j.get("lists") or []), j.get("additionalPlain") or ""])
        out.append(_ad(board, j["id"], j["text"], country_of(place, j.get("country") if len(str(j.get("country") or "")) > 2 else "") or str(j.get("country") or "").lower(),
                       re.split(r"[,/]", place)[0], j.get("hostedUrl"), j.get("createdAt"), text=body))
    return out, True


def _workable(board: tuple, session) -> tuple:
    jobs = _ask(f"https://apply.workable.com/api/v1/widget/accounts/{board[1]}", session, details="true")["jobs"]
    return [_ad(board, j["shortcode"], j["title"], country_of(j.get("country")), j.get("city"), j.get("url"), j.get("published_on"), said=j.get("experience"), text=j.get("description")) for j in jobs], True


def _ashby(board: tuple, session) -> tuple:
    out = []
    for j in _ask(f"https://api.ashbyhq.com/posting-api/job-board/{board[1]}", session)["jobs"]:
        place = (j.get("address") or {}).get("postalAddress") or {}
        if j.get("isListed") is not False:
            out.append(_ad(board, j["id"], j["title"], country_of(place.get("addressCountry")) or country_of(j.get("location")), place.get("addressLocality") or "", j.get("jobUrl"), j.get("publishedAt"),
                           text=j.get("descriptionHtml")))
    return out, True


def _recruitee(board: tuple, session) -> tuple:
    return [_ad(board, j["id"], j["title"], str(j.get("country_code") or "").lower(), j.get("city"), j.get("careers_url"), str(j.get("published_at") or "")[:10], str(j.get("close_at") or "")[:10],
                text=f"{j.get('description') or ''}<p>Requirements</p>{j.get('requirements') or ''}") for j in _ask(f"https://{board[1]}.recruitee.com/api/offers/", session)["offers"]], True


def _reliefweb(board: tuple, session) -> tuple:
    """وظائف المنظمات الدولية. كل إعلان له تاريخ إغلاق، والرابط إلى صفحته على ReliefWeb."""
    found = _ask("https://api.reliefweb.int/v2/jobs", session, **{"appname": _state["relief"], "preset": "latest", "limit": 1000, "filter[field]": "country.iso3", "filter[value][]": [k.lower() for k in ISO3],
                 "fields[include][]": ["title", "url", "body-html", "source.shortname", "source.name", "country.iso3", "city.name", "date.created", "date.closing", "experience.name"]})["data"]
    out = []
    for item in found:
        f = item["fields"]
        where = next((ISO3[str(c.get("iso3") or "").upper()] for c in f.get("country") or [] if str(c.get("iso3") or "").upper() in ISO3), "")
        owner, dates = (f.get("source") or [{}])[0], f.get("date") or {}
        young = any(str(e.get("name") or "").startswith("0-2") for e in f.get("experience") or [])
        out.append(_ad(board, item["id"], f.get("title"), where, ((f.get("city") or [{}])[0]).get("name"), f.get("url"), dates.get("created"), dates.get("closing"), "entry" if young else "",
                       text=f.get("body-html"), company=owner.get("shortname") or owner.get("name") or ""))
    return out, True


READERS = {"ashby": _ashby, "recruitee": _recruitee, "reliefweb": _reliefweb, "smartrecruiters": _smartrecruiters, "greenhouse": _greenhouse, "lever": _lever, "workable": _workable}


def fetch(board: tuple, session=requests) -> tuple:
    """(إعلانات الشركة في الدول العربية، هل القائمة كاملة؟)."""
    rows, whole = READERS[board[0]](board, session)
    return list({r["id"]: r for r in rows if r}.values()), whole


def detail(ad: dict, session=requests) -> dict:
    """نص إعلان SmartRecruiters من صفحته، لأن القائمة لا تحمله. نترك وصف الشركة لأنه ليس من متطلبات الوظيفة."""
    _, company, ident, _ = ad["id"].split(":")
    page = _ask(f"https://api.smartrecruiters.com/v1/companies/{company}/postings/{ident}", session)
    parts = (page.get("jobAd") or {}).get("sections") or {}
    text = " ".join(str((parts.get(k) or {}).get("text") or "") for k in ("jobDescription", "qualifications"))
    extra = str((parts.get("additionalInformation") or {}).get("text") or "")  # هنا قوالب الشركة، فنأخذ منها اللغات فقط
    text += " ".join(re.findall(r"<(?:p|li)[^>]*>(?:(?!</).){0,90}(?:Arabic|English|French|German)(?:(?!</).){0,60}</", extra))
    return {**read(ad, text), "detailed": VERSION}


# ---------- التحديث في الخلفية ----------
def refresh(only: list | None = None, session=requests) -> dict:
    """يجمع كل الشركات ثم يقرأ الإعلانات الجديدة. يعيد {رمز الشركة: عددها أو None عند التعذر}."""
    status, today = {}, date.today().isoformat()
    with ThreadPoolExecutor(max_workers=6, thread_name_prefix="market") as pool:
        tasks = {pool.submit(fetch, b, session): b for b in only or boards()}
        for task in as_completed(tasks):
            name = ":".join(tasks[task][:2])
            try:
                rows, whole = task.result()
            except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
                status[name] = None
                continue
            status[name] = len(rows) if rows or whole else None
            store.keep_ads(rows, today)
            if whole:
                store.close_ads(name, today)
            _state["read"] = 0.0
        waiting = [a for a in store.ads_waiting(DETAILS, VERSION) if is_open(a)]
        batch, tasks = [], [pool.submit(detail, a, session) for a in waiting]
        for task in as_completed(tasks):
            try:
                batch.append(task.result())
            except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
                continue
            if len(batch) >= 50:
                store.keep_ads(batch, today)
                batch = []
        store.keep_ads(batch, today)
    _state["read"] = 0.0
    if any(v is not None for v in status.values()):
        store.keep_feed(f"market{VERSION}", json.dumps(status))
    return status


def _work() -> None:
    try:
        if not any(v is not None for v in refresh().values()):
            _state["rest"] = time.time() + REST
    except Exception:  # خيط خلفي: العطل يعني «نعيد المحاولة لاحقًا» ولا يصل إلى الصفحة
        _state["rest"] = time.time() + REST


def start() -> bool:
    """يبدأ التحديث إن حان وقته، ويعود فورًا. True أثناء الجمع."""
    with _lock:
        if _state["thread"] and _state["thread"].is_alive():
            return True
        if time.time() < _state["rest"] or time.time() - updated()[0] < FRESH:
            return False
        _state["thread"] = threading.Thread(target=_work, name="market", daemon=True)
        _state["thread"].start()
        return True


def updated() -> tuple:
    """(وقت آخر جمع أو 0، حالة كل شركة)."""
    try:
        when, body = store.feed(f"market{VERSION}")
        return when, json.loads(body) if body else {}
    except (*store.Error, ValueError):
        return 0.0, {}


# ---------- العرض ----------
def is_open(ad: dict, today: date | None = None) -> bool:
    day = (today or date.today())
    if ad.get("closed"):
        return False
    if ad["closes"]:
        return ad["closes"] >= day.isoformat()
    return bool(ad["posted"]) and ad["posted"] >= (day - timedelta(days=MAX_AGE)).isoformat()


def ads() -> list:
    """الإعلانات المفتوحة، الأحدث أولًا، والمكرر في المدينة نفسها مرة واحدة. بيانات عامة مشتركة بين الزوار."""
    if _state["ads"] is None or time.time() - _state["read"] > 300:
        try:
            rows = store.open_ads()
        except store.Error:
            return [a for a in _state["ads"] or [] if is_open(a)]
        for a in rows:
            a["skills"] = json.loads(a["skills"] or "[]")
        _state.update(ads=rows, read=time.time())
    seen = {}
    for a in _state["ads"]:
        if is_open(a):
            seen.setdefault((a["title"].lower(), a["company"].lower(), a["city"].lower(), a["country"]), a)
    return list(seen.values())


def match(ad: dict, owned: set) -> tuple:
    """(ما يعرفه، ما ينقصه) من المهارات التي ذكرها الإعلان."""
    return [s for s in ad["skills"] if s in owned], [s for s in ad["skills"] if s not in owned]


def pulse(rows: list) -> dict:
    """عدّ مباشر للإعلانات المعروضة. لا نسب على إعلانات لم نقرأ نصها."""
    read_ads = [a for a in rows if a["detailed"]]
    count = Counter(s for a in read_ads for s in a["skills"])
    return {"ads": len(rows), "read": len(read_ads), "companies": len({a["company"] for a in rows}), "skills": [(s, n) for s, n in count.most_common() if s not in adskills.SOFT],
            "soft": [(s, n) for s, n in count.most_common() if s in adskills.SOFT], "fields": Counter(a["field"] for a in rows).most_common(), "countries": Counter(a["country"] for a in rows).most_common(),
            "entry": sum(a["level"] == "entry" for a in rows)}


def weekly() -> list:
    """عدد الإعلانات الجديدة في كل أسبوع منذ بدأنا الجمع: [(أول الأسبوع، العدد)]. يشمل ما أُغلق."""
    try:
        return store.ads_by_week()
    except store.Error:
        return []
