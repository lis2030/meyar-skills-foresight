"""استوديو الصناعات الإبداعية: ربط المسارات الـ 25 بأهداف منشورة في مصر والدول العربية والعالم، وبناء ملف مشروع.

كل رقم هنا منقول عن مصدر. الربط بين المسار والاستراتيجية اجتهاد من نواة، ويُعرض على أنه كذلك.
"""
from datetime import date
from html import escape
from math import ceil

from engine import curriculum_gap
from engine.paths import PATHS, creative_paths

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
    "ip": ("مصراوي، نقلًا عن رئيس الوزراء", "الاستراتيجية الوطنية للملكية الفكرية 2022–2027",
           "https://www.masrawy.com/news/news_egypt/details/2026/11/16/3079771", "مصر، حتى 2027"),
    "games": ("Egypt Today", "حجم سوق الألعاب في مصر، سبتمبر 2026",
              "https://www.egypttoday.com/Article/1/149654/Egypt-gaming-market-nears-1B-projected-to-hit-1-8B", "مصر، حتى 2034"),
    "unctadeg": ("الأونكتاد", "آفاق الاقتصاد الإبداعي 2024، الفصل الأول",
                 "https://unctad.org/system/files/official-document/ditctsce2024d2_ch01_en.pdf", "مصر، 2020"),
    "euromed": ("شبكة اقتصاديي المتوسط EMEA", "الصناعات الإبداعية في مصر ولبنان وتونس، 2023",
                "https://euromed-economists.org/wp-content/uploads/2023/07/Policy_paper_CCI_compressed.pdf", "مصر ولبنان وتونس"),
    "saudi": ("Arab News، نقلًا عن وزير الثقافة", "مستهدفات قطاع الثقافة في رؤية السعودية 2030",
              "https://www.arabnews.com/node/2605398/business-economy", "السعودية، حتى 2030"),
    "saudijobs": ("Arab News", "الاستثمار الثقافي في السعودية: الوظائف والخريجون",
                  "https://www.arabnews.com/node/2622478/amp", "السعودية، حتى 2030"),
    "uae": ("حكومة الإمارات", "الاستراتيجية الوطنية للصناعات الثقافية والإبداعية",
            "https://u.ae/ar/about-the-uae/strategies-initiatives-and-awards/strategies-plans-and-visions/finance-and-economy/"
            "national-strategy-for-the-cultural-and-creative-industries", "الإمارات، حتى 2031"),
    "tunisia": ("باب نت، نقلًا عن رئيسة الحكومة", "مساهمة القطاع الثقافي في الناتج، ميزانية 2027",
                "https://www.babnet.net/cadredetail-339382.asp", "تونس، 2027"),
    "unesco25": ("المجلس الدولي للمتاحف الحديثة CIMAM، نقلًا عن اليونسكو", "أول تقرير عالمي عن السياسات الثقافية 2025",
                 "https://cimam.org/news-archive/unesco-launches-first-global-report-on-cultural-policies/", "العالم"),
}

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

# المسار -> الاستراتيجيات التي يخدمها (اجتهاد من نواة)
ALIGN = {
    "digital_heritage": "vision saudi uae", "creative_writing": "vision ip saudi uae", "interactive_writing": "games ip uae",
    "digital_storytelling": "vision ip uae", "digital_publishing": "ip vision uae", "digital_media": "vision uae",
    "creative_journalism": "vision uae", "film_tv": "vision ip saudi uae", "advertising_pr": "crafts uae",
    "creative_marketing": "crafts uae", "photography": "crafts vision uae", "visual_arts": "vision crafts saudi uae",
    "performing_arts": "vision saudi uae", "music_audio": "ip vision saudi uae", "digital_art": "crafts ip uae",
    "generative_art": "ip uae", "animation": "games ip uae", "fashion_design": "crafts saudi uae", "interior_design": "crafts uae",
    "industrial_design": "crafts ip uae", "graphic_design": "crafts ip uae", "multimedia": "vision uae", "game_dev": "games ip uae",
    "edu_game_design": "games vision uae", "vr_ar": "vision games saudi uae",
}

