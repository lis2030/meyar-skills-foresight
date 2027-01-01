"""قراءة الإعلان: المهارات المذكورة فيه حرفيًا، والمجال، ومستوى الخبرة. قواعد وكلمات، بلا نموذج ذكاء اصطناعي.

المهارة تُحسب فقط إذا ذكرها الإعلان. القائمة أعددناها يدويًا لتغطي تخصصات مختلفة، ولا تحصر كل المهارات.
"""
import html
import re
from functools import lru_cache

from engine.common import normalize_ar

# الاسم العربي: (الاسم الإنجليزي، النمط الإنجليزي، كلمات عربية)
SKILLS = {
    "Excel": ("Microsoft Excel", r"(?:ms |microsoft )?excel(?= |[,.;:)/]|$)(?! in| at)", "اكسل|إكسل"),
    "Word وPowerPoint": ("Microsoft Office", r"ms office|microsoft office|powerpoint|office 365|ms word|microsoft word", "أوفيس|اوفيس|بوربوينت"),
    "SQL": ("SQL", r"sql|postgresql|mysql", ""), "Python": ("Python", r"python", "بايثون"), "Power BI": ("Power BI", r"power ?bi", ""), "Tableau": ("Tableau", r"tableau", ""),
    "تحليل البيانات": ("Data Analysis", r"data analy\w+|analy[sz]e data|data[- ]driven|analytics", "تحليل البيانات|تحليل بيانات"),
    "إدارة البيانات وجودتها": ("Data Management", r"data (?:management|quality|governance|entry)|master data", "إدارة البيانات|ادخال البيانات|إدخال بيانات"),
    "هندسة البيانات": ("Data Engineering", r"etl|data pipelines?|data warehouse|spark|airflow|bigquery|snowflake", ""),
    "تعلم الآلة والذكاء الاصطناعي": ("Machine Learning and AI", r"machine learning|deep learning|artificial intelligence|generative ai|llms?|nlp", "تعلم الآلة|الذكاء الاصطناعي"),
    "Java": ("Java", r"java(?!script)", ""), "JavaScript": ("JavaScript", r"javascript|typescript|react(?:\.?js)?(?= |[,.;:)/]|$)|node\.?js|angular|vue(?:\.?js)?", ""),
    ".NET وC#": (".NET and C#", r"\.net|c#|asp\.net", ""), "Go وخدمات الخوادم": ("Backend Development", r"golang|microservices?|rest(?:ful)? apis?|backend", ""),
    "تطوير تطبيقات الهاتف": ("Mobile Development", r"android|ios (?:app|dev\w+|engineer)|swift|kotlin|flutter|react native", ""),
    "الحوسبة السحابية": ("Cloud Computing", r"aws|azure|gcp|google cloud|cloud (?:computing|infrastructure|platforms?|services)", "الحوسبة السحابية"),
    "DevOps": ("DevOps", r"devops|ci/cd|kubernetes|docker|terraform", ""), "Linux": ("Linux", r"linux|unix", ""),
    "الأمن السيبراني": ("Cybersecurity", r"cyber ?security|information security|siem|penetration testing|iso 27001|vulnerabilit\w+", "الأمن السيبراني|امن المعلومات"),
    "الشبكات": ("Networking", r"network(?:ing)? (?:security|infrastructure|administration|engineer\w*|protocols?)|tcp/ip|ccna|firewalls?", "الشبكات"),
    "الدعم الفني": ("Technical Support", r"technical support|it support|help ?desk|troubleshoot\w*", "الدعم الفني"),
    "اختبار البرمجيات": ("Software Testing", r"software test\w+|test automation|selenium|test cases?|regression testing|(?:qa|quality assurance) engineer\w*", ""),
    "تصميم تجربة المستخدم": ("UX/UI Design", r"ux|ui/ux|user experience|figma|wireframes?|prototyp\w+", "تجربة المستخدم"),
    "التصميم الجرافيكي": ("Graphic Design", r"photoshop|illustrator|indesign|graphic design|adobe creative", "التصميم الجرافيكي|فوتوشوب"),
    "إنتاج الفيديو": ("Video Production", r"video (?:editing|production)|premiere|after effects|motion graphics", "مونتاج|انتاج الفيديو"),
    "كتابة المحتوى": ("Content Writing", r"content (?:writing|creation|creator|strategy)|copywriting|storytelling", "كتابة المحتوى|صناعة المحتوى"),
    "التسويق الرقمي": ("Digital Marketing", r"digital marketing|google ads|performance marketing|paid media|google analytics|email marketing", "التسويق الرقمي|التسويق الالكتروني"),
    "إدارة وسائل التواصل": ("Social Media Management", r"social media", "وسائل التواصل|السوشيال ميديا"), "SEO": ("SEO", r"seo|search engine optimi[sz]ation", ""),
    "إدارة العلامة التجارية": ("Brand Management", r"brand (?:management|strategy|awareness|identity)|branding", ""),
    "أبحاث السوق": ("Market Research", r"market (?:research|analysis|insights|trends)|competitor analysis", "ابحاث السوق|دراسة السوق"),
    "المبيعات": ("Sales", r"sales targets?|sales (?:skills|experience|strateg\w+|plans?|techniques|process\w*)|upsell\w*|lead generation|b2b|cold call\w*|closing deals", "المبيعات"),
    "إدارة الحسابات والعملاء": ("Account Management", r"account management|key accounts?|client relationship\w*|customer relationship\w*|stakeholder relationship\w*", "ادارة الحسابات"),
    "خدمة العملاء": ("Customer Service", r"customer (?:service|support|care|complaints|inquiries)|guest (?:service|relations|complaints|requests)\w*|phone support|call cent(?:er|re)", "خدمة العملاء"),
    "CRM": ("CRM Systems", r"crm|salesforce|hubspot|zendesk", ""), "التفاوض": ("Negotiation", r"negotiat\w+", "التفاوض"),
    "تطوير الأعمال": ("Business Development", r"business development|new business|partnerships?", "تطوير الاعمال"),
    "المحاسبة": ("Accounting", r"accounting|general ledger|accounts (?:payable|receivable)|bookkeeping|journal entries|month[- ]end|reconciliations?", "المحاسبة|القيود المحاسبية"),
    "التحليل المالي": ("Financial Analysis", r"financial (?:analysis|modell?ing|reporting|statements|planning)|budgeting|budget (?:management|planning|preparation|control)|(?:financial|sales|cost) forecasting|p&l|variance analysis", "التحليل المالي|الموازنة"),
    "معايير IFRS": ("IFRS", r"ifrs|gaap|accounting standards", "المعايير الدولية"), "الضرائب": ("Taxation", r"tax(?:ation| compliance| returns?| filings?)?(?= |[,.;:)/]|$)|vat|zatca", "الضرائب|ضريبة القيمة المضافة"),
    "المراجعة والتدقيق": ("Auditing", r"(?:internal|external|financial|compliance|site|quality) audits?|auditing", "المراجعة الداخلية|التدقيق"),
    "إدارة المخاطر": ("Risk Management", r"risk (?:management|assessments?|analysis|mitigation)", "ادارة المخاطر"), "الامتثال": ("Compliance", r"regulatory (?:compliance|affairs|reporting)|compliance (?:officer|manager|program\w*|monitoring|framework|function|policies|risk|reviews?)|aml|kyc|anti-money|gdpr", "الامتثال|الالتزام"),
    "SAP وأنظمة ERP": ("SAP and ERP Systems", r"sap(?= |[,.;:)/]|$)|erp|oracle (?:fusion|financials|erp)|dynamics 365|odoo", "نظام ساب"),
    "إدارة المشروعات": ("Project Management", r"project (?:management|planning|coordination|deliver\w+|manager|schedul\w+)|pmp|prince2|primavera|ms project", "ادارة المشروعات|إدارة المشاريع"),
    "Agile وScrum": ("Agile and Scrum", r"agile|scrum|kanban|jira", ""), "إدارة المنتجات": ("Product Management", r"product (?:management|roadmap|owner|strategy)", "ادارة المنتجات"),
    "إدارة أصحاب المصلحة": ("Stakeholder Management", r"stakeholders?", "اصحاب المصلحة"),
    "AutoCAD": ("AutoCAD", r"auto ?cad", "اوتوكاد"), "BIM وRevit": ("BIM and Revit", r"bim|revit|navisworks", ""),
    "الإشراف على المواقع": ("Site Supervision", r"site (?:supervision|inspections?|engineer\w*|management|activities|visits)|construction (?:management|supervision|activities)", "الاشراف على المواقع"),
    "الهندسة المدنية والإنشائية": ("Civil and Structural Engineering", r"civil engineering|structural (?:design|engineering|analysis)|reinforced concrete|geotechnical|highways?", "الهندسة المدنية"),
    "الهندسة الميكانيكية": ("Mechanical Engineering", r"mechanical engineering|hvac|solidworks|piping|mechanical systems", "الهندسة الميكانيكية|التكييف"),
    "الهندسة الكهربائية": ("Electrical Engineering", r"electrical (?:engineering|systems|design|installations?)|power systems|plc|scada|substations?", "الهندسة الكهربائية"),
    "حساب الكميات والتكاليف": ("Quantity Surveying", r"quantity survey\w+|(?<!food )cost (?:control|estimation|plans?)|boq|bills? of quantities|fidic", "حصر الكميات"),
    "السلامة والصحة المهنية": ("Health and Safety", r"hse|ehs|health (?:and|&) safety|health,? safety|osha|nebosh|iosh|ppe|iso 45001", "السلامة والصحة المهنية|السلامة المهنية"),
    "ضبط الجودة": ("Quality Control", r"quality (?:control|assurance|inspections?|audits?|management systems?)|qa/qc|iso 9001|iso 17025|six sigma", "ضبط الجودة|مراقبة الجودة"),
    "الصيانة": ("Maintenance", r"(?:preventive|corrective|equipment|building|scheduled|planned) maintenance|maintenance (?:work|engineering|activities)", "الصيانة"),
    "المعامل والتحاليل": ("Laboratory Analysis", r"laborator(?:y|ies)|chromatography|hplc|lab (?:tests?|equipment|analysis)", "المختبرات|المعامل"),
    "الاستدامة والبيئة": ("Sustainability", r"sustainability|environmental (?:management|impact|assessments?|engineering|regulations|monitoring)|esg|iso 14001|leed|carbon footprint|waste management", "الاستدامة"),
    "إعداد الطعام والطهي": ("Food Preparation", r"food preparation|culinary|cooking|mise en place|recipes?|menu (?:planning|development|items)", "اعداد الطعام|الطهي"),
    "سلامة الغذاء": ("Food Safety", r"food (?:safety|hygiene)|haccp", "سلامة الغذاء"),
    "خدمة الأغذية والمشروبات": ("Food and Beverage Service", r"food (?:&|and) beverage|f&b|beverages?|restaurant (?:service|operations)|bartend\w*|barista", "الاغذية والمشروبات"),
    "عمليات الفنادق": ("Hotel Operations", r"front office|housekeeping|hotel operations|opera (?:pms|system)|concierge|reservations?|check-in", "الاستقبال الفندقي|الاشراف الداخلي"),
    "تنظيم الفعاليات": ("Event Management", r"event (?:management|planning|coordination)|banquet\w*|conferences? and events", "تنظيم الفعاليات"),
    "التوظيف": ("Recruitment", r"talent acquisition|(?:full[- ]cycle|end[- ]to[- ]end|technical) (?:recruit\w+|hiring)|recruitment (?:strateg\w+|campaigns?|sourcing|lifecycle|analytics)|sourcing (?:candidates|strategies)|candidate sourcing|headhunting|applicant tracking", "التوظيف واستقطاب|استقطاب المواهب"),
    "شؤون العاملين والأجور": ("HR Operations", r"payroll|employee relations|hr (?:operations|policies|processes)|performance management|onboarding of", "شؤون العاملين|الرواتب"),
    "التدريب والتطوير": ("Training and Development", r"(?:deliver|design|conduct|develop|facilitat|prepar|organi[sz]|provid)\w*[\w ,/&-]{0,25} training (?:sessions?|programs?|programmes?|courses?|materials?|workshops?)|training (?:needs|plans?|materials|calendar)|(?:lead|run|deliver)\w* workshops|learning (?:and|&) development|instructional design", "التدريب والتطوير"),
    "المشتريات": ("Procurement", r"procurement|purchasing|vendor management|supplier (?:management|relationship\w*)|tender\w*", "المشتريات"),
    "سلاسل الإمداد": ("Supply Chain", r"supply chain|logistics|demand planning|customs clearance|freight", "سلاسل الامداد|اللوجستية"),
    "إدارة المخزون": ("Inventory Management", r"inventory|stock (?:control|levels|management)|warehous\w+", "المخزون|المخازن"),
    "القانون والعقود": ("Contracts and Law", r"contract (?:management|drafting|administration|negotiation)|legal (?:advice|research|documents|drafting)|corporate law|litigation", "صياغة العقود|القانون"),
    "الأدوية والشؤون التنظيمية": ("Pharmaceuticals", r"pharmaceutical\w*|regulatory affairs|pharmacovigilance|medical representative|gmp", "الادوية|الصيدلة"),
    "رعاية المرضى": ("Patient Care", r"patient (?:care|safety)|clinical (?:care|practice|trials?|skills)|nursing|first aid|cpr", "رعاية المرضى|التمريض"),
    "التركيبات الكهربائية": ("Electrical Installation", r"electrical (?:installation|wiring|maintenance|panels?)|wiring|circuit breakers?", "تركيبات كهربائية|التركيبات الكهربائية|لوحات كهرباء|تمديد الكهرباء|صيانة كهربائية"),
    "السباكة": ("Plumbing", r"plumbing|pipe ?fitting|sanitary", "السباكة|سباكة|الصرف الصحي"),
    "اللحام": ("Welding", r"welding|welds?|mig|tig|smaw|brazing", "اللحام|لحام"),
    "التكييف والتبريد": ("HVAC and Refrigeration", r"hvac|air[- ]condition\w+|refrigeration|chillers?", "التكييف|التبريد"),
    "صيانة السيارات": ("Vehicle Maintenance", r"(?:vehicle|automotive|car|fleet) (?:maintenance|repair|diagnos\w+)|engine repair", "صيانة السيارات|اصلاح السيارات"),
    "أنظمة الطاقة الشمسية": ("Solar Energy Systems", r"solar (?:panels?|pv|energy|power|systems?)|photovoltaic", "الطاقة الشمسية|الواح شمسية"),
    "النجارة": ("Carpentry and Woodworking", r"carpentry|woodwork\w*|joinery|cabinet making", "النجارة|نجارة"),
    "الخياطة والتفصيل": ("Sewing and Tailoring", r"sewing|tailoring|pattern ?making|garment (?:making|construction)", "الخياطة|خياطة|تفصيل الملابس|باترون"),
    "الأعمال اليدوية التراثية": ("Traditional Handicrafts", r"handicrafts?|pottery|hand ?weaving|leathercraft|jewel(?:le)?ry making", "خزف|حرف يدوية|الحرف اليدوية|نسيج يدوي|صناعة الحلي|منتجات جلدية"),
    "التدريس": ("Teaching", r"teaching|lesson plans?|curriculum|classroom|tutoring", "التدريس|المناهج"),
    "البحث العلمي": ("Research", r"(?:academic|scientific|qualitative|quantitative|user) research|research (?:methods?|projects?|skills)|literature review", "البحث العلمي"),
    "إدارة الوثائق والأرشفة": ("Document Management", r"document (?:control|management)|archiv\w+|records? management|filing", "الارشفة|ادارة الوثائق"),
    "الترجمة": ("Translation", r"translation|translat(?:e|ing)|interpret(?:er|ation services)|locali[sz]ation", "الترجمة"),
    "اللغة الإنجليزية": ("English Language", r"(?:fluent|fluency|proficien\w+|excellent|good|strong|advanced|command)[\w ,()/&-]{0,40}english|english (?:language|proficiency|is|and arabic|speak\w*|level|skills|\()|english[\w ,&/-]{0,25}(?:fluent|required|written|spoken)", "اللغة الانجليزية|الانجليزية"),
    "اللغة العربية": ("Arabic Language", r"(?:fluent|fluency|proficien\w+|native|excellent|command)[\w ,()/&-]{0,40}arabic|arabic (?:language|speak\w*|is|and english|proficiency|skills|\()|arabic[\w ,&/-]{0,25}(?:fluent|required|written|spoken|plus|preferred)", "اللغة العربية"),
    "اللغة الفرنسية": ("French Language", r"french", "اللغة الفرنسية"), "اللغة الألمانية": ("German Language", r"german(?!y)", "اللغة الالمانية"),
    "اللغة الإيطالية": ("Italian Language", r"(?:fluent|fluency|proficien\w+|native|excellent|command)[\w ,()/&-]{0,40}italian|italian (?:language|speak\w*|proficiency)", "اللغة الايطالية"),
    "اللغة الإسبانية": ("Spanish Language", r"(?:fluent|fluency|proficien\w+|native|excellent|command)[\w ,()/&-]{0,40}spanish|spanish (?:language|speak\w*|proficiency)", "اللغة الاسبانية"),
    "اللغة التركية": ("Turkish Language", r"(?:fluent|fluency|proficien\w+|native|excellent|command)[\w ,()/&-]{0,40}turkish|turkish (?:language|speak\w*|proficiency)", "اللغة التركية"),
    "اللغة الصينية": ("Chinese Language", r"(?:fluent|fluency|proficien\w+|native|excellent|command)[\w ,()/&-]{0,40}(?:chinese|mandarin)|(?:chinese|mandarin) (?:language|speak\w*|proficiency)", "اللغة الصينية"),
    "اللغة الروسية": ("Russian Language", r"(?:fluent|fluency|proficien\w+|native|excellent|command)[\w ,()/&-]{0,40}russian|russian (?:language|speak\w*|proficiency)", "اللغة الروسية"),
    "التواصل": ("Communication", r"communication(?:[\w ,/&-]{0,40})? skills|(?:spoken|written|verbal) communication|communicate (?:effectively|clearly)|(?:verbal|written|interpersonal)[\w ,&/-]{0,20}communication|interpersonal skills", "مهارات التواصل|مهارات الاتصال"),
    "العروض التقديمية": ("Presentation Skills", r"presentation skills|presentations?(?= to| and|[,.;:)])", "العروض التقديمية"),
    "العمل الجماعي": ("Teamwork", r"team ?work|team player|work(?:ing)? (?:in|as part of) a team|collaborative", "العمل الجماعي|روح الفريق"),
    "القيادة": ("Leadership", r"leadership|lead(?:ing)? (?:a|the|and manage a?)\s?teams?|leading [\w ]{0,20}teams|lead, mentor|people management|team management|manage a team", "القيادة|ادارة الفريق"),
    "حل المشكلات": ("Problem Solving", r"problem[- ]solving|solve problems|critical thinking", "حل المشكلات"),
    "إدارة الوقت وترتيب الأولويات": ("Time Management", r"time management|prioriti[sz]\w+|multi-?task\w*|meet(?:ing)? (?:tight )?deadlines|organi[sz]ational skills", "ادارة الوقت"),
}
SOFT = {"التواصل", "العمل الجماعي", "القيادة", "حل المشكلات", "إدارة الوقت وترتيب الأولويات", "العروض التقديمية", "إدارة أصحاب المصلحة"}
NAMES = list(SKILLS)
_EN = {k: re.compile(rf"(?<![a-z0-9])(?:{v[1]})(?![a-z0-9])") for k, v in SKILLS.items()}
_AR = {k: [normalize_ar(w) for w in v[2].split("|")] for k, v in SKILLS.items() if v[2]}

