"""رسومات «اختر طريقك»: الأبواب الأربعة والطرق والحرف، بأسلوب رسومات المجالات نفسه (engine/art.py). كلها SVG أصلية."""
import math
from html import escape

_P = {  # لوحات الألوان من هوية المجالات: (الخلفية، داكن، متوسط، فاتح، بارز)
    "amber": ("#FFE3B8", "#7A3E00", "#E08A1E", "#FFF6E6", "#E2532F"), "mint": ("#CFEBE4", "#0B4F4A", "#2A9D8F", "#F2FFFC", "#F7B733"), "coral": ("#FFD9CC", "#7C2D1A", "#E2725B", "#FFF7F2", "#F7B733"),
    "violet": ("#E5DBFA", "#3F2A7A", "#8A6FD1", "#FBF9FF", "#EF6A8A"), "rose": ("#FAD3DB", "#7A1F3A", "#D9587A", "#FFF6F8", "#F7B733"), "blue": ("#CFE3FB", "#143F73", "#4B8EDB", "#FFFFFF", "#F7B733"),
    "leaf": ("#DDEFC4", "#33591A", "#6FA83A", "#F7FDEB", "#F7B733"), "sky": ("#D3ECF7", "#0F4C66", "#3BA0C9", "#FFFFFF", "#2CC6A4"), "indigo": ("#D9DDF9", "#272F6B", "#6573D9", "#FFFFFF", "#F0705A"),
    "sand": ("#F3E4C6", "#5B4313", "#C59A3A", "#FFFBF0", "#2A9D8F"),
}
TONES = {"prep": "amber", "diploma": "mint", "general": "blue", "craft": "coral",
         "electric": "amber", "plumbing": "sky", "welding": "indigo", "cooling": "blue", "cars": "rose", "solar": "leaf",
         "wood": "sand", "pottery": "coral", "sewing": "violet", "jewel": "mint", "weaving": "rose", "leather": "amber"}


def back(key: str) -> str:
    return _P[TONES[key]][0]


def ink(key: str) -> str:
    return _P[TONES[key]][1]


