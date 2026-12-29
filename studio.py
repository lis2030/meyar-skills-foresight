"""صفحة الصناعات الإبداعية: الفرصة، والمسارات، وملف المشروع، ومختبر الجامعة."""
from html import escape

import streamlit as st

import careers
import ui
import views
from engine import creative, future, passport, paths, store

TABS = ["الفرصة", "المسارات", "ابنِ مشروعك", "للجامعات"]


def link(url: str, name: str) -> str:
    return f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(name)}</a>'


def render() -> None:
    ui.html('<div class="hero live studio"><h1>الإبداع مهنة، وله سوق</h1><p>25 مسارًا إبداعيًا مرتبطة بأهداف مصر والدول العربية والعالم. '
            'اختر مسارك، واخرج بملف مشروع جاهز للتقديم.</p></div>')
    tabs = st.tabs(TABS, key="studio", on_change="rerun")
    for tab, section in zip(tabs, (opportunity, tracks, project, campus)):
        with tab:
            section()


def _open(tab: str, **state) -> None:
    views.go("creative", studio=tab, **state)


def _fact(value: str, text: str, source: str) -> str:
    publisher, _, url, _ = creative.SOURCES[source]
    return f'<div class="stat"><b>{escape(value)}</b><span>{escape(text)}</span>{link(url, publisher)}</div>'


def opportunity() -> None:
    for scope, name in creative.SCOPES.items():
        ui.section(name, "building" if scope == "egypt" else "radar")
        items = {k: s for k, s in creative.STRATEGIES.items() if s[0] == scope}
        if items:
            out = ""
            for key, (_, title, value, text, source, lesson) in items.items():
                publisher, _, url, _ = creative.SOURCES[source]
                out += (f'<div class="plan strategy"><h3>{escape(title)}</h3><b>{escape(value)}</b><p>{escape(text)}. {link(url, publisher)}</p>'
                        f'<p class="move"><b>لك أنت:</b> {escape(lesson)}</p><small>يخدمه {len(creative.by_strategy(key))} من 25 مسارًا</small></div>')
            ui.html(f'<div class="jobs">{out}</div>')
        extra = views.stat("1.7 تريليون $", "صادرات الخدمات الإبداعية في العالم سنة 2024", "unctad") if scope == "world" else ""
        ui.html('<div class="stats">' + "".join(_fact(*f) for f in creative.FACTS[scope]) + extra + "</div>")
    publisher, _, url, _ = creative.SOURCES["euromed"]
    ui.html(f'<div class="explain"><span><b>الفجوة:</b> دراسة من 2023 لم تجد في مصر استراتيجية وطنية واحدة للاقتصاد الإبداعي كله، بل استراتيجيات لقطاعات مثل '
            f'الحرف ({link(url, publisher)}). ولم نجد نحن استراتيجية أحدث منها تغطي القطاع كله.</span></div>')
    ui.html('<div class="explain"><span><b>الوجه الآخر:</b> اليونسكو تتوقع خسارة صنّاع الموسيقى 24% من إيراداتهم بحلول 2028 بسبب المحتوى المولّد آليًا. '
            f'{link(future.SOURCES["unesco"][2], "المصدر")}. لذلك نعرض مع كل مسار الوظائف التي تكبر والتي تتراجع.</span></div>')
    st.button("اختر مسارك", type="primary", on_click=_open, args=("المسارات",))


