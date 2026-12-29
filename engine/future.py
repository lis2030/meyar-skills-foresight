"""وظائف المستقبل: كل حكم هنا مبني على رقم منشور ومصدر يمكن فتحه، ولا يوجد رقم من تقديرنا.

لإضافة دليل: أضف المصدر إلى SOURCES ثم سطرًا في evidence. الإشارة: 1 نمو، -1 تراجع، 0 سياق لا يحدد الاتجاه.
"""
from engine.common import contains_term, match_key

# المفتاح: (الجهة، العنوان، الرابط، النطاق)
SOURCES = {
    "wef": ("المنتدى الاقتصادي العالمي", "تقرير مستقبل الوظائف 2025",
            "https://www.weforum.org/publications/the-future-of-jobs-report-2025/in-full/2-jobs-outlook/",
            "استطلاع أكثر من 1,000 صاحب عمل كبير في 55 اقتصادًا، 2025–2030"),
    "bls35": ("مكتب إحصاءات العمل الأمريكي", "إسقاطات التوظيف 2025–2035",
              "https://www.bls.gov/news.release/ecopro.nr0.htm", "الولايات المتحدة، 2025–2035"),
    "bls34": ("مكتب إحصاءات العمل الأمريكي", "أسرع المهن نموًا 2024–2034",
              "https://www.bls.gov/emp/tables/fastest-growing-occupations.htm", "الولايات المتحدة، 2024–2034"),
    "blscreative": ("مكتب إحصاءات العمل الأمريكي", "المهن الإبداعية ونموها المتوقع 2024–2034",
                    "https://www.bls.gov/opub/ted/2026/imagine-that-creative-careers-with-large-projected-job-growth-2024-34.htm",
                    "الولايات المتحدة، 2024–2034"),
    "blsgd": ("مكتب إحصاءات العمل الأمريكي", "دليل المهن: مصممو الجرافيك",
              "https://www.bls.gov/ooh/arts-and-design/graphic-designers.htm", "الولايات المتحدة، 2025–2035"),
    "blsweb": ("مكتب إحصاءات العمل الأمريكي", "دليل المهن: مطورو الويب والمصممون الرقميون",
               "https://www.bls.gov/ooh/computer-and-information-technology/web-developers.htm",
               "الولايات المتحدة، 2025–2035"),
    "blstr": ("مكتب إحصاءات العمل الأمريكي", "دليل المهن: المترجمون",
              "https://www.bls.gov/ooh/media-and-communication/interpreters-and-translators.htm",
              "الولايات المتحدة، 2025–2035"),
    "unesco": ("اليونسكو", "إعادة صياغة السياسات من أجل الإبداع 2026",
               "https://news.un.org/en/story/2026/02/1166989", "أكثر من 120 دولة، حتى 2028"),
    "unescodub": ("اليونسكو", "ملخص التقرير نفسه: أثر الذكاء الاصطناعي على الدبلجة (مصدر ثانوي)",
                  "https://www.policyedge.in/p/unesco-report-projects-major-revenue", "حتى 2028"),
    "unctad": ("الأونكتاد", "تجارة السلع والخدمات الإبداعية",
               "https://unctadstat.unctad.org/insights/theme/97", "العالم، 2024"),
    "unctad24": ("الأونكتاد", "آفاق الاقتصاد الإبداعي 2024",
                 "https://unctad.org/publication/creative-economy-outlook-2024", "العالم، 2022"),
    "eces": ("المركز المصري للدراسات الاقتصادية", "تحليل الطلب في سوق العمل المصري، الربع الأول 2026 (نقلًا عن اليوم السابع)",
             "https://www.youm7.com/story/2026/6/9/%D9%88%D8%B2%D9%8A%D8%B1-%D8%A7%D9%84%D8%AA%D8%B9%D9%84%D9%8A%D9%85-"
             "%D8%A7%D9%84%D8%B9%D8%A7%D9%84%D9%8A-%D9%8A%D8%B9%D9%84%D9%86-%D8%A5%D8%B9%D8%A7%D8%AF%D8%A9-"
             "%D9%87%D9%8A%D9%83%D9%84%D8%A9-%D8%A7%D9%84%D8%A8%D8%B1%D8%A7%D9%85%D8%AC-"
             "%D8%A7%D9%84%D8%AF%D8%B1%D8%A7%D8%B3%D9%8A%D8%A9-%D9%88%D9%81%D9%82-"
             "%D8%A7%D8%AD%D8%AA%D9%8A%D8%A7%D8%AC%D8%A7%D8%AA/7442706", "مصر، الربع الأول 2026"),
    "demirci": ("دراسة محكّمة في Management Science", "Demirci, Hannane & Zhu (2025): Who Is AI Replacing?",
                "https://doi.org/10.1287/mnsc.2024.05420", "منصة عمل حر عالمية"),
    "ilo": ("منظمة العمل الدولية", "الذكاء الاصطناعي التوليدي والوظائف: مؤشر التعرض المهني 2025",
            "https://doi.org/10.54394/HETP0387", "427 مهنة، العالم"),
    "stanford": ("مختبر الاقتصاد الرقمي بجامعة ستانفورد", "Canaries in the Coal Mine، تحديث أغسطس 2026",
                 "https://digitaleconomy.stanford.edu/news/canariesaug26/", "بيانات رواتب أمريكية غالبًا، وصفية لا سببية"),
    "oecdready": ("منظمة التعاون الاقتصادي والتنمية", "مؤشرات الاستعداد المهني للمراهقين",
                  "https://www.oecd.org/en/publications/indicators-of-teenage-career-readiness_cec854f8-en.html",
                  "بيانات تتبعية من عدة دول"),
    "pavlidis": ("دراسة محكّمة في Journal of Cultural Heritage",
                 "Pavlidis (2019): Recommender systems, cultural heritage applications",
                 "https://scholar.google.com/scholar?q=Pavlidis+2019+Recommender+systems+cultural+heritage+applications",
                 "مراجعة علمية"),
}

