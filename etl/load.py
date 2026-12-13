"""Load cleaned postings into the warehouse star schema (KDD step: transformation / loading).

Flow: staging -> etl.transform.run_transform (cleaning, per source) -> this module.

1. Dimensions are upserted on their natural key (city+state, skill name, ...), so every
   run reuses the same surrogate keys.
2. Facts are upserted on posting_hash = md5(source|title|company|description). Rows whose
   hash is no longer produced by the transform are deleted (the warehouse mirrors the
   current clean data).
3. Bridges (job-skill, job-location) are emptied and rebuilt from the clean data;
   skills no posting uses any more (e.g. newly marked noise) are removed from dim_skill.

Everything runs in one transaction: a failed load leaves the warehouse unchanged.
Run: python -m etl.load
"""

import hashlib
import logging
import re
from datetime import date, timedelta

import pandas as pd
from sqlalchemy import Connection, text
from sqlalchemy.orm import Session

from backend.app.core.logging import setup_logging
from backend.app.db.engine import get_engine
from backend.app.db.models import PipelineStep
from etl.entity_resolution import resolve_companies
from etl.transform import (
    STAGING_READERS,
    STEP_LOG,
    _read_map,
    load_emerging_skills,
    load_role_families,
    run_transform,
)

logger = logging.getLogger(__name__)

UNSPECIFIED = "Unspecified"

SOURCES = {  # dim_source rows
    "naukri_seed": ("csv snapshot", "course seed file (Naukri scrape)"),
    "adzuna": ("api", "Adzuna API terms of use"),
    "naukri_hf": ("dataset", "Hugging Face muhammetakkurt/naukri-jobs-dataset, CC BY-NC 4.0"),
}

# Search query that collected a source's postings when the staging rows do not carry it.
# naukri_hf is one Naukri search for "data scientist"; the seed's queries are unknown (NULL).
SOURCE_SEARCH_QUERY = {"naukri_hf": "data scientist"}

EXPERIENCE_BUCKETS = [  # bucket, min_years_from, min_years_to, sort_order
    ("fresher", 0, 1, 1),
    ("mid", 2, 5, 2),
    ("senior", 6, None, 3),
    ("unknown", None, None, 4),
]


# --------------------------------------------------------------------------- helpers


def posting_hash(source: str, title: object, company: object, description: object) -> str:
    """Natural key of a fact row: same posting from the same source -> same hash."""
    parts = [source] + ["" if pd.isna(v) else str(v) for v in (title, company, description)]
    return hashlib.md5("|".join(parts).encode("utf-8")).hexdigest()


def load_state_regions() -> dict[str, str]:
    """Concept hierarchy for location: state -> region."""
    return {r["state"]: r["region"] for r in _read_map("state_region.csv")}


def load_skill_category_rules() -> list[tuple[str, re.Pattern[str]]]:
    """Concept hierarchy for skill: ordered (category, regex) rules, first match wins."""
    return [(r["category"], re.compile(r["pattern"])) for r in _read_map("skill_category.csv")]


def skill_category(skill: str, rules) -> str:
    for category, pattern in rules:
        if pattern.search(skill):
            return category
    return "other"


def _num(value: object) -> float | None:
    return None if value is None or pd.isna(value) else float(value)


# --------------------------------------------------------------------------- extract clean data


def build_clean_postings() -> pd.DataFrame:
    """Run the KDD preprocessing for every staging source and stack the results."""
    frames, steps = [], []
    for source, read in STAGING_READERS.items():
        STEP_LOG.clear()
        cleaned = run_transform(read())
        cleaned["source"] = source
        frames.append(cleaned)
        steps += [{"source": source, "step_order": i, **s} for i, s in enumerate(STEP_LOG, 1)]
        logger.info("load: %s gives %d clean postings", source, len(cleaned))
    postings = pd.concat(frames, ignore_index=True)

    resolved = resolve_companies(postings["company_name"]).set_index("raw_name")
    raw = (
        postings["company_name"]
        .fillna("Unknown")
        .astype(str)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )
    postings["company_entity"] = raw.map(resolved["entity"])
    postings["posting_hash"] = [
        posting_hash(s, t, c, d)
        for s, t, c, d in zip(
            postings["source"],
            postings["title"],
            postings["company_name"],
            postings["job_description"],
            strict=True,
        )
    ]
    duplicates = postings["posting_hash"].duplicated().sum()
    if duplicates:
        raise ValueError(f"{duplicates} postings share a posting_hash; dedup is broken")
    if postings["posted_date"].isna().any():
        raise ValueError("postings without posted_date cannot be given a date_key")
    postings.attrs["companies"] = resolved
    postings.attrs["steps"] = steps
    return postings


