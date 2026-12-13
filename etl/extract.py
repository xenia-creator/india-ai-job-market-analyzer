"""KDD step 1, data integration: land raw source data in the staging schema, unchanged.

Run: python -m etl.extract
"""

import logging
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd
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


if __name__ == "__main__":
    setup_logging()
    load_seed_to_staging()
