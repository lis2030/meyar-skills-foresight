"""بعد الثانوية: الكلية، وسنة التخرج، وما تقوله المصادر عن السوق في مصر والدول العربية والعالم.

القاعدة: لا إشارة بلا مصدر. إن لم نجد بيانات منشورة لتخصص في نطاق ما نقول ذلك صراحة.
"""
from itertools import zip_longest

from engine import atlas
from engine.future import JOBS
from engine.future import SOURCES as EVIDENCE

# (الجهة، العنوان، الرابط، النطاق) بنفس شكل future.SOURCES
SOURCES = {
    "eces2": ("المركز المصري للدراسات الاقتصادية", "تحليل الطلب في سوق العمل المصري، النصف الثاني 2026 (نقلًا عن الوفد)",
              "https://www.alwafd.news/6023672", "مصر، إعلانات الوظائف على الإنترنت"),
    "outlook": ("وزارة التخطيط والتنمية الاقتصادية المصرية", "منصة آفاق المهن والتوظيف: أكثر من 400 مهنة وتوقعات التشغيل",
                "https://occupational-outlook.mped.gov.eg/", "مصر، حتى 2030"),
    "eces1": EVIDENCE["eces"],
    "capmas": ("الجهاز المركزي للتعبئة العامة والإحصاء", "بحث القوى العاملة، الربع الثالث 2026 (نقلًا عن فينتك جيت)",
               "http://www.fintechgate.net/257832", "مصر"),
    "uae": ("ServiceNow مع Pearson", "توقعات مهارات القوى العاملة 2025: الإمارات",
            "https://www.intelligentcio.com/me/2025/12/17/uae-set-to-lead-global-workforce-growth-with-more-than-1m-new-jobs-by-2030-as-tech-roles-surge-by-54/",
            "الإمارات، حتى 2030"),
    "gulf": ("دراسة قوى عاملة عالمية 2025", "احتياج السعودية والإمارات من العمالة (نقلًا عن Profit)",
             "https://profit.pakistantoday.com.pk/2025/12/26/uae-and-saudi-arabia-to-need-over-1-5-million-new-workers-by-2030-despite-ai-growth/",
             "السعودية والإمارات، حتى 2030"),
    "wefmena": ("المنتدى الاقتصادي العالمي", "مستقبل الوظائف 2025: نتائج الشرق الأوسط وشمال أفريقيا",
                "https://www.weforum.org/publications/the-future-of-jobs-report-2025/5-region-economy-and-industry-insights",
                "أصحاب أعمال في المنطقة، حتى 2030"),
}

# حقائق تخص كل الطلاب مهما كانت الكلية
EGYPT_FACTS = [
    ("eces2", "9.5%", "فقط من وظائف المكاتب المعلنة تقبل حديثي التخرج، بعد أن كانت 16.9% قبل عام"),
    ("capmas", "44.6%", "من المتعطلين في مصر يحملون مؤهلًا جامعيًا أو أعلى"),
    ("eces2", "81.3%", "من وظائف المكاتب المعلنة في إقليم القاهرة"),
    ("wefmena", "48%", "من مهارات العمل في مصر ستتغير حتى 2030، مقابل 39% في العالم"),
]

_S = {  # إشارات قابلة لإعادة الاستخدام: (المصدر، النص)
    "eg_it": ("eces1", "تكنولوجيا المعلومات مع التسويق أكثر قطاعات وظائف المكاتب طلبًا، ووظائف الذكاء الاصطناعي زادت 66% في ربع سنة."),
    "eg_mkt": ("eces1", "التسويق والإعلان مع تكنولوجيا المعلومات أكثر قطاعات وظائف المكاتب طلبًا."),
    "eg_ind": ("eces2", "الصناعة أصبحت الأولى في طلب الوظائف الفنية: من 15.1% إلى 27.7% خلال عام. أغلبها فنيون لا مهندسون."),
    "ar_it": ("uae", "الإمارات تحتاج أكثر من 91 ألف متخصص تقني إضافي، بنمو 54%."),
    "ar_ind": ("uae", "الصناعة في الإمارات تضيف نحو 133 ألف وظيفة."),
    "ar_edu": ("uae", "التعليم في الإمارات يضيف نحو 78 ألف وظيفة."),
    "ar_fin": ("uae", "القطاع المالي في الإمارات يضيف أكثر من 40 ألف وظيفة."),
    "ar_med": ("uae", "الصحة في الإمارات تضيف نحو 39 ألف وظيفة."),
    "ar_build": ("gulf", "البناء والطاقة ضمن القطاعات المتوقع استمرار التوظيف فيها في السعودية والإمارات."),
    "ar_tour": ("gulf", "الضيافة ضمن القطاعات المتوقع استمرار التوظيف فيها في السعودية والإمارات."),
    "ar_retail": ("uae", "تجارة التجزئة في الإمارات تضيف نحو 60 ألف وظيفة."),
    "ar_skill": ("wefmena", "المهارات الصاعدة في المغرب تشمل التفكير الإبداعي مع الذكاء الاصطناعي والبيانات."),
}


