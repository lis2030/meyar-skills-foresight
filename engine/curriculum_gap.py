"""فحص فجوة المناهج مقابل مهارات المستقبل، مع تقرير A4."""
from datetime import date
from html import escape

import config
from engine import isced
from engine.catalog import FUTURE_SKILLS, OBSOLETE_TERMS
from engine.common import contains_term, match_key


UNRATED = "غير مقيسة"


def priority_label(momentum: float | None) -> str:
    if momentum is None:  # لا بيانات للمجال في الكاش الحالي؛ لا نفترض صفرًا
        return UNRATED
    return "عالية" if momentum >= 65 else "متوسطة" if momentum >= 45 else "عادية"


def analyze(text: str, field: str, momentum: dict, demand: dict | None = None) -> dict:
    """field: رمز ISCED-F واسع أو ضيق أو تفصيلي (ورموز كليات الإصدار الأول مقبولة)."""
    # demand: مهارة -> وظائف صاعدة تحتاجها. عند تمريره تُرتب الأولوية بالأدلة المنشورة بدل مؤشر الزخم
    field = isced.resolve(field)
    if not text or not text.strip():
        raise ValueError("أدخل توصيف المقرر أولًا")
    haystack = match_key(text)
    covered, missing = [], []
    for skill in FUTURE_SKILLS:
        if not isced.matches(skill["fields"], field):
            continue
        score = momentum.get(skill["domain"])
        item = {"المهارة": skill["name"], "النوع": "أفقية" if isced.is_transversal(skill["fields"]) else "تخصصية",
                "مؤشر الزخم": score, "الأولوية": priority_label(score)}
        if demand is not None:
            wanted = demand.get(skill["name"], [])
            item = {"المهارة": skill["name"], "النوع": item["النوع"], "مطلوبة في": "، ".join(wanted) or "—",
                    "الأولوية": "عالية" if len(wanted) >= 2 else "متوسطة" if wanted else "عادية", "_rank": len(wanted)}
        (covered if any(contains_term(haystack, k) for k in skill["keywords"]) else missing).append(item)
    rank = lambda i: i["_rank"] if demand is not None else -1 if i["مؤشر الزخم"] is None else i["مؤشر الزخم"]
    missing.sort(key=rank, reverse=True)
    for item in covered + missing:
        item.pop("_rank", None)
    total = len(covered) + len(missing)
    obsolete = [{"المصطلح": term, "المقترح": advice} for term, advice in OBSOLETE_TERMS.items()
                if contains_term(haystack, term)]
    # المهارات التخصصية أولًا حتى لا تطغى المهارات الأفقية المشتركة على هوية التخصص
    first = [m for m in missing if m["النوع"] == "تخصصية"][:3]
    chosen = first + [m for m in missing if m not in first][:5 - len(first)]
    recommendations = [
        f"إضافة وحدة تعليمية عن «{m['المهارة']}» بمخرج تعلم قابل للقياس وتقييم تطبيقي." for m in chosen
    ] + [f"مراجعة «{o['المصطلح']}»: {o['المقترح']}." for o in obsolete]
    recommendations.append("عرض التعديلات على مجلس القسم ووحدة ضمان الجودة وربطها بمصفوفة مخرجات البرنامج.")


    def share(kind):
        done, gap = (sum(i["النوع"] == kind for i in group) for group in (covered, missing))
        return done, done + gap

    return {"field": field, "field_label": isced.path_label(field),
            "coverage": round(100 * len(covered) / total, 1) if total else 0.0,
            "specialised": share("تخصصية"), "transversal": share("أفقية"),
            "covered": covered, "missing": missing, "obsolete": obsolete, "recommendations": recommendations}


def html_document(title: str, body: str, note: str = "", mode: str = "demo", institution: str = "") -> str:
    """صفحة A4 عربية للطباعة (Ctrl+P ثم حفظ PDF)."""
    notice = config.FORECAST_NOTICE
    if mode == "evidence":  # صفحات لا تستخدم المكنز ولا بيانات النشر الاسترشادية
        esco, notice = "", config.EVIDENCE_NOTICE
    elif mode == "esco":
        esco = f'<p dir="ltr">{escape(config.ESCO_ATTRIBUTION)}</p><p>{escape(config.ESCO_MODIFIED_NOTICE)}</p>'
    else:
        esco = f"<p>{escape(config.ESCO_DEMO_FOOTER)}</p>"
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>{escape(title)}</title>
<style>@page{{size:A4;margin:16mm}} body{{font-family:Cairo,Tahoma,sans-serif;color:{config.COLORS['navy']};max-width:780px;margin:auto}}
h1,h2{{color:{config.COLORS['navy']};border-bottom:2px solid {config.COLORS['teal']}}} table{{width:100%;border-collapse:collapse}}
td,th{{border:1px solid #cbd5e1;padding:5px;text-align:right}} tr{{break-inside:avoid}} footer{{margin-top:24px;font-size:11px;color:#475569}}</style></head>
<body><h1>{escape(config.BRAND_NAME)} | {escape(title)}</h1><p>{escape(institution.strip() or config.INSTITUTION)} — {date.today().isoformat()}</p>
{body}<footer><p>{escape(note)}</p><p>{escape(config.ISCED_NOTICE)}</p><p>{escape(notice)}</p>
{esco}</footer></body></html>"""


def table_html(rows: list) -> str:
    if not rows:
        return "<p>لا يوجد.</p>"
    head = "".join(f"<th>{escape(str(k))}</th>" for k in rows[0])
    body = "".join("<tr>" + "".join(f"<td>{escape('—' if v is None else str(v))}</td>" for v in r.values()) + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def report_html(result: dict, course_name: str, note: str = "", mode: str = "demo",
                institution: str = "") -> str:
    recommendations = "".join(f"<li>{escape(r)}</li>" for r in result["recommendations"])
    body = (f"<p><b>المقرر:</b> {escape(course_name or 'غير مسمى')} — <b>المجال (ISCED-F 2013):</b> "
            f"{escape(result['field_label'])}</p>"
            f"<h2>نسبة التغطية: {result['coverage']}%</h2>"
            f"<p>المهارات التخصصية: {result['specialised'][0]} من {result['specialised'][1]}، "
            f"والمهارات الأفقية: {result['transversal'][0]} من {result['transversal'][1]}.</p>"
            f"<h2>المهارات المغطاة</h2>{table_html(result['covered'])}"
            f"<h2>المهارات الناقصة حسب الأولوية</h2>{table_html(result['missing'])}"
            f"<h2>المحتويات المتقادمة</h2>{table_html(result['obsolete'])}"
            f"<h2>التوصيات</h2><ol>{recommendations}</ol>")
    return html_document("تقرير مواءمة المقرر", body, note, mode, institution)
