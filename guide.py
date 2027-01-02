"""المهن: الرئيسية، والبحث، وصفحة المجال، وصفحة المهنة."""
from html import escape

import streamlit as st

import ui
from engine import art, atlas, creative, exposure, future, isced, market, outlook, paths, places, store

SHOWN = 10  # نقاط الحلقة
PER_PAGE = 30


def go(page: str, **state) -> None:
    import views  # هنا لتجنب استيراد دائري

    views.go(page, **state)


KEYS = ("job", "field", "spec", "all")  # واحد منها فقط يحدد ما تعرضه صفحة «المهن»


def _open(**state) -> None:
    for key in KEYS:
        st.session_state.pop(key, None)
    go("guide", **state)


def open_job(job_id: str) -> None:
    _open(job=job_id)


def open_field(code: str) -> None:
    _open(field=code, more=1)


def open_spec(code: str) -> None:
    _open(spec=code, more=1)


def open_all() -> None:
    _open(all=True)


def open_guide() -> None:
    _open()


def _picked() -> None:
    chosen = st.session_state["cloud"].get("pick")
    if chosen in atlas.jobs():
        open_job(chosen)


def _studied() -> None:
    """اختار الطالب تخصصه من القائمة، أو كتبه بكلماته."""
    said = st.session_state["study"]
    if not said:
        return
    if said in atlas.by_specialty():
        open_spec(said)
    elif atlas.find_field(said):
        open_field(atlas.find_field(said))
    else:
        found = atlas.find_specialty(said)
        if len(found) == 1:
            open_spec(found[0])
        else:
            _open(all=True)
            st.session_state["said"] = said


def _asked(key: str) -> None:
    """البحث من الرئيسية يفتح النتائج في صفحة المهن."""
    text = st.session_state[key].strip()
    if text:
        open_guide()
        st.session_state["ask_guide"] = text


# ---------- قطع مشتركة ----------
def dot(tone: str) -> str:
    return f'<i class="dot-{tone}"></i>'


def direction(job: dict) -> str:
    """سطر الاتجاه: الكلمة نفسها في كل صفحات المنصة، ونقول إن كانت عن المجموعة لا المهنة."""
    found = outlook.signals(job)
    word, tone = outlook.WAYS[outlook.way(job)]
    return f'{dot({"warn": "none"}.get(tone, tone))}{word}' + ("" if not found or any(s["own"] for s in found) else " <small>(مجموعتها)</small>")


