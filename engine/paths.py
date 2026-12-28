"""المسارات الـ 51 من دراسة «تصميم نظام توصية ذكي بمؤسسات المعلومات» (عبد المختار، 2026).

الأسماء والمهارات ومستوى الصعوبة من بيانات الدراسة (data/research/paths_clean.csv، يجهزها prep_research.py).
العائلة الإبداعية والوظائف وفكرة المشروع والجهة الراعية من الجدول أدناه، وقد كُتبت يدويًا وتحتاج مراجعة الباحث.
المهارات المكتوبة هنا بديل احتياطي إن غاب الملف.
"""
import csv
from urllib.parse import quote_plus

import config
from engine.common import contains_term, match_key, normalize_ar
from engine.roadmap_recommender import has_skill

FAMILIES = {"heritage": "التراث", "arts": "الفنون", "media": "الإعلام والمحتوى", "functional": "التصميم والإبداع التقني"}

# المفتاح | الاسم | العائلة الإبداعية أو فراغ | المهارات (عربي=English) | الوظائف المرتبطة | فكرة مشروع | جهة راعية محتملة
_ROWS = """
digital_heritage|التراث الثقافي الرقمي|heritage|الرقمنة=digitization;وصف المقتنيات=metadata;التصوير ثلاثي الأبعاد=3D scanning;السرد التراثي=heritage storytelling;الواقع المعزز=augmented reality|heritage,games|جولة افتراضية لموقع أثري في محافظتك بنص عربي وإنجليزي|وزارة السياحة والآثار، المتاحف
creative_writing|الأدب والكتابة الإبداعية|media|الكتابة الإبداعية=creative writing;بناء الشخصيات=character development;التحرير=editing;السرد=storytelling;النشر الذاتي=self publishing|writer|سلسلة قصصية مستوحاة من حكايات منطقتك تُنشر رقميًا وصوتيًا|دور النشر، قصور الثقافة
interactive_writing|الكتابة التفاعلية|media|السرد التفاعلي=interactive storytelling;كتابة السيناريو=scriptwriting;تصميم الاختيارات=branching narrative;الكتابة للألعاب=game writing|writer,games|قصة تفاعلية تعليمية يختار القارئ نهايتها|منصات التعليم، دور النشر
digital_storytelling|سرد القصص الرقمي|media|السرد=storytelling;المونتاج=video editing;البودكاست=podcasting;كتابة السيناريو=scriptwriting|producer|بودكاست يوثق مهنًا وحرفًا مهددة بالاندثار|المنصات الرقمية، قصور الثقافة
digital_publishing|النشر الرقمي|media|النشر الإلكتروني=digital publishing;تنسيق الكتب=ebook formatting;حقوق المؤلف=copyright;التسويق الرقمي=digital marketing|writer|دار نشر رقمية صغيرة لكتب الأطفال بالعربية|دور النشر، المكتبات العامة
digital_media|الإعلام الرقمي|media|إدارة المحتوى=content management;المونتاج=video editing;تحليل الجمهور=audience analytics;التحقق من المعلومات=fact checking|producer|منصة أخبار محلية مصورة لشباب المحافظة|المؤسسات الإعلامية
creative_journalism|الصحافة الإبداعية|media|صحافة البيانات=data journalism;التحقق من المعلومات=fact checking;التصوير الصحفي=photojournalism;الكتابة الصحفية=news writing|producer,bigdata|تحقيق صحفي بالبيانات عن سوق العمل في الصعيد|المؤسسات الصحفية
film_tv|الإنتاج السينمائي والتلفزيوني|media|الإخراج=directing;المونتاج=video editing;كتابة السيناريو=scriptwriting;إدارة الإنتاج=film production|producer|فيلم وثائقي قصير عن شخصية أو مكان في مدينتك|المركز القومي للسينما، شركات الإنتاج
advertising_pr|الإعلان والعلاقات العامة|media|كتابة الإعلانات=copywriting;إدارة الحملات=campaign management;التسويق الرقمي=digital marketing;بناء العلامة=branding|artdirector,writer|حملة تسويق لمنتج حرفي محلي|وكالات الإعلان، جهاز تنمية المشروعات
creative_marketing|التسويق الإبداعي|media|التسويق الرقمي=digital marketing;بناء العلامة=branding;صناعة المحتوى=content creation;تحليل الجمهور=audience analytics|artdirector|متجر رقمي لمنتجات خمسة حرفيين من محافظتك|جهاز تنمية المشروعات، المتاجر الإلكترونية
photography|التصوير الفوتوغرافي|arts|التصوير=photography;الإضاءة=lighting;تحرير الصور=photo editing;السرد البصري=visual storytelling|producer|بنك صور عربي للحياة اليومية والمهن|وكالات الصور، هيئة تنشيط السياحة
visual_arts|الفنون البصرية|arts|الرسم=drawing;نظرية اللون=color theory;تنظيم المعارض=curating;النقد الفني=art criticism|events|معرض طلابي بنسخة رقمية تُباع أعماله|قطاع الفنون التشكيلية، الجاليريهات
performing_arts|الفنون المسرحية|arts|التمثيل=acting;الإخراج المسرحي=theatre directing;تصميم السينوغرافيا=stage design;تنظيم الفعاليات=event management|events|عرض مسرحي متنقل عن قضية مجتمعية|البيت الفني للمسرح، الجامعات
music_audio|الموسيقى والفنون الصوتية|arts|التأليف الموسيقي=music composition;هندسة الصوت=sound engineering;تصميم الصوت=sound design;حقوق المؤلف=copyright|music|مكتبة مؤثرات وألحان من البيئة المصرية للألعاب والأفلام|شركات الإنتاج، الأوبرا
digital_art|الفن الرقمي|arts|الرسم الرقمي=digital painting;النمذجة ثلاثية الأبعاد=3D modeling;تحرير الصور=photo editing;الهوية البصرية=visual identity|artdirector,games|مجموعة أعمال رقمية مستوحاة من الزخارف المصرية|الجاليريهات، شركات الألعاب
generative_art|الفن التوليدي|arts|هندسة الأوامر=prompt engineering;البرمجة الإبداعية=creative coding;أخلاقيات الذكاء الاصطناعي=AI ethics;الإخراج الفني=art direction|artdirector|كتاب مصور يجمع عمل الفنان والذكاء الاصطناعي مع توثيق الحقوق|شركات التقنية، دور النشر
animation|الرسوم المتحركة|arts|التحريك=animation;القصة المصورة=storyboarding;النمذجة ثلاثية الأبعاد=3D modeling;المونتاج=video editing|producer,games|مسلسل رسوم قصير للأطفال بالعربية|قنوات الأطفال، منصات التعليم
fashion_design|تصميم الأزياء|functional|رسم الأزياء=fashion illustration;القص والخياطة=pattern making;الأقمشة المستدامة=sustainable fashion;بناء العلامة=branding|artdirector|خط ملابس يستلهم النسيج اليدوي المحلي|مصانع النسيج، مجلس الحرف
interior_design|التصميم الداخلي|functional|تخطيط الفراغ=space planning;النمذجة ثلاثية الأبعاد=3D modeling;اختيار الخامات=materials;الرسم بالحاسوب=CAD|architect|إعادة تصميم مكتبة كليتك لتصبح مساحة إبداع|شركات التصميم، الجامعات
industrial_design|التصميم الصناعي|functional|التفكير التصميمي=design thinking;النماذج الأولية=prototyping;الطباعة ثلاثية الأبعاد=3D printing;الرسم بالحاسوب=CAD|ux|منتج منزلي من خامات معاد تدويرها|اتحاد الصناعات، حاضنات الأعمال
graphic_design|التصميم الجرافيكي|functional|الهوية البصرية=visual identity;الخط العربي=arabic typography;تجربة المستخدم=UX design;هندسة الأوامر=prompt engineering|graphic,ux,artdirector|هوية بصرية كاملة لمدينتك أو جامعتك|المحافظات، وكالات الإعلان
multimedia|إنتاج الوسائط المتعددة|functional|المونتاج=video editing;الموشن جرافيك=motion graphics;هندسة الصوت=sound engineering;إدارة المحتوى=content management|producer|مكتبة فيديوهات قصيرة تشرح مقررًا جامعيًا|الجامعات، منصات التعليم
game_dev|الألعاب الرقمية وتطويرها|functional|تصميم الألعاب=game design;محركات الألعاب=unity;البرمجة=programming;القصة التفاعلية=interactive storytelling|games,software|لعبة موبايل عن التاريخ المصري|شركات الألعاب، ITIDA
edu_game_design|تصميم الألعاب التعليمية|functional|تصميم الألعاب=game design;التصميم التعليمي=instructional design;علم نفس التعلم=learning psychology;محركات الألعاب=unity|games|لعبة تعلّم القراءة لطلاب الابتدائي|وزارة التربية والتعليم، منصات التعليم
vr_ar|الواقع الافتراضي والمعزز|functional|الواقع الافتراضي=virtual reality;الواقع المعزز=augmented reality;النمذجة ثلاثية الأبعاد=3D modeling;محركات الألعاب=unity|games,heritage|معمل علمي افتراضي لطلاب الجامعة|الجامعات، المتاحف
business_admin|إدارة الأعمال||إدارة المشروعات=project management;القيادة=leadership;التحليل المالي=financial analysis;أتمتة العمل=workflow automation|bigdata|خطة عمل لمشروع إبداعي صغير|
marketing|التسويق||التسويق الرقمي=digital marketing;تحليل الجمهور=audience analytics;بناء العلامة=branding;تحليل البيانات=data analysis|bigdata|خطة تسويق لمتجر محلي|
accounting|المحاسبة||الفاتورة الإلكترونية=e-invoicing;التحليل المالي=financial analysis;برامج المحاسبة=accounting software;تحليل البيانات=data analysis|fintech|نموذج محاسبي لمشروع ناشئ|
economics|الاقتصاد||الاقتصاد القياسي=econometrics;تحليل البيانات=data analysis;تقييم السياسات=policy evaluation|bigdata|تقرير عن اقتصاد الإبداع في محافظتك|
statistics|الإحصاء||الاستدلال الإحصائي=statistical inference;لغة بايثون=python;تصور البيانات=data visualization|bigdata|لوحة بيانات عن سوق العمل المحلي|
mathematics|الرياضيات||النمذجة الرياضية=mathematical modeling;لغة بايثون=python;الاستدلال الإحصائي=statistical inference|bigdata,ai|نموذج يتنبأ بازدحام المواصلات|
data_science|علوم البيانات||لغة بايثون=python;تعلم الآلة=machine learning;تصور البيانات=data visualization;قواعد البيانات=SQL|bigdata,ai|تحليل إعلانات الوظائف العربية|
ai|الذكاء الاصطناعي||تعلم الآلة=machine learning;لغة بايثون=python;النماذج اللغوية=large language models;أخلاقيات الذكاء الاصطناعي=AI ethics|ai|مساعد عربي لمكتبة الجامعة|
computer_science|علوم الحاسوب||البرمجة=programming;الخوارزميات=algorithms;قواعد البيانات=SQL|software,ai|تطبيق يخدم طلاب كليتك|
software_eng|الهندسة البرمجية||البرمجة=programming;اختبار البرمجيات=software testing;إدارة المشروعات=project management|software|نظام حجز لقاعات الكلية|
web_development|تطوير الويب||لغات الويب=html css javascript;تجربة المستخدم=UX design;قواعد البيانات=SQL|software,ux|موقع يعرض أعمال طلاب الفنون|
cybersecurity|الأمن السيبراني||أمن الشبكات=network security;اختبار الاختراق الأخلاقي=ethical hacking;حماية البيانات=data protection|security|دليل أمان رقمي لطلاب الجامعة|
computer_networks|الشبكات||إدارة الشبكات=network administration;الحوسبة السحابية=cloud computing;أمن الشبكات=network security|security,iot|شبكة ذكية لمعمل الكلية|
computer_engineering|هندسة الحاسوب||الأنظمة المدمجة=embedded systems;إنترنت الأشياء=internet of things;البرمجة=programming|iot|نظام ذكي لتوفير الكهرباء في الكلية|
electrical_eng|الهندسة الكهربائية||الطاقة الشمسية=solar energy;التحكم الآلي=automation control;إنترنت الأشياء=internet of things|solar,ev|محطة شمسية صغيرة لمبنى جامعي|
mechanical_eng|الهندسة الميكانيكية||الرسم بالحاسوب=CAD;السيارات الكهربائية=electric vehicles;الطباعة ثلاثية الأبعاد=3D printing|ev|نموذج مركبة كهربائية خفيفة|
civil_eng|الهندسة المدنية||نمذجة البناء=BIM;إدارة المشروعات=project management;السلامة المهنية=occupational safety|architect|نموذج مبنى تعليمي موفر للطاقة|
chemical_eng|الهندسة الكيميائية||معالجة المياه=water treatment;السلامة المهنية=occupational safety;المواد المتقدمة=advanced materials|solar|وحدة تنقية مياه لقرية|
biology|الأحياء||المعلوماتية الحيوية=bioinformatics;مهارات المختبر=laboratory skills;تحليل البيانات=data analysis|bigdata|دليل رقمي لنباتات البيئة المحلية|
physics|الفيزياء||النمذجة الحاسوبية=computational modeling;الطاقة الشمسية=solar energy;لغة بايثون=python|solar,bigdata|قياس كفاءة الألواح في مناخ الصعيد|
chemistry|الكيمياء||التحليل الكيميائي=analytical chemistry;المواد المتقدمة=advanced materials;السلامة المهنية=occupational safety|solar|صبغات طبيعية آمنة للحرف اليدوية|
medical_sciences|العلوم الطبية||الصحة الرقمية=digital health;السجلات الإلكترونية=electronic health records;التواصل مع المرضى=patient communication|nurse|مواد توعية صحية مبسطة بالعربية|
psychology|علم النفس||الإرشاد النفسي=counseling;البحث النوعي=qualitative research;تجربة المستخدم=UX research|ux|برنامج دعم نفسي لطلاب السنة الأولى|
sociology|علم الاجتماع||البحث النوعي=qualitative research;تحليل البيانات=data analysis;تقييم الأثر=impact evaluation|bigdata|دراسة عن العمل الحر بين الشباب|
education|التعليم||التصميم التعليمي=instructional design;التعليم الإلكتروني=e-learning;التقييم الرقمي=digital assessment|games|وحدة تعليمية رقمية لمادة صعبة|
law|القانون||حماية البيانات=data protection law;الملكية الفكرية=intellectual property;العقود الرقمية=digital contracts|security|دليل مبسط لحقوق المبدعين الرقميين|
"""


