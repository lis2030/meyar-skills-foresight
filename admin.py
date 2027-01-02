"""لوحة الإدارة: كل ما يغذي المنصة في مكان واحد. لا تُستدعى إلا بعد دخول المشرف."""
import json
from datetime import date, timedelta
from html import escape

import pandas as pd
import streamlit as st

import advanced
import auth
import config
import ui
import views
from engine import future, mailer, store
from engine.excel_exporter import safe_cell


def render() -> None:
    if not auth.is_admin():  # حماية ثانية لو استُدعيت الصفحة من مكان آخر
        st.stop()
    views.title("لوحة الإدارة", "من هنا تغذي المنصة: إعلانات، واشتراكات، وبريد، ونسخ احتياطية.")
    try:
        store.check()
    except store.Error:
        st.error("تعذر الوصول إلى قاعدة البيانات، فأوقفنا لوحة الإدارة حتى لا تضيع تعديلاتك. راجع DATABASE_URL في أسرار Streamlit، "
                 "ثم أعد تحميل الصفحة بعد نصف دقيقة. صفحات الزوار تعمل، عدا الإعلانات والاشتراكات.")
        st.stop()
    message = st.session_state.pop("admin_message", "")
    if message:
        st.success(message)
    tabs = st.tabs([":material/dashboard: نظرة عامة", ":material/campaign: الإعلانات", ":material/workspace_premium: الاشتراكات",
                    ":material/mail: البريد والنسخ", ":material/science: أدوات متخصصة"],
                   key="admin_tab", on_change="rerun")  # يبقى التبويب مفتوحًا بعد كل حفظ
    for tab, section in zip(tabs, (overview, ads, plans, system, advanced.render)):
        with tab:
            section()


def _done(message: str) -> None:
    st.session_state["admin_message"] = message
    st.rerun()


def overview() -> None:
    live, everything = store.public_jobs(), store.all_jobs()
    waiting = [r for r in store.requests() if not r["done"]]
    today = date.today().isoformat()
    active = [s for s in store.subscriptions() if s["active"] and s["expires"] >= today]
    posts = store.posts("waiting")
    if posts:
        st.info(f"إعلانات شركات تنتظر مراجعتك: {len(posts):,}. افتح تبويب «الإعلانات».")
    ui.kpi_row(
        ui.render_kpi_card("إعلانات ظاهرة", f"{len(live):,}", f"من {len(everything):,}", "up"),
        ui.render_kpi_card("طلبات اشتراك جديدة", f"{len(waiting):,}", "تنتظر ردك" if waiting else "لا جديد", "warn" if waiting else "info"),
        ui.render_kpi_card("اشتراكات سارية", f"{len(active):,}", "مؤسسة", "up"),
        ui.render_kpi_card("رسائل اليوم", f"{store.mail_today():,}", f"الحد {mailer.DAILY_LIMIT}", "info"))
    if live:
        counts = pd.Series([future.JOBS[j["job"]]["verdict"] if j["job"] in future.JOBS else "" for j in live]).value_counts()
        names = {**{k: f"{v[2]} {v[0]}" for k, v in future.VERDICTS.items()}, "": "بلا دليل"}
        ui.section("اتجاه الوظائف المنشورة", "radar")
        ui.html('<div class="bars">' + "".join(
            f'<div><span>{names[k]}</span><i><em style="width:{100 * n / len(live):.0f}%"></em></i><b>{n}</b></div>'
            for k, n in counts.items()) + "</div>")
    else:
        st.info("لا توجد إعلانات بعد. ابدأ من تبويب «الإعلانات»: إعلان واحد، أو ملف Excel، أو Jooble.")
    soon = [s for s in active if (date.fromisoformat(s["expires"]) - date.today()).days <= 30]
    for sub in soon:
        st.warning(f"اشتراك «{sub['institution']}» ينتهي في {sub['expires']}.")


