"""رسومات نواة: عشرة مجالات، ودوائر المهن، وحلقة المهارات. كلها SVG أصلية بلا صور خارجية."""
import json
import math
import textwrap
from functools import lru_cache
from html import escape

import config

TONE = {"up": "#2CC6A4", "slow": "#F7C548", "down": "#F0705A"}
# كود المجال في ISCED-F: (الرسم، الاسم المختصر، خلفية المربع، ألوان الرسم)
FIELDS = {
    "07": ("eng", "الهندسة والبناء", "#FFE3B8", ("#7A3E00", "#E08A1E", "#FFF6E6", "#E2532F")),
    "04": ("biz", "الأعمال والقانون", "#CFEBE4", ("#0B4F4A", "#2A9D8F", "#F2FFFC", "#F7B733")),
    "10": ("srv", "السياحة والخدمات", "#FFD9CC", ("#7C2D1A", "#E2725B", "#FFF7F2", "#F7B733")),
    "02": ("art", "الفنون والآداب", "#E5DBFA", ("#3F2A7A", "#8A6FD1", "#FBF9FF", "#EF6A8A")),
    "09": ("health", "الصحة", "#FAD3DB", ("#7A1F3A", "#D9587A", "#FFF6F8", "#E23E57")),
    "01": ("edu", "التعليم", "#CFE3FB", ("#143F73", "#4B8EDB", "#FFFFFF", "#F7B733")),
    "08": ("agri", "الزراعة", "#DDEFC4", ("#33591A", "#6FA83A", "#F7FDEB", "#A9CF46")),
    "05": ("sci", "العلوم", "#D3ECF7", ("#0F4C66", "#3BA0C9", "#FFFFFF", "#2CC6A4")),
    "06": ("it", "التكنولوجيا", "#D9DDF9", ("#272F6B", "#6573D9", "#FFFFFF", "#F0705A")),
    "03": ("law", "المجتمع والإعلام", "#F3E4C6", ("#5B4313", "#C59A3A", "#FFFBF0", "#2A9D8F")),
}