def tile(job: dict, key: str) -> None:
    """بطاقة مهنة كلها زر واحد."""
    with st.container(key=f"tap_{key}_{job['id']}"):
        ui.html(f'<div class="tile"><b>{escape(job["ar"])}</b><span>{direction(job)}</span></div>')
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
            ui.html('<div class="hero"><h1>إلى أين تتجه المهن في العالم؟</h1>'
                    f'<p>{art.count()} مهنة جامعية ببيانات دولية. تكبر الدائرة كلما زاد العاملون فيها، ولونها اتجاه الوظائف حتى 2035. اضغط أي دائرة.</p></div>')
            with st.container(key="ask_home_box"):
                st.text_input("ابحث عن مهنتك", key="ask_home", placeholder="ابحث عن مهنتك بالعربية أو الإنجليزية", label_visibility="collapsed",
                              on_change=_asked, args=("ask_home",))
                st.button("اعرض المهنة", key="ask_go", on_click=_asked, args=("ask_home",))
            ui.html(f'<div class="legend"><span>{dot("up")}تنمو أسرع من المتوسط</span><span>{dot("slow")}نمو بطيء أو ثبات</span><span>{dot("down")}تتراجع</span></div>'
                    f'<p class="hero-src">الحجم واللون من <a href="{atlas.SOURCES["us"][1]}" target="_blank" rel="noopener">إسقاطات مكتب إحصاءات العمل الأمريكي 2025–2035</a>. '
                    f'وداخل كل مهنة نقارنها <a href="{atlas.SOURCES["eu"][1]}" target="_blank" rel="noopener">بمؤشر المفوضية الأوروبية</a>.</p>')
        with cloud:
            ui.clickable("nawa_bubbles", art.bubbles(), "cloud", _picked)
    import crafts  # هنا لتجنب استيراد دائري
    import openings

    ui.html('<h2>ابدأ من حيث أنت</h2><p class="sub">الشهادة بداية واحدة من أربع.</p>')
    crafts.doors("home")
    market.start()  # يبدأ الجمع من أول زائر، فتكون الوظائف جاهزة عند فتح صفحتها
    ads = (store.public_jobs()[:1] + openings.teaser())[:3]
    if ads:
        with st.container(key="ads"):
            head, more = st.columns([4, 1], vertical_alignment="center")
            with head:
                ui.html(f'<h2>وظائف متاحة الآن</h2><p class="sub">من صفحات توظيف الشركات، ومن أصحاب الأعمال مباشرة.</p>')
            more.button("كل الوظائف", key="ads_more", on_click=go, args=("board",), type="primary", width="stretch")
            ui.html('<div class="ads">' + "".join(
                f'<div><b>{escape(i["title"])}</b><span>{escape("، ".join(x for x in (i["company"], i["place"]) if x))}</span></div>' for i in ads) + "</div>")
    fields()
    import insight  # هنا لتجنب استيراد دائري

    insight.hybrid_teaser()
    teaser()
    insight.index_teaser()
    with st.container(key="uni"):
        words, paper = st.columns([6, 5], gap="large", vertical_alignment="center")
        with words:
            ui.html('<h2>للجامعات: افحص توصيف المقرر، واعرف أين يقف من السوق</h2><ul class="ticks"><li>المهارات التي يقدمها المقرر</li>'
                    '<li>المهارات التي تطلبها الوظائف الصاعدة وليست فيه</li><li>المحتوى الذي أصبح قديمًا، وما يحل محله</li></ul>')
            st.button("افحص توصيفًا", key="door_university", on_click=go, args=("university",), type="primary")
        with paper:
            found = (("موجودة", "قواعد البيانات", "#CFEBE4", 52), ("موجودة", "تحليل البيانات", "#CFEBE4", 50), ("ناقصة", "حماية البيانات", "#FFE3B8", 50),
                     ("ناقصة", "تصور البيانات", "#FFE3B8", 46), ("قديم", "أقراص التخزين المرنة", "#FDE3DC", 64))
            ui.html('<div class="paper"><h3>نتيجة فحص مقرر</h3>' + "".join(
                f'<div><span>{kind}</span><i style="background:{color};width:{width}%">{name}</i></div>' for kind, name, color, width in found)
                + "<p>مثال توضيحي. الفحص اختياري ومجاني، والقرار للقسم العلمي.</p></div>")
    ui.html('<div class="figures"><p>بدأت نواة ببحث منشور، وجرّبها الطلاب قبل أن تكبر</p><div><b>156</b>طالبًا جربوا النسخة الأولى</div>'
            '<div><b>20</b>كلية في جامعة المنيا</div><div><b>91.7%</b>قيّموها «ممتاز» أو «ممتاز جدًا»</div></div>')


def study() -> None:
    """ما تخصصك؟ قائمة بكل التخصصات، وتقبل أي كلمة يكتبها الطالب."""
    st.session_state["study"] = None
    with st.container(key="study_box"):
        box, more = st.columns([5, 2], vertical_alignment="bottom")
        box.selectbox("ما تخصصك؟", list(atlas.by_specialty()), index=None, key="study", accept_new_options=True, on_change=_studied,
                      format_func=lambda c: isced.FIELDS.get(c, c), placeholder="اكتب تخصصك: تمريض، آثار، محاسبة، نظم معلومات")
        more.button(f"كل التخصصات ({len(atlas.by_specialty())})", key="all_specs", on_click=open_all, width="stretch")


def fields() -> None:
    ui.html(f'<h2 class="lead">ابحث عن تخصصك، أو ابدأ من مجال</h2><p class="sub">{len(atlas.by_specialty())} تخصصًا، و{len(atlas.jobs()):,} مهنة بمهاراتها وبرامجها.</p>')
    study()
    with st.container(key="fields"):
        for code, (name, title, back, colors) in art.FIELDS.items():
            with st.container(key=f"tap_f{code}"):
                ui.html(f'<div class="field" style="background:{back};color:{colors[0]}"><b>{title}</b><span>{atlas.EXAMPLES[code]}</span>'
                        f'{ui.picture(art.field(code), "art")}</div>')
                st.button(f"افتح مجال {title}", key=f"field_{code}", on_click=open_field, args=(code,))


