"""الوظائف الخارجية وكشف المهارات: تعمل عند توفر الخدمة، ولا تعطل الصفحة عند غيابها."""
import time

import pytest
import requests

import config
from engine import careerjet, cvsheet, passport, remote, store

SECRET = "careerjet-key-123456"


class Reply:
    def __init__(self, status, body=None):
        self.status_code, self.body = status, body

    def json(self):
        if self.body is None:
            raise ValueError("not json")
        return self.body


class Web:
    """شبكة مزيفة تسجل الطلبات."""

    def __init__(self, *replies, delay=0):
        self.replies, self.calls, self.delay = list(replies), [], delay

    def get(self, url, **kw):
        self.calls.append((url, kw))
        time.sleep(self.delay)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply


def _job(n=1, **more):
    return {"title": f"Data Analyst {n}", "companyName": "Acme <b>", "excerpt": "Work with <i>data</i>", "applicationLink": f"https://himalayas.app/companies/acme/jobs/{n}",
            "employmentType": "Full Time", "seniority": ["Entry-level"], "minSalary": 30000, "maxSalary": 50000, "currency": "USD", "locationRestrictions": [],
            "pubDate": int(time.time()) - 86400, "expiryDate": int(time.time()) + 86400, **more}


@pytest.fixture(autouse=True)
def clean(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "APP_DB", tmp_path / "app.db")
    store.use("")
    for memory in (remote._memory, remote._resting, remote._running):
        memory.clear()
    yield
    for task in list(remote._running.values()):  # لا يعبر طلب خلفي من اختبار إلى التالي
        task.result(timeout=10)


ROWS = {  # رد صغير على شكل كل مصدر. يوم النشر أمس
    "jobicy": lambda: {"jobs": [{"jobTitle": "Content Writer", "companyName": "Jx", "url": "https://jobicy.com/1", "jobGeo": "Anywhere", "jobExcerpt": "Write", "jobType": ["Full-Time"], "pubDate": _iso(), "salaryMin": 10, "salaryMax": 20, "salaryCurrency": "USD", "salaryPeriod": "hourly"},
                                {"jobTitle": "US Only", "companyName": "Jx", "url": "https://jobicy.com/2", "jobGeo": "USA", "pubDate": _iso()}]},
    "remotive": lambda: {"jobs": [{"title": "Data Engineer", "company_name": "Rv", "url": "https://remotive.com/1", "candidate_required_location": "EMEA", "description": "<p>About us</p><p>We are great</p><p>Requirements</p><p>" + "SQL pipelines and dashboards " * 4 + "</p>", "publication_date": _iso()[:19], "job_type": "full_time"}]},
    "remoteok": lambda: [{"legal": "link back"}, {"position": "Designer", "company": "Ok", "url": "https://remoteok.com/1", "location": "Worldwide", "epoch": int(time.time()) - 86400}, {"position": "No place", "company": "Ok", "url": "https://remoteok.com/2", "location": "", "epoch": int(time.time())}],
    "greenhouse": lambda: {"jobs": [{"title": "Support Engineer", "absolute_url": "https://gh.com/1", "location": {"name": "Home based - Africa"}, "first_published": _iso()}]}}
RSS = """<rss><channel><item><title>Acme Co: Marketing Manager</title><region>Anywhere in the World</region><link>https://weworkremotely.com/1</link><type>Full-Time</type><pubDate>{}</pubDate><description>&lt;p&gt;Grow&lt;/p&gt;</description></item></channel></rss>"""


def _iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - 86400))


class All(Web):
    """كل المصادر معًا. down: أسماء مواقع لا ترد."""

    def __init__(self, himalayas=None, down=(), delay=0):
        super().__init__(himalayas or Reply(200, {"jobs": []}), delay=delay)
        self.down = down

    def get(self, url, **kw):
        if "himalayas" in url and "himalayas" not in self.down:
            return super().get(url, **kw)
        self.calls.append((url, kw))
        time.sleep(self.delay)
        if any(d in url for d in self.down) or "all" in self.down:
            raise requests.ConnectionError("down")
        if "weworkremotely" in url:
            reply = Reply(200)
            reply.text = RSS.format(time.strftime("%a, %d %b %Y %H:%M:%S +0000", time.gmtime(time.time() - 86400)))
            return reply
        return Reply(200, next(make() for name, make in ROWS.items() if name in url))


def _serve(monkeypatch, web):
    real = remote.fetch
    monkeypatch.setattr(remote, "fetch", lambda key: real(key, session=web))
    return web


