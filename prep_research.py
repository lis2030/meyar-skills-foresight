"""تنظيف بيانات الدراسة المنشورة وتجهيزها للمنصة. لا يعدّل الملفات الأصلية.

    python prep_research.py مجلد_الملفات_الأصلية

المدخلات: learning_paths.csv و courses.csv و resources.csv (قد يسبق الاسمَ أي نص).
المخرجات في data/research/: paths_clean.csv و courses_clean.csv و path_courses.csv و resources_clean.csv
"""
import re
import sys
from pathlib import Path

import pandas as pd

import config

# المسارات الإبداعية في الدراسة
CREATIVE = """
digital_heritage creative_writing interactive_writing digital_storytelling digital_publishing digital_media creative_journalism film_tv advertising_pr
creative_marketing photography visual_arts performing_arts music_audio digital_art generative_art animation fashion_design interior_design
industrial_design graphic_design multimedia game_dev edu_game_design vr_ar
""".split()

ARABIC = re.compile(r"[\u0600-\u06ff]")
PER_SKILL = 5

# صفوف تعذر فصل عربيها عن إنجليزيها آليًا، أو تبدلت مهاراتها في الملف الأصلي
SKILL_FIXES = {
    "game_dev": "تصميم الألعاب=Game Design;البرمجة=Programming;الرسوم المتحركة=Animation;اختبار الألعاب=Game Testing;"
                "تجربة المستخدم=User Experience",
    "marketing": "أبحاث السوق=Market Research;التسويق الرقمي=Digital Marketing;استراتيجيات التسويق=Marketing Strategy;"
                 "تحليل البيانات=Data Analysis;إدارة الحملات=Campaign Management",
    # الإنجليزية التي كانت في صف التصميم الصناعي تخص التصميم الداخلي
    "interior_design": "تصميم المساحات=Space Design;تخطيط الأثاث=Furniture;الإضاءة=Lighting;اختيار المواد=Material Selection;"
                       "برامج التصميم=Design Software",
    "industrial_design": "تصميم المنتجات=Product Design;النمذجة ثلاثية الأبعاد=3D Modeling;مواد التصنيع=Manufacturing;"
                         "التحليل الوظيفي=Functional Analysis;تطوير النماذج الأولية=Prototyping",
    "photography": "تقنيات التصوير=Photography;تحرير الصور=Photo Editing;الإضاءة=Lighting;تركيب الصورة=Composition;"
                   "معالجة الصور الرقمية=Image Processing",
    "music_audio": "تأليف الموسيقى=Music Composition;هندسة الصوت=Sound Engineering;الأداء الموسيقي=Musical Performance;"
                   "تحرير الصوت=Audio Editing;تقنيات التسجيل=Recording;إنتاج الموسيقى=Music Production",
    "data_science": "تحليل البيانات=Data Analysis;بايثون=Python;إكسل=Excel;قواعد البيانات=SQL;تعلم الآلة=Machine Learning",
    "computer_science": "البرمجة=Programming;هياكل البيانات=Data Structures;الخوارزميات=Algorithms;"
                        "نظم التشغيل=Operating Systems;قواعد البيانات=Databases",
    "mechanical_eng": "الديناميكا=Dynamics;التصميم الميكانيكي=Mechanical Design;المواد=Materials;"
                      "التحليل الحراري=Thermodynamics;التصنيع=Manufacturing",
    "web_development": "لغات الويب=HTML CSS;جافاسكريبت=JavaScript;بي إتش بي=PHP;بايثون=Python;قواعد البيانات=SQL",
    "statistics": "التحليل الإحصائي=Statistical Analysis;النمذجة=Modeling;تحليل البيانات=Data Analysis;"
                  "تصميم التجارب=Experimental Design;التوقعات=Forecasting;إكسل=Excel",
}
# عبارات بديلة للبحث في أسماء الدورات حين لا تستخدم المنصات العبارة نفسها
SEARCH_AS = {
    "Managerial Communication": ["Business Communication", "Management Communication"], "Text Editing": ["Editing"],
    "Literary Research": ["Literature"], "Text Analysis": ["Text Analysis", "Close Reading"], "Laboratory Analysis": ["Laboratory"],
    "Digital Content Production": ["Content Creation", "Digital Media"], "Digital Editing": ["Video Editing", "Photo Editing"],
    "Advertising Planning": ["Advertising"], "Corporate Communication": ["Public Relations", "Corporate Communication"],
    "Brand Building": ["Brand"], "Brand Design": ["Brand"], "Cinematography": ["Cinematography", "Filmmaking", "Film"],
    "Editing": ["Video Editing", "Premiere"], "Directing": ["Directing", "Film"], "Scriptwriting": ["Script Writing", "Screenwriting", "Script"],
    "Sound Design": ["Sound Design", "Sound", "Audio"], "Penetration Testing": ["Penetration Testing", "Ethical Hacking"],
    "System Monitoring": ["Security Operations", "Threat Detection", "Monitoring"], "Economic Policies": ["Economic Policy", "Public Policy"],
    "Macro and Microeconomics": ["Macroeconomics", "Microeconomics"], "Economic Modeling": ["Econometrics", "Economic"],
    "International Economics": ["International Economics", "International Trade"], "Economic Analysis": ["Economics"],
    "Digital Archiving": ["Archives", "Preservation"], "Digital Restoration": ["Conservation", "Heritage", "Restoration"],
    "Digital Documentation": ["Cultural Heritage", "Heritage"], "Content Management": ["Content Strategy", "Content Management"],
    "Creative Campaign Design": ["Campaign", "Advertising"], "Innovative Thinking": ["Creative Thinking", "Innovation"],
    "Video Marketing": ["Video Marketing", "YouTube"], "Space Design": ["Interior", "Architecture"], "Furniture": ["Furniture", "Interior"],
    "Lighting": ["Lighting", "Light"], "Material Selection": ["Materials"], "Design Software": ["Canva", "Illustrator", "Figma", "AutoCAD"],
    "Print Design": ["Graphic Design", "Typography"], "Logo Design": ["Logo"], "Color Theory": ["Color", "Colour"],
    "Photo Editing": ["Photo Editing", "Photoshop", "Lightroom"], "Curriculum Design": ["Curriculum", "Instructional Design"],
    "Student Assessment": ["Assessment"], "Teaching Strategies": ["Teaching"], "Educational Technology": ["Learning Technologies", "E-learning", "Teaching Online"],
    "Classroom Management": ["Classroom"], "News Writing": ["News", "Journalism"], "Investigative Journalism": ["Journalism"],
    "Creative Editing": ["Editing"], "Media Management": ["Media"], "Law Drafting": ["Contract Drafting", "Contract"],
    "Legal Analysis": ["Legal", "Law"], "Court Procedures": ["Litigation", "Court"], "Negotiations": ["Negotiation"],
    "Interactive Content Writing": ["Content Writing", "Writing"], "Scenario Design": ["Storyboard", "Narrative"],
    "Interactive Storytelling": ["Storytelling"], "Scripting": ["Scripting", "JavaScript"], "Number Theory": ["Number Theory", "Cryptography"],
    "Animation Software": ["Animation", "Blender"], "2D Animation": ["Animation"], "3D Animation": ["3D"], "Character Design": ["Character"],
    "Digital Painting": ["Painting", "Digital Art"], "Computer Design": ["Computer Graphics", "Computer Aided Design"],
    "Drawing Techniques": ["Drawing", "Sketch"], "Digital Coloring": ["Color"], "Drawing Software": ["Illustrator", "Drawing"],
    "Creative Programming": ["Creative Coding", "Creative Programming", "Processing"], "Computational Design": ["Computational Design", "Generative Design", "Generative"],
    "Random Generation": ["Generative", "Simulation"], "Interactive Art": ["Generative Art", "Interactive"], "Sculpture": ["Sculpture", "Art"],
    "Art Installation": ["Contemporary Art", "Modern Art"], "Theater Directing": ["Theatre", "Theater"], "Stage Design": ["Theatre", "Theater", "Stage"],
    "Theater Lighting": ["Theatre", "Lighting"], "Tax Management": ["Taxation", "Tax"], "Financial Data Analysis": ["Financial Analysis", "Financial Data"],
    "Sound Engineering": ["Audio", "Sound"], "Musical Performance": ["Musicianship", "Guitar", "Piano"], "Audio Editing": ["Audio", "Pro Tools"],
    "E-book Formatting": ["Publishing", "Book"], "Copyright": ["Copyright", "Intellectual Property"], "Digital Design": ["Digital Design", "Graphic Design"],
    "Technical Drawing": ["Drawing", "CAD"], "Fabric Selection": ["Fashion"], "Sewing Techniques": ["Fashion"], "Interactive Learning": ["Learning Experience", "Instructional Design"],
    "Content Development": ["Content Creation", "Content"], "Learning Assessment": ["Assessment"], "UI Design": ["UI", "User Interface"],
    "Digital Narration": ["Storytelling"], "Multimedia Techniques": ["Multimedia"], "Social Theory": ["Social Theory", "Sociology"],
    "Cultural Studies": ["Culture"], "Behavioral Science": ["Behavioral", "Behaviour"], "Psychoanalysis": ["Psychology"],
    "Experimental Research": ["Research Methods"], "Developmental Psychology": ["Child Development", "Developmental"],
    "Network Management": ["Network"], "Network Design": ["Network Architecture", "Networking"], "Network Protocols": ["Protocols", "TCP"],
    "Network Analysis": ["Network Analysis"], "Circuit Design": ["Circuits", "Circuit"], "Hardware Programming": ["Arduino", "Raspberry", "FPGA"],
    "Electrical Circuits": ["Circuits", "Electronics"], "Power Systems": ["Power Systems", "Electric Power"], "Automation Control": ["Control Systems", "Automation"],
    "Communications": ["Wireless Communications", "Communications"], "Structural Design": ["Structures", "Structural"], "Building Materials": ["Construction", "Materials"],
    "Surveying": ["GIS", "Mapping"], "Road Engineering": ["Transportation", "Infrastructure"], "Mechanical Design": ["Mechanical", "Machine Design"],
    "Chemical Processes": ["Chemical Engineering", "Chemical"], "Chemical Design": ["Chemical"], "Industrial Chemistry": ["Chemistry"], "Process Control": ["Process Control", "Process"],
    "Environmental Engineering": ["Environmental"], "Systems Analysis": ["Systems Engineering", "Requirements"], "Software Project Management": ["Agile", "Scrum"],
    "Content Production": ["Content Creation", "Video Production"], "VR Development": ["Virtual Reality", "VR"], "AR Programming": ["Augmented Reality", "AR"],
    "Experience Design": ["Experience Design", "UX"], "User Interaction": ["Interaction Design", "Human-Computer Interaction"], "Diagnosis": ["Diagnosis", "Diagnostic"],
    "Medical Research": ["Clinical Research", "Clinical Trials"], "Medical Technology": ["Medical Technology", "Medical"], "Electromagnetism": ["Electromagnetism", "Electricity", "Electrodynamics"],
    "Mathematical Analysis": ["Mathematical", "Calculus"], "Laboratory Research": ["Laboratory"], "Chemical Analysis": ["Chemistry"], "Physical Chemistry": ["Chemistry"],
    "Organic Chemistry": ["Organic Chemistry", "Chemistry"], "Functional Analysis": ["Design Thinking"], "Space Planning": ["Architecture"], "Social Policy": ["Social Policy", "Public Policy"],
    "Literary": ["Literature"], "Decision Making": ["Decision"], "Digital Image Processing": ["Image Processing"], "Molecular Biology": ["Molecular", "Cell Biology"],
    "Game Testing": ["Game Development", "Unity"], "Fashion Design": ["Fashion"], "Statistical Analysis": ["Statistics", "Statistical"],
}

