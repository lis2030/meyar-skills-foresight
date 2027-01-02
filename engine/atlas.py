"""دليل المهن: نحو 3,000 مهنة من ESCO، ومعها البرامج من O*NET، والاتجاه الدولي، ومؤشر محلي لمصر.

كل مصدر يجيب عن سؤال واحد، ولا نشتق حكمًا على الطلب من ESCO أو O*NET. البيانات يبنيها prep_atlas.py.
"""
import csv
import gzip
from collections import Counter
from difflib import get_close_matches
from functools import lru_cache

import config
from engine import isced
from engine.common import _strip_prefix, normalize_ar

DIR = config.ROOT / "data" / "atlas"
SOURCES = {
    "esco": ("ESCO، المفوضية الأوروبية", "https://esco.ec.europa.eu/en/classification/occupation_main"),
    "onet": ("O*NET 31.1 Database، وزارة العمل الأمريكية", "https://www.onetcenter.org/database.html"),
    "us": ("مكتب إحصاءات العمل الأمريكي", "https://www.bls.gov/emp/tables/emp-by-detailed-occupation.htm"),
    "eu": ("المفوضية الأوروبية، من توقعات Cedefop", "https://op.europa.eu/webpub/empl/esde-2023/chapters/table-a-2.html"),
    "egypt": ("آفاق المهن والتوظيف، وزارة التخطيط", "https://occupational-outlook.mped.gov.eg/"),
}
NOTICE = ("This service uses the ESCO classification of the European Commission. هذه نسخة معدّلة: اخترنا المهارات المعروضة وصوّبنا بعض ترجماتها. "
          "البرامج من O*NET 31.1 Database لوزارة العمل الأمريكية (USDOL/ETA)، برخصة CC BY 4.0، بعد اختصار، ولم تعتمد الوزارة هذا التعديل. "
          "الاتجاه الدولي من إسقاطات مكتب إحصاءات العمل الأمريكي 2025–2035 ومؤشر المفوضية الأوروبية حتى 2035، ومطابقة أسماء المهن من إعداد نواة.")
AVERAGE = 3.5  # نمو كل المهن في الولايات المتحدة 2025–2035، بيان المكتب في 27 أغسطس 2026
# مؤشر التوسع في الوظائف حتى 2035 (من 1 إلى 4) لمجموعات ISCO ذات الرقمين: المفوضية الأوروبية ESDE 2023، الجدول A.2
EUROPE = {"11": 2, "12": 3, "13": 3, "14": 2, "21": 4, "22": 3, "23": 2, "24": 4, "25": 4, "26": 3, "31": 2, "32": 3, "33": 3, "34": 4, "35": 3,
          "41": 2, "42": 3, "43": 2, "44": 1, "51": 3, "52": 2, "53": 3, "54": 2, "61": 1, "62": 1, "63": 1, "71": 2, "72": 2, "73": 2, "74": 2,
          "75": 2, "81": 2, "82": 3, "83": 2}
EXPANSION = {1: ("توسع ضعيف", "down"), 2: ("توسع محدود", "slow"), 3: ("توسع جيد", "up"), 4: ("توسع قوي", "up")}
# توقع آفاق: (الكلمة المختصرة، النغمة)
FORECAST = {
    "نمو أسرع بكثير من المتوسط": ("تنمو بسرعة", "up"), "نمو أسرع إلى حد ما من المتوسط": ("تنمو فوق المتوسط", "up"),
    "نمو أبطأ إلى حد ما من المتوسط": ("تنمو ببطء", "slow"), "نمو أبطأ بكثير من المتوسط": ("تنمو ببطء شديد", "slow"),
    "انكماش": ("تتراجع", "down"),
}


# مهنة الدليل -> وظيفة نواة صاحبة الدليل العالمي (مطابقة أعددناها يدويًا، للمسمى نفسه فقط)
WORLD = {"data scientist": "bigdata", "software developer": "software", "user interface designer": "ux", "solar energy technician": "solar",
         "specialist nurse": "nurse", "advanced nurse practitioner": "nurse", "architect": "architect", "translator": "translator",
         "graphic designer": "graphic", "art director": "artdirector", "event manager": "events", "digital games designer": "games",
         "data entry clerk": "dataentry", "bank teller": "teller", "secretary": "secretary", "bookkeeper": "bookkeeper",
         "payroll clerk": "bookkeeper", "digital printer": "print", "writer": "writer"}