def _chosen(key: str) -> None:
    if st.session_state.get(key):
        open_spec(st.session_state[key])


def chips(codes: list, key: str) -> None:
    st.session_state.pop(key, None)
    st.pills("التخصصات", codes, key=key, format_func=isced.FIELDS.get, on_change=_chosen, args=(key,), label_visibility="collapsed")


def everything() -> None:
    """كل التخصصات مرتبة تحت مجالاتها."""
    import views

    views.banner("كل التخصصات", "اختر تخصصك وشاهد مهنه ومعارفه واتجاهها في العالم.", "01")
    study()
    said = st.session_state.get("said")
    if said:
        found = atlas.find_specialty(said)
        if found:
            ui.html(f'<h2 class="lead">الأقرب إلى «{escape(said)}»</h2>')
            chips(found, "spec_near")
        else:
            st.info(f"لم نجد «{said}» باسمه. اختر أقرب تخصص من القائمة، أو اكتبه بكلمة أخرى.")
    for code, (_, title, back, colors) in art.FIELDS.items():
        inside = [c for c in atlas.by_specialty() if c[:2] == code]
        with st.container(key=f"group_{code}"):
            ui.html(f'<div class="spec-head">{ui.picture(art.field(code), "art")}<h3 style="color:{colors[0]}">{title}</h3></div>')
            chips(inside, f"spec_{code}")


def specialty(code: str) -> None:
    import views

    found, broad = atlas.by_specialty()[code], code[:2]
    views.banner(isced.FIELDS[code], f"{ui.counted(len(found), 'job')} مرتبطة بهذا التخصص. ابدأ بالأشهر، ثم تصفّح الباقي." if len(found) > 2 else "المهن الأقرب إلى هذا التخصص.", broad)
    st.button("كل التخصصات", key="all_fields", on_click=open_all, type="tertiary", icon=":material/arrow_forward:")
    known = atlas.knowledge(code)
    if known:
        ui.html('<h2>معارف هذا التخصص في سوق العمل</h2><div class="tools mint">' + "".join(f'<span>{escape(s["ar"])}</span>' for s in known) + "</div>")
    ui.html('<h2 class="lead">مهن هذا التخصص</h2><p class="sub">الربط بين التخصص والمهن إرشادي، وقد يفتح تخصصك مهنًا أخرى.</p>')
    paged(found, "spec")
    others = [c for c in atlas.by_specialty() if c[:2] == broad and c != code]
    if others:
        ui.html('<h2 class="lead">تخصصات قريبة</h2>')
        chips(others, "spec_others")


def paged(found: list, key: str) -> None:
    shown = PER_PAGE * st.session_state.get("more", 1)
    tiles(found[:shown], key)
    if len(found) > shown:
        st.button(f"اعرض المزيد ({len(found) - shown})", key="show_more", on_click=lambda: st.session_state.update(more=st.session_state.get("more", 1) + 1))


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
        views.banner(title, f"{ui.counted(len(found), 'job')}. اختر تخصصك، أو ابدأ بالمهن الشائعة.", code)
        st.button("كل المجالات", key="all_fields", on_click=open_guide, type="tertiary", icon=":material/arrow_forward:")
        chips([c for c in atlas.by_specialty() if c[:2] == code], "spec_field")
        paged(found, "field")
        return
    views.banner("المهن", "ابحث عن أي مهنة، أو تصفّح مجالًا، وشاهد مهاراتها وبرامجها واتجاهها في العالم.", "04")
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


def source(key: str) -> str:
    return f'<a href="{atlas.SOURCES[key][1]}" target="_blank" rel="noopener">{escape(atlas.SOURCES[key][0])}</a>'


