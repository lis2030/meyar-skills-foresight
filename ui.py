"""مكوّنات الواجهة (HTML/SVG والرسوم). كل نص متغير يمر عبر escape."""
import re
from base64 import b64encode
from html import escape

import plotly.graph_objects as go
import streamlit as st

import config
from engine import brand
from engine.common import contains_term, isolate_numbers, match_key

C = config.COLORS
FONT = "Cairo, Segoe UI, Tahoma, Arial, sans-serif"
CATEGORY_TONE = {"صاعدة بقوة": "up", "نمو مستقر": "warn", "معرضة للتشبع": "", "منحسرة": "down"}
CATEGORY_COLOR = {"صاعدة بقوة": C["green"], "نمو مستقر": C["amber"], "معرضة للتشبع": C["slate"], "منحسرة": C["red"]}
PRIORITY_TONE = {"عالية": "down", "متوسطة": "warn", "عادية": "info", "غير مقيسة": ""}

_ICONS = {
    "radar": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M12 12l6-6"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    "file": '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>',
    "route": '<circle cx="6" cy="19" r="2"/><circle cx="18" cy="5" r="2"/><path d="M8 19h8a3 3 0 000-6H9a3 3 0 010-6h7"/>',
    "layers": '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/>',
    "spark": '<path d="M12 3l2.2 6.3L21 12l-6.8 2.7L12 21l-2.2-6.3L3 12l6.8-2.7z"/>',
    "cap": '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c3 3 9 3 12 0v-5M22 9v6"/>',
    "bag": '<rect x="3" y="8" width="18" height="12" rx="2"/><path d="M8 8V5h8v3M3 13h18"/>',
    "building": '<path d="M3 21h18M5 21V10M19 21V10M9 21V10M15 21V10M2 10l10-7 10 7z"/>',
    "alert": '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17h.01"/>',
}


def _svg_img(svg: str, size: int) -> str:
    # st.html يحذف وسوم SVG المباشرة، لذلك تُضمَّن كصورة
    data = b64encode(svg.encode()).decode()
    return f'<img class="ico" width="{size}" height="{size}" alt="" src="data:image/svg+xml;base64,{data}">'


def picture(svg: str, css: str) -> str:
    """رسم SVG كصورة بحجم يحدده CSS."""
    return f'<img class="{css}" alt="" src="data:image/svg+xml;base64,{b64encode(svg.encode()).decode()}">'


