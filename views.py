"""صفحات الزوار: لغة بسيطة، وكل رقم فيها منقول عن مصدر منشور. لا تظهر هنا أي بيانات استرشادية."""
import os
import re
import time
from datetime import date
from html import escape

import pandas as pd
import streamlit as st

import config
import ui
from engine.common import normalize_ar
from engine import adskills, art, atlas, careerjet, creative, curriculum_gap, exposure, future, horizon, isced, jobs_sheet, jooble, mailer, paths, program, remote, research, store
from engine.catalog import COURSE_EXAMPLES, FUTURE_SKILLS
from engine.excel_exporter import safe_cell

STUDY = {
    "title": "تصميم نظام توصية ذكي بمؤسسات المعلومات لتحليل مهارات المستفيدين وتخصيص مسارات تعلم",
    "cite": "د. أحمد محمد علي عبد المختار، المجلة الدولية لعلوم المكتبات والمعلومات، مج 13، ع 2، أبريل 2026، ص 155–194.",
    "app": "https://huggingface.co/spaces/ahmedmohamedali/SkillRecommender",
    "data": "https://www.kaggle.com/datasets/ahmedalielmokhtar/smartlearningrecommenderdata/data",
}




def go(page: str, **state) -> None:
    if page == "university":  # «افتح أدوات المؤسسة» من تبويب الاشتراكات يعود إلى الفحص
        state.setdefault("campus", CAMPUS[0])
    st.session_state.update(page=page, **state)


# ---------- قطع مشتركة ----------
def evidence_html(job: dict) -> str:
    items = ""
    for item in job["evidence"]:
        publisher, title, url, scope = future.SOURCES[item["source"]]
        items += (f'<li>{escape(item["text"])} <a href="{escape(url)}" target="_blank" rel="noopener" '
                  f'title="{escape(title)}">{escape(publisher)}</a> <small>({escape(scope)})</small></li>')
    return f'<ul class="proof">{items}</ul>'


def job_card(job: dict, full: bool = True) -> str:
    word, tone, mark = future.VERDICTS[job["verdict"]]
    strength, why = future.confidence(job)
    head = (f'<div class="job-head"><b>{escape(job["name"])}</b>{ui.pill(f"{mark} {word}", tone)}</div>'
            f'<p>{escape(job["what"])}</p>')
    if not full:
        return f'<div class="job slim {tone}">{head}{proof_rows([(job["evidence"][0]["source"], job["evidence"][0]["text"])], future.SOURCES)}</div>'
    move = f'<p class="move"><b>البديل الأذكى:</b> {escape(job["move"])}</p>' if job["move"] else ""
    skills = "".join(ui.pill(s, "info") for s in job["skills"])
    near = exposure.get(exposure.NEAREST[next(k for k, j in future.JOBS.items() if j is job)])
    ai = (f'<p><b>تأثير الذكاء الاصطناعي على مهامها:</b> {exposure.LEVELS[near["level"]][0]} '
          f'<small>(أقرب مهنة في مؤشر منظمة العمل الدولية: {escape(near["ar"])})</small></p>')
    return (f'<div class="job {tone}">{head}<div class="job-label">لماذا نقول ذلك؟</div>{proof_rows([(e["source"], e["text"]) for e in job["evidence"]], future.SOURCES)}'
            f'<div class="strength"><b>{strength}:</b> {escape(why)}</div>{ai}{move}'
            f'<div class="job-label">تعلّم</div><div class="chips">{skills}</div>'
            f'<a class="more" href="{escape(research.scholar_link(job["query"]))}" target="_blank" rel="noopener">'
            f'أبحاث علمية عن هذه الوظيفة</a></div>')


def cards(items: list) -> None:
    ui.html(f'<div class="jobs">{"".join(items)}</div>')


def title(text: str, sub: str = "") -> None:
    ui.html(f'<div class="page-title"><h2>{escape(text)}</h2><p>{escape(sub)}</p></div>')


def stat(value: str, text: str, source: str = "") -> str:
    link = ""
    if source:
        publisher, _, url, _ = future.SOURCES[source]
        link = f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(publisher)}</a>'
    return f'<div class="stat"><b>{escape(value)}</b><span>{escape(text)}{link}</span></div>'


def banner(text: str, sub: str, field: str) -> None:
    """رأس الصفحة: شريط بلون المجال ورسمه."""
    _, _, back, colors = art.FIELDS[field]
    with st.container(key="banner"):
        ui.html(f'<div class="page-title band" style="--back:{back};--ink:{colors[0]}"><div><h2>{escape(text)}</h2><p>{escape(sub)}</p></div>'
                f'{ui.picture(art.field(field), "art")}</div>')


_GROWTH = re.compile(r"^(.+?): (نمو|تراجع) متوقع ([\d.]+)%[،,.]?\s*(.*)$")


def growth(text: str) -> tuple | None:
    """'مهندسو كذا: نمو متوقع 93%.' -> (الاسم، 93.0، بقية الجملة)."""
    found = _GROWTH.match(text)
    return (found[1], float(found[3]) * (1 if found[2] == "نمو" else -1), found[4]) if found else None


def signed(value: float) -> str:
    return f'<bdi dir="ltr">{"+" if value > 0 else "−"}{abs(value):g}%</bdi>'


def proof_rows(items: list, sources: dict) -> str:
    """الأدلة صفوفًا: الرقم أولًا، ثم الجملة ومصدرها ونطاقه. items: [(المصدر، النص)]."""
    out = ""
    for key, text in items:
        publisher, title, url, scope = sources[key]
        link = (f'<small><a href="{escape(url)}" target="_blank" rel="noopener" title="{escape(title)}">{escape(publisher)}</a>، {escape(scope)}</small>')
        number = growth(text)
        if number:
            name, value, rest = number
            out += f'<div class="{"down" if value < 0 else ""}"><b>{signed(value)}</b><p>{escape(name)}{"، " + escape(rest) if rest else ""}{link}</p></div>'
        else:
            out += f'<div><i></i><p>{escape(text)}{link}</p></div>'
    return f'<div class="rows">{out}</div>'


# ---------- بعد الثانوية ----------
def journey(start: int, end: int) -> str:
    stops = [("cap", "الثانوية ثم الكلية", start), ("building", "أول تدريب", start + 2), ("route", "مشروع التخرج", end - 1), ("bag", "التخرج", end)]
    return '<div class="journey">' + "".join(
        f'<div style="--i:{n}">{ui.icon(i, 26)}<b>{y}</b><span>{t}</span></div>' for n, (i, t, y) in enumerate(stops)) + "</div>"


def level(name: str, signals: list) -> str:
    body = proof_rows(signals, horizon.SOURCES) if signals else \
        '<p class="none">لا نعرض رقمًا لهذا المجال هنا بعد، ولا نخمّن.</p>'
    if name == "في مصر":
        body += outlook_link()
    return f'<div class="level {"egypt" if name == "في مصر" else "arab"}"><h3>{name}</h3>{body}</div>'


def outlook_link() -> str:
    publisher, _, url, _ = horizon.SOURCES["outlook"]
    return (f'<p><small>لتوقعات مصرية حسب المهنة حتى 2030: <a href="{url}" target="_blank" rel="noopener">منصة آفاق المهن والتوظيف</a> '
            f'({publisher}).</small></p>')