# --------------------------------------------------------------------------- dimensions


def load_dim_date(conn: Connection, postings: pd.DataFrame) -> None:
    """Time dimension: one row per day from the oldest to the newest posting."""
    dates = pd.to_datetime(postings["posted_date"]).dt.date
    first, last = dates.min(), dates.max()
    rows = []
    day: date = first
    while day <= last:
        iso = day.isocalendar()
        quarter = (day.month - 1) // 3 + 1
        rows.append(
            {
                "date_key": day.year * 10000 + day.month * 100 + day.day,
                "full_date": day,
                "day": day.day,
                "day_of_week": iso.weekday,
                "iso_week": iso.week,
                "month": day.month,
                "month_name": day.strftime("%B"),
                "quarter": quarter,
                "year_quarter": f"{day.year}-Q{quarter}",
                "year": day.year,
            }
        )
        day += timedelta(days=1)
    conn.execute(
        text("""
            INSERT INTO warehouse.dim_date VALUES
            (:date_key, :full_date, :day, :day_of_week, :iso_week, :month, :month_name,
             :quarter, :year_quarter, :year)
            ON CONFLICT (date_key) DO NOTHING
        """),
        rows,
    )
    logger.info("load_dim_date: %s .. %s (%d days)", first, last, len(rows))


def load_dim_location(conn: Connection, postings: pd.DataFrame) -> dict[tuple[str, str], int]:
    """Location dimension with city -> state -> region; 'Unspecified' row for no city."""
    regions = load_state_regions()
    places = {(UNSPECIFIED, UNSPECIFIED)}
    for locations in postings["locations"]:
        places.update((city, state or UNSPECIFIED) for city, state in locations)
    missing = sorted({s for _, s in places if s not in regions})
    if missing:
        raise ValueError(f"states missing from state_region.csv: {missing}")
    conn.execute(
        text("""
            INSERT INTO warehouse.dim_location (city, state, region)
            VALUES (:city, :state, :region)
            ON CONFLICT (city, state) DO UPDATE SET region = EXCLUDED.region
        """),
        [{"city": c, "state": s, "region": regions[s]} for c, s in sorted(places)],
    )
    result = conn.execute(text("SELECT city, state, location_key FROM warehouse.dim_location"))
    return {(city, state): key for city, state, key in result}


def company_ratings(postings: pd.DataFrame) -> pd.DataFrame:
    """AmbitionBox rating per resolved company entity (descriptive attribute of dim_company).

    Several raw names can resolve to one entity, each with its own AmbitionBox page; the
    rating backed by the most reviews wins. Entities with no rating get NULL.
    """
    columns = ["entity", "rating", "review_count"]
    if "ambitionbox_rating" not in postings.columns:
        return pd.DataFrame(columns=columns)
    rated = postings[postings["ambitionbox_rating"].notna()]
    rated = rated.sort_values("ambitionbox_reviews", ascending=False, na_position="last")
    best = rated.drop_duplicates("company_entity")
    result = pd.DataFrame(
        {
            "entity": best["company_entity"],
            "rating": best["ambitionbox_rating"].astype(float),
            "review_count": best["ambitionbox_reviews"],
        }
    )
    logger.info("company_ratings: %d company entities get an AmbitionBox rating", len(result))
    return result


