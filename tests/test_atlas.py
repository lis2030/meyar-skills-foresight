"""دليل المهن: صحة الأرقام المنقولة، والبحث، وصفحة المهنة."""
import pytest

import config
from engine import atlas, exposure, future


def _open(**state):
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=60)
    for key, value in state.items():
        app.session_state[key] = value
    return app.run()


def _page(app) -> str:
    return " ".join(h.body for h in app.get("html"))


def test_every_link_between_files_is_valid():
    total = len(atlas.skills())
    assert len(atlas.jobs()) > 2900 and [int(s["id"]) for s in atlas.skills()] == list(range(total))
    for job in atlas.jobs().values():
        assert job["ar"] and job["en"] and len(job["isco"]) == 4 and all(0 <= s < total for s in (*job["must"], *job["extra"]))
    names = {j["en"] for j in atlas.jobs().values()}
    assert set(atlas.WORLD) <= names and set(atlas.WORLD.values()) <= set(future.JOBS) and atlas.COMMON <= names


@pytest.mark.parametrize("english, isco, forecast, wage", [  # منقولة بالعين من ملف آفاق
    ("accountant", "2411", "نمو أسرع إلى حد ما من المتوسط", 6740), ("bank teller", "4211", "نمو أبطأ إلى حد ما من المتوسط", 11104),
    ("data entry clerk", "4132", "انكماش", 4780), ("librarian", "2622", "نمو أبطأ إلى حد ما من المتوسط", 4686), ("translator", "2643", "", 3608)])
def test_egypt_numbers_match_the_ministry_file(english, isco, forecast, wage):
    job = atlas.by_english(english)
    data = atlas.egypt(job)
    assert (job["isco"], data["forecast"], data["wage"]) == (isco, forecast, wage)


def test_every_egypt_forecast_has_a_word():
    assert {r["forecast"] for r in atlas._egypt().values()} - {""} == set(atlas.FORECAST)
    assert "إلى50" not in " ".join(r["change"] for r in atlas._egypt().values())


@pytest.mark.parametrize("asked, first", [("محاسب", "محاسب"), ("امين مكتبه", "أمين مكتبة"), ("دكتور", "طبيب عام"), ("مبرمج", "مطور برمجيات"),
                                          ("accountant", "محاسب"), ("المهندس المدني", "مهندس مدني"), ("محامي", "محامٍ"), ("تصميم جرافيك", "مصمم جرافيك")])
def test_search_understands_what_students_type(asked, first):
    assert atlas.search(asked)[0]["ar"] == first


def test_search_handles_noise():
    assert atlas.search("") == atlas.search("ا") == atlas.search("زززز") == []


def test_wrong_official_translations_do_not_reach_students():
    by_en = {s["en"]: s["ar"] for s in atlas.skills()}
    assert by_en["SQL"] == "SQL" and by_en["Visual Basic"] == "Visual Basic" and by_en["Scratch (computer programming)"] == "Scratch"
    assert by_en["dispense medicines"] == "صرف الأدوية" and by_en["depreciation"] == "الإهلاك المحاسبي"
    names = " ".join(j["en"] for j in atlas.jobs().values())
    assert "gambling" not in names and "fortune teller" not in names


def test_job_page_counts_what_the_student_knows_and_keeps_it():
    job = atlas.by_english("accountant")
    app = _open(page="guide", job=job["id"])
    page = _page(app)
    assert not app.exception and "0 من 10 مهارات" in page and "6,740 جنيه" in page and "This service uses the ESCO" in page
    ids = [int(s["id"]) for s in atlas.must(job, 10)]
    app.session_state[f"line_{job['id']}"] = ids[:3]
    app.run()
    assert "3 من 10 مهارات" in _page(app) and "ينقصك 7 من مهاراتها" in _page(app)


def test_no_verdict_is_invented():
    page = _page(_open(page="guide", job=atlas.by_english("accountant")["id"]))
    assert "لا نعطي حكمًا بلا دليل منشور" in page
    page = _page(_open(page="guide", job=atlas.by_english("translator")["id"]))
    assert "لم تنشر المنصة توقعًا لهذه المجموعة" in page and "2020–2023" not in page.split("source")[0]


def test_bad_job_id_returns_to_the_index():
    app = _open(page="guide", job="<x>")
    assert not app.exception and "ابدأ من المجال الذي تحبه" in _page(app)


def test_every_kind_of_job_page_opens():
    jobs = list(atlas.jobs().values())
    picked = [*jobs[::400], next(j for j in jobs if not j["tools"]), next(j for j in jobs if not atlas.egypt(j)),
              min(jobs, key=lambda j: len(j["must"])), next(j for j in jobs if int(j["isco"]) not in exposure.table().index)]
    for job in picked:
        assert not _open(page="guide", job=job["id"]).exception, job["en"]


def test_bubbles_show_every_graduate_occupation_in_the_ministry_file():
    import json
    from engine import art
    spots = {b["isco"]: b for b in json.loads((atlas.DIR / "bubbles.json").read_text(encoding="utf-8"))}
    expected = {c for c, r in atlas._egypt().items() if r["forecast"] and ("عالي" in r["education"] or c.startswith("2"))}
    assert set(spots) == expected and {"2310", "1120", "1345"} <= expected  # لا استثناء لهيئة التدريس ولا للمناصب الإدارية
    for code, b in spots.items():
        row = atlas._egypt()[code]
        assert b["workers"] == int(row["workers"]) and b["tone"] == atlas.FORECAST[row["forecast"]][1] and b["name"] == row["name"]
        assert atlas.jobs()[b["id"]]["isco"] == code if b["id"] else atlas.group(code)
    assert spots["2310"]["tone"] == "down" and art.bubbles().count("<g data-id") == len(spots) == art.count()
    found = list(spots.values())
    for i, a in enumerate(found):  # لا تتداخل دائرتان
        assert all((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2 >= (a["r"] + b["r"]) ** 2 for b in found[i + 1:])


def test_group_page_shows_the_ministry_numbers():
    page = _page(_open(page="guide", group="2310"))
    assert "أعضاء هيئة التدريس" in page and "تتراجع" in page and "81,020" in page and "8,384 جنيه" in page
    empty = _open(page="guide", group="2240")
    assert not empty.exception and "نعرض رقم الوزارة وحده" in " ".join(i.value for i in empty.info)
    assert "ابدأ من المجال الذي تحبه" in _page(_open(page="guide", group="<x>"))


def test_ring_closes_only_when_everything_is_known():
    from engine import art
    assert art.ring(10, 0).count("#F7C548") == 1 and art.ring(10, 10).count('l4.5 5 8-10') == 10
    assert "<path d=\"M0 -128A" in art.ring(10, 4) and "<path d=\"M0 -128A" not in art.ring(10, 10)


def test_home_search_opens_results_and_field_page_lists_jobs():
    app = _open(page="home")
    next(t for t in app.text_input if t.key == "ask_home").set_value("ممرض").run()
    assert app.session_state["page"] == "guide" and "ممرض رعاية عامة" in _page(app) and not app.exception
    app = _open(page="guide", field="09")
    assert "صيدلاني" in _page(app) and any(b.key == "show_more" for b in app.button)


def test_every_field_has_jobs_and_a_drawing():
    import xml.dom.minidom
    from engine import art
    assert set(atlas.by_field()) == set(art.FIELDS)
    for code in art.FIELDS:
        xml.dom.minidom.parseString(art.field(code))
