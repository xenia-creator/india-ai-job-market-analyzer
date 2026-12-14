"""Statistical analysis of the job market warehouse (DAV course add-on).

Reads the cleaned star schema (read only), computes descriptive statistics,
three hypothesis tests and IQR outliers, and assembles one JSON file that the
backend serves as-is. The notebook analysis/dav_analysis.ipynb calls these
functions and draws the matplotlib figures.

Run without the notebook:  python -m analysis.dav_stats
"""

import ast
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sqlalchemy import Connection, text

STATS_JSON = Path(__file__).parent / "output" / "dav_stats.json"
LAKH = 100_000  # salaries are shown in lakhs per annum (LPA)
ALPHA = 0.05

ROLE_ORDER = [
    "data analytics",
    "data engineering",
    "data science",
    "ml",
    "ai engineering",
    "generative ai",
    "nlp",
    "computer vision",
]
REGION_ORDER = ["North", "South", "East", "West", "Central"]
EXPERIENCE_BANDS = ["0-1", "2-4", "5-7", "8+"]
SALARY_BIN_WIDTH = 2.5  # LPA
SALARY_HIST_MAX = 60.0  # last bin holds everything >= 60 LPA
EXP_HIST_MAX = 15  # last bin holds everything >= 15 years
SOURCE_LABEL = {"naukri_seed": "Naukri seed", "naukri_hf": "Naukri HF", "adzuna": "Adzuna"}


# ---------------------------------------------------------------- loading


def load_postings(conn: Connection) -> pd.DataFrame:
    """One row per fact posting with its dimensions, salary in LPA and region.

    salary_lpa = midpoint of advertised min and max (min alone if no max).
    region = the region of the posting's cities if they all share one,
    'Multi-region' if they span several, 'Unspecified' if no city is known.
    """
    df = pd.read_sql(
        text("""
        WITH regions AS (
            SELECT b.job_key,
                   COUNT(DISTINCT l.region) FILTER (WHERE l.region <> 'Unspecified') AS n_regions,
                   MIN(l.region) FILTER (WHERE l.region <> 'Unspecified') AS one_region
            FROM warehouse.bridge_job_location b
            JOIN warehouse.dim_location l USING (location_key)
            GROUP BY b.job_key
        )
        SELECT f.job_key, s.source_name AS source, r.role_name AS role, r.role_family,
               d.year_quarter AS quarter, f.min_exp_years, f.max_exp_years,
               f.salary_min, f.salary_max, c.company_name AS company,
               c.is_staffing_agency,
               CASE WHEN g.n_regions = 0 THEN 'Unspecified'
                    WHEN g.n_regions > 1 THEN 'Multi-region'
                    ELSE g.one_region END AS region
        FROM warehouse.fact_job_posting f
        JOIN warehouse.dim_source s USING (source_key)
        JOIN warehouse.dim_role r USING (role_key)
        JOIN warehouse.dim_date d USING (date_key)
        JOIN warehouse.dim_company c USING (company_key)
        JOIN regions g USING (job_key)
    """),
        conn,
    )
    for col in ["min_exp_years", "max_exp_years", "salary_min", "salary_max"]:
        df[col] = pd.to_numeric(df[col]).astype(float)
    mid = df[["salary_min", "salary_max"]].mean(axis=1, skipna=True)
    df["salary_lpa"] = (mid / LAKH).round(2)
    df["experience_band"] = df["min_exp_years"].map(experience_band)
    return df


def load_posting_skills(conn: Connection) -> pd.DataFrame:
    """One row per (posting, skill) from bridge_job_skill with the skill's category."""
    return pd.read_sql(
        text("""
        SELECT b.job_key, r.role_name AS role, s.skill_name AS skill,
               s.skill_category AS category
        FROM warehouse.bridge_job_skill b
        JOIN warehouse.dim_skill s USING (skill_key)
        JOIN warehouse.fact_job_posting f USING (job_key)
        JOIN warehouse.dim_role r USING (role_key)
    """),
        conn,
    )