def consultant_entities(postings: pd.DataFrame) -> set[str]:
    """Company entities that posted as a recruitment consultant (Naukri `consultant` flag).

    Union with the hand-made staffing_agencies.csv gives dim_company.is_staffing_agency.
    """
    if "is_consultant" not in postings.columns:
        return set()
    flagged = postings["is_consultant"].astype("boolean").fillna(False).astype(bool)
    entities = set(postings.loc[flagged, "company_entity"])
    logger.info("consultant_entities: %d companies flagged as consultants", len(entities))
    return entities


def load_dim_company(conn: Connection, postings: pd.DataFrame) -> dict[str, int]:
    """Company dimension: one row per resolved entity (see etl.entity_resolution),
    with AmbitionBox rating and review count where a source provides them."""
    resolved: pd.DataFrame = postings.attrs["companies"]
    entities = resolved.drop_duplicates("entity")[["company_name", "entity", "is_staffing_agency"]]
    entities["is_staffing_agency"] |= entities["entity"].isin(consultant_entities(postings))
    entities = entities.merge(company_ratings(postings), on="entity", how="left")
    records = [
        {
            **row,
            "rating": _num(row["rating"]),
            "review_count": None if pd.isna(row["review_count"]) else int(row["review_count"]),
        }
        for row in entities.to_dict("records")
    ]
    conn.execute(
        text("""
            INSERT INTO warehouse.dim_company
                (company_name, name_normalised, is_staffing_agency, rating, review_count)
            VALUES (:company_name, :entity, :is_staffing_agency, :rating, :review_count)
            ON CONFLICT (name_normalised) DO UPDATE
            SET company_name = EXCLUDED.company_name,
                is_staffing_agency = EXCLUDED.is_staffing_agency,
                rating = EXCLUDED.rating,
                review_count = EXCLUDED.review_count
        """),
        records,
    )
    result = conn.execute(text("SELECT name_normalised, company_key FROM warehouse.dim_company"))
    return dict(result.all())


def load_dim_role(conn: Connection, postings: pd.DataFrame) -> dict[str, int]:
    """Role dimension with role -> role_family."""
    families = load_role_families()
    roles = sorted(postings["role"].unique())
    missing = [r for r in roles if r not in families]
    if missing:
        raise ValueError(f"roles missing from role_family.csv: {missing}")
    conn.execute(
        text("""
            INSERT INTO warehouse.dim_role (role_name, role_family) VALUES (:role, :family)
            ON CONFLICT (role_name) DO UPDATE SET role_family = EXCLUDED.role_family
        """),
        [{"role": r, "family": families[r]} for r in roles],
    )
    return dict(conn.execute(text("SELECT role_name, role_key FROM warehouse.dim_role")).all())


def load_dim_experience(conn: Connection) -> dict[str, int]:
    """Experience dimension: fixed buckets, including 'unknown'."""
    conn.execute(
        text("""
            INSERT INTO warehouse.dim_experience (bucket, min_years_from, min_years_to, sort_order)
            VALUES (:b, :lo, :hi, :o)
            ON CONFLICT (bucket) DO UPDATE SET min_years_from = EXCLUDED.min_years_from,
                min_years_to = EXCLUDED.min_years_to, sort_order = EXCLUDED.sort_order
        """),
        [{"b": b, "lo": lo, "hi": hi, "o": o} for b, lo, hi, o in EXPERIENCE_BUCKETS],
    )
    result = conn.execute(text("SELECT bucket, experience_key FROM warehouse.dim_experience"))
    return dict(result.all())


def load_dim_source(conn: Connection) -> dict[str, int]:
    """Source dimension: where each posting came from (data lineage)."""
    conn.execute(
        text("""
            INSERT INTO warehouse.dim_source (source_name, source_type, licence)
            VALUES (:name, :type, :licence)
            ON CONFLICT (source_name) DO UPDATE
            SET source_type = EXCLUDED.source_type, licence = EXCLUDED.licence
        """),
        [{"name": n, "type": t, "licence": lic} for n, (t, lic) in SOURCES.items()],
    )
    result = conn.execute(text("SELECT source_name, source_key FROM warehouse.dim_source"))
    return dict(result.all())


