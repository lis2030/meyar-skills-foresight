"""«اختر طريقك» والحرف: كل رقم من البيانات، وكل طريق له مصدر، ولا وعد بلا دليل."""
import pytest

import config
from engine import adskills, atlas, craft_art, crafts


def _open(**state):
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=60)
    for key, value in state.items():
        app.session_state[key] = value
    app.run()
    assert not app.exception
    return app


_page = lambda app: " ".join(h.body for h in app.get("html") if "<style>" not in h.body)
_press = lambda app, key: next(b for b in app.button if b.key == key).click().run()


def test_twelve_crafts_are_complete_and_half_are_creative():
    found = crafts.all_crafts()
    assert len(found) == 12 and sum(c["family"] == "art" for c in found.values()) == 6
    for c in found.values():
        assert all(c[k] for k in ("day", "kit", "safe", "first")) and c["plus"] and all(atlas.by_english(goal) and len(jobs) == 2 for *_, jobs, goal in c["plus"]) and 3 <= len(c["steps"]) <= 6
        assert crafts.openings(c, [{"title": c["name"]}]), c["name"]


def test_numbers_come_from_the_data_and_bad_news_is_not_hidden():
    found = crafts.all_crafts()
    assert crafts.numbers(found["welding"])["forecast"][1] == "down" and crafts.numbers(found["cooling"])["forecast"] is None
    p = crafts.picture()
    assert (p["up"], p["told"], p["low"], p["all"]) == (37, 58, 94, 104) and 8.5e6 < p["workers"] < 8.7e6
    page = _page(_open(page="school", road="diploma", craft="welding"))
    assert "تتراجع" in page and "3,866 جنيه" in page
    assert "لا توقع منشور" in _page(_open(page="school", road="diploma", craft="cooling"))


def test_every_way_names_a_real_source():
    for ways in crafts.WAYS.values():
        for icon, _, _, keys in ways:
            assert craft_art.draw(icon, "prep").startswith("<svg")
            assert all(k in crafts.SOURCES for k in keys)
    assert all(url.startswith("https://") for _, _, url in crafts.SOURCES.values())


def test_four_doors_open_and_university_path_still_works():
    app = _open(page="school")
    assert len([b for b in app.button if str(b.key).startswith("road_page_")]) == 4 and "التخرج المتوقع" not in _page(app)
    _press(app, "road_page_general")
    assert "التخرج المتوقع" in _page(app)
    _press(app, "road_page_prep")
    assert not app.exception and "التلمذة الصناعية" in _page(app) and "متوقفة" in _page(app)
    _press(app, "road_page_craft")
    _press(app, "craft_pottery")
    assert not app.exception and "خزّاف" in _page(app)
    _press(app, "plus_pottery_0")
    assert not app.exception and app.session_state["page"] == "path" and app.session_state["goal"] == atlas.by_english("ceramicist")["id"]


@pytest.mark.parametrize("craft", list(crafts.all_crafts()))
def test_every_craft_page_opens(craft):
    page = _page(_open(page="school", road="diploma", craft=craft))
    assert crafts.all_crafts()[craft]["name"] in page and "السلامة أولًا" in page


def test_home_doors_lead_to_the_page():
    app = _open(page="home")
    _press(app, "road_home_diploma")
    assert not app.exception and app.session_state["page"] == "school" and "بعد الدبلوم: شهادتك بداية" in _page(app)


def test_break_even_is_right_and_refuses_a_losing_price():
    assert crafts.break_even(12000, 3000, 250, 100) == (20, 27) and crafts.break_even(0, 3000, 100, 100) is None
    app = _open(page="school", road="craft", craft="wood")
    for key, value in (("shop_start", 12000), ("shop_month", 3000), ("shop_price", 250), ("shop_cost", 100)):
        app.number_input(key=key).set_value(value)
    app.run()
    assert not app.exception and "<b>20</b><span>عملًا في الشهر" in _page(app) and "<strong>27</strong>" in _page(app)


def test_craft_jobs_are_workers_not_engineers_and_open_filtered():
    from engine import market
    import openings
    ad = lambda title: {"title": title}
    electric = crafts.all_crafts()["electric"]
    assert [a["title"] for a in crafts.openings(electric, [ad("Electrician"), ad("Electrical Technician"), ad("Electrical Engineer"), ad("Accountant"), ad("كهربائي مباني")])] == ["Electrician", "Electrical Technician", "كهربائي مباني"]


def test_craft_ads_are_understood():
    found = adskills.skills("المطلوب فني لديه خبرة في التركيبات الكهربائية ولوحات كهرباء وأنظمة الطاقة الشمسية")
    assert {"التركيبات الكهربائية", "أنظمة الطاقة الشمسية"} <= set(found)
    assert adskills.field("كهربائي") == "engineering" and adskills.field("Welder") == "engineering" and adskills.field("نجار أثاث") == "engineering"
    assert "اللحام" in adskills.skills("MIG and TIG welding") and "النجارة" in adskills.skills("carpentry skills")


def test_every_craft_and_door_has_its_own_picture():
    import xml.etree.ElementTree as tree
    seen = set()
    for key in [*crafts.all_crafts(), *crafts.ROADS]:
        tree.fromstring(craft_art.draw(key))
        seen.add(craft_art.draw(key))
        assert craft_art.back(key).startswith("#")
    tree.fromstring(craft_art.medal("wood"))
    tree.fromstring(craft_art.roads([(k, v[0]) for k, v in crafts.ROADS.items()]))
    assert len(seen) == 16


def test_style_names_are_not_reused_between_job_facts_and_company_sheets():
    css = (config.ROOT / "assets" / "style.css").read_text(encoding="utf-8")
    assert css.count("\n.facts {") == 1 and ".sheet dt" in css  # تكرار الاسم أفسد بطاقات المهنة مرة
