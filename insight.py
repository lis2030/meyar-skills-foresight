"""صفحتان: المهن الهجينة (كليتك + المجال الذي تحبه)، ومؤشر نواة العربي."""
from html import escape

import streamlit as st

import guide
import ui
import views
from engine import art, atlas, barometer, curriculum_gap, hybrid, paths


# ---------- المهن الهجينة ----------
def _pick(study: str, interest: str) -> None:
    st.session_state.update(hy_study=study, hy_interest=interest)


def hybrid_page() -> None:
    views.banner("المهن الهجينة", "كليتك ليست نهاية الطريق. اجمعها مع المجال الذي تحبه، وشاهد مهنًا حقيقية تحتاج الاثنين معًا.", "06")
    st.session_state.setdefault("hy_study", "history")
    st.session_state.setdefault("hy_interest", "data")
    left, right = st.columns(2)
    study = left.selectbox("1. ماذا تدرس أو درست؟", list(hybrid.STUDIES), key="hy_study", format_func=lambda k: hybrid.STUDIES[k][0])
    interest = right.selectbox("2. ما المجال الذي تحبه؟", list(hybrid.INTERESTS), key="hy_interest", format_func=lambda k: hybrid.INTERESTS[k][0])
    name, gives, _ = hybrid.STUDIES[study]
    liked, _, goal, learn = hybrid.INTERESTS[interest]
    found = hybrid.find(study, interest)
    with st.container(key="venn"):
        words, side = st.columns([5, 6], gap="large", vertical_alignment="center")
        with words:
            ui.html(f'<h2>{escape(name)} + {escape(liked)}</h2><p>خلفيتك ميزة وليست عائقًا. {escape(gives)}</p>')
        with side:
            ui.inline("nawa_venn", art.venn(name.split(": ")[-1], liked, [r["name"] for r in found]), "venn_art")
    for column, row in zip(st.columns(len(found)), found):
        job = atlas.by_english(row["en"])
        skills = "".join(f"<li>{escape(s['ar'])}</li>" for s in hybrid.to_learn(row, interest))
        with column, st.container(key=f"hy_{row['en'].replace(' ', '_')}"):
            ui.html(f'<div class="hy"><h3>{escape(row["name"])}</h3><small>{guide.direction(job)}</small>'
                    f'<h4>لماذا أنت؟</h4><p>{escape(row["why"])}</p><h4>ما ينقصك غالبًا</h4><ul>{skills}</ul>'
                    f'<p class="move"><b>ابدأ بمشروع:</b> {escape(row["project"])}</p></div>')
            st.button("افتح المهنة وعلّم على ما تعرفه", key=f"open_{row['en']}", on_click=guide.open_job, args=(job["id"],), width="stretch")
    steps = [(r, hybrid.reach(r, interest)) for r in found]
    steps = [(r, s) for r, s in steps if s and s[1]]
    if steps:
        row, (target, shared, total) = max(steps, key=lambda s: s[1][1])
        ui.html(f'<div class="ladder3"><div><b>أنت الآن</b><span>{escape(name)}</span></div><div><b>{escape(row["name"])}</b><span>الخطوة الأولى الواقعية</span></div>'
                f'<div><b>{escape(target["ar"])}</b><span>الخطوة الأبعد: {ui.counted(shared, "skill")} من مهاراتها الـ{total} موجودة في الخطوة الأولى</span></div></div>')
    if learn in paths.PATHS:
        st.button(f"ابنِ طريقي إلى {paths.PATHS[learn]['name']}", key="hy_path", type="primary", on_click=views.go, args=("path",), kwargs={"goal": learn})
    st.caption("الجمع بين الكلية والمهنة اختيار من نواة للاسترشاد، وليس شرطًا للتوظيف. المهن ومهاراتها من ESCO. بعض المهن تطلب شهادة أو ترخيصًا، فتحقق قبل أن تقرر.")
    ui.html('<h2 class="lead">جرّب تركيبة أخرى</h2>')
    picks = [("language", "ai"), ("law", "cyber"), ("library", "data"), ("education", "games"), ("society", "ux"), ("tourism", "content"), ("farm", "ai"), ("business", "data")]
    with st.container(key="hy_more"):
        for a, b in picks:
            if (a, b) != (study, interest):
                st.button(f"{hybrid.STUDIES[a][0].split(': ')[-1]} + {hybrid.INTERESTS[b][0]}", key=f"mix_{a}_{b}", on_click=_pick, args=(a, b))


def hybrid_teaser() -> None:
    with st.container(key="mix"):
        words, side = st.columns([5, 6], gap="large", vertical_alignment="center")
        with words:
            ui.html('<h2>خريج آداب وتحب البيانات؟</h2><p>لا تبدأ من الصفر. اجمع كليتك مع المجال الذي تحبه، وشاهد مهنًا حقيقية تحتاج الاثنين معًا.</p>')
            st.button("اكتشف مهنتك الهجينة", key="mix_go", on_click=views.go, args=("hybrid",))
        with side:
            ui.inline("nawa_venn", art.venn("تاريخ وآثار", "البيانات", [r["name"] for r in hybrid.find("history", "data")]), "venn_home")