def load_posting_cities(conn: Connection) -> pd.DataFrame:
    """One row per (posting, city) from bridge_job_location, 'Unspecified' excluded."""
    return pd.read_sql(
        text("""
        SELECT b.job_key, r.role_name AS role, l.city, l.state, l.region
        FROM warehouse.bridge_job_location b
        JOIN warehouse.dim_location l USING (location_key)
        JOIN warehouse.fact_job_posting f USING (job_key)
        JOIN warehouse.dim_role r USING (role_key)
        WHERE l.city <> 'Unspecified'
    """),
        conn,
    )


def experience_band(min_years: float) -> str | None:
    """Minimum experience in years -> band 0-1, 2-4, 5-7, 8+ (None if unknown)."""
    if pd.isna(min_years):
        return None
    if min_years < 2:
        return "0-1"
    if min_years < 5:
        return "2-4"
    if min_years < 8:
        return "5-7"
    return "8+"


# ---------------------------------------------------------------- data quality

# Missing value rules per source. "Before" reads the raw staging table, "after"
# reads the cleaned facts of that source. Each entry is a SQL boolean per row.
STAGING_TABLE = {"naukri_seed": "naukri_seed", "naukri_hf": "naukri_hf", "adzuna": "adzuna_jobs"}


def _blank(col: str) -> str:
    return f"({col} IS NULL OR trim({col}::text) IN ('', 'nan', 'None', '[]'))"


MISSING_BEFORE = {
    "naukri_seed": {
        "company": _blank("company_name"),
        "location": _blank("location"),
        "min_experience": _blank("minimum_experience"),
        "salary": "true",  # the seed file has no salary column
        "skills": _blank("skills_list"),
    },
    "naukri_hf": {
        "company": _blank("company_name"),
        "location": _blank("location"),
        "min_experience": _blank("minimum_experience"),
        "salary": f"({_blank('salary_text')} OR salary_text ILIKE 'not disclosed%')",
        "skills": _blank("tags_and_skills"),
    },
    "adzuna": {
        "company": _blank("company_name"),
        "location": _blank("location"),
        "min_experience": _blank("minimum_experience"),
        "salary": "(salary_min IS NULL OR salary_is_predicted)",
        "skills": _blank("tags_and_skills"),
    },
}

MISSING_AFTER = {
    "company": "c.company_name IS NULL OR c.company_name = ''",
    "location": (
        "NOT EXISTS (SELECT 1 FROM warehouse.bridge_job_location b "
        "JOIN warehouse.dim_location l USING (location_key) "
        "WHERE b.job_key = f.job_key AND l.city <> 'Unspecified')"
    ),
    "min_experience": "f.min_exp_years IS NULL",
    "salary": "f.salary_min IS NULL",
    "skills": "f.skill_count = 0",
}


def missing_before_after(conn: Connection) -> pd.DataFrame:
    """KDD data cleaning: missing % per key column, raw staging vs cleaned warehouse."""
    rows = []
    for source, table in STAGING_TABLE.items():
        exprs = ", ".join(
            f"ROUND(100.0 * COUNT(*) FILTER (WHERE {sql}) / COUNT(*), 1) AS {col}"
            for col, sql in MISSING_BEFORE[source].items()
        )
        before = (
            conn.execute(text(f"SELECT COUNT(*) AS n_rows, {exprs} FROM staging.{table}"))
            .mappings()
            .one()
        )
        after_exprs = ", ".join(
            f"ROUND(100.0 * COUNT(*) FILTER (WHERE {sql}) / COUNT(*), 1) AS {col}"
            for col, sql in MISSING_AFTER.items()
        )
        after = (
            conn.execute(
                text(f"""
            SELECT COUNT(*) AS n_rows, {after_exprs}
            FROM warehouse.fact_job_posting f
            JOIN warehouse.dim_company c USING (company_key)
            JOIN warehouse.dim_source s USING (source_key)
            WHERE s.source_name = :source
        """),
                {"source": source},
            )
            .mappings()
            .one()
        )
        for stage, values in [("before", before), ("after", after)]:
            rows.append(
                {"source": source, "stage": stage, **{k: float(v) for k, v in values.items()}}
            )
    df = pd.DataFrame(rows)
    df["n_rows"] = df["n_rows"].astype(int)
    return df


