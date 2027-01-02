"""صفحتا الوظائف المفتوحة ونبض السوق: من مستودع engine/market.py."""
import json
import re
from collections import Counter
from datetime import date, timedelta
from html import escape

import streamlit as st

import auth
import config
import ui
import views
from engine import adskills, crafts, future, market, paths, store
from engine.thesaurus_search import redact_contacts

PAGE = 12
OWN = "nawa"  # إعلانات أصحاب الأعمال على نواة
SORTS = {"fit": "الأقرب لمهاراتي", "new": "الأحدث", "closing": "تُغلق قريبًا"}
LEVELS = {"all": "كل المستويات", "entry": "تناسب حديثي التخرج", "mid": "تحتاج خبرة", "senior": "خبرة متقدمة"}
_country = lambda code: config.COUNTRIES[code.upper()]
_day = lambda text: date.fromisoformat(text).strftime("%d/%m/%Y")


def _mine() -> list:
    """مهارات الملف المهني التي تعرفها قائمتنا، نقطة بداية يعدّلها الطالب."""
    written = st.session_state.get("passport", {}).get("skills", [])
    return list(dict.fromkeys(k for k in map(adskills.known, written) if k))


@st.fragment(run_every=6)
def _gathering(had: int) -> None:
    """أثناء الجمع: تتحدث الصفحة وحدها عند وصول وظائف جديدة."""
    running, now = market.start(), len(openings())
    if running and now == had:
        st.caption("نجمع الوظائف من مواقع الشركات الآن. يستغرق ذلك دقيقة أو دقيقتين أول مرة.")
    elif now != had or not running:
        st.rerun()


def openings() -> list:
    """وظائف المستودع، وقبلها إعلانات أصحاب الأعمال التي وافق عليها المشرف. المميز أولًا ومكتوب عليه ذلك."""
    own = [{**p, "board": OWN, "skills": json.loads(p["skills"] or "[]"), "posted": p["reviewed"] or p["created"], "detailed": 1, "id": f"{OWN}:{p['id']}"} for p in store.public_posts()]
    return own + market.ads()


def _count(rows: list) -> None:
    """يعدّ الحدث مرة واحدة لكل زيارة. لا نحسب الإدارة ولا صاحب الإعلان."""
    done = st.session_state.setdefault("counted_posts", set())
    fresh = [r for r in rows if r not in done]
    if fresh and not auth.is_admin():
        done.update(fresh)
        store.track(fresh)


def _own_company(ad: dict) -> bool:
    return (st.session_state.get("employer") or {}).get("id") == ad["employer_id"]


def _opened(ad: dict, owned: set) -> None:
    if _own_company(ad):
        return
    number = int(ad["id"].partition(":")[2])
    rows = [(number, "open", "")]
    if owned and (number, "fit", "") not in st.session_state.get("counted_posts", set()):
        have, lack = market.match(ad, owned)
        rows += [(number, "fit", ""), *((number, "have", s) for s in have), *((number, "lack", s) for s in lack)]
    _count(rows)


def _applied(ad: dict) -> None:
    if not _own_company(ad):
        _count([(int(ad["id"].partition(":")[2]), "apply", "")])


@st.dialog("تفاصيل الوظيفة", width="large")
def _read_ad(ad: dict, owned: set) -> None:
    # النص نعرضه هنا، فرابط صاحب العمل قد يكون نموذج تقديم فقط. البريد والهاتف داخله يُحجبان: التقديم من الرابط وحده
    ui.html(f'<div class="jobs one">{card(ad, owned, False)}</div><p class="adtext" dir="auto">{escape(redact_contacts(ad["text"]))}</p>')
    st.link_button("تواصل على واتساب للتقديم" if ad["link"].startswith("https://wa.me/") else "التقديم على موقع الشركة", ad["link"], type="primary", on_click=_applied, args=(ad,), width="stretch")
    st.caption("تنتقل إلى رابط الشركة. لا تدفع مالًا مقابل وظيفة.")


