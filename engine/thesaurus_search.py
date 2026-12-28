"""المكنز الموطّن: البحث، ومحلل الإعلانات، ومحرك جمع البيانات متعدد المصادر."""
import re
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz

import config
from engine import isced
from engine.catalog import FUTURE_SKILLS
from engine.common import contains_term, match_key, normalize_ar, split_labels

FACETS = {
    "المستوى الوظيفي": {"مبتدئ": ["حديث التخرج", "مبتدئ", "متدرب"], "متوسط": ["متوسط الخبرة"],
                        "أول / خبير": ["أول", "خبير", "كبير", "senior"], "إداري": ["مدير", "رئيس قسم"]},
    "نمط العمل": {"عن بعد": ["عن بعد", "remote"], "هجين": ["هجين", "hybrid"], "حضوري": ["حضوري", "من المكتب"]},
    "نوع التعاقد": {"دوام كامل": ["دوام كامل"], "دوام جزئي": ["دوام جزئي"], "عقد دائم": ["عقد دائم"],
                    "عقد مؤقت": ["عقد مؤقت"], "عمل حر": ["عمل حر", "freelance"]},
    "القطاع": {"حكومي": ["حكومي", "وزارة", "هيئة"], "خاص": ["القطاع الخاص", "شركة", "خاصة"],
               "تعليمي": ["جامعة", "مدرسة"], "غير ربحي": ["غير ربحي", "جمعية"]},
}
UNKNOWN = "غير محدد"


class Thesaurus:
    def __init__(self, data_dir: Path | None = None):
        data_dir = Path(data_dir or config.PROCESSED_DIR)
        read = lambda name: pd.read_csv(data_dir / name, dtype=str, keep_default_na=False)
        self.occupations = read("occupations.csv.gz")
        self.skills = read("skills.csv.gz")
        self.relations = read("relations.csv.gz")
        if "isced_f" not in self.occupations:  # ملفات معالجة من الإصدار الأول
            old = self.occupations.get("faculties", pd.Series("", index=self.occupations.index))
            self.occupations["isced_f"] = [isced.upgrade_faculties(f) or isced.from_isco(i)
                                           for f, i in zip(old, self.occupations["isco_group"])]
        if "isced_f" not in self.skills:
            self.skills["isced_f"] = ""
        self._titles = self._title_index()
        self._labels = [s.split("|") for s in self.occupations["search_norm"]]

    def _title_index(self) -> dict:
        """مفتاح المسمى -> (الطول، ترتيب الوظيفة)، ليصبح البحث في الإعلان ثابت الكلفة مهما كبر المكنز."""
        index = {}
        for position, row in enumerate(self.occupations.itertuples()):
            for title in [row.prefLabel_ar, row.prefLabel_en, *split_labels(row.altLabels_ar)]:
                key = match_key(title).strip()
                if key:
                    index.setdefault(key, position)
        self._longest = max((len(k.split()) for k in index), default=0)
        return index

    def for_field(self, field: str) -> pd.DataFrame:
        """وظائف مجال ISCED-F، ثم ما يتسع إلى المجال الضيق فالواسع إن لم توجد."""
        for code in dict.fromkeys((field, field[:3], field[:2])):
            found = self.occupations[[isced.matches(t, code) for t in self.occupations["isced_f"]]]
            if not found.empty:
                return found
        return self.occupations.head(0)

    def search(self, query: str, limit: int = 10, min_score: int = 70) -> pd.DataFrame:
        q = normalize_ar(query)
        if not q:
            return self.occupations.head(0).assign(score=[])
        scores = []
        for labels in self._labels:
            best = 0.0
            for label in labels:
                score = 100.0 if label == q else max(fuzz.ratio(q, label), fuzz.token_set_ratio(q, label) * 0.95)
                best = max(best, score)
            scores.append(best)
        out = self.occupations.assign(score=scores)
        return out[out["score"] >= min_score].sort_values("score", ascending=False, kind="stable").head(limit)

    def skills_for(self, occupation_uri: str) -> pd.DataFrame:
        rel = self.relations[self.relations["occupation_uri"] == occupation_uri]
        return rel.merge(self.skills, on="skill_uri").sort_values("relation_type", kind="stable")

    def match_title(self, text: str):
        """أطول مسمى أو مرادف وارد نصًا في الإعلان؛ وإلا None."""
        tokens = match_key(text).split()
        best = None
        for start in range(len(tokens)):
            for size in range(1, min(self._longest, len(tokens) - start) + 1):
                gram = " ".join(tokens[start:start + size])
                # حروف العطف والجر الملتصقة، بنفس قاعدة contains_term
                for key in (gram, gram[1:]) if gram[0] in "وب" else (gram,):
                    if key in self._titles:
                        rank = (-len(key), self._titles[key])
                        best = rank if best is None else min(best, rank)
        return None if best is None else self.occupations.iloc[best[1]]

    def analyze_ad(self, text: str) -> dict:
        haystack = match_key(text)
        occupation = self.match_title(text)
        result = {
            "المسمى الموحد": UNKNOWN if occupation is None else occupation["prefLabel_ar"],
            "occupation_uri": "" if occupation is None else occupation["occupation_uri"],
        }
        for facet, values in FACETS.items():
            result[facet] = next((value for value, words in values.items()
                                  if any(contains_term(haystack, w) for w in words)), UNKNOWN)
        result["المهارات المذكورة"] = [s["name"] for s in FUTURE_SKILLS
                                       if any(contains_term(haystack, k) for k in s["keywords"])]
        return result