# ---------- مؤشر نواة العربي ----------
def _says() -> list:
    """خلاصات تُكتب من الأرقام نفسها، فلا تختلف عنها."""
    known = [f for f in barometer.fields() if f["growth"] is not None]
    names = lambda test: "، و".join(f["name"] for f in known if test(f))
    out = []
    safe, moving, slow = names(lambda f: f["growth"] >= 75 and f["exposed"] < 10), names(lambda f: f["growth"] >= 75 and f["exposed"] >= 50), names(lambda f: f["growth"] <= 25)
    if safe:
        out.append(("تنمو، وتأثر مهامها بالذكاء الاصطناعي قليل", safe))
    if moving:
        out.append(("تنمو، لكن مهامها تتغير بسرعة", moving))
    if slow:
        out.append(("نموها بطيء، وتحتاج مهارة إضافية من مجال آخر", slow))
    return out


def _source(key: str) -> str:
    return f'<a href="{escape(atlas.SOURCES[key][1])}" target="_blank" rel="noopener">{escape(atlas.SOURCES[key][0])}</a>'


METHOD = ("نحسب المؤشر من المهن الجامعية التي لها رقم منشور عن عدد الوظائف 2025–2035. «تنمو» تعني أسرع من متوسط كل المهن (3.5%). "
          "الاتجاه من بيانات أمريكية لأنها تغطي كل مهنة وحدها، ولم نجد مثلها منشورًا للدول العربية، فاقرأه إشارة وليس توقعًا لبلدك.")
LIMITS = ("نسبة المجال لا تُحسب لأقل من 5 مهن. تأثير الذكاء الاصطناعي من منظمة العمل الدولية، ويقيس المهام لا فقدان الوظيفة. "
          "رقم المهارة هو وسيط تغير عدد الوظائف في المهن التي تطلبها، ولا يعني أن المهارة وحدها سبب النمو.")
NEXT = "الإصدار القادم يضيف ما ينقص اليوم: مناهج الجامعات العربية المشاركة، وإعلانات الوظائف العربية. المشاركة اختيارية، ولا نرتب الجامعات ولا ننشر اسم جامعة إلا بموافقتها."


def index_page() -> None:
    total = barometer.totals()
    with st.container(key="sky"):
        ui.html(f'<div class="sky"><h1>مؤشر نواة العربي {barometer.YEAR}</h1><p>إلى أين تتجه المهارات والتخصصات التي يدرسها الطالب العربي. {barometer.EDITION}.</p></div>'
                f'<div class="split" role="img" aria-label="{total["up"]} تنمو، {total["slow"]} بطيئة أو ثابتة، {total["down"]} تتراجع">'
                f'<div style="flex:{total["up"]};background:var(--mint)"><b>{total["up"]}</b>تنمو أسرع من المتوسط</div><div style="flex:{total["slow"]};background:var(--gold)"><b>{total["slow"]}</b>بطيئة أو ثابتة</div>'
                f'<div style="flex:{total["down"]};background:var(--coral)"><b>{total["down"]}</b>تتراجع</div></div><p class="hero-src">من {total["jobs"]} مسمى مهنيًا جامعيًا. المصدر: {_source("us")}</p>')
    ui.html('<div class="says">' + "".join(f"<div><b>{escape(names)}</b><span>{escape(text)}</span></div>" for text, names in _says()) + "</div>")
    ui.html('<h2 class="lead">المجالات: كم من مهنها ينمو؟</h2><p class="sub">وتحت كل مجال: كم من مهنه يتأثر كثيرًا بالذكاء الاصطناعي.</p><div class="donuts">' + "".join(
        f'<div><div class="donut">{ui.picture(art.donut(f["growth"]), "")}<b>{f["growth"]}%</b></div><h3>{escape(f["name"])}</h3><span>{f["up"]} من {ui.counted(f["jobs"], "job")} في المؤشر</span>'
        f'<small>تأثير كبير للذكاء الاصطناعي: <strong>{f["exposed"]}%</strong> من مجموعاته المهنية</small></div>' for f in barometer.fields() if f["growth"] is not None) + "</div>")
    few = "، ".join(f["name"] for f in barometer.fields() if f["growth"] is None)
    if few:
        st.caption(f"{few}: المهن التي لها رقم أقل من {barometer.MIN_JOBS}، فلا نحسب نسبة.")
    left, right = st.columns([3, 2], gap="large")
    with left:
        rows = barometer.skills()
        top = max(abs(v) for _, v, _ in rows)
        ui.html('<h2>المهارات: ماذا تطلب المهن النامية؟</h2><p class="sub">وسيط تغير عدد الوظائف في المهن التي تطلب كل مهارة، حتى 2035.</p><div class="skillbars">' + "".join(
            f'<div class="{"down" if value < 1 else "slow" if value <= atlas.AVERAGE else ""}"><span>{escape(name)}<small>{ui.counted(count, "job")}</small></span>'
            f'<i><em style="width:{max(3, abs(value) / top * 100):.0f}%"></em></i><b>{views.signed(round(value, 1))}</b></div>' for name, value, count in rows) + "</div>")
    with right:
        up, down = barometer.movers()
        table = lambda items, tone: "".join(f'<div class="{tone}"><b>{views.signed(change)}</b><p>{escape(name)}</p></div>' for change, name in items)
        ui.html(f'<div class="card movers"><h3>الأسرع نموًا</h3><div class="rows">{table(up, "")}</div><h3>الأسرع تراجعًا</h3><div class="rows">{table(down, "down")}</div></div>')
    ui.html('<h2 class="lead">أرقام عربية منشورة</h2><p class="sub">أرقام مختلفة في المقياس والسنة، فلا تقارن بلدًا ببلد.</p><div class="arabs">' + "".join(
        f'<div><small>{country}</small><b>{value}</b><p>{escape(text)}</p><a href="{escape(source[2])}" target="_blank" rel="noopener">{escape(source[0])}</a></div>'
        for country, value, text, source in barometer.arab()) + "</div>")
    ui.html(f'<div class="notes"><p><b>كيف حُسب؟</b> {METHOD}</p><p><b>حدوده:</b> {LIMITS}</p></div>')
    with st.container(key="joinus"):
        words, button = st.columns([4, 1], vertical_alignment="center")
        with words:
            ui.html(f"<h3>كن في الإصدار القادم</h3><p>{NEXT}</p>")
        button.button("سجّل اهتمام مؤسستك", key="index_join", on_click=views.go, args=("university",), kwargs={"campus": views.CAMPUS[1]}, width="stretch")
    st.download_button("نزّل المؤشر للطباعة", report(), f"nawa_index_{barometer.YEAR}.html", "text/html", type="primary", icon=":material/download:")