def _direct(rows: list, owned: set) -> None:
    """إعلانات الشركات على نواة: لكل منها زر يفتح نصها، فنعرف كم شخصًا قرأها."""
    ui.section("من أصحاب الأعمال مباشرة", "building")
    with st.container(key="direct"):
        for start in range(0, len(rows), 3):
            for box, ad in zip(st.columns(3), rows[start:start + 3]):
                with box, st.container(key=f"ad_{ad['id'].partition(':')[2]}"):
                    ui.html(card(ad, owned, False))
                    if st.button("اقرأ الإعلان وقدّم", key=f"read_{ad['id']}", type="primary", width="stretch"):
                        _opened(ad, owned)
                        _read_ad(ad, owned)
    _count([(int(ad["id"].partition(":")[2]), "seen", "") for ad in rows if not _own_company(ad)])


def spread(rows: list, need: int, gap: int = 5) -> list:
    """أول need إعلانًا بالترتيب نفسه، دون أن تتكرر الشركة قبل مرور gap إعلانات غيرها ما أمكن."""
    rest, out = list(rows), []
    while rest and len(out) < need:
        near = {r["company"] for r in out[-gap:]}
        out.append(rest.pop(next((i for i, r in enumerate(rest) if r["company"] not in near), 0)))
    return out + rest


def closing(ad: dict) -> str:
    if ad["closes"]:
        left = (date.fromisoformat(ad["closes"]) - date.today()).days
        tone = "down" if left <= 7 else "warn" if left <= 21 else "up"
        return ui.pill("تُغلق اليوم" if left == 0 else f"التقديم حتى {_day(ad['closes'])}", tone)
    days = (date.today() - date.fromisoformat(ad["posted"])).days
    return ui.pill("نُشرت اليوم" if days < 1 else "نُشرت أمس" if days == 1 else f"نُشرت {_day(ad['posted'])}، بلا تاريخ إغلاق")


def _chip(name: str) -> str:
    """اسم المهارة بترتيبه الصحيح: «.NET وC#» تنقلب نقطتها وعلامتها داخل السطر العربي بلا عزل."""
    return re.sub(r"[A-Za-z0-9.#+/&][A-Za-z0-9.#+/& -]*", lambda m: f'<bdi dir="ltr">{escape(m.group().rstrip())}</bdi>' + " " * (len(m.group()) - len(m.group().rstrip())), name)


def card(ad: dict, owned: set, apply: bool = True) -> str:
    have, lack = market.match(ad, owned)
    job = future.JOBS.get(future.match_job(ad["title"]) or "")
    chips = "".join(f'<i class="have">✓ <bdi dir="rtl">{_chip(s)}</bdi></i>' for s in have) + "".join(f'<i><bdi dir="rtl">{_chip(s)}</bdi></i>' for s in lack[:max(3, 7 - len(have))])
    more = len(lack) - max(3, 7 - len(have))
    fit = f"<b>عندك {len(have)} من {len(have) + len(lack)}</b> مهارات ذكرها الإعلان" if owned and ad["skills"] else "مهارات ذكرها الإعلان" if ad["skills"] else ""
    trend = ui.pill(" ".join(future.VERDICTS[job["verdict"]][::2][::-1]), future.VERDICTS[job["verdict"]][1]) if job else ""
    need = ("خبرة سنة" if ad["years"] == 1 else "خبرة سنتين" if ad["years"] == 2 else f"خبرة من {ui.counted(ad['years'], 'year')}") if ad["years"] else "لا تشترط خبرة" if ad["years"] == 0 else adskills.LEVELS[ad["level"]] if ad["level"] else ""
    where = "، ".join(x for x in (_country(ad["country"]), ad["city"]) if x)
    own, star = ad["board"] == OWN, ad.get("star")
    badge = (ui.pill("إعلان مميز", "warn") if star else "") + (ui.pill("شركة موثّقة" if ad["verified"] else "نشره صاحب العمل", "up" if ad["verified"] else "") if own else "")
    return (f'<div class="job opening{" star" if star else ""}"><div class="job-head"><b dir="auto">{escape(ad["title"])}</b></div><small><bdi>{escape(ad["company"])}</bdi> · <bdi>{escape(where)}</bdi></small>'
            f'<div class="tags">{badge}{closing(ad)}{ui.pill(need) if need else ""}{trend}</div>'
            + (f'<p class="fit">{fit}</p><div class="asks">{chips}{f"<i>+{more}</i>" if more > 0 else ""}</div>' if fit else "")
            + (f'<div class="row"><span></span><a class="apply" href="{escape(ad["link"])}" target="_blank" rel="noopener nofollow">التقديم على موقع الشركة</a></div>' if apply else "") + "</div>")


