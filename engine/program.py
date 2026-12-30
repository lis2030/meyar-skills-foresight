"""فحص برنامج دراسي كامل: كل المقررات في ملف واحد (ميزة المؤسسات المشتركة)."""
from html import escape

import pandas as pd

from engine import curriculum_gap, exposure, isced
from engine.common import normalize_ar
from engine.jobs_sheet import SheetError

MAX_COURSES = 150
NAMES = {"course": ["اسم المقرر", "المقرر", "المادة", "course", "course name", "title"],
         "text": ["التوصيف", "الوصف", "محتوى المقرر", "المحتوى", "description", "content", "syllabus"]}


def guess(frame: pd.DataFrame) -> dict:
    keys = {c: normalize_ar(c) for c in frame.columns}
    return {role: next((c for n in names for c in keys if keys[c] == normalize_ar(n)), None) for role, names in NAMES.items()}


def analyze(frame: pd.DataFrame, field: str, demand: dict) -> dict:
    columns = guess(frame)
    if not all(columns.values()):
        raise SheetError("يلزم عمودان: «اسم المقرر» و«التوصيف».")
    rows = frame[[columns["course"], columns["text"]]].dropna().astype(str)
    rows = rows[rows.iloc[:, 1].str.strip() != ""].head(MAX_COURSES)
    if rows.empty:
        raise SheetError("لا توجد توصيفات في الملف.")
    courses, where, gaps = [], {}, {}
    for name, text in rows.itertuples(index=False):
        result = curriculum_gap.analyze(text, field, {}, demand)
        courses.append({"المقرر": name.strip(), "مهارات مغطاة": len(result["covered"]),
                        "محتوى قديم": "، ".join(o["المصطلح"] for o in result["obsolete"]) or "—"})
        for item in result["covered"]:
            where.setdefault(item["المهارة"], []).append(name.strip())
        for item in result["covered"] + result["missing"]:
            gaps[item["المهارة"]] = item
    missing = sorted((i for n, i in gaps.items() if n not in where),
                     key=lambda i: ["عالية", "متوسطة", "عادية"].index(i["الأولوية"]))
    return {"field_label": isced.path_label(field), "courses": courses, "missing": missing,
            "covered": [{"المهارة": n, "المقررات": "، ".join(w), "مكررة": "نعم" if len(w) > 2 else ""} for n, w in where.items()],
            "coverage": round(100 * len(where) / len(gaps), 1) if gaps else 0.0,
            "old": sum(c["محتوى قديم"] != "—" for c in courses), "total": len(courses)}


TEACH = ["تدريب عملي في موقع العمل، والأداة للأعمال الورقية فقط.", "تدريب عملي، مع مدخل قصير لاستخدام الأداة.",
         "علّم الطلاب إنجاز المهام القابلة للأتمتة بالأداة.", "نصف التقييم على مهام الحكم والتواصل، لا التنفيذ وحده.",
         "قيّم مراجعة عمل الأداة واكتشاف أخطائها، لا إنتاج العمل فقط.", "أعد تصميم البرنامج: تخصص دقيق أو إدارة أو خدمة عملاء."]


def career(code: int) -> dict:
    job = exposure.get(code)
    return {"المهنة": job["ar"], "تأثير الذكاء الاصطناعي": exposure.LEVELS[job["level"]][0], "توصية للتدريس": TEACH[job["level"]]}


def report_html(result: dict, program: str, institution: str, careers=()) -> str:
    table = curriculum_gap.table_html
    urgent = [m["المهارة"] for m in result["missing"] if m["الأولوية"] == "عالية"]
    body = (f"<p><b>البرنامج:</b> {escape(program or 'غير مسمى')} — <b>المجال:</b> {escape(result['field_label'])}</p>"
            f"<h2>الخلاصة</h2><p>تغطي {result['total']} مقررًا نسبة <b>{result['coverage']}%</b> من مهارات المجال. "
            f"مقررات بها محتوى قديم: {result['old']}. مهارات عاجلة ناقصة: {escape('، '.join(urgent) or 'لا يوجد')}.</p>"
            f"<h2>مهارات لا يغطيها أي مقرر</h2>{table(result['missing'])}<h2>المهارات المغطاة وأين</h2>{table(result['covered'])}"
            f"<h2>المقررات</h2>{table(result['courses'])}"
            + (f"<h2>مستقبل مهن الخريجين</h2>{table(list(careers))}<p>{escape(exposure.ATTRIBUTION)} توصيات التدريس من إعداد نواة.</p>" if careers else "")
            + "<h2>إقرار</h2><p>فحص آلي بالكلمات المفتاحية يساعد لجنة البرنامج، "
            "ولا يغني عن مراجعة القسم العلمي.</p>")
    return curriculum_gap.html_document("تقرير مواءمة البرنامج", body, mode="evidence", institution=institution)
