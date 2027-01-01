"""مستودع الوظائف: قراءة المصادر الأربعة، وإخفاء المنتهي، وبقاء الإحصاء، وصفحتا الوظائف والنبض."""
import json
from datetime import date, timedelta

import pytest
import requests

import config
from engine import adskills, market, store

NOW = date.today()
day = lambda n: (NOW + timedelta(days=n)).isoformat()
BODY = "<p>2-3 years experience. Advanced Excel and financial reporting, IFRS. Fluent in English. Call 01001234567</p>"


class Reply:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body


def posting(n, name="Accountant", country="eg", closes=day(20), posted=day(-3), **more):
    return {"id": str(n), "name": name, "releasedDate": posted + "T10:00:00.000Z", "unpublishOn": closes and closes + "T20:00:00.000Z", "location": {"city": "Cairo", "country": country},
            "company": {"name": "AccorHotel"}, "experienceLevel": {"label": "Entry Level"},
            "customField": [{"fieldLabel": "Hotel Region MEA SPAC", "valueLabel": "Novotel Cairo Airport"}, {"fieldLabel": "Hiring Manager", "valueLabel": "Secret Person"}], **more}


class Net:
    """يحاكي الواجهات الأربع. ads تتغير بين مرة وأخرى."""

    def __init__(self, ads=(), down=()):
        self.ads, self.down, self.calls = list(ads), set(down), []

    def get(self, url, params=None, **kw):
        self.calls.append((url, params))
        if any(d in url or d == (params or {}).get("country") for d in self.down):
            raise requests.ConnectionError("down")
        if "smartrecruiters" in url and url.endswith("/postings"):
            mine = [p for p in self.ads if p["location"]["country"] == params["country"]]
            return Reply({"totalFound": len(mine), "content": mine[params["offset"]:params["offset"] + 100]})
        if "smartrecruiters" in url:
            return Reply({"jobAd": {"sections": {"companyDescription": {"text": "We love Python"}, "jobDescription": {"text": BODY}, "qualifications": {"text": "SAP"}, "additionalInformation": {"text": "<p>award-winning training and development programs, sustainable solutions</p><p>Languages: Arabic speakers</p>"}}}})
        if "greenhouse" in url:
            return Reply({"jobs": [{"id": 5, "title": "Junior Data Analyst", "location": {"name": "Cairo, Egypt"}, "absolute_url": "https://x.com/5", "first_published": day(-2) + "T01:00:00-05:00", "content": "&lt;p&gt;SQL &amp;amp; Power BI&lt;/p&gt;"},
                                   {"id": 6, "title": "Recruiter", "location": {"name": "Bucharest, Romania"}, "absolute_url": "https://x.com/6", "first_published": day(-2)}, {"id": 7, "title": "Bad", "location": None, "absolute_url": "javascript:1"}]})
        if "lever" in url:
            return Reply([{"id": "a", "text": "DevOps Engineer", "categories": {"location": "Cairo / Tashkent / Remote"}, "hostedUrl": "https://y.com/a", "createdAt": 1798700000000, "descriptionPlain": "Kubernetes and Terraform", "lists": [{"text": "Need", "content": "<li>Linux</li>"}]}])
        return Reply({"jobs": [{"shortcode": "Z", "title": "Senior Accountant", "country": "Jordan", "city": "Amman", "url": "https://z.com/Z", "published_on": day(-5), "experience": "", "description": "<p>IFRS and tax</p>"}]})


ACCOR = [("smartrecruiters", "AccorHotel", "Accor")]
ALL = ACCOR + [("greenhouse", "careem", "Careem"), ("lever", "soum", "Soum"), ("workable", "foodics", "Foodics")]