OTHERS = ["jobicy", "remotive.com", "remoteok", "weworkremotely", "greenhouse"]


def _open(page, **state):
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=60)
    app.session_state["page"] = page
    for key, value in state.items():
        app.session_state[key] = value
    return app.run()


def _page(app):
    return " ".join(h.body for h in app.get("html") if "<style>" not in h.body)


def test_himalayas_jobs_are_clean_cached_and_keep_the_apply_link(monkeypatch):
    web = _serve(monkeypatch, All(Reply(200, {"jobs": [_job(1), _job(2, expiryDate=5), _job(3, applicationLink="javascript:alert(1)"), "x", {}]}), down=OTHERS))
    found = remote.jobs("EG", "data")
    assert found["live"] and [r["link"] for r in found["rows"]] == ["https://himalayas.app/companies/acme/jobs/1"] and found["sources"] == {"Himalayas": 1}  # المنتهي والرابط الخبيث لا يظهران
    row = found["rows"][0]
    assert row["company"] == "Acme" and row["text"] == "Work with data" and row["level"] == "مبتدئ" and "30,000–50,000 USD في السنة" == row["salary"]
    remote.jobs("EG", "data")
    asked = [c for c in web.calls if "himalayas" in c[0]]
    assert len(asked) == 1 and asked[0][1]["params"]["country"] == "EG"


def test_every_source_is_read_and_filtered_by_place(monkeypatch):
    _serve(monkeypatch, All(Reply(200, {"jobs": [_job()]})))
    egypt, saudi = remote.jobs("EG"), remote.jobs("SA")
    assert {"Himalayas", "Jobicy", "Remotive", "Remote OK", "We Work Remotely", "GitLab"} <= set(egypt["sources"])
    titles = {r["title"] for r in egypt["rows"]}
    assert "US Only" not in titles and "No place" not in titles and {"Marketing Manager", "Support Engineer"} <= titles
    assert "Support Engineer" not in {r["title"] for r in saudi["rows"]}  # «أفريقيا» لا تشمل السعودية
    row = {r["title"]: r for r in egypt["rows"]}
    assert row["Marketing Manager"]["company"] == "Acme Co" and "great" not in row["Data Engineer"]["text"] and row["Content Writer"]["salary"] == "10–20 USD في الساعة"
    assert {r["title"] for r in remote.jobs("EG", "writer")["rows"]} == {"Content Writer", "Data Analyst 1"}


def test_same_job_from_two_sources_shows_once_and_company_page_wins(monkeypatch):
    _serve(monkeypatch, All(Reply(200, {"jobs": [_job(title="Support Engineer", companyName="GitLab")]})))
    same = [r for r in remote.jobs("EG")["rows"] if r["title"] == "Support Engineer" and r["company"] == "GitLab"]
    assert len(same) == 1 and same[0]["source"] == "GitLab"


@pytest.mark.parametrize("place,egypt", [("Worldwide", True), ("USA", False), ("EMEA", True), ("Europe", False), ("South Africa", False), ("Home based - Africa", True), ("", False), ("Anywhere in the US", False), ("Jordan, Egypt", True), ("Remote", False)])
def test_open_to_reads_the_place_literally(place, egypt):
    assert remote.open_to(place, "EG") == egypt


@pytest.mark.parametrize("reply", [requests.ConnectionError("x"), requests.Timeout("x"), Reply(500), Reply(429), Reply(200), Reply(200, {"jobs": "x"}), Reply(200, [])])
def test_remote_failure_never_raises_and_rests_before_retrying(monkeypatch, reply):
    web = _serve(monkeypatch, All(reply, down=OTHERS))
    for _ in range(3):
        assert remote.jobs("SA") == {"rows": [], "sources": {}, "when": 0, "live": False}
    assert len(web.calls) == 9  # طلب واحد لكل مصدر، ثم راحة


def test_slow_services_do_not_hold_the_page(monkeypatch):
    _serve(monkeypatch, All(Reply(200, {"jobs": [_job()]}), delay=1))
    start = time.time()
    assert remote.jobs("EG", wait=.2)["rows"] == [] and time.time() - start < .9
    for task in list(remote._running.values()):
        task.result(timeout=10)
    assert len(remote.jobs("EG", wait=.2)["rows"]) > 5  # اكتملت في الخلفية