def after_school() -> None:
    banner("بعد الثانوية", "للطالب وولي الأمر: كيف قد يبدو السوق يوم التخرج، لا يوم التنسيق.", "01")
    with st.expander("لا أعرف أي كلية تناسبني: مقياس الميول (دقيقتان)", expanded=bool(st.session_state.get("quiz_open"))):
        quiz()
    left, right = st.columns([2, 3])
    stage = left.selectbox("الصف الحالي", list(horizon.STAGES), key="stage")
    college = right.selectbox("الكلية التي تفكر فيها", list(horizon.COLLEGES), key="college",
                              format_func=lambda k: horizon.COLLEGES[k]["name"])
    info, year = horizon.COLLEGES[college], horizon.graduation_year(college, stage, date.today())
    word, tone, text = {
        "up": ("إشارات جيدة", "up", "الوظائف المرتبطة التي نملك لها أدلة مطلوبة أكثر أو ناشئة."),
        "mixed": ("التخصص داخلها هو الفارق", "warn", "بعض وظائفها يكبر وبعضها يتراجع أو يتغير."),
        "down": ("تحتاج مهارة إضافية", "down", "الوظائف المرتبطة التي نملك لها أدلة تتغير أو تتراجع.")}[horizon.outlook(college)]
    ui.html(f'<div class="answer {tone}"><small>{escape(info["name"])}</small><b>التخرج المتوقع: {year}</b>'
            f'<span>{ui.pill(word, tone)} {escape(text)}</span><p><b>أهم نصيحة:</b> {escape(info["tip"])}</p></div>')
    world = [(e["source"], e["text"]) for k in info["jobs"]
             for i, e in enumerate(future.JOBS[k]["evidence"]) if i == 0 or e["sign"] < 0]  # الدليل المعاكس لا يُخفى
    ui.html(journey(year - horizon.COLLEGES[college]["years"], year))
    ui.html(f'<div class="levels"><div class="world"><h3>في العالم</h3>{world_html(world)}</div>'
            + level("في الدول العربية", info["arab"]) + level("في مصر", info["egypt"]) + "</div>")
    title("الوظائف التي قد تعمل بها", "")
    cards([job_card(future.JOBS[k], full=False) for k in info["jobs"]])
    title("ما يواجهه كل خريج في مصر", "مهما كانت الكلية")
    ui.html('<div class="stats">' + "".join(
        f'<div class="stat"><b>{v}</b><span>{escape(t)}<a href="{escape(horizon.SOURCES[s][2])}" target="_blank" '
        f'rel="noopener">{escape(horizon.SOURCES[s][0])}</a></span></div>' for s, v, t in horizon.EGYPT_FACTS) + "</div>")
    title("كيف يسبق غيره؟", "الشهادة وحدها لا تكفي، فالخبرة تبدأ أثناء الدراسة")
    ui.html('<ol class="steps"><li><b>قبل الكلية:</b> جرّب مهارة واحدة بدورة قصيرة ومشروع صغير.</li>'
            '<li><b>السنتان الأوليان:</b> لغة إنجليزية، وتحليل بيانات، واستخدام الذكاء الاصطناعي في تخصصك.</li>'
            '<li><b>قبل الأخيرة:</b> تدريب حقيقي ومعرض أعمال.</li>'
            '<li><b>سنة التخرج:</b> خبرة تعادل سنة على الأقل من تدريب وعمل حر ومشروعات.</li></ol>')
    goal = st.selectbox("ابدأ بمسار تعلم مرتبط بالكلية", info["paths"], format_func=lambda k: paths.PATHS[k]["name"],
                        key=f"goal_{college}")
    compare(college)
    st.button("ابنِ مسار التعلم", type="primary", on_click=go, args=("path",), kwargs={"goal": goal})
    guide_download("school_guide")
    st.caption(f"سنوات الدراسة استرشادية وتشمل الامتياز إن وجد، وقد تختلف بين الجامعات. توقعات المصادر تنتهي بين 2030 و2035، "
               f"والتخرج في {year}، لذلك راجع الدليل كل سنة. هذه معلومات تساعد على القرار ولا تقرر بدلًا منك.")


def compare(college: str) -> None:
    other = st.selectbox("قارن بكلية أخرى", [None, *(k for k in horizon.COLLEGES if k != college)], key="other_college",
                         format_func=lambda k: "بدون مقارنة" if k is None else horizon.COLLEGES[k]["name"])
    if other is None:
        return
    pair = [horizon.COLLEGES[college], horizon.COLLEGES[other]]
    marks = lambda c, kinds: "، ".join(future.JOBS[j]["name"] for j in c["jobs"] if future.JOBS[j]["verdict"] in kinds) or "—"
    ui.table(["", *(c["name"] for c in pair)], [
        ["سنوات الدراسة", *(str(c["years"]) for c in pair)],
        ["وظائف مطلوبة أكثر أو ناشئة", *(escape(marks(c, ("up", "new"))) for c in pair)],
        ["وظائف تتغير أو تتراجع", *(escape(marks(c, ("shift", "down"))) for c in pair)],
        ["أرقام منشورة عن مصر", *("نعم" if c["egypt"] else "لم نجد" for c in pair)],
        ["أهم نصيحة", *(escape(c["tip"]) for c in pair)]])


def world_html(items: list) -> str:
    """أشرطة لكل مصدر على حدة: لا نقارن نسبًا من فترات مختلفة في رسم واحد، والمصدر يُكتب مرة واحدة."""
    groups, out = {}, ""
    for source, text in items:
        groups.setdefault(source, []).append(text)
    for source, texts in groups.items():
        publisher, _, url, scope = future.SOURCES[source]
        texts.sort(key=lambda t: -(growth(t) or ("", -999))[1])
        numbers = [growth(t) for t in texts]
        top = max((abs(n[1]) for n in numbers if n), default=1)
        for text, number in zip(texts, numbers):
            if number:
                name, value, _ = number
                out += (f'<div class="bar{" down" if value < 0 else ""}"><span>{escape(name)}</span><i><em style="width:{abs(value) / top * 100:.0f}%"></em></i>'
                        f'<b>{signed(value)}</b></div>')
            else:
                out += f'<p class="say">{escape(text)}</p>'
        out += f'<small><a href="{escape(url)}" target="_blank" rel="noopener">{escape(publisher)}</a>، {escape(scope)}</small>'
    return out


def quiz() -> None:
    scale = {0: "لا أحبه", 1: "قليلًا", 2: "أحبه", 3: "أحبه جدًا"}
    with st.form("quiz"):
        columns, answers = st.columns(2), []
        for i, (_, text) in enumerate(horizon.QUESTIONS):
            answers.append(columns[i % 2].select_slider(text, list(scale), value=1, format_func=scale.get, key=f"q{i}"))
        if st.form_submit_button("اعرض النتيجة", type="primary"):
            st.session_state["likes"] = horizon.score_likes(answers)
    likes = st.session_state.get("likes")
    if likes:
        ui.html('<div class="bars">' + "".join(
            f'<div><span>{escape(horizon.LIKES[k])}</span><i><em style="width:{v}%"></em></i><b>{v}%</b></div>'
            for k, v in sorted(likes.items(), key=lambda p: -p[1])) + "</div>")
        found = horizon.suggest(likes)
        if len(set(likes.values())) == 1:
            st.caption("إجاباتك متساوية تقريبًا، فالنتيجة لا تميز بين الكليات. أعد المحاولة بصراحة أكبر.")
        else:
            for column, (key, fit) in zip(st.columns(3), found):
                column.button(f"{horizon.COLLEGES[key]['name']} ({fit}%)", key=f"pick_{key}", width="stretch",
                              on_click=go, args=("school",), kwargs={"college": key, "quiz_open": False})
    st.caption("مقياس استرشادي أعددناه لبدء الحوار، وليس اختبارًا نفسيًا مقننًا. صندوق تطوير التعليم يقدم اختبارات توجيه رسمية.")


# ---------- الدليل السنوي ----------
@st.cache_data
def guide_html(year: int) -> str:
    """دليل وظائف المستقبل: يُبنى من نفس الأدلة المعروضة، فلا يختلف عنها أبدًا."""
    counts = {k: len(future.jobs(k)) for k in future.VERDICTS}
    body = (f"<p>إصدار تجريبي يضم {len(future.JOBS)} وظيفة و{len(horizon.COLLEGES)} كلية. كل حكم منقول عن مصدر منشور.</p>"
            "<h2>المؤشرات</h2><table><tr>" + "".join(f"<th>{v[2]} {v[0]}</th>" for v in future.VERDICTS.values()) + "</tr><tr>"
            + "".join(f"<td>{n} وظيفة</td>" for n in counts.values()) + "</tr></table><h2>مصر في أرقام</h2><ul>"
            + "".join(f'<li><b>{v}</b> {escape(t)} (<a href="{escape(horizon.SOURCES[s][2])}">{escape(horizon.SOURCES[s][0])}</a>)</li>'
                      for s, v, t in horizon.EGYPT_FACTS) + "</ul><h2>الكليات</h2>"
            "<table><tr><th>الكلية</th><th>وظائف مرتبطة</th><th>أهم نصيحة</th></tr>")
    for c in horizon.COLLEGES.values():
        names = "، ".join(f"{future.JOBS[j]['name']} {future.VERDICTS[future.JOBS[j]['verdict']][2]}" for j in c["jobs"])
        body += f"<tr><td>{escape(c['name'])}</td><td>{escape(names)}</td><td>{escape(c['tip'])}</td></tr>"
    body += "</table>"
    for key, (word, _, mark) in future.VERDICTS.items():
        body += f"<h2>{mark} {'فرص ناشئة' if key == 'new' else f'وظائف {word}'}</h2>"
        for job in future.jobs(key).values():
            body += (f"<h3>{escape(job['name'])}</h3><p>{escape(job['what'])} <b>{future.confidence(job)[0]}.</b></p>"
                     f"{evidence_html(job)}" + (f"<p>البديل: {escape(job['move'])}</p>" if job["move"] else ""))
    return curriculum_gap.html_document(f"دليل وظائف المستقبل {year}", body, mode="evidence")


