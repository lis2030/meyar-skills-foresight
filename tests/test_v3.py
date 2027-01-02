"""اختبارات الإصدار الثالث: أدلة الوظائف، والمسارات الإبداعية، وملف الوظائف، والتوقع، وصفحات الزوار."""
import json
import zipfile
from io import BytesIO

import pandas as pd
import pytest
import requests

import config
import prep_esco
import prep_research
import studio
import views
from engine import atlas, creative, curriculum_gap, exposure, foresight_radar, future, horizon, jobs_sheet, mailer, passport, paths, places, program, research, store, trials
from engine.catalog import FUTURE_SKILLS
from tests.test_engines import _app, _login
from tests.test_v2 import KEY, _Counts, _page

PASSWORD = "s3cret-سر"
PUBLIC = ["home", "guide", "school", "future", "creative", "path", "board", "plans", "university", "evidence", "ai", "passport"]


def _open(page, password=None, **state):
    app = _app(password)
    app.session_state["page"] = page
    for key, value in state.items():
        app.session_state[key] = value
    return app.run()


def _menus(app) -> dict:
    return {m.label: m for m in app.get("menu_button")}


# ---------- الأدلة ----------
def test_every_verdict_has_a_public_source():
    names = {s["name"] for s in FUTURE_SKILLS}
    for job in future.JOBS.values():
        assert job["evidence"] and set(job["skills"]) <= names and job["verdict"] in future.VERDICTS
        assert all(e["source"] in future.SOURCES for e in job["evidence"])
        signs = {e["sign"] for e in job["evidence"]}
        assert {"up": 1 in signs, "down": -1 in signs, "shift": -1 in signs, "new": signs == {0}}[job["verdict"]]
        assert job["move"] or job["verdict"] in ("up", "new")
    assert all(url.startswith("https://") for _, _, url, _ in future.SOURCES.values())


def test_confidence_counts_independent_publishers():
    def level(*evidence):
        return future.confidence({"evidence": [{"source": s, "sign": n} for s, n in evidence]})[0]

    assert level(("wef", 1), ("bls35", 1)) == "دليل قوي"
    assert level(("bls34", 1), ("bls35", 1)) == "دليل متوسط"  # جهة واحدة بمصدرين
    assert level(("wef", 1), ("unesco", -1)) == "الأدلة مختلفة"
    assert level(("unctad", 0)) == "دليل أولي"


@pytest.mark.parametrize("text, job", [("مطلوب مصممة جرافيك بخبرة", "graphic"), ("Senior UX Designer", "ux"),
                                       ("محلل بيانات", "bigdata"), ("طباخ", None), ("", None)])
def test_match_job(text, job):
    assert future.match_job(text) == job


# ---------- طريقي على دليل المهن كله ----------
_id = lambda name: atlas.by_english(name)["id"]


def test_the_old_fixed_paths_are_gone_everywhere():
    """المنصة كلها تقوم على دليل المهن، ولا يبقى أثر لقائمة المسارات القديمة."""
    assert not hasattr(paths, "PATHS") and atlas.size() == {"jobs": 2998, "specialties": 74, "skills": 13395, "must": 20, "tools": 195}
    for page in PUBLIC:
        text = _page(_open(page))
        assert "51 مسار" not in text and "25 مسار" not in text, page
    for file in [*config.ROOT.glob("*.py"), *(config.ROOT / "engine").glob("*.py")]:
        assert "paths.PATHS" not in file.read_text(encoding="utf-8"), file.name


def test_stages_follow_what_is_missing_not_a_fixed_number():
    import way

    job = atlas.by_english("accountant")
    ids = [int(s["id"]) for s in atlas.must(job)]
    parts = way.stages(job, set())
    assert len(parts["first"]) == way.FIRST and len(parts["first"]) + len(parts["next"]) == len(ids) and 0 < len(parts["best"]) <= way.BEST
    parts = way.stages(job, set(ids[:-2]))
    assert [int(s["id"]) for s in parts["first"]] == ids[-2:] and not parts["next"]
    assert not way.stages(job, set(ids))["first"]
    assert [way.duration(n, h) for n, h in ((1, 30), (2, 30), (6, 30), (6, 10), (6, 6))] == ["أسبوع واحد", "أسبوعين", "6 أسابيع", "4 أشهر", "7 أشهر"]


def test_road_grows_with_the_number_of_stops():
    import xml.dom.minidom

    from engine import art
    heights = []
    for count in (1, 2, 5, 6, 12, 18):
        svg = art.road([f"مهارة <{n}>" for n in range(count)], "تعرف 0", "النهاية")
        heights.append(float(xml.dom.minidom.parseString(svg).documentElement.getAttribute("viewBox").split()[3]))
        assert svg.count('r="25"') == count and "<0>" not in svg
    assert heights[0] == heights[2] == heights[3] < heights[4] < heights[5]


def test_outlook_rule_is_applied_as_written():
    from engine import outlook
    for job in atlas.jobs().values():
        tones = [s["tone"] for s in outlook.signals(job)]
        way = outlook.way(job)
        assert (way == "mixed") == ({"up", "down"} <= set(tones)) and (way == "") == (not tones)
        assert way in ("mixed", "") or tones.count(way) == max(tones.count(t) for t in tones)
    said = lambda name: outlook.way(atlas.by_english(name))
    assert [said(n) for n in ("general practitioner", "translator", "librarian", "historian", "accountant", "journalist")] == ["up", "slow", "slow", "slow", "up", "mixed"]
    assert set(outlook.homes()) == set(future.JOBS)  # كل وظيفة لها أدلة تفتح مهنة
    assert outlook.way(atlas.by_english("graphic designer")) == "mixed"
    assert sum(outlook.count(list(atlas.jobs().values())).values()) == 2998


# ---------- ملف الوظائف ----------
def _xlsx(frame):
    buffer = BytesIO()
    frame.to_excel(buffer, index=False)
    return buffer.getvalue()


JOBS = pd.DataFrame({"المسمى الوظيفي": ["مدخل بيانات", "محلل بيانات", "طباخ"], "تفاصيل": ["01012345678", "", "x"],
                     "تاريخ النشر": ["2024-03-01", "2025", 2026]})


@pytest.mark.parametrize("name, data", [
    ("a.xlsx", _xlsx(JOBS)), ("a.csv", JOBS.to_csv(index=False).encode("utf-8-sig")),
    ("a.csv", JOBS.to_csv(index=False, sep=";").encode("cp1256"))])
