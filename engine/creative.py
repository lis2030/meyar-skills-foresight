"""الصناعات الإبداعية: المهن الإبداعية من دليل المهن، وربطها بأهداف منشورة في مصر والدول العربية والعالم، وبناء ملف مشروع.

كل رقم هنا منقول عن مصدر. الربط بين المهنة والاستراتيجية اجتهاد من نواة، ويُعرض على أنه كذلك.
"""
from collections import Counter
from datetime import date
from functools import lru_cache
from html import escape
from math import ceil

from engine import atlas, curriculum_gap
from engine.places import ABROAD, PLACES

# المفتاح: (الجهة، العنوان، الرابط، النطاق) بنفس شكل future.SOURCES
SOURCES = {
    "vision": ("وزارة التخطيط المصرية", "رؤية مصر 2030 المحدثة: هدف إثراء الحياة الثقافية",
               "https://mped.gov.eg/Files/Egypt_Vision_2030_EnglishDigitalUse.pdf", "مصر، حتى 2030"),
    "crafts": ("رئاسة مجلس الوزراء المصري", "إطلاق الاستراتيجية القومية للحرف اليدوية 2025–2030",
               "https://www.eip.gov.eg/IDSC/News/View.aspx?ID=21174", "مصر، حتى 2030"),
    "craftsis": ("الهيئة العامة للاستعلامات", "أهداف الاستراتيجية الوطنية للحرف اليدوية",
                 "https://sis.gov.eg/ar/%D9%85%D8%B5%D8%B1/%D8%A7%D9%84%D8%AB%D9%82%D8%A7%D9%81%D8%A9/"
                 "%D8%A7%D9%84%D8%A7%D8%B3%D8%AA%D8%B1%D8%A7%D8%AA%D9%8A%D8%AC%D9%8A%D8%A7%D8%AA-"
                 "%D8%A7%D9%84%D8%AB%D9%82%D8%A7%D9%81%D9%8A%D8%A9/%D8%A7%D9%84%D8%A7%D8%B3%D8%AA%D8%B1%D8%A7%D8%AA"
                 "%D9%8A%D8%AC%D9%8A%D8%A9-%D8%A7%D9%84%D9%88%D8%B7%D9%86%D9%8A%D8%A9-%D9%84%D9%84%D8%AD%D8%B1%D9%81-"
                 "%D8%A7%D9%84%D9%8A%D8%AF%D9%88%D9%8A%D8%A9-2025-2030/", "مصر، حتى 2030"),
    "ip": ("المنظمة العالمية للملكية الفكرية (الويبو)", "نص الاستراتيجية الوطنية للملكية الفكرية في مصر، سبتمبر 2022",
           "https://www.wipo.int/wipolex/en/legislation/details/22399", "مصر، حتى 2027"),
    "games": ("Egypt Today، عن تقرير مركز معلومات مجلس الوزراء وتقدير IMARC", "حجم سوق الألعاب في مصر، سبتمبر 2026",
              "https://www.egypttoday.com/Article/1/149654/Egypt-gaming-market-nears-1B-projected-to-hit-1-8B", "مصر، حتى 2034"),
    "unctadeg": ("الأونكتاد", "آفاق الاقتصاد الإبداعي 2024، الفصل الأول",
                 "https://unctad.org/system/files/official-document/ditctsce2024d2_ch01_en.pdf", "مصر، 2020"),
    "euromed": ("شبكة اقتصاديي المتوسط EMEA", "الصناعات الإبداعية في مصر ولبنان وتونس، 2023",
                "https://euromed-economists.org/wp-content/uploads/2023/07/Policy_paper_CCI_compressed.pdf", "مصر ولبنان وتونس"),
    "saudi": ("Arab News، نقلًا عن وزير الثقافة", "مستهدفات قطاع الثقافة في رؤية السعودية 2030",
              "https://www.arabnews.com/node/2605398/business-economy", "السعودية، حتى 2030"),
    "saudijobs": ("Arab News، نقلًا عن وزارة الثقافة", "الاستثمار الثقافي في السعودية: الوظائف والخريجون",
                  "https://www.arabnews.com/node/2622478/amp", "السعودية، حتى 2030"),
    "uae": ("حكومة الإمارات", "الاستراتيجية الوطنية للصناعات الثقافية والإبداعية",
            "https://u.ae/ar/about-the-uae/strategies-initiatives-and-awards/strategies-plans-and-visions/finance-and-economy/"
            "national-strategy-for-the-cultural-and-creative-industries", "الإمارات، حتى 2031"),
    "tunisia": ("باب نت، نقلًا عن رئيسة الحكومة", "مساهمة القطاع الثقافي في الناتج، ميزانية 2027",
                "https://www.babnet.net/cadredetail-339382.asp", "تونس، 2027"),
    "unesco25": ("اليونسكو", "التقرير العالمي عن السياسات الثقافية 2025: الثقافة، الهدف الغائب", "https://doi.org/10.58337/REJU6051", "العالم"),
}