def parse_step_details(details: str | None) -> dict:
    """Turn a pipeline_step details string ("a=1, b={'x': 2}") into a dict."""
    if not details:
        return {}
    out = {}
    # split on ", key=" so commas inside {...} or [...] stay with their value
    for part in re.split(r", (?=[a-z_]+=)", details):
        key, _, raw = part.partition("=")
        try:
            out[key.strip()] = ast.literal_eval(raw)
        except ValueError, SyntaxError:
            out[key.strip()] = raw.strip()
    return out


def load_pipeline_steps(conn: Connection) -> dict[str, dict[str, dict]]:
    """app.pipeline_step as {source: {step: {rows_in, rows_out, **details}}}."""
    result: dict[str, dict[str, dict]] = {}
    for r in conn.execute(
        text("SELECT source, step, rows_in, rows_out, details FROM app.pipeline_step")
    ).mappings():
        entry = {"rows_in": r["rows_in"], "rows_out": r["rows_out"]}
        entry.update(parse_step_details(r["details"]))
        result.setdefault(r["source"], {})[r["step"]] = entry
    return result


def cleaning_summary(steps: dict[str, dict[str, dict]]) -> pd.DataFrame:
    """Per source: rows dropped by selection, duplicates removed, inconsistent values fixed.

    Every number comes from the pipeline step log written by etl/load.py.
    """
    rows = []
    for source in STAGING_TABLE:
        s = steps.get(source, {})
        loc = s.get("clean_locations", {})
        exp = s.get("parse_experience", {})
        sal_text = s.get("parse_salary_text", {})
        sal = s.get("clean_salary", {})
        skills = s.get("normalise_skills", {})
        nulled = sal.get("nulled", {}) if isinstance(sal.get("nulled"), dict) else {}
        rows.append(
            {
                "source": source,
                "raw_rows": s.get("select_posting_window", {}).get("rows_in"),
                "out_of_window": s.get("select_posting_window", {}).get("dropped", 0)
                + s.get("filter_recent_postings", {}).get("dropped_too_old", 0),
                "out_of_scope_roles": s.get("select_in_scope_roles", {}).get("rows_in", 0)
                - s.get("select_in_scope_roles", {}).get("rows_out", 0),
                "duplicates_removed": s.get("remove_duplicates", {}).get("rows_merged_away", 0),
                "final_rows": s.get("remove_duplicates", {}).get("rows_out"),
                "location_tokens_raw": loc.get("unique_raw_tokens"),
                "cities_after": loc.get("unique_cities"),
                "multi_city_rows": loc.get("multi_city_rows"),
                "experience_from_text": exp.get("min_max_recovered_from_text", 0),
                "experience_still_missing": exp.get("still_missing"),
                "salary_text_parsed": sal_text.get("parsed", 0),
                "salary_not_disclosed": sal_text.get("not_disclosed", 0),
                "salary_invalid_nulled": sum(nulled.values()),
                "skills_raw": skills.get("unique_skills_before"),
                "skills_after": skills.get("unique_skills_after"),
                "skill_aliases_applied": skills.get("aliases_applied"),
                "skill_noise_removed": skills.get("noise_removed"),
            }
        )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- descriptive


