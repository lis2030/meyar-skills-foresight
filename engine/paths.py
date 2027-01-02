"""روابط البحث عن دورات لأي مهارة. المهن ومهاراتها نفسها في engine/atlas.py."""
from urllib.parse import quote_plus


def course_links(skill: str, english: str = "") -> list:
    q = quote_plus(english or skill)
    return [("Coursera", f"https://www.coursera.org/search?query={q}"), ("edX", f"https://www.edx.org/search?q={q}"),
            ("بالعربية", f"https://www.google.com/search?q={quote_plus('دورة ' + skill)}")]