def _c(name, years, jobs, egypt, arab, fields, likes, tip):  # fields: تخصصاتها في ISCED-F
    return {"name": name, "years": years, "jobs": jobs.split(), "egypt": [_S[k] for k in egypt.split()],
            "arab": [_S[k] for k in arab.split()], "fields": fields.split(), "likes": likes, "tip": tip}


# likes: أوزان الميول الستة. years: سنوات الدراسة الاسترشادية شاملة سنة الامتياز إن وجدت.
COLLEGES = {
    "cs": _c("الحاسبات والذكاء الاصطناعي", 4, "ai bigdata security software", "eg_it", "ar_it", "0613 0612",
             {"analyze": 3, "build": 2, "organize": 1}, "ابنِ مشروعات منشورة على GitHub من السنة الأولى."),
    "eng": _c("الهندسة", 5, "architect solar ev iot", "eg_ind", "ar_ind ar_build", "0732 0713 0715 0731 0714",
              {"build": 3, "analyze": 2}, "تدريب صيفي في مصنع أو موقع كل سنة."),
    "tech": _c("الجامعات التكنولوجية والمعاهد الفنية", 4, "solar ev iot", "eg_ind", "ar_ind ar_build", "0713 0714 0716 0715",
               {"build": 3, "organize": 1}, "اختر برنامجًا مرتبطًا بمصنع يدربك أثناء الدراسة."),
    "med": _c("الطب", 7, "nurse", "", "ar_med", "0912", {"people": 3, "analyze": 3}, "تعلم الصحة الرقمية وتحليل البيانات الطبية."),
    "health": _c("التمريض والعلوم الصحية", 5, "nurse", "", "ar_med", "0913 0914", {"people": 3, "organize": 1},
                 "أضف لغة أجنبية؛ الطلب على الرعاية الصحية يتجاوز حدود بلدك."),
    "pharm": _c("الصيدلة", 6, "nurse bigdata", "", "ar_med", "0916", {"analyze": 3, "people": 1, "organize": 2},
                "وسّع خياراتك: التصنيع الدوائي والبيانات بجانب الصيدلية."),
    "sci": _c("العلوم", 4, "bigdata solar", "", "ar_ind", "0511 0531 0533 0541", {"analyze": 3, "build": 1},
              "أضف الإحصاء والبرمجة إلى تخصصك العلمي."),
    "com": _c("التجارة وإدارة الأعمال", 4, "fintech bigdata bookkeeper", "eg_mkt", "ar_fin ar_retail", "0411 0412 0413 0414",
              {"lead": 3, "organize": 2}, "ابتعد عن المحاسبة اليدوية، واتجه إلى التحليل المالي والتقنية المالية."),
    "law": _c("الحقوق", 4, "security events", "", "", "0421", {"lead": 2, "people": 2, "organize": 2},
              "تخصص مبكرًا في حماية البيانات أو الملكية الفكرية للمبدعين."),
    "lang": _c("الألسن واللغات", 4, "translator writer", "eg_mkt", "", "0231 0232",
               {"create": 2, "people": 2, "organize": 1}, "اللغة وحدها لا تكفي: أضف مراجعة الترجمة الآلية أو التسويق."),
    "media": _c("الإعلام", 4, "producer writer ux", "eg_mkt", "", "0321 0211",
                {"create": 3, "people": 2, "lead": 1}, "ابنِ جمهورًا أو معرض أعمال قبل التخرج."),
    "arts": _c("الفنون الجميلة والتطبيقية", 5, "artdirector ux games graphic", "eg_mkt", "ar_skill", "0211 0212 0213",
               {"create": 3, "build": 2}, "انتقل من تنفيذ التصميم إلى الإخراج الفني وتجربة المستخدم."),
    "human": _c("الآداب والآثار", 4, "heritage events translator", "", "ar_tour", "0222 0322 0223 0314",
                {"create": 2, "analyze": 1, "people": 2}, "حوّل المعرفة إلى منتج: تراث رقمي أو نشر أو جولات افتراضية."),
    "edu": _c("التربية", 4, "games", "", "ar_edu", "0111 0113 0114 0112", {"people": 3, "organize": 1, "create": 1},
              "أضف تصميم التعلم الرقمي والألعاب التعليمية."),
    "tour": _c("السياحة والفنادق", 4, "events heritage", "", "ar_tour ar_retail", "1015 1013",
               {"people": 3, "lead": 2}, "لغتان وتسويق رقمي يفتحان لك السوق العربي."),
}