# مدن مبدعة أعلنتها اليونسكو: (المدينة، المجال، الرابط)
_LIST25 = "https://www.siasat.com/?p=3290391"
CITIES = {
    "crafts": [("أسوان", "https://www.egyptindependent.com/?p=2501718"), ("القاهرة", "https://www.egyptindependent.com/?p=2501718"),
               ("الأحساء", _LIST25), ("الشارقة", "https://www.cis.at/en/?p=18072")],
    "film": [("الجيزة", "https://cairoscene.com/Buzz/Giza-Joins-UNESCO-Creative-Cities-Network-for-Film")],
    "design": [("الرياض", _LIST25), ("دبي", "https://www.dailynewsegypt.com/?p=640638")],
    "literature": [("الطائف", _LIST25), ("السليمانية", "https://www.cis.at/en/?p=18072")],
    "music": [("الصويرة", "https://academicnewsletter.sufe.edu.cn/info/461374")],
}
CITY_FIELDS = {"crafts": "الحرف والفنون الشعبية", "film": "السينما", "design": "التصميم", "literature": "الأدب", "music": "الموسيقى"}
_CITY = {"crafts": "advertising_pr creative_marketing photography visual_arts digital_art fashion_design", "film": "film_tv animation digital_storytelling",
         "design": "interior_design industrial_design graphic_design fashion_design", "music": "music_audio",
         "literature": "creative_writing interactive_writing digital_publishing"}

# ما يميز المحافظة: من مصدر منشور فقط. الباقي يكتبه صاحب المشروع.
PLACES = {
    "أسوان": ("الحرف والفنون الشعبية: مدينة مبدعة في شبكة اليونسكو منذ 2005", "https://www.egyptindependent.com/?p=2501718"),
    "القاهرة": ("الحرف والفنون الشعبية: مدينة مبدعة في شبكة اليونسكو منذ 2017", "https://www.egyptindependent.com/?p=2501718"),
    "الجيزة": ("السينما: مدينة مبدعة في شبكة اليونسكو منذ 2025", "https://cairoscene.com/Buzz/Giza-Joins-UNESCO-Creative-Cities-Network-for-Film"),
    "قنا": ("نسيج الفركة في نقادة، والفخار", "https://akhbarelyom.com/news/newdetails/3574585/1/محافظ-قنا-يتفقد-معرض-المنتجات-الحرفية-وا"),
    "الفيوم": ("فخار قريتي تونس والنزلة", "https://fjssj.journals.ekb.eg/article_270514_ea86fe350e0e01a3109f5dc0094c5d1c.pdf"),
    "الأقصر": ("الألباستر والحرف السياحية", "https://bfa.journals.ekb.eg/article_236403_8e1acf768fe5e4778bbd63ee5d95c767.pdf"),
    "سوهاج": ("نسيج أخميم", "https://www.albayan.ae/sports/2005-07-18-1.90683"),
}
GOVERNORATES = ["المنيا", "أسوان", "أسيوط", "الإسكندرية", "الإسماعيلية", "الأقصر", "البحر الأحمر", "البحيرة", "بني سويف", "بورسعيد",
                "الجيزة", "جنوب سيناء", "الدقهلية", "دمياط", "سوهاج", "السويس", "الشرقية", "شمال سيناء", "الغربية", "الفيوم",
                "القاهرة", "القليوبية", "قنا", "كفر الشيخ", "مطروح", "المنوفية", "الوادي الجديد", "خارج مصر"]
MARKETS = {"local": ("محافظتي ومصر", "بيع مباشر ومعارض محلية ومتجر رقمي"),
           "arab": ("الدول العربية", "معرض أعمال بالعربية والإنجليزية، وخدمات عن بعد، وشريك محلي في السوق المستهدف"),
           "world": ("العالم", "منصة بيع دولية، ووصف بالإنجليزية، وحساب الشحن والضرائب والترخيص قبل التسعير")}
RIGHTS = ["احتفظ بالملفات الأصلية وتواريخها ومسوداتها.", "اكتب اتفاقًا بسيطًا مع كل شريك: من يملك ماذا، وكيف يُقسم الدخل.",
          "استخدم خطوطًا وصورًا وموسيقى مرخصة، واحفظ إثبات الترخيص.", "خذ موافقة مكتوبة من كل شخص يظهر في عملك.",
          "اذكر أين استخدمت الذكاء الاصطناعي، وراجع شروط الأداة قبل البيع.",
          "اسأل الجهة المختصة بالملكية الفكرية عن تسجيل العمل أو العلامة قبل النشر الواسع."]


def strategies(path: str) -> list:
    return [STRATEGIES[k] for k in ALIGN[path].split()]


def cities(path: str) -> list:
    """(المجال، المدن) المرتبطة بالمسار."""
    return [(CITY_FIELDS[f], CITIES[f]) for f, names in _CITY.items() if path in names.split()]


def by_strategy(key: str) -> list:
    return [p for p in creative_paths() if key in ALIGN[p].split()]


def economics(start: float, price: float, cost: float) -> dict:
    """نقطة التعادل: كم وحدة تُباع حتى تعود تكلفة البداية."""
    margin = price - cost
    return {"margin": margin, "units": ceil(start / margin) if margin > 0 else None,
            "share": round(100 * margin / price) if price > 0 else 0}


