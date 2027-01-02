"""بوابة أصحاب الأعمال: حساب لكل شركة، منه تكتب إعلاناتها وتديرها وترى أرقامها.

إعلان الشركة غير الموثّقة ينتظر المشرف. والموثّقة يُنشر إعلانها فورًا، إلا إن ظهر فيه ما يستحق المراجعة.

لا نستقبل متقدمين ولا سيرًا ذاتية: التقديم على رابط صاحب العمل وحده.
"""
import hashlib
import json
import re
import secrets
import time
from datetime import date, timedelta
from html import escape
from urllib.parse import urlsplit

import streamlit as st

import config
import ui
import views
from engine import adskills, mailer, store

MAX_DAYS, PER_SESSION, CODE_LIFE = 90, 15, 15 * 60
MIN_PASSWORD, SIGNUPS_A_DAY, ENOUGH = 10, 200, 5  # ENOUGH: أقل عدد مهتمين نعرض مهاراتهم مجمعة، حتى لا يُعرف أحد
MINE, NEW, ACCOUNT = "إعلاناتي", "إعلان جديد", "الحساب"
ARAB = {k.lower(): v for k, v in config.COUNTRIES.items()}
YEARS = {0: "لا يشترط خبرة", 1: "سنة على الأقل", 2: "سنتان على الأقل", 3: "3 سنوات على الأقل", 4: "4 سنوات على الأقل", 5: "5 سنوات على الأقل", 7: "7 سنوات على الأقل", 10: "10 سنوات على الأقل"}
DIAL = {"eg": "20", "sa": "966", "ae": "971", "qa": "974", "kw": "965", "bh": "973", "om": "968", "jo": "962", "lb": "961", "iq": "964", "ma": "212", "tn": "216", "dz": "213", "ly": "218", "ps": "970", "sy": "963", "ye": "967", "sd": "249"}
CHAT = "https://wa.me/"
LANGUAGES = [n for n in adskills.NAMES if n.startswith("اللغة ")]
STATUS = {"waiting": ("قيد المراجعة", "warn"), "live": ("منشور", "up"), "paused": ("موقوف مؤقتًا", ""), "rejected": ("مرفوض", "down"), "withdrawn": ("سحبته", "")}
PUBLIC_MAIL = {"gmail.com", "googlemail.com", "yahoo.com", "hotmail.com", "outlook.com", "live.com", "icloud.com", "aol.com", "protonmail.com", "proton.me", "mail.com", "yandex.com"}
_MONEY = re.compile(r"(?:رسوم|دفع|تحويل|ايداع|إيداع|تأمين مسترد|فودافون كاش|اشتراك).{0,40}(?:تقديم|تسجيل|تدريب|ملف|فتح|قبل|مبلغ|جنيه|ريال)|western union|registration fee|processing fee|pay (?:a |the )?(?:fee|deposit)", re.I)


def _domain(text: str) -> str:
    host = (urlsplit(text).hostname or "") if "//" in text else text.rpartition("@")[2]
    return host.lower().removeprefix("www.")


