"""يبني دليل المهن في data/atlas/ من ثلاثة مصادر رسمية توضع ملفاتها في data/raw/atlas/ (خارج المستودع).

    python prep_atlas.py

- ESCO v1.2.1 (المفوضية الأوروبية): المهن والمهارات وعلاقتهما، بالعربية والإنجليزية.
- O*NET 31.1 Database (وزارة العمل الأمريكية، CC BY 4.0): البرامج المستخدمة في كل مهنة، عبر جدول الربط الرسمي مع ESCO.
- آفاق المهن والتوظيف (وزارة التخطيط، مصر): الطلب والأجر حسب كود المهنة من أربعة أرقام.
"""
import json
import math
import re
import sys
from collections import Counter, defaultdict

import pandas as pd

import config
from engine.common import normalize_ar, split_labels
from prep_esco import clean_spaces, knowledge_fields, split_gender

RAW = config.ROOT / "data" / "raw" / "atlas"
OUT = config.ROOT / "data" / "atlas"

# تصويب ترجمات ESCO العربية التي وجدناها خاطئة أو غير شائعة. المفتاح هو الاسم الإنجليزي.
LABELS = {
    "machine learning": "تعلم الآلة", "deep learning": "التعلم العميق", "data analytics": "تحليل البيانات", "database": "قواعد البيانات",
    "data warehouse": "مستودعات البيانات", "computer vision": "الرؤية الحاسوبية", "big data": "البيانات الضخمة",
    "statistics": "الإحصاء", "ergonomics": "ملاءمة بيئة العمل (الأرجونوميكس)", "business intelligence": "ذكاء الأعمال",
    **dict(line.split("=") for line in """
depreciation=الإهلاك المحاسبي
ceramics glazes=طلاءات الخزف الزجاجية
manage different ceramics firing techniques=إدارة طرق حرق الخزف المختلفة
select camera apertures=ضبط فتحة العدسة
prepare trial accounting balances=إعداد ميزان المراجعة
prepare tax returns forms=إعداد الإقرارات الضريبية
draft accounting procedures=صياغة الإجراءات المحاسبية
attach accounting certificates to accounting transactions=إرفاق المستندات المحاسبية بالمعاملات
perform balance sheet operations=إعداد الميزانية العمومية
identify accounting errors=اكتشاف الأخطاء المحاسبية
classify library materials=تصنيف مواد المكتبة
negotiate library contracts=التفاوض على عقود المكتبة
assess informational needs=تقدير احتياجات المستفيدين من المعلومات
perform customer management=إدارة العلاقة مع المستفيدين
develop solutions to information issues=حل مشكلات المعلومات
buy new library items=شراء مقتنيات جديدة للمكتبة
aid archive users with their enquiries=مساعدة مستخدمي الأرشيف في استفساراتهم
study a collection=دراسة مجموعة أرشيفية
create semantic trees=بناء الأشجار الدلالية
contextualise records collection=تحديد سياق المجموعات الوثائقية
integrated design=التصميم المتكامل
quantity surveying=حصر الكميات
liaise with architects=التنسيق مع المهندسين المعماريين
evaluate integrated design of buildings=تقييم التصميم المتكامل للمباني
consider building constraints in architectural designs=مراعاة قيود البناء في التصميم المعماري
design spatial layout of outdoor areas=تخطيط المساحات الخارجية
envelope systems for buildings=أنظمة الغلاف الخارجي للمباني
automotive engineering=هندسة السيارات
electric drives=أنظمة الدفع الكهربائي
model electromagnetic products=نمذجة المنتجات الكهرومغناطيسية
continuum mechanics=ميكانيكا الأوساط المتصلة
person centred care=الرعاية المتمركزة حول المريض
initiate life preserving measures=بدء إجراءات إنقاذ الحياة
leadership in nursing=القيادة في التمريض
intensive care=العناية المركزة
applied therapeutics related to medicines=العلاجيات التطبيقية للأدوية
evaluate scientific data concerning medicines=تقييم البيانات العلمية عن الأدوية
perform therapeutic drug monitoring=متابعة مستوى الدواء العلاجي في الدم
dispense medicines=صرف الأدوية
manufacture medicines=تصنيع الأدوية
test medicinal products=اختبار المستحضرات الدوائية
prepare medication from prescription=تحضير الدواء من الوصفة الطبية
maintain pharmacy records=حفظ سجلات الصيدلية
perform antepartum fetal monitoring=متابعة الجنين قبل الولادة
operate open source software=استخدام البرامج مفتوحة المصدر
emergency surgery=جراحة الطوارئ
adjust physiotherapy interventions=تعديل خطة العلاج الطبيعي
manage physiotherapy staff=إدارة فريق العلاج الطبيعي
triage clients for physiotherapy=فرز حالات العلاج الطبيعي
define database physical structure=تحديد البنية المادية لقواعد البيانات
operate relational database management system=تشغيل نظم قواعد البيانات العلائقية
design database backup specifications=تصميم النسخ الاحتياطي لقواعد البيانات
system backup best practice=أفضل ممارسات النسخ الاحتياطي
design database scheme=تصميم مخطط قواعد البيانات
perform ICT troubleshooting=اكتشاف أعطال الأنظمة وإصلاحها
administer ICT system=إدارة الأنظمة التقنية
domain name service=خدمة أسماء النطاقات
develop automated migration methods=تطوير طرق النقل الآلي للبيانات
create flowchart diagram=رسم مخططات التدفق
debug software=تصحيح أخطاء البرامج
ICT debugging tools=أدوات تصحيح الأخطاء البرمجية
develop software prototype=بناء نموذج أولي للبرنامج
integrated development environment software=بيئات التطوير المتكاملة (IDE)
collect ICT data=جمع البيانات الرقمية
integrate ICT data=دمج البيانات الرقمية
business analytics=تحليلات الأعمال
normalise data=تنظيم البيانات (Normalization)
perform data mining=التنقيب في البيانات
data visualisation software=برامج تصور البيانات
unstructured data=البيانات غير المهيكلة
build recommender systems=بناء أنظمة التوصية
online analytical processing=المعالجة التحليلية الفورية (OLAP)
deliver visual presentation of data=عرض البيانات بصريًا
convert scribbles into virtual sketches=تحويل الاسكتشات إلى رسوم رقمية
adobe creative suite=حزمة Adobe الإبداعية
follow a brief=تنفيذ المطلوب من العميل (Brief)
graphic design=التصميم الجرافيكي
write to a deadline=الكتابة في الموعد المحدد
build contacts to maintain news flow=بناء شبكة مصادر إخبارية
translate tags=ترجمة الوسوم
develop a translation strategy=وضع استراتيجية للترجمة
legal case management=إدارة القضايا القانونية
negotiate in legal cases=التفاوض في القضايا القانونية
negotiate lawyer's fee=التفاوض على أتعاب المحاماة
protect client interests=حماية مصالح الموكلين
teach primary education class content=تدريس مناهج المرحلة الابتدائية
implement care programmes for children=تنفيذ برامج رعاية الأطفال
apply crisis intervention=التدخل في الأزمات
apply anti-oppressive practices=تطبيق ممارسات مناهضة للتمييز
make legislation transparent for users of social services=تبسيط التشريعات لمستخدمي الخدمات الاجتماعية
develop professional identity in social work=بناء الهوية المهنية في العمل الاجتماعي
respond to healthcare users' extreme emotions=التعامل مع انفعالات المرضى الشديدة
prescribe psychotherapeutic treatment=وضع خطة العلاج النفسي
research improvement of crop yields=البحث في تحسين إنتاجية المحاصيل
apply liquid chromatography=تطبيق الكروماتوغرافيا السائلة
translate formulae into processes=تحويل الصيغ الكيميائية إلى عمليات تصنيع
prepare travel packages=إعداد البرامج السياحية
develop tourism products=تطوير منتجات سياحية
archaeology=علم الآثار
excavation techniques=تقنيات الحفر والتنقيب
statistical modeling techniques=تقنيات النمذجة الإحصائية
troubleshoot=اكتشاف المشكلات وحلها
""".strip().splitlines()),
}
JOB_NAMES = {"psychologist": "أخصائي نفسي", "librarian": "أمين مكتبة", "bank teller": "صراف بنك", "data entry clerk": "مدخل بيانات", "social worker": "أخصائي اجتماعي", "agronomist": "مهندس زراعي",
             "nurse responsible for general care": "ممرض رعاية عامة", "archivist": "أخصائي أرشيف", "lawyer": "محامٍ",
             "secondary school teacher": "مدرس ثانوي", "primary school teacher": "مدرس ابتدائي"}