# مهن يسأل عنها الطلاب كثيرًا، تتقدم عند تساوي نتائج البحث
COMMON = {"accountant", "general practitioner", "specialised doctor", "pharmacist", "civil engineer", "electrical engineer", "mechanical engineer",
          "secondary school teacher", "primary school teacher", "lawyer", "journalist", "translator", "graphic designer", "software developer",
          "web developer", "nurse responsible for general care", "librarian", "psychologist", "social worker", "marketing manager", "architect",
          "agronomist", "chemist", "physiotherapist", "data analyst", "bank teller", "human resources manager", "tourist guide", "economist"}
FAMILIAR = COMMON | {
    "interior designer", "photographer", "animator", "fashion designer", "writer", "archaeologist", "historian", "interpreter",
    "art director", "video and motion picture director", "music teacher", "composer", "event manager", "tour operator manager",
    "accommodation manager", "chef", "cook", "flight attendant", "travel agent", "industrial engineer", "electronics engineer",
    "telecommunications engineer", "chemical engineer", "biomedical engineer", "automotive engineer", "petroleum engineer", "electrician",
    "urban planner", "landscape architect", "financial analyst", "business analyst", "investment adviser", "tax advisor", "sales manager",
    "supply chain manager", "public relations officer", "dental practitioner", "specialist nurse", "dietitian", "diagnostic radiographer",
    "midwife", "optometrist", "speech and language therapist", "early years teacher", "special educational needs teacher",
    "instructional designer", "e-learning developer", "educational counsellor", "curriculum administrator", "biologist", "physicist",
    "mathematician", "statistician", "geologist", "environmental scientist", "microbiologist", "biochemist", "specialised veterinarian",
    "agricultural technician", "horticulture production manager", "food technologist", "agricultural engineer", "database administrator",
    "ICT network engineer", "data scientist", "user interface designer", "artificial intelligence engineer", "cybersecurity risk manager",
    "ethical hacker", "ICT security technician", "digital games developer", "archivist", "sociologist", "political scientist", "presenter",
    "anthropologist"}  # تظهر أولًا في صفحة المجال
# كلمات يكتبها الطالب وليست في التصنيف
SAY = {"دكتور": "طبيب", "صيدلي": "صيدلاني", "مبرمج": "مطور برمجيات", "كاتب محتوي": "كاتب", "معلم": "مدرس", "اعلامي": "صحفي", "جرافيك": "مصمم جرافيك",
       "تصميم جرافيك": "مصمم جرافيك", "برمجه": "مطور برمجيات", "محاسبه": "محاسب", "تمريض": "ممرض", "ترجمه": "مترجم", "محاماه": "محام", "محامي": "محام",
       "صحافه": "صحفي", "تسويق": "مدير التسويق", "صيدله": "صيدلاني", "طب": "طبيب", "مكتبات": "أمين مكتبة", "عماره": "مهندس معماري", "هندسه مدنيه": "مهندس مدني"}


def rows(name: str) -> list:
    path = DIR / name
    opened = gzip.open(path, "rt", encoding="utf-8", newline="") if name.endswith(".gz") else open(path, encoding="utf-8", newline="")
    with opened as handle:
        return list(csv.DictReader(handle))


@lru_cache(maxsize=1)
def jobs() -> dict:
    out = {}
    for row in rows("occupations.csv.gz"):
        row["must"], row["extra"] = (tuple(map(int, row[k].split())) for k in ("must", "extra"))
        row["tools"] = tuple(t for t in row["tools"].split("|") if t)
        row["keys"] = tuple(_key(s) for s in row.pop("search").split("|"))
        out[row["id"]] = row
    return out


@lru_cache(maxsize=1)
def skills() -> list:
    """الفهرس هو رقم المهارة."""
    return rows("skills.csv.gz")