VERDICTS = {  # الحكم: (الكلمة المعروضة، النغمة، الرمز)
    "up": ("مطلوبة أكثر", "up", "▲"),
    "shift": ("تتغيّر", "warn", "◆"),
    "down": ("تتراجع", "down", "▼"),
    "new": ("فرصة ناشئة", "info", "★"),
}


def _j(name, what, verdict, evidence, skills, keywords, creative=False, move="", query=""):
    return {"name": name, "what": what, "verdict": verdict, "creative": creative, "move": move, "query": query,
            "evidence": [{"source": s, "sign": sign, "text": text} for s, sign, text in evidence],
            "skills": skills, "keywords": [name, *keywords]}


JOBS = {
    "bigdata": _j("أخصائي بيانات", "يحوّل البيانات الكثيرة إلى قرارات مفهومة.", "up", [
        ("wef", 1, "أخصائيو البيانات الضخمة: نمو متوقع 113%، الأعلى في القائمة كلها."),
        ("bls35", 1, "علماء البيانات: نمو متوقع 34.6%."),
        ("eces", 0, "علوم البيانات ضمن أكثر مجالات الذكاء الاصطناعي طلبًا في مصر.")],
        ["تحليل البيانات", "البرمجة بلغة بايثون", "تصور البيانات", "الاستدلال الإحصائي والنمذجة التنبؤية"],
        ["محلل بيانات", "محلل البيانات", "عالم بيانات", "data analyst", "data scientist", "big data"],
        query="data science skills employment"),
    "ai": _j("مهندس ذكاء اصطناعي", "يبني أنظمة تتعلم من البيانات وتنفذ مهامًا.", "up", [
        ("wef", 1, "أخصائيو الذكاء الاصطناعي وتعلم الآلة: نمو متوقع 82%."),
        ("eces", 1, "722 وظيفة تعتمد على الذكاء الاصطناعي أُعلنت في 3 أشهر، بزيادة 66% عن الربع السابق.")],
        ["تعلم الآلة", "البرمجة بلغة بايثون", "توظيف النماذج اللغوية الكبيرة", "تصميم وكلاء الذكاء الاصطناعي"],
        ["ذكاء اصطناعي", "تعلم الآلة", "machine learning", "ai engineer", "artificial intelligence"],
        query="artificial intelligence workforce skills"),
    "fintech": _j("مهندس تقنية مالية", "يطوّر الدفع والخدمات المالية على الموبايل.", "up", [
        ("wef", 1, "مهندسو التقنية المالية: نمو متوقع 93%.")],
        ["التقنية المالية والمدفوعات الرقمية", "البرمجة بلغة بايثون", "الأمن السيبراني وحماية البيانات"],
        ["تقنية مالية", "fintech", "مدفوعات رقمية"], query="fintech employment skills"),
    "software": _j("مطور برمجيات", "يبني التطبيقات والمواقع والأنظمة.", "up", [
        ("wef", 1, "مطورو البرمجيات والتطبيقات: نمو متوقع 57%."),
        ("demirci", -1, "لكن وظائف العمل الحر سهلة الأتمتة في البرمجة والكتابة نقصت 21% خلال 8 أشهر من ظهور ChatGPT.")],
        ["البرمجة بلغة بايثون", "الأمن السيبراني وحماية البيانات", "تصميم وكلاء الذكاء الاصطناعي"],
        ["مبرمج", "مطور برمجيات", "مطورة برمجيات", "software developer", "developer", "programmer", "مهندس برمجيات"],
        query="generative AI software developers labor market"),
    "security": _j("أخصائي أمن معلومات", "يحمي بيانات المؤسسات من الاختراق.", "up", [
        ("wef", 1, "أخصائيو إدارة الأمن: نمو متوقع 53%."),
        ("bls34", 1, "محللو أمن المعلومات: نمو متوقع 28.5%.")],
        ["الأمن السيبراني وحماية البيانات", "الأمن المتكامل والأدلة الرقمية"],
        ["أمن معلومات", "أمن سيبراني", "cybersecurity", "information security"], query="cybersecurity workforce gap"),
    "ux": _j("مصمم تجربة المستخدم", "يصمم تطبيقات ومواقع سهلة وجميلة.", "up", [
        ("wef", 1, "مصممو الواجهات وتجربة المستخدم: نمو متوقع 48%."),
        ("blsweb", 1, "مطورو الويب والمصممون الرقميون: نمو متوقع 5%، أسرع من المتوسط.")],
        ["إنتاج المحتوى الإبداعي الرقمي", "تصور البيانات", "هندسة الأوامر"],
        ["تجربة المستخدم", "واجهة المستخدم", "ui ux", "ux designer", "ui designer", "product designer"], creative=True,
        query="user experience design creative industries"),
    "ev": _j("أخصائي سيارات كهربائية", "يشغّل ويصون المركبات الكهربائية والذكية.", "up", [
        ("wef", 1, "أخصائيو المركبات الكهربائية وذاتية القيادة: نمو متوقع 48%.")],
        ["المركبات الكهربائية وصيانتها", "الأتمتة الصناعية والتحكم"],
        ["سيارات كهربائية", "مركبات كهربائية", "electric vehicle"], query="electric vehicles workforce skills"),
    "iot": _j("أخصائي أجهزة ذكية", "يربط الأجهزة والمصانع والمزارع بالإنترنت.", "up", [
        ("wef", 1, "أخصائيو إنترنت الأشياء: نمو متوقع 42%.")],
        ["إنترنت الأشياء", "الأتمتة الصناعية والتحكم"], ["إنترنت الأشياء", "iot", "أنظمة مدمجة"],
        query="internet of things workforce skills"),
    "solar": _j("فني طاقة شمسية", "يركّب ويصون ألواح الطاقة الشمسية.", "up", [
        ("bls35", 1, "فنيو تركيب الألواح الشمسية: نمو متوقع 36.5%."),
        ("wef", 1, "مهندسو الطاقة المتجددة ضمن أسرع 15 وظيفة نموًا.")],
        ["أنظمة الطاقة المتجددة", "نظم السلامة والصحة المهنية"],
        ["طاقة شمسية", "طاقة متجددة", "solar", "renewable energy"], query="renewable energy jobs skills"),
    "nurse": _j("ممرض متخصص", "يقدّم رعاية متقدمة ويتابع المرضى.", "up", [
        ("bls35", 1, "الممرضون الممارسون: نمو متوقع 41%، الأسرع بين كل المهن التفصيلية."),
        ("wef", 1, "وظائف الرعاية والتمريض ضمن الأكثر زيادة بالأعداد حتى 2030.")],
        ["المعلوماتية الصحية", "الرعاية الصحية عن بعد"], ["ممرض", "ممرضة", "تمريض", "nurse"],
        query="nursing workforce digital health"),
    "producer": _j("منتج ومخرج محتوى", "يقود إنتاج الفيديو والأفلام والبودكاست.", "shift", [
        ("blscreative", 1, "المنتجون والمخرجون: نمو متوقع 4.9%."),
        ("unesco", -1, "إيرادات صنّاع المحتوى المرئي معرضة لخسارة 21% بحلول 2028 بسبب المحتوى المولّد آليًا.")],
        ["إنتاج المحتوى الإبداعي الرقمي", "إدارة المشروعات الثقافية وحقوق الملكية", "هندسة الأوامر"],
        ["مخرج", "منتج فني", "صانع محتوى", "content creator", "producer", "مونتير", "مونتاج", "video editor"], creative=True,
        move="تعلّم إدارة الإنتاج والحقوق، واستخدم الذكاء الاصطناعي أداة تنفيذ.", query="generative AI audiovisual industry"),
    "artdirector": _j("مدير فني", "يحدد الشكل البصري للحملات والأفلام والعلامات.", "up", [
        ("blscreative", 1, "المديرون الفنيون: نمو متوقع 4.2%، أعلى من متوسط كل المهن.")],
        ["إنتاج المحتوى الإبداعي الرقمي", "هندسة الأوامر", "إدارة المشروعات الثقافية وحقوق الملكية"],
        ["مدير فني", "art director", "مدير إبداعي", "creative director"], creative=True, query="art direction generative AI"),
    "events": _j("منظم فعاليات ثقافية", "ينظم المعارض والمهرجانات والمؤتمرات.", "up", [
        ("blscreative", 1, "منظمو الفعاليات والمؤتمرات: نمو متوقع 4.8%.")],
        ["إدارة المشروعات الثقافية وحقوق الملكية", "التسويق الرقمي والتجارة الإلكترونية"],
        ["منظم فعاليات", "منسق فعاليات", "event planner", "event coordinator"], creative=True,
        query="cultural events management employment"),
    "architect": _j("مهندس معماري", "يصمم المباني والفراغات.", "up", [
        ("blscreative", 1, "المعماريون: نمو متوقع 3.9%، أعلى قليلًا من متوسط كل المهن.")],
        ["نمذجة معلومات البناء", "العمارة الخضراء والمدن الذكية"], ["معماري", "architect"], creative=True,
        query="building information modeling architects skills"),
    "translator": _j("مترجم", "ينقل المعنى والثقافة بين اللغات.", "shift", [
        ("blstr", 1, "المترجمون: نمو متوقع 2%، أبطأ من المتوسط."),
        ("unescodub", -1, "مترجمو الدبلجة معرضون لخسارة 56% من الإيرادات بحلول 2028.")],
        ["التحرير اللاحق للترجمة الآلية", "المعالجة الآلية للغة العربية"],
        ["مترجم", "مترجمة", "translator", "ترجمة"], creative=True,
        move="انتقل إلى مراجعة الترجمة الآلية وتكييف المحتوى ثقافيًا.", query="machine translation translators labor market"),
    "graphic": _j("مصمم جرافيك", "يصمم الهويات البصرية والإعلانات والمطبوعات.", "down", [
        ("blsgd", -1, "مصممو الجرافيك: تراجع متوقع 2%."),
        ("wef", -1, "ظهر المصمم الجرافيكي لأول مرة قرب قائمة أسرع 10 وظائف تراجعًا."),
        ("demirci", -1, "إعلانات العمل الحر لصناعة الصور نقصت 17% بعد أدوات توليد الصور.")],
        ["إنتاج المحتوى الإبداعي الرقمي", "هندسة الأوامر"],
        ["مصمم جرافيك", "مصممة جرافيك", "graphic designer", "جرافيك"], creative=True,
        move="ابنِ على مهارتك: مصمم تجربة مستخدم أو مدير فني.", query="generative AI graphic designers"),
    "music": _j("موسيقي وصانع صوت", "يؤلف وينتج الموسيقى والمؤثرات.", "shift", [
        ("unesco", -1, "إيرادات صنّاع الموسيقى معرضة لخسارة 24% بحلول 2028 بسبب المحتوى المولّد آليًا."),
        ("blscreative", 1, "فنيو الصوت والفيديو: نمو متوقع 3.3%.")],
        ["إنتاج المحتوى الإبداعي الرقمي", "إدارة المشروعات الثقافية وحقوق الملكية"],
        ["موسيقي", "ملحن", "مهندس صوت", "sound engineer", "musician"], creative=True,
        move="ركّز على العروض الحية وتصميم الصوت للألعاب وإدارة حقوقك.", query="generative AI music creators income"),
    "writer": _j("كاتب محتوى", "يكتب للمواقع والحملات ووسائل التواصل.", "down", [
        ("demirci", -1, "وظائف العمل الحر سهلة الأتمتة في الكتابة والبرمجة نقصت 21% خلال 8 أشهر من ظهور ChatGPT.")],
        ["التحقق من المعلومات", "التسويق الرقمي والتجارة الإلكترونية", "هندسة الأوامر"],
        ["كاتب محتوى", "كاتبة محتوى", "content writer", "copywriter"], creative=True,
        move="انتقل إلى استراتيجية المحتوى والسرد التفاعلي والتحقق من المعلومات.", query="generative AI writers freelance demand"),
    "heritage": _j("أخصائي تراث رقمي", "يحوّل التراث والأرشيف إلى تجارب رقمية ومنتجات.", "new", [
        ("unctad", 0, "صادرات الخدمات الإبداعية بلغت 1.7 تريليون دولار في 2024، بزيادة 12% في سنة."),
        ("pavlidis", 0, "الأبحاث توثق توسع أنظمة التوصية الذكية في التراث الثقافي.")],
        ["الرقمنة وحفظ التراث الرقمي", "الميتاداتا ومعايير الوصف", "تطوير الواقع الممتد"],
        ["تراث رقمي", "رقمنة", "digital heritage", "أمين متحف", "digitization"], creative=True, query="digital heritage professionals skills"),
    "games": _j("مصمم ألعاب وتجارب غامرة", "يصمم ألعابًا وتجارب واقع افتراضي للتعليم والسياحة.", "new", [
        ("unctad24", 0, "البرمجيات 41.3% من صادرات الخدمات الإبداعية، وهي أكبر مكوّن فيها.")],
        ["تطوير الواقع الممتد", "البرمجة بلغة بايثون", "إنتاج المحتوى الإبداعي الرقمي"],
        ["مصمم ألعاب", "مطور ألعاب", "game developer", "game designer", "واقع افتراضي", "unity"], creative=True,
        query="serious games design education"),
    "dataentry": _j("مدخل بيانات", "ينقل البيانات يدويًا إلى الأنظمة.", "down", [
        ("wef", -1, "كتبة إدخال البيانات: تراجع متوقع 26%.")], ["تحليل البيانات", "أتمتة سير العمل بالذكاء الاصطناعي"],
        ["مدخل بيانات", "إدخال بيانات", "data entry"], move="تعلّم تحليل البيانات وأتمتة العمل.", query="clerical automation employment"),
    "teller": _j("صراف بنك", "ينفذ معاملات العملاء النقدية في الفرع.", "down", [
        ("wef", -1, "صرافو البنوك: تراجع متوقع 31%.")], ["التقنية المالية والمدفوعات الرقمية", "تحليل البيانات"],
        ["صراف", "تيلر", "bank teller", "teller"], move="انتقل إلى خدمة العملاء الرقمية والتقنية المالية.", query="digital banking employment"),
    "secretary": _j("سكرتير ومساعد إداري", "ينظم المواعيد والمراسلات.", "down", [
        ("wef", -1, "المساعدون الإداريون والسكرتارية: تراجع متوقع 20%."),
        ("bls35", -1, "وظائف الدعم المكتبي والإداري: تراجع متوقع 4%، الأسرع بين المجموعات الكبرى.")],
        ["أتمتة سير العمل بالذكاء الاصطناعي", "إدارة المخاطر والأزمات"],
        ["سكرتير", "سكرتيرة", "مساعد إداري", "secretary", "administrative assistant"],
        move="تعلّم إدارة المشروعات وأتمتة المكاتب.", query="clerical occupations generative AI exposure"),
    "bookkeeper": _j("كاتب حسابات ومرتبات", "يسجل القيود والمرتبات اليومية.", "down", [
        ("wef", -1, "كتبة الحسابات والمرتبات: تراجع متوقع 18%.")],
        ["المحاسبة الضريبية والفوترة الإلكترونية", "تحليل البيانات"],
        ["كاتب حسابات", "ماسك دفاتر", "bookkeeper", "payroll clerk"], move="انتقل إلى التحليل المالي والفوترة الإلكترونية.",
        query="accounting automation employment"),
    "print": _j("عامل طباعة", "يشغّل ماكينات الطباعة التقليدية.", "down", [
        ("wef", -1, "عمال الطباعة والحرف المرتبطة بها: تراجع متوقع 20%.")],
        ["إنتاج المحتوى الإبداعي الرقمي", "التصنيع الذكي والتوأم الرقمي"], ["عامل طباعة", "فني طباعة", "printing"],
        creative=True, move="انتقل إلى النشر الرقمي والطباعة عند الطلب.", query="digital publishing skills"),
}


