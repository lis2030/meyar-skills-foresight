import json
from datetime import date
from io import BytesIO
from pathlib import Path

import pandas as pd
import pytest
import requests
from openpyxl import load_workbook

import config
import prep_esco
from engine import curriculum_gap, excel_exporter, foresight_radar, roadmap_recommender
from engine.thesaurus_search import Thesaurus, ingest_ads


@pytest.fixture(scope="session")
def data_dir(tmp_path_factory):
    path = tmp_path_factory.mktemp("processed")
    prep_esco.build(path, demo=True)
    return path


@pytest.fixture(scope="session")
def thesaurus(data_dir):
    return Thesaurus(data_dir)


@pytest.fixture(scope="session")
def momentum(data_dir):
    return foresight_radar.momentum_map(foresight_radar.load_cache(data_dir / "foresight_cache.json"))


@pytest.mark.parametrize("label,expected", [
    ("محلل البيانات / محللة البيانات", ("محلل البيانات", ["محللة البيانات"])),
    ("مدير/مديرة  المبيعات", ("مدير المبيعات", ["مديرة المبيعات"])),
    ("مهندس  Cloud DevOps", ("مهندس Cloud DevOps", [])),
    ("مشغل آلة قص/لحام", ("مشغل آلة قص/لحام", [])),
])
def test_split_gender(label, expected):
    assert prep_esco.split_gender(label) == expected