# تصويبات أضيفت مع المهن الهجينة (1 يناير 2027)
LABELS |= dict(line.split("=") for line in """
ICT environmental policies=السياسات البيئية لتقنية المعلومات
ICT hardware specifications=مواصفات الأجهزة
ICT network security risks=مخاطر أمن الشبكات
ICT process quality models=نماذج جودة العمليات التقنية
ICT project management=إدارة المشروعات التقنية
ICT project management methodologies=منهجيات إدارة المشروعات التقنية
ICT quality policy=سياسة جودة تقنية المعلومات
ICT security legislation=تشريعات الأمن السيبراني
ICT security standards=معايير أمن المعلومات
ICT software specifications=مواصفات البرمجيات
World Wide Web Consortium standards=معايير الويب W3C
software UI design patterns=أنماط تصميم الواجهات
3D texturing=إكساء النماذج ثلاثية الأبعاد
business analysis=تحليل الأعمال
business requirements techniques=تحديد متطلبات العمل
commission evaluation=التكليف بالتقييم
compile GIS-data=تجميع بيانات الخرائط الرقمية
create SCORM packages=حزم المحتوى التعليمي SCORM
develop code exploits=كتابة أكواد اختبار الثغرات
digital content creation=إنشاء المحتوى الرقمي
document management=إدارة الوثائق
enhance website visibility=تحسين ظهور الموقع
forensic intelligence=الاستدلال الجنائي
information structure=بنية المعلومات
green computing=الحوسبة الخضراء
legal requirements of ICT products=المتطلبات القانونية للمنتجات التقنية
perform forensic preservations of digital devices=حفظ الأدلة الرقمية من الأجهزة
propose ICT solutions to business problems=اقتراح حلول تقنية لمشكلات العمل
apply ICT terminology=المصطلحات التقنية
create prototype of user experience solutions=نموذج أولي لتجربة المستخدم
present exhibition=تقديم المعرض للجمهور
resource description framework query language=لغة الاستعلام SPARQL
software anomalies=أخطاء البرمجيات
software interaction design=تصميم التفاعل
survey techniques=تقنيات الاستبيان
surveying=المساحة
task algorithmisation=تحويل المهمة إلى خطوات خوارزمية
teach digital literacy=تعليم المهارات الرقمية
test procedures=إجراءات الاختبار
trendwatching=رصد الاتجاهات
use experience map=خريطة تجربة المستخدم
utilise regular expressions=التعبيرات النمطية Regex
web analytics=تحليلات المواقع
web strategy assessment=تقييم استراتيجية الموقع
integrate ICT data=دمج البيانات
manage ICT data classification=تصنيف البيانات
online ads campaign techniques=الحملات الإعلانية على الإنترنت
statistical analysis system software=برنامج SAS الإحصائي
application usability=سهولة الاستخدام
captioning software=برامج الترجمة النصية
digital twin technology=التوأم الرقمي
interactive media=الوسائط التفاعلية
keywords in digital content=الكلمات المفتاحية
digital curation=التنظيم والحفظ الرقمي
""".strip().splitlines())
JOB_NAMES |= {"ethical hacker": "مختبر اختراق", "presenter": "مذيع ومقدم برامج", "urban planner": "مخطط مدن", "ICT network engineer": "مهندس شبكات", "chemist": "كيميائي", "physicist": "فيزيائي",
              "economist": "اقتصادي", "archaeologist": "عالم آثار", "biochemist": "عالم كيمياء حيوية", "political scientist": "باحث علوم سياسية", "sociologist": "أخصائي اجتماع",
              "chief executive officer": "رئيس تنفيذي", "diagnostic radiographer": "أخصائي أشعة", "data protection officer": "مسؤول حماية بيانات", "cybersecurity risk manager": "مدير مخاطر الأمن السيبراني"}
