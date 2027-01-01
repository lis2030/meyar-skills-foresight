"""بوابة أصحاب الأعمال: لا يظهر شيء قبل موافقة المشرف، ولا يخرج بريد الجهة، والتمييز له نهاية."""
import json
from datetime import date, timedelta

import pytest

import config
import employers
from engine import adskills, store

day = lambda n: (date.today() + timedelta(days=n)).isoformat()
TEXT = "المهام: إعداد القيود المحاسبية والتقارير المالية الشهرية.\nالمتطلبات: خبرة سنتين، وإجادة Excel، ومعرفة بضريبة القيمة المضافة، واللغة الإنجليزية."


def post(**more):
    return {"title": "محاسب عام", "kind": "وظيفة", "country": "eg", "city": "المنيا", "text": TEXT, "link": "https://nile.com/jobs/1", "closes": day(20), "field": "finance", "level": "mid", "skills": json.dumps(["Excel"]), "years": 2, **more}


def _open(admin=False, monkeypatch=None, **state):
    from streamlit.testing.v1 import AppTest
    import auth
    if admin:
        monkeypatch.setattr(auth, "is_admin", lambda: True)
        monkeypatch.setattr(auth, "sidebar_panel", lambda: None)
    app = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=60)
    for key, value in state.items():
        app.session_state[key] = value
    app.run()
    assert not app.exception
    return app


_page = lambda app: " ".join(h.body for h in app.get("html") if "<style>" not in h.body)
_press = lambda app, name: next(b for b in app.button if b.label == name or b.key == name).click().run()


def test_nothing_is_public_before_review_and_mail_never_leaves():
    who, code = store.add_employer("شركة النيل", "HR@nile.com", "https://nile.com")
    assert store.add_post(who, post()) == "ok" and store.add_post(who, post()) == "same" and store.public_posts() == []
    item = store.posts("waiting")[0]
    store.review_post(item["id"], True)
    shown = store.public_posts()[0]
    assert shown["company"] == "شركة النيل" and not shown["star"] and not {"email", "email_ok", "plan", "fingerprint"} & set(shown) and "nile.com" not in json.dumps({k: v for k, v in shown.items() if k not in ("link", "website")})
    assert store.employer(code)["id"] == who and store.employer("x" * 16) is None and store.employer(None) is None


def test_expired_rejected_and_withdrawn_posts_disappear():
    who, _ = store.add_employer("أ", "a@a.com")
    other, _ = store.add_employer("ب", "b@b.com")
    for n, closes in enumerate((day(5), day(-1), day(5), day(5))):
        store.add_post(who, post(title=f"وظيفة {n}", closes=closes))
    ids = [p["id"] for p in store.posts("waiting")][::-1]
    for i in ids[:3]:
        store.review_post(i, True)
    store.review_post(ids[3], False, "ناقص")
    assert store.withdraw_post(ids[2], other) == 0 and store.withdraw_post(ids[2], who) == 1  # لا يسحب إعلان غيره
    assert [p["title"] for p in store.public_posts()] == ["وظيفة 0"] and store.employer_posts(who)[0]["reason"] == "ناقص"
    assert store.delete_employer(who) == 1 and store.public_posts() == [] and store.posts("waiting") == []


def test_featured_goes_first_only_until_its_last_day():
    who, _ = store.add_employer("أ", "a@a.com")
    for n in range(3):
        store.add_post(who, post(title=f"وظيفة {n}"))
    first, second, third = [p["id"] for p in store.posts("waiting")][::-1]
    store.review_post(first, True, featured_until=day(3))
    store.review_post(second, True, featured_until=day(-1))
    store.review_post(third, True)
    shown = store.public_posts()
    assert shown[0]["title"] == "وظيفة 0" and [p["star"] for p in shown] == [True, False, False]
    assert {"plan", "plan_until"} <= set(store.employer(store.add_employer("ج", "c@c.com")[1]))  # جاهز للباقات


def test_waiting_list_has_a_ceiling(monkeypatch):
    monkeypatch.setattr(store, "MAX_WAITING", 1)
    who, _ = store.add_employer("أ", "a@a.com")
    assert store.add_post(who, post()) == "ok" and store.add_post(who, post(title="أخرى")) == "full"


