"""وضع المشرف: يُرفض الدخول عند أي غياب أو خطأ (Fail-Closed)."""
import hmac

import streamlit as st

STATE_KEY = "is_admin"


def verify_password(candidate) -> bool:
    try:
        expected = st.secrets.get("ADMIN_PASSWORD")
    except Exception:  # ملف الأسرار غائب أو تالف
        return False
    if not isinstance(expected, str) or not expected or not isinstance(candidate, str):
        return False
    return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


def is_admin() -> bool:
    return st.session_state.get(STATE_KEY) is True


def login(candidate) -> bool:
    st.session_state[STATE_KEY] = verify_password(candidate)
    return is_admin()


def logout() -> None:
    # حذف قيم عناصر المشرف حتى يعود الزائر للوضع الآمن والاسم الافتراضي
    for key in (STATE_KEY, "offline", "brand"):
        st.session_state.pop(key, None)


def sidebar_panel() -> None:
    with st.expander("دخول المشرف"):
        if is_admin():
            st.button("تسجيل خروج المشرف", on_click=logout)
            return
        with st.form("admin_login", clear_on_submit=True):
            password = st.text_input("كلمة المرور", type="password")
            submitted = st.form_submit_button("دخول")
        if submitted:
            if login(password):
                st.rerun()
            st.error("تعذر الدخول.")