def _shape(k: str, D: str, M: str, L: str, H: str) -> str:
    r = lambda x, y, w, h, c, rx=0, e="": f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{c}" {e}/>'
    c = lambda x, y, q, f, e="": f'<circle cx="{x}" cy="{y}" r="{q}" fill="{f}" {e}/>'
    p = lambda d, f, e="": f'<path d="{d}" fill="{f}" {e}/>'
    s = lambda d, f, w=5, e="": f'<path d="{d}" fill="none" stroke="{f}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round" {e}/>'
    teeth = lambda x, y, a, f: "".join(r(x - 5, y - a - 7, 10, 14, f, 2, f'transform="rotate({n * 45} {x} {y})"') for n in range(8)) + c(x, y, a, f)
    return {
        # الأبواب
        "prep": lambda: s("M58 26c0-16 44-16 44 0", D, 7) + r(40, 24, 80, 88, M, 18) + r(40, 40, 80, 10, D) + r(52, 62, 56, 38, L, 8) + r(52, 74, 56, 5, D) + r(76, 72, 8, 14, H, 3)
        + p("M134 30l12 0 0 62-6 14-6-14z", H) + r(134, 30, 12, 9, D, 2) + p("M137 99l3 7 3-7z", D),
        "diploma": lambda: r(14, 22, 94, 68, L, 8) + s("M28 40h52M28 54h66M28 68h34", M, 5) + c(92, 82, 15, H) + p("M84 92l-6 20 14-7 14 7-6-20z", H) + c(92, 82, 7, L) + teeth(132, 46, 17, D) + c(132, 46, 7, L),
        "general": lambda: p("M80 20L146 48 80 76 14 48z", D) + p("M42 64v24c10 14 66 14 76 0V64L80 80z", M) + s("M136 52v32", H, 5) + c(136, 90, 7, H) + r(36, 102, 88, 10, L, 4),
        "craft": lambda: r(74, 34, 12, 78, M, 5, 'transform="rotate(38 80 73)"') + p("M88 12l36 28-10 14-14-10-12 2-12-10z", D) + r(74, 34, 12, 78, H, 5, 'transform="rotate(-38 80 73)"')
        + p("M36 12a20 20 0 0 1 24 26l-10 12-16-12C22 32 24 18 30 14l2 14 10 2z", D) + r(20, 106, 120, 7, L, 3),
        # الطرق
        "school": lambda: p("M80 14l44 26H36z", D) + r(44, 40, 72, 70, L, 2) + r(12, 62, 36, 48, M, 3) + r(112, 62, 36, 48, M, 3) + "".join(r(x, 74, 10, 12, L, 2) for x in (19, 33, 118, 132)) + r(70, 82, 20, 28, D, 3)
        + c(80, 58, 9, H) + s("M80 14V4h14", H, 4),
        "factory": lambda: p("M14 112V60l30 18V60l30 18V60l30 18V30h16v82z", M) + r(106, 18, 24, 94, D, 2) + "".join(r(x, 90, 13, 12, L, 2) for x in (26, 50, 74)) + c(126, 10, 7, L) + c(140, 6, 5, L) + r(8, 108, 144, 6, D, 3) + r(112, 90, 12, 22, H, 2),
        "gear": lambda: teeth(62, 66, 32, M) + c(62, 66, 14, L) + teeth(118, 38, 20, D) + c(118, 38, 8, L) + teeth(120, 90, 14, H) + c(120, 90, 5, L),
        "bag": lambda: s("M62 34V22h36v12", D, 7) + r(22, 34, 116, 74, M, 12) + p("M22 62c36 18 80 18 116 0V46a12 12 0 0 0-12-12H34a12 12 0 0 0-12 12z", D) + r(70, 62, 20, 20, H, 5),
        "shop": lambda: r(26, 50, 108, 62, L, 3) + "".join(p(f"M{x} 22h24v26a12 12 0 0 1-24 0z", color) for x, color in ((20, D), (44, H), (68, D), (92, H), (116, D))) + r(36, 70, 40, 28, M, 3) + r(92, 70, 28, 42, D, 3) + c(114, 92, 3, H),
        "badge": lambda: p("M58 78l-14 34 20-6 10 12 12-34z", D) + p("M102 78l14 34-20-6-10 12-12-34z", D) + c(80, 50, 42, M) + c(80, 50, 31, L) + s("M64 50l12 12 22-24", H, 8),
        "camera": lambda: r(18, 34, 124, 74, D, 12) + p("M56 34l8-16h32l8 16z", D) + c(80, 70, 29, L) + c(80, 70, 20, M) + c(74, 63, 6, L) + r(116, 44, 15, 9, H, 3) + c(34, 48, 4, H),
        "coins": lambda: "".join(r(x, 112 - h, 26, h, color, 4) for x, h, color in ((20, 30, M), (52, 50, D), (84, 72, M))) + s("M24 62l30-22 28 6 34-32", L, 5) + c(132, 90, 21, H) + c(132, 90, 13, L) + r(129, 82, 6, 16, D, 2),
        # الحرف
        "electric": lambda: c(58, 46, 34, H) + p("M44 72h28v12H44z", H) + r(44, 82, 28, 8, D, 3) + r(47, 92, 22, 7, D, 3) + s("M48 52l7-10 7 12 7-10", L, 5) + s("M110 112V86", D, 6) + r(94, 54, 32, 34, M, 8) + r(100, 38, 6, 18, D, 2) + r(114, 38, 6, 18, D, 2)
        + s("M136 20l8-8M140 34h12M128 12V2", H, 4),
        "plumbing": lambda: f'<path d="M12 92h42a16 16 0 0 0 16-16V46a16 16 0 0 1 16-16h36" fill="none" stroke="{M}" stroke-width="24"/>' + r(8, 74, 10, 36, D, 3) + r(50, 52, 40, 10, D, 3) + r(118, 12, 10, 36, D, 3) + s("M70 22V6M54 6h32", H, 7) + p("M138 62c10 14 14 20 14 28a14 14 0 0 1-28 0c0-8 4-14 14-28z", H),
        "welding": lambda: p("M24 60C24 26 44 10 70 10s44 16 44 50v24c0 18-22 28-44 28S24 102 24 84z", D) + r(38, 42, 64, 28, H, 6) + r(44, 48, 52, 16, L, 4) + s("M44 86h52", M, 5) + s("M134 92l12 20", M, 8)
        + "".join(s(f"M{126 + 12 * math.cos(a):.0f} {76 + 12 * math.sin(a):.0f}L{126 + 22 * math.cos(a):.0f} {76 + 22 * math.sin(a):.0f}", H, 4) for a in (-.4, -1.2, -2, -2.8, 2.6)) + c(126, 76, 7, L),
        "cooling": lambda: r(12, 12, 136, 46, L, 10) + r(12, 42, 136, 16, M, 8) + s("M26 50h92", D, 4) + c(132, 26, 5, H) + s("M26 26h44", M, 4) + s("M40 70c-10 10 10 16 0 28M80 70c-10 12 10 20 0 34M120 70c-10 10 10 16 0 28", D, 6),
        "cars": lambda: p("M14 88V66c0-6 4-9 10-10l16-4 16-20c4-5 8-7 14-7h34c6 0 11 3 14 8l12 20 12 4c5 2 8 5 8 11v20z", M) + p("M54 52l11-14c2-3 5-4 8-4h8v18zM88 34h14c4 0 6 2 8 5l8 13H88z", L) + "".join(c(x, 90, 17, D) + c(x, 90, 7, L) for x in (46, 116)) + r(138, 62, 10, 8, H, 3)
        + s("M22 20l10 10M22 30L32 20", H, 5),
        "solar": lambda: c(126, 26, 16, H) + "".join(s(f"M{126 + 22 * math.cos(a):.0f} {26 + 22 * math.sin(a):.0f}L{126 + 29 * math.cos(a):.0f} {26 + 29 * math.sin(a):.0f}", H, 4) for a in (1.6, 2.4, 3.2, .8, 0)) + p("M36 40h72l22 50H14z", D) + s("M28 57h87M21 74h101M58 40L46 90M84 40l8 50", L, 3.5)
        + r(66, 90, 8, 20, M) + r(46, 106, 48, 7, M, 3),
        "wood": lambda: r(40, 8, 9, 104, D, 3) + r(92, 8, 9, 54, D, 3) + r(40, 14, 60, 12, M, 4) + r(40, 34, 60, 12, M, 4) + r(34, 60, 82, 13, H, 5) + r(104, 70, 9, 42, D, 3) + r(40, 88, 72, 7, M, 3) + p("M128 112l8-44 12 2-8 44z", L) + p("M137 62l4-14 9 16z", D),
        "pottery": lambda: p("M56 10h48v9c-6 4-7 9 0 17 16 16 20 26 14 42-3 9-9 15-16 18H58c-7-3-13-9-16-18-6-16-2-26 14-42 7-8 6-13 0-17z", M) + p("M43 52h74c3 7 4 12 3 18H40c-1-6 0-11 3-18z", H) + s("M48 61l8-5 8 9 8-9 8 9 8-9 8 9 8-9 8 5", L, 4) + r(22, 96, 116, 10, D, 5) + r(70, 104, 20, 9, D),
        "sewing": lambda: r(14, 94, 132, 16, D, 6) + p("M118 94V26c0-8 6-12 12-12h4c6 0 10 5 10 12v68z", M) + p("M34 26c0-7 5-12 12-12h86v28H58v14H38V40c-3 0-4-4-4-8z", M) + c(140, 40, 12, H) + s("M48 58v24", D, 4) + p("M20 84h74c-6 4-6 6 0 10H20z", H) + r(70, 4, 14, 12, D, 3) + c(48, 32, 5, L),
        "jewel": lambda: f'<circle cx="80" cy="76" r="31" fill="none" stroke="{M}" stroke-width="12"/>' + p("M52 20h56l14 16-42 30-42-30z", H) + p("M38 36h84L80 66z", D, 'opacity=".22"') + s("M52 20l12 16 16 30 16-30 12-16M64 36L80 20l16 16", L, 3) + s("M134 64v16M126 72h16M22 74v12M16 80h12", L, 5),
        "weaving": lambda: r(18, 6, 10, 106, D, 3) + r(132, 6, 10, 106, D, 3) + r(12, 12, 136, 10, D, 4) + "".join(s(f"M{x} 22V98", L, 3) for x in range(38, 128, 10)) + r(34, 60, 92, 40, M) + "".join(p(f"M{x} 80l10-12 10 12-10 12z", H) for x in (40, 70, 100)) + r(34, 60, 92, 5, D) + r(12, 98, 136, 10, D, 4),
        "leather": lambda: s("M44 42C44 4 116 4 116 42", D, 7) + r(22, 38, 116, 72, M, 12) + p("M22 52a14 14 0 0 1 14-14h88a14 14 0 0 1 14 14v10c0 16-26 26-58 26S22 78 22 62z", D) + s("M32 60c0 12 22 20 48 20s48-8 48-20", L, 2.6, 'stroke-dasharray="5 6"') + r(71, 74, 18, 24, H, 4) + r(76, 82, 8, 9, D, 2),
    }[k]()


