"""صفحة «اختر طريقك»: أربعة أبواب، منها الحرف والمهن الفنية. المحتوى في engine/crafts.py، والرسومات في engine/craft_art.py."""
import re
from html import escape

import streamlit as st

import guide
import ui
import views
from engine import art, atlas, craft_art, crafts, market

KEYS = ("road", "craft", "craft_family")


def _take(road: str) -> None:
    st.session_state.pop("craft", None)
    views.go("school", road=road)


def _open(craft: str | None) -> None:
    views.go("school", craft=craft)


def _art(key: str, tone: str = "") -> str:
    return ui.picture(craft_art.draw(key, tone), "art")


def doors(key: str) -> None:
    """الأبواب الأربعة بالحجم نفسه: لا باب أعلى من باب."""
    with st.container(key=f"grid_doors_{key}"):
        for road, (name, who, *_) in crafts.ROADS.items():
            with st.container(key=f"tap_road_{key}_{road}"):
                ui.html(f'<div class="field" style="background:{craft_art.back(road)};color:{craft_art.ink(road)}"><b>{escape(name)}</b><span>{escape(who)}</span>{_art(road)}</div>')
                st.button(name, key=f"road_{key}_{road}", on_click=_take, args=(road,))


def render() -> None:
    road, craft = st.session_state.get("road"), crafts.all_crafts().get(st.session_state.get("craft"))
    if road not in crafts.ROADS:
        start()
        return
    if craft and road != "general":
        one(craft, road)
        return
    _, _, title, text = crafts.ROADS[road]
    with st.container(key="banner"):
        ui.html(f'<div class="page-title band" style="--back:{craft_art.back(road)};--ink:{craft_art.ink(road)}"><div><h2>{escape(title)}</h2><p>{escape(text)}</p></div>{_art(road)}</div>')
    switch(road)
    views.after_school() if road == "general" else ways(road)


def switch(now: str) -> None:
    with st.container(key="roadswitch"):
        for road, (name, *_) in crafts.ROADS.items():
            st.button(name, key=f"road_page_{road}", type="primary" if road == now else "secondary", on_click=_take, args=(road,))


def start() -> None:
    with st.container(key="roadstage"):
        words, side = st.columns([5, 6], gap="large", vertical_alignment="center")
        with words:
            ui.html('<h1>أربع بدايات، ومهنة واحدة تختارها أنت</h1><p>الشهادة بداية وليست حكمًا. اختر من أين تبدأ، وشاهد الطرق الرسمية والحرف والكليات، وما تقوله الأرقام عن كل طريق.</p>')
        with side:
            ui.inline("nawa_roads", craft_art.roads([(k, v[0]) for k, v in crafts.ROADS.items()]), "roads_art")
    doors("page")
    figures()


def _links(keys: tuple) -> str:
    return "، ".join(f'<a href="{escape(crafts.SOURCES[k][2])}" target="_blank" rel="noopener">{escape(crafts.SOURCES[k][0])}</a>' for k in keys)


def figures() -> None:
    p = crafts.picture()
    ui.html('<h2 class="lead">لماذا الحرف والمهن الفنية هنا؟</h2><div class="stats">' + "".join(f'<div class="stat"><b>{n}</b><span>{t}</span></div>' for n, t in (
        (f"{p['workers'] / 1e6:.1f} مليون", f"يعملون في الحرف وتشغيل الآلات في مصر، نحو {p['share'] * 100:.0f}% من العاملين في بيانات آفاق"),
        (f"{p['up']} من {p['told']}", "مجموعة حرفية وفنية لها توقع في مصر تنمو أسرع من المتوسط حتى 2030"),
        (f"{p['low']} من {p['all']}", "مهنة حرفية وفنية تأثير الذكاء الاصطناعي التوليدي عليها ضعيف جدًا"))) + "</div>")
    st.caption("أرقام مصر من منصة آفاق (وزارة التخطيط)، وتوقعاتها من بيانات 2020–2023. وتأثير الذكاء الاصطناعي من مؤشر منظمة العمل الدولية 2025.")