def test_refresh_keeps_working_after_a_very_fast_reply(monkeypatch):
    web, key = _serve(monkeypatch, All(Reply(200, {"jobs": [_job()]}), down=OTHERS)), ("Himalayas", "EG", "")
    for turn in range(1, 4):
        remote.jobs("EG")
        remote._running[key].result(timeout=5)
        assert sum("himalayas" in c[0] for c in web.calls) == turn
        remote._memory[key] = (1, remote._memory[key][1])  # صارت قديمة


def test_last_good_copy_survives_restart_and_failure(monkeypatch):
    _serve(monkeypatch, All(Reply(200, {"jobs": [_job()]}), down=OTHERS))
    remote.jobs("EG")
    with store._db() as db:
        db.execute("UPDATE feeds SET saved=?", (time.time() - 2 * 86400,))
    remote._memory.clear()  # إعادة تشغيل التطبيق
    monkeypatch.setattr(remote, "fetch", lambda *a: (_ for _ in ()).throw(requests.ConnectionError()))
    found = remote.jobs("EG")
    assert len(found["rows"]) == 1 and not found["live"] and found["when"]


def test_jobs_page_survives_a_dead_service_and_keeps_local_jobs_first(monkeypatch):
    monkeypatch.setattr(remote, "fetch", lambda *a: (_ for _ in ()).throw(RuntimeError("boom")))
    import views
    store.publish([{"title": "محاسب", "company": "شركة النيل", "place": "المنيا", "text": "خبرة سنة"}])
    app = _open("board")
    assert not app.exception and "شركة النيل" in _page(app) and [t.label for t in app.tabs] == [views.LOCAL, views.REMOTE, views.PULSE, views.EMPLOYER]
    app = _open("board", board_tab=views.REMOTE)
    page = _page(app)
    assert not app.exception and "لا ترد الآن" in page and "himalayas.app" in page and "boom" not in page


def test_remote_tab_shows_sources_apply_link_and_clean_cards(monkeypatch):
    import views
    _serve(monkeypatch, All(Reply(200, {"jobs": [_job(1, title="Oddly Named Role <script>")]})))
    app = _open("board", board_tab=views.REMOTE)
    page = _page(app)
    assert not app.exception and "https://himalayas.app/companies/acme/jobs/1" in page and "<script>" not in page and "JobPosting" not in page
    assert "لا دليل بعد" not in page and '<p class="en" dir="ltr">' in page and "30,000–50,000" in page and "نُشرت أمس" in page
    assert all(home in page for home in ("https://remotive.com", "https://remoteok.com", "https://jobicy.com", "https://weworkremotely.com")) and "nofollow" not in page


def test_careerjet_request_follows_the_contract():
    job = {"title": "محاسب", "company": "شركة", "locations": "القاهرة", "description": "<b>خبرة</b>", "url": "https://jobviewtrack.com/x", "salary": ""}
    web = Web(Reply(400), Reply(200, {"type": "JOBS", "hits": 7, "jobs": [job, {"title": ""}, 5]}))
    found = careerjet.search("محاسب", "EG", SECRET, "41.33.1.1", "Mozilla/5.0", "https://nawa.streamlit.app/", session=web)
    url, sent = web.calls[1]
    assert url == careerjet.URL and sent["auth"] == (SECRET, "") and sent["params"]["user_ip"] == "41.33.1.1" and sent["headers"]["Referer"].startswith("https://")
    assert [c[1]["params"]["locale_code"] for c in web.calls] == ["ar_EG", "en_EG"] and SECRET not in url + str(sent["params"])
    assert found["total"] == 7 and len(found["ads"]) == 1 and found["ads"][0]["text"] == "خبرة"


@pytest.mark.parametrize("reply", [Reply(403), Reply(401), Reply(400), Reply(500), Reply(200), requests.Timeout(SECRET)])
def test_careerjet_errors_are_safe(reply):
    with pytest.raises(careerjet.CareerjetError) as error:
        careerjet.search("x", "EG", SECRET, "41.33.1.1", "UA", session=Web(reply))
    assert SECRET not in str(error.value)


def test_careerjet_never_invents_a_visitor_address():
    assert careerjet.visitor_ip(None, "10.0.0.1, 41.33.1.1") == "41.33.1.1" and careerjet.visitor_ip("127.0.0.1", "x", None) == ""
    web = Web(Reply(200, {"jobs": []}))
    with pytest.raises(careerjet.CareerjetError):
        careerjet.search("x", "EG", SECRET, "", "UA", session=web)
    assert not web.calls