def _shape(k, D, M, L, H):  # D داكن، M متوسط، L فاتح، H لون بارز
    r=lambda x,y,w,h,c,rx=0,e='':f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{c}" {e}/>'
    c=lambda x,y,q,f,e='':f'<circle cx="{x}" cy="{y}" r="{q}" fill="{f}" {e}/>'
    p=lambda d,f,e='':f'<path d="{d}" fill="{f}" {e}/>'
    s=lambda d,f,w=5:f'<path d="{d}" fill="none" stroke="{f}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
    G={
    'eng': p('M20 112V40h26v72z',M)+p('M46 112V62h30v50z',D)+''.join(r(x,y,6,8,L) for x in(25,35) for y in(50,66,82,96))+''.join(r(x,y,8,8,H) for x in(52,64) for y in(72,90))
        +r(104,22,8,90,D)+r(66,22,84,7,D)+p('M108 4l-30 19h60z','none',f'stroke="{D}" stroke-width="4"')+s('M80 29v24',D,3)+r(70,53,20,12,H,2)+r(138,29,12,13,M)+r(96,106,24,8,M),
    'biz': r(18,70,22,42,M,3)+r(48,52,22,60,D,3)+r(78,34,22,78,H,3)+r(108,16,22,96,D,3)+s('M20 54L58 34 88 16 118 2',L,5)+c(140,92,20,H)+c(140,92,13,L)+r(137,84,6,16,D,3),
    'health': r(34,20,92,76,L,14)+p('M80 84C44 62 50 34 66 34c8 0 12 5 14 10 2-5 6-10 14-10 16 0 22 28-14 50z',H)+s('M22 62h38l8-16 12 32 9-20h48',D,6)+c(140,62,7,M),
    'it': r(28,18,104,68,D,8)+r(36,26,88,52,L,3)+s('M62 40L50 52l12 12M98 40l12 12-12 12',H,6)+s('M86 36L74 68',M,6)+p('M12 88h136l-10 16H22z',M)+r(66,88,28,5,D,2),
    'edu': p('M80 30C64 18 38 16 18 22v74c20-6 46-4 62 8z',L)+p('M80 30c16-12 42-14 62-8v74c-20-6-46-4-62 8z',M)+s('M30 40c14-3 26-1 38 5M30 56c14-3 26-1 38 5M30 72c10-2 20-1 28 2',D,4)+s('M92 45c12-6 24-8 38-5M92 61c12-6 24-8 38-5',L,4)+p('M104 0h20v44l-10-9-10 9z',H),
    'art': p('M80 12c-38 0-66 24-66 50s26 48 58 48c14 0 14-10 9-17-6-9 1-17 12-17h22c18 0 31-10 31-24 0-24-30-40-66-40z',L)+c(48,46,10,H)+c(78,32,9,D)+c(110,40,10,M)+c(38,72,9,M)+s('M150 8L104 74',D,8)+p('M104 70c-10 2-12 12-20 16 12 6 26 0 26-10z',H),
    'law': r(76,16,8,84,D,3)+r(48,100,64,10,D,4)+s('M30 32c20 0 34-8 50-8s30 8 50 8',D,6)+p('M8 70h44c0 14-10 20-22 20S8 84 8 70z',H)+p('M108 70h44c0 14-10 20-22 20s-22-6-22-20z',M)+s('M30 34L12 70M30 34l18 36M130 34l-18 36M130 34l18 36',D,3)+c(80,14,8,M),
    'sci': p('M62 10h36v8h-6v30l34 50c5 8 0 14-8 14H42c-8 0-13-6-8-14l34-50V18h-6z',L)+p('M56 66h48l22 32c5 8 0 14-8 14H42c-8 0-13-6-8-14z',H)+c(70,90,7,L)+c(92,98,5,L)+c(88,78,4,L)+c(136,30,12,M)+c(26,44,8,D),
    'agri': p('M0 112c30-26 130-26 160 0z',D)+s('M80 100V44',M,7)+p('M80 62C50 64 36 46 36 24c28 0 44 14 44 38z',H)+p('M80 50c0-26 16-40 46-42 0 26-16 44-46 42z',M)+c(134,40,0,L)+s('M34 104l8-12M58 100l6-12M100 100l-4-12M124 104l-8-12',L,4),
    'srv': p('M4 112L60 30l56 82z',H)+p('M60 30l56 82H76z',M)+p('M84 112l34-48 34 48z',D)+c(128,28,14,L)+p('M14 40l34-14 6 5-20 12 2 14-7 1-6-11-9 2z',L),
    }
    return G[k]


def field(code: str) -> str:
    """رسم المجال داخل 160×120."""
    key, _, _, colors = FIELDS[code]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 120">{_shape(key, *colors)}</svg>'


@lru_cache(maxsize=1)
def _spots() -> list:
    return json.loads((config.ROOT / "data" / "atlas" / "bubbles.json").read_text(encoding="utf-8"))


def count() -> int:
    return len(_spots())


@lru_cache(maxsize=1)
def bubbles() -> str:
    """كل دائرة مهنة: تكبر مع عدد العاملين، واللون لاتجاه الوظائف حتى 2035."""
    from engine import atlas

    out = ""
    for b in _spots():
        job = atlas.jobs()[b["id"]]
        now, lines = atlas.trend(job), b["label"].split("|")
        size = min(25, b["r"] * min(.42, 3.3 / max(len(t) for t in lines)))
        text = "".join(f'<text x="{b["x"]}" y="{b["y"] + (i - (len(lines) - 1) / 2) * size * 1.12 + size * .32:.1f}" font-size="{size:.1f}" font-weight="700" fill="#06302F" direction="rtl">{escape(t)}</text>'
                       for i, t in enumerate(lines))
        say = f'{job["ar"]}: {now["word"]}، {now["change"]:+g}%'
        out += (f'<g data-id="{b["id"]}" role="button" tabindex="0" aria-label="{escape(say)}"><title>{escape(say)}</title>'
                f'<circle cx="{b["x"]}" cy="{b["y"]}" r="{b["r"]}" fill="{TONE[now["tone"]]}"/>{text}</g>')
    return f'<svg viewBox="-312 -312 624 624" xmlns="http://www.w3.org/2000/svg">{out}</svg>'


