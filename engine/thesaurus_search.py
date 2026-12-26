"""المكنز الموطّن: البحث، ومحلل الإعلانات، ومحرك جمع البيانات متعدد المصادر."""
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz

import config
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
        self._labels = [s.split("|") for s in self.occupations["search_norm"]]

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
        haystack = match_key(text)
        best, best_len = None, 0
        for index, row in enumerate(self.occupations.itertuples()):
            for label in [row.prefLabel_ar, row.prefLabel_en, *split_labels(row.altLabels_ar)]:
                length = len(match_key(label))
                if label and length > best_len and contains_term(haystack, label):
                    best, best_len = index, length
        return None if best is None else self.occupations.iloc[best]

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


def ingest_ads(*frames: pd.DataFrame) -> pd.DataFrame:
    """توحيد إعلانات من عدة مصادر مرخصة (أعمدة: text, source, country) وإزالة المكرر."""
    cleaned = []
    for frame in frames:
        if "text" not in frame.columns:
            raise ValueError("ملف الإعلانات يجب أن يحتوي على عمود text")
        frame = frame.copy()
        for column in ("source", "country"):
            if column not in frame.columns:
                frame[column] = UNKNOWN
        cleaned.append(frame[["source", "country", "text"]].dropna(subset=["text"]))
    merged = pd.concat(cleaned, ignore_index=True)
    merged = merged[merged["text"].astype(str).str.strip() != ""]
    keys = merged["text"].astype(str).map(normalize_ar)
    return merged[~keys.duplicated()].reset_index(drop=True)