@st.cache_data
def report() -> str:
    total, (up, down) = barometer.totals(), barometer.movers()
    listed = lambda items: "".join(f"<tr><td>{escape(name)}</td><td>{views.signed(change)}</td></tr>" for change, name in items)
    body = (f'<p>{barometer.EDITION}. إلى أين تتجه المهارات والتخصصات التي يدرسها الطالب العربي.</p><div class="facts"><div><b>مسميات مهنية</b>{total["jobs"]}</div><div><b>تنمو أسرع من المتوسط</b>{total["up"]}</div>'
            f'<div><b>بطيئة أو ثابتة</b>{total["slow"]}</div><div><b>تتراجع</b>{total["down"]}</div></div><h2>الخلاصة</h2><ul>' + "".join(f"<li><b>{escape(n)}:</b> {escape(t)}</li>" for t, n in _says())
            + "</ul><h2>المجالات</h2><table><thead><tr><th>المجال</th><th>مهن تنمو</th><th>تأثير كبير للذكاء الاصطناعي</th></tr></thead><tbody>" + "".join(
                f'<tr><td>{escape(f["name"])}</td><td>{f["growth"]}% ({f["up"]} من {f["jobs"]})</td><td>{f["exposed"]}% من مجموعاته المهنية</td></tr>' for f in barometer.fields() if f["growth"] is not None)
            + "</tbody></table><h2>المهارات</h2><table><thead><tr><th>المهارة</th><th>وسيط تغير الوظائف حتى 2035</th><th>مهن تطلبها</th></tr></thead><tbody>" + "".join(
                f"<tr><td>{escape(n)}</td><td>{views.signed(round(v, 1))}</td><td>{c}</td></tr>" for n, v, c in barometer.skills())
            + f"</tbody></table><h2>الأسرع نموًا</h2><table><tbody>{listed(up)}</tbody></table><h2>الأسرع تراجعًا</h2><table><tbody>{listed(down)}</tbody></table><h2>أرقام عربية منشورة</h2><ul>" + "".join(
                f'<li><b>{c}، {v}</b> {escape(t)} (<a href="{escape(s[2])}">{escape(s[0])}</a>)</li>' for c, v, t, s in barometer.arab())
            + f"</ul><h2>كيف حُسب، وما حدوده؟</h2><p>{METHOD}</p><p>{LIMITS}</p><p>{NEXT}</p><p>المصادر: {_source('us')}، {_source('esco')}، ومنظمة العمل الدولية.</p>")
    return curriculum_gap.html_document(f"مؤشر نواة العربي {barometer.YEAR}", body, mode="evidence")


def index_teaser() -> None:
    total = barometer.totals()
    with st.container(key="indexline"):
        words, button = st.columns([5, 1], vertical_alignment="center")
        with words:
            ui.html(f'<h3>مؤشر نواة العربي {barometer.YEAR}</h3><p>{total["up"]} من {total["jobs"]} مهنة جامعية تنمو أسرع من المتوسط. أي التخصصات والمهارات وراءها؟</p>')
        button.button("اقرأ المؤشر", key="index_go", on_click=views.go, args=("index",), width="stretch")