# ---------- المهن الإبداعية ----------
# مجموعات ISCO-08 الثقافية: إطار اليونسكو للإحصاءات الثقافية 2009 (جدول 1 في دليل التوظيف الثقافي)، ومعها فنيو الصوت والصورة 3521 من قائمة يوروستات.
# أخذنا منها المجموعات التي فيها عمل إبداعي أو ثقافي مباشر، وتركنا المساحة وتخطيط المدن والاجتماع وتدريس اللغات.
FRAME = ("اليونسكو، إطار الإحصاءات الثقافية 2009", "https://uis.unesco.org/sites/default/files/documents/uis_clt_ce_manual_2015_0.pdf")
FAMILIES = {"design": "التصميم", "media": "الإعلام والمحتوى", "arts": "الفنون والأداء", "crafts": "الحرف الإبداعية", "heritage": "التراث والمتاحف والمكتبات"}
# المجموعة: (العائلة، نموذج المشروع المعتاد)
_GROUPS = {
    "2161": ("design", "interior_design"), "2162": ("design", "interior_design"), "2163": ("design", "fashion_design"), "2166": ("design", "graphic_design"), "3432": ("design", "interior_design"),
    "2641": ("media", "creative_writing"), "2642": ("media", "creative_journalism"), "2643": ("media", "digital_publishing"), "2654": ("media", "film_tv"), "2656": ("media", "digital_storytelling"),
    "3431": ("media", "photography"), "3521": ("media", "film_tv"),
    "2354": ("arts", "music_audio"), "2355": ("arts", "performing_arts"), "2651": ("arts", "visual_arts"), "2652": ("arts", "music_audio"), "2653": ("arts", "performing_arts"),
    "2655": ("arts", "performing_arts"), "2659": ("arts", "performing_arts"), "3435": ("arts", "performing_arts"),
    "2621": ("heritage", "digital_heritage"), "2622": ("heritage", "digital_heritage"), "3433": ("heritage", "digital_heritage"), "4411": ("heritage", "digital_heritage"),
    "7312": ("crafts", "handmade"), "7313": ("crafts", "handmade"), "7314": ("crafts", "handmade"), "7315": ("crafts", "handmade"), "7316": ("crafts", "handmade"), "7317": ("crafts", "handmade"),
    "7318": ("crafts", "handmade"), "7319": ("crafts", "handmade"), "7522": ("crafts", "handmade"), "7531": ("crafts", "fashion_design"), "7532": ("crafts", "fashion_design"),
    "7533": ("crafts", "handmade"), "7536": ("crafts", "handmade"),
}
# مهن مفردة من مجموعتين يعدهما الإطار ثقافيتين جزئيًا (2431 و2513)
_SINGLES = {"advertising copywriter": ("media", "advertising_pr"), "creative director": ("media", "advertising_pr"), "advertising specialist": ("media", "advertising_pr"),
            "user interface designer": ("design", "graphic_design"), "digital games developer": ("design", "game_dev")}
# مهن داخل المجموعات نفسها لكنها تشغيل أو فرز أو إصلاح لا عمل إبداعي فيه
_LEFT = {"hand brick moulder", "sports equipment repair technician", "fishing net maker", "hide grader", "clothing product grader", "zoo registrar", "taxidermist", "information manager",
         "graphologist", "orthopaedic footwear technician", "sewing machinist", "hand lasting operator", "footwear hand sewer", "leather goods hand cutting operator",
         "leather goods manual operator", "leather goods finishing operator", "made-up textile articles manufacturer", "clothing cutter", "shoe repairer", "jewellery polisher",
         "jewellery repairer", "instrument technician", "performance rental technician"}