def test_raw_esco_uses_uris_for_arabic_labels(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    pd.DataFrame([{"conceptUri": "o1", "iscoGroup": "2511", "preferredLabel": "محلل / محللة", "altLabels": ""}]) \
        .to_csv(raw / "occupations_ar.csv", index=False)
    pd.DataFrame([{"conceptUri": "s1", "skillType": "knowledge", "preferredLabel": "ادارة البيانات"}]) \
        .to_csv(raw / "skills_ar.csv", index=False)
    pd.DataFrame([{"occupationUri": "o1", "occupationLabel": "analyst", "relationType": "essential",
                   "skillUri": "s1", "skillLabel": "data management"}]) \
        .to_csv(raw / "occupationSkillRelations_ar.csv", index=False)
    prep_esco.build(tmp_path / "out", raw_dir=raw)
    built = Thesaurus(tmp_path / "out")
    row = built.skills_for("o1").iloc[0]
    assert (row["prefLabel_ar"], row["prefLabel_en"]) == ("ادارة البيانات", "data management")
    assert built.search("محللة").iloc[0]["occupation_uri"] == "o1"


def test_search_handles_hamza_and_synonyms(thesaurus):
    assert thesaurus.search("اخصائية معلومات").iloc[0]["prefLabel_ar"] == "أخصائي معلومات"
    assert thesaurus.search("").empty


def test_analyze_ad(thesaurus):
    result = thesaurus.analyze_ad("مطلوب محاسب زكاة وضريبة أول بعقد دائم لدى شركة، عن بعد")
    assert result["المسمى الموحد"] == "محاسب زكاة وضريبة"
    assert (result["المستوى الوظيفي"], result["نمط العمل"], result["نوع التعاقد"]) == ("أول / خبير", "عن بعد", "عقد دائم")
    assert thesaurus.analyze_ad("فرصة رائعة")["المسمى الموحد"] == "غير محدد"


def test_ingest_dedupes_and_requires_text():
    merged = ingest_ads(pd.DataFrame({"text": ["إدارة", "ادارة", None, " "]}))
    assert len(merged) == 1
    with pytest.raises(ValueError):
        ingest_ads(pd.DataFrame({"title": ["x"]}))


@pytest.mark.parametrize("counts,category", [
    ([100, 100, 100, 150, 220, 320, 470], "صاعدة بقوة"),
    ([100, 110, 120, 130, 140, 152, 165], "نمو مستقر"),
    ([100, 100, 100, 101, 102, 102, 102], "معرضة للتشبع"),
    ([100, 100, 100, 90, 80, 70, 60], "منحسرة"),
])
def test_categories(counts, category):
    assert foresight_radar.metrics(counts)["category"] == category


class _Offline:
    def get(self, *args, **kwargs):
        raise requests.ConnectionError()


class _Live:
    def get(self, url, params, timeout):
        response = requests.Response()
        response.status_code = 200
        body = {"group_by": [{"key": str(y), "count": y} for y in config.FORESIGHT_YEARS]}
        response._content = json.dumps(body).encode()
        return response


def test_live_failure_falls_back_to_cache(data_dir):
    data = foresight_radar.get_data(False, data_dir / "foresight_cache.json", session=_Offline())
    assert data["source"] == "illustrative" and "warning" in data


def test_live_success_is_cached_and_survives_demo_rebuild(tmp_path):
    prep_esco.build(tmp_path, demo=True)
    cache = tmp_path / "foresight_cache.json"
    live = foresight_radar.get_data(False, cache, session=_Live())
    assert live["domains"]["genai"]["counts"] == config.FORESIGHT_YEARS
    prep_esco.build(tmp_path, demo=True)
    assert foresight_radar.load_cache(cache)["source"] == "openalex"


def test_curriculum_gap(momentum):
    result = curriculum_gap.analyze("يتناول الفهرسة البطاقية والميتاداتا وتحليل البيانات", "info", momentum)
    assert {"الميتاداتا ومعايير الوصف", "تحليل البيانات"} <= {c["المهارة"] for c in result["covered"]}
    assert [o["المصطلح"] for o in result["obsolete"]] == ["الفهرسة البطاقية"]
    scores = [m["مؤشر الزخم"] for m in result["missing"]]
    assert scores == sorted(scores, reverse=True) and 0 < result["coverage"] < 100
    with pytest.raises(ValueError):
        curriculum_gap.analyze("  ", "info", momentum)


def test_report_escapes_and_attributes(momentum):
    page = curriculum_gap.report_html(curriculum_gap.analyze("بايثون", "cs", momentum), "<script>x</script>", mode="esco")
    assert "<script>" not in page and config.ESCO_ATTRIBUTION in page and config.ESCO_MODIFIED_NOTICE in page


def test_demo_outputs_do_not_claim_esco(thesaurus, momentum):
    page = curriculum_gap.report_html(curriculum_gap.analyze("بايثون", "cs", momentum), "x")
    book = load_workbook(BytesIO(excel_exporter.export_thesaurus(thesaurus, "demo")))
    values = [c.value for row in book.worksheets[0].iter_rows() for c in row]
    assert config.ESCO_ATTRIBUTION not in page and config.ESCO_ATTRIBUTION not in values
    assert config.ESCO_DEMO_FOOTER in page and config.ESCO_DEMO_FOOTER in values


def test_roadmap_skips_owned_and_checks_time(thesaurus, momentum):
    uri = thesaurus.search("محلل البيانات").iloc[0]["occupation_uri"]
    args = (thesaurus, uri, "cs", 2027, ["تحليل البيانات"])
    slow = roadmap_recommender.build_roadmap(*args, 1, momentum, today=date(2026, 12, 26))
    fast = roadmap_recommender.build_roadmap(*args, 30, momentum, today=date(2026, 12, 26))
    skills = [s["skill"] for p in slow["phases"] for s in p["skills"]]
    assert len(slow["phases"]) == 4 and "تحليل البيانات" not in skills and len(skills) == len(set(skills))
    assert slow["available_months"] == 6 and not slow["feasible"] and fast["feasible"]


def test_legacy_path_matching():
    paths = pd.DataFrame([
        {"path_id": "A", "industry": "متاحف", "skills": "['بايثون', 'الأرشفة']", "difficulty": 2},
        {"path_id": "B", "industry": "متاحف", "skills": "بايثون", "difficulty": 3},
    ])
    result = roadmap_recommender.match_paths(paths, ["بايثون"], "متاحف", 1)
    assert [(r["path_id"], r["match_percentage"]) for r in result] == [("A", 50)]


def test_course_links_handle_special_characters():
    courses = pd.DataFrame([{"course_name": "C++", "related_skill": "C++", "course_url": "https://example.org/c"},
                            {"course_name": "bad", "related_skill": None, "course_url": "javascript:x"}])
    assert roadmap_recommender.resources_for("C++", courses) == [("C++", "https://example.org/c")]


def test_excel_export(thesaurus):
    book = load_workbook(BytesIO(excel_exporter.export_thesaurus(thesaurus, "esco")))
    assert len(book.sheetnames) == 5 and all(ws.sheet_view.rightToLeft for ws in book.worksheets)
    values = [c.value for row in book.worksheets[0].iter_rows() for c in row]
    assert config.ESCO_ATTRIBUTION in values and config.ESCO_MODIFIED_NOTICE in values


def test_kpi_card_escapes_dynamic_text():
    import ui

    card = ui.render_kpi_card("<b>x</b>", "<script>", "<i>", "up", "<u>")
    assert not any(tag in card for tag in ("<b>", "<script>", "<i>", "<u>"))


def test_counted_follows_arabic_number_rules():
    import ui

    assert [ui.counted(n, "hour") for n in (1, 2, 6, 11, 103)] == \
        ["ساعة واحدة", "ساعتان", "6 ساعات", "11 ساعة", "103 ساعات"]
    assert [ui.counted(n, "month") for n in (3, 10.8, 42, 100)] == ["3 أشهر", "10.8 أشهر", "42 شهرًا", "100 شهر"]


def test_highlight_marks_matches_and_escapes():
    import ui

    out = ui.highlight_html("<b> وتحليل البيانات، ثم CD-ROM", [("hit", ["تحليل البيانات"]), ("old", ["CD-ROM"])])
    assert '<mark class="hit">وتحليل البيانات،</mark>' in out and '<mark class="old">CD-ROM</mark>' in out
    assert "<b>" not in out


def _app(password=None):
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(Path(config.ROOT) / "app.py"), default_timeout=60)
    if password:
        app.secrets["ADMIN_PASSWORD"] = password
    return app.run()


