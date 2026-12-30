"""اختبارات الإصدار الثاني: ISCED-F، والحياد بين التخصصات، ونطاقات OpenAlex، وJooble، وعزل الزوار، والإسناد."""
import json
from io import BytesIO
from pathlib import Path

import pandas as pd
import pytest
import requests
from openpyxl import load_workbook

import auth
import config
import prep_esco
from engine import curriculum_gap, demo_seed, excel_exporter, foresight_radar, isced, jooble, roadmap_recommender
from engine.catalog import COURSE_EXAMPLES, DOMAIN_FIELDS, DOMAINS, FUTURE_SKILLS
from engine.common import contains_term, match_key, split_labels
from engine.thesaurus_search import Thesaurus, ingest_ads, redact_contacts, skill_demand
from tests.test_engines import _app, _login

KEY = "0f8fad5b-d9cb-469f-a165-70867728950e"
SPECIFIC = [c for c in isced.DETAILED if c[:2] != "00"]


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory):
    path = tmp_path_factory.mktemp("v2")
    prep_esco.build(path, demo=True)
    return path


@pytest.fixture(scope="module")
def thesaurus(data_dir):
    return Thesaurus(data_dir)


# ---------- ISCED-F 2013 ----------
def test_isced_structure():
    assert (len(isced.BROAD), len(isced.NARROW), len(isced.DETAILED)) == (11, 29, 80)
    assert all(c[:2] in isced.BROAD for c in isced.NARROW) and all(c[:3] in isced.NARROW for c in isced.DETAILED)


def test_isced_resolution_and_matching():
    assert isced.resolve("com") == "041" and isced.resolve("0916") == "0916"
    for bad in ("", "99", "x"):
        with pytest.raises(ValueError):
            isced.resolve(bad)
    assert [isced.canonical(c) for c in ("0619", "0688", "0411", "99", None)] == ["061", "06", "0411", "", ""]
    assert isced.matches("091", "0916") and isced.matches("0916", "09") and isced.matches("*", "0111")
    assert not isced.matches("0916", "0913") and not isced.matches("", "01")


def test_catalog_codes_are_valid():
    codes = [f for s in FUTURE_SKILLS for f in s["fields"] if f != isced.ALL]
    codes += [f for fields in DOMAIN_FIELDS.values() for f in fields]
    codes += [f for v in isced.ISCO_TO_FIELDS.values() for f in v.split("|")]
    codes += [f for o in demo_seed.DEMO_OCCUPATIONS + demo_seed.LOCAL_OCCUPATIONS for f in o["fields"].split("|")]
    assert all(map(isced.is_code, codes))
    assert {s["domain"] for s in FUTURE_SKILLS} <= set(DOMAINS) == set(demo_seed.DEMO_COUNTS)
    assert set(COURSE_EXAMPLES) == set(isced.BROAD)


@pytest.mark.parametrize("field", SPECIFIC)
def test_every_discipline_is_served(field, thesaurus):
    """الحياد: لكل تخصص تفصيلي مهارتان تخصصيتان على الأقل، ومهنة، وتوصيتان تخصصيتان في التقرير."""
    result = curriculum_gap.analyze("نص بلا مهارات", field, {})
    assert result["specialised"][1] >= 2 and result["transversal"][1] == 7
    special = {m["المهارة"] for m in result["missing"] if m["النوع"] == "تخصصية"}
    assert sum(any(name in r for name in special) for r in result["recommendations"]) >= 2
    assert not thesaurus.for_field(field).empty


@pytest.mark.parametrize("broad", list(isced.BROAD))
def test_course_examples_show_covered_and_missing(broad):
    result = curriculum_gap.analyze(COURSE_EXAMPLES[broad][1], broad, {})
    assert result["covered"] and result["missing"]


def test_unmeasured_domain_is_not_treated_as_zero():
    result = curriculum_gap.analyze("نص", "0911", {"genai": 90.0})
    by_name = {m["المهارة"]: m for m in result["missing"]}
    assert by_name["طب الأسنان الرقمي"]["الأولوية"] == curriculum_gap.UNRATED
    assert by_name["هندسة الأوامر"]["الأولوية"] == "عالية" and result["missing"][0]["مؤشر الزخم"] == 90.0
    assert "None" not in curriculum_gap.report_html(result, "x")


def test_report_carries_institution_and_isced():
    page = curriculum_gap.report_html(curriculum_gap.analyze("نص", "0411", {}), "x", institution="<جامعة>")
    assert "&lt;جامعة&gt;" in page and "0411 المحاسبة والضرائب" in page and "ISCED-F 2013" in page


