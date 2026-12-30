"""شعار نواة: مصدر واحد لكل الأماكن. ثابت هنا وفي الطباعة، ويديره assets/style.css ببطء في المنصة.

الاسم مرسوم كمنحنيات من خط Cairo العريض (رخصة OFL)، فيظهر كما هو بلا خط ولا إنترنت.
"""
import config

NAVY, TEAL, GOLD, AMBER = config.COLORS["navy"], config.COLORS["teal"], "#FBBF24", "#D97706"
_WORD = (
    "M1.4 0V-7.6Q1.4 -11 2.4 -13Q3.5 -15.1 5.7 -16.1Q7.8 -17.1 10.9 -17.1Q14 -17.1 16.2 -16.1Q18.3 -15.1 19.4 -13Q20.5 -11 20.5 -7.6V0Z"
    "M6.6 -2.1 4.1 -4.5H17.7L15.3 -2.1V-7.4Q15.3 -9.3 14.9 -10.5Q14.6 -11.6 13.6 -12.1Q12.7 -12.6 10.9 -12.6Q9.1 -12.6 8.2 -12.1Q7.2 -11.6 6.9 -10.5Q6.6 -9.3 6.6 -7.4Z"
    "M5.1 -20.2V-24.4H10.1V-20.2ZM11.8 -20.2V-24.4H16.8V-20.2ZM24.8 0V-23.9H30V0ZM50.9 0V-4.5H54.5V0Z"
    "M41.4 8.8Q40.1 8.8 38.7 8.6Q37.3 8.4 35.8 8.1L36.5 3.9Q38.2 4.1 39.4 4.2Q40.6 4.3 41.4 4.3Q43.7 4.3 44.7 3.5Q45.7 2.7 45.7 1V-13.4L46.8 -12.6H43Q41.9 -12.6 41.1 -12.3Q40.3 -12.1 39.9 -11.2Q39.5 -10.3 39.5 -8.4Q39.5 -6.7 39.9 -5.8Q40.2 -5 41 -4.7Q41.7 -4.5 43 -4.5H45.7V0H43Q40.2 0 38.2 -0.9Q36.3 -1.8 35.3 -3.7Q34.3 -5.6 34.3 -8.4Q34.3 -11.2 35.3 -13.2Q36.3 -15.1 38.2 -16.1Q40.2 -17.1 43 -17.1H50.9V1Q50.9 3.4 49.7 5.2Q48.6 6.9 46.4 7.8Q44.3 8.8 41.4 8.8Z"
    "M54.5 0V-4.5Q54.7 -4.5 54.8 -4.3Q54.9 -4.1 55 -3.9Q55.1 -3.6 55.1 -3.2Q55.2 -2.8 55.2 -2.2Q55.2 -1.7 55.1 -1.3Q55.1 -0.9 55 -0.6Q54.9 -0.3 54.8 -0.2Q54.7 0 54.5 0Z"
    "M54.5 0V-4.5H61.2L58 -1.8V-17.1H63.2V0Z"
    "M54.5 0Q54.3 0 54.2 -0.2Q54 -0.3 54 -0.6Q53.9 -0.9 53.8 -1.3Q53.8 -1.7 53.8 -2.2Q53.8 -2.9 53.9 -3.4Q53.9 -3.9 54.1 -4.2Q54.2 -4.5 54.5 -4.5Z"
    "M58 -20.2V-24.4H63.2V-20.2Z")

def _mark(dark: bool, uid: str) -> str:
    """نواة ذهبية حولها ثلاثة مدارات، داخل مربع 64×64. الكحلي يصير سماويًا فوق الخلفية الداكنة."""
    first = "#7DD3FC" if dark else NAVY
    second = "#2DD4BF" if dark else TEAL
    orbits = "".join(
        f'<g transform="rotate({turn} 32 32)"><ellipse cx="32" cy="32" rx="28" ry="11" fill="none" stroke="{color}" stroke-width="2.6"/>'
        f'<circle cx="{x}" cy="32" r="3.4" fill="{color}"/></g>'
        for turn, color, x in ((0, second, 60), (60, first, 4), (120, second, 4)))
    return (f'<defs><radialGradient id="{uid}"><stop stop-color="#FDE68A"/><stop offset=".55" stop-color="{GOLD}"/>'
            f'<stop offset="1" stop-color="{AMBER}"/></radialGradient></defs>'
            f'{orbits}<circle cx="32" cy="32" r="8" fill="url(#{uid})"/>')


def _svg(width: int, body: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 64" role="img" aria-label="{config.BRAND_NAME}">{body}</svg>'


def _word(x: int) -> str:
    return f'<path transform="translate({x} 40)" fill="{NAVY}" d="{_WORD}"/>'


def mark(dark: bool = False) -> str:
    """الرمز وحده."""
    return _svg(64, _mark(dark, "core"))


def word() -> str:
    """الاسم وحده."""
    return _svg(68, _word(2))


def lockup() -> str:
    """الرمز وبجانبه الاسم، للطباعة."""
    return _svg(140, f'{_word(2)}<g transform="translate(76 0)">{_mark(False, "core")}</g>')