def five_numbers(values: pd.Series) -> dict:
    """Min, Q1, median, Q3, max, mean, IQR and Tukey fences for one sample."""
    v = values.dropna().astype(float)
    q1, med, q3 = np.percentile(v, [25, 50, 75])
    iqr = q3 - q1
    return {
        "n": int(len(v)),
        "min": round(float(v.min()), 2),
        "q1": round(float(q1), 2),
        "median": round(float(med), 2),
        "q3": round(float(q3), 2),
        "max": round(float(v.max()), 2),
        "mean": round(float(v.mean()), 2),
        "iqr": round(float(iqr), 2),
        "lower_fence": round(float(q1 - 1.5 * iqr), 2),
        "upper_fence": round(float(q3 + 1.5 * iqr), 2),
    }


def boxplot_stats(df: pd.DataFrame, group_col: str, order: list[str]) -> list[dict]:
    """Five-number summary plus IQR outliers of salary_lpa per group, in order."""
    out = []
    for g in order:
        values = df.loc[df[group_col] == g, "salary_lpa"].dropna()
        if values.empty:
            continue
        summary = five_numbers(values)
        mask = (values < summary["lower_fence"]) | (values > summary["upper_fence"])
        inside = values[~mask]
        summary["whisker_low"] = round(float(inside.min()), 2)
        summary["whisker_high"] = round(float(inside.max()), 2)
        summary["outliers"] = sorted(round(float(x), 2) for x in values[mask])
        out.append({"group": g, **summary})
    return out


def histogram(values: pd.Series, width: float, top: float) -> list[dict]:
    """Fixed-width bins from 0 to `top`; the last bin collects every value >= top."""
    v = values.dropna().astype(float)
    starts = np.arange(0, top + width / 2, width)  # 0, width, ..., top
    counts, _ = np.histogram(v.clip(upper=top), bins=np.append(starts, top + width))
    bins = []
    for lo, c in zip(starts, counts, strict=True):
        if lo == top:
            label = f"{lo:g}+"
        elif width == 1:
            label = f"{lo:g}"
        else:
            label = f"{lo:g}-{lo + width:g}"
        bins.append({"from": float(lo), "label": label, "count": int(c)})
    return bins


def histograms_by_role(df: pd.DataFrame, col: str, width: float, top: float) -> dict:
    """The same histogram for all postings ('ALL') and for each role."""
    result = {"ALL": histogram(df[col], width, top)}
    for role in ROLE_ORDER:
        result[role] = histogram(df.loc[df["role"] == role, col], width, top)
    return result


def median_by_band(df: pd.DataFrame) -> dict:
    """Median salary (LPA) and n per experience band, for all postings and per role."""

    def one(sub: pd.DataFrame) -> list[dict]:
        rows = []
        for band in EXPERIENCE_BANDS:
            v = sub.loc[sub["experience_band"] == band, "salary_lpa"].dropna()
            rows.append(
                {
                    "band": band,
                    "n": int(len(v)),
                    "median": round(float(v.median()), 2) if len(v) else None,
                }
            )
        return rows

    result = {"ALL": one(df)}
    for role in ROLE_ORDER:
        result[role] = one(df[df["role"] == role])
    return result


def skill_category_heatmap(skills: pd.DataFrame, postings: pd.DataFrame) -> dict:
    """% of each role's postings that mention at least one skill of each category.

    The catch-all 'other' category is left out (uncategorised long tail).
    """
    s = skills[skills["category"] != "other"]
    hits = s.drop_duplicates(["job_key", "category"]).groupby(["role", "category"]).size()
    totals = postings.groupby("role").size()
    categories = sorted(s["category"].unique())
    matrix = []
    for i, role in enumerate(ROLE_ORDER):
        for j, cat in enumerate(categories):
            pct = 100.0 * hits.get((role, cat), 0) / totals[role]
            matrix.append([j, i, round(pct, 1)])
    return {"roles": ROLE_ORDER, "categories": categories, "cells": matrix}


def top_counts(df: pd.DataFrame, col: str, n: int) -> list[dict]:
    """Top-n values of `col` by number of distinct postings."""
    counts = df.groupby(col)["job_key"].nunique().sort_values(ascending=False).head(n)
    return [{"name": k, "postings": int(v)} for k, v in counts.items()]


