"""Company entity resolution across sources (KDD step: data integration).

The same employer is written many ways ("Infosys", "Infosys Limited", "INFOSYS LTD").
We resolve names in two passes:

1. Rule pass: normalise_company_name lower-cases, strips punctuation and legal
   suffixes (pvt ltd, inc, ...). Names that normalise to the same string are one entity.
2. Fuzzy pass: rapidfuzz ratio between the *core* of each name (normalised name minus
   generic words like "technologies", "solutions", spaces removed), so two different
   "X Technologies" firms do not look alike. Names are visited from most to least
   frequent; each one joins the best existing entity scoring at least FUZZY_THRESHOLD,
   otherwise it starts a new entity.

Manual fixes come first: etl/maps/company_overrides.csv pins a normalised name to an
entity (itself = keep separate), and staffing_agencies.csv flags recruiters so
"top hiring companies" can exclude them.

The result is one row per raw name with its entity key (name_normalised of the
entity), display name and match score, ready for dim_company.
"""

import csv
import logging
import re
import unicodedata
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

logger = logging.getLogger(__name__)

FUZZY_THRESHOLD = 95  # rapidfuzz ratio on core names; 92-94 gave false merges at 4k names
MIN_FUZZY_LENGTH = 5  # shorter cores (ibm, exl, asm) only match exactly
UNKNOWN_COMPANY = "Unknown"
MAPS_DIR = Path(__file__).parent / "maps"

# Legal / filler words removed from the end of a name, repeatedly
LEGAL_SUFFIXES = {
    "private", "pvt", "limited", "ltd", "inc", "incorporated", "llc", "llp", "plc",
    "corp", "corporation", "co", "company", "gmbh", "india", "pte", "the",
}  # fmt: skip

# Words common to many employers: ignored when comparing names fuzzily
GENERIC_WORDS = {
    "technologies", "technology", "tech", "solutions", "solution", "services", "service",
    "consulting", "consultants", "consultancy", "software", "systems", "global",
    "international", "group", "labs", "and", "of", "hr", "it", "infotech", "analytics",
}  # fmt: skip


def normalise_company_name(name: object) -> str:
    """Rule pass: canonical lookup form of a company name.

    'Krazy Mantra HR Solutions Pvt. Ltd' -> 'krazy mantra hr solutions'.
    Missing names map to 'unknown'.
    """
    if not isinstance(name, str) or not name.strip():
        return UNKNOWN_COMPANY.lower()
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()  # Mondelēz
    text = text.lower().replace("&", " and ")
    text = re.sub(r"\(.*?\)", " ", text)  # "(India)", "(formerly X)"
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    words = text.split()
    while len(words) > 1 and words[-1] in LEGAL_SUFFIXES:
        words.pop()
    while len(words) > 1 and words[0] == "the":
        words.pop(0)
    return " ".join(words) or UNKNOWN_COMPANY.lower()


def core_name(normalised: str) -> str:
    """Distinctive part of a normalised name, used only for fuzzy comparison.

    'emids technologies' -> 'emids'; 'cushman and wakefield' -> 'cushmanwakefield'.
    """
    words = [w for w in normalised.split() if w not in GENERIC_WORDS]
    return "".join(words) or normalised.replace(" ", "")


def _display_name(raw_names: pd.Series) -> str:
    """Most frequent raw spelling of an entity, title-cased if it was all capitals."""
    name = raw_names.mode().iloc[0]
    return name.title() if name.isupper() and len(name) > 4 else name


def _read_map(name: str) -> list[dict[str, str]]:
    with open(MAPS_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_company_overrides() -> dict[str, str]:
    """Manual entity assignments: normalised name -> entity key (itself = keep separate)."""
    return {r["name_normalised"]: r["entity"] for r in _read_map("company_overrides.csv")}


def load_staffing_agencies() -> set[str]:
    """Entity keys of recruiters / staffing firms that post jobs for their clients."""
    return {r["entity"] for r in _read_map("staffing_agencies.csv")}


def resolve_companies(
    names: pd.Series,
    threshold: int = FUZZY_THRESHOLD,
    overrides: dict[str, str] | None = None,
    agencies: set[str] | None = None,
) -> pd.DataFrame:
    """Map every raw company name to a resolved entity.

    Returns columns: raw_name, name_normalised (rule pass), entity (entity key),
    company_name (display), match_score (100 = exact after normalising, 0 = manual
    override), is_staffing_agency.
    """
    overrides = load_company_overrides() if overrides is None else overrides
    agencies = load_staffing_agencies() if agencies is None else agencies
    raw = names.fillna(UNKNOWN_COMPANY).astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    frame = pd.DataFrame({"raw_name": raw, "name_normalised": raw.map(normalise_company_name)})

    # Fuzzy pass over the distinct normalised names, most frequent first
    counts = frame["name_normalised"].value_counts()
    entities: list[str] = []  # entity keys (normalised names)
    entity_cores: list[str] = []  # their core names, same order
    entity_of: dict[str, tuple[str, float]] = {}
    for norm in counts.index:
        if norm in overrides:  # manual fix: never fuzzy matched, never a fuzzy target
            entity_of[norm] = (overrides[norm], 0.0)
            continue
        core = core_name(norm)
        match = None
        if core in entity_cores:
            match = (core, 100.0, entity_cores.index(core))
        elif len(core) >= MIN_FUZZY_LENGTH and entity_cores:
            match = process.extractOne(
                core, entity_cores, scorer=fuzz.ratio, score_cutoff=threshold, processor=None
            )
        if match:
            entity_of[norm] = (entities[match[2]], round(match[1], 1))
        else:
            entities.append(norm)
            entity_cores.append(core)
            entity_of[norm] = (norm, 100.0)

    frame["entity"] = frame["name_normalised"].map(lambda n: entity_of[n][0])
    frame["match_score"] = frame["name_normalised"].map(lambda n: entity_of[n][1])
    display = frame.groupby("entity")["raw_name"].agg(_display_name)
    frame["company_name"] = frame["entity"].map(display)
    frame["is_staffing_agency"] = frame["entity"].isin(agencies)

    result = frame.drop_duplicates("raw_name").reset_index(drop=True)
    logger.info(
        "resolve_companies: %d raw names -> %d after rules -> %d entities "
        "(%d merged by core name or fuzzy match, threshold %d; %d overrides, %d agencies)",
        raw.nunique(),
        frame["name_normalised"].nunique(),
        frame["entity"].nunique(),
        sum(1 for n, (e, sc) in entity_of.items() if n != e and sc > 0),
        threshold,
        sum(1 for n in counts.index if n in overrides),
        frame.loc[frame["is_staffing_agency"], "entity"].nunique(),
    )
    return result


def least_certain_matches(resolved: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """The n merges with the lowest scores: the ones to check by hand."""
    fuzzy = resolved[
        (resolved["name_normalised"] != resolved["entity"]) & (resolved["match_score"] > 0)
    ]
    fuzzy = fuzzy.drop_duplicates("name_normalised")
    return fuzzy.nsmallest(n, "match_score")[["raw_name", "company_name", "match_score"]]