@lru_cache(maxsize=1)
def _spread() -> Counter:
    """عدد المهن التي تعدّ المهارة أساسية. الأقل انتشارًا أدل على المهنة."""
    return Counter(s for job in jobs().values() for s in job["must"])


@lru_cache(maxsize=1)
def _egypt() -> dict:
    return {row["isco"]: row for row in rows("egypt.csv")}


def egypt_group(isco: str) -> dict | None:
    return _egypt().get(isco)


def egypt_groups() -> list:
    return list(_egypt().values())


def _first(job: dict) -> tuple:
    """ترتيب العرض: المهن الشائعة بين الطلاب، ثم التي لها رقم دولي، ثم الباقي."""
    return job["en"] not in COMMON, job["en"] not in FAMILIAR, not trend(job), not job["isco"].startswith("2"), len(job["ar"])


@lru_cache(maxsize=1)
def common_first() -> list:
    return sorted(jobs().values(), key=_first)


@lru_cache(maxsize=1)
def _twins() -> set:
    return {name for name, n in Counter(job["ar"] for job in jobs().values()).items() if n > 1}


def label(job: dict) -> str:
    """الاسم في القوائم. المهنتان بالاسم نفسه يميزهما الاسم الإنجليزي."""
    return f'{job["ar"]} ({job["en"]})' if job["ar"] in _twins() else job["ar"]