# عبارات خاصة بمسار بعينه، راجعناها يدويًا.
CURATED = {
    ("civil_eng", "Structural Design"): ["Structural", "Mechanics of Materials", "Structure of Materials", "Bridges"], ("civil_eng", "Building Materials"): ["Building Materials", "Sustainable Building", "Construction"],
    ("civil_eng", "Road Engineering"): ["Transportation", "Traffic", "Urban Mobility"], ("electrical_eng", "Communications"): ["Wireless Communication", "Digital Communication"],
    ("electrical_eng", "Power Systems"): ["Electric Power Systems", "Power System", "Smart Grid"], ("electrical_eng", "Automation Control"): ["Control System", "Industrial Automation", "PLC"],
    ("electrical_eng", "Electronics"): ["Power Electronics", "Electronics"], ("computer_networks", "Network Management"): ["Computer Networks", "Network Administration", "Network Engineering", "Computer Networking"],
    ("computer_networks", "Network Protocols"): ["Routing", "TCP IP", "Protocols"], ("physics", "Electromagnetism"): ["Electricity Magnetism", "Electromagnetic", "Electrodynamics"],
    ("physics", "Mathematical Analysis"): ["Calculus", "Differential Equations"], ("mechanical_eng", "Dynamics"): ["Rigid Body Dynamics", "Dynamics and Control", "Engineering Dynamics", "Rotational Dynamics"],
    ("chemical_eng", "Chemical Processes"): ["Process Safety", "Chemical"], ("chemical_eng", "Process Control"): ["Process Control"], ("medical_sciences", "Diagnosis"): ["Medical Diagnosis", "Diagnosis"],
    ("medical_sciences", "Pharmacology"): ["Drug Development", "Drug Discovery", "Pharmacology"], ("sociology", "Cultural Studies"): ["Culture"], ("sociology", "Social Research"): ["Research Methods", "Quantitative Methods"],
    ("psychology", "Behavioral Science"): ["Behavioral", "Human Behavior"], ("economics", "International Economics"): ["International Trade", "International Economics", "International Business"],
    ("film_tv", "Cinematography"): ["Filmmaking", "Film Television", "Film Making", "Feature Length Screenplay"],
    ("film_tv", "Editing"): ["Video Editing", "Premiere Pro", "Final Cut"], ("film_tv", "Directing"): ["Film off the Ground", "Documentary", "Storytelling"],
    ("film_tv", "Scriptwriting"): ["Script Writing", "Screenplay", "Screenwriting"],
    ("digital_storytelling", "Scriptwriting"): ["Script Writing", "Screenplay", "Screenwriting"],
    ("film_tv", "Sound Design"): ["Sound Design", "Creating Sounds", "Music Production"],
    ("digital_heritage", "Digital Archiving"): ["Archives", "Digital Preservation", "Museum"], ("digital_heritage", "Digital Restoration"): ["Heritage under Threat", "Antiquities", "Museum"],
    ("digital_heritage", "Digital Documentation"): ["Cultural Heritage", "Archaeology", "Heritage"],
    ("digital_heritage", "Multimedia"): ["Multimedia", "Virtual Reality", "Augmented Reality"],
    ("interior_design", "Space Design"): ["Interior Design", "Making Architecture", "Architectural", "Roman Architecture"],
    ("interior_design", "Furniture"): ["Furniture", "Interior"], ("interior_design", "Lighting"): ["Lighting Design", "LEDs"],
    ("interior_design", "Material Selection"): ["Wood", "Green Building", "Sustainable Building"],
    ("interior_design", "Design Software"): ["SketchUp", "AutoCAD", "Revit", "Rhinoceros", "Canva"],
    ("photography", "Lighting"): ["Light, Content", "Lighting Photography", "Cameras, Exposure"], ("photography", "Composition"): ["Design and Composition", "Principles of Photo Composition", "Photo Composition"],
    ("photography", "Photography"): ["Photography"], ("photography", "Photo Editing"): ["Photo Editing", "Photoshop", "Lightroom"], ("photography", "Image Processing"): ["Image Processing"],
    ("fashion_design", "Fashion Design"): ["Fashion as Design", "Sustainable Fashion", "Digital Fashion", "Fashion"], ("fashion_design", "Technical Drawing"): ["Drawing", "2D CAD"],
    ("fashion_design", "Fabric Selection"): ["Textile", "Fabric", "Circular Fashion"], ("fashion_design", "Sewing Techniques"): ["Sewing", "Garment"],
    ("fashion_design", "Marketing"): ["Luxury", "Fashion Business", "Digital Marketing"],
    ("performing_arts", "Acting"): ["Acting", "Actor"], ("performing_arts", "Theater Directing"): ["Theatre", "Theater", "Shakespeare"], ("performing_arts", "Stage Design"): ["Stage Design", "Scenography"],
    ("performing_arts", "Theater Lighting"): ["Stage Lighting"], ("performing_arts", "Sound Design"): ["Sound Design", "Creating Sounds"],
    ("visual_arts", "Drawing"): ["Drawing", "Sketch"], ("visual_arts", "Sculpture"): ["Sculpture", "Modern Art"], ("visual_arts", "Art Installation"): ["Contemporary Art"],
    ("visual_arts", "Art History"): ["Art History", "History of Art", "Renaissance", "Art Ideas", "Modern Art"], ("visual_arts", "Photography"): ["Photography"],
    ("digital_publishing", "E-book Formatting"): ["Publishing", "InDesign", "Book Design"], ("digital_publishing", "Digital Design"): ["Graphic Design", "Typography"],
    ("generative_art", "Creative Programming"): ["Creative Coding", "Creative Programming"], ("generative_art", "Algorithms"): ["Algorithms"],
    ("generative_art", "Computational Design"): ["Computational Design", "Generative Design", "Design Computing"], ("generative_art", "Random Generation"): ["Generative AI for Everyone", "Generative AI", "Prompt Engineering"],
    ("generative_art", "Interactive Art"): ["Generative Art", "Interactive Media", "Electronic Art"],
    ("game_dev", "Animation"): ["Character Animation", "Animation Unity", "3D Animation", "Blender"], ("game_dev", "Programming"): ["Game Programming", "C# Programming", "Unity"], ("game_dev", "Game Design"): ["Game Design"],
    ("creative_writing", "Storytelling"): ["Storytelling", "Craft of Plot", "Memoir"], ("creative_writing", "Text Editing"): ["Writing and Editing", "Editing"],
    ("creative_writing", "Literary Research"): ["Literature", "Fiction", "Poetry"], ("creative_writing", "Text Analysis"): ["Modern Poetry", "Close Reading", "Shakespeare", "Literary"],
    ("animation", "2D Animation"): ["2D Animation", "Animation", "Motion Graphics"], ("animation", "3D Animation"): ["3D Animation", "Blender", "3D Modeling"], ("animation", "Animation Software"): ["Maya", "Blender", "After Effects"],
    ("animation", "Character Design"): ["Character Design", "Character"], ("animation", "Video Editing"): ["Video Editing", "Premiere"],
    ("digital_art", "Digital Painting"): ["Digital Art", "Painting"], ("digital_art", "Digital Coloring"): ["Color", "Colour"], ("digital_art", "Computer Design"): ["Computer Graphics", "Graphic Design"],
    ("digital_art", "Drawing Techniques"): ["Drawing", "Sketching"], ("digital_art", "Drawing Software"): ["Illustrator", "Photoshop", "Procreate"],
    ("digital_storytelling", "Digital Narration"): ["Storytelling"], ("digital_storytelling", "Filmmaking"): ["Filmmaking", "Smartphone Video", "Photography"], ("digital_storytelling", "Video Editing"): ["Video Editing", "Premiere"],
    ("digital_storytelling", "Multimedia Techniques"): ["Multimedia", "Podcast"], ("multimedia", "Video Editing"): ["Video Editing", "Premiere"], ("multimedia", "Sound Design"): ["Sound Design", "Music Production", "Audio"],
    ("multimedia", "Animation"): ["Motion Graphics", "Animation"], ("multimedia", "Content Production"): ["Video Production", "Content Creation", "YouTube"], ("multimedia", "Project Management"): ["Project Management"],
    ("graphic_design", "Print Design"): ["Graphic Design", "Typography"], ("graphic_design", "Design Software"): ["Illustrator", "Photoshop", "Canva", "InDesign"], ("graphic_design", "Color Theory"): ["Color", "Image Making"],
    ("graphic_design", "Digital Editing"): ["Photo Editing", "Photoshop"], ("graphic_design", "Logo Design"): ["Logo", "Brand Identity"],
    ("industrial_design", "Product Design"): ["Product Design"], ("industrial_design", "3D Modeling"): ["3D Modeling", "Fusion 360", "3D CAD"], ("industrial_design", "Manufacturing"): ["Additive Manufacturing", "3D Printing", "Manufacturing"],
    ("industrial_design", "Functional Analysis"): ["Design Thinking"], ("industrial_design", "Prototyping"): ["Prototyping", "Prototype"],
    ("vr_ar", "Experience Design"): ["Experience Design"], ("vr_ar", "AR Programming"): ["Augmented Reality", "ARCore", "ARKit"], ("vr_ar", "VR Development"): ["Virtual Reality"],
    ("interactive_writing", "Interactive Content Writing"): ["Content Writing", "UX Writing", "Writing for"], ("interactive_writing", "Scenario Design"): ["Storyboard", "Narrative", "Story Narrative"],
    ("interactive_writing", "Interactive Storytelling"): ["Storytelling"], ("interactive_writing", "Scripting"): ["Script Writing", "Twine", "Screenplay"], ("interactive_writing", "User Experience"): ["User Experience"],
    ("edu_game_design", "Game Design"): ["Game Design", "Serious Gaming", "Gamification"], ("edu_game_design", "Interactive Learning"): ["Gamification", "Learning Experience", "Instructional Design"],
    ("edu_game_design", "Content Development"): ["Instructional Design", "Curriculum", "Online Course"], ("edu_game_design", "UI Design"): ["UI Design", "User Interface"], ("edu_game_design", "Learning Assessment"): ["Learning Assessment", "Assessment"],
    ("music_audio", "Music Composition"): ["Songwriting", "Music Composition", "Composition Film"], ("music_audio", "Recording"): ["Art of Vocal Production", "Recording", "Pro Tools"], ("music_audio", "Sound Engineering"): ["Technology of Music Production", "Audio Signal", "Creating Sounds"],
    ("music_audio", "Musical Performance"): ["Musicianship", "Guitar", "Singing", "Jazz Improvisation"], ("music_audio", "Audio Editing"): ["Pro Tools", "Ableton", "Audio"], ("music_audio", "Music Production"): ["Music Production"],
    ("creative_journalism", "Storytelling"): ["Storytelling"], ("creative_journalism", "News Writing"): ["Journalism", "News"], ("creative_journalism", "Creative Editing"): ["Writing and Editing"], ("creative_journalism", "Media Management"): ["Social Media", "Media Ethics"],
    ("digital_media", "Digital Content Production"): ["Content Creation", "Digital Media", "Content Marketing"], ("digital_media", "Social Media Management"): ["Social Media Management", "Social Media"], ("digital_media", "Digital Editing"): ["Video Editing", "Photo Editing"],
    ("digital_media", "Data Analytics"): ["Marketing Analytics", "Social Media Analytics"], ("advertising_pr", "Crisis Management"): ["Crisis Communication", "Crisis"], ("advertising_pr", "Copywriting"): ["Copywriting", "Content Writing"],
    ("creative_marketing", "Video Marketing"): ["Video Marketing", "YouTube", "Viral Marketing"], ("creative_marketing", "Creative Campaign Design"): ["Campaign", "Advertising"],
}