def facts(job: dict) -> str:
    """العالم أولًا، ثم مؤشر محلي صغير لكل بلد نملك بياناته (مصر الآن)."""
    now, wide, out = atlas.trend(job), atlas.europe(job), ""
    if now:
        out += fact("عدد الوظائف حتى 2035", dot(now["tone"]) + now["word"],
                    f'{ui.ltr(f"{now['change']:+g}%")} في الولايات المتحدة 2025–2035، ومتوسط كل المهن {atlas.AVERAGE}%. أقرب مهنة هناك: {ui.ltr(now["title"])}. {source("us")}', "#CFEBE4")
    if wide:
        out += fact("في أوروبا حتى 2035", f"{dot(wide[2])}{wide[1]}", f'{wide[0]} من 4 في مؤشر التوسع، للمجموعة المهنية الأوسع وليس لهذه المهنة وحدها. {source("eu")}', "#CFE3FB")
    key = atlas.WORLD.get(job["en"])
    if key:
        proof, verdict = future.JOBS[key]["evidence"][0], future.VERDICTS[future.JOBS[key]["verdict"]]
        publisher, _, url, scope = future.SOURCES[proof["source"]]
        out += fact("الدليل المنشور عنها", dot({"up": "up", "down": "down"}.get(verdict[1], "slow")) + escape(verdict[0]),
                    f'{escape(proof["text"])} <a href="{escape(url)}" target="_blank" rel="noopener">{escape(publisher)}</a> ({escape(scope)})', "#FFE3B8")
    if int(job["isco"]) in exposure.table().index:
        near = exposure.get(int(job["isco"]))
        word, why, *_ = exposure.LEVELS[near["level"]]
        out += fact("تأثير الذكاء الاصطناعي", word, f'{why} لمجموعة «{escape(near["ar"])}». <a href="{exposure.SOURCE[2]}" target="_blank" rel="noopener">{exposure.SOURCE[0]}</a>', "#E5DBFA")
    say = outlook.verdict(job)
    head = f'<p class="agree"><b>حكم نواة:</b> {say}</p>' if say else ""
    return f'{head}<div class="facts">{out}</div>{local(job)}'


def local(job: dict) -> str:
    """مؤشر محلي: سطر لكل بلد. تضاف بلدان أخرى هنا عند توفر بياناتها."""
    data = atlas.egypt(job)
    if not data:
        return ""
    parts = []
    if data["forecast"]:
        word, tone = atlas.FORECAST[data["forecast"]]
        parts.append(f"<span>{dot(tone)}الطلب حتى 2030: <b>{word}</b></span>")
    if data["wage"]:
        parts.append(f'<span>متوسط الأجر الشهري في 2023: <b>{data["wage"]:,} جنيه</b></span>')
    return (f'<div class="local"><b>مؤشر محلي: مصر</b>{"".join(parts)}<small>لمجموعة «{escape(data["group"])}». التوقع من بيانات 2020–2023، والأجور تغيّرت بعد 2023. '
            f'{source("egypt")}</small></div>')


def proofs(job: dict) -> None:
    """الأدلة العالمية المفصلة للوظيفة نفسها أو لأقرب وظيفة منشورة."""
    found = outlook.proof(job)
    if not found:
        return
    import views  # هنا لتجنب استيراد دائري

    about, (strength, why) = future.JOBS[found[0]], future.confidence(future.JOBS[found[0]])
    with st.expander(f"كل الأدلة المنشورة عن «{about['name']}» ({len(about['evidence'])})"):
        near = "" if found[1] else '<p class="sub">لا توجد في التصنيف مهنة بهذا الاسم، وهذه أقرب مهنة إليها حسب مطابقة نواة.</p>'
        move = f'<p class="move"><b>البديل الأذكى:</b> {escape(about["move"])}</p>' if about["move"] else ""
        ui.html(f'{near}{views.proof_rows([(e["source"], e["text"]) for e in about["evidence"]], future.SOURCES)}<p><b>{strength}:</b> {escape(why)}</p>{move}')


def support(job: dict) -> None:
    """للمهن الإبداعية: أهداف منشورة تخدمها المهنة، وفكرة مشروع منها."""
    if not creative.is_creative(job["id"]):
        return
    link = lambda key: f'<a href="{escape(creative.SOURCES[key][2])}" target="_blank" rel="noopener">{escape(creative.SOURCES[key][0])}</a>'
    goals = "".join(f"<div><b>{escape(s[2])}</b><p><strong>{escape(s[1])}</strong>{escape(s[3])}. <small>{link(s[4])}</small></p></div>" for s in creative.strategies(job["id"]))
    towns = "".join(f"<p><b>{field}:</b> {'، '.join(found)}</p>" for field, found in creative.cities(job["id"]))
    begin = creative.start(job["id"])
    ui.html(f'<div class="pair"><div class="card"><h3>خطط وأسواق تدعم هذا المجال</h3><div class="rows goals">{goals}</div></div>'
            f'<div class="card"><h3>مشروع تبدأ به</h3><p><b>{escape(begin["project"])}</b></p><p>جهات قد تهتم: {escape(begin["sponsor"])}.</p>'
            + (f'<h3>مدن مبدعة في مجالك</h3>{towns}<p><small><a href="{places.UCCN[1]}" target="_blank" rel="noopener">شبكة اليونسكو للمدن المبدعة</a></small></p>' if towns else "") + "</div></div>")
    st.button("ابنِ ملف مشروع لهذه المهنة", key="job_project", on_click=go, args=("creative",), kwargs={"studio": "ابنِ مشروعك", "pr_path": job["id"]}, icon=":material/edit_document:")
    st.caption("ربط المهنة بالأهداف وفكرة المشروع والجهات اجتهاد من نواة، ولا يعني دعمًا رسميًا أو اتفاقًا قائمًا.")