def test_all_four_sources_become_one_clean_shape():
    status = market.refresh(ALL, Net([posting(1), posting(2, country="ro")]))
    ads = {a["company"]: a for a in market.ads()}
    assert set(ads) == {"Novotel Cairo Airport", "Careem", "Soum", "Foodics"} and all(status.values())
    a = ads["Novotel Cairo Airport"]
    assert a["closes"] == day(20) and a["city"] == "Cairo" and a["country"] == "eg" and a["field"] == "finance" and a["years"] == 2 and a["level"] == "mid"
    assert {"Excel", "معايير IFRS", "SAP وأنظمة ERP", "اللغة الإنجليزية"} <= set(a["skills"]) and not {"Python", "التدريب والتطوير", "الاستدامة والبيئة"} & set(a["skills"])  # وصف الشركة وقوالبها ليست متطلبات
    assert "اللغة العربية" in a["skills"]  # شرط اللغة يُقرأ أينما كُتب
    assert "01001234567" not in a["text"] and "Secret" not in json.dumps(a) and a["link"].startswith("https://jobs.smartrecruiters.com/AccorHotel/1")
    assert ads["Careem"]["skills"][:2] == ["SQL", "Power BI"] and ads["Careem"]["level"] == "entry" and ads["Foodics"]["country"] == "jo" and "Linux" in ads["Soum"]["skills"]


@pytest.mark.parametrize("closes,posted,shown", [(day(0), day(-200), True), (day(-1), day(-3), False), ("", day(-market.MAX_AGE), True), ("", day(-market.MAX_AGE - 1), False), ("", "2023-05-23", False)])
def test_expired_and_stale_ads_never_show(closes, posted, shown):
    market.refresh(ACCOR, Net([posting(1, closes=closes, posted=posted)]))
    assert bool(market.ads()) == shown


def test_expiry_is_checked_at_display_time_not_only_on_refresh():
    market.refresh(ACCOR, Net([posting(1, closes=day(3))]))
    ad = market.ads()[0]
    assert market.is_open(ad, NOW + timedelta(days=3)) and not market.is_open(ad, NOW + timedelta(days=4))


def _yesterday():
    with store._db() as db:
        db.execute("UPDATE ads SET last_seen=?, first_seen=?", (day(-1), day(-1)))


def test_removed_ads_close_but_stay_for_statistics_and_reopen_if_back():
    market.refresh(ACCOR, Net([posting(1), posting(2, "Chef")]))
    _yesterday()
    market.refresh(ACCOR, Net([posting(1)]))
    assert [a["title"] for a in market.ads()] == ["Accountant"] and store._read("SELECT COUNT(*) AS n FROM ads")[0]["n"] == 2
    market.refresh(ACCOR, Net([posting(1), posting(2, "Chef")]))
    assert len(market.ads()) == 2


def test_partial_failure_keeps_previous_ads():
    market.refresh(ACCOR, Net([posting(1), posting(2, "Chef", "sa")]))
    _yesterday()
    market.refresh(ACCOR, Net([posting(1)], down=["sa"]))  # دولة واحدة لا ترد
    assert len(market.ads()) == 2
    assert market.refresh(ACCOR, Net(down=["smartrecruiters"])) == {"smartrecruiters:AccorHotel": None} and len(market.ads()) == 2


def test_known_ads_are_not_read_twice_and_details_are_not_lost():
    net = Net([posting(1)])
    market.refresh(ACCOR, net)
    reads = sum(u.endswith("/1") for u, _ in net.calls)
    market.refresh(ACCOR, net)
    assert reads == 1 == sum(u.endswith("/1") for u, _ in net.calls) and "Excel" in market.ads()[0]["skills"]


def test_ads_read_with_an_older_method_are_read_again():
    net = Net([posting(1)])
    market.refresh(ACCOR, net)
    with store._db() as db:
        db.execute("UPDATE ads SET detailed=1, skills='[]'")
    market.refresh(ACCOR, net)
    assert "Excel" in market.ads()[0]["skills"] and market.ads()[0]["detailed"] == market.VERSION