def top_counts_by_role(df: pd.DataFrame, col: str, n: int) -> dict:
    """top_counts for all postings ('ALL') and for each role."""
    result = {"ALL": top_counts(df, col, n)}
    for role in ROLE_ORDER:
        result[role] = top_counts(df[df["role"] == role], col, n)
    return result


# ---------------------------------------------------------------- hypothesis tests


def correlation_strength(rho: float) -> str:
    """Verbal label for |rho| (common rule of thumb)."""
    r = abs(rho)
    if r < 0.2:
        return "very weak"
    if r < 0.4:
        return "weak"
    if r < 0.6:
        return "moderate"
    if r < 0.8:
        return "strong"
    return "very strong"


def spearman_salary_experience(df: pd.DataFrame) -> dict:
    """Spearman rank correlation, salary vs minimum experience.

    H0: no monotonic relationship (rho = 0). Rank based, so the skewed salary
    distribution and the few very high salaries do not drive the result.
    """
    d = df.dropna(subset=["salary_lpa", "min_exp_years"])
    rho, p = stats.spearmanr(d["min_exp_years"], d["salary_lpa"])
    slope, intercept = np.polyfit(d["min_exp_years"], d["salary_lpa"], 1)
    no_exp = int(df["salary_lpa"].notna().sum()) - len(d)
    reject = bool(p < ALPHA)
    direction = "rises" if rho > 0 else "falls"
    conclusion = (
        f"Reject H0: salary {direction} with minimum experience "
        f"({correlation_strength(rho)} correlation, rho = {rho:.2f})."
        if reject
        else "Do not reject H0: no clear monotonic link between salary and experience."
    )
    return {
        "test": "Spearman rank correlation",
        "h0": "Salary and minimum experience have no monotonic relationship (rho = 0).",
        "h1": "Salary rises or falls with minimum experience (rho != 0).",
        "n": int(len(d)),
        "statistic_name": "rho",
        "statistic": round(float(rho), 3),
        "p_value": float(p),
        "reject_h0": reject,
        "conclusion": conclusion,
        "excluded_note": (
            f"Needs both salary and minimum experience: {no_exp} salaried postings "
            "state no minimum experience."
        ),
        "trend_line": {"slope": round(float(slope), 3), "intercept": round(float(intercept), 3)},
    }


def kruskal_salary_by_role(df: pd.DataFrame) -> dict:
    """Kruskal-Wallis H test, salary across roles (non-parametric one-way ANOVA).

    H0: all roles have the same salary distribution. Effect size is
    epsilon squared = H / (n - 1).
    """
    d = df.dropna(subset=["salary_lpa"])
    groups = {r: d.loc[d["role"] == r, "salary_lpa"] for r in ROLE_ORDER}
    groups = {r: g for r, g in groups.items() if len(g) >= 5}
    h, p = stats.kruskal(*groups.values())
    n = sum(len(g) for g in groups.values())
    excluded = {r: int((d["role"] == r).sum()) for r in ROLE_ORDER if r not in groups}
    medians = {r: float(g.median()) for r, g in groups.items()}
    low, high = min(medians, key=medians.get), max(medians, key=medians.get)
    reject = bool(p < ALPHA)
    conclusion = (
        f"Reject H0: salaries differ by role; {low} has the lowest median "
        f"({medians[low]:.1f} LPA), {high} the highest ({medians[high]:.1f} LPA)."
        if reject
        else "Do not reject H0: no evidence that salaries differ by role."
    )
    return {
        "test": "Kruskal-Wallis H",
        "h0": "Salary has the same distribution in every role.",
        "h1": "At least one role's salaries differ.",
        "n": int(n),
        "groups": len(groups),
        "df": len(groups) - 1,
        "statistic_name": "H",
        "statistic": round(float(h), 2),
        "p_value": float(p),
        "effect_size_epsilon2": round(float(h / (n - 1)), 3),
        "reject_h0": reject,
        "conclusion": conclusion,
        "excluded_roles": excluded,
        "excluded_note": "; ".join(
            f"{r} excluded ({k} salaries, fewer than 5)" for r, k in excluded.items()
        ),
        "medians": [
            {"role": r, "n": int(len(g)), "median": round(float(g.median()), 2)}
            for r, g in groups.items()
        ],
    }