def draw(key: str, tone: str = "") -> str:
    """رسم داخل 160×120. tone: لوحة باب أو حرفة أخرى."""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 120">{_shape(key, *_P[TONES[tone or key]][1:])}</svg>'


def medal(key: str) -> str:
    """الحرفة داخل النواة الذهبية، وحولها مداران: شعار المنصة نفسه."""
    _, D, M, L, H = _P[TONES[key]]
    orbit = "".join(f'<ellipse rx="146" ry="56" fill="none" stroke="#12605B" stroke-width="7" transform="rotate({a})"/>' for a in (28, -28))
    spots = "".join(f'<circle cx="{x}" cy="{y}" r="11" fill="{color}"/>' for x, y, color in ((-129, -68, "#2CC6A4"), (129, 68, "#F0705A"), (129, -68, "#F7C548"), (-129, 68, "#8FDCC9")))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-156 -128 312 256">{orbit}<circle r="98" fill="#F7C548"/><circle r="98" fill="none" stroke="#063B39" stroke-width="6"/>'
            f'<circle r="84" fill="{_P[TONES[key]][0]}"/><g transform="translate(-74 -56) scale(.92)">{_shape(key, D, M, L, H)}</g>{spots}</svg>')


def roads(starts: list) -> str:
    """أربع بدايات تصل كلها إلى النواة نفسها. starts: [(المفتاح، الاسم)] من أعلى إلى أسفل."""
    out, lanes = "", ""
    for i, (key, name) in enumerate(starts):
        y, (pale, dark, *_) = 42 + i * 82, _P[TONES[key]]
        end = 133 + i * 22
        lanes += f'<path d="M470 {y}C330 {y} 300 {end} 150 {end}" fill="none" stroke="{pale}" stroke-width="16" stroke-linecap="round"/><path d="M470 {y}C330 {y} 300 {end} 150 {end}" fill="none" stroke="{dark}" stroke-width="2" stroke-dasharray="7 9" opacity=".55"/>'
        out += (f'<rect x="414" y="{y - 27}" width="196" height="54" rx="27" fill="{pale}"/>'
                f'<text x="512" y="{y + 7}" font-size="20" font-weight="800" fill="{dark}" direction="rtl" text-anchor="middle">{escape(name)}</text>')
    core = ('<ellipse cx="102" cy="166" rx="98" ry="36" fill="none" stroke="#2CC6A4" stroke-width="5" transform="rotate(32 102 166)"/><ellipse cx="102" cy="166" rx="98" ry="36" fill="none" stroke="#F0705A" stroke-width="5" transform="rotate(-32 102 166)"/>'
            '<circle cx="102" cy="166" r="62" fill="#F7C548" stroke="#063B39" stroke-width="7"/><text x="102" y="175" font-size="26" font-weight="800" fill="#06302F" direction="rtl" text-anchor="middle">مهنتك</text>')
    return f'<svg viewBox="0 0 620 332" xmlns="http://www.w3.org/2000/svg" font-family="Cairo, Segoe UI, Tahoma, sans-serif" role="img" aria-label="أربع بدايات تصل إلى مهنة">{lanes}{core}{out}</svg>'