def ring(total: int, known: int) -> str:
    """حلقة حول نواة ذهبية: كل نقطة مهارة، وتكتمل كلما عرف الطالب مهارة."""
    R = 128
    spot = lambda turn: (-R * math.sin(turn), -R * math.cos(turn))
    out = f'<circle r="{R}" fill="none" stroke="#12605B" stroke-width="10"/>'
    if known >= total:
        out += f'<circle r="{R}" fill="none" stroke="#F7C548" stroke-width="10"/>'
    elif known:
        x, y = spot(2 * math.pi * known / total)
        out += f'<path d="M0 {-R}A{R} {R} 0 {int(known * 2 > total)} 0 {x:.1f} {y:.1f}" fill="none" stroke="#F7C548" stroke-width="10" stroke-linecap="round"/>'
    for i in range(total):
        x, y = spot(2 * math.pi * (i + .5) / total)
        out += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="17" fill="{"#F7C548" if i < known else "#0A4A47"}" stroke="#063B39" stroke-width="5"/>'
        if i < known:
            out += f'<path d="M{x - 6:.1f} {y:.1f}l4.5 5 8-10" fill="none" stroke="#06302F" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-152 -152 304 304">{out}<circle r="86" fill="#F7C548"/></svg>'


def _words(text: str, width: int) -> list:
    """سطران على الأكثر."""
    lines = [""]
    for word in text.split():
        if lines[-1] and len(lines[-1]) + len(word) > width and len(lines) < 2:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return lines


def _text(x: float, y: float, text: str, size: float, color: str, weight: int = 600, more: str = "") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" fill="{color}" direction="rtl" {more}>{escape(text)}</text>'


def horizon(items: list, chosen: str) -> str:
    """خط الأفق: ما يكبر فوق الخط وما يتراجع تحته. items: [(المفتاح، الاسم، النسبة)] من مصدر واحد وفترة واحدة."""
    step, wide, tall = 1180 / len(items), "", ""
    top = max(v for *_, v in items)
    for i, (key, name, value) in enumerate(items):
        x, size = 1180 - (i + .5) * step, abs(value) * 190 / top
        color = TONE["slow"] if key == chosen else TONE["up"] if value > 0 else TONE["down"]
        y, word = (230 - size, 210 - size) if value > 0 else (230, 258 + size)
        label, lines = f"{'+' if value > 0 else '−'}{abs(value):g}%", _words(name, 10)
        say = f'<title>{escape(name)}: {label}</title>'
        names = "".join(_text(x, 256 + n * 19 if value > 0 else 216 - (len(lines) - 1 - n) * 19, line, 13.5, "#D4E8E5") for n, line in enumerate(lines))
        wide += (f'<g data-id="{key}" role="button" tabindex="0" aria-label="{escape(name)} {label}">{say}<rect x="{x - step / 2:.1f}" y="0" width="{step:.1f}" height="330" fill="transparent"/>'
                 f'<rect x="{x - 27:.1f}" y="{y:.1f}" width="54" height="{size:.1f}" rx="10" fill="{color}"/>'
                 f'<text x="{x:.1f}" y="{word - (0 if value > 0 else 4):.1f}" font-size="17" font-weight="800" fill="{color}" direction="ltr">{label}</text>{names}</g>')
        row, width = i * 46, abs(value) * 300 / top
        tall += (f'<g data-id="{key}" role="button" tabindex="0" aria-label="{escape(name)} {label}">{say}<rect x="0" y="{row}" width="360" height="44" fill="transparent"/>'
                 f'<text x="360" y="{row + 16}" font-size="14" font-weight="600" fill="#D4E8E5" direction="rtl" style="text-anchor:start">{escape(name)}</text>'
                 f'<rect x="{360 - width:.1f}" y="{row + 23}" width="{width:.1f}" height="12" rx="6" fill="{color}"/>'
                 f'<text x="{334 - width:.1f}" y="{row + 34}" font-size="14" font-weight="800" fill="{color}" direction="ltr">{label}</text></g>')
    return (f'<svg class="wide" viewBox="0 0 1180 330" xmlns="http://www.w3.org/2000/svg">{wide}<rect y="228.500" width="1180" height="3" rx="2" fill="#D4E8E5"/></svg>'
            f'<svg class="tall" viewBox="0 0 360 {len(items) * 46}" xmlns="http://www.w3.org/2000/svg">{tall}</svg>')


