"""KDD preprocessing: turn raw staging rows into clean, analysis-ready postings.

Each step is one named function that takes a DataFrame and returns a new one, and logs
rows in / rows out and what it changed, so the pipeline can be shown step by step:

    1. parse_experience   (data cleaning: fill missing values, recompute buckets)
    2. clean_locations    (data cleaning + integration: resolve aliases, split multi-valued)
    3. normalise_skills   (data cleaning + transformation: noise removal, alias resolution)
    4. reclassify_roles   (data transformation: rule-based concept labelling)
    5. remove_duplicates  (data cleaning: entity resolution of repeated postings)

The lookup tables live in etl/maps/*.csv.

Run on the staging data (no load yet): python -m etl.transform
"""

import csv
import logging
import re
from collections import Counter
from datetime import date
from pathlib import Path

import pandas as pd

from backend.app.core.logging import setup_logging
from backend.app.db.engine import get_engine
from etl.parsing import (
    location_base_name,
    parse_list_literal,
    split_location_tokens,
    token_work_mode,
)

logger = logging.getLogger(__name__)

MAPS_DIR = Path(__file__).parent / "maps"
# Sources whose location is one place written "most specific, parent area".
SINGLE_PLACE_SOURCES = {"adzuna"}
MAX_POSTING_AGE_DAYS = 365  # same window as the Adzuna max_days_old filter
RECENCY_FILTER_SOURCES = {"adzuna"}  # the 365-day rule applies to these sources only
POSTING_WINDOW_START = {"naukri_hf": date(2024, 7, 1)}  # older postings (and 1970 dates) dropped
IN_SCOPE_ROLE_FAMILIES = {"AI & ML", "Data"}  # project scope: data / AI / ML roles only
SALARY_UNITS = {"lac": 100_000, "lacs": 100_000, "lakh": 100_000, "cr": 10_000_000}
MIN_ANNUAL_SALARY = 50_000  # INR per year; below this the figure is not yearly pay
MAX_ANNUAL_SALARY = 20_000_000
TEXT_MIN_OCCURRENCES = 5  # seed frequency for a skill to be matched in free text
WORK_MODE_PRIORITY = ("hybrid", "remote", "unspecified")  # first one present wins
DEDUP_KEY = ["title", "company_name", "job_description"]


# --------------------------------------------------------------------------- maps


def _read_map(name: str) -> list[dict[str, str]]:
    with open(MAPS_DIR / name, newline="") as f:
        return list(csv.DictReader(f))


def load_location_map() -> dict[str, tuple[str, str, str]]:
    """raw location token -> (city, state, work_mode). Empty city means no city given."""
    return {
        r["raw_token"]: (r["city"], r["state"], r["work_mode"])
        for r in _read_map("location_map.csv")
    }


def load_skill_map() -> dict[str, str]:
    """raw skill -> canonical skill. Emerging AI skill aliases override the drafted map."""
    skill_map = {r["raw_skill"]: r["canonical_skill"] for r in _read_map("skill_map.csv")}
    skill_map.update(load_emerging_skills())
    return skill_map


def load_emerging_skills() -> dict[str, str]:
    """Curated emerging AI skills (llm, rag, langchain, ...), raw term -> canonical skill.

    Always matchable in free text even if rare in the seed: they are the trend we study.
    """
    return {r["raw_term"]: r["canonical_skill"] for r in _read_map("emerging_skills.csv")}


def load_text_noise() -> set[str]:
    """Words that are skills as tags but generic in prose ("production", "senior", ...)."""
    return {r["noise_term"] for r in _read_map("text_noise.csv")}