# أسماء المهن الإبداعية، لأنها تظهر في صفحتها كاملة
JOB_NAMES |= dict(line.split("=") for line in """
interior architect=معماري داخلي
textile product developer=مطور منتجات النسيج
clothing fashion designer=مصمم أزياء الملابس الجاهزة
costume designer=مصمم أزياء العروض
stop-motion animator=محرك رسوم بتقنية إيقاف الحركة
animator=محرك رسوم متحركة
3D animator=محرك رسوم ثلاثية الأبعاد
animation layout artist=مصمم مشاهد الرسوم المتحركة
3D modeller=مصمم نماذج ثلاثية الأبعاد
special effects artist=فنان مؤثرات خاصة
illustrator=رسام كتب ومجلات
desktop publisher=منسق مطبوعات
performance video designer=مصمم فيديو العروض
performance lighting designer=مصمم إضاءة العروض
conservator=أخصائي صيانة وترميم المقتنيات
exhibition curator=منسق معارض
exhibition registrar=مسجل مقتنيات المعارض
collection manager=مدير مجموعات متحفية
museum scientist=أخصائي متاحف
cultural archive manager=مدير أرشيف ثقافي
art handler=فني نقل الأعمال الفنية وتركيبها
big data archive librarian=أمين أرشيف البيانات الضخمة
library assistant=مساعد أمين مكتبة
medical writer=كاتب طبي
technical communicator=كاتب تقني
book editor=محرر كتب
dramaturge=مستشار درامي للمسرح
literary scholar=باحث في الأدب
blogger=مدون
vlogger=صانع محتوى فيديو
foreign correspondent=مراسل خارجي
broadcast news editor=محرر نشرات الأخبار
newspaper editor=محرر صحيفة
entertainment journalist=صحفي فنون وترفيه
crime journalist=صحفي حوادث
subtitler=مترجم حوار ووسائط
localiser=أخصائي توطين المحتوى والألعاب
lawyer linguist=لغوي قانوني
art restorer=مرمم أعمال فنية
artistic painter=فنان تشكيلي
drawing artist=رسام
video artist=فنان فيديو
printmaker=فنان طباعة يدوية
conceptual artist=فنان مفاهيمي
storyboard artist=رسام القصة المصورة للأفلام
ceramicist=فنان خزف
sound artist=فنان صوت
music arranger=موزع موسيقي
music director=مدير موسيقي
choirmaster/choirmistress=قائد كورال
répétiteur=مدرب غناء ومصاحب على البيانو
dance répétiteur=مدرب بروفات الرقص
choreologist=أخصائي تدوين الحركة
technical director=مدير فني للمسرح
art administrator=مدير مؤسسة فنية
video and motion picture director=مخرج أفلام وفيديو
video and motion picture producer=منتج أفلام وفيديو
video and motion picture editor=مونتير أفلام وفيديو
assistant video and motion picture director=مساعد مخرج أفلام وفيديو
casting director=مسؤول اختيار الممثلين
stage director=مخرج مسرحي
performance lighting director=مدير إضاءة العروض
radio producer=منتج إذاعي
podcast producer=منتج بودكاست
audio describer=واصف صوتي للمكفوفين
news anchor=مذيع أخبار
street performer=فنان عروض الشارع
street artist=فنان جداريات
puppeteer=محرك عرائس
variety artist=فنان منوعات
tourist animator=منشط سياحي
performance artist=فنان أداء
stand-up comedian=كوميديان
set builder=منفذ ديكور مواقع التصوير
visual merchandiser=منسق واجهات العرض
scenic painter=رسام خلفيات المسرح والسينما
interior planner=مخطط مساحات داخلية
set designer=مصمم ديكور مسرح وسينما
miniature set designer=مصمم مجسمات مصغرة للأفلام
merchandiser=منسق عرض البضائع
stand-in=بديل ممثل
automated fly bar operator=مشغل رافعات المسرح
dresser=مسؤول ملابس الممثلين
costume attendant=مساعد الملابس
stage machinist=فني آليات المسرح
pyrotechnician=فني مؤثرات نارية
pyrotechnic designer=مصمم مؤثرات نارية
scenery technician=فني ديكور العروض
prop maker=صانع إكسسوارات العروض
prop master/prop mistress=مسؤول إكسسوارات العروض
head of workshop=رئيس ورشة المسرح
stunt performer=مؤدي مشاهد خطرة
location manager=مدير مواقع التصوير
prompter=ملقن مسرحي
script supervisor=مشرف تسلسل المشاهد (سكريبت)
stage technician=فني خشبة المسرح
performance flying director=مسؤول مشاهد الطيران
fight director=مصمم معارك العروض
assistant stage director=مساعد مخرج مسرحي
body artist=فنان رسم على الجسم
performance video operator=مشغل فيديو العروض
sound operator=مشغل صوت
sound mastering engineer=مهندس ماستر صوتي
performance rental technician=فني تأجير معدات العروض
boom operator=فني ميكروفون التصوير
recording studio technician=فني استوديو تسجيل
projectionist=فني عرض سينمائي
harpsichord maker=صانع الهاربسكورد
harp maker=صانع الهارب
musical instrument technician=فني ضبط الآلات الموسيقية
membranophone musical instruments maker=صانع الآلات الإيقاعية الجلدية
idiophone musical instruments maker=صانع الآلات الإيقاعية المعدنية والخشبية
wind musical instrument maker=صانع آلات النفخ
stringed musical instrument maker=صانع الآلات الوترية
keyboard musical instrument maker=صانع آلات لوحات المفاتيح
filigree maker=صانع حلي الشفتشي
jeweller=جواهرجي
goldsmith=صائغ ذهب
silversmith=صائغ فضة
pottery and porcelain caster=صبّاب خزف وبورسلين
production potter=خزّاف
glass beveller=فني شطف الزجاج
decorative painter=رسام زخارف
woodcarver=حفار خشب
basketmaker=صانع سلال
artisan papermaker=صانع ورق يدوي
wicker furniture maker=صانع أثاث الخيزران
knitter=صانع تريكو
weaver=نسّاج
carpet weaver=نسّاج سجاد
leather goods artisanal worker=حرفي منتجات جلدية
carpet handicraft worker=حرفي سجاد يدوي
candle maker=صانع شموع
furniture restorer=مرمم أثاث
antique furniture reproducer=صانع أثاث بالطراز القديم
recreation model maker=صانع نماذج مجسمة
cabinet maker=نجار أثاث
furniture finisher=أسطى تشطيب أثاث
cooper=صانع براميل خشب
dressmaker=خياط ملابس نسائية
tailor=ترزي
costume maker=صانع أزياء العروض
wearing apparel patternmaker=صانع باترون ملابس
digital prototyper=مصمم نماذج الملابس الرقمية
embroiderer=مطرّز
doll maker=صانع عرائس
shoemaker=صانع أحذية
bespoke footwear technician=صانع أحذية بالطلب
footwear 3D developer=مصمم أحذية ثلاثي الأبعاد
advertising copywriter=كاتب إعلانات
creative director=مدير إبداعي
advertising specialist=أخصائي إعلانات
digital games developer=مطور ألعاب رقمية
cartographer=رسام خرائط
""".strip().splitlines())
# أدوات عامة يعرفها الجميع أو لا تخص المهنة، فلا تفيد الطالب
_COMMON = re.compile(r"^(Microsoft (Office software|Outlook|Windows|Edge|Teams|Word|PowerPoint)|Apple (Safari|macOS|iOS)|Facebook|Google Chrome|Zoom|"
                     r"Mozilla Firefox|LinkedIn|YouTube|Instagram|Email|Tax software|Productivity software|Google Meet)")