# دورات راجعناها واحدة واحدة لمهارات لم تجد مطابقة آلية (الاسم كما في ملف الدراسة)
_CUT = ["Mastering Final Cut Pro"]
_PHOTO = ["Principles of Photo Composition and Digital Image Post-Production", "Cameras, Exposure, and Photography"]
HAND = {
    ("digital_storytelling", "Video Editing"): _CUT, ("animation", "Video Editing"): _CUT, ("multimedia", "Video Editing"): _CUT,
    ("digital_media", "Digital Editing"): _CUT, ("graphic_design", "Digital Editing"): _PHOTO[:1],
    ("photography", "Lighting"): _PHOTO[1:], ("photography", "Composition"): [_PHOTO[0], "Elements of Design and Composition"],
    ("interior_design", "Furniture"): ["How to Design a Space-Saving Table Using SketchUp"],
    ("interior_design", "Lighting"): ["Product Design: Designing a modern table lamp using SketchUp"],
    ("game_dev", "Animation"): ["Animation for Game Development Using PyGame", "Create Animation Transitions in Unity (Intro to Animation 2)",
                                "Character Setup and Animation"],
    ("marketing", "Campaign Management"): ["Measure and Optimize Social Media Marketing Campaigns", "Create a Google Ads Search Campaign",
                                           "Google Ads for Beginners"],
    ("chemistry", "Laboratory Research"): ["Introduction to Molecular Spectroscopy"],
}