def _picked(key: str) -> None:
    st.session_state[f"{key}_kept"] = st.session_state[key]


def _keep(key: str, known, first: str) -> None:
    """يثبّت اختيار الزائر: وصول وظائف جديدة يغيّر أعداد القائمة، فتعيدها المكتبة إلى أولها بلا هذا."""
    value = st.session_state.get(f"{key}_kept", st.session_state.get(key, first) if f"{key}_seen" not in st.session_state else first)
    st.session_state[key] = value if not value or known[value] else ""
    st.session_state[f"{key}_seen"] = True


def figures(rows: list) -> str:
    soon = (date.today() + timedelta(days=14)).isoformat()
    items = ((f"{len(rows):,}", "وظيفة مفتوحة الآن"), (f"{len({r['company'] for r in rows}):,}", "شركة وجهة"), (f"{sum(r['level'] == 'entry' for r in rows):,}", "تناسب حديثي التخرج"),
             (f"{sum(bool(r['closes']) and r['closes'] <= soon for r in rows):,}", "تُغلق خلال أسبوعين"))
    return '<div class="stats">' + "".join(f'<div class="stat"><b>{n}</b><span>{t}</span></div>' for n, t in items) + "</div>"


def page() -> None:
    running, rows = market.start(), openings()
    if not rows:
        if running:
            ui.html('<div class="card pad empty"><h3>نجمع الوظائف الآن لأول مرة</h3><p>نقرأ صفحات التوظيف الرسمية للشركات. ستظهر الوظائف هنا وحدها خلال دقيقة أو دقيقتين.</p></div>')
            _gathering(0)
        else:
            ui.html('<div class="card pad empty"><h3>مصادر الوظائف لا ترد الآن</h3><p>نعيد المحاولة تلقائيًا خلال دقائق. ويمكنك حتى ذلك الحين تصفح الوظائف عن بُعد.</p></div>')
        return
    ui.html(figures(rows))
    if "market_skills" not in st.session_state:
        st.session_state["market_skills"] = _mine()
    st.multiselect("مهاراتك، لنرتب الوظائف الأقرب إليك", adskills.NAMES, key="market_skills", placeholder="اختر ما تعرفه، مثل: Excel، خدمة العملاء")
    owned = set(st.session_state["market_skills"])
    craft = crafts.all_crafts().get(st.session_state.get("craft_words"))
    if craft:
        rows = crafts.openings(craft, rows)
        a, b = st.columns([4, 1], vertical_alignment="center")
        a.info(f"تعرض الآن وظائف «{craft['name']}» وحدها، في كل الدول.")
        b.button("اعرض الكل", key="craft_clear", width="stretch", on_click=lambda: st.session_state.pop("craft_words", None))
    places, fields = Counter(r["country"] for r in rows), Counter(r["field"] for r in rows)
    _keep("market_place", places, "eg")  # نبدأ بمصر، والزائر يغيّرها
    _keep("market_field", fields, "")
    junior = st.toggle("مناسبة لحديثي التخرج فقط", key="market_junior")
    a, b, c, d = st.columns([2, 3, 2, 3])
    place = a.selectbox("الدولة", ["", *(k for k, _ in places.most_common())], format_func=lambda k: f"{_country(k)} ({places[k]:,})" if k else "كل الدول", key="market_place", on_change=_picked, args=("market_place",))
    field = b.selectbox("المجال", ["", *(k for k in adskills.FIELDS if fields[k])], format_func=lambda k: f"{adskills.FIELDS[k]} ({fields[k]:,})" if k else "كل المجالات", key="market_field", on_change=_picked, args=("market_field",))
    level = c.selectbox("الخبرة", list(LEVELS), format_func=LEVELS.get, key="market_level", disabled=junior)
    level = "entry" if junior else level
    word = d.text_input("ابحث بالإنجليزية أو باسم الشركة", placeholder="accountant, Cairo, SGS", key="market_word", max_chars=80).lower().split()
    found = [r for r in rows if (not place or r["country"] == place) and (not field or r["field"] == field) and (level == "all" or r["level"] == level)
             and all(w in f"{r['title']} {r['company']} {r['city']}".lower() for w in word)]
    left, right = st.columns([3, 3], vertical_alignment="center")
    sort = right.segmented_control("الترتيب", list(SORTS), default="fit" if owned else "new", format_func=SORTS.get, key=f"market_sort_{bool(owned)}", label_visibility="collapsed") or "new"
    if sort == "fit":
        found.sort(key=lambda r: (not r.get("star"), -len(market.match(r, owned)[0]), len(market.match(r, owned)[1])))
    elif sort == "closing":
        found.sort(key=lambda r: r["closes"] or "9999")
    with left:
        ui.html(f'<p class="sub">{ui.counted(len(found), "ad") if found else "لا وظائف"} بهذه الاختيارات.</p>')
    if not found:
        st.info("وسّع البحث: أزل الدولة أو المجال، أو جرّب كلمة إنجليزية أقصر.")
    else:
        if owned:
            gap(found, owned)
        picked = (place, field, level, tuple(word), sort)
        if st.session_state.get("market_view") != picked:
            st.session_state.update(market_view=picked, market_shown=PAGE)
        shown = st.session_state["market_shown"]
        own, rest = [r for r in found if r["board"] == OWN], [r for r in found if r["board"] != OWN]
        if own:
            _direct(own[:shown], owned)
            if rest:
                ui.section("من صفحات توظيف الشركات", "file")
        if sort == "new":
            rest = spread(rest, shown)
        ui.html('<div class="jobs">' + "".join(card(r, owned) for r in rest[:shown]) + "</div>")
        if max(len(own), len(rest)) > shown:
            st.button(f"اعرض المزيد ({max(len(own) - shown, 0) + max(len(rest) - shown, 0):,})", key="market_more", on_click=lambda: st.session_state.update(market_shown=shown + PAGE), width="stretch")
    if running:
        _gathering(len(rows))
    when = market.updated()[0]
    st.caption((f"آخر تحديث: {views.ago(when)}. " if when else "") + f"المصدر صفحات التوظيف الرسمية للشركات، والتقديم عليها مباشرة. نخفي ما انتهى موعده، وما زاد عمره على {market.MAX_AGE} يومًا بلا تاريخ إغلاق. "
               "المجال والمهارات نستخرجها آليًا من نص الإعلان، فراجع الإعلان نفسه قبل التقديم. ولا تدفع مالًا مقابل وظيفة. في إعلانات أصحاب الأعمال على نواة نعدّ مرات الفتح والضغط ومهارات من فتحوها أرقامًا مجمعة، ولا نحفظ من هم.")


