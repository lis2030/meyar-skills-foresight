"""كشف المهارات للسيرة الذاتية: صفحة بالعربية وصفحة بالإنجليزية، كما صرّح بها صاحبها، ومعها دليله.

الإنجليزية من أسماء ESCO أو مسارات نواة، أو مما كتبه الطالب. لا نخترع ترجمة: المهارة بلا اسم إنجليزي تظهر بالعربية ونطلبها منه.
"""
from datetime import date
from functools import lru_cache
from html import escape

from engine import atlas, brand, hybrid, passport, paths
from engine.common import isolate_numbers, normalize_ar

KINDS = {"project": ("مشروع", "Project"), "course": ("دورة", "Course"), "work": ("خبرة عمل أو تدريب", "Work or internship"),
         "volunteer": ("تطوع", "Volunteering"), "certificate": ("شهادة", "Certificate")}
LEVELS = {1: ("أساسي", "Basic"), 2: ("متوسط", "Intermediate"), 3: ("متقدم", "Advanced")}
DECLARED = ("البيانات في هذا الكشف مُصرّح بها من صاحبها، ولم تتحقق منها نواة. الأدلة والروابط مقدمة منه للمراجعة.",
            "All information on this sheet is self-declared by its holder and has not been verified by Nawa. Evidence and links are provided by the holder for review.")
DONE_EN = {"job": "Worked alongside study or during holidays", "volunteer": "Volunteered in an activity or initiative",
           "course": "Completed a short course or programme related to a career", "visit": "Visited a workplace or shadowed a professional"}
_TEXT = {  # (العربية، الإنجليزية)
    "title": ("كشف المهارات", "Skills Sheet"), "goal": ("المهنة المستهدفة", "Target occupation"), "study": ("الدراسة", "Education"), "contact": ("التواصل", "Contact"),
    "proved": ("مهارات لها دليل", "Skills with evidence"), "other": ("مهارات أخرى", "Other skills"), "skill": ("المهارة", "Skill"), "level": ("المستوى كما أراه", "Self-assessed level"),
    "proof": ("الدليل", "Evidence"), "more": ("أعمال أخرى", "Other work"), "done": ("خبرات", "Experience"), "date": ("تاريخ الإصدار", "Issued"),
    "made": ("أُعد على منصة نواة", "Prepared on Nawa"), "open": ("افتح", "Open"),
}


@lru_cache(maxsize=1)
def _english() -> dict:
    """الاسم العربي -> الإنجليزي. أسماء مسارات نواة تسبق ESCO لأنها التي يختار منها الطالب."""
    out = {normalize_ar(s["ar"]): s["en"] for s in atlas.skills() if s["ar"] and s["en"]}
    return out | {normalize_ar(ar): en for p in paths.PATHS.values() for ar, en in p["en"].items() if en}


def english(skill: str, own: dict | None = None) -> str:
    """ما كتبه الطالب أولًا، ثم الاسم المعروف. المهارة المكتوبة بالإنجليزية تبقى كما هي. نص فارغ إن لم نعرف."""
    said = (own or {}).get(skill, "")
    if said:
        return said
    if skill.isascii():
        return skill
    found = _english().get(normalize_ar(skill), "")
    return found[:1].upper() + found[1:]


def _short(link: str) -> str:
    text = link.split("://", 1)[-1].rstrip("/")
    return text if len(text) <= 52 else text[:51] + "…"


def goal_english(goal: str) -> str:
    if not goal or goal.isascii():
        return goal
    key = atlas._key(goal)
    found = next((r["en"] for r in hybrid.catalog() if atlas._key(r["name"]) == key), "") or next((j["en"] for j in atlas.search(goal, 3) if atlas._key(j["ar"]) == key), "")
    return found[:1].upper() + found[1:]


def missing_english(data: dict) -> list:
    return [s for s in data["skills"] if not english(s, data["english"])]


def _sheet(data: dict, lang: int) -> str:
    t = lambda key: _TEXT[key][lang]
    name = lambda skill: escape((english(skill, data["english"]) or skill) if lang else skill)
    wide = lambda text: f'<bdi dir="auto">{text}</bdi>'
    holder = (data["name_en"] or data["name"]) if lang else (data["name"] or data["name_en"])
    goal = (data["goal_en"] or goal_english(data["goal"]) or data["goal"]) if lang else data["goal"]
    study = (data["study_en"] or data["study"]) if lang else data["study"]

    def proof(item: dict) -> str:
        label = f'{KINDS[item["kind"]][lang]}: ' if item["kind"] else ""
        link = f' <a href="{escape(item["link"])}">{t("open")}</a><small dir="ltr">{escape(_short(item["link"]))}</small>' if item["link"] else ""
        return f'<div>{label}{wide(escape((lang and item["title_en"]) or item["title"]))}{link}</div>'

    linked = {s: [p for p in data["proofs"] if s in p["skills"]] for s in data["skills"]}
    level = lambda s: LEVELS[data["levels"][s]][lang] if s in data["levels"] else "—"
    proved, other = [s for s in data["skills"] if linked[s]], [s for s in data["skills"] if not linked[s]]
    loose = [p for p in data["proofs"] if not any(s in data["skills"] for s in p["skills"])]
    done = [(passport.STEPS[k][1], DONE_EN[k])[lang] for k in DONE_EN if k in data["done"]]
    facts = [(t("goal"), goal), (t("study"), study), (t("contact"), data["contact"])]
    body = "".join(f"<div><b>{label}</b>{wide(escape(value))}</div>" for label, value in facts if value)
    table = (f'<h2>{t("proved")}</h2><table><thead><tr><th>{t("skill")}</th><th>{t("level")}</th><th>{t("proof")}</th></tr></thead><tbody>'
             + "".join(f'<tr><td><b>{wide(name(s))}</b></td><td>{level(s)}</td><td>{"".join(map(proof, linked[s]))}</td></tr>' for s in proved) + "</tbody></table>") if proved else ""
    chips = (f'<h2>{t("other") if proved else _TEXT["title"][lang]}</h2><div class="chips">'
             + "".join(f'<span>{wide(name(s))}{f"<i>{level(s)}</i>" if s in data["levels"] else ""}</span>' for s in other) + "</div>") if other else ""
    more = f'<h2>{t("more")}</h2>{"".join(map(proof, loose))}' if loose else ""
    did = f'<h2>{t("done")}</h2><ul>{"".join(f"<li>{d}</li>" for d in done)}</ul>' if done else ""
    page = (f'<section lang="{("ar", "en")[lang]}" dir="{("rtl", "ltr")[lang]}"><header><div><small>{t("title")}</small><h1>{wide(escape(holder)) if holder else "&nbsp;"}</h1></div></header>'
            f'<div class="facts">{body}</div>{table}{chips}{more}{did}'
            f'<footer><p class="declared">{DECLARED[lang]}</p><p>{brand.lockup()}<span>{t("made")}</span><span dir="ltr">{date.today().isoformat()}</span></p></footer></section>')
    return page if lang else isolate_numbers(page)


