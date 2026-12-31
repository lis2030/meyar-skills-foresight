"""واجهة نواة. التشغيل: streamlit run app.py"""
from html import escape

import streamlit as st

import advanced
import auth
import careers
import config
import guide
import studio
import ui
import views
from engine import brand, store

IS_ADMIN = auth.is_admin()
store.use(advanced.secret("DATABASE_URL"))  # بلا رابط تعمل المنصة بملف محلي
BRAND = config.BRAND_NAME

st.set_page_config(page_title=f"{BRAND} | {config.BRAND_TAGLINE}", page_icon=brand.mark(), layout="wide", initial_sidebar_state="collapsed")
st.html(f"<style>{(config.ROOT / 'assets' / 'style.css').read_text(encoding='utf-8')}</style>")

PAGES = {
    "home": ("الرئيسية", views.home),
    "guide": ("دليل المهن", guide.render),
    "school": ("بعد الثانوية", views.after_school),
    "creative": ("الصناعات الإبداعية", studio.render),
    "future": ("وظائف 2030", views.future_jobs),
    "ai": ("تأثير الذكاء الاصطناعي", careers.ai_jobs),
    "trial": ("جرّب مهنة", careers.try_job),
    "path": ("طريقي", views.my_path),
    "passport": ("ملفي المهني", careers.my_passport),
    "board": ("وظائف متاحة", views.board),
    "university": ("للجامعات", views.for_universities),
    "evidence": ("المصادر", views.evidence),
}
if IS_ADMIN:
    import admin

    PAGES = {"home": PAGES["home"], "admin": ("⚙ الإدارة", admin.render), **PAGES}
    if not st.session_state.get("landed"):  # بعد الدخول مباشرة ينتقل المشرف إلى لوحته
        st.session_state.update(landed=True, page="admin")
else:
    # لا يبقى للزائر أثر من جلسة المشرف السابقة
    for key in ("jooble", "landed", "sheet_memory", "new_code"):
        st.session_state.pop(key, None)
for key in [k for k in st.session_state if str(k).startswith("pr_")]:
    st.session_state[key] = st.session_state[key]  # مسودة المشروع تبقى عند فتح صفحة أخرى
if "page" not in st.session_state:  # رابط مباشر مثل ?page=trial يصلح لرمز QR في التجربة الميدانية
    st.session_state["page"] = st.query_params.get("page")
if st.session_state["page"] == "plans":  # الاشتراكات تبويب داخل «للجامعات»، والرابط القديم يعمل
    st.session_state.update(page="university", campus=views.CAMPUS[1])
if st.session_state["page"] not in PAGES:
    st.session_state["page"] = "home"
page = st.session_state["page"]
# «المصادر» رابطها أسفل الصفحة، و«وظائف متاحة» تظهر مع أول إعلان
MENU = [p for p in PAGES if p != "evidence" and (p != "board" or store.has_jobs())]


def pick(widget: str) -> None:
    if st.session_state.get(widget):  # الضغط على الصفحة المفتوحة لا يغلقها
        st.session_state["page"] = st.session_state[widget]


if IS_ADMIN:  # الزائر لا يرى شريطًا جانبيًا
    with st.sidebar:
        ui.html(f'<div class="side-brand">{ui.logo(40)}<small>الإصدار {config.VERSION}</small></div>')
        auth.sidebar_panel()

ui.html(f'<div class="topbar">{ui.logo(46)}<span>{escape(config.BRAND_TAGLINE)}</span></div>')
label = lambda p: PAGES[p][0]
st.session_state["nav"] = st.session_state["page_mobile"] = page if page in MENU else None
with st.container(key="nav_mobile"):  # على الهاتف: قائمة واحدة بدل صف أزرار
    st.selectbox("انتقل إلى", MENU, key="page_mobile", format_func=label, filter_mode=None, placeholder=label(page),
                 on_change=pick, args=("page_mobile",))
st.segmented_control("الصفحات", MENU, key="nav", format_func=label, label_visibility="collapsed", on_change=pick, args=("nav",))
PAGES[page][1]()

if page != "admin":  # صفحة الإدارة تعرض تذييلها مع إسناد المكنز
    form = views.feedback_url()
    if form:
        ui.html(f'<a class="feedback" href="{escape(form)}" target="_blank" rel="noopener">جرّبت نواة؟ شاركنا رأيك في دقيقة</a>')
    ui.html(f'<div class="site-footer"><span>{escape(BRAND)}</span><span>{escape(config.EVIDENCE_NOTICE)}</span></div>')
    with st.container(key="foot"):
        st.button("المصادر", key="foot_sources", type="tertiary", on_click=views.go, args=("evidence",))
        if not IS_ADMIN:
            auth.sidebar_panel()
if st.session_state.get("shown") != page:  # روابط أسفل الصفحة تفتح الصفحة الجديدة من أولها
    first, st.session_state["shown"] = "shown" not in st.session_state, page
    if not first:
        st.html(f"<script>/* {page} */document.querySelector('[data-testid=stMain]')?.scrollTo(0,0)</script>", unsafe_allow_javascript=True)
