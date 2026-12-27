"""فحص فجوة المناهج مقابل مهارات المستقبل، مع تقرير A4."""
from datetime import date
from html import escape

import config
from engine.catalog import FACULTIES, FUTURE_SKILLS, OBSOLETE_TERMS
from engine.common import contains_term, match_key


def priority_label(momentum: float) -> str:
    return "عالية" if momentum >= 65 else "متوسطة" if momentum >= 45 else "عادية"


def analyze(text: str, faculty: str, momentum: dict) -> dict:
    if faculty not in FACULTIES:
        raise ValueError(f"كلية غير معروفة: {faculty}")
    if not text or not text.strip():
        raise ValueError("أدخل توصيف المقرر أولًا")
    haystack = match_key(text)
    covered, missing = [], []
    for skill in FUTURE_SKILLS:
        if faculty not in skill["faculties"]:
            continue
        score = momentum.get(skill["domain"], 0.0)
        item = {"المهارة": skill["name"], "مؤشر الزخم": score, "الأولوية": priority_label(score)}
        (covered if any(contains_term(haystack, k) for k in skill["keywords"]) else missing).append(item)
    missing.sort(key=lambda i: -i["مؤشر الزخم"])
    total = len(covered) + len(missing)
    obsolete = [{"المصطلح": term, "المقترح": advice} for term, advice in OBSOLETE_TERMS.items()
                if contains_term(haystack, term)]
    recommendations = [
        f"إضافة وحدة تعليمية عن «{m['المهارة']}» بمخرج تعلم قابل للقياس وتقييم تطبيقي." for m in missing[:5]
    ] + [f"مراجعة «{o['المصطلح']}»: {o['المقترح']}." for o in obsolete]
    recommendations.append("عرض التعديلات على مجلس القسم ووحدة ضمان الجودة وربطها بمصفوفة مخرجات البرنامج.")
    return {"faculty": FACULTIES[faculty], "coverage": round(100 * len(covered) / total, 1) if total else 0.0,
            "covered": covered, "missing": missing, "obsolete": obsolete, "recommendations": recommendations}


def html_document(title: str, body: str, note: str = "", mode: str = "demo") -> str:
    """صفحة A4 عربية للطباعة (Ctrl+P ثم حفظ PDF)."""
    if mode == "esco":
        esco = f'<p dir="ltr">{escape(config.ESCO_ATTRIBUTION)}</p><p>{escape(config.ESCO_MODIFIED_NOTICE)}</p>'
    else:
        esco = f"<p>{escape(config.ESCO_DEMO_FOOTER)}</p>"
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>{escape(title)}</title>
<style>@page{{size:A4;margin:16mm}} body{{font-family:Cairo,Tahoma,sans-serif;color:{config.COLORS['navy']};max-width:780px;margin:auto}}
h1,h2{{color:{config.COLORS['navy']};border-bottom:2px solid {config.COLORS['teal']}}} table{{width:100%;border-collapse:collapse}}
td,th{{border:1px solid #cbd5e1;padding:5px;text-align:right}} tr{{break-inside:avoid}} footer{{margin-top:24px;font-size:11px;color:#475569}}</style></head>
<body><h1>{escape(config.BRAND_NAME)} | {escape(title)}</h1><p>{escape(config.INSTITUTION)} — {date.today().isoformat()}</p>
{body}<footer><p>{escape(note)}</p><p>{escape(config.FORECAST_NOTICE)}</p>
{esco}</footer></body></html>"""


def _table(rows: list) -> str:
    if not rows:
        return "<p>لا يوجد.</p>"
    head = "".join(f"<th>{escape(str(k))}</th>" for k in rows[0])
    body = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in r.values()) + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def report_html(result: dict, course_name: str, note: str = "", mode: str = "demo") -> str:
    recommendations = "".join(f"<li>{escape(r)}</li>" for r in result["recommendations"])
    body = (f"<p><b>المقرر:</b> {escape(course_name or 'غير مسمى')} — <b>الكلية:</b> {escape(result['faculty'])}</p>"
            f"<h2>نسبة التغطية: {result['coverage']}%</h2>"
            f"<h2>المهارات المغطاة</h2>{_table(result['covered'])}"
            f"<h2>المهارات الناقصة حسب الأولوية</h2>{_table(result['missing'])}"
            f"<h2>المحتويات المتقادمة</h2>{_table(result['obsolete'])}"
            f"<h2>التوصيات</h2><ol>{recommendations}</ol>")
    return html_document("تقرير مواءمة المقرر", body, note, mode)