# المجال من المسمى أولًا. الترتيب مهم: الأدق قبل الأعم
FIELDS = {
    "hospitality": "السياحة والفنادق والمطاعم", "tech": "البرمجة والبيانات", "engineering": "الهندسة والحرف الفنية", "health": "الصحة والدواء", "safety": "السلامة والجودة والمعامل",
    "finance": "المحاسبة والمالية", "hr": "الموارد البشرية والإدارة", "marketing": "التسويق والتصميم", "sales": "المبيعات", "service": "خدمة العملاء",
    "logistics": "الإمداد والمشتريات", "law": "القانون والامتثال", "education": "التعليم والتدريب", "business": "الإدارة والمشروعات", "other": "مجالات أخرى"}
_FIELDS = [(k, re.compile(p)) for k, p in (
    ("finance", r"^(?:\w+ )?(?:accountant|auditor)\b|^محاسب"),
    ("hospitality", r"\b(chef|commis|cook|kitchen|culinary|waiter|waitress|steward\w*|bartender|barista|bar|sommelier|restaurant|outlet|f&b|food & beverage|food and beverage|banquet\w*|housekeep\w*|room attendant|rooms?|guest|concierge|bell\w*|front office|front desk|reception\w*|host|hostess|butler|spa|therapist|lifeguard|recreation|laundry|pastry|baker\w*|butcher|hotel|reservation\w*|revenue manager|linen|pool|gym|fitness|duty manager|valet|doorman)\b|طاه|شيف|فندق|استقبال"),
    ("health", r"\b(nurse|nursing|doctor|physician|pharmac\w*|medical|clinical|dentist|physio\w*|patient|immunology|oncology|product specialist)\b|طبيب|ممرض|صيدل"),
    ("law", r"\b(legal|lawyer|counsel|paralegal|compliance|regulatory|aml|licensing)\b|قانون|محام"),
    ("safety", r"\b(hse|ehs|safety|inspector|inspection|laborator\w*|lab|chemist|quality (?:engineer|control|manager|inspector|officer)|environment\w*|sampler|ndt)\b|سلامة|جودة|كيميائي"),
    ("tech", r"\b(software|developer|data|devops|backend|back-end|frontend|front-end|full ?stack|cloud|cyber\w*|security (?:engineer|analyst|specialist|operations)|information security|it|ai|ml|machine learning|android|ios|qa|sre|platform|systems? (?:engineer|administrator|analyst)|network|solutions? (?:architect|engineer)|technical support|sql|sap|erp|crm|ux|ui|product designer|engineering manager|linux|kubernetes|python|\.net|java)\b|مبرمج|برمج|بيانات"),
    ("finance", r"\b(accountant|accounting|accounts|finance|financial|audit\w*|tax|treasury|payable|receivable|cost control\w*|controller|payroll|credit|billing|income auditor|cashier|risk)\b|محاسب|مالي"),
    ("hr", r"\b(hr|human resources|talent|recruit\w*|people (?:operations|partner|&|and)|total rewards|employee|administrat\w*|secretary|office manager|executive assistant|personal assistant|receptionist)\b|موارد بشرية|سكرتير"),
    ("education", r"\b(teacher|teaching|trainer|training|instructor|tutor|learning|curriculum|lecturer)\b|معلم|مدرس|مدرب"),
    ("marketing", r"\b(marketing|brand|content|social media|seo|creative|design(?!\s*(?:engineer|manager))\w*|graphic|copywriter|communications?|pr|media|campaign|photograph\w*|video)\b|تسويق|مصمم|محتوى"),
    ("sales", r"\b(sales|account (?:manager|executive)|business development|key account|acquisition|partnerships?|commercial|presales|merchant)\b|مبيعات"),
    ("service", r"\b(customer|client (?:service|support)|call cent\w*|contact cent\w*|support (?:agent|specialist|representative)|onboarding|care advisor|partner care|retention)\b|خدمة العملاء"),
    ("logistics", r"\b(logistics|supply|procurement|purchas\w*|warehouse|inventory|store ?keeper|buyer|fleet|driver|picker|dispatch\w*|import|export|customs|stock)\b|مخازن|مشتريات|سائق"),
    ("engineering", r"\b(engineer\w*|architect\w*|civil|structural|mechanical|electrical|mep|construction|survey\w*|quantity|bim|draughts\w*|drafts\w*|cad|technician|maintenance|site|resident|planner|landscape|drilling|operator|plumber|electrician|carpenter|painter|geotechnical|weld\w*|hvac|mechanic|solar|tailor|seamstress|handyman)\b|مهندس|فني|صيانة|كهربائي|سباك|لحام|نجار|ميكانيكي|ترزي|خياط|نساج|خزاف|خزّاف"),
    ("business", r"\b(project|program|programme|product|operations?|strategy|business|manager|director|consultant|analyst|coordinator|supervisor|specialist|research\w*)\b|مدير|مشروع"))]
