"""المهن: الرئيسية، والبحث، وصفحة المجال، وصفحة المهنة."""
from html import escape

import streamlit as st

import ui
from engine import art, atlas, exposure, future, paths, store

SHOWN = 10  # نقاط الحلقة
PER_PAGE = 30

# دوائر قابلة للضغط: رسم SVG من data/atlas/bubbles.json، والضغط يفتح صفحة المهنة
_BUBBLES = """
export default function ({ parentElement, data, setTriggerValue }) {
  const box = parentElement.querySelector('.cloud');
  if (box.innerHTML !== data.svg) box.innerHTML = data.svg;
  const open = e => { const g = e.target.closest('[data-id]'); if (g) setTriggerValue('job', g.dataset.id); };
  box.onclick = open;
  box.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(e); } };
}
"""
_BUBBLES_CSS = """
.cloud { direction:ltr; } svg { width:100%; height:auto; display:block; overflow:visible; }
text { font-family:Cairo, 'Segoe UI', Tahoma, sans-serif; font-weight:700; fill:#06302F; text-anchor:middle; pointer-events:none; direction:rtl; }
g { cursor:pointer; outline:none; } circle { transition:filter .15s; }
g:hover circle, g:focus-visible circle { filter:brightness(1.1); stroke:#fff; stroke-width:4; }
"""


def go(page: str, **state) -> None:
    import views  # هنا لتجنب استيراد دائري

    views.go(page, **state)


def open_job(job_id: str) -> None:
    for key in ("field", "group"):
        st.session_state.pop(key, None)
    go("guide", job=job_id)


def open_field(code: str) -> None:
    for key in ("job", "group"):
        st.session_state.pop(key, None)
    go("guide", field=code, more=1)


def open_group(isco: str) -> None:
    for key in ("job", "field"):
        st.session_state.pop(key, None)
    go("guide", group=isco)


def open_guide() -> None:
    for key in ("job", "field", "group"):
        st.session_state.pop(key, None)
    go("guide")


def _picked() -> None:
    chosen = st.session_state["cloud"].get("job")
    if chosen in atlas.jobs():
        open_job(chosen)
    elif chosen and atlas.group(chosen):  # مجموعة واسعة في ملف الوزارة بلا مهنة واحدة مطابقة
        open_group(chosen)


def _asked(key: str) -> None:
    """البحث من الرئيسية يفتح النتائج في صفحة المهن."""
    text = st.session_state[key].strip()
    if text:
        open_guide()
        st.session_state["ask_guide"] = text


# ---------- قطع مشتركة ----------
def dot(tone: str) -> str:
    return f'<i class="dot-{tone}"></i>'


def in_egypt(job: dict) -> str:
    data = atlas.egypt(job)
    if not data or not data["forecast"]:
        return f'{dot("none")}لا توقع منشور'
    word, tone = atlas.FORECAST[data["forecast"]]
    return f"{dot(tone)}{word}"


def tile(job: dict, key: str) -> None:
    """بطاقة مهنة كلها زر واحد."""
    data = atlas.egypt(job)
    wage = f'{data["wage"]:,} جنيه' if data and data["wage"] else ""
    with st.container(key=f"tap_{key}_{job['id']}"):
        ui.html(f'<div class="tile"><b>{escape(job["ar"])}</b><span>{in_egypt(job)}</span><small>{wage or "&nbsp;"}</small></div>')
        st.button(f"افتح {job['ar']}", key=f"go_{key}_{job['id']}", on_click=open_job, args=(job["id"],))


def tiles(found: list, key: str) -> None:
    for start in range(0, len(found), 3):
        for column, job in zip(st.columns(3), found[start:start + 3]):
            with column:
                tile(job, key)