# ---------- الإعلانات ----------
def ads() -> None:
    waiting_posts()
    way = st.segmented_control("طريقة الإضافة", ["إعلان واحد", "ملف Excel أو CSV", "Jooble"], default="ملف Excel أو CSV", key="ad_way")
    if way == "إعلان واحد":
        one_ad()
    elif way == "Jooble":
        from_jooble()
    else:
        from_sheet()
    manage_ads()


def waiting_posts() -> None:
    """إعلانات أصحاب الأعمال: لا يظهر منها شيء للزوار قبل قرارك."""
    import employers  # هنا لتجنب استيراد دائري

    waiting = store.posts("waiting")
    ui.section(f"إعلانات الشركات المنتظرة ({len(waiting):,})", "building")
    if not waiting:
        st.caption("لا إعلانات تنتظر المراجعة.")
    for p in waiting[:20]:
        with st.expander(f"{p['title']}، {p['company']}", expanded=len(waiting) == 1):
            for flag in employers.flags(p):
                st.warning(flag)
            facts = (("البريد", f"{p['email']} ({'أثبت صاحبه ملكيته' if p['email_ok'] else 'لم نتحقق منه'})"), ("الموقع", p["website"] or "لم يُذكر"), ("المكان", f"{config.COUNTRIES[p['country'].upper()]}، {p['city']}"),
                     ("الخبرة", employers.YEARS.get(p["years"], "لم تُحدد")), ("يُغلق", p["closes"]), ("التقديم", p["link"]))
            ui.html('<dl class="sheet">' + "".join(f"<dt>{k}</dt><dd><bdi>{escape(v)}</bdi></dd>" for k, v in facts) + f'</dl><p class="adtext" dir="auto">{escape(p["text"])}</p>')
            st.caption("المهارات التي راجعها صاحب العمل: " + ("، ".join(json.loads(p["skills"] or "[]")) or "لا شيء"))
            left, right = st.columns(2)
            known = left.checkbox("وثّق الشركة", value=bool(p["verified"]), key=f"post_ok_{p['id']}", help="بعد أن تتأكد منها بنفسك: تظهر بجانب إعلاناتها «شركة موثّقة»، وتُنشر إعلاناتها التالية فورًا بلا مراجعة.")
            days = right.number_input("أيام التمييز في أول القائمة (0 بلا تمييز)", 0, 90, max(0, (date.fromisoformat(p["featured_until"]) - date.today()).days) if p["featured_until"] else 0, key=f"post_star_{p['id']}")
            reason = st.text_input("سبب الرفض، ويظهر لصاحب الإعلان", key=f"post_why_{p['id']}", max_chars=300)
            yes, no = st.columns(2)
            if yes.button("انشر", key=f"post_yes_{p['id']}", type="primary", width="stretch"):
                store.verify_employer(p["employer_id"], known)
                store.review_post(p["id"], True, featured_until=(date.today() + timedelta(days=int(days))).isoformat() if days else "")
                _done(f"نُشر إعلان «{p['title']}».")
            if no.button("ارفض", key=f"post_no_{p['id']}", width="stretch"):
                if reason.strip():
                    store.review_post(p["id"], False, reason)
                    _done(f"رُفض إعلان «{p['title']}».")
                st.error("اكتب سبب الرفض أولًا، ليعرف صاحب الإعلان ما يصلحه.")
    live = store.posts("live")
    if live:
        with st.expander(f"إعلانات الشركات المنشورة ({len(live):,})"):
            for p in live[:100]:
                left, right = st.columns([5, 1], vertical_alignment="center")
                left.text(f"{p['title']}، {p['company']}، يُغلق {p['closes']}" + (f"، مميز حتى {p['featured_until']}" if p["is_featured"] else ""))
                if right.button("أوقفه", key=f"post_stop_{p['id']}", width="stretch"):
                    store.review_post(p["id"], False, "أوقفته الإدارة بعد النشر. تواصل معنا لمعرفة السبب.")
                    _done("أُوقف الإعلان.")
    accounts()