# توحيد الأسماء بعد الربط: المهارة نفسها باسم واحد، والمهارتان المختلفتان باسمين
RENAMES = {
    ("computer_networks", "أمان الشبكات"): "أمن الشبكات", ("digital_storytelling", "كتابة النصوص"): "كتابة السيناريو",
    ("film_tv", "إعداد السيناريو"): "كتابة السيناريو", ("visual_arts", "التصوير"): "تقنيات التصوير",
    ("vr_ar", "تصميم التجارب"): "تصميم التجربة التفاعلية",
    ("digital_storytelling", "التصوير"): "تقنيات التصوير=Photography",  # دوراته في ملف الدراسة عن التصوير لا الإخراج
}


def rename_skills(paths: pd.DataFrame, linked: pd.DataFrame) -> tuple:
    def renamed(key: str, pair: str) -> str:
        skill, english = pair.split("=")
        new = RENAMES.get((key, skill), skill)
        return new if "=" in new else f"{new}={english}"

    skills = [";".join(renamed(p.path_id, pair) for pair in p.skills.split(";")) for p in paths.itertuples()]
    return (paths.assign(skills=skills),
            linked.assign(skill=[RENAMES.get((r.path_id, r.skill), r.skill).split("=")[0] for r in linked.itertuples()]))