def test_sheet_is_read_in_any_common_format(name, data):
    frame = jobs_sheet.read_sheet(name, data)
    columns = jobs_sheet.guess_columns(frame)
    assert columns["title"] == "المسمى الوظيفي" and columns["year"] == "تاريخ النشر"
    ads = jobs_sheet.analyze(frame, columns)
    assert list(ads["job"].fillna("")) == ["dataentry", "bigdata", ""] and list(ads["year"]) == [2024, 2025, 2026]
    assert jobs_sheet.outlook(ads) == {"up": 1, "new": 0, "shift": 0, "down": 1, "": 1}


def test_sheet_errors_are_friendly():
    bomb = BytesIO()
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("x", b"0" * (jobs_sheet.MAX_UNZIPPED + 1))
    too_big = b"a" * (config.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    for name, data in (("a.xlsx", b"nope"), ("a.xlsx", bomb.getvalue()), ("a.csv", b""), ("a.csv", b"a,b\n"), ("a.csv", too_big)):
        with pytest.raises(jobs_sheet.SheetError):
            jobs_sheet.read_sheet(name, data)
    with pytest.raises(jobs_sheet.SheetError):
        jobs_sheet.analyze(pd.DataFrame({"x": [1]}), {})


def test_contacts_are_hidden_in_sheet():
    ads = jobs_sheet.analyze(JOBS, {"title": "المسمى الوظيفي", "text": "تفاصيل"})
    assert "01012345678" not in ads.to_csv()


def test_forecast_needs_history_and_reports_its_error():
    steady = pd.Series([10.0, 12, 14, 16, 18, 20], index=range(2020, 2026))
    result = jobs_sheet.forecast(steady)
    values = [p[0] for p in result["points"].values()]
    assert list(result["points"]) == list(range(2026, 2031)) and values == sorted(values) and 20 < values[-1] < 30
    assert result["beats_baseline"] and all(low <= v <= high for v, low, high in result["points"].values())
    noisy = jobs_sheet.forecast(pd.Series([10.0, 30, 5, 28, 6, 27], index=range(2020, 2026)))
    assert not noisy["beats_baseline"]
    for bad in (steady.head(4), steady.drop(2022)):
        with pytest.raises(jobs_sheet.SheetError):
            jobs_sheet.forecast(bad)


def test_yearly_share_ignores_file_size():
    ads = pd.DataFrame({"job": ["ux", None, "ux", None, None, None], "year": [2024, 2024, 2025, 2025, 2025, 2025]})
    assert list(jobs_sheet.yearly_share(ads, "ux")) == [50.0, 25.0]


# ---------- الأبحاث والحفظ الآمن ----------
class _Works:
    def get(self, url, params, timeout):
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps({"results": [
            {"title": "T", "doi": "https://doi.org/1", "publication_year": 2024, "cited_by_count": 3},
            {"title": None, "doi": "https://doi.org/2"}, {"title": "x", "doi": "javascript:1"}]}).encode()
        return response


def test_papers_refresh_and_load(tmp_path):
    path = tmp_path / "papers.json"
    assert research.refresh(path, _Works()) == len(future.JOBS)
    assert research.load_papers(path)["ux"] == [{"title": "T", "year": 2024, "url": "https://doi.org/1", "cited": 3}]
    assert research.load_papers(tmp_path / "none.json") == {}


def test_failed_save_is_reported_and_keeps_old_cache(tmp_path, monkeypatch, capsys):
    cache = tmp_path / "foresight_cache.json"
    cache.write_text(json.dumps(prep_esco.build_cache()), encoding="utf-8")
    before = cache.read_bytes()

    def full_disk(*_):
        raise OSError("disk full")

    monkeypatch.setattr(research.os, "replace", full_disk)
    data = foresight_radar.get_data(False, cache, _Counts())
    assert data["source"] == "openalex" and data["save_error"] and cache.read_bytes() == before
    assert list(tmp_path.iterdir()) == [cache]
    monkeypatch.setattr(foresight_radar, "get_data", lambda **_: data)
    assert prep_esco.refresh_foresight() == 1 and "تعذر حفظها" in capsys.readouterr().err


# ---------- الواجهة ----------
@pytest.mark.parametrize("page", PUBLIC)
def test_public_pages_are_plain_and_free_of_demo_data(page):
    app = _open(page)
    assert not app.exception and not app.error
    text = _page(app).split("</style>")[-1]
    for jargon in ("ESCO", "ISCED", "ISCO", "CAGR", "TRL", "OpenAlex", "استرشادي", "الزخم", "المكنز"):
        assert jargon not in text, jargon


def test_admin_page_is_unreachable_for_visitors():
    app = _open("admin")
    assert app.session_state["page"] == "home" and len(app.toggle) == 0


def test_main_tabs_are_visible_and_only_one_is_a_dropdown():
    app = _open("home")
    tabs = [b.label for b in app.button if str(b.key).startswith("nav_")]
    assert tabs[-7:] == ["الرئيسية", "المهن", "اختر طريقك", "الصناعات الإبداعية", "وظائف 2030", "الذكاء الاصطناعي", "أدواتي"] and {"مؤشر نواة", "وظائف متاحة"} <= set(tabs)
    assert list(_menus(app)) == ["القائمة", "للجامعات"]  # «القائمة» للهاتف وحده
    for key, page in (("nav_1", "guide"), ("sub_hybrid", "hybrid"), ("sub_guide", "guide"), ("nav_2", "school"), ("nav_3", "creative"), ("nav_4", "future"), ("nav_5", "ai"),
                      ("nav_6", "path"), ("sub_passport", "passport"), ("sub_path", "path"), ("nav_index", "index"), ("nav_0", "home")):
        next(b for b in app.button if b.key == key).click().run()
        assert app.session_state["page"] == page and not app.exception
        assert bool([b for b in app.button if str(b.key).startswith("sub_")]) == (page in ("guide", "hybrid", "path", "passport"))
    _menus(app)["للجامعات"].click("الاشتراكات").run()
    assert (app.session_state["page"], app.session_state["campus"]) == ("university", "الاشتراكات")


def test_phone_menu_reaches_every_page():
    seen = set()
    for link in _menus(_open("home"))["القائمة"].options:
        app = _open("home")
        _menus(app)["القائمة"].click(link).run()
        assert not app.exception, link
        seen.add(app.session_state["page"])
    assert seen == {"home", "guide", "hybrid", "index", "future", "ai", "school", "path", "passport", "creative", "university", "evidence", "board"}


def test_any_occupation_carries_what_you_know_into_my_path():
    job = atlas.by_english("translator")
    ids = [int(s["id"]) for s in atlas.must(job, 10)]
    app = _open("guide", job=job["id"])
    app.session_state[f"line_{job['id']}"] = ids[:2]
    app.session_state["knows"] = set(ids[:2])
    next(b for b in app.button if b.key == "job_path").click().run()
    assert not app.exception and app.session_state["page"] == "path" and app.session_state["goal"] == job["id"]
    assert f"تعرف 2 من {len(job['must'])} مهارة أساسية" in _page(app)


def test_admin_sheet_is_reviewed_then_published():
    rows = [("محلل بيانات" if i % 10 < 2 + y - 2020 else "مدخل بيانات", y, f"شركة {y}-{i}") for y in range(2020, 2026) for i in range(10)]
    data = _xlsx(pd.DataFrame(rows, columns=["الوظيفة", "السنة", "الشركة"]))
    app = _login(_app(PASSWORD), PASSWORD)
    app.get("file_uploader")[0].upload("jobs.xlsx", data, "application/octet-stream").run()
    assert not app.exception and not app.error
    assert "وظائف ملفك وإلى أين تتجه" in _page(app) and "في 2030" in _page(app)
    assert store.public_jobs() == [] and "شركة 2020-1" not in _page(_open("board"))  # لا ينشر شيء قبل موافقة المشرف
    next(b for b in app.button if b.label.startswith("انشر 60")).click().run()
    assert not app.exception and len(store.public_jobs()) == 60 and "شركة 2025-9" in _page(_open("board"))


def test_jooble_results_are_not_shared_and_are_redacted(monkeypatch):
    calls = []

    def search(*args, **_):
        calls.append(args)
        return {"total": 1, "ads": [{"source": "Jooble", "country": "مصر", "text": "محاسب 01012345678", "link": ""}]}

    monkeypatch.setattr("engine.jooble.search", search)
    monkeypatch.setenv("JOOBLE_API_KEY", KEY)
    for _ in range(2):
        app = _login(_app(PASSWORD), PASSWORD)
        app.session_state["ad_way"] = "Jooble"
        app.run()
        next(b for b in app.button if b.label == "جلب الإعلانات").click()
        app.run()
        assert not app.exception and "01012345678" not in str(app.session_state["jooble"])
    assert len(calls) == 2


# ---------- بيانات الدراسة ----------
def _study(name):
    return pd.read_csv(config.RESEARCH_DIR / f"{name}.csv", dtype=str, keep_default_na=False)


def test_study_data_is_clean_and_linked():
    study, courses, linked, books = map(_study, ("paths_clean", "courses_clean", "path_courses", "resources_clean"))
    skills = {r.path_id: [p.split("=")[0] for p in r.skills.split(";")] for r in study.itertuples()}
    assert len(skills) == 51 and set(skills) == set(books["path_id"]) and set(prep_research.CREATIVE) <= set(skills)
    assert courses["course_url"].is_unique and courses["course_url"].str.startswith("https://www.").all()
    assert not courses["course_name"].str.contains(r"Ã|â€|╨|#NAME").any()
    assert set(linked["course_url"]) <= set(courses["course_url"])
    for (path, _), rows in linked.groupby(["path_id", "skill"]):
        assert len(rows) <= prep_research.PER_SKILL and rows["skill"].iloc[0] in skills[path]
    assert linked["path_id"].nunique() == 51
    assert not books[books["status"] == "ok"]["resource"].str.contains(prep_research.ARABIC).any()


def test_course_text_repair_and_matching():
    assert prep_research.fix_text("cÃ³mo hacer") == "cómo hacer" and prep_research.fix_text("أساسيات SQL") == "أساسيات SQL"
    assert prep_research.fix_text("Café") == "Café"
    names = [(prep_research._tokens(n), False) for n in ("Silicon Thin Film", "Filmmaking Basics", "Business Startups")]
    assert prep_research.find_courses(names, ["Film"]) == [0] and prep_research.find_courses(names, ["Startup"]) == [2]


def test_mismatched_skills_stop_the_build():
    with pytest.raises(ValueError, match="غير متقابلة"):
        prep_research.split_skills("new_path", "أ، ب، One")


def test_my_path_finds_any_job_by_any_word():
    app = _open("path")
    assert "تعرف" not in _page(app).split("طريقي")[-1] and [b for b in app.button if str(b.key).startswith("to_goal_")]
    app = _open("path", goal="مبرمج")
    assert not app.exception and "مطور برمجيات" in [b.label for b in app.button if str(b.key).startswith("to_goal_")]
    app = _open("path", goal=_id("software developer"))
    assert not app.exception and "coursera.org" in _page(app) and "طريقك إلى مطور برمجيات" in _page(app)
    app = _open("path", goal="<b>قفقف")
    assert not app.exception and "لم نجد" in " ".join(i.value for i in app.info)


# ---------- بعد الثانوية والدليل ----------
def test_colleges_point_to_real_evidence():
    kinds = [k for k, _ in horizon.QUESTIONS]
    assert all(kinds.count(k) == 2 for k in horizon.LIKES)
    for college in horizon.COLLEGES.values():
        assert college["jobs"] and set(college["jobs"]) <= set(future.JOBS)
        assert set(college["likes"]) <= set(horizon.LIKES) and set(college["fields"]) <= set(atlas.by_specialty())
        assert all(s in horizon.SOURCES for s, _ in college["egypt"] + college["arab"])


def test_graduation_year_follows_exam_calendar():
    from datetime import date

    assert horizon.graduation_year("cs", "الثالث الثانوي", date(2026, 12, 29)) == 2031
    assert horizon.graduation_year("cs", "الثالث الثانوي", date(2027, 5, 1)) == 2031
    assert horizon.graduation_year("eng", "الأول الثانوي", date(2026, 10, 1)) == 2034


def test_quiz_scores_and_suggestions():
    creative = horizon.score_likes([3 if k == "create" else 0 for k, _ in horizon.QUESTIONS])
    assert creative["create"] == 100 and horizon.suggest(creative)[0][0] == "arts"
    helper = horizon.score_likes([3 if k == "people" else 0 for k, _ in horizon.QUESTIONS])
    assert "health" in [k for k, _ in horizon.suggest(helper)]
    assert horizon.suggest(dict.fromkeys(horizon.LIKES, 0)) == []
    with pytest.raises(ValueError):
        horizon.score_likes([1])


@pytest.mark.parametrize("college", list(horizon.COLLEGES))
def test_every_college_page_renders(college):
    app = _open("school", road="general")
    next(s for s in app.selectbox if s.key == "college").select(college).run()
    assert not app.exception and "التخرج المتوقع" in _page(app)
    first = horizon.careers(college, 1)[0]
    assert first["ar"] in _page(app)
    next(b for b in app.button if b.key == "college_path").click().run()
    assert not app.exception and app.session_state["goal"] == first["id"] and "طريقك إلى" in _page(app)


def test_quiz_result_opens_the_college():
    app = _open("school", road="general")
    for slider in app.select_slider:
        index = int(slider.key[1:])
        slider.set_value(3 if horizon.QUESTIONS[index][0] == "analyze" else 0)
    next(b for b in app.button if b.label == "اعرض النتيجة").click().run()
    pick = next(b for b in app.button if (b.key or "").startswith("pick_"))
    key = pick.key[5:]
    pick.click().run()
    assert not app.exception and app.session_state["college"] == key


def test_annual_guide_lists_every_job_with_sources():
    import views

    page = views.guide_html(2027)
    assert all(j["name"] in page for j in future.JOBS.values()) and "حسب مصدر واحد" not in page and "أشهر المهن في كل مجال" in page
    assert page.count("https://") > len(future.JOBS)


# ---------- القاعدة والاشتراكات والبريد ----------
def test_visitors_have_no_uploader_anywhere():
    for page in PUBLIC:
        assert len(_open(page).get("file_uploader")) == 0


def test_published_jobs_are_clean_and_expire(monkeypatch):
    rows = [{"title": "مصمم", "link": "javascript:alert(1)", "text": "<script>x</script>", "job": "ux", "featured": True}, {"title": " "}]
    assert store.publish(rows) == 1 and store.publish(rows) == 0
    job = store.public_jobs()[0]
    assert job["link"] == ""
    app = _open("board")
    page = _page(app)
    assert "<script>x" not in page and "مطلوبة أكثر" in page and "مميز" in page
    store.set_job(job["id"], active=0)
    assert store.public_jobs() == []
    store.publish([{"title": "قديم"}], days=-1)
    assert store.public_jobs() == [] and len(store.all_jobs()) == 2


def test_journey_matches_the_graduation_year():
    page = views.journey(2027, 2031)
    assert [y for y in ("2027", "2029", "2030", "2031") if f"<b>{y}</b>" in page] == ["2027", "2029", "2030", "2031"]


def test_training_is_not_listed_as_a_job():
    store.publish([{"title": "متدرب مونتاج"}, {"title": "مدير تدريب"}])
    assert {j["title"]: j["kind"] for j in store.public_jobs()} == {"متدرب مونتاج": "تدريب", "مدير تدريب": "وظيفة"}


def test_subscription_codes_fail_closed(monkeypatch):
    code = store.subscribe("جامعة المنيا", "campus", 12)
    assert code.encode() not in config.APP_DB.read_bytes()
    sub = store.check_code(f" {code} ")
    assert sub["institution"] == "جامعة المنيا" and store.current(sub["id"])
    for bad in ("", None, "x" * 20, "' OR 1=1 --", 5):
        assert store.check_code(bad) is None
    assert store.current("1") is None
    store.set_subscription(sub["id"], False)
    assert store.check_code(code) is None and store.current(sub["id"]) is None
    monkeypatch.setattr(store, "_read", lambda *a: (_ for _ in ()).throw(store.sqlite3.OperationalError()))
    assert store.check_code(code) is None


def test_subscriber_unlocks_program_report_until_stopped():
    code = store.subscribe("جامعة المنيا", "campus", 1)
    app = _open("plans")
    next(t for t in app.text_input if t.label == "كود المؤسسة").input(code)
    next(b for b in app.button if b.label == "دخول" and b.form_id == "code").click()
    app.run()
    assert not app.exception and app.session_state["subscriber"]
    app.session_state["page"] = "university"
    app.run()
    sheet = pd.DataFrame({"اسم المقرر": ["أ", "ب"], "التوصيف": ["تحليل البيانات", "الفهرسة البطاقية"]})
    app.get("file_uploader")[0].upload("p.xlsx", _xlsx(sheet), "application/octet-stream").run()
    assert not app.exception and "مهارات غائبة تمامًا" in _page(app)
    store.set_subscription(1, False)
    app.run()
    assert len(app.get("file_uploader")) == 0


def test_program_analysis_merges_courses():
    sheet = pd.DataFrame({"المقرر": ["أ", "ب"], "الوصف": ["تحليل البيانات", "تحليل البيانات و AACR2"]})
    result = program.analyze(sheet, "0322", future.skill_demand_map())
    assert result["total"] == 2 and result["old"] == 1 and result["covered"][0]["المقررات"] == "أ، ب"
    assert "تحليل البيانات" not in [m["المهارة"] for m in result["missing"]]
    assert "&lt;b&gt;" in program.report_html(result, "<b>", "x")
    with pytest.raises(jobs_sheet.SheetError):
        program.analyze(pd.DataFrame({"x": [1]}), "0322", {})


def test_subscription_request_needs_consent():
    app = _open("plans")
    fill = lambda label, value: next(t for t in app.text_input if t.label == label).input(value)
    fill("الاسم", "أحمد"), fill("المؤسسة", "جامعة"), fill("البريد الإلكتروني", "a@b.com")
    next(b for b in app.button if b.label == "أرسل الطلب").click().run()
    assert store.requests() == [] and app.error
    fill("الاسم", "أحمد"), fill("المؤسسة", "جامعة"), fill("البريد الإلكتروني", "a@b.com")
    next(c for c in app.checkbox if c.label.startswith("أوافق")).check()
    next(b for b in app.button if b.label == "أرسل الطلب").click().run()
    assert [r["institution"] for r in store.requests()] == ["جامعة"]


OPTIONS = {"SMTP_HOST": "h", "SMTP_USER": "u@x.com", "SMTP_PASSWORD": "secret-pass", "port": 587, "sender": "u@x.com"}


class _Server:
    sent = []

    def __init__(self, *_):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def login(self, *_):
        pass

    def send_message(self, message):
        self.sent.append(message)


def test_mail_sends_attachment_and_blocks_abuse(monkeypatch):
    mailer.send(OPTIONS, "a@b.com", "س\r\nBcc: x@y.com", "نص", [("r.html", "<p>تقرير</p>")], _Server)
    message = _Server.sent[-1]
    assert message["Bcc"] is None and [a.get_filename() for a in message.iter_attachments()] == ["r.html"]
    for bad in ("", "a@b", "a@b.com\nBcc: c@d.com", "a@b.com,c@d.com", None):
        with pytest.raises(mailer.MailError):
            mailer.send(OPTIONS, bad, "s", "t", [], _Server)
    monkeypatch.setattr(mailer, "DAILY_LIMIT", 1)
    with pytest.raises(mailer.MailError, match="اليومي"):
        mailer.send(OPTIONS, "a@b.com", "s", "t", [], _Server)
    assert mailer.settings({}.get) is None


def test_mail_errors_never_show_the_password():
    def broken(_):
        raise OSError("secret-pass")

    with pytest.raises(mailer.MailError) as caught:
        mailer.send(OPTIONS, "a@b.com", "s", "t", [], broken)
    assert "secret-pass" not in str(caught.value) and caught.value.__cause__ is None


def test_mail_box_appears_only_when_configured(monkeypatch):
    has_box = lambda app: any("أرسلها إلى بريدك" in t.label for t in app.text_input)
    assert not has_box(_open("path"))
    for name in mailer.NEEDED:
        monkeypatch.setenv(name, "x@y.com")
    monkeypatch.setattr(mailer, "_connect", _Server)
    app = _open("path", goal=_id("accountant"))
    assert has_box(app)
    next(t for t in app.text_input if "أرسلها إلى بريدك" in t.label).input("a@b.com")
    next(b for b in app.button if b.label == "أرسل").click().run()
    assert not app.exception and app.success and store.mail_today() == 1


def test_backup_restores_and_rejects_other_files():
    store.publish([{"title": "وظيفة"}])
    copy = store.backup()
    store.delete_job(1)
    store.restore(copy)
    assert len(store.public_jobs()) == 1
    import sqlite3

    other = sqlite3.connect(":memory:")
    other.execute("CREATE TABLE x (a)")
    for bad in (b"", b"not a database" * 100, other.serialize()):
        with pytest.raises(ValueError):
            store.restore(bad)
    assert len(store.public_jobs()) == 1


def test_admin_module_refuses_visitors():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_string("import admin\nadmin.render()", default_timeout=60).run()
    assert len(app.tabs) == 0 and len(app.button) == 0


def test_college_comparison():
    app = _open("school", road="general")
    next(s for s in app.selectbox if s.key == "other_college").select("arts").run()
    assert not app.exception and "وظائف تتغير أو تتراجع" in _page(app)


# ---------- المهن والذكاء الاصطناعي، وجرّب مهنة، وملفي المهني ----------
def test_exposure_data_is_complete_and_matches_the_published_counts():
    table = exposure.table()
    assert len(table) == 427 and table["ar"].is_unique and not table["ar"].str.contains("[A-Za-z]").any()
    assert exposure.counts() == [231, 84, 17, 44, 38, 13]  # عدد المهن في كل مستوى حسب الملف الأصلي
    assert exposure.get(4132)["score"] == 0.70 and exposure.get(4132)["level"] == 5  # الأعلى في ورقة العمل 140
    every = [t for c in table["code"] for t in exposure.tasks(c)]
    assert len(every) == 3265 and not any("‚" in t["en"] or "Ä" in t["en"] for t in every)


def test_every_curated_job_has_a_translated_nearest_occupation():
    assert set(exposure.NEAREST) == set(future.JOBS)
    for code in exposure.NEAREST.values():
        assert sum(bool(t["ar"]) for t in exposure.tasks(code)) >= 5


def test_nearby_occupations_are_always_less_exposed():
    for code in exposure.table()["code"]:
        assert all(n["level"] < exposure.get(code)["level"] and n["code"] // 10 == code // 10 for n in exposure.nearby(code))


def test_trials_have_one_professional_answer_each():
    for key, trial in trials.TRIALS.items():
        assert key in future.JOBS and len(trial["steps"]) == 3 and trial["task"]
        assert all([o[1] for o in options].count(2) == 1 and all(o[2] for o in options) for _, options in trial["steps"])
    places = {[o[1] for o in options].index(2) for t in trials.TRIALS.values() for _, options in t["steps"]}
    assert places == {0, 1, 2}  # الإجابة الأفضل ليست في مكان ثابت


def test_fit_asks_about_real_tasks_and_has_no_right_answer():
    job = atlas.by_english("accountant")
    app = _open("guide", job=job["id"])
    tasks = atlas.doing(job)
    assert "هل تناسبك؟" in _page(app) and "لا توجد إجابة صحيحة" in _page(app) and "رأي المحترفين" not in _page(app)
    for n, task in enumerate(tasks):
        app.session_state[f"fit_{job['id']}_{task['id']}"] = "yes" if n else "no"
    app.run()
    assert not app.exception and f"أحببت {len(tasks) - 1} من {len(tasks)}" in _page(app)
    next(b for b in app.button if b.key == "fit_keep").click().run()
    assert app.session_state["page"] == "passport" and app.session_state["passport"]["goal"] == job["ar"] and not app.exception
    few = next(j for j in atlas.jobs().values() if len(atlas.doing(j)) < 5)
    assert "<h2>هل تناسبك؟</h2>" not in _page(_open("guide", job=few["id"]))


def test_passport_searches_every_skill():
    app = _open("passport")
    next(t for t in app.text_input if t.key == "pp_find").input("فوتوغرافي").run()
    found = next(p for p in app.get("button_group") if p.key == "pp_found")
    app.session_state["pp_found"] = None
    assert not app.exception and len(found.options) > 3 and atlas.find_skills("nursing") and atlas.find_skills("x") == []


def test_passport_code_round_trip_and_hostile_codes():
    import base64
    import zlib

    data = {**passport.empty(), "name": "أحمد", "skills": ["تحليل البيانات"], "done": ["talk", "job"], "trials": {"ux": 2},
            "levels": {"تحليل البيانات": 2, "غريب": 9}, "proofs": [{"title": "مشروع", "link": "https://a.com", "kind": "project", "skills": ["تحليل البيانات"]}, {"title": "سيئ", "link": "javascript:alert(1)"}]}
    back = passport.unpack("  " + passport.pack(data) + "\n")
    assert back["name"] == "أحمد" and back["done"] == ["talk", "job"] and back["proofs"][1]["link"] == "" and back["proofs"][0]["skills"] == back["skills"] and back["levels"] == {"تحليل البيانات": 2}
    wrap = lambda raw: passport.PREFIX + base64.urlsafe_b64encode(zlib.compress(raw)).decode()
    bomb, deep = wrap(b" " * 5_000_000), wrap(b"[" * 50_000)
    for bad in ("", None, "x", passport.pack(data)[:-9], passport.PREFIX + "***", wrap(b"[]"), wrap(b"\xff"), bomb, deep):
        with pytest.raises(ValueError):
            passport.unpack(bad)
    odd = passport.unpack(wrap(b'{"name":5,"skills":[1,"a","a"],"done":["x"],"proofs":["z"],"trials":{"ux":true,"ai":9}}'))
    assert odd == {**passport.empty(), "skills": ["a"]}


def test_passport_keeps_answers_between_pages_and_opens_from_code():
    app = _open("passport")
    next(c for c in app.checkbox if c.key == "pp_visit").check().run()
    next(t for t in app.text_input if t.key == "pp_name").input("<b>منى</b>").run()
    app.session_state["page"] = "home"
    app.run()
    app.session_state["page"] = "passport"
    app.run()
    assert next(c for c in app.checkbox if c.key == "pp_visit").value and "1 / 5" in _page(app)
    code = passport.pack(app.session_state["passport"])
    other = _open("passport")
    other.text_area[0].input(code)
    next(b for b in other.button if b.label == "افتح الملف").click().run()
    assert not other.exception and other.session_state["passport"]["done"] == ["visit"]
    assert next(t for t in other.text_input if t.key == "pp_name").value == "<b>منى</b>"
    import careers

    page = careers.passport_html(other.session_state["passport"])
    assert "<b>منى" not in page and "لم تتحقق منها نواة" in page
    assert "منى" not in _page(_open("passport"))  # لا ينتقل بين الجلسات


def test_program_report_includes_graduate_outlook_with_attribution():
    result = program.analyze(pd.DataFrame({"المقرر": ["أ"], "الوصف": ["تحليل البيانات"]}), "0322", {})
    page = program.report_html(result, "x", "y", [program.career(2622)])
    assert "أخصائي مكتبات ومعلومات" in page and "CC BY 4.0" in page
    assert "مستقبل مهن الخريجين" not in program.report_html(result, "x", "y")


def test_exposure_build_rejects_incomplete_data():
    import prep_exposure

    raw = pd.DataFrame({"ISCO_08": [1], "Title": ["T"], "taskID": [1], "Task_ISCO": ["t;"], "score_2025": [0.5],
                        "mean_score_2025": [0.5], "potential25": ["Not Exposed"]})
    jobs, work = prep_exposure.build(raw, {1: "ا"}, {(1, 1): "م"})
    assert jobs["level"][0] == 0 and work["en"][0] == "t"
    for titles, tasks, score in (({}, {}, 0.5), ({1: "ا"}, {(1, 9): "م"}, 0.5), ({1: "ا"}, {}, 1.5)):
        with pytest.raises(ValueError):
            prep_exposure.build(raw.assign(score_2025=score), titles, tasks)


# ---------- استوديو الصناعات الإبداعية ----------
def test_every_creative_occupation_is_real_and_aligned_with_sourced_strategies():
    found = creative.jobs()
    assert len(found) == sum(creative.sizes().values()) == 272 and set(creative.sizes()) == set(creative.FAMILIES)
    kinds = {creative.kind(j["id"]) for j in found}
    assert kinds == set(creative.ALIGN) == set(creative.START) == set(places.ANGLES)
    names = {j["en"] for j in atlas.jobs().values()}
    assert {*creative._KIND, *creative._LEFT, *creative._SINGLES} <= names and not {j["en"] for j in found} & creative._LEFT
    assert all(" / " not in j["ar"] for j in found) and len({atlas.label(j) for j in found}) == len(found)
    for kind, keys in creative.ALIGN.items():
        assert keys.split() and set(keys.split()) <= set(creative.STRATEGIES), kind
    used = {s[4] for s in creative.STRATEGIES.values()} | {f[2] for facts in creative.FACTS.values() for f in facts} | {"euromed"}
    assert used == set(creative.SOURCES)
    assert all(s[2].startswith("https://") for s in creative.SOURCES.values())
    assert set(creative.PLACES) <= set(creative.GOVERNORATES) and len(creative.GOVERNORATES) == 28
    assert all(set(names.split()) <= set(creative.ALIGN) for names in creative._CITY.values())


def test_creative_occupation_page_carries_its_goals_into_a_project():
    job = atlas.by_english("production potter")
    app = _open("guide", job=job["id"])
    assert "600 مليون $" in _page(app) and "مشروع تبدأ به" in _page(app)
    assert "مشروع تبدأ به" not in _page(_open("guide", job=_id("accountant")))
    next(b for b in app.button if b.key == "job_project").click().run()
    assert not app.exception and (app.session_state["page"], app.session_state["pr_path"]) == ("creative", job["id"])
    assert "مشروعك يخدم" in _page(app)


def test_break_even_handles_loss_and_rounding():
    assert creative.economics(5000, 250, 150) == {"margin": 100, "units": 50, "share": 40}
    assert creative.economics(100, 30, 0)["units"] == 4
    for price, cost in ((100, 100), (50, 80), (0, 0)):
        assert creative.economics(5000, price, cost)["units"] is None


def test_project_dossier_escapes_input_and_never_claims_support():
    data = {"path": _id("visual merchandiser"), "place": "قنا", "name": "<script>x</script>", "problem": "<img src=x>", "idea": "", "unique": "",
            "markets": ["arab"], "start": 5000, "price": 100, "cost": 200}
    page = creative.dossier_html(data)
    assert "<script>" not in page and "<img" not in page
    assert "600 مليون" in page and "لا يغطي" in page and "لا يعني دعمًا رسميًا" in page and "لا يوجد اتفاق قائم" in page


def _studio(app):
    """الوصول إلى خانات «ابنِ مشروعك» بمفاتيحها."""
    def field(key):
        return next(w for kind in ("text_input", "text_area", "selectbox", "number_input") for w in app.get(kind) if w.key == f"pr_{key}")
    return field, lambda label: next(b for b in app.button if b.label == label)


def test_place_and_problem_follow_the_occupation():
    app = _open("creative", pr_path=_id("museum scientist"))
    field, _ = _studio(app)
    assert field("place").value == "المنيا" and "تل العمارنة" in field("unique").value
    heritage, hint = field("unique").value, field("problem").placeholder
    field("path").select(_id("animator")).run()
    assert "تل العمارنة" in field("unique").value and "شخصيات متحركة" in field("unique").value != heritage
    assert field("problem").placeholder != hint and "الرسوم" in field("problem").placeholder
    field("path").select(_id("visual merchandiser")).run()
    assert "الكليم" in field("unique").value and "متجر" in field("unique").value
    field("place").select("قنا").run()
    assert "الفركة" in field("unique").value
    field("unique").input("حكاية جدي").run()
    field("place").select("الفيوم").run()
    field("path").select(_id("video and motion picture director")).run()
    assert field("unique").value == "حكاية جدي"  # لا نمسح ما كتبه المستخدم


def test_ready_example_fills_everything_then_adapts():
    app = _open("creative", pr_path=_id("museum scientist"))
    field, button = _studio(app)
    assert "2 / 5" in _page(app)
    button("املأ بمثال جاهز").click().run()
    assert not app.exception and "5 / 5" in _page(app) and "38 وحدة" in _page(app)
    assert field("name").value == "تل العمارنة من هاتفك"
    field("name").input("اسمي أنا").run()
    field("path").select(_id("animator")).run()
    assert field("name").value == "اسمي أنا" and "رسوم متحركة" in field("idea").value and field("price").value == 3000
    button("ابدأ من جديد").click().run()
    assert field("name").value == "" and field("price").value == 250 and field("path").value == _id("animator")


def test_adding_to_profile_confirms_then_opens_it_and_keeps_the_draft():
    app = _open("creative")
    field, button = _studio(app)
    field("name").input("خيط").run()
    for _ in range(2):  # الضغط مرتين لا يكرر العمل
        button("أضفه إلى ملفي المهني").click().run()
    assert app.session_state["page"] == "creative" and any("خيط" in s.value for s in app.success)
    button("افتح ملفي المهني وانسخ الكود").click().run()
    assert app.session_state["page"] == "passport"
    assert [p["title"] for p in app.session_state["passport"]["proofs"]] == ["مشروع: خيط"] and app.code
    app.session_state["page"] = "creative"
    app.run()
    assert field("name").value == "خيط"


def test_all_governorates_have_a_site_a_craft_and_an_honest_source():
    assert len(places.PLACES) == 27 and set(places.ANGLES) == set(creative.START)
    for place in places.PLACES:
        for text, source in places.facts(place):
            assert text and (source is None or source[1].startswith("https://")), place
    direct = [p for p in places.PLACES if any(source for _, source in places.facts(p))]
    assert set(places.PLACES) - set(direct) == {"الغربية", "الدقهلية"}  # بقية المحافظات لها رابط واحد على الأقل
    assert places.PENDING in studio.place_facts("الغربية") and places.PENDING not in studio.place_facts("أسوان")


def test_every_example_is_complete_and_profitable():
    for place in creative.GOVERNORATES:
        for path in places.ANGLES:
            e = places.example(place, path)
            assert all(e.values()) and "{" not in "".join(str(v) for v in e.values())
            assert len(e["name"]) <= 80 and len(e["unique"]) <= 400 and len(e["problem"]) <= 500 and len(e["idea"]) <= 500
            assert creative.economics(e["start"], e["price"], e["cost"])["units"] <= 1000


def test_plan_follows_the_students_own_idea():
    job = _id("video and motion picture director")
    assert "متجر للنسيج" in creative.plan(job, "متجر للنسيج.")[1][1]
    assert creative.start(job)["project"] in creative.plan(job)[1][1]


def test_creative_filters_show_only_matching_occupations():
    app = _open("creative")
    shown = lambda: {b.key[6:] for b in app.button if str(b.key).startswith("go_cr_")}
    assert len(shown()) == 30
    next(s for s in app.selectbox if s.key == "strategy").select("games").run()
    games = {j["id"] for j in creative.jobs(goal="games")}
    assert not app.exception and shown() and shown() <= games and _id("digital games designer") in games
    next(s for s in app.selectbox if s.key == "strategy").select("").run()
    next(t for t in app.text_input if t.key == "creative_search").input("خزف").run()
    assert _id("ceramicist") in shown() and _id("accountant") not in shown()


def test_campus_hub_download_needs_a_live_subscription():
    label = "نزّل المقترح باسم مؤسستكم"
    assert label not in [b.label for b in _open("creative").get("download_button")]
    store.subscribe("جامعة المنيا", "campus", 1)
    app = _app()
    app.session_state["page"], app.session_state["subscriber"] = "creative", 1
    app.run()
    assert label in [b.label for b in app.get("download_button")]
    assert "جامعة المنيا" in creative.hub_html("جامعة المنيا", [_id("graphic designer")])


def test_profile_label_is_consistent():
    for page in PUBLIC:
        assert "جواز" not in _page(_open(page))


# ---------- الطباعة والهاتف والاستبيان والدورات ----------
def test_printable_pages_are_a4_rtl_with_embedded_cairo():
    page = curriculum_gap.html_document("<x>", "<p>نص</p>", mode="evidence", institution="<جامعة>")
    assert 'dir="rtl"' in page and "size:A4" in page and page.count("data:font/woff2;base64,") == 2
    assert "&lt;x&gt;" in page and "&lt;جامعة&gt;" in page and config.BRAND_NAME in page
    assert "http" not in page.split("</style>")[0]  # لا يحتاج إنترنت
    import way

    job = atlas.by_english("video and motion picture director")
    for html in (way.plan_html(job, [], way.stages(job, set()), 6), creative.hub_html("جامعة", [job["id"]]),
                 creative.dossier_html({**places.example("المنيا", "film_tv"), "path": job["id"], "place": "المنيا", "markets": ["local"]})):
        assert 'class="facts"' in html and "window.print" in html and not any(d in html for d in "٠١٢٣٤٥٦٧٨٩")


def test_mobile_menu_and_direct_links():
    from streamlit.testing.v1 import AppTest

    for asked, expected in (("trial", "guide"), ("path", "path"), ("admin", "home"), ("<x>", "home")):
        app = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=60)
        app.query_params["page"] = asked
        assert app.run().session_state["page"] == expected


def test_feedback_link_only_with_a_known_form(monkeypatch):
    text = "شاركنا رأيك"
    assert text not in _page(_open("home"))
    for bad in ("http://forms.gle/x", "https://evil.com/forms.gle/", "javascript:alert(1)"):
        monkeypatch.setenv("FEEDBACK_FORM_URL", bad)
        assert views.feedback_url() == ""
    monkeypatch.setenv("FEEDBACK_FORM_URL", "https://forms.gle/abc")
    assert all(text in _page(_open(p)) for p in ("home", "creative"))


def test_confidence_counts_reports_and_bodies():
    why = future.confidence(future.JOBS["bigdata"])[1]
    assert why == "جهتان مستقلتان تتفقان على الاتجاه نفسه. ومعهما مصدر إضافي يصف الطلب الحالي."
    assert future.confidence(future.JOBS["graphic"])[1] == "3 مصادر من 3 جهات مستقلة تتفق على الاتجاه نفسه."


def test_home_shows_bubbles_search_and_ten_fields():
    app = _open("home")
    page, keys = _page(app), {b.key for b in app.button}
    assert '<div class="hero"><h1>إلى أين تتجه المهن' in page and any(t.key == "ask_home" for t in app.text_input)
    assert len([k for k in keys if k.startswith("field_")]) == 10 and {"door_university", "try_ring"} <= keys


def test_admin_nav_and_no_newspaper_for_official_documents():
    official = {"vision": "mped.gov.eg", "crafts": "eip.gov.eg", "ip": "wipo.int", "uae": "u.ae", "unctadeg": "unctad.org", "unesco25": "doi.org"}
    assert all(host in creative.SOURCES[k][2] for k, host in official.items())
    for key in ("games", "saudi", "saudijobs", "tunisia"):  # روابط صحفية: يظهر الناقل بوضوح
        assert "عن" in creative.SOURCES[key][0], key


# ---------- مراجعة التضارب (5.2.1) ----------
def test_percent_and_ranges_are_isolated_without_touching_tags():
    from engine.common import isolate_numbers
    out = isolate_numbers('<em style="width:5%">5% من 2025–2030</em><a href="https://x.org/3%D8%A9">3.39%</a>')
    assert 'style="width:5%"' in out and "https://x.org/3%D8%A9" in out
    assert out.count("<bdi") == 3 and ">5%</bdi>" in out and ">2025–2030</bdi>" in out
    assert isolate_numbers("ص 155–194.").endswith(">155–194</bdi>.")


def test_project_file_wording_and_weeks():
    text = " ".join(x for row in creative.plan(_id("visual merchandiser")) for x in row).replace("\u00a0", " ")
    assert "نموذجًا أوليًا صغيرًا" in text and "نموذجًا أول " not in text
    assert "الأسابيع 3 إلى 5" in text and "–" not in text
    page = creative.dossier_html({"path": _id("visual merchandiser"), "place": "المنيا", "name": "", "problem": "", "idea": "", "unique": "",
                                  "markets": ["arab"], "start": 5000, "price": 250, "cost": 150})
    assert '<bdi class="num" dir="ltr">5%</bdi> من الناتج المحلي' in page and "\u2060" not in page


def test_home_speaks_to_everyone_and_sidebar_is_closed():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=60).run()
    text = " ".join(h.body for h in app.get("html")) + " ".join(b.label for b in app.button)
    assert not app.exception and "للجامعات" in _menus(app)
    assert "ابنك" not in text and "بالدليل" not in text and not app.sidebar.children
    assert 'initial_sidebar_state="collapsed"' in (config.ROOT / "app.py").read_text(encoding="utf-8")


