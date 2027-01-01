"""دليل المهن: نحو 3,000 مهنة من ESCO، ومعها البرامج من O*NET، والطلب والأجر في مصر من منصة آفاق.

كل مصدر يجيب عن سؤال واحد، ولا نشتق حكمًا على الطلب من ESCO أو O*NET. البيانات يبنيها prep_atlas.py.
"""
import csv
import gzip
from collections import Counter
from functools import lru_cache

import config
from engine import isced
from engine.common import _strip_prefix, normalize_ar

DIR = config.ROOT / "data" / "atlas"
SOURCES = {
    "esco": ("ESCO، المفوضية الأوروبية", "https://esco.ec.europa.eu/en/classification/occupation_main"),
    "onet": ("O*NET 31.1 Database، وزارة العمل الأمريكية", "https://www.onetcenter.org/database.html"),
    "egypt": ("آفاق المهن والتوظيف، وزارة التخطيط", "https://occupational-outlook.mped.gov.eg/"),
}
NOTICE = ("This service uses the ESCO classification of the European Commission. هذه نسخة معدّلة: اخترنا المهارات المعروضة وصوّبنا بعض ترجماتها. "
          "البرامج من O*NET 31.1 Database لوزارة العمل الأمريكية (USDOL/ETA)، برخصة CC BY 4.0، بعد اختصار، ولم تعتمد الوزارة هذا التعديل. "
          "بيانات مصر من منصة آفاق المهن والتوظيف.")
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


def _rows(name: str) -> list:
    path = DIR / name
    opened = gzip.open(path, "rt", encoding="utf-8", newline="") if name.endswith(".gz") else open(path, encoding="utf-8", newline="")
    with opened as handle:
        return list(csv.DictReader(handle))


@lru_cache(maxsize=1)
def jobs() -> dict:
    out = {}
    for row in _rows("occupations.csv.gz"):
        row["must"], row["extra"] = (tuple(map(int, row[k].split())) for k in ("must", "extra"))
        row["tools"] = tuple(t for t in row["tools"].split("|") if t)
        row["keys"] = tuple(_key(s) for s in row.pop("search").split("|"))
        out[row["id"]] = row
    return out


@lru_cache(maxsize=1)
def skills() -> list:
    """الفهرس هو رقم المهارة."""
    return _rows("skills.csv.gz")


@lru_cache(maxsize=1)
def _spread() -> Counter:
    """عدد المهن التي تعدّ المهارة أساسية. الأقل انتشارًا أدل على المهنة."""
    return Counter(s for job in jobs().values() for s in job["must"])


@lru_cache(maxsize=1)
def _egypt() -> dict:
    return {row["isco"]: row for row in _rows("egypt.csv")}


@lru_cache(maxsize=1)
def by_field() -> dict:
    """كود المجال العريض -> مهنه. المهن الشائعة بين الطلاب ثم المرتبطة ببيانات مصر أولًا."""
    out = {}
    for job in jobs().values():
        for code in dict.fromkeys(tag[:2] for tag in isced.split_tags(isced.from_isco(job["isco"]))):
            out.setdefault(code, []).append(job)
    order = lambda j: (j["en"] not in COMMON, j["en"] not in FAMILIAR, not (egypt(j) or {}).get("forecast"), not j["isco"].startswith("2"), len(j["ar"]))
    return {code: sorted(found, key=order) for code, found in out.items()}


def group(isco: str) -> dict | None:
    """مجموعة مهنية من ملف الوزارة ومهن ESCO التي تحمل الكود نفسه."""
    row = _egypt().get(isco)
    if not row or not row["forecast"]:
        return None
    order = lambda j: (j["en"] not in FAMILIAR, len(j["ar"]))
    return {**row, "jobs": sorted((j for j in jobs().values() if j["isco"] == isco), key=order)}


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