def test_database_made_before_the_years_column_is_upgraded():
    import sqlite3
    who, code = store.add_employer("شركة النيل", "hr@nile.com")
    store.add_post(who, post())
    old = sqlite3.connect(":memory:")
    old.deserialize(store.backup())
    old.execute("ALTER TABLE posts DROP COLUMN years")
    old.commit()
    data = old.serialize()
    store.restore(data)
    assert store.posts("waiting")[0]["years"] is None and store.add_post(who, post(title="جديدة")) == "ok"
    path = sqlite3.connect(config.APP_DB)  # قاعدة قائمة على القرص من النسخة السابقة
    path.execute("ALTER TABLE posts DROP COLUMN years")
    path.commit()
    path.close()
    assert store.add_post(who, post(title="ثالثة")) == "ok" and store.posts("waiting")[0]["years"] == 2


def test_mixed_names_keep_their_order_and_review_text_is_escaped(monkeypatch):
    import openings
    assert openings._chip(".NET وC#") == '<bdi dir="ltr">.NET</bdi> و<bdi dir="ltr">C#</bdi>' and openings._chip("القيادة") == "القيادة"
    who, _ = store.add_employer("أ", "a@a.com")
    store.add_post(who, post(text=TEXT + "<script>x</script>"))
    page = _page(_open(True, monkeypatch, page="admin", admin_tab=":material/campaign: الإعلانات", landed=True))
    assert "سنتان على الأقل" in page and "&lt;script&gt;" in page and "<script>" not in page


def test_no_experience_needed_is_said_on_the_card():
    import openings
    who, _ = store.add_employer("أ", "a@a.com")
    store.add_post(who, post(years=0, level="entry"))
    store.review_post(store.posts("waiting")[0]["id"], True)
    assert "لا تشترط خبرة" in openings.card(openings.openings()[0], set())


def test_old_backup_does_not_erase_employers(tmp_path):
    import sqlite3
    old = sqlite3.connect(":memory:")
    old.executescript("CREATE TABLE jobs (id INTEGER PRIMARY KEY, title TEXT NOT NULL, company TEXT, place TEXT, kind TEXT, text TEXT, link TEXT, source TEXT, job TEXT, featured INTEGER, active INTEGER, posted TEXT, expires TEXT, fingerprint TEXT UNIQUE);"
                      "CREATE TABLE requests (id INTEGER PRIMARY KEY, name TEXT, institution TEXT, email TEXT, plan TEXT, note TEXT, created TEXT, done INTEGER);"
                      "CREATE TABLE subscriptions (id INTEGER PRIMARY KEY, institution TEXT, plan TEXT, code_hash TEXT UNIQUE, starts TEXT, expires TEXT, active INTEGER); CREATE TABLE mail (day TEXT PRIMARY KEY, sent INTEGER);")
    who, code = store.add_employer("شركة النيل", "hr@nile.com")
    store.add_post(who, post())
    store.restore(old.serialize())
    assert store.employer(code)["name"] == "شركة النيل" and len(store.posts("waiting")) == 1


@pytest.mark.parametrize("change,word", [({"title": "x"}, "المسمى"), ({"city": ""}, "المدينة"), ({"text": "قصير"}, "الوصف قصير"), ({"years": None}, "سنوات الخبرة"), ({"link": "javascript:x"}, "رابط")])
def test_bad_forms_are_explained(change, word):
    good = {**post(), "languages": []}
    assert employers.problems(good) == [] and word in employers.problems({**good, **change})[0]


def test_admin_sees_warnings():
    base = {**post(), "email": "x@gmail.com", "website": "", "email_ok": 0}
    assert len(employers.flags(base)) == 2 and employers.flags({**base, "email": "hr@nile.com", "email_ok": 1}) == []
    assert any("رسوم" in f for f in employers.flags({**base, "text": "على المتقدم دفع رسوم التسجيل 200 جنيه"}))
    assert any("لا يطابق" in f for f in employers.flags({**base, "email": "hr@other.com"}))


