"""Resume check: skills from a PDF, matched against role skill profiles.

Privacy: the PDF is read from memory and dropped; no file, text or skill list is stored
or logged.

Steps (KDD: the mined knowledge applied to a new record):
  1. extract_pdf_text   - text of the PDF, in memory
  2. extract_skills     - same vocabulary, aliases and noise list as the ETL
                          (etl/maps), so resume skills and posting skills share names
  3. weighted_jaccard   - similarity of the resume to each role's skill profile
  4. missing skills     - profile skills the resume lacks, most common first
  5. supporting rules   - association rules whose antecedent the resume already has and
                          whose consequent is a missing skill ("people with X also list Y")
"""

import io
import re
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import Connection, text

from etl.transform import (
    TEXT_AMBIGUOUS_TERMS,
    build_skill_pattern,
    build_text_skill_vocab,
    load_skill_noise,
    load_text_noise,
)

MAX_PDF_BYTES = 5 * 1024 * 1024
TOP_ROLES = 3
MAX_MISSING = 10
MAX_RULES = 5
# A role profile from fewer postings is noisy and wins too many matches: in a 80/20
# holdout, NLP (80 postings) was predicted for 8.6% of postings but is 1.2% of them.
# Normalising for profile size did not fix it; this minimum did (top-1 60.3% -> 62.5%).
MIN_ROLE_POSTINGS = 100


class ResumeError(ValueError):
    """The upload cannot be analysed (not a PDF, no text, too large)."""


def extract_pdf_text(data: bytes) -> str:
    """Step 1: all page text of a PDF given as bytes (never written to disk)."""
    if len(data) > MAX_PDF_BYTES:
        raise ResumeError("PDF is larger than 5 MB")
    if not data.startswith(b"%PDF"):
        raise ResumeError("file is not a PDF")
    try:
        reader = PdfReader(io.BytesIO(data))
        content = "\n".join(page.extract_text() or "" for page in reader.pages)
    except PdfReadError as error:
        raise ResumeError("PDF could not be read") from error
    if not content.strip():
        raise ResumeError("PDF has no text layer (scanned image?)")
    return content


@dataclass(frozen=True)
class SkillVocabulary:
    pattern: re.Pattern[str]
    canonical: dict[str, str]  # raw term -> canonical skill name


def build_vocabulary(warehouse_skills: set[str], profile_skills: set[str]) -> SkillVocabulary:
    """Raw term -> canonical skill, limited to skills that exist in dim_skill.

    Terms: the free-text vocabulary the ETL uses on job descriptions (frequent skill-map
    terms + emerging AI skills) plus every skill in a role profile. The long tail of
    dim_skill ('building', 'sales', ...) is left out: in free text those words are
    usually not skills. Noise words and ambiguous terms ("r", "c") are dropped.
    """
    mapping = {
        raw: canon for raw, canon in build_text_skill_vocab().items() if canon in warehouse_skills
    }
    mapping.update({skill: skill for skill in profile_skills})
    noise = load_skill_noise() | load_text_noise() | TEXT_AMBIGUOUS_TERMS
    mapping = {raw: canon for raw, canon in mapping.items() if raw not in noise}
    return SkillVocabulary(build_skill_pattern(mapping, noise), mapping)


@lru_cache
def _cached_vocabulary(skills: frozenset[str], profile: frozenset[str]) -> SkillVocabulary:
    return build_vocabulary(set(skills), set(profile))


def vocabulary(conn: Connection) -> SkillVocabulary:
    """Vocabulary for the skills currently in the warehouse (cached per skill set)."""
    skills = conn.execute(text("SELECT skill_name FROM warehouse.dim_skill")).scalars()
    profile = conn.execute(
        text("SELECT DISTINCT skill FROM warehouse.mv_role_skill_profile")
    ).scalars()
    return _cached_vocabulary(frozenset(skills), frozenset(profile))


def extract_skills(content: str, vocab: SkillVocabulary) -> set[str]:
    """Step 2: canonical skills mentioned in the text (whole-word, case-insensitive)."""
    normalised = re.sub(r"\s+", " ", content.lower())
    return {vocab.canonical[m.group(0)] for m in vocab.pattern.finditer(normalised)}