def test_roadmap_differs_by_discipline(thesaurus):
    momentum = foresight_radar.momentum_map(prep_esco.build_cache())
    picks = {f: [s["name"] for s in roadmap_recommender.future_skills(f, momentum)[:4]] for f in ("0421", "0831", "0215")}
    assert len({tuple(p) for p in picks.values()}) == 3


# ---------- المكنز ----------
def test_title_index_equals_linear_scan(thesaurus):
    def linear(text):
        haystack, best, size = match_key(text), None, 0
        for i, row in enumerate(thesaurus.occupations.itertuples()):
            for title in [row.prefLabel_ar, row.prefLabel_en, *split_labels(row.altLabels_ar)]:
                if title and len(match_key(title)) > size and contains_term(haystack, title):
                    best, size = i, len(match_key(title))
        return None if best is None else thesaurus.occupations.iloc[best]["prefLabel_ar"]

    texts = [a["text"] for a in demo_seed.DEMO_ADS] + ["بمحاسب ومترجم", "data analyst and nurse", "لا شيء", ""]
    for text in texts:
        found = thesaurus.match_title(text)
        assert (None if found is None else found["prefLabel_ar"]) == linear(text)


def test_v1_processed_files_are_upgraded_on_read(data_dir, tmp_path):
    for name in ("skills.csv.gz", "relations.csv.gz"):
        pd.read_csv(data_dir / name, dtype=str, keep_default_na=False).drop(columns="isced_f", errors="ignore") \
            .to_csv(tmp_path / name, index=False)
    occ = pd.read_csv(data_dir / "occupations.csv.gz", dtype=str, keep_default_na=False).drop(columns="isced_f")
    occ.assign(faculties=["cs|com"] + [""] * (len(occ) - 1)).to_csv(tmp_path / "occupations.csv.gz", index=False)
    old = Thesaurus(tmp_path)
    assert old.occupations["isced_f"].iloc[0] == "061|041" and (old.occupations["isced_f"] != "").all()
    assert excel_exporter.export_thesaurus(old, "demo")