PASSWORD = "nile river boats"


def _company(name="شركة النيل", email="hr@nile.com", verified=False, **more):
    who, code = store.add_employer(name, email, "https://nile.com", password=PASSWORD, **more)
    if verified:
        store.verify_employer(who, True)
    return who, code, store.sign_in(email, PASSWORD)


def _fill(app, **values):
    for label, value in values.items():
        next(t for t in [*app.text_input, *app.text_area] if t.label.rstrip(" *") == label.replace("_", " ")).input(value)


@pytest.fixture(autouse=True)
def fresh_tries():
    store._tries.clear()


def test_password_is_never_stored_and_session_ends_when_it_changes():
    who, code, session = _company()
    saved = store._read("SELECT * FROM employers")[0]
    assert PASSWORD not in str(saved) and code not in str(saved) and store.account(session)["id"] == who and "pass" not in store.account(session)
    assert store.sign_in("HR@Nile.com ", PASSWORD) and store.sign_in("hr@nile.com", "wrong password") is None and store.sign_in("no@nile.com", PASSWORD) is None
    assert store.add_employer("منتحل", "hr@nile.com", password="another password") == (None, "")  # حساب واحد لكل بريد
    assert store.change_password(who, "wrong", "new password 1") is None
    fresh = store.change_password(who, PASSWORD, "new password 1")
    assert store.account(session) is None and store.account(fresh)["id"] == who
    store.delete_employer(who)
    assert store.account(fresh) is None


@pytest.mark.parametrize("session", [None, "x", {}, {"id": 1}, {"id": 1, "mark": ""}, {"id": 1, "mark": "0" * 24}, {"id": "1 OR 1=1", "mark": "x"}])
def test_made_up_sessions_open_nothing(session):
    _company()
    assert store.account(session) is None


def test_account_without_password_cannot_be_entered(monkeypatch):
    who, code = store.add_employer("قديمة", "old@nile.com")
    assert store.sign_in("old@nile.com", "") is None and store.sign_in("old@nile.com", "x") is None and store.account({"id": who, "mark": store._mark("")}) is None
    session, fresh = store.reset_password("old@nile.com", code, PASSWORD)  # من عنده كود قديم يصير له حساب
    assert store.account(session)["id"] == who and store.reset_password("old@nile.com", code, "x" * 12) == (None, "") and store.reset_password("other@nile.com", fresh, "x" * 12) == (None, "")
    monkeypatch.setattr(store, "_read", lambda *a: (_ for _ in ()).throw(store.StoreDown("x")))
    assert store.account(session) is None and store.sign_in("old@nile.com", PASSWORD) is None  # عطل القاعدة لا يفتح بابًا


def test_guessing_is_slowed_down():
    _company()
    store._tries.clear()
    for _ in range(store.TRIES):
        assert store.sign_in("hr@nile.com", "guess") is None
    assert store.sign_in("hr@nile.com", PASSWORD) is None
    store._tries["hr@nile.com"] = (store.TRIES, store._tries["hr@nile.com"][1] - store.REST - 1)
    assert store.sign_in("hr@nile.com", PASSWORD)


def test_admin_can_issue_a_recovery_code():
    who, code, _ = _company()
    fresh = store.new_recovery(who)
    assert store.reset_password("hr@nile.com", code, "x" * 12) == (None, "") and store.reset_password("hr@nile.com", fresh, "another one 2")[0]


def test_owner_manages_only_his_posts():
    who, _, _ = _company()
    other, _, _ = _company("ب", "b@b.com")
    store.add_post(who, post())
    i = store.posts("waiting")[0]["id"]
    assert store.pause_post(i, who, False) == 0 and store.renew_post(i, who, day(40)) == 0  # لم يُنشر بعد فلا يتخطى المراجعة
    store.review_post(i, True, featured_until=day(9))
    assert store.pause_post(i, other, True) == 0 and store.renew_post(i, other, day(40)) == 0 and store.edit_post(i, other, post(title="سرقة")) == "gone"
    assert store.pause_post(i, who, True) == 1 and store.public_posts() == [] and store.pause_post(i, who, False) == 1 and len(store.public_posts()) == 1
    assert store.renew_post(i, who, day(0)) == 0 and store.renew_post(i, who, day(200)) == 0 and store.renew_post(i, who, day(60)) == 1 and store.public_posts()[0]["closes"] == day(60)
    with store._db() as db:
        db.execute("UPDATE posts SET closes=?", (day(-3),))
    assert employers.state_of(store.employer_posts(who)[0])[0] == "انتهى موعده" and store.renew_post(i, who, day(30)) == 1 and len(store.public_posts()) == 1


