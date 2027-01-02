"""الملف المهني: يحمله الطالب بنفسه ككود نصي، فلا حساب ولا بيانات محفوظة على الخادم."""
import base64
import binascii
import json
import zlib

from engine.store import safe_link

# مؤشرات الاستعداد المهني كما لخصها مشروع OECD Career Readiness: استكشف، وجرّب، وفكّر
SOURCE = ("منظمة التعاون الاقتصادي والتنمية", "Indicators of teenage career readiness",
          "https://www.oecd.org/en/publications/indicators-of-teenage-career-readiness_cec854f8-en.html", "بيانات تتبعية من عدة دول")
GROUPS = {"explore": "استكشف", "experience": "جرّب", "think": "فكّر"}
STEPS = {
    "talk": ("explore", "تحدثت عن مستقبلي المهني مع معلم أو قريب أو مرشد", "احجز نصف ساعة هذا الأسبوع مع شخص تثق في رأيه."),
    "people": ("explore", "سمعت من شخص يعمل في المجال (لقاء أو ملتقى توظيف)", "اسأل شخصًا يعمل في المجال بالأسئلة الجاهزة أسفل الصفحة."),
    "visit": ("explore", "زرت مكان عمل أو رافقت شخصًا في يوم عمله", "اطلب من قريب أو جهة قريبة منك زيارة ليوم واحد."),
    "apply": ("explore", "كتبت سيرة ذاتية وتدربت على مقابلة", "اكتب سيرة من صفحة واحدة، ودع صديقًا يسألك 5 أسئلة."),
    "course": ("explore", "أنهيت برنامجًا أو دورة قصيرة مرتبطة بمهنة", "ابدأ أول دورة في صفحة «طريقي»."),
    "job": ("experience", "عملت بجانب الدراسة أو في الإجازة", "ابحث عن عمل صيفي أو تدريب، ولو لأسبوعين."),
    "volunteer": ("experience", "تطوعت في نشاط أو مبادرة", "تطوع في نشاط بجامعتك أو جمعية قريبة، ولو ليومين."),
    "certain": ("think", "أستطيع تسمية مهنة أريدها", "قارن بين كليتين في «اختر طريقك»، ثم أجب عن «هل تناسبك؟» في صفحة مهنتين."),
    "ambition": ("think", "أطمح إلى مهنة تحتاج مهارة أو دراسة متخصصة", "افتح «وظائف 2030» واختر وظيفة مطلوبة أكثر."),
    "align": ("think", "أعرف ما أحتاجه من دراسة ومهارات لهذه المهنة", "ابنِ خطتك في صفحة «طريقي»."),
    "value": ("think", "أرى كيف تفيدني دراستي الحالية في عملي", "اختر مادة تدرسها الآن، واكتب 3 استخدامات لها في العمل."),
}
QUESTIONS = ["كيف كان يوم عملك أمس من أوله إلى آخره؟", "ما أكثر جزء تحبه، وما أكثر جزء يتعبك؟", "ما المهارة التي تمنيت أن تتعلمها قبل التخرج؟",
             "كيف حصلت على أول فرصة؟", "كيف غيّر الذكاء الاصطناعي عملك في آخر سنة؟", "ما الخطأ الذي يقع فيه المبتدئون؟",
             "لو بدأت اليوم، ماذا تفعل في أول 6 أشهر؟", "هل يمكنني أن أرافقك يومًا أو أرى نموذجًا من عملك؟"]
PREFIX = "NAWA1."
_MAX_CODE, _MAX_TEXT, _MAX_ITEMS = 12_000, 60_000, 60


EXTRA = ("name_en", "goal_en", "study", "study_en", "contact")  # لكشف المهارات، وكلها اختيارية
PROOF_KINDS = ("project", "course", "work", "volunteer", "certificate")


def empty() -> dict:
    return {"name": "", "goal": "", "skills": [], "done": [], "proofs": [], "trials": {}, "levels": {}, "english": {}, **dict.fromkeys(EXTRA, "")}


def clean(data) -> dict:
    """يقبل الحقول المعروفة بأنواعها وأطوالها فقط، فالكود يأتي من المستخدم ولا نثق فيه."""
    if not isinstance(data, dict):
        raise ValueError("كود غير صالح")
    text = lambda v, n: " ".join(v.split())[:n] if isinstance(v, str) else ""
    many = lambda v: v[:_MAX_ITEMS] if isinstance(v, list) else []
    unique = lambda items: list(dict.fromkeys(i for i in items if i))
    trials = data.get("trials") if isinstance(data.get("trials"), dict) else {}
    skills = unique(text(s, 80) for s in many(data.get("skills")))
    table = lambda key: data.get(key) if isinstance(data.get(key), dict) else {}
    return {"name": text(data.get("name"), 80), "goal": text(data.get("goal"), 80), "skills": skills, **{k: text(data.get(k), 100) for k in EXTRA},
            "levels": {s: table("levels")[s] for s in skills if type(table("levels").get(s)) is int and 1 <= table("levels")[s] <= 3},
            "english": {s: text(table("english")[s], 80) for s in skills if text(table("english").get(s), 80)},
            "done": [k for k in STEPS if k in many(data.get("done"))],
            "proofs": [{"title": text(p.get("title"), 120), "link": safe_link(p.get("link")), "title_en": text(p.get("title_en"), 120), "kind": p["kind"] if p.get("kind") in PROOF_KINDS else "",
                        "skills": unique(text(s, 80) for s in many(p.get("skills")))[:10]}
                       for p in many(data.get("proofs")) if isinstance(p, dict) and text(p.get("title"), 120)],
            "trials": {text(k, 20): v for k, v in list(trials.items())[:_MAX_ITEMS]
                       if isinstance(k, str) and type(v) is int and 0 <= v <= 2}}


def pack(data: dict) -> str:
    raw = json.dumps(clean(data), ensure_ascii=False, separators=(",", ":")).encode()
    return PREFIX + base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode()


def unpack(code: str) -> dict:
    code = "".join(str(code or "").split())
    if not code.startswith(PREFIX) or len(code) > _MAX_CODE:
        raise ValueError("هذا ليس كود ملف مهني من نواة.")
    try:
        reader = zlib.decompressobj()
        raw = reader.decompress(base64.b64decode(code[len(PREFIX):], altchars=b"-_", validate=True), _MAX_TEXT)
        if not reader.eof:
            raise ValueError
        return clean(json.loads(raw))
    except (ValueError, zlib.error, binascii.Error, RecursionError):
        raise ValueError("الكود ناقص أو تالف. انسخه كاملًا.") from None


def readiness(data: dict) -> dict:
    """المجموعة -> (ما تم، الإجمالي)."""
    return {g: (sum(STEPS[k][0] == g for k in data["done"]), sum(s[0] == g for s in STEPS.values())) for g in GROUPS}


def next_steps(data: dict, limit: int = 3) -> list:
    """خطوة من كل مجموعة ناقصة، والأقل اكتمالًا أولًا."""
    score = readiness(data)
    todo = [k for k in STEPS if k not in data["done"]]
    order = sorted(GROUPS, key=lambda g: score[g][0] / score[g][1])
    first = [next((k for k in todo if STEPS[k][0] == g), None) for g in order]
    picked = [k for k in first if k]
    return (picked + [k for k in todo if k not in picked])[:limit]