def _as_bytes(text: str, encoding: str) -> bytes:
    """cp1252 يترك خمس خانات بلا حرف، فتبقى في النص بقيمتها الأصلية."""
    return b"".join(bytes([ord(c)]) if 0x80 <= ord(c) < 0xA0 else c.encode(encoding) for c in text)


def fix_text(text: str) -> str:
    """'cÃ³mo' -> 'cómo': نص UTF-8 قُرئ خطأ بترميز ويندوز أو DOS."""
    text = " ".join(str(text).split(" "))
    if ARABIC.search(text) or text.isascii():
        return " ".join(text.split())
    for encoding in ("cp1252", "cp437"):
        try:
            fixed = _as_bytes(text, encoding).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
        if len(fixed) < len(text):
            return " ".join(fixed.split())
    return " ".join(text.split())


def split_skills(path_id: str, value: str) -> list:
    if path_id in SKILL_FIXES:
        return [tuple(p.split("=")) for p in SKILL_FIXES[path_id].split(";")]
    parts = [p.strip(" .") for p in re.split(r"[,،]|(?<=[\u0600-\u06ff]) (?=[A-Z])", value)]
    arabic = [p for p in parts if p and ARABIC.search(p)]
    english = [p for p in parts if p and not ARABIC.search(p)]
    if len(arabic) != len(english):
        raise ValueError(f"مهارات {path_id} غير متقابلة: {len(arabic)} عربية و{len(english)} إنجليزية. أضفها إلى SKILL_FIXES.")
    pairs = dict(zip(arabic, english))
    return list(pairs.items())


