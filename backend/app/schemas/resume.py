"""Pydantic models for the resume check."""

from pydantic import BaseModel


class SkillWeight(BaseModel):
    skill: str
    share: float  # share of the role's postings that ask for the skill


class SupportingRule(BaseModel):
    scope: str
    antecedent: list[str]
    consequent: list[str]
    support: float
    confidence: float
    lift: float


class RoleMatch(BaseModel):
    role: str
    role_family: str
    role_postings: int
    score: float  # weighted Jaccard, used for ranking
    coverage: float  # share of the role's skill demand the resume covers
    matched_skills: list[SkillWeight]
    missing_skills: list[SkillWeight]  # most common in the role first
    rules: list[SupportingRule]


class ExcludedRole(BaseModel):
    role: str
    postings: int


class ResumeAnalysis(BaseModel):
    skills: list[str]
    matches: list[RoleMatch]
    excluded_roles: list[ExcludedRole]  # too few postings for a stable profile
    min_role_postings: int
