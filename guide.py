"""دليل المهن: بحث، ثم صفحة لكل مهنة توضح ما تعرفه وما ينقصك وما يقوله السوق."""
from html import escape

import streamlit as st

import ui
from engine import atlas, exposure, future, paths

FIRST = ("software developer", "accountant", "nurse responsible for general care", "architect", "librarian", "bank teller", "data entry clerk")
SHOWN = 10  # مهارات الخط: ما يكفي للقراءة على الهاتف


def open_job(job_id: str) -> None:
    st.session_state.update(page="guide", job=job_id)


def close_job() -> None:
    st.session_state.pop("job", None)


# ---------- البحث والفهرس ----------
def world(job: dict) -> str:
    key = atlas.WORLD.get(job["en"])
    if not key:
        return '<span class="no">لا دليل بعد</span>'
    word, tone, mark = future.VERDICTS[future.JOBS[key]["verdict"]]
    return f'<span class="say {tone}">{mark} {escape(word)}</span>'


def in_egypt(job: dict) -> str:
    data = atlas.egypt(job)
    if not data or not data["forecast"]:
        return '<span class="no">لا توقع منشور</span>'
    word, tone = atlas.FORECAST[data["forecast"]]
    return f'<span class="say {tone}">{ {"up": "▲", "slow": "△", "down": "▼"}[tone] } {word}</span>'


def index(found: list, key: str) -> None:
    """كل مهنة في سطر واحد، كفهرس الكتاب."""
    with st.container(key=f"index_{key}", gap=None):
        head, rest = st.columns([2, 3])
        with head:
            ui.html('<div class="index-head">المهنة</div>')
        with rest:
            ui.html('<div class="index-row index-head"><span>العالم</span><span>مصر حتى 2030</span><span>متوسط الأجر الشهري 2023</span></div>')
        for job in found:
            data = atlas.egypt(job)
            wage = f'{data["wage"]:,} ج' if data and data["wage"] else '<span class="no">غير متاح</span>'
            name, rest = st.columns([2, 3], vertical_alignment="center")
            name.button(job["ar"], key=f"go_{key}_{job['id']}", on_click=open_job, args=(job["id"],), type="tertiary")
            with rest:
                ui.html(f'<div class="index-row"><span data-l="العالم">{world(job)}</span><span data-l="مصر 2030">{in_egypt(job)}</span>'
                        f'<span data-l="الأجر 2023">{wage}</span></div>')


def ask(key: str) -> None:
    """خانة السؤال ونتائجها. بلا كتابة تظهر أمثلة من الدليل."""
    text = st.text_input("اكتب مهنة بالعربية أو الإنجليزية", key=f"ask_{key}", placeholder="محاسب، ممرض، مهندس مدني، data analyst")
    if not text.strip():
        index([atlas.by_english(n) for n in FIRST], key)
        return
    found = atlas.search(text)
    if found:
        index(found, key)
    else:
        st.info(f"لم نجد «{text.strip()}» في الدليل. جرّب اسم المهنة بدل اسم المجال، مثل «محاسب» بدل «تجارة»، أو اكتبها بالإنجليزية.")


# ---------- صفحة المهنة ----------
def line(job: dict, known: int, total: int) -> str:
    """بصمة نواة: خط واحد من الطالب إلى المهنة، وكل علامة عليه مهارة."""
    ticks = "".join(f'<i class="{"on" if n < known else ""}"></i>' for n in range(total))
    left = total - known
    say = "علّم على ما تعرفه، ويتحرك الخط نحو المهنة." if not known else \
        f"تعرف {known} من {total}، وينقصك {left}." if left else "تعرف المهارات الأساسية كلها. ابدأ بمشروع يثبت ذلك."
    return (f'<div class="line" role="img" aria-label="تعرف {known} من {total} مهارات"><b>أنت</b><div class="track">{ticks}</div>'
            f'<b>{escape(job["ar"])}</b></div><p class="line-say">{say}</p>')


def fact(label: str, value: str, note: str = "") -> str:
    return f'<div><dt>{label}</dt><dd>{value}{f"<small>{note}</small>" if note else ""}</dd></div>'