def _admin_controls(app) -> tuple:
    return (len(app.toggle), sum(s.label == "اسم البراند المقترح" for s in app.selectbox),
            len(app.get("file_uploader")), sum(b.label == "تجهيز ملف Excel" for b in app.button))


def _login(app, password):
    next(t for t in app.text_input if t.label == "كلمة المرور").input(password)
    next(b for b in app.button if b.label == "دخول").click()
    return app.run()


def test_app_runs_without_errors():
    app = _app()
    assert not app.exception and not app.error
    assert _admin_controls(app) == (0, 0, 0, 0)


@pytest.mark.parametrize("configured, typed", [(None, "anything"), ("s3cret-سر", "wrong")])
def test_admin_login_is_refused(configured, typed):
    app = _login(_app(configured), typed)
    assert not app.exception and _admin_controls(app) == (0, 0, 0, 0)
    assert "is_admin" not in app.session_state or app.session_state["is_admin"] is False


def test_admin_login_and_logout():
    app = _login(_app("s3cret-سر"), "s3cret-سر")
    assert not app.exception and app.session_state["is_admin"] is True
    assert _admin_controls(app) == (1, 1, 1, 1)
    next(b for b in app.button if b.label == "تسجيل خروج المشرف").click()
    app.run()
    assert not app.exception and _admin_controls(app) == (0, 0, 0, 0)


def test_verify_password_fails_closed_when_secrets_raise(monkeypatch):
    import auth

    class Broken:
        def get(self, _):
            raise RuntimeError("no secrets file")

    monkeypatch.setattr(auth.st, "secrets", Broken())
    assert auth.verify_password("x") is False