def whatsapp(number: str, country: str) -> str:
    """رابط محادثة من رقم محلي أو دولي، أو نص فارغ إن لم يكن رقمًا."""
    digits = re.sub(r"[^\d+]", "", str(number).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")))
    code = DIAL.get(country, "")
    if digits.startswith("+"):
        digits = digits[1:]
    elif digits.startswith("00"):
        digits = digits[2:]
    elif code and not (digits.startswith(code) and len(digits) > 10):
        digits = code + digits.lstrip("0")
    return f"{CHAT}{digits}" if digits.isdigit() and 10 <= len(digits) <= 15 else ""


def flags(post: dict) -> list:
    """ما يستحق انتباه المشرف. إشارات للمراجعة وليست أحكامًا."""
    out, mail, link, site = [], _domain(post["email"]), _domain(post["link"]), _domain(post["website"] or "")
    chat = post["link"].startswith(CHAT)
    if chat:
        out.append("التقديم على واتساب. اتصل بالرقم وتأكد من صاحبه قبل النشر.")
    if mail in PUBLIC_MAIL:
        out.append("البريد من خدمة عامة وليس من نطاق الشركة. تأكد من الجهة بالهاتف أو من موقعها.")
    elif not any(h == mail or h.endswith("." + mail) or mail.endswith("." + h) for h in ("" if chat else link, site) if h):
        out.append("نطاق البريد لا يطابق الموقع ولا رابط التقديم.")
    if not post["email_ok"]:
        out.append("لم يثبت صاحب الإعلان ملكيته للبريد.")
    if _MONEY.search(post["text"]):
        out.append("النص يذكر رسومًا أو تحويلًا ماليًا. إن كان المطلوب من المتقدم أن يدفع فارفض الإعلان.")
    return out


def _me() -> dict | None:
    return store.account(st.session_state.get("employer"))


def _go(way: str, **state) -> None:
    """ينتقل داخل الحساب من زر. يُستدعى قبل رسم الصفحة."""
    for key in ("employer_draft", "employer_back", "employer_edit", "employer_done", "employer_skills", "employer_field", "employer_agree"):
        st.session_state.pop(key, None)
    st.session_state.update(employer_way=way, **state)


def page() -> None:
    me = _me()
    if not me:
        ui.html('<div class="portal"><h2>انشر وظيفة يراها من يملك مهاراتها</h2><p>حساب واحد لشركتك، منه تنشر إعلاناتك وتديرها، وترى كم باحثًا فتحها وضغط التقديم، وما المهارات التي يملكها المهتمون وما ينقصهم. النشر مجاني الآن.</p>'
                '<ol><li><b>أنشئ حسابك</b> مرة واحدة</li><li><b>اكتب الإعلان</b> وراجع المهارات التي فهمناها</li><li><b>ننشره</b> بعد المراجعة، والتقديم على رابطك أنت</li></ol></div>')
        gate()
        return
    badge = ui.pill("شركة موثّقة", "up") if me["verified"] else ui.pill("في انتظار التوثيق", "warn")
    ui.html(f'<div class="portal slim"><h2><bdi>{escape(me["name"])}</bdi> {badge}</h2><p>' + ("إعلاناتك تُنشر فور إرسالها." if me["verified"] else "نراجع إعلاناتك قبل نشرها. بعد توثيق الشركة تُنشر فورًا.") + "</p></div>")
    if st.session_state.get("employer_fresh"):
        _recovery(st.session_state["employer_fresh"])
        return
    st.session_state.setdefault("employer_way", MINE)
    way = st.segmented_control("حساب الشركة", [MINE, NEW, ACCOUNT], key="employer_way", label_visibility="collapsed")
    if st.session_state.get("employer_done"):
        _sent(st.session_state["employer_done"])
    elif way == ACCOUNT:
        profile(me)
    elif way != NEW:
        dashboard(me)
    elif st.session_state.get("employer_draft"):
        review(me)
    else:
        write(me)


# ---------- الحساب ----------
def _weak(password: str, again: str) -> str:
    if len(password) < MIN_PASSWORD:
        return f"كلمة المرور {MIN_PASSWORD} أحرف على الأقل. جملة قصيرة تتذكرها أفضل من كلمة معقدة."
    if len(set(password)) < 5 or password.isdigit():
        return "كلمة المرور سهلة التخمين. أضف حروفًا مختلفة."
    return "" if password == again else "كلمتا المرور غير متطابقتين."


def gate() -> None:
    way = st.segmented_control("الحساب", ["دخول", "حساب جديد", "نسيت كلمة المرور"], default="دخول", key="employer_gate", label_visibility="collapsed")
    if way == "حساب جديد":
        sign_up()
    elif way == "نسيت كلمة المرور":
        forgot()
    else:
        with st.form("employer_login"):
            a, b = st.columns(2)
            email = a.text_input("البريد الرسمي", max_chars=200, autocomplete="username")
            password = b.text_input("كلمة المرور", type="password", max_chars=200, autocomplete="current-password")
            if st.form_submit_button("ادخل", type="primary"):
                session = store.sign_in(email, password)
                if session:
                    st.session_state["employer"] = session
                    st.rerun()
                st.error("البريد أو كلمة المرور غير صحيحين. وبعد 8 محاولات ننتظر ربع ساعة.")
        st.caption("تحديث الصفحة في المتصفح يخرجك من الحساب، فادخل مرة أخرى.")


def sign_up() -> None:
    with st.form("employer_signup"):
        a, b, c = st.columns(3)
        name = a.text_input("اسم الشركة أو الجهة *", max_chars=150)
        email = b.text_input("البريد الرسمي *", max_chars=200, placeholder="hr@company.com", help="به تدخل حسابك. لا يظهر للزوار.", autocomplete="username")
        website = c.text_input("موقع الشركة", max_chars=300, placeholder="https://company.com", help="يسرّع توثيق شركتك.")
        a, b = st.columns(2)
        password = a.text_input("كلمة المرور *", type="password", max_chars=200, autocomplete="new-password", help=f"{MIN_PASSWORD} أحرف على الأقل. لا تستخدم كلمة مرور بريدك.")
        again = b.text_input("كلمة المرور مرة أخرى *", type="password", max_chars=200, autocomplete="new-password")
        agree = st.checkbox("أنا مفوّض من الشركة، وأوافق على حفظ بياناتها للتوثيق والتواصل. يمكنني حذف الحساب في أي وقت.")
        if not st.form_submit_button("أنشئ الحساب", type="primary"):
            return
    name, email, website = name.strip(), email.strip(), website.strip()
    wrong = [w for w in (len(name) < 2 and "اكتب اسم الشركة أو الجهة.", not mailer.valid(email) and "اكتب بريدًا إلكترونيًا صحيحًا.", website and not store.safe_link(website) and "موقع الشركة يبدأ بـ https://",
                         _weak(password, again), not agree and "نحتاج موافقتك على الإقرار.") if w]
    if wrong:
        for w in wrong:
            st.error(w)
        return
    try:
        if st.session_state.get("employer_signups", 0) >= 3 or store.employers_today() >= SIGNUPS_A_DAY:
            st.error("وصلنا إلى حد الحسابات الجديدة الآن. جرّب غدًا.")
            return
        who, code = store.add_employer(name, email, website, password=password)
    except store.Error:
        st.error("تعذر إنشاء الحساب الآن. جرّب بعد دقيقة.")
        return
    if not who:
        st.error("لا يمكن إنشاء حساب بهذا البريد. إن كان لك حساب فادخل منه، أو اختر «نسيت كلمة المرور».")
        return
    st.session_state.update(employer=store.sign_in(email, password), employer_fresh=code, employer_signups=st.session_state.get("employer_signups", 0) + 1)
    st.rerun()


def forgot() -> None:
    st.caption("اكتب كود الاستعادة الذي أخذته عند إنشاء الحساب. ومن عنده كود متابعة قديم يكتبه هنا لينشئ كلمة مرور. ضاع الكود؟ تواصل مع إدارة نواة لتتأكد منك وتعطيك كودًا جديدًا.")
    with st.form("employer_forgot"):
        a, b = st.columns(2)
        email = a.text_input("البريد الرسمي", max_chars=200, autocomplete="username")
        code = b.text_input("كود الاستعادة", max_chars=64, type="password", autocomplete="off")
        password = a.text_input("كلمة المرور الجديدة", type="password", max_chars=200, autocomplete="new-password")
        again = b.text_input("كلمة المرور مرة أخرى", type="password", max_chars=200, autocomplete="new-password")
        if not st.form_submit_button("غيّر كلمة المرور", type="primary"):
            return
    weak = _weak(password, again)
    if weak:
        st.error(weak)
        return
    session, fresh = store.reset_password(email, code, password)
    if not session:
        st.error("البريد أو الكود غير صحيح.")
        return
    st.session_state.update(employer=session, employer_fresh=fresh)
    st.rerun()


def _recovery(code: str) -> None:
    st.markdown("**كود الاستعادة.** احفظه الآن في مكان آمن، فلن يظهر مرة أخرى. تحتاجه فقط إن نسيت كلمة المرور:")
    st.code(code, language=None)
    st.button("حفظت الكود", type="primary", key="employer_kept", on_click=lambda: st.session_state.pop("employer_fresh", None))


def _leave() -> None:
    for key in [k for k in st.session_state if str(k).startswith("employer") and k not in ("employer_signups", "employer_count")]:
        st.session_state.pop(key, None)


def profile(me: dict) -> None:
    facts = (("البريد", f"{me['email']} ({'تحققنا منه' if me['email_ok'] else 'لم نتحقق منه بعد'})"), ("الموقع", me["website"] or "لم يُذكر"), ("الباقة", "مجانية"), ("منذ", me["created"]))
    ui.html('<dl class="sheet">' + "".join(f"<dt>{k}</dt><dd><bdi>{escape(v)}</bdi></dd>" for k, v in facts) + "</dl>")
    if not me["email_ok"] and _prove(me["email"]):
        store.confirm_email(me["id"], me["email"])
        st.rerun()
    st.caption("لتغيير اسم الشركة أو بريدها أو موقعها تواصل مع إدارة نواة، لأن التوثيق مرتبط بها.")
    a, b = st.columns(2)
    with a, st.expander("غيّر كلمة المرور"), st.form("employer_password", clear_on_submit=True):
        old = st.text_input("كلمة المرور الحالية", type="password", max_chars=200, autocomplete="current-password")
        new = st.text_input("كلمة المرور الجديدة", type="password", max_chars=200, autocomplete="new-password")
        again = st.text_input("كلمة المرور الجديدة مرة أخرى", type="password", max_chars=200, autocomplete="new-password")
        if st.form_submit_button("غيّرها"):
            weak = _weak(new, again)
            session = None if weak else store.change_password(me["id"], old, new)
            if session:
                st.session_state["employer"] = session
                st.success("تغيّرت كلمة المرور، وخرجت كل الأجهزة الأخرى.")
            else:
                st.error(weak or "كلمة المرور الحالية غير صحيحة.")
    with b, st.expander("احذف الحساب"), st.form("employer_delete", clear_on_submit=True):
        st.caption("يُحذف الحساب وكل إعلاناته وأرقامها نهائيًا.")
        sure = st.text_input("كلمة المرور للتأكيد", type="password", max_chars=200, autocomplete="current-password")
        if st.form_submit_button("احذف الحساب نهائيًا"):
            if store.sign_in(me["email"], sure):
                store.delete_employer(me["id"])
                _leave()
                st.rerun()
            st.error("كلمة المرور غير صحيحة.")
    st.button("خروج", key="employer_out", on_click=_leave)


# ---------- إدارة الإعلانات وأرقامها ----------
def state_of(p: dict) -> tuple:
    """(الحالة، لونها، هل انتهى موعده)."""
    over = p["status"] in ("live", "paused") and p["closes"] < date.today().isoformat()
    return ("انتهى موعده", "down", True) if over else (*STATUS[p["status"]], False)


def _rate(n: int, of: int) -> str:
    return f"{n / of * 100:.0f}%" if of else "لا يوجد بعد"


def dashboard(me: dict) -> None:
    try:
        items, numbers = store.employer_posts(me["id"]), store.performance(me["id"])
    except store.Error:
        st.error("تعذر عرض إعلاناتك الآن. جرّب بعد دقيقة.")
        return
    if not items:
        ui.html('<div class="card pad empty"><h3>لا إعلانات بعد</h3><p>اكتب أول إعلان، وسنستخرج مهاراته لتراجعها قبل الإرسال.</p></div>')
        st.button("اكتب أول إعلان", type="primary", key="employer_first", on_click=_go, args=(NEW,))
        return
    total = {k: sum(n[k] for n in numbers.values()) for k in ("seen", "open", "apply")}
    running = sum(p["status"] == "live" and not state_of(p)[2] for p in items)
    ui.html('<div class="stats">' + "".join(f'<div class="stat"><b>{n}</b><span>{t}</span></div>' for n, t in (
        (f"{running:,}", "إعلان منشور الآن"), (f"{total['seen']:,}", "ظهور في القائمة"), (f"{total['open']:,}", "فتحوا الإعلان وقرؤوه"), (f"{total['apply']:,}", "ضغطوا التقديم"))) + "</div>")
    for p in items:
        one(p, numbers.get(p["id"], {"seen": 0, "open": 0, "apply": 0, "fit": 0, "have": {}, "lack": {}}), me)
    st.caption("كل زيارة تُحسب مرة واحدة لكل إعلان، ولا نحسب زيارتك أنت ولا زيارة الإدارة. «ضغطوا التقديم» تعني أنهم انتقلوا إلى رابطك، ولا نعرف هل أكملوا الطلب. الأرقام مجمعة، ولا نحفظ من هم.")


def one(p: dict, n: dict, me: dict) -> None:
    word, tone, over = state_of(p)
    star = p["is_featured"] and p["featured_until"] >= date.today().isoformat() and p["status"] == "live" and not over
    left = (date.fromisoformat(p["closes"]) - date.today()).days
    soon = ui.pill("يُغلق اليوم" if left == 0 else "يُغلق غدًا" if left == 1 else f"يُغلق بعد {ui.counted(left, 'day')}", "warn") if p["status"] == "live" and 0 <= left <= 7 else ""
    with st.container(key=f"mypost_{p['id']}"):
        ui.html(f'<div class="mine"><h3><bdi>{escape(p["title"])}</bdi></h3><div class="tags">{ui.pill(word, tone)}{ui.pill("مميز حتى " + p["featured_until"], "warn") if star else ""}{soon}</div>'
                f'<small>{escape(ARAB[p["country"]])}، {escape(p["city"])}. آخر يوم للتقديم {date.fromisoformat(p["closes"]).strftime("%d/%m/%Y")}</small>'
                + (f'<p class="why">سبب الرفض: {escape(p["reason"])}</p>' if p["status"] == "rejected" and p["reason"] else "")
                + '<div class="nums">' + "".join(f"<div><b>{v}</b><span>{t}</span></div>" for v, t in (
                    (f"{n['seen']:,}", "ظهر في القائمة"), (f"{n['open']:,}", "فتحوه وقرؤوه"), (f"{n['apply']:,}", "ضغطوا التقديم"), (_rate(n["apply"], n["open"]), "من القراء ضغطوا التقديم"))) + "</div></div>")
        if n["open"] or n["fit"]:
            with st.expander("مهارات المهتمين بهذه الوظيفة"):
                ui.html(crowd(p, n))
        tools = st.columns(4)
        if p["status"] != "withdrawn":
            tools[0].button("عدّل", key=f"my_edit_{p['id']}", width="stretch", on_click=_edit, args=(p,))
        if p["status"] in ("live", "paused"):
            stopped = p["status"] == "paused"
            if not over and tools[1].button("أعد نشره" if stopped else "أوقفه مؤقتًا", key=f"my_pause_{p['id']}", width="stretch"):
                store.pause_post(p["id"], me["id"], not stopped)
                st.rerun()
            with tools[2].popover("جدّد الموعد", width="stretch"):
                until = st.date_input("آخر يوم للتقديم", date.today() + timedelta(days=30), min_value=date.today() + timedelta(days=1), max_value=date.today() + timedelta(days=MAX_DAYS), format="DD/MM/YYYY", key=f"my_until_{p['id']}")
                if st.button("جدّد", key=f"my_renew_{p['id']}", type="primary"):
                    store.renew_post(p["id"], me["id"], until.isoformat(), MAX_DAYS)
                    st.rerun()
        if p["status"] in ("waiting", "live", "paused"):
            with tools[3].popover("اسحبه", width="stretch"):
                st.caption("السحب نهائي. للتوقف فترة استخدم «أوقفه مؤقتًا».")
                if st.button("اسحبه نهائيًا", key=f"my_drop_{p['id']}"):
                    store.withdraw_post(p["id"], me["id"])
                    st.rerun()


def crowd(p: dict, n: dict) -> str:
    """ما يملكه من فتحوا الإعلان وما ينقصهم من مهاراته. لا يظهر قبل عدد كافٍ، فلا يدل على شخص."""
    if n["fit"] < ENOUGH:
        return f'<p class="sub">يظهر هنا ما يملكه المهتمون وما ينقصهم بعد أن يفتح الإعلان {ENOUGH} باحثين كتبوا مهاراتهم على نواة. العدد الآن: {n["fit"]}.</p>'
    share = {s: n["have"].get(s, 0) / total for s in json.loads(p["skills"] or "[]") if (total := n["have"].get(s, 0) + n["lack"].get(s, 0)) >= ENOUGH}
    rows = sorted(share.items(), key=lambda x: -x[1])
    bar = lambda part: '<div class="bars pulse">' + "".join(f'<div><span>{escape(s)}</span><i><em style="width:{v * 100:.0f}%"></em></i><b>{v * 100:.0f}%</b></div>' for s, v in part) + "</div>"
    have, lack = [r for r in rows if r[1] >= .5], [(s, 1 - v) for s, v in reversed(rows) if v < .5]
    return (f'<p class="sub">من {n["fit"]:,} باحثًا كتبوا مهاراتهم وفتحوا هذا الإعلان:</p>' + (f"<h4>يملكها أغلبهم</h4>{bar(have)}" if have else "") + (f"<h4>تنقص أغلبهم</h4>{bar(lack)}" if lack else "")
            + ('<p class="sub">إن كانت مهارة ناقصة عند الأغلبية ويمكن تعلمها في العمل، فاكتبها «يفضل» بدل «يشترط» لتصل إلى عدد أكبر.</p>' if lack else ""))


def _edit(p: dict) -> None:
    skills = json.loads(p["skills"] or "[]")
    closes = max(p["closes"], (date.today() + timedelta(days=1)).isoformat())
    _go(NEW, employer_edit={"id": p["id"], "text": p["text"], "title": p["title"], "skills": skills, "field": p["field"], "status": p["status"]},
        employer_back={**{k: p[k] for k in ("title", "kind", "country", "city", "text", "link", "years")}, "closes": closes, "languages": [s for s in skills if s in LANGUAGES]})


# ---------- كتابة الإعلان ----------
def write(me: dict) -> None:
    old, editing = st.session_state.get("employer_back", {}), st.session_state.get("employer_edit")
    if editing:
        st.info("تعدّل إعلانًا موجودًا. " + ("يبقى منشورًا بعد الحفظ." if me["verified"] and editing["status"] in ("live", "paused") else "يختفي من القائمة حتى نراجع التعديل." if editing["status"] in ("live", "paused") else "نراجعه بعد الحفظ."))
        st.button("اترك التعديل", key="employer_cancel", on_click=_go, args=(MINE,))
    with st.form("employer_post"):
        ui.section("الوظيفة", "file")
        a, b = st.columns([3, 1])
        title = a.text_input("المسمى الوظيفي *", old.get("title", ""), max_chars=150, placeholder="محاسب عام")
        kind = b.selectbox("النوع", store.KINDS[:3], index=store.KINDS.index(old.get("kind", store.KINDS[0])))
        a, b, c = st.columns(3)
        country = a.selectbox("الدولة", list(ARAB), index=list(ARAB).index(old.get("country", "eg")), format_func=ARAB.get)
        city = b.text_input("المدينة *", old.get("city", ""), max_chars=80, placeholder="المنيا")
        closes = c.date_input("آخر يوم للتقديم *", date.fromisoformat(old["closes"]) if old.get("closes") else date.today() + timedelta(days=30), min_value=date.today() + timedelta(days=1),
                              max_value=date.today() + timedelta(days=MAX_DAYS), format="DD/MM/YYYY")
        a, b = st.columns([1, 2])
        years = a.selectbox("سنوات الخبرة *", list(YEARS), index=list(YEARS).index(old["years"]) if old.get("years") in YEARS else None, format_func=YEARS.get, placeholder="اختر")
        languages = b.multiselect("اللغات المطلوبة", LANGUAGES, default=old.get("languages", []), format_func=lambda n: n.removeprefix("اللغة "), placeholder="اختر لغة أو أكثر، أو اتركها فارغة")
        text = st.text_area("المهام والشروط والشهادات المطلوبة *", old.get("text", ""), height=200, max_chars=6000, placeholder="اكتب مهام الوظيفة، وشروطها، والبرامج التي تستخدمها، والمؤهل أو الشهادات المطلوبة.")
        chat = old.get("link", "").startswith(CHAT)
        a, b = st.columns([3, 2])
        link = a.text_input("رابط التقديم", "" if chat else old.get("link", ""), max_chars=900, placeholder="https://company.com/careers/accountant", help="صفحة الوظيفة على موقعك، أو نموذج تقديم مثل Google Forms. لا نستقبل السير الذاتية.")
        phone = b.text_input("أو رقم واتساب للتقديم", "+" + old["link"][len(CHAT):] if chat else old.get("phone", ""), max_chars=25, placeholder="01012345678", help="للورش والمحلات التي ليس لها موقع. يظهر للزوار، فاستخدم رقم العمل لا رقمك الشخصي.")
        if not st.form_submit_button("استخرج المهارات", type="primary"):
            return
    draft = {"title": title, "kind": kind, "country": country, "city": city, "closes": closes.isoformat(), "text": text, "years": years, "languages": languages, "phone": phone, "link": link.strip() or whatsapp(phone, country)}
    draft = {k: v.strip() if isinstance(v, str) else v for k, v in draft.items()}
    wrong = problems(draft)
    if wrong:
        for w in wrong:
            st.error(w)
        return
    st.session_state.update(employer_draft=draft, employer_back=draft)
    for key in ("employer_skills", "employer_field"):
        st.session_state.pop(key, None)
    st.rerun()


def problems(d: dict) -> list:
    """كل ما يمنع الإرسال، دفعة واحدة."""
    out = []
    if len(d["title"]) < 3:
        out.append("اكتب المسمى الوظيفي.")
    if not d["city"]:
        out.append("اكتب المدينة.")
    if d["years"] is None:
        out.append("اختر سنوات الخبرة، أو «لا يشترط خبرة».")
    if len(d["text"]) < 80:
        out.append("الوصف قصير. اكتب المهام والشروط في 80 حرفًا على الأقل.")
    if not (store.safe_link(d["link"]) and "." in _domain(d["link"])):
        out.append("اكتب رابط تقديم يبدأ بـ https:// أو رقم واتساب صحيحًا.")
    return out


def review(me: dict) -> None:
    draft, editing = st.session_state["employer_draft"], st.session_state.get("employer_edit")
    body = adskills.focus(draft["text"])
    same = editing and editing["text"] == draft["text"] and editing["title"] == draft["title"]  # لم يتغير النص: نحترم ما اختاره من قبل
    found = [s for s in editing["skills"] if s not in LANGUAGES and s in adskills.NAMES] if same else adskills.skills(f"{draft['title']}. {body}")
    years = draft["years"]
    found += [n for n in draft["languages"] if n not in found]
    level, said = adskills.level("", "", years), adskills.years(body)  # اختيار صاحب العمل هو المعتمد
    for key, value in (("employer_skills", found), ("employer_field", editing["field"] if same else adskills.field(draft["title"], found))):
        if key not in st.session_state:
            st.session_state[key] = value
    ui.section("راجع ما فهمناه من إعلانك", "radar")
    st.caption("بهذه المهارات نوصل إعلانك إلى من يملكها. احذف ما لا يلزم، وأضف ما فاتنا." if found else "لم نجد مهارات واضحة في النص. اخترها أنت من القائمة.")
    skills = st.multiselect("المهارات المطلوبة", adskills.NAMES, key="employer_skills", max_selections=20, placeholder="اختر مهارة")
    field = st.selectbox("المجال", list(adskills.FIELDS), format_func=adskills.FIELDS.get, key="employer_field")
    if said is not None and said != years:
        st.warning(f"اخترت «{YEARS[years]}»، لكن النص يذكر: {ui.counted(said, 'year') if said else 'لا يشترط خبرة'}. سيظهر اختيارك، فعدّل النص أو الاختيار إن كان أحدهما خطأ.")
    ui.section("هكذا سيظهر للباحثين", "file")
    import openings  # هنا لتجنب استيراد دائري

    shown = {**draft, "company": me["name"], "skills": skills, "field": field, "level": level, "board": openings.OWN, "verified": bool(me["verified"]), "posted": date.today().isoformat()}
    ui.html(f'<div class="jobs">{openings.card(shown, set())}</div>')
    warned = ["النص يذكر رسومًا أو تحويلًا ماليًا."] if _MONEY.search(draft["text"]) else []
    publish = bool(me["verified"]) and not warned and (not editing or editing["status"] in ("live", "paused"))
    if me["verified"] and not publish:
        st.info("هذا الإعلان يمر على المراجعة قبل النشر." + (" " + " ".join(warned) if warned else ""))
    agree = st.checkbox("أنا مفوّض بنشر هذا الإعلان، والوظيفة حقيقية، ولن نطلب مالًا من أي متقدم.", key="employer_agree")
    a, b = st.columns([2, 1])
    send = a.button("انشر الآن" if publish else "أرسل للمراجعة", type="primary", width="stretch", key="employer_send")
    if b.button("عدّل الإعلان", width="stretch", key="employer_rewrite"):
        st.session_state.pop("employer_draft")
        st.rerun()
    if not send:
        return
    if not agree:
        st.error("نحتاج موافقتك على الإقرار قبل الإرسال.")
    elif not skills:
        st.error("اختر مهارة واحدة على الأقل.")
    elif st.session_state.get("employer_count", 0) >= PER_SESSION:
        st.error(f"أرسلت {PER_SESSION} إعلانًا في هذه الزيارة. أكمل لاحقًا.")
    else:
        _save(draft, skills, field, level, me, publish)


def _save(draft: dict, skills: list, field: str, level: str, me: dict, publish: bool) -> None:
    editing = st.session_state.get("employer_edit")
    row = {**{k: draft[k] for k in ("title", "kind", "country", "city", "text", "link", "closes", "years")}, "field": field, "level": level, "skills": json.dumps(skills, ensure_ascii=False)}
    try:
        result = store.edit_post(editing["id"], me["id"], row, publish) if editing else store.add_post(me["id"], row, publish)
    except store.Error:
        st.error("تعذر حفظ الإعلان الآن. ما كتبته باقٍ، فجرّب بعد دقيقة.")
        return
    if result != "ok":
        st.error({"full": "قائمة المراجعة ممتلئة الآن. جرّب غدًا.", "same": "عندك إعلان بالبيانات نفسها. عدّله من «إعلاناتي».", "gone": "هذا الإعلان لم يعد قابلًا للتعديل."}[result])
        return
    st.session_state["employer_count"] = st.session_state.get("employer_count", 0) + 1
    for key in ("employer_draft", "employer_back", "employer_edit"):
        st.session_state.pop(key, None)
    st.session_state["employer_done"] = {"title": draft["title"], "live": publish}
    st.rerun()


def _sent(done: dict) -> None:
    ui.html(f'<div class="answer up"><small>{"نُشر إعلانك" if done["live"] else "وصل إعلانك"}</small><b>{escape(done["title"])}</b><span>' + ("يراه الباحثون الآن، وأرقامه في «إعلاناتي»." if done["live"] else "نراجعه ثم ننشره، أو نكتب لك سبب الرفض في «إعلاناتي».") + "</span></div>")
    a, b = st.columns(2)
    a.button("إعلاناتي", type="primary", width="stretch", key="employer_follow", on_click=_go, args=(MINE,))
    b.button("انشر وظيفة أخرى", width="stretch", key="employer_more", on_click=_go, args=(NEW,))


def _prove(email: str) -> bool:
    """كود من 6 أرقام إلى البريد إن كان الإرسال مفعّلًا. وإلا يراجع المشرف الجهة بنفسه. لا نرسل نصًا كتبه الزائر."""
    options = mailer.settings(views.secret)
    if not options:
        st.caption("يتحقق فريقنا من البريد عند توثيق الشركة.")
        return False
    sent = st.session_state.get("employer_mail") or {}
    if sent.get("ok") == email:
        st.success("تحققنا من بريدك.")
        return True
    a, b, c = st.columns([2, 2, 1], vertical_alignment="bottom")
    if a.button(f"أرسل كود تحقق إلى {email}", key="employer_mail_send", width="stretch"):
        if st.session_state.get("mails", 0) >= 3:
            st.error("أرسلنا 3 رسائل في هذه الجلسة. سيتحقق فريقنا من البريد.")
        else:
            number = f"{secrets.randbelow(10 ** 6):06d}"
            try:
                mailer.send(options, email, "كود التحقق من نواة", f"كود التحقق من بريدك على منصة نواة: {number}\n\nصالح 15 دقيقة. إن لم تطلبه فتجاهل الرسالة.", [])
                st.session_state["mails"] = st.session_state.get("mails", 0) + 1
                st.session_state["employer_mail"] = {"to": email, "mark": hashlib.sha256(number.encode()).hexdigest(), "until": time.time() + CODE_LIFE, "tries": 0}
                st.success("أرسلنا الكود. راجع البريد غير المرغوب إن لم تجده.")
            except mailer.MailError as error:
                st.error(str(error))
    typed = b.text_input("الكود", max_chars=6, key="employer_mail_code")
    if c.button("تحقق", key="employer_mail_check", width="stretch"):
        sent = st.session_state.get("employer_mail") or {}
        sent["tries"] = sent.get("tries", 0) + 1
        if sent.get("to") == email and sent["tries"] <= 5 and time.time() < sent.get("until", 0) and secrets.compare_digest(hashlib.sha256(typed.strip().encode()).hexdigest(), sent["mark"]):
            st.session_state["employer_mail"] = {"ok": email}
            st.rerun()
        st.error("الكود غير صحيح أو انتهت مدته. اطلب كودًا جديدًا.")
    st.caption("التحقق اختياري، لكنه يسرّع توثيق شركتك.")
    return False