def build_text_skill_vocab(min_occurrences: int = TEXT_MIN_OCCURRENCES) -> dict[str, str]:
    """Vocabulary for matching skills in free text: raw term -> canonical skill.

    = skill-map terms seen >= min_occurrences times in the seed (and their canonical
    names) + the curated emerging AI skills. Noise is removed when the pattern is built.
    """
    vocab: dict[str, str] = {}
    for r in _read_map("skill_map.csv"):
        if int(r["occurrences"]) >= min_occurrences:
            vocab[r["raw_skill"]] = r["canonical_skill"]
            vocab.setdefault(r["canonical_skill"], r["canonical_skill"])
    vocab.update(load_emerging_skills())
    return vocab


def load_skill_noise() -> set[str]:
    """Generic words that are not skills ("data", "analytical", ...)."""
    return {r["noise_term"] for r in _read_map("skill_noise.csv")}


def load_umbrella_skills() -> set[str]:
    """Broad field names ("machine learning", "data science"). Display filter only:
    rules made only of these are true but uninformative. Mining is unchanged."""
    return {r["skill"] for r in _read_map("umbrella_skills.csv")}


def load_recommend_exclude() -> set[str]:
    """Generic or non-learnable terms (degrees, "agile", "data analysis") never suggested
    as a skill to add. Separate from the noise list: posting counts, cubes and mining
    still include them."""
    return {r["term"] for r in _read_map("recommend_exclude.csv")}


def load_role_rules() -> list[tuple[re.Pattern[str], str]]:
    """(compiled title regex, target role), ordered by priority (first match wins)."""
    rows = sorted(_read_map("role_rules.csv"), key=lambda r: int(r["priority"]))
    return [(re.compile(r["title_regex"]), r["target_role"]) for r in rows]


def load_experience_patterns() -> list[tuple[str, re.Pattern[str], str, str]]:
    """(name, compiled regex, min spec, max spec); a spec is 'groupN' or 'null'."""
    return [
        (r["pattern_name"], re.compile(r["regex"], re.IGNORECASE), r["min_years"], r["max_years"])
        for r in _read_map("experience_patterns.csv")
    ]


# --------------------------------------------------------------------------- helpers


# Counts of every step run since the last clear (etl/load.py stores them in app.pipeline_step).
STEP_LOG: list[dict] = []


def _log_step(step: str, rows_in: int, rows_out: int, **changes: object) -> None:
    details = ", ".join(f"{k}={v}" for k, v in changes.items())
    logger.info("[%s] rows in=%d out=%d | %s", step, rows_in, rows_out, details)
    STEP_LOG.append({"step": step, "rows_in": rows_in, "rows_out": rows_out, "details": details})


def _is_missing(value: object) -> bool:
    return value is None or (isinstance(value, float) and pd.isna(value))


def experience_bucket(min_years: float | None) -> str | None:
    """Bucket by minimum years: fresher 0-1, mid 2-5, senior 6+ ('unknown' if no years)."""
    if _is_missing(min_years):
        return "unknown"
    if min_years <= 1:
        return "fresher"
    if min_years <= 5:
        return "mid"
    return "senior"


def _pick_work_mode(modes: list[str]) -> str:
    for mode in WORK_MODE_PRIORITY:
        if mode in modes:
            return mode
    return "unspecified"


# --------------------------------------------------------------------------- steps


# "3-5 years", "3 to 5 yrs", "5+ years", "at least 4 years" ... (numbers up to 2 digits)
YEARS_IN_TEXT = re.compile(
    r"(?<!\d)(\d{1,2})\s*(?:(?:-|–|to)\s*(\d{1,2})\s*)?(\+)?\s*(?:years?|yrs?)\b"
)
EXPERIENCE_WORD = re.compile(r"\bexp(?:erience|\.)?\b")
EXPERIENCE_CONTEXT_CHARS = 40  # "experience" must appear this close to the years
MAX_PLAUSIBLE_YEARS = 30  # "over 50 years of history" is about the company, not the job