def ways(road: str) -> None:
    number = lambda i: f"<i>{i}</i>" if road == "craft" else ""  # خطوات مرتبة لصاحب الحرفة، واختيارات لغيره
    ui.html(f'<h2 class="lead">{"ثلاث خطوات بالترتيب" if road == "craft" else "ثلاث طرق"}</h2><div class="ways" style="--back:{craft_art.back(road)};--ink:{craft_art.ink(road)}">' + "".join(
        f'<div><header>{number(i)}<h3>{escape(name)}</h3>{_art(icon, road)}</header><p>{escape(text)}</p>' + (f"<small>المصدر: {_links(keys)}</small>" if keys else "") + "</div>"
        for i, (icon, name, text, keys) in enumerate(crafts.WAYS[road], 1)) + "</div>")
    if road == "prep":
        ui.html('<div class="heed"><b>قبل أن تدفع لمركز خاص</b><p>مراكز «التدريب التطبيقي التكنولوجي» الخاصة كانت متوقفة في أكتوبر 2026، وعودتها مشروطة. اسأل مصلحة الكفاية الإنتاجية عن المركز بالاسم. '
                f'<small>{_links(("private",))}</small></p></div>')
    st.caption("الشروط والنسب تتغير كل سنة. راجع الجهة نفسها قبل التقديم.")
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    with left:
        ui.html('<h2 class="lead">12 حرفة نبدأ بها</h2><p class="sub">افتح حرفة لترى الطلب والأجر، ويوم العمل، والمهارة التي ترفع سعرك.</p>')
    with right:
        family = st.segmented_control("النوع", ["", *crafts.FAMILY], default="", key="craft_family", format_func=lambda k: crafts.FAMILY.get(k, "الكل"), label_visibility="collapsed") or ""
    tiles([c for c in crafts.all_crafts().values() if family in ("", c["family"])])
    ui.html(f'<div class="legend dark"><span>{guide.dot("up")}تنمو أسرع من المتوسط في مصر</span><span>{guide.dot("slow")}نمو بطيء</span><span>{guide.dot("down")}تتراجع</span><span>{guide.dot("none")}لا توقع منشور</span></div>')
    figures()


def tiles(found: list) -> None:
    with st.container(key="grid_crafts"):
        for craft in found:
            word, tone = crafts.numbers(craft)["forecast"] or ("لا توقع منشور", "none")
            with st.container(key=f"tap_craft_{craft['id']}"):
                ui.html(f'<div class="field" style="background:{craft_art.back(craft["id"])};color:{craft_art.ink(craft["id"])}"><b>{escape(craft["name"])}</b><em>{guide.dot(tone)}{escape(word)}</em>{_art(craft["id"])}</div>')
                st.button(f"افتح {craft['name']}", key=f"craft_{craft['id']}", on_click=_open, args=(craft["id"],))


def _jobs(craft: dict) -> None:
    views.go("board", board_tab=views.LOCAL, market_place_kept="", market_field_kept="", craft_words=craft["id"])


def one(craft: dict, road: str) -> None:
    n, job = crafts.numbers(craft), craft["job"]
    market.start()
    live = crafts.openings(craft, market.ads())
    with st.container(key="jobstage"):
        st.button(f"{crafts.ROADS[road][0]}: كل الحرف", key="all_crafts", type="tertiary", icon=":material/arrow_forward:", on_click=_open, args=(None,))
        words, side = st.columns([3, 2], gap="large", vertical_alignment="center")
        with words:
            ui.html(f'<header class="job-title"><h1>{escape(craft["name"])}</h1>{ui.pill("حرفة " + crafts.FAMILY[craft["family"]], "")}<p>{escape(job["what"])}</p></header>')
            with st.container(key="craft_actions"):
                if live:
                    st.button(f"وظائف مفتوحة الآن ({len(live):,})", key="craft_jobs", type="primary", on_click=_jobs, args=(craft,))
                st.button("كل مهاراتها وبياناتها الدولية", key="craft_more", on_click=views.go, args=("guide",), kwargs={"job": job["id"]})
        with side:
            ui.html(f'<div class="medal">{ui.picture(craft_art.medal(craft["id"]), "")}</div>')
    egypt = f"لمجموعة «{escape(n['group'])}»"
    word, tone = n["forecast"] or ("لا توقع منشور", "none")
    ui.html('<div class="facts">' + guide.fact("الطلب في مصر حتى 2030", guide.dot(tone) + word, egypt + ("، من بيانات 2020 إلى 2023" if n["forecast"] else ""), "#CFEBE4")
            + guide.fact("متوسط الأجر الشهري", f"{n['wage']:,} جنيه" if n["wage"] else "لا رقم منشور", "في 2023، وتغيّر بعدها. ودخل صاحب الورشة غير أجر العامل.", "#FFE3B8")
            + guide.fact("يعملون بها في مصر", f"{n['workers']:,}" if n["workers"] else "لا رقم منشور", egypt, "#CFE3FB")
            + guide.fact("تأثير الذكاء الاصطناعي", n["ai"] or "لا رقم منشور", "أغلب المهام تحتاج يدًا وحضورًا", "#E5DBFA") + "</div>")
    if tone == "down":
        ui.html('<div class="heed"><b>هذه المجموعة تتراجع في مصر</b><p>لا تدخلها بالتنفيذ وحده. أضف مهارة ترفع سعرك، واسأل ورشتين في محافظتك عن الشغل قبل أن تقرر.</p></div>')
    ui.html('<h2 class="lead">يوم في الشغل</h2><ol class="day">' + "".join(f"<li>{escape(s)}</li>" for s in craft["steps"]) + "</ol>")
    kit = "".join(f"<li>{escape(k)}</li>" for k in re.split("، و?", craft["kit"]))
    ui.html(f'<div class="trio"><div style="background:#DDEFC4"><h3>العدة الأولى</h3><ul>{kit}</ul></div><div style="background:#FFD9CC"><h3>السلامة أولًا</h3><p>{escape(craft["safe"])}</p></div>'
            f'<div style="background:#CFEBE4"><h3>أول عمل تثبت به نفسك</h3><p>{escape(craft["first"])}</p></div></div>')
    plus(craft)
    workshop()
    st.caption("أرقام مصر من منصة آفاق، وتأثير الذكاء الاصطناعي من منظمة العمل الدولية. يوم الشغل والعدة والسلامة والمهارة المضافة كتبتها نواة ولم يراجعها ممارسون بعد، ولا تغني عن تدريب على يد محترف.")