def confidence(job: dict) -> tuple:
    """(قوة الدليل، شرحها): تُحسب من عدد الجهات المستقلة واتفاقها، لا من رأينا."""
    signs = {}
    for item in job["evidence"]:
        if item["sign"]:
            signs.setdefault(SOURCES[item["source"]][0], set()).add(item["sign"])
    found = set().union(*signs.values()) if signs else set()
    if not found:
        return "دليل أولي", "مؤشرات عن السوق كله، ولا توجد بعد توقعات منشورة لهذه الوظيفة بعينها."
    if len(found) > 1:
        return "الأدلة مختلفة", "المصادر لا تتفق على اتجاه واحد، فاقرأها قبل أن تقرر."
    if len(signs) >= 2:
        reports = len({item["source"] for item in job["evidence"] if item["sign"]})
        bodies = "جهتين مستقلتين" if len(signs) == 2 else f"{len(signs)} جهات مستقلة"
        who = "جهتان مستقلتان تتفقان" if reports == len(signs) == 2 else f"{reports} مصادر من {bodies} تتفق"
        extra = sum(not item["sign"] for item in job["evidence"])  # يصف الوضع الحالي ولا يتوقع اتجاهًا
        more = {0: "", 1: " ومعهما مصدر إضافي يصف الطلب الحالي."}.get(extra, f" ومعهما {extra} مصادر إضافية تصف الطلب الحالي.")
        return "دليل قوي", f"{who} على الاتجاه نفسه.{more}"
    return "دليل متوسط", "جهة واحدة موثوقة، ونحتاج مصدرًا ثانيًا للتأكيد."


def jobs(verdict: str | None = None, creative: bool | None = None) -> dict:
    return {k: j for k, j in JOBS.items() if verdict in (None, j["verdict"]) and creative in (None, j["creative"])}


def skill_demand_map() -> dict:
    """المهارة -> الوظائف الصاعدة أو الناشئة التي تحتاجها."""
    out = {}
    for job in JOBS.values():
        if job["verdict"] in ("up", "new"):
            for skill in job["skills"]:
                out.setdefault(skill, []).append(job["name"])
    return out


def match_job(text: str):
    """مفتاح الوظيفة صاحبة أطول كلمة دالة وردت في النص، أو None."""
    haystack = match_key(text)
    return next((key for word, key in _WORDS if contains_term(haystack, word)), None) if haystack.strip() else None


# الأطول أولًا: «محلل بيانات» قبل «بيانات»، فيكفي أول تطابق
_WORDS = sorted(((w, k) for k, j in JOBS.items() for w in j["keywords"]), key=lambda p: -len(match_key(p[0])))