def facts(job: dict) -> str:
    link = lambda key: f'<a href="{atlas.SOURCES[key][1]}" target="_blank" rel="noopener">{escape(atlas.SOURCES[key][0])}</a>'
    data, rows = atlas.egypt(job), ""
    if data:
        group = f'لمجموعة «{escape(data["group"])}». '
        rows += fact("الطلب في مصر", in_egypt(job), (f'{escape(data["change"])}. توقع مبني على بيانات 2020–2023. ' if data["forecast"] else
                     "لم تنشر المنصة توقعًا لهذه المجموعة. ") + group + link("egypt"))
        if data["wage"]:
            rows += fact("متوسط الأجر الشهري", f'{data["wage"]:,} جنيه', "بيانات 2023، والأجور تغيّرت بعدها. " + link("egypt"))
        if data["education"]:
            rows += fact("التعليم المطلوب", escape(data["education"]), "في 85% على الأقل من الوظائف")
    key = atlas.WORLD.get(job["en"])
    if key:
        proof = future.JOBS[key]["evidence"][0]
        publisher, _, url, scope = future.SOURCES[proof["source"]]
        rows += fact("الطلب في العالم", world(job), f'{escape(proof["text"])} <a href="{escape(url)}" target="_blank" rel="noopener">{escape(publisher)}</a> ({escape(scope)})')
    else:
        rows += fact("الطلب في العالم", world(job), "لا نعطي حكمًا بلا دليل منشور عن هذه المهنة بعينها.")
    if int(job["isco"]) in exposure.table().index:
        near = exposure.get(int(job["isco"]))
        word, why, *_ = exposure.LEVELS[near["level"]]
        rows += fact("تأثير الذكاء الاصطناعي", word, f'{why} لمجموعة «{escape(near["ar"])}». <a href="{exposure.SOURCE[2]}" target="_blank" rel="noopener">{exposure.SOURCE[0]}</a>')
    if job["tools"]:
        rows += fact("برامج تُطلب فيها", "، ".join(ui.ltr(t) for t in job["tools"]), "في إعلانات السوق الأمريكية. " + link("onet"))
    return f'<dl class="facts">{rows}</dl>'


def remember(job_id: str, shown: list) -> None:
    """ما يعرفه الطالب يبقى معه عند فتح مهنة أخرى."""
    known = st.session_state.setdefault("knows", set())
    known.difference_update(shown)
    known.update(st.session_state[f"line_{job_id}"])


def job_page(job: dict) -> None:
    st.button("كل المهن", key="all_jobs", on_click=close_job, type="tertiary", icon=":material/arrow_forward:")
    ui.html(f'<header class="job-title"><h1>{escape(job["ar"])}</h1>{ui.ltr(job["en"])}<p>{escape(job["what"])}</p></header>')
    shown = atlas.must(job, SHOWN)
    ids = [int(s["id"]) for s in shown]
    names = {int(s["id"]): s["ar"] for s in shown}
    knows = st.session_state.setdefault("knows", set())
    main, side = st.columns([5, 3], gap="large")
    with main:
        if ids:
            spot = st.container()
            key = f"line_{job['id']}"
            if key not in st.session_state:
                st.session_state[key] = [i for i in ids if i in knows]
            picked = st.pills("ما الذي تعرفه من مهاراتها الأساسية؟", ids, selection_mode="multi", key=key, format_func=names.get,
                              on_change=remember, args=(job["id"], ids))
            with spot:
                ui.html(line(job, len(picked), len(ids)))
            missing = [s for s in shown if int(s["id"]) not in picked]
            if missing:
                rows = ""
                for s in missing[:3]:
                    links = "، ".join(f'<a href="{escape(u)}" target="_blank" rel="noopener">{escape(n)}</a>' for n, u in paths.course_links(s["ar"], s["en"]))
                    rows += f'<li><b>{escape(s["ar"])}</b> {ui.ltr(s["en"])}<small>ابحث عن دورة في: {links}</small></li>'
                ui.html(f'<h2>ابدأ بهذه الثلاث</h2><ol class="next">{rows}</ol>' if len(missing) > 2 else f'<h2>بقي عليك</h2><ol class="next">{rows}</ol>')
            rest = atlas.must(job)[SHOWN:]
            if rest:
                with st.expander(f"بقية المهارات الأساسية ({len(rest)})"):
                    ui.html('<ul class="plain">' + "".join(f'<li>{escape(s["ar"])} {ui.ltr(s["en"])}</li>' for s in rest) + "</ul>")
        close = atlas.near(job)
        if close:
            ui.html("<h2>مهن تستخدم المهارات نفسها</h2>")
            with st.container(key="near", gap=None):
                for other, count in close:
                    st.button(f"{other['ar']} :gray[({count} مهارة مشتركة)]", key=f"near_{other['id']}", on_click=open_job, args=(other["id"],), type="tertiary")
    with side:
        ui.html(facts(job))
    ui.html(f'<p class="source">{escape(atlas.NOTICE)}</p>')


def render() -> None:
    job = atlas.jobs().get(st.session_state.get("job") or st.query_params.get("job", ""))
    if job:
        job_page(job)
        return
    ui.html('<div class="page-title"><h2>دليل المهن</h2><p>'
            f'{len(atlas.jobs()):,} مهنة في كل التخصصات: مهاراتها وبرامجها، والطلب والأجر في مصر حين تتوفر بيانات.</p></div>')
    ask("guide")
    ui.html(f'<p class="source">{escape(atlas.NOTICE)}</p>')
