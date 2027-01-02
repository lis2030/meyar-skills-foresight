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
    plain = next(j for j in atlas.jobs().values() if not atlas.trend(j) and atlas.europe(j) and j["en"] not in atlas.WORLD)
    page = _page(_open(page="guide", job=plain["id"]))
    assert "عدد الوظائف حتى 2035" not in page and "حكم نواة" not in page and "وليس لهذه المهنة وحدها" in page
    page = _page(_open(page="guide", job=atlas.by_english("translator")["id"]))
    assert "نمو بطيء أو ثبات" in page and "الطلب حتى 2030" not in page  # لا توقع مصري لهذه المجموعة


@pytest.mark.parametrize("english, change, tone", [  # من جدول BLS 1.2 مباشرة
    ("accountant", 5.0, "up"), ("data scientist", 34.6, "up"), ("bank teller", -13.2, "down"), ("primary school teacher", -0.4, "slow"),
    ("graphic designer", -1.7, "down"), ("librarian", 2.6, "slow"), ("journalist", -5.9, "down"), ("pharmacist", 5.2, "up")])
def test_international_trend_matches_the_published_table(english, change, tone):
    found = atlas.trend(atlas.by_english(english))
    assert (found["change"], found["tone"]) == (change, tone)


def test_trend_file_is_complete_and_world_comes_before_egypt():
    names = {j["en"] for j in atlas.jobs().values()}
    for row in atlas.rows("world.csv"):
        assert row["en"] in names and float(row["workers"]) > 0 and -50 < float(row["change"]) < 50
    page = _page(_open(page="guide", job=atlas.by_english("accountant")["id"]))
    assert page.index("عدد الوظائف حتى 2035") < page.index("مؤشر محلي: مصر") and "وزارة التخطيط" in page


def test_home_is_international_and_never_mentions_the_ministry():
    page = " ".join(h.body for h in _open(page="home").get("html") if "<style>" not in h.body)
    assert "في العالم؟" in page and "وزارة التخطيط" not in page and "آفاق المهن" not in page and "مصر" not in page


def test_bad_job_id_returns_to_the_index():
    app = _open(page="guide", job="<x>")
    assert not app.exception and "ابحث عن تخصصك، أو ابدأ من مجال" in _page(app)


def test_every_kind_of_job_page_opens():
    jobs = list(atlas.jobs().values())
    picked = [*jobs[::400], next(j for j in jobs if not j["tools"]), next(j for j in jobs if not atlas.egypt(j)),
              min(jobs, key=lambda j: len(j["must"])), next(j for j in jobs if int(j["isco"]) not in exposure.table().index)]
    for job in picked:
        assert not _open(page="guide", job=job["id"]).exception, job["en"]