def extract_experience_from_text(df: pd.DataFrame) -> pd.DataFrame:
    """KDD data transformation (feature construction): derive required experience for
    sources without an experience field (Adzuna) from the job description.

    Only rows with no experience text and no numeric minimum are touched. The first
    "N years" / "N-M years" / "N+ years" with the word "experience" nearby is written to
    `experience` in the seed's format ("3-5 Yrs", "5 Yrs", "5+ Yrs"), so parse_experience
    then handles every source the same way.
    """
    out = df.copy()
    for col in ("experience", "minimum_experience", "job_description"):
        if col not in out:
            out[col] = None
    candidates = found = 0
    for idx, row in out.iterrows():
        if not _is_missing(row["experience"]) or not _is_missing(row["minimum_experience"]):
            continue
        candidates += 1
        if _is_missing(row["job_description"]):
            continue
        text_ = _years_text(str(row["job_description"]).lower())
        if text_:
            out.at[idx, "experience"] = text_
            found += 1
    _log_step(
        "extract_experience_from_text",
        len(df),
        len(out),
        rows_without_experience=candidates,
        years_found=found,
        still_unknown=candidates - found,
    )
    return out


def _years_text(description: str) -> str | None:
    """First plausible experience mention in a description, in seed format, or None."""
    for match in YEARS_IN_TEXT.finditer(description):
        lo, hi, plus = match.group(1), match.group(2), match.group(3)
        lo_i, hi_i = int(lo), int(hi) if hi else int(lo)
        if hi_i > MAX_PLAUSIBLE_YEARS or lo_i > hi_i:
            continue
        start = max(0, match.start() - EXPERIENCE_CONTEXT_CHARS)
        window = description[start : match.end() + EXPERIENCE_CONTEXT_CHARS]
        if not EXPERIENCE_WORD.search(window):
            continue
        if hi:
            return f"{lo}-{hi} Yrs"
        return f"{lo}+ Yrs" if plus else f"{lo} Yrs"
    return None


def parse_experience(df: pd.DataFrame, patterns=None) -> pd.DataFrame:
    """KDD data cleaning: recover min/max years from text like '3-7 Yrs' and recompute buckets.

    The text is the primary source; the raw numeric columns are used only when the text
    does not parse. The seed's exp_bucket is inconsistent, so experience_bucket is rebuilt.
    """
    patterns = patterns or load_experience_patterns()
    out = df.copy()
    mins, maxs, pattern_hits = [], [], Counter()
    for text, raw_min, raw_max in zip(
        out["experience"], out["minimum_experience"], out["maximum_experience"], strict=True
    ):
        parsed = _match_experience("" if _is_missing(text) else str(text), patterns)
        pattern_hits[parsed[0]] += 1
        lo, hi = parsed[1], parsed[2]
        if lo is None and not _is_missing(raw_min):
            lo, hi = float(raw_min), float(raw_max)
        mins.append(lo)
        maxs.append(hi)

    raw_min_missing = out["minimum_experience"].isna()
    out["min_experience"] = pd.array(mins, dtype="Float64")
    out["max_experience"] = pd.array(maxs, dtype="Float64")
    out["experience_bucket"] = [experience_bucket(m) for m in mins]

    filled = int((raw_min_missing & out["min_experience"].notna()).sum())
    bucket_changed = int((out["experience_bucket"] != out.get("exp_bucket")).sum())
    _log_step(
        "parse_experience",
        len(df),
        len(out),
        patterns=dict(pattern_hits),
        min_max_recovered_from_text=filled,
        still_missing=int(out["min_experience"].isna().sum()),
        bucket_changed_vs_raw=bucket_changed,
    )
    return out


def _match_experience(text: str, patterns) -> tuple[str, float | None, float | None]:
    for name, regex, min_spec, max_spec in patterns:
        match = regex.match(text)
        if match:
            return name, _spec_value(match, min_spec), _spec_value(match, max_spec)
    return "unparsed", None, None


def _spec_value(match: re.Match[str], spec: str) -> float | None:
    if spec == "null":
        return None
    return float(match.group(int(spec.removeprefix("group"))))


