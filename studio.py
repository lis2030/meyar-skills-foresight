"""صفحة الصناعات الإبداعية: المهن الإبداعية، وملف المشروع، ومختبر الجامعة."""
from html import escape

import streamlit as st

import careers
import guide
import ui
import views
from engine import atlas, creative, future, passport, places, store

TABS = ["المهن الإبداعية", "ابنِ مشروعك", "للجامعات"]


def link(url: str, name: str) -> str:
    return f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(name)}</a>'


def render() -> None:
    views.banner("الإبداع مهنة، وله سوق", f"{len(creative.jobs())} مهنة إبداعية بمهاراتها واتجاهها. اختر مهنتك، واخرج بملف مشروع جاهز للتقديم.", "02")
    ui.html('<div class="stats">' + _fact("600 مليون $", "صادرات الحرف اليدوية المستهدفة في مصر سنة 2030، مع 120 ألف فرصة عمل جديدة", "crafts")
            + _fact("346 ألف", "وظيفة ثقافية تستهدفها السعودية في 2030", "saudijobs") + _fact("3.55%", "من وظائف العالم في الصناعات الثقافية والإبداعية", "unesco25") + "</div>")
    tabs = st.tabs(TABS, key="studio", on_change="rerun")
    for tab, section in zip(tabs, (occupations, project, campus)):
        with tab:
            section()


def _fact(value: str, text: str, source: str) -> str:
    publisher, _, url, _ = creative.SOURCES[source]
    return f'<div class="stat"><b>{escape(value)}</b><span>{escape(text)}{link(url, publisher)}</span></div>'


def occupations() -> None:
    sizes = creative.sizes()
    names = {"": f"الكل {sum(sizes.values())}", **{k: f"{name} {sizes[k]}" for k, name in creative.FAMILIES.items()}}
    family = st.segmented_control("العائلة", list(names), default="", format_func=names.get, key="family", label_visibility="collapsed", on_change=views._from_start) or ""
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    text = left.text_input("ابحث في المهن الإبداعية", key="creative_search", placeholder="مصور، مخرج، خزّاف، illustrator", on_change=views._from_start)
    goal = right.selectbox("تخدم هدفًا بعينه", ["", *creative.STRATEGIES], key="strategy", format_func=lambda k: creative.STRATEGIES[k][1] if k else "كل الأهداف", on_change=views._from_start)
    found = creative.jobs(family, goal)
    if text.strip():
        inside = {j["id"] for j in found}
        found = [j for j in atlas.search(text, len(atlas.jobs())) if j["id"] in inside]
    if found:
        guide.paged(found, "cr")
    else:
        st.info("لا توجد مهنة إبداعية بهذه الشروط. جرّب اسمًا آخر، أو ابحث في صفحة «المهن».")
    ui.html(f'<p class="source">القائمة من المجموعات التي يعدّها {link(creative.FRAME[1], creative.FRAME[0])} ثقافية، ومعها فنيو الصوت والصورة من قائمة يوروستات. '
            f"التقسيم إلى عائلات واستبعاد {len(creative._LEFT)} مهنة تشغيل وإصلاح من نواة.</p>")


START = {"pr_place": creative.GOVERNORATES[0], "pr_markets": ["local"], "pr_start": 5000, "pr_price": 250, "pr_cost": 150}


def _sync() -> tuple:
    """يحدّث الخانات التي كتبتها نواة عند تغيير المهنة أو المحافظة، ولا يلمس ما كتبه المستخدم."""
    state = st.session_state
    for key, value in START.items():
        state.setdefault(key, value)
    if not creative.is_creative(state.get("pr_path")):
        state["pr_path"] = creative.jobs()[0]["id"]
    now, before = (creative.kind(state["pr_path"]), state["pr_place"]), state.get("pr_auto", {})
    if state.get("pr_auto_for") != now:
        fresh = {"unique": places.advantage(now[1], now[0])}
        if state.get("pr_example"):
            fresh = places.example(now[1], now[0])
        for field, value in fresh.items():
            if state.get(f"pr_{field}", "") in ("", before.get(field)):
                state[f"pr_{field}"] = value
        state.update(pr_auto=fresh, pr_auto_for=now)
    return state["pr_path"], now[1]


def _example() -> None:
    state = st.session_state
    fresh = places.example(state["pr_place"], creative.kind(state["pr_path"]))
    state.update({f"pr_{k}": v for k, v in fresh.items()}, pr_auto=fresh, pr_example=True)