def gap(found: list, owned: set) -> None:
    """أكثر المهارات التي تطلبها هذه الوظائف وليست عند الطالب، ومعها أين يتعلمها."""
    near = [r for r in found if market.match(r, owned)[0]] or found
    lack = Counter(s for r in near for s in market.match(r, owned)[1] if s not in adskills.SOFT and s != "اللغة العربية").most_common(3)
    if not lack:
        return
    links = lambda s: "".join(f'<a href="{escape(u)}" target="_blank" rel="noopener">{escape(n)}</a>' for n, u in paths.course_links(s, adskills.SKILLS[s][0]))
    ui.html(f'<div class="gap"><h3>تعلّم هذه أولًا</h3><p>أكثر ما ينقصك في {ui.counted(len(near), "ad")} قريبة منك.</p><div class="gaps">' + "".join(
        f'<div class="learn"><b>{escape(s)}</b><span>في {ui.counted(n, "ad")}</span><div><span>دورات في</span>{links(s)}</div></div>' for s, n in lack) + "</div></div>")


# ---------- نبض السوق ----------
def bars(items: list, total: int, unit: str = "") -> str:
    top = max((n for _, n in items), default=1)
    return '<div class="bars pulse">' + "".join(
        f'<div><span>{escape(name)}</span><i><em style="width:{n / top * 100:.0f}%"></em></i><b>{n:,}{f" <small>{n / total * 100:.0f}%</small>" if total else ""}</b></div>' for name, n in items) + "</div>"