def chi_square_role_region(df: pd.DataFrame) -> dict:
    """Chi-square test of independence, role x region (postings in one region only).

    H0: the role mix is the same in every region. Cramer's V measures strength.
    """
    d = df[df["region"].isin(REGION_ORDER)]
    table = pd.crosstab(d["role"], d["region"]).reindex(
        index=ROLE_ORDER, columns=REGION_ORDER, fill_value=0
    )
    chi2, p, dof, expected = stats.chi2_contingency(table.values)
    n = int(table.values.sum())
    k = min(table.shape) - 1
    low_expected = int((expected < 5).sum())
    v = float(np.sqrt(chi2 / (n * k)))
    reject = bool(p < ALPHA)
    conclusion = (
        f"Reject H0: the role mix differs by region, but the link is "
        f"{'weak' if v < 0.2 else 'moderate' if v < 0.4 else 'strong'} (Cramér's V = {v:.2f})."
        if reject
        else "Do not reject H0: no evidence that the role mix differs by region."
    )
    return {
        "test": "Chi-square test of independence",
        "h0": "Role is independent of region (same role mix everywhere).",
        "h1": "The role mix differs between regions.",
        "n": n,
        "df": int(dof),
        "statistic_name": "chi2",
        "statistic": round(float(chi2), 2),
        "p_value": float(p),
        "cramers_v": round(v, 3),
        "cells_expected_below_5": low_expected,
        "cells_total": int(expected.size),
        "reject_h0": reject,
        "conclusion": conclusion,
        "excluded_note": "Postings in several regions or with no city are left out.",
        "roles": ROLE_ORDER,
        "regions": REGION_ORDER,
        "observed": table.values.astype(int).tolist(),
        "expected": np.round(expected, 1).tolist(),
    }


MIN_TREND_N = 30  # fewer points than this: the page shows the all-roles line instead


def trend_lines(df: pd.DataFrame) -> dict:
    """Least-squares line salary = intercept + slope x min experience, overall and per role.

    n = postings with both salary and minimum experience. Roles with n < MIN_TREND_N
    are still listed, flagged too_few, so the page can fall back to the 'ALL' line.
    """
    d = df.dropna(subset=["salary_lpa", "min_exp_years"])

    def fit(sub: pd.DataFrame) -> dict:
        n = len(sub)
        if n < 2 or sub["min_exp_years"].nunique() < 2:
            return {"n": n, "slope": None, "intercept": None, "too_few": True}
        slope, intercept = np.polyfit(sub["min_exp_years"], sub["salary_lpa"], 1)
        return {
            "n": n,
            "slope": round(float(slope), 3),
            "intercept": round(float(intercept), 3),
            "too_few": n < MIN_TREND_N,
        }

    result = {"ALL": fit(d)}
    for role in ROLE_ORDER:
        result[role] = fit(d[d["role"] == role])
    return result


def iqr_outliers(df: pd.DataFrame) -> dict:
    """Salary outliers by Tukey's IQR rule: below Q1 - 1.5 IQR or above Q3 + 1.5 IQR."""
    d = df.dropna(subset=["salary_lpa"])
    summary = five_numbers(d["salary_lpa"])
    low = d[d["salary_lpa"] < summary["lower_fence"]]
    high = d[d["salary_lpa"] > summary["upper_fence"]]
    inside = d.loc[~d.index.isin(low.index.union(high.index)), "salary_lpa"]
    out = pd.concat([low, high]).sort_values("salary_lpa", ascending=False)
    return {
        **summary,
        "whisker_low": round(float(inside.min()), 2),
        "whisker_high": round(float(inside.max()), 2),
        "n_low": int(len(low)),
        "n_high": int(len(high)),
        "n_outliers": int(len(out)),
        "outliers": [
            {"salary_lpa": float(r.salary_lpa), "role": r.role, "source": r.source}
            for r in out.itertuples()
        ],
    }