# مهن القمار والتنجيم وما يشبهها لا تُعرض على الطلاب
_SKIP = re.compile(r"\b(gambling|betting|casino|bookmaker|lottery|bingo|fortune teller|astrologer|medium|psychic|escort|croupier|race track)\b", re.I)


def tool_name(name: str) -> str:
    """'Structured query language SQL' -> 'SQL'، و'SAP software' -> 'SAP'."""
    name = re.sub(r"\s+(software|systems)$", "", name)
    found = re.fullmatch(r"\S+(?: \S+){1,4} ([A-Z]{3,})", name)
    return found.group(1) if found else name
# كلمات كُتبت في الترجمة الرسمية بلا همزة
_HAMZA = {"ادارة": "إدارة", "الادارة": "الإدارة", "اجراء": "إجراء", "اجراءات": "إجراءات", "الاجراءات": "الإجراءات", "الاشراف": "الإشراف",
          "اشراف": "إشراف", "انشاء": "إنشاء", "الانشاء": "الإنشاء", "اعداد": "إعداد", "اصلاح": "إصلاح", "اظهار": "إظهار", "ارشاد": "إرشاد",
          "انتاج": "إنتاج", "الانتاج": "الإنتاج", "اضافة": "إضافة", "اعطاء": "إعطاء", "انهاء": "إنهاء", "اداء": "أداء", "الاعلام": "الإعلام",
          "الاعلان": "الإعلان", "اكمال": "إكمال", "ازالة": "إزالة", "ارسال": "إرسال", "ابلاغ": "إبلاغ", "اخصائي": "أخصائي", "امين": "أمين",
          "الي": "إلى", "او": "أو", "ان": "أن", "انظمة": "أنظمة", "الانظمة": "الأنظمة", "اجهزة": "أجهزة", "الاجهزة": "الأجهزة", "ادوات": "أدوات",
          "الادوات": "الأدوات", "اساليب": "أساليب", "اعمال": "أعمال", "الاعمال": "الأعمال", "اخلاقيات": "أخلاقيات", "الاطفال": "الأطفال"}


