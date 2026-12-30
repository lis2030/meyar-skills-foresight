"""التخزين على القاعدتين بنفس الاختبارات. اختبارات PostgreSQL تعمل عند ضبط TEST_DATABASE_URL على قاعدة تجارب فارغة."""
import os
import sqlite3
import threading

import pytest

from engine import store

URL = os.getenv("TEST_DATABASE_URL", "")
needs_postgres = pytest.mark.skipif(not URL, reason="اضبط TEST_DATABASE_URL")


def _clean():
    with store._db() as db:
        for table in store.TABLES:
            db.execute(f"DELETE FROM {table}")


@pytest.fixture(params=["sqlite", pytest.param("postgres", marks=needs_postgres)])
def database(request):
    store.use(URL if request.param == "postgres" else "")
    if request.param == "postgres":
        _clean()
    yield request.param
    store.use("")


def test_jobs_requests_and_subscriptions(database):
    rows = [{"title": "محلل بيانات", "company": "جهة", "job": "bigdata"}, {"title": "مترجم", "featured": True}]
    assert store.publish(rows) == 2 and store.publish(rows) == 0
    assert [j["title"] for j in store.public_jobs()] == ["مترجم", "محلل بيانات"] and store.has_jobs()
    job = store.public_jobs()[0]
    assert store.set_job(job["id"], active=0) == 1 and len(store.public_jobs()) == 1
    assert store.delete_job(job["id"]) == 1 and len(store.all_jobs()) == 1
    assert store.publish([{"title": "نص\x00غريب' OR 1=1 --"}]) == 1  # لا يكسر القاعدة ولا يُنفَّذ
    assert store.add_request("أ", "جامعة", "a@b.com", "campus") and not store.add_request("أ", "ج", "a@b.com", "x")
    assert store.close_request(store.requests()[0]["id"]) == 1
    code = store.subscribe("جامعة المنيا", "campus", 12)
    sub = store.check_code(code)
    assert store.current(sub["id"])["institution"] == "جامعة المنيا" and store.check_code("wrong-code-1") is None
    assert code not in str(store._read("SELECT * FROM subscriptions"))
    store.set_subscription(sub["id"], False)
    assert store.check_code(code) is None and store.current(sub["id"]) is None


def test_mail_limit(database):
    assert [store.mail_allowed(2) for _ in range(3)] == [True, True, False] and store.mail_today() == 2


def test_backup_and_restore(database):
    store.publish([{"title": "أول"}, {"title": "ثانٍ"}])
    code = store.subscribe("جامعة", "campus", 1)
    copy = store.backup()
    assert copy.startswith(b"SQLite format 3\x00")
    _clean()
    store.restore(copy)
    assert {j["title"] for j in store.all_jobs()} == {"أول", "ثانٍ"} and store.check_code(code)
    assert store.publish([{"title": "ثالث"}]) == 1 and len({j["id"] for j in store.all_jobs()}) == 3


@needs_postgres
def test_local_backup_moves_to_postgres_and_back():
    store.use("")
    store.publish([{"title": "من الملف المحلي"}])
    copy = store.backup()
    store.use(URL)
    try:
        _clean()
        store.restore(copy)
        back = store.backup()
        store.use("")
        store.restore(back)
        assert [j["title"] for j in store.all_jobs()] == ["من الملف المحلي"]
    finally:
        store.use("")


@needs_postgres
def test_bad_backup_leaves_postgres_data_untouched():
    bad = sqlite3.connect(":memory:")
    bad.executescript(store._SCHEMA)
    bad.execute("INSERT INTO jobs (title, featured) VALUES ('x', 'ليس رقمًا')")
    bad.commit()
    store.use(URL)
    try:
        _clean()
        store.publish([{"title": "باقٍ"}])
        with pytest.raises(ValueError):
            store.restore(bad.serialize())
        assert [j["title"] for j in store.all_jobs()] == ["باقٍ"]
    finally:
        store.use("")


@needs_postgres
def test_many_visitors_and_dropped_connections():
    store.use(URL)
    try:
        _clean()
        errors, results = [], []

        def work(n):
            try:
                results.append(store.publish([{"title": "نفس الإعلان"}]))
                store.mail_allowed(10)
            except Exception as error:
                errors.append(error)

        threads = [threading.Thread(target=work, args=(n,)) for n in range(30)]
        [t.start() for t in threads], [t.join() for t in threads]
        assert not errors and sum(results) == 1 and store.mail_today() == 10
        with store._db() as db:  # القاعدة المجانية تنام فتقطع الاتصالات القديمة
            db.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid()")
        assert store.has_jobs() and len(store.public_jobs()) == 1
    finally:
        store.use("")


@pytest.mark.skipif(store.psycopg is None, reason="psycopg غير مثبتة")
def test_unreachable_database_fails_closed(monkeypatch):
    """لا رجوع صامتًا إلى الملف المحلي، ولا يظهر الرابط في الخطأ، والزائر لا يرى عطلًا."""
    store.publish([{"title": "محلي"}])
    store.use("postgresql://user:top-secret@127.0.0.1:1/none?connect_timeout=2")
    try:
        with pytest.raises(store.StoreDown) as caught:
            store.publish([{"title": "x"}])
        assert "top-secret" not in str(caught.value) and caught.value.__cause__ is None
        assert not store.has_jobs() and store.public_jobs() == [] and store.current(1) is None
        assert store.check_code("a-valid-length") is None and not store.mail_allowed(5)
        assert not store.add_request("أ", "ب", "a@b.com", "campus")
    finally:
        store.use("")
    assert store.has_jobs()


@pytest.mark.skipif(store.psycopg is None, reason="psycopg غير مثبتة")
def test_app_pages_survive_a_broken_database(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("DATABASE_URL", "postgresql://user:top-secret@127.0.0.1:1/none")
    try:
        for page in ("home", "board", "university"):
            app = AppTest.from_file("../app.py", default_timeout=60)
            app.query_params["page"] = page
            assert not app.run().exception
        admin = AppTest.from_file("../app.py", default_timeout=60)
        admin.session_state["is_admin"] = True
        admin.run()
        assert not admin.exception and any("DATABASE_URL" in e.value for e in admin.error)
        assert "top-secret" not in str([e.value for e in admin.error])
    finally:
        store.use("")
