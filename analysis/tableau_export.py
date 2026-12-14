"""Export the warehouse as 3 flat CSVs for Tableau Public (DAV add-on).

Tableau Public cannot connect to PostgreSQL, so the star schema is flattened into
one posting table and two bridge tables, related in Tableau on posting_id:

  postings.csv           one row per posting (fact + dimensions)
  posting_skills.csv     posting_id, skill, category          (bridge_job_skill)
  posting_locations.csv  posting_id, city, state, region, weight = 1 / n cities
                         (bridge_job_location; weights of one posting sum to 1, so a
                          SUM(weight) by state counts every posting once overall)

Run:  python -m analysis.tableau_export   (writes exports/tableau/, gitignored)
"""

from pathlib import Path

import pandas as pd
from sqlalchemy import Connection, text

from analysis import dav_stats as ds

EXPORT_DIR = Path(__file__).resolve().parents[1] / "exports" / "tableau"


def load_locations(conn: Connection) -> pd.DataFrame:
    """Every (posting, city) link, including 'Unspecified' for postings with no city."""
    return pd.read_sql(
        text("""
        SELECT b.job_key AS posting_id, l.city, l.state, l.region
        FROM warehouse.bridge_job_location b
        JOIN warehouse.dim_location l USING (location_key)
        ORDER BY b.job_key, l.city
    """),
        conn,
    )


def primary_city(locations: pd.DataFrame) -> pd.DataFrame:
    """One city per posting: its city with the most postings overall (ties: alphabetical).

    The warehouse keeps a posting's cities as a set (no listing order), so the
    'first city' is defined as its biggest job market.
    """
    size = locations.groupby("city")["posting_id"].nunique().rename("city_postings")
    ranked = locations.join(size, on="city")
    ranked.loc[ranked["city"] == "Unspecified", "city_postings"] = -1
    ranked = ranked.sort_values(
        ["posting_id", "city_postings", "city"], ascending=[True, False, True]
    )
    return ranked.drop_duplicates("posting_id")[["posting_id", "city", "state", "region"]]


def postings_table(conn: Connection, locations: pd.DataFrame) -> pd.DataFrame:
    """postings.csv: one row per posting with role, source, quarter, place, salary, company."""
    # region here = region of the first city (dav_stats' single/multi-region label is dropped)
    p = ds.load_postings(conn).rename(columns={"job_key": "posting_id"}).drop(columns="region")
    first = primary_city(locations).rename(columns={"city": "first_city"})
    n_cities = (
        locations[locations["city"] != "Unspecified"]
        .groupby("posting_id")
        .size()
        .rename("n_cities")
    )
    out = p.merge(first, on="posting_id", how="left").join(n_cities, on="posting_id")
    out["n_cities"] = out["n_cities"].fillna(0).astype(int)
    out["source"] = out["source"].map(ds.SOURCE_LABEL)
    return out.rename(columns={"is_staffing_agency": "is_agency"})[
        [
            "posting_id",
            "role",
            "role_family",
            "source",
            "quarter",
            "first_city",
            "state",
            "region",
            "n_cities",
            "salary_lpa",
            "salary_min",
            "salary_max",
            "min_exp_years",
            "max_exp_years",
            "experience_band",
            "company",
            "is_agency",
        ]
    ]


def skills_table(conn: Connection) -> pd.DataFrame:
    """posting_skills.csv: one row per (posting, skill)."""
    return ds.load_posting_skills(conn).rename(columns={"job_key": "posting_id"})[
        ["posting_id", "skill", "category"]
    ]


def locations_table(locations: pd.DataFrame) -> pd.DataFrame:
    """posting_locations.csv: one row per (posting, city) with weight 1 / n cities."""
    out = locations.copy()
    out["weight"] = (1 / out.groupby("posting_id")["city"].transform("size")).round(4)
    return out


def export(conn: Connection, directory: Path = EXPORT_DIR) -> dict[str, int]:
    """Write the 3 CSVs; return rows written per file."""
    directory.mkdir(parents=True, exist_ok=True)
    locations = load_locations(conn)
    tables = {
        "postings.csv": postings_table(conn, locations),
        "posting_skills.csv": skills_table(conn),
        "posting_locations.csv": locations_table(locations),
    }
    for name, df in tables.items():
        df.to_csv(directory / name, index=False)
    return {name: len(df) for name, df in tables.items()}


if __name__ == "__main__":
    from backend.app.db.engine import get_engine

    with get_engine().connect() as connection:
        for file, rows in export(connection).items():
            print(f"{file}: {rows:,} rows")
