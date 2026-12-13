"""Pydantic models for frequent pattern mining and clustering results."""

from typing import Literal

from pydantic import BaseModel

Scope = Literal["ALL", "AI & ML", "Data"]


class ValidationRun(BaseModel):
    algorithm: str
    min_support: float
    itemsets: int
    runtime_ms: float
    matches_own: bool


class Itemset(BaseModel):
    items: list[str]
    size: int
    support: float
    support_count: int


class Rule(BaseModel):
    antecedent: list[str]
    consequent: list[str]
    support: float
    confidence: float
    lift: float


class RulesResult(BaseModel):
    scope: Scope
    min_support: float
    min_confidence: float
    min_lift: float
    total_rules: int  # rules in the scope passing min_lift / skill, before the umbrella filter
    umbrella_only_rules: int  # of those, rules made only of umbrella terms
    rules: list[Rule]


class KScore(BaseModel):
    k: int
    silhouette: float
    ari_vs_role: float
    is_chosen: bool


class DistinctiveTerm(BaseModel):
    skill: str
    share_in: float  # share of the cluster's postings mentioning the skill
    share_out: float  # share of all other postings mentioning it


class Cluster(BaseModel):
    cluster_id: int
    name: str  # dominant role + up to 2 distinctive skills
    name_terms: list[str]
    distinctive_terms: list[DistinctiveTerm]
    label: str  # top TF-IDF centroid terms (as stored by the clustering run)
    size: int
    top_terms: list[str]
    dominant_role: str
    role_purity: float


class ClusteringResult(BaseModel):
    k: int
    silhouette: float
    ari_vs_role: float
    k_selection: list[KScore]
    clusters: list[Cluster]
