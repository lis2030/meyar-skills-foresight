"""صفحة الصناعات الإبداعية: الفرصة، والمسارات، وملف المشروع، ومختبر الجامعة."""
from html import escape

import streamlit as st

import careers
import ui
import views
from engine import creative, future, passport, paths, places, store

TABS = ["الفرصة", "المسارات", "ابنِ مشروعك", "للجامعات"]


def link(url: str, name: str) -> str:
    return f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(name)}</a>'


def render() -> None:
    views.banner("الإبداع مهنة، وله سوق", "25 مسارًا إبداعيًا مرتبطة بأهداف مصر والدول العربية والعالم. اختر مسارك، واخرج بملف مشروع جاهز للتقديم.", "02")
    tabs = st.tabs(TABS, key="studio", on_change="rerun")
    for tab, section in zip(tabs, (opportunity, tracks, project, campus)):
        with tab:
            section()


def _open(tab: str, **state) -> None:
    views.go("creative", studio=tab, **state)


def _fact(value: str, text: str, source: str) -> str:
    publisher, _, url, _ = creative.SOURCES[source]
    return f'<div class="stat"><b>{escape(value)}</b><span>{escape(text)}{link(url, publisher)}</span></div>'


def opportunity() -> None:
    for scope, name in creative.SCOPES.items():
        ui.section(name, "building" if scope == "egypt" else "radar")
        items = {k: s for k, s in creative.STRATEGIES.items() if s[0] == scope}
        if items:
            out = ""
            for key, (_, title, value, text, source, lesson) in items.items():  # خمسة صفوف محاذاة بين البطاقات
                publisher, _, url, _ = creative.SOURCES[source]
                out += (f'<div class="strategy"><h3>{escape(title)}</h3><b>{escape(value)}</b><p>{escape(text)}.</p>'
                        f'<p class="move"><b>لك أنت:</b> {escape(lesson)}</p><small>{link(url, publisher)}<span>يخدمه {len(creative.by_strategy(key))} من 25 مسارًا</span></small></div>')
            ui.html(f'<div class="aligned n{len(items)}">{out}</div>')
        extra = views.stat("1.7 تريليون $", "صادرات الخدمات الإبداعية في العالم سنة 2024", "unctad") if scope == "world" else ""
        ui.html('<div class="stats">' + "".join(_fact(*f) for f in creative.FACTS[scope]) + extra + "</div>")
    publisher, _, url, _ = creative.SOURCES["euromed"]
    ui.html(f'<div class="notes"><p><b>الفجوة:</b> دراسة من 2023 لم تجد في مصر استراتيجية وطنية واحدة للاقتصاد الإبداعي كله، بل استراتيجيات لقطاعات مثل '
            f'الحرف ({link(url, publisher)}). ولم نجد نحن استراتيجية أحدث منها تغطي القطاع كله.</p>'
            '<p><b>الوجه الآخر:</b> اليونسكو تتوقع خسارة صنّاع الموسيقى 24% من إيراداتهم بحلول 2028 بسبب المحتوى المولّد آليًا. '
            f'{link(future.SOURCES["unesco"][2], "المصدر")}. لذلك نعرض مع كل مسار الوظائف التي تكبر والتي تتراجع.</p></div>')
    st.button("اختر مسارك", type="primary", on_click=_open, args=("المسارات",))


def tracks() -> None:
    left, middle, right = st.columns([11, 9, 8], vertical_alignment="bottom")
    family = left.segmented_control("اختر العائلة", list(paths.FAMILIES), default="heritage", format_func=paths.FAMILIES.get,
                                    key="family") or "heritage"
    goal = right.selectbox("أو اختر هدفًا تريد خدمته", [None, *creative.STRATEGIES], key="strategy",
                           format_func=lambda k: "كل الأهداف" if k is None else creative.STRATEGIES[k][1])
    options = paths.creative_paths() if goal else paths.creative_paths(family)
    if goal:
        options = {k: options[k] for k in creative.by_strategy(goal)}
    chosen = middle.selectbox("اختر المسار", list(options), format_func=lambda k: options[k]["name"], key=f"path_{goal or family}")
    path = options[chosen]
    with st.container(key="track"):
        words, buttons = st.columns([5, 3], vertical_alignment="center")
        words.html(f'<h3>{escape(path["name"])}</h3><div class="skills">{"".join(f"<span>{escape(s)}</span>" for s in path["skills"])}</div>')
        with buttons:
            a, b = st.columns([3, 2])
            a.button("ابنِ ملف مشروع", key="track_project", type="primary", on_click=_open, args=("ابنِ مشروعك",), kwargs={"pr_path": chosen}, width="stretch")
            b.button("ابنِ طريقي", key="track_path", on_click=views.go, args=("path",), kwargs={"goal": chosen}, width="stretch")
    fits = "".join(f'<div><b>{escape(s[2])}</b><p><strong>{escape(s[1])}</strong> {escape(s[3])}. {link(creative.SOURCES[s[4]][2], "المصدر")}</p></div>'
                   for s in creative.strategies(chosen))
    towns = "".join(f"<p><b>{field}:</b> {'، '.join(found)}</p>" for field, found in creative.cities(chosen))
    ui.html(f'<div class="pair"><div class="card"><h3>أهداف يخدمها هذا المسار</h3><div class="rows goals">{fits}</div>'
            + (f"<h3>مدن مبدعة في مجالك ({link(places.UCCN[1], 'شبكة اليونسكو')})</h3>{towns}" if towns else "") + "</div>"
            f'<div class="card"><h3>مشروع تبدأ به</h3><p><b>{escape(path["project"])}</b></p><h3>الشراكة الثلاثية</h3><div class="rows goals"><div><b>أنت</b><p>المبدع</p></div>'
            f'<div><b>المكتبة</b><p>مكتبة جامعتك: المكان والمصادر</p></div><div><b>الراعي</b><p>جهات تناسب هذا المسار: {escape(path["sponsor"])}</p></div></div></div></div>')
    ui.html("<h2>وظائف هذا المسار</h2>")
    views.cards([views.job_card(future.JOBS[k]) for k in path["jobs"]])
    st.caption("ربط المسارات بالأهداف اجتهاد من نواة، ولا يعني دعمًا رسميًا. فكرة الشراكة الثلاثية من توصيات الدراسة، والجهات اقتراحات وليست اتفاقات قائمة.")


