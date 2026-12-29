"""فحص فجوة المناهج مقابل مهارات المستقبل، مع تقرير A4."""
import re
from base64 import b64encode
from datetime import date
from functools import lru_cache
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
    body = re.sub(r"(\d)–(\d)", "\\1\u2060–\u2060\\2", body)  # لا ينكسر مدى مثل 10–12 على سطرين
    navy, teal = config.COLORS["navy"], config.COLORS["teal"]
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{escape(title)}</title><style>{_fonts()}
@page {{ size:A4; margin:14mm 15mm 16mm; @bottom-center {{ content:"صفحة " counter(page) " من " counter(pages); font:9pt Cairo,sans-serif; color:#475569; }} }}
* {{ box-sizing:border-box; -webkit-print-color-adjust:exact; print-color-adjust:exact; }}
body {{ font-family:Cairo,Tahoma,Arial,sans-serif; font-size:11pt; line-height:1.65; color:#0B1220; max-width:180mm; margin:auto; padding:0 4mm; }}
.brandbar {{ display:flex; align-items:center; gap:10px; border-bottom:3px solid {teal}; padding:8px 0; }}
.brandbar b {{ font-size:19pt; font-weight:800; color:{navy}; line-height:1.3; }} .brandbar span {{ margin-right:auto; font-weight:600; }}
h1 {{ font-size:19pt; font-weight:800; color:{navy}; margin:12px 0 0; line-height:1.4; }} .for {{ margin:0 0 8px; font-weight:600; color:#334155; }}
h2 {{ font-size:13.5pt; font-weight:800; color:{navy}; border-inline-start:5px solid {teal}; padding-inline-start:9px; margin:13px 0 4px; line-height:1.4; }}
h3 {{ font-size:12pt; margin:10px 0 2px; }} h1,h2,h3 {{ break-after:avoid; }} p {{ margin:4px 0; }} ul,ol {{ margin:4px 0; padding-inline-start:22px; }}
table {{ width:100%; border-collapse:collapse; margin:5px 0; font-size:10.5pt; line-height:1.55; }} th {{ background:#E6F4F1; color:{navy}; font-weight:700; }}
td,th {{ border:1px solid #94A3B8; padding:5px 8px; text-align:right; vertical-align:top; }} tr,li {{ break-inside:avoid; }} thead {{ display:table-header-group; }}
a {{ color:#075985; }} .facts {{ display:grid; grid-template-columns:repeat(4,1fr); gap:8px; margin:8px 0; }}
.facts div {{ border:1px solid #94A3B8; border-radius:8px; padding:6px 10px; font-weight:700; line-height:1.5; }} .facts b {{ display:block; font-size:9.5pt; color:#0F766E; }}
footer {{ margin-top:14px; border-top:1px solid #94A3B8; font-size:9pt; line-height:1.6; color:#334155; break-inside:avoid; }} footer p {{ margin:2px 0; }}
.print {{ position:fixed; bottom:18px; left:18px; background:{navy}; color:#fff; border:0; border-radius:10px; padding:10px 18px; font:700 12pt Cairo,sans-serif; cursor:pointer; }}
@media print {{ .print {{ display:none; }} body {{ padding:0; max-width:none; }} a {{ text-decoration:none; }} }}
@media (max-width:600px) {{ .facts {{ grid-template-columns:repeat(2,1fr); }} }}</style></head>
<body><div class="brandbar"><b>{escape(config.BRAND_NAME)}</b>{escape(config.BRAND_TAGLINE)}<span dir="ltr">{date.today().isoformat()}</span></div>
<h1>{escape(title)}</h1><p class="for">{escape(institution.strip() or config.INSTITUTION)}</p>
{body}<footer>{f"<p>{escape(note)}</p>" if note else ""}<p>{escape(config.ISCED_NOTICE)}</p><p>{escape(notice)}</p>
{esco}</footer><button class="print" onclick="window.print()">اطبع أو احفظ PDF</button></body></html>"""


@lru_cache(maxsize=1)
def _fonts() -> str:
    """خط Cairo داخل الملف نفسه (رخصة OFL)، فيُطبع صحيحًا على جهاز بلا إنترنت."""
    ranges = {"arabic": "U+0600-06FF,U+0750-077F,U+200C-200E,U+2010-2011,U+FB50-FDFF,U+FE70-FEFF", "latin": "U+0000-00FF,U+2000-206F,U+2190-2193"}
    faces = ""
    for name, span in ranges.items():
        file = config.ROOT / "assets" / "fonts" / f"cairo-{name}-wght-normal.woff2"
        if file.exists():
            data = b64encode(file.read_bytes()).decode()
            faces += f"@font-face{{font-family:Cairo;font-weight:200 1000;src:url(data:font/woff2;base64,{data}) format('woff2');unicode-range:{span}}}"
    return faces


def table_html(rows: list) -> str:
    if not rows:
        return "<p>لا يوجد.</p>"
    head = "".join(f"<th>{escape(str(k))}</th>" for k in rows[0])
    body = "".join("<tr>" + "".join(f"<td>{escape('—' if v is None else str(v))}</td>" for v in r.values()) + "</tr>" for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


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