def test_esco_knowledge_pillar_maps_to_isced(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    write = lambda name, rows: pd.DataFrame(rows).to_csv(raw / name, index=False)
    write("occupations_ar.csv", [{"conceptUri": "o1", "iscoGroup": "2411", "preferredLabel": "محاسب", "altLabels": ""}])
    write("skills_ar.csv", [{"conceptUri": s, "skillType": "knowledge", "preferredLabel": s} for s in ("s1", "s2", "s3")])
    write("occupationSkillRelations_ar.csv", [
        {"occupationUri": "o1", "occupationLabel": "a", "relationType": "essential", "skillUri": s, "skillLabel": s}
        for s in ("s1", "s2", "s3")])
    root = "http://data.europa.eu/esco/isced-f/"
    write("broaderRelationsSkillPillar_ar.csv", [
        {"conceptUri": "s1", "broaderUri": root + "0421"}, {"conceptUri": "s2", "broaderUri": "s1"},
        {"conceptUri": "s3", "broaderUri": "loop"}, {"conceptUri": "loop", "broaderUri": "s3"}])
    prep_esco.build(tmp_path / "out", raw_dir=raw)
    built = Thesaurus(tmp_path / "out")
    assert built.occupations.iloc[0]["isced_f"] == "0411|0421"
    assert list(built.skills["isced_f"][:3]) == ["0421", "0421", ""]


# ---------- الإسناد ----------
def test_demo_files_never_attribute_to_esco(data_dir, thesaurus):
    claims = (config.ESCO_ATTRIBUTION, config.ESCO_MODIFIED_NOTICE)
    meta = (data_dir / "meta.json").read_text(encoding="utf-8")
    assert not any(c in meta for c in claims) and "esco_version" not in meta and "attribution" not in meta
    assert not thesaurus.occupations["source"].eq("esco").any() and not thesaurus.skills["source"].eq("esco").any()
    book = load_workbook(BytesIO(excel_exporter.export_thesaurus(thesaurus, "demo")))
    cells = [str(c.value) for ws in book.worksheets for row in ws.iter_rows() for c in row]
    assert not any(c in cell for c in claims for cell in cells)


def test_demo_app_never_attributes_to_esco():
    app = _login(_app("s3cret-سر"), "s3cret-سر")  # المكنز يظهر في صفحة الإدارة
    text = " ".join(str(e.proto) for e in app.main) + " ".join(h.proto.body for h in app.get("html"))
    assert config.ESCO_DEMO_FOOTER in text and config.ESCO_ATTRIBUTION not in text


# ---------- OpenAlex ----------
class _Counts:
    def __init__(self, count=100):
        self.count, self.filters, self.keys = count, [], []

    def get(self, url, params, timeout):
        self.filters.append(params["filter"])
        self.keys.append(params.get("api_key"))
        response = requests.Response()
        response.status_code = 200
        groups = [{"key": str(y), "count": self.count + i} for i, y in enumerate(config.FORESIGHT_YEARS)] if self.count else []
        response._content = json.dumps({"group_by": groups}).encode()
        return response


def test_openalex_scopes(data_dir, tmp_path):
    assert foresight_radar.scope_countries("world") == [] and len(foresight_radar.scope_countries("arab")) == 22
    assert foresight_radar.scope_countries("EG") == ["EG"]
    with pytest.raises(ValueError):
        foresight_radar.scope_countries("FR")
    cache = tmp_path / "foresight_cache.json"
    cache.write_bytes((data_dir / "foresight_cache.json").read_bytes())
    session = _Counts()
    live = foresight_radar.get_data(False, cache, session, "k", "arab")
    assert live["scope"] == "arab" and list(live["domains"]) == list(DOMAINS) and set(session.keys) == {"k"}
    assert all("authorships.institutions.country_code:EG|SA|" in f for f in session.filters)
    session = _Counts()
    foresight_radar.get_data(False, cache, session)
    assert not any("country_code" in f for f in session.filters)


def test_sparse_domains_are_excluded_not_ranked(data_dir, tmp_path):
    data = prep_esco.build_cache()
    data["domains"]["genai"] = {"query": "q", "counts": [0, 0, 1, 2, 4, 9, 20]}
    assert foresight_radar.thin_domains(data) == ["genai"]
    assert "genai" not in foresight_radar.momentum_map(data)
    cache = tmp_path / "foresight_cache.json"
    cache.write_bytes((data_dir / "foresight_cache.json").read_bytes())
    before = cache.read_bytes()
    empty = foresight_radar.get_data(False, cache, _Counts(0), scope="KM")
    assert "warning" in empty and empty["source"] == "illustrative" and cache.read_bytes() == before


def test_refresh_foresight_reports_failure(monkeypatch, capsys):
    monkeypatch.setattr(foresight_radar, "get_data", lambda **_: {"warning": "تعذر"})
    assert prep_esco.refresh_foresight("EG") == 1 and "تعذر" in capsys.readouterr().err


# ---------- Jooble ----------
class _Jooble:
    def __init__(self, status=200, body=None, error=None):
        self.status, self.body, self.error, self.calls = status, body, error, []

    def post(self, url, json, timeout, allow_redirects):
        self.calls.append((url, json, allow_redirects))
        if self.error:
            raise self.error
        response = requests.Response()
        response.status_code, response._content = self.status, self.body or b""
        return response


JOBS = json.dumps({"totalCount": 321, "jobs": [
    {"title": "محاسب <b>ضرائب</b>", "snippet": "&nbsp;...خبرة في الفاتورة الإلكترونية 01012345678", "type": "دوام كامل",
     "link": "https://eg.jooble.org/desc/1"},
    {"title": "صيدلي", "snippet": None, "link": "javascript:alert(1)"}, {"title": ""}, "x"]}).encode()


def test_jooble_search_parses_and_never_redirects():
    session = _Jooble(body=JOBS)
    result = jooble.search(" محاسب ", "EG", KEY, "https://eg.jooble.org/api/", session=session)
    url, body, redirects = session.calls[0]
    assert url == f"https://eg.jooble.org/api/{KEY}" and redirects is False
    assert body == {"keywords": "محاسب", "location": "مصر", "page": 1}
    assert result["total"] == 321 and len(result["ads"]) == 2 and "<b>" not in result["ads"][0]["text"]
    ads = ingest_ads(pd.DataFrame(result["ads"]))
    assert "01012345678" not in ads["text"][0] and list(ads["link"]) == ["https://eg.jooble.org/desc/1", ""]


@pytest.mark.parametrize("session", [
    _Jooble(status=403), _Jooble(status=429), _Jooble(status=302), _Jooble(status=500), _Jooble(body=b"<html>"),
    _Jooble(body=b"[]"), _Jooble(body=b'{"jobs": null}'),
    _Jooble(error=requests.ConnectionError(f"https://eg.jooble.org/api/{KEY}"))])
def test_jooble_errors_never_leak_the_key(session):
    with pytest.raises(jooble.JoobleError) as caught:
        jooble.search("محاسب", "EG", KEY, "https://eg.jooble.org/api/", session=session)
    assert KEY not in str(caught.value) and caught.value.__cause__ is None


@pytest.mark.parametrize("words, country, key", [("", "EG", KEY), ("x", "FR", KEY), ("x", "EG", ""), ("x", "EG", "a/../b?c")])
def test_jooble_rejects_bad_input_before_calling(words, country, key):
    session = _Jooble()
    with pytest.raises(jooble.JoobleError):
        jooble.search(words, country, key, "https://jooble.org/api/", session=session)
    assert not session.calls


def test_jooble_key_resolution():
    secrets = {"JOOBLE_API_KEY_EG": "eg", "JOOBLE_API_KEY": "all"}
    assert jooble.resolve_key("EG", secrets.get) == ("eg", "https://eg.jooble.org/api/")
    assert jooble.resolve_key("SA", secrets.get) == ("all", "https://jooble.org/api/")
    assert jooble.resolve_key("SA", {}.get) == ("", "")


def test_redaction_keeps_salaries_and_years():
    keep = "راتب 10,000 - 15,000 جنيه، خبرة 0 - 5 سنوات، 2026-2027، 5000-8000 ريال، 5000 8000، 20261231"
    assert redact_contacts(keep) == keep
    for contact in ("+966 50 123 4567", "01012345678", "٠١٠١٢٣٤٥٦٧٨", "966501234567", "hr@example.com",
                    "+966 (50) 123-4567", "966 50 123 4567", "5512 3456", "55123456", "00966 50 123 4567", "(02) 2794 1234"):
        assert contact not in redact_contacts(f"تواصل {contact} الآن")


def test_skill_demand_counts_ads_not_mentions():
    table = skill_demand([["أ", "أ", "ب"], ["أ"], []])
    assert table.to_dict("records")[0] == {"المهارة": "أ", "عدد الإعلانات": 2, "النسبة": 2 / 3}
    assert skill_demand([]).empty


# ---------- الواجهة والعزل ----------
def _page(app) -> str:
    return " ".join(h.proto.body for h in app.get("html"))


@pytest.mark.parametrize("broad", list(isced.BROAD))
def test_app_renders_for_every_broad_field(broad):
    app = _login(_app("s3cret-سر"), "s3cret-سر")
    next(s for s in app.selectbox if s.key == "broad").select(broad)
    app.run()
    next(c for c in app.checkbox if c.key == "only_field").check()
    app.run()
    assert not app.exception and not app.error
    detailed = next(s for s in app.selectbox if s.key == f"field_{broad}")
    detailed.select(detailed.options and isced.detailed_of(broad)[-1])
    app.run()
    assert not app.exception and not app.error


def test_admin_live_data_and_jobs_never_reach_visitors(monkeypatch):
    import streamlit as st

    st.cache_data.clear()
    marker = "وظيفة سرية للمشرف"
    monkeypatch.setattr(jooble, "search", lambda *a, **k: {"total": 1, "ads": [
        {"source": "Jooble", "country": "مصر", "text": marker, "link": "https://eg.jooble.org/1"}]})
    monkeypatch.setattr(foresight_radar.requests, "get", _Counts(777).get)
    monkeypatch.setenv("JOOBLE_API_KEY", KEY)
    cache = config.PROCESSED_DIR / "foresight_cache.json"
    before = cache.read_bytes()

    app = _login(_app("s3cret-سر"), "s3cret-سر")
    app.toggle[0].set_value(False).run()
    next(s for s in app.selectbox if s.key == "scope").select("arab").run()
    assert not app.exception and "متصل مباشرة بـ OpenAlex: العالم العربي" in _page(app)
    app.session_state["ad_way"] = "Jooble"
    app.run()
    next(b for b in app.button if b.label == "جلب الإعلانات").click()
    app.run()
    assert not app.exception and marker in _page(app) and "jooble" in app.session_state

    visitor = _app()
    assert marker not in _page(visitor) and "متصل مباشرة" not in _page(visitor)
    assert not any(b.label == "جلب الإعلانات" for b in visitor.button)
    next(b for b in app.button if b.label == "تسجيل خروج المشرف").click()
    app.run()
    assert marker not in _page(app) and "متصل مباشرة" not in _page(app) and "jooble" not in app.session_state
    assert cache.read_bytes() == before and KEY not in _page(app)


def test_forged_session_state_does_not_unlock_admin():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(Path(config.ROOT) / "app.py"), default_timeout=60)
    app.session_state["offline"] = False
    app.session_state["is_admin"] = "yes"
    app.session_state["jooble"] = {"ads": []}
    app.run()
    assert not app.exception and len(app.toggle) == 0 and "متصل مباشرة" not in _page(app)


def test_guardrails():
    root = Path(config.ROOT)
    assert "streamlit==1.69.0" in (root / "requirements.txt").read_text(encoding="utf-8").splitlines()
    assert "maxUploadSize = 10\n" in (root / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert config.MAX_UPLOAD_MB == 10
    assert auth.verify_password(None) is False