START = {"pr_place": creative.GOVERNORATES[0], "pr_markets": ["local"], "pr_start": 5000, "pr_price": 250, "pr_cost": 150}


def _sync() -> tuple:
    """يحدّث الخانات التي كتبتها نواة عند تغيير المسار أو المحافظة، ولا يلمس ما كتبه المستخدم."""
    state = st.session_state
    for key, value in {**START, "pr_path": next(iter(paths.creative_paths()))}.items():
        state.setdefault(key, value)
    now, before = (state["pr_path"], state["pr_place"]), state.get("pr_auto", {})
    if state.get("pr_auto_for") != now:
        fresh = {"unique": places.advantage(now[1], now[0])}
        if state.get("pr_example"):
            fresh = places.example(now[1], now[0])
        for field, value in fresh.items():
            if state.get(f"pr_{field}", "") in ("", before.get(field)):
                state[f"pr_{field}"] = value
        state.update(pr_auto=fresh, pr_auto_for=now)
    return now


def _example() -> None:
    state = st.session_state
    fresh = places.example(state["pr_place"], state["pr_path"])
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
    options = paths.creative_paths()
    path, place = _sync()
    left, right = st.columns([3, 2], gap="large")
    with left:
        a, b = st.columns(2)
        a.button("املأ بمثال جاهز", icon=":material/auto_awesome:", on_click=_example, key="fill_example", width="stretch",
                 help="مثال كامل يناسب المسار والمحافظة، وتعدّله كما تريد")
        b.button("ابدأ من جديد", icon=":material/restart_alt:", on_click=_clear, key="clear_project", width="stretch")
        a, b = st.columns(2)
        a.selectbox("المسار", list(options), format_func=lambda k: options[k]["name"], key="pr_path")
        b.selectbox("المحافظة", creative.GOVERNORATES, key="pr_place")
        name = st.text_input("اسم المشروع", key="pr_name", max_chars=80, placeholder=places.example(place, path)["name"])
        problem = st.text_area("ما المشكلة، ومن يعاني منها؟", key="pr_problem", max_chars=500, height=80,
                               placeholder="مثال: " + places.problem(place, path))
        idea = st.text_area("فكرتك في سطرين", key="pr_idea", max_chars=500, height=80, placeholder=options[path]["project"])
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
        ui.html('<div class="chips">' + "".join(ui.pill(s[1], "info") for s in creative.strategies(path)) + "</div>")
        with st.expander("احمِ حقوقك قبل النشر"):
            ui.html("<ul>" + "".join(f"<li>{escape(r)}</li>" for r in creative.RIGHTS) + "</ul>")
    ui.section("خطة 90 يومًا", "route")
    ui.table(["المدة", "العمل", "الدليل على أنه تم"], [[escape(x) for x in row] for row in creative.plan(path, data["idea"])])
    a, b = st.columns(2)
    a.download_button("نزّل ملف المشروع", creative.dossier_html(data), "creative_project.html", "text/html", type="primary",
                      icon=":material/download:", width="stretch")
    title = name.strip() or options[path]["name"]
    b.button("أضفه إلى ملفي المهني", on_click=_keep, args=(title,), width="stretch")
    if st.session_state.get("pr_kept") == f"مشروع: {title}":
        a, b = st.columns([3, 2], vertical_alignment="center")
        a.success(f"أُضيف «{title}» إلى ملفك المهني.")
        b.button("افتح ملفي المهني وانسخ الكود", on_click=views.go, args=("passport",), type="primary", width="stretch")
    st.caption("ما تكتبه يبقى في جلستك ولا نحفظه. راجع الملف قبل تقديمه، فالأرقام أرقامك أنت.")


def campus() -> None:
    ui.html('<div class="card pad"><h3>مختبر الإبداع في مكتبة الجامعة</h3><p>المكتبة عندها المكان والمصادر، والطلاب عندهم الموهبة، والجهات تبحث عن محتوى '
            'ومنتجات. اختر المسارات المناسبة لكلياتك، وخذ خطة سنة بمؤشرات تقاس.</p></div>')
    options = paths.creative_paths()
    chosen = st.multiselect("اختر حتى 4 مسارات", list(options), default=["digital_heritage", "creative_marketing"], max_selections=4,
                            format_func=lambda k: options[k]["name"], key="hub_paths", placeholder="اختر مسارًا")
    if not chosen:
        return
    ui.table(["المرحلة", "العمل", "المؤشر المقترح"], [[escape(v) for v in row.values()] for row in creative.hub_plan(chosen)])
    sub = store.current(st.session_state.get("subscriber"))
    if sub and sub["plan"] != "employer":
        st.download_button("نزّل المقترح باسم مؤسستكم", creative.hub_html(sub["institution"], chosen), "creative_hub.html", "text/html",
                           type="primary", icon=":material/download:")
    else:
        st.button("اشترك لتنزيل المقترح باسم جامعتك", on_click=views.go, args=("plans",))
    st.caption("المؤشرات أهداف مقترحة للنقاش، وليست نتائج محققة.")
