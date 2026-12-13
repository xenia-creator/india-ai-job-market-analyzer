"""Draft the four cleaning maps in etl/maps/ from staging.naukri_seed.

KDD step: data cleaning / transformation (building the lookup tables the transform uses).
The CSVs this writes are then reviewed by hand. WARNING: re-running overwrites them.

Run: python -m etl.maps.build_draft_maps
"""

import csv
import logging
import re
from collections import Counter
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

from backend.app.core.logging import setup_logging
from backend.app.db.engine import get_engine
from etl.parsing import (
    location_base_name,
    parse_list_literal,
    split_location_tokens,
    token_work_mode,
)

logger = logging.getLogger(__name__)
MAPS_DIR = Path(__file__).parent

# ---------- 1. Locations: base name -> (city, state). Empty city = no city given. ----------
CITY_STATE = {
    "ahmedabad": ("Ahmedabad", "Gujarat"),
    "aurangabad": ("Aurangabad", "Maharashtra"),
    "bangalore": ("Bengaluru", "Karnataka"),
    "bangalore rural": ("Bengaluru", "Karnataka"),
    "bengaluru": ("Bengaluru", "Karnataka"),
    "bhubaneswar": ("Bhubaneswar", "Odisha"),
    "chandigarh": ("Chandigarh", "Chandigarh"),
    "chennai": ("Chennai", "Tamil Nadu"),
    "coimbatore": ("Coimbatore", "Tamil Nadu"),
    "delhi": ("Delhi", "Delhi"),
    "delhi / ncr": ("Delhi", "Delhi"),
    "new delhi": ("Delhi", "Delhi"),
    "ernakulam": ("Kochi", "Kerala"),
    "kochi": ("Kochi", "Kerala"),
    "gandhinagar": ("Gandhinagar", "Gujarat"),
    "greater noida": ("Greater Noida", "Uttar Pradesh"),
    "noida": ("Noida", "Uttar Pradesh"),
    "gurgaon": ("Gurugram", "Haryana"),
    "gurgaon/ gurugram": ("Gurugram", "Haryana"),
    "gurgaon/gurugram": ("Gurugram", "Haryana"),
    "gurugaon": ("Gurugram", "Haryana"),
    "gurugram": ("Gurugram", "Haryana"),
    "hyderabad": ("Hyderabad", "Telangana"),
    "hyderabad/secunderabad": ("Hyderabad", "Telangana"),
    "warangal": ("Warangal", "Telangana"),
    "indore": ("Indore", "Madhya Pradesh"),
    "tirodi": ("Tirodi", "Madhya Pradesh"),
    "jaipur": ("Jaipur", "Rajasthan"),
    "kolkata": ("Kolkata", "West Bengal"),
    "kozhikode": ("Kozhikode", "Kerala"),
    "thiruvananthapuram": ("Thiruvananthapuram", "Kerala"),
    "thrissur": ("Thrissur", "Kerala"),
    "mumbai": ("Mumbai", "Maharashtra"),
    "mumbai suburban": ("Mumbai", "Maharashtra"),
    "kandivali east": ("Mumbai", "Maharashtra"),
    "singh agri estate": ("Mumbai", "Maharashtra"),
    "navi mumbai": ("Navi Mumbai", "Maharashtra"),
    "ghansoli": ("Navi Mumbai", "Maharashtra"),
    "thane": ("Thane", "Maharashtra"),
    "nagpur": ("Nagpur", "Maharashtra"),
    "nashik": ("Nashik", "Maharashtra"),
    "kolhapur": ("Kolhapur", "Maharashtra"),
    "pune": ("Pune", "Maharashtra"),
    "kharadi": ("Pune", "Maharashtra"),
    "salem": ("Salem", "Tamil Nadu"),
    "vellore": ("Vellore", "Tamil Nadu"),
    "vadodara": ("Vadodara", "Gujarat"),
    "visakhapatnam": ("Visakhapatnam", "Andhra Pradesh"),
    "india": ("", ""),
    "remote": ("", ""),
}

# ---------- 2. Skills: hand-curated aliases and noise ----------
SKILL_ALIASES = {
    "ml": "machine learning",
    "machine": "machine learning",
    "dl": "deep learning",
    "neural networks": "deep learning",
    "neural network": "deep learning",
    "nlp": "natural language processing",
    "ai": "artificial intelligence",
    "genai": "generative ai",
    "gen ai": "generative ai",
    "llm": "large language models",
    "llms": "large language models",
    "cv": "computer vision",
    "microsoft azure": "azure",
    "data bricks": "databricks",
    "py spark": "pyspark",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "powerbi": "power bi",
    "ms sql": "sql server",
    "mssql": "sql server",
    "postgres": "postgresql",
    "github": "git",
    "version control": "git",
    "continuous integration": "ci/cd",
    "ci cd": "ci/cd",
    "cicd": "ci/cd",
    "amazon web services": "aws",
    "google cloud": "gcp",
    "google cloud platform": "gcp",
    "gcp cloud": "gcp",
    "data analytics": "data analysis",
    "analytics": "data analysis",
    "tensor flow": "tensorflow",
    "k8s": "kubernetes",
    "js": "javascript",
}
SKILL_NOISE = [
    "data", "analytical", "engineering", "coding", "programming", "automation", "research",
    "troubleshooting", "communication", "cloud", "management", "development", "design",
    "testing", "mentor", "manager technology", "it skills", "analysis", "technology",
    "software", "problem solving", "team management", "consulting", "documentation",
    "operations", "computer science", "mathematics", "statistics", "process efficiency",
    "teamwork", "leadership", "business",
]  # fmt: skip
FUZZY_CUTOFF = 92
FUZZY_REJECT = {"production engineering"}  # reviewed false positives