def icon(name: str, size: int = 19) -> str:
    return _svg_img(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{C["teal"]}" '
                    f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{_ICONS[name]}</svg>', size)


def logo(size: int = 46) -> str:
    """الشعار والاسم. يدور الرمز ببطء من ملف CSS، ويتوقف عند من فعّل تقليل الحركة."""
    name = _svg_img(brand.word(), size).replace(f'width="{size}"', f'width="{size * 68 // 64}"')
    return (f'<span class="logo">{_svg_img(brand.mark(), size).replace('class="ico"', 'class="turn"')}'
            + name.replace('class="ico" ', "").replace('alt=""', f'alt="{config.BRAND_NAME}"') + "</span>")


def orbit() -> str:
    """رمز نواة كبيرًا داخل البانر الداكن."""
    return _svg_img(brand.mark(dark=True), 132).replace('class="ico"', 'class="orbit"')


def html(markup: str) -> None:
    st.html(isolate_numbers(markup))


def pill(text, tone: str = "") -> str:
    return f'<span class="pill {tone}">{escape(str(text))}</span>'


def ltr(text) -> str:
    return f'<span class="ltr" dir="ltr">{escape(str(text))}</span>'


_UNITS = {  # مفرد، مثنى، جمع (3-10)، تمييز منصوب (11-99)
    "hour": ("ساعة", "ساعتان", "ساعات", "ساعة"),
    "skill": ("مهارة", "مهارتان", "مهارات", "مهارة"),
    "job": ("مهنة", "مهنتان", "مهن", "مهنة"),
    "ad": ("وظيفة", "وظيفتان", "وظائف", "وظيفة"),
    "day": ("يوم", "يومين", "أيام", "يومًا"),
    "year": ("سنة", "سنتان", "سنوات", "سنة"),
    "month": ("شهر", "شهران", "أشهر", "شهرًا"),
}


def counted(number, unit: str) -> str:
    """العدد مع المعدود حسب قاعدة التمييز العربي."""
    one, two, few, many = _UNITS[unit]
    if number == 1:
        return f"{one} {'واحد' if unit == 'month' else 'واحدة'}"
    if number == 2:
        return two
    last = int(number) % 100
    word = few if 3 <= last <= 10 else many if last >= 11 else one
    return f"{number:,} {word}"


def isolate(text: str) -> str:
    """عزل اتجاه LTR داخل نص عربي عادي (LRI…PDI) حيث لا يمكن استخدام HTML."""
    return f"\u2066{text}\u2069"


_CLICK = """
export default function ({ parentElement, data, setTriggerValue }) {
  const box = parentElement.querySelector('.draw');
  if (box.innerHTML !== data.svg) box.innerHTML = data.svg;
  const open = e => { const g = e.target.closest('[data-id]'); if (g) setTriggerValue('pick', g.dataset.id); };
  box.onclick = open;
  box.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(e); } };
}
"""
_CLICK_CSS = """
.draw { direction:ltr; } svg { width:100%; height:auto; display:block; overflow:visible; }
text { font-family:Cairo, 'Segoe UI', Tahoma, sans-serif; text-anchor:middle; pointer-events:none; }
[data-id] { cursor:pointer; outline:none; } [data-id]:hover, [data-id]:focus-visible { filter:brightness(1.12); }
g[data-id]:hover circle, g[data-id]:focus-visible circle, circle[data-id]:focus-visible, circle[data-id]:hover { stroke:#fff; stroke-width:4; }
.tall { display:none; } @media (max-width:760px) { .wide { display:none; } .tall { display:block; } }
"""


def clickable(name: str, svg: str, key: str, on_pick) -> None:
    """رسم SVG، وكل عنصر فيه data-id يمكن ضغطه. الاختيار في st.session_state[key]["pick"]."""
    st.components.v2.component(name, html='<div class="draw"></div>', css=_CLICK_CSS, js=_CLICK)(key=key, data={"svg": svg}, on_pick_change=on_pick)


def inline(name: str, svg: str, key: str) -> None:
    """رسم فيه نص: يُرسم داخل الصفحة ليأخذ خط المنصة، لا كصورة."""
    st.components.v2.component(name, html='<div class="draw"></div>', css=_CLICK_CSS, js=_CLICK)(key=key, data={"svg": svg})


def section(title: str, icon_name: str) -> None:
    html(f'<div class="section">{icon(icon_name)}<span>{escape(title)}</span></div>')


def render_kpi_card(title, value, delta_text="", delta_type="info", subtitle="") -> str:
    """delta_type: up | warn | down | info. يعيد HTML لتجميع البطاقات في شبكة واحدة."""
    delta = pill(delta_text, delta_type) if delta_text else ""
    return (f'<div class="kpi {delta_type}"><div class="kpi-title">{escape(str(title))}</div>'
            f'<div class="kpi-value">{escape(str(value))}</div>{delta}'
            f'<div class="kpi-sub">{escape(str(subtitle))}</div></div>')


def kpi_row(*cards: str) -> None:
    html(f'<div class="kpi-grid">{"".join(cards)}</div>')


def table(headers: list, rows: list, full: bool = False) -> None:
    """خلايا الصفوف HTML جاهز (استخدم escape/pill/ltr قبل التمرير)."""
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    html(f'<div class="card table-wrap{" full" if full else ""}"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def _marks(tokens: list, terms: list) -> set:
    """أرقام الكلمات التي تطابق أحد المصطلحات، بنفس قاعدة المطابقة في المحرك."""
    found = set()
    for term in terms:
        longest = len(match_key(term).split())
        for size in range(1, longest + 1):
            for start in range(len(tokens) - size + 1):
                span = tokens[start:start + size]
                hit = lambda part: bool(part) and contains_term(match_key(" ".join(part)), term)
                if hit(span) and not hit(span[1:]) and not hit(span[:-1]):
                    found.update(range(start, start + size))
    return found


def highlight_html(text: str, groups: list) -> str:
    """groups: [(tone, [terms])]. النص كله يمر عبر escape."""
    parts = re.split(r"(\s+)", text.strip())
    tokens = parts[::2]
    tone_of = {}
    for tone, terms in groups:
        for index in _marks(tokens, terms):
            tone_of[index] = tone
    out, index = [], 0
    while index < len(tokens):
        tone, end = tone_of.get(index), index
        while tone and tone_of.get(end + 1) == tone:
            end += 1
        chunk = escape("".join(parts[2 * index:2 * end + 1]))
        out.append(f'<mark class="{tone}">{chunk}</mark>' if tone else chunk)
        out.append(escape(parts[2 * end + 1]) if 2 * end + 1 < len(parts) else "")
        index = end + 1
    return "".join(out)


def highlight(title: str, text: str, groups: list) -> None:
    html(f'<div class="card marked"><small>{escape(title)}</small><div>{highlight_html(text, groups)}</div></div>')


def baskets(groups: list) -> None:
    """groups: [(title, tone, [names])]."""
    cards = "".join(
        f'<div class="kpi {tone}"><div class="kpi-title">{escape(title)} ({len(names)})</div><div class="chips">'
        + ("".join(pill(n, tone) for n in names) or "لا يوجد") + "</div></div>"
        for title, tone, names in groups)
    html(f'<div class="kpi-grid baskets">{cards}</div>')


def score(value) -> str:
    """مؤشر الزخم، أو شرطة عند غياب بيانات المجال."""
    return "—" if value is None else f"{value:.1f}"


def first_90_days(phases: list, weekly_hours: int) -> None:
    """أول 13 أسبوعًا من الخطة نفسها، بترتيب مراحلها وساعاتها."""
    left, chips = weekly_hours * 13, ""
    for item in (i for phase in phases for i in phase["skills"]):
        if left <= 0:
            break
        spent = min(left, item["hours"])
        note = counted(spent, "hour") if spent == item["hours"] else f'{spent} من {counted(item["hours"], "hour")}'
        chips += pill(f'{item["skill"]}: {note}', "info")
        left -= spent
    if chips:
        html(f'<div class="kpi up"><div class="kpi-title">هدف أول 90 يومًا: {counted(weekly_hours * 13, "hour")}</div>'
             f'<div class="chips">{chips}</div><div class="kpi-sub">ساعات المهارات تقديرات تصميمية أولية.</div></div>')


def _style(figure: go.Figure, height: int) -> go.Figure:
    figure.update_layout(
        height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=C["navy"], size=15), margin=dict(l=10, r=20, t=50, b=10),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right", title_text="", font=dict(size=15)),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=C["border"], font=dict(family=FONT, color=C["navy"])))
    ticks = dict(family=FONT, color=C["navy"], size=15)
    figure.update_xaxes(showgrid=False, zeroline=False, tickfont=ticks)
    figure.update_yaxes(gridcolor=C["border"], zeroline=False, tickfont=ticks)
    return figure


def momentum_chart(data) -> go.Figure:
    ordered = data.iloc[::-1]
    figure = go.Figure()
    for category, color in CATEGORY_COLOR.items():
        part = ordered[ordered["التصنيف"] == category]
        figure.add_bar(x=part["مؤشر الزخم"], y=part["المجال"], orientation="h", name=category, marker_color=color,
                       text=part["مؤشر الزخم"].map("{:.1f}".format), textposition="outside", cliponaxis=False, constraintext="none",
                       hovertemplate="%{y}<br>الزخم: %{x:.1f}<extra></extra>")
    # اتجاه RTL: أسماء المجالات يمينًا بمحاذاة العنوان، والأعمدة تمتد نحو اليسار
    figure.update_yaxes(categoryorder="array", categoryarray=list(ordered["المجال"]), side="right",
                        ticklabelstandoff=8, automargin=True)
    figure.update_layout(bargap=0.3, barcornerradius=5)
    figure.update_xaxes(range=[110, 0])
    figure.update_traces(textfont=dict(size=15, color=C["navy"], family=FONT))
    return _style(figure, 130 + 32 * max(len(data), 3))


def trend_chart(years: list, counts: list, future: dict, observed: str = "مرصود") -> go.Figure:
    figure = go.Figure()
    series = [(observed, years, counts, C["teal"], "rgba(13,148,136,.12)", "solid"),
              ("سيناريو استرشادي لا تنبؤًا", [years[-1], *future], [counts[-1], *future.values()], C["sky"],
               "rgba(2,132,199,.07)", "dash")]
    for name, x, y, color, fill, dash in series if future else series[:1]:
        figure.add_scatter(x=x, y=y, name=name, mode="lines+markers", fill="tozeroy", fillcolor=fill,
                           line=dict(shape="spline", smoothing=0.7, color=color, width=3, dash=dash),
                           hovertemplate="%{x}: %{y:,}<extra></extra>")
    figure.update_xaxes(dtick=1)
    figure.update_yaxes(tickformat=",")
    return _style(figure, 360)


def forecast_chart(share, points: dict) -> go.Figure:
    """نسبة الوظيفة المرصودة ثم المتوقعة، مع المدى المعقول."""
    figure = go.Figure()
    years, last = list(points), int(share.index[-1])
    joined = [last, *years]
    low, high = ([float(share.iloc[-1]), *(p[i] for p in points.values())] for i in (1, 2))
    figure.add_scatter(x=joined + joined[::-1], y=high + low[::-1], fill="toself", fillcolor="rgba(2,132,199,.12)", mode="lines",
                       line=dict(width=0), name="المدى المعقول", hoverinfo="skip")
    figure.add_scatter(x=[int(y) for y in share.index], y=list(share), name="ملفك", mode="lines+markers",
                       line=dict(color=C["teal"], width=3), hovertemplate="%{x}: %{y:.1f}%<extra></extra>")
    figure.add_scatter(x=joined, y=[float(share.iloc[-1]), *(p[0] for p in points.values())], name="التوقع",
                       mode="lines+markers", line=dict(color=C["sky"], width=3, dash="dash"),
                       hovertemplate="%{x}: %{y:.1f}%<extra></extra>")
    figure.update_xaxes(dtick=1)
    figure.update_yaxes(ticksuffix="%", rangemode="tozero")
    return _style(figure, 340)


def coverage_donut(coverage: float) -> go.Figure:
    color = C["green"] if coverage >= 60 else C["amber"] if coverage >= 30 else C["red"]
    figure = go.Figure(go.Pie(values=[coverage, 100 - coverage], labels=["مغطى", "فجوة"], hole=0.76, sort=False,
                              marker=dict(colors=[color, C["border"]]), textinfo="none",
                              hovertemplate="%{label}: %{value:.1f}%<extra></extra>"))
    figure.add_annotation(text=f"<b>{coverage}%</b><br><span style='font-size:16px'>نسبة التغطية</span>",
                          showarrow=False, font=dict(size=34, color=C["navy"], family=FONT))
    _style(figure, 330)
    return figure.update_layout(showlegend=False, margin=dict(l=10, r=10, t=10, b=10))


def timeline(phases: list, project_title: str, project_hours: int) -> None:
    steps = ""
    for number, phase in enumerate(phases, 1):
        body = ""
        for item in phase["skills"]:
            links = "".join(
                f'<a href="{escape(url)}" target="_blank" rel="noopener" title="{escape(name)}">'
                f'{"بحث في الويب" if url.startswith("https://www.google.com/search?") else f"مصدر {i}"}</a>'
                for i, (name, url) in enumerate(item["resources"], 1))
            body += f'<div class="skill">{escape(item["skill"])}<br>{links}</div>'
        if phase["title"] == project_title:
            body += f'<div class="skill">مشروع تطبيقي وملف أعمال {pill(counted(project_hours, "hour"), "info")}</div>'
        title = phase["title"].split(". ", 1)[-1]
        steps += (f'<div class="step"><div class="step-no">{number}</div><div class="card"><h4>{escape(title)}</h4>'
                  f'{pill(counted(phase["hours"], "hour"), "up")}{body}</div></div>')
    html(f'<div class="timeline">{steps}</div>')