def test_evidence_page_numbers_come_from_the_files():
    import pandas as pd
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=60)
    app.session_state["page"] = "evidence"
    text = " ".join(h.body for h in app.run().get("html"))
    size = atlas.size()
    assert all(f"{size[k]:,}" in text for k in ("jobs", "skills", "tools")) and "2,958" not in text and "occupational-outlook.mped.gov.eg" in text
    assert "لم نجد توقعات" not in text


# ---------- القائمة والشعار (5.3) ----------
def test_jobs_button_is_always_in_the_bar_and_ads_reach_home():
    app = _open("home")
    assert any(b.key == "nav_board" and b.label == "وظائف متاحة" for b in app.button) and "وظائف متاحة الآن" not in _page(app)
    store.publish([{"title": "مصمم"}])
    app.run()
    assert "وظائف متاحة الآن" in _page(app)
    next(b for b in app.button if b.key == "nav_board").click().run()
    assert app.session_state["page"] == "board" and "عدد الإعلانات: 1" in " ".join(c.value for c in app.caption)


def test_sources_and_plans_stay_reachable():
    app = _open("home")
    next(b for b in app.button if b.key == "foot_sources").click().run()
    assert app.session_state["page"] == "evidence" and not app.exception
    app = _open("plans")
    assert (app.session_state["page"], app.session_state["campus"]) == ("university", "الاشتراكات")


