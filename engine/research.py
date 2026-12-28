"""أبحاث علمية لكل وظيفة من OpenAlex. تُنشر بأمر مقصود وتُقرأ من ملف، فلا يستهلك الزوار المفتاح."""
import json
import os
from pathlib import Path
from urllib.parse import quote_plus

import requests

import config
from engine.future import JOBS

PAPERS_FILE = "papers.json"


def scholar_link(query: str, since: int | None = 2021) -> str:
    recent = f"as_ylo={since}&" if since else ""
    return f"https://scholar.google.com/scholar?{recent}q={quote_plus(query)}"


def fetch_papers(query: str, api_key: str | None = None, session=requests, limit: int = 4) -> list:
    params = {"search": query, "filter": "from_publication_date:2021-01-01,type:article",
              "sort": "relevance_score:desc", "per_page": limit}
    key = api_key or os.getenv("OPENALEX_API_KEY")
    if key:
        params["api_key"] = key
    response = session.get(config.OPENALEX_URL, params=params, timeout=10)
    response.raise_for_status()
    papers = []
    for work in response.json()["results"]:
        url = work.get("doi") or work.get("id") or ""
        if work.get("title") and url.startswith("https://"):
            papers.append({"title": work["title"], "year": work.get("publication_year"), "url": url,
                           "cited": work.get("cited_by_count") or 0})
    return papers


def refresh(path: Path | None = None, session=requests) -> int:
    path = Path(path or config.PROCESSED_DIR / PAPERS_FILE)
    data = {key: fetch_papers(job["query"], session=session) for key, job in JOBS.items() if job["query"]}
    write_atomic(path, json.dumps(data, ensure_ascii=False, indent=1))
    return sum(map(len, data.values()))


def load_papers(path: Path | None = None) -> dict:
    path = Path(path or config.PROCESSED_DIR / PAPERS_FILE)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_atomic(path: Path, text: str) -> None:
    """كتابة كاملة أو لا شيء: لا يرى الزائر ملفًا ناقصًا، وأي فشل يصل لمن استدعى الدالة."""
    temporary = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