LIKE = {"yes": "أحب أن أعملها", "no": "ليست لي"}
ENOUGH = 5  # أقل من ذلك لا يكفي ليعرف الزائر المهنة


def _felt(job_id: str, skill: str) -> None:
    st.session_state.setdefault("fits", {}).setdefault(job_id, {})[skill] = st.session_state[f"fit_{job_id}_{skill}"]


def fit(job: dict) -> None:
    """هل تناسبك؟ مهام من المهنة نفسها، ولا إجابة صحيحة أو خاطئة."""
    tasks = atlas.doing(job)
    if len(tasks) < ENOUGH:
        return
    before = st.session_state.get("fits", {}).get(job["id"], {})
    with st.container(key="fit"):
        ui.html(f"<h2>هل تناسبك؟</h2><p>{len(tasks)} أشياء يعملها صاحب هذه المهنة. قل رأيك في كل واحدة. لا توجد إجابة صحيحة.</p>")
        said = []
        with st.container(key="fitgrid"):
            for task in tasks:
                with st.container(key=f"fitcell_{task['id']}"):
                    key = f"fit_{job['id']}_{task['id']}"
                    if key not in st.session_state and before.get(task["id"]):
                        st.session_state[key] = before[task["id"]]
                    said.append(st.segmented_control(task["ar"], list(LIKE), key=key, format_func=LIKE.get, on_change=_felt, args=(job["id"], task["id"])))
        told, liked = sum(s is not None for s in said), said.count("yes")
        if told == len(tasks):
            part = liked / told
            text = ("أغلب شغلها يعجبك. الخطوة التالية: قابل شخصًا يعمل بها، واسأله كيف كان يوم أمس." if part >= 2 / 3 else
                    "أغلب شغلها لا يعجبك، ومن الجيد أن تعرف ذلك الآن. شاهد المهن القريبة منها بالأسفل." if part <= 1 / 3 else
                    "بعضها يعجبك وبعضها لا. اسأل من يعمل بها: كم يأخذ كل جزء من وقته؟")
            ui.html(f'<p class="fit-say"><b>أحببت {liked} من {told}.</b> {text}</p>')
            import careers  # هنا لتجنب استيراد دائري

            if part > 1 / 3:
                st.button("اجعلها هدفي في ملفي المهني", key="fit_keep", on_click=careers.keep_goal, args=(job["ar"],))
        elif told:
            ui.html(f'<p class="fit-say">بقي {len(tasks) - told}.</p>')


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
                st.button("ابنِ طريقي إليها", key="job_path", on_click=go, args=("path",), kwargs={"goal": job["id"]}, type="primary", icon=":material/route:")
        with side:
            ui.html(ring(job, len(picked), len(ids)) if ids else "")
            left = len(ids) - len(picked)
            if ids:
                ui.html('<p class="ring-say">' + (f"ينقصك {left} من مهاراتها الأساسية." if picked and left else
                                                  "تعرف مهاراتها الأساسية. ابدأ مشروعًا يثبت ذلك." if not left else "اختر مهارة وشاهد الدائرة تكتمل.") + "</p>")
    ui.html(facts(job))
    proofs(job)
    support(job)
    fit(job)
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
    state = st.session_state
    job = atlas.jobs().get(state.get("job") or ("" if any(state.get(k) for k in KEYS) else st.query_params.get("job", "")))
    if job:
        job_page(job)
    else:
        if state.get("spec") in atlas.by_specialty():
            specialty(state["spec"])
        elif state.get("all"):
            everything()
        else:
            index()
        ui.html(f'<p class="source">{escape(atlas.NOTICE)}</p>')
