"""واجهة نواة. التشغيل: streamlit run app.py"""
from html import escape

import streamlit as st

import advanced
import auth
import careers
import config
import crafts
import guide
import insight
import studio
import ui
import views
import way
from engine import atlas, brand, market, store

IS_ADMIN = auth.is_admin()
store.use(advanced.secret("DATABASE_URL"))  # بلا رابط تعمل المنصة بملف محلي
market.use(advanced.secret("RELIEFWEB_APPNAME"))
BRAND = config.BRAND_NAME

st.set_page_config(page_title=f"{BRAND} | {config.BRAND_TAGLINE}", page_icon=brand.mark(), layout="wide", initial_sidebar_state="collapsed")
st.html(f"<style>{(config.ROOT / 'assets' / 'style.css').read_text(encoding='utf-8')}</style>")

PAGES = {
    "home": ("الرئيسية", guide.home),
    "guide": ("المهن", guide.render),
    "hybrid": ("المهن الهجينة", insight.hybrid_page),
    "index": ("مؤشر نواة", insight.index_page),
    "school": ("اختر طريقك", crafts.render),
    "creative": ("الصناعات الإبداعية", studio.render),
    "future": ("وظائف 2030", views.future_jobs),
    "ai": ("تأثير الذكاء الاصطناعي", careers.ai_jobs),
    "path": ("طريقي", way.render),
    "passport": ("ملفي المهني", careers.my_passport),
    "board": ("وظائف متاحة", views.board),
    "university": ("للجامعات", views.for_universities),
    "evidence": ("المصادر", views.evidence),
}
if IS_ADMIN:
    import admin

    PAGES = {"home": PAGES["home"], "admin": ("الإدارة", admin.render), **PAGES}
    if not st.session_state.get("landed"):  # بعد الدخول مباشرة ينتقل المشرف إلى لوحته
        st.session_state.update(landed=True, page="admin")
else:
    # لا يبقى للزائر أثر من جلسة المشرف السابقة
    for key in ("jooble", "landed", "sheet_memory", "new_code"):
        st.session_state.pop(key, None)
for key in [k for k in st.session_state if str(k).startswith("pr_")]:
    st.session_state[key] = st.session_state[key]  # مسودة المشروع تبقى عند فتح صفحة أخرى
if "page" not in st.session_state:  # رابط مباشر مثل ?page=path يصلح لرمز QR في التجربة الميدانية
    st.session_state["page"] = st.query_params.get("page")
if st.session_state["page"] == "plans":  # الاشتراكات تبويب داخل «للجامعات»، والرابط القديم يعمل
    st.session_state.update(page="university", campus=views.CAMPUS[1])
if st.session_state["page"] == "employers":  # رابط مباشر نرسله للشركات: ?page=employers
    st.session_state.update(page="board", board_tab=views.EMPLOYER)
if st.session_state["page"] == "trial":  # تبويب أُلغي، ورابطه القديم يفتح المهن
    st.session_state["page"] = "guide"
if st.session_state["page"] not in PAGES:
    st.session_state["page"] = "home"
page = st.session_state["page"]
# التبويبات الأفقية: العنوان، ثم روابطه (الاسم، الصفحة، التبويب داخلها). المهن وأدواتي يفتحان أول صفحة، وتحتهما شريط ينقل بين صفحاتهما. للجامعات قائمة منسدلة.
MENU = [
    ("الرئيسية", [("الرئيسية", "home", {})]), ("المهن", [("دليل المهن", "guide", {}), ("المهن الهجينة", "hybrid", {})]), ("اختر طريقك", [("اختر طريقك", "school", {})]),
    ("الصناعات الإبداعية", [("الصناعات الإبداعية", "creative", {})]), ("وظائف 2030", [("وظائف 2030", "future", {})]),
    ("الذكاء الاصطناعي", [("تأثير الذكاء الاصطناعي", "ai", {})]), ("أدواتي", [("طريقي", "path", {}), ("ملفي المهني", "passport", {})]),
    ("للجامعات", [(name, "university", {"campus": name}) for name in views.CAMPUS]),
]
LINKS = [*(link for _, links in MENU for link in links), ("مؤشر نواة", "index", {}), ("انشر وظيفة", "board", {"board_tab": views.EMPLOYER}), ("المصادر", "evidence", {})]


