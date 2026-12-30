"""يبني بيانات تأثير الذكاء الاصطناعي على المهن من ملف منظمة العمل الدولية (ورقة العمل 140، رخصة CC BY 4.0).

المصدر: https://github.com/pgmyrek/2025_GenAI_scores_ISCO08
التشغيل: python prep_exposure.py Final_Scores_ISCO08_Gmyrek_et_al_2025.xlsx
الأسماء العربية ترجمة فريق نواة وليست ترجمة رسمية، وتبقى كما هي في data/research/ilo_*.csv عند إعادة البناء.
"""
import sys

import pandas as pd

import config

LEVELS = {"Not Exposed": 0, "Minimal Exposure": 1, "Exposed: Gradient 1": 2, "Exposed: Gradient 2": 3,
          "Exposed: Gradient 3": 4, "Exposed: Gradient 4": 5}


def build(raw: pd.DataFrame, titles: dict, tasks: dict) -> tuple:
    """(المهن، المهام). يرفض اسمًا عربيًا ناقصًا أو درجة خارج 0–1 أو مستوى غير معروف."""
    jobs = raw.drop_duplicates("ISCO_08")
    missing = [c for c in jobs["ISCO_08"] if c not in titles]
    unknown = set(raw["potential25"]) - set(LEVELS)
    if missing or unknown or not raw["score_2025"].between(0, 1).all():
        raise ValueError(f"بيانات ناقصة أو غير معروفة: {missing[:5]} {unknown}")
    jobs = pd.DataFrame({"code": jobs["ISCO_08"], "ar": jobs["ISCO_08"].map(titles), "en": jobs["Title"].str.split().str.join(" "),
                         "score": jobs["mean_score_2025"].round(2), "level": jobs["potential25"].map(LEVELS)})
    keys = list(zip(raw["ISCO_08"], raw["taskID"]))
    work = pd.DataFrame({"code": raw["ISCO_08"], "task": raw["taskID"], "score": raw["score_2025"].round(2),
                         "ar": [tasks.get(k, "") for k in keys], "en": raw["Task_ISCO"].str.replace("‚Äô", "'").str.strip(" ;.").str.split().str.join(" ")})
    if set(tasks) - set(keys):
        raise ValueError("ترجمة لمهمة غير موجودة")
    return jobs, work


if __name__ == "__main__":
    old_jobs = pd.read_csv(config.RESEARCH_DIR / "ilo_jobs.csv")
    old_tasks = pd.read_csv(config.RESEARCH_DIR / "ilo_tasks.csv", keep_default_na=False)
    named = old_tasks[old_tasks["ar"] != ""]
    results = build(pd.read_excel(sys.argv[1]), dict(zip(old_jobs["code"], old_jobs["ar"])),
                    dict(zip(zip(named["code"], named["task"]), named["ar"])))
    for name, frame in zip(("ilo_jobs", "ilo_tasks"), results):
        frame.to_csv(config.RESEARCH_DIR / f"{name}.csv", index=False)
        print(name, len(frame))