def dots(items: list, colors: list, chosen: int, rows: int = 11) -> str:
    """كل دائرة مهنة. items: [(المفتاح، الاسم، المستوى)] مرتبة بالمستوى."""
    columns, out = -(-len(items) // rows), ""
    for n, (key, name, level) in enumerate(items):
        x, y = (columns - 1 - n // rows) * 18 + 9, n % rows * 18 + 9
        mark = ' stroke="#063B39" stroke-width="3"' if key == chosen else ""
        out += f'<circle data-id="{key}" cx="{x}" cy="{y}" r="7.200" fill="{colors[level]}"{mark}><title>{escape(name)}</title></circle>'
    return f'<svg viewBox="0 0 {columns * 18} {rows * 18}" role="img" xmlns="http://www.w3.org/2000/svg">{out}</svg>'


def road(stops: list, start: str, end: str) -> str:
    """طريق التعلم من اليمين إلى اليسار، ويلتف إلى سطر جديد كلما زادت المحطات."""
    count = len(stops) + 2
    width = count if count <= 9 else 7
    rows = -(-count // width)
    gap = 1010 / (width - 1)
    spots = []
    for i in range(count):
        row, at = divmod(i, width)
        at = width - 1 - at if row % 2 else at  # السطر التالي يعود من حيث انتهى السابق
        spots.append((1085 - at * gap, 64 + row * 186 + (0 if at % 2 else 34)))
    line = f"M{spots[0][0]:.0f} {spots[0][1]}"
    for i, ((a, b), (c, d)) in enumerate(zip(spots, spots[1:]), 1):
        out = -52 if (i // width) % 2 else 52  # اللفة تخرج إلى جهة نهاية السطر
        line += f"C{a + out:.0f} {b} {c + out:.0f} {d} {c:.0f} {d}" if i % width == 0 else f"C{(a + c) / 2:.0f} {b} {(a + c) / 2:.0f} {d} {c:.0f} {d}"
    out = (f'<path d="{line}" fill="none" stroke="#BFE3DA" stroke-width="30" stroke-linecap="round"/>'
           f'<path d="{line}" fill="none" stroke="#fff" stroke-width="2.500" stroke-dasharray="9 11"/>')
    x, y = spots[0]
    out += (f'<circle cx="{x}" cy="{y}" r="38" fill="#063B39"/><circle cx="{x}" cy="{y - 11}" r="9" fill="#fff"/><path d="M{x - 18} {y + 20}a18 18 0 0 1 36 0z" fill="#fff"/>'
            + _text(x, y + 62, "أنت الآن", 15, "#0C2B2A", 800) + _text(x, y + 82, start, 12.5, "#4A6361", 500))
    for i, ((x, y), name) in enumerate(zip(spots[1:], stops)):
        out += f'<circle cx="{x:.1f}" cy="{y}" r="25" fill="{"#F7C548" if i == 0 else "#fff"}" stroke="{"#F7C548" if i == 0 else "#2CC6A4"}" stroke-width="4"/>' + _text(x, y + 7, str(i + 1), 19, "#06302F", 800)
        lines = textwrap.wrap(name, 15 if width > 7 else 19, max_lines=3, placeholder="…", break_long_words=False)
        out += f"<g><title>{escape(name)}</title>" + "".join(_text(x, y + 49 + n * 18, part, 13.5, "#0C2B2A", 700) for n, part in enumerate(lines)) + "</g>"
    x, y = spots[-1]
    out += (f'<circle cx="{x:.1f}" cy="{y}" r="38" fill="#F7C548"/><path d="M{x - 8:.1f} {y + 20}v-40M{x - 8:.1f} {y - 19}h24l-6 8 6 8h-24" fill="none" stroke="#06302F" stroke-width="4.500" '
            f'stroke-linecap="round" stroke-linejoin="round"/>' + _text(x, y + 62, end, 15, "#0C2B2A", 800))
    return f'<svg viewBox="0 0 1160 {rows * 186 + 22}" xmlns="http://www.w3.org/2000/svg" font-family="Cairo, Segoe UI, Tahoma, sans-serif" text-anchor="middle">{out}</svg>'


def donut(percent: int) -> str:
    size = 2 * math.pi * 50
    return (f'<svg viewBox="-62 -62 124 124" xmlns="http://www.w3.org/2000/svg"><circle r="50" fill="none" stroke="#DCEAE6" stroke-width="15"/>'
            f'<circle r="50" fill="none" stroke="{TONE["up"] if percent >= 60 else TONE["slow"] if percent >= 40 else TONE["down"]}" stroke-width="15" stroke-linecap="butt" '
            f'stroke-dasharray="{size * percent / 100:.1f} {size:.1f}" transform="rotate(-90) scale(1 -1)"/></svg>')


def venn(study: str, interest: str, jobs: list) -> str:
    """دائرتان: كليتك والمجال الذي تحبه، والمهن في مساحة اللقاء."""
    side = lambda x, text, color: "".join(_text(x, 158 - (len(_words(text, 11)) - 1) * 13 + n * 27, line, 19, color, 800) for n, line in enumerate(_words(text, 11)))
    rows, y, middle = [_words(j, 16) for j in jobs], 0, ""
    height = sum(len(r) * 19 for r in rows) + 13 * (len(rows) - 1)
    for lines in rows:
        middle += "".join(_text(300, 166 - height / 2 + y + n * 19, line, 14.5, "#06302F", 800) for n, line in enumerate(lines))
        y += len(lines) * 19 + 13
    return ('<svg viewBox="0 0 600 310" xmlns="http://www.w3.org/2000/svg"><defs><clipPath id="v"><circle cx="390" cy="155" r="150"/></clipPath></defs>'
            '<circle cx="390" cy="155" r="150" fill="#2CC6A4"/><circle cx="210" cy="155" r="150" fill="#8FDCC9"/><circle cx="210" cy="155" r="150" fill="#F7C548" clip-path="url(#v)"/>'
            f'{side(458, study, "#06302F")}{side(142, interest, "#06302F")}{middle}</svg>')


def person(size: float, color: str, ink: str) -> str:
    """دائرة داخل إطار ثابت: الفرق بينهما هو الفجوة. size من 0 إلى 1 مساحة."""
    return (f'<svg viewBox="-67 -67 134 134" xmlns="http://www.w3.org/2000/svg"><circle r="62" fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="4 5"/>'
            f'<circle r="{62 * math.sqrt(size):.1f}" fill="{color}"/><circle cy="-15" r="11" fill="{ink}"/><path d="M-21 24a21 21 0 0 1 42 0z" fill="{ink}"/></svg>')


PLAN = {
    "student": '<path d="M60 12L112 34 60 56 8 34z" fill="#F7C548"/><path d="M30 46v20c8 12 52 12 60 0V46L60 59z" fill="#fff"/><path d="M104 37v28" stroke="#F7C548" stroke-width="4" stroke-linecap="round"/><circle cx="104" cy="69" r="5" fill="#F0705A"/>',
    "campus": '<path d="M12 32L56 6l44 26z" fill="#143F73"/>' + "".join(f'<rect x="{x}" y="38" width="12" height="34" rx="2" fill="#4B8EDB"/>' for x in (18, 39, 61, 82))
                  + '<rect x="10" y="76" width="92" height="10" rx="3" fill="#143F73"/><circle cx="56" cy="23" r="5" fill="#F7C548"/>',
    "employer": '<path d="M40 22v-9a6 6 0 0 1 6-6h20a6 6 0 0 1 6 6v9" fill="none" stroke="#7A3E00" stroke-width="6"/><rect x="12" y="21" width="88" height="62" rx="10" fill="#E08A1E"/>'
                '<path d="M12 44c28 14 60 14 88 0V31a10 10 0 0 0-10-10H22a10 10 0 0 0-10 10z" fill="#7A3E00"/><rect x="49" y="45" width="14" height="15" rx="4" fill="#FFF6E6"/>',
    "ministry": '<path d="M28 44a28 28 0 0 1 56 0z" fill="#2A9D8F"/><path d="M56 16V3l15 5-15 5" fill="#F0705A" stroke="#0B4F4A" stroke-width="3" stroke-linejoin="round"/><rect x="14" y="44" width="84" height="8" rx="3" fill="#0B4F4A"/>'
                '<rect x="20" y="55" width="72" height="22" fill="#8CCFC2"/><path d="M34 55v22M56 55v22M78 55v22" stroke="#0B4F4A" stroke-width="6"/><rect x="10" y="78" width="92" height="9" rx="3" fill="#0B4F4A"/>',
}


def plan(key: str) -> str:
    return f'<svg viewBox="0 0 120 90" xmlns="http://www.w3.org/2000/svg">{PLAN[key]}</svg>'
