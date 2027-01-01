"""صفحة «اختر طريقك»: أربعة أبواب، منها الحرف والمهن الفنية. المحتوى في engine/crafts.py."""
from html import escape

import streamlit as st

import ui
import views
from engine import crafts, market, paths

KEYS = ("road", "craft", "craft_family")


def _take(road: str) -> None:
    st.session_state.pop("craft", None)
    views.go("school", road=road)


def _open(craft: str | None) -> None:
    views.go("school", craft=craft)


def doors(key: str) -> None:
    """الأبواب الأربعة بالحجم نفسه: لا باب أعلى من باب."""
    now = st.session_state.get("road") if key == "page" else None
    with st.container(key=f"doors_{key}"):
        for column, (road, (name, who, back, ink)) in zip(st.columns(4), crafts.ROADS.items()):
            with column, st.container(key=f"tap_road_{key}_{road}"):
                ui.html(f'<div class="road{" on" if road == now else ""}" style="--back:{back};--ink:{ink}"><b>{escape(name)}</b><span>{escape(who)}</span></div>')
                st.button(f"{name}{' (مفتوح)' if road == now else ''}", key=f"road_{key}_{road}", on_click=_take, args=(road,))


def render() -> None:
    views.banner("اختر طريقك", "أربع بدايات، وكلها توصل إلى مهنة لها سوق. ابدأ من حيث أنت الآن.", "01")
    doors("page")
    road, craft = st.session_state.get("road"), crafts.all_crafts().get(st.session_state.get("craft"))
    if road == "general":
        views.after_school()
    elif craft and road:
        one(craft)
    elif road in crafts.WAYS:
        ways(road)
    else:
        figures()


def _links(keys: tuple) -> str:
    return "، ".join(f'<a href="{escape(crafts.SOURCES[k][2])}" target="_blank" rel="noopener">{escape(crafts.SOURCES[k][0])}</a>' for k in keys)


def figures() -> None:
    p = crafts.picture()
    views.title("لماذا الحرف والمهن الفنية هنا؟", "")
    ui.html('<div class="stats">' + "".join(f'<div class="stat"><b>{n}</b><span>{t}</span></div>' for n, t in (
        (f"{p['workers'] / 1e6:.1f} مليون", f"يعملون في الحرف وتشغيل الآلات في مصر، نحو {p['share'] * 100:.0f}% من العاملين في بيانات آفاق"),
        (f"{p['up']} من {p['told']}", "مجموعة حرفية وفنية لها توقع في مصر تنمو أسرع من المتوسط حتى 2030"),
        (f"{p['low']} من {p['all']}", "مهنة حرفية وفنية تأثير الذكاء الاصطناعي التوليدي عليها ضعيف جدًا"))) + "</div>")
    st.caption("أرقام مصر من منصة آفاق (وزارة التخطيط)، وتوقعاتها من بيانات 2020–2023. وتأثير الذكاء الاصطناعي من مؤشر منظمة العمل الدولية 2025.")


def ways(road: str) -> None:
    views.title({"prep": "ثلاث طرق بعد الإعدادية", "diploma": "ثلاث طرق بعد الدبلوم", "craft": "ثلاث خطوات لصاحب الحرفة"}[road], "")
    ui.html('<div class="ways">' + "".join(
        f'<div><h3>{escape(name)}</h3><p>{escape(text)}</p>' + (f"<small>المصدر: {_links(keys)}</small>" if keys else "") + "</div>" for name, text, keys in crafts.WAYS[road]) + "</div>")
    if road == "prep":
        st.warning("قبل أن تدفع لمركز خاص يحمل اسم «التدريب التطبيقي التكنولوجي»: كانت هذه المراكز متوقفة في أكتوبر 2026 وعودتها مشروطة. اسأل مصلحة الكفاية الإنتاجية عن المركز بالاسم.")
        ui.html(f'<p class="sub">{_links(("private",))}</p>')
    st.caption("الشروط والنسب تتغير كل سنة. راجع الجهة نفسها قبل التقديم.")
    views.title("12 حرفة نبدأ بها", "افتح حرفة لترى الطلب والأجر، ويوم العمل، والمهارة التي ترفع سعرك")
    family = st.segmented_control("النوع", ["", *crafts.FAMILY], default="", key="craft_family", format_func=lambda k: crafts.FAMILY.get(k, "الكل"), label_visibility="collapsed") or ""
    tiles([c for c in crafts.all_crafts().values() if family in ("", c["family"])])
    figures()


def tiles(found: list) -> None:
    for start in range(0, len(found), 3):
        for column, craft in zip(st.columns(3), found[start:start + 3]):
            n = crafts.numbers(craft)
            word, tone = n["forecast"] or ("لا توقع منشور لها", "none")
            with column, st.container(key=f"tap_craft_{craft['id']}"):
                ui.html(f'<div class="tile"><b>{escape(craft["name"])}</b><span><i class="dot-{tone}"></i>{escape(word)}{" في مصر" if n["forecast"] else ""}</span></div>')
                st.button(f"افتح {craft['name']}", key=f"craft_{craft['id']}", on_click=_open, args=(craft["id"],))