_D, _S = r"\d", r"[\s().-]{0,2}"
_CODES = "20|211|212|213|216|218|222|249|252|253|269|961|962|963|964|965|966|967|968|970|971|973|974"
_PHONE = re.compile(
    rf"(?<![\d.,])(?:"
    rf"[+＋](?:{_S}{_D}){{8,15}}"                              # +966 (50) 123-4567
    rf"|\(?[0٠]{{1,2}}[1-9١-٩](?:{_S}{_D}){{6,13}}"           # 010..., (02) 1234567, 00966...
    rf"|(?:{_CODES})(?=[\s().-])(?:{_S}{_D}){{8,10}}"         # 966 50 123 4567
    rf"|{_D}{{10,15}}"
    rf")(?!{_D})")
_LOCAL = re.compile(r"(?<![\d.,+-])(\d{4})([ -]?)(\d{4})(?![\d,]|[ -]\d)")  # أرقام الخليج: 5512 3456


def _hide_local(match) -> str:
    """يحجب 5512 3456 و55123456 ويترك 2026-2027 و5000-8000 و20261231 كما هي."""
    first, _, second = match.groups()
    a, b = int(first), int(second)
    years = 1900 <= a <= 2100 and (1900 <= b <= 2100 or (match[2] == "" and 101 <= b <= 1231))
    salary = match[2] != "" and a % 50 == 0 and b % 50 == 0
    return match[0] if years or salary else "[رقم محجوب]"


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def redact_contacts(text: str) -> str:
    """حجب أرقام الهواتف والبريد قبل العرض (قانون 151 لسنة 2020). خط دفاع إضافي وليس بديلًا عن المراجعة."""
    return _EMAIL.sub("[بريد محجوب]", _LOCAL.sub(_hide_local, _PHONE.sub("[رقم محجوب]", text)))


def skill_demand(mentions: list) -> pd.DataFrame:
    """عدد الإعلانات التي ذكرت كل مهارة ونسبتها. mentions: قائمة مهارات لكل إعلان."""
    counts = pd.Series([name for skills in mentions for name in set(skills)], dtype=object).value_counts()
    return pd.DataFrame({"المهارة": counts.index, "عدد الإعلانات": counts.to_numpy(),
                         "النسبة": counts.to_numpy() / max(len(mentions), 1)})


def ingest_ads(*frames: pd.DataFrame) -> pd.DataFrame:
    """توحيد إعلانات من عدة مصادر مرخصة (أعمدة: text, source, country, link) وإزالة المكرر."""
    cleaned = []
    for frame in frames:
        if "text" not in frame.columns:
            raise ValueError("ملف الإعلانات يجب أن يحتوي على عمود text")
        frame = frame.copy()
        for column in ("source", "country"):
            if column not in frame.columns:
                frame[column] = UNKNOWN
        if "link" not in frame.columns:
            frame["link"] = ""
        cleaned.append(frame[["source", "country", "text", "link"]].dropna(subset=["text"]))
    merged = pd.concat(cleaned, ignore_index=True)
    merged = merged[merged["text"].astype(str).str.strip() != ""]
    merged["text"] = merged["text"].astype(str).map(redact_contacts)
    merged["link"] = [u if isinstance(u, str) and u.startswith(("https://", "http://")) else "" for u in merged["link"]]
    keys = merged["text"].map(normalize_ar)
    return merged[~keys.duplicated()].reset_index(drop=True)