@lru_cache(maxsize=1)
def size() -> dict:
    """أعداد الدليل كما هي في البيانات، فلا يُكتب رقم باليد."""
    used = {s for job in jobs().values() for s in (*job["must"], *job["extra"])}
    each = sorted(len(job["must"]) for job in jobs().values())
    return {"jobs": len(jobs()), "specialties": len(by_specialty()), "skills": len(used), "must": each[len(each) // 2],
            "tools": len({t for job in jobs().values() for t in job["tools"]})}


@lru_cache(maxsize=1)
def by_field() -> dict:
    """كود المجال العريض -> مهنه. المهن الشائعة بين الطلاب أولًا."""
    out = {}
    for job in jobs().values():
        for code in dict.fromkeys(tag[:2] for tag in isced.split_tags(isced.from_isco(job["isco"]))):
            out.setdefault(code, []).append(job)
    return {code: sorted(found, key=_first) for code, found in out.items()}


@lru_cache(maxsize=1)
def _trends() -> dict:
    return {row["en"]: row for row in rows("world.csv")}


def trend(job: dict) -> dict | None:
    """اتجاه عدد الوظائف 2025–2035 لأقرب مهنة أمريكية. المطابقة يدوية ولمهن محددة، والباقي بلا رقم."""
    row = _trends().get(job["en"])
    if not row:
        return None
    change = float(row["change"])
    word, tone = ("تنمو أسرع من المتوسط", "up") if change > AVERAGE else ("تتراجع", "down") if change <= -1 else ("نمو بطيء أو ثبات", "slow")
    return {"title": row["title"], "workers": float(row["workers"]), "change": change, "word": word, "tone": tone}


def europe(job: dict) -> tuple | None:
    """(الدرجة من 4، الكلمة، النغمة) للمجموعة الأوسع التي تنتمي إليها المهنة."""
    level = EUROPE.get(job["isco"][:2])
    return (level, *EXPANSION[level]) if level else None


# ---------- التخصصات ----------
# كلمات الطلاب وأسماء الأقسام -> التخصص في ISCED-F
SPECIALTY = {
    "0111": "تربية مناهج طرق تدريس علم نفس تربوي تكنولوجيا التعليم", "0112": "رياض أطفال طفولة مبكرة", "0113": "تعليم ابتدائي تربية أساسي", "0114": "مدرس لغة عربية|مدرس رياضيات|تربية عام|معلم مادة",
    "0211": "إعلام إذاعة وتليفزيون|سينما|مونتاج|رسوم متحركة|تصميم جرافيك|جرافيك|وسائط متعددة|تصوير", "0212": "ديكور|تصميم داخلي|أزياء|تصميم صناعي|فنون تطبيقية",
    "0213": "فنون جميلة|نحت|رسم|تربية فنية", "0214": "حرف|خزف|نجارة|حلي", "0215": "موسيقى|مسرح|تمثيل|تربية موسيقية|باليه", "0221": "أصول دين|شريعة|دعوة|لاهوت|دراسات إسلامية",
    "0222": "تاريخ|آثار|ترميم|إرشاد سياحي تاريخ", "0223": "فلسفة|منطق", "0231": "لغات|ألسن|إنجليزي|فرنساوي|ألماني|ترجمة", "0232": "لغة عربية|أدب|آداب|لغويات|دار علوم",
    "0311": "اقتصاد", "0312": "علوم سياسية|سياسة|علاقات دولية", "0313": "علم نفس|نفسية", "0314": "اجتماع|علم اجتماع|أنثروبولوجيا|جغرافيا", "0321": "إعلام|صحافة|علاقات عامة وإعلام",
    "0322": "مكتبات|معلومات|أرشيف|وثائق|متاحف", "0411": "محاسبة|تجارة|ضرائب|مراجعة", "0412": "تمويل|بنوك|تأمين|استثمار|بورصة", "0413": "إدارة أعمال|إدارة|موارد بشرية|لوجستيات|نظم معلومات إدارية",
    "0414": "تسويق|إعلان|علاقات عامة", "0415": "سكرتارية|أعمال مكتبية", "0416": "مبيعات|تجارة إلكترونية", "0421": "حقوق|قانون|محاماة",
    "0511": "أحياء|علم حيوان|نبات|ميكروبيولوجي|بيولوجي", "0512": "كيمياء حيوية|بيوتكنولوجي|تكنولوجيا حيوية|وراثة", "0521": "بيئة|علوم بيئية", "0522": "محميات|حياة برية", "0531": "كيمياء",
    "0532": "جيولوجيا|أرصاد|جغرافيا طبيعية", "0533": "فيزياء|فلك", "0541": "رياضيات|رياضة بحتة", "0542": "إحصاء|اكتواري",
    "0611": "حاسب آلي|استخدام كمبيوتر", "0612": "شبكات|قواعد بيانات|أمن سيبراني|أمن معلومات", "0613": "حاسبات ومعلومات|علوم حاسب|كمبيوتر ساينس|برمجة|نظم معلومات|ذكاء اصطناعي|هندسة برمجيات|بيانات",
    "0711": "هندسة كيميائية|بتروكيماويات", "0712": "هندسة بيئية", "0713": "هندسة كهربائية|كهرباء|طاقة|طاقة شمسية|قوى", "0714": "إلكترونيات|اتصالات|ميكاترونكس|تحكم|هندسة طبية",
    "0715": "ميكانيكا|هندسة ميكانيكية|هندسة إنتاج|إنتاج", "0716": "سيارات|طيران|هندسة بحرية|سفن", "0721": "علوم أغذية|تصنيع غذائي|ألبان", "0722": "بلاستيك|زجاج|ورق|أخشاب", "0723": "غزل ونسيج|ملابس",
    "0724": "بترول|تعدين|مناجم", "0731": "عمارة|هندسة معمارية|تخطيط عمراني", "0732": "مدني|هندسة مدنية|إنشاءات|بناء|طرق وكباري|مساحة",
    "0811": "زراعة|محاصيل|إنتاج حيواني|دواجن", "0812": "بساتين|حدائق", "0821": "غابات", "0831": "ثروة سمكية|أسماك|استزراع", "0841": "بيطري|طب بيطري",
    "0911": "أسنان|طب أسنان|فم وأسنان", "0912": "طب|طب بشري|طب وجراحة", "0913": "تمريض|قبالة|توليد", "0914": "أشعة|تحاليل|مختبرات|علوم صحية", "0915": "علاج طبيعي|تخاطب|تغذية|تأهيل|بصريات", "0916": "صيدلة|فارم دي",
    "0917": "أعشاب|طب تكميلي", "0921": "مسنين|ذوي إعاقة", "0922": "حضانات|رعاية أطفال", "0923": "خدمة اجتماعية|إرشاد نفسي",
    "1012": "تجميل|كوافير", "1013": "فنادق|سياحة وفنادق|طبخ|شيف|مطاعم", "1014": "تربية رياضية|رياضة|علوم رياضة", "1015": "سياحة|إرشاد سياحي|سفر", "1022": "سلامة مهنية|صحة مهنية",
    "1032": "أمن|شرطة|حماية مدنية|إطفاء", "1041": "نقل|ملاحة|طيار|قيادة",
}
EXAMPLES = {  # ما يظهر تحت اسم المجال في الرئيسية
    "01": "رياض أطفال، تربية، مناهج", "02": "تاريخ، لغات، موسيقى، تصميم", "03": "علم نفس، صحافة، مكتبات", "04": "محاسبة، تسويق، إدارة، حقوق", "05": "كيمياء، أحياء، رياضيات",
    "06": "برمجة، شبكات، بيانات", "07": "مدني، كهرباء، ميكانيكا، عمارة، بترول", "08": "محاصيل، أسماك، بيطري", "09": "طب، صيدلة، تمريض، أسنان", "10": "فنادق، رياضة، سفر، نقل"}


@lru_cache(maxsize=1)
def by_specialty() -> dict:
    """كود التخصص الدقيق -> مهنه. التخصص بلا مهنة مرتبطة لا يظهر."""
    out = {}
    for job in jobs().values():
        for code in isced.split_tags(isced.from_isco(job["isco"])):
            if len(code) == 4:
                out.setdefault(code, []).append(job)
    return {code: sorted(out[code], key=_first) for code in isced.DETAILED if code in out}


def find_specialty(text: str, limit: int = 6) -> list:
    """أكواد التخصصات الأقرب لما كتبه الطالب، الأقرب أولًا."""
    asked = _key(text).split()
    asked = [w for w in asked if w not in ("كليه", "قسم", "هندسه", "علوم", "علم", "بكالوريوس", "ليسانس")] or asked
    if not asked or len("".join(asked)) < 2:
        return []
    found = []
    for code in by_specialty():
        names = [_key(n) for n in (isced.FIELDS[code], *SPECIALTY.get(code, "").split("|"))]
        words = {w for n in names for w in n.split()}
        full = _key(text) in names
        hits = sum(any(w == a or (len(a) > 3 and (w.startswith(a) or a.startswith(w) and len(w) > 3)) for w in words) for a in asked)
        if hits:
            found.append((-full, -hits / len(asked), -len(by_specialty()[code]), code))
    if not found:  # خطأ إملائي
        every = {w: code for code in by_specialty() for n in (isced.FIELDS[code], *SPECIALTY.get(code, "").split("|")) for w in _key(n).split()}
        found = [(0, 0, 0, every[w]) for a in asked for w in get_close_matches(a, every, 3, .72)]
    return list(dict.fromkeys(code for *_, code in sorted(found)))[:limit]


BROAD_SAY = {"هندسه": "07", "علوم": "05", "طب وصيدله": "09", "صحه": "09", "تربيه": "01", "تعليم": "01", "اداب": "02", "فنون": "02", "تجاره": "04", "زراعه": "08",
             "تكنولوجيا": "06", "حاسبات": "06", "سياحه وفنادق": "10", "اعمال": "04"}


def find_field(text: str) -> str:
    """كلمة عامة مثل «هندسة» تعني المجال كله."""
    said = " ".join(normalize_ar(text).replace("كليه", "").split())
    return BROAD_SAY.get(said, BROAD_SAY.get(_key(said), ""))


def knowledge(code: str, limit: int = 14) -> list:
    """معارف ESCO المصنفة في هذا التخصص، الأكثر طلبًا بين المهن أولًا."""
    found = [s for s in skills() if s["field"] == code and s["en"] != "types of spa" and _spread()[int(s["id"])]]
    return sorted(found, key=lambda s: -_spread()[int(s["id"])])[:limit]


def egypt(job: dict) -> dict | None:
    """بيانات مصر لمجموعة المهنة (أربعة أرقام)، وليست للمسمى الدقيق نفسه."""
    row = _egypt().get(job["isco"])
    if not row or not (row["forecast"] or row["wage"]):
        return None
    return {"group": row["name"], "forecast": row["forecast"], "change": row["change"], "education": row["education"],
            "wage": int(row["wage"]) if row["wage"] else None, "workers": int(row["workers"]) if row["workers"] else None}


def must(job: dict, limit: int | None = None) -> list:
    """المهارات الأساسية، الأخص بالمهنة أولًا."""
    ordered = sorted(job["must"], key=lambda s: (_spread()[s], s))
    return [skills()[s] for s in ordered[:limit]]


def extra(job: dict, limit: int | None = None) -> list:
    """المهارات الاختيارية، الأخص بالمهنة أولًا."""
    ordered = sorted(job["extra"], key=lambda s: (_spread()[s] or 999, s))
    return [skills()[s] for s in ordered[:limit]]


def doing(job: dict, limit: int = 6) -> list:
    """ما يفعله صاحب المهنة: المهارات العملية دون المعارف، الأخص أولًا."""
    return [s for s in must(job) if s["kind"] == "s"][:limit]


@lru_cache(maxsize=1)
def _used() -> list:
    spread = Counter(s for job in jobs().values() for s in (*job["must"], *job["extra"]))
    return [(skills()[i], spread[i], skills()[i]["search"].split("|")) for i in spread]


def find_skills(text: str, limit: int = 10) -> list:
    """بحث في كل مهارات المهن بالعربية أو الإنجليزية: الاسم نفسه، ثم بدايته، ثم كل الكلمات."""
    said = " ".join(normalize_ar(text).split())
    if len(said) < 2:
        return []
    words, found = said.split(), []
    for skill, spread, names in _used():
        best = min((0 if n == said else 1 if n.startswith(said) else 2 for n in names if all(w in n for w in words)), default=None)
        if best is not None:
            found.append((best, -spread, skill["id"], skill))
    return [s for *_, s in sorted(found, key=lambda f: f[:3])[:limit]]


@lru_cache(maxsize=8)
def popular_skills(limit: int = 300) -> list:
    return [s["ar"] for s, *_ in sorted(_used(), key=lambda u: -u[1])[:limit]]


@lru_cache(maxsize=4096)
def by_english(name: str) -> dict:
    return next(job for job in jobs().values() if job["en"] == name)


def _key(text: str) -> str:
    return " ".join(_strip_prefix(t) for t in normalize_ar(text).split())


def search(text: str, limit: int = 8) -> list:
    """بحث بالعربية أو الإنجليزية: تطابق كامل، ثم بداية الاسم، ثم كل الكلمات بأي ترتيب."""
    said = " ".join(normalize_ar(text).split())
    key = _key(SAY.get(said, SAY.get(_key(text), text)))
    if len(key) < 2:
        return []
    words, found = key.split(), []
    for job in jobs().values():
        best = None
        for place, name in enumerate(job["keys"]):
            if name == key:
                rank = 0
            elif name.startswith(key + " "):
                rank = 1
            elif all(any(part.startswith(w) for part in name.split()) for w in words):
                rank = 2 if len(name.split()) == len(words) else 3
            else:
                continue
            best = min(best or (9,), (rank, job["en"] not in COMMON, min(place, 2), len(name)))
        if best:
            found.append((best, job["id"]))
    return [jobs()[i] for _, i in sorted(found)[:limit]]


def near(job: dict, limit: int = 4) -> list:
    """مهن أخرى تشترك في أكبر قدر من المهارات الأساسية، والمهارة النادرة أثقل وزنًا."""
    spread, mine = _spread(), set(job["must"])
    weigh = lambda ids: sum(1 / spread[s] for s in ids)
    total, scored = weigh(mine), []
    for other in jobs().values():
        shared = mine & set(other["must"])
        if len(shared) >= 3 and other["id"] != job["id"]:
            scored.append((weigh(shared) / (total + weigh(set(other["must"]) - mine)), other["id"], len(shared)))
    return [(jobs()[i], count) for _, i, count in sorted(scored, reverse=True)[:limit]]
