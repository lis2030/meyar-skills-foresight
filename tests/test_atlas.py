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
    assert not app.exception and "علّم على ما تعرفه" in page and "6,740 جنيه" in page and "This service uses the ESCO" in page
    ids = [int(s["id"]) for s in atlas.must(job, 10)]
    app.session_state[f"line_{job['id']}"] = ids[:3]
    app.run()
    assert "تعرف 3 من 10، وينقصك 7." in _page(app) and _page(app).count('<i class="on">') == 3


def test_no_verdict_is_invented():
    page = _page(_open(page="guide", job=atlas.by_english("accountant")["id"]))
    assert "لا نعطي حكمًا بلا دليل منشور" in page
    page = _page(_open(page="guide", job=atlas.by_english("translator")["id"]))
    assert "لم تنشر المنصة توقعًا لهذه المجموعة" in page and "2020–2023" not in page.split("source")[0]


def test_bad_job_id_returns_to_the_index():
    app = _open(page="guide", job="<x>")
    assert not app.exception and "دليل المهن" in _page(app)


def test_every_kind_of_job_page_opens():
    jobs = list(atlas.jobs().values())
    picked = [*jobs[::400], next(j for j in jobs if not j["tools"]), next(j for j in jobs if not atlas.egypt(j)),
              min(jobs, key=lambda j: len(j["must"])), next(j for j in jobs if int(j["isco"]) not in exposure.table().index)]
    for job in picked:
        assert not _open(page="guide", job=job["id"]).exception, job["en"]