def clean_locations(df: pd.DataFrame, location_map=None) -> pd.DataFrame:
    """KDD data cleaning: resolve location aliases and split multi-valued locations.

    Adds `locations` (list of unique (city, state) pairs, one per city the job is listed in)
    and `work_mode` (hybrid / remote / unspecified, hybrid if any token says so).
    Tokens not in the map fall back to a lookup by base city name. Country and state
    names (Adzuna writes "Bangalore, Karnataka") are skipped: they name no city.
    """
    location_map = location_map or load_location_map()
    by_base = {location_base_name(tok): (c, s) for tok, (c, s, _) in location_map.items() if c}
    # Country/state-level tokens ("India", "Karnataka" in "Bangalore, Karnataka") name no city.
    # Delhi and Chandigarh are both a state and a city, so city names are never skipped.
    city_names = {c.lower() for c, _, _ in location_map.values() if c}
    states = {s.lower() for _, s, _ in location_map.values() if s}
    region_tokens = ({"india"} | states) - city_names
    out = df.copy()
    all_locations, all_modes = [], []
    unknown, tokens_seen, region_only = Counter(), 0, 0
    sources = out["source"] if "source" in out else pd.Series([None] * len(out))
    for raw, source in zip(out["location"], sources, strict=True):
        pairs, modes = [], []
        for token in split_location_tokens(None if _is_missing(raw) else raw):
            tokens_seen += 1
            if token in region_tokens:
                region_only += 1
                continue
            if token in location_map:
                city, state, mode = location_map[token]
            else:
                city, state = by_base.get(location_base_name(token), ("", ""))
                mode = token_work_mode(token)
                if not city and mode != "remote":
                    unknown[token] += 1
            modes.append(mode)
            if city and (city, state) not in pairs:
                pairs.append((city, state))
        if source in SINGLE_PLACE_SOURCES:
            pairs = pairs[:1]  # "Noida, Ghaziabad" is one place (place, parent area)
        all_locations.append(pairs)
        all_modes.append(_pick_work_mode(modes))
    out["locations"] = all_locations
    out["work_mode"] = all_modes

    _log_step(
        "clean_locations",
        len(df),
        len(out),
        tokens=tokens_seen,
        region_tokens_skipped=region_only,
        unique_raw_tokens=out["location"].nunique(),
        unique_cities=len({p for pairs in all_locations for p in pairs}),
        multi_city_rows=sum(len(p) > 1 for p in all_locations),
        rows_without_city=sum(not p for p in all_locations),
        work_mode=dict(Counter(all_modes)),
        unknown_tokens=dict(unknown.most_common(5)),
    )
    return out


# Skill-map terms too ambiguous to match in free text ("C" grade, "sr" = senior, "sub" ...).
TEXT_AMBIGUOUS_TERMS = {"c", "r", "cd", "sr", "gen", "sub", "mis", "qc"}


def build_skill_pattern(skill_map: dict[str, str], noise: set[str]) -> re.Pattern[str]:
    """One regex matching any known raw skill as a whole word (longest term first).

    Boundaries also treat + and # as word characters, so "c++" and "c#" match exactly.
    """
    terms = [t for t in skill_map if t and t not in noise and t not in TEXT_AMBIGUOUS_TERMS]
    terms.sort(key=len, reverse=True)
    alternation = "|".join(re.escape(t) for t in terms)
    return re.compile(rf"(?<![\w+#])(?:{alternation})(?![\w+#])")