def test_edit_returns_to_review_unless_verified_and_never_revives_a_rejected_post():
    who, _, _ = _company()
    store.add_post(who, post())
    store.add_post(who, post(title="أخرى"))
    second, first = [p["id"] for p in store.posts("waiting")]
    store.review_post(first, True)
    assert store.edit_post(first, who, post(title="أخرى")) == "same" and store.edit_post(first, who, post(city="ملوي")) == "ok" and store.public_posts() == []
    store.review_post(first, True)
    assert store.edit_post(first, who, post(city="سمالوط"), publish=True) == "ok" and store.public_posts()[0]["city"] == "سمالوط"
    store.review_post(second, False, "مخالف")
    assert store.edit_post(second, who, post(title="أخرى", city="مغاغة"), publish=True) == "ok" and [p["id"] for p in store.posts("waiting")] == [second]


def test_numbers_are_counted_per_post_and_only_for_live_ones():
    who, _, _ = _company()
    store.add_post(who, post())
    i = store.posts("waiting")[0]["id"]
    store.track([(i, "open", "")])
    assert store.performance(who) == {}
    store.review_post(i, True)
    for _ in range(3):
        store.track([(i, "seen", ""), (i, "open", ""), (i, "fit", ""), (i, "have", "Excel"), (i, "lack", "المحاسبة")])
    store.track([(i, "apply", ""), (999, "open", "")])
    assert store.performance(who) == {i: {"seen": 3, "open": 3, "apply": 1, "fit": 3, "have": {"Excel": 3}, "lack": {"المحاسبة": 3}}} and store.performance(who + 1) == {}
    copy = store.backup()
    store.delete_employer(who)
    assert store._read("SELECT * FROM post_stats") == []
    store.restore(copy)
    assert store.performance(who)[i]["open"] == 3


def test_skills_of_visitors_stay_hidden_until_enough_people():
    item = post(skills=json.dumps(["Excel", "المحاسبة"], ensure_ascii=False))
    few = {"fit": 4, "have": {"Excel": 4}, "lack": {"المحاسبة": 4}}
    many = {"fit": 10, "have": {"Excel": 9, "المحاسبة": 2}, "lack": {"Excel": 1, "المحاسبة": 8}}
    assert "%" not in employers.crowd(item, few) and "4" in employers.crowd(item, few)
    page = employers.crowd(item, many)
    assert "90%" in page and "80%" in page and page.index("Excel") < page.index("تنقص أغلبهم") < page.index("المحاسبة")