_KIND = {name: kind for kind, names in {
    "industrial_design": "automotive designer|industrial designer|furniture designer|model maker|puppet designer|jewellery designer|miniature set designer",
    "animation": "animator|3D animator|stop-motion animator|animation layout artist|animation director|storyboard artist|cartoonist", "vr_ar": "3D modeller|media integration operator",
    "game_dev": "digital games designer", "multimedia": "digital media designer|video artist|audio-visual technician|video technician", "digital_art": "digital artist|illustrator",
    "digital_publishing": "desktop publisher|book editor|technical communicator|magazine editor|copy editor", "digital_media": "vlogger|blogger|fact checker|picture editor",
    "film_tv": "script writer|special effects artist|assistant video and motion picture director|location manager|script supervisor|stunt performer|broadcasting programme director|extra|stand-in",
    "digital_storytelling": "podcast producer|radio producer|voice-over artist", "photography": "photography teacher|photographer",
    "music_audio": "lyricist|music producer|sound operator|sound mastering engineer|sound editor|sound designer|boom operator|recording studio technician|audio production technician",
    "performing_arts": "dramaturge|technical director|performance lighting director|stage director|set designer|scenic painter|performance video operator|performance lighting designer|performance video designer",
    "creative_marketing": "visual merchandiser|merchandiser", "advertising_pr": "art director", "visual_arts": "visual arts teacher|arts education officer|art administrator|art handler",
    "handmade": "glass artist|ceramicist|embroiderer", "graphic_design": "sign maker"}.items() for name in names.split("|")}


@lru_cache(maxsize=1)
def _all() -> dict:
    """رقم المهنة -> (العائلة، نموذج المشروع)."""
    out = {}
    for job in atlas.common_first():
        place = _SINGLES.get(job["en"]) or (_GROUPS.get(job["isco"]) if job["en"] not in _LEFT else None)
        if place:
            out[job["id"]] = (place[0], _KIND.get(job["en"], place[1]))
    return out


def jobs(family: str = "", goal: str = "") -> list:
    """المهن الإبداعية، الشائعة أولًا. goal: التي تخدم هدفًا بعينه."""
    return [atlas.jobs()[i] for i, (f, kind) in _all().items() if family in ("", f) and (not goal or goal in ALIGN[kind].split())]


def is_creative(job_id: str) -> bool:
    return job_id in _all()


def family(job_id: str) -> str:
    return _all()[job_id][0]


def kind(job_id: str) -> str:
    return _all()[job_id][1]


def sizes() -> Counter:
    return Counter(f for f, _ in _all().values())