def test_reliefweb_needs_an_approved_name_and_ashby_and_recruitee_are_read(monkeypatch):
    assert market.RELIEF not in market.boards()
    market.use("nawa-app")
    assert market.boards()[-1] == market.RELIEF
    bodies = {"reliefweb": {"data": [{"id": "9", "fields": {"title": "Protection Officer", "url": "https://reliefweb.int/job/9", "body-html": "<p>Requirements</p><p>Fluent in English and Arabic, project management and budgeting experience</p>", "source": [{"shortname": "UNHCR"}],
                                       "country": [{"iso3": "ken"}, {"iso3": "egy"}], "city": [{"name": "Cairo"}], "date": {"created": day(-1) + "T00:00:00+00:00", "closing": day(9) + "T00:00:00+00:00"}, "experience": [{"name": "0-2 years"}]}}]},
              "ashbyhq": {"jobs": [{"id": "t", "title": "Phone Support Agent", "address": {"postalAddress": {"addressCountry": "Egypt", "addressLocality": "Cairo"}}, "jobUrl": "https://jobs.ashbyhq.com/thndr/t", "publishedAt": day(-1) + "T00:00:00Z", "descriptionHtml": "<h1>Who Are We?</h1><p>smart SAP tech</p><h1>What You'll Need</h1><p>phone support with spoken communication in Arabic and English</p>"}]},
              "recruitee": {"offers": [{"id": 4, "title": "Trainer", "country_code": "SA", "city": "Riyadh", "careers_url": "https://x.recruitee.com/o/4", "published_at": day(-1) + " 10:00:00 UTC", "close_at": None, "description": "<p>x</p>", "requirements": "<p>Design training programs and workshops for business teams across the region</p>"}]}}
    class One:
        def get(self, url, params=None, **kw):
            return Reply(next(v for k, v in bodies.items() if k in url))
    status = market.refresh([market.RELIEF, ("ashby", "thndr", "Thndr"), ("recruitee", "astrolabs", "AstroLabs")], One())
    ads = {a["title"]: a for a in market.ads()}
    assert all(status.values()) and ads["Protection Officer"]["company"] == "UNHCR" and ads["Protection Officer"]["country"] == "eg" and ads["Protection Officer"]["closes"] == day(9) and ads["Protection Officer"]["level"] == "entry"
    assert "SAP وأنظمة ERP" not in ads["Phone Support Agent"]["skills"] and "خدمة العملاء" in ads["Phone Support Agent"]["skills"] and ads["Trainer"]["country"] == "sa"
    market.use("")


def test_boilerplate_is_dropped_but_requirements_stay():
    text = adskills.focus("<h2>About us</h2><p>We sell SAP and sustainability.</p><h2>Requirements</h2><ul><li>Python</li><li>Regulatory compliance reporting for the group and its partners</li></ul><h2>Benefits</h2><p>Training programs, Excel courses</p>"
                          "<p>We are an equal opportunity employer, recruitment process is secure.</p>")
    assert adskills.skills(text) == ["Python", "الامتثال"] and adskills.field("Quality Engineer", ["اختبار البرمجيات"]) == "tech" and adskills.field("Quality Engineer") == "safety"


def test_same_ad_twice_shows_once_and_many_pages_are_read():
    market.refresh(ACCOR, Net([posting(n) for n in range(130)] + [posting(900, "Chef")]))
    assert len(market.ads()) == 2 and store._read("SELECT COUNT(*) AS n FROM ads")[0]["n"] == 131


def test_start_runs_once_then_rests_after_total_failure(monkeypatch):
    monkeypatch.undo()
    monkeypatch.setattr(config, "APP_DB", config.ROOT / "data" / "app" / "never.db")
    calls = []
    monkeypatch.setattr(market, "updated", lambda: (0.0, {}))
    monkeypatch.setattr(market, "refresh", lambda: calls.append(1) or {"x": None})
    market._state.update(thread=None, rest=0.0)
    assert market.start()
    market._state["thread"].join(5)
    assert not market.start() and calls == [1]
    market._state.update(thread=None, rest=0.0)


