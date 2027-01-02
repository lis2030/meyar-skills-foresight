"""طريقي: من أي مهنة في الدليل إلى خطة تعلم بقدر ما ينقص الزائر فعلًا، لا بعدد ثابت من المحطات."""
from datetime import date
from html import escape

import streamlit as st

import guide
import ui
import views
from engine import art, atlas, curriculum_gap, outlook, paths

FIRST, BEST, DRAWN = 6, 8, 18  # مهارات المرحلة الأولى، ومهارات التميز، وأقصى ما يُرسم على الطريق
HOURS = 30  # ساعات المهارة الواحدة: افتراض من نواة للتقريب، ويُكتب ذلك بجوار المدة
STAGES = {"first": "ابدأ بها", "next": "بعدها", "best": "للتميز"}


# ---------- اختيار المهنة ----------
def pick_job(key: str, label: str, placeholder: str = "اكتب اسم أي مهنة") -> dict | None:
    """قائمة بكل المهن، وتقبل أي كلمة يكتبها الزائر ثم تقترح الأقرب."""
    jobs = atlas.jobs()
    said = st.selectbox(label, [j["id"] for j in atlas.common_first()], index=None, key=key, accept_new_options=True, placeholder=placeholder,
                        format_func=lambda i: atlas.label(jobs[i]) if i in jobs else i)
    if said in jobs:
        return jobs[said]
    if said:
        found = atlas.search(said, 6)
        if found:
            ui.html(f'<p class="sub">الأقرب إلى «{escape(said)}»:</p>')
            suggest(found, key)
        else:
            st.info(f"لم نجد «{said}». جرّب اسم المهنة بدل اسم المجال، أو اكتبها بالإنجليزية.")
    return None


def _choose(key: str, job_id: str) -> None:
    st.session_state[key] = job_id


def suggest(found: list, key: str) -> None:
    with st.container(key=f"near_{key}", horizontal=True):
        for job in found:
            st.button(atlas.label(job), key=f"to_{key}_{job['id']}", on_click=_choose, args=(key, job["id"]))


# ---------- الحساب ----------
def stages(job: dict, known: set) -> dict:
    """ما ينقص الزائر مقسمًا: الأخص بالمهنة أولًا، ثم بقية الأساسية، ثم الاختيارية التي تميزه."""
    missing = [s for s in atlas.must(job) if int(s["id"]) not in known]
    more = [s for s in atlas.extra(job) if int(s["id"]) not in known][:BEST]
    return {"first": missing[:FIRST], "next": missing[FIRST:], "best": more}