def follow(links: list, widget: str) -> None:
    chosen = st.session_state.get(widget)
    if chosen is not None:
        open_page(*links[chosen][1:])


def open_page(target: str, state: dict) -> None:
    if target in ("guide", "home"):  # يفتح أول الصفحة لا آخر مهنة
        for key in (*guide.KEYS, "said"):
            st.session_state.pop(key, None)
    if target == "school":  # يبدأ من الأبواب الأربعة
        for key in crafts.KEYS:
            st.session_state.pop(key, None)
    views.go(target, **state)


if IS_ADMIN:  # الزائر لا يرى شريطًا جانبيًا
    with st.sidebar:
        ui.html(f'<div class="side-brand">{ui.logo(40)}<small>الإصدار {config.VERSION}</small></div>')
        auth.sidebar_panel()

with st.container(key="bar"):
    with st.container(key="tap_logo"):
        ui.html(ui.logo(42))
        st.button("افتح الرئيسية", key="go_home", on_click=open_page, args=("home", {}))
    ui.html(f'<span class="tagline">{escape(config.BRAND_TAGLINE)}</span>')
    if IS_ADMIN:
        st.button("الإدارة", key="nav_admin", type="tertiary", on_click=open_page, args=("admin", {}))
    st.button("مؤشر نواة", key="nav_index", type="tertiary", on_click=open_page, args=("index", {}))
    st.button("وظائف متاحة", key="nav_board", type="primary", on_click=open_page, args=("board", {}))
    with st.container(key="menu_phone"):  # على الهاتف: زر واحد يفتح كل الروابط
        st.menu_button("القائمة", range(len(LINKS)), key="nav_phone", format_func=lambda i: LINKS[i][0], on_click=follow, args=(LINKS, "nav_phone"))
with st.container(key="tabs"):
    for number, (name, links) in enumerate(MENU):
        with st.container(key=f"menu_{'on' if page in {link[1] for link in links} else 'off'}_{number}"):
            if links[0][1] == "university":
                st.menu_button(name, range(len(links)), key=f"nav_{number}", type="tertiary", format_func=lambda i, links=links: links[i][0],
                               on_click=follow, args=(links, f"nav_{number}"))
            else:
                st.button(name, key=f"nav_{number}", type="tertiary", on_click=open_page, args=links[0][1:])
inside = next((links for _, links in MENU if len({link[1] for link in links}) > 1 and page in {link[1] for link in links}), [])
if inside:
    with st.container(key="subtabs"):
        for name, target, state in inside:
            st.button(name, key=f"sub_{target}", type="primary" if target == page else "tertiary", on_click=open_page, args=(target, state))
PAGES[page][1]()

if page != "admin":  # صفحة الإدارة تعرض تذييلها مع إسناد المكنز
    form = views.feedback_url()
    if form:
        ui.html(f'<a class="feedback" href="{escape(form)}" target="_blank" rel="noopener">جرّبت نواة؟ شاركنا رأيك في دقيقة</a>')
    with st.container(key="footer"):
        about, sources, more = st.columns([3, 2, 2], gap="large")
        with about:
            ui.html(f'<div class="site-footer"><b>{escape(BRAND)}</b><p>{escape(config.EVIDENCE_NOTICE)}</p></div>')
        with sources:
            ui.html('<div class="site-footer"><b>بيانات المهن</b>' + "".join(
                f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(name)}</a>' for key, (name, url) in atlas.SOURCES.items() if key != "egypt") + "</div>")
        with more, st.container(key="foot"):
            ui.html('<div class="site-footer"><b>المنصة</b></div>')
            st.button("لأصحاب الأعمال: انشر وظيفة", key="foot_employers", type="tertiary", on_click=open_page, args=("board", {"board_tab": views.EMPLOYER}))
            st.button("المصادر والبحث", key="foot_sources", type="tertiary", on_click=open_page, args=("evidence", {}))
            if not IS_ADMIN:
                auth.sidebar_panel()
place = " ".join([page, *(str(st.session_state.get(k, "")) for k in guide.KEYS)]) if page == "guide" else page
if st.session_state.get("shown") != place:  # روابط أسفل الصفحة تفتح الصفحة الجديدة من أولها
    first, st.session_state["shown"] = "shown" not in st.session_state, place
    if not first:
        st.html(f"<script>/* {escape(place)} */document.querySelector('[data-testid=stMain]')?.scrollTo(0,0)</script>", unsafe_allow_javascript=True)