def plan(path: str, idea: str = "") -> list:
    """خطة 90 يومًا: (المدة، العمل، ما الذي يثبت أنه تم)."""
    p = PATHS[path]
    return [
        ("الأسبوعان 1–2", "قابل 10 أشخاص من جمهورك واسألهم عن المشكلة قبل أن تعرض الحل", "ملخص من صفحة واحدة بما قالوه"),
        ("الأسابيع 3–5", f"اصنع نموذجًا أول صغيرًا من: {(idea or p['project']).rstrip('. ')}. وتعلّم أثناء ذلك: {'، '.join(p['skills'][:2])}", "نموذج يمكن لمسه أو تشغيله"),
        ("الأسابيع 6–9", "اعرضه على 5 مشترين أو جهات، وعدّله، وحاول بيع أول نسخة", "أول بيع أو خطاب اهتمام مكتوب"),
        ("الأسابيع 10–12", f"قدّمه لجهة راعية مثل: {p['sponsor']}، بأرقام حقيقية من التجربة", "عرض من 5 شرائح وقرار: تكبير أو تعديل أو توقف"),
    ]


def dossier_html(d: dict) -> str:
    """ملف مشروع من صفحتين تقريبًا، يصلح للتقديم إلى مسابقة أو جهة راعية بعد مراجعته."""
    p, money = PATHS[d["path"]], economics(d["start"], d["price"], d["cost"])
    number = lambda v: f"{v:,.0f} جنيه"
    aligned = [{"الاستراتيجية": s[1], "المستهدف": f"{s[2]} {s[3]}", "المصدر": SOURCES[s[4]][0]} for s in strategies(d["path"])]
    listed = lambda items: "<ul>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>"
    table = curriculum_gap.table_html
    even = f"تحتاج إلى بيع {money['units']:,} وحدة لتعود تكلفة البداية." if money["units"] else "السعر الحالي لا يغطي تكلفة الوحدة. عدّله قبل التقديم."
    body = (f"<p><b>المجال:</b> {escape(p['name'])} — <b>المكان:</b> {escape(d['place'])}</p>"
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
    return curriculum_gap.html_document(d["name"] or "ملف مشروع إبداعي", body, mode="evidence", institution="ملف مشروع إبداعي")


def hub_plan(paths: list) -> list:
    names = "، ".join(PATHS[p]["name"] for p in paths)
    return [
        {"المرحلة": "الشهران 1–2", "العمل": "اختيار مساحة داخل المكتبة، ومنسق، وحصر أجهزة الكليات المتاحة", "المؤشر": "مساحة تعمل يومين أسبوعيًا على الأقل"},
        {"المرحلة": "الشهور 3–5", "العمل": f"دفعة أولى من 30 طالبًا في: {names}", "المؤشر": "30 طالبًا و10 نماذج أولى"},
        {"المرحلة": "الشهور 6–8", "العمل": "ربط كل نموذج بحرفي أو شركة أو جهة ثقافية", "المؤشر": "5 خطابات اهتمام مكتوبة"},
        {"المرحلة": "الشهور 9–12", "العمل": "معرض سنوي، وقياس دخل الطلاب ورأيهم، وقرار التوسع", "المؤشر": "3 مشروعات لها دخل، وتقرير منشور"},
    ]


def hub_html(institution: str, paths: list) -> str:
    keys = list(dict.fromkeys(k for p in paths for k in ALIGN[p].split()))
    aligned = [{"الاستراتيجية": STRATEGIES[k][1], "المستهدف": f"{STRATEGIES[k][2]} {STRATEGIES[k][3]}",
                "مسارات الجامعة": "، ".join(PATHS[p]["name"] for p in paths if k in ALIGN[p].split())} for k in keys]
    projects = [{"المسار": PATHS[p]["name"], "مشروع البداية": PATHS[p]["project"], "جهات مقترحة": PATHS[p]["sponsor"]} for p in paths]
    table = curriculum_gap.table_html
    body = ("<p>مقترح لتحويل جزء من المكتبة إلى مساحة يصنع فيها الطلاب منتجات إبداعية، اعتمادًا على فكرة الشراكة الثلاثية في دراسة نواة.</p>"
            f"<h2>المسارات</h2>{table(projects)}<h2>الأهداف التي يخدمها</h2>{table(aligned)}<h2>خطة السنة الأولى</h2>{table(hub_plan(paths))}"
            "<h2>تنبيه</h2><p>المؤشرات أهداف مقترحة تراجعها الجامعة حسب إمكاناتها، وليست نتائج محققة. الجهات مقترحة ولا توجد اتفاقات قائمة.</p>")
    return curriculum_gap.html_document(f"مختبر الإبداع {date.today().year + 1}", body, mode="evidence", institution=institution)
