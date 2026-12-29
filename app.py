"""واجهة نواة. التشغيل: streamlit run app.py"""
from html import escape

import streamlit as st

import auth
import careers
import config
import studio
import ui
import views

IS_ADMIN = auth.is_admin()
BRAND = st.session_state.get("brand", config.BRAND_NAME) if IS_ADMIN else config.BRAND_NAME

st.set_page_config(page_title=f"{BRAND} | {config.BRAND_TAGLINE}", page_icon="🧭", layout="wide",
                   initial_sidebar_state="auto" if IS_ADMIN else "collapsed")
st.html(f"<style>{(config.ROOT / 'assets' / 'style.css').read_text(encoding='utf-8')}</style>")

PAGES = {
    "home": ("الرئيسية", views.home),
    "school": ("بعد الثانوية", views.after_school),
    "creative": ("الصناعات الإبداعية", studio.render),
    "future": ("وظائف 2030", views.future_jobs),
    "ai": ("المهن والذكاء الاصطناعي", careers.ai_jobs),
    "trial": ("جرّب مهنة", careers.try_job),
    "path": ("طريقي", views.my_path),
    "passport": ("ملفي المهني", careers.my_passport),
    "board": ("وظائف متاحة", views.board),
    "university": ("للجامعات", views.university),
    "plans": ("الاشتراكات", views.plans),
    "evidence": ("الأدلة", views.evidence),
}
if IS_ADMIN:
    import admin

    PAGES["admin"] = ("⚙ الإدارة", admin.render)
    if not st.session_state.get("landed"):  # بعد الدخول مباشرة ينتقل المشرف إلى لوحته
        st.session_state.update(landed=True, page="admin")
else:
    # لا يبقى للزائر أثر من جلسة المشرف السابقة
    for key in ("jooble", "landed", "sheet_memory", "new_code"):
        st.session_state.pop(key, None)
for key in [k for k in st.session_state if str(k).startswith("pr_")]:
    st.session_state[key] = st.session_state[key]  # مسودة المشروع تبقى عند فتح صفحة أخرى
if st.session_state.get("page") not in PAGES:
    st.session_state["page"] = "home"

with st.sidebar:
    ui.html(f'<div class="side-brand">{ui.logo(38)}<div>{escape(BRAND)}<small>الإصدار {config.VERSION}</small></div></div>')
    auth.sidebar_panel()

ui.html(f'<div class="topbar">{ui.logo(34)}<b>{escape(BRAND)}</b><span>{escape(config.BRAND_TAGLINE)}</span></div>')
page = st.segmented_control("الصفحات", list(PAGES), key="page", format_func=lambda p: PAGES[p][0],
                            label_visibility="collapsed") or "home"
PAGES[page][1]()

if page != "admin":  # صفحة الإدارة تعرض تذييلها مع إسناد المكنز
    ui.html(f'<div class="site-footer"><span>{escape(BRAND)}</span><span>{escape(config.EVIDENCE_NOTICE)}</span></div>')