_ENTRY = re.compile(r"\b(junior|jr|intern|internship|trainee|graduate|fresh|entry[- ]level|apprentice|management trainee|new grad)\b|متدرب|حديث التخرج")
_SENIOR = re.compile(r"\b(senior|sr|lead|leader|head|manager|director|chief|principal|staff|vp|vice president|executive chef|expert|supervisor)\b|رئيس|مدير")
_YEARS = re.compile(r"(?<![\d.])(\d{1,2})\s*(?:\+|plus)?\s*(?:(?:-|–|to|or|إلى|الى|أو|او)\s*\d{1,2}\s*\+?\s*)?(?:years?|yrs?|سنوات|سنين|سنة|أعوام|اعوام|عام)")
LEVELS = {"entry": "تناسب حديثي التخرج", "mid": "تحتاج خبرة", "senior": "خبرة متقدمة", "": "الخبرة غير مذكورة"}


# قوالب الشركة والتقديم: تتكرر تحت كل إعلان ولا تصف الوظيفة. تُحذف قبل القراءة
_BOILER_HEAD = re.compile(r"about (?:us|the company|our|thndr|aecom|accor)|who (?:we are|are we)|why (?:join|work|us|this role|you)|what we offer|what.s in it|benefits|perks|our (?:values|culture|commitment|mission|story|benefits)|equal opportunit|diversity|"
                          r"life at|(?:hiring|recruitment|interview|application) process|how to apply|privacy|disclaimer|compensation|what makes|company description|من نحن|عن الشركة|المزايا|لماذا تنضم|ماذا نقدم")