def mail_box(key: str, subject: str, attachments: list) -> None:
    """يظهر فقط إذا فعّلت الإدارة البريد. البريد لا يُحفظ، وثلاث رسائل كحد أقصى لكل جلسة."""
    options = mailer.settings(secret)
    if not options:
        return
    with st.form(f"mail_{key}", border=False):
        left, right = st.columns([3, 1], vertical_alignment="bottom")
        to = left.text_input("أو أرسلها إلى بريدك (لا نحفظه)", placeholder="name@example.com", max_chars=200)
        if right.form_submit_button("أرسل", icon=":material/mail:", width="stretch"):
            if st.session_state.get("mails", 0) >= 3:
                st.error("أرسلت 3 رسائل في هذه الجلسة. نزّل الملف بدلًا من ذلك.")
                return
            try:
                mailer.send(options, to, subject, "مرحبًا،\n\nطلبت هذا الملف من منصة نواة. افتح المرفق في المتصفح أو اطبعه.\n"
                            "إن لم تطلبه فتجاهل الرسالة.", attachments)
                st.session_state["mails"] = st.session_state.get("mails", 0) + 1
                st.success("أُرسلت. راجع البريد غير المرغوب إن لم تجدها.")
            except mailer.MailError as error:
                st.error(str(error))


def secret(name: str) -> str:
    try:
        value = st.secrets.get(name)
    except Exception:  # ملف الأسرار غائب أو تالف
        value = None
    return str(value).strip() if value else os.getenv(name, "").strip()


def feedback_url() -> str:
    """رابط الاستبيان من الأسرار (FEEDBACK_FORM_URL). لا يظهر إلا إذا كان نموذجًا من جوجل أو مايكروسوفت."""
    url = secret("FEEDBACK_FORM_URL")
    return url if url.startswith(("https://forms.gle/", "https://docs.google.com/forms/", "https://forms.office.com/")) else ""


def guide_download(key: str) -> None:
    year = date.today().year + 1
    st.download_button(f"نزّل دليل وظائف المستقبل {year}", guide_html(year), f"nawa_guide_{year}.html", "text/html",
                       icon=":material/menu_book:", key=key)


# ---------- وظائف 2030 ----------
GROUPS = {"up": "تكبر", "shift": "تتغيّر مهامها", "down": "تتراجع", "new": "فرص ناشئة"}


def headline(job: dict) -> tuple | None:
    """(النسبة، أين) لأول توقع منشور، للوظائف التي لها اتجاه واحد."""
    if job["verdict"] not in ("up", "down"):
        return None
    for item in job["evidence"]:
        number = growth(item["text"])
        if number:
            return number[1], "عالميًا" if item["source"] == "wef" else "أمريكا"
    return None


def _job_picked() -> None:
    _pick_job(st.session_state["skyline"].get("pick"))


def _pick_job(key: str) -> None:
    if key in future.JOBS:
        st.session_state.update(future_job=key, future_jump=True)


def future_jobs() -> None:
    chosen = st.session_state.get("future_job")
    chosen = chosen if chosen in future.JOBS else "bigdata"
    skyline = []
    for key, job in future.JOBS.items():  # مصدر واحد وفترة واحدة، لتصح المقارنة بين الأعمدة
        number = next((n for n in (growth(e["text"]) for e in job["evidence"] if e["source"] == "wef") if n), None)
        if number:
            skyline.append((key, job["name"], number[1]))
    skyline.sort(key=lambda item: -item[2])
    with st.container(key="sky"):
        ui.html('<div class="sky"><h1>وظائف 2030: ماذا يكبر، وماذا يتراجع؟</h1><p>اضغط أي وظيفة لتعرف السبب والمصدر وما تتعلمه لها.</p></div>')
        ui.clickable("nawa_skyline", art.horizon(skyline, chosen), "skyline", _job_picked)
        source = future.SOURCES["wef"]
        ui.html(f'<p class="hero-src">النمو المتوقع عالميًا 2025–2030: <a href="{source[2]}" target="_blank" rel="noopener">{source[0]}</a>، استطلاع أكثر من 1,000 صاحب عمل كبير في 55 اقتصادًا. '
                f'الرسم يضم {len(skyline)} وظيفة يقيسها المصدر نفسه، والباقي في القائمة.</p>')
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    names = {"all": f"الكل {len(future.JOBS)}", **GROUPS}
    kind = left.segmented_control("الاتجاه", list(names), default="all", format_func=names.get, key="verdict", label_visibility="collapsed") or "all"
    word = right.text_input("ابحث عن وظيفة", placeholder="ابحث عن وظيفة، مثل: مترجم", key="job_search", label_visibility="collapsed")
    only = left.checkbox("الوظائف الإبداعية فقط", key="only_creative")
    found = future.jobs(None if kind == "all" else kind, True if only else None)
    if word.strip():
        match = future.match_job(word)
        found = {k: j for k, j in found.items() if k == match or word.strip() in j["name"]}
    if not found:
        st.info("لا نملك بعد دليلًا منشورًا عن هذه الوظيفة، فلا نعطيك تخمينًا. جرّب اسمًا آخر أو أزل التصفية.")
    elif chosen not in found:
        chosen = next(iter(found))
    if found:
        listed, panel = st.columns([8, 5], gap="large")
        with listed:
            for verdict, name in GROUPS.items():
                inside = [(k, j) for k, j in found.items() if j["verdict"] == verdict]
                if not inside:
                    continue
                ui.html(f'<h3 class="group {verdict}">{name} <i>{len(inside)}</i></h3>')
                with st.container(key=f"grid_{verdict}"):
                    for key, job in inside:
                        number = headline(job)
                        side = f'<span><b>{signed(number[0])}</b><small>{number[1]}</small></span>' if number else ""
                        with st.container(key=f"tap_j{key}"):
                            ui.html(f'<div class="mini {verdict}{" on" if key == chosen else ""}"><em>{escape(job["name"])}</em>{side}</div>')
                            st.button(f"افتح {job['name']}", key=f"pick_{key}", on_click=_pick_job, args=(key,))
        with panel, st.container(key="job_panel"):
            ui.html(job_card(future.JOBS[chosen]))
    if st.session_state.pop("future_jump", False):  # على الهاتف تظهر اللوحة تحت القائمة، فننتقل إليها
        st.html(f"<script>/* {chosen} */if(innerWidth<900)document.querySelector('.st-key-job_panel')?.scrollIntoView({{behavior:'smooth'}})</script>",
                unsafe_allow_javascript=True)
    st.caption("النسب من مصادر مختلفة وفترات مختلفة، فلا تقارن رقمًا عالميًا برقم أمريكي. المهم هو الاتجاه وعدد الجهات التي تتفق عليه. "
               "الطلب على الوظيفة شيء، وما تقدر عليه الأداة من مهامها شيء آخر تجده في «تأثير الذكاء الاصطناعي».")
    guide_download("future_guide")


# ---------- طريقي ----------
@st.cache_data
def study_frames() -> dict:
    """بيانات الدراسة بعد التنظيف. غياب أي ملف لا يوقف الصفحة."""
    frames = {}
    for name in ("path_courses", "courses_clean", "resources_clean"):
        file = config.RESEARCH_DIR / f"{name}.csv"
        frames[name] = pd.read_csv(file, dtype=str, keep_default_na=False) if file.exists() else None
    return frames


def learning_plan(path: dict, missing: list, frames: dict) -> list:
    linked, plan = frames["path_courses"], []
    for skill in missing:
        search = paths.course_links(skill, path["en"].get(skill, ""))
        courses = []
        if linked is not None:
            rows = linked[(linked["path_id"] == path["id"]) & (linked["skill"] == skill)].head(3)
            courses = list(zip(rows["course_name"], rows["course_url"]))
        plan.append({"skill": skill, "courses": courses, "search": search[-1:] if courses else search})
    return plan


def platform(url: str) -> str:
    return next((n for n in ("Coursera", "edX", "Udacity", "Udemy") if n.lower() in url.lower()), "")