# ---------- الرئيسية ----------
def home() -> None:
    with st.container(key="hero"):
        words, cloud = st.columns([10, 13], gap="large", vertical_alignment="center")
        with words:
            ui.html('<div class="hero"><h1>إلى أين تتجه المهن في مصر حتى 2030؟</h1>'
                    f'<p>{art.count()} مهنة جامعية من بيانات وزارة التخطيط. تكبر الدائرة كلما زاد العاملون فيها، ولونها اتجاه الطلب عليها. اضغط أي دائرة.</p></div>')
            with st.container(key="ask_home_box"):
                st.text_input("ابحث عن مهنتك", key="ask_home", placeholder="ابحث عن مهنتك بالعربية أو الإنجليزية", label_visibility="collapsed",
                              on_change=_asked, args=("ask_home",))
                st.button("اعرض المهنة", key="ask_go", on_click=_asked, args=("ask_home",))
            ui.html(f'<div class="legend"><span>{dot("up")}تنمو فوق المتوسط</span><span>{dot("slow")}تنمو ببطء</span><span>{dot("down")}تتراجع</span></div>'
                    f'<p class="hero-src">المصدر: <a href="{atlas.SOURCES["egypt"][1]}" target="_blank" rel="noopener">آفاق المهن والتوظيف، وزارة التخطيط</a>. '
                    'كل مهنة جامعية لها توقع في ملف الوزارة ظاهرة هنا، والتوقع من بيانات 2020–2023.</p>')
        with cloud:
            st.components.v2.component("nawa_bubbles", html='<div class="cloud"></div>', css=_BUBBLES_CSS, js=_BUBBLES)(
                key="cloud", data={"svg": art.bubbles()}, on_job_change=_picked)
    ads = store.public_jobs()[:3]
    if ads:
        with st.container(key="ads"):
            head, more = st.columns([4, 1], vertical_alignment="center")
            with head:
                ui.html(f'<h2>وظائف متاحة الآن</h2><p class="sub">بجانب كل إعلان: إلى أين تتجه هذه الوظيفة.</p>')
            more.button("كل الوظائف", key="ads_more", on_click=go, args=("board",), type="primary", width="stretch")
            ui.html('<div class="ads">' + "".join(
                f'<div><b>{escape(i["title"])}</b><span>{escape("، ".join(x for x in (i["company"], i["place"]) if x))}</span></div>' for i in ads) + "</div>")
    fields()
    teaser()
    with st.container(key="uni"):
        words, paper = st.columns([6, 5], gap="large", vertical_alignment="center")
        with words:
            ui.html('<h2>للجامعات: افحص توصيف المقرر، واعرف أين يقف من السوق</h2><ul class="ticks"><li>المهارات التي يقدمها المقرر</li>'
                    '<li>المهارات التي تطلبها الوظائف الصاعدة وليست فيه</li><li>المهن التي يخدمها، والطلب عليها</li></ul>')
            st.button("افحص توصيفًا", key="door_university", on_click=go, args=("university",), type="primary")
        with paper:
            weeks = ((5, "NoSQL", "#CFEBE4", 46), (6, "تصميم المخططات ERD", "#CFE3FB", 72), (8, "PostgreSQL", "#CFEBE4", 56), (12, "البيانات الضخمة", "#E5DBFA", 64),
                     (13, "ذكاء الأعمال", "#FFE3B8", 54))
            ui.html('<div class="paper"><h3>نظم إدارة قواعد البيانات</h3>' + "".join(
                f'<div><span>الأسبوع {n}</span><i style="background:{color};width:{width}%">{name}</i></div>' for n, name, color, width in weeks)
                + "<p>مثال توضيحي لمهارات مقرر موزعة على أسابيعه</p></div>")
    ui.html('<div class="figures"><p>بدأت نواة ببحث منشور، وجرّبها الطلاب قبل أن تكبر</p><div><b>156</b>طالبًا جربوا النسخة الأولى</div>'
            '<div><b>20</b>كلية في جامعة المنيا</div><div><b>91.7%</b>قيّموها «ممتاز» أو «ممتاز جدًا»</div></div>')


def fields() -> None:
    ui.html(f'<h2 class="lead">ابدأ من المجال الذي تحبه</h2><p class="sub">{len(atlas.jobs()):,} مهنة بمهاراتها وبرامجها، في عشرة مجالات.</p>')
    with st.container(key="fields"):
        for code, (name, title, back, colors) in art.FIELDS.items():
            with st.container(key=f"tap_f{code}"):
                ui.html(f'<div class="field" style="background:{back};color:{colors[0]}"><b>{title}</b><span>{len(atlas.by_field()[code])} مهنة</span>'
                        f'{ui.picture(art.field(code), "art")}</div>')
                st.button(f"افتح مجال {title}", key=f"field_{code}", on_click=open_field, args=(code,))


def teaser() -> None:
    job = atlas.by_english("accountant")
    with st.container(key="teaser"):
        words, side = st.columns([3, 2], gap="large", vertical_alignment="center")
        with words:
            chips = "".join(f'<span class="{"y" if n < 4 else ""}">{escape(s["ar"])}</span>' for n, s in enumerate(atlas.must(job, 8)))
            ui.html(f'<h2>كم تبعد عن أن تصبح محاسبًا؟</h2><p>علّم على ما تعرفه، وتكتمل الدائرة حول مهنتك. هذا مثال، وجرّبه على أي مهنة.</p><div class="skills">{chips}</div>')
            st.button("جرّبه الآن", key="try_ring", on_click=open_job, args=(job["id"],))
        with side:
            ui.html(ring(job, 4, SHOWN))