def _clear() -> None:
    for key in [k for k in st.session_state if str(k).startswith("pr_") and k not in ("pr_path", "pr_place")]:
        del st.session_state[key]


def _keep(name: str) -> None:
    mine, title = careers.book(), f"مشروع: {name}"
    if title not in [p["title"] for p in mine["proofs"]]:
        mine["proofs"] = passport.clean({"proofs": [*mine["proofs"], {"title": title, "link": ""}]})["proofs"]
    st.session_state["pr_kept"] = title


def place_facts(place: str) -> str:
    out = ""
    for text, source in places.facts(place):
        proof = link(source[1], source[0]) if source else f"<small>({places.PENDING})</small>"
        out += f"<li>{escape(text)} {proof}</li>"
    return f"<ul>{out}</ul>"


def project() -> None:
    options = {j["id"]: j for j in creative.jobs()}
    path, place = _sync()
    kind = creative.kind(path)
    left, right = st.columns([3, 2], gap="large")
    with left:
        a, b = st.columns(2)
        a.button("املأ بمثال جاهز", icon=":material/auto_awesome:", on_click=_example, key="fill_example", width="stretch",
                 help="مثال كامل يناسب المهنة والمحافظة، وتعدّله كما تريد")
        b.button("ابدأ من جديد", icon=":material/restart_alt:", on_click=_clear, key="clear_project", width="stretch")
        a, b = st.columns(2)
        a.selectbox(f"المهنة ({len(options)})", list(options), format_func=lambda k: atlas.label(options[k]), key="pr_path")
        b.selectbox("المحافظة", creative.GOVERNORATES, key="pr_place")
        name = st.text_input("اسم المشروع", key="pr_name", max_chars=80, placeholder=places.example(place, kind)["name"])
        problem = st.text_area("ما المشكلة، ومن يعاني منها؟", key="pr_problem", max_chars=500, height=80,
                               placeholder="مثال: " + places.problem(place, kind))
        idea = st.text_area("فكرتك في سطرين", key="pr_idea", max_chars=500, height=80, placeholder=creative.start(path)["project"])
        unique = st.text_area("ما الذي يميز مكانك؟", key="pr_unique", max_chars=400, height=80,
                              placeholder="حرفة أو حكاية أو موقع أو لهجة")
        if place in places.PLACES:
            with st.expander(f"ما نعرفه عن {place}، ومصادره"):
                ui.html(place_facts(place))
        if st.session_state.get("pr_example"):
            st.caption("هذا مثال للتوضيح، والأرقام تقديرية. تحقق من المشكلة في مقابلاتك قبل أن تقدم الملف.")
        markets = st.multiselect("السوق", list(creative.MARKETS), format_func=lambda k: creative.MARKETS[k][0],
                                 key="pr_markets", placeholder="اختر سوقًا") or ["local"]
        a, b, c = st.columns(3)
        start = a.number_input("تكلفة البداية (جنيه)", 0, 100_000_000, step=500, key="pr_start")
        price = b.number_input("سعر الوحدة", 0, 10_000_000, step=10, key="pr_price")
        cost = c.number_input("تكلفة الوحدة", 0, 10_000_000, step=10, key="pr_cost")
    data = {"path": path, "place": place, "name": name.strip(), "problem": problem.strip(), "idea": idea.strip(), "unique": unique.strip(),
            "markets": markets, "start": start, "price": price, "cost": cost}
    money = creative.economics(start, price, cost)
    with right:
        filled = [("الاسم", name), ("المشكلة", problem), ("الفكرة", idea), ("ما يميز المكان", unique), ("سعر يغطي التكلفة", money["margin"] > 0)]
        ready = sum(bool(v) and bool(str(v).strip()) for _, v in filled)
        ui.section("جاهزية الملف", "file")
        ui.html(f'<div class="bars"><div><span>اكتمل</span><i><em style="width:{20 * ready}%"></em></i><b dir="ltr">{ready} / 5</b></div></div>')
        ui.html("".join(ui.pill(f"{'✓' if v and str(v).strip() else '○'} {k}", "up" if v and str(v).strip() else "") for k, v in filled))
        if money["units"] is None:
            st.warning("سعر الوحدة لا يغطي تكلفتها. ارفع السعر أو خفض التكلفة.")
        else:
            ui.html(f'<div class="answer up"><small>نقطة التعادل</small><b>{money["units"]:,} وحدة</b>'
                    f'<span>بعدها يبدأ الربح: {money["margin"]:,} جنيه من كل وحدة ({money["share"]}% من السعر).</span></div>')
        ui.section("أهداف تذكرها في تقديمك", "radar")
        ui.html('<ul class="serve">' + "".join(f"<li>مشروعك يخدم <b>{escape(s[1])}</b>: {escape(s[2])} {escape(s[3])}. {link(creative.SOURCES[s[4]][2], 'المصدر')}</li>" for s in creative.strategies(path)) + "</ul>")
        st.caption("السطور جاهزة للنسخ، وهي في الملف الذي تنزّله. الربط من نواة ولا يعني دعمًا رسميًا.")
        with st.expander("احمِ حقوقك قبل النشر"):
            ui.html("<ul>" + "".join(f"<li>{escape(r)}</li>" for r in creative.RIGHTS) + "</ul>")
    ui.section("خطة 90 يومًا", "route")
    ui.table(["المدة", "العمل", "الدليل على أنه تم"], [[escape(x) for x in row] for row in creative.plan(path, data["idea"])])
    a, b = st.columns(2)
    a.download_button("نزّل ملف المشروع", creative.dossier_html(data), "creative_project.html", "text/html", type="primary",
                      icon=":material/download:", width="stretch")
    title = name.strip() or options[path]["ar"]
    b.button("أضفه إلى ملفي المهني", on_click=_keep, args=(title,), width="stretch")
    if st.session_state.get("pr_kept") == f"مشروع: {title}":
        a, b = st.columns([3, 2], vertical_alignment="center")
        a.success(f"أُضيف «{title}» إلى ملفك المهني.")
        b.button("افتح ملفي المهني وانسخ الكود", on_click=views.go, args=("passport",), type="primary", width="stretch")
    st.caption("ما تكتبه يبقى في جلستك ولا نحفظه. راجع الملف قبل تقديمه، فالأرقام أرقامك أنت.")


