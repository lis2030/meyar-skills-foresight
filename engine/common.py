import re
from functools import lru_cache

_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u0640]")
_LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})


def normalize_ar(text) -> str:
    """تطبيع خفيف لمفاتيح البحث فقط؛ النص المعروض لا يتغير."""
    if not isinstance(text, str):
        return ""
    text = _DIACRITICS.sub("", text).translate(_LETTERS).lower()
    text = re.sub(r"[^\w+#\s]", " ", text)
    return " ".join(text.split())


def _strip_prefix(token: str) -> str:
    for prefix in ("وبال", "وال", "بال", "كال", "فال", "لل", "ال"):
        if token.startswith(prefix) and len(token) - len(prefix) >= 2:
            return token[len(prefix):]
    return token


def match_key(text) -> str:
    """صيغة للمطابقة داخل النصوص: بلا أداة التعريف وبمسافات حدودية."""
    return " " + " ".join(_strip_prefix(t) for t in normalize_ar(text).split()) + " "


_term_key = lru_cache(maxsize=4096)(match_key)  # المصطلحات ثابتة وتتكرر مع كل إعلان


def contains_term(haystack_key: str, term: str) -> bool:
    needle = _term_key(term)
    if not needle.strip():
        return False
    if needle in haystack_key:
        return True
    # حروف العطف والجر الملتصقة: "وتحليل"، "بعقد"
    return any((" " + prefix + needle[1:]) in haystack_key for prefix in ("و", "ب"))


def split_labels(value) -> list:
    if not isinstance(value, str):
        return []
    return [p.strip() for p in re.split(r"[\n|]", value) if p.strip()]