# ---------- البحث والمجالات ----------
def index() -> None:
    import views

    code = st.session_state.get("field")
    if code in art.FIELDS:
        _, title, back, _ = art.FIELDS[code]
        found = atlas.by_field()[code]
        views.banner(title, f"{len(found)} مهنة. ابدأ بالمهن الشائعة، ثم تصفّح الباقي.", code)
        st.button("كل المجالات", key="all_fields", on_click=open_guide, type="tertiary", icon=":material/arrow_forward:")
        shown = PER_PAGE * st.session_state.get("more", 1)
        tiles(found[:shown], "field")
        if len(found) > shown:
            st.button(f"اعرض المزيد ({len(found) - shown})", key="show_more", on_click=lambda: st.session_state.update(more=st.session_state.get("more", 1) + 1))
        return
    found = atlas.group(st.session_state.get("group") or "")
    if found:
        word, tone = atlas.FORECAST[found["forecast"]]
        views.banner(found["name"], f"مجموعة مهنية في ملف وزارة التخطيط، يعمل بها {int(found['workers']):,} شخص في المتوسط.", "04")
        st.button("كل المهن", key="all_fields", on_click=open_guide, type="tertiary", icon=":material/arrow_forward:")
        link = f'<a href="{atlas.SOURCES["egypt"][1]}" target="_blank" rel="noopener">{escape(atlas.SOURCES["egypt"][0])}</a>'
        wage = fact("متوسط الأجر الشهري", f"{int(found['wage']):,} جنيه", "بيانات 2023، والأجور تغيّرت بعدها. " + link, "#FFE3B8") if found["wage"] else ""
        ui.html(f'<div class="facts">{fact("الطلب في مصر حتى 2030", dot(tone) + word, escape(found["change"]) + ". توقع من بيانات 2020–2023. " + link, "#CFEBE4")}{wage}</div>')
        if found["jobs"]:
            ui.html(f'<h2 class="lead">مهن هذه المجموعة</h2><p class="sub">التوقع للمجموعة كلها، وليس لكل مهنة وحدها.</p>')
            tiles(found["jobs"][:PER_PAGE], "group")
        else:
            st.info("لا توجد في تصنيف ESCO مهن تحمل كود هذه المجموعة، فنعرض رقم الوزارة وحده.")
        return
    views.banner("المهن", "ابحث عن أي مهنة، أو تصفّح مجالًا، وشاهد مهاراتها وبرامجها والطلب عليها في مصر.", "04")
    text = st.text_input("ابحث عن مهنة", key="ask_guide", placeholder="محاسب، ممرض، مهندس مدني، data analyst")
    if text.strip():
        found = atlas.search(text, 12)
        if found:
            tiles(found, "ask")
        else:
            st.info(f"لم نجد «{text.strip()}» في المهن. جرّب اسم المهنة بدل اسم المجال، مثل «محاسب» بدل «تجارة»، أو اكتبها بالإنجليزية.")
    fields()


# ---------- صفحة المهنة ----------
def ring(job: dict, known: int, total: int) -> str:
    """بصمة نواة: المهارات تدور حول المهنة، والدائرة تكتمل بما تعرفه."""
    size = "long" if len(job["ar"]) > 12 else ""
    return (f'<div class="ring" role="img" aria-label="تعرف {known} من {total} مهارات">{ui.picture(art.ring(total, known), "")}'
            f'<div class="{size}"><b>{escape(job["ar"])}</b><span>{known} من {total} مهارات</span></div></div>')


def fact(label: str, value: str, note: str, color: str) -> str:
    return f'<div style="background:{color}"><span>{label}</span><b>{value}</b><small>{note}</small></div>'


def facts(job: dict) -> str:
    link = lambda key: f'<a href="{atlas.SOURCES[key][1]}" target="_blank" rel="noopener">{escape(atlas.SOURCES[key][0])}</a>'
    data, out = atlas.egypt(job), ""
    if data:
        group = f'لمجموعة «{escape(data["group"])}». '
        note = f'{escape(data["change"])}. توقع من بيانات 2020–2023، ' if data["forecast"] else "لم تنشر المنصة توقعًا لهذه المجموعة. "
        out += fact("الطلب في مصر حتى 2030", in_egypt(job), note + group + link("egypt"), "#CFEBE4")
        if data["wage"]:
            out += fact("متوسط الأجر الشهري", f'{data["wage"]:,} جنيه', "بيانات 2023، والأجور تغيّرت بعدها. " + link("egypt"), "#FFE3B8")
    key = atlas.WORLD.get(job["en"])
    if key:
        proof, verdict = future.JOBS[key]["evidence"][0], future.VERDICTS[future.JOBS[key]["verdict"]]
        publisher, _, url, scope = future.SOURCES[proof["source"]]
        out += fact("الطلب في العالم", dot({"up": "up", "down": "down"}.get(verdict[1], "slow")) + escape(verdict[0]),
                    f'{escape(proof["text"])} <a href="{escape(url)}" target="_blank" rel="noopener">{escape(publisher)}</a> ({escape(scope)})', "#CFE3FB")
    else:
        out += fact("الطلب في العالم", f'{dot("none")}لا دليل بعد', "لا نعطي حكمًا بلا دليل منشور عن هذه المهنة بعينها.", "#CFE3FB")
    if int(job["isco"]) in exposure.table().index:
        near = exposure.get(int(job["isco"]))
        word, why, *_ = exposure.LEVELS[near["level"]]
        out += fact("تأثير الذكاء الاصطناعي", word, f'{why} لمجموعة «{escape(near["ar"])}». <a href="{exposure.SOURCE[2]}" target="_blank" rel="noopener">{exposure.SOURCE[0]}</a>', "#E5DBFA")
    return f'<div class="facts">{out}</div>'