# نموذج المشروع | فكرة بداية | جهات قد تهتم. كتبتها نواة
_START = """
digital_heritage|جولة افتراضية لموقع أثري في محافظتك بنص عربي وإنجليزي|وزارة السياحة والآثار، المتاحف
creative_writing|سلسلة قصصية مستوحاة من حكايات منطقتك تُنشر رقميًا وصوتيًا|دور النشر، قصور الثقافة
digital_storytelling|بودكاست يوثق مهنًا وحرفًا مهددة بالاندثار|المنصات الرقمية، قصور الثقافة
digital_publishing|دار نشر رقمية صغيرة لكتب الأطفال بالعربية|دور النشر، المكتبات العامة
digital_media|منصة أخبار محلية مصورة لشباب المحافظة|المؤسسات الإعلامية
creative_journalism|تحقيق صحفي بالبيانات عن سوق العمل في الصعيد|المؤسسات الصحفية
film_tv|فيلم وثائقي قصير عن شخصية أو مكان في مدينتك|المركز القومي للسينما، شركات الإنتاج
advertising_pr|حملة تسويق لمنتج حرفي محلي|وكالات الإعلان، جهاز تنمية المشروعات
creative_marketing|متجر رقمي لمنتجات خمسة حرفيين من محافظتك|جهاز تنمية المشروعات، المتاجر الإلكترونية
photography|بنك صور عربي للحياة اليومية والمهن|وكالات الصور، هيئة تنشيط السياحة
visual_arts|معرض طلابي بنسخة رقمية تُباع أعماله|قطاع الفنون التشكيلية، الجاليريهات
performing_arts|عرض مسرحي متنقل عن قضية مجتمعية|البيت الفني للمسرح، الجامعات
music_audio|مكتبة مؤثرات وألحان من البيئة المصرية للألعاب والأفلام|شركات الإنتاج، الأوبرا
digital_art|مجموعة أعمال رقمية مستوحاة من الزخارف المصرية|الجاليريهات، شركات الألعاب
animation|مسلسل رسوم قصير للأطفال بالعربية|قنوات الأطفال، منصات التعليم
fashion_design|خط ملابس يستلهم النسيج اليدوي المحلي|مصانع النسيج، مجلس الحرف
interior_design|إعادة تصميم مكتبة كليتك لتصبح مساحة إبداع|شركات التصميم، الجامعات
industrial_design|منتج منزلي من خامات معاد تدويرها|اتحاد الصناعات، حاضنات الأعمال
graphic_design|هوية بصرية كاملة لمدينتك أو جامعتك|المحافظات، وكالات الإعلان
multimedia|مكتبة فيديوهات قصيرة تشرح مقررًا جامعيًا|الجامعات، منصات التعليم
game_dev|لعبة موبايل عن التاريخ المصري|شركات الألعاب، ITIDA
vr_ar|معمل علمي افتراضي لطلاب الجامعة|الجامعات، المتاحف
handmade|مجموعة من 3 قطع تُباع بالطلب، لكل قطعة بطاقة بحكايتها|جهاز تنمية المشروعات، قصور الثقافة
"""
START = {r[0]: {"project": r[1], "sponsor": r[2]} for r in (line.split("|") for line in _START.strip().splitlines())}


def start(job_id: str) -> dict:
    return START[kind(job_id)]


# المفتاح: (النطاق، الاسم، الرقم، ما يعنيه، المصدر، ماذا يعني للمبدع)
STRATEGIES = {
    "vision": ("egypt", "رؤية مصر 2030", "هدف رسمي", "دعم الصناعات الثقافية كمصدر قوة اقتصادية، وحماية ملكيتها الفكرية، واكتشاف المبدعين",
               "vision", "اربط مشروعك بإتاحة الثقافة أو حفظ التراث، خصوصًا خارج القاهرة."),
    "crafts": ("egypt", "استراتيجية الحرف اليدوية 2025–2030", "600 مليون $", "صادرات مستهدفة في 2030، مع 120 ألف فرصة عمل جديدة و15 تكتلًا حرفيًا",
               "crafts", "الحرفي يحتاج من يصمم ويصور ويسوق ويصدّر. هذه وظيفتك."),
    "ip": ("egypt", "استراتيجية الملكية الفكرية", "2022–2027", "إطار وطني لتطوير منظومة الملكية الفكرية", "ip",
           "وثّق حقوقك من أول يوم. العمل الموثق يمكن ترخيصه وبيعه أكثر من مرة."),
    "games": ("egypt", "سوق الألعاب المصري", "912.9 مليون $", "حجم السوق في 2025، والمتوقع 1.8 مليار في 2034", "games",
              "السوق موجود، والفرصة في محتوى عربي أصلي لا في الاستهلاك."),
    "saudi": ("arab", "السعودية: رؤية 2030", "3%", "من الناتج المحلي هدف قطاع الثقافة في 2030، أي 180 مليار ريال", "saudi",
              "سوق قريب بلغتك. جهّز معرض أعمال احترافيًا بالعربية والإنجليزية."),
    "uae": ("arab", "الإمارات: استراتيجية 2031", "5%", "من الناتج المحلي هدف الصناعات الثقافية والإبداعية في 2031", "uae",
            "ابدأ بخدمات عن بعد: تصميم ومحتوى وترجمة إبداعية."),
}
SCOPES = {"egypt": "مصر", "arab": "الدول العربية", "world": "العالم"}
FACTS = {  # النطاق -> أرقام إضافية (الرقم، النص، المصدر)
    "egypt": [("3%", "من الناتج المحلي: مساهمة القطاعات الثقافية والإبداعية في 2020", "unctadeg"),
              ("4.34%", "من الإنفاق الحكومي مستهدف للثقافة والترفيه والشؤون الدينية في 2030", "vision"),
              ("70%", "من السوق المحلية نصيب مستهدف للمنتجات اليدوية المصرية في 2030", "craftsis")],
    "arab": [("346 ألف", "وظيفة ثقافية تستهدفها السعودية في 2030", "saudijobs"),
             ("3%", "من الناتج المحلي مستهدف القطاع الثقافي في تونس خلال 2027", "tunisia")],
    "world": [("3.39%", "من الناتج العالمي تأتي من الصناعات الثقافية والإبداعية", "unesco25"),
              ("3.55%", "من وظائف العالم في هذه الصناعات", "unesco25")],
}

