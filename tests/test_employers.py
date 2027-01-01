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


@pytest.mark.parametrize("change,word", [({"title": "x"}, "المسمى"), ({"city": ""}, "المدينة"), ({"text": "قصير"}, "الوصف قصير"), ({"years": None}, "سنوات الخبرة"), ({"link": "javascript:x"}, "رابط"), ({"email": "a@b"}, "بريدًا"), ({"website": "nile"}, "موقع")])
def test_bad_forms_are_explained(change, word):
    good = {**post(), "name": "النيل", "email": "hr@nile.com", "website": "", "languages": []}
    assert employers.problems(good, False) == [] and word in employers.problems({**good, **change}, False)[0]


def test_admin_sees_warnings():
    base = {**post(), "email": "x@gmail.com", "website": "", "email_ok": 0}
    assert len(employers.flags(base)) == 2 and employers.flags({**base, "email": "hr@nile.com", "email_ok": 1}) == []
    assert any("رسوم" in f for f in employers.flags({**base, "text": "على المتقدم دفع رسوم التسجيل 200 جنيه"}))
    assert any("لا يطابق" in f for f in employers.flags({**base, "email": "hr@other.com"}))


def test_full_journey_from_form_to_public_card(monkeypatch):
    app = _open(page="employers")
    fill = lambda label, value: next(t for t in [*app.text_input, *app.text_area] if t.label == label).input(value)
    for label, value in (("اسم الشركة أو الجهة *", "شركة النيل"), ("البريد الرسمي *", "hr@nile.com"), ("المسمى الوظيفي *", "محاسب عام <script>"), ("المدينة *", "المنيا"), ("المهام والشروط والشهادات المطلوبة *", TEXT + " خبرة ثلاث سنوات."), ("رابط التقديم *", "https://nile.com/jobs/1")):
        fill(label, value)
    next(s for s in app.selectbox if s.label == "سنوات الخبرة *").select(5)
    next(m for m in app.multiselect if m.label == "اللغات المطلوبة").select("اللغة الفرنسية")
    _press(app, "استخرج المهارات")
    assert "خبرة من 5 سنوات" in _page(app) and "سيظهر اختيارك" in app.warning[0].value  # النص يقول أقل مما اختار
    found = app.session_state["employer_skills"]
    assert not app.exception and {"Excel", "المحاسبة", "الضرائب", "اللغة الإنجليزية", "اللغة الفرنسية"} <= set(found) and "<script>" not in _page(app)
    _press(app, "employer_send")
    assert "موافقتك" in app.error[0].value and store.posts("waiting") == []
    app.checkbox(key="employer_agree").check()
    _press(app, "employer_send")
    code = app.session_state["employer_code"]
    assert not app.exception and len(store.posts("waiting")) == 1 and code in app.code[0].value and "شركة النيل" not in _page(_open(page="board"))
    desk = _open(True, monkeypatch, page="admin", admin_tab=":material/campaign: الإعلانات", landed=True)
    item = store.posts("waiting")[0]
    desk.checkbox(key=f"post_ok_{item['id']}").check()
    desk.number_input(key=f"post_star_{item['id']}").set_value(7)
    _press(desk, f"post_yes_{item['id']}")
    shown = store.public_posts()[0]
    assert not desk.exception and shown["years"] == 5 and shown["level"] == "mid" and shown["star"] and shown["verified"] and shown["title"].startswith("محاسب عام")


def test_public_card_and_follow_page(monkeypatch):
    who, code = store.add_employer("شركة النيل", "hr@nile.com", "https://nile.com")
    store.add_post(who, post(text=TEXT + " للتواصل 01012345678 أو boss@nile.com", skills=json.dumps(["Excel", "المحاسبة"], ensure_ascii=False)))
    item = store.posts("waiting")[0]
    store.verify_employer(who, True)
    store.review_post(item["id"], True, featured_until=day(7))
    page = _page(_open(page="board", market_skills=["Excel"]))
    assert "شركة النيل" in page and "جهة تحققنا منها" in page and "إعلان مميز" in page and "عندك 1 من 2" in page and "hr@nile.com" not in page and "اقرأ الإعلان" in page and "القيود المحاسبية" in page and "boss@nile.com" not in page and "01012345678" not in page
    app = _open(page="employers", employer_way="تابع إعلاناتي", employer_code=code)
    assert "منشور" in _page(app)
    _press(app, f"employer_drop_{item['id']}")
    assert not app.exception and store.public_posts() == []


def test_admin_deletes_an_employer_on_request(monkeypatch):
    who, code = store.add_employer("شركة النيل", "hr@nile.com")
    store.add_post(who, post())
    desk = _open(True, monkeypatch, page="admin", admin_tab=":material/campaign: الإعلانات", landed=True)
    next(s for s in desk.selectbox if s.label == "الجهة").select(who)
    _press(desk, "احذف")
    assert store.employer(code)  # لا حذف بلا تأكيد
    next(s for s in desk.selectbox if s.label == "الجهة").select(who)
    next(c for c in desk.checkbox if "نهائيًا" in c.label).check()
    _press(desk, "احذف")
    assert not desk.exception and store.employer(code) is None and store.posts("waiting") == []


def test_wrong_follow_code_shows_nothing():
    app = _open(page="employers", employer_way="تابع إعلاناتي")
    next(t for t in app.text_input if t.label == "كود المتابعة").input("wrong-code-123")
    _press(app, "اعرض إعلاناتي")
    assert "غير صحيح" in app.error[0].value and "employer_code" not in app.session_state


def test_mail_code_proves_the_address(monkeypatch):
    from engine import mailer
    sent = {}
    monkeypatch.setattr(mailer, "settings", lambda read: {"on": 1})
    monkeypatch.setattr(mailer, "send", lambda o, to, subject, text, files: sent.update(to=to, text=text))
    draft = {**post(), "name": "النيل", "email": "hr@nile.com", "website": "", "languages": []}
    app = _open(page="employers", employer_draft=draft)
    _press(app, "employer_mail_send")
    number = next(w for w in sent["text"].split() if w.isdigit() and len(w) == 6)
    assert sent["to"] == "hr@nile.com" and number not in str(app.session_state["employer_mail"])
    app.text_input(key="employer_mail_code").input("000000" if number != "000000" else "111111")
    _press(app, "employer_mail_check")
    assert app.session_state["employer_mail"].get("ok") is None
    app.text_input(key="employer_mail_code").input(number)
    _press(app, "employer_mail_check")
    assert app.session_state["employer_mail"] == {"ok": "hr@nile.com"}