# ---------------------------------------------------------------- assemble


def descriptive(postings: pd.DataFrame) -> dict:
    """Postings by role, source and quarter; salary and experience summaries."""
    sal = postings.dropna(subset=["salary_lpa"])
    salary_by_role = []
    for role in ROLE_ORDER:
        v = sal.loc[sal["role"] == role, "salary_lpa"]
        if len(v):
            salary_by_role.append({"role": role, **five_numbers(v)})
    return {
        "postings_total": int(len(postings)),
        "postings_by_role": [
            {"name": r, "postings": int((postings["role"] == r).sum())} for r in ROLE_ORDER
        ],
        "postings_by_source": [
            {"name": k, "postings": int(v)} for k, v in postings["source"].value_counts().items()
        ],
        "postings_by_quarter": [
            {"name": k, "postings": int(v)}
            for k, v in postings["quarter"].value_counts().sort_index().items()
        ],
        "salary_overall": five_numbers(sal["salary_lpa"]),
        "salary_by_role": salary_by_role,
        "salary_by_source": [{"name": k, "n": int(len(g))} for k, g in sal.groupby("source")],
        "min_experience": five_numbers(postings["min_exp_years"]),
        "max_experience": five_numbers(postings["max_exp_years"]),
        "experience_known": int(postings["min_exp_years"].notna().sum()),
    }


def build_stats(conn: Connection) -> dict:
    """Every number shown on the Statistics page, computed once from the warehouse."""
    postings = load_postings(conn)
    skills = load_posting_skills(conn)
    cities = load_posting_cities(conn)
    steps = load_pipeline_steps(conn)
    sal = postings.dropna(subset=["salary_lpa"])
    scatter = sal.dropna(subset=["min_exp_years"])
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "salary_n": int(len(sal)),
        "salary_unit": "LPA (lakh INR per year, midpoint of advertised range)",
        "roles": ROLE_ORDER,
        "regions": REGION_ORDER,
        "data_quality": {
            "missing": missing_before_after(conn).to_dict(orient="records"),
            "cleaning": cleaning_summary(steps).to_dict(orient="records"),
        },
        "descriptive": descriptive(postings),
        "salary_histogram": histograms_by_role(
            sal, "salary_lpa", SALARY_BIN_WIDTH, SALARY_HIST_MAX
        ),
        "experience_histogram": histograms_by_role(postings, "min_exp_years", 1, EXP_HIST_MAX),
        "salary_box_by_role": boxplot_stats(sal, "role", ROLE_ORDER),
        "salary_box_by_region": boxplot_stats(sal, "region", REGION_ORDER + ["Multi-region"]),
        "median_salary_by_band": median_by_band(postings),
        "scatter": [
            [float(r.min_exp_years), float(r.salary_lpa), r.role] for r in scatter.itertuples()
        ],
        "trend_lines": trend_lines(postings),
        "min_trend_n": MIN_TREND_N,
        "skill_category_heatmap": skill_category_heatmap(skills, postings),
        "top_skills": top_counts_by_role(skills, "skill", 20),
        "top_cities": top_counts_by_role(cities, "city", 15),
        "tests": {
            "spearman": spearman_salary_experience(postings),
            "kruskal": kruskal_salary_by_role(postings),
            "chi_square": chi_square_role_region(postings),
        },
        "outliers": iqr_outliers(postings),
    }


def write_stats(stats_dict: dict, path: Path = STATS_JSON) -> Path:
    """Save the stats as pretty JSON for the backend endpoint."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stats_dict, indent=1, ensure_ascii=False) + "\n")
    return path


if __name__ == "__main__":
    from backend.app.db.engine import get_engine

    with get_engine().connect() as connection:
        print(write_stats(build_stats(connection)))
