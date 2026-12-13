"""Adzuna India job search API client (KDD step 1, data integration: second source).

Naukri and AmbitionBox block AI agents in robots.txt, so new postings come from
Adzuna's official API (country 'in'). Adzuna gives posted dates, salary and category;
it has no skills field, so skills are extracted later from title + description
(etl.transform.extract_skills_from_text).

Budget rule: at most 25 API calls ever. Every response is cached in data/raw/adzuna/
and a cached page is never requested again. Every real call is appended to a ledger
file; the client refuses to call once the ledger holds MAX_TOTAL_CALLS entries.

Run:
    python -m etl.scrapers.adzuna --plan           # show the call plan, no calls
    python -m etl.scrapers.adzuna --test           # 1 call: first query, page 1
    python -m etl.scrapers.adzuna --run            # whole plan (cached pages are free)
    python -m etl.scrapers.adzuna --load           # cached JSON -> staging.adzuna_jobs
"""

import argparse
import json
import logging
import time
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd
import requests
from sqlalchemy import text

from backend.app.core.config import get_settings
from backend.app.core.logging import setup_logging
from backend.app.db.engine import get_engine

logger = logging.getLogger(__name__)

API_URL = "https://api.adzuna.com/v1/api/jobs/in/search/{page}"
CACHE_DIR = Path("data/raw/adzuna")
LEDGER_PATH = CACHE_DIR / "call_ledger.jsonl"
SOURCE = "adzuna"
MAX_TOTAL_CALLS = 25
RESULTS_PER_PAGE = 50
PAGES_PER_QUERY = 4
# Only postings from the last year, so the time dimension spans months, not 2019-2026.
# (The test page machine_learning_p1 was fetched before this filter; old rows are dropped
# in the transform by the same 365-day rule.)
MAX_DAYS_OLD = 365
SECONDS_BETWEEN_CALLS = 2.0
QUERIES = [
    "machine learning",
    "data science",
    "data engineering",
    "nlp",
    "computer vision",
    "generative ai",
]


# --------------------------------------------------------------------------- cache + budget


def cache_path(query: str, page: int) -> Path:
    """File holding the cached JSON response for one query page."""
    return CACHE_DIR / f"{query.replace(' ', '_')}_p{page}.json"


def calls_used() -> int:
    """Number of real API calls made so far (lines in the ledger)."""
    if not LEDGER_PATH.exists():
        return 0
    return sum(1 for line in LEDGER_PATH.read_text().splitlines() if line.strip())


def call_plan() -> list[tuple[str, int, bool]]:
    """Every (query, page) we intend to fetch, and whether it is already cached."""
    return [
        (query, page, cache_path(query, page).exists())
        for query in QUERIES
        for page in range(1, PAGES_PER_QUERY + 1)
    ]


# --------------------------------------------------------------------------- fetching


def fetch_page(query: str, page: int) -> dict:
    """Return one search page: from the cache if present, else one API call (then cached).

    Raises RuntimeError if the call budget is spent or the API answers with an error.
    The error message never contains the URL, because it carries the API key.
    """
    path = cache_path(query, page)
    if path.exists():
        return json.loads(path.read_text())

    used = calls_used()
    if used >= MAX_TOTAL_CALLS:
        raise RuntimeError(f"Adzuna call budget spent ({used}/{MAX_TOTAL_CALLS}); not calling")

    settings = get_settings()
    if not settings.adzuna_app_id or not settings.adzuna_app_key:
        raise RuntimeError("ADZUNA_APP_ID / ADZUNA_APP_KEY missing in .env")

    params = {
        "app_id": settings.adzuna_app_id,
        "app_key": settings.adzuna_app_key,
        "what": query,
        "results_per_page": RESULTS_PER_PAGE,
        "max_days_old": MAX_DAYS_OLD,
        "content-type": "application/json",
    }
    response = requests.get(API_URL.format(page=page), params=params, timeout=30)
    _record_call(query, page, response.status_code)
    if response.status_code != 200:
        raise RuntimeError(f"Adzuna returned HTTP {response.status_code} for {query!r} p{page}")

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(response.text)
    data = response.json()
    logger.info(
        "Fetched %r page %d: %d results (total available %s); calls used %d/%d",
        query,
        page,
        len(data.get("results", [])),
        data.get("count"),
        calls_used(),
        MAX_TOTAL_CALLS,
    )
    return data