def accounts() -> None:
    """حسابات الشركات: توثيق مرة واحدة، وكود استعادة لمن نسي، وحذف عند الطلب."""
    rows = {e["id"]: e for e in store.employers()}
    if not rows:
        return
    new = sum(not e["verified"] for e in rows.values())
    with st.expander(f"حسابات الشركات ({len(rows):,})، منها {new:,} في انتظار التوثيق"):
        who = st.selectbox("الشركة", list(rows), index=None, placeholder="اختر شركة", key="account_pick", format_func=lambda i: f"{rows[i]['name']}، {rows[i]['email']}" + ("، موثّقة" if rows[i]["verified"] else ""))
        if not who:
            return
        e = rows[who]
        facts = (("البريد", f"{e['email']} ({'أثبت صاحبه ملكيته' if e['email_ok'] else 'لم نتحقق منه'})"), ("الموقع", e["website"] or "لم يُذكر"), ("الدخول", "بكلمة مرور" if e["login"] else "حساب قديم بالكود"), ("منذ", e["created"]))
        ui.html('<dl class="sheet">' + "".join(f"<dt>{k}</dt><dd><bdi>{escape(v)}</bdi></dd>" for k, v in facts) + "</dl>")
        a, b = st.columns(2)
        if a.button("ألغِ التوثيق" if e["verified"] else "وثّق الشركة", key=f"account_ok_{who}", type="secondary" if e["verified"] else "primary", width="stretch"):
            store.verify_employer(who, not e["verified"])
            _done("أُلغي التوثيق، وإعلاناتها التالية تنتظر مراجعتك." if e["verified"] else "وُثّقت الشركة، وإعلاناتها التالية تُنشر فورًا.")
        if b.button("كود استعادة جديد", key=f"account_code_{who}", width="stretch", help="لمن نسي كلمة المرور وفقد كوده. تأكد من هويته أولًا، ثم أعطه الكود وحده."):
            st.code(store.new_recovery(who), language=None)
            st.caption("انسخه الآن. يعمل مرة واحدة مع بريد الشركة، من «نسيت كلمة المرور».")
        with st.form(f"account_drop_{who}"):
            sure = st.checkbox("أحذف الشركة وكل إعلاناتها وأرقامها نهائيًا")
            if st.form_submit_button("احذف"):
                if sure:
                    store.delete_employer(who)
                    _done("حُذفت الشركة وإعلاناتها.")
                st.error("أكّد الحذف أولًا.")


def one_ad() -> None:
    with st.form("one_ad", clear_on_submit=True):
        left, right = st.columns(2)
        title, company = left.text_input("المسمى الوظيفي *", max_chars=200), right.text_input("الجهة", max_chars=150)
        place, link = left.text_input("المكان", max_chars=100), right.text_input("رابط التقديم (https)", max_chars=900)
        kind = left.selectbox("النوع", store.KINDS)
        days = right.number_input("يظهر كم يومًا؟", 1, 180, 30)
        text = st.text_area("الوصف", max_chars=4000)
        featured = st.checkbox("إعلان مميز (يظهر أولًا)")
        if not st.form_submit_button("انشر الإعلان", type="primary"):
            return
    if not title.strip():
        st.error("اكتب المسمى الوظيفي.")
    elif link.strip() and not store.safe_link(link):
        st.error("الرابط يجب أن يبدأ بـ https://")
    else:
        row = {"title": title, "company": company, "place": place, "link": link, "kind": kind, "text": text, "featured": featured,
               "source": "الإدارة", "job": future.match_job(title) or future.match_job(text)}
        _done("نُشر الإعلان." if store.publish([row], int(days)) else "الإعلان منشور من قبل.")