def tracks() -> None:
    left, right = st.columns([3, 2])
    family = left.segmented_control("اختر العائلة", list(paths.FAMILIES), default="heritage", format_func=paths.FAMILIES.get,
                                    key="family") or "heritage"
    goal = right.selectbox("أو اختر هدفًا تريد خدمته", [None, *creative.STRATEGIES], key="strategy",
                           format_func=lambda k: "كل الأهداف" if k is None else creative.STRATEGIES[k][1])
    options = paths.creative_paths() if goal else paths.creative_paths(family)
    if goal:
        options = {k: options[k] for k in creative.by_strategy(goal)}
    chosen = st.selectbox("اختر المسار", list(options), format_func=lambda k: options[k]["name"], key=f"path_{goal or family}")
    path = options[chosen]
    left, right = st.columns(2, gap="large")
    with left:
        ui.html(f'<div class="card pad"><h3>{escape(path["name"])}</h3><div class="job-label">المهارات</div>'
                f'<div class="chips">{"".join(ui.pill(s, "info") for s in path["skills"])}</div></div>')
        fits = "".join(f"<li><b>{escape(s[1])}:</b> {escape(s[2])} {escape(s[3])}. {link(creative.SOURCES[s[4]][2], 'المصدر')}</li>"
                       for s in creative.strategies(chosen))
        towns = "".join(f"<li><b>{field}:</b> " + "، ".join(link(u, n) for n, u in found) + "</li>" for field, found in creative.cities(chosen))
        ui.html(f'<div class="card pad"><h3>أهداف يخدمها هذا المسار</h3><ul>{fits}</ul>'
                + (f"<h3>مدن مبدعة في مجالك (شبكة اليونسكو)</h3><ul>{towns}</ul>" if towns else "") + "</div>")
        ui.html(f'<div class="card pad idea"><div class="job-label">مشروع تبدأ به</div><p><b>{escape(path["project"])}</b></p>'
                f'<div class="job-label">الشراكة الثلاثية</div><p>أنت (المبدع) + مكتبة جامعتك (المكان والمصادر) + جهة راعية. '
                f'جهات تناسب هذا المسار: {escape(path["sponsor"])}.</p></div>')
        st.button("ابنِ ملف مشروع في هذا المسار", type="primary", on_click=_open, args=("ابنِ مشروعك",), kwargs={"pr_path": chosen}, width="stretch")
        st.button("ابنِ طريقي في هذا المسار", on_click=views.go, args=("path",), kwargs={"goal": chosen}, width="stretch")
    with right:
        views.cards([views.job_card(future.JOBS[k]) for k in path["jobs"]])
    st.caption("ربط المسارات بالأهداف اجتهاد من نواة، ولا يعني دعمًا رسميًا. فكرة الشراكة الثلاثية من توصيات الدراسة، والجهات اقتراحات وليست اتفاقات قائمة.")


def _place() -> None:
    """يكتب ما يميز المحافظة إن كان لدينا مصدر منشور، ولا يمسح ما كتبه المستخدم."""
    known = {text for text, _ in creative.PLACES.values()}
    if st.session_state.get("pr_unique", "") in known | {""}:
        st.session_state["pr_unique"] = creative.PLACES.get(st.session_state["pr_place"], ("",))[0]


def _keep(name: str) -> None:
    mine = careers.book()
    mine["proofs"] = passport.clean({"proofs": [*mine["proofs"], {"title": f"مشروع: {name}", "link": ""}]})["proofs"]
    views.go("passport")


def project() -> None:
    options = paths.creative_paths()
    left, right = st.columns([3, 2], gap="large")
    with left:
        a, b = st.columns(2)
        path = a.selectbox("المسار", list(options), format_func=lambda k: options[k]["name"], key="pr_path")
        place = b.selectbox("المحافظة", creative.GOVERNORATES, key="pr_place", on_change=_place)
        name = st.text_input("اسم المشروع", key="pr_name", max_chars=80, placeholder="اسم قصير يسهل تذكره")
        problem = st.text_area("ما المشكلة، ومن يعاني منها؟", key="pr_problem", max_chars=500, height=80,
                               placeholder="مثال: حرفيو قريتي يبيعون للزائر فقط، ولا يصلون إلى مشتر خارج المحافظة")
        idea = st.text_area("فكرتك في سطرين", key="pr_idea", max_chars=500, height=80, placeholder=options[path]["project"])
        unique = st.text_input("ما الذي يميز مكانك؟", key="pr_unique", max_chars=200, placeholder="حرفة أو حكاية أو موقع أو لهجة")
        if place in creative.PLACES and unique == creative.PLACES[place][0]:
            ui.html(f'<small>{link(creative.PLACES[place][1], "مصدر هذه المعلومة")}</small>')
        markets = st.multiselect("السوق", list(creative.MARKETS), default=["local"], format_func=lambda k: creative.MARKETS[k][0],
                                 key="pr_markets", placeholder="اختر سوقًا") or ["local"]
        a, b, c = st.columns(3)
        start = a.number_input("تكلفة البداية (جنيه)", 0, 100_000_000, 5000, 500, key="pr_start")
        price = b.number_input("سعر الوحدة", 0, 10_000_000, 250, 10, key="pr_price")
        cost = c.number_input("تكلفة الوحدة", 0, 10_000_000, 150, 10, key="pr_cost")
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
    b.button("أضفه إلى ملفي المهني", on_click=_keep, args=(name.strip() or options[path]["name"],), width="stretch")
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