def test_every_printed_file_carries_the_static_logo():
    import careers
    from engine import brand
    import way
    job = atlas.by_english("video and motion picture director")
    result = curriculum_gap.analyze("تحليل البيانات", "0322", {}, future.skill_demand_map())
    sheet = program.analyze(pd.DataFrame({"المقرر": ["أ"], "الوصف": ["تحليل البيانات"]}), "0322", future.skill_demand_map())
    pages = [way.plan_html(job, [], way.stages(job, set()), 6), careers.passport_html(passport.empty()), views.guide_html(2027),
             creative.hub_html("جامعة", [job["id"]]), curriculum_gap.report_html(result, "مقرر", "", "evidence"), program.report_html(sheet, "برنامج", "جامعة"),
             creative.dossier_html({**places.example("المنيا", "film_tv"), "path": job["id"], "place": "المنيا", "markets": ["local"]})]
    assert all(page.count(brand.lockup()) == 1 and "@keyframes" not in page for page in pages)


def test_logo_is_self_contained_and_respects_reduced_motion():
    import xml.dom.minidom
    from engine import brand
    for svg in (brand.lockup(), brand.word(), brand.mark(), brand.mark(dark=True)):
        xml.dom.minidom.parseString(svg)
        assert svg.count("http") == 1 and "<text" not in svg and "anim" not in svg  # لا خط خارجي ولا رابط ولا حركة
    css = (config.ROOT / "assets" / "style.css").read_text(encoding="utf-8")
    assert "@media (prefers-reduced-motion:reduce) { .logo .turn, .hero .orbit { animation:none !important; } }" in css
    assert config.BRAND_OPTIONS == [config.BRAND_NAME] == ["نواة"]
