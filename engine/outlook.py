"""اتجاه أي مهنة حتى 2030–2035: كل مصدر وحده ببلده، ثم كلمة واحدة تلخصها بقاعدة معلنة."""
from collections import Counter
from functools import lru_cache

from engine import atlas, future

# الاتجاه: (الكلمة، النغمة)
WAYS = {"up": ("تكبر", "up"), "slow": ("ثابتة أو بطيئة", "slow"), "down": ("تتراجع", "down"), "mixed": ("المصادر تختلف", "warn"), "": ("لا توقع منشور", "none")}
RULE = ("لو توقع مصدر نموًا وتوقع آخر تراجعًا نقول: المصادر تختلف. وفي غير ذلك نأخذ بما يقوله أغلب المصادر. "
        "وعند التعادل يسبق الرقم الخاص بالمهنة نفسها رقم مجموعتها، فإن بقي التعادل أخذنا بالأحذر.")
# وظائف لها أدلة منشورة ولا مسمى مطابقًا لها في التصنيف -> أقرب مهنة (مطابقة أعددناها يدويًا، ويُكتب ذلك في الصفحة)
NEAR = {"artificial intelligence engineer": "ai", "blockchain developer": "fintech", "ICT security administrator": "security", "automotive engineer": "ev", "IoT developer": "iot",
        "video and motion picture producer": "producer", "musician": "music", "museum scientist": "heritage"}
_TONE = {"up": "up", "new": "up", "down": "down", "shift": "slow"}


def proof(job: dict) -> tuple | None:
    """(مفتاح الوظيفة صاحبة الأدلة، هل المسمى نفسه؟)"""
    if job["en"] in atlas.WORLD:
        return atlas.WORLD[job["en"]], True
    return (NEAR[job["en"]], False) if job["en"] in NEAR else None


@lru_cache(maxsize=1)
def homes() -> dict:
    """الوظيفة صاحبة الأدلة -> مهنتها في الدليل (الأولى إن تعددت)."""
    out = {}
    for name, key in [*atlas.WORLD.items(), *NEAR.items()]:
        out.setdefault(key, atlas.by_english(name)["id"])
    return out


def signals(job: dict) -> list:
    """[{place, word, tone, own}]. own: الرقم للمهنة نفسها لا لمجموعتها."""
    out, found = [], proof(job)
    if found and found[1]:
        verdict = future.JOBS[found[0]]["verdict"]
        out.append({"place": "أدلة منشورة", "word": future.VERDICTS[verdict][0], "tone": _TONE[verdict], "own": True})
    now, wide, here = atlas.trend(job), atlas.europe(job), atlas.egypt(job)
    if now:
        out.append({"place": "أمريكا", "word": f"{now['change']:+g}%", "tone": now["tone"], "own": True})
    if wide:
        out.append({"place": "أوروبا", "word": wide[1], "tone": wide[2], "own": False})
    if here and here["forecast"]:
        word, tone = atlas.FORECAST[here["forecast"]]
        out.append({"place": "مصر", "word": word, "tone": tone, "own": False})
    return out


def way(job: dict) -> str:
    """القاعدة مكتوبة للزائر في RULE."""
    found = signals(job)
    said = Counter(s["tone"] for s in found)
    if said["up"] and said["down"]:
        return "mixed"
    for votes in (said, Counter(s["tone"] for s in found if s["own"])):
        best = [t for t, n in votes.items() if n == max(votes.values())]
        if len(best) == 1:
            return best[0]
    return next((t for t in ("down", "slow") if t in said), "")


def verdict(job: dict) -> str:
    """جملة واحدة للمهنة التي يتحدث عنها مصدران أو أكثر، أحدها عن المهنة نفسها."""
    found, said = signals(job), way(job)
    if len(found) < 2 or not any(s["own"] for s in found):
        return ""
    if said == "mixed":
        return "المصادر تختلف: بعضها يتوقع نموًا وبعضها تراجعًا. اقرأ كل رقم وبلده قبل أن تقرر."
    who = "كل المصادر تتفق" if len({s["tone"] for s in found}) == 1 else "أغلب ما نعرفه"
    return f"{who}: " + {"up": "الطلب يكبر.", "down": "الطلب يتراجع.", "slow": "لا تتوقع نموًا كبيرًا."}[said]


@lru_cache(maxsize=1)
def ways() -> dict:
    return {job["id"]: way(job) for job in atlas.jobs().values()}


def find(text: str = "", field: str = "", direction: str = "") -> list:
    """المهن المطابقة، الشائعة بين الطلاب أولًا."""
    if text.strip():
        pool = atlas.search(text, len(atlas.jobs()))
        inside = {j["id"] for j in atlas.by_field()[field]} if field else None
        pool = [j for j in pool if inside is None or j["id"] in inside]
    else:
        pool = atlas.by_field()[field] if field else atlas.common_first()
    return [j for j in pool if not direction or ways()[j["id"]] == direction]


def count(pool: list) -> Counter:
    return Counter(ways()[j["id"]] or "none" for j in pool)