def campus() -> None:
    ui.html('<div class="card pad"><h3>مختبر الإبداع في مكتبة الجامعة</h3><p>المكتبة عندها المكان والمصادر، والطلاب عندهم الموهبة، والجهات تبحث عن محتوى '
            'ومنتجات. اختر المهن المناسبة لكلياتك، وخذ خطة سنة بمؤشرات تقاس.</p></div>')
    options = {j["id"]: j for j in creative.jobs()}
    chosen = st.multiselect("اختر حتى 4 مهن", list(options), default=[atlas.by_english(n)["id"] for n in ("cultural archive manager", "graphic designer")], max_selections=4,
                            format_func=lambda k: atlas.label(options[k]), key="hub_paths", placeholder="اختر مهنة")
    if not chosen:
        return
    ui.table(["المرحلة", "العمل", "المؤشر المقترح"], [[escape(v) for v in row.values()] for row in creative.hub_plan(chosen)])
    sub = store.current(st.session_state.get("subscriber"))
    if sub and sub["plan"] != "employer":
        st.download_button("نزّل المقترح باسم مؤسستكم", creative.hub_html(sub["institution"], chosen), "creative_hub.html", "text/html",
                           type="primary", icon=":material/download:")
    else:
        st.button("اشترك لتنزيل المقترح باسم جامعتك", on_click=views.go, args=("plans",))
    with st.expander("أرقام وخطط منشورة تدعم مقترحك"):
        for scope, name in creative.SCOPES.items():
            plans = "".join(_fact(s[2], f"{s[1]}: {s[3]}", s[4]) for s in creative.STRATEGIES.values() if s[0] == scope)
            ui.html(f'<h3>{name}</h3><div class="stats">{plans}' + "".join(_fact(*f) for f in creative.FACTS[scope]) + "</div>")
        publisher, _, url, _ = creative.SOURCES["euromed"]
        ui.html(f'<p><b>الفجوة:</b> دراسة من 2023 لم تجد في مصر استراتيجية وطنية واحدة للاقتصاد الإبداعي كله، بل استراتيجيات لقطاعات مثل الحرف ({link(url, publisher)}). ولم نجد أحدث منها تغطي القطاع كله.</p>'
                f'<p><b>الوجه الآخر:</b> اليونسكو تتوقع خسارة صنّاع الموسيقى 24% من إيراداتهم بحلول 2028 بسبب المحتوى المولّد آليًا ({link(future.SOURCES["unesco"][2], "المصدر")}).</p>')
    st.caption("المؤشرات أهداف مقترحة للنقاش، وليست نتائج محققة.")