def html(data: dict, langs: tuple = (0, 1)) -> str:
    from engine.curriculum_gap import _fonts

    data = passport.clean(data)
    return f"""<!doctype html><html lang="ar"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{escape(data["name"] or data["name_en"] or "Skills Sheet")}</title><style>{_fonts()}
@page {{ size:A4; margin:0; }} * {{ box-sizing:border-box; -webkit-print-color-adjust:exact; print-color-adjust:exact; }}
body {{ margin:0; background:#E8F1EE; font:400 10.5pt/1.6 Cairo,Tahoma,Arial,sans-serif; color:#0C2B2A; }}
section {{ width:210mm; max-width:100%; min-height:296mm; margin:14px auto; background:#fff; display:flex; flex-direction:column; padding-bottom:10mm; break-after:page; }} section:last-of-type {{ break-after:auto; }}
section > :not(header) {{ margin-inline:16mm; }} header {{ background:#063B39; color:#fff; padding:11mm 16mm 8mm; border-bottom:2.2mm solid #F7C548; }} header small {{ color:#F7C548; font-weight:700; font-size:11pt; }} h1 {{ font-size:23pt; font-weight:800; line-height:1.35; margin:0; }}
.facts {{ display:flex; flex-wrap:wrap; gap:2mm 9mm; padding:5mm 0 1mm; }} .facts b {{ display:block; color:#0F766E; font-size:9pt; }} h2 {{ font-size:12.5pt; font-weight:800; margin:5mm 0 2mm; break-after:avoid; }} h2, ul {{ }} ul {{ padding-inline-start:5mm; margin-top:0; }}
table {{ width:calc(100% - 32mm); border-collapse:separate; border-spacing:0 1.3mm; }} th {{ text-align:start; color:#4A6361; font-size:9pt; font-weight:600; padding:0 3mm; }} td {{ background:#F1F7F5; padding:2.2mm 3mm; vertical-align:top; }} tr {{ break-inside:avoid; }}
td:first-child {{ width:32%; border-start-start-radius:3mm; border-end-start-radius:3mm; }} td:nth-child(2) {{ width:20%; }} td:last-child {{ border-start-end-radius:3mm; border-end-end-radius:3mm; }} a {{ color:#0F5F87; font-weight:700; }} td small, section > div small {{ display:block; color:#4A6361; font-size:8pt; text-align:start; overflow-wrap:anywhere; }}
.chips {{ display:flex; flex-wrap:wrap; gap:2mm; }} .chips span {{ background:#DDF3EC; border-radius:99px; padding:1mm 4mm; font-weight:600; }} .chips i {{ font-style:normal; font-weight:400; color:#4A6361; font-size:8.5pt; margin-inline-start:2mm; }}
footer {{ margin-top:auto !important; padding-top:7mm; }} footer p {{ display:flex; align-items:center; gap:4mm; margin:0; color:#4A6361; font-size:8.5pt; }} footer svg {{ height:7mm; width:auto; }} footer p span:last-child {{ margin-inline-start:auto; }} footer .declared {{ display:block; background:#FFF3D6; color:#5B3B00; font-weight:700; font-size:9.5pt; border-radius:3mm; padding:2.5mm 4mm; margin-bottom:3mm; }}
.print {{ position:fixed; bottom:18px; left:18px; background:#063B39; color:#fff; border:0; border-radius:12px; padding:12px 20px; font:700 12pt Cairo,sans-serif; cursor:pointer; }} @media print {{ .print {{ display:none; }} body {{ background:#fff; }} section {{ margin:0; }} }}
@media (max-width:700px) {{ section > :not(header) {{ margin-inline:5mm; }} header {{ padding:8mm 5mm 5mm; }} table {{ width:calc(100% - 10mm); font-size:9pt; }} }}</style></head>
<body>{"".join(_sheet(data, lang) for lang in langs)}<button class="print" onclick="window.print()">اطبع أو احفظ PDF</button></body></html>"""