# نموذج المشروع -> الاستراتيجيات التي يخدمها (اجتهاد من نواة)
ALIGN = {
    "digital_heritage": "vision saudi uae", "creative_writing": "vision ip saudi uae",
    "digital_storytelling": "vision ip uae", "digital_publishing": "ip vision uae", "digital_media": "vision uae",
    "creative_journalism": "vision uae", "film_tv": "vision ip saudi uae", "advertising_pr": "crafts uae",
    "creative_marketing": "crafts uae", "photography": "crafts vision uae", "visual_arts": "vision crafts saudi uae",
    "performing_arts": "vision saudi uae", "music_audio": "ip vision saudi uae", "digital_art": "crafts ip uae",
    "animation": "games ip uae", "fashion_design": "crafts saudi uae", "interior_design": "crafts uae",
    "industrial_design": "crafts ip uae", "graphic_design": "crafts ip uae", "multimedia": "vision uae", "game_dev": "games ip uae",
    "vr_ar": "vision games saudi uae", "handmade": "crafts vision uae",
}

# مدن مبدعة أعلنتها اليونسكو (المصدر: places.UCCN)
CITIES = {"crafts": ["أسوان", "القاهرة", "الأحساء", "الشارقة"], "film": ["الجيزة"], "design": ["الرياض", "دبي"], "literature": ["الطائف", "السليمانية"],
          "music": ["الصويرة"]}
CITY_FIELDS = {"crafts": "الحرف والفنون الشعبية", "film": "السينما", "design": "التصميم", "literature": "الأدب", "music": "الموسيقى"}
_CITY = {"crafts": "handmade advertising_pr creative_marketing photography visual_arts digital_art fashion_design", "film": "film_tv animation digital_storytelling",
         "design": "interior_design industrial_design graphic_design fashion_design", "music": "music_audio",
         "literature": "creative_writing digital_publishing"}

GOVERNORATES = ["المنيا", *sorted(p for p in PLACES if p != "المنيا"), ABROAD]
MARKETS = {"local": ("محافظتي ومصر", "بيع مباشر ومعارض محلية ومتجر رقمي"),
           "arab": ("الدول العربية", "معرض أعمال بالعربية والإنجليزية، وخدمات عن بعد، وشريك محلي في السوق المستهدف"),
           "world": ("العالم", "منصة بيع دولية، ووصف بالإنجليزية، وحساب الشحن والضرائب والترخيص قبل التسعير")}
RIGHTS = ["احتفظ بالملفات الأصلية وتواريخها ومسوداتها.", "اكتب اتفاقًا بسيطًا مع كل شريك: من يملك ماذا، وكيف يُقسم الدخل.",
          "استخدم خطوطًا وصورًا وموسيقى مرخصة، واحفظ إثبات الترخيص.", "خذ موافقة مكتوبة من كل شخص يظهر في عملك.",
          "اذكر أين استخدمت الذكاء الاصطناعي، وراجع شروط الأداة قبل البيع.",
          "اسأل الجهة المختصة بالملكية الفكرية عن تسجيل العمل أو العلامة قبل النشر الواسع."]


def strategies(job_id: str) -> list:
    return [STRATEGIES[k] for k in ALIGN[kind(job_id)].split()]