def pulse_page() -> None:
    market.start()
    rows = openings()
    if not rows:
        ui.html('<div class="card pad empty"><h3>لا بيانات بعد</h3><p>يُحسب نبض السوق من الوظائف المفتوحة، ويظهر هنا بعد اكتمال جمعها.</p></div>')
        return
    places, fields = Counter(r["country"] for r in rows), Counter(r["field"] for r in rows)
    a, b = st.columns(2)
    place = a.selectbox("الدولة", ["", *(k for k, _ in places.most_common())], format_func=lambda k: _country(k) if k else "كل الدول العربية المرصودة", key="pulse_place")
    field = b.selectbox("المجال", ["", *(k for k in adskills.FIELDS if fields[k])], format_func=lambda k: adskills.FIELDS[k] if k else "كل المجالات", key="pulse_field")
    chosen = [r for r in rows if (not place or r["country"] == place) and (not field or r["field"] == field)]
    if not field and fields["hospitality"] > len(rows) * .2:
        if st.toggle("بدون السياحة والفنادق والمطاعم", key="pulse_no_hotels", help="سلاسل الفنادق تنشر إعلانات كثيرة في مصادرنا، فتغطي على بقية المجالات."):
            chosen = [r for r in chosen if r["field"] != "hospitality"]
    now = market.pulse(chosen)
    if not chosen:
        st.info("لا وظائف مفتوحة بهذه الاختيارات الآن.")
        return
    ui.html(figures(chosen))
    left, right = st.columns([3, 2], gap="large")
    with left:
        ui.section("المهارات الأكثر طلبًا الآن", "radar")
        if now["read"] >= 10:
            ui.html(bars(now["skills"][:15], now["read"]) + f'<p class="sub">النسبة من {now["read"]:,} إعلان قرأنا مهامه ومتطلباته.</p>')
        else:
            st.info("عدد الإعلانات المقروءة أقل من 10، فلا نرتب المهارات حتى يكتمل العدد.")
        if now["read"] >= 10 and now["soft"]:
            ui.section("مهارات شخصية يذكرها أصحاب العمل", "file")
            ui.html(bars(now["soft"][:5], now["read"]))
    with right:
        ui.section("أين الوظائف؟", "building")
        if not place:
            ui.html(bars([(_country(k), n) for k, n in now["countries"]], 0))
        if not field:
            ui.html(bars([(adskills.FIELDS[k], n) for k, n in now["fields"]], 0))
    weeks = market.weekly()
    if len(weeks) >= 4:
        ui.section("وظائف جديدة كل أسبوع", "route")
        st.bar_chart({"وظائف جديدة": {w: n for w, n in weeks}}, height=240)
    boards = Counter(r["board"] for r in chosen)
    names = {**{f"{k}:{c}": n for k, c, n in [*market.BOARDS, market.RELIEF]}, OWN: "نواة"}
    first, size = boards.most_common(1)[0]
    ui.html(f'<div class="answer warn"><small>كيف تقرأ هذه الأرقام؟</small><b>هذا ما رصدناه، وليس السوق كله</b><span>عدد جهات التوظيف المرصودة هنا: {len(boards)}، كلها تنشر وظائفها في واجهات عامة. أكبرها {escape(names.get(first, first))} '
            f'بنسبة {size / len(chosen) * 100:.0f}% من هذه الاختيارات. الشركات الصغيرة والحكومة غير ممثلة.'
            + ("" if len(weeks) >= 4 else " اتجاه الصعود والهبوط يظهر بعد 4 أسابيع من الجمع.") + "</span></div>")
    st.caption("المهارة تُحسب مرة واحدة لكل إعلان ذكرها في المهام أو المتطلبات، ولا نقرأ تعريف الشركة ومزاياها وصيغة التقديم. لا نعرض متوسط أجور لأن هذه المصادر لا تعطي الأجر في خانة منتظمة.")


def teaser(limit: int = 3) -> list:
    """وظائف للرئيسية: واحدة من كل مجال، والمناسبة لحديثي التخرج أولًا."""
    rows = sorted(openings(), key=lambda r: r["level"] != "entry")
    picked = {}
    for r in rows:
        picked.setdefault(r["field"], r)
    return [{"title": r["title"], "company": r["company"], "place": _country(r["country"])} for r in list(picked.values())[:limit]]