def _parse(row: str) -> dict:
    key, name, family, skills, jobs, project, sponsor = (part.strip() for part in row.split("|"))
    pairs = [s.split("=") for s in skills.split(";")]
    return {"id": key, "name": name, "family": family, "skills": [ar for ar, _ in pairs], "en": dict(pairs),
            "jobs": jobs.split(","), "project": project, "sponsor": sponsor, "difficulty": 2}


LEVELS = {1: "سهل", 2: "متوسط", 3: "متقدم"}


def _load() -> dict:
    paths = {p["id"]: p for p in map(_parse, _ROWS.strip().splitlines())}
    file = config.RESEARCH_DIR / "paths_clean.csv"
    if file.exists():
        with file.open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                if row["path_id"] in paths:
                    english = dict(pair.split("=") for pair in row["skills"].split(";"))
                    paths[row["path_id"]].update(name=row["name"], skills=list(english), en=english,
                                                 difficulty=int(row["difficulty"]))
    return paths


PATHS = _load()
KNOWN = {normalize_ar(s) for p in PATHS.values() for pair in p["en"].items() for s in pair}


def creative_paths(family: str | None = None) -> dict:
    return {k: p for k, p in PATHS.items() if p["family"] and family in (None, p["family"])}


def owns(skill: str, owned: list, english: str = "") -> bool:
    """المهارة المختارة من القائمة تُطابق حرفيًا (Directing ليست Editing). المكتوبة بحرية: قاعدة الدراسة (تشابه 0.75)."""
    names = {normalize_ar(s) for s in (skill, english) if s}
    if any(normalize_ar(o) in names for o in owned):
        return True
    owned = [o for o in owned if normalize_ar(o) not in KNOWN]
    return any(has_skill(s, owned) or any(contains_term(match_key(o), s) for o in owned)
               for s in (skill, english) if s)


def recommend(path: dict, owned: list) -> dict:
    have = [s for s in path["skills"] if owns(s, owned, path["en"].get(s, ""))]
    return {"have": have, "missing": [s for s in path["skills"] if s not in have],
            "match": round(100 * len(have) / len(path["skills"])) if path["skills"] else 0}


def closest(owned: list, limit: int = 3) -> list:
    """أقرب المسارات لمهارات الطالب، والإبداعية أولًا عند التساوي."""
    found = {k: recommend(p, owned) for k, p in PATHS.items()}
    ranked = sorted((k for k in found if found[k]["have"]), reverse=True,
                    key=lambda k: (len(found[k]["have"]), bool(PATHS[k]["family"]), found[k]["match"]))
    return [(k, found[k]["match"]) for k in ranked[:limit]]


def course_links(skill: str, english: str = "") -> list:
    """روابط بحث مباشرة في منصات الدراسة حين لا توجد دورة مسجلة."""
    q = quote_plus(english or skill)
    return [("Coursera", f"https://www.coursera.org/search?query={q}"), ("edX", f"https://www.edx.org/search?q={q}"),
            ("بالعربية", f"https://www.google.com/search?q={quote_plus('دورة ' + skill)}")]
