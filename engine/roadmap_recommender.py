"""مسارات التعلم الشخصية، وتشمل منطق التوصية من النظام السابق (مسارات/دورات/مصادر)."""
import ast
from datetime import date
from difflib import get_close_matches
from html import escape
from itertools import chain, zip_longest
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd

import config
from engine import isced
from engine.catalog import FUTURE_SKILLS
from engine.common import normalize_ar
from engine.curriculum_gap import html_document

PHASES = ["1. التأسيس", "2. المهارات الأساسية للمهنة", "3. مهارات المستقبل", "4. التطبيق ومشروع التخرج المهني"]
HOURS = {"essential": 45, "future": 35, "optional": 25}
PROJECT_HOURS = 60


def safe_list(value) -> list:
    try:
        parsed = ast.literal_eval(value)
        if isinstance(parsed, list):
            return [str(s).strip() for s in parsed if str(s).strip()]
    except (ValueError, SyntaxError, TypeError):
        pass
    return [s.strip() for s in str(value).replace("،", ",").split(",") if s.strip() and s.strip() != "nan"]


def load_user_data(user_dir: Path | None = None) -> dict:
    """ملفات النظام السابق من data/user/ إن وُجدت."""
    folders = [Path(user_dir)] if user_dir else [config.USER_DIR, config.RESEARCH_DIR]
    frames = {}
    for name in ("learning_paths", "courses", "resources"):
        path = next((f / f"{name}.csv" for f in folders if (f / f"{name}.csv").exists()), None)
        frames[name] = pd.read_csv(path) if path else None
    return frames


def has_skill(skill: str, owned: list) -> bool:
    return bool(get_close_matches(normalize_ar(skill), [normalize_ar(o) for o in owned], n=1, cutoff=0.75))


def match_paths(paths: pd.DataFrame, user_skills: list, industry: str, level: int) -> list:
    """نفس قاعدة النظام السابق: نفس المجال، وفرق صعوبة لا يزيد عن 1، وتشابه 0.75."""
    results = []
    for row in paths[paths["industry"] == industry].to_dict("records"):
        skills = safe_list(row["skills"])
        if not skills or abs(int(row["difficulty"]) - level) > 1:
            continue
        matched = [s for s in skills if has_skill(s, user_skills)]
        if matched:
            results.append({"path_id": row["path_id"], "skills": skills, "matched": matched,
                            "match_percentage": int(100 * len(matched) / len(skills))})
    return sorted(results, key=lambda r: -r["match_percentage"])


def resources_for(skill: str, courses: pd.DataFrame | None, limit: int = 3) -> list:
    links = []
    if courses is not None:
        related = courses["related_skill"].fillna("").map(normalize_ar)
        found = courses[related.str.contains(normalize_ar(skill), regex=False)]
        for row in found.head(limit).to_dict("records"):
            url = str(row["course_url"])
            if url.startswith(("http://", "https://")):
                links.append((str(row["course_name"]), url))
    if not links:
        links.append((f"بحث: تعلم {skill}", f"https://www.google.com/search?q={quote_plus(skill + ' تعلم')}"))
    return links


def months_until(graduation_year: int, today: date | None = None) -> int:
    today = today or date.today()
    # التخرج في يونيو
    return max((graduation_year - today.year) * 12 + (6 - today.month), 0)


def future_skills(field: str, momentum: dict) -> list:
    """مهارات المجال حسب الزخم، بالتناوب بين التخصصية والأفقية حتى لا تتطابق خطط كل التخصصات."""
    suited = sorted((s for s in FUTURE_SKILLS if isced.matches(s["fields"], field)),
                    key=lambda s: -(momentum.get(s["domain"]) or 0))
    special = [s for s in suited if not isced.is_transversal(s["fields"])]
    shared = [s for s in suited if isced.is_transversal(s["fields"])]
    return [s for s in chain.from_iterable(zip_longest(special, shared)) if s]


def build_roadmap(thesaurus, occupation_uri: str, field: str, graduation_year: int, current_skills: list,
                  weekly_hours: int, momentum: dict, courses: pd.DataFrame | None = None,
                  today: date | None = None) -> dict:
    if weekly_hours <= 0:
        raise ValueError("ساعات التعلم الأسبوعية يجب أن تكون أكبر من صفر")
    role = thesaurus.skills_for(occupation_uri)
    catalog = {s["name"]: s for s in FUTURE_SKILLS}
    needed, seen = [], set()

    def add(name, phase, kind):
        if name not in seen:
            seen.add(name)
            if not has_skill(name, current_skills):
                needed.append({"skill": name, "phase": phase, "hours": HOURS[kind],
                               "momentum": momentum.get(catalog.get(name, {}).get("domain"))})

    for row in role[role["relation_type"] == "essential"].head(10).itertuples():
        add(row.prefLabel_ar, 1, "essential")
    future = future_skills(isced.resolve(field), momentum)
    # كلما بعد التخرج زاد وزن المهارات الصاعدة
    for skill in future[:2 + max(graduation_year - 2027, 0) // 2]:
        add(skill["name"], 2, "future")
    for row in role[role["relation_type"] == "optional"].head(6).itertuples():
        add(row.prefLabel_ar, 2, "optional")

    phases = [{"title": t, "skills": []} for t in PHASES]
    foundations = {"تحليل البيانات", "هندسة الأوامر", "الأمن السيبراني وحماية البيانات"}
    for item in needed:
        index = 0 if item["skill"] in foundations else item["phase"]
        item["resources"] = resources_for(item["skill"], courses)
        phases[index]["skills"].append(item)
    for phase in phases:
        phase["hours"] = sum(i["hours"] for i in phase["skills"])
    phases[3]["hours"] += PROJECT_HOURS
    total = sum(p["hours"] for p in phases)
    needed_months = round(total / (weekly_hours * 4.33), 1)
    available = months_until(graduation_year, today)
    return {"phases": phases, "total_hours": total, "needed_months": needed_months,
            "available_months": available, "feasible": needed_months <= available,
            "graduation_year": graduation_year}


def roadmap_html(roadmap: dict, occupation: str, note: str = "", mode: str = "demo", institution: str = "") -> str:
    body = (f"<p><b>المهنة المستهدفة:</b> {escape(occupation)} — <b>سنة التخرج:</b> {roadmap['graduation_year']}</p>"
            f"<p>إجمالي الساعات: {roadmap['total_hours']:,} — المدة: {roadmap['needed_months']} شهرًا من "
            f"{roadmap['available_months']} متاحة.</p>")
    for phase in roadmap["phases"]:
        body += f"<h2>{escape(phase['title'])} ({phase['hours']:,} ساعة)</h2><ul>"
        for item in phase["skills"]:
            links = " | ".join(f'<a href="{escape(u)}">{escape(n)}</a>' for n, u in item["resources"])
            body += f"<li><b>{escape(item['skill'])}</b> — {links}</li>"
        if phase["title"] == PHASES[3]:
            body += f"<li>مشروع تطبيقي وملف أعمال ({PROJECT_HOURS} ساعة)</li>"
        body += "</ul>"
    return html_document("خريطة التعلم الشخصية", body, note, mode, institution)