def load_dim_skill(conn: Connection, postings: pd.DataFrame) -> dict[str, int]:
    """Skill dimension with skill -> skill_category and the is_emerging flag."""
    rules = load_skill_category_rules()
    emerging = set(load_emerging_skills().values())
    skills = sorted({s for skills in postings["skills"] for s in skills})
    conn.execute(
        text("""
            INSERT INTO warehouse.dim_skill (skill_name, skill_category, is_emerging)
            VALUES (:name, :category, :emerging)
            ON CONFLICT (skill_name) DO UPDATE SET skill_category = EXCLUDED.skill_category,
                is_emerging = EXCLUDED.is_emerging
        """),
        [
            {"name": s, "category": skill_category(s, rules), "emerging": s in emerging}
            for s in skills
        ],
    )
    return dict(conn.execute(text("SELECT skill_name, skill_key FROM warehouse.dim_skill")).all())


# --------------------------------------------------------------------------- fact and bridges


def search_query_of(source: str, staged_query: object) -> str | None:
    """Search query that found a posting (degenerate dimension, kept for selection-bias checks).

    KDD step: data integration / lineage. Adzuna rows carry their own query; other sources
    get the query of their whole collection, if known.
    """
    if isinstance(staged_query, str) and staged_query.strip():
        return staged_query.strip()
    return SOURCE_SEARCH_QUERY.get(source)


def load_fact(conn: Connection, postings: pd.DataFrame, keys: dict) -> dict[str, int]:
    """Fact table: one row per clean posting, upserted on posting_hash; stale rows deleted."""
    rows = []
    for p in postings.itertuples(index=False):
        posted = pd.Timestamp(p.posted_date)
        predicted = getattr(p, "salary_is_predicted", None)
        rows.append(
            {
                "posting_hash": p.posting_hash,
                "date_key": posted.year * 10000 + posted.month * 100 + posted.day,
                "company_key": keys["company"][p.company_entity],
                "role_key": keys["role"][p.role],
                "experience_key": keys["experience"][p.experience_bucket],
                "source_key": keys["source"][p.source],
                "title": p.title,
                "work_mode": p.work_mode,
                "min_exp": _num(p.min_experience),
                "max_exp": _num(p.max_experience),
                "salary_min": _num(getattr(p, "salary_min", None)),
                "salary_max": _num(getattr(p, "salary_max", None)),
                "predicted": None if predicted is None or pd.isna(predicted) else bool(predicted),
                "approx": bool(p.date_is_approximate),
                "skill_count": len(p.skills),
                "location_count": max(len(p.locations), 1),
                "search_query": search_query_of(p.source, getattr(p, "search_query", None)),
            }
        )
    conn.execute(
        text("""
            INSERT INTO warehouse.fact_job_posting (posting_hash, date_key, company_key, role_key,
                experience_key, source_key, title, work_mode, min_exp_years, max_exp_years,
                salary_min, salary_max, salary_is_predicted, date_is_approximate,
                skill_count, location_count, search_query)
            VALUES (:posting_hash, :date_key, :company_key, :role_key, :experience_key,
                :source_key, :title, :work_mode, :min_exp, :max_exp, :salary_min, :salary_max,
                :predicted, :approx, :skill_count, :location_count, :search_query)
            ON CONFLICT (posting_hash) DO UPDATE SET date_key = EXCLUDED.date_key,
                company_key = EXCLUDED.company_key, role_key = EXCLUDED.role_key,
                experience_key = EXCLUDED.experience_key, source_key = EXCLUDED.source_key,
                title = EXCLUDED.title, work_mode = EXCLUDED.work_mode,
                min_exp_years = EXCLUDED.min_exp_years, max_exp_years = EXCLUDED.max_exp_years,
                salary_min = EXCLUDED.salary_min, salary_max = EXCLUDED.salary_max,
                salary_is_predicted = EXCLUDED.salary_is_predicted,
                date_is_approximate = EXCLUDED.date_is_approximate,
                skill_count = EXCLUDED.skill_count, location_count = EXCLUDED.location_count,
                search_query = EXCLUDED.search_query
        """),
        rows,
    )
    stale = conn.execute(
        text("DELETE FROM warehouse.fact_job_posting WHERE NOT (posting_hash = ANY(:hashes))"),
        {"hashes": list(postings["posting_hash"])},
    ).rowcount
    unused = conn.execute(
        text("""
            DELETE FROM warehouse.dim_company d WHERE NOT EXISTS
            (SELECT 1 FROM warehouse.fact_job_posting f WHERE f.company_key = d.company_key)
        """)
    ).rowcount
    unused_roles = conn.execute(
        text("""
            DELETE FROM warehouse.dim_role d WHERE NOT EXISTS
            (SELECT 1 FROM warehouse.fact_job_posting f WHERE f.role_key = d.role_key)
        """)
    ).rowcount
    logger.info(
        "load_fact: %d rows upserted, %d stale rows deleted, %d unused companies and "
        "%d unused roles removed",
        len(rows),
        stale,
        unused,
        unused_roles,
    )
    result = conn.execute(text("SELECT posting_hash, job_key FROM warehouse.fact_job_posting"))
    return dict(result.all())