def weeks(count: int, hours: int) -> int:
    return max(1, -(-count * HOURS // hours))


def duration(count: int, hours: int) -> str:
    n = weeks(count, hours)
    return "أسبوع واحد" if n == 1 else "أسبوعين" if n == 2 else f"{n} أسابيع" if n <= 10 else f"{n} أسبوعًا" if n < 18 else ui.counted(round(n / 4.33), "month")


def _know(job_id: str, shown: list) -> None:
    known = st.session_state.setdefault("knows", set())
    known.difference_update(shown)
    known.update(st.session_state[f"way_{job_id}"])


def links(skill: dict) -> str:
    return "".join(f'<a href="{escape(u)}" target="_blank" rel="noopener">{escape(n)}</a>' for n, u in paths.course_links(skill["ar"], skill["en"]))


# ---------- الصفحة ----------
def render() -> None:
    size = atlas.size()
    views.banner("طريقي", f"اختر أي مهنة من {size['jobs']:,}، وعلّم على ما تعرفه، وخذ خطة بقدر ما ينقصك أنت.", "02")
    left, right = st.columns([3, 1], vertical_alignment="bottom")
    with left:
        job = pick_job("goal", "1. إلى أي مهنة تريد أن تصل؟")
    hours = int(right.number_input("كم ساعة في الأسبوع؟", 1, 40, 6, key="weekly"))
    if job is None:
        if not st.session_state.get("goal"):
            ui.html('<p class="sub">أو ابدأ بمهنة يسأل عنها الطلاب كثيرًا:</p>')
            suggest(atlas.common_first()[:10], "goal")
        return
    every = atlas.must(job)
    if not every:
        st.info("لا نملك مهارات هذه المهنة بعد، فلا نرسم لها طريقًا بالتخمين.")
        return
    ids, names = [int(s["id"]) for s in every], {int(s["id"]): s["ar"] for s in every}
    knows, key = st.session_state.setdefault("knows", set()), f"way_{job['id']}"
    if key not in st.session_state:
        st.session_state[key] = [i for i in ids if i in knows]
    with st.container(key="waypick"), st.expander(f"2. علّم على ما تعرفه من مهاراتها الأساسية ({len(ids)})", expanded=True):
        picked = st.pills("مهاراتها الأساسية", ids, selection_mode="multi", key=key, format_func=names.get, on_change=_know, args=(job["id"], ids), label_visibility="collapsed")
    known = set(picked) | knows
    parts = stages(job, known)
    road(job, parts, len(picked), len(ids), hours)
    lower(job, parts)
    page = plan_html(job, [names[i] for i in picked], parts, hours)
    left, middle, right = st.columns(3)
    left.download_button("نزّل خطتي للطباعة", page, "my_path.html", "text/html", icon=":material/download:", type="primary", width="stretch")
    middle.button("افتح صفحة المهنة", on_click=guide.open_job, args=(job["id"],), key="way_job", width="stretch")
    import careers  # هنا لتجنب استيراد دائري

    right.button("احفظها هدفًا في ملفي المهني", on_click=careers.keep_goal, args=(job["ar"], [names[i] for i in picked]), key="way_keep", width="stretch")
    views.mail_box("plan", "خطتي من نواة", [("my_path.html", page), ("nawa_guide.html", views.guide_html(date.today().year + 1))])
    ui.html(f'<p class="source">الترتيب من نواة: المهارة الأخص بالمهنة أولًا. {escape(atlas.NOTICE)}</p>')


def road(job: dict, parts: dict, have: int, total: int, hours: int) -> None:
    filled = [k for k in STAGES if parts[k]]
    with st.container(key="road"):
        lacking = len(parts["first"]) + len(parts["next"])
        say = f"تعرف {have} من {total} مهارة أساسية، وينقصك {lacking}." if lacking else "تعرف كل مهاراتها الأساسية. ابدأ عملًا حقيقيًا يثبت ذلك."
        ui.html(f'<h2>طريقك إلى {escape(job["ar"])}</h2><p class="road-say">{say}</p>')
        if not filled:
            return
        name = f"stage_{job['id']}"
        if st.session_state.get(name) not in filled:  # انتهت مرحلة فننتقل إلى التي بعدها
            st.session_state[name] = filled[0]
        stage = st.segmented_control("المرحلة", filled, key=name, format_func=lambda k: f"{STAGES[k]} ({len(parts[k])})", label_visibility="collapsed") or filled[0]
        shown = parts[stage][:DRAWN]
        rest = len(parts[stage]) - len(shown)
        end = {"first": "أول عمل صغير", "next": "ابدأ التقديم", "best": "عمل يميزك"}[stage]
        begin = {"first": f"تعرف {have} من {total}", "next": "بعد المرحلة الأولى", "best": "بعد الأساسيات"}[stage]
        with st.container(key="wide_road"):
            ui.inline("nawa_road", art.road([s["ar"] for s in shown], begin, end), f"road_{stage}_{job['id']}")
        ui.html('<ol class="tall-road">' + "".join(f'<li><b>{escape(s["ar"])}</b></li>' for s in shown) + f'<li class="end"><b>{end}</b></li></ol>')
        if rest > 0:
            ui.html(f"<p>ومعها {ui.counted(rest, 'skill')} أخرى في القائمة بالأسفل.</p>")
        if stage == "first":
            ui.html(f"<p>المرحلة الأولى وحدها نحو <b>{duration(len(shown), hours)}</b>، لو أعطيتها {ui.counted(hours, 'hour')} في الأسبوع. "
                    f"تقدير من نواة بافتراض {HOURS} ساعة لكل مهارة، وقد تحتاج أقل أو أكثر.</p>")
        elif stage == "best":
            ui.html("<p>هذه مهارات اختيارية. لا تحتاجها لتبدأ، لكنها ترفعك عن غيرك.</p>")
    steps(parts[stage], STAGES[stage])


def steps(found: list, name: str) -> None:
    ui.html(f'<h2>{name}: من أين تتعلمها؟</h2><div class="gaps">' + "".join(
        f'<div class="learn"><b>{escape(s["ar"])}</b>{ui.ltr(s["en"])}<div><span>دورات في</span>{links(s)}</div></div>' for s in found[:FIRST]) + "</div>")
    if len(found) > FIRST:
        with st.expander(f"بقية المهارات ({len(found) - FIRST})"):
            ui.html('<div class="gaps">' + "".join(f'<div class="learn"><b>{escape(s["ar"])}</b><div>{links(s)}</div></div>' for s in found[FIRST:]) + "</div>")


def lower(job: dict, parts: dict) -> None:
    left, right = st.columns(2, gap="large")
    with left:
        ui.html(f"<h2>إلى أين تتجه المهنة؟</h2>{signals(job)}")
    with right:
        if job["tools"]:
            ui.html('<h2>برامج تُطلب فيها</h2><div class="tools">' + "".join(f'<span dir="ltr">{escape(t)}</span>' for t in job["tools"]) + "</div>"
                    + f'<p class="sub">من إعلانات السوق الأمريكية، <a href="{atlas.SOURCES["onet"][1]}" target="_blank" rel="noopener">O*NET</a></p>')


def signals(job: dict) -> str:
    """كل مصدر في سطر: البلد، وما يتوقعه، وهل يخص المهنة نفسها."""
    found = outlook.signals(job)
    if not found:
        return '<p class="sub">لا نملك توقعًا منشورًا عنها، ولا نخمّن.</p>'
    word, tone = outlook.WAYS[outlook.way(job)]
    return (f'<div class="signals"><p>{ui.pill(word, tone)}</p>' + "".join(
        f'<div><span>{s["place"]}</span><b>{guide.dot(s["tone"])}{ui.ltr(s["word"]) if "%" in s["word"] else escape(s["word"])}</b><small>{"للمهنة نفسها" if s["own"] else "لمجموعتها المهنية"}</small></div>'
        for s in found) + "</div>")


# ---------- الطباعة ----------
def plan_html(job: dict, have: list, parts: dict, hours: int) -> str:
    anchor = lambda n, u: f'<a dir="auto" href="{escape(u)}">{escape(n)}</a>'
    table = lambda found: "<table><thead><tr><th>تم</th><th>المهارة</th><th>ابحث عن دورة في</th></tr></thead><tbody>" + "".join(
        f"<tr><td>☐</td><td><b>{escape(s['ar'])}</b><br><small dir=\"ltr\">{escape(s['en'])}</small></td><td>" + "، ".join(anchor(n, u) for n, u in paths.course_links(s["ar"], s["en"])) + "</td></tr>"
        for s in found) + "</tbody></table>"
    lacking = len(parts["first"]) + len(parts["next"])
    found = outlook.signals(job)
    rows = "".join(f"<tr><td>{s['place']}</td><td>{escape(s['word'])}</td><td>{'المهنة نفسها' if s['own'] else 'المجموعة المهنية'}</td></tr>" for s in found)
    body = (f'<div class="facts"><div><b>المهنة</b>{escape(job["ar"])}</div><div><b>أعرف الآن</b>{len(have)} من {len(have) + lacking} مهارة أساسية</div>'
            f'<div><b>أسبوعيًا</b>{ui.counted(hours, "hour")}</div><div><b>المرحلة الأولى</b>{"نحو " + duration(len(parts["first"]), hours) if parts["first"] else "—"}</div></div>'
            f"<p>{escape(job['what'])}</p><p><b>مهاراتي الحالية:</b> {escape('، '.join(have) or '—')}</p>"
            + ("".join(f"<h2>{name} ({len(parts[k])})</h2>{table(parts[k])}" for k, name in STAGES.items() if parts[k]) if lacking else "<p>أعرف كل مهاراتها الأساسية. ابدأ عملًا يثبت ذلك.</p>")
            + (f"<h2>اتجاه المهنة: {outlook.WAYS[outlook.way(job)][0]}</h2><table><thead><tr><th>المصدر</th><th>يتوقع</th><th>يخص</th></tr></thead><tbody>{rows}</tbody></table>" if rows else "")
            + f"<p><small>المدة تقدير بافتراض {HOURS} ساعة لكل مهارة. {escape(atlas.NOTICE)}</small></p>")
    return curriculum_gap.html_document("خطتي للتعلم", body, mode="evidence", institution=job["ar"])