def plus(craft: dict) -> None:
    """الحرفة + مهارة: دائرتا «المهن الهجينة» نفسها."""
    with st.container(key="venn"):
        words, side = st.columns([5, 6], gap="large", vertical_alignment="center")
        with words:
            ui.html("<h2>أضف مهارة ترفع سعرك</h2>")
            options = range(len(craft["plus"]))
            at = (st.segmented_control("المهارة", options, default=0, key=f"plus_pick_{craft['id']}", format_func=lambda i: craft["plus"][i][1], label_visibility="collapsed") or 0) if len(options) > 1 else 0
            name, short, why, _, goal = craft["plus"][at]
            ui.html(f"<p><b>{escape(name)}:</b> {escape(why)}</p>")
            goal = atlas.by_english(goal)
            st.button(f"ابنِ طريقي إلى {goal['ar']}", key=f"plus_{craft['id']}_{at}", type="primary", on_click=views.go, args=("path",), kwargs={"goal": goal["id"]})
        with side:
            ui.inline("nawa_venn", art.venn(craft["name"], short, list(craft["plus"][at][3])), f"venn_{craft['id']}_{at}")


def workshop() -> None:
    with st.container(key="workshop"):
        ui.html("<h2>لو فتحت ورشتك: كم عملًا في الشهر يكفي؟</h2><p>اكتب أرقامك أنت بعد أن تسأل 3 أصحاب ورش. لا نضع لك أرقامًا من عندنا.</p>")
        form, side = st.columns([3, 2], gap="large", vertical_alignment="center")
        with form:
            a, b = st.columns(2)
            start = a.number_input("تكلفة البداية: عدة ومقدم وخامات", 0, 5_000_000, 0, 1000, key="shop_start")
            monthly = b.number_input("مصاريف الشهر: إيجار وكهرباء ومساعد", 0, 1_000_000, 0, 500, key="shop_month")
            price = a.number_input("متوسط سعر العمل الواحد", 0, 1_000_000, 0, 50, key="shop_price")
            cost = b.number_input("خامات العمل الواحد ومواصلاته", 0, 1_000_000, 0, 50, key="shop_cost")
        found = crafts.break_even(start, monthly, price, cost) if price and (monthly or start) else ()
        with side:
            if found == ():
                ui.html('<div class="count"><b>؟</b><span>املأ الخانات لترى العدد</span></div>')
            elif not found:
                ui.html('<div class="count bad"><b>خسارة</b><span>السعر لا يغطي الخامات والمواصلات. ارفع السعر أو قلل التكلفة قبل أي خطوة.</span></div>')
            else:
                ui.html(f'<div class="count"><b>{found[0]:,}</b><span>عملًا في الشهر تغطي مصاريف الورشة</span>'
                        + (f"<p>و<strong>{found[1]:,}</strong> عملًا في الشهر تسترد تكلفة البداية خلال سنة.</p>" if start else "") + "<p>أضف فوقها راتبك، وشهورًا يقل فيها الشغل.</p></div>")