def skills_from_tags(df: pd.DataFrame) -> pd.DataFrame:
    """KDD data integration: use the comma-separated `tags_and_skills` field as the raw
    skill list where `skills_list` is empty (Naukri HF has tags but no skills_list).

    Written to `skills_list` in the seed's list format, so normalise_skills then cleans
    every source the same way. Rows with no tags are left for extract_skills_from_text.
    """
    out = df.copy()
    if "skills_list" not in out:
        out["skills_list"] = None
    if "tags_and_skills" not in out:
        _log_step("skills_from_tags", len(df), len(out), skipped="no tags_and_skills column")
        return out
    empty = out["skills_list"].map(_is_missing)
    has_tags = ~out["tags_and_skills"].map(_is_missing)
    fill = empty & has_tags
    out.loc[fill, "skills_list"] = out.loc[fill, "tags_and_skills"].map(
        lambda tags: repr([t.strip() for t in str(tags).split(",") if t.strip()])
    )
    _log_step(
        "skills_from_tags",
        len(df),
        len(out),
        rows_filled=int(fill.sum()),
        rows_without_tags=int((empty & ~has_tags).sum()),
    )
    return out


def extract_skills_from_text(df: pd.DataFrame, skill_map=None, noise=None) -> pd.DataFrame:
    """KDD data transformation (feature construction): derive skills for sources without a
    skills field (Adzuna) by word-boundary matching a skill vocabulary against title +
    description. Vocabulary: frequent seed skills + emerging AI skills, minus noise.

    Only rows whose `skills_list` is empty are touched; the result is written to
    `skills_list` as raw terms, so normalise_skills then cleans every source the same way.
    """
    skill_map = skill_map or build_text_skill_vocab()
    noise = noise if noise is not None else load_skill_noise() | load_text_noise()
    pattern = build_skill_pattern(skill_map, noise)
    out = df.copy()
    if "skills_list" not in out:
        out["skills_list"] = None
    filled = 0
    found_counts = []
    for idx, row in out.iterrows():
        if not _is_missing(row["skills_list"]):
            continue
        parts = [row.get(c) for c in ("title", "job_description")]
        text_ = " ".join(str(p) for p in parts if not _is_missing(p)).lower()
        terms = list(dict.fromkeys(pattern.findall(text_)))
        out.at[idx, "skills_list"] = repr(terms)
        filled += 1
        found_counts.append(len(terms))

    _log_step(
        "extract_skills_from_text",
        len(df),
        len(out),
        rows_filled=filled,
        rows_with_no_skill_found=sum(n == 0 for n in found_counts),
        mean_skills_per_row=round(sum(found_counts) / filled, 2) if filled else 0,
    )
    return out


def normalise_skills(df: pd.DataFrame, skill_map=None, noise=None) -> pd.DataFrame:
    """KDD data cleaning + transformation: drop noise words, map aliases to canonical skills.

    Adds `skills`: a de-duplicated list of canonical skill names per posting.
    Skills not in the map are kept as written (lower-cased, trimmed).
    """
    skill_map = skill_map or load_skill_map()
    noise = noise if noise is not None else load_skill_noise()
    out = df.copy()
    before, after = Counter(), Counter()
    noise_removed = aliased = 0
    cleaned = []
    for raw in out["skills_list"]:
        skills: list[str] = []
        for skill in parse_list_literal(None if _is_missing(raw) else raw):
            skill = skill.strip().lower()
            before[skill] += 1
            canonical = skill_map.get(skill, skill)
            if skill in noise or canonical in noise:
                noise_removed += 1
                continue
            aliased += canonical != skill
            if canonical not in skills:
                skills.append(canonical)
                after[canonical] += 1
        cleaned.append(skills)
    out["skills"] = cleaned

    _log_step(
        "normalise_skills",
        len(df),
        len(out),
        unique_skills_before=len(before),
        unique_skills_after=len(after),
        noise_removed=noise_removed,
        aliases_applied=aliased,
        rows_without_skills=sum(not s for s in cleaned),
    )
    return out