def test_adding_a_key_is_enough_to_open_live_search(monkeypatch):
    import views
    assert views.SEARCH not in [t.label for t in _open("board").tabs]
    for name in ("CAREERJET_API_KEY", "JOOBLE_API_KEY_EG"):
        with monkeypatch.context() as env:
            env.setenv(name, SECRET)
            app = _open("board", board_tab=views.SEARCH)
            assert not app.exception and any(t.key == "live_words" for t in app.text_input)
            assert ("عنوان IP" in " ".join(c.value for c in app.caption)) == name.startswith("CAREERJET")
            assert SECRET not in _page(app)


def test_live_search_shows_results_from_both_sources(monkeypatch):
    import views
    from engine import jooble
    monkeypatch.setenv("CAREERJET_API_KEY", SECRET)
    monkeypatch.setenv("JOOBLE_API_KEY_EG", SECRET)
    ad = {"title": "محاسب أول", "company": "أ", "place": "القاهرة", "text": "", "salary": "", "link": "https://a.com/1", "source": "Careerjet"}
    monkeypatch.setattr(careerjet, "search", lambda *a, **k: {"total": 1, "ads": [ad]})
    monkeypatch.setattr(jooble, "search", lambda *a, **k: (_ for _ in ()).throw(jooble.JoobleError("تجاوزت الحد")))
    app = _open("board", board_tab=views.SEARCH)
    next(t for t in app.text_input if t.key == "live_words").input("محاسب")
    next(b for b in app.button if b.label == "ابحث").click().run()
    assert not app.exception and "محاسب أول" in _page(app) and "https://a.com/1" in _page(app)  # عطل مصدر لا يخفي الآخر


# ---------- كشف المهارات ----------
def _holder():
    return {**passport.empty(), "name": "منى <b>", "name_en": "Mona", "goal": "محلل بيانات", "skills": ["تحليل البيانات", "مهارة نادرة"], "levels": {"تحليل البيانات": 2},
            "proofs": [{"title": "تحليل مبيعات", "title_en": "Sales analysis", "link": "https://a.com/x", "kind": "project", "skills": ["تحليل البيانات"]}]}


def test_skills_sheet_is_bilingual_and_says_it_is_self_declared():
    page = cvsheet.html(_holder())
    arabic, english = page.split('<section lang="en"')
    assert cvsheet.DECLARED[0] in arabic and cvsheet.DECLARED[1] in english and "<b>منى" not in page and "منى &lt;b&gt;" in page
    assert "Data analysis" in english and "Intermediate" in english and "Sales analysis" in english and "Data analyst" in english and "تحليل مبيعات" in arabic
    assert cvsheet.DECLARED[1] not in cvsheet.html(_holder(), (0,))


def test_unknown_skill_asks_for_english_instead_of_inventing_it():
    data = passport.clean(_holder())
    assert cvsheet.missing_english(data) == ["مهارة نادرة"]
    data["english"] = {"مهارة نادرة": "Rare skill"}
    assert cvsheet.missing_english(data) == [] and "Rare skill" in cvsheet.html(data)


def test_old_passport_codes_still_open():
    import base64
    import json
    import zlib
    old = {"name": "أ", "goal": "", "skills": ["SQL"], "done": [], "proofs": [{"title": "قديم", "link": ""}], "trials": {}}
    code = passport.PREFIX + base64.urlsafe_b64encode(zlib.compress(json.dumps(old).encode())).decode()
    data = passport.unpack(code)
    assert data["proofs"][0]["title"] == "قديم" and data["levels"] == {} and "قديم" in cvsheet.html(data)


def test_passport_page_builds_the_sheet_and_imports_marked_skills():
    from engine import atlas
    app = _open("passport", knows={int(atlas.must(atlas.by_english("accountant"), 1)[0]["id"])})
    next(b for b in app.button if b.key == "pp_marked").click().run()
    assert not app.exception and len(app.session_state["passport"]["skills"]) == 1
    skill = app.session_state["passport"]["skills"][0]
    next(t for t in app.text_input if t.key == "pp_title").input("تدريب مكتب محاسبة")
    next(m for m in app.multiselect if m.key == "pp_for").select(skill)
    next(b for b in app.button if b.label == "أضف الدليل").click().run()
    assert not app.exception and app.session_state["passport"]["proofs"][0]["skills"] == [skill] and "1 لها دليل" in _page(app).replace("مهارة واحدة من ", "")