def test_skill_reader_counts_only_what_is_written():
    read = adskills.skills
    assert read("You will excel in your career and go the extra mile in Germany") == []
    assert "Java" not in read("JavaScript developer") and "JavaScript" in read("JavaScript developer") and "اللغة الألمانية" in read("German speaker")
    assert "المحاسبة" in read("خبرة في المحاسبة والقيود") and adskills.known("اكسل") == "Excel" and adskills.known("طبخ الفضاء") is None
    assert adskills.years("10 years in business. Minimum 3+ years of experience") in (3, 10) and adskills.years("founded 25 years ago") is None
    assert adskills.level("Senior Product Specialist", "Entry Level") == "senior" and adskills.level("Graduate Trainee", "", 5) == "entry"


@pytest.mark.parametrize("title,field", [("Assistant Chief Steward", "hospitality"), ("HSE Manager", "safety"), ("Accountant-ERP", "finance"), ("Talent Acquisition Specialist", "hr"), ("Backend Engineer", "tech"),
                                         ("Civil Engineer", "engineering"), ("Key Account Manager", "sales"), ("Legal Counsel", "law"), ("مدرس رياضيات", "education"), ("Xyz", "other")])
def test_field_from_title(title, field):
    assert adskills.field(title) == field


def _open(**state):
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=60)
    for key, value in {"page": "board", **state}.items():
        app.session_state[key] = value
    app.run()
    assert not app.exception
    return app, " ".join(h.body for h in app.get("html") if "<style>" not in h.body)


def test_page_matches_skills_and_shows_what_is_missing():
    market.refresh(ALL, Net([posting(1, 'Accountant <script>alert(1)</script>')]))
    passport = __import__("engine.passport", fromlist=["x"]).empty()
    app, page = _open(passport={**passport, "skills": ["Excel", "مهارة غريبة"]})
    assert app.session_state["market_skills"] == ["Excel"] and "عندك 1 من" in page and "تعلّم هذه أولًا" in page and "<script>" not in page
    assert f"التقديم حتى {(NOW + timedelta(days=20)).strftime('%d/%m/%Y')}" in page and "بلا تاريخ إغلاق" in page
    app.selectbox(key="market_field").select("tech").run()
    page = " ".join(h.body for h in app.get("html"))
    assert "Junior Data Analyst" in page and "Senior Accountant" not in page


def test_page_and_pulse_say_so_when_there_is_no_data():
    import views
    assert "لا ترد الآن" in _open()[1] and "لا بيانات بعد" in _open(board_tab=views.PULSE)[1]


def test_pulse_counts_ads_and_states_its_limits():
    import views
    market.refresh(ACCOR, Net([posting(n, f"Accountant {n}") for n in range(12)]))
    now = market.pulse(market.ads())
    assert now["ads"] == now["read"] == 12 and dict(now["skills"])["Excel"] == 12
    page = _open(board_tab=views.PULSE)[1]
    assert "وليس السوق كله" in page and "Accor" in page and "100%" in page and "بعد 4 أسابيع" in page


def test_home_shows_collected_jobs():
    market.refresh(ALL, Net([posting(1)]))
    assert "Junior Data Analyst" in _open(page="home")[1]


@pytest.mark.parametrize("text,need", [("خبرة سنتين في المحاسبة", 2), ("خبرة لا تقل عن ثلاث سنوات", 3), ("خبرة ٥ سنوات", 5), ("خبرة من 3 إلى 5 سنوات", 3), ("سنة خبرة على الأقل", 1), ("خبرة عملية لمدة عامين", 2),
                                       ("لا يشترط خبرة", 0), ("بدون خبرة", 0), ("No experience required", 0), ("خبرة في المبيعات. مدة العقد سنة", None), ("محاسب عام بخبرة جيدة", None), ("تأسست الشركة عام 2010 وخبرة موظفينا كبيرة", None)])
def test_arabic_experience_is_read(text, need):
    assert adskills.years(text) == need