def reclassify_roles(df: pd.DataFrame, rules=None) -> pd.DataFrame:
    """KDD data transformation: assign a role to every posting from title rules.

    Rules are word-bounded regexes tried in priority order; the first match wins.
    If no rule matches, the original role_category is kept. Adds `role`.
    """
    rules = rules or load_role_rules()
    out = df.copy()
    out["role"] = [
        _classify_title(title, original, rules)
        for title, original in zip(out["title"], out["role_category"], strict=True)
    ]
    _log_step(
        "reclassify_roles",
        len(df),
        len(out),
        changed=int((out["role"] != out["role_category"]).sum()),
        before=out["role_category"].value_counts().to_dict(),
        after=out["role"].value_counts().to_dict(),
    )
    return out


def load_role_families() -> dict[str, str]:
    """Concept hierarchy for role: role -> role_family."""
    return {r["role"]: r["role_family"] for r in _read_map("role_family.csv")}


def select_in_scope_roles(df: pd.DataFrame, families=None, keep=None) -> pd.DataFrame:
    """KDD data selection: keep only postings whose role belongs to the project scope
    (role families AI & ML and Data). Sales, HR, finance, support and generic software
    postings that a 'data scientist' search also returns are dropped. Needs reclassify_roles.
    """
    families = families or load_role_families()
    keep = IN_SCOPE_ROLE_FAMILIES if keep is None else keep
    in_scope = df["role"].map(families).isin(keep)
    out = df[in_scope].reset_index(drop=True)
    _log_step(
        "select_in_scope_roles",
        len(df),
        len(out),
        kept_families=sorted(keep),
        dropped_by_role=df.loc[~in_scope, "role"].value_counts().to_dict(),
    )
    return out


def _classify_title(title: object, original: object, rules) -> str:
    # "_" is a word character: "associate_power bi_data" must still match "power bi"
    text = "" if _is_missing(title) else str(title).lower().replace("_", " ")
    for regex, role in rules:
        if regex.search(text):
            return role
    return "other" if _is_missing(original) else str(original)


def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """KDD data cleaning: merge postings that are the same job listed once per city.

    Two rows are the same job if title, company and description match (case and
    whitespace ignored). The merged row keeps the first row's fields, the union of
    `locations` and `skills`, and the strongest work_mode. Needs clean_locations first.
    """
    if "locations" not in df.columns:
        raise ValueError("remove_duplicates needs the `locations` column from clean_locations")
    out = df.copy()
    key = out[DEDUP_KEY].fillna("").apply(lambda col: col.str.strip().str.lower())
    out["_dedup_key"] = key.agg("\x1f".join, axis=1)

    merged_rows = []
    for _, group in out.groupby("_dedup_key", sort=False):
        row = group.iloc[0].copy()
        if len(group) > 1:
            row["locations"] = _union(group["locations"])
            if "skills" in group.columns:
                row["skills"] = _union(group["skills"])
            row["work_mode"] = _pick_work_mode(list(group["work_mode"]))
        merged_rows.append(row)
    result = pd.DataFrame(merged_rows).drop(columns="_dedup_key").reset_index(drop=True)

    _log_step(
        "remove_duplicates",
        len(df),
        len(result),
        duplicate_groups=int((out["_dedup_key"].value_counts() > 1).sum()),
        rows_merged_away=len(df) - len(result),
    )
    return result


def _union(lists: pd.Series) -> list:
    merged: list = []
    for items in lists:
        for item in items:
            if item not in merged:
                merged.append(item)
    return merged