def links_html(step: dict) -> str:
    link = lambda name, url, kind: (f'<a class="{kind}" dir="auto" href="{escape(url)}" target="_blank" rel="noopener">'
                                    f'{escape(name)}</a>')
    label = "ابحث بالعربية" if step["courses"] else None
    return "".join(link(f"{n} · {platform(u)}", u, "course") for n, u in step["courses"]) + \
        "".join(link(label or f"ابحث في {n}" if n != "بالعربية" else "ابحث بالعربية", u, "find") for n, u in step["search"])


def course_search(frames: dict) -> None:
    courses = frames["courses_clean"]
    if courses is None:
        return
    ui.section(f"ابحث في {len(courses):,} دورة من بيانات الدراسة", "search")
    word = st.text_input("اسم الدورة أو المهارة، بالعربية أو الإنجليزية", placeholder="تحليل البيانات أو photography", key="course_word").strip()
    if word:
        found = courses[courses["course_name"].str.contains(word, case=False, regex=False)]
        linked = frames["path_courses"]
        if linked is not None:  # البحث بالعربية يمر على أسماء المهارات المرتبطة بالدورات
            by_skill = linked[linked["skill"].map(normalize_ar).str.contains(normalize_ar(word), regex=False)]
            found = pd.concat([found, by_skill[["course_name", "course_url"]]]).drop_duplicates("course_url")
        if found.empty:
            st.caption("لا توجد دورة بهذا الاسم. جرّب الكلمة بالإنجليزية.")
        else:
            ui.table([f"الدورة ({len(found):,} نتيجة، والمعروض أول 20)"], [
                [f'<a dir="auto" href="{escape(u)}" target="_blank" rel="noopener">{escape(n)}</a>']
                for n, u in zip(found["course_name"].head(20), found["course_url"])])


def my_path() -> None:
    banner("طريقي", "ثلاث إجابات وتخرج بخطة: ماذا تعرف، وماذا ينقصك، ومن أين تتعلمه، وبأي مشروع تبدأ.", "02")
    frames = study_frames()
    known = sorted({s for p in paths.PATHS.values() for s in p["skills"]})
    left, middle, right = st.columns([3, 3, 2])
    owned = left.multiselect("1. ماذا تجيد؟", known, key="owned", accept_new_options=True,
                             placeholder="اختر أو اكتب مهارة")
    creative_first = sorted(paths.PATHS, key=lambda k: not paths.PATHS[k]["family"])
    goal = middle.selectbox("2. أي مجال تحب؟", creative_first, key="goal",
                            format_func=lambda k: paths.PATHS[k]["name"])
    hours = right.number_input("3. كم ساعة في الأسبوع؟", 1, 40, 6, key="weekly")
    if owned:
        near = [(k, m) for k, m in paths.closest(owned) if k != goal]
        if near:
            ui.html('<div class="explain"><span>مسارات أخرى قريبة من مهاراتك: '
                    + "، ".join(f"<b>{escape(paths.PATHS[k]['name'])}</b> ({m}%)" for k, m in near) + "</span></div>")
    path = paths.PATHS[goal]
    result = paths.recommend(path, owned)
    missing, per = result["missing"], 30 / hours  # بافتراض 30 ساعة لكل مهارة
    span = lambda n: (round(n * per) + 1, max(round((n + 1) * per), round(n * per) + 1))
    when = lambda n: "الأسبوع {}".format(span(n)[0]) if span(n)[0] == span(n)[1] else "الأسبوع {}–{}".format(*span(n))
    stops = [(s, "تعرفها", True) for s in result["have"]] + [(s, when(n), False) for n, s in enumerate(missing)]
    months = ui.counted(max(1, round(len(missing) * per / 4.33)), "month")
    lacking = f"، وينقصك {ui.counted(len(missing), 'skill')}" if missing else ""
    start, end = f"{result['match']}% من مهارات المسار", f"بعد {months} تقريبًا" if missing else "ابدأه الآن"
    with st.container(key="road"):
        ui.html(f'<h2>طريقك إلى {escape(path["name"])}</h2>')
        with st.container(key="wide_road"):
            ui.inline("nawa_road", art.road(stops, start, end), "road_art")
        ui.html('<ol class="tall-road">' + "".join(f'<li class="{"known" if known else ""}"><b>{escape(name)}</b><span>{w}</span></li>' for name, w, known in stops)
                + f'<li class="end"><b>مشروعك</b><span>{end}</span></li></ol>'
                f'<p>تملك {start}{lacking}. المستوى: {paths.LEVELS[path["difficulty"]]}. '
                f'التقدير بافتراض 30 ساعة لكل مهارة، و{ui.counted(int(hours), "hour")} في الأسبوع.</p>')
    plan = learning_plan(path, result["missing"], frames)
    left, right = st.columns([3, 2], gap="large")
    with left:
        ui.section("خطوات التعلم بالترتيب", "route")
        linked = frames["path_courses"]
        mine = linked[linked["path_id"] == path["id"]] if linked is not None else ()
        if len(mine):
            st.caption(f"في هذا المسار {len(mine):,} دورة من بيانات الدراسة برابط مباشر. نعرض أول 3 لكل مهارة، والباقي أسفل القائمة.")
        rows = "".join(
            f'<li><b>{escape(p["skill"])}</b><div>{links_html(p)}</div></li>'
            for p in plan) or "<li><b>تملك كل مهارات المسار. ابدأ المشروع الآن.</b></li>"
        extra = f'<li class="last"><b>مشروعك:</b> {escape(path["project"])}</li>' if path["project"] else ""
        ui.html(f'<ol class="steps">{rows}{extra}</ol>')
        if len(mine):
            with st.expander(f"كل دورات المسار ({len(mine):,})"):
                ui.table(["المهارة", "الدورة", "المنصة"], [
                    [escape(r.skill), f'<a dir="auto" href="{escape(r.course_url)}" target="_blank" rel="noopener">{escape(r.course_name)}</a>',
                     platform(r.course_url)] for r in mine.itertuples()])
        books = frames["resources_clean"]
        if books is not None:
            books = books[(books["path_id"] == goal) & (books["status"] == "ok")]["resource"]
            if len(books):
                ui.section("كتب ومراجع اسأل عنها في مكتبة جامعتك", "layers")
                ui.html('<div class="card pad">' + "".join(
                    f'<p dir="auto">{escape(b)} <a href="{escape(research.scholar_link(b[:150], None))}" target="_blank" '
                    'rel="noopener">بحث</a></p>' for b in books) + "</div>")
    with right:
        ui.section("إلى أين يوصلك؟", "radar")
        cards([job_card(future.JOBS[k], full=False) for k in path["jobs"]])
        st.button("شاهد الأدلة كاملة", on_click=go, args=("future",))
    page = plan_html(path, result, plan, int(hours))
    st.download_button("نزّل خطتي للطباعة", page, "my_path.html", "text/html", icon=":material/download:")
    mail_box("plan", "خطتي من نواة", [("my_path.html", page), ("nawa_guide.html", guide_html(date.today().year + 1))])
    if owned:
        import careers  # هنا لتجنب استيراد دائري

        st.button("احفظ مهاراتي في ملفي المهني", on_click=careers.keep_skills, args=(owned,))
    course_search(frames)
    st.caption("الدورات من بيانات الدراسة ومطابقتها بالمهارات آلية مع مراجعة يدوية للمسارات الإبداعية. قد يتغير رابط أو سعر "
               "دورة على المنصة الأصلية.")


def plan_html(path: dict, result: dict, plan: list, hours: int) -> str:
    anchor = lambda n, u: f'<a dir="auto" href="{escape(u)}">{escape(n)}</a>'
    rows = "".join(f"<tr><td>☐</td><td><b>{escape(p['skill'])}</b></td><td>" + "<br>".join(anchor(n, u) for n, u in p["courses"] or p["search"][-1:])
                   + "</td></tr>" for p in plan)
    steps = f"<table><thead><tr><th>تم</th><th>المهارة</th><th>ابدأ بإحدى هذه الدورات</th></tr></thead><tbody>{rows}</tbody></table>" if plan else \
        "<p>تملك كل مهارات المسار. ابدأ المشروع الآن.</p>"
    jobs_html = "".join(f"<h3>{escape(j['name'])}: {future.VERDICTS[j['verdict']][0]}</h3>{evidence_html(j)}"
                        for j in (future.JOBS[k] for k in path["jobs"]))
    months = ui.counted(max(1, round(len(plan) * 30 / hours / 4.33)), "month") if plan else "—"
    body = (f'<div class="facts"><div><b>المسار</b>{escape(path["name"])}</div><div><b>أملك الآن</b>{result["match"]}%</div>'
            f'<div><b>أسبوعيًا</b>{ui.counted(hours, "hour")}</div><div><b>المدة التقريبية</b>{months}</div></div>'
            f"<p><b>مهاراتي الحالية:</b> {escape('، '.join(result['have']) or '—')}</p><h2>خطوات التعلم</h2>{steps}"
            + (f"<h2>مشروعي</h2><p>{escape(path['project'])}</p>" if path["project"] else "") + f"<h2>الوظائف وأدلتها</h2>{jobs_html}")
    return curriculum_gap.html_document("خطتي للتعلم", body, mode="evidence", institution=path["name"])


