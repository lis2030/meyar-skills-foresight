"""المهن الهجينة: كليتك + المجال الذي تحبه = مهن حقيقية في تصنيف ESCO تحتاج الاثنين.

الاختيار من نواة (CATALOG)، لأن الحساب الآلي وحده يقترح مهنًا بعيدة. أما المهارات والأعداد والاتجاه فمن البيانات.
"""
import re
from functools import lru_cache

from engine import atlas

# الكلية أو القسم: (الاسم، ما تضيفه الخلفية، تخصصات ISCED-F)
STUDIES = {
    "history": ("آداب: تاريخ وآثار وجغرافيا", "تقرأ المصادر وتنقدها، وتربط الحدث بالمكان والناس.", ("0222", "0314")),
    "language": ("آداب وألسن: لغات وأدب", "تفهم المعنى والسياق، وتكتب نصًا دقيقًا يفهمه غيرك.", ("0231", "0232")),
    "society": ("آداب: علم نفس واجتماع وفلسفة", "تعرف كيف تسأل الناس، وكيف تفسر سلوكهم.", ("0313", "0314", "0223")),
    "library": ("آداب: مكتبات ومعلومات", "تنظم المعلومات وتصفها، وتعرف كيف يصل إليها الباحث.", ("0322",)),
    "media": ("إعلام وصحافة", "تحكي القصة، وتعرف الجمهور، وتتحقق من المعلومة.", ("0321", "0211")),
    "law": ("حقوق وشريعة وقانون", "تقرأ النص القانوني وتطبقه، وتكتشف المخاطر قبل وقوعها.", ("0421",)),
    "business": ("تجارة وإدارة أعمال", "تفهم الأرقام المالية، وكيف تعمل المؤسسة ومن أين تكسب.", ("0411", "0412", "0413", "0414")),
    "education": ("تربية", "تعرف كيف يتعلم الناس، وكيف تبسط الفكرة وتقيس الفهم.", ("0111", "0114")),
    "arts": ("فنون جميلة وتطبيقية", "تفكر بالصورة، وتحوّل الفكرة إلى شكل يراه الناس.", ("0213", "0212", "0211")),
    "tourism": ("سياحة وفنادق", "تعرف الزائر وتوقعاته، وتحكي المكان بأكثر من لغة.", ("1015", "1013")),
    "social": ("خدمة اجتماعية", "تقترب من احتياجات الناس، وتعرف كيف تدار البرامج المجتمعية.", ("0923",)),
    "science": ("علوم", "تفكر بالتجربة والقياس، ولا تقبل نتيجة بلا دليل.", ("0511", "0512", "0531", "0533", "0541")),
    "farm": ("زراعة وطب بيطري", "تعرف الأرض والمحصول والحيوان، وهي معرفة لا تأتي من الشاشة.", ("0811", "0812", "0841")),
    "health": ("طب وصيدلة وتمريض", "تعرف المريض والمصطلح الطبي وخطورة الخطأ.", ("0912", "0913", "0916", "0914")),
    "engineering": ("هندسة", "تبني نظامًا يعمل في الواقع، وتحسب حدوده.", ("0713", "0714", "0715", "0732")),
    "computing": ("حاسبات ومعلومات", "تبرمج وتبني الأنظمة، وتحتاج مجالًا تطبقها فيه.", ("0613", "0612")),
}
# المجال: (الاسم، تخصصاته، المهنة الأبعد، مسار التعلم في «طريقي»)
INTERESTS = {
    "data": ("البيانات والإحصاء", ("0542", "0612", "0541"), "data scientist", "data_science"),
    "ai": ("الذكاء الاصطناعي", ("0613", "0542"), "artificial intelligence engineer", "ai"),
    "code": ("البرمجة والتطبيقات", ("0613",), "software developer", "web_development"),
    "cyber": ("الأمن السيبراني وحماية البيانات", ("0612", "0421"), "cybersecurity risk manager", "cybersecurity"),
    "ux": ("تجربة المستخدم والتصميم", ("0211", "0212", "0613"), "user interface designer", "graphic_design"),
    "games": ("الألعاب والرسوم المتحركة", ("0211", "0613"), "digital games developer", "game_dev"),
    "content": ("المحتوى والتسويق الرقمي", ("0414", "0321"), "digital marketing manager", "digital_media"),
    "learn": ("التعليم الرقمي", ("0111", "0613"), "e-learning architect", "education"),
    "health": ("الصحة الرقمية", ("0914", "0912", "0322"), "clinical informatics manager", "medical_sciences"),
    "place": ("الخرائط والمدن الذكية", ("0532", "0731"), "smart city consultant", ""),
    "green": ("الطاقة والبيئة", ("0712", "0521", "0713"), "sustainability manager", ""),
    "lead": ("إدارة المشروعات والابتكار", ("0413",), "product manager", "business_admin"),
}
# الاسم في ESCO | الاسم المعروض | الكليات (* لأي كلية) | المجالات | لماذا أنت؟ | مشروع أول
_ROWS = """
big data archive librarian|أمين أرشيف البيانات الضخمة|library history|data ai|تنظيم الأرشيف ووصفه هو نفسه تنظيم البيانات، بأداة أكبر.|صِف 200 وثيقة أو صورة من أرشيف محلي في جدول واحد بمعايير موحدة
data quality specialist|أخصائي جودة بيانات|library business health|data|البيانات الخاطئة تُفسد كل تحليل، وأنت مدرب على الدقة والمراجعة.|خذ ملف بيانات مفتوحًا، واكتب تقريرًا بأخطائه وطريقة إصلاحها
knowledge engineer|مهندس معرفة|library society language|ai|الذكاء الاصطناعي يحتاج من يرتب له المفاهيم والعلاقات بينها.|ابنِ خريطة مفاهيم من 50 مصطلحًا في تخصصك
language engineer|مهندس لغات|language|ai code data|الآلة ما زالت تخطئ في العربية، ومن يفهم اللغة يصلح ذلك.|قارن بين ترجمتين آليتين لـ100 جملة عربية، وصنّف الأخطاء
localiser|أخصائي توطين المحتوى والألعاب|language|games content code|نقل لعبة أو تطبيق إلى العربية ثقافة قبل أن يكون ترجمة.|عرّب واجهة تطبيق صغير، واكتب دليل أسلوب من صفحة
subtitler|مترجم حوار ووسائط|language media|content games|تجمع اللغة مع إيقاع الصورة والوقت.|ترجم حوار فيديو من 5 دقائق مرخص بالمشاع الإبداعي
technical communicator|كاتب تقني|language media education|code ai|المطور يبني، وأنت تجعل الناس تفهم ما بناه.|اكتب دليل استخدام واضحًا لتطبيق مجاني
market research analyst|محلل أبحاث السوق|society business media tourism|data content|السوق في النهاية سلوك ناس، وأنت تعرف كيف تسألهم.|استبيان من 50 شخصًا عن منتج في مدينتك، ونتائجه في 3 رسوم
monitoring and evaluation officer|أخصائي متابعة وتقييم|society social education farm|data lead|المشروعات التنموية تحتاج من يقيس أثرها على الناس.|قِس أثر نشاط طلابي بمؤشرين قبله وبعده
user experience analyst|محلل تجربة المستخدم|society media social library|ux data ai|فهم الناس هو أصل التصميم الجيد، والأداة تتعلمها.|اختبر موقع جامعتك مع 5 طلاب، واكتب أهم 3 مشكلات
ICT accessibility tester|أخصائي إتاحة رقمية لذوي الإعاقة|social education society|ux code|تعرف احتياجات المستخدم الذي ينساه المبرمج.|افحص 3 مواقع حكومية بأداة إتاحة مجانية، واقترح الإصلاح
user interface designer|مصمم واجهات|arts media|ux code|عينك مدربة، وتنقصك قواعد التفاعل.|أعد تصميم شاشة واحدة من تطبيق تستخدمه كل يوم
digital games designer|مصمم ألعاب رقمية|arts history education language|games|اللعبة قصة وعالم وقواعد، وليست برمجة فقط.|صمم على الورق لعبة من 10 دقائق عن حكاية من محافظتك
digital artist|فنان رقمي|arts|games ai content|اليد التي ترسم تقود الأداة، لا العكس.|سلسلة من 5 أعمال رقمية مستوحاة من تراث محلي
3D modeller|مصمم نماذج ثلاثية الأبعاد|arts history engineering|games place|الآثار والمباني والمنتجات كلها تحتاج نسخة رقمية.|ابنِ نموذجًا ثلاثي الأبعاد لقطعة أو مبنى قديم في مدينتك
sound designer|مصمم صوت|arts media|games content|الصوت نصف التجربة في اللعبة والفيلم.|أعد بناء صوت مشهد من دقيقة كاملًا
exhibition curator|منسق معارض رقمية وواقعية|history library arts tourism|content games lead|المعرض اليوم حكاية يعيشها الزائر على الشاشة وفي القاعة.|معرض رقمي من 12 قطعة بقصة واحدة تربطها
data protection officer|مسؤول حماية بيانات|law library business|cyber data ai|كل مؤسسة تجمع بيانات الناس تحتاج من يفهم القانون والتقنية معًا.|راجع سياسة خصوصية تطبيق معروف، واكتب ملاحظاتك في صفحتين
IT auditor|مدقق نظم معلومات|business law|cyber code data|المراجعة هي المراجعة، لكن على الأنظمة بدل الدفاتر.|قائمة فحص لأمان نظام محاسبة صغير
digital forensics expert|خبير أدلة رقمية|law computing|cyber|القضية تُكسب بدليل سليم، والدليل أصبح رقميًا.|اشرح مسار حفظ دليل رقمي من الضبط إلى المحكمة
financial fraud examiner|فاحص احتيال مالي|business law|data cyber|تجمع قراءة الأرقام مع الشك المهني.|ابحث عن الأنماط الغريبة في بيانات معاملات تدريبية مفتوحة
business intelligence manager|مدير ذكاء الأعمال|business|data ai lead|الإدارة تحتاج من يحول الأرقام إلى قرار.|لوحة مؤشرات لمتجر صغير من ملف مبيعات
credit risk analyst|محلل مخاطر ائتمان|business science|data ai|البنوك تقرر بالأرقام، ومن يفهم المال والإحصاء نادر في الفريق الواحد.|نموذج بسيط يرتب طلبات قروض من بيانات تدريبية مفتوحة
ICT business analyst|محلل أعمال تقنية|business engineering society|code ai lead|تترجم بين ما يريده العميل وما يبنيه المبرمج.|ارسم رحلة طلب خدمة في جامعتك، واقترح تبسيطها
digital marketing manager|مدير تسويق رقمي|business media tourism|content|تعرف الجمهور، وتقيس أثر كل رسالة.|حملة صغيرة لمنتج محلي بميزانية ونتيجة مكتوبة
web content manager|مدير محتوى مواقع|library media language history tourism|content code|الموقع الجيد مكتبة منظمة بلغة يفهمها الزائر.|أعد تنظيم صفحات موقع جمعية أو متحف على الورق
search engine optimisation expert|خبير محركات بحث|library language media business|content data|البحث عن المعلومة وكلماتها المفتاحية مهنتك الأصلية.|حسّن ظهور صفحة واحدة، وقِس الفرق بعد شهر
online community manager|مدير مجتمعات رقمية|social society media|content|إدارة الناس على الشاشة تحتاج من يفهم الناس.|أدر مجموعة طلابية لمدة شهر بقواعد ومؤشرات
e-learning developer|مطور تعلم إلكتروني|education arts language health|learn code games ux|تحوّل الدرس إلى تجربة يتفاعل معها الطالب.|وحدة تفاعلية من 10 دقائق لدرس صعب
instructional designer|مصمم تعليمي|education society library health language history|learn ai|تعرف كيف يفهم الناس، والشركات تدرب موظفيها كل يوم.|خطة تدريب من 3 ساعات بأهداف واختبار قبلي وبعدي
digital literacy teacher|مدرب مهارات رقمية|education library social computing|learn cyber code|كثيرون يحتاجون من يعلمهم التقنية بلغة بسيطة.|ورشة من ساعتين عن الأمان الرقمي لكبار السن
geographic information systems specialist|أخصائي نظم معلومات جغرافية|history farm engineering science|place data green|الخريطة أصبحت قاعدة بيانات تجيب عن أسئلة المكان.|خريطة رقمية للخدمات أو المواقع الأثرية في مركزك
smart city consultant|مستشار مدن ذكية|engineering history computing|place green ai|المدينة الذكية تخطيط وناس قبل أن تكون أجهزة.|اقتراح واحد مدروس لمشكلة مرور أو مخلفات في مدينتك
tourism product manager|مدير منتج سياحي|tourism history|lead content place|تصنع تجربة يدفع الزائر من أجلها.|برنامج زيارة ليوم واحد في محافظتك بتكلفته وسعره
bioinformatics scientist|عالم معلوماتية حيوية|science health farm computing|data ai health code|الأحياء أصبحت بيانات، وتحتاج من يفهم اللغتين.|حلّل تسلسلًا جينيًا مفتوحًا بأداة مجانية، واشرح النتيجة
clinical informatics manager|مدير معلوماتية سريرية|health library computing|health data ai|المستشفى يحتاج من يفهم الطبيب والنظام معًا.|ارسم مسار ملف المريض في عيادة، وحدد أين تضيع المعلومة
medical records manager|مدير سجلات طبية|library health|health data|الملف الطبي وثيقة حياة، وتنظيمه تخصص.|نموذج سجل موحد لعيادة صغيرة يحمي الخصوصية
biomedical engineer|مهندس طب حيوي|engineering science|health|الجهاز الطبي هندسة تلمس حياة إنسان.|حساس نبض بسيط على لوحة تعليمية، مع شرح حدوده
sustainability manager|مدير استدامة|business science farm engineering|green lead|الشركات مطالبة بقياس أثرها البيئي والإفصاح عنه.|احسب استهلاك الكهرباء والورق في كليتك، واقترح توفيرًا
environmental policy officer|مسؤول سياسات بيئية|law society science history|green|البيئة قانون ومجتمع، وليست كيمياء فقط.|ورقة سياسات من صفحتين عن مشكلة بيئية في محافظتك
renewable energy consultant|مستشار طاقة متجددة|engineering business|green|تشرح للعميل متى تسترد الطاقة الشمسية تكلفتها.|دراسة جدوى مبسطة لسطح منزل أو مدرسة
ICT project manager|مدير مشروعات تقنية|engineering business computing|lead code|الفريق التقني يحتاج من يرتب الوقت والناس والميزانية.|أدر مشروع تخرج بجدول ومخاطر وتقرير أسبوعي
cultural policy officer|مسؤول سياسات ثقافية|history library arts|lead|الثقافة تحتاج من يخطط لها ويدير مواردها.|خطة نشاط ثقافي لقرية أو حي بمؤشرات نجاح
innovation officer|مسؤول ابتكار|science farm health engineering|lead ai|بين المعمل والسوق مسافة، وأنت من يعبرها.|حوّل نتيجة بحث منشور إلى فكرة منتج في صفحة واحدة
computer vision engineer|مهندس رؤية حاسوبية|engineering computing science|ai code|تعلّم الآلة كيف ترى: في المصنع والمزرعة والعيادة.|نموذج يميز بين نوعين من أوراق نبات محلي
digital games developer|مطور ألعاب رقمية|computing engineering|games|تبني العالم الذي تخيله المصمم.|لعبة صغيرة من مرحلة واحدة منشورة مجانًا
data analyst|محلل بيانات|*|data ai|أنت تعرف أسئلة مجالك، والأداة تتعلمها في شهور. من يجيد الأداة وحدها لا يعرف السؤال.|حلّل ملف بيانات مفتوحًا من مجالك، واعرض 3 نتائج في صفحة
online marketer|مسوق رقمي|*|content|كل مجال يحتاج من يشرحه ويبيعه بلغته.|صفحة تعريف بخدمة محلية، مع قياس الزيارات
ICT application configurator|أخصائي ضبط التطبيقات|*|code|كثير من الأنظمة تُضبط ولا تُبرمج، ومعرفتك بمجالك هي الأهم.|ابنِ تطبيقًا صغيرًا بلا كود يحل مشكلة في مجالك
ICT project manager|مدير مشروعات تقنية|*|lead|كل مشروع تقني في مجالك يحتاج من يفهم المجال.|أدر مشروع تخرج بجدول ومخاطر وتقرير أسبوعي
digital literacy teacher|مدرب مهارات رقمية|*|learn cyber|تدرب أهل مهنتك على التقنية بلغتهم.|ورشة من ساعتين عن الأمان الرقمي لزملائك
user experience analyst|محلل تجربة المستخدم|*|ux|تعرف مستخدمي مجالك أكثر من أي مصمم.|اختبر تطبيقًا يخص مجالك مع 5 أشخاص، واكتب أهم 3 مشكلات
digital games tester|مختبر ألعاب رقمية|*|games|باب دخول واقعي لصناعة الألعاب من أي تخصص.|اختبر لعبة مستقلة، واكتب تقرير أخطاء منظمًا
geographic information systems specialist|أخصائي نظم معلومات جغرافية|*|place|كل مجال له مكان على الخريطة.|خريطة رقمية لخدمات مجالك في مركزك
sustainability manager|مدير استدامة|*|green|كل مؤسسة مطالبة بتقليل أثرها، في أي مجال.|احسب استهلاك الكهرباء والورق في كليتك، واقترح توفيرًا
medical records manager|مدير سجلات طبية|*|health|الصحة تحتاج منظمين ومحللين، وليس أطباء فقط.|نموذج سجل موحد لعيادة صغيرة يحمي الخصوصية
"""