def select_posting_window(df: pd.DataFrame, window_start=None) -> pd.DataFrame:
    """KDD data selection: keep postings on or after a fixed start date, per source.

    Used for the Naukri HF dataset, which mixes 2024 postings with years-old ones and
    placeholder dates (1970-01-01). Rows with no posted_date are dropped for these
    sources; sources without a start date pass through.
    """
    window_start = POSTING_WINDOW_START if window_start is None else window_start
    if "source" not in df.columns or not set(df["source"]) & set(window_start):
        _log_step("select_posting_window", len(df), len(df), skipped="no windowed source")
        return df
    posted = pd.to_datetime(df["posted_date"])
    start = pd.to_datetime(df["source"].map(window_start))
    windowed = start.notna()
    keep = ~windowed | (posted.notna() & (posted >= start))
    dropped = posted[~keep]
    out = df[keep].reset_index(drop=True)
    _log_step(
        "select_posting_window",
        len(df),
        len(out),
        window_start={k: str(v) for k, v in window_start.items()},
        dropped=int((~keep).sum()),
        dropped_by_year=dropped.dt.year.value_counts().sort_index().to_dict(),
        dropped_no_date=int((windowed & posted.isna()).sum()),
    )
    return out


def filter_recent_postings(
    df: pd.DataFrame, max_days: int = MAX_POSTING_AGE_DAYS, sources=None
) -> pd.DataFrame:
    """KDD data selection: keep postings at most `max_days` old on the day they were scraped.

    Applies only to `sources` (default: Adzuna, matching its max_days_old API filter, so
    its time dimension covers one year). Rows with no posted_date are kept.
    """
    sources = RECENCY_FILTER_SOURCES if sources is None else sources
    if "posted_date" not in df.columns:
        _log_step("filter_recent_postings", len(df), len(df), skipped="no posted_date column")
        return df
    if "source" in df.columns:
        applies = df["source"].isin(sources)
    else:
        applies = pd.Series(True, index=df.index)
    age_days = (pd.to_datetime(df["scrape_date"]) - pd.to_datetime(df["posted_date"])).dt.days
    keep = ~applies | age_days.isna() | (age_days <= max_days)
    out = df[keep].reset_index(drop=True)
    _log_step(
        "filter_recent_postings",
        len(df),
        len(out),
        max_days=max_days,
        dropped_too_old=int((~keep).sum()),
        oldest_kept=str(pd.to_datetime(out["posted_date"]).min().date()) if len(out) else None,
    )
    return out


SALARY_BOUND = re.compile(r"([\d.,]+)\s*(lacs?|lakh|cr)?", re.IGNORECASE)


def salary_text_to_range(text_: object) -> tuple[float | None, float | None]:
    """Turn Naukri salary text into (min, max) INR per year.

    "12-15 Lacs PA" -> (1,200,000, 1,500,000); "50,000-3 Lacs PA" -> (50,000, 300,000);
    "5 Lacs-1 Cr PA" -> (500,000, 10,000,000). A bound without its own unit takes the
    last unit written, unless it has a thousands comma (then it is already rupees).
    "Not disclosed", "Unpaid" and text without "PA" give (None, None).
    """
    if _is_missing(text_) or "pa" not in str(text_).lower():
        return None, None
    figures = str(text_).lower().split("(")[0]  # drop "(Including Variable: 10%)"
    bounds = SALARY_BOUND.findall(figures)[:2]
    if not bounds:
        return None, None
    last_unit = next((unit for _, unit in reversed(bounds) if unit), "")
    values = []
    for number, unit in bounds:
        own_unit = unit or ("" if "," in number else last_unit)
        values.append(float(number.replace(",", "")) * SALARY_UNITS.get(own_unit, 1))
    return min(values), max(values)