LIKES = {"build": "التنفيذ العملي", "analyze": "التحليل والبحث", "create": "الإبداع", "people": "مساعدة الناس",
         "lead": "القيادة والإقناع", "organize": "التنظيم والدقة"}
QUESTIONS = [
    ("build", "أفك جهازًا لأفهم كيف يعمل"), ("analyze", "أحل مسألة صعبة حتى لو أخذت ساعات"), ("create", "أصمم أو أكتب أو أصور شيئًا من خيالي"),
    ("people", "أشرح درسًا لزميل لم يفهمه"), ("lead", "أقنع مجموعة بفكرتي وأوزع المهام"), ("organize", "أرتب جدولًا أو ملفًا وألتزم به"),
    ("build", "أصنع شيئًا بيدي أو أصلحه"), ("analyze", "أبحث عن سبب ظاهرة ولا أكتفي بالإجابة الأولى"), ("create", "أحوّل فكرة عادية إلى شكل مختلف"),
    ("people", "أسمع مشكلة شخص وأساعده"), ("lead", "أبيع منتجًا أو أبدأ مشروعًا صغيرًا"), ("organize", "أراجع التفاصيل وأكتشف الأخطاء"),
]
STAGES = {"الثالث الثانوي": 0, "الثاني الثانوي": 1, "الأول الثانوي": 2}


def graduation_year(college: str, stage: str, today) -> int:
    """امتحان الثانوية في يونيو، ثم سنوات الكلية."""
    exam = today.year + (today.month > 8) + STAGES[stage]
    return exam + COLLEGES[college]["years"]


def score_likes(answers: list) -> dict:
    """answers: درجة 0-3 لكل سؤال بالترتيب. الناتج نسبة لكل ميل."""
    if len(answers) != len(QUESTIONS):
        raise ValueError("عدد الإجابات لا يطابق عدد الأسئلة")
    out = dict.fromkeys(LIKES, 0)
    for (kind, _), value in zip(QUESTIONS, answers):
        out[kind] += value
    return {k: round(100 * v / 6) for k, v in out.items()}


def suggest(likes: dict, limit: int = 3) -> list:
    """أقرب الكليات للميول: متوسط ميول الطالب مرجحًا بأوزان الكلية."""
    fit = {k: sum(likes[a] * w for a, w in c["likes"].items()) / sum(c["likes"].values()) for k, c in COLLEGES.items()}
    ranked = sorted(fit, key=lambda k: -fit[k])
    return [(k, round(fit[k])) for k in ranked if fit[k] > 0][:limit]


def careers(college: str, limit: int | None = None) -> list:
    """مهن الكلية من تخصصاتها، بالتناوب بين التخصصات حتى لا يبتلع أولها الباقي."""
    lists = [atlas.by_specialty().get(code, []) for code in COLLEGES[college]["fields"]]
    levels = {"tour": "1235", "tech": "1237"}.get(college, "123")  # مهن المؤهل، لا كل من يعمل في المكان
    mixed = [job for row in zip_longest(*lists) for job in row if job and job["isco"][0] in levels]
    return list({job["id"]: job for job in mixed}.values())[:limit]


def outlook(college: str) -> str:
    """خلاصة وظائف الكلية: up أو mixed أو down."""
    verdicts = [JOBS[j]["verdict"] for j in COLLEGES[college]["jobs"]]
    good, bad = sum(v in ("up", "new") for v in verdicts), sum(v in ("down", "shift") for v in verdicts)
    return "up" if not bad else "down" if not good else "mixed"
