"""مؤشر نواة العربي: تقرير سنوي يُحسب من البيانات المعروضة في المنصة نفسها.

الإصدار الأول: الاتجاه والمهارات من مصادر دولية، والأرقام العربية منقولة في قسمها. لا رقم هنا من تقديرنا.
"""
from functools import lru_cache
from statistics import median

from engine import art, atlas, creative, exposure, horizon, isced

YEAR, EDITION = 2027, "الإصدار الأول (تجريبي)"
MIN_JOBS = 5  # أقل من ذلك لا نحسب نسبة للمجال
# مهارات تظهر في 5 مهن على الأقل من مهن المؤشر، اخترناها من مجموعات مختلفة حتى لا تتكرر المهارة بأسماء متقاربة
SKILLS = {
    "use e-health and mobile health technologies": "تقنيات الصحة الرقمية", "listen actively": "الإنصات الجيد", "engineering principles": "مبادئ الهندسة",
    "execute analytical mathematical calculations": "الحساب والتحليل الرياضي", "perform scientific research": "البحث العلمي", "statistics": "الإحصاء",
    "perform project management": "إدارة المشروعات", "manage research data": "إدارة البيانات", "speak different languages": "اللغات الأجنبية", "manage budgets": "إدارة الميزانيات",
    "develop creative ideas": "الأفكار الإبداعية", "apply teaching strategies": "طرق التدريس", "consult information sources": "البحث في المصادر", "grammar": "التدقيق اللغوي",
}


@lru_cache(maxsize=1)
def tracked() -> list:
    """المهن التي لها رقم دولي: [(المهنة، الاتجاه)]."""
    return [(job, atlas.trend(job)) for job in (atlas.by_english(r["en"]) for r in atlas.rows("world.csv"))]


@lru_cache(maxsize=1)
def fields() -> list:
    """لكل مجال: نسبة مهنه النامية، ونسبة المهن الكبيرة التأثر بالذكاء الاصطناعي. من مهن الأخصائيين والفنيين."""
    table, out = exposure.table(), []
    for code, (_, name, _, _) in art.FIELDS.items():
        mine = [t for j, t in tracked() if any(tag[:2] == code for tag in isced.split_tags(isced.from_isco(j["isco"])))]
        groups = {int(j["isco"]) for j in atlas.by_field()[code] if j["isco"][0] in "23" and int(j["isco"]) in table.index}
        levels = [int(table.at[g, "level"]) for g in groups]
        out.append({"code": code, "name": name, "jobs": len(mine), "up": sum(t["tone"] == "up" for t in mine), "down": sum(t["tone"] == "down" for t in mine),
                    "growth": round(100 * sum(t["tone"] == "up" for t in mine) / len(mine)) if len(mine) >= MIN_JOBS else None,
                    "groups": len(levels), "exposed": round(100 * sum(v >= 4 for v in levels) / len(levels)) if levels else 0})
    return sorted(out, key=lambda f: (f["growth"] is None, -(f["growth"] or 0)))


@lru_cache(maxsize=1)
def skills() -> list:
    """[(المهارة، وسيط تغير عدد الوظائف في المهن التي تطلبها، عدد هذه المهن)]. الوسيط حتى لا ترفع مهنة واحدة شاذة الرقم."""
    ids, out = {s["en"]: int(s["id"]) for s in atlas.skills()}, []
    for en, name in SKILLS.items():
        found = [t["change"] for j, t in tracked() if ids[en] in j["must"]]
        out.append((name, median(found), len(found)))
    return sorted(out, key=lambda s: -s[1])


def totals() -> dict:
    tones = [t["tone"] for _, t in tracked()]
    return {"jobs": len(tones), **{k: tones.count(k) for k in ("up", "slow", "down")}}


def movers(limit: int = 5) -> tuple:
    ranked = sorted({(t["change"], j["ar"]) for j, t in tracked()}, reverse=True)
    return ranked[:limit], ranked[::-1][:limit]


def arab() -> list:
    """أرقام عربية منشورة: [(البلد، الرقم، الجملة، مفتاح المصدر، جدول المصادر)]."""
    c, h = creative.SOURCES, horizon.SOURCES
    return [("الإمارات", "91 ألف", "متخصص تقني إضافي تحتاجهم حتى 2030", h["uae"]), ("الإمارات", "133 ألف", "وظيفة تضيفها الصناعة", h["uae"]),
            ("السعودية", "346 ألف", "وظيفة ثقافية مستهدفة في 2030", c["saudijobs"]), ("مصر", "48%", "من مهارات العمل ستتغير حتى 2030، مقابل 39% في العالم", h["wefmena"]),
            ("مصر", "9.5%", "فقط من وظائف المكاتب المعلنة تقبل حديثي التخرج", h["eces2"]), ("تونس", "3%", "من الناتج مستهدف القطاع الثقافي خلال 2027", c["tunisia"])]