def cities(job_id: str) -> list:
    """(المجال، المدن) المرتبطة بالمهنة."""
    return [(CITY_FIELDS[f], CITIES[f]) for f, names in _CITY.items() if kind(job_id) in names.split()]


def economics(start: float, price: float, cost: float) -> dict:
    """نقطة التعادل: كم وحدة تُباع حتى تعود تكلفة البداية."""
    margin = price - cost
    return {"margin": margin, "units": ceil(start / margin) if margin > 0 else None,
            "share": round(100 * margin / price) if price > 0 else 0}


def plan(job_id: str, idea: str = "") -> list:
    """خطة 90 يومًا: (المدة، العمل، ما الذي يثبت أنه تم)."""
    p, skills = start(job_id), [s["ar"] for s in atlas.doing(atlas.jobs()[job_id], 2)]
    return [
        ("الأسبوعان\u00a01\u00a0و2", "قابل 10 أشخاص من جمهورك واسألهم عن المشكلة قبل أن تعرض الحل", "ملخص من صفحة واحدة بما قالوه"),
        ("الأسابيع\u00a03\u00a0إلى\u00a05", f"اصنع نموذجًا أوليًا صغيرًا من: {(idea or p['project']).rstrip('. ')}. وتعلّم أثناء ذلك: {'، و'.join(skills)}", "نموذج يمكن لمسه أو تشغيله"),
        ("الأسابيع\u00a06\u00a0إلى\u00a09", "اعرضه على 5 مشترين أو جهات، وعدّله، وحاول بيع أول نسخة", "أول بيع أو خطاب اهتمام مكتوب"),
        ("الأسابيع\u00a010\u00a0إلى\u00a012", f"قدّمه لجهة راعية مثل: {p['sponsor']}، بأرقام حقيقية من التجربة", "عرض من 5 شرائح وقرار: تكبير أو تعديل أو توقف"),
    ]


def dossier_html(d: dict) -> str:
    """ملف مشروع من صفحتين تقريبًا، يصلح للتقديم إلى مسابقة أو جهة راعية بعد مراجعته."""
    p, name, money = start(d["path"]), atlas.jobs()[d["path"]]["ar"], economics(d["start"], d["price"], d["cost"])
    number = lambda v: f"{v:,.0f} جنيه"
    aligned = [{"الاستراتيجية": s[1], "المستهدف": f"{s[2]} {s[3]}", "المصدر": SOURCES[s[4]][0]} for s in strategies(d["path"])]
    listed = lambda items: "<ul>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>"
    table = curriculum_gap.table_html
    even = f"تحتاج إلى بيع {money['units']:,} وحدة لتعود تكلفة البداية." if money["units"] else "السعر الحالي لا يغطي تكلفة الوحدة. عدّله قبل التقديم."
    body = (f'<div class="facts"><div><b>المهنة</b>{escape(name)}</div><div><b>المكان</b>{escape(d["place"])}</div>'
            f'<div><b>تكلفة البداية</b>{number(d["start"])}</div><div><b>نقطة التعادل</b>{f"{money['units']:,} وحدة" if money["units"] else "—"}</div></div>'
            f"<h2>المشكلة</h2><p>{escape(d['problem'] or 'لم تُكتب بعد')}</p><h2>الفكرة</h2><p>{escape(d['idea'] or p['project'])}</p>"
            f"<h2>ما يميز المكان</h2><p>{escape(d['unique'] or 'لم يُكتب بعد')}</p>"
            f"<h2>الجمهور والسوق</h2>{listed([f'{MARKETS[m][0]}: {MARKETS[m][1]}' for m in d['markets']])}"
            f"<h2>كيف يخدم المشروع الأهداف المنشورة؟</h2>{table(aligned)}"
            f"<h2>الشراكة الثلاثية</h2><p>المبدع، ومكتبة الجامعة (المكان والمصادر)، وجهة راعية مقترحة: {escape(p['sponsor'])}. لا يوجد اتفاق قائم بعد.</p>"
            "<h2>خطة 90 يومًا</h2>" + table([{"المدة": a, "العمل": b, "الدليل": c} for a, b, c in plan(d["path"], d["idea"])])
            + "<h2>الأرقام</h2>" + table([{"تكلفة البداية": number(d["start"]), "سعر الوحدة": number(d["price"]), "تكلفة الوحدة": number(d["cost"]),
                                         "الربح من الوحدة": number(money["margin"])}])
            + f"<p>{even} الأرقام من صاحب المشروع، ولا تشمل الضرائب.</p><h2>مؤشرات النجاح</h2>"
            + listed(["عدد من قابلتهم من الجمهور وما تغير بسببهم", "عدد المبيعات أو الاتفاقات المكتوبة", "عدد الشباب الذين كسبوا من المشروع"])
            + f"<h2>الحقوق</h2>{listed(RIGHTS)}<h2>تنبيه</h2><p>كتب صاحب المشروع هذا الملف بمساعدة نواة. الربط بالاستراتيجيات اجتهاد من نواة ولا يعني "
              "دعمًا رسميًا، وبند الحقوق ليس استشارة قانونية.</p>")
    return curriculum_gap.html_document(d["name"] or "ملف مشروع إبداعي", body, mode="evidence", institution=f"ملف مشروع إبداعي: {name}")