_KEEP_HEAD = re.compile(r"responsib|requirement|qualif|what you.ll|what you will|what you need|you.ll (?:do|need|bring)|skills|experience|about the (?:role|job|position)|the role|role overview|job (?:description|purpose|summary)|duties|nice to have|preferred|must have|"
                        r"what we.re looking|who you are|your (?:role|profile|mission)|key |language|المهام|المتطلبات|المؤهلات|المهارات|الوصف|الخبر")
_BOILER_LINE = re.compile(r"equal opportunity|regardless of|race, colou?r|without regard to|discriminat|reasonable accommodation|recruitment process|recruitment (?:agenc|fraud|scam)|fraudulent|privacy (?:policy|notice)|personal data|applicants? will|only shortlisted|"
                          r"we (?:offer|provide|support you|are proud|are an? |believe|welcome|invite)|you.ll (?:get|enjoy|receive)|award[- ]winning|our (?:teams?|employees|people|clients|customers) (?:partner|are|is|can|enjoy)|diverse talent|inclusi(?:ve|on) (?:company|workplace|culture|employer)|"
                          r"fortune 500|health insurance|medical insurance|paid (?:time off|leave)|professional growth|employee (?:assistance|benefits|stock)|tuition|join (?:us|our|a )|learn more|visit (?:our|us|www|http)|^at [a-z0-9&.' ]{2,40}, ")


