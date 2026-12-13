"""KDD step 1, data integration: land raw source data in the staging schema, unchanged.

Run: python -m etl.extract
"""

import json
import logging
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup
from sqlalchemy import text

from backend.app.core.logging import setup_logging
from backend.app.db.engine import get_engine

logger = logging.getLogger(__name__)

SEED_PATH = Path("data/seed/indian_jobs.csv")
SEED_SOURCE = "naukri_seed"
SEED_SCRAPE_DATE = date(2026, 4, 10)  # seed file creation date

# Original CSV header -> staging column name (see migration 0002).
SEED_COLUMN_MAP = {
    "": "row_index",
    "title": "title",
    "companyName": "company_name",
    "location": "location",
    "tagsAndSkills": "tags_and_skills",
    "experience": "experience",
    "minimumExperience": "minimum_experience",
    "maximumExperience": "maximum_experience",
    "jobDescription": "job_description",
    "skills_list": "skills_list",
    "role_category": "role_category",
    "all_skills": "all_skills",
    "skill_set": "skill_set",
    "exp_bucket": "exp_bucket",
}


def read_seed_csv(path: Path = SEED_PATH) -> pd.DataFrame:
    """Read the seed CSV with every value as a string, exactly as written in the file."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    df = df.rename(columns={"Unnamed: 0": ""}).rename(columns=SEED_COLUMN_MAP)
    missing = set(SEED_COLUMN_MAP.values()) - set(df.columns)
    if missing:
        raise ValueError(f"Seed CSV is missing columns: {sorted(missing)}")
    return df


def load_seed_to_staging(path: Path = SEED_PATH) -> int:
    """Replace the contents of staging.naukri_seed with the seed CSV, adding lineage columns.

    Idempotent: truncates first, so re-running never duplicates rows.
    """
    df = read_seed_csv(path)
    df["source"] = SEED_SOURCE
    df["loaded_at"] = datetime.now(UTC)
    # No posting date in the seed: use the scrape day, flagged approximate (quarter level only).
    df["posted_date"] = SEED_SCRAPE_DATE
    df["scrape_date"] = SEED_SCRAPE_DATE
    df["date_is_approximate"] = True
    with get_engine().begin() as conn:
        conn.execute(text("TRUNCATE staging.naukri_seed RESTART IDENTITY"))
        df.to_sql("naukri_seed", conn, schema="staging", if_exists="append", index=False)
    logger.info("Loaded %d rows from %s into staging.naukri_seed", len(df), path)
    return len(df)


# --------------------------------------------------------------------------- Naukri HF dataset

HF_PATH = Path("data/seed/naukri_data_scientist.jsonl")
HF_SOURCE = "naukri_hf"  # Hugging Face muhammetakkurt/naukri-jobs-dataset, CC BY-NC 4.0


def html_to_text(html: object) -> str | None:
    """Strip HTML tags from a job description (the seed descriptions are plain text)."""
    if not isinstance(html, str) or not html.strip():
        return None
    return " ".join(BeautifulSoup(html, "html.parser").get_text(" ").split())


def hf_record_to_row(record: dict) -> dict:
    """Map one JSON record onto the staging columns (seed columns + fields only HF has).

    Values stay as sent except the description, whose HTML is reduced to text so every
    source has the same format (data integration: schema and format unification).
    """
    ambition = record.get("ambitionBoxData") or {}
    rating = ambition.get("AggregateRating")
    created = record.get("createdDate")
    return {
        "job_id": str(record["jobId"]),
        "title": record.get("title"),
        "company_name": record.get("companyName"),
        "location": record.get("location"),
        "tags_and_skills": record.get("tagsAndSkills"),
        "experience": record.get("experience"),
        "job_description": html_to_text(record.get("jobDescription")),
        "company_id": record.get("companyId"),
        "salary_text": record.get("salary"),
        "is_consultant": bool(record.get("consultant", False)),
        "ambitionbox_rating": float(rating) if rating not in (None, "") else None,
        "ambitionbox_reviews": ambition.get("ReviewsCount"),
        "jd_url": record.get("jdURL"),
        "created_raw": created,
        "posted_date": pd.to_datetime(created).date() if created else None,
    }


def load_naukri_hf_to_staging(path: Path = HF_PATH) -> int:
    """Replace staging.naukri_hf with every record of the JSONL file (idempotent).

    All rows are landed, old ones included: selecting the time window is a KDD
    preprocessing step (etl.transform.select_posting_window), not done here.
    """
    with path.open(encoding="utf-8") as f:
        df = pd.DataFrame(hf_record_to_row(json.loads(line)) for line in f if line.strip())
    df["source"] = HF_SOURCE
    df["loaded_at"] = datetime.now(UTC)
    # createdDate is an exact posting time; the dataset was collected after its newest posting.
    df["scrape_date"] = max(d for d in df["posted_date"] if d is not None)
    df["date_is_approximate"] = False
    with get_engine().begin() as conn:
        conn.execute(text("TRUNCATE staging.naukri_hf RESTART IDENTITY"))
        df.to_sql("naukri_hf", conn, schema="staging", if_exists="append", index=False)
    logger.info("Loaded %d rows from %s into staging.naukri_hf", len(df), path)
    return len(df)


if __name__ == "__main__":
    setup_logging()
    load_seed_to_staging()
    load_naukri_hf_to_staging()
