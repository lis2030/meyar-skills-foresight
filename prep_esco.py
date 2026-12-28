"""تجهيز ملفات خفيفة في data/processed/.

    python prep_esco.py --demo-seed   # بيانات تجريبية
    python prep_esco.py               # ملفات ESCO الخام من data/raw/
    python prep_esco.py --refresh-papers   # نشر أحدث الأبحاث لكل وظيفة
    python prep_esco.py --refresh-foresight --scope arab   # نشر أعداد OpenAlex حقيقية للزوار
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

import config
from engine import foresight_radar, isced, research
from engine.catalog import DOMAINS, FUTURE_SKILLS
from engine.common import normalize_ar, split_labels
from engine.demo_seed import DEMO_ADS, DEMO_COUNTS, DEMO_OCCUPATIONS, LOCAL_OCCUPATIONS

SCHEMA = 2
OCC_COLS = ["occupation_uri", "isco_group", "prefLabel_ar", "altLabels_ar", "prefLabel_en", "isced_f", "source", "search_norm"]
SKILL_COLS = ["skill_uri", "prefLabel_ar", "altLabels_ar", "hiddenLabels_ar", "prefLabel_en", "skill_type", "source", "search_norm", "isced_f"]
REL_COLS = ["occupation_uri", "skill_uri", "relation_type"]


def clean_spaces(text) -> str:
    return " ".join(text.split()) if isinstance(text, str) else ""


def split_gender(label: str):
    """'محلل / محللة البيانات' -> ('محلل البيانات', ['محللة البيانات'])."""
    label = clean_spaces(label)
    parts = [p.strip() for p in label.split("/")]
    if len(parts) != 2 or not all(parts):
        return label, []
    male, female = parts[0].split(), parts[1].split()
    a, b = normalize_ar(male[0]), normalize_ar(female[0])
    # صيغتا المذكر والمؤنث تتشاركان البداية؛ غير ذلك تبقى الشرطة كما هي
    if a[:3] != b[:3]:
        return label, []
    if len(male) < len(female):
        male += female[len(male):]
    elif len(female) < len(male):
        female += male[len(female):]
    return " ".join(male), [" ".join(female)]


def _search_norm(*groups) -> str:
    labels = []
    for g in groups:
        labels += g if isinstance(g, list) else [g]
    return "|".join(dict.fromkeys(filter(None, (normalize_ar(x) for x in labels))))


def occupation_row(uri, isco, pref, alts, en, fields, source):
    return [uri, isco, pref, "|".join(alts), en, fields, source, _search_norm(pref, alts, en)]


def skill_row(uri, pref, alts, hidden, en, skill_type, source, fields=""):
    return [uri, pref, "|".join(alts), "|".join(hidden), en, skill_type, source, _search_norm(pref, alts, hidden, en), fields]


def seed_entries(entries, prefix, source):
    tags = {s["name"]: "|".join(s["fields"]) for s in FUTURE_SKILLS}
    occs, skills, rels = [], {}, []
    for i, e in enumerate(entries, 1):
        uri = f"{prefix}:occupation/{i}"
        occs.append(occupation_row(uri, e["isco"], e["name"], e["alts"], e["en"], e["fields"], source))
        for rel_type, names in (("essential", e["essential"]), ("optional", e["optional"])):
            for name in names:
                skill_uri = f"seed:skill/{normalize_ar(name).replace(' ', '-')}"
                skills.setdefault(skill_uri, skill_row(skill_uri, name, [], [], "", "skill/competence", source,
                                                        tags.get(name, e["fields"])))
                rels.append([uri, skill_uri, rel_type])
    return (pd.DataFrame(occs, columns=OCC_COLS),
            pd.DataFrame(list(skills.values()), columns=SKILL_COLS),
            pd.DataFrame(rels, columns=REL_COLS))


def _read_raw(raw_dir: Path, name: str, required=True):
    path = raw_dir / name
    if not path.exists():
        if required:
            raise FileNotFoundError(f"الملف {path} غير موجود. استخدم --demo-seed للتجربة.")
        return None
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


ISCED_URI = re.compile(r"/isced-f/(\d{2,4})$")


def knowledge_fields(hierarchy) -> dict:
    """عمود المعرفة في ESCO مرتب على ISCED-F: نصعد من المفهوم حتى مجموعة ‎.../isced-f/NNNN."""
    if hierarchy is None or not {"conceptUri", "broaderUri"} <= set(hierarchy.columns):
        return {}
    parent = dict(zip(hierarchy["conceptUri"], hierarchy["broaderUri"]))
    out = {}
    for uri in parent:
        node = uri
        for _ in range(12):  # سقف يمنع الدوران لو كان الملف معطوبًا
            node = parent.get(node, "")
            found = ISCED_URI.search(node)
            if found or not node:
                break
        code = isced.canonical(found.group(1)) if node and found else ""
        if code:
            out[uri] = code
    return out


def occupation_fields(isco: str, codes) -> str:
    """ربط ISCO التقريبي، مع أكثر مجالين تكرارًا في المعارف الأساسية للمهنة إن توفرت."""
    common = [code for code, count in Counter(codes).most_common(2) if count >= 2]
    return "|".join(dict.fromkeys(isced.split_tags(isced.from_isco(isco)) + common))


def process_raw(raw_dir: Path):
    occ = _read_raw(raw_dir, "occupations_ar.csv")
    skl = _read_raw(raw_dir, "skills_ar.csv")
    rel = _read_raw(raw_dir, "occupationSkillRelations_ar.csv")
    occ_en = _read_raw(raw_dir, "occupations_en.csv", required=False)

    fields = knowledge_fields(_read_raw(raw_dir, "broaderRelationsSkillPillar_ar.csv", required=False))
    essential = {}
    for r in rel[rel["relationType"] == "essential"].itertuples():
        if r.skillUri in fields:
            essential.setdefault(r.occupationUri, []).append(fields[r.skillUri])

    # عمودا العناوين في ملف العلاقات إنجليزيان: نستفيد منهما كمرجع ثانوي فقط
    occ_en_map = dict(zip(rel["occupationUri"], rel.get("occupationLabel", "")))
    if occ_en is not None:
        occ_en_map.update(zip(occ_en["conceptUri"], occ_en["preferredLabel"]))
    skill_en_map = dict(zip(rel["skillUri"], rel.get("skillLabel", "")))

    occ_rows = []
    for r in occ.to_dict("records"):
        pref, female = split_gender(r["preferredLabel"])
        alts = [clean_spaces(x) for x in split_labels(r.get("altLabels", ""))]
        occ_rows.append(occupation_row(r["conceptUri"], r.get("iscoGroup", ""), pref, female + alts,
                                       clean_spaces(occ_en_map.get(r["conceptUri"], "")),
                                       occupation_fields(r.get("iscoGroup", ""), essential.get(r["conceptUri"], [])),
                                       "esco"))
    skill_rows = [
        skill_row(r["conceptUri"], clean_spaces(r["preferredLabel"]), split_labels(r.get("altLabels", "")),
                  split_labels(r.get("hiddenLabels", "")), clean_spaces(skill_en_map.get(r["conceptUri"], "")),
                  r.get("skillType", ""), "esco", fields.get(r["conceptUri"], ""))
        for r in skl.to_dict("records")
    ]
    occupations = pd.DataFrame(occ_rows, columns=OCC_COLS)
    skills = pd.DataFrame(skill_rows, columns=SKILL_COLS)
    relations = rel.rename(columns={"occupationUri": "occupation_uri", "skillUri": "skill_uri",
                                    "relationType": "relation_type"})[REL_COLS]
    known = relations["occupation_uri"].isin(occupations["occupation_uri"]) & relations["skill_uri"].isin(skills["skill_uri"])
    return occupations, skills, relations[known].drop_duplicates()


def build_cache() -> dict:
    return {
        "source": "illustrative",
        "notice": config.ILLUSTRATIVE_NOTICE,
        "years": config.FORESIGHT_YEARS,
        "domains": {d: {"query": DOMAINS[d][1], "counts": DEMO_COUNTS[d]} for d in DOMAINS},
    }


def build(out_dir: Path = config.PROCESSED_DIR, demo: bool = False, raw_dir: Path = config.RAW_DIR) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    local = seed_entries(LOCAL_OCCUPATIONS, "local", "local")
    if demo:
        base = seed_entries(DEMO_OCCUPATIONS, "demo", "demo")
    else:
        base = process_raw(Path(raw_dir))
    occupations = pd.concat([base[0], local[0]], ignore_index=True)
    skills = pd.concat([base[1], local[1]], ignore_index=True).drop_duplicates("skill_uri")
    relations = pd.concat([base[2], local[2]], ignore_index=True)

    occupations.to_csv(out_dir / "occupations.csv.gz", index=False)
    skills.to_csv(out_dir / "skills.csv.gz", index=False)
    relations.to_csv(out_dir / "relations.csv.gz", index=False)
    pd.DataFrame(DEMO_ADS).to_csv(out_dir / "market_snapshot.csv", index=False)

    cache_path = out_dir / "foresight_cache.json"
    # لا نستبدل كاشًا حقيقيًا من OpenAlex بالبيانات الاسترشادية
    if not cache_path.exists() or json.loads(cache_path.read_text(encoding="utf-8")).get("source") == "illustrative":
        cache_path.write_text(json.dumps(build_cache(), ensure_ascii=False, indent=1), encoding="utf-8")

    meta = {"schema": SCHEMA, "mode": "demo" if demo else "esco",
            "occupations": len(occupations), "skills": len(skills), "relations": len(relations)}
    # الإسناد يُكتب مع بيانات ESCO الفعلية فقط، ولا يُنسب إليها ملف العينة التجريبية
    meta |= ({"notice": config.ESCO_DEMO_FOOTER} if demo else
             {"esco_version": config.ESCO_VERSION, "attribution": config.ESCO_ATTRIBUTION,
              "notice": config.ESCO_MODIFIED_NOTICE})
    (out_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return meta


def refresh_foresight(scope: str = "world") -> int:
    """نشر مقصود لأعداد OpenAlex في الكاش الذي يراه الزوار. لا يتغير الكاش عند أي فشل."""
    data = foresight_radar.get_data(offline=False, scope=scope)
    if data.get("warning"):
        print(data["warning"], file=sys.stderr)
        return 1
    if data.get("save_error"):
        print(f"وصلت البيانات لكن تعذر حفظها ({data['save_error']}). لم يتغير الكاش.", file=sys.stderr)
        return 1
    print(f"حُفظت أعداد {len(data['domains'])} مجالًا. النطاق: {config.SCOPES[scope]}.")
    return 0


def refresh_papers() -> int:
    """نشر أحدث الأبحاث لكل وظيفة في data/processed/papers.json."""
    try:
        print(f"حُفظ {research.refresh()} بحثًا.")
    except (research.requests.RequestException, OSError, ValueError, KeyError, TypeError) as error:
        print(f"تعذر تحديث الأبحاث ({type(error).__name__}). لم يتغير الملف.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo-seed", action="store_true")
    parser.add_argument("--refresh-foresight", action="store_true")
    parser.add_argument("--refresh-papers", action="store_true")
    parser.add_argument("--scope", choices=list(config.SCOPES), default="world")
    args = parser.parse_args()
    if args.refresh_foresight:
        sys.exit(refresh_foresight(args.scope))
    if args.refresh_papers:
        sys.exit(refresh_papers())
    print(json.dumps(build(demo=args.demo_seed), ensure_ascii=False, indent=2))