_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def tidy(text: str) -> str:
    return " ".join(_HAMZA.get(word, word) for word in clean_spaces(text).split())


def skill_name(ar: str, en: str, field: str) -> str:
    """اسم المهارة المعروض. أسماء البرامج واللغات التقنية تبقى بالإنجليزية لأن ترجمتها الرسمية مضللة (SQL = «الإخماد»)."""
    if en in LABELS:
        return LABELS[en]
    bare = re.sub(r"\s*\((computer programming|software|digital game creation systems)\)", "", en)
    if field.startswith("06") and re.search(r"[A-Z]", bare):
        return bare
    return tidy(ar) or bare


def short(text: str, limit: int = 330) -> str:
    text = tidy(text)
    if len(text) <= limit:
        return text
    cut = max(text.rfind(mark, 0, limit) for mark in (". ", "؛ "))
    return text[:cut + 1] if cut > 80 else text[:text.rfind(" ", 0, limit)] + "…"


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(RAW / name, dtype=str, keep_default_na=False)


def egypt() -> pd.DataFrame:
    raw = pd.read_excel(RAW / "egypt.xlsx", sheet_name=0, header=1, dtype={0: str})
    raw = raw[raw.iloc[:, 0].astype(str).str.fullmatch(r"\d{4}")]
    pick = {"isco": 0, "name": 1, "workers": 3, "past": 4, "wage": 31, "education": 36, "forecast": 40, "change": 41}
    expected = {3: "عدد المشتغلين", 4: "معدل نمو عدد المشتغلين", 31: "متوسط الأجر الشهري", 40: "معدل نمو التشغيل المتوقع", 41: "معدل التغير السنوي"}
    for index, words in expected.items():  # لو غيّرت الوزارة ترتيب الأعمدة نتوقف بدل أن ننقل رقمًا خطأ
        assert words in str(raw.columns[index]), f"تغيّر العمود {index}: {raw.columns[index]}"
    out = pd.DataFrame({key: raw.iloc[:, i] for key, i in pick.items()})
    for key in ("name", "past", "education", "forecast", "change"):
        out[key] = out[key].map(lambda v: re.sub(r"إلى(?=\d)", "إلى ", clean_spaces(v).translate(_DIGITS)) if isinstance(v, str) else "")
    for key in ("workers", "wage"):
        out[key] = pd.to_numeric(out[key], errors="coerce").round().astype("Int64")
    return out.sort_values("isco")