def from_sheet() -> None:
    rows = views.job_sheet()
    if rows is None:
        return
    left, right = st.columns([1, 2])
    days = left.number_input("يظهر كم يومًا؟", 1, 180, 30, key="sheet_days")
    only = right.checkbox("انشر فقط الوظائف التي نملك دليلًا على اتجاهها", key="sheet_only")
    chosen = rows[rows["job"].notna()] if only else rows
    if st.button(f"انشر {len(chosen):,} إعلانًا للزوار", type="primary", disabled=chosen.empty):
        items = [{"title": r["title"] or r["text"][:80], "company": r["company"], "place": r["country"], "text": r["text"],
                  "link": r["link"], "source": "ملف", "job": r["job"]} for r in chosen.to_dict("records")]
        _done(f"نُشر {store.publish(items, int(days)):,} إعلانًا جديدًا. المكرر لم يُضف.")


def from_jooble() -> None:
    found = advanced.jooble_panel()
    if not found:
        return
    st.dataframe(pd.DataFrame(found)[["text", "country"]].rename(columns={"text": "الإعلان", "country": "الدولة"}),
                 width="stretch", hide_index=True)
    if st.button(f"انشر {len(found):,} إعلانًا من Jooble", type="primary"):
        items = [{"title": a["text"].split("،")[0], "place": a["country"], "text": a["text"], "link": a["link"], "source": "Jooble",
                  "job": future.match_job(a["text"])} for a in found]
        _done(f"نُشر {store.publish(items, 14):,} إعلانًا جديدًا لمدة 14 يومًا.")


def manage_ads() -> None:
    items = store.all_jobs()
    if not items:
        return
    ui.section(f"إدارة الإعلانات ({len(items):,})", "file")
    word = st.text_input("ابحث في الإعلانات", key="ad_search").strip()
    items = [i for i in items if word in f"{i['title']} {i['company']} {i['place']}"][:300]
    frame = pd.DataFrame([{"id": i["id"], "المسمى": i["title"], "الجهة": i["company"], "المكان": i["place"], "المصدر": i["source"],
                           "ينتهي": i["expires"], "ظاهر": bool(i["active"]), "مميز": bool(i["featured"]), "حذف": False} for i in items])
    if frame.empty:
        st.caption("لا نتائج.")
        return
    edited = st.data_editor(frame, hide_index=True, width="stretch", key=f"ads_{word}",
                            disabled=["المسمى", "الجهة", "المكان", "المصدر", "ينتهي"], column_config={"id": None})
    if st.button("احفظ التغييرات"):
        changed = 0
        for before, after in zip(frame.to_dict("records"), edited.to_dict("records")):
            if after["حذف"]:
                changed += store.delete_job(int(before["id"]))
            elif (before["ظاهر"], before["مميز"]) != (after["ظاهر"], after["مميز"]):
                changed += store.set_job(int(before["id"]), active=after["ظاهر"], featured=after["مميز"])
        _done(f"حُفظ {changed} تغييرًا.")