def clean_paths(raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for r in raw.dropna(subset=["path_id"]).itertuples():
        key = r.path_id.strip().replace(" ", "_")
        name, _, english = r.industry.partition(" - ")
        rows.append({"path_id": key, "name": name.strip(), "name_en": english.strip(), "difficulty": int(r.difficulty),
                     "skills": ";".join(f"{a}={e}" for a, e in split_skills(key, r.skills))})
    return pd.DataFrame(rows)


def clean_courses(raw: pd.DataFrame) -> pd.DataFrame:
    """رابط واحد لكل دورة. نفضّل الاسم المكتوب بحروف كبيرة لأن النسخ الصغيرة مشتقة آليًا من الرابط."""
    out = pd.DataFrame({"course_name": raw["course_name"].map(fix_text), "course_url": raw["course_url"].str.strip().str.rstrip("/")})
    good = out["course_url"].str.match(r"https://www\.(coursera|edx|udacity|udemy)\.[a-z]+/[a-z-]+/[\w%]") & \
        ~out["course_name"].str.contains(r"#NAME\?|\ufffd|[ÃÂ╨╤σΓ]|â€") & out["course_name"].str.len().gt(2)
    out = out[good]
    out = out.assign(lower=out["course_name"].eq(out["course_name"].str.lower()), order=range(len(out)))
    out = out.sort_values(["lower", "order"]).drop_duplicates("course_url").sort_values(["lower", "order"])
    return out[["course_name", "course_url"]].reset_index(drop=True)


def _tokens(text: str) -> list:
    return [t[:-1] if len(t) > 3 and t.endswith("s") and not t.endswith("ss") else t
            for t in re.findall(r"[a-z0-9+#]+", text.lower())]


# كلمات تكشف أن التطابق لفظي لا موضوعي (film: خلايا شمسية، stage: شركات ناشئة، conservation: حيوانات ...)
OFF_TOPIC = set("""solar silicon blood morphology thin linux azure aws gcp googlecloud google bash startup startups cell cells primate
chimpanzee ecology enterprise wildlife kumu javascript jquery classification cancer alarm incident detection c++ vlsi vertex nft nfts
sbmnl silla russian piano stages financial projections post reflection inheritance aggregation english composition: medical water
dataproc bigquery kubernetes sap oracle salesforce ibm dell cisco emerging streaming xd shiny flexdashboard storybird
capstone appengine cryogenic protein polymer battery machine deep neural tensorflow""".split())
FOREIGN = re.compile(r"[^\x00-\x7f\u0600-\u06ff’‘“”–—&]|\b(?:de|para|una|la|el|los|del|en|con|der|die|und|les|des|du|et|il|di|e|o|da|do|em)\b", re.I)
# عناوين رُفضت في المراجعة اليدوية للمسارات الإبداعية
REJECTED = ("opioid", "beer quality", "leds semiconductor", "design-led strategy", "grant writing", "freedom rides", "narrative economics",
            "postharvest", "newborn", "psychodiagnostics", "marine ecosystem", "selenium", "integrating scripts", "internet of things",
            "bim: from", "travel booking", "twitter linkedin", "annual campaigns", "teaching character", "psychology: character", "moses",
            "influencing:", "graphic design fr", "graphic design ru", "resilient teaching", "trading algorithms", "approximation",
            "academic writing", "life scientists", "part consolidation", "weight reduction", "travel", "video streaming", "3d art and audio",
            "infographics", "hospitality", "personality", "capstone")
# تطابقات لفظية مضللة في المسارات الأخرى
MISLEADING = {
    "civil_eng": ("software", "azure", "enterprise", "python", "data structure", "tcpdump", "seo"), "electrical_eng": ("ibm", "linux", "music", "robotic process", "bash", "software", "scholarly", "business", "imagery", "cybersecurity", "scikit", "plastic"),
    "computer_networks": ("neural", "business english", "quantum", "system validation", "marketing", "biology", "peer", "angular", "azure"), "biology": ("pycaret", "statistical molecular"),
    "physics": ("cybersecurity", "game theory", "cryptography", "boot camp", "scikit"), "medical_sciences": ("macroeconomic", "electric vehicle", "cannabis"),
    "mechanical_eng": ("public speaking", "supply chain", "oral health"), "chemical_eng": ("clinical", "robotic process", "business analysis", "women in"),
    "education": ("clinical", "accounting"), "economics": ("compilation",), "psychology": ("engineering approach", "investing", "finance"), "business_admin": ("java",),
    "sociology": ("synbio", "devops"), "law": ("forecasting",), "computer_science": ("trading",),
}


def find_courses(names: list, phrases: list) -> list:
    """أرقام الدورات التي يحتوي اسمها على عبارة كاملة. العبارة الأولى أولًا، ثم الاسم الأصلي، ثم الأقصر."""
    found = []
    for wanted in phrases:
        words = _tokens(wanted)
        size = len(words)
        hits = [(lower, len(name), i) for i, (name, lower) in enumerate(names)
                if any(name[k:k + size] == words for k in range(len(name) - size + 1))]
        found += [i for *_, i in sorted(hits) if i not in found]
    return found


def link_courses(paths: pd.DataFrame, courses: pd.DataFrame) -> pd.DataFrame:
    """دورات كل مهارة. إن لم توجد دورة مناسبة نترك المهارة بلا دورة، وتعرض المنصة رابط بحث بدلًا منها."""
    usable = courses[~courses["course_name"].str.contains(FOREIGN)].reset_index(drop=True)
    names = [(_tokens(n), n == n.lower()) for n in usable["course_name"]]
    off = {t for w in OFF_TOPIC for t in _tokens(w)}
    rows, creative = [], set(CREATIVE)
    for path in paths.itertuples():
        used = set()
        for pair in path.skills.split(";"):
            skill, english = pair.split("=")
            picked = CURATED.get((path.path_id, english)) or SEARCH_AS.get(english, [english])
            kept = 0
            for i in find_courses(names, picked):
                title = usable["course_name"][i].lower()
                if kept == PER_SKILL:
                    break
                if title in used or (path.path_id in creative and
                                       (off & set(names[i][0]) or any(r in title for r in REJECTED))) or \
                        any(r in title for r in MISLEADING.get(path.path_id, ())):
                    continue
                used.add(title)
                kept += 1
                rows.append({"path_id": path.path_id, "skill": skill, "course_name": usable["course_name"][i],
                             "course_url": usable["course_url"][i]})
            if not kept:
                for i in usable.index[usable["course_name"].isin(HAND.get((path.path_id, english), []))]:
                    rows.append({"path_id": path.path_id, "skill": skill, "course_name": usable["course_name"][i],
                                 "course_url": usable["course_url"][i]})
    return pd.DataFrame(rows)


# خطأ معروف في التوثيق: كتاب Alchemy لمؤلف واحد
_DOUBTFUL = ("Sutherland, R., & Gosling",)


def clean_resources(raw: pd.DataFrame) -> pd.DataFrame:
    """status=needs_review لا يظهر للزوار حتى يؤكده الباحث (غيّرها إلى ok في الملف)."""
    text = raw["resource"].fillna(raw.iloc[:, 2] if raw.shape[1] > 2 else "")  # صفّان انزاحا عمودًا
    out = pd.DataFrame({"path_id": raw["path_id"].str.strip().str.replace(" ", "_"),
                        "resource": text.astype(str).str.replace("\u200f", "").str.replace('""', "").str.strip()})
    out = out[out["resource"] != ""].drop_duplicates()
    review = out["resource"].str.contains(ARABIC) | out["resource"].str.startswith(_DOUBTFUL)
    return out.assign(status=review.map({True: "needs_review", False: "ok"}))


def main(folder: str, out: Path = config.RESEARCH_DIR) -> dict:
    def read(name):
        matches = sorted(Path(folder).glob(f"*{name}.csv*"))
        if not matches:
            raise FileNotFoundError(f"لا يوجد ملف {name}.csv في {folder}")
        return pd.read_csv(matches[-1], encoding="utf-8-sig")

    out.mkdir(parents=True, exist_ok=True)
    paths, courses = clean_paths(read("learning_paths")), clean_courses(read("courses"))
    linked, resources = link_courses(paths, courses), clean_resources(read("resources"))
    paths, linked = rename_skills(paths, linked)
    for name, frame in (("paths_clean", paths), ("courses_clean", courses), ("path_courses", linked), ("resources_clean", resources)):
        frame.to_csv(out / f"{name}.csv", index=False)
    return {"paths": len(paths), "courses": len(courses), "linked": len(linked), "resources": len(resources),
            "needs_review": int((resources["status"] == "needs_review").sum())}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(main(sys.argv[1]))