def tools(titles: dict) -> dict:
    """البرامج المطلوبة أو الرائجة في إعلانات الوظائف الأمريكية، الأكثر ورودًا في مهن O*NET المقابلة أولًا."""
    cross = pd.read_excel(RAW / "crosswalk.xlsx", header=3, dtype=str)
    cross.columns = ["code", "title", "soc", "soc_title"]
    soft = pd.read_excel(RAW / "software.xlsx", dtype=str)
    soft = soft[(soft["Hot Technology"] == "Y") | (soft["In Demand"] == "Y")]
    by_soc = {soc: list(zip(g["Workplace Example"], g["In Demand"] == "Y")) for soc, g in soft.groupby("O*NET-SOC Code")}
    out = {}
    for title, group in cross.groupby(cross["title"].str.lower()):
        if title not in titles:
            continue
        score = Counter()
        for soc in set(group["soc"]):
            for name, demanded in by_soc.get(soc, ()):
                if not _COMMON.match(name) and len(tool_name(name)) <= 30:
                    score[tool_name(name)] += 3 if demanded else 1
        if score:
            out[titles[title]] = [name for name, _ in sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))[:8]]
    return out


def pack(sizes: list) -> list:
    """يرصّ الدوائر متلامسة حول المركز: كل دائرة تلامس اثنتين وتأخذ أقرب مكان خالٍ."""
    placed = []
    for r in sizes:
        spots = [(0.0, 0.0)] if not placed else [(placed[0][0] + placed[0][2] + r, 0.0)] if len(placed) == 1 else []
        for i, (ax, ay, ar) in enumerate(placed):
            for bx, by, br in placed[i + 1:]:
                d, p, q = math.hypot(bx - ax, by - ay), ar + r, br + r
                if d <= p + q:
                    along = (d * d + p * p - q * q) / (2 * d)
                    up = math.sqrt(max(p * p - along * along, 0))
                    ux, uy = (bx - ax) / d, (by - ay) / d
                    spots += [(ax + along * ux - s * up * uy, ay + along * uy + s * up * ux) for s in (1, -1)]
        free = [(x, y) for x, y in spots if all(math.hypot(x - a, y - b) >= r + c - .01 for a, b, c in placed)]
        cx = sum(a * c * c for a, _, c in placed) / (sum(c * c for *_, c in placed) or 1)
        cy = sum(b * c * c for _, b, c in placed) / (sum(c * c for *_, c in placed) or 1)
        x, y = min(free, key=lambda s: math.hypot(s[0] - cx, s[1] - cy))
        placed.append((x, y, r))
    return placed