def remember(job_id: str, shown: list) -> None:
    """ما يعرفه الطالب يبقى معه عند فتح مهنة أخرى."""
    known = st.session_state.setdefault("knows", set())
    known.difference_update(shown)
    known.update(st.session_state[f"line_{job_id}"])


def job_page(job: dict) -> None:
    shown = atlas.must(job, SHOWN)
    ids, names = [int(s["id"]) for s in shown], {int(s["id"]): s["ar"] for s in shown}
    knows, picked = st.session_state.setdefault("knows", set()), []
    with st.container(key="jobstage"):
        st.button("كل المهن", key="all_jobs", on_click=open_guide, type="tertiary", icon=":material/arrow_forward:")
        words, side = st.columns([3, 2], gap="large", vertical_alignment="center")
        with words:
            ui.html(f'<header class="job-title"><h1>{escape(job["ar"])}</h1>{ui.ltr(job["en"])}<p>{escape(job["what"])}</p></header>')
            if ids:
                key = f"line_{job['id']}"
                if key not in st.session_state:
                    st.session_state[key] = [i for i in ids if i in knows]
                picked = st.pills("علّم على ما تعرفه من مهاراتها الأساسية", ids, selection_mode="multi", key=key, format_func=names.get,
                                  on_change=remember, args=(job["id"], ids))
        with side:
            ui.html(ring(job, len(picked), len(ids)) if ids else "")
            left = len(ids) - len(picked)
            if ids:
                ui.html('<p class="ring-say">' + (f"ينقصك {left} من مهاراتها الأساسية." if picked and left else
                                                  "تعرف مهاراتها الأساسية. ابدأ مشروعًا يثبت ذلك." if not left else "اختر مهارة وشاهد الدائرة تكتمل.") + "</p>")
    ui.html(facts(job))
    missing = [s for s in shown if int(s["id"]) not in picked]
    main, side = st.columns([3, 2], gap="large")
    with main:
        if missing:
            links = lambda s: "".join(f'<a href="{escape(u)}" target="_blank" rel="noopener">{escape(n)}</a>' for n, u in paths.course_links(s["ar"], s["en"]))
            ui.html("<h2>ابدأ بتعلم هذه</h2>" + "".join(
                f'<div class="learn"><b>{escape(s["ar"])}</b>{ui.ltr(s["en"])}<div><span>دورات في</span>{links(s)}</div></div>' for s in missing[:3]))
        rest = atlas.must(job)[SHOWN:]
        if rest:
            with st.expander(f"بقية المهارات الأساسية ({len(rest)})"):
                ui.html('<ul class="plain">' + "".join(f'<li>{escape(s["ar"])} {ui.ltr(s["en"])}</li>' for s in rest) + "</ul>")
    with side:
        if job["tools"]:
            ui.html('<h2>برامج تُطلب فيها</h2><div class="tools">' + "".join(f'<span dir="ltr">{escape(t)}</span>' for t in job["tools"])
                    + f'</div><p class="sub">من إعلانات السوق الأمريكية، <a href="{atlas.SOURCES["onet"][1]}" target="_blank" rel="noopener">O*NET</a></p>')
        close = atlas.near(job)
        if close:
            ui.html("<h2>مهن قريبة من مهاراتها</h2>")
            for other, count in close:
                with st.container(key=f"tap_near_{other['id']}"):
                    ui.html(f'<div class="tile slim"><b>{escape(other["ar"])}</b><small>{count} مهارة مشتركة</small></div>')
                    st.button(f"افتح {other['ar']}", key=f"near_{other['id']}", on_click=open_job, args=(other["id"],))
    ui.html(f'<p class="source">{escape(atlas.NOTICE)}</p>')


def render() -> None:
    job = atlas.jobs().get(st.session_state.get("job") or ("" if st.session_state.get("field") else st.query_params.get("job", "")))
    if job:
        job_page(job)
    else:
        index()
        ui.html(f'<p class="source">{escape(atlas.NOTICE)}</p>')