def weighted_jaccard(resume: set[str], profile: dict[str, float]) -> float:
    """Step 3: sum(min(r, p)) / sum(max(r, p)) over all skills.

    The resume is a 0/1 vector, the profile holds each skill's share of the role's
    postings. Shared skills add their profile weight on top, a resume skill the role does
    not use adds 1 below, a profile skill the resume lacks adds its weight below.
    """
    numerator = sum(w for s, w in profile.items() if s in resume)
    denominator = len(resume) + sum(w for s, w in profile.items() if s not in resume)
    return numerator / denominator if denominator else 0.0


def coverage(resume: set[str], profile: dict[str, float]) -> float:
    """Share of the role's skill demand (sum of weights) that the resume covers."""
    total = sum(profile.values())
    return sum(w for s, w in profile.items() if s in resume) / total if total else 0.0


def _plain(value):
    return float(value) if isinstance(value, Decimal) else value


def role_profiles(conn: Connection) -> dict[str, dict]:
    """role -> {'role_family', 'postings', 'skills': {skill: weight}}."""
    profiles: dict[str, dict] = {}
    rows = conn.execute(
        text("""
        SELECT role, role_family, role_postings, skill, weight
        FROM warehouse.mv_role_skill_profile
    """)
    )
    for role, family, postings, skill, weight in rows:
        entry = profiles.setdefault(
            role, {"role_family": family, "postings": postings, "skills": {}}
        )
        entry["skills"][skill] = float(weight)
    return profiles


def supporting_rules(
    conn: Connection, role_family: str, have: set[str], missing: list[str]
) -> list[dict]:
    """Step 5: rules A -> C with A inside the resume and C touching a missing skill."""
    rows = conn.execute(
        text("""
            SELECT scope, antecedent, consequent, support, confidence, lift
            FROM warehouse.mining_rule
            WHERE scope IN (:family, 'ALL')
              AND antecedent <@ CAST(:have AS text[])
              AND consequent && CAST(:missing AS text[])
            ORDER BY lift DESC, confidence DESC
            LIMIT :limit
        """),
        {"family": role_family, "have": sorted(have), "missing": missing, "limit": MAX_RULES},
    ).mappings()
    return [{k: _plain(v) for k, v in r.items()} for r in rows]


def analyse_skills(conn: Connection, skills: set[str]) -> dict:
    """Steps 3-5 for an extracted skill set: top roles, missing skills, rules."""
    all_profiles = role_profiles(conn)
    profiles = {r: p for r, p in all_profiles.items() if p["postings"] >= MIN_ROLE_POSTINGS}
    excluded = [
        {"role": r, "postings": p["postings"]}
        for r, p in sorted(all_profiles.items())
        if r not in profiles
    ]
    scored = sorted(
        profiles.items(),
        key=lambda item: weighted_jaccard(skills, item[1]["skills"]),
        reverse=True,
    )
    matches = []
    for role, profile in scored[:TOP_ROLES]:
        weights = profile["skills"]
        ranked = sorted(weights.items(), key=lambda kv: (-kv[1], kv[0]))
        missing = [s for s, _ in ranked if s not in skills][:MAX_MISSING]
        matches.append(
            {
                "role": role,
                "role_family": profile["role_family"],
                "role_postings": profile["postings"],
                "score": round(weighted_jaccard(skills, weights), 4),
                "coverage": round(coverage(skills, weights), 4),
                "matched_skills": [
                    {"skill": s, "share": round(w, 4)} for s, w in ranked if s in skills
                ],
                "missing_skills": [{"skill": s, "share": round(weights[s], 4)} for s in missing],
                "rules": supporting_rules(conn, profile["role_family"], skills, missing),
            }
        )
    return {
        "skills": sorted(skills),
        "matches": matches,
        "excluded_roles": excluded,
        "min_role_postings": MIN_ROLE_POSTINGS,
    }


def analyse_pdf(conn: Connection, data: bytes) -> dict:
    """Whole resume check for one uploaded PDF."""
    skills = extract_skills(extract_pdf_text(data), vocabulary(conn))
    if not skills:
        raise ResumeError("no known skills found in the PDF")
    return analyse_skills(conn, skills)