def _record_call(query: str, page: int, status: int) -> None:
    """Append one real API call to the budget ledger (counts even if the call failed)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    entry = {"at": datetime.now(UTC).isoformat(), "query": query, "page": page, "status": status}
    with LEDGER_PATH.open("a") as ledger:
        ledger.write(json.dumps(entry) + "\n")


def run_plan() -> None:
    """Fetch every planned page; stop a query early when a page comes back short."""
    for query in QUERIES:
        for page in range(1, PAGES_PER_QUERY + 1):
            cached = cache_path(query, page).exists()
            data = fetch_page(query, page)
            if not cached:
                time.sleep(SECONDS_BETWEEN_CALLS)
            if len(data.get("results", [])) < RESULTS_PER_PAGE:
                break  # no more results for this query: save the remaining calls


# --------------------------------------------------------------------------- parsing + load


def parse_posted_date(created: str | None) -> date | None:
    """Adzuna 'created' (ISO 8601, e.g. 2026-12-01T10:04:22Z) -> calendar date."""
    if not created:
        return None
    return datetime.fromisoformat(created.replace("Z", "+00:00")).date()


def result_to_row(result: dict, query: str, scrape_date: date) -> dict:
    """Map one Adzuna result onto the staging columns (seed columns + Adzuna fields)."""
    location = result.get("location") or {}
    predicted = result.get("salary_is_predicted")
    return {
        "adzuna_id": str(result["id"]),
        "title": result.get("title"),
        "company_name": (result.get("company") or {}).get("display_name"),
        "location": location.get("display_name"),
        "job_description": result.get("description"),
        "category": (result.get("category") or {}).get("label"),
        "location_area": json.dumps(location.get("area") or []),
        "latitude": result.get("latitude"),
        "longitude": result.get("longitude"),
        "salary_min": result.get("salary_min"),
        "salary_max": result.get("salary_max"),
        "salary_is_predicted": None if predicted is None else str(predicted) == "1",
        "contract_type": result.get("contract_type"),
        "contract_time": result.get("contract_time"),
        "redirect_url": result.get("redirect_url"),
        "created_raw": result.get("created"),
        "posted_date": parse_posted_date(result.get("created")),
        "scrape_date": scrape_date,
        "date_is_approximate": False,
        "search_query": query,
        "source": SOURCE,
    }


def cached_rows() -> pd.DataFrame:
    """All cached results as staging rows; a job found by several queries is kept once."""
    rows = []
    for query, page, cached in call_plan():
        if not cached:
            continue
        path = cache_path(query, page)
        scrape_date = datetime.fromtimestamp(path.stat().st_mtime, UTC).date()
        for result in json.loads(path.read_text()).get("results", []):
            rows.append(result_to_row(result, query, scrape_date))
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.drop_duplicates(subset="adzuna_id", keep="first").reset_index(drop=True)


def load_to_staging() -> int:
    """Replace staging.adzuna_jobs with every cached result (idempotent)."""
    df = cached_rows()
    df["loaded_at"] = datetime.now(UTC)
    with get_engine().begin() as conn:
        conn.execute(text("TRUNCATE staging.adzuna_jobs RESTART IDENTITY"))
        df.to_sql("adzuna_jobs", conn, schema="staging", if_exists="append", index=False)
    logger.info("Loaded %d unique Adzuna postings into staging.adzuna_jobs", len(df))
    return len(df)


def print_plan() -> None:
    """Show the call plan and the remaining budget without calling the API."""
    plan = call_plan()
    to_call = sum(not cached for _, _, cached in plan)
    for query, page, cached in plan:
        print(f"{query:<18} page {page}  {'cached' if cached else 'to call'}")
    print(f"Planned pages {len(plan)}, cached {len(plan) - to_call}, calls needed {to_call}")
    print(f"Calls used {calls_used()}/{MAX_TOTAL_CALLS}")


if __name__ == "__main__":
    setup_logging()
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--plan", action="store_true")
    group.add_argument("--test", action="store_true")
    group.add_argument("--run", action="store_true")
    group.add_argument("--load", action="store_true")
    args = parser.parse_args()
    if args.plan:
        print_plan()
    elif args.test:
        fetch_page(QUERIES[0], 1)
    elif args.run:
        run_plan()
    else:
        load_to_staging()