def _jobs(craft: dict) -> None:
    views.go("board", board_tab=views.LOCAL, market_place_kept="", market_field_kept="", craft_words=craft["id"])


def one(craft: dict) -> None:
    n, job = crafts.numbers(craft), craft["job"]
    st.button("كل الحرف", key="all_crafts", type="tertiary", icon=":material/arrow_forward:", on_click=_open, args=(None,))
    ui.html(f'<header class="craft-title"><h1>{escape(craft["name"])}</h1>{ui.pill(crafts.FAMILY[craft["family"]], "")}<p>{escape(job["what"])}</p></header>')
    out = [("الطلب في مصر حتى 2030", n["forecast"][0] if n["forecast"] else "لا توقع منشور", n["forecast"][1] if n["forecast"] else "none"),
           ("متوسط الأجر الشهري في 2023", f"{n['wage']:,} جنيه" if n["wage"] else "لا رقم منشور", ""), ("يعملون بها في مصر", f"{n['workers']:,}" if n["workers"] else "لا رقم منشور", ""),
           ("تأثير الذكاء الاصطناعي", n["ai"] or "لا رقم منشور", "")]
    ui.html('<div class="nums four">' + "".join(f'<div><b>{f"<i class=dot-{tone}></i>" if tone else ""}{escape(value)}</b><span>{escape(label)}</span></div>' for label, value, tone in out) + "</div>")
    st.caption(f"أرقام مصر لمجموعة «{n['group']}» كلها، من منصة آفاق. التوقع من بيانات 2020–2023، والأجور تغيّرت بعد 2023، وصاحب الورشة دخله غير أجر العامل."
               + (" هذه المجموعة تتراجع في مصر، فلا تدخلها بالتنفيذ وحده: أضف مهارة من الأسفل." if n["forecast"] and n["forecast"][1] == "down" else ""))
    left, right = st.columns([3, 2], gap="large")
    with left:
        ui.html(f'<dl class="facts craft"><dt>يوم العمل</dt><dd>{escape(craft["day"])}</dd><dt>العدة الأولى</dt><dd>{escape(craft["kit"])}</dd>'
                f'<dt>السلامة أولًا</dt><dd class="safe">{escape(craft["safe"])}</dd><dt>أول عمل تثبت به نفسك</dt><dd>{escape(craft["first"])}</dd></dl>')
    with right:
        ui.html("<h2>أضف مهارة ترفع سعرك</h2>")
        for name, why, goal in craft["plus"]:
            ui.html(f'<div class="learn"><b>{escape(craft["name"])} + {escape(name)}</b><p>{escape(why)}</p></div>')
            st.button(f"ابنِ طريقي في {paths.PATHS[goal]['name']}", key=f"plus_{craft['id']}_{goal}", on_click=views.go, args=("path",), kwargs={"goal": goal}, width="stretch")
    market.start()
    live = crafts.openings(craft, market.ads())
    a, b = st.columns(2)
    if live:
        a.button(f"وظائف مفتوحة الآن ({len(live):,})", key="craft_jobs", type="primary", width="stretch", on_click=_jobs, args=(craft,))
    b.button("كل مهارات المهنة وبياناتها الدولية", key="craft_more", width="stretch", on_click=views.go, args=("guide",), kwargs={"job": job["id"]})
    workshop(craft)
    st.caption("يوم العمل والعدة والسلامة والمهارة المضافة كتبتها نواة ولم يراجعها ممارسون بعد، ولا تغني عن تدريب على يد محترف.")


def workshop(craft: dict) -> None:
    with st.container(key="workshop"):
        ui.html("<h2>لو فتحت ورشتك: كم عملًا في الشهر يكفي؟</h2>")
        a, b, c, d = st.columns(4)
        start = a.number_input("تكلفة البداية (عدة ومقدم وخامات)", 0, 5_000_000, 0, 1000, key="shop_start")
        monthly = b.number_input("مصاريف الشهر (إيجار وكهرباء ومساعد)", 0, 1_000_000, 0, 500, key="shop_month")
        price = c.number_input("متوسط سعر العمل الواحد", 0, 1_000_000, 0, 50, key="shop_price")
        cost = d.number_input("خامات العمل الواحد ومواصلاته", 0, 1_000_000, 0, 50, key="shop_cost")
        if not price or not (monthly or start):
            ui.html('<p class="sub">اكتب أرقامك أنت. اسأل 3 أصحاب ورش قبل أن تكتبها، فلا نضع لك أرقامًا من عندنا.</p>')
            return
        found = crafts.break_even(start, monthly, price, cost)
        if not found:
            st.error("السعر لا يغطي الخامات والمواصلات. ارفع السعر أو قلل التكلفة قبل أي خطوة.")
            return
        ui.html(f'<div class="answer"><small>قبل أن تكسب لنفسك جنيهًا</small><b>{found[0]:,} عملًا في الشهر</b><span>تغطي مصاريف الورشة وحدها.'
                + (f" ولتسترد تكلفة البداية خلال سنة تحتاج {found[1]:,} عملًا في الشهر." if start else "") + " أضف فوقها راتبك وشهورًا يقل فيها الشغل.</span></div>")