def parse_salary_text(df: pd.DataFrame) -> pd.DataFrame:
    """KDD data transformation: derive numeric salary_min / salary_max (INR per year) from
    the text salary of Naukri HF ("X-Y Lacs PA", 1 lakh = 100,000).

    Only rows with no numeric salary are filled; parsed salaries are advertised, so
    salary_is_predicted is false for them. Sources without `salary_text` pass through.
    """
    if "salary_text" not in df.columns:
        _log_step("parse_salary_text", len(df), len(df), skipped="no salary_text column")
        return df
    out = df.copy()
    for col in ("salary_min", "salary_max", "salary_is_predicted"):
        if col not in out:
            out[col] = None
    ranges = [salary_text_to_range(t) for t in out["salary_text"]]
    parsed = pd.Series([lo is not None for lo, _ in ranges], index=out.index)
    fill = parsed & pd.to_numeric(out["salary_max"], errors="coerce").isna()
    out.loc[fill, "salary_min"] = [lo for (lo, _), f in zip(ranges, fill, strict=True) if f]
    out.loc[fill, "salary_max"] = [hi for (_, hi), f in zip(ranges, fill, strict=True) if f]
    out.loc[fill, "salary_is_predicted"] = False
    _log_step(
        "parse_salary_text",
        len(df),
        len(out),
        parsed=int(fill.sum()),
        not_disclosed=int(out["salary_text"].eq("Not disclosed").sum()),
        unparsed_other=int((~parsed & out["salary_text"].ne("Not disclosed")).sum()),
    )
    return out


def clean_salary(df: pd.DataFrame, low: float = MIN_ANNUAL_SALARY, high: float = MAX_ANNUAL_SALARY):
    """KDD data cleaning: keep only plausible, advertised annual INR salaries.

    A bound outside [low, high] is set to NULL (0, 1,440 or 3,000 are not yearly pay).
    Salaries Adzuna predicted itself are set to NULL so averages use real offers only;
    salary_is_predicted keeps the flag. Sources without salary columns pass through.
    """
    if "salary_min" not in df.columns:
        _log_step("clean_salary", len(df), len(df), skipped="no salary columns")
        return df
    out = df.copy()
    predicted = out["salary_is_predicted"].fillna(False).astype(bool)
    nulled = {}
    for col in ("salary_min", "salary_max"):
        value = pd.to_numeric(out[col], errors="coerce")
        bad = value.notna() & ((value < low) | (value > high) | predicted)
        nulled[col] = int(bad.sum())
        out[col] = value.mask(bad)
    _log_step(
        "clean_salary",
        len(df),
        len(out),
        predicted=int(predicted.sum()),
        nulled=nulled,
        with_salary=int(out["salary_max"].notna().sum()),
    )
    return out


# --------------------------------------------------------------------------- pipeline


def read_staging_seed() -> pd.DataFrame:
    """Read staging.naukri_seed (KDD: selection of the raw data to preprocess)."""
    return pd.read_sql("SELECT * FROM staging.naukri_seed ORDER BY staging_id", get_engine())


def read_staging_adzuna() -> pd.DataFrame:
    """Read staging.adzuna_jobs (KDD: selection of the raw data to preprocess)."""
    return pd.read_sql("SELECT * FROM staging.adzuna_jobs ORDER BY staging_id", get_engine())


def read_staging_naukri_hf() -> pd.DataFrame:
    """Read staging.naukri_hf (KDD: selection of the raw data to preprocess)."""
    return pd.read_sql("SELECT * FROM staging.naukri_hf ORDER BY staging_id", get_engine())


STAGING_READERS = {
    "naukri_seed": read_staging_seed,
    "adzuna": read_staging_adzuna,
    "naukri_hf": read_staging_naukri_hf,
}


def run_transform(df: pd.DataFrame) -> pd.DataFrame:
    """Run all preprocessing steps in order and return the cleaned postings."""
    df = select_posting_window(df)
    df = filter_recent_postings(df)
    df = skills_from_tags(df)
    df = extract_skills_from_text(df)
    df = extract_experience_from_text(df)
    df = parse_experience(df)
    df = clean_locations(df)
    df = normalise_skills(df)
    df = reclassify_roles(df)
    df = select_in_scope_roles(df)
    df = parse_salary_text(df)
    df = clean_salary(df)
    return remove_duplicates(df)


if __name__ == "__main__":
    setup_logging()
    for source, read in STAGING_READERS.items():
        logger.info("=== Transform source: %s ===", source)
        cleaned = run_transform(read())
        logger.info("Transform finished for %s: %d clean postings", source, len(cleaned))
