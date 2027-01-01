"""بوابة أصحاب الأعمال: اكتب الإعلان، راجع المهارات التي استخرجناها، أرسله، وتابعه بكود. لا يُنشر شيء قبل موافقة المشرف.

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

MAX_DAYS, PER_SESSION, CODE_LIFE = 90, 5, 15 * 60
ARAB = {k.lower(): v for k, v in config.COUNTRIES.items()}
YEARS = {0: "لا يشترط خبرة", 1: "سنة على الأقل", 2: "سنتان على الأقل", 3: "3 سنوات على الأقل", 4: "4 سنوات على الأقل", 5: "5 سنوات على الأقل", 7: "7 سنوات على الأقل", 10: "10 سنوات على الأقل"}
LANGUAGES = [n for n in adskills.NAMES if n.startswith("اللغة ")]
STATUS = {"waiting": ("قيد المراجعة", "warn"), "live": ("منشور", "up"), "rejected": ("مرفوض", "down"), "withdrawn": ("سحبته", "")}
PUBLIC_MAIL = {"gmail.com", "googlemail.com", "yahoo.com", "hotmail.com", "outlook.com", "live.com", "icloud.com", "aol.com", "protonmail.com", "proton.me", "mail.com", "yandex.com"}
_MONEY = re.compile(r"(?:رسوم|دفع|تحويل|ايداع|إيداع|تأمين مسترد|فودافون كاش|اشتراك).{0,40}(?:تقديم|تسجيل|تدريب|ملف|فتح|قبل|مبلغ|جنيه|ريال)|western union|registration fee|processing fee|pay (?:a |the )?(?:fee|deposit)", re.I)


def _domain(text: str) -> str:
    host = (urlsplit(text).hostname or "") if "//" in text else text.rpartition("@")[2]
    return host.lower().removeprefix("www.")


def flags(post: dict) -> list:
    """ما يستحق انتباه المشرف. إشارات للمراجعة وليست أحكامًا."""
    out, mail, link, site = [], _domain(post["email"]), _domain(post["link"]), _domain(post["website"] or "")
    if mail in PUBLIC_MAIL:
        out.append("البريد من خدمة عامة وليس من نطاق الشركة. تأكد من الجهة بالهاتف أو من موقعها.")
    elif not any(h == mail or h.endswith("." + mail) or mail.endswith("." + h) for h in (link, site) if h):
        out.append("نطاق البريد لا يطابق الموقع ولا رابط التقديم.")
    if not post["email_ok"]:
        out.append("لم يثبت صاحب الإعلان ملكيته للبريد.")
    if _MONEY.search(post["text"]):
        out.append("النص يذكر رسومًا أو تحويلًا ماليًا. إن كان المطلوب من المتقدم أن يدفع فارفض الإعلان.")
    return out


def page() -> None:
    ui.html('<div class="portal"><h2>انشر وظيفة يراها من يملك مهاراتها</h2><p>نستخرج المهارات من نص إعلانك، وتراجعها أنت، ثم يراجع فريقنا الإعلان قبل نشره. النشر مجاني الآن.</p>'
            '<ol><li><b>اكتب الإعلان</b> أو الصق نصه</li><li><b>راجع المهارات</b> التي فهمناها</li><li><b>ننشره</b> بعد المراجعة، والتقديم على رابطك أنت</li></ol></div>')
    done = st.session_state.get("employer_done")
    if done:
        _sent(done)
        return
    way = st.segmented_control("ماذا تريد؟", ["إعلان جديد", "تابع إعلاناتي"], default="إعلان جديد", key="employer_way", label_visibility="collapsed")
    if way == "تابع إعلاناتي":
        follow()
    elif st.session_state.get("employer_draft"):
        review()
    else:
        write()


def write() -> None:
    old, me = st.session_state.get("employer_back", {}), _me()
    if me:
        st.success(f"تنشر باسم «{me['name']}».")
    with st.form("employer_post"):
        if not me:
            ui.section("جهة العمل", "building")
            a, b, c = st.columns(3)
            name = a.text_input("اسم الشركة أو الجهة *", old.get("name", ""), max_chars=150)
            email = b.text_input("البريد الرسمي *", old.get("email", ""), max_chars=200, placeholder="hr@company.com", help="للتحقق والتواصل فقط، ولا يظهر للزوار.")
            website = c.text_input("موقع الشركة", old.get("website", ""), max_chars=300, placeholder="https://company.com")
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
        link = st.text_input("رابط التقديم *", old.get("link", ""), max_chars=900, placeholder="https://company.com/careers/accountant", help="صفحة الوظيفة على موقعك، أو نموذج تقديم مثل Google Forms. لا نستقبل السير الذاتية.")
        if not st.form_submit_button("استخرج المهارات", type="primary"):
            return
    draft = {"title": title, "kind": kind, "country": country, "city": city, "closes": closes.isoformat(), "text": text, "years": years, "languages": languages, "link": link.strip(), **({} if me else {"name": name, "email": email.strip(), "website": website.strip()})}
    draft = {k: v.strip() if isinstance(v, str) else v for k, v in draft.items()}
    wrong = problems(draft, bool(me))
    if wrong:
        for w in wrong:
            st.error(w)
        return
    st.session_state.update(employer_draft=draft, employer_back=draft)
    for key in ("employer_skills", "employer_field"):
        st.session_state.pop(key, None)
    st.rerun()


def problems(d: dict, known: bool) -> list:
    """كل ما يمنع الإرسال، دفعة واحدة."""
    out = []
    if not known:
        if len(d["name"]) < 2:
            out.append("اكتب اسم الشركة أو الجهة.")
        if not mailer.valid(d["email"]):
            out.append("اكتب بريدًا إلكترونيًا صحيحًا.")
        if d["website"] and not store.safe_link(d["website"]):
            out.append("موقع الشركة يبدأ بـ https://")
    if len(d["title"]) < 3:
        out.append("اكتب المسمى الوظيفي.")
    if not d["city"]:
        out.append("اكتب المدينة.")
    if d["years"] is None:
        out.append("اختر سنوات الخبرة، أو «لا يشترط خبرة».")
    if len(d["text"]) < 80:
        out.append("الوصف قصير. اكتب المهام والشروط في 80 حرفًا على الأقل.")
    if not (store.safe_link(d["link"]) and "." in _domain(d["link"])):
        out.append("رابط التقديم يبدأ بـ https:// ويفتح صفحة التقديم.")
    return out


def review() -> None:
    draft, me = st.session_state["employer_draft"], _me()
    body = adskills.focus(draft["text"])
    found, years = adskills.skills(f"{draft['title']}. {body}"), draft["years"]
    found += [n for n in draft["languages"] if n not in found]
    level, said = adskills.level("", "", years), adskills.years(body)  # اختيار صاحب العمل هو المعتمد
    for key, value in (("employer_skills", found), ("employer_field", adskills.field(draft["title"], found))):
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

    shown = {**draft, "company": me["name"] if me else draft["name"], "skills": skills, "field": field, "level": level, "board": openings.OWN, "verified": bool(me and me["verified"]), "posted": date.today().isoformat()}
    ui.html(f'<div class="jobs">{openings.card(shown, set())}</div>')
    proved = bool(me and me["email_ok"]) or _prove(draft.get("email", ""))
    agree = st.checkbox("أنا مفوّض بنشر هذا الإعلان، والوظيفة حقيقية، ولن نطلب مالًا من أي متقدم. وأوافق على حفظ بيانات الجهة للمراجعة والتواصل، ويمكنني طلب حذفها.", key="employer_agree")
    a, b = st.columns([2, 1])
    send = a.button("أرسل للمراجعة", type="primary", width="stretch", key="employer_send")
    if b.button("عدّل الإعلان", width="stretch", key="employer_edit"):
        st.session_state.pop("employer_draft")
        st.rerun()
    if not send:
        return
    if not agree:
        st.error("نحتاج موافقتك على الإقرار قبل الإرسال.")
    elif not skills:
        st.error("اختر مهارة واحدة على الأقل.")
    elif st.session_state.get("employer_count", 0) >= PER_SESSION:
        st.error(f"أرسلت {PER_SESSION} إعلانات في هذه الجلسة. أكمل لاحقًا بكود المتابعة.")
    else:
        _save(draft, skills, field, level, me, proved)


def _save(draft: dict, skills: list, field: str, level: str, me: dict | None, proved: bool) -> None:
    try:
        owner, code = (me["id"], "") if me else store.add_employer(draft["name"], draft["email"], draft["website"], proved)
        result = store.add_post(owner, {**{k: draft[k] for k in ("title", "kind", "country", "city", "text", "link", "closes", "years")}, "field": field, "level": level, "skills": json.dumps(skills, ensure_ascii=False)})
    except store.Error:
        st.error("تعذر حفظ الإعلان الآن. ما كتبته باقٍ، فجرّب بعد دقيقة.")
        return
    if result == "full":
        st.error("قائمة المراجعة ممتلئة الآن. جرّب غدًا.")
        return
    if result == "same":
        st.error("أرسلت هذا الإعلان من قبل. تابعه بكود المتابعة.")
        return
    st.session_state["employer_count"] = st.session_state.get("employer_count", 0) + 1
    if code:
        st.session_state["employer_code"] = code
    for key in ("employer_draft", "employer_back"):
        st.session_state.pop(key, None)
    st.session_state["employer_done"] = {"title": draft["title"], "code": code}
    st.rerun()


def _sent(done: dict) -> None:
    ui.html(f'<div class="answer up"><small>وصل إعلانك</small><b>{escape(done["title"])}</b><span>نراجعه ثم ننشره، أو نكتب لك سبب الرفض في صفحة المتابعة.</span></div>')
    if done["code"]:
        st.markdown("**كود المتابعة.** انسخه الآن، فلن يظهر مرة أخرى. به تتابع إعلاناتك، وتسحبها، وتنشر غيرها دون إعادة بياناتك:")
        st.code(done["code"], language=None)
    a, b = st.columns(2)
    if a.button("انشر وظيفة أخرى", type="primary", width="stretch", key="employer_more"):
        st.session_state.pop("employer_done")
        st.rerun()
    if b.button("تابع إعلاناتي", width="stretch", key="employer_follow"):
        st.session_state.pop("employer_done")
        st.session_state.pop("employer_way", None)
        st.session_state["employer_way"] = "تابع إعلاناتي"
        st.rerun()


def _me() -> dict | None:
    return store.employer(st.session_state.get("employer_code"))


def follow() -> None:
    me = _me()
    if not me:
        with st.form("employer_login", clear_on_submit=True):
            code = st.text_input("كود المتابعة", type="password", max_chars=64)
            if st.form_submit_button("اعرض إعلاناتي", type="primary"):
                tries = st.session_state["employer_tries"] = st.session_state.get("employer_tries", 0) + 1
                if tries <= 10 and store.employer(code):
                    st.session_state.update(employer_code=code.strip(), employer_tries=0)
                    st.rerun()
                st.error("الكود غير صحيح.")
        return
    try:
        items = store.employer_posts(me["id"])
    except store.Error:
        st.error("تعذر عرض إعلاناتك الآن. جرّب بعد دقيقة.")
        return
    ui.section(f"إعلانات {me['name']}", "file")
    if not items:
        st.caption("لا إعلانات بعد.")
    for p in items:
        over = p["status"] == "live" and p["closes"] < date.today().isoformat()
        word, tone = ("انتهى موعده", "") if over else STATUS[p["status"]]
        a, b = st.columns([5, 1], vertical_alignment="center")
        with a:
            ui.html(f'<p class="proof"><b>{escape(p["title"])}</b> {ui.pill(word, tone)}<small>{escape(ARAB[p["country"]])}، {escape(p["city"])}، يُغلق {p["closes"]}</small>'
                    + (f'<small>سبب الرفض: {escape(p["reason"])}</small>' if p["status"] == "rejected" and p["reason"] else "") + "</p>")
        if p["status"] in ("waiting", "live") and not over and b.button("اسحبه", key=f"employer_drop_{p['id']}", width="stretch"):
            store.withdraw_post(p["id"], me["id"])
            st.rerun()
    if st.button("خروج", key="employer_out"):
        st.session_state.pop("employer_code", None)
        st.rerun()


def _prove(email: str) -> bool:
    """كود من 6 أرقام إلى البريد إن كان الإرسال مفعّلًا. وإلا يراجع المشرف الجهة بنفسه. لا نرسل نصًا كتبه الزائر."""
    options = mailer.settings(views.secret)
    if not options:
        st.caption("سيتحقق فريقنا من بريد الجهة قبل النشر.")
        return False
    sent = st.session_state.get("employer_mail") or {}
    if sent.get("ok") == email:
        st.success("تحققنا من بريدك.")
        return True
    a, b, c = st.columns([2, 2, 1], vertical_alignment="bottom")
    if a.button(f"أرسل كود تحقق إلى {email}", key="employer_mail_send", width="stretch"):
        if st.session_state.get("mails", 0) >= 3:
            st.error("أرسلنا 3 رسائل في هذه الجلسة. أكمل الإرسال، وسيتحقق فريقنا من البريد.")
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
    st.caption("التحقق اختياري، لكنه يسرّع مراجعة إعلانك.")
    return False