def load_bridges(conn: Connection, postings: pd.DataFrame, job_keys: dict, keys: dict) -> None:
    """Rebuild bridge_job_skill and bridge_job_location (many-to-many links)."""
    skill_rows, location_rows = [], []
    for p in postings.itertuples(index=False):
        job = job_keys[p.posting_hash]
        for skill in set(p.skills):
            skill_rows.append({"job": job, "key": keys["skill"][skill]})
        places = {(c, s or UNSPECIFIED) for c, s in p.locations} or {(UNSPECIFIED, UNSPECIFIED)}
        for place in places:
            location_rows.append({"job": job, "key": keys["location"][place]})
    conn.execute(text("TRUNCATE warehouse.bridge_job_skill, warehouse.bridge_job_location"))
    conn.execute(
        text("INSERT INTO warehouse.bridge_job_skill (job_key, skill_key) VALUES (:job, :key)"),
        skill_rows,
    )
    conn.execute(
        text(
            "INSERT INTO warehouse.bridge_job_location (job_key, location_key) VALUES (:job, :key)"
        ),
        location_rows,
    )
    unused = conn.execute(
        text("""
            DELETE FROM warehouse.dim_skill d WHERE NOT EXISTS
            (SELECT 1 FROM warehouse.bridge_job_skill b WHERE b.skill_key = d.skill_key)
        """)
    ).rowcount
    logger.info(
        "load_bridges: %d job-skill, %d job-location; %d unused skills removed",
        len(skill_rows),
        len(location_rows),
        unused,
    )


def refresh_cubes(conn: Connection) -> None:
    """Recompute the OLAP materialized views (warehouse/sql/010_cubes.sql) after a load.

    Syllabus: materialized views are precomputed cuboids and must be refreshed when the
    fact table changes.
    """
    conn.execute(text("SELECT warehouse.refresh_cubes()"))
    logger.info("refreshed OLAP materialized views")


def record_pipeline_steps(conn: Connection, steps: list[dict]) -> None:
    """Store before/after counts of every preprocessing step (KDD Pipeline page)."""
    with Session(bind=conn) as session:
        session.query(PipelineStep).delete()
        session.add_all(PipelineStep(**s) for s in steps)
        session.flush()
    logger.info("recorded %d pipeline steps", len(steps))


def run_load() -> None:
    """Full warehouse load in one transaction."""
    postings = build_clean_postings()
    with get_engine().begin() as conn:
        load_dim_date(conn, postings)
        keys = {
            "location": load_dim_location(conn, postings),
            "company": load_dim_company(conn, postings),
            "role": load_dim_role(conn, postings),
            "experience": load_dim_experience(conn),
            "source": load_dim_source(conn),
            "skill": load_dim_skill(conn, postings),
        }
        job_keys = load_fact(conn, postings, keys)
        load_bridges(conn, postings, job_keys, keys)
        refresh_cubes(conn)
        record_pipeline_steps(conn, postings.attrs["steps"])


if __name__ == "__main__":
    setup_logging()
    run_load()