def focus(text) -> str:
    """فقرات المهام والمتطلبات وحدها، بلا تعريف الشركة والمزايا وصيغ التقديم."""
    text = html.unescape(html.unescape(str(text or "")))
    lines = [" ".join(re.sub(r"<[^>]+>", " ", part).replace("\xa0", " ").split()) for part in re.split(r"(?i)<br\s*/?>|</(?:p|li|h\d|div|ul|ol|tr)>|\n", text)]
    lines, kept, plain, skip = [x for x in lines if x], [], [], False
    for line in lines:
        low = line.lower().replace("’", "'")
        if len(line) < 70 and not line.endswith("."):
            if _BOILER_HEAD.search(low):
                skip = True
                continue
            if _KEEP_HEAD.search(low):
                skip = False
        said = " ".join(s for s in re.split(r"(?<=[.!?؟])\s+", line) if not _BOILER_LINE.search(s.lower().replace("’", "'")))
        plain.append(said)
        if not skip:
            kept.append(said)
    body = "\n".join(x for x in kept if x)
    return body if len(body) >= 60 else "\n".join(x for x in plain if x)


def skills(text: str) -> list:
    """المهارات المذكورة في النص، بترتيب القائمة."""
    low, arabic = " ".join(re.sub("[،؛؟]", ", ", text.lower().replace("’", "'")).split()), normalize_ar(text)
    return [k for k in NAMES if _EN[k].search(low) or any(w in arabic for w in _AR.get(k, ()))]