def test_full_journey_from_account_to_numbers(monkeypatch):
    app = _open(page="employers")
    app.button_group(key="employer_gate").set_value("حساب جديد").run()
    _fill(app, **{"اسم_الشركة_أو_الجهة": "شركة النيل <script>", "البريد_الرسمي": "hr@nile.com", "كلمة_المرور": "short", "كلمة_المرور_مرة_أخرى": "short"})
    _press(app, "أنشئ الحساب")
    assert len(app.error) == 2 and store.employers() == []
    _fill(app, **{"كلمة_المرور": PASSWORD, "كلمة_المرور_مرة_أخرى": PASSWORD})
    next(c for c in app.checkbox if "مفوّض" in c.label).check()
    _press(app, "أنشئ الحساب")
    assert not app.exception and len(app.code) == 1 and "<script>" not in _page(app)
    _press(app, "employer_kept")
    _press(app, "employer_first")
    _fill(app, **{"المسمى_الوظيفي": "محاسب عام", "المدينة": "المنيا", "المهام_والشروط_والشهادات_المطلوبة": TEXT + " خبرة ثلاث سنوات.", "رابط_التقديم": "https://nile.com/jobs/1"})
    next(s for s in app.selectbox if s.label == "سنوات الخبرة *").select(5)
    next(m for m in app.multiselect if m.label == "اللغات المطلوبة").select("اللغة الفرنسية")
    _press(app, "استخرج المهارات")
    assert not app.exception and "خبرة من 5 سنوات" in _page(app) and "سيظهر اختيارك" in app.warning[0].value
    assert {"Excel", "المحاسبة", "الضرائب", "اللغة الإنجليزية", "اللغة الفرنسية"} <= set(app.session_state["employer_skills"])
    _press(app, "employer_send")
    assert "موافقتك" in app.error[0].value and store.posts("waiting") == []
    app.checkbox(key="employer_agree").check()
    _press(app, "employer_send")
    item = store.posts("waiting")[0]
    assert not app.exception and "شركة النيل" not in _page(_open(page="board"))
    desk = _open(True, monkeypatch, page="admin", admin_tab=":material/campaign: الإعلانات", landed=True)
    desk.checkbox(key=f"post_ok_{item['id']}").check()
    desk.number_input(key=f"post_star_{item['id']}").set_value(7)
    _press(desk, f"post_yes_{item['id']}")
    shown = store.public_posts()[0]
    assert not desk.exception and shown["years"] == 5 and shown["level"] == "mid" and shown["star"] and shown["verified"]
    monkeypatch.undo()


def test_visitor_reads_applies_and_is_counted_once(monkeypatch):
    import openings
    who, _, session = _company(verified=True)
    store.add_post(who, post(text=TEXT + " للتواصل 01012345678 أو boss@nile.com", skills=json.dumps(["Excel", "المحاسبة"], ensure_ascii=False)), publish=True)
    i = store.public_posts()[0]["id"]
    app = _open(page="board", market_skills=["Excel"])
    page = _page(app)
    assert "شركة موثّقة" in page and "عندك 1 من 2" in page and "hr@nile.com" not in page
    _press(app, f"read_nawa:{i}")
    page = _page(app)
    assert not app.exception and "القيود المحاسبية" in page and "boss@nile.com" not in page and "01012345678" not in page
    _press(app, f"read_nawa:{i}")
    assert store.performance(who)[i] == {"seen": 1, "open": 1, "apply": 0, "fit": 1, "have": {"Excel": 1}, "lack": {"المحاسبة": 1}}
    mine = _open(page="board", employer=session)
    _press(mine, f"read_nawa:{i}")
    assert store.performance(who)[i]["open"] == 1 and store.performance(who)[i]["seen"] == 1  # لا نحسب صاحب الإعلان
    import streamlit as st
    monkeypatch.setattr(st, "session_state", {})
    ad = openings.openings()[0]
    openings._applied(ad)
    openings._applied(ad)
    assert store.performance(who)[i]["apply"] == 1


def test_dashboard_edit_pause_and_sign_out():
    who, _, session = _company(verified=True)
    store.add_post(who, post(), publish=True)
    i = store.public_posts()[0]["id"]
    app = _open(page="employers", employer=session)
    assert "منشور" in _page(app) and "شركة موثّقة" in _page(app)
    _press(app, f"my_pause_{i}")
    assert store.public_posts() == [] and "موقوف مؤقتًا" in _page(app)
    _press(app, f"my_pause_{i}")
    _press(app, f"my_edit_{i}")
    assert not app.exception and next(t for t in app.text_input if t.label.startswith("المسمى")).value == "محاسب عام"
    _fill(app, **{"المدينة": "ملوي"})
    _press(app, "استخرج المهارات")
    assert app.session_state["employer_skills"] == ["Excel"]  # لم يتغير النص فبقي اختياره
    app.checkbox(key="employer_agree").check()
    _press(app, "employer_send")
    assert not app.exception and store.public_posts()[0]["city"] == "ملوي" and len(store.employer_posts(who)) == 1
    _press(app, "employer_follow")
    app.button_group(key="employer_way").set_value("الحساب").run()
    _press(app, "employer_out")
    assert not app.exception and "employer" not in app.session_state and "ملوي" not in _page(app)