# ---------- ملف الوظائف ----------
def job_sheet() -> pd.DataFrame | None:
    """للإدارة: يقرأ الملف ويحلله ويعيد صفوفه لتُنشر. لا يُحفظ شيء قبل الضغط على «انشر»."""
    left, right = st.columns([3, 1])
    upload = left.file_uploader("ملف الوظائف", type=["xlsx", "csv"], max_upload_size=config.MAX_UPLOAD_MB, key="sheet")
    right.download_button("نموذج جاهز", sheet_template(), "jobs_template.xlsx",
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", icon=":material/description:")
    right.caption("أي ترتيب أو أسماء أعمدة مقبولة.")
    ui.html(f'<div class="notice">{ui.icon("alert")}<span>لا ترفع بيانات أشخاص. نحجب أرقام الهواتف والبريد التي نتعرف '
            f'عليها، لكن المسؤولية تبدأ من ملفك (قانون 151 لسنة 2020).</span></div>')
    if upload is None:
        st.session_state.pop("sheet_memory", None)
        ui.html('<div class="steps-3"><div><b>1</b>ارفع الملف</div><div><b>2</b>نتعرف على الأعمدة وحدنا</div>'
                '<div><b>3</b>تراجع النتيجة ثم تنشرها للزوار</div></div>')
        return None
    try:
        # القراءة والتحليل مرة واحدة لكل ملف، والنتيجة في جلسة المستخدم وحده (بلا كاش مشترك)
        memory = st.session_state.get("sheet_memory") or {}
        if memory.get("file") != upload.file_id:
            memory = {"file": upload.file_id, "frame": jobs_sheet.read_sheet(upload.name, upload.getvalue())}
        columns = pick_columns(memory["frame"])
        if memory.get("columns") != columns:
            memory |= {"columns": columns, "ads": jobs_sheet.analyze(memory["frame"], columns)}
        st.session_state["sheet_memory"] = memory
        ads = memory["ads"]
    except jobs_sheet.SheetError as error:
        st.error(str(error))
        return None
    show_sheet(ads, bool(columns.get("year")))
    return ads


@st.cache_data
def sheet_template() -> bytes:
    return jobs_sheet.template()


def pick_columns(frame: pd.DataFrame) -> dict:
    guess = jobs_sheet.guess_columns(frame)
    names = {"title": "اسم الوظيفة", "text": "الوصف", "year": "السنة أو التاريخ", "country": "المكان",
             "company": "الشركة", "link": "رابط التقديم"}
    with st.expander("الأعمدة التي تعرفنا عليها (غيّرها لو أخطأنا)", expanded=not (guess["title"] or guess["text"])):
        options = [None, *frame.columns]
        return {role: box.selectbox(name, options, index=options.index(guess[role]), key=f"col_{role}",
                                    format_func=lambda c: "لا يوجد" if c is None else c)
                for box, (role, name) in zip([*st.columns(3), *st.columns(3)], names.items())}


def show_sheet(ads: pd.DataFrame, dated: bool) -> None:
    total, counts = len(ads), jobs_sheet.outlook(ads)
    share = lambda n: f"{n / total:.0%} من الملف"
    ui.kpi_row(
        ui.render_kpi_card("مطلوبة أكثر أو ناشئة", f"{counts['up'] + counts['new']:,}", share(counts["up"] + counts["new"]), "up"),
        ui.render_kpi_card("تتغيّر", f"{counts['shift']:,}", share(counts["shift"]), "warn"),
        ui.render_kpi_card("تتراجع", f"{counts['down']:,}", share(counts["down"]), "down"),
        ui.render_kpi_card("بلا دليل عندنا", f"{counts['']:,}", share(counts[""]), "info", "لا نخمّن فيما لا نملك مصدره"))
    known = ads[ads["job"].notna()]["job"].value_counts()
    if known.empty:
        st.info("لم نتعرف على وظيفة لها دليل في قائمتنا. تأكد من عمود اسم الوظيفة في الأعلى.")
    else:
        ui.section("وظائف ملفك وإلى أين تتجه", "radar")
        ui.table(["الوظيفة", "العدد", "الاتجاه حتى 2030", "قوة الدليل", "أقوى دليل"], [
            [escape(j["name"]), f"{n:,}", ui.pill(f"{future.VERDICTS[j['verdict']][2]} {future.VERDICTS[j['verdict']][0]}",
                                                  future.VERDICTS[j["verdict"]][1]),
             escape(future.confidence(j)[0]), escape(j["evidence"][0]["text"])]
            for j, n in ((future.JOBS[k], n) for k, n in known.items())])
        show_forecast(ads, list(known.index), dated)
    result = ads.assign(الوظيفة=[future.JOBS[k]["name"] if isinstance(k, str) else "" for k in ads["job"]],
                        الاتجاه=[future.VERDICTS[v][0] if v else "بلا دليل" for v in ads["verdict"]])
    result = result.rename(columns={"title": "المسمى", "text": "الوصف", "country": "المكان", "year": "السنة"})
    result = result[["المسمى", "الوصف", "المكان", "السنة", "الوظيفة", "الاتجاه"]].map(safe_cell)
    st.download_button("نزّل النتيجة", result.to_csv(index=False).encode("utf-8-sig"), "jobs_result.csv", "text/csv",
                       icon=":material/download:")


def show_forecast(ads: pd.DataFrame, keys: list, dated: bool) -> None:
    ui.section("توقع من بيانات ملفك للسنوات الخمس القادمة", "route")
    if not dated:
        st.caption(f"أضف عمود السنة أو التاريخ لمدة {jobs_sheet.MIN_YEARS} سنوات متتالية أو أكثر، ونحسب لك توقعًا مع نسبة خطئه.")
        return
    key = st.selectbox("الوظيفة", keys, format_func=lambda k: future.JOBS[k]["name"], key="forecast_job")
    share = jobs_sheet.yearly_share(ads, key)
    try:
        result = jobs_sheet.forecast(share)
    except jobs_sheet.SheetError as error:
        st.caption(str(error))
        return
    st.plotly_chart(ui.forecast_chart(share, result["points"]), width="stretch", config={"displayModeBar": False})
    last_year, (value, low, high) = list(result["points"].items())[-1]
    ui.html(f'<p>في {last_year}: نحو <b>{value:.1f}%</b> من إعلانات ملفك، والمدى المعقول من {low:.1f}% إلى {high:.1f}%.</p>')
    verdict = ("أدق من افتراض أن السنة القادمة مثل الحالية، فيمكن الاستئناس به." if result["beats_baseline"] else
               "ليس أدق من افتراض أن السنة القادمة مثل الحالية، فلا تعتمد عليه في قرار.")
    st.caption(f"اختبرنا الطريقة على سنوات ملفك نفسها ({result['tests']} اختبار): متوسط الخطأ {result['error']:.1f} نقطة مئوية، "
               f"مقابل {result['baseline']:.1f} للافتراض البسيط. هذا التوقع {verdict}")


# ---------- للجامعات ----------
CAMPUS = ["فحص المناهج", "الاشتراكات"]


def for_universities() -> None:
    banner("للجامعات", "افحص توصيف أي مقرر أو برنامج كامل: ما فيه من مهارات، وما أصبح قديمًا، وما تطلبه الوظائف الصاعدة.", "01")
    for tab, section in zip(st.tabs(CAMPUS, key="campus", on_change="rerun"), (university, plans)):
        with tab:
            section()


def university() -> None:
    left, middle, right = st.columns([2, 3, 3])
    institution = left.text_input("اسم المؤسسة", placeholder="مثال: جامعة المنيا", max_chars=120, key="institution")
    broad = middle.selectbox("المجال", list(isced.BROAD)[1:], format_func=isced.BROAD.get, key="uni_broad")
    field = right.selectbox("التخصص", [broad, *isced.detailed_of(broad)], key=f"uni_field_{broad}",
                            format_func=lambda c: "كل تخصصات المجال" if len(c) == 2 else isced.FIELDS[c])
    course = st.text_input("اسم المقرر", COURSE_EXAMPLES[broad][0], key=f"uni_course_{broad}")
    text = st.text_area("توصيف المقرر (هذا مثال، امسحه والصق توصيفك)", COURSE_EXAMPLES[broad][1], height=130,
                        key=f"uni_text_{broad}")
    if not text.strip():
        return
    result = curriculum_gap.analyze(text, field, {}, future.skill_demand_map())
    urgent = [m for m in result["missing"] if m["الأولوية"] != "عادية"]
    ui.kpi_row(
        ui.render_kpi_card("مهارات موجودة", f"{len(result['covered']):,}", f"{result['coverage']:.0f}% تغطية", "up"),
        ui.render_kpi_card("تحتاجها وظائف صاعدة", f"{len(urgent):,}", "ناقصة", "down", "ابدأ بها"),
        ui.render_kpi_card("محتوى قديم", f"{len(result['obsolete']):,}", "يُستبدل", "warn"))
    names = {s["المهارة"] for s in result["covered"]}
    ui.highlight("ما وجدناه في النص (أخضر: مهارة، أحمر: محتوى قديم)", text,
                 [("hit", [k for s in FUTURE_SKILLS if s["name"] in names for k in s["keywords"]]),
                  ("old", [o["المصطلح"] for o in result["obsolete"]])])
    ui.section("ما ينقص المقرر", "file")
    ui.table(["المهارة", "وظائف صاعدة تحتاجها", "الأولوية"], [
        [escape(m["المهارة"]), escape(m["مطلوبة في"]), ui.pill(m["الأولوية"], ui.PRIORITY_TONE[m["الأولوية"]])]
        for m in result["missing"]])
    for old in result["obsolete"]:
        st.markdown(f"- **{old['المصطلح']}**: {old['المقترح']}")
    note = (f"فحص بالكلمات المفتاحية على قائمة من {len(FUTURE_SKILLS)} مهارة أُعدت يدويًا، ويقيس نص التوصيف لا جودة التدريس. "
            "القرار للقسم العلمي.")
    st.caption(note)
    st.download_button("نزّل التقرير للطباعة", curriculum_gap.report_html(result, course, note, "evidence", institution),
                       "curriculum_report.html", "text/html", icon=":material/download:", type="primary")


    subscriber_tools(field)


def subscriber_tools(field: str) -> None:
    ui.section("البرنامج كاملًا (للمؤسسات المشتركة)", "layers")
    sub = store.current(st.session_state.get("subscriber"))
    if not sub or sub["plan"] == "employer":
        ui.html('<div class="card pad lock"><p>ارفع كل مقررات البرنامج في ملف واحد، واعرف المهارات التي لا يغطيها أي مقرر، '
                'والمقررات التي بها محتوى قديم، وتأثير الذكاء الاصطناعي على مهن خريجيك، مع تقرير باسم مؤسستك.</p></div>')
        st.button("اشترك أو أدخل كود الدخول", on_click=go, args=("plans",))
        return
    st.caption(f"مرحبًا {sub['institution']}. اشتراككم سارٍ حتى {sub['expires']}. الملف يُقرأ في جلستك ولا يُحفظ.")
    name = st.text_input("اسم البرنامج", key="program_name", max_chars=150)
    upload = st.file_uploader("ملف المقررات: عمود «اسم المقرر» وعمود «التوصيف»", type=["xlsx", "csv"],
                              max_upload_size=config.MAX_UPLOAD_MB, key="program_file")
    if upload is None:
        return
    try:
        result = program.analyze(jobs_sheet.read_sheet(upload.name, upload.getvalue()), field, future.skill_demand_map())
    except jobs_sheet.SheetError as error:
        st.error(str(error))
        return
    ui.kpi_row(ui.render_kpi_card("تغطية البرنامج", f"{result['coverage']:.0f}%", f"{result['total']} مقررًا", "up"),
               ui.render_kpi_card("مهارات غائبة تمامًا", str(len(result["missing"])), "لا يغطيها أي مقرر", "down"),
               ui.render_kpi_card("مقررات بها محتوى قديم", str(result["old"]), "تحتاج تحديثًا", "warn"))
    ui.table(["مهارة غائبة", "وظائف صاعدة تحتاجها", "الأولوية"], [
        [escape(m["المهارة"]), escape(m["مطلوبة في"]), ui.pill(m["الأولوية"], ui.PRIORITY_TONE[m["الأولوية"]])] for m in result["missing"]])
    ui.section("مستقبل خريجي البرنامج", "radar")
    names = exposure.table()["ar"]
    codes = st.multiselect("في أي مهن يعمل خريجوكم؟", list(names.index), format_func=names.get, max_selections=8, key="grad_jobs",
                           placeholder="اختر حتى 8 مهن")
    outlook = [program.career(c) for c in codes]
    if outlook:
        ui.table(["المهنة", "تأثير الذكاء الاصطناعي", "ما الذي يجب أن يتغير في التدريس؟"], [
            [escape(o["المهنة"]), ui.pill(o["تأثير الذكاء الاصطناعي"], "warn"), escape(o["توصية للتدريس"])] for o in outlook])
        st.caption(exposure.ATTRIBUTION)
    page = program.report_html(result, name, sub["institution"], outlook)
    st.download_button("نزّل تقرير البرنامج", page, "program_report.html", "text/html", type="primary", icon=":material/download:")
    mail_box("program", "تقرير البرنامج من نواة", [("program_report.html", page)])


# ---------- وظائف متاحة ----------
LOCAL, REMOTE, PULSE, SEARCH, EMPLOYER = "وظائف محلية وعربية", "وظائف عن بُعد (عالمي)", "نبض السوق", "بحث مباشر في مواقع التوظيف", "لأصحاب الأعمال: انشر وظيفة"


def board() -> None:
    banner("وظائف متاحة", "وظائف مفتوحة الآن، وكم تملك من مهارات كل وظيفة، وما الذي ينقصك لها.", "07")
    import employers  # هنا لتجنب استيراد دائري
    import openings

    tabs = [(LOCAL, local_jobs), (REMOTE, remote_jobs), (PULSE, openings.pulse_page), *([(SEARCH, live_search)] if search_keys() else []), (EMPLOYER, employers.page)]
    for tab, (name, section) in zip(st.tabs([name for name, _ in tabs], key="board_tab", on_change="rerun"), tabs):
        if tab.open:  # التبويب المغلق لا يطلب شيئًا من الإنترنت
            with tab:
                section()


def ad_card(title: str, meta: list, text: str, link: str, button: str = "التقديم", job: dict | None = None, star: bool = False, tags: list = (), follow: bool = False) -> str:
    """بطاقة إعلان. الاتجاه يظهر إن كان له دليل، وإلا ظهر المجال. النص الإنجليزي من اليسار ليُقرأ سليمًا."""
    field = adskills.field(title)
    word, tone, mark = future.VERDICTS[job["verdict"]] if job else (adskills.FIELDS[field] if field != "other" else "", "", "")
    apply = f'<a class="apply" href="{escape(link)}" target="_blank" rel="noopener{"" if follow else " nofollow"}">{escape(button)}</a>' if link else ""
    latin = lambda s: len(re.findall("[A-Za-z]", s)) > len(re.findall("[\u0600-\u06ff]", s))
    side = lambda s: ' class="en" dir="ltr"' if latin(s) else ' dir="auto"'
    pills = "".join(ui.pill(t) for t in tags if t) + (ui.pill(f"{mark} {word}".strip(), tone) if word else "")
    facts = " · ".join(f"<bdi>{escape(str(m))}</bdi>" for m in meta if m)
    return (f'<div class="job opening {tone}{" star" if star else ""}"><div class="job-head"><b{side(title)}>{escape(title)}</b>{ui.pill("مميز", "warn") if star else ""}</div><small>{facts}</small>'
            + (f'<div class="tags">{pills}</div>' if pills else "") + (f"<p{side(text)}>{escape(text)}</p>" if text else "") + f'<div class="row"><span></span>{apply}</div></div>')


def ago(stamp: float) -> str:
    days = int((time.time() - stamp) // 86400)
    return "اليوم" if days < 1 else "أمس" if days == 1 else f"منذ {days} يومًا" if days > 10 else f"منذ {days} أيام" if days > 2 else "منذ يومين"


def remote_jobs() -> None:
    """وظائف عن بُعد من عدة مصادر. عطل مصدر لا يظهر للزائر، وعطلها كلها يُظهر رسالة واضحة ولا يمس بقية الصفحة."""
    left, middle, right = st.columns([2, 2, 3])
    country = left.selectbox("أعيش في", list(config.COUNTRIES), format_func=config.COUNTRIES.get, key="remote_country")
    topic = middle.selectbox("المجال", list(remote.TOPICS), format_func=lambda k: remote.TOPICS[k][0], key="remote_topic")
    word = right.text_input("ابحث في النتائج (بالإنجليزية)", placeholder="data, designer, Arabic", key="remote_word", max_chars=80).strip().lower()
    with st.spinner("نجلب الوظائف..."):
        found = remote.jobs(country, topic)
    if not found["rows"]:
        ui.html(f'<div class="card pad empty"><h3>{"لا وظائف بهذه الاختيارات الآن" if found["live"] else "مصادر الوظائف العالمية لا ترد الآن"}</h3>'
                f'<p>{"غيّر المجال أو الدولة." if found["live"] else "نعيد المحاولة تلقائيًا خلال دقائق."} ويمكنك التصفح مباشرة على موقع {_home("Himalayas")}.</p></div>')
        st.button("أعد المحاولة", key="remote_again")
        return
    rows = [r for r in found["rows"] if all(w in f"{r['title']} {r['company']} {r['text']}".lower() for w in word.split())]
    when = "" if found["live"] else f" هذه آخر نسخة حفظناها ({ago(found['when'])})، لأن المصادر لا ترد الآن."
    ui.html(f'<p class="sub">{ui.counted(len(rows), "ad") if rows else "لا وظائف"}، أصحابها يقبلون من يعيش في {config.COUNTRIES[country]}.{when}</p>'
            f'<p class="sources">المصادر: {"، ".join(f"{_home(s)} ({n:,})" for s, n in sorted(found["sources"].items(), key=lambda x: -x[1]))}</p>')
    if not rows:
        st.info("لا نتيجة لهذه الكلمة. امسحها لترى كل الوظائف.")
    picked = (country, topic, word)
    if st.session_state.get("remote_view") != picked:
        st.session_state.update(remote_view=picked, remote_shown=30)
    shown = st.session_state["remote_shown"]
    ui.html('<div class="jobs">' + "".join(ad_card(
        r["title"], [r["company"], r["kind"], r["level"]], r["text"], r["link"], f"التقديم على {r['source']}", future.JOBS.get(future.match_job(r["title"]) or ""),
        tags=[f"نُشرت {ago(r['posted'])}" if r["posted"] else "", r["salary"]], follow=True) for r in rows[:shown]) + "</div>")
    if len(rows) > shown:
        st.button(f"اعرض المزيد ({len(rows) - shown:,})", key="remote_more", on_click=lambda: st.session_state.update(remote_shown=shown + 30), width="stretch")
    st.caption("الإعلانات بالإنجليزية لأن أصحابها شركات عالمية. نعرض ما ذكر صاحبه أنه مفتوح للعالم أو لمنطقتك، فراجع شرط المكان في الإعلان نفسه. لا تدفع مالًا مقابل وظيفة.")


def _home(source: str) -> str:
    return f'<a href="{remote.HOMES[source]}" target="_blank" rel="noopener">{escape(source)}</a>'


def search_keys() -> dict:
    """المصادر التي لها مفتاح في الأسرار. وضع المفتاح وحده يُظهر تبويب البحث."""
    return {name: True for name, ready in (("careerjet", bool(secret("CAREERJET_API_KEY"))), ("jooble", any(jooble.resolve_key(c, secret)[0] for c in config.COUNTRIES))) if ready}


def _jooble(words: str, country: str) -> dict:
    """خطة Jooble المجانية 100 طلب يوميًا، فالكلمة نفسها لا تُطلب مرتين. الذاكرة في جلسة الزائر وحده، فلا تُشارك كلمات بحثه."""
    seen = st.session_state.setdefault("jooble_seen", {})
    if (words, country) not in seen:
        seen[words, country] = jooble.search(words, country, *jooble.resolve_key(country, secret), timeout=6)
    return seen[words, country]


def live_search() -> None:
    ready = search_keys()
    with st.form("live_search"):
        left, middle, right = st.columns([3, 2, 1], vertical_alignment="bottom")
        words = left.text_input("المسمى الوظيفي", placeholder="محاسب، مدرس، data analyst", max_chars=100, key="live_words").strip()
        country = middle.selectbox("الدولة", list(config.COUNTRIES), format_func=config.COUNTRIES.get, key="live_country")
        asked = right.form_submit_button("ابحث", type="primary", width="stretch")
    if "careerjet" in ready:
        st.caption("عند الضغط على «ابحث» نرسل كلمة البحث وعنوان IP ونوع متصفحك إلى Careerjet، لأن خدمته تشترط ذلك. لا نحفظ هذه البيانات عندنا.")
    if asked and words:
        if st.session_state.get("live_count", 0) >= 15:
            st.warning("وصلت إلى حد البحث في هذه الجلسة.")
        else:
            st.session_state["live_count"] = st.session_state.get("live_count", 0) + 1
            ads, notes = [], []
            with st.spinner("نبحث..."):
                if "careerjet" in ready:
                    try:
                        head = st.context.headers
                        ads += careerjet.search(words, country, secret("CAREERJET_API_KEY"), careerjet.visitor_ip(st.context.ip_address, head.get("X-Forwarded-For")),
                                                head.get("User-Agent") or "", st.context.url or "")["ads"]
                    except careerjet.CareerjetError as error:
                        notes.append(str(error))
                if jooble.resolve_key(country, secret)[0]:
                    try:
                        ads += [{"title": a["text"].split("،")[0], "company": "", "place": a["country"], "text": a["text"], "link": store.safe_link(a["link"]), "salary": "", "source": "Jooble"}
                                for a in _jooble(words.lower(), country)["ads"]]
                    except jooble.JoobleError as error:
                        notes.append(str(error))
            st.session_state["live"] = {"ads": ads[:60], "notes": notes, "words": words}
    result = st.session_state.get("live")
    if not result:
        return
    if not result["ads"]:
        st.info(" ".join(result["notes"]) or f"لا نتائج لعبارة «{result['words']}». جرّب مسمى أقصر أو بالإنجليزية.")
        return
    ui.html(f'<p class="sub">{ui.counted(len(result["ads"]), "ad")} لعبارة «{escape(result["words"])}».</p><div class="jobs">' + "".join(ad_card(
        a["title"], [a["company"], a["place"], a["salary"], f"المصدر: {a['source']}"], a["text"][:220], a["link"], "افتح الإعلان", future.JOBS.get(future.match_job(a["title"]) or ""))
        for a in result["ads"]) + "</div>")
    st.caption("الإعلانات من مواقعها الأصلية ولا نضمن أصحابها. لا تدفع مالًا مقابل وظيفة.")


def local_jobs() -> None:
    import openings  # هنا لتجنب استيراد دائري

    openings.page()
    items = store.public_jobs()
    if not items:
        return
    title("إعلانات نشرتها جهات على نواة", "تراجعها الإدارة قبل النشر")
    left, middle, right = st.columns([3, 2, 2])
    word = left.text_input("ابحث", placeholder="مثال: مصمم، القاهرة", key="board_word").strip()
    kind = middle.selectbox("النوع", ["الكل", *store.KINDS], key="board_kind")
    trend = right.selectbox("الاتجاه", ["all", "good", "creative"], key="board_trend",
                            format_func={"all": "الكل", "good": "مطلوبة أكثر أو ناشئة", "creative": "وظائف إبداعية"}.get)
    known = lambda i: future.JOBS.get(i["job"] or "")
    found = [i for i in items if (kind == "الكل" or i["kind"] == kind)
             and all(w in f"{i['title']} {i['company']} {i['place']} {i['text']}".lower() for w in word.lower().split())
             and (trend == "all" or (known(i) and (known(i)["creative"] if trend == "creative" else known(i)["verdict"] in ("up", "new"))))]
    st.caption(f"عدد الإعلانات: {len(found):,}" + ("، والمعروض أول 60" if len(found) > 60 else ""))
    out = "".join(ad_card(i["title"], [i["company"], i["place"], i["kind"], i["source"] and f"المصدر: {i['source']}"], i["text"][:220] + ("…" if len(i["text"]) > 220 else ""),
                          i["link"], job=known(i), star=bool(i["featured"])) for i in found[:60])
    ui.html(f'<div class="jobs">{out}</div>')
    st.caption("لا تدفع مالًا مقابل وظيفة، ولا ترسل صورة بطاقتك قبل التأكد من الجهة. نواة تعرض الإعلان ولا تضمن صاحبه.")


# ---------- الاشتراكات ----------
def plans() -> None:
    title("الاشتراكات", "المعلومات الأساسية مجانية للطلاب دائمًا. الاشتراك للمؤسسات.")
    ui.html(f'<div class="free">{ui.picture(art.plan("student"), "")}<div><h3>الطلاب وأولياء الأمور</h3><p>المهن والتخصصات، وبعد الثانوية، ووظائف 2030، '
            'ومسار التعلم، والدليل السنوي، وإعلانات الوظائف عند نشرها.</p></div><b>مجاني دائمًا</b></div><div class="plans">'
            + "".join(f'<div class="{key}">{ui.picture(art.plan(key), "")}<h3>{escape(name)}</h3><p>{escape(text)}.</p></div>' for key, (name, text) in store.PLANS.items())
            + '</div><p class="sub">قيمة الاشتراك حسب حجم المؤسسة.</p>')
    left, right = st.columns(2, gap="large")
    with left:
        ui.section("عندي كود دخول", "layers")
        sub = store.current(st.session_state.get("subscriber"))
        if sub:
            st.success(f"اشتراك {sub['institution']} سارٍ حتى {sub['expires']}.")
            if sub["plan"] != "employer":
                st.button("افتح أدوات المؤسسة", on_click=go, args=("university",), type="primary")
            if st.button("خروج"):
                st.session_state.pop("subscriber", None)
                st.rerun()
        else:
            code_form()
    with right:
        ui.section("اطلب اشتراكًا", "file")
        request_form()


def code_form() -> None:
    with st.form("code", clear_on_submit=True):
        code = st.text_input("كود المؤسسة", type="password", max_chars=64)
        if st.form_submit_button("دخول"):
            tries = st.session_state.get("code_tries", 0) + 1
            st.session_state["code_tries"] = tries
            sub = store.check_code(code) if tries <= 10 else None
            if sub:
                st.session_state.update(subscriber=sub["id"], code_tries=0)
                st.rerun()
            st.error("الكود غير صحيح أو انتهى اشتراكه.")


def request_form() -> None:
    if st.session_state.get("requested", 0) >= 3:
        st.info("وصلت طلباتك. سنتواصل معك.")
        return
    with st.form("request", clear_on_submit=True):
        name, institution = st.text_input("الاسم", max_chars=120), st.text_input("المؤسسة", max_chars=150)
        email = st.text_input("البريد الإلكتروني", max_chars=200)
        plan = st.selectbox("نوع المؤسسة", list(store.PLANS), format_func=lambda k: store.PLANS[k][0])
        note = st.text_area("ماذا تحتاجون؟ (اختياري)", max_chars=1000)
        agree = st.checkbox("أوافق على حفظ هذه البيانات للتواصل بشأن الاشتراك فقط، ويمكنني طلب حذفها.")
        if st.form_submit_button("أرسل الطلب", type="primary"):
            if not (name.strip() and institution.strip() and mailer.valid(email)):
                st.error("اكتب الاسم والمؤسسة وبريدًا صحيحًا.")
            elif not agree:
                st.error("نحتاج موافقتك لحفظ البيانات.")
            elif store.add_request(name, institution, email, plan, note):
                st.session_state["requested"] = st.session_state.get("requested", 0) + 1
                st.success("وصل طلبك. سنتواصل معك.")
            else:
                st.error("تعذر استقبال الطلب الآن.")


# ---------- المصادر ----------
def evidence() -> None:
    banner("المصادر", "من أين تأتي كل كلمة على هذه المنصة.", "05")
    courses = study_frames()["courses_clean"]
    ui.section("البحث الذي بدأت منه نواة", "file")
    ui.html(f'<div class="card pad"><h3>{escape(STUDY["title"])}</h3><p>{escape(STUDY["cite"])}</p>'
            '<div class="stats">' + stat(str(len(paths.PATHS)), "مسارًا مهنيًا") + (stat(f"{len(courses):,}", "دورة برابط مباشر بعد حذف المكرر") if courses is not None else "") + stat("156", "طالبًا من 20 كلية")
            + stat("87%", "وجدوا التوصيات متوافقة مع مهاراتهم") + "</div>"
            f'<p><a href="{STUDY["app"]}" target="_blank" rel="noopener">جرّب النسخة الأولى</a> · '
            f'<a href="{STUDY["data"]}" target="_blank" rel="noopener">بيانات الدراسة</a></p>'
            '<p><small>النتائج رأي من جربوا النسخة الأولى في جامعة واحدة، بعينة قصدية. ولم تُختبر النسخة الحالية ميدانيًا بعد.</small></p></div>')
    ui.section("كيف نحكم على وظيفة؟", "radar")
    ui.table(["نقول", "عندما"], [
        [ui.pill("دليل قوي", "up"), "تتفق جهتان مستقلتان أو أكثر على الاتجاه نفسه."],
        [ui.pill("دليل متوسط", "info"), "تقول ذلك جهة واحدة موثوقة."],
        [ui.pill("الأدلة مختلفة", "warn"), "تختلف المصادر، فنعرض الرأيين."],
        [ui.pill("دليل أولي"), "يوجد نمو في السوق كله، ولا يوجد توقع منشور للوظيفة نفسها."]])
    ui.html('<div class="explain"><span><b>حدود الأدلة:</b> أغلب التوقعات التي نبني عليها الأحكام عالمية أو أمريكية. '
            'المؤشر المحلي لمصر يظهر داخل صفحة المهنة ولا يغيّر الحكم، وقد يختلف عنه.</span></div>' + outlook_link())
    ui.section("من أين تأتي بيانات المهن؟", "search")
    ui.table(["المصدر", "ماذا نأخذ منه", "حدوده"], [
        [f'<a href="{escape(atlas.SOURCES[k][1])}" target="_blank" rel="noopener">{escape(atlas.SOURCES[k][0])}</a>', what, limit] for k, what, limit in (
            ("esco", "المهن ومهاراتها وأسماؤها العربية (الإصدار 1.2.1)", "أوروبي، ولا يقيس الطلب. صوّبنا بعض ترجماته واخترنا المعروض."),
            ("onet", "البرامج المطلوبة في كل مهنة", "أمريكي، ويُربط بالمهن بجدول رسمي تقريبي."),
            ("us", "عدد العاملين واتجاه الوظائف 2025–2035 لنحو 100 مهنة، وهو حجم الدوائر ولونها في الرئيسية", "أمريكي. طابقنا أسماء المهن يدويًا، والمهنة بلا مطابقة لا نعطيها رقمًا."),
            ("eu", "مؤشر التوسع في الوظائف حتى 2035، من 1 إلى 4", "لمجموعات مهنية واسعة، ومبني على توقعات 2023."),
            ("egypt", "مؤشر محلي داخل صفحة المهنة: الطلب حتى 2030 والأجر", "التوقع من بيانات 2020–2023، ولا يرصد المهن المستحدثة. الأجور لعام 2023."))])
    ui.html(f'<p class="source">{escape(atlas.NOTICE)}</p>')
    ui.section("كل المصادر", "layers")
    ui.table(["الجهة", "المصدر", "النطاق"], [
        [escape(p), f'<a href="{escape(u)}" target="_blank" rel="noopener">{escape(t)}</a>', escape(s)]
        for p, t, u, s in [*{**future.SOURCES, **{k: v for k, v in horizon.SOURCES.items() if k != "eces1"}}.values(), *creative.SOURCES.values()]])
    ui.section("أبحاث علمية حسب الوظيفة", "search")
    key = st.selectbox("الوظيفة", list(future.JOBS), format_func=lambda k: future.JOBS[k]["name"], key="paper_job")
    papers = research.load_papers().get(key, [])
    if papers:
        ui.table(["البحث", "السنة", "مرات الاستشهاد"], [
            [f'<a href="{escape(p["url"])}" target="_blank" rel="noopener">{escape(p["title"])}</a>', str(p["year"]),
             f'{p["cited"]:,}'] for p in papers])
    ui.html(f'<a class="more" href="{escape(research.scholar_link(future.JOBS[key]["query"]))}" target="_blank" rel="noopener">'
            'أحدث الأبحاث عن هذه الوظيفة في Google Scholar</a>')