def field(title: str, known: list = ()) -> str:
    low = " ".join(title.lower().split())
    if "اختبار البرمجيات" in known and re.search(r"\b(quality|qa|test\w*)\b", low):  # «مهندس جودة» في البرمجيات غيره في المصانع
        return "tech"
    return next((k for k, p in _FIELDS if p.search(low)), "other")


_AR_COUNT = {"ثلاث": 3, "أربع": 4, "اربع": 4, "خمس": 5, "ست": 6, "سبع": 7, "ثمان": 8, "ثماني": 8, "تسع": 9, "عشر": 10}
_AR_FEW = re.compile(r"(خبرة[^.\n\d]{0,25}?)\b([لو]?(?:سنتين|سنتان|عامين|عامان)|ل?سنة)\b|\b(سنتين|سنتان|عامين|عامان|سنة)(?= (?:واحدة )?(?:من ال)?خبرة)")
_NO_NEED = re.compile(r"(?:بدون|بلا|دون|لا (?:يشترط|يلزم|تشترط|تلزم)(?: وجود)?|غير مشترط\w*) (?:ال)?خبرة|(?:ال)?خبرة (?:غير مطلوبة|غير مشترطة|ليست شرطا)|no (?:prior |previous )?experience (?:is )?(?:required|needed|necessary)")