def hub_plan(chosen: list) -> list:
    names = "، ".join(atlas.jobs()[p]["ar"] for p in chosen)
    return [
        {"المرحلة": "الشهران\u00a01\u00a0و2", "العمل": "اختيار مساحة داخل المكتبة، ومنسق، وحصر أجهزة الكليات المتاحة", "المؤشر": "مساحة تعمل يومين أسبوعيًا على الأقل"},
        {"المرحلة": "الشهور\u00a03\u00a0إلى\u00a05", "العمل": f"دفعة أولى من 30 طالبًا في: {names}", "المؤشر": "30 طالبًا و10 نماذج أولى"},
        {"المرحلة": "الشهور\u00a06\u00a0إلى\u00a08", "العمل": "ربط كل نموذج بحرفي أو شركة أو جهة ثقافية", "المؤشر": "5 خطابات اهتمام مكتوبة"},
        {"المرحلة": "الشهور\u00a09\u00a0إلى\u00a012", "العمل": "معرض سنوي، وقياس دخل الطلاب ورأيهم، وقرار التوسع", "المؤشر": "3 مشروعات لها دخل، وتقرير منشور"},
    ]


def hub_html(institution: str, chosen: list) -> str:
    keys = list(dict.fromkeys(k for p in chosen for k in ALIGN[kind(p)].split()))
    aligned = [{"الاستراتيجية": STRATEGIES[k][1], "المستهدف": f"{STRATEGIES[k][2]} {STRATEGIES[k][3]}",
                "المهن التي تخدمه": "، ".join(atlas.jobs()[p]["ar"] for p in chosen if k in ALIGN[kind(p)].split())} for k in keys]
    projects = [{"المهنة": atlas.jobs()[p]["ar"], "مشروع البداية": start(p)["project"], "جهات مقترحة": start(p)["sponsor"]} for p in chosen]
    table = curriculum_gap.table_html
    body = (f'<div class="facts"><div><b>المؤسسة</b>{escape(institution)}</div><div><b>المهن</b>{len(chosen)}</div>'
            '<div><b>المدة</b>12 شهرًا</div><div><b>الدفعة الأولى</b>30 طالبًا</div></div>'
            "<p>مقترح لتحويل جزء من المكتبة إلى مساحة يصنع فيها الطلاب منتجات إبداعية، اعتمادًا على فكرة الشراكة الثلاثية في دراسة نواة.</p>"
            f"<h2>المهن</h2>{table(projects)}<h2>الأهداف التي يخدمها</h2>{table(aligned)}<h2>خطة السنة الأولى</h2>{table(hub_plan(chosen))}"
            "<h2>تنبيه</h2><p>المؤشرات أهداف مقترحة تراجعها الجامعة حسب إمكاناتها، وليست نتائج محققة. الجهات مقترحة ولا توجد اتفاقات قائمة.</p>")
    return curriculum_gap.html_document(f"مختبر الإبداع {date.today().year + 1}", body, mode="evidence", institution=institution)
