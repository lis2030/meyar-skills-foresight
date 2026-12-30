"""رادار الاستشراف: OpenAlex مباشر مع كاش محلي (Offline-First)."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

import config
from engine import isced
from engine.catalog import DOMAIN_FIELDS, DOMAINS
from engine.research import write_atomic

CATEGORIES = ["صاعدة بقوة", "نمو مستقر", "معرضة للتشبع", "منحسرة"]


def cagr(start: float, end: float, periods: int) -> float:
    if start <= 0 or end < 0 or periods <= 0:
        return 0.0
    return (end / start) ** (1 / periods) - 1


def metrics(counts: list) -> dict:
    """نمو آخر 4 سنوات، والتسارع = نمو آخر سنتين ناقص نمو السنتين قبلهما."""
    if len(counts) < 5:
        raise ValueError("يلزم 5 سنوات على الأقل")
    growth = cagr(counts[-5], counts[-1], 4)
    recent = cagr(counts[-3], counts[-1], 2)
    previous = cagr(counts[-5], counts[-3], 2)
    acceleration = recent - previous
    # مؤشر 0..100: 70% للنمو و30% للتسارع
    g = min(max((growth + 0.10) / 0.60, 0), 1)
    a = min(max((acceleration + 0.30) / 0.60, 0), 1)
    return {"cagr": growth, "acceleration": acceleration, "momentum": round(100 * (0.7 * g + 0.3 * a), 1),
            "category": classify(growth, acceleration)}


def classify(growth: float, acceleration: float) -> str:
    if growth < -0.01:
        return "منحسرة"
    if growth >= 0.20:
        return "صاعدة بقوة"
    if growth < 0.05 or (acceleration < -0.08 and growth < 0.12):
        return "معرضة للتشبع"
    return "نمو مستقر"


def project(counts: list, last_year: int, until: int = 2031) -> dict:
    """سيناريو استرشادي بنمو متخامد (يتراجع 30% سنويًا)."""
    rate = cagr(counts[-3], counts[-1], 2)
    value, out = float(counts[-1]), {}
    for year in range(last_year + 1, until + 1):
        rate *= 0.7
        value *= 1 + rate
        out[year] = round(value)
    return out


def scope_countries(scope: str) -> list:
    """world: بلا تصفية. arab: كل الدول العربية. وإلا رمز دولة واحدة."""
    if scope not in config.SCOPES:
        raise ValueError(f"نطاق غير معروف: {scope}")
    return {"world": [], "arab": list(config.COUNTRIES)}.get(scope, [scope])


def fetch_openalex(query: str, years: list, api_key: str | None = None, session=requests, timeout=8,
                   countries: list | None = None) -> list:
    where = f'title_and_abstract.search:"{query}",publication_year:{years[0]}-{years[-1]}'
    if countries:
        where += ",authorships.institutions.country_code:" + "|".join(countries)
    params = {
        "filter": where,
        "group_by": "publication_year",
    }
    key = api_key or os.getenv("OPENALEX_API_KEY")
    if key:
        params["api_key"] = key
    response = session.get(config.OPENALEX_URL, params=params, timeout=timeout)
    response.raise_for_status()
    found = {int(g["key"]): int(g["count"]) for g in response.json()["group_by"]}
    # نطاق دولة قد يخلو فعلًا من منشورات في مجال ما؛ أما الفراغ عالميًا فيعني خللًا
    if not found and not countries:
        raise ValueError("استجابة فارغة من OpenAlex")
    return [found.get(y, 0) for y in years]


def load_cache(path: Path | None = None) -> dict:
    path = Path(path or config.PROCESSED_DIR / "foresight_cache.json")
    return json.loads(path.read_text(encoding="utf-8"))


def get_data(offline: bool = True, path: Path | None = None, session=requests, api_key=None,
             scope: str = "world") -> dict:
    """يعيد الكاش، أو بيانات حية كاملة. أي فشل يرجع للكاش دون خلط المصدرين."""
    path = Path(path or config.PROCESSED_DIR / "foresight_cache.json")
    cache = load_cache(path)
    if offline:
        return cache
    countries = scope_countries(scope)

    def fetch(query):
        return fetch_openalex(query, config.FORESIGHT_YEARS, api_key, session, countries=countries)

    try:
        live = {"source": "openalex", "notice": "", "scope": scope, "years": config.FORESIGHT_YEARS, "domains": {}}
        # 4 طلبات متوازية: أقل من حد OpenAlex وأسرع من التتابع مع كثرة المجالات
        with ThreadPoolExecutor(max_workers=4) as pool:
            queries = [query for _, query in DOMAINS.values()]
            for domain, query, counts in zip(DOMAINS, queries, pool.map(fetch, queries)):
                live["domains"][domain] = {"query": query, "counts": counts}
        if len(thin_domains(live)) == len(live["domains"]):
            raise ValueError("منشورات النطاق أقل من الحد الأدنى")
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        return {**cache, "warning": f"تعذر الاتصال بـ OpenAlex ({type(error).__name__})، تم استخدام الكاش المحلي."}
    try:
        write_atomic(path, json.dumps(live, ensure_ascii=False, indent=1))
    except OSError as error:  # العرض يستمر، ومن ينشر البيانات يعرف أن الحفظ لم يتم
        return {**live, "save_error": type(error).__name__}
    return live


def load_patents(path: Path | None = None) -> dict:
    """ملف اختياري: domain_id,year,count (من مصدر براءات مرخص)."""
    path = Path(path or config.USER_DIR / "patents.csv")
    if not path.exists():
        return {}
    df = pd.read_csv(path)
    out = {}
    for domain, group in df.groupby("domain_id"):
        series = group.groupby("year")["count"].sum()
        if all(y in series.index for y in config.FORESIGHT_YEARS[-5:]):
            out[domain] = [int(series.get(y, 0)) for y in config.FORESIGHT_YEARS]
    return out


def thin_domains(data: dict) -> list:
    """مجالات منشوراتها أقل من أن يُحسب منها نمو؛ تُستبعد من المؤشر وتُذكر صراحة."""
    return [d for d, entry in data["domains"].items() if min(entry["counts"][-5:]) < config.MIN_YEARLY_WORKS]


def in_field(domain: str, field: str) -> bool:
    return isced.matches(DOMAIN_FIELDS.get(domain, []), field)


def radar_table(data: dict, patents: dict | None = None) -> pd.DataFrame:
    rows, thin = [], set(thin_domains(data))
    for domain, entry in data["domains"].items():
        if domain in thin:
            continue
        m = metrics(entry["counts"])
        if patents and domain in patents:
            m["momentum"] = round(0.7 * m["momentum"] + 0.3 * metrics(patents[domain])["momentum"], 1)
        rows.append({"domain_id": domain, "المجال": DOMAINS.get(domain, (domain,))[0],
                     "أحدث عدد": entry["counts"][-1], "CAGR": m["cagr"], "التسارع": m["acceleration"],
                     "مؤشر الزخم": m["momentum"], "التصنيف": m["category"]})
    return pd.DataFrame(rows).sort_values("مؤشر الزخم", ascending=False, ignore_index=True)


def momentum_map(data: dict, patents: dict | None = None) -> dict:
    table = radar_table(data, patents)
    return dict(zip(table["domain_id"], table["مؤشر الزخم"]))