def test_verified_company_asking_for_money_still_waits():
    _, _, session = _company(verified=True)
    draft = {**post(text=TEXT + " على المتقدم دفع رسوم التسجيل 200 جنيه"), "languages": []}
    app = _open(page="employers", employer=session, employer_way="إعلان جديد", employer_draft=draft)
    app.checkbox(key="employer_agree").check()
    _press(app, "employer_send")
    assert not app.exception and store.public_posts() == [] and len(store.posts("waiting")) == 1


def test_wrong_password_shows_nothing():
    _company()
    app = _open(page="employers")
    _fill(app, **{"البريد_الرسمي": "hr@nile.com", "كلمة_المرور": "wrong password"})
    _press(app, "ادخل")
    assert "غير صحيحين" in app.error[0].value and "employer" not in app.session_state
    _fill(app, **{"البريد_الرسمي": "hr@nile.com", "كلمة_المرور": PASSWORD})
    _press(app, "ادخل")
    assert not app.exception and "لا إعلانات بعد" in _page(app)


def test_admin_verifies_and_deletes_a_company(monkeypatch):
    who, _, _ = _company()
    desk = _open(True, monkeypatch, page="admin", admin_tab=":material/campaign: الإعلانات", landed=True)
    desk.selectbox(key="account_pick").select(who).run()
    _press(desk, f"account_ok_{who}")
    assert store.employers()[0]["verified"] == 1
    desk.selectbox(key="account_pick").select(who).run()
    _press(desk, "احذف")
    assert store.employers()
    next(c for c in desk.checkbox if "نهائيًا" in c.label).check()
    _press(desk, "احذف")
    assert not desk.exception and store.employers() == []


def test_mail_code_proves_the_address(monkeypatch):
    from engine import mailer
    who, _, session = _company()
    sent = {}
    monkeypatch.setattr(mailer, "settings", lambda read: {"on": 1})
    monkeypatch.setattr(mailer, "send", lambda o, to, subject, text, files: sent.update(to=to, text=text))
    app = _open(page="employers", employer=session, employer_way="الحساب")
    _press(app, "employer_mail_send")
    number = next(w for w in sent["text"].split() if w.isdigit() and len(w) == 6)
    assert sent["to"] == "hr@nile.com" and number not in str(app.session_state["employer_mail"])
    app.text_input(key="employer_mail_code").input("000000" if number != "000000" else "111111")
    _press(app, "employer_mail_check")
    assert store.account(session)["email_ok"] == 0
    app.text_input(key="employer_mail_code").input(number)
    _press(app, "employer_mail_check")
    assert not app.exception and store.account(session)["email_ok"] == 1


def test_first_page_mixes_companies():
    import openings
    rows = [{"company": "A", "n": n} for n in range(6)] + [{"company": c, "n": 0} for c in "BCDEF"]
    mixed = openings.spread(rows, 8)
    assert [r["company"] for r in mixed[:7]] == ["A", "B", "C", "D", "E", "F", "A"] and len(mixed) == len(rows)
    assert openings.spread([{"company": "A"}] * 3, 3) == [{"company": "A"}] * 3


@pytest.mark.parametrize("number,country,link", [("01012345678", "eg", "https://wa.me/201012345678"), ("٠١٠ ١٢٣٤ ٥٦٧٨", "eg", "https://wa.me/201012345678"), ("+966 50 123 4567", "eg", "https://wa.me/966501234567"), ("0501234567", "sa", "https://wa.me/966501234567"),
                                                 ("00201012345678", "sa", "https://wa.me/201012345678"), ("201012345678", "eg", "https://wa.me/201012345678"), ("123", "eg", ""), ("", "eg", ""), ("javascript:1", "eg", "")])
def test_workshops_can_receive_applicants_on_whatsapp(number, country, link):
    assert employers.whatsapp(number, country) == link
    if link:
        assert employers.problems({**post(link=link), "languages": []}) == [] and "واتساب" in employers.flags({**post(link=link), "email": "hr@nile.com", "website": "https://nile.com", "email_ok": 1})[0]
