"""صفحات الزوار الجديدة: تأثير الذكاء الاصطناعي، وجرّب مهنة، وملفي المهني."""
from html import escape

import plotly.graph_objects as go
import streamlit as st

import ui
import views
from engine import art, atlas, curriculum_gap, cvsheet, exposure, future, passport, paths, trials

FEEL = {0: "لا تناسبني", 1: "محتار", 2: "أحببتها"}


# ---------- تأثير الذكاء الاصطناعي ----------
@st.cache_resource
def treemap() -> go.Figure:
    frame = exposure.table()
    ids = [f"f{n}" for n in exposure.FAMILIES] + [str(c) for c in frame["code"]]
    fig = go.Figure(go.Treemap(
        ids=ids, labels=[*exposure.FAMILIES.values(), *frame["ar"]],
        parents=[""] * len(exposure.FAMILIES) + [f"f{c // 1000}" for c in frame["code"]],
        values=[0] * len(exposure.FAMILIES) + [1] * len(frame),
        marker=dict(colors=["#E8EEF4"] * len(exposure.FAMILIES) + [exposure.LEVELS[v][3] for v in frame["level"]],
                    line=dict(width=1, color="#fff")),
        customdata=[""] * len(exposure.FAMILIES) + [f"التأثير: {exposure.LEVELS[v][0]}" for v in frame["level"]],
        hovertemplate="<b>%{label}</b><br>%{customdata}<extra></extra>", tiling=dict(pad=2), textfont=dict(size=13)))
    fig.update_layout(height=620, margin=dict(l=0, r=0, t=4, b=0), font=dict(family=ui.FONT), uniformtext=dict(minsize=10, mode="hide"), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def ladder(level: int) -> str:
    return '<div class="ladder">' + "".join(
        f'<div class="{"on" if i == level else ""}"><i style="background:{color}"></i><span>{word}</span></div>'
        for i, (word, _, _, color) in enumerate(exposure.LEVELS)) + "</div>"


def task_bars(items: list) -> str:
    out = ""
    for t in items:
        name = f'<span>{escape(t["ar"])}</span>' if t["ar"] else f'<span dir="ltr" class="en">{escape(t["en"])}</span>'
        out += f'<div>{name}<i><em style="width:{100 * t["score"]:.0f}%"></em></i><b>{100 * t["score"]:.0f}</b></div>'
    return f'<div class="bars tasks">{out}</div>'


def _dot_picked() -> None:
    code = str(st.session_state["aicloud"].get("pick") or "")
    if code.isdigit() and int(code) in exposure.table().index:
        st.session_state["ai_code"] = int(code)


def ai_jobs() -> None:
    views.banner("تأثير الذكاء الاصطناعي", "427 مهنة: أي مهامها تقدر عليها الأداة، وأيها يبقى لك. الأرقام من منظمة العمل الدولية.", "06")
    counts, frame = exposure.counts(), exposure.table()
    st.session_state.setdefault("ai_code", 2622)
    ordered = frame.sort_values("level", kind="stable")
    link = lambda key: f'<a href="{escape(future.SOURCES[key][2])}" target="_blank" rel="noopener">{escape(future.SOURCES[key][0])}</a>'
    with st.container(key="aimap"):
        left, right = st.columns([2, 1], gap="medium")
        with left, st.container(key="aidots"):
            ui.html(f'<h3>كل دائرة مهنة، ولونها تأثير الأداة على مهامها</h3><p>{counts[0]} مهنة من {len(frame)} تأثرها ضعيف جدًا، و{counts[5]} فقط في أعلى مستوى. اضغط أي دائرة.</p>')
            ui.clickable("nawa_dots", art.dots([(str(c), n, v) for c, n, v in zip(ordered["code"], ordered["ar"], ordered["level"])],
                                                [level[3] for level in exposure.LEVELS], str(st.session_state["ai_code"])), "aicloud", _dot_picked)
            ui.html('<div class="keys">' + "".join(f'<span><i style="background:{color}"></i>{word} <b>{counts[i]}</b></span>' for i, (word, _, _, color) in enumerate(exposure.LEVELS))
                    + f'</div><small>المصدر: {link("ilo")}. التأثير على المهام، وليس على الطلب على المهنة.</small>')
        with right:
            ui.html(f'<div class="who"><h3>من يتأثر أكثر؟</h3><div><div>{ui.picture(art.person(.81, "#F0705A", "#fff"), "")}<b>فجوة 19%</b><span>الشباب 22–25 سنة</span></div>'
                    f'<div>{ui.picture(art.person(1, "#2CC6A4", "#06302F"), "")}<b>لا فجوة مماثلة</b><span>أصحاب الخبرة</span></div></div>'
                    f'<small>في التوظيف بالمهن الأكثر تأثرًا، مقارنة بأقرانهم. {link("stanford")}. بيانات أمريكية غالبًا، ولا تثبت أن الذكاء الاصطناعي هو السبب.</small></div>')
    ui.html('<p class="tip"><b>الخلاصة:</b> الخطر الأكبر على المبتدئ الذي ينفذ فقط. الخبرة العملية قد تحميك، فابدأ جمعها أثناء الدراسة: تدريب، ومشروع، وعمل تطوعي.</p>')
    code = st.selectbox("ابحث عن مهنة (اكتب أول حروفها)", list(frame["code"]), key="ai_code",
                        format_func=lambda c: frame.at[c, "ar"])
    job = exposure.get(code)
    word, meaning, advice, _ = exposure.LEVELS[job["level"]]
    items = exposure.tasks(code)
    ui.html(f'<div class="card pad"><h3>{escape(job["ar"])}</h3><p><b>تأثير الذكاء الاصطناعي: {word}.</b> {meaning}</p>{ladder(job["level"])}'
            f'<p class="move"><b>ماذا تفعل؟</b> {advice}</p></div>')
    left, right = st.columns([3, 2], gap="large")
    with left:
        ui.section("مهام المهنة: من الأقرب للأداة إلى الأقرب لك", "layers")
        arabic = [t for t in items if t["ar"]]
        ui.html(task_bars(arabic or items))
        st.caption("الرقم من 100: كم من المهمة يمكن للأداة أن تنجزه تقنيًا، وليس احتمال فقدان الوظيفة."
                   + (" نعرض أبرز المهام." if arabic and len(arabic) < len(items) else "")
                   + ("" if arabic else " وصف مهام هذه المهنة متاح بالإنجليزية فقط الآن."))
    with right:
        ui.section("مهن قريبة أقل تأثرًا", "route")
        near = exposure.nearby(code)
        if near:
            for n in near:
                st.button(f"{n['ar']} · {exposure.LEVELS[n['level']][0]}", key=f"near_{n['code']}", width="stretch",
                          on_click=views.go, args=("ai",), kwargs={"ai_code": n["code"]})
        else:
            st.caption("لا توجد مهنة أقل تأثرًا في التخصص الدقيق نفسه. جرّب عائلة أخرى من الخريطة.")
        linked = [future.JOBS[k] for k, c in exposure.NEAREST.items() if c == code]
        if linked:
            ui.section("واتجاه الطلب عليها", "radar")
            views.cards([views.job_card(j, full=False) for j in linked])
            st.caption("تأثير كبير لا يعني طلبًا أقل: مهنة قد تتغير مهامها ويزيد الطلب عليها معًا.")
    views.title("خريطة المهن كلها", "كل مربع مهنة، من الأخضر (تأثير ضعيف جدًا) إلى الأحمر (الأعلى). اضغط عائلة لتكبيرها.")
    ui.html(ladder(-1))
    st.plotly_chart(treemap(), width="stretch", config={"displayModeBar": False}, key="ai_map")
    st.caption("مساحات المربعات متساوية، ولا تعبر عن عدد العاملين. " + exposure.ATTRIBUTION)


# ---------- جرّب مهنة ----------
def try_job() -> None:
    views.banner("جرّب مهنة", "عش 3 مواقف من يوم عمل حقيقي في 5 دقائق، ثم قرر: هل هذا يناسبني؟", "10")
    key = st.segmented_control("اختر المهنة", list(trials.TRIALS), default="bigdata", key="trial",
                               format_func=lambda k: future.JOBS[k]["name"]) or "bigdata"
    trial, answers = trials.TRIALS[key], []
    ui.html(f'<div class="answer up"><small>أنت الآن</small><b>{escape(future.JOBS[key]["name"])}</b><span>{escape(trial["scene"])}</span></div>')
    for n, (question, options) in enumerate(trial["steps"]):
        choice = st.radio(f"**الموقف {n + 1}:** {question}", range(len(options)), index=None, key=f"trial_{key}_{n}",
                          format_func=lambda i, o=options: o[i][0])
        answers.append(choice)
        if choice is None:
            st.caption("اختر لتعرف رأي المحترفين وتنتقل إلى الموقف التالي." if n < 2 else "اختر لترى النتيجة.")
            return
        _, grade, why = options[choice]
        best = next(o[0] for o in options if o[1] == 2)
        tone, word = {2: ("up", "قرار محترف"), 1: ("warn", "قرار مقبول"), 0: ("down", "فكر مرة أخرى")}[grade]
        ui.html(f'<div class="verdict">{ui.pill(word, tone)} {escape(why)}'
                + ("" if grade == 2 else f'<br><b>الأقرب للمحترفين:</b> {escape(best)}') + "</div>")
    ui.html(f'<div class="card pad idea"><h3>{trials.score(key, answers)} من 3 قرارات تشبه قرارات المحترفين</h3>'
            f'<p><b>الآن جرّبها في الواقع:</b> {escape(trial["task"])}</p></div>')
    feel = st.segmented_control("هل استمتعت؟ هذا أهم من النتيجة", list(FEEL), format_func=FEEL.get, key=f"feel_{key}")
    if feel is not None:
        book()["trials"][key] = feel
        st.success("سُجلت في ملفك المهني.")
    left, right = st.columns(2)
    left.button("افتح ملفي المهني", on_click=views.go, args=("passport",), type="primary", width="stretch")
    right.button("شاهد أدلة هذه الوظيفة", on_click=views.go, args=("future",),
                 kwargs={"job_search": future.JOBS[key]["name"], "verdict": "all"}, width="stretch")
    st.caption("مواقف تعليمية مبسطة أعددناها، وليست اختبار قدرات أو توظيف.")


# ---------- ملفي المهني ----------
def book() -> dict:
    return st.session_state.setdefault("passport", passport.empty())


def _load(code_key: str) -> None:
    try:
        st.session_state["passport"] = passport.unpack(st.session_state[code_key])
    except ValueError as error:
        st.session_state["passport_error"] = str(error)
        return
    for key in [k for k in st.session_state if str(k).startswith("pp_")]:
        del st.session_state[key]


def _add_proof() -> None:
    title, link = st.session_state["pp_title"].strip(), st.session_state["pp_link"].strip()
    if not title or (link and not passport.safe_link(link)):
        st.session_state["passport_error"] = "اكتب عنوانًا، والرابط يبدأ بـ https:// أو اتركه فارغًا."
        return
    book()["proofs"] = passport.clean({"proofs": [*book()["proofs"], {"title": title, "link": link, "title_en": st.session_state["pp_title_en"], "kind": st.session_state["pp_kind"],
                                                                   "skills": st.session_state["pp_for"]}]})["proofs"]
    st.session_state.update(pp_title="", pp_title_en="", pp_link="", pp_for=[])


def keep_skills(skills: list) -> None:
    """يضيف مهارات صفحة «طريقي» إلى الملف المهني."""
    mine = book()
    mine["skills"] = passport.clean({"skills": [*mine["skills"], *skills]})["skills"]
    st.session_state.pop("pp_skills", None)
    views.go("passport")


def _marked(known: list) -> list:
    """المهارات التي علّم عليها الطالب في حلقات المهن ولم تدخل ملفه بعد."""
    names = [atlas.skills()[i]["ar"] for i in sorted(st.session_state.get("knows", ()))]
    return [n for n in dict.fromkeys(names) if n not in known]


def _add_marked(names: list) -> None:
    mine = book()
    mine["skills"] = passport.clean({"skills": [*mine["skills"], *names]})["skills"]
    st.session_state.pop("pp_skills", None)


def skills_sheet(mine: dict) -> None:
    """كشف المهارات للسيرة الذاتية: عربي وإنجليزي، مصرّح به من الطالب."""
    with st.container(key="sheet"):
        ui.html('<h2>كشف المهارات لسيرتك الذاتية</h2><p>صفحة بالعربية وصفحة بالإنجليزية: مهاراتك، ومستواك كما تراه، والدليل على كل مهارة. أرفقه مع الـCV.</p>')
        if not mine["skills"]:
            st.info("اختر مهاراتك في أعلى الصفحة أولًا، ثم أضف دليلًا على مهارة واحدة على الأقل.")
            return
        fields = (("name_en", "الاسم بالإنجليزية", "Mona Ahmed"), ("study", "الدراسة", "ليسانس آداب، قسم المكتبات والمعلومات"), ("study_en", "الدراسة بالإنجليزية", "BA, Library and Information Science"),
                  ("goal_en", "المهنة بالإنجليزية", cvsheet.goal_english(mine["goal"]) or "Data analyst"), ("contact", "بريد أو رابط للتواصل (اختياري)", "name@example.com"))
        for row in (fields[:3], fields[3:]):
            for box, (key, label, hint) in zip(st.columns(len(row)), row):
                mine[key] = box.text_input(label, mine[key], placeholder=hint, max_chars=100, key=f"pp_{key}")
        unknown = cvsheet.missing_english(mine)
        with st.expander(f"مستوى كل مهارة واسمها بالإنجليزية{f' ({len(unknown)} بلا اسم إنجليزي)' if unknown else ''}", expanded=bool(unknown)):
            for n, skill in enumerate(mine["skills"][:24]):
                a, b, c = st.columns([3, 3, 2], vertical_alignment="center")
                with a:
                    ui.html(f'<p class="skill-name">{escape(skill)}</p>')
                said = b.text_input(f"{skill} بالإنجليزية", mine["english"].get(skill, ""), placeholder=cvsheet.english(skill) or "اكتبها بالإنجليزية", max_chars=80, key=f"pp_en_{n}_{skill}", label_visibility="collapsed")
                level = c.selectbox(f"مستوى {skill}", [0, *cvsheet.LEVELS], index=mine["levels"].get(skill, 0), key=f"pp_lv_{n}_{skill}", label_visibility="collapsed",
                                    format_func=lambda v: cvsheet.LEVELS[v][0] if v else "المستوى")
                mine["english"].pop(skill, None)
                mine["levels"].pop(skill, None)
                if said.strip():
                    mine["english"][skill] = said.strip()
                if level:
                    mine["levels"][skill] = level
        proved = sum(any(s in p["skills"] for p in mine["proofs"]) for s in mine["skills"])
        left, right = st.columns([2, 1], vertical_alignment="bottom")
        which = left.segmented_control("لغة الكشف", ["both", "ar", "en"], default="both", key="pp_lang", format_func={"both": "العربية والإنجليزية", "ar": "العربية", "en": "الإنجليزية"}.get) or "both"
        right.download_button("نزّل كشف المهارات", cvsheet.html(mine, {"both": (0, 1), "ar": (0,), "en": (1,)}[which]), "nawa_skills_sheet.html", "text/html", type="primary",
                              icon=":material/download:", width="stretch", key="sheet_get")
        ui.html(f'<p class="declare"><b>{ui.counted(proved, "skill") if proved else "لا مهارة"} من {len(mine["skills"])} لها دليل.</b> مكتوب على الكشف بوضوح: {cvsheet.DECLARED[0]}</p>')
        st.caption("افتح الملف في المتصفح، واضغط «اطبع أو احفظ PDF». بياناتك تبقى في جلستك ولا نحفظها.")


def my_passport() -> None:
    mine = book()
    views.banner("ملفي المهني", "مهاراتك وتجاربك وأعمالك في مكان واحد. يبقى معك أنت: لا حساب، ولا نحفظ شيئًا عندنا.", "03")
    error = st.session_state.pop("passport_error", "")
    if error:
        st.error(error)
    left, right = st.columns([3, 2], gap="large")
    with left:
        a, b = st.columns(2)
        mine["name"] = a.text_input("الاسم (اختياري)", mine["name"], max_chars=80, key="pp_name")
        mine["goal"] = b.text_input("المهنة التي أريدها", mine["goal"], max_chars=80, key="pp_goal")
        known = sorted({s for p in paths.PATHS.values() for s in p["skills"]} | set(mine["skills"]))
        mine["skills"] = st.multiselect("مهاراتي", known, default=mine["skills"], key="pp_skills", accept_new_options=True,
                                        placeholder="اختر أو اكتب مهارة")
        marked = _marked(mine["skills"])
        if marked:
            st.button(f"أضف {ui.counted(len(marked), 'skill')} علّمت عليها في صفحات المهن", on_click=_add_marked, args=(marked,), key="pp_marked")
        ui.section("ماذا فعلت حتى الآن؟", "cap")
        done = []
        for group, name in passport.GROUPS.items():
            ui.html(f'<div class="job-label">{name}</div>')
            done += [k for k, (g, text, _) in passport.STEPS.items()
                     if g == group and st.checkbox(text, value=k in mine["done"], key=f"pp_{k}")]
        mine["done"] = done
        ui.section("أدلة تثبت مهاراتي", "file")
        st.caption("مشروع أو دورة أو خبرة. اربط كل دليل بالمهارات التي يثبتها، ليظهر بجانبها في كشف المهارات.")
        for n, proof in enumerate(mine["proofs"]):
            text, button = st.columns([5, 1], vertical_alignment="center")
            kind = f'{cvsheet.KINDS[proof["kind"]][0]}: ' if proof["kind"] else ""
            shown = "، ".join(s for s in proof["skills"] if s in mine["skills"])
            with text:
                ui.html(f'<p class="proof"><b>{escape(kind + proof["title"])}</b>' + (f"<small>يثبت: {escape(shown)}</small>" if shown else "")
                        + (f'<small><bdi dir="ltr">{escape(proof["link"])}</bdi></small>' if proof["link"] else "") + "</p>")
            if button.button("احذف", key=f"pp_del_{n}"):
                mine["proofs"].pop(n)
                st.rerun()
        with st.form("proof", border=False):
            a, b = st.columns([1, 2])
            a.selectbox("نوع الدليل", list(cvsheet.KINDS), format_func=lambda k: cvsheet.KINDS[k][0], key="pp_kind")
            b.text_input("عنوانه", placeholder="مثال: تحليل مصروف شهر", max_chars=120, key="pp_title")
            st.multiselect("المهارات التي يثبتها", mine["skills"], key="pp_for", max_selections=10, placeholder="اختر من مهاراتك")
            a, b = st.columns(2)
            a.text_input("العنوان بالإنجليزية (اختياري)", placeholder="Monthly expenses analysis", max_chars=120, key="pp_title_en")
            b.text_input("الرابط (اختياري)", placeholder="https://", max_chars=900, key="pp_link")
            st.form_submit_button("أضف الدليل", on_click=_add_proof)
    with right:
        ready = passport.readiness(mine)
        ui.section("استعدادك المهني", "radar")
        ui.html('<div class="bars">' + "".join(
            f'<div><span>{passport.GROUPS[g]}</span><i><em style="width:{100 * a / b:.0f}%"></em></i><b dir="ltr">{a} / {b}</b></div>'
            for g, (a, b) in ready.items()) + "</div>")
        st.caption("مبني على عوامل وجدت أبحاث OECD أنها مرتبطة بفرص عمل أفضل في الكبر. الارتباط ليس ضمانًا.")
        steps = passport.next_steps(mine)
        if steps:
            ui.html('<div class="card pad idea"><h3>خطواتك القادمة</h3><ol>' + "".join(
                f"<li>{escape(passport.STEPS[k][2])}</li>" for k in steps) + "</ol></div>")
        if mine["trials"]:
            ui.html('<div class="card pad"><h3>مهن جربتها</h3>' + "".join(
                f'<p>{escape(future.JOBS[k]["name"])}: {FEEL[v]}</p>' for k, v in mine["trials"].items() if k in future.JOBS) + "</div>")
        st.button("جرّب مهنة", on_click=views.go, args=("trial",), width="stretch")
        with st.expander("8 أسئلة لشخص يعمل في المجال"):
            ui.html("<ol>" + "".join(f"<li>{escape(q)}</li>" for q in passport.QUESTIONS) + "</ol>")
    skills_sheet(mine)
    ui.section("احفظ ملفك", "layers")
    st.download_button("نزّل الملف للطباعة أو الإرسال", passport_html(mine), "nawa_passport.html", "text/html", type="primary",
                       icon=":material/download:")
    a, b = st.columns(2, gap="large")
    with a:
        st.caption("كود ملفك: انسخه واحتفظ به لتكمل لاحقًا من أي جهاز. من يملك الكود يرى ما فيه.")
        st.code(passport.pack(mine), language=None, wrap_lines=True)
    with b:
        st.text_area("عندي كود سابق", key="pass_code", height=100, max_chars=12000)
        st.button("افتح الملف", on_click=_load, args=("pass_code",))


def passport_html(data: dict) -> str:
    data = passport.clean(data)
    listed = lambda items: "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>" if items else "<p>—</p>"
    proof = lambda p: f'<a href="{escape(p["link"])}">{escape(p["title"])}</a>' if p["link"] else escape(p["title"])
    ready = passport.readiness(data)
    body = (f"<p><b>الاسم:</b> {escape(data['name'] or '—')} — <b>المهنة المستهدفة:</b> {escape(data['goal'] or '—')}</p>"
            f"<h2>المهارات</h2>{listed([escape(s) for s in data['skills']])}<h2>أعمال</h2>{listed([proof(p) for p in data['proofs']])}"
            f"<h2>الاستعداد المهني</h2>{listed([f'{passport.GROUPS[g]}: {a} من {b}' for g, (a, b) in ready.items()])}"
            f"<h2>خبرات</h2>{listed([escape(passport.STEPS[k][1]) for k in data['done']])}<h2>مهن جربها على نواة</h2>"
            + listed([f"{escape(future.JOBS[k]['name'])}: {FEEL[v]}" for k, v in data["trials"].items() if k in future.JOBS])
            + "<h2>تنبيه</h2><p>معلومات كتبها صاحب الملف بنفسه، ولم تتحقق منها نواة.</p>")
    return curriculum_gap.html_document("الملف المهني", body, mode="evidence")