# ---------- الاشتراكات ----------
def plans() -> None:
    code = st.session_state.get("new_code")
    if code:
        st.success(f"كود «{code[0]}» جاهز. انسخه الآن، فلن يظهر مرة أخرى:")
        st.code(code[1], language=None)
        if st.button("نسخت الكود"):
            st.session_state.pop("new_code")
            st.rerun()
    ui.section("اشتراك جديد", "layers")
    with st.form("new_sub", clear_on_submit=True):
        left, middle, right = st.columns([3, 2, 1])
        name = left.text_input("المؤسسة", max_chars=150)
        plan = middle.selectbox("الباقة", list(store.PLANS), format_func=lambda k: store.PLANS[k][0])
        months = right.number_input("الشهور", 1, 36, 12)
        if st.form_submit_button("أنشئ كود الدخول", type="primary"):
            if name.strip():
                st.session_state["new_code"] = (name.strip(), store.subscribe(name, plan, int(months)))
                st.rerun()
            st.error("اكتب اسم المؤسسة.")
    subs = store.subscriptions()
    for sub in subs:
        live = sub["active"] and sub["expires"] >= date.today().isoformat()
        left, right = st.columns([5, 1])
        left.markdown(f"**{sub['institution']}** · {store.PLANS[sub['plan']][0]} · حتى {sub['expires']} · "
                      f"{'ساري' if live else 'متوقف أو منتهٍ'}")
        if right.button("أوقف" if sub["active"] else "فعّل", key=f"sub_{sub['id']}"):
            store.set_subscription(sub["id"], not sub["active"])
            _done("تغيّرت حالة الاشتراك.")
    waiting = store.requests()
    ui.section(f"طلبات الاشتراك ({len(waiting):,})", "file")
    if not waiting:
        st.caption("لا توجد طلبات بعد.")
        return
    for r in [w for w in waiting if not w["done"]][:50]:
        with st.expander(f"{r['institution']} — {store.PLANS[r['plan']][0]} — {r['created']}"):
            st.text(f"{r['name']}\n{r['email']}\n{r['note']}")
            left, right = st.columns(2)
            if left.button("تم التواصل", key=f"done_{r['id']}"):
                store.close_request(r["id"])
                _done("أُغلق الطلب.")
            if right.button("احذف بياناته", key=f"del_{r['id']}"):
                store.delete_request(r["id"])
                _done("حُذف الطلب.")
    table = pd.DataFrame(waiting).map(safe_cell)
    st.download_button("نزّل كل الطلبات", table.to_csv(index=False).encode("utf-8-sig"), "requests.csv", "text/csv")


# ---------- البريد والنسخ ----------
def system() -> None:
    ui.section("البريد", "file")
    options = mailer.settings(advanced.secret)
    if options:
        st.success(f"البريد مفعّل من {options['sender']}. يرى الزوار زر «أرسلها إلى بريدي».")
        with st.form("mail_test"):
            to = st.text_input("أرسل رسالة تجربة إلى")
            if st.form_submit_button("أرسل"):
                try:
                    mailer.send(options, to, "تجربة بريد نواة", "وصلتك الرسالة، فالبريد يعمل.", [])
                    st.success("أُرسلت.")
                except mailer.MailError as error:
                    st.error(str(error))
    else:
        st.info("لتفعيل البريد أضف إلى أسرار Streamlit: SMTP_HOST و SMTP_USER و SMTP_PASSWORD، واختياريًا SMTP_PORT و SMTP_FROM.")
    ui.section("استبيان التجربة", "file")
    if views.feedback_url():
        st.success("رابط الاستبيان يظهر أسفل كل صفحة.")
    else:
        st.info("لإظهار «شاركنا رأيك» أضف إلى الأسرار FEEDBACK_FORM_URL برابط Google Form. أسئلة جاهزة في docs/field_trial.md.")
    ui.section("نسخة احتياطية", "layers")
    if store.permanent():
        st.success("التخزين دائم: الإعلانات والاشتراكات تبقى بعد إعادة التشغيل. نزّل نسخة كل فترة، واحفظها في مكان آمن لأن فيها "
                   "بيانات من طلبوا الاشتراك.")
    else:
        st.warning("التخزين مؤقت: على Streamlit Cloud تُمسح الإعلانات والاشتراكات عند إعادة تشغيل التطبيق أو نشره. نزّل نسخة بعد كل "
                   "تعديل مهم، أو أضف DATABASE_URL إلى الأسرار ليصبح دائمًا (الخطوات في docs/database.md). "
                   "النسخة تحتوي على بيانات من طلبوا الاشتراك، فاحفظها في مكان آمن.")
    st.download_button("نزّل نسخة احتياطية", store.backup(), f"nawa_backup_{date.today().isoformat()}.db", "application/octet-stream")
    if st.checkbox("أريد استرجاع نسخة (تستبدل كل البيانات الحالية)"):
        upload = st.file_uploader("ملف النسخة", type="db", max_upload_size=config.MAX_UPLOAD_MB, key="restore")
        if upload and st.button("استرجع الآن"):
            try:
                store.restore(upload.getvalue())
                _done("استُرجعت النسخة.")
            except (ValueError, store.StoreDown) as error:
                st.error(str(error))