# ---------- 3. Roles: priority, word-bounded title regex, target role ----------
ROLE_RULES = [
    (1, r"\b(computer vision|cv engineer|image processing|vision)\b", "computer vision"),
    (2, r"\b(gen[ _]?ai|generative|llms?|prompt engineer|rag)\b", "generative ai"),
    (3, r"\b(nlp|natural language|speech)\b", "nlp"),
    (4, r"\b(machine learning|ml engineer|mlops|ml ops|deep learning)\b", "ml"),
    (5, r"\b(data scien\w*|research scientist|applied scientist)\b", "data science"),
    (
        6,
        r"\b(data analyst|business analyst|analytics|bi developer|power bi|sas|"
        r"reporting analyst|clinical)\b",
        "data analytics",
    ),
    (
        7,
        r"\b(data engineer\w*|etl|big data|data architect|databricks|snowflake|spark)\b",
        "data engineering",
    ),
    (
        8,
        r"\b(ai engineer|ai developer|ai specialist|artificial intelligence\w*|ai/ml|ai ml)\b"
        r"|\bengineer, ai\b",
        "ai engineering",
    ),
    (9, r"\b(software|developer|sde|backend|frontend|full stack)\b", "software engineering"),
]

# ---------- 4. Experience text patterns ----------
EXPERIENCE_PATTERNS = [
    ("range", r"^\s*(\d+)\s*-\s*(\d+)\s*yrs?\s*$", "group1", "group2", "3-7 Yrs"),
    ("single", r"^\s*(\d+)\s*yrs?\s*$", "group1", "group1", "5 Yrs"),
    ("missing", r"^\s*$", "null", "null", "(empty)"),
]


def write_csv(name: str, header: list[str], rows: list[tuple]) -> None:
    with open(MAPS_DIR / name, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    logger.info("Wrote %s (%d rows)", name, len(rows))


def build_location_map(df: pd.DataFrame) -> None:
    tokens = Counter(t for raw in df.location.dropna() for t in split_location_tokens(raw))
    rows = []
    for token, n in tokens.most_common():
        base = location_base_name(token)
        if base not in CITY_STATE:
            logger.warning("No city for location token %r", token)
        city, state = CITY_STATE.get(base, ("", ""))
        rows.append((token, city, state, token_work_mode(token), n))
    write_csv("location_map.csv", ["raw_token", "city", "state", "work_mode", "occurrences"], rows)


def build_skill_maps(df: pd.DataFrame) -> None:
    counts = Counter(s.strip() for raw in df.skills_list.dropna() for s in parse_list_literal(raw))
    noise = [n for n in SKILL_NOISE if n in counts and n not in SKILL_ALIASES]
    candidates = [s for s in counts if s not in SKILL_ALIASES and s not in noise and counts[s] >= 5]
    rows = []
    for raw, n in counts.most_common():
        if raw in noise:
            continue
        if raw in SKILL_ALIASES:
            rows.append((raw, SKILL_ALIASES[raw], "alias", n))
            continue
        # Fuzzy: map a rarer spelling onto a more frequent near-identical one.
        pool = [s for s in candidates if s != raw and counts[s] > n]
        hit = process.extractOne(raw, pool, scorer=fuzz.ratio, score_cutoff=FUZZY_CUTOFF)
        if hit and len(raw) > 4 and raw not in FUZZY_REJECT:
            rows.append((raw, hit[0], f"fuzzy_{int(hit[1])}", n))
        else:
            rows.append((raw, raw, "identity", n))
    write_csv("skill_map.csv", ["raw_skill", "canonical_skill", "method", "occurrences"], rows)
    noise_rows = [(t, counts[t], "generic word, not a skill") for t in noise]
    write_csv("skill_noise.csv", ["noise_term", "occurrences", "reason"], noise_rows)


def build_role_rules() -> None:
    for _, regex, _ in ROLE_RULES:
        re.compile(regex)  # fail early on a bad pattern
    write_csv("role_rules.csv", ["priority", "title_regex", "target_role"], ROLE_RULES)


def build_experience_patterns() -> None:
    header = ["pattern_name", "regex", "min_years", "max_years", "example"]
    write_csv("experience_patterns.csv", header, EXPERIENCE_PATTERNS)


def main() -> None:
    df = pd.read_sql("SELECT location, skills_list FROM staging.naukri_seed", get_engine())
    build_location_map(df)
    build_skill_maps(df)
    build_role_rules()
    build_experience_patterns()


if __name__ == "__main__":
    setup_logging()
    main()