def test_bubbles_follow_the_trend_file_and_never_overlap():
    import json
    from engine import art
    found = json.loads((atlas.DIR / "bubbles.json").read_text(encoding="utf-8"))
    assert {atlas.jobs()[b["id"]]["en"] for b in found} == {r["en"] for r in atlas.rows("world.csv") if r["label"]}
    assert art.bubbles().count("<g data-id") == len(found) == art.count() >= 80
    for i, a in enumerate(found):
        assert all((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2 >= (a["r"] + b["r"]) ** 2 for b in found[i + 1:])


@pytest.mark.parametrize("said, code", [("آثار", "0222"), ("تمريض", "0913"), ("صيدله", "0916"), ("كلية الحقوق", "0421"), ("بيطرى", "0841"), ("مكتبات", "0322"),
                                        ("علم نفس", "0313"), ("تمريظ", "0913"), ("هندسة مدنية", "0732"), ("سياحه", "1015"), ("حاسبات", "0613")])
def test_students_find_their_specialty_by_their_own_words(said, code):
    assert atlas.find_specialty(said)[0] == code


def test_specialty_pages():
    from engine import isced
    assert len(atlas.by_specialty()) > 70 and set(atlas.SPECIALTY) <= set(isced.DETAILED) and atlas.find_specialty("xx") == []
    assert atlas.find_field("كلية الهندسة".replace("ال", "")) == "07" and len(atlas.by_specialty()["0916"]) < 10
    app = _open(page="guide", spec="0916")
    assert not app.exception and "صيدلاني" in _page(app) and "معارف هذا التخصص" in _page(app)
    app = _open(page="guide", all=True, said="<b>زخرفة")
    assert not app.exception and "لم نجد" in " ".join(i.value for i in app.info)


def test_future_page_covers_every_occupation_and_keeps_one_source_in_the_chart():
    from engine import art, outlook
    app = _open(page="future")
    page = _page(app)
    assert not app.exception and "نعرض 13 وظيفة" in page and "الأسرع نموًا وتراجعًا عالميًا" in page and "2,998 مهنة" in page
    next(t for t in app.text_input if t.key == "job_search").input("مترجم").run()
    assert not app.exception and "مترجم فوري" in _page(app)
    rows = [b for b in app.button if str(b.key).startswith("w_")]
    rows[0].click().run()
    assert app.session_state["page"] == "guide" and "مترجم" in _page(app) and "كل الأدلة المنشورة" in " ".join(e.label for e in app.expander)
    app = _open(page="future", verdict="down", future_field="04")
    shown = [b.key[2:] for b in app.button if str(b.key).startswith("w_")]
    assert shown and all(outlook.ways()[i] == "down" for i in shown) and set(shown) <= {j["id"] for j in atlas.by_field()["04"]}
    assert art.horizon([("a", "مهنة", 50.0), ("b", "<x>", -20.0)], "a").count("data-id=") == 4 and "<x>" not in art.horizon([("b", "<x>", 5.0)], "")


def test_a_near_match_is_said_to_be_near():
    page = _page(_open(page="guide", job=atlas.by_english("blockchain developer")["id"]))
    assert "هذه أقرب مهنة إليها" in page


def test_ai_dots_cover_every_occupation():
    from engine import art
    frame = exposure.table()
    drawn = art.dots([(str(c), n, v) for c, n, v in zip(frame["code"], frame["ar"], frame["level"])], [x[3] for x in exposure.LEVELS], "2622")
    assert drawn.count("<circle") == len(frame) == 427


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


# ---------- المهن الهجينة ومؤشر نواة ----------
def test_every_pair_gives_real_occupations():
    from engine import hybrid
    names = {j["en"] for j in atlas.jobs().values()}
    for row in hybrid.catalog():
        assert row["en"] in names and row["why"] and row["project"]
        assert set(row["studies"]) <= {"*", *hybrid.STUDIES} and set(row["interests"]) <= set(hybrid.INTERESTS), row["en"]
    for study in hybrid.STUDIES:
        for interest, (_, _, goal) in hybrid.INTERESTS.items():
            found = hybrid.find(study, interest)
            assert found and goal in names and len({r["en"] for r in found}) == len(found)
            assert all(hybrid.to_learn(r, interest) for r in found)


def test_arts_graduate_who_likes_data_gets_a_bridge():
    from engine import hybrid
    names = [r["name"] for r in hybrid.find("history", "data")]
    assert "محلل بيانات" in names and "أخصائي نظم معلومات جغرافية" in names
    goal, shared, total = hybrid.reach(next(r for r in hybrid.catalog() if r["en"] == "data analyst"), "data")
    assert goal["en"] == "data scientist" and 0 < shared < total


def test_hybrid_page_opens_for_every_study():
    from engine import hybrid
    for study in hybrid.STUDIES:
        app = _open(page="hybrid", hy_study=study, hy_interest="ai")
        assert not app.exception and "لماذا أنت؟" in _page(app), study


def test_index_numbers_come_from_the_trend_file():
    from engine import barometer
    total = barometer.totals()
    assert total["jobs"] == len(atlas.rows("world.csv")) == total["up"] + total["slow"] + total["down"]
    assert all(f["jobs"] >= barometer.MIN_JOBS or f["growth"] is None for f in barometer.fields())
    assert all(count >= 5 for *_, count in barometer.skills())
    app = _open(page="index")
    page = _page(app)
    assert not app.exception and "مؤشر نواة العربي" in page and "وليس توقعًا لبلدك" in page
    import insight
    report = insight.report()
    assert "مؤشر نواة العربي" in report and "ما حدوده" in report and report.count("<tr>") > 20