def bubbles() -> list:
    """دوائر الرئيسية: مهن الجامعة التي لها اسم مختصر في world.csv. الحجم للعاملين، واللون لاتجاه الوظائف."""
    from engine import atlas

    rows = sorted((r for r in atlas.rows("world.csv") if r["label"]), key=lambda r: -float(r["workers"]))
    spots = pack([math.sqrt(float(r["workers"])) + 20 for r in rows])
    left, right = min(x - r for x, _, r in spots), max(x + r for x, _, r in spots)
    top, bottom = min(y - r for _, y, r in spots), max(y + r for _, y, r in spots)
    scale, cx, cy = 604 / max(right - left, bottom - top), (left + right) / 2, (top + bottom) / 2
    return [{"id": atlas.by_english(r["en"])["id"], "label": r["label"], "x": round((x - cx) * scale, 1), "y": round((y - cy) * scale, 1),
             "r": round(s * scale - 1.5, 1)} for r, (x, y, s) in zip(rows, spots)]


def draw() -> None:
    """يكفي وحده بعد تعديل world.csv: python prep_atlas.py bubbles"""
    (OUT / "bubbles.json").write_text(json.dumps(bubbles(), ensure_ascii=False, indent=0), encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fields = knowledge_fields(read("broaderRelationsSkillPillar_ar.csv"))
    s_ar, s_en = (read(f"skills_{x}.csv").drop_duplicates("conceptUri").set_index("conceptUri") for x in ("ar", "en"))
    o_ar, o_en = (read(f"occupations_{x}.csv").drop_duplicates("conceptUri").set_index("conceptUri") for x in ("ar", "en"))
    rel = read("occupationSkillRelations_ar.csv")
    rel = rel[rel["occupationUri"].isin(o_ar.index) & rel["skillUri"].isin(s_ar.index)]

    sid = {uri: n for n, uri in enumerate(s_ar.index)}
    skills = []
    for uri, row in s_ar.iterrows():
        en, field = clean_spaces(s_en["preferredLabel"].get(uri, "")), fields.get(uri, "")
        name = skill_name(row["preferredLabel"], en, field)
        search = "|".join(dict.fromkeys(filter(None, map(normalize_ar, [name, en, *split_labels(s_en["altLabels"].get(uri, ""))]))))
        skills.append([sid[uri], name, en, "k" if row["skillType"] == "knowledge" else "s", field, search])
    pd.DataFrame(skills, columns=["id", "ar", "en", "kind", "field", "search"]).to_csv(OUT / "skills.csv.gz", index=False)

    needs = defaultdict(lambda: {"essential": [], "optional": []})
    for occupation, kind, skill in zip(rel["occupationUri"], rel["relationType"], rel["skillUri"]):
        needs[occupation][kind].append(sid[skill])
    use = tools({t.lower(): u for u, t in o_en["preferredLabel"].items()})
    rows = []
    for number, (uri, row) in enumerate(o_ar.iterrows()):
        if row["iscoGroup"].startswith("0"):  # مهن القوات المسلحة خارج نطاق المنصة
            continue
        name, alts = split_gender(row["preferredLabel"])
        en = clean_spaces(o_en["preferredLabel"].get(uri, ""))
        if _SKIP.search(en):
            continue
        search = "|".join(dict.fromkeys(filter(None, map(normalize_ar, [JOB_NAMES.get(en, ""), tidy(name), *alts, en, *split_labels(o_en["altLabels"].get(uri, ""))]))))
        name = JOB_NAMES.get(en, tidy(name))
        rows.append([uri.rsplit("/", 1)[-1], name, en, row["iscoGroup"].zfill(4), short(row["description"]),
                     " ".join(map(str, needs[uri]["essential"])), " ".join(map(str, needs[uri]["optional"])), "|".join(use.get(uri, [])), search])
    pd.DataFrame(rows, columns=["id", "ar", "en", "isco", "what", "must", "extra", "tools", "search"]).to_csv(OUT / "occupations.csv.gz", index=False)
    eg = egypt()
    eg.to_csv(OUT / "egypt.csv", index=False)
    draw()
    meta = {"esco": config.ESCO_VERSION, "onet": "31.1", "egypt_file": "31 ديسمبر 2026", "occupations": len(rows), "skills": len(skills),
            "with_tools": sum(bool(r[7]) for r in rows), "egypt": len(eg), "egypt_forecast": int((eg["forecast"] != "").sum())}
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(meta)


if __name__ == "__main__":
    draw() if sys.argv[1:] == ["bubbles"] else main()