_SIDE = re.compile(r"blockchain|inheritance|land resources|advertise an art|safety information|geological|travel charter|corporate bank|sound live|live situation")  # هامشية للمبتدئ


@lru_cache(maxsize=1)
def catalog() -> list:
    out = []
    for line in _ROWS.strip().splitlines():
        en, name, studies, interests, why, project = (p.strip() for p in line.split("|"))
        out.append({"en": en, "name": name, "studies": studies.split(), "interests": interests.split(), "why": why, "project": project})
    return out


def find(study: str, interest: str, limit: int = 3) -> list:
    """مهن تجمع الاثنين، الأخص بالكلية أولًا. المهن المفتوحة لكل الكليات تكمل القائمة."""
    exact = [r for r in catalog() if study in r["studies"] and interest in r["interests"]]
    exact.sort(key=lambda r: (r["interests"].index(interest), len(r["studies"])))
    names = {r["en"] for r in exact}
    return (exact + [r for r in catalog() if r["studies"] == ["*"] and interest in r["interests"] and r["en"] not in names])[:limit]


def to_learn(row: dict, interest: str, limit: int = 4) -> list:
    """من مهارات المهنة الأساسية في ESCO: معارف المجال الجديد أولًا، ثم الأخص بالمهنة."""
    must = [s for s in atlas.must(atlas.by_english(row["en"])) if not _SIDE.search(s["en"])]
    fresh = [s for s in reversed(must) if s["field"] in INTERESTS[interest][1]]  # الأساس المشترك قبل النادر
    return (fresh + [s for s in must if s not in fresh])[:limit]


def reach(row: dict, interest: str) -> tuple | None:
    """(المهنة الأبعد، المهارات المشتركة، كل مهاراتها الأساسية): كم تقرّبك الخطوة الأولى."""
    goal = atlas.by_english(INTERESTS[interest][2])
    job = atlas.by_english(row["en"])
    if goal["id"] == job["id"]:
        return None
    return goal, len(set(goal["must"]) & {*job["must"], *job["extra"]}), len(goal["must"])
