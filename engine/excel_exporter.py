"""تصدير المكنز إلى Excel منسق RTL."""
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill

import config
from engine import isced
from engine.common import split_labels
from engine.thesaurus_search import FACETS

ISCO_MAJOR = {"0": "القوات المسلحة", "1": "المديرون", "2": "الاختصاصيون", "3": "الفنيون ومساعدو الاختصاصيين",
              "4": "الموظفون المكتبيون", "5": "العاملون في الخدمات والبيع", "6": "العمال المهرة في الزراعة",
              "7": "الحرفيون", "8": "مشغلو الآلات والمصانع", "9": "المهن الأولية"}
RELATION_AR = {"essential": "أساسية", "optional": "اختيارية"}


def _fields(tags) -> str:
    return " | ".join("أفقية" if t == isced.ALL else isced.label(t) for t in isced.split_tags(tags)
                      if t == isced.ALL or isced.is_code(t))


def safe_cell(value):
    # منع تنفيذ الخلايا كمعادلات
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _sheet(book, title, headers, rows, width=34):
    sheet = book.create_sheet(title)
    sheet.sheet_view.rightToLeft = True
    sheet.freeze_panes = "A2"
    for i in range(len(headers)):
        sheet.column_dimensions[chr(65 + i)].width = width
    header = []
    for text in headers:
        cell = WriteOnlyCell(sheet, value=text)
        cell.font = Font(bold=True, color="FFFFFF", name="Cairo")
        cell.fill = PatternFill("solid", fgColor=config.COLORS["navy"].lstrip("#"))
        cell.alignment = Alignment(horizontal="center")
        header.append(cell)
    sheet.append(header)
    for row in rows:
        sheet.append([safe_cell(v) for v in row])


def export_thesaurus(thesaurus, mode: str = "demo") -> bytes:
    occ, skills, rel = thesaurus.occupations, thesaurus.skills, thesaurus.relations
    book = Workbook(write_only=True)
    if mode == "esco":
        source = [["الأساس", f"ESCO v{config.ESCO_VERSION}"], ["Attribution", config.ESCO_ATTRIBUTION],
                  ["التعديل", config.ESCO_MODIFIED_NOTICE], ["وضع البيانات", "ESCO موطّن"]]
    else:  # أي وضع آخر لا يُنسب إلى ESCO
        source = [["الأساس", config.ESCO_DEMO_FOOTER],
                  ["وضع البيانات", "عينة تجريبية مكتوبة يدويًا وليست بيانات ESCO الرسمية"]]
    _sheet(book, "بيانات وصفية وإسناد", ["البند", "القيمة"], [
        ["المنتج", config.BRAND_NAME],
        *source,
        ["تصنيف المجالات", config.ISCED_NOTICE],
        ["عدد الوظائف", len(occ)], ["عدد المهارات", len(skills)], ["عدد العلاقات", len(rel)],
    ], width=60)
    _sheet(book, "الهيكل الهرمي", ["المجموعة الرئيسية ISCO-08", "رمز المجموعة", "المسمى الموحد", "URI",
                                     "مجالات ISCED-F 2013 (ربط تقريبي)"], (
        [ISCO_MAJOR.get(r.isco_group[:1], "غير محدد"), r.isco_group, r.prefLabel_ar, r.occupation_uri,
         _fields(r.isced_f)]
        for r in occ.sort_values("isco_group").itertuples()
    ))

    def concepts():
        for r in occ.itertuples():
            yield [r.occupation_uri, "وظيفة", r.prefLabel_ar, " | ".join(split_labels(r.altLabels_ar)), "",
                   r.prefLabel_en, r.source, _fields(r.isced_f)]
        for r in skills.itertuples():
            yield [r.skill_uri, "مهارة", r.prefLabel_ar, " | ".join(split_labels(r.altLabels_ar)),
                   " | ".join(split_labels(r.hiddenLabels_ar)), r.prefLabel_en, r.source, _fields(r.isced_f)]

    _sheet(book, "المكنز متعدد اللغات",
           ["URI", "النوع", "prefLabel (ar)", "altLabel (ar)", "hiddenLabel (ar)", "prefLabel (en)", "المصدر",
            "مجالات ISCED-F 2013"],
           concepts())
    merged = (rel.merge(occ[["occupation_uri", "prefLabel_ar"]], on="occupation_uri")
              .merge(skills[["skill_uri", "prefLabel_ar"]], on="skill_uri", suffixes=("_occ", "_skill")))
    _sheet(book, "علاقات الوظائف والمهارات", ["الوظيفة", "المهارة", "نوع العلاقة"], (
        [r.prefLabel_ar_occ, r.prefLabel_ar_skill, RELATION_AR.get(r.relation_type, r.relation_type)]
        for r in merged.itertuples()
    ))
    _sheet(book, "قاموس الأوجه", ["الوجه", "القيمة", "كلمات الكشف"], (
        [facet, value, "، ".join(words)] for facet, values in FACETS.items() for value, words in values.items()
    ))
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()