def _arabic_years(low: str) -> str:
    """«سنتين» و«ثلاث سنوات» و«٣ سنوات» إلى أرقام يقرؤها النمط نفسه."""
    low = low.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    low = re.sub(r"\b(ثلاث|[أا]ربع|خمس|ست|سبع|ثماني?|تسع|عشر)ة? (?=سنوات|[أا]عوام|سنين)", lambda m: f"{_AR_COUNT[m.group(1)]} ", low)
    return _AR_FEW.sub(lambda m: f"{m.group(1) or ''} {1 if 'سنة' in (m.group(2) or m.group(3)) else 2} سنوات", low)


def years(text: str) -> int | None:
    """أقل سنوات خبرة يذكرها الإعلان، وصفر إن قال إنها غير مشترطة، أو None."""
    low = _arabic_years(text.lower())
    if _NO_NEED.search(low):
        return 0
    near = [int(m.group(1)) for m in _YEARS.finditer(low) if re.search(r"experience|exp\b|background|خبرة", low[max(0, m.start() - 90):m.end() + 90])]
    return min(near) if near and min(near) <= 25 else None


def level(title: str, said: str = "", need: int | None = None) -> str:
    """المسمى والسنوات المطلوبة أصدق من خانة المستوى، فالشركات تتركها أحيانًا على قيمتها الأولى."""
    low, said = title.lower(), said.lower()
    if _ENTRY.search(low):
        return "entry"
    if _SENIOR.search(low):
        return "senior"
    if need is not None:
        return "entry" if need <= 1 else "mid" if need < 7 else "senior"
    if "entry" in said or "intern" in said:
        return "entry"
    return "senior" if any(w in said for w in ("director", "executive")) else "mid" if "mid" in said or "associate" in said else ""


@lru_cache(maxsize=2048)
def known(name: str) -> str | None:
    """مهارة كتبها الطالب بأي صيغة -> اسمها في القائمة."""
    key = normalize_ar(name)
    if not key:
        return None
    return next((k for k, v in SKILLS.items() if key in (normalize_ar(k), normalize_ar(v[0]))), None) or next(iter(skills(name)), None)
