"""رسومات نواة: عشرة مجالات، ودوائر المهن، وحلقة المهارات. كلها SVG أصلية بلا صور خارجية."""
import json
import math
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
    """كل دائرة مهنة: تكبر مع عدد العاملين، واللون لاتجاه الطلب في مصر حتى 2030."""
    out = ""
    for b in _spots():
        lines = b["label"].split("|")
        size = min(27, b["r"] * min(.40, 2.9 / max(len(t) for t in lines)))
        text = "".join(f'<text x="{b["x"]}" y="{b["y"] + (i - (len(lines) - 1) / 2) * size * 1.12 + size * .32:.1f}" font-size="{size:.1f}">{escape(t)}</text>'
                       for i, t in enumerate(lines))
        say = f'{b["name"]}: {b["workers"]:,} يعملون بها، {b["say"]}'
        out += (f'<g data-id="{b["id"] or b["isco"]}" role="button" tabindex="0" aria-label="{escape(say)}"><title>{escape(say)}</title>'
                f'<circle cx="{b["x"]}" cy="{b["y"]}" r="{b["r"]}" fill="{TONE[b["tone"]]}"/>{text}</g>')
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
