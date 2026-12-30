"""تأثير الذكاء الاصطناعي التوليدي على 427 مهنة و3,265 مهمة: مؤشر منظمة العمل الدولية 2025.

الدرجة إمكانية تقنية من 0 إلى 1، وليست توقعًا بفقدان الوظيفة. البيانات يبنيها prep_exposure.py.
"""
from functools import lru_cache

import pandas as pd

import config

SOURCE = ("منظمة العمل الدولية", "Generative AI and Jobs: A Refined Global Index of Occupational Exposure, 2025",
          "https://doi.org/10.54394/HETP0387", "427 مهنة، العالم")
ATTRIBUTION = ("المصدر: Gmyrek وآخرون (2025)، ورقة العمل 140، منظمة العمل الدولية، رخصة CC BY 4.0. الأسماء العربية والتبسيط من إعداد نواة، "
               "ولم تُعدّها المنظمة أو تراجعها أو تعتمدها، ولا تتحمل مسؤولية محتواها.")

# المستوى: (الكلمة، الشرح، النصيحة، اللون)
LEVELS = [
    ("ضعيف جدًا", "أغلب المهام تحتاج يدًا أو حضورًا أو حكمًا بشريًا.", "استخدم الأداة في الأعمال الورقية، وركّز على إتقان المهنة نفسها.", "#CBD5E1"),
    ("محدود", "مهام قليلة يمكن للأداة أن تساعد فيها.", "اترك للأداة المهام المكتبية، وزد خبرتك العملية.", "#FDE9B8"),
    ("في بعض المهام", "المهنة بشرية في مجملها، لكن مهام بعينها قابلة للأتمتة.", "اعرف هذه المهام وتعلم إنجازها بالأداة.", "#FBCB5B"),
    ("مختلط", "نصف المهام تقريبًا تتغير، والنصف الآخر يبقى لك.", "انقل وقتك إلى المهام التي تبقى لك في القائمة.", "#F59E0B"),
    ("كبير", "معظم المهام يمكن للأداة أن تنجز جزءًا كبيرًا منها.", "تعلم مراجعة عمل الأداة وتحمّل القرار النهائي، ولا تكتفِ بالتنفيذ.", "#C2570C"),
    ("الأعلى", "كل المهام تقريبًا قابلة للأتمتة بدرجة عالية.", "لا تدخلها بمهارة التنفيذ وحدها. أضف تخصصًا أو خبرة عملاء أو إدارة.", "#7C2D12"),
]
FAMILIES = {1: "الإدارة", 2: "التخصصات العلمية والمهنية", 3: "الفنيون والمساعدون", 4: "الأعمال المكتبية", 5: "الخدمات والبيع",
            6: "الزراعة والصيد", 7: "الحرف", 8: "تشغيل الآلات والقيادة", 9: "الأعمال البسيطة"}

# وظائف نواة -> أقرب مهنة في التصنيف الدولي (مطابقة أعددناها يدويًا)
NEAREST = {"bigdata": 2120, "ai": 2512, "fintech": 2512, "software": 2514, "security": 2529, "ux": 2513, "ev": 7231, "iot": 2152,
           "solar": 7411, "nurse": 2221, "producer": 2654, "artdirector": 2166, "events": 3332, "architect": 2161,
           "translator": 2643, "graphic": 2166, "music": 2652, "writer": 2641, "heritage": 2621, "games": 2513, "dataentry": 4132,
           "teller": 4211, "secretary": 4120, "bookkeeper": 4311, "print": 7322}


@lru_cache(maxsize=1)
def table() -> pd.DataFrame:
    return pd.read_csv(config.RESEARCH_DIR / "ilo_jobs.csv").set_index("code", drop=False)


@lru_cache(maxsize=1)
def _tasks() -> dict:
    frame = pd.read_csv(config.RESEARCH_DIR / "ilo_tasks.csv", keep_default_na=False)
    return {code: g.sort_values("score", ascending=False).to_dict("records") for code, g in frame.groupby("code")}


def get(code: int) -> dict:
    return table().loc[code].to_dict()


def tasks(code: int) -> list:
    """مهام المهنة من الأكثر قابلية للأتمتة إلى الأقل."""
    return _tasks()[code]


def nearby(code: int, limit: int = 4) -> list:
    """مهن من التخصص الدقيق نفسه أقل تأثرًا، والأقل أولًا."""
    frame, me = table(), get(code)
    near = frame[(frame["code"] // 10 == code // 10) & (frame["level"] < me["level"]) & ~frame["ar"].str.contains("أخرى")]
    return near.sort_values("score").head(limit).to_dict("records")


def counts() -> list:
    found = table()["level"].value_counts()
    return [int(found.get(i, 0)) for i in range(len(LEVELS))]

